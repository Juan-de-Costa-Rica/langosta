"""The HTML shell of every page. The browser draws the page from the JSON inside it."""
import functools
import gzip
import hashlib
import html
import json
from pathlib import Path

STATIC = Path(__file__).parent / "static"
STYLES = ("base", "list", "post", "settings", "read-picker", "kept")
MODULES = sorted(p.stem for p in (STATIC / "js").glob("*.js") if p.stem not in ("main", "theme"))
CONTENT_TYPES = {
    ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml",
    ".png": "image/png", ".woff2": "font/woff2", ".md": "text/plain; charset=utf-8"}
COMPRESSED = (".png", ".woff2")
SECURITY_POLICY = "; ".join((
    "default-src 'none'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' https: http: data:",  # pictures of articles come from their own sites
    "media-src 'self' https: blob:",
    "font-src 'self'",
    "connect-src 'self'",
    "frame-src https:",  # players, and an article's own page: both only after a click
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'"))


def _version():
    """A hash of every static file. It is part of their address, so browsers can keep them for good."""
    digest = hashlib.sha256()
    for path in sorted(p for p in STATIC.rglob("*") if p.is_file()):
        digest.update(path.name.encode() + path.read_bytes())
    return digest.hexdigest()[:10]


VERSION = _version()


FEED_LINK = '<link rel="alternate" type="application/rss+xml" title="Your list" href="/feed.xml">\n'


def page(kind, title, data, head=""):
    # Without any "<" a title from Reddit can neither close the data block nor open a comment in it.
    blob = json.dumps(data).replace("<", "\\u003c")
    base = f"/assets/{VERSION}"
    styles = "\n".join(f'<link rel="stylesheet" href="{base}/css/{name}.css">' for name in STYLES)
    # Named here, all modules load at once. The browser would find them in waves, one round trip for each.
    modules = "\n".join(f'<link rel="modulepreload" href="{base}/js/{name}.js">' for name in MODULES)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="same-origin">
<title>{html.escape(title)}</title>
<link rel="icon" href="{base}/img/icon.svg" type="image/svg+xml">
<script src="{base}/js/theme.js"></script>
{styles}
{modules}
{head}</head>
<body class="{kind}">
<script id="data" type="application/json">{blob}</script>
<script type="module" src="{base}/js/main.js"></script>
</body>
</html>
"""


@functools.lru_cache(maxsize=128)
def asset(path):
    """(bytes, the same compressed or None, content type) of a static file, or None."""
    file = (STATIC / path).resolve()
    if STATIC.resolve() not in file.parents or not file.is_file() or file.suffix not in CONTENT_TYPES:
        return None
    body = file.read_bytes()
    return body, None if file.suffix in COMPRESSED else gzip.compress(body, 9, mtime=0), CONTENT_TYPES[file.suffix]
