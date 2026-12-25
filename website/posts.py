"""The made-up day that the demo shows: its posts and articles. No person, place or paper in it is real.

The comments are in threads/, a file for each post. Each file has the shape of a real thread: as many comments, as deep, about as long.
"""
import random
import re
from pathlib import Path

from tests.fake_redlib import Comment, Post

THREADS = Path(__file__).parent / "threads"
GIF = re.compile(r"\[gif:(\w+)\]")  # in a comment: one of the files in gifs/


def p(*paragraphs):
    return "".join(f"<p>{words}</p>" for words in paragraphs)


ARTICLES = {
    "https://harborpost.example/bridge-reopens": ("The Harbor Post", "Harbor bridge reopens to walkers after nine years", "bridge", (
        "The old harbor bridge opened again on Tuesday morning, nine years after a night inspection closed it. By noon some eleven thousand people had walked across, about as many as live on the island.",
        "Workers took the bridge apart in 212 pieces and put 187 of them back. The rest were cast new from the drawings of 1911, which turned up in the cellar of the town library in the second year of the works.",
        "“We could have built a new one faster,” said the engineer who led the repair. “But people do not bring their children to see a new one.”",
        "Cars will not return. In spring the town voted to keep the deck for walkers and bicycles, with benches on the seaward side. The ferry, which carried the island through the nine years, keeps its evening service.",
        "The lamps are the old ones. Their glass was cleaned by pupils of the island school, who signed the inside of each lantern. The mayor said the names would be found at the next repair, in about a hundred years.",
        "The bridge stays open day and night. The town asks visitors not to hang locks on the railings: the last ones weighed as much as a small truck.")),
    "https://islandtimes.example/harbor-bridge": ("Island Times", "After nine years, the island can walk home", "bridge", (
        "For nine years the last bus decided when an evening ended. This week the islanders got their bridge back, and on the first night hundreds simply walked over and back again.",
        "The crossing takes ten minutes. During the works the same trip was a bus ride of fifty, by way of the road bridge in the north. Two bakeries and the cinema on the harbor side closed in that time.",
        "The new coat of paint is the first color the bridge ever had, a dark green that restorers found under eleven later coats. Older residents did not remember it. They like it.",
        "On the island side a small café opened at five in the morning, in time for the first walkers. Its owner had kept the sign in her garage since the week the bridge closed.")),
    "https://fieldnotes.example/bat-dialects": ("Field Notes", "Bats learn the dialect of their neighbors", "bats", (
        "Young bats learn their calls from the animals that hang around them, not from their parents alone. Researchers recorded forty roosts in one valley for three summers and found that each roost has a way of calling of its own.",
        "The clearest sign came from pups that had to be moved. Placed in another roost in their first week, they grew up with the calls of the new neighbors. Older animals that moved kept their accent.",
        "The differences are far above what people can hear. Slowed down ten times, one roost ends its calls with a short rise, and the next one, two kilometers away, with a fall.",
        "What the dialects are for is open. They may help animals find their own roost at dawn, when thousands return within a few minutes.")),
    "https://railweek.example/night-trains": ("Rail Week", "Night trains earn money again on six routes", "train", (
        "Six night trains made a profit this year, the first in two decades. The sleeping cars had been full for a while. The difference came from the seat cars, which are now sold as day trains for the first and last hour of the trip.",
        "Passengers book earlier than they do for planes, on average six weeks ahead, and seven in ten come back within a year. Most say that they travel at night to win a day, not to save money.",
        "New cars remain the bottleneck. The oldest ones in service were built 44 years ago. Thirty are on order, and the first is due in spring.",
        "Two more routes are planned. The operators ask for one thing above all: tracks that are not closed for works every night at one.")),
    "https://continental.example/sleeper-comeback": ("The Continental", "The sleeper is back, and it pays", "train", (
        "At ten in the evening the platform is full of people in slippers. The night train to the coast leaves in twenty minutes, and it has been sold out since October.",
        "For twenty years these trains were the first thing that every railway cut. This year six of them earned money, and three countries now argue about who gets the next one.",
        "The guests have changed. A third of them travel for work, and one cabin in five is booked by a family. The most common complaint is that the trip is too short to sleep in.",
        "A ticket across two borders still takes patience: each country sells its own part. The operators promise one ticket for the whole trip by next winter.")),
    "https://sleepernotes.example/six-nights": ("Sleeper Notes", "Six nights, six trains: what the profitable ones do right", "train", (
        "I rode all six night trains that made money this year, one after the other, with one bag and the same pair of socks. They are very different, and they have three things in common.",
        "They leave after dinner and arrive before the first meeting. They turn the lights down by themselves at eleven. And somebody knocks with coffee half an hour before your stop, not before everybody's.",
        "The oldest train was the best one. Its cars are 44 years old and heavy, and they roll through the switches like a ship. The heating has two settings, off and July.",
        "What I would change: hooks. No train has enough hooks.")),
    "https://benchtest.example/one-screwdriver": ("Bench Test", "A phone that you repair with one screwdriver", "phone", (
        "The phone comes with a screwdriver in the box, and it is the only tool you need. Eight equal screws hold the back. Under it, battery, camera, socket and screen each come out by hand.",
        "We gave it to five people who had never opened a phone. All of them changed the battery in under six minutes, and four of them wanted to go on and take out the camera.",
        "It is a little thicker than its rivals, by about the height of a coin. The maker promises parts for ten years and prints the price of each one on its site.")),
    "https://smallstates.example/fishing-treaty": ("Small States Review", "Three small islands sign a shared fishing treaty", "island", (
        "Three islands that argued over the same fish for two centuries signed a treaty of one page on Monday. They will share one count of the stock, made each spring by a boat with a crew from all three.",
        "When the count falls below a line, all three stop together. That was the hard part: until now each island stopped last.",
        "The treaty has no court. If the islands disagree, the three harbor masters meet on the smallest of them, and the treaty says that they may not leave before they agree.")),
    "https://spanreview.example/one-night-lift": ("Span Review", "The night the deck went up", "bridge", (
        "At 1:40 on a still night in June, 310 tons of steel rose eleven centimeters and stopped. Nobody cheered. The foreman held up one hand, somebody read a number from a gauge, and the four jacks went on.",
        "The harbor bridge could not be repaired with its deck in place. The arch had to come free of a load that it had carried since 1911, and it had to happen between two tides, because the jacks stood on barges.",
        "The plan for that night had 300 pages. Its first page had one line: if there is wind, go home. The crew went home twice. On the third night the flags on the ferry hung straight down.",
        "Each barge carried one jack and 90 tons of water. As the tide rose, pumps let the water out, so that the four corners went up together. The largest difference between two corners that night was nine millimeters.",
        "Then the arch, free for the first time in a century, moved. It opened by 31 millimeters, two less than the drawings promised. The engineer who had done that sum says that she sat down on a coil of rope and stayed there for a while.",
        "The deck hung from the barges for six hours. In that time 44 people changed the eight bearings on which it rests. The old ones were bronze and worn to the shape of a spoon. One is now in the town library, next to the drawings.",
        "At slack water the pumps ran the other way. The deck came down at 7:52, eight minutes before the plan said that it had to. The first ferry of the morning passed ten minutes later and blew its horn.")),
    "https://spokeletter.example/harbor-lane": ("Spoke Letter", "The harbor bridge has a bike lane, and it is a good one", "bridge", (
        "The harbor bridge is open again, and for the first time in its life it has a lane for bicycles: 2.8 meters wide, on the city side, with a curb between you and the walkers.",
        "The boards are oak, cut with grooves across the direction of travel, so that a narrow tire does not catch and rain runs off to the side. We rode it wet and dry on 25 millimeter tires and felt nothing worse than a hum.",
        "Two things to know. The ramp on the island side has a tight turn at the bottom. And the lane has no lights of its own yet: the lamps of the footpath reach about half of it.")),
    "https://partsbin.example/price-list": ("Parts Bin", "The phone with screws now has a price list for every part", "phone", (
        "The maker of the phone with the screwdriver in the box has put all 23 of its parts on sale, with prices. A battery costs 29, the charging socket 11, a screen 84. A set of eight screws costs one, and they send twelve.",
        "The company says that it will sell the parts for ten years and that the software will get updates for as long. If it stops earlier, it promises to publish the drawings.",
        "Three repair shops told us that they already have the parts on the shelf. One of them has not sold a single one yet. “People come in, look, and go home to do it themselves,” the owner said.")),
    "https://valleyuni.example/bat-calls": ("Valley University", "Bat pups pick up the calls of the roost they grow up in", "bats", (
        "Bat pups that move to a new roost in their first week grow up with the calls of their new neighbors, a study of forty roosts in one valley shows.",)),
    "https://lists.quietfan.example/patch-1187": ("Quiet Fan list", "[PATCH] thermal: read the fan table the right way up", "", (
        "On a whole family of older laptops the firmware lists its fan steps from hot to cold. We read them from cold to hot. So the fan ran at full speed at 40 degrees and slowed down as the machine got warmer, until a second check caught it.",
        "The table says in its first byte which way it runs. This patch reads that byte.",
        """<pre>--- a/thermal/fan_table.c
+++ b/thermal/fan_table.c
@@ -88,7 +88,10 @@ static int read_steps(struct fan *fan)
 	for (i = 0; i &lt; fan->count; i++) {
-		fan->step[i] = raw[i];
+		if (raw_header &amp; HOT_FIRST)
+			fan->step[i] = raw[fan->count - 1 - i];
+		else
+			fan->step[i] = raw[i];
 	}</pre>""",
        "Tested on eleven machines between six and twelve years old. Nine of them are now silent when idle. The other two need a new fan.",
        "Many thanks to the person who sent a recording of their laptop next to a hair dryer. The laptop was louder.")),
    "https://benchtest.example/quiet-fans": ("Bench Test", "We measured the quiet fan update on five old laptops", "", (
        "A kernel update promises to calm the fans of older laptops. We put it on five of them, from seven to eleven years old, and measured at half a meter in a quiet room.",
        "Before the update the five made between 38 and 44 decibels while doing nothing. After it, three could not be told from the room at 21. One fell to 27. The oldest stayed where it was, and a look inside showed why: its fan was full of cat.",
        "The machines are not hotter. Under full load all five ran within two degrees of what they did before, and the fans came on when they should. Battery life grew by some ten minutes.")),
    "https://nightcolumn.example/comet": ("Night Column", "The comet that everybody wrote off can now be seen without a telescope", "comet", (
        "In October the comet lost its tail and most of its audience. This week it is ten times brighter than the forecast, and anybody with a dark sky and ten minutes can find it with bare eyes.",
        "Look west, about an hour after sunset, two hands above the horizon. It looks like a star that somebody has breathed on. With binoculars you see the tail, which is longer than the full moon is wide.",
        "Nobody is certain why it came back. The likely story is that a piece of the crust broke off and showed fresh ice to the sun. If that is right, it will fade again in two or three weeks, for good this time.",
        "It was last here 11,400 years ago. The next visit has not been scheduled.")),
    "https://skyledger.example/comet-light-curve": ("Sky Ledger", "Comet light curve: 412 observations from 60 people", "curve", (
        "We put together every estimate of the comet's brightness that people sent us since September: 412 of them, from 60 observers in 19 countries. The dashed line is the forecast from the summer.",
        "The drop in the middle of October is real. Nineteen people saw it in the same two nights. So is the jump on December 9, when the comet became six times brighter in less than a day.",
        "Please keep sending yours, bad nights too. An evening on which you did not see it is also an observation.")),
    "https://ledgerweekly.example/bakery-apps": ("Ledger Weekly", "A bakery chain left the delivery apps, and earns more", "bakery", (
        "Fourteen bakeries, one owner family, no more delivery apps. A year after the chain signed off, its sales are down by six percent and its profit is up by nineteen.",
        "The apps kept 28 of every 100 spent on an order. For bread, the family says, that was more than the flour, the oven and the baker's night together.",
        "What replaced them is a phone number and a shelf. Customers order by message before eight in the evening, pay when they come, and find a bag with their name on it from six in the morning. Two shops deliver by bicycle, within a radius of two kilometers.",
        "Not everything went well. The shop next to the station lost a third of its business and will close in spring. “It was never a bakery,” says the elder daughter, who does the books. “It was a kitchen for people who were not there.”",
        "Three other chains have asked for the numbers. The family sends them to everybody who asks.")),
    "https://counterside.example/why-we-left": ("Counterside", "Why we left the delivery apps: our numbers, all of them", "", (
        "I do the books for our fourteen bakeries. People keep asking how it went, so here is the year on one page. Copy what helps you.",
        """<pre>per 100 of sales         with apps   without
flour, butter, rest           24        24
people                        41        43
rent and ovens                16        17
apps                          11         0
bags, bikes, phone             1         4
left over                      7        12</pre>""",
        "The apps were 40 percent of our orders and none of our profit. We only saw that when we stopped mixing them with the rest.",
        "The hard part was not the money. It was the first three weeks, when the phone was quiet and I counted the loaves that came back. I would tell anybody who tries this to have three months of rent in the bank and a very calm brother.")),
    "https://reelarchive.example/found-in-a-piano": ("Reel Archive", "A silent film, lost for ninety years, was inside a piano", "piano", (
        "The film lasts 41 minutes, has no title card and was used to keep a piano from rattling. An archive confirmed this week that it is “The Lamplighter's Holiday”, a comedy that nobody had seen since 1934.",
        "A piano tuner found the five reels in the bottom of an upright that had stood in a village hall for as long as anyone remembers. They were wrapped in a tablecloth. The dry wood had kept them in better shape than most films that were stored on purpose.",
        "Only one scene had been known, from a photo: a man on a ladder who lights his cigar at a street lamp. It turns out to be the last scene, and he falls off.",
        "The archive has scanned four reels. The fifth is stuck together and will take until summer. The first showing will be in the village hall, with music on the same piano. It rattles again.")),
    "https://harborpost.example/piano-film": ("The Harbor Post", "Village hall piano gives back a lost film", "piano", (
        "For ninety years the piano in the village hall had a dull low end, and for ninety years people blamed the damp. It was a film.",
        "“I played weddings on that thing,” said a retired teacher, 81, who heard the news at the bakery. “I always said that it sounded as if somebody was inside.”",
        "The hall was a cinema for two winters in the thirties. The operator left in a hurry and in debt. Who put the reels into the piano, and why, nobody can say. The village has four theories and argues about them every evening.")),
    "https://pianotuner.example/what-rattled": ("A Tuner's Notebook", "What rattled", "", (
        "I have found coins in pianos, letters, a set of teeth, and once a very old sandwich. So when the lowest octave of the village hall upright sounded like a cupboard, I took off the bottom board and expected a hymn book.",
        "It was a tablecloth with five flat tins in it, pushed under the strings where the bottom board meets the frame. Whoever did it knew pianos. It touched nothing that moves.",
        "I do not know much about films, but I know what an old thing smells like when it is about to go bad, and this did not. I put the tins in the boot of my car, drove at forty the whole way, and did not smoke.",
        "They paid me for the tuning. The low end is clear now, and I am sorry to say that the piano was better with the film in it.")),
    "https://smalldiffs.example/ten-thousand-lines": ("Small Diffs", "We deleted ten thousand lines, and the build is four times faster", "", (
        "We gave ourselves two weeks in which nobody was allowed to add a file. At the end 10,412 lines were gone, and the build took 3 minutes instead of 12.",
        "The list of candidates came from a small script. It asks git for files that nobody has touched in two years and that nothing imports.",
        """<pre>for file in $(git ls-files '*.py'); do
    age=$(git log -1 --format=%ct -- "$file")
    name=$(basename "$file" .py)
    if [ "$age" -lt "$TWO_YEARS_AGO" ] &amp;&amp; ! git grep -q "import.*$name"; then
        echo "$file"
    fi
done</pre>""",
        "It was wrong nine times in 140. Seven of those the tests caught. One we found ourselves. The last one a customer found, on a Friday, and it was the export of invoices.",
        "The biggest win was not the dead code. It was three libraries for dates, of which one was only used by the tests of another one. They pulled in 61 packages. Every build had fetched them, every day, for four years.",
        "What we were afraid of, and did not happen: nobody missed a feature, nobody asked for a file back, and nobody was offended. The man who wrote most of it brought cake.")),
    "https://islandtimes.example/tool-library": ("Island Times", "A town of 900 keeps its library open by lending drills", "", (
        "Two years ago the library lent eleven books in a week and the council wanted to close it. Last week it lent 74 books, nine drills, a tile cutter and a canoe.",
        "The librarian put a shelf of tools by the door after a neighbor asked for a book on fixing a roof and then for a ladder. People who came for the ladder stayed for the heating, and left with a novel.",
        "The council has now voted to keep the building for ten years. The most wanted item has a waiting list until March. It is a machine that shampoos carpets.")),
    "https://wattnotes.example/warm-pool": ("Watt Notes", "A swimming pool gets its heat from the servers in its cellar", "pool", (
        "The machines in the cellar are the size of a washing machine and make videos, weather maps and a great deal of heat. The pool above them is at 28 degrees, and since March it has not burned any gas for that.",
        "The deal is simple. The company pays for the computers and the electricity. The town gives it a dry room and takes the warm oil in which the servers sit. A heat exchanger does the rest.",
        "It covers about 70 percent of what the pool needs in a year. On cold mornings the old boiler still helps. And when the servers have little to do, the swimmers notice before the company does: the pool loses a degree by the evening.")),
}

