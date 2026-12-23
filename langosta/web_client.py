"""Requests to the outside world."""
import http.client
import ipaddress
import socket
import time
import urllib.parse
import urllib.request

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64; rv:130.0) Gecko/20100101 Firefox/130.0"
HEADERS = {"User-Agent": USER_AGENT, "Accept-Language": "en,*;q=0.5"}
URL_PUNCTUATION = ":/?#[]@!$&'()*+,;=%~"  # what quote() must leave alone in a whole address
MAX_PAGE_BYTES = 8_000_000
MAX_SECONDS = 40  # for one page


class PrivateAddress(OSError):
    """An address inside the reader's own network, which a link in a post must never reach."""


def _connect_public(*args, **kwargs):
    # Checked on the open connection, so neither a redirect nor a changed DNS answer gets past it.
    sock = socket.create_connection(*args, **kwargs)
    address = ipaddress.ip_address(sock.getpeername()[0].split("%")[0])
    if not (getattr(address, "ipv4_mapped", None) or address).is_global:
        sock.close()
        raise PrivateAddress(f"{address} is not a public address")
    return sock


class _PublicHTTPConnection(http.client.HTTPConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = _connect_public


class _PublicHTTPSConnection(http.client.HTTPSConnection):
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
    return b"".join(chunks).decode("utf-8", "replace")


def get_public(url, timeout=20):
    """(text, final address) of a page on the public internet."""
    with public_opener().open(request(url), timeout=timeout) as response:
        return read_text(response), response.geturl()
