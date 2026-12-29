"""redlib's pages as data."""
import html
import re
import urllib.parse
from html.parser import HTMLParser


def text(fragment):
    """The plain text of an HTML fragment, whitespace squeezed."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^<>]+>", " ", fragment or ""))).strip()


def _first(pattern, s, group=1):
    """The first match of `pattern`, or ""."""
    m = re.search(pattern, s, re.S)
    return m.group(group) if m else ""


def _link(url):
    """`url` when it is a web address or a Reddit path that Python can read, else ""."""
    url = html.unescape(url)
    try:
        urllib.parse.urlsplit(url)
    except ValueError:
        return ""
    return url if url.startswith(("https://", "http://", "/")) else ""


def _balanced_div(s, start):
    """The <div> that opens at `start`, through its matching </div>."""
    depth = 0
    for m in re.finditer(r"<div\b|</div>", s[start:]):
        depth += 1 if m.group(0) == "<div" else -1
        if depth == 0:
            return s[start:start + m.end()]
    return s[start:]


class _Clean(HTMLParser):
    """Keeps formatting tags, http(s) and site-relative links, and pictures. Drops everything else."""

    KEEP = {"p", "br", "em", "strong", "b", "i", "del", "s", "code", "pre", "blockquote", "ul", "ol", "li",
            "a", "sup", "sub", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "table", "thead", "tbody", "tr", "th", "td", "img",
            "figure", "figcaption", "span"}
    VOID = {"br", "hr", "img"}

    def __init__(self, base=""):
        super().__init__(convert_charrefs=True)
        self.base = base
        self.out, self.skip = [], 0

    def _url(self, u):
        u = (u or "").strip()
        if self.base and u and not u.startswith("#"):
            try:
                u = urllib.parse.urljoin(self.base, u)
            except ValueError:
                return ""
        return u if u.startswith(("https://", "http://", "/")) and not u.startswith("//") else ""

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "iframe", "object", "svg"):
            self.skip += 1
            return
        if self.skip or tag not in self.KEEP:
            return
        a = dict(attrs)
        extra = ""
        if tag == "a":
            href = self._url(a.get("href"))
            if href:
                extra = f' href="{html.escape(href, quote=True)}"'
            if href.startswith("/giphy/"):  # redlib puts a video in this link, and nothing else
                self.out.append(f'<a{extra}><img src="{html.escape(href, quote=True)}" loading="lazy" alt="GIF">')
                return
        elif tag == "img":
            src = self._url(a.get("src"))
            if not src:
                return
            extra = f' src="{html.escape(src, quote=True)}" loading="lazy" alt=""'
        self.out.append(f"<{tag}{extra}>")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "iframe", "object", "svg"):
            self.skip = max(0, self.skip - 1)
            return
        if not self.skip and tag in self.KEEP and tag not in self.VOID:
            self.out.append(f"</{tag}>")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(html.escape(data, quote=False))


def clean(fragment, base=""):
    """HTML reduced to what is safe to show. `base` is the address that relative links belong to."""
    c = _Clean(base)
    c.feed(fragment or "")
    c.close()
    return "".join(c.out).strip()


def _picture(source):
    """The address in a src attribute, or "": redlib passes on words such as "image" that Reddit puts in place of one."""
    source = html.unescape(source)
    return source if source.startswith(("/", "http://", "https://")) else ""


def _listed_media(kind, thumb):
    """What redlib's compact layout says of a post's own media: the label ("image", "gif", "video") and a small picture."""
    file = re.match(r"/preview/pre/([\w-]+\.\w+)\?", thumb)
    return {
        "image": f"/img/{file.group(1)}" if kind == "image" and file else "",
        "video": kind in ("gif", "video"),
        "gif": kind == "gif",
        "poster": thumb if kind in ("gif", "video") else ""}


def listing(page):
    """Every post of a listing page in redlib's compact layout, in page order."""
    out = []
    for m in re.finditer(r'<div class="post[^"]*" id="([a-z0-9]+)">(.*?)<div class="post_footer">(.*?)</div>', page, re.S):
        pid, body, footer = m.groups()
        title_html = _first(r'<h2 class="post_title">(.*?)</h2>', body)
        path = html.unescape(_first(r'<a href="(/r/[^"]*/comments/[^"]*)"', title_html))
        title = text(_first(r'<a href="/r/[^"]*/comments/[^"]*">(.*?)</a>', title_html))
        if not title or not path:
            continue
        thumb = _picture(_first(r'class="post_thumbnail(?! no_thumbnail)[^"]*".*?<img[^>]*src="([^"]+)"', body))
        label = text(_first(r'class="post_thumbnail[^"]*".*?<span>([^<]*)</span>', body))
        link = _link(_first(r'<a class="post_thumbnail[^"]*" href="(https?://[^"]+)"', body))
        out.append({
            "id": pid,
            "sub": _first(r'class="post_subreddit"[^>]*>r/([^<]+)<', body),
            "author": _first(r'class="post_author[^"]*"[^>]*>u/([^<]+)<', body),
            "age": _first(r'class="created"[^>]*>([^<]+)<', body),
            "when": _first(r'class="created" title="([^"]+)"', body),
            "flair": text(_first(r'class="post_flair".*?<span>(.*?)</span>', body)),
            "title": title,
            "path": path,
            "domain": label if link or label == "gallery" else "",
            "link": link,
            "thumb": thumb,
            **_listed_media("" if link else label, thumb),
            "nsfw": 'class="nsfw"' in body or "post_nsfw" in body,
            "comments": text(_first(r'class="post_comments"[^>]*>(.*?)</a>', footer)).replace(" comments", "").replace(" comment", ""),
            "comments_n": int(_first(r'class="post_comments" title="(\d+)', footer) or 0),
            "score_n": int(_first(r'class="post_score" title="(-?\d+)"', body) or 0),
        })
    return out


