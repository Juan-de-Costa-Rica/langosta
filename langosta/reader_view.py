"""A news page reduced to its article: title, author, picture and paragraphs."""
import html
import itertools
import re
import urllib.parse

from .page_text import Code, declared_text, densest_text, preformatted
from .parse import clean, text

MAX_PARAGRAPHS = 80
MAX_CODE_BLOCKS = 200  # looked at
UNREADABLE = re.compile(r"[\ufffd\x00-\x08\x0e-\x1f]")
MAX_UNREADABLE = 0.05  # of the characters; more is a packed file, not a page
ENOUGH_WORDS = 150  # with fewer, the page may keep its text somewhere else
MIN_PARAGRAPH = 60  # characters; shorter ones are captions and buttons
MAX_LABEL = 200  # a longer row of names is a sentence that lacks its stop
SHORT_PARAGRAPH = 160  # under this, a paragraph with furniture words is dropped
FURNITURE = re.compile(
    r"subscribe|newsletter|cookie|all rights reserved|sign up|log in|advertisement|follow us|share this|read more:|related:|related story|create a free account", re.I)
# Paragraphs of any length around a story that are not the story: what a page's buttons do, voices, licenses, cookies, thanks to subscribers.
NOT_THE_STORY = re.compile(
    r"arXivLabs|use the arrow keys|(?:article|story|audio)\b.{0,60}automated voice|tell google to|(?:set|add) us as (?:a )?prefer|(?:article|work|page|site|post|content|text) is licensed under a creative commons|"
    r"leave a comment$|discover all available pages|join our .{0,30}(?:discord|wechat|slack)|sign in to view|(?:readers|subscribers|members|supporters)\b.{0,60}lifeblood of|you agree to .{0,60}cookies|"
    r"want to bookmark your|try to reload the page|automatically generated using|editorial process and policies|^images for download on|^these highlights were written|"
    r"^email notifications are only sent|comments relevant and respectful|please logout and then login|fill in this survey|official websites use \.gov|secure \.gov websites|(?:\blinks\b.{0,60}|\bwe (?:may |might )?)earn (?:us )?an? (?:affiliate )?commission|limit to bookmark the|^https?://\S+$", re.I)
PRE_TAG = re.compile(r"</?pre>")  # left open inside a paragraph
MAIL_HEADER = re.compile(r"^(?:From|To|Cc|Date|Subject|Message-ID|List-Id):", re.M | re.I)
MESSAGE_ID = re.compile(r"^(?:<pre>)?(?:Message-ID|List-Id):", re.M | re.I)  # a mail has one; an example with From and To may not
CAPTION = re.compile(r"\((?:(?:Image|Photo|Picture|Credits?)(?::| by) |(?:AP|Reuters|AFP|Getty) )[^()]*\)$")
DATES = re.compile(r"(?:Published|Updated|Posted):? .{0,40}\d{4}\b.{0,60}$")
FOOTNOTE = re.compile(r"<sup>[\s,\[\]–-]*<a>[^<]*</a>(?:[\s,\[\]–-]|<a>[^<]*</a>)*</sup>|\s?\[\s*<a>\s*\w{1,3}\s*</a>(?:[\s,–-]*<a>\s*\w{1,3}\s*</a>)*\s*\]|\s?<a>\s*\[\w+\]\s*</a>|(?<=[\w.,;:!?\"”’)])<a>\d+</a>")  # its link leads nowhere here
DEAD_LINK = re.compile(r"<a>([^<]*)</a>")  # to another place on its own page
SENTENCE_END = re.compile(r"[.!?:…。！？][\"'”“’‘»«」』)\]]*$")
COMMENTS = re.compile(r"""<(div|section|ol|ul)\b(?=[^<>]*\s(?:id|class)\s*=\s*["']?(?:comments|commentlist|comment-list|disqus_thread)(?=["'\s>]))[^<>]*>""", re.I)
MIN_SUMMARY = 40  # characters
WALL = re.compile(
    r"just a moment|verify you are human|verifying (?:your )?device|client challenge|enable javascript|are you a robot|access denied|checking your browser|"
    r"once registered|already a subscriber|to (?:read|continue reading) this|create a free account", re.I)
