"""The list: which posts are on it, where they sit, and when places free up.

The list has a fixed number of places. A post that was read keeps its place until it is
a day old, so the list ends; then a fresh post may take the place. With `refill` on, a
read post gives its place away at once.
"""
import threading
import time
from dataclasses import dataclass, field

from . import ranking, stories
from .posts import LEAD_HOURS, LIST_HOURS, age_hours, posted_at
from .settings import BARS
from .store import DAY

HOUR = 3600
TOP_PLACES = 2
STORY_MEMORY = 48 * HOUR  # how long the news behind a read post stays off the list
HABITS_DAYS = 30
CACHE_SECONDS = 60  # a built list is reused this long while nothing changes
LEADS = ("top", "lead")  # places at the top: big news, and the "For you" post


@dataclass
class FeedList:
    posts: list  # as the page shows them; read posts that keep a place sit where they were
    read: dict  # id: how
    top_ids: list  # read posts that keep a place at the top
    order: list  # topic keys
    places: int
    held: dict  # id: when its place frees up
    sizes: dict = field(default_factory=dict)  # pickiness: how many posts the list would hold
    near_misses: list = field(default_factory=list)  # posts that just missed the list

    @property
    def unread(self):
        return [p for p in self.posts if p["id"] not in self.read]

    @property
    def free_places(self):
        return max(0, self.places - len(self.held))

    @property
    def next_free_at(self):
        return min(self.held.values(), default=None)

    def leaves_at(self, post):
        if post["id"] in self.held:
            return self.held[post["id"]]
        made = posted_at(post)
        return made + LIST_HOURS * HOUR if made else None

    def next_after(self, pid):
        """The unread post that follows `pid` in list order, starting over at the end."""
        ids = [p["id"] for p in self.posts]
        start = ids.index(pid) + 1 if pid in ids else 0
        return next((p for p in self.posts[start:] + self.posts[:start]
                     if p["id"] != pid and p["id"] not in self.read), None)


class Feed:
    def __init__(self, store, clock=time.time):
        self.store = store
        self.clock = clock
        self._lock = threading.Lock()
        self._cached = None  # (store version, built at, list, build)

    def current(self):
        """The list now, or None before the first posts have arrived."""
        with self._lock:
            if self._cached:
                version, built_at, feed_list, _ = self._cached
                if version == self.store.version and self.clock() - built_at < CACHE_SECONDS:
                    return feed_list
            pool = self.store.pool()
            if pool is None:
                return None
            version = self.store.version
            build = _Build(self.store, pool, self.clock())
            feed_list = build.run()
            self._cached = (version, self.clock(), feed_list, build)
            return feed_list

    def story_of(self, pid):
        """The other posts about the same news as `pid`, busiest first."""
        if self.current() is None:
            return []
        return self._cached[-1].others(pid)

    def split_from_story(self, pid):
        """The reader says `pid` is not the same news: it becomes a post of its own again."""
        now = self.clock()
        with self._lock:  # a build in progress would write back what it read before
            apart = _recent(self.store.state("apart", {}), now)
            self.store.set_state("apart", {**apart, pid: now})
            memory = self.store.state("read_stories", {})
            if memory.pop(pid, None):
                self.store.set_state("read_stories", memory)


def _recent(times, now):
    return {name: at for name, at in times.items() if now - at < STORY_MEMORY}


def listed_extras(store, settings, now):
    """Posts found in subs the reader does not follow that tell the news of a listed post."""
    if settings.mix != "all":
        return []
    entries = store.state("other_discussions", {}).values()
    return [p for entry in entries if now - entry["at"] < DAY for p in entry["posts"]]


