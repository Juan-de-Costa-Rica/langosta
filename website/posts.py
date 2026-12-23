"""The made-up day that the demo shows: posts, comments and articles. No person, place or paper in it is real."""
from tests.fake_redlib import Comment, Post


def says(score, author, words, *replies):
    return Comment(f"<p>{words}</p>", score, author, list(replies))


def p(*paragraphs):
    return "".join(f"<p>{words}</p>" for words in paragraphs)


BRIDGE = [
    says(2140, "tidewatcher", "I was nine when it closed. I walked across this morning with my own nine year old. She asked why everybody was crying.",
         says(610, "ferry_deckhand", "We blew the horn for all of you at noon. The captain said it was a test. It was not a test."),
         says(212, "tidewatcher", "We heard it!")),
    says(980, "rivetcounter", "I worked on the west tower. People ask why it took nine years. Every one of the 41,000 rivets was checked by hand, and about one in six had to go. You cannot rush that and you cannot see it when it is done right.",
         says(340, "plainspoken", "One in six is a frightening number for something I drove over twice a day."),
         says(155, "rivetcounter", "It had a lot of spare strength. That is why it was worth saving."),
         says(48, "lunchpail", "Thank you for your nine years.")),
    says(530, "budget_reader", "The article skips the money. The first estimate was 38 million and the final bill was 61. Still less than the 140 for a new one.",
         says(120, "harborline", "And the new one would have had no benches."),
         says(-24, "asphalt_fan", "They should have built six lanes for cars and been done with it.",
              says(410, "slowlane", "There is a six lane bridge two kilometers north. It is full, too."))),
    says(260, "early_bird", "Go at six. You get the light under the arch and about four other people."),
    says(88, "gullwatch", "The gulls have already claimed the second lamp from the left."),
]
BRIDGE_ABROAD = [
    says(720, "far_from_home", "My grandfather painted this bridge for thirty years. When they reached one end it was time to start again at the other. He would like the new color.",
         says(190, "colorcard", "It is the old color. They found it under eleven coats.")),
    says(305, "mapfold", "For people who do not know the place: this was the only way to the island on foot. For nine years a walk of ten minutes was a bus ride of fifty."),
    says(140, "quietquay", "Closed to cars for good, by the way. The town voted on it in spring."),
]
BRIDGE_BIKES = [
    says(410, "spokesong", "There is a real lane, not a painted line. I measured: 2.8 meters.",
         says(95, "tubeless", "You brought a tape measure to an opening party."),
         says(230, "spokesong", "Everybody brings something.")),
    says(120, "drizzle", "The boards are grooved across, so narrow tires do not catch. Somebody thought about this."),
    says(96, "saddlebag", "Rode it twice before work. The first time for the bridge, the second time for the view."),
    says(61, "bell_ringer", "Please use your bell and not your voice. The walkers were here first."),
]
BRIDGE_ENGINEERS = [
    says(450, "load_path", "They lifted the deck in one night, at slack tide, with four jacks and no wind. The plan for that night was 300 pages long.",
         says(130, "torque_note", "And page one said: if there is wind, go home.")),
    says(205, "strain_gauge", "There are 60 sensors in the arch now. The last inspection was one person with a lamp."),
    says(77, "spare_washer", "Every bolt has a number, and every number has a name next to it."),
]
BRIDGE_DRAWINGS = [
    says(380, "section_cut", "Look at the joints. They kept every old plate that could still carry its load and left the new ones a shade lighter, so you can read the repair.",
         says(74, "soft_pencil", "An honest repair. I am taking my students there in spring.")),
    says(160, "arch_enemy", "The drawings of 1911 were in the library cellar the whole time. Always ask a librarian."),
    says(82, "north_light", "The benches face the sea and not the city. Somebody argued for that in a meeting, and won."),
]
HOME = [
    says(870, "patchpanel", "The calendar. Not because it is clever. The whole family looks at one screen in the kitchen, and nobody asks me who drives on Thursday.",
         says(210, "cronjob", "The day ours was down for an hour I learned how many questions it answers."),
         says(64, "patchpanel", "Exactly this. Uptime is a family matter.")),
    says(540, "coldspare", "Backups. Boring until the evening they are the only thing you care about. Test a restore this weekend.",
         says(180, "bitrot", "I tested mine after reading a comment like this one. It had been empty since March."),
         says(77, "coldspare", "That is the best possible time to find out.")),
    says(330, "lamplight", "A small music server with my father's records on it. He digitized them with the crackle left in."),
    says(150, "one_box", "Everything runs on one old laptop with a cracked screen. The battery is the backup power supply."),
]
BATS = [
    says(690, "nightshift_bio", "I do field recordings for a living, of frogs, not bats. What I like here is the control: pups moved to another roost in their first week learned the calls of the new roost. So it is learned, not inherited.",
         says(140, "curious_ox", "How do you move a bat pup politely?"),
         says(320, "nightshift_bio", "In a warm sock. Really.")),
    says(280, "accent_coach", "So there are bats with a small town accent."),
    says(95, "methodical", "Forty roosts is a good sample, but all in one valley. I would like to see it repeated somewhere flat."),
]
TRAINS = [
    says(560, "upper_berth", "I take the night train for work twice a month. I leave after dinner and I am there for breakfast. No plane does that, whatever the timetable says.",
         says(130, "lightsleeper", "Do you sleep?"),
         says(270, "upper_berth", "After the second trip, like a stone.")),
    says(240, "ledger_line", "The turn came from selling the seats too. The sleepers were always full. It was the half empty seat cars that lost the money."),
    says(110, "platform9", "Six routes is a start. There were forty when my mother was young."),
]
TRAINS_ABROAD = [
    says(480, "window_seat", "Woke up at a border I had only seen on maps. Coffee came with a tiny spoon and the mountains. I was late for work and I did not mind.",
         says(150, "timetable_tom", "Late by how much?"),
         says(260, "window_seat", "One mountain.")),
    says(290, "two_suitcases", "My parents met on this line in 1979. It stopped in 2009. We booked the first cabin when it came back, all four of us.",
         says(70, "soft_landing", "Please tell me somebody cried.")),
    says(130, "short_hop", "Now let me buy one ticket for the whole trip, please. I needed three sites and a printer."),
]
TRAINS_RIDERS = [
    says(210, "couchette_c", "Bring earplugs, a long cable and slippers. The slippers are the part that people laugh at on the first night and copy on the second.",
         says(95, "bogie_nights", "Lower berth, away from the wheels, feet to the window. You're welcome.")),
    says(120, "railgauge", "The 44 year old cars ride softer than the new ones. Heavier frame. I will miss them, but not the heating."),
]
PHONE_USERS = [
    says(340, "rom_reader", "The part that nobody mentions: the software is promised for ten years too. A battery that you can swap is no use on a phone that stopped getting updates.",
         says(120, "beta_tester", "That line alone sold me.")),
    says(160, "pocket_lint", "It is as thick as my phone from 2016, and I remember that one fitting my pocket just fine."),
    says(-12, "thin_is_in", "I would rather have it thin and buy a new one.",
         says(230, "rom_reader", "They heard you. That is every other phone.")),
]
PHONE_KEEPERS = [
    says(290, "darned_socks", "Ask again in year eight. That is when we find out if they still sell the charging socket.",
         says(110, "cast_iron_ana", "They print the prices of the parts today. That is more than my dishwasher ever did.")),
    says(140, "grandpas_drill", "Screws instead of glue. My grandfather would not understand why this is news."),
]
BATS_BIOLOGY = [
    says(170, "larynx_lab", "Songbirds, whales, elephants, a few bats and us. The list of animals that learn their sounds is short, so each new case is a big deal.",
         says(60, "undergrad_owl", "And parrots, surely?"),
         says(80, "larynx_lab", "And parrots. They would never let me forget them.")),
    says(75, "sonogram", "The sonograms are worth opening. You can see the rise at the end of the call, no training needed."),
]
BREAD = [
    says(450, "crumb_theory", 'Two things. Heat drives the aroma molecules into the air, so more of them reach you. And the crust only just made them, in the <a href="https://en.wikipedia.org/wiki/Maillard_reaction">Maillard reaction</a>; many are gone within hours.',
         says(90, "proofbasket", "So a warmed up old loaf smells less, even at the same temperature?"),
         says(160, "crumb_theory", "Yes. You bring back the heat but not the molecules.")),
    says(130, "coldnose", "Cold also dulls your nose a little. Smell the same loaf outside in winter."),
]
TIDES = [
    says(380, "brasswork", 'With <a href="https://en.wikipedia.org/wiki/Tide-predicting_machine">machines of brass wheels</a>. Each wheel stood for one pull of the moon or the sun, and a wire ran over all of them and added them up. You turned a crank and out came a year of tides.',
         says(150, "slide_rule", "A computer that you oil.")),
    says(170, "harbor_archive", "Before that, by patience. One harbor master in our archive wrote down the water every hour for nineteen years."),
]
SHORT = {
    "phone": [says(310, "loose_screw", "One screw size. That is the whole innovation, and it took the industry twenty years."),
              says(140, "warm_solder", "I changed the battery at my kitchen table in four minutes. The video took longer to load.")],
    "lines": [says(420, "dead_branch", "The best code review I ever had was a red bar with no green in it."),
              says(190, "tabs_please", "We found three date libraries. One was only used by the tests of another one.", says(88, "dead_branch", "There is always a third date library."))],
    "kernel": [says(260, "fan_curve", "My nine year old laptop is silent for the first time since I bought it. I thought it had died."),
               says(75, "bisect", "It is one wrong line from years ago. The fix is shorter than its explanation.")],
    "lighthouse": [says(330, "lamproom", "The green one is ours! It was meant to be white. They got the wrong glass, and then sailors learned it."),
                   says(110, "legend_please", "Clear legend, sorted by latitude, no pie. Thank you.")],
    "moon": [says(290, "regolith", "The bright rim on the left never sees the sun go down. The floor under it has not seen the sun in two billion years."),
             says(85, "smallstep", "I looked at this for ten minutes and forgot my tea.")],
    "islands": [says(180, "netmender", "Three islands, one fish, two hundred years of arguments. Good for them."),
                says(60, "atlas_page", "The treaty fits on one page. The map is longer than the text.")],
    "umbrella": [says(210, "dry_humor", "Bought in a dry quarter, delivered in a wet one. They planned for rain while everybody else looked out of the window."),
                 says(70, "small_cap", "One warm winter and this looks very different. Nice company all the same.")],
    "scenes": [says(340, "end_credits", "The one where she just puts the second cup back in the cupboard."),
               says(150, "row_f", "Any film that trusts me to understand the last look.")],
    "novel": [says(230, "dog_ear", "The one with the unreliable gardener. The second time you notice what he never plants."),
              says(90, "margin_notes", "I keep my notes from the first reading in the book. I was so sure, and so wrong.")],
    "goat": [says(1900, "gatepost", "He lets the other goats out and stays inside. He wants credit, not freedom.")],
    "tomato": [says(640, "compost_heap", "Late tomatoes are the best ones. They have had time to think.")],
    "rice": [says(720, "lid_on", "Leave the lid alone. That is the fourth way.")],
}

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
}