STARTS = {"https://valleyuni.example/bat-calls"}  # sites that give only the start of their article


def thread(name):
    """The comments in threads/NAME.txt: a line each, "score author: words", two spaces deeper for each level of reply."""
    top, path = [], []
    for line in (THREADS / f"{name}.txt").read_text().splitlines():
        depth = (len(line) - len(line.lstrip())) // 2
        score, author, words = re.fullmatch(r"\s*(-?\d+) (\S+): (.+)", line).groups()
        body = "".join(f"<p>{part}</p>" for part in words.split(" / "))
        comment = Comment(GIF.sub(r'<img src="/preview/pre/\1.gif">', body), int(score), author)
        del path[depth:]
        (path[-1].replies if path else top).append(comment)
        path.append(comment)
    return top


def post(name, sub, title, comments_n, hours, link="", author="", **more):
    chance = random.Random(name)  # the same day at each build
    comments = thread(name)
    _set_ages(comments, hours * 60 - 4, chance)
    return Post(name, sub, title, comments_n, hours, link=f"https://{link}" if link else "", author=author or f"{name.rstrip('0123456789')}_poster",
                score=round(comments_n * chance.uniform(4, 14)), comments=comments, **more)


def _set_ages(comments, minutes, chance):
    """Each comment is younger than what it answers, by up to `minutes`."""
    for comment in comments:
        age = max(1, round(minutes * chance.uniform(.3, 1)))
        comment.age = f"{age}m ago" if age < 60 else f"{age // 60}h ago"
        _set_ages(comment.replies, age, chance)


