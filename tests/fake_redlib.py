"""A redlib server with made-up posts, in redlib's own markup.

    python -m tests.fake_redlib 8081     # then run Langosta with REDLIB_URL=http://127.0.0.1:8081
"""
import html
import re
import sys
import threading
import time
import urllib.parse
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

def _frame(code):
    return b"\x21\xf9\x04\x00\x0a\x00\x00\x00" + b"\x2c" + bytes(4) + b"\x01\x00\x01\x00\x00" + b"\x02\x02" + bytes((code, 1)) + b"\x00"


GIF_STILL = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\xbf\x33\x1f\x1c\x1c\x1e" + _frame(0x44)
GIF = GIF_STILL + _frame(0x4c) * 9000 + b"\x3b"
PICTURE = b'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="400"><rect width="640" height="400" fill="#7aa5a0"/></svg>'
VIDEO = bytes(range(256)) * 40


@dataclass
class Comment:
    body: str
    score: int | None = 10  # None while Reddit hides it
    author: str = "reader"
    replies: list = field(default_factory=list)
    age: str = "1h ago"
    official: bool = False  # written as a moderator


@dataclass
class Post:
    id: str
    sub: str
    title: str
    comments_n: int = 50
    hours: float = 2.0
    link: str = ""
    image: str = ""
    video: str = ""
    gallery: tuple = ()
    body: str = ""
    flair: str = ""
    score: int = 100
    nsfw: bool = False
    author: str = "writer"
    comments: list = field(default_factory=lambda: [
        Comment("<p>The first answer, with a <a href='/r/books/comments/other1/x/'>link</a>.</p>", 90, replies=[Comment("<p>A reply.</p>", 12)]),
        Comment("<p>A second answer that says something else.</p>", 40)])

    @property
    def path(self):
        return f"/r/{self.sub}/comments/{self.id}/made_up/"

    @property
    def created(self):
        made = time.gmtime(time.time() - self.hours * 3600)
        return f'<span class="created" title="{time.strftime("%b %d %Y, %H:%M:%S UTC", made)}">{self.hours:.0f}h ago</span>'


def short(number):
    return f"{number / 1000:.1f}k" if number >= 1000 else str(number)


def _media(post, size=""):
    if post.video.startswith("/vid/") and not size:
        clip = post.video.split("/")[2]
        return f"""<video class="post_media_video" width="640" height="360" poster="/preview/{post.id}.svg" preload="none" controls>
            <source src="/hls/{clip}/HLSPlaylist.m3u8?a=1&amp;v=1" type="application/vnd.apple.mpegurl" />
            <source src="{post.video}" type="video/mp4" /></video>"""
    if post.video:
        return f'<video class="post_media_video{size}" src="{post.video}" poster="/preview/{post.id}.svg" controls></video>'
    if post.image.endswith(".gif") and size:  # only a listing has the light video
        light = f"/preview{post.image.replace('/img/', '/pre/')}"
        return f"""<video class="post_media_video{size} post_media_gif" src="{light}?format=mp4&#38;s=x" width="640" height="360"
            poster="{light}?format=png8&#38;s=y" autoplay muted loop playsinline><a href={light}?format=mp4&#38;s=x>GIF</a></video>"""
    if post.image:
        return f'<a href="{post.image}" class="post_media_image{size}"><img loading="lazy" src="{post.image}"/></a>'
    return ""


def _header(post):
    return f"""<p class="post_header"><a class="post_subreddit" href="/r/{post.sub}">r/{post.sub}</a>
        <a class="post_author " href="/u/{html.escape(post.author)}">u/{html.escape(post.author)}</a> {post.created}</p>"""


def _flair(post):
    return f'<a href="/r/{post.sub}/search" class="post_flair"><span>{html.escape(post.flair)}</span></a>' if post.flair else ""


def _small_media(post):
    """A post's own media in the compact layout: a small picture with a label."""
    kind = "video" if post.video else "gif" if post.image.endswith(".gif") else "image" if post.image else "gallery" if post.gallery else ""
    if not kind:
        return ""
    picture = f"/preview/external-pre/{post.id}.svg" if post.video else f"/preview/pre/{(post.image or post.gallery[0]).rsplit('/', 1)[1]}"
    return f"""<a class="post_thumbnail" href="{post.path}" rel="nofollow"><div style="max-width:140px;max-height:78px;">
        <img width="100%" height="100%" loading="lazy" alt="Thumbnail" src="{picture}?width=140&#38;height=78&#38;s=x"/></div><span>{kind}</span></a>"""


MARK = '<meta name="apple-mobile-web-app-title" content="Redlib">'


