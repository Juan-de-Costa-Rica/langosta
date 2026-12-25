"""The Hacker News paper: `python -m website.paper OUT` makes one day's paper as a folder of plain files.

It is the app itself, run once on the stories of the last day and a half, for people who have not
installed anything. Hacker News stands in for Reddit: its stories are served as a redlib would, so the
list and the pages are drawn by the same code. `paper.js` stands in for the server afterwards.
Articles are linked, never copied: their text belongs to the sites.
"""
import dataclasses
import email.utils
import html
import json
import re
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from langosta import ranking
from langosta.app import App
from langosta.config import Config
from langosta.pages import STATIC
from langosta.server import make_server
from langosta.settings import Settings, Topic
from tests.fake_redlib import Comment, FakeRedlib, Post

from .build import SITE, save

HERE = Path(__file__).parent
BASE = "/hn"
NAME = "The HN Paper"
ABOUT = "Today's Hacker News on one list that ends: the stories people talked about most, with their comments. No account, no endless scroll. A new one every morning."
SEARCH = "https://hn.algolia.com/api/v1/search_by_date?"
ITEM = "https://hn.algolia.com/api/v1/items/"
RANKED = "https://hacker-news.firebaseio.com/v0/item/{}.json"  # only this one gives the answers in the site's own order
HOURS = 24
FADE_HOURS = 72  # a paper is of a whole day, so this morning's stories do not beat last night's by much
MIN_COMMENTS = 10
MIN_STORIES = 8  # with fewer, something is wrong with the source, and yesterday's paper stays
MAX_ANSWERS = 40
MAX_COMMENTS = 250  # a page
MAX_DEPTH = 7
PAUSE = 5  # seconds before asking again
OWN_PATH = re.compile(r"""(?<=["'`(])/(?=(?:posts|assets|settings|subs|session|list\.json)\b)|(?<=href: ")/(?=")""")
SETTINGS = Settings(
    topics=(Topic("stories", "Stories", "#c2410c", ("HackerNews",), 11), Topic("ask", "Ask and tell", "#2563eb", ("AskHN",), 4),
            Topic("show", "Show HN", "#16a34a", ("ShowHN",), 4)),
    per_sub=20, popular=0, bar="loose", mix="mine", own_order=True)
# What the app says about Reddit, and what the paper says instead.
WORDS = {
    "js/post-card.js": {
        "`u/${post.author} · ${post.age}": "`${post.author} · ${post.age}",
        " toComments),": " el(\"a\", { class: \"on-hn\", href: `https://news.ycombinator.com/item?id=${post.id}`, target: \"_blank\", rel: \"noopener\" }, \"On Hacker News ↗\"), toComments),"},
    "js/list.js": {"const next = data.frees ? `The next place frees up in ${until(data.frees)}.` : \"Places fill as posts that stand out come in.\";":
                   "const next = \"The next paper comes tomorrow morning.\";"},
    "js/list-row.js": {"undo, post.popular ? \"\" : mute);": "undo);"},
    "js/story-comments.js": {"`r/${sub}, ${total": "`${sub}, ${total"},
}
STYLE = """
/* The paper: it has no settings, and its stories are all from one site. */
.cog, .apart-btn, .chip, .modes { display: none !important; }
.on-hn { font-size: 13px; }
.paper-foot { max-width: 720px; margin: 8px auto 48px; padding: 0 20px; text-align: center; color: var(--muted); font-size: 14px; line-height: 1.6; }
.paper-foot a { color: var(--accent); }
"""