def posts():
    listed = [
        post("bridge1", "news", "Harbor bridge reopens to walkers after nine years of repairs", 1840, 3, "harborpost.example/bridge-reopens"),
        post("bridge2", "worldnews", "Harbor bridge finally reopens after nine years of repairs", 960, 4, "islandtimes.example/harbor-bridge"),
        post("trains1", "Economics", "Night trains earn money again on six routes", 702, 3, "railweek.example/night-trains"),
        post("trains2", "europe", "Night trains earn money again: six routes made a profit this year", 468, 4, "continental.example/sleeper-comeback"),
        post("trains3", "trains", "I rode the six night trains that earn money again", 154, 5, "sleepernotes.example/six-nights", author="one_bag_only"),
        post("film1", "movies", "A silent film that was lost for ninety years turned up inside a piano", 1120, 5, "reelarchive.example/found-in-a-piano"),
        post("comet1", "space", "The comet that everybody wrote off can now be seen without a telescope", 912, 4, "nightcolumn.example/comet"),
        post("phone1", "gadgets", "A phone that you repair with one screwdriver", 786, 4, "benchtest.example/one-screwdriver"),
        post("phone4", "technology", "The phone with one screwdriver in the box now has a price list for every part", 540, 6, "partsbin.example/price-list"),
        post("home1", "selfhosted", "What do you run at home that you would miss most?", 712, 2, author="shelfdweller",
             body=p("I am cleaning up and I want to keep only what the house would notice. Mine is the calendar.", "What is yours, and who would complain first?")),
        post("lines1", "programming", "Deleting ten thousand lines made our build four times faster", 648, 5, "smalldiffs.example/ten-thousand-lines"),
        post("kernel1", "linux", "Kernel release brings quiet fans to older laptops: the table was read upside down", 462, 6, "lists.quietfan.example/patch-1187"),
        post("pool1", "technology", "A swimming pool gets its heat from the servers in its cellar", 380, 5, "wattnotes.example/warm-pool"),
        post("bats1", "science", "Bats learn the dialect of their neighbors, field recordings show", 644, 3, "fieldnotes.example/bat-dialects"),
        post("bread1", "askscience", "Why does warm bread smell stronger than cold bread?", 331, 5, author="crumbs_everywhere", body=p("Same loaf, same kitchen. Is it only the heat?")),
        post("moon1", "space", "A slow look at the south pole of the moon", 274, 4, image="/img/moon.svg", author="tripod_and_tea"),
        post("light1", "dataisbeautiful", "Every lighthouse on our coast, by the color of its light", 418, 6, image="/img/lighthouses.svg", flair="OC", author="legend_first"),
        post("library1", "worldnews", "A town of 900 keeps its library open by lending drills", 610, 6, "islandtimes.example/tool-library"),
        post("isles1", "geopolitics", "Three small islands sign a shared fishing treaty", 326, 5, "smallstates.example/fishing-treaty"),
        post("bake1", "business", "A bakery chain left the delivery apps, and now earns more", 538, 4, "ledgerweekly.example/bakery-apps"),
        post("rain1", "stocks", "Umbrella maker beats forecasts in a dry quarter", 304, 6, author="dry_quarter", body=p("They filled the warehouse in July. Discuss.")),
        post("scenes1", "movies", "The best closing scenes without a single word", 890, 6, author="last_row_left", body=p("No speech, no voice over, no song that explains it.")),
        post("novel1", "books", "A novel that is better the second time", 438, 4, author="rereader", body=p("Which one, and what did you miss at first?")),
        post("tides1", "history", "How were tide tables made before electricity?", 352, 6, author="low_water", body=p("I found a printed one from 1890, and it is right to the minute.")),
        post("stool1", "woodworking", "My first stool, made with a saw and one chisel. What would you change?", 130, 5, author="three_legs_good",
             body=p("Oak from an old gate. It took four weekends, and it only wobbles on floors that are flat.")),
        post("bridge5", "engineering", "How they lifted the harbor bridge deck in one night, after nine years of repairs", 640, 5, "spanreview.example/one-night-lift"),
        post("bridge3", "bicycling", "The harbor bridge reopens, and it has a real bike lane", 530, 3, "spokeletter.example/harbor-lane"),
        post("bats2", "biology", "Bats learn the dialect of the roost they grow up in", 126, 4, "valleyuni.example/bat-calls"),
        post("kernel2", "laptops", "Measured: the kernel update for quiet fans on five older laptops", 88, 4, "benchtest.example/quiet-fans"),
        post("comet2", "astronomy", "The comet that everybody wrote off: 412 observations in one light curve", 236, 5, "skyledger.example/comet-light-curve"),
        post("comet3", "Astrophotography", "The comet that everybody wrote off, from my roof, 40 x 30 seconds", 74, 3, image="/img/comet.svg", author="cold_fingers_club"),
        post("bake2", "smallbusiness", "Our bakery chain left the delivery apps a year ago. All of our numbers", 167, 5, "counterside.example/why-we-left", author="does_the_books"),
        post("film2", "TrueFilm", "The silent film that was lost inside a piano, and what else we may have thrown away", 143, 6, "harborpost.example/piano-film"),
        post("film3", "piano", "I tuned the piano with the lost silent film in it. This is what rattled", 118, 4, "pianotuner.example/what-rattled", author="tuner_of_uprights"),
    ]
    # Quiet posts in every sub, so the busy ones stand out.
    quiet = [Post(f"{post.id}q{n}", post.sub, f"Weekly corner {n} of r/{post.sub}", 20 + n, 9 + n) for post in listed for n in range(3)]
    return listed + quiet


