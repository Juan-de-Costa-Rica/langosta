"""The project's website, as a folder of plain files: `python -m website.build OUT`.

The front page is `index.html`. The demo under /demo/ is the app itself: it runs on the made-up
posts, and every page and answer is saved. `demo.js` stands in for the server afterwards.
With Chromium at hand, the front page's pictures are taken from that demo. The trailer is not part of
the repo: its files stay in /trailer/ on the web host.
"""
import functools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from langosta import articles
from langosta.app import App
from langosta.config import Config
from langosta.pages import STATIC
from langosta.server import make_server
from tests.fake_redlib import FakeRedlib

from . import pictures, posts

HERE = Path(__file__).parent
REPO = "https://github.com/Juan-de-Costa-Rica/langosta"
COFFEE = {"Bitcoin": "", "Ethereum": "0x55DE05974F8590ee9F4d013E1b63FcC68661136E"}  # receiving addresses; the section shows once one is filled in
PICTURE_HOST = "https://pictures.example"  # articles need a full address for their picture
OWN_PATH = re.compile(r"""(?<=["'`(])/(?=(?:posts|assets|settings|subs|session|img|preview|list\.json)\b)|(?<=href: ")/(?=")""")
STORY = "/demo/posts/bridge1/"
PAGE_PICTURES = (("list", "/demo/?picture", "1240,1000"), ("post", f"{STORY}?picture", "1240,800"), ("phone", "/demo/?picture", "390,800"),
                 ("story", f"{STORY}?picture=comments", "960,800"), ("story-phone", f"{STORY}?picture=comments", "420,960"))
CHROMIUM = os.environ.get("CHROMIUM", "chromium")


def web_page(url, timeout=20):
    """The made-up article at `url`, as a news site would send it."""
    site, title, picture, paragraphs = posts.ARTICLES[url]
    prose = "".join(f"<p>{paragraph}</p>" for paragraph in paragraphs)
    return (f'<title>{title}</title><meta property="og:site_name" content="{site}">'
            f'<meta property="og:image" content="{PICTURE_HOST}/img/{picture}.svg"><article>{prose}</article>'), url


def in_demo(text):
    """`text` with every address of the app moved under /demo/."""
    return OWN_PATH.sub("/demo/", text.replace(PICTURE_HOST, ""))


def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content if isinstance(content, bytes) else content.encode())


def save_demo(out):
    fake = FakeRedlib(posts.posts(), posts.popular())
    fake.elsewhere = posts.elsewhere()
    fake.start()
    with tempfile.TemporaryDirectory() as folder, mock.patch.object(articles, "get_public", web_page):
        app = App(Config(redlib_url=fake.url, data_dir=folder, session_file=f"{folder}/session.txt"))
        app.redlib.pause = 0
        for sub, topic in posts.MORE_SUBS.items():
            app.store.change_settings(lambda settings: settings.with_sub(sub, topic))
        app.refresher.refresh()
        server = make_server(app, ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()

        def get(path):
            with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}{path}", timeout=20) as response:
                return in_demo(response.read().decode())

        def save_page(path):
            page = get(path).replace('<script type="module"', '<script src="/demo/demo.js"></script>\n<script type="module"')
            save(out / path.strip("/") / "index.html", page)
            return page

        save(out / "list.json", get("/list.json"))
        assets = re.search(r"/demo(/assets/\w+)/", save_page("/")).group(1)
        save_page("/settings")
        save(out / "settings/backup.json", get("/settings/backup.json"))
        shown = app.feed.current().posts
        told = [other for post in shown for other in app.feed.story_of(post["id"])]
        for post in {post["id"]: post for post in shown + told}.values():
            save_page(f"/posts/{post['id']}")
            for part in ("comments", *(["article"] if post.get("link") else []), *(["media"] if post.get("image") else [])):
                save(out / f"posts/{post['id']}/{part}.json", get(f"/posts/{post['id']}/{part}.json"))
        server.shutdown()
        fake.stop()
    for file in (file for file in STATIC.rglob("*") if file.is_file()):
        ours = file.suffix in (".js", ".css") and "vendor" not in file.parts
        save(out / assets.strip("/") / file.relative_to(STATIC), in_demo(file.read_text()) if ours else file.read_bytes())
    for name, draw in pictures.ALL.items():
        save(out / f"img/{name}.svg", draw())
        save(out / f"preview/pre/{name}.svg", draw())  # the small one of the list
    listed = json.dumps([{"id": post["id"], "title": post["title"]} for post in shown])
    save(out / "demo.js", (HERE / "demo.js").read_text().replace("LISTED = []", f"LISTED = {listed}"))


def save_front(out):
    page = (HERE / "index.html").read_text().replace("{{REPO}}", REPO)
    addresses = {coin: address for coin, address in COFFEE.items() if address}
    if not addresses:
        page = re.sub(r"<!-- coffee -->.*?<!-- /coffee -->", "", page, flags=re.S)
    rows = [f'<div><dt>{coin}</dt><dd><code>{address}</code><button type="button" data-copy="{address}" hidden>Copy</button></dd></div>' for coin, address in addresses.items()]
    save(out / "index.html", page.replace("{{COFFEE}}", "\n".join(rows)))
    save(out / "robots.txt", "User-agent: *\nDisallow: /demo/\n")  # its news is made up
    for name in ("fonts/Newsreader.LICENSE.txt", "fonts/Inter.LICENSE.txt", "img/icon.svg", "img/lobster-mark.svg"):
        save(out / name, (STATIC / name).read_bytes())
    for name in ("fonts/Newsreader.woff2", "fonts/Inter.woff2"):  # made by lighter_fonts.py
        save(out / name, (HERE / name).read_bytes())


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def take_pictures(out):
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_QuietHandler, directory=out))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    (out / "shots").mkdir(exist_ok=True)

    def take(name, path, size, dark):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            subprocess.run([
                CHROMIUM, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--force-prefers-reduced-motion",
                *(["--blink-settings=preferredColorScheme=0"] if dark else []),
                "--force-device-scale-factor=1.5", "--virtual-time-budget=6000", f"--user-data-dir={profile}", f"--window-size={size}",
                f"--screenshot={out}/shots/{name}{'-dark' if dark else ''}.png", f"http://127.0.0.1:{server.server_port}{path}"],
                capture_output=True, timeout=60, check=True)

    jobs = [threading.Thread(target=take, args=(*picture, dark)) for picture in PAGE_PICTURES for dark in (False, True)]
    for job in jobs:
        job.start()
    for job in jobs:
        job.join()
    server.shutdown()


def main(out):
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty")
    save_front(out)
    save_demo(out / "demo")
    if shutil.which(CHROMIUM):
        take_pictures(out.resolve())
    print(f"the website is in {out}")


if __name__ == "__main__":
    main(sys.argv[1])
