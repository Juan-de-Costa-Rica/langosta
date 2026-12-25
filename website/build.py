"""The project's website, as a folder of plain files: `python -m website.build OUT`.

The front page is `index.html`; the guides borrow its style and header. The demo under /demo/ is the app itself: it runs on the made-up
posts, and every page and answer is saved. `demo.js` stands in for the server afterwards.
With Chromium at hand, the front page's pictures are taken from that demo. The trailer is not part of
the repo: its files stay in /trailer/ on the web host.
"""
import base64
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
from langosta.web_client import Page
from tests.fake_redlib import FakeRedlib

from . import pictures, posts

HERE = Path(__file__).parent
REPO = "https://github.com/Juan-de-Costa-Rica/langosta"
SITE = "https://langosta.online"
INDEXNOW_KEY = "499a33227bbb1b1be2c932de2bd39ed3"  # public by design: a file of this name tells Bing and others that a notice of new pages is ours
CARDS = {"GitHub Sponsors": "", "Ko-fi": ""}  # pages that take a card; one shows once its address is filled in
COFFEE = {"Bitcoin": "", "Ethereum": "0x55DE05974F8590ee9F4d013E1b63FcC68661136E"}  # receiving addresses; the section shows once one is filled in
GUIDES = {"guide/": "guide.html", "guide/redlib/": "guide-redlib.html"}  # address: source file
PICTURE_HOST = "https://pictures.example"  # articles need a full address for their picture
OWN_PATH = re.compile(r"""(?<=["'`(])/(?=(?:posts|assets|settings|subs|session|img|preview|list\.json)\b)|(?<=href: ")/(?=")""")
STORY = "/demo/posts/bridge1/"
PAGE_PICTURES = (("list", "/demo/?picture", "1240,1000"), ("post", f"{STORY}?picture", "1240,800"), ("phone", "/demo/?picture", "390,800"),
                 ("story", f"{STORY}?picture=comments", "960,800"), ("story-phone", f"{STORY}?picture=comments", "420,960"))
PICTURE_WIDTHS = {"list": (1860, 1200, 800), "post": (1860, 1200, 800), "story": (1440, 800), "story-phone": (630,), "phone": (585, 390)}
README_PICTURES = ("list", "post")  # these stay as PNG too
CHROMIUM = os.environ.get("CHROMIUM", "chromium")
LIGHTER = """<!doctype html>IMAGES<pre></pre><script>
window.onload = () => {
  const made = {};
  for (const image of document.images) {
    for (const width of image.dataset.widths.split(" ").map(Number)) {
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = Math.round(width * image.naturalHeight / image.naturalWidth);
      const pen = canvas.getContext("2d");
      pen.imageSmoothingQuality = "high";
      pen.drawImage(image, 0, 0, canvas.width, canvas.height);
      made[`${image.alt}-${width}`] = canvas.toDataURL("image/webp", 0.82).split(",")[1];
    }
  }
  document.querySelector("pre").textContent = JSON.stringify(made);
};
</script>"""


def web_page(url, timeout=20):
    """The made-up article at `url`, as a news site would send it."""
    site, title, picture, paragraphs = posts.ARTICLES[url]
    prose = "".join(f"<p>{paragraph}</p>" for paragraph in paragraphs)
    return Page(f'<title>{title}</title><meta property="og:site_name" content="{site}">'
                f'<meta property="og:image" content="{PICTURE_HOST}/img/{picture}.svg"><article>{prose}</article>', url)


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
        save(out / "settings.json", get("/settings.json"))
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
    listed = json.dumps([{"id": post["id"], "sub": post["sub"], "title": post["title"]} for post in shown])
    save(out / "demo.js", (HERE / "demo.js").read_text().replace("LISTED = []", f"LISTED = {listed}"))


