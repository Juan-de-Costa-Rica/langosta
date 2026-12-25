"""The article of a page that does not mark its paragraphs with <p>…</p>.

reader_view.py asks here when it finds too little itself. Two places are tried: the text
that a site adds for search engines, and the part of the page where most of the prose is.
"""
import html
import json
import re
from html.parser import HTMLParser

from .parse import text

MIN_PROSE = 60  # characters; shorter pieces are menus and buttons
MAX_LINKED = 0.5  # of a piece's text; more is a list of other stories
MOST = 0.75  # of the prose must be in one part of the page for that part to be the article
MAX_WALL = 0.3  # of the prose; more is a page that asks for something before it shows its text
MAX_DEPTH = 200
MAX_OPEN = 20  # inline tags at a time
MAX_PAGE = 2_000_000
SENTENCES = 3  # to a paragraph, when a text comes without any
SCRIPT = re.compile(r"<script\b[^<>]*>", re.I)
WALL = re.compile(r"\bcookies?\b|\bconsent\b|privacy policy|(?:sign|log) in|subscribe|javascript|(?:not|are) a robot|unusual traffic", re.I)
COMMENTS = re.compile(r"(?:^|\s)(?:comments?|comment-?list|comments?-(?:area|section|container|thread)|disqus\w*)(?:\s|$)", re.I)
BETWEEN_SENTENCES = re.compile(
    r"(?<=[.!?])\s+(?=[\"'“‘(A-Z0-9])"  # stops. Then
    r"|(?<=[.!?][\"'”’)])\s+(?=[\"'“‘(A-Z0-9])"  # "stops." Then
    r"|(?<=[a-z0-9]{2}[.!?])(?=[A-Z][a-z])")  # stops.Then
ABBREVIATION = re.compile(r"(?:\b(?:[A-Z]|Dr|Mr|Mrs|Ms|Prof|Gen|Sen|Rep|Gov|Lt|Col|St|Jr|Sr|No|vs|Jan|Feb|Aug|Sept?|Oct|Nov|Dec))\.$")


def declared_text(page):
    """The paragraphs, as HTML, of the longest article in the page's data for search engines."""
    bodies = [body for block in _data_blocks(page) for body in _article_bodies(block)]
    longest = html.unescape(max(bodies, key=len, default=""))
    lines = [text(line) for line in re.split(r"\n+|</p>|<br\s*/?>", longest)]
    lines = [line for line in lines if line]
    if len(lines) == 1:
        sentences = _sentences(lines[0])
        lines = [" ".join(sentences[i:i + SENTENCES]) for i in range(0, len(sentences), SENTENCES)]
    return [html.escape(line, quote=False) for line in lines]


def _data_blocks(page):
    at = 0
    while (start := SCRIPT.search(page, at)) and (end := page.find("</script", start.end())) >= 0:
        if "ld+json" in start.group().lower():
            yield page[start.end():end]
        at = end


def _article_bodies(block):
    """Every "articleBody" but those the site calls not free: they may be only the start."""
    try:
        waiting = [json.loads(block, strict=False)]
    except (ValueError, RecursionError):
        return
    while waiting:
        item = waiting.pop()
        if isinstance(item, list):
            waiting += item
        elif isinstance(item, dict):
            free = str(item.get("isAccessibleForFree", "")).lower() != "false"
            if free and isinstance(item.get("articleBody"), str):
                yield item["articleBody"]
            waiting += [value for value in item.values() if isinstance(value, (dict, list))]


def _sentences(line):
    found = []
    for piece in BETWEEN_SENTENCES.split(line):
        if found and ABBREVIATION.search(found[-1]):
            found[-1] += " " + piece
        else:
            found.append(piece)
    return found


def densest_text(page):
    """The pieces of prose, as raw HTML, in the smallest part of the page that holds most of it.

    Empty for a page that only asks for cookies, a login or a robot check.
    """
    pieces = _Pieces()
    try:
        pieces.feed(page[:MAX_PAGE])
        pieces.close()
    except _TooDeep:
        return []
    article = pieces.of_the_article()
    wall = sum(len(piece) for piece in article if WALL.search(piece))
    return article if wall <= MAX_WALL * sum(map(len, article)) else []


class _TooDeep(Exception):
    pass


class _Block:
    """An open element, with what it takes over from the one around it."""

    def __init__(self, tag, number, is_prose, is_pre):
        self.tag, self.number, self.is_prose, self.is_pre = tag, number, is_prose, is_pre


