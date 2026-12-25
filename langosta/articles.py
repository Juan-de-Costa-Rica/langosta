"""Linked articles: fetched, reduced to a reader view, and kept.

The ways are tried in order: the site, the site by our own name when it refuses a browser,
the Wayback Machine, removepaywall.co (only when switched on), and last the start: the first
paragraph of a copy that was cut short, or what the page says of itself. With a start comes
whether the site lets us show its own page in a frame (`static/js/article.js`).
"""
import html
import http.client
import http.cookiejar
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from .log import log
from .parse import clean, text
from .reader_view import MAX_PARAGRAPHS, extract, is_code, is_cut, is_told, is_wall, meta_tags, picture_of, start_of_page, title_of, view
from .web_client import OWN_NAME, PDF, PrivateAddress, SiteRefused, get_public, public_opener, read_text, request, time_limit

HOUR = 3600
KEEP = 7 * 24 * HOUR
RETRY_REFUSED = 6 * HOUR  # sites come back, and archives save new pages
RETRY_NETWORK = HOUR / 4
MIN_WORDS = 150  # a copy with fewer is a teaser
MIN_START_WORDS = 40
WAYBACK = "https://web.archive.org/web/2id_/"  # "2" finds the newest copy, "id_" gives the page as it was
WAYBACK_DAYS = "https://web.archive.org/cdx/search/cdx?filter=statuscode:200&fl=timestamp&limit=-1&url="  # of the newest copy that is no refusal
REMOVEPAYWALL = "https://removepaywall.co/"
X_QUOTE = "https://publish.x.com/oembed?omit_script=1&url="  # a post's words, for pages that quote it
STREAMABLE = "https://api.streamable.com/videos/"

# Players and apps, not articles.
NOT_ARTICLES = ("reddit.com", "redd.it", "imgur.com", "youtube.com", "youtu.be", "spotify.com",
                "instagram.com", "tiktok.com", "twitch.tv", "streamable.com", "github.com")
X = ("x.com", "twitter.com")
REFUSED = ()  # an empty answer
ARCHIVE_IS_BUSY = (429, 503)
REFUSALS = (401, 403, 406, 429, 503)  # may be meant for the browser we look like, not for us


class Articles:
    def __init__(self, store, use_removepaywall=False, clock=time.time):
        self.store = store
        self.use_removepaywall = use_removepaywall
        self.clock = clock
        self.ask_archive_from = 0  # it turns away who asks often, and longer when they go on

    def get(self, url, is_opened=False):
        """The reader view of `url`, or {"error": why there is none}, at times with its "image" all the same.

        What an older version of the app read is read again once the reader opens it, and stays when that brings less.
        """
        known = self.known(url)
        if known is not None and not (is_opened and self.is_outdated(url)):
            return known
        at = None
        article = self._read(url, with_copies=known is None or _worth(known) < 2)
        if known is not None and _worth(article) < _worth(known):
            article, at = known, self.store.article(url)[0]
        self.store.save_article(url, article, at)
        return article

    def is_outdated(self, url):
        """Whether an older version of the app read the kept answer for `url`."""
        saved = self.store.article(url)
        return saved is not None and not saved[2]

    def known(self, url):
        """The kept answer for `url` while it still counts, else None."""
        saved = self.store.article(url)
        if saved is None:
            return None
        at, article, _ = saved
        keep = KEEP
        if article.get("network"):
            keep = RETRY_NETWORK
        elif article.get("no_archive"):
            keep = HOUR
        elif "error" in article or article.get("start_only"):
            keep = RETRY_REFUSED
        return article if self.clock() - at < keep else None

    def _read(self, url, with_copies=True):
        if _is_on(url, X):
            return x_post(url)
        if _is_on(url, NOT_ARTICLES):
            return {"error": "not an article"}
        start = None
        try:
            page = _page(readable_address(url))
            article = extract(page.text, url)
            if article and not is_cut(article, page.text):
                return article
            start = _as_start(article, framed=page.framed) if article else start_of_page(page.text, url, page.framed)
            failure = {"error": _why_no_text(page), "image": picture_of(page.text, url)}
        except SiteRefused as error:
            robot_check = "Just a moment" in error.page or "cf-" in error.page
            failure = {"error": "the site shows a robot check" if robot_check else f"the site refused ({error.code})"}
        except urllib.error.URLError as error:
            if isinstance(error.reason, PrivateAddress):
                return {"error": "the link points inside a private network"}
            # DNS filters answer 0.0.0.0 for a site they block, and that refuses the connection.
            blocked = isinstance(error.reason, ConnectionRefusedError)
            failure = {"error": "your network may block this site" if blocked else "the site did not answer", "network": True}
        except Exception as error:
            failure = {"error": f"the page could not be read ({error.__class__.__name__})"}
        copy, archive_answered = self._copy(url) if with_copies else (None, True)
        if not archive_answered:
            failure["no_archive"] = True
            if start:
                start["no_archive"] = True
        if copy and failure.get("image") and not copy.get("image"):
            copy["image"] = failure["image"]
        if copy and start and copy.get("start_only"):
            copy["framed"] = start["framed"]
        return copy or start or failure

    def _copy(self, url):
        """(a copy or None, whether the Wayback Machine answered)."""
        archived, answered = None, self.clock() >= self.ask_archive_from
        try:
            archived = wayback_copy(url) if answered else None
        except OSError as error:
            answered = False
            if isinstance(getattr(error, "reason", None), ConnectionRefusedError) or getattr(error, "code", 0) == 429:
                self.ask_archive_from = self.clock() + RETRY_NETWORK
        if archived and archived["words"] >= MIN_WORDS:
            return archived, answered
        whole = removepaywall_copy(url) if self.use_removepaywall else None
        return whole or (start_of(archived) if archived else None), answered