def popular():
    return [post("goat1", "aww", "The neighbor's goat has learned to open the gate", 1960, 5, image="/img/goat.gif", author="fence_season"),
            post("tomato1", "gardening", "First tomatoes of a very late summer", 1410, 6, image="/img/tomatoes.svg", author="south_wall"),
            post("rice1", "cooking", "Rice, three ways, one pot", 1220, 7, author="lid_stays_on", body=p("Rinse, rest, steam. The pot does the rest."))]


def elsewhere():
    """In subs that the reader does not follow. The app finds them by their link, so each links the same page as a post of posts()."""
    return [
        post("bridge4", "architecture", "The harbor bridge repair, joint by joint", 410, 4, "harborpost.example/bridge-reopens"),
        post("trains4", "solotravel", "Night trains earn money again, and I can see why: my first one", 96, 6, "railweek.example/night-trains"),
        post("phone2", "Android", "This phone opens with one screwdriver, and all of its parts are for sale", 231, 3, "benchtest.example/one-screwdriver"),
        post("phone3", "BuyItForLife", "Finally a phone with screws instead of glue", 187, 5, "benchtest.example/one-screwdriver"),
        post("isles2", "Fishing", "Three islands, one boat, one count: the fishing treaty from the harbor side", 58, 6, "smallstates.example/fishing-treaty"),
        post("kernel3", "sysadmin", "Quiet fans on older laptops after the kernel update: anybody rolled it out yet?", 140, 5, "lists.quietfan.example/patch-1187"),
        post("bake3", "Breadit", "A bakery chain left the delivery apps: is your baker still on them?", 92, 6, "ledgerweekly.example/bakery-apps"),
        post("lines2", "ExperiencedDevs", "Two weeks of only deleting code: ten thousand lines gone, build four times faster", 211, 6, "smalldiffs.example/ten-thousand-lines")]


MORE_SUBS = {  # followed in the demo beside the starter subs: {topic: subs}
    "tech": ("engineering", "laptops"), "science": ("astronomy", "Astrophotography", "biology"), "news": ("europe",),
    "money": ("business", "smallbusiness"), "culture": ("trains", "bicycling", "TrueFilm", "piano", "woodworking")}
