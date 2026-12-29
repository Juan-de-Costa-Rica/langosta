"""The list as an RSS feed, whole or one topic of it, for any feed reader.

The list trades posts all day, and a feed reader collects every one it ever sees. So the feed has
the places of the list, and each takes one post a day.
"""
import email.utils
import html
import re
import threading
import time
from collections import Counter

from .posts import is_outside, posted_at
from .store import DAY

UNPRINTABLE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")  # XML has no way to write these

KEEP_DAYS = 2  # an entry stays this long, for a reader that asks once a day
_choosing = threading.Lock()


def choose(store, feed, places, now):
    """{post id: when it came in} of the feed's entries. New ones of the list join where `places` {section: number} has room."""
    feed_list = feed.current()
    with _choosing:
        entries = {pid: entry for pid, entry in store.state("rss", {}).items() if now - entry["at"] < KEEP_DAYS * DAY}
        taken = Counter(entry["section"] for entry in entries.values() if now - entry["at"] < DAY)
        fresh = {}
        for post in feed_list.unread if feed_list else ():
            section = "top" if post.get("lead") else post["topic"]
            told = {post["id"], *(other["id"] for other in feed.story_of(post["id"]))}
            if post.get("more") or taken[section] >= places.get(section, 0) or told & (entries.keys() | fresh.keys()):
                continue
            taken[section] += 1
            fresh[post["id"]] = {"at": now, "section": section}
        if fresh:
            entries.update(fresh)
            store.note_state("rss", entries)
    return {pid: entry["at"] for pid, entry in entries.items()}


def _xml(value):
    return html.escape(UNPRINTABLE.sub("", str(value)))


def feed(name, posts, base, now=None):
    """`posts` as RSS 2.0. `base` is the address the feed reader used, so the links open wherever the feed does."""
    items = "\n".join(_item(post, base) for post in posts)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
<title>{_xml(name)}</title><link>{_xml(base)}/</link><description>The posts that stand out in your subs.</description>
<lastBuildDate>{email.utils.formatdate(now or time.time())}</lastBuildDate><ttl>30</ttl>
{items}
</channel></rss>
"""


def _item(post, base):
    page = f"{base}/posts/{post['id']}"
    made = posted_at(post)
    date = f"<pubDate>{email.utils.formatdate(made)}</pubDate>" if made else ""
    return (f'<item><title>{_xml(post["title"])}</title><link>{_xml(page)}</link><guid isPermaLink="false">reddit-{_xml(post["id"])}</guid>{date}'
            f'<category>{_xml(post["sub"])}</category><description>{_xml(_description(post, base, page))}</description></item>')


def _description(post, base, page):
    """HTML: the picture, what the text says first, and the two ways on."""
    picture = post.get("pic") or ""
    if picture.startswith("/"):
        picture = base + picture
    parts = [f'<p><a href="{html.escape(page)}"><img src="{html.escape(picture)}" alt=""></a></p>'] if picture else []
    if post.get("excerpt"):
        parts.append(f"<p>{html.escape(post['excerpt'])}</p>")
    comments = post.get("comments_n", 0) + post.get("also_n", 0)
    ways = [f'<a href="{html.escape(page)}">{comments:,} {"comment" if comments == 1 else "comments"}</a> in r/{html.escape(post["sub"])}']
    if is_outside(post.get("link", "")):
        ways.append(f'<a href="{html.escape(post["link"])}">{html.escape(post.get("domain") or "the article")}</a>')
    return "".join(parts) + f"<p>{' · '.join(ways)}</p>"
