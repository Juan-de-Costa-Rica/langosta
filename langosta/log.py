"""One line per event on stderr, for `docker logs`."""
import sys
from datetime import datetime


def log(*parts):
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), *parts, file=sys.stderr, flush=True)
