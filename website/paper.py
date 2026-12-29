"""The Hacker News paper: `python -m website.paper OUT` makes one day's paper as a folder of plain files.

It is the app itself, run once on the stories of the last day and a half, for people who have not
installed anything. Hacker News stands in for Reddit: its stories are served as a redlib would, so the
list and the pages are drawn by the same code. `paper.js` stands in for the server afterwards.
Of a linked article it shows the picture and the start, and the site's own page after a click where the
site allows that: `paper_articles.py`. The web host keeps each day's list, and a new paper links to the
ones it finds there.
"""
import dataclasses
import email.utils
import hashlib
import html
import json
import re
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from langosta import feed as app_feed
from langosta import parse, ranking
from langosta.app import App
from langosta.config import Config
from langosta.pages import FEED_LINK, STATIC, VERSION
from langosta.server import make_server
from langosta.settings import Settings, Topic
from tests.fake_redlib import Comment, FakeRedlib, Post

from . import paper_articles
from .build import SITE, save

HERE = Path(__file__).parent
BASE = "/hn"
NAME = "The HN Paper"
ABOUT = "A daily Hacker News digest: the most discussed stories of the day, with their comments, on one list that ends. No account. New every morning."
SEARCH = "https://hn.algolia.com/api/v1/search_by_date?"
ITEM = "https://hn.algolia.com/api/v1/items/"
RANKED = "https://hacker-news.firebaseio.com/v0/item/{}.json"  # only this one gives the answers in the site's own order
HOURS = 24
LEAD_HOURS = 48  # so any story of the day can be the top one; in the app only a young post can
FADE_HOURS = 72  # a paper is of a whole day, so this morning's stories do not beat last night's by much
MIN_COMMENTS = 10
MIN_STORIES = 8  # with fewer, something is wrong with the source, and yesterday's paper stays
MAX_ANSWERS = 40
MAX_COMMENTS = 250  # a page
MAX_DEPTH = 7
PAUSE = 5  # seconds before asking again
EARLIER_DAYS = 7  # linked at the end of a paper
LOOK_BACK = 30  # days asked for, so that days without a paper do not shorten the list
FONTS = {f"fonts/{name}.var.woff2": HERE / f"fonts/paper/{name}.woff2" for name in ("Inter", "Newsreader")}  # made by lighter_fonts.py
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
    "js/list.js": {"mastMark(), data.name)));": "mastMark(), data.name)), el(\"p\", { class: \"paper-says\" }, \"The last day on Hacker News, by comments, not points. New every morning.\"));",
                   "const next = data.frees ? `The next place frees up in ${until(data.frees)}.` : \"Places fill as posts that stand out come in.\";":
                   "const next = \"\";",  # the foot of the paper says it, and asks for the coffee
                   "the end of Reddit.": "the end of Hacker News.",
                   "isAskingDay(data.today) ?": "false ?"},
    "js/list-row.js": {"\"r/\" + sub": "sub"},
    "js/source-content.js": {" && !/(^|\\.)reddit\\.com|redd\\.it/.test(url)": "", "`r/${post.sub} · text`": "\"text\""},
    "js/source-switch.js": {": posts[0].sub;": ": \"\";", "\"r/\" + sub": "sub"},
    "js/story-comments.js": {"`r/${sub}, ${commentsSaid(total)": "`${sub}, ${commentsSaid(total)"},
}
STYLE = """
/* The paper: it has no settings, and its stories are all from one site. */
.cog, .chip, .modes { display: none !important; }
.ar .ar-img { width: auto; max-width: 100%; max-height: min(70vh, 560px); object-fit: contain !important; }
.on-hn { font-size: 13px; }
.paper-says { margin: var(--sp-2) 0 0; color: var(--muted); font-size: var(--fs-ui); line-height: 1.5; }
.pp-facts:first-child { white-space: nowrap; }  /* a story's age and count stay on one line */
.paper-foot { max-width: 940px; margin: 0 auto; padding: 0 var(--sp-4) var(--sp-7); font-size: var(--fs-ui); line-height: 1.5; }
.paper-foot > div { padding-top: var(--sp-5); border-top: 3px double var(--ink); }
.paper-foot h2 { margin: 0 0 var(--sp-2); font: 700 1.5rem/1.2 var(--serif); letter-spacing: -.01em; }
.paper-foot p { max-width: 60ch; margin: 0 0 var(--sp-3); }
.paper-foot .small { margin-top: var(--sp-5); color: var(--muted); font-size: var(--fs-meta); }
.paper-foot a { color: var(--accent); font-weight: 600; }
.plain { max-width: 720px; margin: 0 auto; padding: 16px 20px; line-height: 1.5; }
.plain a { color: var(--accent); }
.plain li { margin: 0 0 12px; }
"""


def own_version():
    """The name of the folder with the scripts and styles. Browsers keep those for a week, so what the paper changes in them must change it."""
    changes = hashlib.sha256(json.dumps([VERSION, WORDS, STYLE]).encode())
    for font in FONTS.values():
        changes.update(font.read_bytes())
    return changes.hexdigest()[:10]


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