def posts():
    listed = [
        Post("bridge1", "news", "Harbor bridge reopens to walkers after nine years of repairs", 1840, 3, link="https://harborpost.example/bridge-reopens", comments=BRIDGE),
        Post("bridge2", "worldnews", "Harbor bridge finally reopens after nine years of repairs", 960, 4, link="https://islandtimes.example/harbor-bridge", comments=BRIDGE_ABROAD),
        Post("home1", "selfhosted", "What do you run at home that you would miss most?", 412, 2, author="shelfdweller", comments=HOME,
             body=p("I am cleaning up and I want to keep only what the house would notice. Mine is the calendar.", "What is yours, and who would complain first?")),
        Post("phone1", "gadgets", "A phone that you repair with one screwdriver", 286, 4, link="https://benchtest.example/one-screwdriver", comments=SHORT["phone"]),
        Post("lines1", "programming", "Deleting ten thousand lines made our build four times faster", 248, 5, comments=SHORT["lines"],
             body=p("We gave ourselves two weeks in which nobody was allowed to add a file. Here is what went, and what we were afraid of for no reason.")),
        Post("kernel1", "linux", "Kernel release brings quiet fans to older laptops", 262, 6, comments=SHORT["kernel"],
             body=p("The fan table of a whole family of laptops was read upside down. It is right now.")),
        Post("bats1", "science", "Bats learn the dialect of their neighbors, field recordings show", 344, 3, link="https://fieldnotes.example/bat-dialects", comments=BATS),
        Post("bread1", "askscience", "Why does warm bread smell stronger than cold bread?", 231, 5, comments=BREAD, body=p("Same loaf, same kitchen. Is it only the heat?")),
        Post("moon1", "space", "A slow look at the south pole of the moon", 274, 4, image="/img/moon.svg", comments=SHORT["moon"]),
        Post("light1", "dataisbeautiful", "Every lighthouse on our coast, by the color of its light", 318, 6, image="/img/lighthouses.svg", flair="OC", comments=SHORT["lighthouse"]),
        Post("isles1", "geopolitics", "Three small islands sign a shared fishing treaty", 226, 5, link="https://smallstates.example/fishing-treaty", comments=SHORT["islands"]),
        Post("trains1", "Economics", "Night trains earn money again on six routes", 302, 3, link="https://railweek.example/night-trains", comments=TRAINS),
        Post("trains2", "europe", "Night trains earn money again: six routes made a profit this year", 268, 4, link="https://continental.example/sleeper-comeback", comments=TRAINS_ABROAD),
        Post("trains3", "trains", "I rode the six night trains that earn money again", 154, 5, link="https://sleepernotes.example/six-nights", comments=TRAINS_RIDERS),
        Post("rain1", "stocks", "Umbrella maker beats forecasts in a dry quarter", 204, 6, comments=SHORT["umbrella"], body=p("They filled the warehouse in July. Discuss.")),
        Post("scenes1", "movies", "The best closing scenes without a single word", 290, 5, comments=SHORT["scenes"], body=p("No speech, no voice over, no song that explains it.")),
        Post("novel1", "books", "A novel that is better the second time", 238, 4, comments=SHORT["novel"], body=p("Which one, and what did you miss at first?")),
        Post("tides1", "history", "How were tide tables made before electricity?", 252, 6, comments=TIDES, body=p("I found a printed one from 1890, and it is right to the minute.")),
    ]
    # Quiet posts in every sub, so the busy ones stand out.
    quiet = [Post(f"{post.id}q{n}", post.sub, f"Weekly corner {n} of r/{post.sub}", 20 + n, 9 + n) for post in listed for n in range(3)]
    return listed + quiet


