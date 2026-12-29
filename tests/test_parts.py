"""The parts that need no server: parsing, ranking, stories, settings, storage."""
import contextlib
import functools
import gzip
import io
import json
import random
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from langosta import page_text, parse, posts, ranking, reader_view, redlib, speech, stills, stories, web_client
from langosta.library import with_the_missing
from langosta.settings import STARTER, Settings, SettingsError, Topic
from langosta.store import Habits, Store

from .fake_redlib import GIF, GIF_STILL, Comment, Post, listing_page, post_page

NOW = posts.parse_time("Nov 12 2026, 14:00:00 UTC")


def row(pid, sub="news", comments=100, when="Nov 12 2026, 14:00:00 UTC", **facts):
    return {"id": pid, "sub": sub, "comments_n": comments, "when": when, "title": pid, **facts}



class KeptComments(unittest.TestCase):
    @staticmethod
    def comments(outline):
        """"a a1 a11" as comments: the letter is an answer, each digit after it one reply deeper."""
        return [{"id": name, "depth": len(name) - 1} for name in outline.split()]

    def joined(self, copied, live):
        return " ".join(comment["id"] for comment in with_the_missing(self.comments(copied), self.comments(live)))

    def test_what_left_the_page_goes_back_where_it_stood(self):
        for copied, live, both in (("a b c", "b c", "a b c"), ("a b c", "a b", "a b c"), ("a b c", "a c", "a b c"), ("a a1 a2 b", "a a2 b", "a a1 a2 b"),
                                   ("a a1 a11 a2 b", "b", "a a1 a11 a2 b"), ("a a1 b", "a a1 a11 b b1", "a a1 a11 b b1"), ("a a1 a2 b", "a a1 a11 b", "a a1 a11 a2 b"),
                                   ("a b b1 c", "", "a b b1 c"), ("", "a a1", "a a1"), ("a b", "c b a", "c b a"), ("a a1 b", "b b1 a", "b b1 a a1")):
            self.assertEqual(self.joined(copied, live), both, (copied, live))

    def test_replies_keep_their_parent_whatever_is_missing(self):
        pick = random.Random(5)
        outline = "a a1 a11 a12 a2 a21 a211 b b1 b2 b21 c d d1 d11 d111 d2".split()
        for _ in range(300):
            live = [name for name in outline if pick.random() < .6]
            live = [name for name in live if all(name[:n] in live for n in range(1, len(name)))]
            above, depths = [], self.joined(" ".join(outline), " ".join(live)).split()
            self.assertEqual(sorted(depths), sorted(outline))
            for name in depths:
                del above[len(name) - 1:]
                self.assertEqual("".join(above[-1:]), name[:-1])
                above.append(name)


