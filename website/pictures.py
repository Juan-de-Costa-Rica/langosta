"""The demo's pictures: flat scenes drawn in SVG."""
import math

WIDTH, HEIGHT = 960, 600


def _scene(sky, *shapes):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}">'
            f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{sky}"/>{"".join(shapes)}</svg>')


def _rect(x, y, width, height, fill, radius=0):
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{radius}" fill="{fill}"/>'


def _circle(x, y, radius, fill, opacity=1):
    return f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{fill}" opacity="{opacity}"/>'


def _path(points, fill="none", stroke="none", width=0):
    return f'<path d="{points}" fill="{fill}" stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>'


def _hills(base, height, fill, shift=0):
    points = " ".join(f"L{x} {base - height * (0.5 + 0.5 * math.sin((x + shift) / 130)):.0f}" for x in range(0, WIDTH + 40, 40))
    return _path(f"M0 {HEIGHT} {points} L{WIDTH} {HEIGHT}Z", fill)


def bridge():
    hangers = [_path(f"M{x} {400 - 190 * (1 - ((x - 480) / 330) ** 2):.0f}V400", stroke="#1f4d43", width=5) for x in range(180, 800, 40)]
    people = [_circle(x, 378, 6, "#2b2b2b") + _rect(x - 5, 384, 10, 16, color, 3)
              for x, color in ((230, "#d9412b"), (262, "#e8b33f"), (420, "#2b5d8a"), (520, "#d9412b"), (548, "#f3efe4"), (690, "#e8b33f"))]
    waves = [_path(f"M{x} {y}q20 -9 40 0t40 0", stroke="#8fc0bd", width=4) for x, y in ((90, 500), (330, 535), (560, 490), (740, 545))]
    return _scene("#f6d9b8", _circle(700, 170, 62, "#ee8a5b"), _hills(420, 120, "#d9a98a"), _hills(430, 70, "#b98474", 200), _rect(0, 430, WIDTH, 170, "#5d9a99"),
                  _path("M150 400Q480 20 810 400", stroke="#1f4d43", width=16), *hangers, _rect(0, 400, WIDTH, 16, "#1f4d43"),
                  _rect(135, 400, 30, 120, "#6d5a50"), _rect(795, 400, 30, 120, "#6d5a50"), *people, *waves)


def bats():
    def bat(x, y, size):
        return (f'<g transform="translate({x} {y}) scale({size})">'
                + _path("M0 0C-14 -22 -46 -26 -72 -8C-52 -8 -46 4 -42 14C-30 6 -20 8 -12 18L0 30L12 18C20 8 30 6 42 14C46 4 52 -8 72 -8C46 -26 14 -22 0 0Z", "#17192b") + "</g>")
    calls = [_path(f"M{x} {y}a{r} {r} 0 0 1 0 {r}", stroke="#f0c96a", width=4) for x, y, r in ((420, 210, 40), (440, 195, 70), (460, 180, 100))]
    return _scene("#39406b", _circle(740, 150, 80, "#f3e7bd"), _hills(480, 150, "#2c3156", 90), _hills(540, 90, "#20233f", 300),
                  bat(330, 230, 1.7), bat(610, 250, 1.1), bat(720, 360, .8), bat(180, 380, .9), bat(520, 420, .6), *calls)


def train():
    windows = [_rect(x, 300, 62, 52, "#ffd98a", 6) for x in range(70, 780, 92)]
    stars = [_circle((n * 197) % WIDTH, 30 + (n * 83) % 200, 2 + n % 2, "#dfe6ff") for n in range(28)]
    return _scene("#1d2a4d", *stars, _circle(150, 120, 44, "#f1ecd2"), _hills(420, 150, "#16203b", 60), _rect(0, 440, WIDTH, 160, "#121a30"),
                  _path("M30 270H800Q900 270 930 410V420H30Z", "#b3392b"), _rect(30, 370, 900, 12, "#f3efe4"), *windows, _path("M812 300h30q34 8 48 52h-78z", "#bfe0ea"),
                  *[_circle(x, 428, 18, "#0b0f1d") for x in range(90, 900, 90)], _rect(0, 446, WIDTH, 8, "#5b6483"))


def phone():
    parts = [_rect(560, 130, 150, 90, "#2f3a4a", 10), _rect(560, 240, 150, 200, "#d9412b", 10), _rect(735, 130, 120, 120, "#e8b33f", 60), _rect(735, 280, 120, 60, "#5d9a99", 10)]
    screws = [_circle(x, y, 8, "#8a8f98") for x in (300, 470) for y in (120, 480)]
    return _scene("#e9e4d8", _rect(280, 90, 210, 420, "#20242b", 26), _rect(296, 110, 178, 380, "#3b4350", 12), *screws, *parts,
                  _rect(120, 120, 34, 170, "#d9412b", 14), _rect(132, 290, 10, 170, "#8a8f98"), _path("M130 460h14l-7 22z", "#8a8f98"))


