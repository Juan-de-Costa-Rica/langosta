"""A news page reduced to its article: title, author, picture and paragraphs."""
import html
import re
import urllib.parse

from .page_text import declared_text, densest_text
from .parse import clean, text

MAX_PARAGRAPHS = 80
UNREADABLE = re.compile(r"[\ufffd\x00-\x08\x0e-\x1f]")
MAX_UNREADABLE = 0.05  # of the characters; more is a packed file, not a page
ENOUGH_WORDS = 150  # with fewer, the page may keep its text somewhere else
MIN_PARAGRAPH = 60  # characters; shorter ones are captions and buttons
SHORT_PARAGRAPH = 160  # under this, a paragraph with furniture words is dropped
FURNITURE = re.compile(
    r"subscribe|newsletter|cookie|all rights reserved|sign up|log in|advertisement|follow us|share this|read more:|related:", re.I)
NOT_PROSE = ("script", "style", "noscript", "svg", "nav", "header", "footer", "aside", "form", "figure")


def _blocks(page, name):
    """(start, inside, end) of each <name>…</name>, not nested ones. One pass, however broken the page is."""
    opening = re.compile(rf"<{name}\b[^<>]*>", re.I)
    closing = re.compile(rf"</{name}\s*>", re.I)
    at = 0
    while (start := opening.search(page, at)) and (end := closing.search(page, start.end())):
        yield start.start(), page[start.end():end.start()], end.end()
        at = end.end()


def _without(page, name):
    kept, at = [], 0
    for start, _, end in _blocks(page, name):
        kept.append(page[at:start])
        at = end
    return " ".join([*kept, page[at:]])


def _without_comments(page):
    kept, at = [], 0
    while (start := page.find("<!--", at)) >= 0 and (end := page.find("-->", start)) >= 0:
        kept.append(page[at:start])
        at = end + 3
    return " ".join([*kept, page[at:]])


def extract(page, url):
    """The reader view of `page`, or None when it holds no article."""
    start = page[:20_000]
    if len(UNREADABLE.findall(start)) > MAX_UNREADABLE * len(start):
        return None
    meta = _meta_tags(page)
    whole = _without_comments(page)
    page = whole
    for name in NOT_PROSE:
        page = _without(page, name)
    paragraphs = _marked_paragraphs(page, url)
    if len(paragraphs) < 2 or _words(paragraphs) < ENOUGH_WORDS:
        paragraphs = _hidden_paragraphs(whole, url, paragraphs)
    if len(paragraphs) < 2:
        return None
    paragraphs = paragraphs[:MAX_PARAGRAPHS]
    title = next((inside for _, inside, _ in _blocks(page, "title")), "")
    site = meta.get("og:site_name", "")
    return view(
        url,
        site=site.split(" | ")[0],
        title=_without_site(meta.get("og:title") or text(title), site),
        byline=re.sub(r",(?=[^\W\d])", ", ", meta.get("author", "")),
        image=meta.get("og:image", ""),
        dek=meta.get("og:description", ""),
        paragraphs=[markup for markup, _ in paragraphs],
        words=_words(paragraphs))


def _words(paragraphs):
    return sum(len(plain.split()) for _, plain in paragraphs)


def _marked_paragraphs(page, url):
    """Those of the longest <article>, else those of the whole page."""
    scopes = [inside for _, inside, _ in _blocks(page, "article")]
    paragraphs = max((_paragraphs(scope, url) for scope in scopes), key=lambda ps: sum(len(plain) for _, plain in ps), default=[])
    return paragraphs if len(paragraphs) >= 2 else _paragraphs(page, url)


def _hidden_paragraphs(page, url, marked):
    """The text that _marked_paragraphs cannot see, when that is more than a teaser; else `marked`."""
    declared = _prose(declared_text(page), url)
    if _words(declared) >= ENOUGH_WORDS:
        return declared
    if len(marked) >= 2:
        return marked  # a short article; the rest of the page is about other stories
    densest = _prose(densest_text(page), url)
    return densest if _words(densest) >= ENOUGH_WORDS else marked


def _without_site(title, site):
    """The title without the site's own name at its end, as in "Bridge opens | The Harbor Post"."""
    for dash in (" | ", " \u2013 ", " \u2014 ", " - "):
        own, _, end = title.rpartition(dash)
        if own and len(end) > 2 and end.lower() in site.lower():
            return own
    return title


def picture_of(page, url):
    """The full address of the picture that the page names as its own, or ""."""
    return _full_address(_meta_tags(page).get("og:image", ""), url)


def _full_address(address, url):
    try:
        address = urllib.parse.urljoin(url, address) if address else ""
    except ValueError:
        return ""
    return address if address.startswith(("http://", "https://")) else ""


def view(url, title, paragraphs, words, site="", byline="", image="", dek=""):
    host = (urllib.parse.urlsplit(url).hostname or "").removeprefix("www.")
    return {"url": url, "site": site or host, "title": title, "byline": byline, "image": _full_address(image, url), "dek": dek,
            "paragraphs": paragraphs, "words": words}


def _paragraphs(scope, url):
    return _prose((markup for _, markup, _ in _blocks(scope, "p")), url)


def _prose(pieces, url):
    """[(safe HTML, plain text)] of the pieces that read like prose."""
    found = []
    for markup in pieces:
        plain = text(markup)
        if len(plain) >= MIN_PARAGRAPH and not (len(plain) < SHORT_PARAGRAPH and FURNITURE.search(plain)):
            found.append((clean(markup, url), plain))
    return found


def _meta_tags(page):
    """{name or property: content}, the first of each."""
    found = {}
    for tag in re.findall(r"<meta\b([^<>]*)>", page, re.I):
        attributes = {name.lower(): double or single for name, double, single in re.findall(r"(?<![\w:-])([\w:-]+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", tag)}
        name = (attributes.get("property") or attributes.get("name") or "").lower()
        if name and attributes.get("content"):
            found.setdefault(name, html.unescape(attributes["content"]).strip())
    return found
