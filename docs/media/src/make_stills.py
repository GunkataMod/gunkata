"""Level stills and a three-worlds strip, drawn by the simulator (tools/preview_scene.py) from built levels.

    python3 docs/media/src/make_stills.py            # needs the three example levels in local-scenes/

Writes sim-<level>-<n>.jpg and sim-three-worlds.jpg. The README and the website show only sim-grid-1, sim-hotel-1
and sim-basilica-3, as examples of what the simulator draws; their level pictures are headset captures
(make_captures.py). Delete the rest after a run.

Frames are rendered at twice the size and scaled down. Enemies are the mod kit's own models where the level
uses a kit enemy set; a level on the stock set gets the simulator's plain grey figure.
"""
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw

import gk

sys.path.insert(0, os.path.join(gk.REPO, 'tools'))
sys.path.insert(0, gk.REPO)
import preview_scene as ps  # noqa: E402

LEVELS = {
    'grid': ('Derezzed - Grid Pursuit', 'GRID PURSUIT', [
        (53.0, 80, 'A light cycle cuts the lane as a ship comes in', 1.2),
        (60.2, 94, 'Programs ride the ship down'),
        (94.5, 94, 'Light cycles and their walls, under the carrier'),
        (32.8, 94, 'A wall breaks up on the beat'),
    ]),
    'hotel': ('Genesis - Hotel After Hours', 'HOTEL AFTER HOURS', [
        (187.0, 94, 'The helicopter comes through the glass'),
        (40.0, 94, 'A limousine through the ballroom wall'),
        (6.6, 94, 'A motorbike through the lobby window'),
        (69.6, 94, 'The doors open on the corridor'),
    ]),
    'basilica': ('For The Emperor - Scrap Basilica', 'SCRAP BASILICA', [
        (221.6, 105, 'The Warhound at the gate'),
        (202.0, 94, 'A Thunderhawk and its missile'),
        (103.4, 94, 'Drop pods on the downbeat'),
        (206.5, 94, 'Marines hold the breach'),
    ]),
}
STRIP = {'grid': 0.56, 'hotel': 0.30, 'basilica': 0.62}     # where the strip's panel looks, across the first still
STRIP_SHOT = {'grid': (53.0, 95, 1.2)}     # a panel is narrower than a still: a wide first still gets a wider take here


def render(scene, at, fov, eye_x=0.0, size=(1600, 900)):
    """A shot is (seconds, field of view, caption) and, to look past a pillar, how far the eye stands off the centre line."""
    frame, _ = ps.render(scene, at, (size[0] * 2, size[1] * 2), eye_x=eye_x, eye_y=1.65, speed=3.0, fov=fov)
    return frame.resize(size, Image.LANCZOS)


def strip(firsts, width=2400, height=720, gap=12):
    """Three panels cut on the brand's lean (1 in 10), each with its level's name."""
    page = Image.new('RGB', (width, height), gk.rgb(gk.INK))
    lean = height * 0.10
    panel = (width - 2 * gap + 2 * lean) / 3
    over = 2
    for index, (slug, name, image) in enumerate(firsts):
        left = index * (panel + gap - lean)
        scaled = image.resize((int(image.width * height / image.height), height), Image.LANCZOS)
        focus = STRIP[slug] * scaled.width
        x0 = int(min(max(focus - panel / 2, 0), scaled.width - panel))
        tile = scaled.crop((x0, 0, x0 + int(panel) + 1, height))
        shade = Image.new('L', (1, height), 0)
        for y in range(height):
            shade.putpixel((0, y), int(200 * max(0.0, (y - (height - 170)) / 170.0) ** 1.5))
        tile.paste(Image.new('RGB', tile.size, gk.rgb(gk.INK)), (0, 0), shade.resize(tile.size))
        mask = Image.new('L', (tile.width * over, height * over), 0)
        a = 0 if index == 0 else lean
        b = 0 if index == 2 else lean
        ImageDraw.Draw(mask).polygon([(a * over, 0), (tile.width * over, 0), ((tile.width - b) * over, height * over), (0, height * over)], fill=255)
        page.paste(tile, (int(left), 0), mask.resize(tile.size, Image.LANCZOS))
        label = gk.text_image(name, 24, gk.BONE)
        lx = int(left + 40 + (0 if index == 0 else lean * 0.2))
        draw = ImageDraw.Draw(page)
        gk.diamond(draw, lx + 9, height - 40 - 12, 10)
        page.paste(label, (lx + 32, height - 40 - 24), label)
    return page


def main():
    firsts = []
    for slug, (file, name, shots) in LEVELS.items():
        scene = ps.Scene(Path(gk.REPO, 'local-scenes', file + '.zip'), encounters=True, difficulty=None, enemy_models=True)
        for number, (at, fov, caption, *eye) in enumerate(shots, 1):
            raw = render(scene, at, fov, *eye)
            if number == 1:
                firsts.append((slug, name, render(scene, *STRIP_SHOT[slug]) if slug in STRIP_SHOT else raw))
            gk.frame_still(raw, name, caption).save(os.path.join(gk.MEDIA, 'sim-%s-%d.jpg' % (slug, number)), quality=88, subsampling=0, optimize=True)
            print(slug, number, flush=True)
    strip(firsts).save(os.path.join(gk.MEDIA, 'sim-three-worlds.jpg'), quality=88, subsampling=0, optimize=True)


if __name__ == '__main__':
    main()
