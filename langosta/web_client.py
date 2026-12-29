"""Requests to the outside world."""
import codecs
import http.client
import ipaddress
import re
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from contextlib import contextmanager
from typing import NamedTuple

from . import __version__

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64; rv:130.0) Gecko/20100101 Firefox/130.0"
OWN_NAME = f"Langosta/{__version__} (+https://langosta.online)"  # some sites refuse a browser they doubt, and let a reader in that says who it is
HEADERS = {"User-Agent": USER_AGENT, "Accept-Language": "en,*;q=0.5"}
LEAVES_FRAME = re.compile(  # a page that will not stay in a frame
    r"""\b(?:top|parent)(?:\.window)?(?:\.location|\[["']location["']\])(?:(?:\.href|\[["']href["']\])?\s*=(?!=)|\.(?:replace|assign)\()""")
URL_PUNCTUATION = ":/?#[]@!$&'()*+,;=%~"  # what quote() must leave alone in a whole address
PDF = "application/pdf"
MAX_PAGE_BYTES = 8_000_000
MAX_SECONDS = 40  # for one page
TEXT_CODECS = re.compile(r"iso-8859-\d+|windows-\d+|koi8-[ru]|gb2312|gbk|gb18030|big5|euc-(jp|kr)|shift_jis", re.I)
META_CHARSET = re.compile(rb"<meta[^>]{0,200}?charset=[\"' ]*([\w-]+)", re.I)

_open = threading.local()  # .connections: those of the page this thread reads, .end: when they are cut


class PrivateAddress(OSError):
    """An address inside the reader's own network, which a link in a post must never reach."""


class SiteRefused(OSError):
    """The site answered with an error page: its `code`, what the `page` says, and whether an archive `replayed` it from an earlier day."""

    def __init__(self, code, page="", replayed=False):
        super().__init__(f"the site answered {code}")
        self.code, self.page, self.replayed = code, page, replayed


class Page(NamedTuple):
    """An answer from the internet: its text, final address and content type, and the address that we may show in a frame, if any."""
    text: str
    address: str
    kind: str = "text/html"
    framed: str = ""


def _connect_public(*args, **kwargs):
    # Checked on the open connection, so neither a redirect nor a changed DNS answer gets past it.
    sock = socket.create_connection(*args, **kwargs)
    address = ipaddress.ip_address(sock.getpeername()[0].split("%")[0])
    if not (getattr(address, "ipv4_mapped", None) or address).is_global:
        sock.close()
        raise PrivateAddress(f"{address} is not a public address")
    return sock


def leads_nowhere(host):
    """Whether this network has no public address for `host`. DNS filters answer 0.0.0.0, or nothing, for a site they block."""
    try:
        found = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        return True
    return not any(ipaddress.ip_address(address[0].split("%")[0]).is_global for *_, address in found)


@contextmanager
def time_limit(seconds=MAX_SECONDS):
    """Cuts the connections opened inside it when the time is up, also one whose headers drip in byte by byte."""
    _open.connections, _open.end = connections, end = [], time.monotonic() + seconds
    timer = threading.Timer(seconds, lambda: [_cut(sock) for sock in connections])
    timer.daemon = True
    timer.start()
    try:
        yield
        if time.monotonic() > end:
            raise TimeoutError("the page took too long")
    finally:
        timer.cancel()
        _open.connections = None


def _cut(sock):
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass  # closed already


class _Limited:
    def connect(self):
        super().connect()
        if getattr(_open, "connections", None) is not None:
            _open.connections.append(self.sock)
            if time.monotonic() > _open.end:
                _cut(self.sock)


class _PublicHTTPConnection(_Limited, http.client.HTTPConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = _connect_public


class _PublicHTTPSConnection(_Limited, http.client.HTTPSConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = _connect_public


class _PublicHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_PublicHTTPConnection, req)


class _PublicHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_PublicHTTPSConnection, req)


def public_opener(*handlers):
    """An opener that reaches only public addresses."""
    opener = urllib.request.OpenerDirector()
    for handler in (urllib.request.UnknownHandler(), urllib.request.HTTPDefaultErrorHandler(), urllib.request.HTTPRedirectHandler(),
                    urllib.request.HTTPErrorProcessor(), _PublicHTTPHandler(), _PublicHTTPSHandler(), *handlers):
        opener.add_handler(handler)
    return opener


def request(url, headers=None):
    return urllib.request.Request(urllib.parse.quote(url, safe=URL_PUNCTUATION), headers={**HEADERS, **(headers or {})})


def read_text(response, seconds=MAX_SECONDS):
    """The body as text. A server that sends it drop by drop is cut off."""
    end = time.monotonic() + seconds
    chunks, size = [], 0
    while size < MAX_PAGE_BYTES and (chunk := response.read1(65536)):
        chunks.append(chunk)
        size += len(chunk)
        if time.monotonic() > end:
            raise TimeoutError("the page took too long")
    page = _unpacked(b"".join(chunks))
    return page.decode(_codec(response, page), "replace")


def _unpacked(page):
    """The page without its gzip packing, which some archives send though we never ask for it."""
    if not page.startswith(b"\x1f\x8b"):
        return page
    try:
        return zlib.decompressobj(zlib.MAX_WBITS | 16).decompress(page, MAX_PAGE_BYTES)
    except zlib.error:
        return page


def _codec(response, page):
    """The text encoding that the headers or the page name; UTF-8 when they name none we know."""
    named = getattr(response.headers, "get_content_charset", lambda: None)()
    if not named and (match := META_CHARSET.search(page[:4096])):
        named = match.group(1).decode()
    if not named or not TEXT_CODECS.fullmatch(named):
        return "utf-8"
    named = "cp1252" if named.lower() == "iso-8859-1" else named.lower().replace("windows-", "cp")  # as browsers read it
    try:
        return codecs.lookup(named).name
    except LookupError:
        return "utf-8"


def frame_address(response, page):
    """The address of `page` for a frame on another site, or "" when the site forbids that, or it would not show there."""
    if response.status != 200 or LEAVES_FRAME.search(page):  # 202 is a robot check
        return ""
    headers = response.headers
    policies = ",".join(headers.get_all("Content-Security-Policy") or ())
    ancestors = re.findall(r"frame-ancestors([^;,]*)", policies, re.I)
    allowed = not headers.get("X-Frame-Options") and all("*" in sites.split() for sites in ancestors)
    return response.geturl() if allowed and response.geturl().startswith("https://") else ""


def get_public(url, timeout=20, name=USER_AGENT):
    """The Page at an address of the public internet. Raises SiteRefused, or another OSError."""
    with time_limit():
        try:
            with public_opener().open(request(url, {"User-Agent": name}), timeout=timeout) as response:
                kind, address = response.headers.get_content_type(), response.geturl()
                body = "" if kind == PDF else read_text(response)
                return Page(body, address, kind, frame_address(response, body))
        except urllib.error.HTTPError as error:
            raise SiteRefused(error.code, _error_page(error), "Memento-Datetime" in error.headers) from None


def _error_page(error):
    try:
        with error:
            return read_text(error)
    except Exception:
        return ""  # some sites hang up in the middle of it