def island():
    def isle(x, y, size):
        return (_path(f"M{x - 130 * size} {y}Q{x} {y - 130 * size} {x + 130 * size} {y}Z", "#6b9a5b")
                + _path(f"M{x - 150 * size} {y}h{300 * size}q-20 {22 * size} -60 {22 * size}h-{180 * size}q-40 0 -60 -{22 * size}z", "#e9d9a8"))
    boat = _path("M430 470h110l-22 34h-66z", "#d9412b") + _path("M482 460V380L538 460Z", "#f7f3e8")
    return _scene("#bfe0ea", _circle(130, 110, 46, "#f6d36b"), _rect(0, 300, WIDTH, 300, "#3f8a9b"), isle(230, 330, 1), isle(520, 316, .7), isle(780, 350, 1.15), boat,
                  *[_path(f"M{x} {y}q18 -8 36 0t36 0", stroke="#8cc4cf", width=4) for x, y in ((90, 440), (620, 470), (300, 540), (760, 540))])


def moon():
    craters = [(380, 260, 60), (560, 200, 38), (610, 360, 74), (450, 420, 44), (330, 380, 30), (520, 300, 22), (690, 270, 28), (420, 170, 26), (560, 470, 30)]
    drawn = [_circle(x, y, r, "#a9a9ad") + _circle(x + r * .14, y + r * .14, r * .84, "#7f8087") for x, y, r in craters]
    return _scene("#0c0d13", _circle(500, 310, 240, "#c9c9cc"), *drawn, _path("M500 66A244 244 0 0 1 500 554A330 330 0 0 0 500 66Z", "#0c0d13"),
                  *[_circle((n * 211) % WIDTH, (n * 97) % HEIGHT, 1.5, "#fff", .7) for n in range(26)])


def lighthouses():
    colors = {"White": "#f4f0dd", "Red": "#e2533d", "Green": "#4fae7b", "Yellow": "#eec04c"}
    coast = [(120, 480), (190, 400), (240, 430), (310, 340), (380, 360), (430, 270), (520, 300), (580, 220), (660, 240), (720, 150), (810, 170), (880, 100)]
    kinds = ["White", "Red", "White", "White", "Green", "White", "Yellow", "Red", "White", "Yellow", "White", "Red"]
    lights = [_circle(x, y, 26, colors[kind], .25) + _circle(x, y, 10, colors[kind]) for (x, y), kind in zip(coast, kinds)]
    legend = [_circle(620, 430 + 34 * n, 9, color) + f'<text x="642" y="{437 + 34 * n}" fill="#dfe6ef" font-family="sans-serif" font-size="20">{name} · {kinds.count(name)}</text>'
              for n, (name, color) in enumerate(colors.items())]
    line = "M0 540 " + " ".join(f"L{x} {y}" for x, y in coast) + f" L{WIDTH} 60"
    return _scene("#16283a", _path(line + " V0 H0Z", "#22384d"), _path(line, stroke="#4c6a85", width=3), *lights, *legend)


def goat(time=0):
    """The goat at the gate. As `time` runs from 0 to 1 it lifts the latch, waits for the gate and walks out."""
    def share(start, end):  # how far the part of the scene between these two times has come, slow at both ends
        done = min(1, max(0, (time - start) / (end - start)))
        return done * done * (3 - 2 * done)
    nod = 16 * math.sin(math.pi * share(.05, .3))
    steps = share(.5, .92)
    lift = math.sin(steps * math.pi * 9) * 9 if 0 < steps < 1 else 0
    fence = [_rect(x, 300, 18, 190, "#8a6240", 4) for x in range(40, 300, 80)] + [_rect(20, 340, 270, 16, "#a37750", 4), _rect(20, 420, 270, 16, "#a37750", 4)]
    bars = _rect(290, 340, 236, 16, "#a37750", 4) + _rect(290, 420, 236, 16, "#a37750", 4) + _path("M300 432L516 348", stroke="#a37750", width=14) + _rect(508, 316, 18, 160, "#8a6240", 4)
    gate = f'<g transform="translate(290 0) scale({1 - .8 * share(.25, .5):.3f} 1) translate(-290 0)">{bars}</g>'
    latch = f'<g transform="rotate({-60 * share(.1, .25):.1f} 520 350)">{_rect(516, 345, 44, 9, "#3b4350", 4)}</g>' if time < .3 else ""
    legs = [_rect(x, 410 - max(0, lift * way), 18, 84, "#d9d0bd", 6) for x, way in ((640, 1), (672, -1), (746, 1), (774, -1))]
    head = [_circle(600, 300, 46, "#f4efe3"), _path("M580 262q-24 -40 -4 -66M612 260q-2 -44 26 -58", stroke="#7b6a55", width=12), _circle(586, 296, 6, "#222"),
            _path("M572 338q8 30 -4 46", stroke="#d9d0bd", width=12), _path("M644 296q30 -6 40 10", stroke="#d9d0bd", width=14)]
    body = [_path("M604 312L650 372", stroke="#f4efe3", width=54), _rect(610, 330, 190, 100, "#f4efe3", 46), f'<g transform="rotate({nod:.1f} 650 372)">{"".join(head)}</g>', *legs]
    walker = f'<g transform="translate({-900 * steps:.1f} {-abs(lift) / 3:.1f})">{"".join(body)}</g>'
    return _scene("#cfe6ee", _circle(140, 110, 50, "#f6d36b"), _hills(420, 110, "#9cc48a", 40), _rect(0, 470, WIDTH, 130, "#7dae69"), *fence, gate, latch, walker)