def is_there(address):
    """Whether the live site has a page at `address`; raises OSError when the site gives no clear answer."""
    try:
        with urllib.request.urlopen(urllib.request.Request(address, method="HEAD", headers={"User-Agent": "langosta-paper"}), timeout=20) as response:
            return response.url == address
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return False
        raise


def earlier_days(now):
    """The times of up to EARLIER_DAYS days before `now` whose list is on the live site, newest first."""
    found = []
    for back in range(1, LOOK_BACK + 1):
        then = now - back * 86400
        try:
            if is_there(f"{SITE}{BASE}/{day_of(then)}/"):
                found.append(then)
        except OSError as error:
            print(f"no more earlier days: {error}")  # a paper with fewer links is better than a late one
            break
        if len(found) == EARLIER_DAYS:
            break
    return found


def day_links(days):
    """The line that leads to earlier days, or nothing when there are none."""
    links = " · ".join(f'<a href="{BASE}/{day_of(then)}/">{time.strftime("%B %-d", time.gmtime(then))}</a>' for then in days)
    return f"<p>Earlier days: {links}</p>" if links else ""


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
    """The data of a list or a story's page. The app calls its best story "For you", but a paper is for everybody,
    a paper's stories do not count down to leaving, and a row needs only the small picture."""
    data = json.loads(blob)
    for post in data.get("posts", ()):
        post["pic"] = (post.get("pic") or "").replace("/large.webp", "/small.webp")
    for post in (*data.get("posts", ()), data.get("post") or {}):
        post.pop("leaves", None)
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


def day_of(now):
    return time.strftime("%Y-%m-%d", time.gmtime(now))


def long_date(now):
    return time.strftime("%A, %B %-d, %Y", time.gmtime(now))


def plain_list(posts, now, address, earlier):
    """The day's list for a reader without scripts; `address` gives where a story's title leads, `earlier` is the line of day_links."""
    rows = "".join(f"""<li><a href="{html.escape(address(post))}">{html.escape(post["title"])}</a><br>
<small>{html.escape(site_of(post))}, {post["comments_n"]} comments</small></li>\n""" for post in posts)
    return f"""<main class="plain">
<h1>{NAME}, {long_date(now)}</h1>
<p>{html.escape(ABOUT)}</p>
<ol>
{rows}</ol>
{earlier}
<p><a href="/">Langosta</a> does the same for Reddit, on your own computer. Not connected to Hacker News or Y Combinator.</p>
</main>"""


def plain_story(post):
    """What a story's page says without scripts, which the app needs to draw it."""
    link = f'<p><a href="{html.escape(post["link"])}">The article, on {html.escape(site_of(post))}</a></p>' if post.get("link") else ""
    return f"""<main class="plain">
<h1>{html.escape(post["title"])}</h1>
{link}<p><a href="{on_hn(post)}">{post["comments_n"]} comments on Hacker News</a></p>
<p><a href="{BASE}/">{NAME}</a></p>
</main>"""


def site_of(post):
    return urllib.parse.urlsplit(post.get("link") or "").netloc.removeprefix("www.") or "Hacker News"


def on_hn(post):
    return f"https://news.ycombinator.com/item?id={post['id']}"


def day_page(posts, now, earlier):
    """One day's list, kept after the paper moves on. It needs no file of the paper, which changes daily."""
    day = day_of(now)
    title = f"Hacker News on {long_date(now)}: the most discussed stories"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{title}, with their number of comments.">
<link rel="canonical" href="{SITE}{BASE}/{day}/">
<style>:root {{ color-scheme: light dark; }} body {{ max-width: 720px; margin: 0 auto; padding: 16px 20px; font: 16px/1.5 system-ui, sans-serif; }} li {{ margin: 0 0 12px; }}</style>
</head>
<body>
<p><a href="{BASE}/">Today's paper</a></p>
{plain_list(posts, now, on_hn, earlier)}
</body>
</html>
"""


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
    day = day_of(now)
    rows = "".join(f'<li><a href="{SITE}{BASE}/posts/{post["id"]}/">{html.escape(post["title"])}</a> ({post["comments_n"]} comments)</li>' for post in shown)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>{NAME}</title><link>{SITE}{BASE}/</link><description>{html.escape(ABOUT)}</description>
<item><title>{NAME}, {time.strftime("%A, %B %-d", time.gmtime(now))}</title><link>{SITE}{BASE}/{day}/</link><guid isPermaLink="false">hn-paper-{day}</guid>
<pubDate>{email.utils.formatdate(now)}</pubDate><description>{html.escape(f"<ol>{rows}</ol>")}</description></item></channel></rss>
"""