class Parsing(unittest.TestCase):
    def test_listing(self):
        post = Post("abc12", "linux", "Tabs & spaces", 1234, link="https://www.example.com/a?b=1&c=2", flair="News", score=5600)
        found = parse.listing(listing_page([post, Post("vid1", "space", "Moon", video="/vid/x/480.mp4", nsfw=True),
                                            Post("pic1", "pics", "Boat", image="/img/boat.jpeg"), Post("gal1", "pics", "Boats", gallery=("/img/a.jpg", "/img/b.jpg"))]))
        self.assertEqual([p["id"] for p in found], ["abc12", "vid1", "pic1", "gal1"])
        self.assertEqual((found[2]["image"], found[2]["thumb"], found[2]["domain"]), ("/img/boat.jpeg", "/preview/pre/boat.jpeg?width=140&height=78&s=x", ""))
        self.assertEqual([posts.is_media(p) for p in found], [False, True, True, True])
        first = found[0]
        self.assertEqual((first["sub"], first["title"], first["comments_n"], first["comments"]), ("linux", "Tabs & spaces", 1234, "1.2k"))
        self.assertEqual((first["domain"], first["flair"], first["score_n"]), ("example.com", "News", 5600))
        self.assertEqual((found[1]["video"], found[1]["poster"], found[1]["nsfw"]), (True, "/preview/external-pre/vid1.svg?width=140&height=78&s=x", True))

    def test_post_page(self):
        deep = Comment("<p>one</p><blockquote>quoted</blockquote>", replies=[Comment("<p>two</p>", replies=[Comment("<p>three</p>")])])
        page = parse.thread(post_page(Post("abc12", "linux", "Title", 1800, flair="Help", comments=[deep, Comment("<p>four</p>", author="writer")])))
        self.assertEqual([c["depth"] for c in page["comments"]], [0, 1, 2, 0])
        self.assertEqual((page["post"]["title"], page["post"]["comments_n"], page["post"]["kind"]), ("Title", 1800, "text"))
        self.assertEqual([c["op"] for c in page["comments"]], [False, False, False, True])
        with self.assertRaises(ValueError):
            parse.thread("<title>Error</title>")

    def test_what_a_moderator_pinned_is_a_notice(self):
        said = [Comment("<p>No AI here.</p>", None, "asimovs-auditor", [Comment("<p>I doubt it.</p>", None, official=True)], official=True),
                Comment("<p>An early answer.</p>", None), Comment("<p>A moderator joins in.</p>", None, official=True), Comment("<p>Beep.</p>", 3, "some-bot"), Comment("<p>My dog.</p>", 4, "NeonRobot")]
        page = parse.thread(post_page(Post("abc12", "linux", "Title", comments=said)))
        self.assertEqual([c["bot"] for c in page["comments"]], [True, False, False, False, True, False])
        self.assertEqual([c["score_n"] for c in page["comments"]], [0, 0, 0, 0, 3, 4])

    def test_the_first_picture_of_a_gif(self):
        whole = io.BytesIO(GIF)
        self.assertEqual(stills.first_picture(whole.read), GIF_STILL + b"\x3b")
        self.assertLess(whole.tell(), len(GIF) / 2)
        for broken in (b"", b"GIF89a", GIF_STILL[:-3], b"RIFF" + bytes(40), GIF_STILL[:19] + b"\x3b"):
            with self.assertRaises(ValueError):
                stills.first_picture(io.BytesIO(broken).read)

    def test_the_light_video_of_a_gif(self):
        found = [Post("gif1", "pics", "Dance", image="/img/dance.gif"), Post("vid1", "space", "Moon", video="/vid/x/480.mp4"), Post("pic1", "pics", "Boat", image="/img/boat.jpeg")]
        self.assertEqual(parse.light_gifs(listing_page(found, compact=False)), {
            "gif1": {"video": "/preview/pre/dance.gif?format=mp4&s=x", "poster": "/preview/pre/dance.gif?format=png8&s=y", "width": 640, "height": 360}})
        self.assertEqual([post["gif"] for post in parse.listing(listing_page(found))], [True, False, False])

    def test_a_gif_in_a_comment_shows(self):
        said = parse.clean('<a href="/giphy/Ab1/gif"><video class="giphy-embed" src="/giphy/Ab1/mp4" autoplay></video></a>')
        self.assertEqual(said, '<a href="/giphy/Ab1/gif"><img src="/giphy/Ab1/gif" loading="lazy" alt="GIF"></a>')

    def test_clean_keeps_only_safe_html(self):
        dirty = '<p onclick="x()">Hi <script>bad()</script><a href="javascript:x">y</a><img src="//evil/x.png"><a href="/r/a?b=1&amp;c=2">z</a></p>'
        self.assertEqual(parse.clean(dirty), '<p>Hi <a>y</a><a href="/r/a?b=1&amp;c=2">z</a></p>')

    def test_a_word_in_place_of_a_picture_is_no_picture(self):
        page = '<div class="post" id="a1"><h2 class="post_title"><a href="/r/x/comments/a1/t/">T</a></h2><a class="post_media_image short"><img src="image"/></a><div class="post_footer"></div>'
        self.assertEqual(parse.listing(page)[0]["image"], "")

    def test_article_title_without_the_site(self):
        for title, site, wanted in (("Bridge opens | The Harbor Post", "The Harbor Post | HPOST.com", "Bridge opens"), ("Bridge opens - at last", "Harbor Post", "Bridge opens - at last"),
                                    ("Bridge opens \u2013 BBC News", "BBC News", "Bridge opens"), ("Bridge opens", "", "Bridge opens"),
                                    ("Harbor Post - The old bridge opens", "Harbor Post", "The old bridge opens"), ("Harbor Phone - $99", "Harbor Phone", "Harbor Phone - $99")):
            self.assertEqual(reader_view._without_site(title, site), wanted)
        for title, site, host, wanted in (("Bridge opens | CNN Politics", "CNN", "cnn.com", "Bridge opens"), ("Bridge opens \u2022 The Harbor Post", "", "theharborpost.com", "Bridge opens"),
                                          ("Bridge opens - harbor", "", "example.com", "Bridge opens - harbor"), ("Bridge opens | Harbor Blog", "", "blog.harbor.example", "Bridge opens"),
                                          ("Harbor Post | The old bridge opens", "Harbor Post", "example.com", "The old bridge opens"), ("Bridge opens | EX Financial Group", "", "ex.com", "Bridge opens | EX Financial Group"),
                                          ("Bridge opens | HPO Financial Group", "", "hpo.com", "Bridge opens")):
            self.assertEqual(reader_view._without_site(title, site, host), wanted)

    def test_article(self):
        prose = "<p>" + "Plain words about the harbor and its new bridge. " * 4 + "</p>"
        page = f'<meta name="author" content="Ann Reed,Li Wu"><meta property="og:title" content="A &amp; B"><meta property="og:image" content="/p.jpg"><nav><p>{"menu " * 40}</p></nav><article>{prose * 3}<p>Subscribe to our newsletter today and never miss a story again.</p></article>'
        article = reader_view.extract(page, "https://www.example.com/a")
        self.assertEqual((article["title"], len(article["paragraphs"]), article["site"]), ("A & B", 3, "example.com"))
        self.assertEqual(article["image"], "https://www.example.com/p.jpg")
        self.assertEqual(article["byline"], "Ann Reed, Li Wu")
        self.assertIsNone(reader_view.extract("<p>short</p>", "https://example.com"))
        formula = '<span class="katex-mathml"><math><mi>E</mi><annotation>\\mathbb</annotation></math></span><span>E</span>'
        self.assertIn("the rank of E is", parse.text(reader_view.extract(prose + prose.replace("the harbor", f"the rank of {formula} is"), "https://example.com")["paragraphs"][-1]).replace("  ", " "))
        linked = reader_view.extract(prose + prose.replace("the harbor", '<a href="/x?a=1">the harbor</a>'), "https://example.com/b/c")
        self.assertIn('href="https://example.com/x?a=1"', linked["paragraphs"][1])

    def test_an_article_outside_paragraph_tags(self):
        says = [f"Day {day}: the crew of the harbor bridge worked until the evening tide came in and the ferries stopped for the night." for day in range(1, 10)]
        menu = "<ul>" + '<li><a href="/x">Another story about something else that happened in the old town today</a></li>' * 9 + "</ul>"
        for name, body in (("div", "".join(f"<div>{line}</div>" for line in says)), ("br", "<br> <br>".join(says)), ("open p", "<p>" + "<p>".join(says)),
                           ("pre", "<pre>" + "\n\n".join(says) + "</pre>"), ("form", "<form>" + "".join(f"<p>{line}</p>" for line in says) + "</form>")):
            with self.subTest(name):
                article = reader_view.extract(f"<title>T</title><div>{menu}</div><div class=story>{body}</div><footer>{menu}</footer>", "https://example.com/a")
                self.assertEqual([parse.text(paragraph) for paragraph in article["paragraphs"]], says)

    def test_code_keeps_its_lines_and_nothing_else(self):
        prose = "<p>" + "Plain words about the harbor and its new bridge. " * 20 + "</p>"
        code = '<pre class="hl"><code><span onclick="x()">if</span> a &lt; b:<br>    <img src=x onerror=bad()>open()\n\n<div>&lt;script&gt;bad()&lt;/script&gt;</div><button>Copy</button></code></pre>'
        shown = "<pre>if a &lt; b:\n    open()\n\n&lt;script&gt;bad()&lt;/script&gt;</pre>"
        for page in (f"<article>{prose}{code}{prose}</article>", f"<article>{prose}<figure>{code}</figure>{prose}</article>", f"<article>{prose.removesuffix('</p>')}{code}{prose}</article>",
                     f"<div>{prose}{code}{prose}</div>".replace("<p>", "<div>").replace("</p>", "</div>")):
            article = reader_view.extract(page, "https://example.com/a")
            self.assertEqual((article["paragraphs"][1:2], len(article["paragraphs"]), article["words"]), ([shown], 3, 360), page)
        numbered = f"<article>{prose}<table><td><pre>1\n2</pre></td><td><pre>open the bridge</pre></td></table>{prose}</article>"
        self.assertEqual(reader_view.extract(numbered, "https://example.com/a")["paragraphs"][1:-1], ["<pre>open the bridge</pre>"])
        self.assertIsNone(reader_view.extract(f"<pre><code>{'open the bridge ' * 200}</code></pre>" * 3, "https://example.com/a"))

    def test_a_mail_is_prose_with_code_between(self):
        says = [f"Day {day}: the crew of the harbor bridge worked until the evening tide came in,\nand then the ferries stopped for the night." for day in range(9)]
        mail = "Message-ID: &lt;a@b.example&gt;\nDate: Wed, 23 Dec 2026\nFrom: Ann\nSubject: open\n\nHi all,\n\n" + "\n\n".join([*says, "$ ./bridge --open\nopen: 1\n\n$ echo $?", says[0], "Thanks,", "Ann Reed\nfor the harbor"])
        found = reader_view.extract(f"<title>T</title><pre>{mail}</pre>", "https://example.com/a")["paragraphs"]
        self.assertEqual(found, [*says, "<pre>$ ./bridge --open\nopen: 1\n\n$ echo $?</pre>", says[0]])

    def test_what_stands_around_a_story_is_left_out(self):
        story = [f"<p>On day {day} the crew of the harbor bridge worked until the evening tide came in and all ferries stopped, and nobody crossed it that night.</p>" for day in range(9)]
        around = ("Home » Harbor » Bridges » The old bridge over the harbor opens again", "The bridge at noon on Monday, seen from the old town by the sea (Image: AFP via Getty Images)",
                  "HARBOR - JULY 17: The bridge at noon on Monday, seen from the town (Photo by Ann Reed/Getty Images)", "https://www.example.com/news/the-old-bridge-over-the-harbor-opens-again-on-monday", "Official websites use .gov A .gov website belongs to an official government organization.",
                  "Published: 19:56 GMT, 22 December 2026 | Updated: 03:37 GMT, 23 December 2026", "Want to bookmark your favourite articles and stories to read or reference later? Start today.",
                  "On day 0 the crew of the harbor bridge worked until the evening tide came in")
        page = "<article>" + "".join(f"<p>{line}</p>" for line in around) + "".join(story) + '</article><div id="comments">' + "<p>I crossed that bridge as a child with my father, and it was closed then too.</p>" * 40 + "</div>"
        page = page.replace("day 1 the crew", "day 1 the crew<sup>[<a href='#n1'>1</a>]</sup>").replace("day 2 the crew", "day 2 the crew [<a href='#n1'>1</a>, <a href='#n2'>2</a>] (Fig. <a href='#f'>3</a>)")
        story[2] = story[2].replace("crew", "crew (Fig. 3)")
        for site in (page, page.replace("article>", "div>")):
            self.assertEqual([f"<p>{paragraph}</p>" for paragraph in reader_view.extract(site, "https://example.com/a")["paragraphs"]], story)

    def test_a_story_that_looks_like_furniture_stays(self):
        around = [f"<p>On day {day} the crew of the harbor bridge worked until the evening tide came in and all ferries stopped, and nobody crossed it.</p>" for day in range(9)]
        for line in ("Small family farms are still the lifeblood of the valley, and most of them sell their milk in the harbor.", "Agents who earn a commission on every sale have little reason to warn a buyer about the bridge.",
                     "Published in the spring of 1962, Silent Spring changed how a country saw its farms and its rivers.", "She picked up the phone and heard an automated voice telling her that the bridge was closed.",
                     "To stop it, open Settings > Privacy > History > Advanced and switch off the second box on that page", "Salt water holds Cl<sup>-</sup> and the paper of [<a>Smith and Lee</a>], which says how much of it."):
            page = f"<article>{around[0]}<p>{line}</p>{''.join(around[1:])}</article>"
            self.assertIn(parse.clean(line).replace("<a>", "").replace("</a>", ""), reader_view.extract(page, "https://example.com/a")["paragraphs"])
        for wrapper in ('<div class="comments-open single">{}</div>', """<div><script>var t='<div class="comments">'+x+'<\\/div>'</script>{}</div>"""):
            page = wrapper.format("".join(around)) + "<p>Another story about something else that happened in the old town today.</p>" * 2
            self.assertIn(around[0][3:-4], reader_view.extract(page, "https://example.com/a")["paragraphs"])
        for title, host in (("Tim Cook steps down \u2014 Apple names a new chief", "apple.com"), ("What is new - Python 3.14 is twice as fast", "python.org")):
            self.assertEqual(reader_view._without_site(title, "", host), title)

    def test_no_code_is_lost(self):
        prose = "The bridge opens at noon, and then the ferries stop until the evening tide comes in."
        self.assertEqual([piece.strip() for piece in page_text.preformatted(f"{prose}\n\nmake install\n\n{prose}")], [prose, "<pre>make install</pre>", prose])
        colored = f'<span class="k">import</span> os\n<span class="k">import</span> sys\n\n<span class="s">{prose}</span>'
        self.assertEqual(page_text.preformatted(colored), [f"<pre>import os\nimport sys\n\n{prose}</pre>"])
        story = "<p>" + "Plain words about the harbor and its new bridge. " * 20 + "</p>"
        self.assertIn("<pre>from: a\nto: b\ndate: c</pre>", reader_view.extract(f"{story}<pre>from: a\nto: b\ndate: c</pre>{story}", "https://example.com/a")["paragraphs"])
        self.assertFalse(any(map(reader_view.is_code, reader_view.extract(story.replace("<p>", "<p><pre>") * 3, "https://example.com/a")["paragraphs"])))

    def test_a_byline_that_names_the_site_is_none(self):
        page = '<meta name="author" content="{}"><meta property="og:site_name" content="Harbor Post">' + "<p>" + "Plain words about the harbor and its new bridge. " * 20 + "</p>" + "<p>More plain words about the harbor and its new bridge, and the sea.</p>"
        for author, byline in (("Harbor Post", ""), ("https://harbor.example/ann", ""), ("Ann Reed,Li Wu", "Ann Reed, Li Wu")):
            self.assertEqual(reader_view.extract(page.format(author), "https://example.com/a")["byline"], byline)

    def test_a_link_left_open_ends_with_its_paragraph(self):
        story = "<div>The <a href=/b>harbor bridge" + " and the long road that leads there from the town" * 5 + "<div>" + "The ferries stopped for the night at the old pier. " * 30 + "</div></div>"
        for paragraph in page_text.densest_text(story):
            self.assertEqual(paragraph.count("<a"), paragraph.count("</a>"))

    def test_a_wall_is_no_article(self):
        for line in ("We and our partners use cookies to store information on your device and to show you content that fits.",
                     "Please sign in to continue reading, or make a free account to see all of our stories today."):
            self.assertIsNone(reader_view.extract("<main>" + f"<div>{line}</div>" * 12 + "</main>", "https://example.com/a"))

    def test_comments_do_not_take_the_place_of_the_article(self):
        story = "".join(f"<div>On day {day} the crew of the harbor bridge worked until the evening tide came in and all ferries stopped.</div>" for day in range(12))
        page = f'<body class="comments open"><div class="story">{story}</div><ol class="comments">' + "<li>I crossed that bridge as a child with my father and it was closed then too, so nothing is new.</li>" * 60 + "</ol>"
        self.assertEqual(len(reader_view.extract(page, "https://example.com/a")["paragraphs"]), 12)

    def test_a_picture_does_not_cut_a_sentence(self):
        line = "The new harbor bridge was built over nine long years by many crews, <img src=flag.png> officials <kbd>said</kbd> to<wbr>day."
        self.assertEqual(parse.text(page_text.densest_text(f"<div>{line}</div>")[0]), "The new harbor bridge was built over nine long years by many crews, officials said today.")

    def test_the_text_a_site_gives_to_search_engines(self):
        says = "The bridge opens on Monday. Ferries stop at noon.The mayor cuts the ribbon &amp; leaves. "
        data = json.dumps({"@graph": [{"@type": "NewsArticle", "articleBody": says * 12}]})
        page = f'<script type="application/ld+json">{data}</script><p>{"The start of the story, and then a paywall. " * 2}</p>'
        article = reader_view.extract(page, "https://example.com/a")
        self.assertEqual(article["paragraphs"][0], "The bridge opens on Monday. Ferries stop at noon. The mayor cuts the ribbon &amp; leaves.")
        self.assertEqual(len(article["paragraphs"]), 12)
        self.assertEqual(page_text.declared_text('<script type="application/ld+json">{"articleBody": "cut off'), [])
        block = '<script type="application/ld+json">{"articleBody": "%s"%s}</script>'
        self.assertEqual(page_text.declared_text(block % (says, ', "isAccessibleForFree": "False"')), [])
        self.assertEqual(page_text.declared_text(block % ("&lt;p&gt;One.&lt;/p&gt;&lt;p&gt;Two.&lt;/p&gt;", "")), ["One.", "Two."])
        self.assertEqual(page_text.declared_text(block % ("He met Dr. Smith on Jan. 5 in the U.S. Senate. It rained. They left. Then he slept.", "")),
                         ["He met Dr. Smith on Jan. 5 in the U.S. Senate. It rained. They left.", "Then he slept."])

    def test_a_hostile_page_costs_no_time(self):
        started = time.thread_time()  # not the clock: other work on the machine must not fail this
        for piece in ("<form ", "<!-- ", "<form>", "<p>", "<p ", "<article>", "<", "<meta ", "<title>", '<meta content="',
                      "<div>", "<a>", "<br>", "<pre>a\n\n", "<li>" + "word " * 20, '<script type="application/ld+json">[', "</div>" + "word " * 20, "<div>" + "word " * 20 + "</div>", "<b>x"):
            reader_view.extract(piece * 100_000, "https://example.com")
        for piece in ("<pre>", "<pre>x</pre>", "<pre>a\n\n</pre>", "<figure><pre>", "<figure><pre>x</pre></figure>", "[<a>1</a>", "<sup><a>1</a>", '<div id="comments"', '<ol id="comments">'):
            reader_view.extract(piece * 20_000, "https://example.com")
        reader_view.extract("<meta " + "a" * 1_000_000 + ">", "https://example.com")
        reader_view.extract("<script " + "application/ld+json " * 100_000, "https://example.com")
        reader_view.extract("<div>" * 199 + ("<div>" + "word " * 14 + "</div>") * 25_000, "https://example.com")
        reader_view._without_site(" - " * 100_000, "Harbor Post")
        self.assertLess(time.thread_time() - started, 25)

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
    def groups(self, *rows):
        return [[p["id"] for p in group] for group in stories.group_stories(rows)]

    def test_same_link(self):
        first = row("a", link="https://www.example.com/x?utm_source=reddit")
        second = row("b", link="https://m.example.com/x/")
        self.assertEqual(self.groups(first, second), [["a", "b"]])

    def test_links_to_one_page(self):
        page = stories.page_key("https://www.cnbc.com/2026/12/23/pce.html")
        self.assertEqual(stories.page_key("https://www.cnbc.com/2026/12/23/pce.html?__source=reddit%7Cmain"), page)
        video = stories.page_key("https://www.youtube.com/watch?v=abc123&feature=shared")
        self.assertEqual(stories.page_key("https://youtu.be/abc123?si=x"), video)
        self.assertNotEqual(stories.page_key("https://youtu.be/other"), video)
        self.assertEqual(stories.page_key("https://youtu.be/abc123?t=90"), video)
        self.assertEqual(stories.page_key("https://x.com/a/status/1?s=20&t=Zz"), stories.page_key("https://x.com/a/status/1"))
        self.assertNotEqual(stories.page_key("https://forum.example/viewtopic.php?t=111"), stories.page_key("https://forum.example/viewtopic.php?t=222"))

    def test_hidden_words(self):
        def hides(word, title):
            return STARTER.edited({"hidden_words": [word]}).hides({"sub": "news", "title": title})
        for word, title in (("war", "The war is over"), ("war", "WAR"), ("C++", "Why C++ wins"), ("地震", "東京で大きな地震が発生"), ("지진", "일본에 지진이 났다"), ("Elon Musk", "What Elon Musk said")):
            self.assertTrue(hides(word, title), (word, title))
        for word, title in (("war", "A warm day"), ("war", "Software"), ("地震", "東京の天気")):
            self.assertFalse(hides(word, title), (word, title))

    def test_same_words(self):
        first = row("a", sub="news", title="Old Harbor Bridge Reopens After Nine Years of Repairs")
        second = row("b", sub="worldnews", title="The harbor bridge finally reopens: crowds, bands and a long speech by the mayor")
        self.assertEqual(self.groups(first, second), [["a", "b"]])
        self.assertEqual(self.groups(first, dict(second, sub="news")), [["a"], ["b"]], "one sub needs a closer match")

    def test_numbers_and_general_words_prove_nothing(self):
        for one, other in (("Lamb now costs 2.9 million, a problem for social security", "Update the proxy to 2.11.9, it fixes a security hole"),
                           ("Large study finds a cause of poor sleep in adults", "Study of adults finds large gaps in what cities pay"),
                           ("Trump: the biggest problem is China", "Trump signs a China bill that may cause a problem"),
                           ("Opus 5.6?", "Opus 5.6 deleted my production database"),
                           ("También después están los precios según el informe", "Según el fiscal, también están investigando después del incendio")):
            self.assertEqual(len(self.groups(row("a", sub="news", title=one), row("b", sub="homelab", title=other))), 2, one)
        same = [row(sub, sub=sub, title="Why don't they all just leave already?") for sub in ("funny", "pets")]
        self.assertEqual(len(self.groups(*same)), 1, "the same title is the same post, whatever its words")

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


