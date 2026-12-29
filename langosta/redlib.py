"""Reddit, read through a redlib server."""
import http.client
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import parse
from .log import log
from .stories import page_key
from .web_client import HEADERS, leads_nowhere, read_text, request

# Adult posts open from their own link, and videos come with their stream.
SHOW_ADULT = "show_nsfw=on"
COMPACT = "layout=compact"  # listings with small pictures; the usual ones hold each picture in full size
CARDS = "layout=card"  # these name the light video of a GIF
PREFERENCES = f"{SHOW_ADULT}; use_hls=on"
ASKING = "X-Langosta-Asks"  # on every request to redlib, so a Langosta that gets it knows it was asked in redlib's place
PAGES = 3  # listing pages read per topic
PAUSE = 2.0  # seconds between background requests, so Reddit sees a calm reader
SUBS_PER_FEED = 50  # a longer combined feed shows little but its loudest subs
MAX_SILENCE = 2  # listings in a row without an answer, before a fetch leaves the rest for later
MAX_REFUSALS = 5  # in a row, before a fetch stops asking for each sub by itself
MAX_FAILURES = 3  # posts that did not load, with none that did in between, before it counts as trouble
SHARE_LINK = re.compile(r"/r/[A-Za-z0-9_-]+/s/[A-Za-z0-9]+")
MEDIA_PATHS = ("/img/", "/preview/", "/thumb/", "/emoji/", "/packaged/", "/packaged-external/", "/vid/", "/hls/", "/giphy/", "/static/marketplace-assets/")

# redlib names the sub when its rules are the cause: "r/x is gated and only available with a Reddit session".
CLOSED_SUB = re.compile(r"r/\w+ (is|has been) ")
ABOUT_THE_SUB = re.compile(r"r/\w+ ")  # those, and "r/x does not exist"

NO_WAY_TO_REDDIT = "Couldn't send request to Reddit"  # redlib's title when its own request got no answer

# redlib's other titles when the post or its sub is the cause, and what to tell the reader.
UNAVAILABLE = (
    ("Reddit error 404", "Reddit has no post at this address."),
    ("Reddit error 403", "Reddit does not show this post: its sub is private, for members only, or behind a warning gate."),
    ("click the button below", "Reddit has put a warning gate on this sub, so its posts do not open here."),
)


class RedditError(RuntimeError):
    """Reddit or redlib did not answer as hoped; the message is for the reader."""


class RedlibDown(RedditError):
    """Redlib itself did not answer: it is off, still starting or stuck."""


class RedlibSilent(RedlibDown):
    """Nothing answered at redlib's address."""


class Refused(RedditError):
    """Redlib answered that Reddit gave it nothing. A login may help."""


class PostUnavailable(RedditError):
    """This one post cannot be read, while Reddit itself works."""


def post_id(link):
    """The id of the post that a Reddit link or path points to, or ""."""
    link = link.strip()
    if not re.match(r"[a-z]+://", link) and not link.startswith("/"):
        link = "https://" + link
    parts = urllib.parse.urlsplit(link)
    match = re.match(r"(?:/(?:r|u|user)/[A-Za-z0-9_-]+)?/(?:comments|gallery)/([a-z0-9]+)", parts.path)
    if match:
        return match.group(1)
    match = re.fullmatch(r"/([a-z0-9]{5,10})/?", parts.path)
    # Inside comments redlib writes redd.it links as "/<id>". Such an id needs a digit: "/search" is no post.
    if match and ((parts.hostname or "").endswith("redd.it") or (not parts.hostname and re.search(r"\d", parts.path))):
        return match.group(1)
    return ""


def _is_about_the_sub(error):
    return bool(CLOSED_SUB.match(str(error))) or any(words in str(error) for words, _ in UNAVAILABLE)


def _is_redlib(page):
    """Whether Redlib wrote `page`: its pages carry its name, and its errors a title of their own."""
    return 'content="Redlib"' in page or "<title>Error: " in page