def ferry(time=0):
    """The ferry passes under the harbor bridge and blows its horn."""
    x = -260 + 1240 * time
    puffs = [_circle(x + 118 - n * 26 - 60 * (time - .4), 412 - n * 20, 9 + n * 5, "#fff", .85 - n * .18) for n in range(4) if .36 + n * .03 < time < .7 + n * .02]
    boat = [_path(f"M{x:.0f} 505h240l-24 44h-196z", "#d9412b"), _rect(x + 40, 470, 150, 36, "#f7f3e8", 5), _rect(x + 96, 442, 60, 30, "#f7f3e8", 4), _rect(x + 112, 420, 18, 24, "#2b2b2b"),
            *[_circle(x + 60 + n * 28, 488, 7, "#5d9a99") for n in range(5)]]
    return bridge().replace("</svg>", "".join(puffs + boat) + "</svg>")


def tomatoes():
    def tomato(x, y, r):
        leaves = "".join(_path(f"M{x} {y - r * .8:.0f}l{dx} {dy}", stroke="#3f7d45", width=9) for dx, dy in ((-24, -10), (24, -10), (-14, 16), (14, 16), (0, -26)))
        return _circle(x, y, r, "#d9412b") + _circle(x - r * .35, y - r * .35, r * .2, "#f08a72", .8) + leaves
    return _scene("#f1e6cf", _rect(0, 440, WIDTH, 160, "#c79a64"), tomato(330, 340, 92), tomato(520, 360, 78), tomato(680, 330, 100), tomato(430, 440, 70), tomato(600, 450, 74),
                  _path("M190 420h580l-50 130h-480z", "#9b6a3c"), *[_path(f"M{x} 424l{(480 - x) // 12} 122", stroke="#b98550", width=5) for x in range(230, 760, 52)])


def comet():
    stars = [_circle((n * 173) % WIDTH, (n * 89) % 470, 1.5 + n % 3 * .6, "#fff", .75) for n in range(46)]
    tail = [_path(f"M300 372Q{520 + n * 12} {250 - n * 22} {800 + n * 26} {90 + n * 26}L{780 + n * 30} {130 + n * 34}Q{520 + n * 10} {290 - n * 8} 300 372Z", color)
            for n, color in enumerate(("#24425f", "#2f5a7a", "#4a7f9c"))]
    roof = _path(f"M0 {HEIGHT}V500L210 440L420 500V{HEIGHT}Z", "#0b0e16") + _rect(250, 430, 34, 60, "#0b0e16")
    return _scene("#101a2c", *stars, *tail, _circle(300, 372, 34, "#8fd0d8", .35), _circle(300, 372, 18, "#d9fbf6", .8), _circle(300, 372, 9, "#fff"),
                  _hills(560, 60, "#0f1624", 80), roof)


def _label(x, y, words, size=20, color="#4a4f58", anchor="start"):
    return f'<text x="{x}" y="{y}" fill="{color}" font-family="sans-serif" font-size="{size}" text-anchor="{anchor}">{words}</text>'


