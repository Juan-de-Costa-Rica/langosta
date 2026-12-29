"""Every page drawn in headless Chromium: `python -m tests.browser [names]`.

A check loads one page, lets a script from tests/probes act on it, and reads its verdict from
<body data-probe>. SHOTS=folder also saves a picture of each page.
"""
import dataclasses
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from langosta import __version__, articles, server
from langosta.app import App
from langosta.config import Config
from langosta.store import Store
from langosta.web_client import Page

from .fake_redlib import Comment, FakeRedlib, Post, listed_before

PROBES = Path(__file__).parent / "probes"
SPEECH = Path(__file__).parent / "speech_1s.mp3"
PAGE_SECONDS = 30
HOLD_SECONDS = 14
CHROMIUM = os.environ.get("CHROMIUM", "chromium")
PROSE = "<p>" + "Plain words about the harbor and its new bridge. " * 12 + "</p>"
WEB = {
    "https://example.com/harbor-bridge": f"<title>The bridge</title><article>{PROSE * 6}</article>",
    "https://example.com/shows-itself": "<title>The harbor map</title><meta name='description' content='Every pier of the harbor and its ferries, on one map.'>",
    "https://example.com/bridge-code": f"<title>The bridge in code</title><article>{PROSE * 3}<pre>if (tide &lt; 2) {{\n    open('{'the old bridge over the harbor ' * 9}');\n}}</pre>{PROSE}</article>",
    articles.STREAMABLE + "qa13lp": '{"files": {"mp4": {"url": "https://cdn.example/v.mp4"}}}',
}


@dataclass
class Check:
    name: str
    path: str = "/"
    probe: str = ""
    want: str = ""  # text the drawn page must hold, when there is no probe
    size: str = "1500,830"
    storage: dict = field(default_factory=dict)
    prepare: object = None  # called with the app and the fake redlib before the page loads
    voice: bool = False
    real_time: bool = False
    budget: int = 9000  # virtual milliseconds the page may use
    session_file: str = ""
    no_storage: bool = False  # the browser refuses to store anything
    mouse: bool = False  # without one Chromium matches no (hover: hover)


def link_bridge2_to(link):
    def prepare(app, fake):
        next(p for p in fake.posts if p.id == "bridge2").link = link
        app.library._recent.clear()
        app.refresher.refresh()
    return prepare


def links_to_reddit(app, fake):
    paths = ("/r/books/comments/other1/x/", "/r/books/s/AbC123", "/user/someone/comments/abc123/x/", "/abc123",
             "/r/books", "/r/books/wiki/faq", "/u/someone", "/message/compose/?to=Bot", "/submit/?title=x")
    links = " ".join(f'<a href="{path}">link {i}</a>' for i, path in enumerate(paths))
    next(post for post in fake.posts if post.id == "text2").comments = [Comment(f"<p>{links}</p>", 9)]
    app.library._recent.clear()


def page_built_by_scripts(app, fake):
    fake.posts.append(Post("map1", "space", "A map of the harbor", link="https://example.com/shows-itself"))


def page_with_code(app, fake):
    fake.posts.append(Post("code1", "space", "How the bridge opens", link="https://example.com/bridge-code"))
    app.refresher.refresh()


def one_sub_story(app, fake):
    next(p for p in fake.posts if p.id == "bridge2").sub = "news"
    link_bridge2_to("https://example.com/harbor-bridge?utm_source=x")(app, fake)


def lead_clip(app, fake):
    fake.posts.append(Post("yt1", "space", "A launch", 5000, link="https://youtu.be/h77baf0FXPA"))
    app.refresher.refresh()


def youtube_post(app, fake):
    fake.posts.append(Post("yt1", "space", "A launch", link="https://youtu.be/h77baf0FXPA?t=1m5s"))


def twitch_post(app, fake):
    fake.posts.append(Post("tw1", "space", "A clip", link="https://clips.twitch.tv/SoftSamosa-cSsP_nY0"))


