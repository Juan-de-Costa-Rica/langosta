"""The demo on the website: every address in its pages leads to a saved file."""
import email.message
import itertools
import json
import re
import tempfile
import time
import unittest
import urllib.error
import xml.dom.minidom
from pathlib import Path
from unittest import mock

from langosta import web_client
from website import build, paper, paper_articles, posts


class Demo(unittest.TestCase):
    def test_every_address_is_saved(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch("langosta.refresher.log"):
            build.save_demo(Path(folder) / "demo")
            pages = list(Path(folder).rglob("*.html"))
            self.assertGreater(len(pages), 18)
            for page in pages:
                text = page.read_text()
                for address in re.findall(r'"(/demo/[^"\\\s]*)\\?"', text):
                    self.assertTrue((Path(folder) / address.split("?")[0].strip("/")).exists(), f"{address} in {page}")
                self.assertNotRegex(text, r'"/(posts|assets|settings|img|preview)/', "an address outside the demo")
                self.assertNotIn("127.0.0.1", text)
                self.assertNotIn(build.PICTURE_HOST, text)
            front = (build.HERE / "index.html").read_text() + (build.HERE.parent / "README.md").read_text()
            for address in re.findall(r"/demo/[\w/]*", front):
                self.assertTrue((Path(folder) / address.strip("/") / "index.html").exists(), f"{address} on the front page or in the README")

    def test_the_day_has_the_shape_of_a_real_one(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch("langosta.refresher.log"):
            out = Path(folder) / "demo"
            build.save_demo(out)
            listed = json.loads((out / "list.json").read_text())["posts"]
            self.assertGreaterEqual(sum(bool(post["also"]) for post in listed), 8, "stories that several subs talk about")
            self.assertGreaterEqual(sum(bool(post["also_src"]) for post in listed), 6, "stories with more than one source")
            for post in listed:
                comments = json.loads((out / f"posts/{post['id']}/comments.json").read_text())["comments"]
                self.assertGreaterEqual(len(comments), 40, post["id"])
                self.assertGreaterEqual(max(comment["depth"] for comment in comments), 2, post["id"])
            for name in ("img/goat", "preview/pre/ferry"):  # a GIF post, and a GIF in a comment
                self.assertGreater((out / f"{name}.gif").stat().st_size, 10 * (out / f"still/{name}.gif").stat().st_size)
            self.assertEqual((out / "preview/pre/goat.gif").read_bytes(), (out / "still/img/goat.gif").read_bytes())  # on the list it stands still

    def test_an_article_of_the_day_is_read(self):
        links = {post.link for post in (*posts.posts(), *posts.popular(), *posts.elsewhere()) if post.link}
        self.assertEqual(links, set(posts.ARTICLES), "an article without a post, or a post without its article")

    def test_a_page_that_takes_cards_shows_once_it_exists(self):
        for cards, shown in (({"GitHub Sponsors": ""}, False), ({"GitHub Sponsors": "https://github.com/sponsors/x"}, True)):
            with tempfile.TemporaryDirectory() as folder, mock.patch.object(build, "CARDS", cards):
                build.save_front(Path(folder))
                text = (Path(folder) / "index.html").read_text()
                self.assertEqual("https://github.com/sponsors/x" in text, shown)
                for anchor in set(re.findall(r'href="/?#([\w-]+)"', text)):
                    self.assertIn(f'id="{anchor}"', text, "a link of the menu that leads nowhere")
                self.assertNotIn("{{", text)

    def test_links_into_the_repos_pages_find_their_heading(self):
        root = Path(build.__file__).parent.parent
        for page in Path(build.__file__).parent.glob("*.html"):
            for file, anchor in re.findall(r'\{\{REPO\}\}(?:/blob/main/([\w./-]+))?#([\w-]+)"', page.read_text()):
                heads = re.findall(r"(?m)^#+ (.+)$", (root / (file or "README.md")).read_text())
                self.assertIn(anchor, [re.sub(r"[^\w -]", "", head.lower()).replace(" ", "-") for head in heads], f"{page.name} links to it")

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
            frontends = (Path(folder) / "guide/frontends/index.html").read_text()
            for other in ("guide", "guide/redlib"):
                self.assertIn(f'href="/{other}/"', frontends)
                self.assertIn('href="/guide/frontends/"', (Path(folder) / other / "index.html").read_text())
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
        articles = mock.patch.object(paper_articles, "read", self.article)
        articles.start()
        self.addCleanup(articles.stop)

    def article(self, url):
        if "site39." in url:
            raise ValueError("an odd page")
        if "reddit.com" in url:
            return {"error": "the site refused (401)"}
        return dict(paper_articles.view(url, "A title", ["How it starts."], 900), start_only=True, framed="" if "site38." in url else url, pictures=[])

    def ask(self, address):
        """Hacker News, made up: 40 stories, the later ones with more comments."""
        if "search_by_date" in address:
            kinds = (["story"], ["story", "ask_hn"], ["story", "show_hn"])
            return {"hits": [{
                "objectID": str(100 + n), "title": ("\"For you\" (/settings) <b>x</b> " if n == 39 else "") + ("Show HN: " if n % 3 == 2 else "") + " ".join(f"{word}{n}" for word in ("harbor", "museum", "winter")), "num_comments": 10 + n * n, "created_at_i": self.NOW - n * 1500,
                "url": "https://www.reddit.com/r/books/comments/abc1/x/" if n == 36 else f"https://site{n}.example/a?x=1&copy=2" if n % 3 != 1 else None, "story_text": "Why <i>not</i>?<p>Say it." if n % 3 == 1 else None, "points": n, "author": "ann",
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
            self.assertEqual(next(iter(shown)), max(shown, key=lambda pid: shown[pid]["rank"]), "the story on top is the one talked about most, also when it is yesterday's")
            self.assertIn('"For you" (/settings) <b>x</b>', shown["139"]["title"], "a story's words stay as they are")
            self.assertFalse(any(post.get(reason, "").startswith("For you") for post in shown.values() for reason in ("why", "top_why")))
            front = (out / "index.html").read_text()
            self.assertIn("Most talked about", front)
            self.assertNotIn('"leaves"', front)
            scripts = {name: next(out.glob(f"assets/*/js/{name}.js")).read_text() for name in ("source-switch", "source-content", "list")}
            self.assertNotIn('"r/"', scripts["source-switch"])
            self.assertNotIn("reddit", scripts["source-content"], "a link to Reddit is a link to a site")
            self.assertNotIn("isAskingDay(data", scripts["list"], "the foot asks already")
            self.assertIn("the end of Hacker News.", scripts["list"], "the paper ends its own site, not Reddit")
            self.assertNotIn("<b>x</b>", front)
            self.assertEqual(len(xml.dom.minidom.parse(str(out / "feed.xml")).getElementsByTagName("item")), 1)

    def test_a_story_shows_the_start_of_its_article(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(paper, "ask", self.ask), mock.patch("builtins.print"), mock.patch("langosta.refresher.log"), mock.patch("time.time", lambda: self.NOW):
            out = Path(folder) / "hn"
            paper.save_paper(out, paper.stories(self.NOW), self.NOW)
            read = {file.parent.name: json.loads(file.read_text()) for file in out.glob("posts/*/article.json")}
            self.assertEqual(read["138"]["paragraphs"], ["How it starts."])
            self.assertFalse(read["138"]["framed"])
            self.assertIn("401", read["136"]["error"])
            self.assertIn('"kind": "article"', (out / "posts/136/index.html").read_text(), "to the paper Reddit is a site like others")
            self.assertIn("could not be read", read["139"]["error"], "one odd page does not stop the paper")
            self.assertIn("read-here", next(out.glob("assets/*/js/article.js")).read_text())

    def test_the_papers_own_styles_do_not_reach_the_apps_parts(self):
        app = re.sub(r"(?s)/\*.*?\*/", "", "".join(file.read_text() for file in (*paper.STATIC.glob("css/*.css"), *paper.STATIC.glob("js/*.js"))))
        meant = {"cog", "chip", "modes", "ar", "ar-img", "pp-facts"}  # the app's, changed on purpose
        for name in set(re.findall(r"(?m)(?:^|, )\.([a-z][\w-]*)", paper.STYLE)) - meant:
            self.assertFalse(re.search(rf"(?<![\w-]){name}(?![\w-])", app), f"the app has a part called {name} too")

    def test_a_changed_script_has_a_new_address(self):
        before = paper.own_version()
        with mock.patch.object(paper, "STYLE", paper.STYLE + ".new {}"):
            self.assertNotEqual(paper.own_version(), before)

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
            self.assertIn("by comments, not points", next(out.glob("assets/*/js/list.js")).read_text(), "the paper says at its top what it is")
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

    def test_the_stories_do_not_change_while_the_pages_are_saved(self):
        ticks = itertools.count(self.NOW, 0.001)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(paper, "ask", self.ask), mock.patch("builtins.print"), mock.patch("langosta.refresher.log") as log, mock.patch("time.time", lambda: next(ticks)):
            paper.save_paper(Path(folder) / "hn", paper.stories(self.NOW), self.NOW)
        self.assertEqual(sum("refreshed" in call.args[0] for call in log.call_args_list), 1)

    def test_no_paper_on_a_day_without_stories(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch("langosta.refresher.log"), self.assertRaises(SystemExit):
            paper.save_paper(Path(folder) / "hn", [], self.NOW)


if __name__ == "__main__":
    unittest.main()


class LinkedPages(unittest.TestCase):
    TEXT = "".join(f"<p>{' '.join(f'word{n}{i}' for i in range(60))}.</p>" for n in range(9))

    def test_only_the_start_of_a_long_page_is_kept(self):
        page = f'<title>T</title><meta property="og:description" content="A summary that the page gives of itself &amp;amp; more."><meta content="/p.jpg" property="og:image"><article>{self.TEXT}</article>'
        found = paper_articles._start(page, "https://site.example/a")
        self.assertEqual((len(found["paragraphs"]), found["words"], found["dek"]), (3, 540, "A summary that the page gives of itself & more."))
        self.assertEqual(found["pictures"], ["https://site.example/p.jpg"])

    def test_a_wall_is_not_a_story(self):
        page = "<article>" + "<p>Once registered, you can read free articles and get our newsletters every single day of the week.</p>" * 3 + "</article>"
        self.assertEqual(paper_articles._start(page, "https://site.example/a")["paragraphs"], [])

    def test_a_site_says_who_may_frame_its_page(self):
        for headers, allowed in (({}, True), ({"X-Frame-Options": "DENY"}, False), ({"Content-Security-Policy": "frame-ancestors 'self'"}, False),
                                 ({"Content-Security-Policy": "default-src 'self'"}, True), ({"Content-Security-Policy": "frame-ancestors *"}, True)):
            message = email.message.EmailMessage()
            message["Content-Type"] = "text/html"
            for name, value in headers.items():
                message[name] = value
            response = mock.MagicMock(headers=message, **{"geturl.return_value": "https://site.example/a", "read1.return_value": b""})
            response.__enter__.return_value = response
            leaves, stays = "<script>if (top !== self) { top.location = self.location }</script>", "<script>if (top.location == self.location) {}</script>"
            for status, page, shows in ((200, stays, True), (202, stays, False), (200, leaves, False), (200, leaves.replace("top.location =", "parent.location.href ="), False), (200, leaves.replace("top.location =", "top['location'] ="), False)):  # 202: a robot check
                response.status = status
                framed = "https://site.example/a" if allowed and shows else ""
                for module in (paper_articles, web_client):  # the paper and the app
                    response.read1.side_effect = [page.encode(), b""]
                    with mock.patch.object(module, "public_opener", lambda: mock.Mock(open=lambda *args, **more: response)):
                        found = paper_articles._fetch("https://site.example/a") if module is paper_articles else web_client.get_public("https://site.example/a")
                    self.assertEqual((found[0], found[-1]), (page, framed), headers)

    def test_a_post_on_reddit_is_read_on_the_page(self):
        body = '<div id="t3_abc1-post-rtjson-content" class="md"> <p> The first &amp; <a href="/r/tea">best</a>. </p><ul><li><p>A list</p></li></ul> <p>The end.</p> </div><a id="t3_abc1-overflow-cover"></a><p>Read more</p>'
        title = "<shreddit-embed-title>My tea</shreddit-embed-title>"
        link = "https://www.reddit.com/r/books/comments/abc1/my_tea/"
        pages = {"text": title + body, "picture": '<img src="https://i.redd.it/cup1.jpeg">', "neither": title, "removed": '<div id="t3_abc1-post-rtjson-content"><p>[removed]</p></div>'}
        read = {}
        for name, page in pages.items():
            with mock.patch.object(paper_articles, "_fetch", return_value=(page, "")) as fetch:
                read[name] = paper_articles.read(link)
            self.assertEqual(fetch.call_args.args, ("https://embed.reddit.com/r/books/comments/abc1/",))
        self.assertEqual((read["text"]["title"], read["text"]["paragraphs"]),
                         ("My tea", ['The first &amp; <a href="https://www.reddit.com/r/tea">best</a>.', "• A list", "The end."]))
        self.assertEqual(read["picture"]["pictures"], ["https://i.redd.it/cup1.jpeg"])
        self.assertIn("only on its own site", read["neither"]["error"])
        self.assertIn("only on its own site", read["removed"]["error"])
        with mock.patch.object(paper_articles, "_fetch", side_effect=AssertionError("a share link does not name its post")):
            self.assertIn("only on its own site", paper_articles.read("https://www.reddit.com/r/books/s/AbC1")["error"])

    def test_a_site_that_refuses_is_asked_again_by_name(self):
        def fetch(url, name=None):
            if not name:
                raise urllib.error.HTTPError(url, 403, "no", {}, None)
            return f"<article>{self.TEXT}</article>", url
        with mock.patch.object(paper_articles, "_fetch", fetch):
            found = paper_articles.read("https://site.example/a")
        self.assertEqual((len(found["paragraphs"]), found["framed"]), (3, ""), "it would refuse the browser of a reader too")

    def test_the_start_is_the_story(self):
        furniture = ("By Ann Harbor, Senior Editor at The Harbor Post", "Yair Quay and David Pier, Harbor Researchers | 21 Dec, 2026", "Download · Benchmark · Coverage · Translation · Cost",
                     "Resize the artwork. Use the arrow keys to move a square, and Enter to go on.", "By clicking the button, you agree to first-party cookies being stored on your device.",
                     "Message-ID: &lt;a@b.example&gt;\nDate: Wed, 23 Dec 2026 23:59:00 -0800\nFrom: Ann Harbor\nSubject: the bridge is open")
        lede = "The old bridge<sup><a href='#n1'>1</a></sup> over the harbor opened again on Monday, after three long years of work"  # no stop, yet a sentence
        page = "<article>" + "".join(f"<p>{line}</p>" for line in (*furniture, lede)) + self.TEXT + "</article>"
        self.assertEqual(paper_articles._start(page, "https://site.example/a")["paragraphs"][0], lede.replace("<sup><a href='#n1'>1</a></sup>", ""))

    def test_a_story_that_looks_like_furniture_stays(self):
        for line in ("Last week an AI scraper took our forum offline for two days, and this is how we found it.", "The auto-generated bindings were wrong, and it took us a week to see why.",
                     "Der Minister sagte im Bundestag: „Die Bahn in Hamburg und München ist pünktlich.“", "昨天港口的老桥重新开放了，许多人来到这里庆祝这个日子，并且走过了这座漂亮的桥，桥上挂满了灯笼，孩子们唱着歌，船只鸣响汽笛，大家都说这是今年最好的一天。"):
            page = f"<article><p>{line}</p>{self.TEXT}</article>"
            self.assertEqual(paper_articles._start(page, "https://site.example/a")["paragraphs"][0], line)
        self.assertFalse(paper_articles._is_repeated("昨天港口的老桥重新开放了。", "The bridge", ["Another text."]))

    def test_long_code_at_the_start_is_cut_between_lines(self):
        lines = "\n".join(f"open bridge number {n}" for n in range(99))
        found = paper_articles._start(f"<article><pre>{lines}</pre>{self.TEXT}</article>", "https://site.example/a")
        self.assertEqual(found["paragraphs"], ["<pre>" + "\n".join([*lines.split("\n")[:32], "…"]) + "</pre>"])

    def test_a_page_of_furniture_shows_its_summary(self):
        page = '<meta name="citation_abstract" content="We measure how long a bridge stays closed, and find that it is long.">' + "<p>arXivLabs is a framework that allows collaborators to develop and share new features.</p>" * 3
        self.assertEqual(paper_articles._start(page, "https://site.example/a")["paragraphs"], ["We measure how long a bridge stays closed, and find that it is long."])

    def test_words_for_robots_are_not_the_page(self):
        page = f"<title>Your browser is suspiciously without a header</title><article>{self.TEXT}</article>"
        found = paper_articles._start(page, "https://site.example/a")
        self.assertEqual((found["title"], found["paragraphs"]), ("", []))

    def test_a_summary_that_adds_nothing_is_left_out(self):
        page = '<title>A bridge opens in the old harbor of the town by the sea</title><meta name="description" content="{}"><article>' + self.TEXT + "</article>"
        for summary, dek in (("The bridge was closed for three years. Now it is open again.", True), ("The bridge was closed for three years. Now it is op...", False),
                             ("A bridge opens in the old harbor of the town by the sea - ann/bridge", False), ("So word01 word02 word03 word04 word05 word06 word07 it is.", False)):
            self.assertEqual(bool(paper_articles._start(page.format(summary), "https://site.example/a")["dek"]), dek, summary)

    def test_a_title_without_what_the_site_adds(self):
        for title, story, wanted in (("oss-security - The bridge is open", "The bridge is open", "The bridge is open"), ("Ann Harbor: The bridge", "The Bridge (2025) [pdf]", "The Bridge"),
                                     ("The bridge: how it opened", "The bridge", "The bridge: how it opened"), ("TJ_Paris_26-57", "The ruling [pdf]", "The ruling"), ("", "The ruling", "The ruling"),
                                     ("Another title - Site", "The bridge", "Another title - Site")):
            self.assertEqual(paper_articles.title_for(title, story), wanted)
