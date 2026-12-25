"""Cuts the app's two fonts down to what the website uses: Latin letters and a few weights and sizes.

    pip install fonttools brotli
    python website/lighter_fonts.py

Writes website/fonts/ for the front page and website/fonts/paper/ for the Hacker News paper. The paper shows other
people's words and the app's own pages, so it keeps more letters, weights and sizes. Run it again when a page needs
another letter or weight.
"""
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

HERE = Path(__file__).resolve().parent
FULL = HERE.parent / "langosta/static/fonts"
LETTERS = [*range(0x20, 0x7F), *range(0xA0, 0x100), *map(ord, "–—‘’“”•…€←↑→↓−")]
NAMES = range(0x100, 0x180)  # Latin Extended-A, for names such as Łukasz
CUTS = {  # folder: the letters, and each font's weights and sizes
    "fonts": (LETTERS, {"Inter": {"wght": (400, 700), "slnt": 0}, "Newsreader": {"wght": 700, "opsz": (25, 72)}}),
    "fonts/paper": ([*LETTERS, *NAMES], {"Inter": {"wght": (400, 700), "slnt": 0}, "Newsreader": {"wght": (400, 700), "opsz": (16, 40)}}),
}

for folder, (letters, fonts) in CUTS.items():
    (HERE / folder).mkdir(exist_ok=True)
    for name, axes in fonts.items():
        font = instantiateVariableFont(TTFont(FULL / f"{name}.var.woff2"), axes)
        options = subset.Options(layout_features=["kern", "liga", "calt", "ccmp", "locl", "mark", "mkmk", "tnum"], name_IDs=["*"])
        subsetter = subset.Subsetter(options)
        subsetter.populate(unicodes=letters)
        subsetter.subset(font)
        font.flavor = "woff2"
        font.save(HERE / folder / f"{name}.woff2")
