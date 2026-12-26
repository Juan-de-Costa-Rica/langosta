"""Finding posts that tell the same news, and the stories that lead the list."""
import re
import unicodedata
import urllib.parse
from collections import Counter

from .posts import is_outside

MIN_SHARED_WORDS = 3
SHARE_IN_SUB = 0.6  # of the shorter title's words, for two posts of one sub
SHARE_ACROSS_SUBS = 0.3
BIG_SUBS = 2  # subs that must be busier than usual with a story to make it big news
BIG_COMMENTS = 200
MAX_OTHERS = 4  # other posts of a story on its page; each is one more request to Reddit

# Words that do not tell which news a title is about, in English and Spanish.
COMMON_WORDS = frozenset("""
the and for with from into onto over under about after before amid than then that this these those
its it's you your our their his her they them she him who what why how when where which while
are was were been being has have had does did will would can could should may might must
not but yet just only also more most all any some very much many new says say said says
thread megathread discussion general daily weekly monthly question questions
monday tuesday wednesday thursday friday saturday sunday
january february march april may june july august september october november december
one two three first last next day year week month time today tonight now ago still back even
like here there get got out off make made way thing people know think want need going see look
good best big help use using anyone someone everyone every other really actually right left
que los las con para por una uno del como pero sin mas este esta eso hay muy todo cuando donde
tambien despues segun estan son fue ser sobre entre desde hasta porque ano sus les nos solo cada
""".split())
# Words in so many headlines that they cannot show, alone or with a number, that two titles tell the same news.
GENERAL_WORDS = frozenset("""
trump donald president country countrie state national world global american man men woman women guy adult human kid kids
old young long high low large larger largest small bigger biggest major massive single whole entire half full real free
take took taking work working worker stop found find feel used keep getting gets show same tell told come came coming
turn turning run running lost lose let give gave start started starting open leave call called set put happen happened
understand reveal reportedly report warn claim expect expected likely possible potential finally exactly literally completely
without down away again never ever already because something else during since until around behind against near between through across far
cant dont didnt doesnt isnt wont ive youre theyre own company companie study studie research researcher reason cause problem issue number
days hour minute second night home life level part point end top hand million billion trillion percent
four five six seven eight nine ten third several less least few update post video photo christma holiday eve
""".split())
MIN_TELLING_WORDS = 2
SHARE_OF_ONE_TITLE = 0.8  # two titles this close are one title, whatever their words
TRACKING = re.compile(
    r"utm_.*|__source|ref|ref_src|reflink|st|smid|cmpid|fbclid|gclid|share|accesstoken|gift|giftcode|guccounter|si|feature", re.I)
SHARED_FROM = ("youtube.com", "x.com", "twitter.com")  # here "t" and "s" say who shared it or when to start; a forum names its page with them


def story_words(title):
    """The words of a title that tell its news: no common words, accents, years or ordinals, plurals cut."""
    title = "".join(c for c in unicodedata.normalize("NFKD", title.lower()) if not unicodedata.combining(c))
    title = re.sub(r"['’]s\b", "", title).replace("'", "").replace("’", "")
    words = set()
    for word in re.findall(r"[a-z0-9]+", title):
        if word in COMMON_WORDS or re.fullmatch(r"20\d\d|\d+(st|nd|rd|th)", word) or (len(word) < 3 and not word.isdigit()):
            continue
        if len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        if word not in COMMON_WORDS:
            words.add(word)
    return words


def page_key(url):
    """A key that two links to the same page share: no scheme, www, tracking or fragment. "" for no link."""
    if not url:
        return ""
    parts = urllib.parse.urlsplit(url.strip())
    host = re.sub(r"^(www|m|amp|mobile)\.", "", parts.netloc.lower())
    if host == "youtu.be":
        return page_key(f"https://youtube.com/watch?v={parts.path.strip('/')}")
    query = urllib.parse.urlencode([(k, v) for k, v in urllib.parse.parse_qsl(parts.query)
                                    if not TRACKING.fullmatch(k) and not (host in SHARED_FROM and k in ("s", "t"))])
    return host + parts.path.rstrip("/") + ("?" + query if query else "")


def outside_page(url):
    return page_key(url) if is_outside(url) else ""