def popular():
    return [Post("goat1", "aww", "The neighbor's goat has learned to open the gate", 1960, 5, image="/img/goat.svg", comments=SHORT["goat"]),
            Post("tomato1", "gardening", "First tomatoes of a very late summer", 1410, 6, image="/img/tomatoes.svg", comments=SHORT["tomato"]),
            Post("rice1", "cooking", "Rice, three ways, one pot", 1220, 7, comments=SHORT["rice"], body=p("Rinse, rest, steam. The pot does the rest."))]


def elsewhere():
    """Found by search, in subs the reader does not follow."""
    return [Post("phone2", "Android", "This phone opens with one screwdriver, and all of its parts are for sale", 231, 3, link="https://benchtest.example/one-screwdriver", comments=PHONE_USERS),
            Post("phone3", "BuyItForLife", "Finally a phone with screws instead of glue", 187, 5, link="https://benchtest.example/one-screwdriver", comments=PHONE_KEEPERS),
            Post("bats2", "biology", "Bat pups pick up the calls of the roost they grow up in", 126, 4, link="https://fieldnotes.example/bat-dialects", comments=BATS_BIOLOGY),
            Post("bridge3", "bicycling", "The harbor bridge is open again, and it has a real bike lane", 530, 3, link="https://harborpost.example/bridge-reopens",
                 comments=BRIDGE_BIKES),
            Post("bridge4", "architecture", "The harbor bridge repair, joint by joint", 410, 4, link="https://harborpost.example/bridge-reopens", comments=BRIDGE_DRAWINGS),
            Post("bridge5", "engineering", "How they lifted the harbor bridge deck in one night", 640, 5, link="https://harborpost.example/bridge-reopens",
                 comments=BRIDGE_ENGINEERS)]


MORE_SUBS = {"europe": "news", "trains": "culture"}  # followed in the demo, and the topic each is in