class Web(unittest.TestCase):
    def serve(self, *pieces, pause=0.0):
        """The address of a server that sends these bytes one after the other, once."""
        listener = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(listener.close)

        def answer():
            with contextlib.suppress(OSError), listener.accept()[0] as client:
                client.recv(65536)
                for piece in pieces:
                    client.sendall(piece)
                    time.sleep(pause)
        threading.Thread(target=answer, daemon=True).start()
        patch = mock.patch.object(web_client, "_connect_public", socket.create_connection)
        patch.start()
        self.addCleanup(patch.stop)
        return f"http://127.0.0.1:{listener.getsockname()[1]}/"

    def test_a_site_that_drips_its_headers_is_cut_off(self):
        url = self.serve(b"HTTP/1.0 200 OK\r\nX-Slow: ", *[b"a"] * 100, pause=0.05)
        started = time.monotonic()
        with self.assertRaises(Exception):
            with web_client.time_limit(0.3), web_client.public_opener().open(url, timeout=5) as response:
                web_client.read_text(response)
        self.assertLess(time.monotonic() - started, 2)

    def test_a_refusal_that_drips_or_breaks_off(self):
        head = b"HTTP/1.1 403 Forbidden\r\nTransfer-Encoding: chunked\r\n\r\n"
        for pieces in ((head, *[b"0"] * 100), (head + b"ff\r\nJust",)):
            url = self.serve(*pieces, pause=0.05)
            started = time.monotonic()
            with mock.patch.object(web_client, "time_limit", functools.partial(web_client.time_limit, 0.3)), self.assertRaises(web_client.SiteRefused) as raised:
                web_client.get_public(url)
            self.assertEqual(raised.exception.code, 403)
            self.assertLess(time.monotonic() - started, 2)

    def test_older_encodings(self):
        word = "Informaci\u00f3n"
        for head, page in ((b"Content-Type: text/html; charset=ISO-8859-1", word.encode("latin-1")), (b"Content-Type: text/html", b"<meta charset='windows-1252'>" + word.encode("cp1252")),
                           (b"Content-Type: text/html", word.encode()), (b"Content-Type: text/html; charset=punycode", word.encode()), (b"Content-Type: text/html; charset=iso-8859-12", word.encode())):
            url = self.serve(b"HTTP/1.0 200 OK\r\n" + head + b"\r\n\r\n" + page)
            self.assertIn(word, web_client.get_public(url)[0])

    def test_a_packed_page(self):
        page = b"<p>The bridge opens on Monday.</p>" * 9
        packed = gzip.compress(page)
        for body, wanted in ((packed, page.decode()), (packed[:-9], "The bridge opens")):
            self.assertIn(wanted, web_client.get_public(self.serve(b"HTTP/1.0 200 OK\r\n\r\n" + body))[0])
        self.assertEqual(web_client._unpacked(b"\x1f\x8bnot gzip"), b"\x1f\x8bnot gzip")
        self.assertEqual(len(web_client._unpacked(gzip.compress(bytes(web_client.MAX_PAGE_BYTES + 9)))), web_client.MAX_PAGE_BYTES)

    def test_a_page_packed_another_way_is_no_article(self):
        packed = random.Random(1).randbytes(200_000)
        for codec in ("utf-8", "cp1252"):
            self.assertIsNone(reader_view.extract(packed.decode(codec, "replace"), "https://example.com/a"))


