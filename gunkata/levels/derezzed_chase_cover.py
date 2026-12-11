"""Take 19: cover for the ending's runners (bars 45-50), after the owner's note that they ran "to nowhere".

Each runner gets a doorway he comes out of (a 2.6 m wall just behind his spawn and a jamb either side) and a block
he stops beside (1.2 m tall, across his run from his stand, its near face within 1 m of him).
Nothing is built where it would stand in the lane, in any runner's path, or across a sight line the checks read:
every man's chest at his due, half a second before and after, and at 35 % and 75 % of his run.
"""
from math import hypot

from ..places.check import _intersects
from .derezzed_chase_entrances import _solid, approaches, clearance

WINDOW = (89.2, 101.2)
EYE, CHEST = 1.65, 1.04


def _runners(enemies, window=WINDOW, section='slice T'):
    return [e for e in enemies if str(e.get('section', '')).startswith(section) and e['arrival'] == 'run'
            and window[0] - 1e-6 <= e['t'] < window[1]
            and not (section != 'slice T' and e.get('y', 0) < -.5)]     # take 20: a lower deck is its men's cover


def add(geo, enemies, window=WINDOW, section='slice T'):
    """Build the cover; returns {anchor: (screen built, stand cover built)} for the report and the tests."""
    paths = tuple(approaches(enemies))
    looks = []
    for e in enemies:
        x, z, y = e['x'], e['z'], e.get('y', 0) if e.get('section') == 'slice T' or e.get('deck') else 0
        for at in (e['t'] - .5, e['t'], e['t'] + .5):
            for dx in (-.25, 0, .25):                  # both eyes' rays to his torso and head, with a lean's margin
                for h in (.3, CHEST, 1.7):
                    looks.append(((dx, EYE, at * geo.speed), (x, y + h, z)))
        if e['arrival'] in ('run', 'guard', 'rider'):
            sx, sz = e['start']
            for fraction in (.35, .75):
                at = e['appear'] + (e['t'] - e['appear']) * fraction
                looks.append(((0, EYE, at * geo.speed), (sx + (x - sx) * fraction, y + CHEST, sz + (z - sz) * fraction)))

    def clear_sight(box):
        x0, x1, y0, y1, z0, z1 = box
        padded = (x0 - .3, x1 + .3, y0, y1, z0 - .1, z1 + .1)
        return not any(z0 - .08 <= last[2] and z1 + .08 >= eye[2] and _intersects(eye, last, padded)
                       for eye, last in looks)

    built, boxes = {}, []

    def free(box):
        x0, x1 = box[0], box[1]
        if x1 > -1.2 and x0 < 1.2:
            return False                # never in the player's lane
        if any(not (box[1] < b[0] or b[1] < box[0] or box[5] < b[4] or b[5] < box[4]) for b in boxes):
            return False
        return clearance(box, paths) and clear_sight(box)

    for e in _runners(enemies, window, section):
        place = e['place']
        material, light = f'road_{place}', f'light_{place}'
        x, z, y = e['x'], e['z'], e.get('y', 0)
        sx, sz = e['start']
        rx, rz = sx - x, sz - z
        n = hypot(rx, rz) or 1.0
        rx, rz = rx / n, rz / n                       # from his stand back along his run
        px, pz = rz, -rx                              # across his run
        if px * x < 0:
            px, pz = -px, -pz                         # "across" points away from the lane first
        made = []
        # 1. he comes out of a doorway: a wall behind his spawn and a jamb either side of it
        for back, half in ((.55, 1.0), (.8, 1.0), (.8, .7), (1.2, .7)):
            wx, wz = sx + rx * back, sz + rz * back
            wall = (wx - half, wx + half, y, y + 2.6, wz - .15, wz + .15) if abs(rz) >= abs(rx) else \
                   (wx - .15, wx + .15, y, y + 2.6, wz - half, wz + half)
            if free(wall):
                jambs = []
                for s_ in (1, -1):
                    jx, jz = sx + px * s_ * .95, sz + pz * s_ * .95
                    jamb = (jx - .14, jx + .14, y, y + 2.6, jz - .14, jz + .14)
                    if free(jamb):
                        jambs.append(jamb)
                for box in [wall, *jambs]:
                    _solid(geo, box, material, light, light)
                    boxes.append(box)
                made.append(f'door ({1 + len(jambs)} pieces)')
                break
        # 2. he stops beside a block (1.2 m tall, its near face 0.55-0.85 m from him), across his run
        for d, along, w in ((1.0, 0, .45), (1.0, .4, .45), (1.3, 0, .45), (-1.0, 0, .45), (-1.3, 0, .45),
                            (1.0, -.4, .45), (1.0, .8, .35), (1.3, .8, .35), (-1.0, .8, .35), (1.5, 0, .3),
                            (-1.5, 0, .3), (0, 1.2, .35)):
            cx, cz = x + px * d + rx * along, z + pz * d + rz * along
            box = (cx - w, cx + w, y, y + 1.2, cz - .3, cz + .3)
            if free(box):
                _solid(geo, box, material, light, light)
                boxes.append(box)
                made.append('cover')
                break
        built[e['anchor']] = tuple(made)
    return built