def text_story(app, fake):
    for post in fake.posts:
        if post.id == "bridge1":
            post.link, post.body = "", "<p>I walked over it this morning.</p>"
    app.refresher.refresh()


def long_text(app, fake):
    next(post for post in fake.posts if post.id == "text2").body = f"<p>{'A long story about the harbor. ' * 12}</p>" * 20
    app.library._recent.clear()


def ten_kept(app, fake):
    for post in app.feed.current().posts[:10]:
        app.keeper.keep(post["id"])
        app.keeper.complete(post["id"])


def marked_comments(app, fake):
    source = "<p>It is <a href='https://en.wikipedia.org/wiki/Tide'>written here</a>.</p>"
    next(post for post in fake.posts if post.id == "text2").comments = [
        Comment("<p>Why?</p>", 50, replies=[Comment(source, 12), Comment("<p>Thanks.</p>", 3)]), Comment(source, 40), Comment(source, 2), Comment("<p>" + "word " * 300 + "</p>", 30), Comment("<p>A plain one.</p>", 900)]
    app.library._recent.clear()


def hidden_scores(app, fake):
    replies = [Comment(f"<p>{'A long reply. ' * 9}</p>", None)]
    next(post for post in fake.posts if post.id == "text2").comments = [Comment("<p>Too new for a score.</p>", None, replies=replies), Comment("<p>So is this.</p>", None)]
    app.library._recent.clear()


def gifs(app, fake):
    fake.posts.append(Post("gif1", "space", "A crab that dances", 5000, image="/img/dance.gif"))
    fake.posts.append(Post("gif2", "nowhere", "A crab from a link", image="/img/dance.gif"))
    next(post for post in fake.posts if post.id == "text2").comments = [
        Comment('<p><a href="/img/dance.gif"><img src="/img/dance.gif"></a></p>', 9), Comment('<p>Lost <img src="/img/gone.gif"></p>', 8),
        Comment('<p><a href="https://example.com/">The harbor <img src="/img/broken.gif"></a></p>', 7)]
    app.library._recent.clear()
    app.refresher.refresh()


def all_read_on(day):
    def prepare(app, fake):
        for post in app.feed.current().posts:
            app.store.mark(post["id"], "open")
        usual = app.list_data
        app.list_data = lambda: dict(usual(), today=day)
    return prepare


def some_read(app, fake):
    app.store.change_settings(lambda settings: dataclasses.replace(settings, read_style="gray"))
    for post in app.feed.current().posts[::2]:
        app.store.mark(post["id"], "open")


def tired_of_books(app, fake):
    for name in ("old1", "old2"):
        listed_before(app, "text2", name, "skip")


def many_answers(app, fake):
    next(post for post in fake.posts if post.id == "text2").comments = [Comment(f"<p>{f'Answer {n}. ' * 60}</p>", 100 - n) for n in range(12)]
    app.library._recent.clear()


def sixty_answers(app, fake):
    next(post for post in fake.posts if post.id == "text2").comments = [Comment(f"<p>Answer {n}.</p>", 100 - n) for n in range(60)]
    app.library._recent.clear()


def long_story(app, fake):
    for post in fake.posts:
        if post.id in ("bridge1", "bridge2"):
            post.comments = [Comment(f"<p>{post.id} says number {n}.</p>", 500 - n, replies=[Comment(f"<p>{'A reply of some length. ' * 5}</p>", 30)] * 12) for n in range(30)]
    app.library._recent.clear()
    link_bridge2_to("https://unreachable.example/bridge")(app, fake)


def best_in_the_other_sub(app, fake):
    next(post for post in fake.posts if post.id == "bridge2").comments = [Comment("<p>The best of all.</p>", 9999)]
    app.library._recent.clear()
    link_bridge2_to("https://unreachable.example/bridge")(app, fake)


