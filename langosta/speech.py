"""Articles read aloud by a Kokoro server, in short pieces."""
import hashlib
import json
import os
import re
import threading
import time
import urllib.request

from .parse import text
from .reader_view import is_code

KEEP_DAYS = 30
VOICES = {"en": "af_heart", "es": "ef_dora"}

# A piece may hold FIRST_LIMIT characters plus GROWTH of all before it. The first sound comes
# fast, and each piece is made before the ones before it finish playing.
FIRST_LIMIT, GROWTH, MAX_LIMIT = 90, 0.3, 420

_SENTENCE = re.compile(r"(?<=[.!?…])[\"”’)\]]*\s+(?=[\"“‘(¿¡]?[A-ZÁÉÍÓÚÑ0-9])")
_ES = re.compile(r"\b(el|la|los|las|que|del|por|para|una|con|es|se)\b", re.I)
_EN = re.compile(r"\b(the|and|of|to|that|with|for|is|was|it)\b", re.I)


def _split(sentence, limit):
    """A sentence cut to `limit` at commas and spaces."""
    out, cur = [], ""
    for part in re.split(r"(?<=[,;:])\s+|\s+", sentence):
        if cur and len(cur) + 1 + len(part) > limit:
            out.append(cur)
            cur = part
        else:
            cur = f"{cur} {part}" if cur else part
    return out + [cur] if cur else out


def pieces(article):
    """The article as spoken pieces: {"p": paragraph index, or -1 for the title, "text"}."""
    out = []
    title = (article.get("title") or "").strip()
    if title:
        out.append({"p": -1, "text": title if title[-1:] in ".!?" else title + "."})

    def limit():
        return min(MAX_LIMIT, FIRST_LIMIT + int(GROWTH * sum(len(p["text"]) for p in out)))

    for i, html in enumerate(article.get("paragraphs") or []):
        plain = "" if is_code(html) else re.sub(r"\s+", " ", text(html)).strip()
        cur = ""
        for s in _SENTENCE.split(plain) if plain else []:
            if cur and len(cur) + 1 + len(s) > limit():
                out.append({"p": i, "text": cur})
                cur = ""
            if not cur and len(s) > limit():
                parts = _split(s, limit())
                out.extend({"p": i, "text": x} for x in parts[:-1])
                cur = parts[-1]
            else:
                cur = f"{cur} {s}" if cur else s
        if cur:
            out.append({"p": i, "text": cur})
    return out


def language(article):
    """The language of the article, from its most common short words."""
    sample = " ".join([article.get("title") or ""] + [text(p) for p in (article.get("paragraphs") or [])[:3]])
    return "es" if len(_ES.findall(sample)) > len(_EN.findall(sample)) else "en"


class Voice:
    """Speech from a Kokoro server, each piece made once and kept as an MP3 file."""

    def __init__(self, url, folder, timeout=120):
        self.url = url.rstrip("/")
        self.folder = folder
        self.timeout = timeout
        self.lock = threading.Lock()

    def path(self, text_, voice):
        """The file for this text in this voice."""
        h = hashlib.sha1(f"{voice}\0{text_}".encode()).hexdigest()
        return os.path.join(self.folder, h[:2], h + ".mp3")

    def audio(self, text_, voice):
        """MP3 bytes. Raises OSError when Kokoro is down."""
        path = self.path(text_, voice)
        if os.path.exists(path):
            with open(path, "rb") as f:
                return f.read()
        with self.lock:
            if os.path.exists(path):
                with open(path, "rb") as f:
                    return f.read()
            body = json.dumps({"model": "kokoro", "input": text_, "voice": voice, "response_format": "mp3", "speed": 1.0}).encode()
            req = urllib.request.Request(self.url + "/v1/audio/speech", body, {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = r.read()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            # Renamed when whole, so a crash leaves no half file.
            tmp = path + ".part"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
            return data

    def prune(self):
        """Forget pieces made more than a month ago."""
        oldest = time.time() - KEEP_DAYS * 86400
        for folder, _, names in os.walk(self.folder):
            for name in names:
                path = os.path.join(folder, name)
                if os.path.getmtime(path) < oldest:
                    os.remove(path)
