#!/usr/bin/env python3
"""One desk-video frame every STEP seconds, tiled into one PNG, each tile labelled with its time and enemies on screen.

It catches crowding and empty stretches at a glance: a passage where the screen holds more enemies than the player can
read, or one where nobody is there. An enemy counts as on screen at time t when he has spawned (t_appear <= t), is not
yet taken by the honest player (until his honest kill time from `python3 -m gunkata.body.eyes ... --honest-shots`;
a recorded miss stays until he leaves the view; without that file, until t_due + 0.3 s), is in front of the eye (at
least 0.3 m ahead), inside a 94-degree view (within 47 degrees of straight ahead) and within 26 m.

    python3 tools/frame_strip.py "local-scenes/review/KEY/desk.mp4" "local-scenes/Name.zip" \\
        --honest local-scenes/KEY.honest.json --start 60 --stop 90 --step 1 --out local-scenes/KEY-strip.png

The video is a desk video of the same level (tools/review_level.py); frames are read with ffmpeg. The PNG contains
frames of the level: keep it in local-scenes/.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

SPEED = 3.0
NEAREST, FARTHEST, HALF_VIEW = .3, 26.0, 47.0
AFTER_DUE = .3
TILE_W = 480
FONTS = ('DejaVuSansMono.ttf', '/System/Library/Fonts/Menlo.ttc', '/System/Library/Fonts/Monaco.ttf',
         '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf', 'C:/Windows/Fonts/consola.ttf')
RULE = 'on screen: spawned, not yet taken, 0.3-26 m ahead, within 47 deg of ahead'


def position(path, t):
    if t <= path[0][0]:
        return path[0][1:]
    for a, b in zip(path, path[1:]):
        if a[0] <= t <= b[0]:
            f = (t - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 1
            return [a[i] + (b[i] - a[i]) * f for i in (1, 2, 3)]
    return path[-1][1:]


def on_screen(enemies, kills, t):
    """How many of the pack enemy events are on screen at time t (see the module docstring).

    kills maps enemy id -> honest kill time (None: missed, stays until out of view); an id not in it ends at
    t_due + 0.3 s."""
    n = 0
    for e in enemies:
        if e.get('kind') == 'obstacle' or not e.get('path'):
            continue
        end = kills[e['id']] if e['id'] in kills else e['t_due'] + AFTER_DUE
        if end is None:
            end = math.inf
        if not e['t_appear'] <= t < end:
            continue
        x, _, z = position(e['path'], t)
        ahead = z - SPEED * t
        if ahead < NEAREST or math.hypot(x, ahead) > FARTHEST or abs(math.degrees(math.atan2(x, ahead))) > HALF_VIEW:
            continue
        n += 1
    return n


def times(start, stop, step):
    out, k = [], 0
    while start + k * step <= stop + 1e-9:
        out.append(round(start + k * step, 3))
        k += 1
    return out


def font(size):
    from PIL import ImageFont
    for f in FONTS:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def grab(video, t, out):
    subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-ss', '%.3f' % t, '-i', str(video),
                    '-frames:v', '1', '-vf', 'scale=%d:-2' % TILE_W, str(out)], check=True)


def strip(video, enemies, kills, start, stop, step, out, title=''):
    """Write the tiled PNG; return [(t, count)]."""
    from PIL import Image, ImageDraw
    ts = times(start, stop, step)
    counts = [(t, on_screen(enemies, kills, t)) for t in ts]
    tiles = []
    with tempfile.TemporaryDirectory() as td:
        for i, (t, _) in enumerate(counts):
            p = os.path.join(td, 'f%04d.png' % i)
            grab(video, t, p)
            tiles.append(Image.open(p).convert('RGB') if os.path.exists(p) else None)
    th = next((im.height for im in tiles if im is not None), 270)
    cols = 8 if len(tiles) > 16 else min(4, max(1, len(tiles)))
    rows = math.ceil(len(tiles) / cols)
    head = 34
    sheet = Image.new('RGB', (cols * TILE_W, head + rows * th), (16, 16, 16))
    draw = ImageDraw.Draw(sheet)
    big, small = font(18), font(16)
    draw.text((8, 8), f'{title}  {start:g}-{stop:g} s every {step:g} s  ({RULE})', fill=(230, 230, 230), font=small)
    for i, ((t, n), im) in enumerate(zip(counts, tiles)):
        x0, y0 = (i % cols) * TILE_W, head + (i // cols) * th
        if im is not None:
            sheet.paste(im.resize((TILE_W, th)), (x0, y0))
        label = f'{t:.1f} s  {n} on screen'
        draw.rectangle((x0, y0, x0 + 8 + 11 * len(label), y0 + 26), fill=(0, 0, 0))
        draw.text((x0 + 4, y0 + 3), label, fill=(255, 220, 80) if n else (200, 200, 200), font=big)
    sheet.save(out)
    return counts


def load_kills(path):
    if not path:
        return {}
    return dict(json.loads(Path(path).read_text(encoding='utf-8')).get('honest', {}))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('video', help='desk video of the level')
    ap.add_argument('zip', help='the built level ZIP the video shows')
    ap.add_argument('--honest', help='honest-shots JSON from gunkata.body.eyes --honest-shots')
    ap.add_argument('--start', type=float, required=True)
    ap.add_argument('--stop', type=float, required=True)
    ap.add_argument('--step', type=float, default=1.0)
    ap.add_argument('--out', required=True, help='PNG to write')
    a = ap.parse_args(argv)
    if a.step <= 0 or a.stop < a.start:
        ap.error('need --step > 0 and --stop >= --start')
    from gunkata.body import pack
    enemies = [e for e in pack.from_zip(a.zip)['events'] if e['kind'] != 'obstacle']
    counts = strip(a.video, enemies, load_kills(a.honest), a.start, a.stop, a.step, a.out, Path(a.zip).stem)
    print(' '.join(f'{t:g}:{n}' for t, n in counts))
    print(f'{len(counts)} frames, most on screen {max(n for _, n in counts)} -> {a.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
