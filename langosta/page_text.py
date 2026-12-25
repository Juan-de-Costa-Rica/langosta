"""The article of a page that does not mark its paragraphs with <p>…</p>.

reader_view.py asks here when it finds too little itself. Two places are tried: the text
that a site adds for search engines, and the part of the page where most of the prose is.
"""
import html
import json
import re
import textwrap
from html.parser import HTMLParser

from .parse import text

MIN_PROSE = 60  # characters; shorter pieces are menus and buttons
MAX_LINKED = 0.5  # of a piece's text; more is a list of other stories
MOST = 0.75  # of the prose must be in one part of the page for that part to be the article
MAX_WALL = 0.3  # of the prose; more is a page that asks for something before it shows its text
MAX_DEPTH = 200
MAX_OPEN = 20  # inline tags at a time
MAX_PAGE = 2_000_000
MAX_CODE = 8000  # characters of one block
PLAIN_WORDS = 0.7  # of the words in a piece of a <pre>; with fewer it is code, or a table
SENTENCES = 3  # to a paragraph, when a text comes without any
SCRIPT = re.compile(r"<script\b[^<>]*>", re.I)
WALL = re.compile(r"\bcookies?\b|\bconsent\b|privacy policy|(?:sign|log) in|subscribe|javascript|(?:not|are) a robot|unusual traffic", re.I)
COMMENTS = re.compile(r"(?:^|\s)(?:comments?|comment-?list|comments?-(?:area|section|container|thread)|disqus\w*)(?:\s|$)", re.I)
PLAIN_WORD = re.compile(r"[\"'“‘(]*[^\W\d_]+(?:['’-][^\W\d_]+)*[\"'”’).,:;!?]*")
CODE_LINE = re.compile(r"(?:[{}]|\);)[ \t]*$", re.M)  # how one ends
PUNCTUATION = re.compile(r"[.,:;!?…][\"'”’)]*(?:\s|$)")
PROMPT = re.compile(r"\s*(?:[$#%+@]|--|//|/\*|>>>)")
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


class Code(str):
    """A <pre> that holds only escaped text, made here and never taken from a page as it is."""


def _as_code(plain):
    lines = [line.rstrip() for line in plain.expandtabs(4).splitlines()]
    plain = textwrap.dedent("\n".join(lines)).strip("\n")
    if len(plain) > MAX_CODE:
        plain = plain[:MAX_CODE].rpartition("\n")[0] or plain[:MAX_CODE]
        plain += "\n…"
    return Code(f"<pre>{html.escape(plain, quote=False)}</pre>")


def _is_prose(plain):
    """Whether a piece of a <pre> is a paragraph of words, as in a mail."""
    if sum(letter >= "\u2e80" for letter in plain) * 2 > len(plain):  # Chinese and the like, which put no spaces between words
        return True
    words = plain.split()
    if CODE_LINE.search(plain) or not PUNCTUATION.search(plain):
        return False
    return not PROMPT.match(plain) and sum(bool(PLAIN_WORD.fullmatch(word)) for word in words) >= PLAIN_WORDS * len(words)


def preformatted(inside):
    """The pieces of a <pre>: its code as Code, and the paragraphs of a text that was written in one as raw HTML."""
    pieces = _Pieces()
    try:
        pieces.feed(f"<pre>{inside}</pre>")
        pieces.close()
    except _TooDeep:
        return []
    return [markup for markup, _, _ in pieces.found]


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
    wall = sum(len(piece) for piece in article if WALL.search(piece) and not isinstance(piece, Code))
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
        self.found = []  # (HTML, length, number of its block); code has no length, for it is not prose
        self.in_pre = None  # (HTML, plain text, whether it is mostly links) of the pieces of the <pre> that is open
        self.is_marked_code, self.spans = False, 0  # of that <pre>
        self._start_piece()

    def _start_piece(self):
        self.html, self.plain, self.linked, self.open = [], [], 0, []

    def _end_piece(self):
        raw = "".join(self.plain)
        plain = " ".join(raw.split())
        is_linked = self.linked > MAX_LINKED * len(plain)
        markup = "".join(self.html) + "".join(f"</{tag}>" for tag in reversed(self.open))
        if self.in_pre is not None:
            self.in_pre.append((markup, raw, is_linked))
        elif len(plain) >= MIN_PROSE and not is_linked:
            self.found.append((markup, len(plain), self.around[-1].number))
        self._start_piece()

    def _end_pre(self):
        """Keeps what the <pre> held: all as one block of code, or, when some of it is prose, each run of code between the paragraphs."""
        pieces, self.in_pre = [piece for piece in self.in_pre if piece[1].strip()], None
        number, code = self.around[-1].number, []
        is_text = [_is_prose(raw) for _, raw, _ in pieces]
        lines = sum(bool(line.strip()) for _, raw, _ in pieces for line in raw.splitlines())
        is_colored = self.spans >= max(lines, 2)  # a span for each word or line
        if self.is_marked_code or is_colored or not any(is_text[i] and len(raw) >= MIN_PROSE for i, (_, raw, _) in enumerate(pieces)):
            is_text = [False] * len(pieces)
        elif len(pieces[-1][1]) < MIN_PROSE and pieces[-1][1].lstrip()[0].isupper() and not CODE_LINE.search(pieces[-1][1]):
            is_text[-1] = True  # the name under a mail
        for (markup, raw, is_linked), prose in zip([*pieces, ("", "", False)], [*is_text, True]):
            if not prose:
                code.append(raw)
                continue
            if any(letter.isalpha() for part in code for letter in part):  # else the numbers of the lines
                self.found.append((_as_code("\n\n".join(part.strip("\n") for part in code)), 0, number))
            code = []
            if len(raw) >= MIN_PROSE and not is_linked:
                self.found.append((markup, len(raw), number))

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self._break_line()
        elif tag in self.INLINE:
            self.is_marked_code |= tag == "code" and self.in_pre is not None
            self.spans += tag == "span"
            if tag in self.KEPT and len(self.open) < MAX_OPEN:
                self.html.append(self.get_starttag_text())
                self.open.append(tag)
        else:
            if self.in_pre is None:
                self._end_piece()
            else:
                self._new_line()
            if tag not in self.VOID:
                self._open_block(tag, attrs)
            if tag == "pre" and self.in_pre is None:
                self.in_pre, self.is_marked_code, self.spans = [], False, 0

    def _new_line(self):
        """Some sites put each line of their code in a block of its own."""
        if self.plain and not self.plain[-1].endswith("\n"):
            self.plain.append("\n")
            self.html.append("\n")

    def _break_line(self):
        """One <br> stays in its piece, a second one ends it."""
        if self.in_pre is not None:
            self.plain.append("\n")
            self.html.append("<br>")
        elif self.html and self.html[-1] == "<br>":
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
            if self.in_pre is None:
                self._end_piece()
            else:
                self._new_line()
            if any(block.tag == tag for block in self.around):
                while self.around.pop().tag != tag:
                    pass
            if self.in_pre is not None and not self.around[-1].is_pre:
                self._end_piece()
                self._end_pre()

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
        if self.in_pre is not None or data.strip() or (self.html and self.html[-1] != "<br>"):
            self.html.append(html.escape(data, quote=False))
            self.plain.append(data)
            if "a" in self.open:
                self.linked += len(data)

    def close(self):
        super().close()
        self._end_piece()
        if self.in_pre is not None:
            self._end_pre()

    def of_the_article(self):
        sizes, counts = [0] * len(self.parents), [0] * len(self.parents)
        for _, size, block in self.found:
            sizes[block] += size
            counts[block] += size > 0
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
