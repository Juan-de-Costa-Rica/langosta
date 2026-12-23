"""The parts that need no server: parsing, ranking, stories, settings, storage."""
import json
import tempfile
import time
import unittest
from pathlib import Path

from langosta import parse, posts, ranking, reader_view, redlib, speech, stories
from langosta.settings import STARTER, Settings, SettingsError, Topic
from langosta.store import Habits, Store

from .fake_redlib import Comment, Post, listing_page, post_page

NOW = posts.parse_time("Nov 12 2026, 14:00:00 UTC")


def row(pid, sub="news", comments=100, when="Nov 12 2026, 14:00:00 UTC", **facts):
    return {"id": pid, "sub": sub, "comments_n": comments, "when": when, "title": pid, **facts}


class Parsing(unittest.TestCase):
    def test_listing(self):
        post = Post("abc12", "linux", "Tabs & spaces", 1234, link="https://www.example.com/a?b=1&c=2", flair="News", score=5600)
        found = parse.listing(listing_page([post, Post("vid1", "space", "Moon", video="/vid/x/480.mp4", nsfw=True)]))
        self.assertEqual([p["id"] for p in found], ["abc12", "vid1"])
        first = found[0]
        self.assertEqual((first["sub"], first["title"], first["comments_n"], first["comments"]), ("linux", "Tabs & spaces", 1234, "1.2k"))
        self.assertEqual((first["domain"], first["flair"], first["score_n"]), ("example.com", "News", 5600))
        self.assertEqual((found[1]["video"], found[1]["poster"], found[1]["nsfw"]), (True, "/preview/vid1.svg", True))

    def test_post_page(self):
        deep = Comment("<p>one</p><blockquote>quoted</blockquote>", replies=[Comment("<p>two</p>", replies=[Comment("<p>three</p>")])])
        page = parse.thread(post_page(Post("abc12", "linux", "Title", 1800, flair="Help", comments=[deep, Comment("<p>four</p>", author="writer")])))
        self.assertEqual([c["depth"] for c in page["comments"]], [0, 1, 2, 0])
        self.assertEqual((page["post"]["title"], page["post"]["comments_n"], page["post"]["kind"]), ("Title", 1800, "text"))
        self.assertEqual([c["op"] for c in page["comments"]], [False, False, False, True])
        with self.assertRaises(ValueError):
            parse.thread("<title>Error</title>")

    def test_clean_keeps_only_safe_html(self):
        dirty = '<p onclick="x()">Hi <script>bad()</script><a href="javascript:x">y</a><img src="//evil/x.png"><a href="/r/a?b=1&amp;c=2">z</a></p>'
        self.assertEqual(parse.clean(dirty), '<p>Hi <a>y</a><a href="/r/a?b=1&amp;c=2">z</a></p>')

    def test_article(self):
        prose = "<p>" + "Plain words about the harbor and its new bridge. " * 4 + "</p>"
        page = f'<meta property="og:title" content="A &amp; B"><meta property="og:image" content="/p.jpg"><nav><p>{"menu " * 40}</p></nav><article>{prose * 3}<p>Subscribe to our newsletter today and never miss a story again.</p></article>'
        article = reader_view.extract(page, "https://www.example.com/a")
        self.assertEqual((article["title"], len(article["paragraphs"]), article["site"]), ("A & B", 3, "example.com"))
        self.assertEqual(article["image"], "https://www.example.com/p.jpg")
        self.assertIsNone(reader_view.extract("<p>short</p>", "https://example.com"))
        linked = reader_view.extract(prose + prose.replace("the harbor", '<a href="/x?a=1">the harbor</a>'), "https://example.com/b/c")
        self.assertIn('href="https://example.com/x?a=1"', linked["paragraphs"][1])

    def test_a_hostile_page_costs_no_time(self):
        started = time.perf_counter()
        for piece in ("<form ", "<!-- ", "<form>", "<p>", "<p ", "<article>", "<", "<meta ", "<title>", '<meta content="'):
            reader_view.extract(piece * 100_000, "https://example.com")
        self.assertLess(time.perf_counter() - started, 10)

    def test_broken_links_are_dropped(self):
        for link in ("http://[oops/x", "javascript:alert(1)"):
            self.assertEqual(parse.thread(post_page(Post("a1", "linux", "T", link=link)))["post"]["link"], "")
        self.assertEqual(parse.listing(listing_page([Post("a1", "linux", "T", link="http://[oops/x")]))[0]["link"], "")


class RedditLinks(unittest.TestCase):
    def test_post_id(self):
        for link in ("https://www.reddit.com/r/linux/comments/1abc2d/why_x/", "old.reddit.com/r/linux/comments/1abc2d/x/k9z8/?context=3",
                     "https://redd.it/1abc2d", "/comments/1abc2d", "/1abc2d", "/gallery/1abc2d", "/user/some-one/comments/1abc2d/x"):
            self.assertEqual(redlib.post_id(link), "1abc2d", link)
        for link in ("https://www.reddit.com/r/linux/", "/search", "/r/linux/s/AbC123", "/message/compose"):
            self.assertEqual(redlib.post_id(link), "", link)


