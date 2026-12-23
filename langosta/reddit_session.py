"""The Reddit login that redlib reads with: one cookie in a file that both containers see."""
import base64
import json
import os
import random
import re
import time

from .log import log
from .settings import SettingsError

COOKIE = re.compile(r"(?:.*\breddit_session=)?([A-Za-z0-9%._~+/=-]{20,4000})(?:;.*)?", re.S)
FIRST_WAIT = 12  # redlib rereads the file every ten seconds; before that the old session would answer
WAIT = 4
TRIES = 4


class RedditSession:
    def __init__(self, path, redlib):
        self.path = path
        self.redlib = redlib

    @property
    def can_change(self):
        return bool(self.path) and os.access(os.path.dirname(self.path), os.W_OK)

    def _cookie(self):
        try:
            with open(self.path, encoding="utf-8") as file:
                lines = [line.strip() for line in file]
        except OSError:
            return ""
        return next((line.removeprefix("reddit_session=") for line in lines if line and not line.startswith("#")), "")

    def status(self, refused):
        """What the pages may know about the login; never the cookie itself."""
        cookie = self._cookie() if self.path else ""
        return {"can_change": self.can_change, "missing": self.can_change and not cookie, "expires": _expiry(cookie),
                "failing": refused or self.redlib.refuses_posts}

    def save(self, text):
        """Store a pasted cookie. Raises SettingsError when posts do not load with it.

        A dead cookie passes while Reddit also serves visitors without a login: redlib does not tell.
        """
        match = COOKIE.fullmatch(text.strip())
        if not self.can_change or not match:
            raise SettingsError("This does not look like a reddit_session cookie. Copy its whole value and paste it here.")
        previous = self._cookie()
        failures = self.redlib.failures
        self._write(match.group(1))
        problem = self._try()
        if problem:
            self._write(previous)
            self.redlib.failures = failures
            raise SettingsError(f"Reddit did not accept it: {problem}")
        log("new Reddit session saved")

    def _write(self, cookie):
        with open(self.path + ".new", "w", encoding="utf-8") as file:
            file.write(f"reddit_session={cookie}\n" if cookie else "")
        os.replace(self.path + ".new", self.path)

    def _try(self):
        """"" once a post loads, else the last reason why none did."""
        problem = ""
        for wait in (FIRST_WAIT, *[WAIT] * (TRIES - 1)):
            time.sleep(wait)
            try:
                # Any post, so that redlib has no copy of it at hand.
                self.redlib.thread(random.choice(self.redlib.popular_posts())["id"])
                return ""
            except Exception as error:
                problem = str(error) or error.__class__.__name__
        return problem


def _expiry(cookie):
    """The day the cookie runs out, "YYYY-MM-DD", when it says so."""
    try:
        payload = cookie.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return time.strftime("%Y-%m-%d", time.gmtime(float(claims["exp"])))
    except (IndexError, KeyError, TypeError, ValueError):
        return ""
