"""What the environment sets. Everything a reader changes lives on the Settings page."""
import os
from dataclasses import dataclass

UTC = ("", "UTC", "Etc/UTC", "GMT", "Etc/GMT")  # what servers are set to when nobody chose a zone


def _address(typed):
    """`typed` as a web address: people leave "http://" out."""
    url = typed.strip().rstrip("/")
    return url if not url or "://" in url else "http://" + url


@dataclass(frozen=True)
class Config:
    redlib_url: str = "http://redlib:8080"
    data_dir: str = "/data"
    port: int = 8080
    name: str = "Langosta"
    allowed_hosts: tuple = ()  # more names this server may be reached by, see server.py
    session_file: str = ""  # where redlib finds its Reddit login; empty: it is set up by hand
    kokoro_url: str = ""  # empty: no read-aloud
    time_zone: str = ""  # empty: the browser knows the date better than a server on UTC
    use_removepaywall: bool = False  # sends the address of a refused article to removepaywall.co

    @classmethod
    def from_env(cls, env=os.environ):
        return cls(
            redlib_url=_address(env.get("REDLIB_URL", "")) or cls.redlib_url,
            data_dir=env.get("DATA_DIR", cls.data_dir),
            port=int(env.get("PORT", cls.port)),
            name=env.get("SITE_NAME") or cls.name,
            allowed_hosts=tuple(host.strip().lower() for host in env.get("ALLOWED_HOSTS", "").split(",") if host.strip()),
            session_file=env.get("REDDIT_SESSION_FILE", cls.session_file),
            kokoro_url=env.get("KOKORO_URL", cls.kokoro_url).rstrip("/"),
            time_zone="" if env.get("TZ", "") in UTC else env["TZ"],
            use_removepaywall=env.get("USE_REMOVEPAYWALL", "").lower() in ("1", "on", "true", "yes"),
        )