class _Build:
    """One build of the list, from one reading of the store."""

    def __init__(self, store, pool, now):
        self.store, self.pool, self.now = store, pool, now
        self.settings = store.settings()
        self.habits = store.habits(now - HABITS_DAYS * DAY)
        self.usual = store.usual_comments()
        self.shown = store.shown_since(now - 2 * DAY)
        self.reads = {pid: (at, how) for pid, at, how in store.reads_since(now - 7 * DAY)}
        self.memory = {pid: post for pid, post in store.state("read_stories", {}).items() if now - post["at"] < STORY_MEMORY}
        self._group()

    def _group(self):
        candidates = {}
        for post in self.pool.posts + self.pool.popular:
            if age_hours(post, self.now) <= LIST_HOURS and not self.settings.hides(post):
                candidates.setdefault(post["id"], post)
        remembered = [dict(post, id=pid) for pid, post in self.memory.items() if pid not in candidates]
        for post in listed_extras(self.store, self.settings, self.now):
            if post["id"] not in self.memory and age_hours(post, self.now) <= LIST_HOURS and not self.settings.hides(post):
                candidates.setdefault(post["id"], post)
        self.members = candidates
        apart = _recent(self.store.state("apart", {}), self.now)
        self.groups = stories.group_stories([*candidates.values(), *remembered], apart)
        self.group_of = {post["id"]: n for n, group in enumerate(self.groups) for post in group}

    def others(self, pid):
        """The other posts of the story of `pid`, busiest first."""
        if pid not in self.group_of:
            return []
        group = self.groups[self.group_of[pid]]
        others = [p for p in group if p["id"] != pid and p["id"] in self.members]
        return sorted(others, key=lambda p: -p["comments_n"])[:stories.MAX_OTHERS]

    def with_story(self, post):
        return dict(post, **stories.about_others(post, self.others(post["id"])))

    def rank(self, posts):
        return ranking.rank(posts, self.usual, self.habits, self.now)

    def run(self):
        settings = self.settings
        held = self._held()
        gone = set(self.reads) | set(self.memory)
        told = {n for n, group in enumerate(self.groups) if any(p["id"] in gone for p in group)}
        self._remember(told)

        candidates = self._one_per_story(gone, told)
        leads = self._leads(candidates, held)
        lead_ids = {p["id"] for p in leads}
        order = ranking.topic_order(settings, self.habits)
        places = ranking.topic_places(settings, self.habits)
        rest = self.rank([p for p in map(self.with_story, candidates) if p["id"] not in lead_ids])
        in_topics = self._held_by_topic(held)
        by_bar = {name: ranking.fill_topics(rest, order, places, in_topics, settings.per_sub, bar) for name, bar in BARS.items()}
        chosen = leads + by_bar[settings.bar]
        chosen += self._popular({p["id"] for p in chosen}, gone, told, held)
        others = len(chosen) - len(by_bar[settings.bar])
        self.store.save_shown([(_place(p), p) for p in chosen if self.shown.get(p["id"]) != dict(p, place=_place(p))], self.now)

        listed = {p["id"] for p in chosen}
        near = sorted((p for p in rest if p["id"] not in listed), key=lambda p: -p["rank"])
        return FeedList(
            posts=self._in_order(chosen + self._read_posts(held), order, held),
            read={pid: how for pid, (_, how) in self.reads.items()},
            top_ids=self._top_holders(held),
            order=[topic.key for topic in order],
            places=sum(places.values()) + self._top_places() + settings.popular,
            held=held,
            sizes={name: len(posts) + others for name, posts in by_bar.items()},
            near_misses=near)

    def _held(self):
        """{id: when it frees its place} of read posts that still keep one, soonest first."""
        if self.settings.refill:
            return {}
        pool = {p["id"]: p for p in self.pool.posts + self.pool.popular}
        held = {}
        for pid, (at, how) in self.reads.items():
            if how == "link":
                continue
            post = pool.get(pid) or self.shown.get(pid)
            hours = LEAD_HOURS if self.shown.get(pid, {}).get("place") in LEADS else LIST_HOURS
            made = posted_at(post) if post else None
            until = made + hours * HOUR if made else at + DAY
            if until > self.now:
                held[pid] = until
        return dict(sorted(held.items(), key=lambda item: item[1]))

    def _held_by_topic(self, held):
        """{topic key: {sub: places held}}, for posts below the top; "popular" is one of the keys."""
        popular = {p["id"]: dict(p, place="popular") for p in self.pool.popular if not self.settings.follows(p["sub"])}
        pool = {p["id"]: dict(p, place=self.settings.topic_of(p["sub"])) for p in self.pool.posts}
        counts = {}
        for pid in held:
            post = self.shown.get(pid) or popular.get(pid) or pool.get(pid)
            if post and post["place"] not in LEADS:
                subs = counts.setdefault(post["place"], {})
                subs[post["sub"].lower()] = subs.get(post["sub"].lower(), 0) + 1
        return counts

    def _remember(self, told):
        """Keep the news of read posts, so another post about it does not come back later."""
        new = {p["id"]: {"title": p.get("title", ""), "link": p.get("link", ""), "sub": p["sub"], "at": self.now}
               for n in told for p in self.groups[n] if p["id"] not in self.memory}
        if new:
            self.memory.update(new)
            self.store.set_state("read_stories", self.memory, changes_list=False)

    def _one_per_story(self, gone, told):
        """The unread posts of followed subs, each story once: a young post first, then the best ranked."""
        settings = self.settings
        unread = {p["id"]: dict(p, topic=settings.topic_of(p["sub"])) for p in self.pool.posts
                  if p["id"] not in gone and settings.follows(p["sub"]) and p["id"] in self.members and self.group_of[p["id"]] not in told}
        best = {}
        for post in self.rank(list(unread.values())):
            story = self.group_of[post["id"]]
            score = (age_hours(post, self.now) <= LEAD_HOURS, post["rank"])
            if story not in best or score > best[story][0]:
                best[story] = (score, post)
        return [post for _, post in best.values()]

    def _top_places(self):
        return 0 if self.settings.top == "off" else TOP_PLACES

    def _top_holders(self, held):
        """Read posts that keep a place at the top, the last to leave first."""
        return [pid for pid in reversed(held) if self.shown.get(pid, {}).get("place") in LEADS][:TOP_PLACES]

    def _leads(self, candidates, held):
        """New posts for the free places at the top: big news, then one post for the reader."""
        holders = [self.shown[pid] for pid in self._top_holders(held)]
        free = self._top_places() - len(holders)
        used = {post["sub"].lower() for post in holders}
        young = [p for p in candidates if age_hours(p, self.now) <= LEAD_HOURS]
        told_by = [([p, *self._all_others(p["id"])], p) for p in young]
        leads = stories.big_news(told_by, self.usual, used, free)
        if len(leads) < free and self.settings.top == "both" and not any(p["place"] == "lead" for p in holders):
            used |= {p["sub"].lower() for p in leads}
            leads += self._for_you([p for p in young if p["sub"].lower() not in used and p not in leads])
        ranked = {p["id"]: p for p in self.rank([self.with_story(p) for p in leads])}
        return [dict(ranked[p["id"]], lead=True, big=p.get("big", False), why=p["top_why"], top_why=p["top_why"]) for p in leads]

    def _all_others(self, pid):
        return [p for p in self.groups[self.group_of[pid]] if p["id"] != pid and p["id"] in self.members]

    def _for_you(self, posts):
        saved = self.store.state("for_you")
        good = [p for p in posts if p["rank"] >= BARS[self.settings.bar]]
        pick, note = stories.pick_for_you(good, saved)
        if note != saved:
            self.store.set_state("for_you", note, changes_list=False)
        return [dict(pick, top_why=f"For you · {pick['why']}" if pick["why"] else "For you")] if pick else []

    def _popular(self, taken_ids, gone, told, held):
        """The first posts of r/popular from subs the reader does not follow, in Reddit's order."""
        free = self.settings.popular - sum(self._held_by_topic(held).get("popular", {}).values())
        taken = {self.group_of[pid] for pid in taken_ids} | told
        picks = []
        for position, post in enumerate(self.pool.popular):
            story = self.group_of.get(post["id"])
            if len(picks) >= free:
                break
            if post["id"] in gone or story is None or story in taken or self.settings.follows(post["sub"]):
                continue
            taken.add(story)
            points = post.get("score_n", 0)  # 0 while Reddit hides it
            why = f"popular on Reddit, {points:,} points" if points else "popular on Reddit"
            picks.append(self.with_story(dict(post, topic="popular", popular=True, rank=0, pos=position, why=why)))
        return picks

    def _read_posts(self, held):
        """The read posts that keep a place, as rows the page can gray out where they sat."""
        pool = {p["id"]: p for p in self.pool.popular + self.pool.posts}
        popular = {p["id"]: n for n, p in enumerate(self.pool.popular)}
        rows = []
        for pid in held:
            shown = self.shown.get(pid, {})
            post = pool.get(pid) or shown
            if not post or self.settings.hides(post):
                continue
            place = shown.get("place")
            topic = self.settings.topic_of(post["sub"])
            is_popular = place == "popular"
            if not topic and not is_popular:
                continue  # its sub was removed
            row = self.with_story(dict(post, topic="popular" if is_popular else topic, popular=is_popular))
            if is_popular:
                rows.append(dict(row, rank=0, pos=popular.get(pid, len(popular)), why=shown.get("why", "")))
                continue
            row = self.rank([row])[0]
            rows.append(dict(row, why=shown["top_why"]) if place in LEADS else row)
        return rows

    def _in_order(self, posts, order, held):
        """The top, then each topic by rank, then Popular in Reddit's order."""
        sections = {topic.key: n for n, topic in enumerate(order, start=1)}
        at_top = set(self._top_holders(held))

        def position(post):
            if post.get("popular"):
                return len(sections) + 1, post["pos"]
            is_top = post.get("lead") or post["id"] in at_top
            return 0 if is_top else sections.get(post["topic"], len(sections)), -post["rank"]
        return sorted(posts, key=position)


def _place(post):
    if post.get("lead"):
        return "top" if post["big"] else "lead"
    return post["topic"]
