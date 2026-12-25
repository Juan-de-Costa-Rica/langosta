"""What the Hacker News paper shows of a linked page: its picture, how it starts, and whether its site lets us show the page itself.

Only the start is kept, because the whole text belongs to the site. Where the site allows it, a click
shows its own page inside ours (`paper.js`). Pictures need Pillow and PDFs need pypdf; without them the
paper is made without those.
"""
import html
import io
import re
import threading
import urllib.error
import urllib.parse

from langosta.articles import readable_address, wayback_copy, x_post
from langosta.parse import text
from langosta.reader_view import extract, is_told, is_wall, meta_tags, summary_of, title_of, view
from langosta.web_client import MAX_PAGE_BYTES, frame_address, public_opener, read_text, request, time_limit

try:
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = 60_000_000
except ImportError:
    Image = None
try:
    import pypdf
except ImportError:
    pypdf = None

START_WORDS = 130  # paragraphs are added until there are this many
MAX_PARAGRAPH = 170  # words
MAX_PDF_BYTES = 40_000_000
MIN_PICTURE = (300, 150)
LARGE, SMALL = (1000, 1000), (260, 260)
PICTURE = object()  # the link leads to a picture
REDDIT = ("reddit.com", "redd.it")
PLAYERS = ("youtube.com", "youtu.be")  # the app plays these itself
NO_PICTURES = ("opengraph.githubassets.com", "avatars.githubusercontent.com")  # the title as a picture, and faces
ATTRIBUTE = re.compile(r"""([\w:-]+)\s*=\s*("[^"]*"|'[^']*'|[^\s"'>]+)""")
OUR_NAME = {"User-Agent": "langosta-paper/1 (+https://langosta.online/hn/)"}  # some sites refuse a browser from a data center and let a named reader in
# Paragraphs around a story that are not the story: what a page's buttons do, voices, licenses, cookies, thanks to subscribers.
FURNITURE = re.compile(
    r"arXivLabs|use the arrow keys|automated voice|tell google to|set us as (?:a )?prefer|licensed under a creative commons|"
    r"leave a comment$|discover all available pages|join our .{0,30}(?:discord|wechat|slack)|sign in to view|lifeblood of|you agree to .{0,60}cookies", re.I)
MAIL_HEADER = re.compile(r"^(?:From|To|Cc|Date|Subject|Message-ID|List-Id):", re.M | re.I)
FOOTNOTE = re.compile(r"<sup>(?:[\s,\[\]]|<a>[^<]*</a>)*</sup>|<a>\W*\d+\W*</a>")  # its link leads nowhere here
SENTENCE_END = re.compile(r"[.!?:…。！？][\"'”“’‘»«」』)\]]*$")
KEEPS_OUT = re.compile(r"^if you are an AI scraper|^your browser is suspiciously", re.I)  # said to us in place of the page
CUT_SHORT = ("...", "…")
SEPARATOR = re.compile(r" [|·•—–»-]+ |: ")
HN_NOTE = re.compile(r"(?:\s*[(\[](?:\d{4}|pdf|video|audio)[)\]])+$", re.I)
LEAVES_FRAME = re.compile(r"\btop\.location(?:\.href)?\s*=(?!=)|\btop\.location\.(?:replace|assign)\(")  # a page that will not stay in a frame
_archive = threading.Lock()  # archive.org turns away who asks in parallel


def read(url):
    """The start of the page at `url` as a reader view, with `framed` and `pictures`; {"error": why} when nothing of it can be had."""
    host = (urllib.parse.urlsplit(url).hostname or "").removeprefix("www.")
    if host in PLAYERS or host.endswith(".youtube.com"):
        video = re.search(r"(?:v=|youtu\.be/|/shorts/|/live/)([\w-]{11})", url)
        return {"error": "not an article", "pictures": [f"https://i.ytimg.com/vi/{video.group(1)}/hqdefault.jpg"] if video else []}
    if host in ("x.com", "twitter.com"):
        return dict(x_post(url), framed="", pictures=[])
    if any(host == site or host.endswith("." + site) for site in REDDIT):
        return {"error": "Reddit shows this only on its own site", "pictures": []}
    address = readable_address(url)
    try:
        try:
            page, framed = _fetch(address)
        except urllib.error.HTTPError:
            page, _ = _fetch(address, OUR_NAME)
            framed = ""  # it would refuse the reader's browser too
    except Exception as error:
        code = getattr(error, "code", None)
        return _saved_copy(url) or {"error": f"the site refused ({code})" if code else "the site did not answer"}
    if page is PICTURE:
        return dict(view(url, "", [], 0), start_only=True, framed=framed, pictures=[url])
    if isinstance(page, bytes):
        return _pdf(page, url)
    if LEAVES_FRAME.search(page):
        framed = ""
    found = _start(page, url)
    if not found["paragraphs"]:
        found = _saved_copy(url) or found
    if not found["paragraphs"] and not framed and not found["pictures"]:
        return {"error": "its page has no text to show", "pictures": found["pictures"]}
    return dict(found, framed=framed)