def linked_article(post, out):
    """The start of the story's article, with its picture saved beside the story's page."""
    try:
        article = paper_articles.read(post["link"])
        if "title" in article:
            article["title"] = paper_articles.title_for(article["title"], post["title"])
        if paper_articles.save_picture(article.pop("pictures", []), out / f"posts/{post['id']}"):
            article["image"] = f"{BASE}/posts/{post['id']}/large.webp"
    except Exception as error:  # one odd page must not cost the day's paper
        print(f"no article for {post['link']}: {error!r}")
        return {"error": "its page could not be read"}
    return article


def save_paper(out, posts, now):
    if len(posts) < MIN_STORIES:
        raise SystemExit(f"only {len(posts)} stories to choose from, no paper today")
    day = day_of(now)
    earlier = day_links(earlier_days(now))
    script_version = f"{day}-{hashlib.sha256((HERE / 'paper.js').read_bytes()).hexdigest()[:6]}"
    source = HackerNews(posts, []).start()
    with tempfile.TemporaryDirectory() as folder, mock.patch.object(ranking, "FADE_HOURS", FADE_HOURS), mock.patch.object(app_feed, "LEAD_HOURS", LEAD_HOURS), \
            mock.patch.object(parse, "is_on_reddit", lambda link: False):  # to the paper Reddit is a site like others
        app = App(Config(redlib_url=source.url, data_dir=folder, name=NAME), clock=lambda: time.time())  # looked up at each call, so a test can set it
        app.redlib.pause = 0
        app.store.change_settings(lambda settings: dataclasses.replace(settings, **{field.name: getattr(SETTINGS, field.name) for field in dataclasses.fields(SETTINGS)}))
        for post in posts:
            if post.link:
                app.store.save_article(post.link, {"error": "not an article"})  # so the app fetches none; those of the list come below
        app.refresher.refresh()
        shown = app.feed.current().posts
        if len(shown) < MIN_STORIES:
            raise SystemExit(f"only {len(shown)} stories, no paper today")
        told = [other for post in shown for other in app.feed.story_of(post["id"])]
        pages = {post["id"]: post for post in shown + told}.values()
        linked = [post for post in pages if post.get("link")]
        with ThreadPoolExecutor(8) as pool:
            for post, article in zip(linked, pool.map(lambda post: linked_article(post, out), linked)):
                app.store.save_article(post["link"], article)
                print(f"{article.get('error') or 'the start' + (' and its page' if article.get('framed') else '')}{', a picture' if article.get('image') else ''}: {post['link']}")
        server = make_server(app, ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()

        def get(path):
            with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}{path}", timeout=60) as response:
                return response.read().decode().replace('"bot": true', '"bot": false')  # Reddit's bots end so; here it is a person's name

        def save_page(path, unscripted):
            page = page_in_place(get(path).replace(f"/assets/{VERSION}/", f"/assets/{own_version()}/")).replace('<script type="module"', f'<script src="{BASE}/paper.js?v={script_version}"></script>\n<script type="module"')
            page = page.replace('<script id="data"', f'<noscript>{unscripted}</noscript>\n<script id="data"', 1)
            page = page.replace(FEED_LINK, "").replace("</head>", head_of(day, path == "/") + "\n</head>")
            if path == "/":
                title = f"Hacker News daily: most discussed stories, {time.strftime('%B %-d, %Y', time.gmtime(now))} | {NAME}"
                page = re.sub("<title>.*?</title>", lambda _: f"<title>{title}</title>", page, count=1)
            save(out / path.strip("/") / "index.html", page)
            return page

        save(out / "list.json", renamed(get("/list.json")))
        assets = re.search(rf"{BASE}(/assets/\w+)/", save_page("/", plain_list(shown, now, lambda post: f"{BASE}/posts/{post['id']}/", earlier))).group(1)
        for post in pages:
            save_page(f"/posts/{post['id']}", plain_story(post))
            for part in ("comments", *(["article"] if post.get("link") else [])):
                save(out / f"posts/{post['id']}/{part}.json", get(f"/posts/{post['id']}/{part}.json"))
        server.shutdown()
        source.stop()
    for file in (file for file in STATIC.rglob("*") if file.is_file()):
        name = file.relative_to(STATIC)
        ours = file.suffix in (".js", ".css") and "vendor" not in file.parts
        save(out / assets.strip("/") / name, in_place(reworded(str(name), file.read_text())) if ours else FONTS.get(name.as_posix(), file).read_bytes())
    styles = out / assets.strip("/") / "css/base.css"
    styles.write_text(styles.read_text() + STYLE)
    save(out / "feed.xml", feed(shown, now))
    save(out / day / "index.html", day_page(shown, now, earlier))
    listed = json.dumps([{"id": post["id"], "title": post["title"]} for post in shown])
    save(out / "paper.js", (HERE / "paper.js").read_text().replace("LISTED = []", f"LISTED = {listed}").replace('DAY = ""', f'DAY = "{day}"').replace('EARLIER = ""', f"EARLIER = {json.dumps(earlier)}"))
    return len(shown)


def main(out):
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty")
    now = time.time()
    print(f"{save_paper(out, stories(now), now)} stories in {out}")


if __name__ == "__main__":
    main(sys.argv[1])
