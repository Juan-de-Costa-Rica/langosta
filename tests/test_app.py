"""The whole app over HTTP, against the fake redlib."""
import base64
import dataclasses
import gzip
import http.client
import http.client
import json
import re
import socket
import tempfile
import sqlite3
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree

from langosta import articles, pages, posts, reddit_session, redlib, store, web_client
from langosta.app import App
from langosta.config import Config
from langosta.server import make_server
from langosta.settings import Settings
from langosta.store import Store

from .fake_redlib import GIF_STILL, VIDEO, Comment, FakeRedlib, Post, listed_before

PROSE = "<p>" + "Plain words about the harbor and its new bridge. " * 12 + "</p>"
ARTICLE = f"<title>The bridge</title><article>{PROSE * 4}</article>"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class AppTest(unittest.TestCase):
    """A running app with a clock that tests can move, and no way out to the internet."""

    posts = None

    def setUp(self):
        self.fake = FakeRedlib(posts=self.posts).start()
        self.addCleanup(self.fake.stop)
        self.ahead = 0
        self.web = {}  # address: page, or an exception to raise
        patch = mock.patch.object(articles, "get_public", self.get_public)
        patch.start()
        self.addCleanup(patch.stop)
        self.app = App(Config(redlib_url=self.fake.url, name="Testa"), Store(":memory:"), clock=lambda: time.time() + self.ahead)
        self.app.redlib.pause = 0
        server = make_server(self.app, ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = f"http://127.0.0.1:{server.server_port}"

    def get_public(self, url, timeout=20, name=""):
        answer = self.web.get((url, "by name")) if name else self.web.get(url)
        if answer is None:
            raise urllib.error.URLError(TimeoutError())
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, web_client.Page) else web_client.Page(answer, url)

    def call(self, path, data=None, method=None, headers=None):
        """(status, headers, body) without following redirects."""
        body = json.dumps(data).encode() if data is not None else None
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        request = urllib.request.Request(self.base + path, body, headers or {}, method=method)
        try:
            with opener.open(request, timeout=10) as response:
                return response.status, response.headers, response.read()
        except urllib.error.HTTPError as error:
            with error:
                return error.code, error.headers, error.read()

    def page(self, path, status=200):
        got, _, body = self.call(path)
        self.assertEqual(got, status, body[:300])
        return json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', body.decode()).group(1))

    def rows(self):
        return {p["id"]: p for p in self.page("/")["posts"]}


class FirstVisit(AppTest):
    def test_the_date_is_the_browsers_unless_the_owner_set_a_zone(self):
        self.assertEqual(self.app.list_data()["today"], "")
        self.assertEqual([Config.from_env({"TZ": zone}).time_zone for zone in ("", "UTC", "Etc/UTC", "Europe/Madrid")], ["", "", "", "Europe/Madrid"])

    def test_list_waits_for_the_first_posts(self):
        self.assertTrue(self.page("/")["loading"])
        self.assertEqual(self.call("/healthz")[0], 503)
        self.app.refresher.refresh()
        data = self.page("/")
        self.assertFalse(data["loading"])
        self.assertGreater(len(data["posts"]), 12)
        self.assertEqual(self.call("/healthz")[0], 200)

    def test_failed_first_fetch_says_why_and_waits_before_the_next(self):
        self.fake.errors["/r/"] = (404, "Error: Reddit blocked this request (403 Forbidden)")
        self.assertTrue(self.app.refresher.is_due())
        self.app.refresher._running.acquire()
        self.app.refresher._run()
        data = self.page("/")
        self.assertIn("does not show your subs", data["error"])
        self.assertTrue(data["session"]["failing"])
        self.assertFalse(self.app.refresher.is_due())
        self.app.refresher.ask()
        self.assertEqual((self.page("/")["error"], self.app.refresher.is_due()), ("", True), "a new session starts afresh")
        self.app.refresher._wanted = False
        self.ahead = 3600
        self.assertTrue(self.app.refresher.is_due())

    def test_an_address_without_http_works(self):
        typed = ("192.168.1.20:8080", " http://redlib:8080/ ", "https://r.example.org", "")
        self.assertEqual([Config.from_env({"REDLIB_URL": url}).redlib_url for url in typed],
                         ["http://192.168.1.20:8080", "http://redlib:8080", "https://r.example.org", Config.redlib_url])

    def test_a_wrong_address_is_named_and_asks_for_no_login(self):
        def said(url):
            self.app.redlib.url = url
            with mock.patch("langosta.refresher.log"):
                self.app.refresher._running.acquire()
                self.app.refresher._run()
            data = self.page("/")
            self.assertFalse(data["session"]["failing"], url)
            return data["error"]

        self.assertEqual(said(self.base), f"REDLIB_URL leads to Langosta itself ({self.base}); use the address of the computer Redlib runs on")
        reddit = mock.patch("langosta.redlib.leads_nowhere", return_value=False)
        reddit.start()
        self.addCleanup(reddit.stop)
        for url in ("http://127.0.0.1:1", "http://nowhere.invalid"):
            self.assertEqual(said(url), f"redlib did not answer at {url}; it may still be starting")
        with mock.patch.object(self.app.redlib, "open", side_effect=http.client.BadStatusLine("SSH-2.0")):  # another kind of server
            self.assertEqual(said("http://nas:22"), "redlib did not answer at http://nas:22; it may still be starting")
        self.assertEqual(self.call("/comments/bridge1", headers={redlib.ASKING: "1"})[0], 404, "no redirect to itself")
        self.app.redlib.url = self.base
        with self.assertRaisesRegex(redlib.RedlibDown, "Langosta itself"):
            self.app.redlib.thread("unsaved1")
        self.assertNotIn("secret", said("http://me:secret@127.0.0.1:1"))
        other = FakeRedlib().start()
        self.addCleanup(other.stop)
        other.errors["/r/"] = (404, "Error: Couldn&#39;t send request to Reddit")
        self.assertEqual(said(other.url), "redlib cannot reach Reddit; your network may block it, or be offline")
        other.errors.clear()
        for answer, words in (((404, "text/html", "<title>404 Not Found</title>"), "answered with error 404, but it is not Redlib"),
                              ((429, "text/html", "<title>Too Many Requests</title>"), "answered with error 429"),
                              ((200, "text/html", "<title>My router</title>"), "answered, but it is not Redlib")):
            status, kind, body = answer
            other.answer = lambda path, cookie: (status, body, "text/plain")  # text/plain: without Redlib's mark
            self.assertEqual(said(other.url), f"{other.url} {words}" + ("" if status == 429 else "; check REDLIB_URL"))

    def test_a_network_that_blocks_reddit_is_named(self):
        self.app.redlib.url = "http://127.0.0.1:1"
        for found, words in (([], "a DNS filter may block"), (["0.0.0.0", "::"], "a DNS filter may block"), (["192.168.1.2"], "a DNS filter may block"),
                             (["0.0.0.0", "151.101.1.140"], "still be starting")):
            answer = {"side_effect": socket.gaierror} if not found else {"return_value": [(0, 0, 0, "", (address, 443)) for address in found]}
            with mock.patch("langosta.web_client.socket.getaddrinfo", **answer), self.assertRaisesRegex(redlib.RedlibDown, words):
                self.app.redlib.hot_posts(self.app.store.settings())

    def test_a_redlib_that_still_starts_is_asked_again_soon(self):
        self.app.redlib.url = "http://127.0.0.1:1"
        self.app.refresher._running.acquire()
        with mock.patch("langosta.redlib.leads_nowhere", return_value=False):
            self.app.refresher._run()
        data = self.page("/")
        self.assertIn("still be starting", data["error"])
        self.assertFalse(data["session"]["failing"], "a login would not help")
        self.assertTrue(self.app.refresher.is_due())

    def test_a_block_is_asked_less_and_less(self):
        self.fake.errors["/r/"] = (404, "Error: Reddit blocked this request (403 Forbidden)")
        waits = []
        for _ in range(7):
            self.fake.asked.clear()
            self.app.refresher._running.acquire()
            self.app.refresher._run()
            self.assertLess(len(self.fake.asked), 12)
            before = self.ahead
            while not self.app.refresher.is_due():
                self.ahead += 60
            waits.append(round((self.ahead - before) / 60))
        self.assertEqual(waits, [5, 10, 20, 40, 80, 120, 120])

    def test_a_vanished_sub_does_not_hide_the_others(self):
        self.fake.errors["/r/technology"] = (404, "Error: Reddit error 404")
        self.fake.posts = [post for post in self.fake.posts if post.sub == "linux"][:2]
        self.app.refresher.refresh()
        self.assertEqual(len(self.app.store.pool().posts), 2)

    def test_a_long_topic_is_read_in_groups(self):
        subs = tuple(f"sub{n}" for n in range(120))
        topic = dataclasses.replace(self.app.store.settings().topics[0], subs=subs)
        self.fake.posts.append(Post("s1", "sub119", "x"))
        self.app.redlib.hot_posts(dataclasses.replace(self.app.store.settings(), topics=(topic,)))
        self.assertEqual([path.count("+") + 1 for path in self.fake.asked], [50, 50, 20])

    def test_a_clock_that_was_ahead_does_not_stop_the_fetches(self):
        self.app.refresher.refresh()
        self.assertFalse(self.app.refresher.is_due())
        self.app.store._write("UPDATE pool SET at = at + 30 * 86400")
        self.assertTrue(self.app.refresher.is_due())

    def test_a_resumed_sub_is_fetched(self):
        self.app.refresher.refresh()
        self.call("/subs/linux/off", method="POST")
        self.assertFalse(self.app.refresher._wanted)
        self.call("/subs/linux/on", method="POST")
        self.assertTrue(self.app.refresher.is_due())

    def test_all_of_reddit_is_no_sub(self):
        for name in ("all", "r/Popular"):
            self.assertEqual(self.call("/subs", {"sub": name, "topic": "tech"})[0], 400)

    def test_paused_subs_ask_for_no_login(self):
        for sub in self.app.store.settings().subs:
            self.call(f"/subs/{sub}/off", method="POST")
        self.app.refresher.refresh()
        data = self.page("/")
        self.assertEqual((data["no_subs"], data["note"], data["session"]["failing"]), (True, "", False))

    def test_a_change_during_a_failing_fetch_starts_afresh(self):
        self.fake.errors["/r/"] = (404, "Error: Reddit blocked this request (403 Forbidden)")
        with mock.patch.object(self.app.redlib, "_one_by_one", side_effect=lambda subs, adult: (self.app.refresher.ask(), ([], subs))[1]):
            self.app.refresher._running.acquire()
            self.app.refresher._run()
        self.assertEqual((self.app.refresher.last_error, self.app.refresher.is_due()), ("", True))


