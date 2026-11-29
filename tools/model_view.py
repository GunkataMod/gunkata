"""Render a modelkit Node from several angles to check its silhouette on a desktop.

    python3 tools/model_view.py marine out.png
    python3 tools/model_view.py titan out.png --views 30 150 --pitch 8
"""
import argparse
import importlib
from math import cos, radians, sin
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gunkata import modelkit  # noqa: E402

TONES = {
    modelkit.BODY: (92, 104, 128), modelkit.STONE: (120, 116, 108),
    modelkit.GLOW: (255, 226, 150), modelkit.INVERT: (255, 96, 66),
    modelkit.ENEMY: (36, 40, 52), modelkit.ENEMY_GLOW: (120, 240, 255),
    # The mod kit's paints, at about the colours the patched game gives them.
    modelkit.PAINT_BLUE: (38, 70, 170), modelkit.PAINT_RED: (160, 30, 28), modelkit.PAINT_GOLD: (196, 150, 50),
    modelkit.PAINT_BONE: (214, 200, 164), modelkit.PAINT_GUNMETAL: (70, 76, 86), modelkit.PAINT_BLACK: (24, 24, 28),
    modelkit.PAINT_GREEN: (46, 110, 60), modelkit.PAINT_WHITE: (232, 232, 232),
    modelkit.FLAT_RED: (220, 40, 36), modelkit.FLAT_GOLD: (240, 190, 60), modelkit.FLAT_BLUE: (60, 110, 240),
    modelkit.FLAT_BONE: (232, 220, 186),
}
EMISSIVE = {modelkit.GLOW, modelkit.INVERT, modelkit.ENEMY_GLOW, modelkit.FLAT_RED, modelkit.FLAT_GOLD,
            modelkit.FLAT_BLUE, modelkit.FLAT_BONE}


def render(triangles, yaw, pitch, size, ortho_height=None):
    """Z-buffered flat shading. Returns an RGB image."""
    points = np.array([tri for _, tri in triangles], dtype=float)
    materials = [material for material, _ in triangles]
    cy, sy, cp, sp = cos(radians(yaw)), sin(radians(yaw)), cos(radians(pitch)), sin(radians(pitch))
    turn = np.array([[cy, 0, -sy], [0, 1, 0], [sy, 0, cy]])
    tilt = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    view = points @ (tilt @ turn).T
    low, high = view.reshape(-1, 3).min(0), view.reshape(-1, 3).max(0)
    span = max(high[0] - low[0], high[1] - low[1]) * 1.08 if ortho_height is None else ortho_height
    scale = size / span
    cx, cyy = (low[0] + high[0]) / 2, (low[1] + high[1]) / 2
    sx = (view[..., 0] - cx) * scale + size / 2
    syy = size / 2 - (view[..., 1] - cyy) * scale
    depth = view[..., 2]
    normals = np.cross(view[:, 1] - view[:, 0], view[:, 2] - view[:, 0])
    lengths = np.linalg.norm(normals, axis=1)
    lengths[lengths == 0] = 1
    normals /= lengths[:, None]
    light = np.array([-.5, .62, -.6])
    light /= np.linalg.norm(light)
    frame = np.zeros((size, size, 3), dtype=np.uint8)
    frame[:] = (16, 18, 24)
    zbuf = np.full((size, size), np.inf)
    for index in range(len(points)):
        if normals[index, 2] > 0:      # back face (camera looks along +z)
            continue
        xs, ys, zs = sx[index], syy[index], depth[index]
        x0, x1 = int(max(0, np.floor(xs.min()))), int(min(size - 1, np.ceil(xs.max())))
        y0, y1 = int(max(0, np.floor(ys.min()))), int(min(size - 1, np.ceil(ys.max())))
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
        denominator = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(denominator) < 1e-9:
            continue
        a = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / denominator
        b = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / denominator
        c = 1 - a - b
        z = a * zs[0] + b * zs[1] + c * zs[2]
        region = zbuf[y0:y1 + 1, x0:x1 + 1]
        mask = (a >= -1e-4) & (b >= -1e-4) & (c >= -1e-4) & (z < region)
        if not mask.any():
            continue
        tone = np.array(TONES.get(materials[index], (150, 150, 150)), dtype=float)
        if materials[index] not in EMISSIVE:
            lambert = max(0.0, float(normals[index] @ light))
            tone = tone * (.42 + .95 * lambert)
        region[mask] = z[mask]
        frame[y0:y1 + 1, x0:x1 + 1][mask] = np.clip(tone, 0, 255)
    return Image.fromarray(frame)


def sheet(node, views, pitch, size, pose=None, label=""):
    triangles = list(node.world_triangles(pose=pose))
    images = [render(triangles, yaw, pitch, size) for yaw in views]
    out = Image.new("RGB", (size * len(images), size), (16, 18, 24))
    for index, image in enumerate(images):
        out.paste(image, (index * size, 0))
    draw = ImageDraw.Draw(out)
    draw.text((8, 6), f"{label}  {len(triangles)} tris", fill=(210, 210, 220))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model", help="Builder name in gunkata.imperium, e.g. marine, thunderhawk, titan")
    parser.add_argument("output", type=Path)
    parser.add_argument("--views", type=float, nargs="+", default=[180, 135, 90, 0])
    parser.add_argument("--pitch", type=float, default=-12)
    parser.add_argument("--size", type=int, default=520)
    parser.add_argument("--module", default="gunkata.imperium")
    parser.add_argument("--modkit", action="store_true", help="Build the model in its mod-kit paint.")
    args = parser.parse_args()
    module = importlib.import_module(args.module)
    node = getattr(module, args.model)(**({"modkit": True} if args.modkit else {}))
    sheet(node, args.views, args.pitch, args.size, label=args.model).save(args.output)
    print(args.output, node.triangle_count(), "triangles")


if __name__ == "__main__":
    main()