def ask(url, tries=3):
    """The JSON at `url`; {} for the null that Hacker News says of an item it no longer has."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "langosta-paper"}), timeout=30) as response:
            return json.load(response) or {}
    except OSError:
        if tries == 1:
            raise
        time.sleep(PAUSE)
        return ask(url, tries - 1)


def stories(now):
    """The stories people talked about, as posts of three subs."""
    query = {"tags": "story", "numericFilters": f"created_at_i>{int(now - HOURS * 3600)},num_comments>={MIN_COMMENTS}", "hitsPerPage": 500}
    return [_as_post(hit, now) for hit in ask(SEARCH + urllib.parse.urlencode(query))["hits"]]


def _as_post(hit, now):
    sub = "ShowHN" if "show_hn" in hit["_tags"] else "AskHN" if "ask_hn" in hit["_tags"] else "HackerNews"
    title = re.sub(r"^Show HN:\s*", "", hit["title"]) if sub == "ShowHN" else hit["title"]
    return Post(
        id=hit["objectID"], sub=sub, title=title, comments_n=hit["num_comments"], hours=(now - hit["created_at_i"]) / 3600,
        link=hit.get("url") or "", body=_paragraphs(hit.get("story_text")), score=hit.get("points") or 0, author=hit.get("author") or "someone", comments=[])


def _paragraphs(text):
    return f"<p>{text}</p>" if text else ""


def answers(story_id):
    """The comments of a story, best first as Hacker News ranks them; none when it is gone by now."""
    try:
        ranked = {number: place for place, number in enumerate(ask(RANKED.format(story_id)).get("kids") or [])}
        found = ask(ITEM + story_id).get("children") or []
    except OSError as error:
        print(f"no comments for {story_id}: {error}")
        return []
    found.sort(key=lambda item: ranked.get(item["id"], len(ranked)))
    room = [MAX_COMMENTS]
    return _comments(found[:MAX_ANSWERS], room, 1)


def _comments(items, room, depth):
    made = []
    for item in items:
        if not item.get("text") or room[0] <= 0:
            continue
        room[0] -= 1
        replies = _comments(item.get("children") or [], room, depth + 1) if depth < MAX_DEPTH else []
        made.append(Comment(_paragraphs(item["text"]), None, item.get("author") or "someone", replies, age=""))  # the page is read for a day, so "2h ago" would lie
    return made


class HackerNews(FakeRedlib):
    """Serves the stories as a redlib would, each with its comments once somebody opens it."""

    def answer(self, path, cookie):
        opened = re.match(r"(?:/r/\w+)?/comments/(\w+)", path)
        if opened:
            post = next((post for post in self.posts if post.id == opened.group(1)), None)
            if post and not post.comments:
                post.comments = answers(post.id)
        return super().answer(path, cookie)


def in_place(text):
    """`text` of the app itself with every address moved under /hn/."""
    return OWN_PATH.sub(BASE + "/", text)


def renamed(blob):
    """The list's data; the app calls its best story "For you", but a paper is for everybody."""
    data = json.loads(blob)
    for post in data.get("posts", ()):
        for reason in ("why", "top_why"):
            if post.get(reason, "").startswith("For you"):
                post[reason] = post[reason].replace("For you", "Most talked about", 1)
    return json.dumps(data)


def page_in_place(page):
    """The same for a page, without a touch on the stories and comments in its data block."""
    before, start, rest = page.partition('<script id="data" type="application/json">')
    blob, end, after = rest.partition("</script>")
    return in_place(before) + start + renamed(blob).replace("<", "\\u003c") + end + in_place(after)


def reworded(name, text):
    for old, new in WORDS.get(name, {}).items():
        if old not in text:
            raise ValueError(f"{name} no longer says {old!r}")
        text = text.replace(old, new)
    return text


def head_of(day, is_list):
    """What the pages tell search engines and feed readers. Only the list is ours to be found."""
    if not is_list:
        return '<meta name="robots" content="noindex">'
    return f"""<meta name="description" content="{html.escape(ABOUT)}">
<link rel="canonical" href="{SITE}{BASE}/">
<link rel="alternate" type="application/rss+xml" title="{NAME}" href="{BASE}/feed.xml">
<meta property="og:title" content="{NAME}, {day}">
<meta property="og:description" content="{html.escape(ABOUT)}">
<meta property="og:url" content="{SITE}{BASE}/">
<meta property="og:image" content="{SITE}/trailer/share.jpg">"""