def curve():
    """The comet's brightness from September to December: dots seen, a dashed line that was expected."""
    def height(day):
        return 420 - day * 1.1 if day < 44 else 470 - (day - 44) * .5 if day < 99 else 250 - (day - 99) * 3
    dots = [_circle(110 + day * 6.6, height(day) + (day * day * 31 % 47 - 23) * 1.1, 5, "#0d9488", .7) for day in range(122)]
    months = [_path(f"M{x} 90V500", stroke="#dcd8cd", width=2) + _label(x + 8, 530, name) for x, name in ((110, "September"), (308, "October"), (513, "November"), (711, "December"))]
    return _scene("#f7f4ec", *months, _path("M110 500H920", stroke="#8a8f98", width=3), '<path d="M110 425Q500 360 915 330" fill="none" stroke="#c2410c" stroke-width="4" stroke-dasharray="12 10"/>',
                  *dots, _label(110, 60, "How bright the comet is", 28, "#22262e"), _label(905, 318, "expected", 20, "#c2410c", "end"), _label(770, 232, "seen", 20, "#0d9488", "end"))


def bakery():
    """What is left over of 100, with the apps and without."""
    bars = [(150, "with the apps", ((24, "#e8b33f", "flour"), (41, "#c79a64", "people"), (16, "#8a6240", "rent"), (12, "#8a8f98", "apps"), (7, "#16a34a", "left over"))),
            (330, "without", ((24, "#e8b33f", "flour"), (43, "#c79a64", "people"), (17, "#8a6240", "rent"), (4, "#8a8f98", ""), (12, "#16a34a", "left over")))]
    drawn = []
    for y, name, parts in bars:
        x = 80
        drawn.append(_label(x, y - 14, name, 22, "#22262e"))
        for share, color, label in parts:
            drawn += [_rect(x, y, share * 8 - 3, 84, color), _label(x + 8, y + 34, share, 22, "#fff"), _label(x + 8, y + 60, label if share > 9 else "", 16, "#fff")]
            x += share * 8
    return _scene("#f7f4ec", _label(80, 70, "Where 100 of sales go", 30, "#22262e"), *drawn, _label(80, 500, "Fourteen bakeries, one year each way"))


def piano():
    keys = [_rect(250 + n * 23, 330, 21, 62, "#f7f3e8", 2) for n in range(20)] + [_rect(265 + n * 23, 330, 13, 38, "#20242b", 2) for n in range(19) if n % 7 not in (2, 6)]
    reels = [_circle(x, 500, 34, "#8a8f98") + _circle(x, 500, 26, "#5b6483") + _circle(x, 500, 7, "#e9e4d8") for x in (330, 410, 490, 570, 650)]
    return _scene("#e8d8bd", _rect(0, 540, WIDTH, 60, "#b98550"), _rect(210, 110, 540, 430, "#6b3f2a", 10), _rect(235, 135, 490, 150, "#7d4c33", 6), _rect(215, 300, 530, 100, "#54301f", 4),
                  *keys, _rect(245, 420, 470, 116, "#2b1a12", 4), _path("M260 532Q480 470 700 532Z", "#d9412b"), *reels, _rect(300, 90, 60, 20, "#e8b33f", 4), _circle(330, 70, 16, "#f6d36b"))


def pool():
    racks = [_rect(x, 420, 96, 140, "#20242b", 8) + "".join(_circle(x + 18 + n * 20, 446, 5, color) for n, color in enumerate(("#4fae7b", "#4fae7b", "#eec04c", "#4fae7b"))) + _rect(x + 14, 470, 68, 74, "#d98a3c", 6)
             for x in (150, 290, 430, 570, 710)]
    steam = [_path(f"M{x} 150q-16 -24 0 -46t0 -46", stroke="#f7f3e8", width=6) for x in (240, 480, 700)]
    swimmers = [_circle(x, 232, 13, "#e0b58f") + _path(f"M{x - 13} 230a13 13 0 0 1 26 0z", color) + _path(f"M{x + 18} 244q22 -16 44 0", stroke="#e0b58f", width=8) for x, color in ((300, "#d9412b"), (560, "#e8b33f"))]
    return _scene("#dbe7e4", *steam, _rect(80, 190, 800, 150, "#5db3c4", 12), *[_path(f"M{x} {y}q18 -8 36 0t36 0", stroke="#a9dbe3", width=4) for x, y in ((130, 220), (400, 290), (720, 230), (640, 310))],
                  *swimmers, _rect(0, 372, WIDTH, 228, "#6d6a66"), _path("M200 420V340M760 420V340", stroke="#d9412b", width=12), *racks)


ALL = {"bridge": bridge, "bats": bats, "train": train, "phone": phone, "island": island, "moon": moon, "lighthouses": lighthouses, "goat": goat, "tomatoes": tomatoes,
       "comet": comet, "curve": curve, "bakery": bakery, "piano": piano, "pool": pool}
MOVING = {"goat": goat, "ferry": ferry}  # as GIFs, made by gifs.py