FORMULA_TWICE = re.compile(r'<span class="katex-mathml">\s*<math\b')  # for screen readers, beside the one that is drawn
NOT_A_SUMMARY = re.compile(r"\s*Contribute to \S+ development by creating an account on GitHub\.")
ATTRIBUTE = re.compile(r"""(?<![\w:-])([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'<>]+))""")
NOT_FREE = re.compile(r"""isAccessibleForFree["']?\s*:\s*["']?false""", re.I)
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
    meta = meta_tags(page)
    whole = _without_comments(page)
    if FORMULA_TWICE.search(whole):
        whole = _without(whole, "math")
    page = whole
    page = _code_out_of_figures(page)
    for name in NOT_PROSE:
        page = _without(page, name)
    page = _without_readers(page)
    paragraphs = _marked_paragraphs(page, url)
    if _count(paragraphs) < 2 or _words(paragraphs) < ENOUGH_WORDS:
        paragraphs = _hidden_paragraphs(whole, url, paragraphs)
    paragraphs = _story_only(paragraphs)
    if _count(paragraphs) < 2:
        return None
    paragraphs = paragraphs[:MAX_PARAGRAPHS]
    title = title_of(page, meta, url)
    site = meta.get("og:site_name", "")
    return view(
        url,
        site=site.split(" | ")[0],
        title=title,
        byline=_byline(meta.get("author", ""), title, site or _host(url)),
        image=meta.get("og:image", ""),
        dek=meta.get("og:description", ""),
        paragraphs=[str(markup) for markup, _ in paragraphs],
        words=_words(paragraphs))


def start_of_page(page, url, framed=""):
    """What the page says of itself, for one that keeps its text from us; None when that is nothing.

    `framed` is the address of the page itself for a frame, which is reason enough to have a title.
    """
    meta = meta_tags(page)
    title, summary = title_of(page, meta, url), summary_of(meta)
    if is_wall(title) or not (summary or framed and title):
        return None
    paragraphs = [html.escape(summary, quote=False)] if summary else []
    found = view(url, title, paragraphs, 0, site=meta.get("og:site_name", "").split(" | ")[0], image=meta.get("og:image", ""))
    return dict(found, start_only=True, framed=framed)


def _story_only(paragraphs):
    """`paragraphs` without bylines, menus, the head of a mail, what is said twice and other furniture, and without marks of footnotes."""
    kept = []
    letters = [_letters(plain) for _, plain in paragraphs]
    for (markup, plain), own, following in zip(paragraphs, letters, [*letters[1:], ""]):
        if is_code(markup):
            if not (_is_mail_header(markup) and MESSAGE_ID.search(markup)):
                kept.append((markup, plain))
        elif not (own != following and own in following):  # a summary, and then the first paragraph with the same words
            markup = DEAD_LINK.sub(r"\1", FOOTNOTE.sub("", markup))
            if not _is_furniture(text(markup)) and not _is_mail_header(markup):
                kept.append((markup, plain))
    return kept


def _is_furniture(plain):
    return bool(NOT_THE_STORY.search(plain) or CAPTION.search(plain) or DATES.match(plain) and not SENTENCE_END.search(plain) or _is_label(plain))


def _is_mail_header(markup):
    return len(MAIL_HEADER.findall(html.unescape(markup.removeprefix("<pre>")))) > 2


def _is_label(plain):
    """Whether `plain` is names, dates or links in a row: no end of a sentence, and signs between its parts or mostly capitals."""
    if SENTENCE_END.search(plain):
        return False
    words = re.findall(r"(?<!\w)[^\W\d_]\S*", plain)
    capitals = sum(word[0].isupper() for word in words)
    return len(re.findall(r"\s[|·•»]\s", plain)) > 1 or len(plain) < MAX_LABEL and capitals >= 3 and capitals * 2 >= len(words)


def _byline(author, title, site):
    """Who wrote it, unless the page names itself there or fills in a form."""
    author = re.sub(r",(?=[^\W\d])", ", ", author)
    return "" if "|" in author or author.startswith("http") or author.lower() in (site.lower(), title.lower()) else author


def is_code(paragraph):
    """Whether a paragraph of a reader view is a block of code. Only our own make starts so."""
    return paragraph.startswith("<pre>")


def text_of_code(paragraph):
    return paragraph.removeprefix("<pre>").removesuffix("</pre>")


def title_of(page, meta, url=""):
    title = meta.get("og:title") or text(next((inside for _, inside, _ in _blocks(page, "title")), ""))
    return _without_site(title, meta.get("og:site_name", ""), _host(url))


def summary_of(meta):
    """The longest summary that the page gives of itself, or ""."""
    summary = max((meta.get(name, "") for name in ("citation_abstract", "og:description", "description", "twitter:description")), key=len)
    summary = NOT_A_SUMMARY.sub("", " ".join(html.unescape(summary).split()))
    return "" if len(summary) < MIN_SUMMARY or is_wall(summary) else summary


def is_told(summary, paragraphs):
    """Whether `paragraphs` say already what `summary` does."""
    said = _letters(text(" ".join(paragraphs)))
    return _letters(summary)[:60] in said or said[:40] in _letters(summary)


def _letters(words):
    return re.sub(r"\W+", "", words).lower()


def is_wall(words):
    """Whether `words` ask for a login or a robot check in place of a story."""
    return bool(WALL.search(words))


def is_cut(article, page):
    """Whether `article` is a teaser: short, on a page that says its text is not free."""
    return article["words"] < ENOUGH_WORDS and bool(NOT_FREE.search(page))


def _count(paragraphs):
    """How many are prose."""
    return sum(bool(plain) for _, plain in paragraphs)