def light_gifs(page):
    """{post id: the light, silent video of its GIF, with a still and the size}, from a listing in redlib's card layout."""
    found = {}
    for pid, body in re.findall(r'<div class="post[^"]*" id="([a-z0-9]+)">(.*?)<div class="post_footer">', page, re.S):
        tag = _first(r'(<video class="post_media_video[^"]*post_media_gif.*?</video>)', body)
        if tag:
            facts = _video(tag)
            found[pid] = {name: facts[name] for name in ("video", "poster", "width", "height")}
    return found


def next_page(page):
    """The query string of the next page, or ""."""
    return html.unescape(_first(r'href="(\?[^"]*after=t3_[a-z0-9]+[^"]*)"', page))


def count(shown):
    """The number in "1.8k comments"; 0 when there is none."""
    m = re.match(r"\s*([\d.]+)\s*([km]?)\b", shown or "", re.I)
    return round(float(m.group(1)) * {"": 1, "k": 1000, "m": 1000000}[m.group(2).lower()]) if m else 0


def _video(top):
    """The post's video: the plain file, its HLS stream when it has one, the still picture and the size."""
    tag = _first(r'(<video class="post_media_video.*?</video>)', top)
    opening = tag.split(">")[0]
    return {
        "video": html.unescape(_first(r' src="([^"]+)"', opening) or _first(r'<source src="([^"]+)" type="video/mp4"', tag)),
        "hls": html.unescape(_first(r'<source src="(/hls/[^"]+)"', tag)),
        "poster": html.unescape(_first(r' poster="([^"]+)"', opening)),
        "width": int(_first(r' width="(\d+)"', opening) or 0),
        "height": int(_first(r' height="(\d+)"', opening) or 0),
    }