def feed(shown, now):
    """An RSS feed with one entry a day, the whole paper, so it does not flood a reader."""
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    rows = "".join(f'<li><a href="{SITE}{BASE}/posts/{post["id"]}/">{html.escape(post["title"])}</a> ({post["comments_n"]} comments)</li>' for post in shown)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>{NAME}</title><link>{SITE}{BASE}/</link><description>{html.escape(ABOUT)}</description>
<item><title>{NAME}, {time.strftime("%A, %B %-d", time.gmtime(now))}</title><link>{SITE}{BASE}/</link><guid isPermaLink="false">hn-paper-{day}</guid>
<pubDate>{email.utils.formatdate(now)}</pubDate><description>{html.escape(f"<ol>{rows}</ol>")}</description></item></channel></rss>
"""


def save_paper(out, posts, now):
    if len(posts) < MIN_STORIES:
        raise SystemExit(f"only {len(posts)} stories to choose from, no paper today")
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    source = HackerNews(posts, []).start()
    with tempfile.TemporaryDirectory() as folder, mock.patch.object(ranking, "FADE_HOURS", FADE_HOURS):
        app = App(Config(redlib_url=source.url, data_dir=folder, name=NAME))
        app.redlib.pause = 0
        app.store.change_settings(lambda settings: dataclasses.replace(settings, **{field.name: getattr(SETTINGS, field.name) for field in dataclasses.fields(SETTINGS)}))
        for post in posts:
            if post.link:
                app.store.save_article(post.link, {"error": "not an article"})  # nobody fetches it, and the page links to it
        app.refresher.refresh()
        shown = app.feed.current().posts
        if len(shown) < MIN_STORIES:
            raise SystemExit(f"only {len(shown)} stories, no paper today")
        told = [other for post in shown for other in app.feed.story_of(post["id"])]
        pages = {post["id"]: post for post in shown + told}.values()
        server = make_server(app, ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()

        def get(path):
            with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}{path}", timeout=60) as response:
                return response.read().decode().replace('"bot": true', '"bot": false')  # Reddit's bots end so; here it is a person's name

        def save_page(path):
            page = page_in_place(get(path)).replace('<script type="module"', f'<script src="{BASE}/paper.js?v={day}"></script>\n<script type="module"')
            page = page.replace("</head>", head_of(day, path == "/") + "\n</head>")
            save(out / path.strip("/") / "index.html", page)
            return page

        save(out / "list.json", renamed(get("/list.json")))
        assets = re.search(rf"{BASE}(/assets/\w+)/", save_page("/")).group(1)
        for post in pages:
            save_page(f"/posts/{post['id']}")
            for part in ("comments", *(["article"] if post.get("link") else [])):
                save(out / f"posts/{post['id']}/{part}.json", get(f"/posts/{post['id']}/{part}.json"))
        server.shutdown()
        source.stop()
    for file in (file for file in STATIC.rglob("*") if file.is_file()):
        name = file.relative_to(STATIC)
        ours = file.suffix in (".js", ".css") and "vendor" not in file.parts
        save(out / assets.strip("/") / name, in_place(reworded(str(name), file.read_text())) if ours else file.read_bytes())
    styles = out / assets.strip("/") / "css/base.css"
    styles.write_text(styles.read_text() + STYLE)
    save(out / "feed.xml", feed(shown, now))
    listed = json.dumps([{"id": post["id"], "title": post["title"]} for post in shown])
    save(out / "paper.js", (HERE / "paper.js").read_text().replace("LISTED = []", f"LISTED = {listed}").replace('DAY = ""', f'DAY = "{day}"'))
    return len(shown)


def main(out):
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty")
    now = time.time()
    print(f"{save_paper(out, stories(now), now)} stories in {out}")


if __name__ == "__main__":
    main(sys.argv[1])
