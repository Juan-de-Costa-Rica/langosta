"""Any post on Reddit: found, loaded with its comments, and kept as a saved copy."""
import re
import time
import urllib.parse
from collections import OrderedDict

from .articles import video_file
from .feed import listed_extras
from .log import log
from .posts import can_be_listed, is_gif, is_outside

FRESH_SECONDS = 600  # comments are asked again after this
KEEP_IN_MEMORY = 200
REMOVED = re.compile(r"\[ ?removed by .*\]", re.I)  # in place of a headline. What the author deleted stays deleted


class Library:
    def __init__(self, store, redlib, clock=time.time):
        self.store = store
        self.redlib = redlib
        self.clock = clock
        self._recent = OrderedDict()  # id: (loaded at, thread)

    def thread(self, pid, calmly=False):
        """The post with its comments: live, or the saved copy with "saved_at" and "saved_because" when that fails."""
        loaded_at, thread = self._recent.get(pid, (0, None))
        if thread and self.clock() - loaded_at < FRESH_SECONDS:
            return thread
        try:
            thread = self._load(pid, calmly)
        except Exception as error:
            saved = self.store.thread(pid)
            if saved is None:
                raise
            log("post", pid, "from its saved copy:", error)
            return dict(saved[1], saved_at=saved[0], saved_because=str(error).rstrip("."))
        self._recent[pid] = (self.clock(), thread)
        while len(self._recent) > KEEP_IN_MEMORY:
            self._recent.popitem(last=False)
        self.store.save_thread(pid, thread)
        return thread

    def _load(self, pid, calmly):
        thread = self.redlib.thread(pid, calmly)
        post = thread["post"]
        listed = self.listed(pid) or {}
        if REMOVED.fullmatch(post["title"]):
            self._keep_what_was_removed(post, listed)
        post["gif"] = post["kind"] == "image" and is_gif(post["image"])
        if post["gif"] and listed.get("light"):
            post.update(kind="video", **listed["light"])
        if post["kind"] == "article":
            video = video_file(post["link"])
            if video:
                post.update(kind="video", video=video)
        return thread

    def _keep_what_was_removed(self, post, listed):
        """Reddit takes the headline, the link and at times the sub off a removed post. The list still has them."""
        if not listed:
            return
        post.update(flair=post["title"].strip("[ ]"), title=listed["title"], sub=post["sub"] or listed["sub"], link=post["link"] or listed.get("link", ""))
        if is_outside(post["link"]):
            post["kind"] = "article"

    def link_of(self, pid):
        """The post's outside link, without asking Reddit again when a copy is at hand."""
        saved = self.store.thread(pid)
        thread = saved[1] if saved else self.thread(pid)
        link = thread["post"].get("link", "")
        return link if link.startswith(("http://", "https://")) else ""

    def listed(self, pid):
        """The post as a list has or had it, or None."""
        pool = self.store.pool()
        if pool:
            extras = listed_extras(self.store, self.store.settings(), self.clock())
            for post in pool.posts + pool.popular + extras:
                if post["id"] == pid:
                    return post
        return self.store.shown_post(pid)

    def describe(self, pid, thread):
        """The post's row facts, from the list or else from its own page."""
        listed = self.listed(pid)
        if listed:
            return listed
        post = thread["post"]
        host = (urllib.parse.urlsplit(post["link"]).hostname or "").removeprefix("www.")
        return {"id": pid, "sub": post["sub"], "title": post["title"], "when": post.get("when", ""),
                "comments_n": post.get("comments_n") or len(thread["comments"]), "domain": host or "self." + post["sub"]}

    def mark_open(self, pid, post):
        """Count a post as read while a list could still show it."""
        if can_be_listed(post, self.clock()):
            self.store.mark(pid, "open" if self.store.shown_post(pid) else "link")

    def mark_skipped(self, pid):
        post = self.listed(pid)
        if post and can_be_listed(post, self.clock()):
            self.store.mark(pid, "skip")