class TheList(AppTest):
    def setUp(self):
        super().setUp()
        self.app.refresher.refresh()

    def test_browser_may_keep_the_list_and_ask_what_changed(self):
        self.assertNotIn("no-store", self.call("/")[1]["Cache-Control"])
        self.page("/posts/text1")
        rows = {post["id"]: post["how"] for post in json.loads(self.call("/list.json")[2])["posts"]}
        self.assertEqual((rows["text1"], rows["bridge1"]), ("open", ""))

    def test_news_told_twice_shows_once_and_leads(self):
        rows = self.rows()
        self.assertEqual(len({"bridge1", "bridge2"} & rows.keys()), 1)
        lead = next(iter(rows.values()))
        self.assertTrue(lead["lead"])
        self.assertEqual((lead["also_threads"], lead["why"]), (1, "Talked about in 2 subs · 1,540 comments"))

    def test_a_read_post_keeps_its_place_until_it_is_a_day_old(self):
        before = self.rows()
        self.page("/posts/text1")
        after = self.rows()
        self.assertEqual(after["text1"]["how"], "open")
        self.assertEqual(before.keys(), after.keys(), "nothing takes the place yet")
        self.ahead = 23 * 3600
        self.assertNotIn("text1", self.rows())

    def test_skip(self):
        self.assertEqual(self.call("/posts/text2/skip", method="POST")[0], 200)
        self.assertEqual(self.rows()["text2"]["how"], "skip")
        self.assertEqual(self.call("/posts/unknown1/skip", method="POST")[0], 200)

    def test_only_a_sub_skipped_again_and_again_offers_mute(self):
        def earlier(how, *names):
            for name in names:
                listed_before(self.app, "text2", name, how)

        def offered():
            offer = json.loads(self.call("/posts/text2/skip", method="POST")[2])["offer_mute"]
            self.call("/posts/text2/unskip", method="POST")
            return offer
        earlier("skip", "old1")
        self.assertFalse(offered(), "the second skip")
        earlier("skip", "old2")
        self.assertTrue(offered(), "the third")
        earlier("open", "old3", "old4", "old5")
        self.assertFalse(offered(), "opened as often")
        earlier("skip", "old6")
        self.assertTrue(offered())
        self.call("/subs/books/remove", method="POST")
        self.assertFalse(offered(), "not followed")

    def test_a_skip_can_be_undone(self):
        before = self.page("/")["posts"]
        for pid in ("text2", before[0]["id"]):
            self.call(f"/posts/{pid}/skip", method="POST")
            self.assertEqual(self.rows()[pid]["how"], "skip")
            self.assertEqual(self.call(f"/posts/{pid}/unskip", method="POST")[0], 204)
            self.assertEqual([(p["id"], p["how"]) for p in self.page("/")["posts"]], [(p["id"], "") for p in before], "as if nothing happened")
        self.page("/posts/text1")
        self.call("/posts/text1/unskip", method="POST")
        self.assertEqual(self.rows()["text1"]["how"], "open", "only a skip is taken back")

    def test_more_posts_when_asked(self):
        self.call("/settings", {"topics": [dict(t, slots=1) for t in self.page("/settings")["topics"]], "popular": 0})
        before = self.page("/")
        free, frees = self.app.feed.current().free_places, before["frees"]
        self.assertEqual(before["more"], 3)
        status, _, body = self.call("/more", {})
        after = json.loads(body)
        more = [p["id"] for p in after["posts"] if p.get("more")]
        self.assertEqual((status, len(more), [p["id"] for p in after["posts"]]), (200, 3, [p["id"] for p in before["posts"]] + more))
        self.page(f"/posts/{more[0]}")
        rows = self.rows()
        self.assertEqual((rows[more[0]]["how"], rows[more[0]]["more"], len(rows)), ("open", True, len(after["posts"])))
        self.assertEqual((self.app.feed.current().free_places, self.page("/")["frees"]), (free, frees), "it holds no place of the list")
        again = json.loads(self.call("/more", {})[2])["posts"]
        self.assertEqual([p["id"] for p in again][:len(after["posts"])], [p["id"] for p in after["posts"]], "the next ones come after")
        self.ahead = 25 * 3600
        self.assertFalse([p for p in self.page("/")["posts"] if p.get("more")])

    def test_what_was_asked_for_is_not_in_popular_too(self):
        link = "https://example.net/ferry"
        self.fake.posts.append(Post("ferry1", "linux", "Ferry crew frees a whale", 2, 2, link=link))
        self.fake.popular.insert(0, Post("ferry2", "OutsideSub", "Whale freed by the ferry crew", 900, 2, link=link))
        self.app.refresher.refresh()
        self.app.store.set_state("more", {"ferry1": self.app.clock()})
        told = [p["id"] for p in self.page("/")["posts"] if p["id"].startswith("ferry")]
        self.assertEqual(len(told), 1, told)

    def test_new_posts_are_fetched_when_all_is_read(self):
        for post in self.page("/")["posts"]:
            self.app.store.mark(post["id"], "skip")
        for post in self.page("/")["posts"]:
            self.app.store.mark(post["id"], "skip")
        self.assertFalse(self.app.feed.current().unread)
        with mock.patch.object(type(self.app.feed.current()), "free_places", 0):
            self.assertFalse(self.app.refresher.is_due(3600))
            self.ahead = 2 * 3600
            self.assertTrue(self.app.refresher.is_due(3600))

    def test_popular_comes_last_without_followed_subs(self):
        popular = [p for p in self.page("/")["posts"] if p.get("popular")]
        self.assertEqual([p["id"] for p in popular], ["pop0", "pop1", "pop2"])

    def test_reading_a_story_takes_all_of_it_off_the_list(self):
        lead = next(iter(self.rows()))
        other = {"bridge1": "bridge2", "bridge2": "bridge1"}[lead]
        story = self.page(f"/posts/{lead}")["story"]
        self.assertEqual([o["id"] for o in story], [other])
        self.assertNotIn(other, self.rows())

    def test_the_same_page_in_a_sub_nobody_follows_joins_the_story(self):
        link = "https://example.net/kernel"
        self.fake.posts.append(Post("kernel1", "linux", "Kernel maintainers meet in person", 300, 2, link=link))
        self.fake.elsewhere = [Post("else1", "europe", "They met here", 170, 2, link=link + "?utm_source=x"),
                               Post("else2", "quiet", "Same", 3, 2, link=link)]
        self.app.refresher.refresh()
        self.assertEqual((self.rows()["kernel1"]["also"], self.rows()["kernel1"]["also_n"]), (["europe"], 170))
        for visit in ("the first time", "once it is read"):
            self.assertEqual([o["id"] for o in self.page("/posts/kernel1")["story"]], ["else1"], visit)

    def test_a_refused_combined_feed_is_read_sub_by_sub(self):
        self.fake.errors["/r/technology+"] = (404, "Reddit refused this combined feed")
        self.fake.errors["/r/linux"] = (404, "Reddit error 500")
        before = self.rows()
        self.fake.posts = [p for p in self.fake.posts if p.sub != "programming"]
        self.fake.errors["/r/popular"] = (404, "Reddit refused this request")
        self.app.refresher.refresh()
        self.assertEqual(len(self.app.store.pool().popular), 4)
        subs = {p["sub"] for p in self.app.store.pool().posts}
        self.assertLessEqual({"technology", "selfhosted", "science", "linux"}, subs, "linux keeps its earlier posts")
        self.assertNotIn("programming", subs)
        self.assertEqual(len(before), len(self.rows()) + 1)

    def test_the_list_is_reused_until_something_changes(self):
        first = self.app.feed.current()
        self.assertIs(self.app.feed.current(), first)
        self.app.store.mark("text1", "open")
        self.assertIsNot(self.app.feed.current(), first)
        read = self.app.feed.current()
        self.app.store.mark("text1", "open")
        self.app.store.unmark_skip("text1")
        self.assertIs(self.app.feed.current(), read, "opened again, and an undo with nothing to undo")

    def test_a_saved_article_gives_its_picture_without_a_new_list(self):
        first = self.app.feed.current()
        post = next(p for p in first.posts if p["link"].startswith("http") and not self.app._row(p, first)["pic"])
        self.app.store.save_article(post["link"], {"title": "A", "image": "https://a.example/new.jpg"})
        self.assertIs(self.app.feed.current(), first)
        self.assertIn("new.jpg", self.app._row(post, first)["pic"])

    def test_next_post_follows_the_list(self):
        ids = list(self.rows())
        self.assertEqual(self.page(f"/posts/{ids[1]}")["next"]["id"], ids[2])


