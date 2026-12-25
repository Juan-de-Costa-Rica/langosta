"""Everything Langosta remembers, in one SQLite file. Times are Unix seconds."""
import functools
import json
import os
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from statistics import median

from . import __version__
from .log import log
from .settings import STARTER, Settings

DAY = 86400
KEEP_SHOWN_DAYS = 35
KEEP_SAMPLES_DAYS = 15
KEEP_THREADS_DAYS = 4
KEEP_ARTICLES_DAYS = 30

SCHEMA = """
CREATE TABLE state (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE pool (id INTEGER PRIMARY KEY CHECK (id = 1), at REAL NOT NULL, posts TEXT NOT NULL, popular TEXT NOT NULL);
CREATE TABLE shown (id TEXT PRIMARY KEY, at REAL NOT NULL, place TEXT NOT NULL, post TEXT NOT NULL);
CREATE TABLE reads (id TEXT PRIMARY KEY, at REAL NOT NULL, how TEXT NOT NULL);
CREATE TABLE samples (day TEXT NOT NULL, id TEXT NOT NULL, sub TEXT NOT NULL, comments INTEGER NOT NULL, PRIMARY KEY (day, id));
CREATE TABLE threads (id TEXT PRIMARY KEY, at REAL NOT NULL, thread TEXT NOT NULL);
CREATE TABLE articles (url TEXT PRIMARY KEY, at REAL NOT NULL, article TEXT NOT NULL);
CREATE INDEX shown_at ON shown (at);
CREATE INDEX reads_at ON reads (at);
"""
SCHEMA_VERSION = 1


@dataclass(frozen=True)
class Pool:
    """The posts the list can choose from, as of the last fetch."""
    at: float
    posts: list
    popular: list


@dataclass(frozen=True)
class Habits:
    """What the reader did with listed posts: (opened, skipped) per sub and topic, and posts shown per topic."""
    subs: dict = field(default_factory=dict)
    topics: dict = field(default_factory=dict)
    shown: dict = field(default_factory=dict)


def _if_possible(save):
    """For what is good to keep but not worth an error page: a full disk must not stop the reader."""
    @functools.wraps(save)
    def attempt(*args, **kwargs):
        try:
            save(*args, **kwargs)
        except sqlite3.OperationalError as error:
            log(f"{save.__name__}: not saved: {error}")
    return attempt