def bot_with_reply(app, fake):
    post = next(post for post in fake.posts if post.id == "bridge1")
    post.comments = [Comment("<p>Be kind.</p>", 1, "AutoModerator", [Comment("<p>A reply to the robot.</p>", 5)]), *post.comments]
    app.library._recent.clear()


def empty_pool(app, fake):
    app.store._write("DELETE FROM pool", changes_list=True)


def reddit_out_of_reach(app, fake):
    empty_pool(app, fake)
    refuse(app, fake, "Error: Couldn&#39;t send request to Reddit")


def refused_from_the_start(app, fake):
    empty_pool(app, fake)
    refuse(app, fake)


def posts_refused(app, fake):
    fake.errors["/comments/"] = (404, "Error: Reddit blocked this request (403 Forbidden)")
    app.library._recent.clear()
    for post in fake.posts[:3]:
        app.library.thread(post.id)


def no_subs(app, fake):
    app.store.change_settings(lambda settings: dataclasses.replace(settings, off=frozenset(sub.lower() for sub in settings.subs), popular=0))
    app.refresher.refresh()


def only_popular(app, fake):
    app.store.change_settings(lambda settings: dataclasses.replace(settings, off=frozenset(sub.lower() for sub in settings.subs)))
    app.refresher.refresh()


def refused_since_yesterday(app, fake):
    app.store._write("UPDATE pool SET at = at - 86400", changes_list=True)
    refuse(app, fake)


def refuse(app, fake, title="Error: Reddit blocked this request (403 Forbidden)"):
    fake.errors["/r/"] = (404, title)
    app.refresher.start()
    while app.refresher.is_running:
        time.sleep(0.05)


