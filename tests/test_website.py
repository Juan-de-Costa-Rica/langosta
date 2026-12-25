"""The demo on the website: every address in its pages leads to a saved file."""
import json
import re
import tempfile
import time
import unittest
import xml.dom.minidom
from pathlib import Path
from unittest import mock

from website import build, paper


class Demo(unittest.TestCase):
    def test_every_address_is_saved(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch("langosta.refresher.log"):
            build.save_demo(Path(folder) / "demo")
            pages = list(Path(folder).rglob("*.html"))
            self.assertGreater(len(pages), 18)
            for page in pages:
                text = page.read_text()
                for address in re.findall(r'"(/demo/[^"\s]*)"', text):
                    self.assertTrue((Path(folder) / address.split("?")[0].strip("/")).exists(), f"{address} in {page}")
                self.assertNotRegex(text, r'"/(posts|assets|settings|img|preview)/', "an address outside the demo")
                self.assertNotIn("127.0.0.1", text)
                self.assertNotIn(build.PICTURE_HOST, text)

    def test_a_page_that_takes_cards_shows_once_it_exists(self):
        for cards, shown in (({"GitHub Sponsors": ""}, False), ({"GitHub Sponsors": "https://github.com/sponsors/x"}, True)):
            with tempfile.TemporaryDirectory() as folder, mock.patch.object(build, "CARDS", cards):
                build.save_front(Path(folder))
                text = (Path(folder) / "index.html").read_text()
                self.assertEqual("https://github.com/sponsors/x" in text, shown)
                self.assertNotIn("{{", text)

    def test_the_guides_have_the_front_pages_looks(self):
        with tempfile.TemporaryDirectory() as folder:
            build.save_front(Path(folder))
            for guide in build.GUIDES:
                text = (Path(folder) / guide / "index.html").read_text()
                self.assertNotIn("{{", text)
                self.assertIn('href="/#install"', text)
                self.assertIn(f'<link rel="canonical" href="{build.SITE}/{guide}">', text)
                self.assertIn(f"<loc>{build.SITE}/{guide}</loc>", (Path(folder) / "sitemap.xml").read_text())
            self.assertIn('href="/guide/redlib/"', (Path(folder) / "guide/index.html").read_text())
            redlib = (Path(folder) / "guide/redlib/index.html").read_text()
            self.assertIn('href="/guide/"', redlib)
            self.assertIn('id="rss"', redlib)
            self.assertIn('href="/guide/redlib/#rss"', (Path(folder) / "guide/index.html").read_text())
            self.assertIn('id="2027"', (Path(folder) / "guide/index.html").read_text())
            for address in re.findall(r"<loc>https://langosta.online/(.*?)</loc>", (Path(folder) / "sitemap.xml").read_text()):
                self.assertTrue(address == "hn/" or (Path(folder) / address / "index.html").exists(), address)


class Paper(unittest.TestCase):
    NOW = 1798160000  # 2026-12-25 UTC

    def setUp(self):
        self.on_the_site = set()  # days whose list the live site has
        patch = mock.patch.object(paper, "is_there", lambda address: address.rstrip("/").rpartition("/")[2] in self.on_the_site)
        patch.start()
        self.addCleanup(patch.stop)

    def ask(self, address):
        """Hacker News, made up: 40 stories, the later ones with more comments."""
        if "search_by_date" in address:
            kinds = (["story"], ["story", "ask_hn"], ["story", "show_hn"])
            return {"hits": [{
                "objectID": str(100 + n), "title": ("\"For you\" (/settings) <b>x</b> " if n == 39 else "") + ("Show HN: " if n % 3 == 2 else "") + " ".join(f"{word}{n}" for word in ("harbor", "museum", "winter")), "num_comments": 10 + n * n, "created_at_i": self.NOW - n * 1500,
                "url": f"https://site{n}.example/a?x=1&copy=2" if n % 3 != 1 else None, "story_text": "Why <i>not</i>?<p>Say it." if n % 3 == 1 else None, "points": n, "author": "ann",
                "_tags": kinds[n % 3]} for n in range(40)]}
        if "/109" in address:
            raise OSError("this story does not load")
        if "firebaseio" in address:
            return {"kids": [2, 1]}
        reply = {"id": 3, "text": "A reply", "author": "li", "children": []}
        return {"children": [{"id": 1, "text": "Second", "author": "bo", "children": []}, {"id": 9, "text": None, "author": None, "children": []},
                             {"id": 2, "text": "First, with a <a href=\"https://x.example\">link</a> <script>bad()</script>", "author": "abbot", "children": [reply]}]}

    def test_every_address_is_saved_and_nothing_says_reddit(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(paper, "ask", self.ask), mock.patch("builtins.print"), mock.patch("langosta.refresher.log"), mock.patch("time.time", lambda: self.NOW):
            out = Path(folder) / "hn"
            self.assertGreaterEqual(paper.save_paper(out, paper.stories(self.NOW), self.NOW), paper.MIN_STORIES)
            pages = list(out.rglob("*.html"))
            for page in pages:
                text = page.read_text()
                for address in re.findall(r'"(/hn/[^"\s]*)"', text):
                    self.assertTrue((Path(folder) / address.split("?")[0].strip("/")).exists(), f"{address} in {page}")
                self.assertNotRegex(text, r'"/(posts|assets|settings)/', "an address outside the paper")
                self.assertNotIn("127.0.0.1", text)
            thread = json.loads(next(out.glob("posts/*/comments.json")).read_text())
            self.assertEqual([comment["author"] for comment in thread["comments"] if comment["depth"] == 0], ["abbot", "bo"], "as Hacker News ranks them")
            self.assertNotIn("bad()", json.dumps(thread))
            self.assertFalse(thread["comments"][0]["bot"], "a name, not one of Reddit's bots")
            shown = {post["id"]: post for post in json.loads((out / "list.json").read_text())["posts"]}
            self.assertTrue(any("x=1&copy=2" in post["link"] for post in shown.values()))
            self.assertIn('"For you" (/settings) <b>x</b>', shown["139"]["title"], "a story's words stay as they are")
            self.assertFalse(any(post.get(reason, "").startswith("For you") for post in shown.values() for reason in ("why", "top_why")))
            front = (out / "index.html").read_text()
            self.assertIn("Most talked about", front)
            self.assertNotIn('"leaves"', front)
            self.assertNotIn("<b>x</b>", front)
            self.assertEqual(len(xml.dom.minidom.parse(str(out / "feed.xml")).getElementsByTagName("item")), 1)

    def test_the_list_reads_without_scripts(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(paper, "ask", self.ask), mock.patch("builtins.print"), mock.patch("langosta.refresher.log"), mock.patch("time.time", lambda: self.NOW):
            out = Path(folder) / "hn"
            count = paper.save_paper(out, paper.stories(self.NOW), self.NOW)
            day = time.strftime("%Y-%m-%d", time.gmtime(self.NOW))
            front = (out / "index.html").read_text()
            plain = front.partition("<noscript>")[2].partition("</noscript>")[0]
            self.assertEqual(len(re.findall(r'<li><a href="/hn/posts/\d+/">', plain)), count)
            self.assertIn(paper.long_date(self.NOW), plain)
            self.assertIn("&quot;For you&quot; (/settings) &lt;b&gt;x&lt;/b&gt;", plain, "a story's words, not as markup")
            self.assertIn("<title>Hacker News daily", front)
            kept = (out / day / "index.html").read_text()
            self.assertEqual(kept.count('<li><a href="https://news.ycombinator.com/item?id='), count)
            self.assertIn(f"/hn/{day}/</link>", (out / "feed.xml").read_text())

    def test_earlier_days_are_the_last_seven_the_site_has(self):
        have = [f"2026-12-{day:02}" for day in (24, 23, 21, 20, 19, 18, 17, 16, 15)]
        self.on_the_site = {*have, "2026-12-25"}
        self.assertEqual([paper.day_of(then) for then in paper.earlier_days(self.NOW)], have[:7])

    def test_a_site_that_does_not_answer_ends_the_search(self):
        with mock.patch.object(paper, "is_there", side_effect=[True, OSError("down")]) as asked, mock.patch("builtins.print"):
            self.assertEqual(len(paper.earlier_days(self.NOW)), 1)
        self.assertEqual(asked.call_count, 2)

    def test_the_paper_leads_to_earlier_days_and_has_the_light_fonts(self):
        self.on_the_site = {"2026-12-23"}
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(paper, "ask", self.ask), mock.patch("builtins.print"), mock.patch("langosta.refresher.log"), mock.patch("time.time", lambda: self.NOW):
            out = Path(folder) / "hn"
            paper.save_paper(out, paper.stories(self.NOW), self.NOW)
            link = '<a href="/hn/2026-12-23/">December 23</a>'
            self.assertIn(link, (out / "index.html").read_text())
            self.assertIn(link, (out / "2026-12-25/index.html").read_text())
            self.assertIn(json.dumps(f"<p>Earlier days: {link}</p>"), (out / "paper.js").read_text())
            for name, light in paper.FONTS.items():
                self.assertEqual(next(out.glob(f"assets/*/{name}")).read_bytes(), light.read_bytes())

    def test_no_paper_on_a_day_without_stories(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch("langosta.refresher.log"), self.assertRaises(SystemExit):
            paper.save_paper(Path(folder) / "hn", [], self.NOW)


if __name__ == "__main__":
    unittest.main()
