"""What the reader chooses: topics, their subs, and how picky the list is."""
import dataclasses
import re
import secrets
from dataclasses import dataclass

BARS = {"loose": 5, "normal": 10, "strict": 15}  # the rank a post needs to take a free place
MIXES = ("post", "mine", "all")  # whose posts about the same news join a post's page
TOPS = ("both", "big", "off")  # what leads the list
READ_STYLES = ("same", "gray", "thin", "sink")  # what a post does once it is read
COLORS = ("#2563eb", "#d97706", "#7c3aed", "#e11d48", "#16a34a", "#0d9488", "#db2777", "#0891b2", "#65a30d", "#9333ea",
          "#ca8a04", "#475569")
MAX_TOPICS = 12
MAX_HIDDEN_WORDS = 100
CHOICES = ("per_sub", "popular", "bar", "mix", "top", "read_style", "own_order", "adult", "hidden_words")
NO_SPACES = r"\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af"  # Thai, Chinese, Japanese, Korean and the like
SUB_NAME = re.compile(r"[A-Za-z0-9_]{2,21}")
NOT_SUBS = ("all", "popular", "home")  # Reddit's own mixes, whose posts belong to other subs


class SettingsError(ValueError):
    """A change that cannot be saved; the message is for the reader."""


@dataclass(frozen=True)
class Topic:
    key: str
    name: str
    color: str
    subs: tuple = ()
    slots: int | None = None  # None: the list learns how many places it deserves


@dataclass(frozen=True)
class Settings:
    topics: tuple = ()
    off: frozenset = frozenset()  # lower-case names of subs that are paused
    per_sub: int = 2
    popular: int = 3
    bar: str = "normal"
    mix: str = "all"
    top: str = "both"
    read_style: str = "thin"
    own_order: bool = False  # True: the topics stay in the reader's order; else the most opened come first
    adult: bool = False
    hidden_words: tuple = ()

    @classmethod
    def from_dict(cls, data):
        topics = tuple(Topic(t["key"], t["name"], t["color"], tuple(t["subs"]), t.get("slots")) for t in data["topics"])
        choices = {name: data[name] for name in CHOICES if name in data}
        if choices.get("read_style") not in READ_STYLES:
            choices.pop("read_style", None)
        choices["hidden_words"] = tuple(choices.get("hidden_words", ()))
        return cls(topics=topics, off=frozenset(data.get("off", ())), **choices)

    @classmethod
    def from_backup(cls, data):
        """Settings from a backup file, checked like an edit. Raises SettingsError."""
        try:
            subs = [str(sub) for topic in data["topics"] for sub in topic["subs"]]
            blank = cls(topics=tuple(Topic(str(t["key"]), "", str(t["color"]), ()) for t in data["topics"]))
            off = frozenset(str(sub).lower() for sub in data.get("off", ()))
        except (KeyError, TypeError, AttributeError):
            raise SettingsError("This is not a Langosta backup.") from None
        names = [sub.lower() for sub in subs]
        if not all(SUB_NAME.fullmatch(name) and name not in NOT_SUBS for name in names) or len(set(names)) < len(names):
            raise SettingsError("This backup names a sub twice, or one that cannot exist.")
        if not all(re.fullmatch(r"\w{1,20}", t.key) and re.fullmatch(r"#[0-9a-fA-F]{3,6}", t.color) for t in blank.topics):
            raise SettingsError("This is not a Langosta backup.")
        return dataclasses.replace(blank._changed(data), off=off & set(names))

    def to_dict(self):
        return dict(dataclasses.asdict(self), off=sorted(self.off))

    @property
    def subs(self):
        return [sub for topic in self.topics for sub in topic.subs]

    @property
    def active_subs(self):
        return [sub for sub in self.subs if not self.is_off(sub)]

    def follows(self, sub):
        return self.topic_of(sub) != ""

    def topic_of(self, sub):
        """The key of the topic that holds `sub`, or ""."""
        name = sub.lower()
        return next((t.key for t in self.topics if any(name == s.lower() for s in t.subs)), "")

    def is_off(self, sub):
        return sub.lower() in self.off

    def hides(self, post):
        """Whether the reader keeps this post off the list."""
        return self.is_off(post["sub"]) or bool(post.get("nsfw") and not self.adult) or self._has_hidden_word(post.get("title", ""))

    def _has_hidden_word(self, title):
        """Whole words only, but in a script that puts no space around a word, anywhere."""
        return any(re.search(rf"(?:(?<!\w)|(?=[{NO_SPACES}])){re.escape(word)}(?:(?!\w)|(?<=[{NO_SPACES}]))", title, re.I) for word in self.hidden_words)

    def with_sub(self, sub, topic_key):
        topics = tuple(dataclasses.replace(t, subs=(*t.subs, sub)) if t.key == topic_key else t for t in self.topics)
        return dataclasses.replace(self, topics=topics)

    def without_sub(self, sub):
        name = sub.lower()
        topics = tuple(dataclasses.replace(t, subs=tuple(s for s in t.subs if s.lower() != name)) for t in self.topics)
        return dataclasses.replace(self, topics=topics, off=self.off - {name})

    def with_off(self, sub, off):
        name = {sub.lower()}
        return dataclasses.replace(self, off=self.off | name if off else self.off - name)

    def edited(self, data):
        """These settings with the changes in `data`; what it does not name stays. Raises SettingsError.

        "topics" replaces them all, and "was" holds the keys of those it knew. "slots" ({key: places})
        and "order" (keys) change what they name.
        """
        known = {t.key for t in self.topics}
        if set(data.get("was") or known) != known:
            raise SettingsError("Your topics changed in another tab. Reload the page and try again.")
        if "drop" in data:
            return self._without_topic(data["drop"], data.get("had") or ())
        changed = self._changed({"topics": [dataclasses.asdict(t) for t in self.topics], **data})
        if sorted(s.lower() for s in self.subs) != sorted(s.lower() for s in changed.subs):
            raise SettingsError("Your subs changed in another tab. Reload the page and try again.")
        return changed

    def _without_topic(self, key, had):
        """Without the topic `key` and its subs. `had` is the subs the reader was told would go."""
        topic = next((t for t in self.topics if t.key == key), None)
        if topic is None or sorted(map(str, had)) != sorted(topic.subs):
            raise SettingsError("Your subs changed in another tab. Reload the page and try again.")
        if len(self.topics) == 1:
            raise SettingsError("The last topic stays.")
        topics = tuple(t for t in self.topics if t is not topic)
        return dataclasses.replace(self, topics=topics, off=self.off - {s.lower() for s in topic.subs})

    def _changed(self, data):
        return dataclasses.replace(
            self, topics=_in_order(self._edited_topics(data.get("topics") or [], data.get("slots") or {}), data.get("order") or ()),
            per_sub=_number(data.get("per_sub", self.per_sub), 1, 5, "Posts per sub"),
            popular=_number(data.get("popular", self.popular), 0, 10, "Posts from Popular"),
            bar=_choice(data.get("bar", self.bar), BARS, "pickiness"),
            mix=_choice(data.get("mix", self.mix), MIXES, "way to combine posts"),
            top=_choice(data.get("top", self.top), TOPS, "kind of top stories"),
            read_style=_choice(data.get("read_style", self.read_style), READ_STYLES, "way to show read posts"),
            own_order=bool(data.get("own_order", self.own_order)),
            adult=bool(data.get("adult", self.adult)),
            hidden_words=_words(data.get("hidden_words", self.hidden_words)))

    def _edited_topics(self, rows, slots):
        """The topics in `rows`, with the places in `slots`. The known ones keep their order: a page opened before a drag has the old one."""
        if not 1 <= len(rows) <= MAX_TOPICS:
            raise SettingsError(f"Keep between 1 and {MAX_TOPICS} topics.")
        known = {t.key: t for t in self.topics}
        topics = []
        for row in rows:
            name = str(row.get("name", "")).strip()[:30]
            if not name:
                raise SettingsError("Every topic needs a name.")
            old = known.pop(row.get("key"), None)
            places = slots.get(row.get("key"), row.get("slots"))
            topics.append(Topic(
                key=old.key if old else "t" + secrets.token_hex(3),
                name=name,
                color=old.color if old else COLORS[len(topics) % len(COLORS)],
                subs=tuple(str(s) for s in row.get("subs") or ()),
                slots=None if places is None else _number(places, 0, 15, "Places per topic")))
        return _in_order(topics, [t.key for t in self.topics])


