"""Shared loading for the first-party look study: a level (built-in or ours) as pack chart + world + desk camera.

Everything here reads in place; it writes nothing itself (placegate.py's callers give it a cache folder).
Camera = the reviewers' desk camera (tools/preview_scene.py moving_clip): eye at x 0 (+ the preview's lean away from each
pillar), 1.65 m (squatting under each bar), looking straight down +z, horizontal FOV 94 deg, frame 800 x 450 (the contact
sheets the reviewers read were that frame scaled to 320 x 180).
"""
import json, math, sys
from pathlib import Path

import numpy as np

from gunkata.study import common as SC

REPO = SC.REPO
HERE = None          # a folder for measure_look's output (placegate sets one); nothing is written without it
if str(REPO / 'tools') not in sys.path:
    sys.path.insert(0, str(REPO / 'tools'))
from tools import preview_scene as PS      # noqa: E402 (read only)
from gunkata.body import eyes as E         # noqa: E402
from gunkata.body import skeleton as S     # noqa: E402

BUILTIN = []         # built-in levels are read from the study's pack charts (load_chart)
OURS = []            # names whose chart and world the caller supplies (placegate swaps the loaders)
SPEED = 3.0
EYE = 1.65
FOV = 94.0
W, H = 800, 450
FOCAL = W / (2 * math.tan(math.radians(FOV / 2)))       # 373 px
TANX, TANY = W / (2 * FOCAL), H / (2 * FOCAL)
SHEET = 320 / W                                          # the reviewers' sheet scale
FOG = E.FOG                                              # 26 m: beyond this an enemy is lost in the haze


def load_chart(name):
    return json.load(open((SC.OUT or SC.default_dir()) / 'pack' / f'{name}.json'))


def obstacle_boxes(o):
    """Collider boxes of a pack obstacle event (the same boxes preview_scene draws)."""
    z = o['t_contact'] * SPEED + .5
    if o['otype'] == 'pillar':
        return PS.Scene.collider_boxes({'type': 'Sidestep', 'localOffset': f"{o.get('x_center') or 0.0},0,0"}, z)
    if o['otype'] in ('duck_deep', 'duck_shallow'):
        return PS.Scene.collider_boxes({'type': 'LimboShort' if o['otype'] == 'duck_deep' else 'LimboTall'}, z)
    return []           # walls and tunnels: no shape known


class Camera:
    """preview_scene.Scene.player, re-stated on pack obstacle events so that built-in and our levels use one camera."""

    def __init__(self, chart):
        self.obs = sorted((o for o in chart['events'] if o['kind'] == 'obstacle'), key=lambda o: o['t_contact'])
        self.ts = np.array([o['t_contact'] for o in self.obs])

    def head(self, at):
        lean, height = 0.0, EYE
        i0 = np.searchsorted(self.ts, at - .5); i1 = np.searchsorted(self.ts, at + .6, 'right')
        for o in self.obs[i0:i1]:
            cue = o['t_contact']
            weight = max(0.0, min(1.0, (at - (cue - .55)) / .45)) if at < cue else max(0.0, 1 - (at - cue - .1) / .4)
            weight = min(1.0, weight)
            if o['otype'] == 'pillar':
                x = o.get('x_center') or 0.0
                away = (-1 if x > 0 else 1) * (.375 + .2) + x
                lean += (away - lean) * weight
            elif o['otype'] in ('duck_deep', 'duck_shallow'):
                under = (1.375 if o['otype'] == 'duck_deep' else 1.525) - .25
                height += (min(height, under) - height) * weight
        return lean, height

    def eye(self, at):
        lean, h = self.head(at)
        return np.array([lean, h, SPEED * at])


def fp_world(scene, chart):
    """E.World.first_party, with this folder's triangle cache and the pack's obstacle events."""
    d = np.load((SC.OUT or SC.default_dir()) / 'layout' / 'tris' / f'{scene}_Hard.npz')
    w = E.World()
    w.kind = 'first-party'
    w.names, w.windows = ['geometry', 'glow'], []
    tris = [d['t1'].astype(np.float32), d['t0'].astype(np.float32)]
    names = [np.zeros(len(tris[0]), int), np.ones(len(tris[1]), int)]
    glass = [np.zeros(len(t), bool) for t in tris]
    place = [np.full(len(t), -1) for t in tris]
    coll = []
    for o in chart['events']:
        if o['kind'] == 'obstacle':
            for lo, hi in obstacle_boxes(o):
                coll.append((np.asarray(PS.Scene._box(lo, hi), np.float32), 'Obstacle' + o['otype']))
    w.has_shells = False
    w._finish(tris, names, glass, place, coll)
    w.has_moving = False
    return w


def load_world(name, chart):
    if name not in OURS:
        return fp_world(name, chart)
    raise ValueError('give the world of %s (a built ZIP: eyes.World(zip))' % name)


def pos_at(path, t):
    return E.pos_at(path, t)


def shape_h(e):
    sh = E.shape_of(e.get('etype'))
    return sh, E.HEIGHT[sh]