class Store:
    def __init__(self, path):
        if path != ":memory:":
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._lock = threading.RLock()
        self._usual = None
        self.version = 0  # grows with every change that can alter the list
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._migrate()

    def _migrate(self):
        version = self._db.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise RuntimeError(f"the database is from a newer Langosta (schema {version}, this one knows {SCHEMA_VERSION})")
        if version == 0:
            self._db.executescript(f"BEGIN; {SCHEMA} PRAGMA user_version = {SCHEMA_VERSION}; COMMIT;")

    def _rows(self, sql, *params):
        with self._lock:
            return self._db.execute(sql, params).fetchall()

    def _write(self, sql, *params, changes_list=False):
        with self._lock:
            self._db.execute(sql, params)
            self.version += changes_list

    def _write_many(self, sql, rows):
        with self._lock:
            self._db.execute("BEGIN")
            try:
                self._db.executemany(sql, rows)
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:  # a full disk has ended it already
                    self._db.execute("ROLLBACK")
                raise

    # Small named values

    def state(self, name, default=None):
        rows = self._rows("SELECT value FROM state WHERE name = ?", name)
        return json.loads(rows[0][0]) if rows else default

    def set_state(self, name, value, changes_list=True):
        self._write("INSERT OR REPLACE INTO state VALUES (?, ?)", name, json.dumps(value), changes_list=changes_list)

    @_if_possible
    def note_state(self, name, value):
        """For what the list remembers while it is made; it does not change the list."""
        self.set_state(name, value, changes_list=False)

    def settings(self):
        saved = self.state("settings")
        return Settings.from_dict(saved) if saved else STARTER

    def save_settings(self, settings):
        self.set_state("settings", settings.to_dict())

    def change_settings(self, change):
        """Save `change(settings)`, with no other change in between."""
        with self._lock:
            settings = change(self.settings())
            self.save_settings(settings)
        return settings

    # Candidates

    def pool(self):
        rows = self._rows("SELECT at, posts, popular FROM pool")
        return Pool(rows[0][0], json.loads(rows[0][1]), json.loads(rows[0][2])) if rows else None

    def save_pool(self, posts, popular, now=None):
        now = now or time.time()
        day = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")
        with self._lock:
            self._write("INSERT OR REPLACE INTO pool VALUES (1, ?, ?, ?)", now, json.dumps(posts), json.dumps(popular), changes_list=True)
            self._write_many("INSERT OR IGNORE INTO samples VALUES (?, ?, ?, ?)",
                             [(day, p["id"], p["sub"].lower(), p["comments_n"]) for p in posts])
            self._usual = None

    def usual_comments(self):
        """{sub: the median comment count of its posts in the last two weeks}."""
        with self._lock:
            if self._usual is None:
                counts = {}
                for sub, comments in self._db.execute("SELECT sub, comments FROM samples"):
                    counts.setdefault(sub, []).append(comments)
                self._usual = {sub: median(values) for sub, values in counts.items()}
            return self._usual

    # What was on the list

    def shown_since(self, since):
        return {pid: dict(json.loads(post), place=place)
                for pid, place, post in self._rows("SELECT id, place, post FROM shown WHERE at >= ?", since)}

    def shown_post(self, pid):
        rows = self._rows("SELECT place, post FROM shown WHERE id = ?", pid)
        return dict(json.loads(rows[0][1]), place=rows[0][0]) if rows else None

    @_if_possible
    def save_shown(self, places, now=None):
        """Remember the listed posts, given as [(place, post)]."""
        now = now or time.time()
        self._write_many("INSERT OR REPLACE INTO shown VALUES (?, ?, ?, ?)",
                         [(post["id"], now, place, json.dumps(post)) for place, post in places])

    # What the reader did

    @_if_possible
    def mark(self, pid, how, now=None):
        """Record a post as "open", "skip", or "link" (opened by its link, never listed). The first mark wins."""
        self._write("INSERT OR IGNORE INTO reads VALUES (?, ?, ?)", pid, now or time.time(), how, changes_list=True)

    def unmark_skip(self, pid):
        self._write("DELETE FROM reads WHERE id = ? AND how = 'skip'", pid, changes_list=True)

    def reads_since(self, since):
        """[(id, at, how)], oldest first."""
        return self._rows("SELECT id, at, how FROM reads WHERE at >= ? ORDER BY at", since)

    def habits(self, since, until=None):
        """What the reader did with the posts listed after `since`; marks made after `until` do not count yet."""
        habits = Habits()
        rows = self._rows("""SELECT json_extract(post, '$.sub'), json_extract(post, '$.topic'), how
                             FROM shown LEFT JOIN reads ON reads.id = shown.id AND reads.at <= ?
                             WHERE shown.at >= ? AND place != 'popular'""", until or time.time(), since)
        for sub, topic, how in rows:
            habits.shown[topic] = habits.shown.get(topic, 0) + 1
            for counts, name in ((habits.subs, sub.lower()), (habits.topics, topic)):
                opened, skipped = counts.get(name, (0, 0))
                counts[name] = (opened + (how == "open"), skipped + (how == "skip"))
        return habits

    # Saved copies

    def thread(self, pid):
        """(saved at, thread) or None."""
        rows = self._rows("SELECT at, thread FROM threads WHERE id = ?", pid)
        return (rows[0][0], json.loads(rows[0][1])) if rows else None

    @_if_possible
    def save_thread(self, pid, thread, now=None):
        self._write("INSERT OR REPLACE INTO threads VALUES (?, ?, ?)", pid, now or time.time(), json.dumps(thread))

    def article(self, url):
        """(saved at, article, whether this version of the app read it) or None."""
        rows = self._rows("SELECT at, article FROM articles WHERE url = ?", url)
        if not rows:
            return None
        article = json.loads(rows[0][1])
        return rows[0][0], article, article.pop("read_by", "") == __version__

    @_if_possible
    def save_article(self, url, article, now=None):
        self._write("INSERT OR REPLACE INTO articles VALUES (?, ?, ?)", url, now or time.time(), json.dumps(dict(article, read_by=__version__)), changes_list=True)

    def prune(self, now=None):
        now = now or time.time()
        for table, days in (("shown", KEEP_SHOWN_DAYS), ("threads", KEEP_THREADS_DAYS), ("articles", KEEP_ARTICLES_DAYS)):
            self._write(f"DELETE FROM {table} WHERE at < ?", now - days * DAY)
        oldest = datetime.fromtimestamp(now - KEEP_SAMPLES_DAYS * DAY, timezone.utc).strftime("%Y-%m-%d")
        self._write("DELETE FROM samples WHERE day < ?", oldest)
