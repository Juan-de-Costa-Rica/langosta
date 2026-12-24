"""Facts about one post: its age, where it links, what it shows.

A post is the dict that `parse.listing` returns; it goes to the browser as JSON.
"""
import functools
import re
import urllib.parse
from datetime import datetime, timezone

LIST_HOURS = 24  # a post older than this leaves the list
LEAD_HOURS = 12  # a post older than this cannot lead it
UNKNOWN_AGE = 6.0

YOUTUBE_VIDEO = re.compile(
    r"https?://(?:(?:www|m|music)\.)?(?:youtube\.com/(?:watch\?(?:[^#]*&)?v=|(?:shorts|live|embed)/)|youtu\.be/)"
    r"[A-Za-z0-9_-]{11}(?![A-Za-z0-9_-])")
TWITCH_CLIP = re.compile(r"https?://(?:(?:www|m)\.)?(?:twitch\.tv/\w+/clip|clips\.twitch\.tv)/(?!embed\b)[\w-]+")
VIDEO_FILE = re.compile(r"https?://(?:(?:www\.)?streamable\.com/\w|(?:i\.)?imgur\.com/\w+\.(?:gifv|mp4|webm)\b)")


@functools.lru_cache(maxsize=4096)
def parse_time(text):
    """Unix time of redlib's "Nov 12 2026, 10:00:00 UTC", or None."""
    try:
        return datetime.strptime(text, "%b %d %Y, %H:%M:%S UTC").replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None


def posted_at(post):
    return parse_time(post.get("when", ""))


def age_hours(post, now):
    made = posted_at(post)
    return UNKNOWN_AGE if made is None else max(0.0, (now - made) / 3600)


def can_be_listed(post, now):
    made = posted_at(post)
    return made is not None and now - made <= LIST_HOURS * 3600


def age_text(post, now):
    """The age now; the text redlib wrote is as old as the fetch."""
    made = posted_at(post)
    if made is None:
        return post.get("age", "")
    minutes = max(0, int((now - made) // 60))
    if minutes < 60:
        return f"{minutes}m ago"
    return f"{minutes // 60}h ago" if minutes < 1440 else f"{minutes // 1440}d ago"


def is_outside(url):
    """Whether `url` is a page outside Reddit."""
    if not url or not url.startswith(("http://", "https://")):
        return False
    host = urllib.parse.urlsplit(url).hostname or ""
    return not re.search(r"(^|\.)(reddit\.com|redd\.it)$", host)


def is_gif(url):
    return urllib.parse.urlsplit(url).path.lower().endswith(".gif")


def is_media(post):
    """Whether the list can show the post's picture or video in place."""
    link = post.get("link") or ""
    return bool(post.get("image") or post.get("video") or post.get("poster")
                or (post.get("domain") or "").lower() in ("gallery", "i.redd.it", "v.redd.it") or any(video.match(link) for video in (YOUTUBE_VIDEO, TWITCH_CLIP, VIDEO_FILE)))
