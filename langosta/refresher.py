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
RETRY_AFTER = 5 * 60  # doubles with each failure, up to REFRESH_EVERY
MAX_RUN = HOUR  # a fetch that takes longer hangs
CHECK_EVERY = 30
MAX_TRIES = 3
STALE_AFTER = 3 * REFRESH_EVERY
COPY_AGE = LEAD_HOURS * HOUR  # a saved copy is renewed after this
DISCUSSIONS_EVERY = 6 * HOUR
MIN_DISCUSSION_COMMENTS = 30
NEAR_MISSES = 15  # posts just under the list that more sources could lift onto it
DISCUSSION_FIELDS = ("id", "sub", "title", "path", "comments_n", "comments", "link", "domain", "when", "age", "image", "video", "gif",
                     "light", "thumb", "extra")


class Refresher:
    def __init__(self, store, feed, library, articles, redlib, voice=None, clock=time.time):
        self.store, self.feed, self.library, self.articles, self.redlib = store, feed, library, articles, redlib
        self.voice = voice
        self.clock = clock
        self.last_error = ""
        self.is_refused = False  # the last fetch failed, and Reddit was the cause
        self._failed_at = 0
        self._failed_runs = 0  # in a row
        self._started_at = 0
        self._wanted = False
        self.owes_posts = False  # the reader changed what the list is made of, and its posts are still on their way
        self._tries = 0  # fetches for them that failed or missed a sub
        self._wake = threading.Event()
        self._running = threading.Lock()

    @property
    def is_running(self):
        return self._running.locked()

    @property
    def hangs(self):
        return self.is_running and not 0 <= self.clock() - self._started_at < MAX_RUN

    def pool_age(self):
        at = self.store.pool_saved_at()
        return None if at is None else self.clock() - at

    def is_due(self, after=REFRESH_EVERY):
        """Whether to fetch now. A list with no free place needs no fresh posts, until all of it is read."""
        if self._wanted:
            return True
        # A time in the future comes from a clock that was wrong, and counts for nothing.
        if 0 <= self.clock() - self._failed_at < min(RETRY_AFTER * 2 ** max(0, self._failed_runs - 1), REFRESH_EVERY):
            return False
        if self.owes_posts:
            return True
        age = self.pool_age()
        if age is None or age < 0:
            return True
        if age <= after:
            return False
        feed_list = self.feed.current()
        return feed_list.free_places > 0 or not feed_list.unread

    def ask(self):
        """Fetch soon: the reader changed what the list is made of."""
        self._wanted = self.owes_posts = True
        self._tries = 0
        self._note_success()
        self._wake.set()

    def _note_success(self):
        self.last_error, self.is_refused, self._failed_runs = "", False, 0

    def _note_failure(self, error):
        self.last_error = str(error) or error.__class__.__name__
        self.is_refused = isinstance(error, Refused)
        if isinstance(error, RedlibDown):
            self._failed_at = 0
            self._tries += 1
            self.owes_posts = self.owes_posts and self._tries <= MAX_TRIES
        else:
            self._failed_at = self.clock()
            self._failed_runs = min(self._failed_runs + 1, 10)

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
            self._wake.wait(CHECK_EVERY)
            self._wake.clear()

    def _run(self):
        self._started_at = self.clock()
        try:
            self.refresh()
            self._note_success()
        except Exception as error:
            if not self._wanted:  # else the reader changed something meanwhile, and the next fetch will tell
                self._note_failure(error)
            log("refresh failed:", traceback.format_exc())
        finally:
            self._running.release()
            if self._wanted:
                self._wake.set()

    def refresh(self):
        self._fetch_pool()
        feed_list = self.feed.current()
        self._save_copies([post for post in feed_list.posts if post.get("lead")], feed_list)  # first: the page waits for their pictures
        self._find_discussions(self.feed.current())
        feed_list = self.feed.current()
        self._save_copies(feed_list.posts, feed_list)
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
        if missed and self.owes_posts and self._tries < MAX_TRIES:  # perhaps the new sub: try again soon
            self._tries += 1
            self._failed_at = self.clock()
        elif not self._wanted:
            self.owes_posts = False
        log(f"refreshed: {len(posts)} posts, {len(popular)} popular")

    def _find_discussions(self, feed_list):
        """Look for the listed news in subs the reader does not follow."""
        if self.store.settings().mix != "all":
            return
        now = self.clock()
        known = {pid: entry for pid, entry in self.store.state("other_discussions", {}).items() if now - entry["at"] < DAY}
        wanted = [p for p in feed_list.unread + feed_list.near_misses[:NEAR_MISSES] if not p.get("popular") and is_outside(p["link"])]
        for post in wanted:
            if self._wanted:
                break  # the next fetch comes first, and does the rest
            if now - known.get(post["id"], {"at": 0})["at"] < DISCUSSIONS_EVERY:
                continue
            try:
                found = self.redlib.other_discussions(post, MIN_DISCUSSION_COMMENTS)
            except Exception as error:
                log("other discussions:", post["id"], error)
                found = []  # noted like an answer, so a failure is not asked again on every refresh
            known[post["id"]] = {"at": now, "posts": [{name: other.get(name) for name in DISCUSSION_FIELDS} for other in found]}
        self.store.set_state("other_discussions", known)

    def _save_copies(self, wanted, feed_list):
        """Save each `wanted` post with its comments and article, so it opens fast, and even while Reddit blocks."""
        posts = {p["id"]: p for p in wanted}
        for post in wanted:
            for other in self.feed.story_of(post["id"]) if post["id"] not in feed_list.read else ():
                posts.setdefault(other["id"], other)
        retries = MAX_FAILURES  # after a failure, enough posts to tell one bad post from a block; one that opens ends it
        for pid, post in posts.items():
            if self._wanted:
                break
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