PAGES = [
    Check("list", want='class="row-link"'),
    Check("list on a phone", want='class="row-link"', size="390,844"),
    Check("list in the dark", want='class="row-link"', storage={"theme": "dark"}),
    Check("waiting for posts", want="Getting your first posts", prepare=empty_pool, budget=2000),
    Check("first visit", want="Getting your first posts", prepare=empty_pool, budget=2000, session_file="session.txt"),
    Check("first visit refused", want="Reddit asks for a login", prepare=refused_from_the_start, budget=2000, session_file="session.txt"),
    Check("first visit on a network that blocks Reddit", want="redlib cannot reach Reddit", prepare=reddit_out_of_reach, budget=2000, session_file="session.txt"),
    Check("list gone stale", want="Add a Reddit login", prepare=refused_since_yesterday, session_file="session.txt"),
    Check("posts refused", want="Those with a saved copy still open", prepare=posts_refused, session_file="session.txt"),
    Check("no subs", want="None of your subs is on", prepare=no_subs),
    Check("only popular", want="None of your subs is on", prepare=only_popular),
    Check("post", "/posts/bridge1", want='class="cm-list"'),
    Check("post stacked", "/posts/bridge1", want='class="cm-list"', storage={"layout": "stack"}),
    Check("post on a phone", "/posts/bridge1", want='class="cm-list"', size="390,844"),
    Check("comment marks", "/posts/text2", "comment-marks", prepare=marked_comments),
    Check("picture post", "/posts/picture1", want='class="big-img"'),
    Check("settings", "/settings", want='class="tp-tile on"'),
    Check("settings in full", "/settings", want='class="word', size="1100,3000", prepare=lambda app, fake: app.store.change_settings(
        lambda settings: dataclasses.replace(settings, hidden_words=("playoffs", "Elon Musk")))),
    Check("tab icon", "/", "tab-icon"),
    Check("tab count switch", "/settings", "tab-count-switch"),
    Check("settings imprint", "/settings", want=f"Langosta {__version__} ·"),
    Check("settings on a phone", "/settings", want='class="tp-tile on"', size="390,844"),
    Check("nothing kept", "/kept", want="Nothing kept yet"),
    Check("feed address", "/settings", want="Address of the feed"),
    Check("feed address on localhost", "/settings", want="put this computer's address in place of 127.0.0.1"),
    Check("missing post", "/posts/nothing1", want="Reddit has no post"),
    Check("list without storage", want='class="row-link"', no_storage=True),
    Check("post without storage", "/posts/bridge1", want='class="cm-list"', no_storage=True),
    Check("settings without storage", "/settings", want='class="tp-tile on"', no_storage=True),
    Check("no such page", "/r/linux/", want="Open it on Reddit"),
]
PROBED = [
    Check("best answer first", "/posts/bridge1", "best-first", prepare=best_in_the_other_sub),
    Check("story subs", "/posts/bridge1", "story-subs", prepare=link_bridge2_to("https://unreachable.example/bridge")),
    Check("answer color", "/posts/text2", "answer-color", prepare=hidden_scores),
    Check("answer color in the dark", "/posts/text2", "answer-color", prepare=hidden_scores, storage={"theme": "dark"}),
    Check("answer color in a story", "/posts/bridge1", "answer-color", prepare=link_bridge2_to("https://example.com/harbor-bridge?utm_source=x")),
    Check("answer color in a story of one sub", "/posts/bridge1", "answer-color", prepare=one_sub_story),
    Check("comment gif", "/posts/text2", "comment-gif", prepare=gifs),
    Check("list gif", "/", "list-gif", prepare=gifs),
    Check("post gif", "/posts/gif1", "post-gif", prepare=gifs),
    Check("post gif from a link", "/posts/gif2", "post-gif", prepare=gifs),
    Check("post gif from a link stacked", "/posts/gif2", "post-gif", prepare=gifs, storage={"layout": "stack"}),
    Check("post gif on a phone", "/posts/gif2", "post-gif", prepare=gifs, size="390,844"),
    Check("fold replies", "/posts/bridge1", "fold-replies"),
    Check("keep a post", "/posts/text1", "keep-post"),
    Check("reach the bookmark", "/", "reach-keep", prepare=some_read, mouse=True),
    Check("kept posts", "/kept", "kept-page", prepare=ten_kept),
    Check("kept posts on a phone", "/kept", "kept-page", prepare=ten_kept, size="500,844"),
    Check("names on the kept posts", "/kept", "names", prepare=ten_kept),
    Check("fold the article", "/posts/bridge1", "fold-source", storage={"layout": "stack"}),
    Check("fold the picture", "/posts/picture1", "fold-source", storage={"layout": "stack"}),
    Check("fold a long text", "/posts/text2", "fold-text", prepare=long_text),
    Check("find in comments", "/posts/bridge1", "find-comments", prepare=bot_with_reply),
    Check("next answer", "/posts/text2", "next-answer", prepare=many_answers),
    Check("long thread", "/posts/bridge1", "long-thread", prepare=long_story),
    Check("long thread on a phone", "/posts/bridge1", "long-thread", prepare=long_story, size="500,844"),
    Check("address of a comment", "/posts/text2#c-text2c50", "comment-address", prepare=sixty_answers),
    Check("back closes", "/posts/picture1", "back-closes", size="390,844"),
    Check("all posts", "/posts/text2", "all-posts"),
    Check("place in the list", "/", "list-place", size="390,664"),
    Check("whole article picture", "/posts/bridge1", "article-picture"),
    Check("open media", "/", "open-media"),
    Check("same page twice", "/posts/bridge1", "same-page", prepare=link_bridge2_to("https://example.com/harbor-bridge?utm_source=x"), size="800,600"),
    Check("names on the list", "/", "names"),
    Check("names on a post", "/posts/bridge1", "names"),
    Check("names on the settings", "/settings", "names"),
    Check("settings topics", "/settings", "settings-topics"),
    Check("settings topic places", "/settings", "settings-topic-places"),
    Check("settings numbers", "/settings", "settings-numbers"),
    Check("settings rename", "/settings", "settings-rename"),
    Check("rename, then a click", "/settings", "rename-then-click"),
    Check("full-size picture", "/posts/picture1", "picture-view", storage={"layout": "stack"}),
    Check("settings order", "/settings", "settings-order"),
    Check("settings in place", "/settings", "settings-in-place"),
    Check("sunday ask", "/", "sunday-ask", prepare=all_read_on("2026-12-27")),
    Check("monday does not ask", "/", "sunday-ask", prepare=all_read_on("2026-12-28")),
    Check("list in step", "/", "list-in-step"),
    Check("mute offer", "/", "mute-offer", prepare=tired_of_books),
    Check("first posts", "/", "first-posts", prepare=empty_pool),
    Check("top story on a phone", "/", "lead-row", prepare=lead_clip, size="390,844"),
    Check("two layouts", "/posts/bridge1", "layouts"),
    Check("page width", "/posts/bridge1", "page-width", storage={"layout": "stack"}),
    Check("story player beside", "/posts/bridge1", "story-player", prepare=link_bridge2_to("https://youtu.be/h77baf0FXPA")),
    Check("story player stacked", "/posts/bridge1", "story-player", prepare=link_bridge2_to("https://youtu.be/h77baf0FXPA"), storage={"layout": "stack"}),
    Check("story player of its own", "/posts/bridge2", "story-player", prepare=link_bridge2_to("https://youtu.be/h77baf0FXPA")),
    Check("story player of its own stacked", "/posts/bridge2", "story-player", prepare=link_bridge2_to("https://youtu.be/h77baf0FXPA"), storage={"layout": "stack"}),
    Check("way back from a second source", "/posts/bridge1", "story-way-back", prepare=link_bridge2_to("https://unreachable.example/bridge"), size="500,844"),
    Check("links to Reddit in a comment", "/posts/text2", "reddit-links", prepare=links_to_reddit),
    Check("row stays under the pointer", "/", "row-stays", prepare=lambda app, fake: app.store.mark("text2", "skip"), mouse=True),
    Check("story clip", "/posts/bridge1", "story-clip", prepare=link_bridge2_to("https://streamable.com/qa13lp")),
    Check("split pane", "/posts/bridge1", "split-pane", prepare=text_story),
    Check("read it here", "/posts/map1", "read-it-here", prepare=page_built_by_scripts),
    Check("article code", "/posts/code1", "article-code", prepare=page_with_code),
    Check("article code stacked", "/posts/code1", "article-code", prepare=page_with_code, storage={"layout": "stack"}),
    Check("read it here stacked", "/posts/map1", "read-it-here", prepare=page_built_by_scripts, storage={"layout": "stack"}),
    Check("youtube", "/posts/yt1", "outside-player", prepare=youtube_post),
    Check("twitch clip", "/posts/tw1", "twitch", prepare=twitch_post),
    Check("clip player", "/posts/clip1", "clip-player"),
    Check("video in the list", "/", "list-clip"),
    Check("video address expired", "/posts/clip1", "video-expired", real_time=True),
    Check("listen", "/posts/bridge1", "listen", voice=True, real_time=True),
    Check("listen in trouble", "/posts/bridge1", "listen-trouble", voice=True, real_time=True),
]