class AnyPost(AppTest):
    def setUp(self):
        super().setUp()
        self.app.refresher.refresh()

    def test_post_from_an_old_list(self):
        self.fake.posts.append(Post("old1", "linux", "From last week", 77, hours=200))
        data = self.page("/posts/old1")
        self.assertEqual((data["post"]["title"], data["post"]["comments_total"]), ("From last week", 77))
        self.assertEqual(self.app.store.reads_since(0), [])

    def test_new_post_opened_by_link_does_not_come_back_unread(self):
        self.fake.posts.append(Post("fresh1", "linux", "Minutes old and busy already", 4000, hours=0.2))
        self.page("/posts/fresh1")
        self.assertEqual([how for _, _, how in self.app.store.reads_since(0)], ["link"])
        self.assertEqual(self.app.feed.current().held, {})
        self.app.refresher.refresh()
        self.assertNotIn("fresh1", self.rows())

    def test_a_pool_post_opened_by_link_takes_no_place(self):
        quiet = [p["id"] for p in self.app.store.pool().posts if p["id"] not in self.rows()][:2]
        before = self.app.feed.current().free_places
        for pid in quiet:
            self.page(f"/posts/{pid}")
        self.assertEqual((self.app.feed.current().free_places, set(quiet) & self.rows().keys()), (before, set()))

    def test_a_removed_post_keeps_what_the_list_knows(self):
        post = next(post for post in self.fake.posts if post.id == "bridge1")
        title, link = post.title, post.link
        post.sub, post.title, post.link = "", "[ Removed by moderator ]", ""
        self.app.library._recent.clear()
        shown = self.page("/posts/bridge1")["post"]
        self.assertEqual([shown[name] for name in ("sub", "title", "link", "kind", "flair")], ["news", title, link, "article", "Removed by moderator"])
        self.fake.posts.append(Post("gone1", "news", "[ Removed by moderator ]", hours=90))
        self.assertEqual(self.page("/posts/gone1")["post"]["title"], "[ Removed by moderator ]")

    def test_a_gif_plays_from_its_light_video(self):
        self.fake.posts.append(Post("gif1", "space", "Dance", 5000, image="/img/dance.gif"))
        self.fake.asked.clear()
        self.app.refresher.refresh()
        looks = [path for path in self.fake.asked if path.startswith(("/r/", "/search"))]
        self.assertEqual(len(looks) - len(set(looks)), 1)  # only the page that holds the GIF is read twice
        self.assertTrue(self.rows()["gif1"]["gif"])
        post = self.page("/posts/gif1")["post"]
        self.assertEqual((post["kind"], post["video"], post["image"], post["gif"]), ("video", "/preview/pre/dance.gif?format=mp4&s=x", "/img/dance.gif", True))
        self.fake.posts.append(Post("gif2", "nowhere", "Dance", image="/img/dance.gif"))
        post = self.page("/posts/gif2")["post"]
        self.assertEqual((post["kind"], post["video"], post["gif"]), ("image", "", True))

    def test_the_still_of_a_gif(self):
        status, headers, body = self.call("/still/img/dance.gif")
        self.assertEqual((status, headers["Content-Type"], body), (200, "image/gif", GIF_STILL + b"\x3b"))
        status, headers, _ = self.call("/still/preview/pre/a.png?width=9&s=x")
        self.assertEqual((status, headers["Location"]), (302, "/preview/pre/a.png?width=9&s=x"))
        self.assertEqual([self.call(path)[0] for path in ("/still/img/gone.gif", "/still/settings", "/still//evil.example/a.gif")], [404, 404, 404])

    def test_reddit_links(self):
        for path in ("/r/linux/comments/text1/x/", "/r/linux/comments/text1/x/k9z8/?context=3", "/comments/text1", "/t/text1"):
            status, headers, _ = self.call(path)
            self.assertEqual((status, headers["Location"]), (302, "/posts/text1"), path)
        with mock.patch.object(redlib, "resolve_share_link", lambda path: "text1"):
            self.assertEqual(self.call("/r/linux/s/AbC123")[1]["Location"], "/posts/text1")
        self.assertEqual(self.page("/search?q=rust", 404)["path"], "/search?q=rust")

    def test_adult_post_opens_from_its_link(self):
        self.fake.posts.append(Post("adult1", "pics", "Marked", nsfw=True))
        self.page("/posts/adult1")

    def test_post_that_cannot_open_says_why_and_leaves_health_alone(self):
        self.assertIn("no post", self.page("/posts/nothing1", 404)["error"])
        for title, words in (("Error: Reddit error 403 &#34;private&#34;", "private"), ("Error: r/x has been banned from Reddit", "banned"),
                             ("Error: r/x is gated and only available with a Reddit session", "with a Reddit session")):
            self.fake.errors["/comments/text1"] = (404, title)
            self.app.library._recent.clear()
            self.app.store._write("DELETE FROM threads")
            self.assertIn(words, self.page("/posts/text1", 404)["error"])
        self.assertFalse(self.app.redlib.failed)

    def test_saved_copy_while_reddit_blocks(self):
        self.fake.errors["/comments/"] = (404, "Error: Reddit blocked this request (403 Forbidden)")
        self.app.library._recent.clear()
        data = self.page("/posts/text1")
        self.assertTrue(data["saved_at"].endswith("+00:00"))
        self.assertEqual(data["saved_because"], "Reddit blocked this request (403 Forbidden)")
        for pid in ("new1", "new2", "new3"):
            self.assertIn("blocked", self.page(f"/posts/{pid}", 502)["error"])
        self.assertEqual(self.call("/healthz")[0], 503)

    def test_parts(self):
        media = json.loads(self.call("/posts/picture1/media.json")[2])
        self.assertEqual((media["kind"], media["image"]), ("image", "/img/lighthouses.svg"))
        self.assertEqual(self.rows()["picture1"]["how"], "open")
        clip = json.loads(self.call("/posts/clip1/media.json")[2])
        self.assertEqual((clip["video"], clip["hls"]), ("/vid/landing/CMAF/720.mp4", "/hls/landing/HLSPlaylist.m3u8?a=1&v=1"))
        self.assertEqual((clip["poster"], clip["width"], clip["height"]), ("/preview/clip1.svg", 640, 360))
        comments = json.loads(self.call("/posts/text2/comments.json")[2])
        self.assertEqual((comments["total"], len(comments["comments"])), (160, 3))
        self.assertEqual(self.rows()["text2"]["how"], "")
        self.assertEqual(self.call("/posts/text1/article.json")[0], 404)
        self.assertEqual(self.call("/posts/text1/speech.json")[0], 404)

    def test_the_page_names_every_module(self):
        named = set(re.findall(r'rel="modulepreload" href="/assets/\w+/js/([\w-]+)\.js"', self.call("/")[2].decode()))
        found, waiting = set(), ["main"]
        while waiting:
            source = (pages.STATIC / f"js/{waiting.pop()}.js").read_text()
            new = set(re.findall(r'^(?:import|export)\b[^;]*?"\./([\w-]+)\.js"', source, re.M)) - found
            found |= new
            waiting += new
        self.assertEqual(named, found)

    def test_media_pass_through_with_ranges(self):
        status, headers, body = self.call("/packaged/moon/muxed-medium.mp4", headers={"Range": "bytes=100-199"})
        self.assertEqual((status, headers["Content-Range"], body), (206, f"bytes 100-199/{len(VIDEO)}", VIDEO[100:200]))
        # A Streamable clip that Reddit hosts, as r/formula1 has many.
        status, headers, _ = self.call("/packaged-external/t3_x/3p/streamable/y/video.mp4?v=1&e=2&s=3")
        self.assertEqual((status, headers["Content-Type"]), (200, "video/mp4"))