def _fetch(url, name=None):
    """(the page as text, a PDF as bytes or PICTURE, its address for a frame on our site or "")."""
    with time_limit(), public_opener().open(request(url, {"Accept": "text/html,application/xhtml+xml,*/*;q=0.8", **(name or {})}), timeout=20) as response:
        headers = response.headers
        kind = headers.get_content_type()
        if kind == "application/pdf":
            return response.read(MAX_PDF_BYTES), ""
        if kind.startswith("image/"):
            return PICTURE, ""
        return read_text(response), frame_address(response) if response.status == 200 else ""  # 202 is a robot check


def _start(page, url):
    """How the page starts: the summary it gives of itself, then its first paragraphs."""
    meta = meta_tags(page)
    article = extract(page, url)
    pictures = [meta.get("og:image", ""), meta.get("twitter:image", ""), *_pictures_in(page)]
    pictures = [urllib.parse.urljoin(url, html.unescape(picture)) for picture in pictures if picture]
    if article and any(KEEPS_OUT.search(text(said)) for said in (article["title"], article["paragraphs"][0])):
        return dict(view(url, "", [], 0), start_only=True, pictures=[])
    summary = summary_of(meta)
    paragraphs = _story_only(article["paragraphs"]) if article else []
    if paragraphs and not _asks_first(article):
        paragraphs = _first(paragraphs)
        dek = "" if _is_repeated(summary, article["title"], paragraphs) else summary
        return dict(article, paragraphs=paragraphs, dek=dek, byline=_byline(article), image="", start_only=True, pictures=pictures)
    return dict(view(url, title_of(page, meta), [html.escape(summary)] if summary else [], 0, site=meta.get("og:site_name", "")), start_only=True, pictures=pictures)


def _story_only(paragraphs):
    """`paragraphs` without bylines, menus, the head of a mail and other furniture, and without marks of footnotes."""
    kept = []
    for paragraph in paragraphs:
        plain = text(paragraph)
        if not (FURNITURE.search(plain) or _is_label(plain) or len(MAIL_HEADER.findall(html.unescape(paragraph))) > 2):
            kept.append(FOOTNOTE.sub("", paragraph))
    return kept


def _is_label(plain):
    """Whether `plain` is names, dates or links in a row: no end of a sentence, and signs between its parts or mostly capitals."""
    if SENTENCE_END.search(plain):
        return False
    words = re.findall(r"(?<!\w)[^\W\d_]\S*", plain)
    capitals = sum(word[0].isupper() for word in words)
    return len(re.findall(r"\s[|·•>]\s", plain)) > 1 or capitals >= 3 and capitals * 2 >= len(words)


def _is_repeated(summary, title, paragraphs):
    """Whether a reader of the title and the paragraphs learns nothing from `summary`, or it stops in the middle."""
    if summary.endswith(CUT_SHORT) or is_told(summary, paragraphs) or _letters(summary)[:40] in _letters(title):
        return True
    said, told = _threes(text(" ".join(paragraphs))), _threes(summary)
    return bool(told) and len(told & said) * 2 >= len(told)


def _threes(words):
    """Every three words that follow each other."""
    words = re.findall(r"\w+", words.lower())
    return set(zip(words, words[1:], words[2:]))


def _byline(article):
    """Who wrote it, unless the page names itself there or fills in a form."""
    byline = article["byline"]
    return "" if "|" in byline or byline.startswith("http") or byline.lower() in (article["site"].lower(), article["title"].lower()) else byline


