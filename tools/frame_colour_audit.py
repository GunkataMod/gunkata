"""Gold share and flat-face share of as-headset frames along a level (the owner's "constant snow" and blank-wall notes).

For a frame every STEP seconds (default 2) the simulator draws what the player sees (as the headset shows it: no red
box on hidden obstacles), and this reports
  gold    the share of pixels with a gold hue (25-55 degrees, saturation over 0.40, value over 0.45): gold should be trim,
          under about 15% of any frame;
  flat    the share of the frame taken by its single largest flat colour (the biggest colour bin): one flat face over
          about 30% of the view is a blank wall at arm's length;
  bright  the share of pixels brighter than 0.8 (nothing large should be).
Usage: python3 tools/frame_colour_audit.py ZIP [--step 2] [--size 256] [--json out.json]
"""
import argparse
import colorsys
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preview_scene  # noqa: E402


def frame_stats(image):
    rgb = np.asarray(image.convert('RGB'), dtype=np.float32) / 255.0
    flat = rgb.reshape(-1, 3)
    mx, mn = flat.max(1), flat.min(1)
    delta = mx - mn
    sat = np.where(mx > 0, delta / np.maximum(mx, 1e-6), 0)
    r, g, b = flat[:, 0], flat[:, 1], flat[:, 2]
    hue = np.zeros_like(mx)
    d = np.maximum(delta, 1e-6)
    hue = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    gold = (hue >= 25) & (hue <= 55) & (sat > .40) & (mx > .45)
    bins = (flat * 255 // 20).astype(np.int32)
    key = bins[:, 0] * 169 + bins[:, 1] * 13 + bins[:, 2]
    counts = np.bincount(key)
    return dict(gold=float(gold.mean()), flat=float(counts.max() / len(key)), bright=float((mx > .8).mean()))


def audit(package, step=2.0, size=256):
    scene = preview_scene.Scene(package, encounters=True)
    scene.as_headset = True
    width, height = size, int(size * 9 / 16)
    rows = []
    at = 2.0
    while at < scene.duration - 1:
        image, _ = preview_scene.render(scene, at, (width, height), eye_x=0, eye_y=1.65, speed=3.0, fov=94.0)
        rows.append(dict(time=at, **frame_stats(image)))
        at += step
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('package')
    parser.add_argument('--step', type=float, default=2.0)
    parser.add_argument('--size', type=int, default=256)
    parser.add_argument('--json')
    args = parser.parse_args()
    rows = audit(args.package, args.step, args.size)
    if args.json:
        json.dump(rows, open(args.json, 'w'))
    gold = [r['gold'] for r in rows]
    print(f'{len(rows)} frames; gold share: mean {100 * np.mean(gold):.1f}%, median {100 * np.median(gold):.1f}%, '
          f'{sum(g > .15 for g in gold)} frames over 15%')
    flat = [r for r in rows if r['flat'] > .30]
    print(f'flat face over 30% of the view in {len(flat)} frames: ' + ', '.join(f"{r['time']:.0f}s({100 * r['flat']:.0f}%)" for r in flat))
    print(f'bright (over 0.8) share: max {100 * max(r["bright"] for r in rows):.1f}%')