class Redlib:
    def __init__(self, url, pause=PAUSE):
        self.url = url
        self.pause = pause
        self.failed = set()  # ids of the posts that did not load since one last did
        self._last_refused = False
        self._refusals = 0  # of feeds, in a row
        self._turn = threading.Lock()

    @property
    def has_trouble(self):
        return len(self.failed) >= MAX_FAILURES

    @property
    def refuses_posts(self):
        return self.has_trouble and self._last_refused

    @property
    def _shown_url(self):
        """The address for a message, without a password that was typed into it."""
        return re.sub(r"//[^/]*@", "//", self.url)

    def _not_redlib(self, how=""):
        return RedlibDown(f"{self._shown_url} answered{how}, but it is not Redlib; check REDLIB_URL")

    def _silent(self):
        return RedlibSilent(f"redlib did not answer at {self._shown_url}; it may still be starting")

    def _posts(self, page):
        """The posts of a listing. A page with none may come from something else at that address."""
        posts = parse.listing(page)
        if not posts and not _is_redlib(page):
            raise self._not_redlib()
        return posts

    def _get(self, path, timeout=30, cookie=""):
        """A redlib page. Raises Refused with redlib's own reason, or RedlibDown."""
        try:
            with self.open(path, {"Cookie": cookie} if cookie else {}, timeout) as response:
                return read_text(response)
        except urllib.error.HTTPError as error:
            with error:
                page = read_text(error)
            if (error.headers.get("Server") or "").startswith("Langosta"):
                raise RedlibDown(f"REDLIB_URL leads to Langosta itself ({self._shown_url}); use the address of the computer Redlib runs on") from None
            if _is_redlib(page):
                title = re.search(r"<title>(?:Error: )?(.*?)</title>", page, re.S)
                reason = parse.text(title.group(1)) if title else f"redlib answered {error.code}"
                if NO_WAY_TO_REDDIT in reason:  # no login helps against that
                    raise RedditError("redlib cannot reach Reddit; your network may block it, or be offline") from None
                raise Refused(reason) from None
            if error.code in (401, 429):  # a proxy in front of redlib, which wants to be asked less
                raise RedditError(f"{self._shown_url} answered with error {error.code}") from None
            if error.code < 500:  # 500 and up: perhaps a proxy, while Redlib starts
                raise self._not_redlib(f" with error {error.code}") from None
            raise self._silent() from None
        except (OSError, http.client.HTTPException, ValueError) as error:
            raise self._silent() from error

    def _listing(self, path, adult=False):
        """(the page, its posts), for background work: one request at a time, with a pause after each."""
        cookie = f"; {SHOW_ADULT}" if adult else ""
        with self._turn:
            try:
                page = self._get(path, cookie=COMPACT + cookie)
                posts = self._posts(page)
                if any(post["gif"] for post in posts):
                    self._add_light_gifs(path, CARDS + cookie, posts)
                return page, posts
            finally:
                time.sleep(self.pause)

    def _add_light_gifs(self, path, cookie, posts):
        """Give each GIF its light video. Asked right away, redlib still has the page and does not ask Reddit again."""
        try:
            light = parse.light_gifs(self._get(path, cookie=cookie))
        except RedditError as error:
            return log("light GIFs:", error)
        for post in posts:
            if post["gif"] and post["id"] in light:
                post["light"] = light[post["id"]]

    def open(self, path, headers=None, timeout=60):
        """The open response for a redlib path; the caller closes it."""
        return urllib.request.urlopen(request(self.url + path, {ASKING: "1", **(headers or {})}), timeout=timeout)

    def hot_posts(self, settings):
        """(the hot posts of every followed sub, the subs that could not be read).

        A listing per topic, or more for a long one, keeps loud subs from drowning quiet ones.
        """
        posts, missed = {}, []
        silence, trouble = 0, None
        self._refusals = 0
        for topic in settings.topics:
            subs = [sub for sub in topic.subs if not settings.is_off(sub)]
            for start in range(0, len(subs), SUBS_PER_FEED):
                group = subs[start:start + SUBS_PER_FEED]
                if silence >= MAX_SILENCE:
                    missed += group
                    continue
                try:
                    found, unread = self._hot_group(topic.name, group, settings.adult)
                    silence = 0
                except RedditError as error:  # one topic in trouble must not keep the others old
                    log(f"{topic.name}: {error}")
                    found, unread, trouble = [], group, error
                    silence += 1
                missed += unread
                for post in found:
                    posts.setdefault(post["id"], post)
        if self._refusals and not posts:
            raise Refused("Reddit does not show your subs")
        # redlib opens its port only once it has reached Reddit, so on a network that blocks Reddit it stays silent for good.
        if isinstance(trouble, RedlibSilent) and not posts and leads_nowhere("www.reddit.com"):
            raise RedlibDown(f"redlib did not answer at {self._shown_url}, and your network has no address for www.reddit.com; "
                             "a DNS filter may block Reddit, or you are offline")
        if trouble and not posts:
            raise trouble
        if not posts and settings.active_subs:
            raise RedditError("Your subs hold no posts")
        return list(posts.values()), missed

    def _hot_group(self, name, subs, adult):
        try:
            posts = self._hot_listing(subs, adult, PAGES)
            self._refusals = 0
            return posts, []
        except Refused as error:
            # Reddit refuses combined feeds at times, while each sub still opens.
            log(f"{name}: {error}; reading its subs one by one")
            return self._one_by_one(subs, adult)

    def _hot_listing(self, subs, adult, pages):
        base = "/r/" + "+".join(subs)
        posts, query = [], ""
        for _ in range(pages):
            page, found = self._listing(base + query, adult)
            posts += found
            query = parse.next_page(page)
            if not query:
                break
        return posts

    def _one_by_one(self, subs, adult):
        posts, missed = [], []
        for sub in subs:
            if self._refusals >= MAX_REFUSALS:
                missed.append(sub)
                continue
            try:
                posts += self._hot_listing([sub], adult, pages=1)
                self._refusals = 0
            except Refused as error:
                log(f"r/{sub}: {error}")
                missed.append(sub)
                if not _is_about_the_sub(error):
                    self._refusals += 1
        return posts, missed

    def popular_posts(self, adult=False):
        return self._listing("/r/popular", adult)[1]

    def find_sub(self, name):
        """Reddit's own spelling of a sub, or "" when it has no posts to show."""
        posts = self._posts(self._get("/r/" + name, cookie=f"{COMPACT}; {SHOW_ADULT}"))
        return next((p["sub"] for p in posts if p["sub"].lower() == name.lower()), name) if posts else ""

    def thread(self, pid, calmly=False):
        """The post and its comments. Raises PostUnavailable or RedditError."""
        try:
            thread = parse.thread(self._get(f"/comments/{pid}", cookie=PREFERENCES))
        except (RedditError, ValueError) as error:
            if CLOSED_SUB.match(str(error)):
                raise PostUnavailable(f"{error}.") from None
            for words, reason in UNAVAILABLE:
                if words in str(error):
                    raise PostUnavailable(reason) from None
            if not isinstance(error, RedlibDown):  # that says nothing about Reddit, and passes
                self.failed.add(pid)
                self._last_refused = isinstance(error, Refused)
            raise error if isinstance(error, RedditError) else RedditError("redlib sent a page without a post") from error
        finally:
            if calmly:
                time.sleep(self.pause)
        self.failed.clear()
        return thread

    def other_discussions(self, post, min_comments):
        """Posts of the same page in any sub, busiest first."""
        page = page_key(post["link"])
        query = urllib.parse.urlencode({"q": f'url:"{page}"', "sort": "comments", "t": "week"})
        found = [dict(other, extra=True) for other in self._listing("/search?" + query)[1]
                 if other["id"] != post["id"] and page_key(other["link"]) == page
                 and other["comments_n"] >= min_comments and not other["nsfw"]]
        return sorted(found, key=lambda p: -p["comments_n"])


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def resolve_share_link(path):
    """The id of the post behind a /r/<sub>/s/<code> link, which only Reddit knows, or ""."""
    url = "https://www.reddit.com" + SHARE_LINK.search(path).group(0)
    try:
        urllib.request.build_opener(_NoRedirect()).open(urllib.request.Request(url, headers=HEADERS), timeout=15).close()
    except urllib.error.HTTPError as answer:
        return post_id(answer.headers.get("Location") or "") if 300 <= answer.code < 400 else ""
    except OSError:
        pass
    return ""