def _worth(article):
    """How much an answer shows: nothing, the start or the whole text."""
    return 0 if "error" in article else 1 if article.get("start_only") else 2


def _is_on(url, sites):
    host = urllib.parse.urlsplit(url).hostname or ""
    return any(host == site or host.endswith("." + site) for site in sites)


def readable_address(url):
    """Where the text of `url` is: arXiv has a page with the summary of each of its PDFs."""
    paper = re.fullmatch(r"https?://(?:www\.)?arxiv\.org/pdf/([\w./-]+?)(?:\.pdf)?", url)
    return f"https://arxiv.org/abs/{paper.group(1)}" if paper else url


def _page(url):
    """The page, asked for by our own name when the site refuses a browser. A site that is slow is not asked twice."""
    try:
        return get_public(url)
    except SiteRefused as refusal:
        if refusal.code not in REFUSALS:
            raise
        try:
            return get_public(url, timeout=10, name=OWN_NAME)._replace(framed="")  # it would refuse the reader's browser too
        except OSError:
            raise refusal from None


def _why_no_text(page):
    if page.kind == PDF:
        return "it is a PDF"
    if is_wall(title_of(page.text, meta_tags(page.text))):
        return "the site shows a robot check"
    return "no readable text (a paywall, or a page built by scripts)"


def x_post(url):
    """A post on X in its own words, which X gives to pages that quote it."""
    if "/status/" not in url:
        return {"error": "not an article"}
    try:
        quote = json.loads(get_public(X_QUOTE + urllib.parse.quote(url, safe="")).text)
        words = clean(re.search(r"(?s)<p[^>]*>(.*?)</p>", quote["html"]).group(1))
    except SiteRefused as error:
        if error.code == 429 or error.code >= 500:
            return {"error": "X did not answer", "network": True}
        words = ""
    except OSError:
        return {"error": "X did not answer", "network": True}
    except Exception:
        words = ""
    if not words:
        return {"error": "X shows this only on its own site"}
    author = quote.get("author_name") or "Someone"
    return view(url, f"{author} on X", [words], len(text(words).split()), site="X")