class Articles(AppTest):
    def setUp(self):
        super().setUp()
        self.url = "https://example.com/harbor-bridge"

    def error(self, code, body=b""):
        return web_client.SiteRefused(code, body.decode())

    def test_article_is_read_once_and_kept(self):
        self.web[self.url] = ARTICLE
        first = json.loads(self.call("/posts/bridge1/article.json")[2])
        self.assertEqual((first["title"], len(first["paragraphs"])), ("The bridge", 4))
        self.web.clear()
        self.assertEqual(json.loads(self.call("/posts/bridge1/article.json")[2]), first)
        self.assertEqual(self.page("/posts/bridge1")["article_state"], "ok")

    def test_after_an_update_an_article_is_read_again_once_it_is_opened(self):
        def opened():
            return json.loads(self.call("/posts/bridge1/article.json")[2])
        self.web[self.url] = ARTICLE
        with mock.patch.object(store, "__version__", "0.9"):
            self.app.articles.get(self.url)
        self.web[self.url] = ARTICLE.replace("The bridge", "The new bridge")
        self.assertEqual(self.app.articles.get(self.url)["title"], "The bridge", "a refresh reads nothing again")
        self.assertEqual(self.page("/posts/bridge1")["article_state"], "ok")
        self.assertEqual(opened()["title"], "The new bridge")

        an_hour_ago = time.time() - 3600
        self.app.store.save_article(self.url, opened(), an_hour_ago)
        with mock.patch.object(store, "__version__", "2.0"), mock.patch.object(articles, "wayback_copy") as archive:
            self.web[self.url] = self.error(403)
            self.assertEqual(opened()["title"], "The new bridge", "the old copy stays")
            archive.assert_not_called()
            self.web[self.url] = ARTICLE
            self.assertEqual(opened()["title"], "The new bridge", "and is not asked for at every visit")
        self.assertEqual(self.app.store.article(self.url)[0], an_hour_ago, "nor kept for longer")

    def test_after_an_update_a_start_from_the_archive_is_looked_for_again(self):
        self.web[self.url] = '<title>The bridge</title><meta name="description" content="Every pier of the harbor and its ferries, on one map.">'
        self.web[articles.WAYBACK + self.url] = f"<article>{PROSE}<p>This article appeared in the harbor section of the printed paper on Monday.</p></article>"
        with mock.patch.object(store, "__version__", "0.9"):
            before = self.app.articles.get(self.url)
        self.assertIn("archived", before)
        self.assertEqual(self.app.articles.get(self.url, is_opened=True), before)

    def test_after_an_update_a_failed_article_gets_another_try(self):
        self.web[self.url] = self.error(403)
        with mock.patch.object(store, "__version__", "0.9"):
            self.app.articles.get(self.url)
        self.web[self.url] = ARTICLE
        self.assertEqual(self.page("/posts/bridge1")["article_state"], "")
        self.assertEqual(json.loads(self.call("/posts/bridge1/article.json")[2])["title"], "The bridge")

    def test_the_list_shows_small_pictures_and_a_gallery_opens_in_place(self):
        self.fake.posts.append(Post("boats1", "space", "Boats", 5000, gallery=("/img/a.jpg", "/img/b.jpg")))
        self.app.refresher.refresh()
        rows = self.rows()
        self.assertTrue(rows["picture1"]["pic"].startswith("/preview/pre/lighthouses.svg?width=140"))
        self.assertTrue(rows["boats1"]["media"])
        self.assertEqual(json.loads(self.call("/posts/boats1/media.json")[2])["gallery"], ["/img/a.jpg", "/img/b.jpg"])

    def test_a_top_story_shows_the_picture_of_its_article(self):
        self.web[self.url] = '<meta property="og:image" content="/bridge.jpg">' + ARTICLE
        self.app.refresher.refresh()
        self.assertEqual(self.rows()["bridge1"]["large_pic"], "https://example.com/bridge.jpg")
        self.call("/posts/bridge1")
        row = self.rows()["bridge1"]
        self.assertEqual((row["how"], row["large_pic"]), ("open", "https://example.com/bridge.jpg"), "a read one keeps its place and its picture")

    def test_a_top_story_that_is_a_gallery_shows_its_first_picture(self):
        self.fake.posts.append(Post("boats1", "space", "Boats", 5000, gallery=("/img/a.jpg", "/img/b.jpg")))
        self.app.refresher.refresh()
        self.assertEqual(self.rows()["boats1"]["large_pic"], "/img/a.jpg")

    def test_refused_article_comes_from_the_archive(self):
        self.web[self.url] = self.error(403, b"Just a moment...")
        self.web[articles.WAYBACK + self.url] = self.error(404)
        self.assertEqual(self.app.articles.get(self.url), {"error": "the site shows a robot check"})
        self.assertIsNotNone(self.app.articles.known(self.url))
        self.ahead = 7 * 3600
        self.web[articles.WAYBACK + self.url] = ARTICLE
        self.assertEqual(self.app.articles.get(self.url)["archived"], "a saved day")

    def test_cut_copy_shows_only_its_start(self):
        self.web[self.url] = self.error(403)
        self.web[articles.WAYBACK + self.url] = f"<article>{PROSE}<p>This article appeared in the harbor section of the printed paper on Monday.</p></article>"
        article = self.app.articles.get(self.url)
        self.assertEqual((article["start_only"], len(article["paragraphs"])), (True, 1))

    def test_a_site_that_refuses_a_browser_is_asked_by_our_own_name(self):
        self.web[self.url] = self.error(403)
        self.web[self.url, "by name"] = ARTICLE
        self.assertEqual(len(self.app.articles.get(self.url)["paragraphs"]), 4)

    def test_only_a_refusal_is_asked_again(self):
        asked = []
        for failure in (urllib.error.URLError(TimeoutError()), self.error(404), self.error(403)):
            def get_public(url, timeout=20, name="", failure=failure):
                asked.append(name)
                raise failure
            with mock.patch.object(articles, "get_public", get_public), self.assertRaises(OSError):
                articles._page(self.url)
        self.assertEqual(asked, ["", "", "", web_client.OWN_NAME])

    def test_an_archive_that_turns_us_away_is_left_alone_and_asked_again_soon(self):
        self.web[self.url] = self.error(403)
        self.web[articles.WAYBACK + self.url] = urllib.error.URLError(ConnectionRefusedError())
        self.assertIn("error", self.app.articles.get(self.url))
        with mock.patch.object(articles, "wayback_copy") as ask:
            self.app.articles._read(self.url)
            ask.assert_not_called()
        self.ahead = 3700
        self.web[articles.WAYBACK + self.url] = ARTICLE
        self.assertIn("archived", self.app.articles.get(self.url))

    def test_a_copy_from_before_the_site_refused_the_archive(self):
        self.web[self.url] = self.error(403)
        self.web[articles.WAYBACK + self.url] = web_client.SiteRefused(429, replayed=True)  # the archive's copy of a refusal
        days = articles.WAYBACK_DAYS + "https%3A%2F%2Fexample.com%2Fharbor-bridge"
        self.web[days] = ""
        self.assertIn("error", self.app.articles._read(self.url))
        self.web[days], copy = "20261217052901\n", f"https://web.archive.org/web/20261217052901id_/{self.url}"
        self.web[copy] = ARTICLE
        self.assertEqual(self.app.articles._read(self.url)["archived"], "Dec 17" if time.localtime().tm_year == 2026 else "Dec 17, 2026")

    def test_a_page_built_by_scripts_shows_its_summary_and_may_open_here(self):
        head = '<title>Harbor map | Post</title><meta property="og:site_name" content="Post"><meta property="og:image" content="/map.jpg">'
        summary = '<meta name="description" content="Every pier of the harbor &amp;amp; its ferries, on one map.">'
        for page, framed, shows in ((head + summary, "https://www.example.com/map", ["Every pier of the harbor &amp; its ferries, on one map."]), (head + summary, "", ["Every pier of the harbor &amp; its ferries, on one map."]), (head, "https://www.example.com/map", [])):
            self.web[self.url] = web_client.Page(page, self.url, framed=framed)
            article = self.app.articles._read(self.url)
            self.assertEqual((article["title"], article["paragraphs"], article["framed"], article["start_only"], article["image"]), ("Harbor map", shows, framed, True, "https://example.com/map.jpg"))
        for page in (head, "<title>Just a moment...</title>" + summary):
            self.web[self.url] = web_client.Page(page, self.url, framed="" if page == head else self.url)
            self.assertIn("error", self.app.articles._read(self.url))

    def test_a_teaser_says_that_it_is_only_the_start(self):
        self.web[self.url] = ARTICLE.replace(PROSE * 4, "<p>The new bridge opens on Monday, and the ferries stop at noon that day.</p>" * 2) + '<script type="application/ld+json">{"isAccessibleForFree": "False"}</script>'
        self.assertTrue(self.app.articles._read(self.url)["start_only"])
        self.web[self.url] = self.web[self.url].replace("False", "True")
        self.assertNotIn("start_only", self.app.articles._read(self.url))

    def test_a_pdf_says_so(self):
        self.web[self.url] = web_client.Page("", self.url, web_client.PDF)
        self.assertEqual(self.app.articles._read(self.url)["error"], "it is a PDF")

    def test_a_post_on_x_shows_its_words(self):
        link = "https://x.com/ann/status/12"
        self.web[articles.X_QUOTE + "https%3A%2F%2Fx.com%2Fann%2Fstatus%2F12"] = json.dumps({"author_name": "Ann", "html": '<blockquote><p lang="en">The bridge<br>is <a href="https://t.co/x">open</a><script>bad()</script></p>&mdash; Ann</blockquote>'})
        article = self.app.articles._read(link)
        self.assertEqual((article["title"], article["paragraphs"], article["words"]), ("Ann on X", ['The bridge<br>is <a href="https://t.co/x">open</a>'], 4))
        self.assertEqual(self.app.articles._read("https://x.com/ann"), {"error": "not an article"})
        self.web[articles.X_QUOTE + "https%3A%2F%2Fx.com%2Fann%2Fstatus%2F12"] = self.error(404)
        self.assertEqual(self.app.articles._read(link), {"error": "X shows this only on its own site"})
        self.web[articles.X_QUOTE + "https%3A%2F%2Fx.com%2Fann%2Fstatus%2F12"] = self.error(429)
        self.assertTrue(self.app.articles._read(link)["network"])

    def test_removepaywall_is_asked_only_when_switched_on(self):
        self.web[self.url] = self.error(403)
        with mock.patch.object(articles, "removepaywall_copy", return_value={"title": "copy"}) as ask:
            self.assertIn("error", self.app.articles._read(self.url))
            ask.assert_not_called()
            self.app.articles.use_removepaywall = True
            self.assertEqual(self.app.articles._read(self.url), {"title": "copy"})

    def test_a_page_without_text_still_gives_its_picture(self):
        self.web[self.url] = '<title>Bridge</title><meta property="og:image" content="/bridge.jpg"><p>Subscribe.</p>'
        article = self.app.articles._read(self.url)
        self.assertEqual((article["error"][:16], article["image"]), ("no readable text", "https://example.com/bridge.jpg"))

    def test_links_to_a_video_file(self):
        found = {
            "https://i.imgur.com/U1pWRTb.gifv": "https://i.imgur.com/U1pWRTb.mp4",
            "https://imgur.com/U1pWRTb.mp4?1": "https://i.imgur.com/U1pWRTb.mp4",
            "https://i.imgur.com/wzmLu0o.jpeg": "",
            "https://commons.wikimedia.org/wiki/File:Example.webm": "",
            "https://example.com/story?file=clip.mp4": ""}
        for link, file in found.items():
            self.assertEqual(articles.video_file(link), file)
            self.assertEqual(posts.is_media({"link": link}), bool(file), link)

    def test_the_list_plays_what_the_post_plays(self):
        for link in ("https://streamable.com/qa13lp", "https://youtu.be/h77baf0FXPA", "https://www.twitch.tv/some_one/clip/SoftSamosa-cSsP_nY0", "https://clips.twitch.tv/SoftSamosa"):
            self.assertTrue(posts.is_media({"link": link}), link)
        for link in ("https://www.twitch.tv/some_one", "https://clips.twitch.tv/embed?clip=x", "https://example.com/harbor"):
            self.assertFalse(posts.is_media({"link": link}), link)

    def test_streamable(self):
        self.web[articles.STREAMABLE + "qa13lp"] = '{"files": {"mp4": {"url": "//cdn.example/v.mp4"}}}'
        self.assertEqual(articles.streamable_video("https://streamable.com/qa13lp"), "https://cdn.example/v.mp4")
        self.assertEqual(articles.streamable_video("https://example.com/qa13lp"), "")


