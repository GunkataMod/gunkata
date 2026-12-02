"""Troopers as scenery, for the battle the player watches: low-polygon copies of the level's own troopers, built by
the same functions that build the enemy pack (saga_enemies), with fewer sides to every round thing, posed, and in the
scenery's paints. The pack itself is not touched: its builders are called with a stand-in for the pack's enemy that
only collects the shapes (the same way as halo_crowd).
"""
from contextlib import contextmanager

import numpy as np

from . import saga_enemies as E
from .halo_crowd import _Group, _Low, _turn

_CACHE = {}
POSES = {'aim': {'Right': (0.1, -.05, 1.0), 'Left': (-.2, -.1, 1.0)}, 'look': {}}


@contextmanager
def _low_detail():
    saved = E.Shape
    E.Shape = _Low
    try:
        yield
    finally:
        E.Shape = saved


def _parts():
    if 'trooper' not in _CACHE:
        group = _Group()
        with _low_detail():
            E.trooper(group, detail='crowd')
        f = group.figure
        _CACHE['trooper'] = (f.joints, [(bone, material, list(shape.triangles)) for bone, material, shape in f.parts])
    return _CACHE['trooper']


def trooper_figure(node, p, pose='look'):
    """One trooper, feet at the origin, facing +z, in scenery paints (white armour, black lenses)."""
    J, parts = _parts()
    turns = {}
    for side, aim_to in POSES[pose].items():
        shoulder, hand = J[side + 'Arm'], J[side + 'Hand']
        turns[side] = (shoulder, _turn(hand - shoulder, aim_to))
    paint = {'White': p.white, 'Lens': p.black}
    for bone, material, triangles in parts:
        shape = node.shape(paint.get(material, p.glow))
        side = next((s for s in ('Left', 'Right') if bone.startswith(s) and bone[len(s):] in ('Arm', 'ForeArm', 'Hand')), None)
        for triangle in triangles:
            points = [np.asarray(point, float) for point in triangle]
            if side in turns:
                pivot, matrix = turns[side]
                points = [pivot + matrix @ (point - pivot) for point in points]
            shape.triangles.append(tuple(tuple(float(v) for v in point) for point in points))
    return node


def view_troopers(modkit=True):
    from ..modelkit import Node
    from .saga_palette import Palette
    root = Node('Troopers')
    for index, pose in enumerate(('look', 'aim')):
        trooper_figure(root.child(f'Trooper{index}', at=(index * 1.4 - .7, 0, 0)), Palette(modkit), pose)
    return root
