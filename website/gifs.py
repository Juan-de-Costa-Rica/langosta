"""Makes the demo's GIFs from the moving scenes of pictures.py: `python -m website.gifs`. Needs Pillow and Chromium.

The files are kept in gifs/, so building the site needs neither.
"""
import io
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from . import pictures
from .build import CHROMIUM

WIDTH, HEIGHT = 480, 300
FRAMES, COLUMNS, FRAME_TIME = 40, 8, 90  # milliseconds


def frames(draw):
    """Every frame of the scene, cut from one photograph of all of them."""
    rows = -(-FRAMES // COLUMNS)
    size = f'width="{pictures.WIDTH}" height="{pictures.HEIGHT}">'
    cells = "".join(draw(n / FRAMES).replace(size, f'width="{WIDTH}" height="{HEIGHT}">', 1) for n in range(FRAMES))
    with tempfile.TemporaryDirectory() as folder:
        page, shot = Path(folder) / "frames.html", Path(folder) / "frames.png"
        page.write_text(f'<body style="margin:0;display:grid;grid-template-columns:repeat({COLUMNS},{WIDTH}px);grid-auto-rows:{HEIGHT}px">{cells}')
        subprocess.run([CHROMIUM, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={folder}/profile",
                        f"--window-size={COLUMNS * WIDTH},{rows * HEIGHT}", f"--screenshot={shot}", page.as_uri()], capture_output=True, timeout=60, check=True)
        sheet = Image.open(io.BytesIO(shot.read_bytes())).convert("RGB")
    return [sheet.crop((x, y, x + WIDTH, y + HEIGHT)) for n in range(FRAMES) for x, y in [(n % COLUMNS * WIDTH, n // COLUMNS * HEIGHT)]]


def main():
    out = Path(__file__).parent / "gifs"
    out.mkdir(exist_ok=True)
    for name, draw in pictures.MOVING.items():
        shots = frames(draw)
        colors = shots[len(shots) // 2].quantize(48)  # one set for all frames, so that still parts take no room
        shots = [shot.quantize(palette=colors, dither=Image.Dither.NONE) for shot in shots]
        shots[0].save(out / f"{name}.gif", save_all=True, append_images=shots[1:], duration=FRAME_TIME, loop=0, optimize=True)
        print(name, (out / f"{name}.gif").stat().st_size, "bytes")


if __name__ == "__main__":
    main()