class SettingsPage(AppTest):
    def topics(self):
        data = self.page("/settings")
        return [{"key": t["key"], "name": t["name"], "slots": data["places"]["slots"][t["key"]], "subs": t["subs"]} for t in data["topics"]]

    def test_edit(self):
        topics = self.topics()
        topics[0]["name"] = "Machines"
        self.assertEqual(self.call("/settings", {"topics": topics, "popular": 0})[0], 200)
        data = self.page("/settings")
        self.assertEqual((data["topics"][0]["name"], data["places"]["popular"], data["places"]["fixed"]), ("Machines", 0, True))
        self.assertEqual(json.loads(self.call("/settings.json")[2]), data)
        status, _, body = self.call("/settings", {"topics": topics, "per_sub": 99})
        self.assertEqual((status, json.loads(body)["error"]), (400, "Posts per sub go from 1 to 5."))
        self.assertEqual(self.call("/settings", [1])[0], 400)

    def test_backup_and_restore(self):
        backup = json.loads(self.call("/settings/backup.json")[2])
        self.call("/subs/linux/remove", method="POST")
        self.assertEqual(self.call("/settings/restore", backup)[0], 200)
        self.assertEqual(json.loads(self.call("/settings/backup.json")[2]), backup)
        self.assertEqual(self.call("/settings/restore", {"settings": {}})[0], 400)

    def test_a_change_leaves_everything_else_alone(self):
        self.call("/settings", {"hidden_words": ["war"]})
        answer = json.loads(self.call("/settings", {"per_sub": 4})[2])
        self.assertEqual((answer["places"], answer["sizes"]), (self.page("/settings")["places"], self.page("/settings")["sizes"]))
        places = self.page("/settings")["places"]
        self.assertEqual((places["hidden_words"], places["per_sub"], places["fixed"]), (["war"], 4, False))
        self.assertEqual(self.call("/settings", {"topics": [dict(self.topics()[0], name="\ud800")]})[0], 400)
        topics = [dict(t, slots=None) for t in self.topics()]
        self.assertEqual(self.call("/settings", {"topics": [dict(topics[0], name="\ud800"), *topics[1:]]})[0], 200)
        self.assertEqual(self.call("/settings")[0], 200)

    def test_follow_pause_and_remove_a_sub(self):
        self.fake.posts.append(Post("ice1", "IceSkating", "Rinks", 5))
        status, _, body = self.call("/subs", {"sub": "r/iceskating", "topic": "culture"})
        self.assertEqual((status, json.loads(body)), (200, {"sub": "IceSkating"}))
        self.assertEqual(self.call("/subs", {"sub": "iceskating", "topic": "culture"})[0], 400)
        self.assertEqual(self.call("/subs", {"sub": "nosuchsub", "topic": "culture"})[0], 400)
        self.assertEqual(self.call("/subs/IceSkating/off", method="POST")[0], 204)
        self.assertTrue(next(s for s in self.page("/settings")["subs"] if s["sub"] == "IceSkating")["off"])
        self.assertEqual(self.call("/subs/iceskating/remove", method="POST")[0], 204)
        self.assertEqual(self.call("/subs/iceskating/remove", method="POST")[0], 404)

    def test_a_topic_goes_with_its_subs(self):
        keys = [t.key for t in self.app.store.settings().topics]
        money = self.app.store.settings().topics[3]
        self.call("/subs/stocks/off", method="POST")
        status, _, body = self.call("/settings", {"drop": money.key, "had": money.subs[:2]})
        self.assertEqual((status, json.loads(body)["error"]), (400, "Your subs changed in another tab. Reload the page and try again."))
        self.assertEqual(self.call("/settings", {"drop": money.key, "had": money.subs})[0], 200)
        settings = self.app.store.settings()
        self.assertEqual(([t.key for t in settings.topics], settings.off), ([k for k in keys if k != money.key], frozenset()))
        for topic in settings.topics[1:]:
            self.call("/settings", {"drop": topic.key, "had": topic.subs})
        last = self.app.store.settings().topics[0]
        status, _, body = self.call("/settings", {"drop": last.key, "had": last.subs})
        self.assertEqual((status, json.loads(body)["error"]), (400, "The last topic stays."))

    def test_a_pasted_address_adds_its_sub(self):
        self.fake.posts.append(Post("dock1", "docker", "Ships"))
        for n, typed in enumerate(("https://www.reddit.com/r/docker", "reddit.com/r/docker/", "https://old.reddit.com/r/Docker/?sort=top", " r/docker ")):
            self.assertEqual(json.loads(self.call("/subs", {"sub": typed, "topic": "tech"})[2]), {"sub": "docker"}, typed)
            self.call("/subs/docker/remove", method="POST")
        self.assertIn("error", json.loads(self.call("/subs", {"sub": "https://example.com/r/docker", "topic": "tech"})[2]))

    def test_what_a_read_post_does(self):
        self.app.refresher.refresh()
        self.page("/posts/text1")
        for style in ("thin", "gray", "sink", "same"):
            self.assertEqual(self.call("/settings", {"read_style": style})[0], 200)
            self.assertEqual(self.page("/")["read_style"], style)
            self.assertIn("text1", self.rows(), "it keeps its place; the page decides how it looks")
        self.assertEqual(self.call("/settings", {"read_style": "eat"})[0], 400)
        self.assertEqual(Settings.from_dict({"topics": [], "read_style": "eat"}).read_style, "thin", "one that another version knew")
        backup = json.loads(self.call("/settings/backup.json")[2])["settings"]
        self.assertEqual(backup.pop("read_style"), "same")
        old = {**backup, "refill": True}
        self.assertEqual((Settings.from_dict(old).read_style, Settings.from_backup(old).read_style), ("thin", "thin"), "saved by version 1.0")

    def test_own_order_of_topics(self):
        self.app.refresher.refresh()
        post = next(iter(self.app.store.shown_since(0).values()), None) or self.app.store.pool().posts[0]
        for topic, sub in (("tech", "gadgets"), ("culture", "books")):
            self.app.store.save_shown([(topic, dict(post, id=f"{sub}{n}", sub=sub, topic=topic)) for n in range(9)])
        for n in range(9):
            self.app.store.mark(f"books{n}", "open")
        shown = [t["key"] for t in self.page("/settings")["topics"]]
        self.assertEqual((shown, shown[0]), (self.page("/")["order"], "culture"), "Settings has the order of the page, most read first")
        mine = self.topics()[::-1]
        mine.append(mine.pop(0))
        keys = [t["key"] for t in mine]
        self.call("/settings", {"order": keys, "own_order": True})
        self.assertEqual(self.page("/")["order"], keys)
        self.assertEqual([t["key"] for t in self.page("/settings")["topics"]], keys)
        self.call("/settings", {"topics": [*mine[::-1], {"key": "", "name": "Boats", "subs": []}]})
        self.assertEqual([t["key"] for t in self.page("/settings")["topics"]][:-1], keys, "a tab with the old order does not undo it")
        backup = json.loads(self.call("/settings/backup.json")[2])
        self.assertTrue(backup["settings"]["own_order"])
        self.call("/settings", {"order": keys[::-1], "own_order": True})
        self.call("/settings/restore", backup)
        self.assertEqual([t["key"] for t in self.page("/settings")["topics"]][:-1], keys)
        self.call("/settings", {"own_order": False})
        self.assertEqual(self.page("/")["order"][0], "culture")

    def test_an_older_tab_takes_nothing_away(self):
        old = self.topics()
        keys = [t["key"] for t in old]
        self.call("/settings", {"topics": [*old, {"key": "", "name": "Boats", "subs": []}], "was": keys})
        self.assertEqual(self.call("/settings", {"slots": {"tech": 7}})[0], 200)
        data = self.page("/settings")
        self.assertEqual((data["places"]["slots"]["tech"], data["topics"][-1]["name"]), (7, "Boats"))
        status, _, body = self.call("/settings", {"topics": [dict(old[0], name="Machines"), *old[1:]], "was": keys})
        self.assertEqual((status, json.loads(body)["error"]), (400, "Your topics changed in another tab. Reload the page and try again."))

    def test_a_sub_that_cannot_be_looked_up_is_not_called_unknown(self):
        add = lambda name: json.loads(self.call("/subs", {"sub": name, "topic": "culture"})[2])["error"]
        self.fake.errors["/r/nosuchsub"] = (404, "Error: r/nosuchsub does not exist")
        self.assertEqual(add("nosuchsub"), "r/nosuchsub does not exist.")
        self.fake.errors["/r/boats"] = (404, "Error: Reddit blocked this request (403 Forbidden)")
        self.assertEqual(add("boats"), "Could not look for r/boats: Reddit blocked this request (403 Forbidden). Try again in a while.")

    def test_the_list_knows_that_posts_are_on_their_way(self):
        self.app.refresher.refresh()
        self.assertFalse(self.page("/")["is_fetching"])
        self.call("/subs/linux/off", method="POST")
        self.assertFalse(self.page("/")["is_fetching"], "nothing to fetch")
        self.call("/subs/linux/on", method="POST")
        self.assertTrue(self.page("/")["is_fetching"])
        self.app.refresher.refresh()
        self.assertFalse(self.page("/")["is_fetching"])

    def test_posts_stay_owed_until_they_come(self):
        refresher = self.app.refresher
        refresher.refresh()
        refresher.ask()
        with mock.patch.object(self.app.redlib, "hot_posts", side_effect=redlib.RedditError("no")), self.assertRaises(redlib.RedditError):
            refresher.refresh()
        self.assertTrue(refresher.owes_posts)
        self.assertTrue(refresher.is_due(), "no wait for the usual two hours")
        with mock.patch.object(self.app.redlib, "hot_posts", return_value=([], ["linux"])):
            for owed in (True, True, True, False):
                refresher.refresh()
                self.assertEqual((refresher.owes_posts, refresher.is_due()), (owed, False), "a sub that stays closed is not asked for ever")

    def silent(self, *paths):
        """Redlib gives no answer to addresses that start with one of `paths`. Returns the list of those asked."""
        ask, asked = self.app.redlib._get, []

        def answer(path, *args, **kwargs):
            if path.startswith(paths):
                asked.append(path)
                raise redlib.RedlibDown("no answer")
            return ask(path, *args, **kwargs)
        patch = mock.patch.object(self.app.redlib, "_get", answer)
        patch.start()
        self.addCleanup(patch.stop)
        return asked

    def test_one_topic_without_an_answer_does_not_keep_the_others_old(self):
        self.app.refresher.refresh()
        before = {p["id"] for p in self.app.store.pool().posts if p["sub"] == "technology"}
        self.fake.posts.append(Post("fresh1", "books", "A new story by the sea", 900, 1))
        self.silent("/r/technology+")
        self.app.refresher.refresh()
        after = {p["id"] for p in self.app.store.pool().posts}
        self.assertIn("fresh1", after)
        self.assertTrue(before and before <= after, "the silent topic keeps its earlier posts")

    def test_a_silent_redlib_is_asked_twice_and_then_left_alone(self):
        asked = self.silent("/r/")
        with self.assertRaises(redlib.RedlibDown):
            self.app.redlib.hot_posts(self.app.store.settings())
        self.assertEqual(len(asked), 2)

    def test_a_restart_of_redlib_leaves_no_bad_health(self):
        self.app.refresher.refresh()
        self.app.store._write("DELETE FROM threads")
        self.app.library._recent.clear()
        asked = self.silent("/comments/")
        for pid in ("text1", "text2", "linux1", "bridge1"):
            self.call(f"/posts/{pid}")
        self.assertEqual((len(asked) >= 4, self.call("/healthz")[0]), (True, 200))

    def test_a_clock_that_was_ahead_freezes_nothing(self):
        self.app.refresher.refresh()
        self.ahead = 86400
        self.page("/posts/text1")
        self.app.feed.current()
        self.ahead = 0
        next(post for post in self.fake.posts if post.id == "text1").comments = [Comment("<p>The newest one.</p>")]
        self.assertIn("The newest one.", json.dumps(self.page("/posts/text1")["comments"]))

    def test_a_program_that_checks_links_reads_nothing(self):
        self.app.refresher.refresh()
        self.assertEqual(self.call("/posts/text1", method="HEAD")[0], 200)
        self.assertEqual(self.rows()["text1"]["how"], "")

    def test_a_redlib_that_is_down_is_not_asked_for_ever(self):
        refresher = self.app.refresher
        refresher.refresh()
        refresher.ask()
        runs = 0
        with mock.patch.object(self.app.redlib, "hot_posts", side_effect=redlib.RedlibDown("no")), mock.patch("langosta.refresher.log"):
            while refresher.is_due() and runs < 20:
                refresher._running.acquire()
                refresher._run()
                runs += 1
        self.assertEqual((runs, refresher.owes_posts), (4, False))

    def test_a_change_cuts_the_copies_short(self):
        def ask(pid, calmly):
            self.app.refresher.ask()
        with mock.patch.object(self.app.library, "thread", side_effect=ask) as thread:
            self.app.refresher.refresh()
        self.assertEqual((thread.call_count, self.app.refresher.owes_posts), (1, True))

    def test_reading_moves_no_other_post(self):
        self.app.refresher.refresh()
        self.call("/settings", {"popular": 0})
        first = list(self.rows())
        for pid in first[1:9]:
            self.call(f"/posts/{pid}/skip", method="POST")
        self.assertEqual(list(self.rows()), first)

    def test_fewer_places_take_away_read_rows_too(self):
        self.app.refresher.refresh()
        self.call("/settings", {"top": "off"})
        key = next(k for k, n in Counter(row["topic"] for row in self.rows().values()).items() if n >= 3 and k != "popular")
        section = lambda: {pid: row for pid, row in self.rows().items() if row["topic"] == key}
        for pid in list(section()):
            self.page(f"/posts/{pid}")
        read = section()
        self.assertTrue(all(row["how"] for row in read.values()))
        with_places = lambda count: {"topics": [dict(t, slots=count if t["key"] == key else t["slots"]) for t in self.topics()]}
        before = with_places(len(read))
        self.call("/settings", with_places(2))
        self.assertEqual(set(section()), set(sorted(read, key=lambda pid: read[pid]["leaves"])[-2:]), "the last to leave stay")
        last = max(read, key=lambda pid: read[pid]["leaves"])
        self.call("/settings", {"hidden_words": [read[last]["title"]]})
        self.assertEqual(len([pid for pid in section() if pid in read]), 2, "a hidden post holds no place")
        self.call("/settings", {**before, "hidden_words": []})
        self.assertEqual(set(section()), set(read), "more places bring them back")
        self.call("/settings", {"popular": 0})
        self.assertFalse(any(row["topic"] == "popular" for row in self.rows().values()))

    def test_adult_posts_and_hidden_words(self):
        self.fake.posts.append(Post("adult1", "linux", "Marked as adult", 900, nsfw=True))
        self.app.refresher.refresh()
        self.assertNotIn("adult1", self.rows())
        self.call("/settings", {"topics": self.topics(), "adult": True, "hidden_words": ["calendar", "miss most"]})
        self.assertTrue(self.app.refresher.is_due())
        self.app.refresher.refresh()
        self.assertIn("adult1", self.rows())
        self.assertNotIn("text1", self.rows())

    def test_reddit_session(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.multiple(reddit_session, WAIT=0, FIRST_WAIT=0):
            self.app.session.path = folder + "/session.txt"
            session = self.page("/")["session"]
            self.assertEqual((session["missing"], session["failing"]), (True, False), "no login is asked for while posts load")
            claims = base64.urlsafe_b64encode(b'{"exp": 1800000000.5}').decode().rstrip("=")
            cookie = f"eyJhbGciOiJSUzI1NiJ9.{claims}.signature"
            self.assertEqual(self.call("/session", {"cookie": f"reddit_session={cookie}; Path=/"})[0], 200)
            self.assertEqual(Path(self.app.session.path).read_text(), f"reddit_session={cookie}\n")
            _, _, body = self.call("/settings")
            self.assertNotIn(cookie.encode(), body)
            self.assertEqual(self.page("/settings")["session"]["expires"], "2027-01-15")
            self.assertEqual(self.call("/session", {"cookie": "short"})[0], 400)
            self.fake.errors["/comments/"] = (404, "Error: Reddit blocked this request (403 Forbidden)")
            status, _, body = self.call("/session", {"cookie": "x" * 40})
            self.assertEqual((status, "blocked" in json.loads(body)["error"]), (400, True))
            self.assertFalse(self.app.redlib.failed)
            self.assertIn(cookie, Path(self.app.session.path).read_text(), "a refused cookie does not replace the old one")

    def test_refused_posts_are_noted_until_one_opens(self):
        self.app.refresher.refresh()
        self.fake.errors["/comments/"] = (404, "Error: Reddit blocked this request (403 Forbidden)")
        self.app.library._recent.clear()
        for pid in ("bridge1", "text1", "text2"):
            self.app.library.thread(pid)
        self.assertIn("saved copy", self.page("/")["note"])
        self.fake.errors.clear()
        self.app.refresher.refresh()
        self.assertEqual(self.page("/")["note"], "")

    def test_one_bad_post_opened_again_and_again_is_no_trouble(self):
        self.app.refresher.refresh()
        self.fake.errors["/comments/gated1"] = (404, "Reddit refused this request")
        for _ in range(4):
            self.assertEqual(self.call("/posts/gated1")[0], 502)
        self.assertEqual(self.page("/")["note"], "")

    def test_a_refresh_finds_a_block_by_itself(self):
        self.app.refresher.refresh()
        self.fake.errors["/comments/"] = (404, "Error: Reddit blocked this request (403 Forbidden)")
        self.app.library._recent.clear()
        self.app.library.thread("bridge1")
        self.assertEqual(self.page("/")["note"], "")
        self.app.refresher.refresh()
        self.assertIn("saved copy", self.page("/")["note"])

    def test_a_paused_sub_leaves_the_list(self):
        self.app.refresher.refresh()
        self.assertIn("text1", self.rows())
        self.call("/subs/selfhosted/off", method="POST")
        self.assertNotIn("text1", self.rows())


class Kept(AppTest):
    LINK = "https://example.com/harbor-bridge"

    def setUp(self):
        super().setUp()
        self.web[self.LINK] = ARTICLE
        self.app.refresher.refresh()

    def keep(self, pid):
        self.assertEqual(self.call(f"/posts/{pid}/keep", {})[0], 204)
        self.app.keeper.complete(pid)

    def reddit_changes(self, pid, **facts):
        self.fake.posts = [dataclasses.replace(post, **facts) if post.id == pid else post for post in self.fake.posts]
        self.app.library._recent.clear()

    def test_a_kept_post_is_on_its_page_and_marked(self):
        self.assertEqual((self.page("/")["kept_n"], self.page("/posts/bridge1")["kept"]), (0, False))
        self.keep("bridge1")
        self.assertEqual((self.page("/")["kept_n"], self.page("/posts/bridge1")["kept"]), (1, True))
        self.assertTrue(self.rows()["bridge1"]["kept"])
        row, = self.page("/kept")["posts"]
        self.assertEqual((row["id"], row["sub"], row["excerpt"][:11]), ("bridge1", "news", "Plain words"))

    def test_letting_go_can_be_undone_for_a_day(self):
        self.keep("text1")
        at = self.page("/kept")["posts"][0]["kept_at"]
        self.call("/posts/text1/drop", {})
        self.assertEqual(self.page("/kept")["posts"], [])
        self.app.keeper.tidy()
        self.ahead = 60
        self.keep("text1")
        self.assertEqual(self.page("/kept")["posts"][0]["kept_at"], at)
        self.call("/posts/text1/drop", {})
        self.ahead = 2 * 86400
        self.app.keeper.tidy()
        self.assertEqual([self.app.store._rows(f"SELECT COUNT(*) FROM {table}")[0][0] for table in ("kept", "kept_copies", "kept_files")], [0, 0, 0])

    def test_the_copy_outlives_reddit_the_site_and_the_other_copies(self):
        self.keep("bridge1")
        self.keep("picture1")
        comments = len(self.page("/posts/bridge1")["comments"])
        self.fake.errors["/"] = (404, "Error: Reddit blocked this request (403 Forbidden)")
        self.web.clear()
        self.ahead = 40 * 86400
        self.app.library._recent.clear()
        self.app.store.prune(time.time() + self.ahead)
        asked = len(self.fake.asked)
        page = self.page("/posts/bridge1")
        self.assertEqual((len(page["comments"]), page["article_state"], page["kept_copy"]["is_gone"], page["post"]["age"]), (comments, "ok", False, "40d ago"))
        self.assertEqual([other["id"] for other in page["story"]], ["bridge2"])
        self.assertEqual(self.call("/posts/bridge2/comments.json")[0], 200)
        self.assertIn("Plain words", json.loads(self.call("/posts/bridge1/article.json")[2])["paragraphs"][0])
        picture = self.page("/posts/picture1")["post"]["image"]
        status, headers, body = self.call(picture)
        self.assertEqual((status, headers["Content-Type"].split(";")[0], bool(body)), (200, "image/svg+xml", True))
        self.assertEqual(len(self.fake.asked), asked, "nothing of it is asked from Reddit again")

    def test_a_young_copy_grows_and_a_removal_does_not_reach_it(self):
        self.keep("text1")
        self.reddit_changes("text1", body="<p>And now it says more.</p>")
        self.assertIn("says more", self.page("/posts/text1")["post"]["body"])
        for body in ("<p>[removed]</p>", "<p>[deleted]</p>"):
            self.reddit_changes("text1", body=body)
            page = self.page("/posts/text1")
            self.assertIn("says more", page["post"]["body"])
            self.assertTrue(page["kept_copy"]["is_gone"])

    def test_a_kept_post_is_safe_before_anything_is_asked(self):
        self.fake.errors["/"] = (404, "Error: Reddit blocked this request (403 Forbidden)")
        with mock.patch("langosta.keeper.log"):
            self.keep("bridge1")
        row, = self.page("/kept")["posts"]
        self.assertEqual((row["excerpt"][:11], self.app.store.is_copied("bridge1"), self.app.store.is_copied("bridge2")), ("Plain words", True, True))

    def test_the_copy_follows_the_thread_until_it_is_over(self):
        self.keep("text1")
        post = next(post for post in self.fake.posts if post.id == "text1")
        post.comments = [*post.comments, Comment("<p>Late, on the second day.</p>")]
        self.app.library._recent.clear()
        self.ahead = 49 * 3600
        self.app.keeper.tidy()
        self.assertIn("Late, on the second day.", json.dumps(self.page("/posts/text1")["comments"]))
        self.assertTrue(self.app.store.kept_post("text1")["settled"])
        asked = len(self.fake.asked)
        self.app.keeper.tidy()
        self.assertEqual(len(self.fake.asked), asked)

    def test_an_old_post_can_be_let_go_and_taken_back(self):
        self.keep("text1")
        self.ahead = 40 * 86400
        self.app.store.prune(time.time() + self.ahead)
        self.call("/posts/text1/drop", {})
        self.keep("text1")
        self.assertEqual(len(self.page("/kept")["posts"]), 1)
        self.assertTrue(self.page("/posts/text1")["kept_copy"])

    def test_removed_words_and_pictures_stay_in_the_copy(self):
        self.keep("text1")
        self.keep("picture1")
        first = next(post for post in self.fake.posts if post.id == "text1").comments[0]
        self.reddit_changes("text1", comments=[dataclasses.replace(first, body="<p>[removed]</p>")])
        self.assertIn("The first answer", self.page("/posts/text1")["comments"][0]["body"])
        self.reddit_changes("text1", comments=[])
        self.assertIn("The first answer", self.page("/posts/text1")["comments"][0]["body"])
        self.reddit_changes("picture1", image="")
        post = self.page("/posts/picture1")["post"]
        self.assertEqual((post["kind"], bool(post["image"])), ("image", True))

    def test_pictures_in_the_text_and_missing_parts_come_later(self):
        self.reddit_changes("text1", body='<p>Look: <img src="/img/dance.gif"></p>')
        self.page("/posts/text1")
        self.fake.errors["/img/"] = (503, "busy")
        self.keep("text1")
        self.assertIsNone(self.app.store.file("/img/dance.gif"))
        self.fake.errors.clear()
        self.app.keeper.tidy()
        self.assertEqual(self.app.store.file("/img/dance.gif")[0], "image/gif")
        self.fake.errors["/img/"] = (404, "gone")
        self.assertEqual(self.call("/still/img/dance.gif")[2], GIF_STILL + b";")

    def test_the_article_is_copied_even_when_reddit_refuses(self):
        self.page("/posts/bridge1")
        self.app.store._write("UPDATE threads SET at = at - 86400")
        self.app.library._recent.clear()
        self.app.store._write("DELETE FROM articles")
        self.fake.errors["/comments/"] = (404, "Error: Reddit blocked this request (403 Forbidden)")
        with mock.patch("langosta.keeper.log"):
            self.keep("bridge1")
        self.assertTrue(self.app.store.copied_article("bridge1"))
        self.assertFalse(self.app.store.kept_post("bridge1")["settled"])

    def test_a_full_disk_does_not_hide_the_live_page_of_a_kept_post(self):
        self.keep("text1")
        self.reddit_changes("text1", body="<p>And now it says more.</p>")
        write = self.app.store._write

        def full(sql, *values, **options):
            if "kept_copies" in sql:
                raise sqlite3.OperationalError("database or disk is full")
            return write(sql, *values, **options)
        with mock.patch.object(self.app.store, "_write", full), mock.patch("langosta.store.log"):
            page = self.page("/posts/text1")
            self.assertEqual(self.call("/posts/picture1/keep", {})[0], 204)
        self.assertIn("says more", page["post"]["body"])

    def test_what_could_not_be_copied_is_tried_again(self):
        self.app.store._write("DELETE FROM threads")
        self.app.library._recent.clear()
        self.fake.errors["/comments/"] = (404, "Error: Reddit blocked this request (403 Forbidden)")
        with mock.patch("langosta.keeper.log"):
            self.keep("text1")
        self.assertFalse(self.app.store.is_copied("text1"))
        self.fake.errors.clear()
        self.app.keeper.tidy()
        self.assertTrue(self.app.store.is_copied("text1"))

    def test_only_a_known_post_can_be_kept(self):
        self.assertEqual(self.call("/posts/nobody1/keep", {})[0], 404)
        self.assertEqual(self.call("/posts/text1/keep", {}, headers={"Sec-Fetch-Site": "cross-site"})[0], 403)

    def test_an_older_version_still_opens_the_file(self):
        self.assertEqual(self.app.store._rows("PRAGMA user_version")[0][0], 1)


class RssFeed(AppTest):
    def feed(self, path="/feed.xml", **headers):
        status, got, body = self.call(path, headers=headers)
        self.assertEqual((status, got["Content-Type"]), (200, "application/rss+xml; charset=utf-8"))
        return {item.findtext("guid").removeprefix("reddit-"): item for item in ElementTree.fromstring(body).iter("item")}

    def setUp(self):
        super().setUp()
        self.app.refresher.refresh()

    def test_it_holds_the_list_with_full_addresses(self):
        items = self.feed()
        self.assertEqual(items.keys(), self.rows().keys())
        self.assertEqual(items["text1"].findtext("link"), f"{self.base}/posts/text1")
        self.assertIn("Mine is the calendar", items["text1"].findtext("description"))
        self.assertIn(f'src="{self.base}/', items["picture1"].findtext("description"))
        self.assertTrue(self.feed(**{"X-Forwarded-Proto": "https"})["text1"].findtext("link").startswith("https://"))

    def test_reading_a_post_leaves_it_in_and_a_skip_takes_it_out(self):
        self.feed()
        self.page("/posts/text1")
        self.call("/posts/text2/skip", {})
        items = self.feed()
        self.assertIn("text1", items)
        self.assertNotIn("text2", items)

    def test_a_day_brings_no_more_than_the_list_has_places(self):
        before = self.feed()
        better = [Post(f"better{n}", "space", f"Rocket number {n} lands on barge {n * 7}", 9000 + n, 1) for n in range(9)]
        self.fake.posts += better
        self.app.refresher.refresh()
        self.assertTrue({post.id for post in better} & self.rows().keys(), "the list takes them")
        places = sum(self.app.settings_data()["places"]["slots"].values()) + 2 + self.app.store.settings().popular
        self.assertLessEqual(len(self.feed()), places)
        self.assertLessEqual(before.keys(), self.feed().keys(), "what is in the feed stays")

    def test_one_story_comes_once(self):
        self.assertEqual(len({"bridge1", "bridge2"} & self.feed().keys()), 1)
        busy = next(post for post in self.fake.posts if post.id == "bridge2")
        busy.comments_n = 90000
        self.app.refresher.refresh()
        self.assertEqual(len({"bridge1", "bridge2"} & self.feed().keys()), 1)

    def test_a_topic_has_its_own(self):
        topic = self.app.store.settings().topic_of("space")
        self.assertEqual({item.findtext("category") for item in self.feed(f"/feed/{topic}.xml").values()} - set(self.app.store.settings().topics[[t.key for t in self.app.store.settings().topics].index(topic)].subs), set())
        self.assertEqual(self.call("/feed/nothing.xml")[0], 404)

    def test_odd_titles_stay_valid(self):
        self.fake.posts.append(Post("odd1", "space", "Fish & <b>chips</b> \x07 ]]>", 5000))
        self.app.refresher.refresh()
        self.assertIn("Fish & <b>chips</b>", self.feed()["odd1"].findtext("title"))


class Safety(AppTest):
    def test_other_sites_cannot_change_anything(self):
        for headers in ({"Sec-Fetch-Site": "cross-site"}, {"Origin": "https://evil.example"}):
            self.assertEqual(self.call("/subs/linux/off", method="POST", headers=headers)[0], 403)
        self.assertEqual(self.call("/subs/linux/off", method="POST", headers={"Origin": self.base})[0], 204)

    def test_only_the_owners_names_reach_it(self):
        for host in ("evil.example", "evil.example:8080", "127.0.0.1.evil.example"):
            self.assertEqual(self.call("/", headers={"Host": host})[0], 403, host)
        for host in ("localhost:8080", "192.168.1.5", "[::1]:8080", "server", "server.local", "reader.tail1234.ts.net"):
            self.assertEqual(self.call("/settings", headers={"Host": host})[0], 200, host)

    def test_broken_lengths(self):
        for length in ("-1", "abc", "99999999"):
            connection = http.client.HTTPConnection("127.0.0.1", int(self.base.rsplit(":", 1)[1]), timeout=5)
            connection.putrequest("POST", "/settings")
            connection.putheader("Content-Length", length)
            connection.endheaders()
            self.assertIn(connection.getresponse().status, (400, 413))
            connection.close()

    def test_titles_cannot_leave_their_place(self):
        title = "</script><script>alert(1)</script><!--<script>"
        self.fake.posts.append(Post("evil1", "linux", title))
        self.assertEqual(self.page("/posts/evil1")["post"]["title"], title)
        body = self.call("/posts/evil1")[2].decode()
        self.assertNotIn("<script>alert", body)
        self.assertNotIn("<!--", body)

    def test_pages_carry_the_security_policy(self):
        self.assertIn("script-src 'self';", self.call("/settings")[1]["Content-Security-Policy"])

    def test_article_links_cannot_reach_the_home_network(self):
        with self.assertRaises(urllib.error.URLError) as caught:
            web_client.get_public(self.fake.url + "/img/x")
        self.assertIsInstance(caught.exception.reason, web_client.PrivateAddress)
        self.assertEqual(self.fake.asked, [])

    def test_answers_are_compressed_for_browsers_that_ask(self):
        plain = self.call("/settings")[2]
        _, headers, body = self.call("/settings", headers={"Accept-Encoding": "gzip"})
        self.assertEqual((headers["Content-Encoding"], gzip.decompress(body)), ("gzip", plain))

    def test_files_outside_static_stay_out_of_reach(self):
        for path in ("/assets/abc/../config.py", "/assets/abc/%2e%2e/config.py", "/assets/abc//etc/passwd"):
            self.assertEqual(self.call(path)[0], 404, path)