class Ranking(unittest.TestCase):
    settings = Settings(topics=(Topic("a", "A", "#000", ("news", "linux")), Topic("b", "B", "#000", ("space",))))

    def rank(self, *rows, usual=None, habits=None):
        ranked = ranking.rank(rows, usual or {}, habits or Habits(), NOW)
        return [p["rank"] for p in ranked]

    def test_new_post_with_usual_comments_scores_ten(self):
        self.assertEqual(self.rank(row("x", comments=25), usual={"news": 25}), [10.0])

    def test_score_fades_and_grows_with_sources_and_liking(self):
        old = row("x", comments=100, when="Nov 12 2026, 10:00:00 UTC")
        alone, told_twice = self.rank(old, dict(old, also_threads=2), usual={"news": 25})
        self.assertAlmostEqual(alone, 23.979)
        self.assertAlmostEqual(told_twice, 2 * alone, places=2)
        liked = self.rank(row("x"), usual={"news": 100}, habits=Habits(subs={"news": (8, 0)}))
        self.assertEqual(liked, [14.0])

    def test_places(self):
        self.assertEqual(ranking.topic_places(self.settings, Habits()), {"a": 5, "b": 5})
        learned = ranking.topic_places(self.settings, Habits(topics={"a": (20, 0), "b": (0, 20)}))
        self.assertGreater(learned["a"], learned["b"])
        self.assertEqual(sum(learned.values()), 10)
        self.assertEqual(ranking.topic_places(self.settings.with_off("space", True), Habits())["b"], 0)

    def test_fill_topics(self):
        rows = [dict(row(f"n{i}", sub="news"), topic="a", rank=50 - i) for i in range(4)] + [dict(row("l", sub="linux"), topic="a", rank=12),
                                                                                             dict(row("low", sub="space"), topic="b", rank=3)]
        places = {"a": 4, "b": 5}
        chosen = ranking.fill_topics(rows, self.settings.topics, places, {"a": {"news": 1}}, per_sub=2, bar=10)
        self.assertEqual([p["id"] for p in chosen], ["n0", "l"])


class Stories(unittest.TestCase):
    def groups(self, *rows, apart=()):
        return [[p["id"] for p in group] for group in stories.group_stories(rows, frozenset(apart))]

    def test_same_link(self):
        first = row("a", link="https://www.example.com/x?utm_source=reddit")
        second = row("b", link="https://m.example.com/x/")
        self.assertEqual(self.groups(first, second), [["a", "b"]])
        self.assertEqual(self.groups(first, second, apart=["b"]), [["a"], ["b"]])

    def test_same_words(self):
        first = row("a", sub="news", title="Old Harbor Bridge Reopens After Nine Years of Repairs")
        second = row("b", sub="worldnews", title="The harbor bridge finally reopens: crowds, bands and a long speech by the mayor")
        self.assertEqual(self.groups(first, second), [["a", "b"]])
        self.assertEqual(self.groups(first, dict(second, sub="news")), [["a"], ["b"]], "one sub needs a closer match")

    def test_words_of_the_subs_name_prove_nothing(self):
        rows = [row("a", sub="NewZealandTravel", title="New Zealand trip report"), row("b", sub="NewZealandTravel", title="New Zealand trip plan")]
        self.assertEqual(len(self.groups(*rows)), 2)

    def test_daily_threads_are_no_story(self):
        rows = [row(sub, sub=sub, title="Wednesday General Discussion Thread, November 18th, 2026") for sub in ("a", "b")]
        self.assertEqual(len(self.groups(*rows)), 2)

    def test_big_news(self):
        news = [dict(row("a", comments=300), rank=20), row("b", sub="Health", comments=40)]
        small = [dict(row("c", sub="linux", comments=900), rank=40)]
        leads = stories.big_news([(news, news[0]), (small, small[0])], {"news": 80}, set(), 2)
        self.assertEqual([p["top_why"] for p in leads], ["Talked about in 2 subs · 340 comments"])
        self.assertEqual(stories.big_news([(news, news[0])], {}, {"news"}, 2), [])

    def test_for_you_pick_stays_until_a_newcomer_beats_it(self):
        a, b = dict(row("a"), rank=30), dict(row("b"), rank=20)
        pick, note = stories.pick_for_you([a, b], None)
        self.assertEqual(pick["id"], "a")
        pick, note = stories.pick_for_you([dict(a, rank=15), b], note)
        self.assertEqual(pick["id"], "a")
        pick, _ = stories.pick_for_you([dict(a, rank=15), b, dict(row("new"), rank=16)], note)
        self.assertEqual(pick["id"], "a", "the newcomer must be the best of all")
        pick, _ = stories.pick_for_you([dict(a, rank=15), b, dict(row("new"), rank=40)], note)
        self.assertEqual(pick["id"], "new")


