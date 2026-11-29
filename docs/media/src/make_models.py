"""Model sheets: the mod kit's two enemy sets and the big set pieces of the example levels.

    python3 docs/media/src/make_models.py            # the set pieces need the example levels in local-scenes/

Enemies come from the kit's own model code (modkit/kit, through tools/enemy_models.py); the Warhound and the
Thunderhawk from gunkata/imperium.py; the other set pieces are lifted out of the built levels as the simulator
sees them. Everything is flat shaded here with the light from 11 o'clock: these are desk renders, not the game.
Enemy bodies are drawn as a headset run showed them (enemy_models.shown): a tint under the game's enemy shimmer,
nearly flat, with the glow parts bright. Scenery keeps its painted colours, as it does in the game.
"""
import os
import sys
from math import cos, radians, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import gk

sys.path.insert(0, os.path.join(gk.REPO, 'tools'))
sys.path.insert(0, gk.REPO)
import enemy_models  # noqa: E402
import model_view  # noqa: E402
import preview_scene as ps  # noqa: E402
from gunkata import imperium  # noqa: E402

LIGHT = np.array([-.5, .62, -.6]) / np.linalg.norm([-.5, .62, -.6])


def turned(groups, yaw, pitch):
    cy, sy, cp, sp = cos(radians(yaw)), sin(radians(yaw)), cos(radians(pitch)), sin(radians(pitch))
    matrix = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]]) @ np.array([[cy, 0, -sy], [0, 1, 0], [sy, 0, cy]])
    return [(np.asarray(group[0], float).reshape(-1, 3, 3) @ matrix.T, *group[1:]) for group in groups]


def draw(groups, scale, size, origin, over=3):
    """Z-buffered flat shading onto a clear picture. groups = [(triangles in view space, rgb, lit)]; y up, camera along +z."""
    w, h = size[0] * over, size[1] * over
    frame = np.zeros((h, w, 4), np.uint8)
    zbuf = np.full((h, w), np.inf)
    for triangles, colour, lit, *flat in groups:                   # a fourth entry, True: an enemy body, shaded nearly flat
        normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        lengths = np.linalg.norm(normals, axis=1)
        for corners, normal, length in zip(triangles, normals, lengths):
            if length < 1e-12:
                continue
            normal = normal / length
            if normal[2] > 0:
                normal = -normal                                   # both sides are drawn: plates in the levels are thin
            xs = (corners[:, 0] * scale + origin[0]) * over
            ys = (origin[1] - corners[:, 1] * scale) * over
            x0, x1 = int(max(0, np.floor(xs.min()))), int(min(w - 1, np.ceil(xs.max())))
            y0, y1 = int(max(0, np.floor(ys.min()))), int(min(h - 1, np.ceil(ys.max())))
            den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
            if x1 < x0 or y1 < y0 or abs(den) < 1e-9:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
            a = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
            b = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
            c = 1 - a - b
            z = a * corners[0, 2] + b * corners[1, 2] + c * corners[2, 2]
            region = zbuf[y0:y1 + 1, x0:x1 + 1]
            mask = (a >= -1e-4) & (b >= -1e-4) & (c >= -1e-4) & (z < region)
            if not mask.any():
                continue
            tone = np.array(colour, float)
            if flat and flat[0]:
                tone = tone * enemy_models.body_shade(max(0.0, float(normal @ LIGHT)))
            elif not lit:
                tone = tone * (.46 + .86 * max(0.0, float(normal @ LIGHT)))
            region[mask] = z[mask]
            frame[y0:y1 + 1, x0:x1 + 1][mask] = (*np.clip(tone, 0, 255), 255)
    return Image.fromarray(frame).resize(size, Image.LANCZOS)


def bounds(groups):
    points = np.concatenate([group[0].reshape(-1, 3) for group in groups])
    return points.min(0), points.max(0)


def fitted(groups, yaw, pitch, box, pad=.06):
    """The model turned and drawn as large as fits in `box` pixels."""
    view = turned(groups, yaw, pitch)
    low, high = bounds(view)
    scale = min(box[0] * (1 - 2 * pad) / (high[0] - low[0]), box[1] * (1 - 2 * pad) / (high[1] - low[1]))
    origin = (box[0] / 2 - (low[0] + high[0]) / 2 * scale, box[1] / 2 + (low[1] + high[1]) / 2 * scale)
    return draw(view, scale, box, origin)