def listing_page(posts, compact=True):
    rows = []
    for post in posts:
        host = re.sub(r"https?://(www\.)?([^/]+).*", r"\2", post.link)
        thumbnail = f'<a class="post_thumbnail no_thumbnail" href="{html.escape(post.link)}" rel="nofollow"><span>{host}</span></a>' if post.link else ""
        rows.append(f"""<div class="post" id="{post.id}">{_header(post)}
            <h2 class="post_title">{_flair(post)}<a href="{post.path}">{html.escape(post.title)}</a>
            {'<small class="nsfw">NSFW</small>' if post.nsfw else ''}</h2>
            {_small_media(post) if compact else _media(post, ' short')}{thumbnail}
            <div class="post_score" title="{post.score}">{short(post.score)}<span class="label"> Upvotes</span></div>
            <div class="post_body post_preview">{post.body}</div>
            <div class="post_footer"><a href="{post.path}" class="post_comments" title="{post.comments_n} comments">{short(post.comments_n)} comments</a></div>
            </div><hr class="sep" />""")
    return "<main>" + "\n".join(rows) + "<footer></footer></main>"


def _comment(post, comment, number):
    replies = "".join(_comment(post, reply, f"{number}r{i}") for i, reply in enumerate(comment.replies))
    return f"""<div id="{number}" class="comment"><div class="comment_left"><p class="comment_score" title="{"Hidden" if comment.score is None else comment.score}">{"•" if comment.score is None else short(comment.score)}</p></div>
        <details class="comment_right" open><summary class="comment_data"><a class="comment_author {"moderator " if comment.official else ""}" href="/user/{comment.author}">u/{html.escape(comment.author)}</a>
        <a class="created" title="x">{comment.age}</a></summary><div class="comment_body "><div class="md">{comment.body}</div></div>
        <blockquote class="replies">{replies}</blockquote></details></div>"""


def _gallery(post):
    figures = "".join(f'<figure><a href="{picture}"><img src="{picture}"/></a></figure>' for picture in post.gallery)
    return f'<div class="gallery">{figures}</div>' if figures else ""


def post_page(post):
    link = f'<a id="post_url" href="{html.escape(post.link)}" rel="nofollow">{html.escape(post.link)}</a>' if post.link else ""
    comments = "".join(f'<div class="thread">{_comment(post, c, f"{post.id}c{i}")}</div>' for i, c in enumerate(post.comments))
    return f"""<title>{html.escape(post.title)} - r/{post.sub}</title><div class="post highlighted">{_header(post)}
        <h1 class="post_title">{_flair(post)} {html.escape(post.title)}</h1>{link}{_media(post)}{_gallery(post)}
        <div class="post_body"><div class="md">{post.body}</div></div>
        <div class="post_score" title="{post.score}">{short(post.score)}<span class="label"> Upvotes</span></div></div>
        <p id="comment_count">{short(post.comments_n)} comments <span id="sorted_by">sorted by </span></p>
        <div id="comments">{comments}</div>"""


def made_up_posts():
    """A day of posts for the starter topics: news in two subs, pictures, a video, text."""
    posts = [
        Post("bridge1", "news", "Harbor bridge reopens to walkers after nine years of repairs", 900, 3, link="https://example.com/harbor-bridge"),
        Post("bridge2", "worldnews", "Harbor bridge finally reopens after nine years of repairs", 640, 4, link="https://example.org/bridge-opens"),
        Post("picture1", "dataisbeautiful", "Every lighthouse on the coast, by the color of its light", 420, 5, image="/img/lighthouses.svg", flair="OC"),
        Post("video1", "space", "A slow pass over the south pole of the moon", 210, 6, video="/packaged/moon/muxed-medium.mp4"),
        Post("clip1", "space", "Four minutes of a rocket landing, with sound", 190, 5, video="/vid/landing/CMAF/720.mp4"),
        Post("text1", "selfhosted", "What do you run at home that you would miss most?", 380, 2, body="<p>Mine is the calendar. The whole family uses it.</p>"),
        Post("text2", "books", "A novel that is better the second time", 160, 7, body="<p>Which one, and what did you miss at first?</p>"),
    ]
    titles = {
        "technology": "A phone that is repaired with one screwdriver",
        "programming": "Deleting ten thousand lines made our build four times faster",
        "linux": "Kernel release brings quiet fans to older laptops",
        "science": "Bats learn dialects from neighbors, field recordings show",
        "askscience": "Why does warm bread smell stronger than cold bread?",
        "geopolitics": "Three small islands sign a shared fishing treaty",
        "Economics": "Night trains earn money again on six routes",
        "stocks": "Umbrella maker beats forecasts in a dry quarter",
        "movies": "The best closing scenes without a single word",
        "history": "How tide tables were computed before electricity",
    }
    posts += [Post(f"{sub.lower()[:7]}1", sub, title, 240 + 20 * n, 2 + n / 2) for n, (sub, title) in enumerate(titles.items())]
    # Quiet posts in every sub, so the busy ones stand out.
    for post in list(posts):
        posts += [Post(f"{post.id}q{k}", post.sub, f"Weekly corner {k} of r/{post.sub}", 20 + k, 9 + k) for k in range(3)]
    return posts


