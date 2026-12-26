"""Posts the reader keeps: each with its comments, its article and its pictures, in a copy that outlives Reddit's.

What is at hand is copied at once, the rest in the background. While a thread is young its page
stays live and the copy follows it. After that the copy is the page.
"""
import html
import http.client
import re
import threading
import time
import traceback
import urllib.error

from .articles import worth
from .library import LIVE_HOURS
from .log import log
from .parse import text
from .posts import age_text, is_outside, posted_at
from .redlib import RedditError
from .stories import source_row

HOUR = 3600
CHECK_EVERY = HOUR / 2
COPY_AGE = 12 * HOUR  # the copy of a young thread is renewed after this
TRY_FOR = 7 * 24 * HOUR  # a copy that still misses something is then left as it is
EXCERPT = 420  # letters
MAX_FILE = 25 * 2 ** 20
MAX_FILES = 40


def excerpt(article, post):
    """The first words of the article, or of the post's own text."""
    words = text(article.get("dek") or next((p for p in article.get("paragraphs", ()) if isinstance(p, str)), "") or post.get("body", ""))
    words = re.sub(r"\s+", " ", words).strip()
    return words if len(words) <= EXCERPT else words[:EXCERPT].rsplit(" ", 1)[0].rstrip(",.;:") + "…"


def _pictures(*posts):
    """The paths of a post's own pictures, those inside its text too."""
    paths = []
    for post in posts:
        in_text = [html.unescape(path) for path in re.findall(r'<img[^>]*\ssrc="(/[^"]+)"', post.get("body") or "")]
        paths += [post.get("image"), *(post.get("gallery") or ()), *in_text, post.get("poster"), post.get("thumb")]
    return [path for path in dict.fromkeys(paths) if path and path.startswith("/")][:MAX_FILES]


class Keeper:
    def __init__(self, store, library, articles, feed, redlib, clock=time.time):
        self.store, self.library, self.articles, self.feed, self.redlib = store, library, articles, feed, redlib
        self.clock = clock
        self._copying = threading.Lock()

    def keep(self, pid):
        """Keep a post. False for one nobody has loaded yet."""
        if not self.store.take_back(pid):
            post = self.library.listed(pid)
            if post is None:
                saved = self.store.thread(pid)
                if saved is None:
                    return False
                post = self.library.describe(pid, saved[1])
            others = [source_row(post, other) for other in self.feed.story_of(pid)]
            self.store.keep(pid, post, others, self.clock())
            for each in (post, *others):
                self._copy_from_here(each, pid)
            self.store.describe_kept(pid, **self._clipping(post))
        threading.Thread(target=self.complete, args=(pid,), name="keep", daemon=True).start()
        return True

    def drop(self, pid):
        """Let a post go. Its copy stays for a day, so that this can be undone."""
        self.store.drop_kept(pid, self.clock())

    def _copy_from_here(self, post, kept_id):
        """What the list has saved already, without asking anyone."""
        saved = self.store.thread(post["id"])
        if saved:
            self.store.save_copy(post["id"], kept_id, thread=saved[1], at=saved[0])
        article = self.articles.known(post["link"]) if post.get("link") else None
        if article and worth(article):
            self.store.save_copy(post["id"], kept_id, article=article)

    def complete(self, pid):
        """Bring the copy up to date and add what it misses. What fails is tried again by `tidy`."""
        with self._copying:
            kept = self.store.kept_post(pid)
            if kept is None:
                return
            whole = True
            for post in (kept, *self.store.kept_others(pid)):
                try:
                    whole = self._copy(post, pid) and whole
                except Exception as error:
                    whole = False
                    log("keeping", post["id"], "failed:", error)
            made = posted_at(kept)
            is_over = made is None or self.clock() - made > LIVE_HOURS * HOUR
            self.store.describe_kept(pid, **self._clipping(kept), settled=whole and is_over)

    def _copy(self, post, kept_id):
        """Whether the copy of one post now has all there is."""
        pid = post["id"]
        copy = self.store.copy(pid, kept_id)
        is_current = True
        if copy is None or self._is_behind(*copy):
            try:
                thread = self.library.load(pid, calmly=True)
            except RedditError as error:
                if copy is None:
                    raise
                is_current = False  # the article and the pictures may still be had
                log("keeping", pid, "without its newest comments:", error)
            if copy is None:
                self.store.save_copy(pid, kept_id, thread=thread, at=self.clock())
        own = self.store.copy(pid, kept_id)[1]["post"]
        link = own.get("link") or post.get("link") or ""
        whole = not is_outside(link) or self._copy_article(pid, kept_id, link)
        for path in _pictures(own, post):
            whole = self._save_file(path, kept_id) and whole
        return whole and is_current

    def _is_behind(self, at, thread):
        """Whether a thread copied at `at` may have grown since. One last load comes when it is over."""
        made, now = posted_at(thread["post"]), self.clock()
        if made is None:
            return False
        end = made + LIVE_HOURS * HOUR
        return at < end if now >= end else now - at > COPY_AGE

    def _copy_article(self, pid, kept_id, link):
        article = self.articles.get(link)
        if worth(article) > worth(self.store.copied_article(pid) or {"error": ""}):
            self.store.save_copy(pid, kept_id, article=article)
        return worth(article) == 2 or article.get("error") == "not an article"

    def _save_file(self, path, kept_id):
        """Whether the picture is kept, or there is none to keep."""
        if self.store.has_file(path, kept_id):
            return True
        try:
            with self.redlib.open(path) as response:
                body = response.read(MAX_FILE + 1)
                kind = response.headers.get("Content-Type", "")
        except urllib.error.HTTPError as error:
            with error:
                return error.code in (404, 410)
        except (OSError, http.client.HTTPException) as error:
            log("keeping a picture of", kept_id, "failed:", error)
            return False
        if len(body) <= MAX_FILE and kind.startswith("image/"):
            self.store.save_file(path, kept_id, kind, body)
        return True

    def _clipping(self, post):
        """What the page of kept posts shows of it beside its headline."""
        saved = self.store.copy(post["id"])
        article = self.store.copied_article(post["id"]) or {}
        own = saved[1]["post"] if saved else {}
        picture = own.get("image") or next(iter(own.get("gallery") or ()), "") or article.get("image") or own.get("poster") or post.get("thumb") or ""
        return {"excerpt": excerpt(article, own), "pic": picture, "comments_n": max(post.get("comments_n", 0), own.get("comments_n", 0)),
                "is_video": bool(own.get("video"))}

    def rows(self):
        """The kept posts, the last kept first."""
        return [dict(post, age=age_text(post, self.clock()) if posted_at(post) else "") for post in self.store.kept()]

    def run_forever(self):
        while True:
            time.sleep(CHECK_EVERY)
            try:
                self.tidy()
            except Exception:
                log("kept posts:", traceback.format_exc())

    def tidy(self):
        """Complete the copies that are not settled yet, and forget what was let go a day ago."""
        self.store.forget_dropped(self.clock())
        for post in self.store.kept():
            if self.redlib.has_trouble:
                break  # Reddit refuses: the next round will do
            if not post.get("settled") and self.clock() - post["kept_at"] < TRY_FOR:
                self.complete(post["id"])
