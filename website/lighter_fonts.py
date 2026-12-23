"""Cuts the app's two fonts down to what the front page uses: Latin letters and its few weights and sizes.

    pip install fonttools brotli
    python website/lighter_fonts.py

Writes website/fonts/. Run it again when the page needs another letter or weight.
"""
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

HERE = Path(__file__).resolve().parent
FULL = HERE.parent / "langosta/static/fonts"
USED = {"Inter": {"wght": (400, 700), "slnt": 0}, "Newsreader": {"wght": 700, "opsz": (25, 72)}}
LETTERS = [*range(0x20, 0x7F), *range(0xA0, 0x100), *map(ord, "–—‘’“”•…€←↑→↓−")]

for name, axes in USED.items():
    font = instantiateVariableFont(TTFont(FULL / f"{name}.var.woff2"), axes)
    options = subset.Options(layout_features=["kern", "liga", "calt", "ccmp", "locl", "mark", "mkmk"], name_IDs=["*"])
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=LETTERS)
    subsetter.subset(font)
    font.flavor = "woff2"
    font.save(HERE / f"fonts/{name}.woff2")