# ---------------------------------------------------------------- where the models come from

def kit_enemy(key, glow):
    """A kit enemy in the colours the headset shows: bodies tinted under the enemy shimmer, glow parts as they are."""
    return [(triangles, enemy_models.shown(colour, glow), lit, not lit) for triangles, colour, lit in enemy_models.build(key)]


def node_model(node):
    groups = {}
    for material, triangle in node.world_triangles():
        groups.setdefault(material, []).append(triangle)
    return [(np.array(triangles, float), model_view.TONES.get(material, (150, 150, 150)), material in model_view.EMISSIVE)
            for material, triangles in groups.items()]


def level_prop(scene, label, at, within=None):
    """One prop of a built level at a moment, in the colours the simulator gives it."""
    palette = scene.color(at)
    groups = {}
    for triangles, material, name in scene.geometry(at, 3.0 * at):
        if name != label:
            continue
        key = material.casefold()
        tail = key.rsplit('livemat_', 1)[-1]
        if 'glow' in key:
            colour, lit = ps.hex_rgb(palette['glowColor']), True
        elif tail in ps.MODKIT_PAINTS:
            colour, lit = ps.MODKIT_PAINTS[tail], 'flat_' in tail
        elif 'livemat_paint_' in key or 'livemat_flat_' in key:
            colour = {'blue': (52, 96, 190), 'red': (176, 40, 44), 'gold': (196, 150, 60), 'bone': (214, 204, 180),
                      'gunmetal': (84, 90, 100), 'black': (26, 26, 30), 'green': (50, 130, 70),
                      'white': (232, 232, 232)}.get(key.rsplit('_', 1)[-1], (200, 200, 200))
            lit = 'livemat_flat_' in key
            if lit:
                colour = tuple(min(255, int(v * 1.25) + 30) for v in colour)
        else:
            colour, lit = ps.hex_rgb(palette['mainColor']), False
        groups.setdefault((tuple(colour), lit), []).append(np.asarray(triangles, float).reshape(-1, 3, 3))
    if not groups:
        raise SystemExit('no prop %s at %s' % (label, at))
    groups = [(np.concatenate(parts), colour, lit) for (colour, lit), parts in groups.items()]
    if within:                                                      # leave out debris and light beams far from the body
        centres = np.concatenate([triangles.mean(axis=1) for triangles, _, _ in groups])
        middle = np.median(centres, axis=0)
        groups = [(triangles[np.linalg.norm(triangles.mean(axis=1) - middle, axis=1) < within], colour, lit) for triangles, colour, lit in groups]
        beam = lambda triangles: np.linalg.norm(triangles - np.roll(triangles, 1, axis=1), axis=2).max(axis=1) > 3.0
        groups = [(triangles[~beam(triangles)] if lit else triangles, colour, lit) for triangles, colour, lit in groups]
        groups = [group for group in groups if len(group[0])]
    return groups


# ---------------------------------------------------------------- the sheets