class Storage(unittest.TestCase):
    def test_a_full_disk_does_not_stop_the_reader(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch("langosta.store.log"):
            store = Store(folder + "/x.db")
            pages = store._db.execute("PRAGMA page_count").fetchone()[0]
            store._db.execute(f"PRAGMA max_page_count = {pages}")
            store.save_thread("a1", {"post": "x" * 100_000})
            store.save_shown([("tech", {"id": str(n), "text": "x" * 1000}) for n in range(100)])
            self.assertEqual((store.thread("a1"), store.shown_since(0)), (None, {}))
            store._db.execute(f"PRAGMA max_page_count = {pages + 1000}")
            store.save_thread("a1", {"post": "x"})
            self.assertIsNotNone(store.thread("a1"))
            store._db.close()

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
        self.assertEqual(store.habits(0, until=1).subs, {"news": (0, 0)}, "read after that")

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
        article = {"title": "T", "paragraphs": ["One sentence here. " * 80, "<p>Last.</p>", "<pre>open()</pre>"]}
        pieces = speech.pieces(article)
        self.assertEqual((pieces[0], pieces[-1]), ({"p": -1, "text": "T."}, {"p": 1, "text": "Last."}))
        self.assertLess(len(pieces[1]["text"]), len(pieces[4]["text"]))
        self.assertLessEqual(max(len(p["text"]) for p in pieces), speech.MAX_LIMIT)

    def test_language(self):
        self.assertEqual(speech.language({"paragraphs": ["El gobierno anunció que las playas de la zona cierran por la tormenta."]}), "es")
        self.assertEqual(speech.language({"paragraphs": ["The cat sat on the mat and it was happy."]}), "en")