def _words(paragraphs):
    return sum(len(plain.split()) for _, plain in paragraphs)


def _marked_paragraphs(page, url):
    """Those of the longest <article>, else those of the whole page."""
    scopes = [inside for _, inside, _ in _blocks(page, "article")]
    paragraphs = max((_paragraphs(scope, url) for scope in scopes), key=lambda ps: sum(len(plain) for _, plain in ps), default=[])
    return paragraphs if _count(paragraphs) >= 2 else _paragraphs(page, url)


def _hidden_paragraphs(page, url, marked):
    """The text that _marked_paragraphs cannot see, when that is more than a teaser; else `marked`."""
    declared = _prose(declared_text(page), url)
    if _words(declared) >= ENOUGH_WORDS:
        return declared
    if _count(marked) >= 2:
        return marked  # a short article; the rest of the page is about other stories
    densest = _prose(densest_text(page), url)
    return densest if _words(densest) >= ENOUGH_WORDS else marked


def _without_site(title, site, host=""):
    """The title without the site's own name at its end, as in "Bridge opens | The Harbor Post", or before a dash at its start."""
    for start in (f"{site} - ", f"{site} | "):
        if site and title.startswith(start) and len(title) > 2 * len(start):  # not "Harbor Phone - $99"
            return title[len(start):]
    for dash in (" | ", " \u2013 ", " \u2014 ", " - ", " \u00b7 ", " \u2022 "):
        own, _, end = title.rpartition(dash)
        if own and _names_site(end, site, host):
            return own.rstrip()
    return title


def _names_site(words, site, host):
    """Whether `words` are the name of the site or of a part of it, as in "CNN Politics"."""
    name, words = _letters(words), [_letters(word) for word in words.split()]
    if len(name) < 3:
        return False
    return (name in _letters(site) or all(word in _letters(host) for word in words)
            or len(words) <= 3 and len(words[0]) > 2 and words[0] in (_letters(site), host.split(".")[0]))


def picture_of(page, url):
    """The full address of the picture that the page names as its own, or ""."""
    return _full_address(meta_tags(page).get("og:image", ""), url)


def _full_address(address, url):
    try:
        address = urllib.parse.urljoin(url, address) if address else ""
    except ValueError:
        return ""
    return address if address.startswith(("http://", "https://")) else ""


def _host(url):
    return (urllib.parse.urlsplit(url).hostname or "").removeprefix("www.")


def view(url, title, paragraphs, words, site="", byline="", image="", dek=""):
    return {"url": url, "site": site or _host(url), "title": title, "byline": byline, "image": _full_address(image, url), "dek": dek,
            "paragraphs": paragraphs, "words": words}


def _paragraphs(scope, url):
    """The text in <p> and the code in <pre>, in the order of the page."""
    pieces, at = [], 0
    for start, inside, end in [*itertools.islice(_blocks(scope, "pre"), MAX_CODE_BLOCKS), (len(scope), "", len(scope))]:
        before = scope[at:start] + ("</p>" if inside else "")  # a page may leave it out before a <pre>
        pieces += [markup for _, markup, _ in _blocks(before, "p")] + (preformatted(inside) if inside else [])
        at = end
    return _prose(pieces, url)


def _without_readers(page):
    """`page` without the comments of its readers, the first such part only."""
    start = COMMENTS.search(page)
    if not start:
        return page
    depth = 0
    for tag in re.finditer(rf"<(/?){start.group(1)}\b", page[start.start():], re.I):
        depth += -1 if tag.group(1) else 1
        if depth == 0:
            return page[:start.start()] + page[start.start() + tag.end():].partition(">")[2]
    return page


def _code_out_of_figures(page):
    """`page` with each <pre> of a <figure> in place of that figure, which is dropped as a picture later."""
    kept, at = [], 0
    for start, inside, end in _blocks(page, "figure"):
        if code := "".join(f"<pre>{code}</pre>" for _, code, _ in _blocks(inside, "pre")):
            kept += page[at:start], code
            at = end
    return "".join([*kept, page[at:]])


def _prose(pieces, url):
    """[(safe HTML, plain text)] of the pieces that read like prose."""
    found = []
    for markup in pieces:
        if isinstance(markup, Code):
            found.append((markup, ""))
            continue
        plain = text(markup)
        if len(plain) >= MIN_PARAGRAPH and not (len(plain) < SHORT_PARAGRAPH and FURNITURE.search(plain)):
            found.append((PRE_TAG.sub("", clean(markup, url)), plain))
    return found


def meta_tags(page):
    """{name or property: content}, the first of each."""
    found = {}
    for tag in re.findall(r"<meta\b([^<>]*)>", page, re.I):
        attributes = {name.lower(): double or single or bare for name, double, single, bare in ATTRIBUTE.findall(tag)}
        name = (attributes.get("property") or attributes.get("name") or "").lower()
        if name and attributes.get("content"):
            found.setdefault(name, html.unescape(attributes["content"]).strip())
    return found