def wayback_copy(url):
    """The newest copy as a reader view, or None. Raises OSError when the archive does not answer."""
    try:
        page = _archived(WAYBACK + url)
        if page is REFUSED:  # the site turned the archive away the last time, perhaps not the time before
            days = _archived(WAYBACK_DAYS + urllib.parse.quote(url, safe=""))
            page = _archived(WAYBACK.replace("/2id_/", f"/{days.text.strip()}id_/") + url) if days and days.text.strip().isdigit() else None
    except http.client.HTTPException as error:
        raise OSError("the archive hung up") from error
    if not page:
        return None  # no copy is the usual answer
    article = extract(page.text, url)
    saved_on = re.search(r"/(\d{8})\d*id_/", page.address)
    if article:
        day = datetime.strptime(saved_on.group(1), "%Y%m%d") if saved_on else None
        article["archived"] = day.strftime("%b %-d" if day.year == datetime.now().year else "%b %-d, %Y") if day else "a saved day"
    return article


def _archived(address):
    """The Page, None when the archive has none, or REFUSED when it kept the site's refusal."""
    try:
        return get_public(address, timeout=30)
    except SiteRefused as error:
        if error.replayed:
            return REFUSED if error.code != 404 else None
        if error.code in ARCHIVE_IS_BUSY:
            raise
        return None


def start_of(article):
    """Only the first paragraph: what follows it in a cut copy is the site's furniture."""
    first = next((paragraph for paragraph in article["paragraphs"] if not is_code(paragraph)), "")
    words = len(text(first).split())
    return _as_start(dict(article, paragraphs=[first])) if words >= MIN_START_WORDS else None


def _as_start(article, framed=""):
    dek = "" if is_told(article["dek"], article["paragraphs"]) else article["dek"]
    return dict(article, dek=dek, words=0, start_only=True, framed=framed)


def removepaywall_copy(url):
    quoted = urllib.parse.quote(url, safe="")
    opener = public_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    search = f"{REMOVEPAYWALL}search?url={quoted}"
    try:
        with time_limit(), opener.open(request(search), timeout=40) as response:
            token = re.search(r'name="proxy-token" content="([^"]+)"', read_text(response)).group(1)
        read = f"{REMOVEPAYWALL}read.php?q={quoted}&src=live&orig={quoted}&t={urllib.parse.quote(token)}&pv=1"
        for _ in range(3):
            with time_limit(), opener.open(request(read, {"Referer": search}), timeout=40) as response:
                answer = json.loads(read_text(response))
            if answer.get("mode") != "pending":
                break
            time.sleep(min(5, answer.get("retry_ms", 2000) / 1000))
    except Exception as error:
        log("removepaywall:", error.__class__.__name__)
        return None
    title = answer.get("title") or ""
    lines = [line.strip() for line in answer.get("paragraphs") or []]
    lines = [line for line in lines if line and line != title][:MAX_PARAGRAPHS]
    words = sum(len(line.split()) for line in lines)
    if answer.get("mode") != "reader" or words < MIN_WORDS:
        return None
    article = view(url, title, [html.escape(line) for line in lines], words, image=answer.get("image") or "")
    return dict(article, copy=f"{answer.get('source') or 'a copy'} copy via removepaywall.co")


def video_file(link):
    """The video file that a link leads to, or ""."""
    imgur = re.match(r"https?://(?:i\.)?imgur\.com/(\w+)\.(?:gifv|mp4|webm)\b", link)
    if imgur:
        return f"https://i.imgur.com/{imgur.group(1)}.mp4"
    return streamable_video(link)


def streamable_video(link):
    """The video file behind a streamable.com page, or ""."""
    match = re.match(r"https?://(?:www\.)?streamable\.com/(?:[eo]/)?([A-Za-z0-9]+)/?(?:[?#]|$)", link)
    if not match:
        return ""
    try:
        files = json.loads(get_public(STREAMABLE + match.group(1), timeout=10).text).get("files") or {}
    except Exception:
        return ""
    for quality in ("mp4", "mp4-mobile"):
        address = (files.get(quality) or {}).get("url") or ""
        if address:
            return "https:" + address if address.startswith("//") else address
    return ""