def _in_order(topics, keys):
    """`topics` in the order of `keys`; one that is not there comes last."""
    place = {key: n for n, key in enumerate(keys)}
    return tuple(sorted(topics, key=lambda topic: place.get(topic.key, len(place))))


def _number(value, low, high, name):
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise SettingsError(f"{name} must be a number.") from None
    if not low <= number <= high:
        raise SettingsError(f"{name} go from {low} to {high}.")
    return number


def _words(values):
    """Hidden words as typed, without blanks and repeats."""
    if not isinstance(values, (list, tuple)):
        raise SettingsError("Hidden words must be a list.")
    words = {word.lower(): word for word in (" ".join(str(value).split())[:60] for value in values) if word}
    if len(words) > MAX_HIDDEN_WORDS:
        raise SettingsError(f"Keep at most {MAX_HIDDEN_WORDS} hidden words.")
    return tuple(words.values())


def _choice(value, allowed, name):
    if value not in allowed:
        raise SettingsError(f"There is no such {name}.")
    return value


STARTER = Settings(topics=(
    Topic("tech", "Technology", COLORS[0], ("technology", "programming", "gadgets", "selfhosted", "linux")),
    Topic("science", "Science", COLORS[2], ("science", "askscience", "space", "dataisbeautiful")),
    Topic("news", "News", COLORS[3], ("news", "worldnews", "geopolitics", "OutOfTheLoop")),
    Topic("money", "Money", COLORS[1], ("Economics", "personalfinance", "stocks")),
    Topic("culture", "Culture", COLORS[4], ("books", "movies", "Music", "history")),
))
