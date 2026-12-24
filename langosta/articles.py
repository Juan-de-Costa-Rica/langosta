"""Linked articles: fetched, reduced to a reader view, and kept.

When a site refuses, a public copy may still hold the text. The ways are tried in order:
the site, the Wayback Machine, removepaywall.co (only when switched on), and last the
first paragraph of a copy that was cut short.
"""
import html
import http.cookiejar
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from .log import log
from .parse import text
from .reader_view import MAX_PARAGRAPHS, extract, picture_of, view
from .web_client import PrivateAddress, SiteRefused, get_public, public_opener, read_text, request, time_limit

HOUR = 3600
KEEP = 7 * 24 * HOUR
RETRY_REFUSED = 6 * HOUR  # sites come back, and archives save new pages
RETRY_NETWORK = HOUR / 4
MIN_WORDS = 150  # a copy with fewer is a teaser
MIN_START_WORDS = 40
WAYBACK = "https://web.archive.org/web/2id_/"  # "2" finds the newest copy, "id_" gives the page as it was
REMOVEPAYWALL = "https://removepaywall.co/"
STREAMABLE = "https://api.streamable.com/videos/"

# Players and apps, not articles.
NOT_ARTICLES = ("reddit.com", "redd.it", "imgur.com", "youtube.com", "youtu.be", "spotify.com", "x.com", "twitter.com",
                "instagram.com", "tiktok.com", "twitch.tv", "streamable.com", "github.com")


class Articles:
    def __init__(self, store, use_removepaywall=False, clock=time.time):
        self.store = store
        self.use_removepaywall = use_removepaywall
        self.clock = clock

    def get(self, url):
        """The reader view of `url`, or {"error": why there is none}, at times with its "image" all the same."""
        known = self.known(url)
        if known is not None:
            return known
        article = self._read(url)
        self.store.save_article(url, article)
        return article

    def known(self, url):
        """The kept answer for `url` while it still counts, else None."""
        saved = self.store.article(url)
        if saved is None:
            return None
        at, article = saved
        keep = KEEP
        if article.get("network"):
            keep = RETRY_NETWORK
        elif "error" in article or article.get("start_only"):
            keep = RETRY_REFUSED
        return article if self.clock() - at < keep else None

    def _read(self, url):
        host = urllib.parse.urlsplit(url).hostname or ""
        if any(host == known or host.endswith("." + known) for known in NOT_ARTICLES):
            return {"error": "not an article"}
        try:
            page = get_public(url)[0]
            article = extract(page, url)
            if article:
                return article
            failure = {"error": "no readable text (a paywall, or a page built by scripts)", "image": picture_of(page, url)}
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
        copy = self._copy(url)
        if copy and failure.get("image") and not copy.get("image"):
            copy["image"] = failure["image"]
        return copy or failure

    def _copy(self, url):
        archived = wayback_copy(url)
        if archived and archived["words"] >= MIN_WORDS:
            return archived
        whole = removepaywall_copy(url) if self.use_removepaywall else None
        return whole or (start_of(archived) if archived else None)


def wayback_copy(url):
    try:
        page, address = get_public(WAYBACK + url, timeout=30)
    except Exception:
        return None  # no copy is the usual answer
    article = extract(page, url)
    saved_on = re.search(r"/(\d{8})\d*id_/", address)
    if article:
        article["archived"] = datetime.strptime(saved_on.group(1), "%Y%m%d").strftime("%b %-d") if saved_on else "a saved day"
    return article


def start_of(article):
    """Only the first paragraph: what follows it in a cut copy is the site's furniture."""
    first = article["paragraphs"][0]
    words = len(text(first).split())
    return dict(article, paragraphs=[first], words=words, start_only=True) if words >= MIN_START_WORDS else None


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
        files = json.loads(get_public(STREAMABLE + match.group(1), timeout=10)[0]).get("files") or {}
    except Exception:
        return ""
    for quality in ("mp4", "mp4-mobile"):
        address = (files.get(quality) or {}).get("url") or ""
        if address:
            return "https:" + address if address.startswith("//") else address
    return ""