def group_stories(posts):
    """Split `posts` into lists that tell the same news.

    Two posts belong together when they link the same page or share enough title words.
    """
    parent = list(range(len(posts)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    words = [story_words(p.get("title", "")) for p in posts]
    subs = [p.get("sub", "").lower() for p in posts]
    by_link, by_word = {}, {}
    for i, post in enumerate(posts):
        link = page_key(post.get("link", ""))
        if link:
            parent[root(i)] = root(by_link.setdefault(link, i))
        shared_with = Counter(j for word in words[i] for j in by_word.get(word, ()))
        for j, shared in shared_with.items():
            if shared >= MIN_SHARED_WORDS and _same_news(words[i], words[j], subs[i], subs[j]):
                parent[root(i)] = root(j)
        for word in words[i]:
            by_word.setdefault(word, []).append(i)
    groups = {}
    for i, post in enumerate(posts):
        groups.setdefault(root(i), []).append(post)
    return list(groups.values())


def _same_news(words, other_words, sub, other_sub):
    shared = words & other_words
    share = SHARE_ACROSS_SUBS
    if sub == other_sub:
        # Every post of a sub is about the sub, so its name proves nothing.
        shared = {word for word in shared if word not in sub}
        share = SHARE_IN_SUB
    shorter, longer = sorted((len(words), len(other_words)))
    if len(shared) < MIN_SHARED_WORDS or len(shared) < share * shorter:
        return False
    telling = [word for word in shared if word not in GENERAL_WORDS and not word.isdigit()]
    return len(telling) >= MIN_TELLING_WORDS or len(shared) >= SHARE_OF_ONE_TITLE * longer


def about_others(post, others):
    """What a list row says about the story's other posts: their subs, comments and sources."""
    comments_by_sub, names = Counter(), {}
    for other in others:
        sub = other["sub"].lower()
        if sub != post["sub"].lower():
            comments_by_sub[sub] += other["comments_n"]
            names.setdefault(sub, other["sub"])
    return {
        "also": [names[sub] for sub, _ in comments_by_sub.most_common()],
        "also_n": sum(o["comments_n"] for o in others),
        "also_threads": len(others),
        "also_src": _other_sources(post, others),
    }


def _other_sources(post, others):
    seen = {outside_page(post.get("link", ""))}
    sources = []
    for other in others:
        key = outside_page(other.get("link", ""))
        domain = other.get("domain") or key.split("/")[0]
        if not key and (other.get("video") or other.get("image")):
            key, domain = other["id"], "GIF" if other.get("gif") else "video" if other.get("video") else "picture"
        if key and key not in seen:
            seen.add(key)
            sources.append({"sub": other["sub"], "domain": domain})
    return sources


def source_row(post, other):
    """One of a story's other posts, as the page of `post` shows it."""
    page = outside_page(other.get("link", ""))
    row = {name: other.get(name, "") for name in ("id", "sub", "title", "domain", "link", "image")}
    return dict(row, comments_n=other["comments_n"], video=bool(other.get("video")), gif=bool(other.get("gif")), page=page,
                same_page=page != "" and page == outside_page(post.get("link", "")))


def big_news(stories, usual, used_subs, places):
    """The stories several subs are busy with, most comments first, at most one per sub.

    `stories` is [(all posts of the story, the post that stands for it)]. Returns the
    standing posts with "top_why".
    """
    found = []
    for posts, post in stories:
        busy = {p["sub"].lower() for p in posts if p["comments_n"] >= max(10, usual.get(p["sub"].lower(), 10))}
        comments = sum(p["comments_n"] for p in posts)
        if len(busy) >= BIG_SUBS and comments >= BIG_COMMENTS:
            found.append((comments, post["rank"], dict(post, big=True, top_why=f"Talked about in {len(busy)} subs · {comments:,} comments")))
    leads, used = [], set(used_subs)
    for _, _, post in sorted(found, key=lambda entry: entry[:2], reverse=True):
        if len(leads) < places and post["sub"].lower() not in used:
            used.add(post["sub"].lower())
            leads.append(post)
    return leads


def pick_for_you(posts, current):
    """The post that stands out most for the reader, and the note to pass as `current` next time.

    The pick stays until a post that was not there at the time beats it. Without that, every
    click would move it, because reading changes the ranks.
    """
    if not posts:
        return None, current
    best = max(posts, key=lambda p: p["rank"])
    current = current or {"id": "", "seen": []}
    kept = next((p for p in posts if p["id"] == current["id"]), None)
    if kept and (best["id"] in current["seen"] or best["rank"] <= kept["rank"]):
        return kept, current
    return best, {"id": best["id"], "seen": [p["id"] for p in posts]}
