"""What the Hacker News paper shows of a linked page: its picture, how it starts, and whether its site lets us show the page itself.

Only the start is kept, because the whole text belongs to the site. Where the site allows it, a click
shows its own page inside ours (`paper.js`). Pictures need Pillow and PDFs need pypdf; without them the
paper is made without those.
"""
import html
import io
import json
import re
import threading
import urllib.error
import urllib.parse

from langosta.articles import wayback_copy
from langosta.parse import text
from langosta.reader_view import extract, view
from langosta.web_client import MAX_PAGE_BYTES, public_opener, read_text, request, time_limit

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
MIN_SUMMARY = 40  # characters
MAX_PDF_BYTES = 40_000_000
MIN_PICTURE = (300, 150)
LARGE, SMALL = (1000, 1000), (260, 260)
PICTURE = object()  # the link leads to a picture
PLAYERS = ("youtube.com", "youtu.be")  # the app plays these itself
NO_PICTURES = ("opengraph.githubassets.com", "avatars.githubusercontent.com")  # the title as a picture, and faces
META = re.compile(r"<meta\b[^>]*>", re.I)
ATTRIBUTE = re.compile(r"""([\w:-]+)\s*=\s*("[^"]*"|'[^']*'|[^\s"'>]+)""")
NOT_THE_STORY = re.compile(r"just a moment|verify you are human|enable javascript|are you a robot|access denied|checking your browser|"
                           r"once registered|already a subscriber|to (?:read|continue reading) this|create a free account", re.I)
OUR_NAME = {"User-Agent": "langosta-paper/1 (+https://langosta.online/hn/)"}  # some sites refuse a browser from a data center and let a named reader in
_archive = threading.Lock()  # archive.org turns away who asks in parallel


def read(url):
    """The start of the page at `url` as a reader view, with `framed` and `pictures`; {"error": why} when nothing of it can be had."""
    host = (urllib.parse.urlsplit(url).hostname or "").removeprefix("www.")
    if host in PLAYERS or host.endswith(".youtube.com"):
        video = re.search(r"(?:v=|youtu\.be/|/shorts/|/live/)([\w-]{11})", url)
        return {"error": "not an article", "pictures": [f"https://i.ytimg.com/vi/{video.group(1)}/hqdefault.jpg"] if video else []}
    if host in ("x.com", "twitter.com"):
        return _tweet(url)
    paper = re.fullmatch(r"https?://(?:www\.)?arxiv\.org/pdf/([\w./-]+?)(?:\.pdf)?", url)
    address = f"https://arxiv.org/abs/{paper.group(1)}" if paper else url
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
    """(the page as text, a PDF as bytes or PICTURE, whether another site may show it in a frame)."""
    with time_limit(), public_opener().open(request(url, {"Accept": "text/html,application/xhtml+xml,*/*;q=0.8", **(name or {})}), timeout=20) as response:
        headers = response.headers
        kind = headers.get_content_type()
        if kind == "application/pdf":
            return response.read(MAX_PDF_BYTES), False
        if kind.startswith("image/"):
            return PICTURE, False
        policy = re.search(r"frame-ancestors([^;,]*)", headers.get("Content-Security-Policy") or "", re.I)
        allowed = not headers.get("X-Frame-Options") and (not policy or "*" in policy.group(1).split())
        return read_text(response), allowed and response.geturl().startswith("https://")


def _start(page, url):
    """How the page starts: the summary it gives of itself, then its first paragraphs."""
    meta = _meta(page)
    article = extract(page, url)
    pictures = [meta.get("og:image", ""), meta.get("twitter:image", ""), *_pictures_in(page)]
    pictures = [urllib.parse.urljoin(url, html.unescape(picture)) for picture in pictures if picture]
    summary = max((meta.get(name, "") for name in ("citation_abstract", "og:description", "description", "twitter:description")), key=len)
    summary = " ".join(html.unescape(html.unescape(summary)).split())
    if len(summary) < MIN_SUMMARY or NOT_THE_STORY.search(summary):
        summary = ""
    if article and not (article["words"] < 200 and NOT_THE_STORY.search(text(" ".join(article["paragraphs"])))):
        paragraphs = _first(article["paragraphs"])
        is_told = _letters(summary)[:60] in _letters(text(" ".join(paragraphs))) or _letters(text(paragraphs[0]))[:40] in _letters(summary)
        return dict(article, paragraphs=paragraphs, dek="" if is_told else summary, image="", start_only=True, pictures=pictures)
    title = html.unescape(meta.get("og:title", "")) or text(next(iter(re.findall(r"(?is)<title[^>]*>(.*?)</title>", page)), ""))
    return dict(view(url, title, [html.escape(summary)] if summary else [], 0, site=html.unescape(meta.get("og:site_name", ""))), start_only=True, pictures=pictures)


def _letters(words):
    return re.sub(r"\W+", "", words).lower()


def _meta(page):
    """The page's own words about itself; the first of each name counts."""
    found = {}
    for tag in META.findall(page):
        parts = {name.lower(): value.strip("\"'") for name, value in ATTRIBUTE.findall(tag)}
        name = parts.get("property") or parts.get("name")
        if name and parts.get("content"):
            found.setdefault(name.lower(), parts["content"])
    return found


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
    with _archive:
        copy = wayback_copy(url)
    if not copy or copy["words"] < 40 or copy["words"] < 200 and NOT_THE_STORY.search(text(" ".join(copy["paragraphs"]))):
        return None
    pictures = [re.sub(r"^https?://web\.archive\.org/web/\d+\w*/", "", copy["image"])] if copy["image"] else []
    return dict(copy, paragraphs=_first(copy["paragraphs"]), dek="", image="", start_only=True, framed=False, pictures=pictures)


def _tweet(url):
    """A post on X in its own words: X gives them to pages that quote it."""
    try:
        with time_limit(), public_opener().open(request("https://publish.x.com/oembed?omit_script=1&url=" + urllib.parse.quote(url, safe="")), timeout=20) as response:
            quote = json.loads(read_text(response))
    except Exception:
        return {"error": "X shows this only on its own site"}
    words = re.search(r"(?s)<p[^>]*>(.*?)</p>", quote.get("html", ""))
    plain = html.escape(text(re.sub(r"<br\s*/?>", "\n", words.group(1)))) if words else ""
    if not plain:
        return {"error": "X shows this only on its own site"}
    author = quote.get("author_name", "")
    return dict(view(url, f"{author} on X", [plain], len(plain.split()), site="X", byline=author), start_only=True, framed=False, pictures=[])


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
        return dict(view(url, title, [], 0), start_only=True, framed=False, pictures=scans) if scans else {"error": "a PDF of scanned pages"}
    return dict(view(url, title, [html.escape(" ".join(words[:START_WORDS])) + " …"], 0), start_only=True, framed=False, pictures=[])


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