def _post(top):
    body_at = top.find('<div class="post_body')
    body = _balanced_div(top, body_at) if body_at >= 0 else ""
    gallery_html = _first(r'<div class="gallery">(.*?)</div>\s*</div>', top) or _first(r'<div class="gallery">(.*?)</div>', top)
    return {
        "sub": _first(r'class="post_subreddit"[^>]*>r/([^<]+)<', top),
        "author": _first(r'class="post_author[^"]*"[^>]*>u/([^<]+)<', top),
        "age": _first(r'class="created"[^>]*>([^<]+)<', top),
        "when": _first(r'class="created" title="([^"]+)"', top),
        # The heading holds the flair too.
        "title": text(re.sub(r'<a[^>]*class="post_flair".*?</a>', "", _first(r'<h1 class="post_title">(.*?)</h1>', top), flags=re.S)),
        "flair": text(_first(r'class="post_flair".*?<span>(.*?)</span>', top)),
        "score": text(_first(r'<div class="post_score"[^>]*>(.*?)<span', top)),
        "link": _link(_first(r'<a id="post_url" href="([^"]+)"', top)),
        "body": clean(body),
        "image": _picture(_first(r'class="post_media_image"[^>]*>\s*<img[^>]*src="([^"]+)"', top)),
        **_video(top),
        "gallery": [html.unescape(u) for u in re.findall(r'<figure>\s*<a href="([^"]+)"', gallery_html)],
    }


def _comments(s, op, max_top=60, max_depth=6, max_total=400):
    """The comments in page order, each with its reply depth.

    Comment bodies hold blockquotes of their own, so a stack tells those from reply nesting.
    """
    out, stack, tops = [], [], 0
    for m in re.finditer(r'<blockquote class="replies">|<blockquote\b[^>]*>|</blockquote>|<div id="([a-z0-9]+)" class="comment"[^>]*>', s):
        tok = m.group(0)
        if tok.startswith('<blockquote class="replies"'):
            stack.append(True)
        elif tok.startswith("<blockquote"):
            stack.append(False)
        elif tok == "</blockquote>":
            if stack:
                stack.pop()
        else:
            depth = sum(stack)
            if depth == 0:
                tops += 1
                if tops > max_top:
                    break
            if depth > max_depth or len(out) >= max_total:
                continue
            c = _balanced_div(s, m.start())
            cut = c.find('<blockquote class="replies">')
            c = c[:cut] if cut >= 0 else c
            body_at = c.find('<div class="comment_body')
            author = _first(r'class="comment_author[^"]*"[^>]*>u/([^<]+)<', c)
            score = _first(r'class="comment_score" title="([^"]*)"', c)
            # A pinned comment comes first, and Reddit hides its score. One that a moderator pinned is a notice, whoever's name it has.
            is_pinned = not out and score == "Hidden" and 'class="comment_author moderator' in c
            out.append({
                "id": m.group(1),
                "depth": depth,
                "author": author,
                "op": bool(author) and author == op,
                "bot": is_pinned or author in ("AutoModerator", "VisualMod") or re.search(r"(?<!ro)bot$", author, re.I) is not None,  # "HappyRobot" is a person's kind of name
                "age": _first(r'class="created"[^>]*>([^<]+)<', c),
                "score": text(_first(r'class="comment_score"[^>]*>(.*?)</p>', c)),
                "score_n": int(score) if re.fullmatch(r"-?\d+", score) else 0,
                "flair": text(_first(r'class="author_flair"[^>]*>(.*?)</', c)),
                "body": clean(_balanced_div(c, body_at)) if body_at >= 0 else "",
            })
    return out


def is_on_reddit(link):
    """Whether `link` leads to Reddit itself, so there is no article to read."""
    return "reddit.com" in link or link.startswith("/")


def thread(page):
    """A thread page as {"post", "comments"}. Raises ValueError when the page shows no post."""
    split = page.find('<div id="comments">')
    top = page if split < 0 else page[:split]
    post = _post(top)
    post["comments_n"] = count(_first(r'id="comment_count">([^<]*)<', page))
    if not post["title"]:
        raise ValueError("not a thread page: " + text(_first(r"<title>(.*?)</title>", page))[:120])
    post["kind"] = ("video" if post["video"] else "image" if post["image"] or post["gallery"]
                    else "article" if post["link"] and not is_on_reddit(post["link"]) else "text")
    return {"post": post, "comments": _comments(page[split:], post["author"]) if split >= 0 else []}