def popular_posts():
    return [Post(f"pop{n}", sub, title, 2000 - n, 5, score=30000 - n) for n, (sub, title) in enumerate((
        ("aww", "The neighbor's goat has learned to open the gate"), ("gardening", "First tomatoes of a very late summer"),
        ("cooking", "Rice, three ways, one pot"), ("hiking", "Above the clouds at six in the morning")))]



def listed_before(app, like, name, how):
    """Give the app a post of two days ago that its reader opened or skipped, from the sub of the listed post `like`."""
    when = time.strftime("%b %d %Y, %H:%M:%S UTC", time.gmtime(time.time() - 2 * 86400))
    app.store.save_shown([("culture", dict(app.library.listed(like), id=name, title=name, when=when))])
    app.store.mark(name, how)


class FakeRedlib:
    """The server, on a free port. Tests change `posts`, `popular` and `errors` (path: (status, title))."""

    def __init__(self, posts=None, popular=None, port=0):
        self.posts = made_up_posts() if posts is None else posts
        self.popular = popular_posts() if popular is None else popular
        self.elsewhere = []  # posts only a search finds
        self.errors = {}
        self.broken_asked = 0  # /img/broken.gif loads once, for its still
        self.asked = []
        handler = type("FakeHandler", (_Handler,), {"fake": self})
        self.server = ThreadingHTTPServer(("127.0.0.1", port), handler)
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def start(self):
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()
        return self

    def stop(self):
        self.server.shutdown()
        self.server.server_close()

    def answer(self, path, cookie):
        """(status, body, content type) for a path."""
        for start, (status, title) in self.errors.items():
            if path.startswith(start):
                return status, f"<title>{title}</title>", "text/html"
        compact = "layout=compact" in cookie
        if path.startswith("/r/popular"):
            return 200, listing_page(self.popular, compact), "text/html"
        comments = re.match(r"(?:/r/\w+)?/comments/(\w+)", path)
        if comments:
            post = next((p for p in self.posts + self.popular + self.elsewhere if p.id == comments.group(1)), None)
            if post is None:
                return 404, "<title>Error: Reddit error 404 &#34;null&#34;</title>", "text/html"
            if post.nsfw and "show_nsfw=on" not in cookie:
                return 403, "<title>NSFW content gated</title>", "text/html"
            return 200, post_page(post), "text/html"
        if path.startswith("/search?"):
            page = re.search(r'url:"([^"]+)"', urllib.parse.unquote_plus(path)).group(1)
            return 200, listing_page([p for p in self.elsewhere + self.posts if page in p.link], compact), "text/html"
        subs = re.match(r"/r/([\w+]+)", path)
        if subs:
            wanted = subs.group(1).lower().split("+")
            return 200, listing_page([p for p in self.posts if p.sub.lower() in wanted], compact), "text/html"
        if "format=mp4" in path:
            return 200, VIDEO, "video/mp4"
        if path.split("?")[0].endswith("gone.gif"):
            return 404, "nothing", "text/plain"
        if path == "/img/broken.gif":
            self.broken_asked += 1
            return (200, GIF, "image/gif") if self.broken_asked == 1 else (502, "nothing", "text/plain")
        if path.split("?")[0].endswith(".gif") and "format=" not in path:
            return 200, GIF, "image/gif"
        if path.startswith(("/img/", "/preview/")):
            return 200, PICTURE, "image/svg+xml"
        if path.startswith("/packaged/expired/"):
            return 403, "Forbidden", "text/plain"
        if path.startswith(("/packaged/", "/packaged-external/", "/vid/")):
            return 200, VIDEO, "video/mp4"
        return 404, "nothing", "text/plain"


class _Handler(BaseHTTPRequestHandler):
    fake = None

    def do_GET(self):
        self.fake.asked.append(self.path)
        status, body, kind = self.fake.answer(self.path, self.headers.get("Cookie") or "")
        if kind == "text/html":
            body = MARK + body  # every page of a real Redlib carries it, errors too
        body = body.encode() if isinstance(body, str) else body
        extra = {}
        wanted = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range") or "")
        if wanted and status == 200:
            first, last = int(wanted.group(1)), int(wanted.group(2) or len(body) - 1)
            extra["Content-Range"] = f"bytes {first}-{last}/{len(body)}"
            status, body = 206, body[first:last + 1]
        self.send_response(status)
        for name, value in {"Content-Type": kind, "Content-Length": len(body), **extra}.items():
            self.send_header(name, str(value))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    fake = FakeRedlib(port=int(sys.argv[1]) if len(sys.argv) > 1 else 8081)
    print(f"made-up Reddit at {fake.url}")
    fake.server.serve_forever()
