"""Background work: fresh candidates for the list, then saved copies of what it shows."""
import threading
import time
import traceback

from .log import log
from .posts import LEAD_HOURS, is_outside
from .redlib import MAX_FAILURES, RedlibDown, Refused
from .store import DAY

HOUR = 3600
REFRESH_EVERY = 2 * HOUR
REFRESH_ON_VISIT = HOUR / 2  # a visit with free places asks for fresh posts after this
RETRY_AFTER = 5 * 60
CHECK_EVERY = 30
STALE_AFTER = 3 * REFRESH_EVERY
COPY_AGE = LEAD_HOURS * HOUR  # a saved copy is renewed after this
DISCUSSIONS_EVERY = 6 * HOUR
MIN_DISCUSSION_COMMENTS = 30
NEAR_MISSES = 15  # posts just under the list that more sources could lift onto it
DISCUSSION_FIELDS = ("id", "sub", "title", "path", "comments_n", "comments", "link", "domain", "when", "age", "image", "video",
                     "thumb", "extra")


class Refresher:
    def __init__(self, store, feed, library, articles, redlib, voice=None, clock=time.time):
        self.store, self.feed, self.library, self.articles, self.redlib = store, feed, library, articles, redlib
        self.voice = voice
        self.clock = clock
        self.last_error = ""
        self.is_refused = False  # the last fetch failed, and Reddit was the cause
        self._failed_at = 0
        self._wanted = False
        self._running = threading.Lock()

    @property
    def is_running(self):
        return self._running.locked()

    def pool_age(self):
        pool = self.store.pool()
        return self.clock() - pool.at if pool else None

    def is_due(self, after=REFRESH_EVERY):
        """Whether to fetch now. A list with no free place needs no fresh posts."""
        if self._wanted:
            return True
        if self.clock() - self._failed_at < RETRY_AFTER:
            return False
        age = self.pool_age()
        return age is None or (age > after and self.feed.current().free_places > 0)

    def ask(self):
        """Fetch at the next check: the reader changed what the list is made of."""
        self._wanted = True
        self._note_success()

    def _note_success(self):
        self.last_error, self.is_refused = "", False

    def _note_failure(self, error):
        self.last_error = str(error) or error.__class__.__name__
        self.is_refused = isinstance(error, Refused)
        self._failed_at = 0 if isinstance(error, RedlibDown) else self.clock()

    def on_visit(self):
        if self.is_due(REFRESH_ON_VISIT):
            self.start()

    def start(self):
        """Refresh in the background unless a refresh is running."""
        if self._running.acquire(blocking=False):
            threading.Thread(target=self._run, name="refresh", daemon=True).start()

    def run_forever(self):
        while True:
            try:
                if self.is_due():
                    self.start()
            except Exception:
                log("refresh check:", traceback.format_exc())
            time.sleep(CHECK_EVERY)

    def _run(self):
        try:
            self.refresh()
            self._note_success()
        except Exception as error:
            if not self._wanted:  # else the reader changed something meanwhile, and the next fetch will tell
                self._note_failure(error)
            log("refresh failed:", traceback.format_exc())
        finally:
            self._running.release()

    def refresh(self):
        self._fetch_pool()
        self._find_discussions(self.feed.current())
        self._save_copies(self.feed.current())
        self.store.prune()
        if self.voice:
            self.voice.prune()

    def _fetch_pool(self):
        self._wanted = False
        settings = self.store.settings()
        posts, missed = self.redlib.hot_posts(settings)
        before = self.store.pool()
        if missed and before:
            missed = {sub.lower() for sub in missed}
            posts += [post for post in before.posts if post["sub"].lower() in missed]
        try:
            popular = self.redlib.popular_posts(settings.adult)
        except Exception as error:
            log("r/popular skipped:", error)
            popular = before.popular if before else []
        self.store.save_pool(posts, popular)
        log(f"refreshed: {len(posts)} posts, {len(popular)} popular")

    def _find_discussions(self, feed_list):
        """Look for the listed news in subs the reader does not follow."""
        if self.store.settings().mix != "all":
            return
        now = self.clock()
        known = {pid: entry for pid, entry in self.store.state("other_discussions", {}).items() if now - entry["at"] < DAY}
        wanted = [p for p in feed_list.unread + feed_list.near_misses[:NEAR_MISSES] if not p.get("popular") and is_outside(p["link"])]
        for post in wanted:
            if now - known.get(post["id"], {"at": 0})["at"] < DISCUSSIONS_EVERY:
                continue
            try:
                found = self.redlib.other_discussions(post, MIN_DISCUSSION_COMMENTS)
            except Exception as error:
                log("other discussions:", post["id"], error)
                found = []  # noted like an answer, so a failure is not asked again on every refresh
            known[post["id"]] = {"at": now, "posts": [{name: other.get(name) for name in DISCUSSION_FIELDS} for other in found]}
        self.store.set_state("other_discussions", known)

    def _save_copies(self, feed_list):
        """Save each listed post with its comments and article, so it opens fast, and even while Reddit blocks."""
        posts = {p["id"]: p for p in feed_list.posts}
        for post in feed_list.unread:
            for other in self.feed.story_of(post["id"]):
                posts.setdefault(other["id"], other)
        retries = MAX_FAILURES  # after a failure, enough posts to tell one bad post from a block; one that opens ends it
        for pid, post in posts.items():
            saved = self.store.thread(pid)
            try:
                is_retry = bool(self.redlib.failed) and retries > 0
                if saved is None or self.clock() - saved[0] > COPY_AGE or is_retry:
                    retries -= is_retry
                    self.library.thread(pid, calmly=True)
            except Exception as error:
                log("saving post", pid, "failed:", error)
            try:
                if is_outside(post.get("link", "")):
                    self.articles.get(post["link"])
            except Exception as error:
                log("saving article of", pid, "failed:", error)