class _Pieces(HTMLParser):
    """Cuts a page into pieces of running text, and remembers in which block each one was."""

    KEPT = {"a", "b", "code", "del", "em", "i", "ins", "kbd", "strong", "sub", "sup"}
    INLINE = KEPT | {"abbr", "bdi", "big", "cite", "dfn", "font", "img", "label", "mark", "picture", "q", "s", "samp", "small", "source", "span", "time",
                     "tt", "u", "var", "wbr"}
    NOT_PROSE = {"script", "style", "noscript", "svg", "nav", "header", "footer", "aside", "button", "select", "textarea", "figure",
                 "h1", "h2", "h3", "h4", "h5", "h6", "title", "template", "iframe"}
    WHOLE_PAGE = {"html", "body", "main", "article"}  # their class may say "comments" of a page that only has some
    VOID = {"area", "base", "col", "embed", "hr", "input", "link", "meta", "track"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.around = [_Block("", 0, is_prose=True, is_pre=False)]
        self.parents = [None]  # of each block, by number; a block always has a higher number than its parent
        self.found = []  # (HTML, length, number of its block)
        self._start_piece()

    def _start_piece(self):
        self.html, self.plain, self.linked, self.open = [], [], 0, []

    def _end_piece(self):
        plain = " ".join("".join(self.plain).split())
        if len(plain) >= MIN_PROSE and self.linked <= MAX_LINKED * len(plain):
            closing = "".join(f"</{tag}>" for tag in reversed(self.open))
            self.found.append(("".join(self.html) + closing, len(plain), self.around[-1].number))
        self._start_piece()

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self._break_line()
        elif tag in self.INLINE:
            if tag in self.KEPT and len(self.open) < MAX_OPEN:
                self.html.append(self.get_starttag_text())
                self.open.append(tag)
        else:
            self._end_piece()
            if tag not in self.VOID:
                self._open_block(tag, attrs)

    def _break_line(self):
        """One <br> stays in its piece, a second one ends it."""
        if self.html and self.html[-1] == "<br>":
            self._end_piece()
        elif self.html:
            self.html.append("<br>")
            self.plain.append(" ")

    def _open_block(self, tag, attrs):
        if self.around[-1].tag == "p":  # a page may leave out </p>
            self.around.pop()
        if len(self.around) > MAX_DEPTH:
            raise _TooDeep
        outer = self.around[-1]
        names = " ".join(value or "" for name, value in attrs if name in ("class", "id"))
        is_comments = tag not in self.WHOLE_PAGE and COMMENTS.search(names)
        self.around.append(_Block(tag, len(self.parents), outer.is_prose and tag not in self.NOT_PROSE and not is_comments, outer.is_pre or tag == "pre"))
        self.parents.append(outer.number)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in self.INLINE:
            if self.open and self.open[-1] == tag:
                self.html.append(f"</{tag}>")
                self.open.pop()
        elif tag != "br" and tag not in self.VOID:
            self._end_piece()
            if any(block.tag == tag for block in self.around):
                while self.around.pop().tag != tag:
                    pass

    def handle_data(self, data):
        block = self.around[-1]
        if not block.is_prose:
            return
        first, *others = re.split(r"\n[ \t]*\n", data) if block.is_pre else [data]
        self._add(first)
        for other in others:
            self._end_piece()
            self._add(other)

    def _add(self, data):
        if data.strip() or (self.html and self.html[-1] != "<br>"):
            self.html.append(html.escape(data, quote=False))
            self.plain.append(data)
            if "a" in self.open:
                self.linked += len(data)

    def close(self):
        super().close()
        self._end_piece()

    def of_the_article(self):
        sizes, counts = [0] * len(self.parents), [0] * len(self.parents)
        for _, size, block in self.found:
            sizes[block] += size
            counts[block] += 1
        largest = {}  # the child with the most prose, by its parent
        for block in range(len(self.parents) - 1, 0, -1):
            parent = self.parents[block]
            sizes[parent] += sizes[block]
            counts[parent] += counts[block]
            if sizes[block] >= sizes[largest.get(parent, block)]:
                largest[parent] = block
        article = 0
        while (inner := largest.get(article)) and counts[inner] >= 2 and sizes[inner] >= MOST * sizes[article]:
            article = inner
        inside = [False] * len(self.parents)
        for block, parent in enumerate(self.parents):
            inside[block] = block == article or (parent is not None and inside[parent])
        return [markup for markup, _, block in self.found if inside[block]]
