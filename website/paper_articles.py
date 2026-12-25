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
PLAYERS = ("youtube.com", "youtu.be")  # the app plays these itself
NO_PICTURES = ("opengraph.githubassets.com", "avatars.githubusercontent.com")  # the title as a picture, and faces
ATTRIBUTE = re.compile(r"""([\w:-]+)\s*=\s*("[^"]*"|'[^']*'|[^\s"'>]+)""")
OUR_NAME = {"User-Agent": "langosta-paper/1 (+https://langosta.online/hn/)"}  # some sites refuse a browser from a data center and let a named reader in
_archive = threading.Lock()  # archive.org turns away who asks in parallel


def read(url):
    """The start of the page at `url` as a reader view, with `framed` and `pictures`; {"error": why} when nothing of it can be had."""
    host = (urllib.parse.urlsplit(url).hostname or "").removeprefix("www.")
    if host in PLAYERS or host.endswith(".youtube.com"):
        video = re.search(r"(?:v=|youtu\.be/|/shorts/|/live/)([\w-]{11})", url)
        return {"error": "not an article", "pictures": [f"https://i.ytimg.com/vi/{video.group(1)}/hqdefault.jpg"] if video else []}
    if host in ("x.com", "twitter.com"):
        return dict(x_post(url), framed="", pictures=[])
    address = readable_address(url)
    try:
        try:
            page, framed = _fetch(address)
        except urllib.error.HTTPError:
            page, framed = _fetch(address, OUR_NAME)
    except Exception as error:
        code = getattr(error, "code", None)
        return _saved_copy(url) or {"error": f"the site refused ({code})" if code else "the site did not answer"}
    if page is PICTURE:
        return dict(view(url, "", [], 0), start_only=True, framed=framed, pictures=[url])
    if isinstance(page, bytes):
        return _pdf(page, url)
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
        return read_text(response), frame_address(response)


def _start(page, url):
    """How the page starts: the summary it gives of itself, then its first paragraphs."""
    meta = meta_tags(page)
    article = extract(page, url)
    pictures = [meta.get("og:image", ""), meta.get("twitter:image", ""), *_pictures_in(page)]
    pictures = [urllib.parse.urljoin(url, html.unescape(picture)) for picture in pictures if picture]
    summary = summary_of(meta)
    if article and not _asks_first(article):
        paragraphs = _first(article["paragraphs"])
        return dict(article, paragraphs=paragraphs, dek="" if is_told(summary, paragraphs) else summary, image="", start_only=True, pictures=pictures)
    return dict(view(url, title_of(page, meta), [html.escape(summary)] if summary else [], 0, site=meta.get("og:site_name", "")), start_only=True, pictures=pictures)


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
