"""The HTTP server: routes, answers, and the pass-through of Reddit's pictures and videos."""
import gzip
import http.client
import io
import ipaddress
import json
import re
import sys
import traceback
import urllib.error
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import pages, redlib, stills
from .log import log
from .redlib import PostUnavailable, RedditError, Refused
from .settings import SettingsError

MAX_BODY = 64 * 1024
PASSED_HEADERS = ("Content-Type", "Content-Length", "Content-Range", "Accept-Ranges", "Cache-Control", "Last-Modified", "ETag")
# Names that only the owner's own network gives out. A website that points its own name at this
# server would pass for it in the browser, so other names must be allowed by hand.
PRIVATE_NAMES = (".local", ".lan", ".home", ".internal", ".home.arpa", ".localhost", ".ts.net")
FOREVER = "public, max-age=31536000, immutable"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # connections stay open, which matters for videos sent in many pieces
    timeout = 60
    server_version = "Langosta"
    sys_version = ""
    app = None  # set by `make_server`

    GET = (
        (r"/", "show_list"),
        (r"/list\.json", "send_list"),
        (r"/posts/([a-z0-9]+)", "show_post"),
        (r"/posts/([a-z0-9]+)/(comments|media|article|speech)\.json", "send_part"),
        (r"/posts/([a-z0-9]+)/speech/(\d{1,4})\.mp3", "send_speech"),
        (r"/kept", "show_kept"),
        (r"/kept\.json", "send_kept"),
        (r"/feed\.xml", "send_feed"),
        (r"/feed/(\w+)\.xml", "send_feed"),
        (r"/settings", "show_settings"),
        (r"/settings\.json", "send_settings"),
        (r"/settings/backup\.json", "send_backup"),
        (r"/healthz", "send_health"),
        (r"/assets/[0-9a-f]+/(.+)", "send_asset"),
        (r"/still(/.+)", "send_still"),
        (r"/t/([a-z0-9]+)", "redirect_to_post"),
        (r"/favicon\.ico", "send_icon"),
    )
    POST = (
        (r"/posts/([a-z0-9]+)/skip", "skip_post"),
        (r"/posts/([a-z0-9]+)/unskip", "unskip_post"),
        (r"/posts/([a-z0-9]+)/split", "split_post"),
        (r"/posts/([a-z0-9]+)/keep", "keep_post"),
        (r"/posts/([a-z0-9]+)/drop", "drop_post"),
        (r"/more", "bring_more"),
        (r"/settings", "save_settings"),
        (r"/settings/restore", "restore_backup"),
        (r"/session", "save_session"),
        (r"/subs", "add_sub"),
        (r"/subs/([A-Za-z0-9_]+)/(off|on|remove)", "change_sub"),
    )

    # Dispatch

    def do_GET(self):
        self._answer(self.GET, fallback=self.follow_reddit_link)

    do_HEAD = do_GET

    def do_POST(self):
        length = self.headers.get("Content-Length") or "0"
        if not length.isdecimal() or int(length) > MAX_BODY:
            self.close_connection = True
            return self.send_text(413 if length.isdecimal() else 400, "This request is too large or broken.")
        self.body = self.rfile.read(int(length))
        if not self._is_own_page():
            return self.send_text(403, "This request came from another site.")
        self._answer(self.POST, fallback=lambda: self.send_text(404, "There is nothing here."))

    def _answer(self, routes, fallback):
        if self.headers.get(redlib.ASKING):  # or a post's address would redirect to itself for ever
            return self.send_text(404, "REDLIB_URL points at Langosta")
        if not self._is_known_host():
            return self.send_text(403, "Langosta does not know this name. Add it to ALLOWED_HOSTS in the file .env, then run: docker compose up -d")
        try:
            for pattern, name in routes:
                match = re.fullmatch(pattern, self.route)
                if match:
                    return getattr(self, name)(*match.groups())
            fallback()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            log("request failed:", self.command, self.route, traceback.format_exc())
            self.send_text(500, "Something went wrong. The log says what.")

    def _is_known_host(self):
        host = (urllib.parse.urlsplit("//" + self.headers.get("Host", "")).hostname or "").lower()
        if "." not in host or host.endswith(PRIVATE_NAMES) or host in self.app.config.allowed_hosts:
            return True
        try:
            ipaddress.ip_address(host)
        except ValueError:
            return False
        return True

    def _is_own_page(self):
        """Whether a POST comes from Langosta's own pages, not from another site in the same browser."""
        site = self.headers.get("Sec-Fetch-Site")
        if site:
            return site in ("same-origin", "none")
        origin = self.headers.get("Origin")
        return origin is None or urllib.parse.urlsplit(origin).netloc == self.headers.get("Host")

    @property
    def route(self):
        return urllib.parse.urlsplit(self.path).path

    def log_message(self, *args):
        pass

    # Pages

    def show_list(self):
        self.send_page(200, "list", self.app.config.name, self.app.list_data(), head=pages.FEED_LINK)

    def send_list(self):
        self.send_json(200, self.app.list_data())

    def show_post(self, pid):
        try:
            data = self.app.post_data(pid)
        except PostUnavailable as error:
            return self.send_page(404, "error", "This post does not open", dict(self.app.shared_data(), error=str(error)))
        except RedditError as error:
            return self.show_failure(str(error), isinstance(error, Refused))
        self.send_page(200, "post", data["post"]["title"], data)

    def show_kept(self):
        self.send_page(200, "kept", "Kept", self.app.kept_data())

    def send_kept(self):
        self.send_json(200, self.app.kept_data())

    def send_feed(self, topic=""):
        scheme = "https" if self.headers.get("X-Forwarded-Proto") == "https" else "http"
        feed = self.app.rss(f"{scheme}://{self.headers['Host']}", topic)
        if feed is None:
            return self.send_text(404, "There is no such topic.")
        body = feed.encode()
        self.send(200, body, "application/rss+xml; charset=utf-8", cache="no-cache", compressed=gzip.compress(body, 5))

    def show_settings(self):
        self.send_page(200, "settings", "Settings", self.app.settings_data())

    def send_settings(self):
        self.send_json(200, self.app.settings_data())

    def show_failure(self, reason, refused=False):
        self.send_page(502, "error", "Could not load", dict(self.app.shared_data(), error=reason, retry=self.route, refused=refused))

    def redirect_to_post(self, pid):
        self.send(302, headers={"Location": f"/posts/{pid}"})

    def follow_reddit_link(self):
        """Reddit's own paths: posts and media open here, the rest is offered on Reddit."""
        if self.route.startswith(redlib.MEDIA_PATHS):
            return self.pass_media()
        pid = redlib.post_id(self.route)
        if not pid and redlib.SHARE_LINK.search(self.route):
            pid = redlib.resolve_share_link(self.route)
            if not pid:
                return self.show_failure("Reddit did not say which post this share link opens.")
        if pid:
            return self.redirect_to_post(pid)
        self.send_page(404, "notfound", "No such page", dict(self.app.shared_data(), path=self.path))

    # Parts of a post

    def send_part(self, pid, part):
        try:
            data = getattr(self.app, f"{part}_data")(pid)
        except RedditError as error:
            return self.send_json(502, {"error": str(error)})
        self.send_json(200 if data is not None else 404, data or {"error": f"this post has no {part}"})

    def send_speech(self, pid, number):
        try:
            audio = self.app.speech_audio(pid, int(number))
        except RedditError as error:
            return self.send_text(502, str(error))
        except OSError as error:
            log("speech failed:", error)
            return self.send_text(503, "the voice is off right now")
        if audio is None:
            return self.send_text(404, "nothing to read aloud")
        self.send(200, audio, "audio/mpeg", cache="private, max-age=86400")

    def pass_media(self):
        kept = self.app.store.file(self.path)
        if kept:
            return self.send(200, kept[1], kept[0], cache="private, max-age=604800")
        headers = {"Range": self.headers["Range"]} if self.headers.get("Range") else {}
        try:
            response = self.app.redlib.open(self.path, headers)
        except urllib.error.HTTPError as error:
            response = error
        except OSError:
            return self.send_text(502, "redlib did not answer")
        with response:
            self.send_response(response.status)
            for name in PASSED_HEADERS:
                if response.headers.get(name):
                    self.send_header(name, response.headers[name])
            self.send_header("X-Content-Type-Options", "nosniff")
            if not response.headers.get("Content-Length"):
                self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                self._pass_body(response)

    def send_still(self, path):
        """The first picture of a GIF. What turns out to be something else comes as it is."""
        if not path.startswith(redlib.MEDIA_PATHS):
            return self.send_text(404, "There is nothing here.")
        whole = self.path.removeprefix("/still")
        kept = self.app.store.file(whole)
        try:
            if kept:
                return self.send(200, stills.first_picture(io.BytesIO(kept[1]).read), "image/gif", cache="private, max-age=604800")
            with self.app.redlib.open(whole) as response:
                picture = stills.first_picture(response.read)
        except urllib.error.HTTPError as error:
            with error:
                return self.send_text(error.code, "Reddit does not have this picture.")
        except (OSError, http.client.HTTPException):
            return self.send_text(502, "redlib did not answer")
        except ValueError:
            return self.send(302, headers={"Location": whole})
        self.send(200, picture, "image/gif", cache="private, max-age=604800")

    def _pass_body(self, response):
        left = int(response.headers.get("Content-Length") or 0)
        try:
            while chunk := response.read(65536):
                self.wfile.write(chunk)
                left -= len(chunk)
        except (OSError, http.client.HTTPException) as error:
            log("media cut off:", self.route, error.__class__.__name__)
            left = 1
        if left > 0:  # the browser must not wait for the rest
            self.close_connection = True

    # Changes

    def skip_post(self, pid):
        self.app.library.mark_skipped(pid)
        self.send_json(200, {"offer_mute": self.app.is_tired_of(pid)})

    def unskip_post(self, pid):
        self.app.feed.unskip(pid)
        self.send(204)

    def keep_post(self, pid):
        if self.app.keeper.keep(pid):
            self.send(204)
        else:
            self.send_text(404, "Open this post once before you keep it.")

    def drop_post(self, pid):
        self.app.keeper.drop(pid)
        self.send(204)

    def bring_more(self):
        self.app.feed.bring_more()
        self.send_list()

    def split_post(self, pid):
        self.app.feed.split_from_story(pid)
        self.send(204)

    def save_settings(self):
        self._change(self.app.edit_settings)

    def restore_backup(self):
        self._change(lambda data: self.app.restore(data) or {})

    def save_session(self):
        self._change(lambda data: self.app.save_session(str(data.get("cookie", ""))) or {})

    def add_sub(self):
        self._change(lambda data: {"sub": self.app.add_sub(str(data.get("sub", "")), data.get("topic"))})

    def change_sub(self, name, action):
        if self.app.change_sub(name, action):
            self.send(204)
        else:
            self.send_text(404, "This is not one of your subs.")

    def _change(self, change):
        try:
            data = json.loads(self.body)
            if not isinstance(data, dict):
                raise ValueError("not an object")
            answer = change(data)
        except SettingsError as error:
            return self.send_json(400, {"error": str(error)})
        except (ValueError, AttributeError):
            return self.send_json(400, {"error": "This request could not be read."})
        self.send_json(200, answer)

    # Files and health

    def send_backup(self):
        self.send(200, json.dumps(self.app.backup(), indent=2).encode(), "application/json",
                  headers={"Content-Disposition": "attachment; filename=langosta-settings.json"})

    def send_asset(self, path):
        found = pages.asset(path)
        if found is None:
            return self.send_text(404, "no such file")
        body, compressed, content_type = found
        self.send(200, body, content_type, cache=FOREVER, compressed=compressed)

    def send_icon(self):
        self.send_asset("img/icon.svg")

    def send_health(self):
        well, line = self.app.health()
        self.send_text(200 if well else 503, ("ok: " if well else "not well: ") + line)

    # Answers

    def send_page(self, status, kind, title, data, head=""):
        body = pages.page(kind, title, data, head).encode()
        # With "no-store" a browser would drop the page, and going back would load it again. Old settings must not come back.
        self.send(status, body, "text/html; charset=utf-8", cache="no-store" if kind == "settings" else "private, no-cache", compressed=gzip.compress(body, 5),
                  headers={"Content-Security-Policy": pages.SECURITY_POLICY})

    def send_json(self, status, data):
        body = json.dumps(data).encode()
        self.send(status, body, "application/json", compressed=gzip.compress(body, 5))

    def send_text(self, status, text):
        self.send(status, (text + "\n").encode(), "text/plain; charset=utf-8")

    def send(self, status, body=b"", content_type="", cache="no-store", compressed=None, headers=None):
        headers = dict(headers or {})
        if compressed and "gzip" in self.headers.get("Accept-Encoding", ""):
            body = compressed
            headers.update({"Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
        self.send_response(status)
        fixed = {"Content-Length": len(body), "Cache-Control": cache, "X-Content-Type-Options": "nosniff"}
        if content_type:
            fixed["Content-Type"] = content_type
        for name, value in {**fixed, **headers}.items():
            self.send_header(name, str(value))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        if not isinstance(sys.exception(), ConnectionError):  # a browser that hangs up is no error
            super().handle_error(request, client_address)


def make_server(app, address):
    server = Server(address, type("AppHandler", (Handler,), {"app": app}))
    return server