def title_for(title, story):
    """The title of an article, without what its site puts around the title that the story has on Hacker News."""
    plain = HN_NOTE.sub("", story)
    if not title or " " not in title and "_" in title:  # none, or the name of a file
        return plain
    title, letters = " ".join(title.split()), _letters(plain)
    return plain if any(_letters(part) == letters for part in _parts(title)) else title


def _parts(title):
    """Every run of parts of `title` between its separators. What follows a colon belongs to the part before it."""
    cuts = list(SEPARATOR.finditer(title))[:8]
    starts, ends = [0, *(cut.end() for cut in cuts)], [*(len(title) if cut.group()[0] == ":" else cut.start() for cut in cuts), len(title)]
    return [title[start:end] for i, start in enumerate(starts) for end in ends[i:]]


def _letters(words):
    return re.sub(r"\W+", "", words).lower()


def _asks_first(article):
    """Whether a short text asks for a login or a robot check in place of the story."""
    return article["words"] < 200 and is_wall(text(" ".join(article["paragraphs"])))


def _pictures_in(page):
    """The first pictures of the article itself, for a page that names none."""
    body = re.search(r"(?is)<(article|main)\b.*?</\1>", page)
    for tag in re.findall(r"<img\b[^>]*>", body.group(0) if body else page)[:6]:
        source = {name.lower(): value.strip("\"'") for name, value in ATTRIBUTE.findall(tag)}.get("src", "")
        if source and not source.startswith("data:"):
            yield source


def _first(paragraphs):
    """The first paragraphs, about START_WORDS words in all."""
    kept, words = [], 0
    for paragraph in paragraphs:
        plain = text(paragraph).split()
        kept.append(paragraph if len(plain) <= MAX_PARAGRAPH else html.escape(" ".join(plain[:START_WORDS])) + " …")
        words += len(plain)
        if words >= START_WORDS:
            break
    return kept


def _saved_copy(url):
    """The same start from the Wayback Machine, or None."""
    try:
        with _archive:
            copy = wayback_copy(url)
    except OSError:
        return None
    if not copy or copy["words"] < 40 or _asks_first(copy):
        return None
    pictures = [re.sub(r"^https?://web\.archive\.org/web/\d+\w*/", "", copy["image"])] if copy["image"] else []
    return dict(copy, paragraphs=_first(copy["paragraphs"]), dek="", image="", start_only=True, framed="", pictures=pictures)


def _pdf(file, url):
    """The first words of a PDF."""
    if pypdf is None:
        return {"error": "a PDF"}
    try:
        reader = pypdf.PdfReader(io.BytesIO(file))
        words = " ".join(page.extract_text() for page in reader.pages[:2]).split()
        scans = [picture.data for picture in reader.pages[0].images] if len(words) < 40 else []
        title = str((reader.metadata or {}).get("/Title") or "")
    except Exception:
        return {"error": "a PDF that does not open here"}
    if len(words) < 40:
        return dict(view(url, title, [], 0), start_only=True, framed="", pictures=scans) if scans else {"error": "a PDF of scanned pages"}
    return dict(view(url, title, [html.escape(" ".join(words[:START_WORDS])) + " …"], 0), start_only=True, framed="", pictures=[])


def _file(address):
    if urllib.parse.urlsplit(address).hostname in NO_PICTURES:
        raise ValueError("not a picture of the story")
    with time_limit(20), public_opener().open(request(address), timeout=15) as response:
        return response.read(MAX_PAGE_BYTES)


def save_picture(pictures, folder):
    """The first of `pictures` (addresses, or files as bytes) that loads and is large enough, as large.webp and small.webp in `folder`; whether there was one."""
    if Image is None:
        return False
    for source in pictures[:4]:
        try:
            picture = Image.open(io.BytesIO(source if isinstance(source, bytes) else _file(source)))
            if picture.width < MIN_PICTURE[0] or picture.height < MIN_PICTURE[1] or picture.width > 4 * picture.height:
                continue
            picture = picture.convert("RGBA")
            paper = Image.new("RGBA", picture.size, "white")  # a drawing without a background was made for a white page
            picture = Image.alpha_composite(paper, picture).convert("RGB")
            folder.mkdir(parents=True, exist_ok=True)
            for name, size, quality in (("large", LARGE, 72), ("small", SMALL, 70)):
                copy = picture.copy()
                copy.thumbnail(size)
                copy.save(folder / f"{name}.webp", quality=quality, method=6)
            return True
        except Exception:
            continue  # not a picture, or not for us: the next one
    return False
