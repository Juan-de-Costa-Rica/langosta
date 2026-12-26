"""The parts of Langosta put together, and what each page needs from them."""
import os
import re
import threading
import time
from datetime import datetime, timezone

from . import __version__, ranking, rss, speech
from .articles import Articles
from .feed import HABITS_DAYS, MORE_POSTS, TOP_PLACES, Feed, learned_habits
from .keeper import Keeper, excerpt
from .library import Library
from .posts import age_text, is_media
from .reddit_session import RedditSession
from .redlib import ABOUT_THE_SUB, Redlib, RedditError
from .refresher import MIN_DISCUSSION_COMMENTS, STALE_AFTER, Refresher
from .settings import CHOICES, NOT_SUBS, SUB_NAME, Settings, SettingsError
from .store import DAY, Store
from .stories import source_row

SUB_ADDRESS = re.compile(r"(?:https?://)?(?:\w+\.)?reddit\.com/r/(\w+)(?=[/?#]|$)", re.I)
TIRED_SKIPS = 3  # of a sub in HABITS_DAYS, before a skip offers to mute it
MEDIA = ("image", "gallery", "video", "gif", "hls", "poster", "width", "height")


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="seconds") if seconds else ""


class App:
    def __init__(self, config, store=None, clock=time.time):
        self.config = config
        self.clock = clock
        self.store = store or Store(os.path.join(config.data_dir, "langosta.db"))
        self.redlib = Redlib(config.redlib_url)
        self.session = RedditSession(config.session_file, self.redlib)
        self.feed = Feed(self.store, clock)
        self.library = Library(self.store, self.redlib, clock)
        self.articles = Articles(self.store, config.use_removepaywall, clock)
        self.keeper = Keeper(self.store, self.library, self.articles, self.feed, self.redlib, clock)
        self.voice = speech.Voice(config.kokoro_url, os.path.join(config.data_dir, "speech")) if config.kokoro_url else None
        self.refresher = Refresher(self.store, self.feed, self.library, self.articles, self.redlib, self.voice, clock)

    def start(self):
        threading.Thread(target=self.refresher.run_forever, name="refresher", daemon=True).start()
        threading.Thread(target=self.keeper.run_forever, name="keeper", daemon=True).start()

    def shared_data(self, topics=None):
        topics = [{"key": t.key, "name": t.name, "color": t.color, "subs": t.subs} for t in topics or self.store.settings().topics]
        return {"name": self.config.name, "topics": topics, "session": self.session.status(self.refresher.is_refused)}

    # The list

    def list_data(self):
        today = datetime.now().strftime("%Y-%m-%d") if self.config.time_zone else ""
        data = dict(self.shared_data(), today=today, posts=[], order=[], top_ids=[], frees="", error="",
                    note="", is_fetching=self.refresher.owes_posts, no_subs=not self.store.settings().active_subs, more=0, read_style=self.store.settings().read_style,
                    kept_n=len(self.store.kept_ids()))
        feed_list = self.feed.current()
        if feed_list is None:
            return dict(data, loading=True, error=self.refresher.last_error)
        self.refresher.on_visit()
        if self.refresher.last_error and self.refresher.pool_age() > STALE_AFTER:
            data["note"] = f"No new posts are coming in: {self.refresher.last_error}."
        elif self.redlib.refuses_posts:
            data["note"] = "Reddit does not open posts right now. Those with a saved copy still open."
        kept = self.store.kept_ids()
        rows = [dict(self._row(post, feed_list), kept=post["id"] in kept) for post in feed_list.posts]
        return dict(data, loading=False, posts=rows, order=feed_list.order, top_ids=feed_list.top_ids, frees=iso(feed_list.next_free_at),
                    more=min(MORE_POSTS, len(feed_list.near_misses)))

    def _row(self, post, feed_list):
        is_big = post.get("lead") or post["id"] in feed_list.top_ids  # a read top story keeps its place, and its large picture
        large = self._large_picture(post) if is_big else ""
        return dict(post, how=feed_list.read.get(post["id"], ""), pic=self._picture(post), large_pic=large, media=is_media(post),
                    leaves=iso(feed_list.leaves_at(post)), age=age_text(post, self.clock()))

    def _picture(self, post):
        picture = post.get("thumb") or post.get("image") or post.get("poster")
        return picture or self._article_picture(post)

    def _large_picture(self, post):
        """The article's picture or the post's own, else that of another article about the same news: some sites refuse us."""
        stored = self.store.thread(post["id"])
        saved = stored[1]["post"] if stored else {}
        own = self._article_picture(post) or post.get("image") or saved.get("poster") or next(iter(saved.get("gallery") or ()), "")
        return own or next(filter(None, map(self._article_picture, self.feed.story_of(post["id"]))), "")

    def _article_picture(self, post):
        article = self.articles.known(post["link"]) if post.get("link") else None
        return (article or {}).get("image") or ""

    def rss(self, base, topic_key=""):
        """The list as RSS, without what was skipped. None for an unknown topic."""
        settings = self.store.settings()
        topic = next((t for t in settings.topics if t.key == topic_key), None)
        if topic_key and topic is None:
            return None
        now = self.clock()
        places = {**ranking.topic_places(settings, learned_habits(self.store, self.store.pool(), now)),
                  "top": 0 if settings.top == "off" else TOP_PLACES, "popular": settings.popular}
        entries = rss.choose(self.store, self.feed, places, now)
        skipped = {pid for pid, _, how in self.store.reads_since(now - rss.KEEP_DAYS * DAY) if how == "skip"}
        posts = [post for pid in sorted(entries, key=entries.get, reverse=True) if pid not in skipped and (post := self.store.shown_post(pid))]
        posts = [post for post in posts if not settings.hides(post) and (not topic or settings.topic_of(post["sub"]) == topic.key)]
        name = f"{self.config.name}, {topic.name}" if topic else self.config.name
        return rss.feed(name, [dict(post, pic=self._picture(post), excerpt=self._excerpt(post)) for post in posts], base, now)

    def _excerpt(self, post):
        saved = self.store.thread(post["id"])
        article = self.articles.known(post["link"]) if post.get("link") else None
        return excerpt(article or {}, saved[1]["post"] if saved else {})

    # Kept posts

    def kept_data(self):
        return dict(self.shared_data(), posts=[dict(post, kept_at=iso(post["kept_at"])) for post in self.keeper.rows()])

    # A post

    def post_data(self, pid, is_opened=True):
        """Everything a post's page shows; opening it marks it read. Raises RedditError."""
        thread = self.library.thread(pid)
        post = self.library.describe(pid, thread)
        before = self.feed.current()
        following = before.next_after(pid) if before else None
        if is_opened:
            self.library.mark_open(pid, post)
        feed_list = self.feed.current()
        mix = self.store.settings().mix
        kept = pid in self.store.kept_ids()
        others = self._story_rows(post)
        if kept and "kept_at" in thread:
            others = [other for other in self.store.kept_others(pid) if self.store.is_copied(other["id"])]
        facts = {"id": pid, "sub": thread["post"]["sub"] or post["sub"], "comments_total": post["comments_n"], "thumb": post.get("thumb", ""), "domain": post.get("domain", ""),
                 "age": age_text(thread["post"], self.clock())}
        return dict(
            self.shared_data(),
            post={**thread["post"], **facts},
            comments=thread["comments"],
            saved_at=iso(thread.get("saved_at")),
            saved_because=thread.get("saved_because", ""),
            kept=kept,
            kept_copy={"at": iso(thread["kept_at"]), "is_gone": thread.get("is_gone", False)} if "kept_at" in thread else None,
            article_state="ok" if self._kept_article(pid) else self._article_state(thread["post"]),
            left=len(feed_list.unread) if feed_list else 0,
            next={"id": following["id"], "title": following["title"]} if following else None,
            tts=self.voice is not None,
            mix=mix,
            story=[] if mix == "post" else others,
            also=others if mix == "post" else [])

    def _story_rows(self, post):
        return [source_row(post, other) for other in self.feed.story_of(post["id"])]

    def _article_state(self, post):
        """"ok", why the article cannot be shown, or "" when nobody has tried yet."""
        known = self.articles.known(post["link"]) if post["kind"] == "article" else None
        if known is None or "error" in known and self.articles.is_outdated(post["link"]):
            return ""
        return known.get("error", "ok")

    def comments_data(self, pid):
        """A post of the same story, for the page of another. It does not count as read."""
        thread = self.library.thread(pid)
        post = self.library.describe(pid, thread)
        source = {name: thread["post"][name] for name in ("kind", "link", "body", *MEDIA) if name in thread["post"]}
        return {"id": pid, "sub": post["sub"], "title": post["title"], "total": post["comments_n"], "comments": thread["comments"],
                "saved_at": iso(thread.get("saved_at")), "post": dict(source, domain=post.get("domain", ""))}

    def media_data(self, pid):
        """The post's pictures or video, for the list. Seeing them counts as reading the post."""
        thread = self.library.thread(pid)
        self.library.mark_open(pid, self.library.describe(pid, thread))
        return {name: thread["post"][name] for name in ("kind", "link", *MEDIA) if name in thread["post"]}

    def article_data(self, pid):
        copied = self._kept_article(pid)
        if copied:
            return copied
        link = self.library.link_of(pid)
        article = self.articles.get(link, is_opened=True) if link else None
        return (self.store.copied_article(pid) or article) if article and "error" in article else article

    def _kept_article(self, pid):
        """The article of a kept post whose thread is over."""
        return self.store.copied_article(pid) if self.library.is_from_copy(pid) else None

    # Read aloud

    def _pieces(self, pid):
        article = self.article_data(pid) if self.voice else None
        if not article or "error" in article:
            return None, []
        return speech.VOICES[speech.language(article)], speech.pieces(article)

    def speech_data(self, pid):
        voice, pieces = self._pieces(pid)
        return {"voice": voice, "pieces": [{"p": p["p"], "c": len(p["text"])} for p in pieces]} if pieces else None

    def speech_audio(self, pid, number):
        voice, pieces = self._pieces(pid)
        return self.voice.audio(pieces[number]["text"], voice) if number < len(pieces) else None

    # Settings

    def settings_data(self):
        settings = self.store.settings()
        habits = self.store.habits(self.clock() - HABITS_DAYS * DAY)
        usual = self.store.usual_comments()
        subs = []
        for topic in settings.topics:
            for sub in topic.subs:
                opened, skipped = habits.subs.get(sub.lower(), (0, 0))
                subs.append({"topic": topic.key, "sub": sub, "off": settings.is_off(sub), "opens": opened, "skips": skipped,
                             "usual": usual.get(sub.lower())})
        learned = learned_habits(self.store, self.store.pool(), self.clock())
        slots = ranking.topic_places(settings, learned)
        tops = 0 if settings.top == "off" else TOP_PLACES
        places = {"slots": slots, "chosen": {t.key: t.slots for t in settings.topics}, "fixed": all(t.slots is not None for t in settings.topics), "tops": tops,
                  "cap": sum(slots.values()) + tops + settings.popular, "extra_min": MIN_DISCUSSION_COMMENTS}
        choices = {name: getattr(settings, name) for name in CHOICES}
        feed_list = self.feed.current()
        return dict(self.shared_data(ranking.topic_order(settings, learned)), subs=subs, places={**places, **choices}, sizes=feed_list.sizes if feed_list else {}, version=__version__, has_feed=True)

    def edit_settings(self, data):
        """Change some settings; returns the counts that follow from them."""
        before = self.store.settings()
        after = self.store.change_settings(lambda settings: settings.edited(data))
        if after.adult != before.adult:
            self.refresher.ask()
        fresh = self.settings_data()
        return {"places": fresh["places"], "sizes": fresh["sizes"]}

    def backup(self):
        return {"langosta": 1, "settings": self.store.settings().to_dict()}

    def restore(self, data):
        self.store.save_settings(Settings.from_backup(data.get("settings") or {}))
        self.refresher.ask()

    def save_session(self, cookie):
        self.session.save(cookie)
        self.refresher.ask()

    def add_sub(self, name, topic_key):
        """Follow a sub; returns Reddit's spelling of it. Raises SettingsError."""
        address = SUB_ADDRESS.match(name.strip())
        name = address.group(1) if address else name.strip().strip("/").removeprefix("r/")
        settings = self.store.settings()
        if not SUB_NAME.fullmatch(name) or topic_key not in {t.key for t in settings.topics}:
            raise SettingsError("Type a sub name like selfhosted and pick a topic.")
        if name.lower() in NOT_SUBS:
            raise SettingsError(f"r/{name} is a mix of all of Reddit, not a sub.")
        if settings.follows(name):
            raise SettingsError(f"r/{name} is already on your list.")
        try:
            sub = self.redlib.find_sub(name)
        except RedditError as error:
            reason = str(error).rstrip(".")
            if ABOUT_THE_SUB.match(reason):
                raise SettingsError(f"{reason}.") from error
            raise SettingsError(f"Could not look for r/{name}: {reason}. Try again in a while.") from error
        if not sub:
            raise SettingsError(f"r/{name} has no posts, or it is private or banned.")
        self.store.change_settings(lambda current: current if current.follows(sub) else current.with_sub(sub, topic_key))
        self.refresher.ask()
        return sub

    def change_sub(self, name, action):
        """Pause, resume or remove a sub. False when it is not followed."""
        if not self.store.settings().follows(name):
            return False
        changes = {"off": lambda s: s.with_off(name, True), "on": lambda s: s.with_off(name, False), "remove": lambda s: s.without_sub(name)}
        self.store.change_settings(changes[action])
        if action == "on":
            self.refresher.ask()
        return True

    def is_tired_of(self, pid):
        """Whether the reader keeps skipping the sub of this post: often, and more than they open it."""
        post = self.store.shown_post(pid)
        if not post or not self.store.settings().follows(post["sub"]):
            return False
        opened, skipped = self.store.habits(self.clock() - HABITS_DAYS * DAY).subs.get(post["sub"].lower(), (0, 0))
        return skipped >= TIRED_SKIPS and skipped > opened

    # Health

    def health(self):
        """(is well, one line about it)."""
        age = self.refresher.pool_age()
        if age is None:
            return False, f"no posts yet: {self.refresher.last_error or 'the first fetch is running'}"
        if self.redlib.has_trouble:
            return False, f"the last {len(self.redlib.failed)} posts did not load"
        feed_list = self.feed.current()
        if age > STALE_AFTER and feed_list.free_places and (self.refresher.hangs or not self.refresher.is_running):
            return False, f"the last fetch was {age / 3600:.1f} hours ago"
        return True, f"{len(feed_list.unread)} to read, fetched {age / 60:.0f} minutes ago"
