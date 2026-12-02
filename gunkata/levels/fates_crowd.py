"""The rank of battle droids that folds up when the control tower falls: scenery, not enemies.

The game's enemies die only to the player's shots, so the rank is made of props: low-polygon copies of the level's
own battle droid, built by the same function that builds the enemy pack (fates_enemies.battle_droid) with fewer
sides to every round thing, and painted in the scenery's paints (real colour, where the game's enemies are tinted
silhouettes). The pack itself is not touched: its builder is called with a stand-in that only collects shapes.

They stand on the left of the causeway, clear of the lane and of every spot a real enemy stands on or runs in from.
When the tower that drives them goes down they shut off where they stand, nearest first, one or two to a drum: each
jerks upright, folds forward at the waist, drops to its knees and is gone within half a second.
"""
from contextlib import contextmanager

import numpy as np

from .. import packkit
from ..modelkit import Node, Shape, euler
from . import fates_enemies as E
from .fates_palette import FULL, SPEED, TINY, behind, passed

LANE = 6.6                  # nobody of the rank stands nearer the middle of the road than this
OUTER = 8.6                 # nor further out: the causeway's edge is beyond it


class _Low(Shape):
    """A Shape that draws every round thing with fewer sides: the rank is seen at six to twenty metres."""

    def tube(self, *args, **more):
        more['sides'] = 3
        return super().tube(*args, **more)

    def lathe(self, *args, **more):
        more['sides'] = 4
        return super().lathe(*args, **more)

    def dome(self, *args, **more):
        more['sides'] = 4
        more['bands'] = 2
        return super().dome(*args, **more)


class _Figure:
    """Stands in for packkit.Enemy: keeps the parts, and ignores the rest."""

    def __init__(self, base):
        self.joints = packkit.joints(base)
        self.parts = []

    def part(self, bone, material, shape):
        self.parts.append((bone, material, shape))
        return self

    def __getattr__(self, name):
        return lambda *args, **more: self


@contextmanager
def _low_detail():
    saved = E.Shape
    E.Shape = _Low
    try:
        yield
    finally:
        E.Shape = saved


_CACHE = {}


def droid_parts():
    """[(bone, material, triangles)] of one battle droid at low detail, from the pack's own builder."""
    if 'b1' not in _CACHE:
        figure = _Figure('robot_1sh')
        with _low_detail():
            E.battle_droid(figure, 'Sand', detach=False)
        _CACHE['b1'] = [(bone, material, list(shape.triangles)) for bone, material, shape in figure.parts]
    return _CACHE['b1']


def figure(node, p, arms_up=False):
    """Fill `node` with one battle droid, feet at the origin, facing +z, holding a rifle across its chest."""
    paints = {'Sand': p.bone, packkit.GLOW: p.laser}
    for bone, material, triangles in droid_parts():
        shape = node.shape(paints.get(material, p.bone))
        if arms_up and bone.endswith(('ForeArm', 'Hand')):
            continue
        shape.triangles.extend(triangles)
    node.shape(p.steel).box((.05, 1.3, .2), (.05, .07, .7), rot=euler(y=-25))           # the rifle, held across
    return node


def view_rank(modkit=True):
    from .fates_palette import Palette
    p = Palette(True)
    root = Node('FatesRankView')
    for index in range(5):
        figure(root.child(f'FatesRankView{index}', at=(index * 1.2 - 2.4, 0, 0)), p)
    return root


def rank_spots(world, z0, z1, side=-1):
    """Where the rank stands: two staggered files beside the causeway on one side, from z0 to z1, nearest first,
    on spots no enemy stands on or runs in from."""
    found, row, z = [], 0, z0
    while z <= z1:
        for x in ((7.0, 8.2) if row % 2 == 0 else (7.6,)):
            if LANE <= x <= OUTER and world.free(side * x, z, radius=1.15):
                found.append((side * x, z))
        row += 1
        z += 1.25
    return found


def drum_beats(chart, start, end):
    """The beats (kick and snare alike) from `start` to `end` seconds."""
    beat = int(chart.beat_at(start)) + 1
    out = []
    while chart.time(beat) <= end:
        out.append(chart.time(beat))
        beat += 1
    return out


def rank(world, name, at, spots, beats):
    """The rank, standing from the start of its range; on `at` the tower falls and they shut down, nearest first,
    two to a drum beat (`beats`)."""
    p = world.p
    root = Node(name)
    last = max(z for _, z in spots)                     # the furthest of them: all are put back once the player is past
    for index, (x, z) in enumerate(spots):
        body = root.child(f'{name}Droid{index}', at=(x, 0, z - spots[0][1]), rot=euler(y=125 if x < 0 else -125))
        fold = body.child(f'{name}Droid{index}Fold')
        figure(fold, p)
        hit = beats[min(len(beats) - 1, index // 2)] + (index % 2) * .1
        wait = hit - at
        folds = [('W', max(.01, wait)), ('S', FULL, (1, 1.05, 1), .05), ('R', (0, 0, 0), (40, 0, 0), .15),
                 ('S', (1, 1.05, 1), (1, .45, 1), .12), ('S', (1, .45, 1), TINY, .15)]
        fold.tween(name + 'Folds', folds, restore=behind(folds, at, last))          # standing again once passed
    world.stage(root, name + 'Folds', at, 0, spots[0][1], wake=8.0, until=max(at + 6, passed(last) + 1.5))
