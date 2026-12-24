"""How posts are scored and how topics share the places of the list."""
from statistics import median

from .posts import age_hours

PER_TOPIC = 5  # places of a topic before the list has learned anything
FADE_HOURS = 18  # of age divide a rank by 10
MIN_USUAL = 10  # keeps one busy post in a tiny sub from beating everything
SOURCE_BOOST = 0.5  # rank gained per other post about the same news
MAX_SOURCES = 4
ENOUGH_READS = 5  # marks in a topic before its number of places follows them
ENOUGH_SHOWN = 8  # posts shown in a topic before its position follows them


def liking(marks):
    """0.5 (always skipped) to 1.5 (always opened) from (opened, skipped)."""
    opened, skipped = marks
    return 0.5 + (opened + 1) / (opened + skipped + 2)


def rank(posts, usual, habits, now):
    """Copies of `posts` with "rank" and "why".

    A post scores by its comments against what its own sub usually gets, by how often the
    reader opens that sub, and by how many other posts tell the same news. The score fades
    with age. A new post with its sub's usual comments scores 10.
    """
    in_pool = {}
    for post in posts:
        in_pool.setdefault(post["sub"].lower(), []).append(post["comments_n"])
    ranked = []
    for post in posts:
        sub = post["sub"].lower()
        ratio = post["comments_n"] / max(MIN_USUAL, usual.get(sub) or median(in_pool[sub]))
        age = age_hours(post, now)
        fade = 10 ** (-age / FADE_HOURS)
        sources = 1 + SOURCE_BOOST * min(post.get("also_threads", 0), MAX_SOURCES)
        score = 10 * ratio * fade * liking(habits.subs.get(sub, (0, 0))) * sources
        ranked.append(dict(post, rank=round(score, 3), why=_why(post, ratio, age)))
    return ranked


def _why(post, ratio, age):
    if ratio >= 2:
        return f"{ratio:.0f}× usual"
    per_hour = post["comments_n"] / max(1.0, age)
    return f"{per_hour:.0f} comments an hour" if per_hour >= 40 else ""


def topic_order(settings, habits):
    """The topics in the reader's own order, or most opened first. A topic too new to judge counts as average; one without subs comes last."""
    if settings.own_order:
        return list(settings.topics)
    rates = {t.key: (habits.topics.get(t.key, (0, 0))[0] + 1) / (habits.shown[t.key] + 2)
             for t in settings.topics if habits.shown.get(t.key, 0) >= ENOUGH_SHOWN}
    if not rates:
        return list(settings.topics)
    average = median(rates.values())
    return sorted(settings.topics, key=lambda t: (not t.subs, -rates.get(t.key, average)))


def topic_places(settings, habits):
    """{topic key: places on the list}: the reader's own number, or one learned from their reads.

    Learning moves places between topics and never makes the list longer. A topic with
    every sub paused gets none.
    """
    wanted = {}
    for topic in settings.topics:
        marks = habits.topics.get(topic.key, (0, 0))
        wanted[topic.key] = PER_TOPIC * liking(marks) if sum(marks) >= ENOUGH_READS else PER_TOPIC
    scale = PER_TOPIC * len(settings.topics) / (sum(wanted.values()) or 1)

    def places(topic):
        if all(settings.is_off(sub) for sub in topic.subs):
            return 0
        if topic.slots is not None:
            return topic.slots
        return max(2, min(7, round(wanted[topic.key] * scale)))
    return {topic.key: places(topic) for topic in settings.topics}


def fill_topics(posts, order, places, held, per_sub, bar):
    """The best posts for each topic's free places, in list order.

    `held` is {topic key: {sub: places its read posts still hold}}. A place stays empty when
    no post reaches `bar`.
    """
    chosen = []
    for topic in order:
        per_sub_count = dict(held.get(topic.key, {}))
        free = places[topic.key] - sum(per_sub_count.values())
        for post in sorted((p for p in posts if p["topic"] == topic.key), key=lambda p: -p["rank"]):
            sub = post["sub"].lower()
            if free <= 0 or post["rank"] < bar:
                break
            if per_sub_count.get(sub, 0) < per_sub:
                per_sub_count[sub] = per_sub_count.get(sub, 0) + 1
                free -= 1
                chosen.append(post)
    return chosen