def save_front(out):
    page = (HERE / "index.html").read_text().replace("{{REPO}}", REPO)
    addresses = {coin: address for coin, address in COFFEE.items() if address}
    cards = {name: url for name, url in CARDS.items() if url}
    if not addresses and not cards:
        page = re.sub(r"<!-- coffee -->.*?<!-- /coffee -->", "", page, flags=re.S)
    rows = [f'<div><dt>{coin}</dt><dd><code>{address}</code><button type="button" data-copy="{address}" hidden>Copy</button></dd></div>' for coin, address in addresses.items()]
    buttons = [f'<a class="button{" first" if i == 0 else ""}" href="{url}">{name}</a>' for i, (name, url) in enumerate(cards.items())]
    page = page.replace("{{CARDS}}", f'<div class="actions cards">{"".join(buttons)}</div>' if buttons else "")
    save(out / "index.html", page.replace("{{COFFEE}}", "\n".join(rows)))
    save_guides(out, page)
    save(out / "robots.txt", f"User-agent: *\nDisallow: /demo/\nSitemap: {SITE}/sitemap.xml\n")  # the demo's news is made up
    addresses = "".join(f"<url><loc>{SITE}{path}</loc></url>" for path in ("/", *(f"/{guide}" for guide in GUIDES), "/hn/"))  # /hn/ is made by paper.py
    save(out / "sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{addresses}</urlset>\n')
    save(out / f"{INDEXNOW_KEY}.txt", INDEXNOW_KEY)
    for name in ("fonts/Newsreader.LICENSE.txt", "fonts/Inter.LICENSE.txt", "img/icon.svg", "img/lobster-mark.svg"):
        save(out / name, (STATIC / name).read_bytes())
    for name in ("fonts/Newsreader.woff2", "fonts/Inter.woff2"):  # made by lighter_fonts.py
        save(out / name, (HERE / name).read_bytes())


def save_guides(out, front):
    """The pages of GUIDES, in the looks and under the header of the front page `front`."""
    style = re.search(r"<style>.*?</style>", front, re.S).group()
    header = re.search(r"<header>.*?</header>", front, re.S).group().replace('href="#', 'href="/#')
    for address, source in GUIDES.items():
        page = (HERE / source).read_text().replace("{{STYLE}}", style).replace("{{HEADER}}", header).replace("{{REPO}}", REPO)
        save(out / address / "index.html", page)


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def chromium(url, *options):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        return subprocess.run([
            CHROMIUM, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--force-prefers-reduced-motion",
            "--virtual-time-budget=6000", f"--user-data-dir={profile}", *options, url], capture_output=True, timeout=60, check=True).stdout.decode()


def take_pictures(out):
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_QuietHandler, directory=out))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}"
    shots = out / "shots"
    shots.mkdir(exist_ok=True)

    def take(name, path, size, dark):
        chromium(address + path, "--force-device-scale-factor=1.5", f"--window-size={size}", f"--screenshot={shots / name}{'-dark' if dark else ''}.png",
                 *(["--blink-settings=preferredColorScheme=0"] if dark else []))

    jobs = [threading.Thread(target=take, args=(*picture, dark)) for picture in PAGE_PICTURES for dark in (False, True)]
    for job in jobs:
        job.start()
    for job in jobs:
        job.join()
    save_lighter_pictures(shots, address)
    server.shutdown()


def save_lighter_pictures(shots, address):
    """The page's own copies, as WebP in every width it asks for."""
    page = shots / "lighter.html"
    wanted = {name + look: widths for name, widths in PICTURE_WIDTHS.items() for look in ("", "-dark")}
    images = "".join(f'<img src="{name}.png" alt="{name}" data-widths="{" ".join(map(str, widths))}">' for name, widths in wanted.items())
    page.write_text(LIGHTER.replace("IMAGES", images))
    made = json.loads(re.search(r"<pre>(.*?)</pre>", chromium(f"{address}/shots/lighter.html", "--dump-dom"), re.S).group(1))
    page.unlink()
    for name, content in made.items():
        save(shots / f"{name}.webp", base64.b64decode(content))
    for name in wanted:
        if name.removesuffix("-dark") not in README_PICTURES:
            (shots / f"{name}.png").unlink()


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