def page(width, height, title, note):
    sheet = Image.new('RGB', (width, height), gk.rgb(gk.INK))
    pen = ImageDraw.Draw(sheet)
    for y in range(height):                                         # the icon tile's fall of light, top to bottom
        t = y / height
        pen.line([(0, y), (width, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(gk.rgb('#1A1F2B'), gk.rgb('#07080C'))))
    gk.diamond(pen, 60, 66, 11)
    name = gk.text_image(title, 30, gk.BONE)
    sheet.paste(name, (86, 51), name)
    pen.text((86 + name.width + 26, 67), note, font=gk.font(24), fill=gk.rgb(gk.MUTED), anchor='lm')
    return sheet, pen


def enemy_sheet(output, title, note, keys, glow, yaw=152):
    width, height, top, floor = 2400, 700, 130, 590
    sheet, pen = page(width, height, title, note)
    models = [(label, turned(kit_enemy(key, glow), yaw, -8)) for key, label in keys]
    tallest = max(bounds(view)[1][1] - min(0, bounds(view)[0][1]) for _, view in models)
    widths = [bounds(view)[1][0] - bounds(view)[0][0] for _, view in models]
    gap = 0.55
    scale = min((floor - top) / tallest, (width - 160) / (sum(widths) + gap * len(models)))
    x = (width - (sum(widths) + gap * (len(models) - 1)) * scale) / 2
    pen.line([(60, floor), (width - 60, floor)], fill=gk.rgb('#2A3242'), width=2)
    for (label, view), span in zip(models, widths):
        low, _ = bounds(view)
        picture = draw(view, scale, (width, height), (x - low[0] * scale, floor))
        sheet.paste(picture, (0, 0), picture)
        pen.text((x + span * scale / 2, floor + 44), label, font=gk.font(24), fill=gk.rgb(gk.BONE_SHADE), anchor='mm')
        x += (span + gap) * scale
    pen.text((width - 60, 67), 'Desk render. In the headset enemies appear as tinted silhouettes.', font=gk.font(20), fill=gk.rgb(gk.MUTED), anchor='rm')
    sheet.save(output, optimize=True)


def setpiece_sheet(output, pieces):
    width, height = 2400, 1500
    sheet, pen = page(width, height, 'SET PIECES', 'Low-polygon models that move on the music')
    cells = [(60, 130, 1130, 640), (1210, 130, 1130, 640), (60, 800, 740, 600), (830, 800, 740, 600), (1600, 800, 740, 600)]
    for (label, groups, yaw, pitch), (cx, cy, cw, ch) in zip(pieces, cells):
        pen.rectangle((cx, cy, cx + cw, cy + ch), outline=gk.rgb('#232A38'), width=2)
        picture = fitted(groups, yaw, pitch, (cw, ch - 60), pad=.07)
        sheet.paste(picture, (cx, cy), picture)
        pen.text((cx + 28, cy + ch - 36), label, font=gk.font(24), fill=gk.rgb(gk.BONE_SHADE), anchor='lm')
    sheet.save(output, optimize=True)


def main():
    out = lambda name: os.path.join(gk.MEDIA, name)
    enemy_sheet(out('models-marines.png'), 'MARINES', 'A mod-kit enemy set: every kind of enemy remade',
                [('marine', 'Trooper'), ('shield', 'Shield bearer'), ('sergeant', 'Sergeant'), ('warlord', 'Warlord'),
                 ('assault', 'Jump pack'), ('skull', 'Skull drone'), ('tarantula', 'Sentry gun'), ('bastion', 'Heavy gun')], (110, 245, 235))
    enemy_sheet(out('models-programs.png'), 'PROGRAMS', 'The neon set, lit by the level’s own glow colour',
                [('program', 'Program'), ('pshield', 'Shield'), ('ptough', 'Enforcer'), ('pheavy', 'Heavy'),
                 ('cycle', 'Light cycle'), ('bit', 'Bit'), ('pylon', 'Pylon'), ('spire', 'Spire')], (110, 245, 235))
    scene = lambda file: ps.Scene(Path(gk.REPO, 'local-scenes', file + '.zip'), encounters=True, difficulty=None, enemy_models=False)
    grid, hotel = scene('Derezzed - Grid Pursuit'), scene('Genesis - Hotel After Hours')
    setpiece_sheet(out('models-setpieces.png'), [
        ('The Warhound (Scrap Basilica)', node_model(imperium.titan(modkit=True)), 150, -6),
        ('The Thunderhawk (Scrap Basilica)', node_model(imperium.thunderhawk(modkit=True)), 140, -14),
        ('Landing ship (Grid Pursuit)', level_prop(grid, 'GridStarboardInterdictor', 61.0), -34, -10),
        ('Helicopter (Hotel After Hours)', level_prop(hotel, 'HotelHeliPass1', 21.0, within=5.5), -40, -10),
        ('Limousine (Hotel After Hours)', level_prop(hotel, 'HotelLimo', 44.0, within=5.0), -50, -14),
    ])


if __name__ == '__main__':
    main()
