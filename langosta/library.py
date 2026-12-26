"""Any post on Reddit: found, loaded with its comments, and kept as a saved copy."""
import re
import time
import urllib.parse
from collections import OrderedDict

from .articles import video_file
from .feed import listed_extras
from .log import log
from .parse import text
from .posts import age_hours, can_be_listed, is_gif, is_outside

FRESH_SECONDS = 600  # comments are asked again after this
KEEP_IN_MEMORY = 200
MAX_JOINED = 1000  # comments of a kept post, once those that left the page are back
LIVE_HOURS = 48  # a kept post older than this opens from its copy
REMOVED = re.compile(r"\[ ?removed by .*\]", re.I)  # in place of a headline. What the author deleted stays deleted
GONE = re.compile(r"\[ ?(removed|deleted)\b.*\]", re.I)  # the headline or the text of a post that is no more


def is_gone(post):
    """Whether Reddit still has the post's page but no longer what it said."""
    return post.get("gone") or bool(GONE.fullmatch(text(post.get("body", "")).strip()))


def with_the_missing(copied, comments):
    """`comments` and those of `copied` that are no longer among them, each where it stood: after the answer before it, under the same parent."""
    out = list(comments)
    here = {comment["id"] for comment in comments}
    path = []  # ids of the copied comment at hand and those above it
    before = {}  # {parent's id: the last copied comment seen under it}
    for comment in copied:
        depth = comment["depth"]
        parent = path[depth - 1] if 0 < depth <= len(path) else None
        if comment["id"] not in here and len(out) < MAX_JOINED:
            out.insert(_place(out, before.get(parent), parent), comment)
            here.add(comment["id"])
        del path[depth:]
        path.append(comment["id"])
        before[parent] = comment["id"]
    return out


def _place(comments, sibling, parent):
    """Where a comment goes: behind `sibling` and its replies, else first under `parent`, else at the top."""
    ids = [comment["id"] for comment in comments]
    if sibling in ids:
        at = ids.index(sibling)
        return next((i for i in range(at + 1, len(ids)) if comments[i]["depth"] <= comments[at]["depth"]), len(ids))
    return ids.index(parent) + 1 if parent in ids else 0


def joined(copy, thread):
    """`thread` with what Reddit has taken off it since `copy`: comments, words that were removed, and the post's own link and pictures."""
    before = {comment["id"]: comment for comment in copy["comments"]}
    comments = [dict(comment, body=before[comment["id"]]["body"], author=before[comment["id"]]["author"])
                if comment["id"] in before and GONE.fullmatch(text(comment["body"]).strip()) else comment for comment in with_the_missing(copy["comments"], thread["comments"])]
    old, new = copy["post"], thread["post"]
    lost = {name: old[name] for name in ("link", "image", "gallery", "video", "poster", "body") if old.get(name) and not new.get(name)}
    return dict(thread, comments=comments, post=dict(new, **lost, **({"kind": old["kind"]} if lost.keys() - {"body"} else {})))


class Library:
    def __init__(self, store, redlib, clock=time.time):
        self.store = store
        self.redlib = redlib
        self.clock = clock
        self._recent = OrderedDict()  # id: (loaded at, thread)

    def thread(self, pid, calmly=False):
        """The post with its comments: live, or the saved copy with "saved_at" and "saved_because" when that fails.

        A kept post whose thread is over, or that Reddit no longer has, is its kept copy, with "kept_at".
        """
        copy = self.store.copy(pid)
        if copy and self._is_over(copy[1]):
            return dict(copy[1], kept_at=copy[0])
        loaded_at, thread = self._recent.get(pid, (0, None))
        if thread and 0 <= self.clock() - loaded_at < FRESH_SECONDS:
            return thread
        try:
            return self.load(pid, calmly)
        except Exception as error:
            saved = self.store.thread(pid) or copy
            if saved is None:
                raise
            log("post", pid, "from its saved copy:", error)
            return dict(saved[1], saved_at=saved[0], saved_because=str(error).rstrip("."))

    def load(self, pid, calmly=False):
        """The post as Reddit has it now, joined with the kept copy when there is one. Raises RedditError."""
        thread = self._load(pid, calmly)
        copy = self.store.copy(pid)
        if copy:
            if is_gone(thread["post"]):
                self.store.update_copies(pid, copy[1], self.clock())
                return dict(copy[1], kept_at=copy[0], is_gone=True)
            thread = joined(copy[1], thread)
            self.store.update_copies(pid, thread, self.clock())
        self._recent[pid] = (self.clock(), thread)
        while len(self._recent) > KEEP_IN_MEMORY:
            self._recent.popitem(last=False)
        self.store.save_thread(pid, thread)
        return thread

    def _is_over(self, thread):
        return age_hours(thread["post"], self.clock()) > LIVE_HOURS

    def is_from_copy(self, pid):
        copy = self.store.copy(pid)
        return copy is not None and self._is_over(copy[1])

    def _load(self, pid, calmly):
        thread = self.redlib.thread(pid, calmly)
        post = thread["post"]
        listed = self.listed(pid) or {}
        post["gone"] = bool(GONE.fullmatch(post["title"]))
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