class SettingsChanges(unittest.TestCase):
    def rows(self, settings):
        return [{"key": t.key, "name": t.name, "slots": 3, "subs": list(t.subs)} for t in settings.topics]

    def test_round_trip(self):
        settings = STARTER.with_off("Linux", True)
        self.assertEqual(Settings.from_dict(settings.to_dict()), settings)
        self.assertTrue(settings.is_off("linux"))

    def test_edit(self):
        rows = self.rows(STARTER)
        rows[1]["subs"].append(rows[0]["subs"].pop())
        edited = STARTER.edited({"topics": [*rows, {"key": "", "name": "New", "slots": 2, "subs": []}], "bar": "strict"})
        self.assertEqual((edited.topic_of("linux"), edited.bar, edited.topics[-1].name), ("science", "strict", "New"))

    def test_bad_edits(self):
        rows = self.rows(STARTER)
        for data in ({"topics": []}, {"topics": rows[1:]}, {"topics": rows, "per_sub": 9}, {"topics": rows, "bar": "?"},
                     {"topics": [dict(rows[0], name=" "), *rows[1:]]}, {"topics": rows, "popular": "many"}):
            with self.assertRaises(SettingsError):
                STARTER.edited(data)

    def test_backup_comes_back_the_same_and_a_bad_one_is_refused(self):
        settings = STARTER.with_off("linux", True).edited({"topics": self.rows(STARTER), "hidden_words": ["Cup  final", "cup final", " "], "adult": 1})
        self.assertEqual(settings.hidden_words, ("cup final",))
        self.assertEqual(Settings.from_backup(json.loads(json.dumps(settings.to_dict()))), settings)
        topic = {"key": "a", "name": "A", "color": "#123", "subs": ["x1"]}
        for bad in ({}, [], {"topics": [dict(topic, subs=["../x"])]}, {"topics": [topic, dict(topic, key="b")]},
                    {"topics": [dict(topic, color="red;x")]}, {"topics": [topic], "per_sub": 99}):
            with self.assertRaises(SettingsError, msg=bad):
                Settings.from_backup(bad)

    def test_hidden_posts(self):
        settings = STARTER.edited({"topics": self.rows(STARTER), "hidden_words": ["cup"]})
        self.assertTrue(settings.hides(row("a", title="The Cup, again")))
        self.assertFalse(settings.hides(row("a", title="Cupboards of the world")))
        self.assertTrue(settings.hides(row("a", nsfw=True)))

    def test_subs(self):
        settings = STARTER.with_sub("golang", "tech").with_off("golang", True)
        self.assertTrue(settings.follows("GoLang"))
        gone = settings.without_sub("GOLANG")
        self.assertEqual((gone.follows("golang"), gone.is_off("golang")), (False, False))


class Storage(unittest.TestCase):
    def test_everything_survives_a_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "data" / "langosta.db")
            store = Store(path)
            store.save_pool([row("a", comments=10), row("b", comments=30)], [row("c", sub="aww")])
            store.save_settings(STARTER.with_off("news", True))
            again = Store(path)
            self.assertEqual([p["id"] for p in again.pool().posts], ["a", "b"])
            self.assertTrue(again.settings().is_off("news"))
            self.assertEqual(again.usual_comments(), {"news": 20})

    def test_first_mark_wins_and_habits_count_listed_posts(self):
        store = Store(":memory:")
        store.save_shown([("a", dict(row("x"), topic="a")), ("popular", dict(row("y", sub="aww"), topic="popular"))])
        for pid, how in (("x", "open"), ("x", "skip"), ("y", "open"), ("never", "open")):
            store.mark(pid, how)
        habits = store.habits(0)
        self.assertEqual((habits.subs, habits.topics, habits.shown), ({"news": (1, 0)}, {"a": (1, 0)}, {"a": 1}))

    def test_a_failed_batch_leaves_the_store_usable(self):
        store = Store(":memory:")
        with self.assertRaises(Exception):
            store._write_many("INSERT INTO reads VALUES (?, ?, ?)", [("a", 1, "open"), ("b", None, "open")])
        store.save_shown([("a", dict(row("x"), topic="a"))])
        self.assertEqual((store.reads_since(0), len(store.shown_since(0))), ([], 1))

    def test_prune(self):
        store = Store(":memory:")
        store.save_thread("old", {}, now=time.time() - 90 * 86400)
        store.save_thread("new", {})
        store.prune()
        self.assertIsNone(store.thread("old"))
        self.assertIsNotNone(store.thread("new"))


class Speech(unittest.TestCase):
    def test_pieces_grow_and_never_span_paragraphs(self):
        article = {"title": "T", "paragraphs": ["One sentence here. " * 80, "<p>Last.</p>"]}
        pieces = speech.pieces(article)
        self.assertEqual((pieces[0], pieces[-1]), ({"p": -1, "text": "T."}, {"p": 1, "text": "Last."}))
        self.assertLess(len(pieces[1]["text"]), len(pieces[4]["text"]))
        self.assertLessEqual(max(len(p["text"]) for p in pieces), speech.MAX_LIMIT)

    def test_language(self):
        self.assertEqual(speech.language({"paragraphs": ["El gobierno anunció que las playas de la zona cierran por la tormenta."]}), "es")
        self.assertEqual(speech.language({"paragraphs": ["The cat sat on the mat and it was happy."]}), "en")