class FakeKokoro(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        body = SPEECH.read_bytes()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def get_public(url, timeout=20, name=""):
    if url in WEB:
        return Page(WEB[url], url, framed=url if "shows-itself" in url else "")
    raise urllib.error.URLError(TimeoutError())


def serve(httpd):
    threading.Thread(target=httpd.serve_forever, args=(0.02,), daemon=True).start()
    return f"http://127.0.0.1:{httpd.server_port}"


def handler_for(app, check):
    """The app's handler, which also serves the probe and sets the browser's storage first."""
    class ProbedHandler(server.Handler):
        def do_GET(self):
            if self.route == "/probes/storage.js":
                lines = [f"localStorage.setItem({key!r}, {value!r});" for key, value in check.storage.items()]
                if check.no_storage:
                    lines = ["for (const name of ['localStorage', 'sessionStorage']) Object.defineProperty(window, name, { get() { throw new Error('refused'); } });"]
                return self.send(200, "\n".join(lines).encode(), "text/javascript")
            if self.route == "/probes/hold.svg":  # keeps the load event, and so the page's reading, waiting
                time.sleep(HOLD_SECONDS)
                return self.send(404)
            if self.route.startswith("/probes/"):
                return self.send(200, (PROBES / Path(self.route).name).read_bytes(), "text/javascript")
            super().do_GET()

        def send(self, status, body=b"", content_type="", **options):
            if content_type.startswith("text/html"):
                options["compressed"] = None
                body = body.replace(b"<head>", b'<head><script src="/probes/storage.js"></script>')
                if check.real_time:
                    body = body.replace(b"</body>", b'<img src="/probes/hold.svg" hidden></body>')
                if check.probe:
                    tag = f'<script type="module" src="/probes/{check.probe}.js"></script></body>'
                    body = body.replace(b"</body>", tag.encode())
            super().send(status, body, content_type, **options)
    return type("Handler", (ProbedHandler,), {"app": app})


def chromium(url, check, folder, *options):
    timing = [] if check.real_time else [f"--virtual-time-budget={check.budget}"]
    mouse = ["--blink-settings=primaryHoverType=2,availableHoverTypes=2,primaryPointerType=4,availablePointerTypes=4"] if check.mouse else []
    # Animations can stall Chromium's simulated clock.
    command = [CHROMIUM, "--headless=new", "--force-prefers-reduced-motion", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--hide-scrollbars",
               "--autoplay-policy=no-user-gesture-required", f"--user-data-dir={folder}", f"--window-size={check.size}",
               *timing, *mouse, *options, url]
    return subprocess.run(command, capture_output=True, text=True, timeout=PAGE_SECONDS).stdout


def run(check):
    """"" when the page is fine, else what is wrong with it."""
    try:
        return draw(check)
    except subprocess.TimeoutExpired:
        return f"not drawn after {PAGE_SECONDS} seconds"


def draw(check):
    fake = FakeRedlib().start()
    kokoro = serve(ThreadingHTTPServer(("127.0.0.1", 0), FakeKokoro)) if check.voice else ""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        app = App(Config(redlib_url=fake.url, kokoro_url=kokoro, data_dir=folder,
                         session_file=check.session_file and f"{folder}/{check.session_file}"), Store(":memory:"))
        app.redlib.pause = 0
        app.refresher.refresh()
        if check.prepare:
            check.prepare(app, fake)
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler_for(app, check))
        httpd.daemon_threads = True
        url = serve(httpd) + check.path
        page = chromium(url, check, folder + "/profile", "--dump-dom")
        if os.environ.get("SHOTS"):
            chromium(url, check, folder + "/profile", f"--screenshot={os.environ['SHOTS']}/{check.name.replace(' ', '-')}.png")
        httpd.shutdown()
        fake.stop()
    if not check.probe:
        return "" if check.want in page else f"the page lacks {check.want}"
    said = re.search(r'data-probe="([^"]*)"', page)
    return "" if said and said.group(1) == "ok" else said.group(1) if said else "the probe said nothing"


def main(names):
    checks = [check for check in PROBED + PAGES if not names or check.name in names]
    with mock.patch.object(articles, "get_public", get_public), mock.patch("langosta.refresher.log"), mock.patch("langosta.redlib.log"), ThreadPoolExecutor(4) as pool:
        results = list(pool.map(run, checks))
    for check, problem in zip(checks, results):
        print("FAIL" if problem else "ok  ", check.name, problem)
    return any(results)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
