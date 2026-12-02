"""Plaster figures for the theatre: scenery, not enemies.

The masked citizens of the level's own pack (rapture_enemies), built by the same functions with fewer sides to every
round thing, frozen in poses and cast all in white plaster, standing on plinths. The pack itself is not touched: its
builders are called here with a stand-in for the pack's enemy object that only collects the shapes. (The approach
and the helpers are those of the level `halo`'s crowd, copied so the two levels change independently.)
"""
from contextlib import contextmanager

import numpy as np

from .. import packkit
from ..modelkit import Node, Shape
from . import rapture_enemies as E

KINDS = {'thug': E.thug, 'gunman': E.gunman, 'bird': E.shield_guard}
ARM_BONES = ('Arm', 'ForeArm', 'Hand')


class _Low(Shape):
    def tube(self, *args, **more):
        more['sides'] = 4
        return super().tube(*args, **more)

    def lathe(self, *args, **more):
        more['sides'] = 5
        return super().lathe(*args, **more)

    def dome(self, *args, **more):
        more['sides'] = 6
        more['bands'] = 2
        return super().dome(*args, **more)


class _Figure:
    def __init__(self, base, scale):
        self.base, self.scale = base, scale
        self.joints = packkit.joints(base)
        self.parts = []

    def part(self, bone, material, shape):
        self.parts.append((bone, material, shape))
        return self

    def __getattr__(self, name):              # gun, shield, detach, static_materials, mass_scale ...: nothing to keep
        return lambda *args, **more: self


class _Group:
    def enemy(self, slot, base, scale=1.0):
        self.figure = _Figure(base, scale)
        return self.figure


@contextmanager
def _low_detail():
    saved = E.Shape
    E.Shape = _Low
    try:
        yield
    finally:
        E.Shape = saved


_CACHE = {}


def figure_parts(kind):
    if kind not in _CACHE:
        group = _Group()
        with _low_detail():
            KINDS[kind](group)
        f = group.figure
        _CACHE[kind] = (f.scale, f.joints, [(bone, material, list(shape.triangles)) for bone, material, shape in f.parts])
    return _CACHE[kind]


def _turn(axis_from, axis_to):
    a, b = np.asarray(axis_from, float), np.asarray(axis_to, float)
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v, c = np.cross(a, b), float(a @ b)
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


# Where each arm's hand points, in the figure's own frame (+z ahead; the pack's left is -x).
POSES = {
    'cower': {'Right': (-.3, .9, .4), 'Left': (.3, .9, .4)},           # arms over the face
    'reach': {'Right': (.2, .5, 1.0), 'Left': (-.6, -.7, .2)},          # one hand reaching out
    'dance': {'Right': (.7, .7, 0), 'Left': (-.9, .1, .3)},             # caught mid-step
    'pray': {'Right': (-.05, .1, 1.0), 'Left': (.05, .1, 1.0)},         # hands together in front
}


def plaster(node, p, kind, pose):
    """Fill `node` with one plaster figure, feet at the origin, facing +z, all in white."""
    scale, J, parts = figure_parts(kind)
    turns = {}
    for side, aim_to in POSES[pose].items():
        shoulder, hand = J[side + 'Arm'], J[side + 'Hand']
        turns[side] = (shoulder, _turn(hand - shoulder, aim_to))
    shape = node.shape(p.white)
    dark = node.shape(p.bone)
    for bone, material, triangles in parts:
        side = next((s for s in ('Left', 'Right') if bone.startswith(s) and bone[len(s):] in ARM_BONES), None)
        target = dark if material in ('Mask',) else shape
        for triangle in triangles:
            points = [np.asarray(point, float) for point in triangle]
            if side in turns:
                pivot, matrix = turns[side]
                points = [pivot + matrix @ (point - pivot) for point in points]
            target.triangles.append(tuple(tuple(float(v) * scale for v in point) for point in points))
    return node


def splicer(node, p, kind='thug'):
    """Fill `node` with one citizen as the enemies look in the game (a dark silhouette, the mask a little lighter),
    feet at the origin, facing +z, arms down: the figure that steps out of cover and becomes the enemy there
    (rapture_stage.steps_out). Scenery: it is gone on the second the enemy appears."""
    scale, J, parts = figure_parts(kind)
    body, mask = node.shape(p.black), node.shape(p.steel)
    for bone, material, triangles in parts:
        target = mask if material in ('Mask',) else body
        for triangle in triangles:
            target.triangles.append(tuple(tuple(float(v) * scale for v in point) for point in triangle))
    return node


def view_plaster(modkit=True):
    from .rapture_palette import Palette
    p = Palette(True)
    root = Node('RaptureViewPlaster')
    for index, (kind, pose) in enumerate((('thug', 'cower'), ('gunman', 'reach'), ('bird', 'dance'), ('thug', 'pray'))):
        plaster(root.child(f'RaptureViewPlaster{index}', at=(index * 1.6 - 2.4, 0, 0)), p, kind, pose)
    return root
