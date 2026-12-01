"""Figures of the cursed crew as scenery: the boarders who swing across and the skeletons who climb out of the
surf before they become enemies, the crew in the cave's moonlight, the crowd on the black ship's rail.

The game's enemies are only the chart's, so these are props: low-polygon copies of the level's own enemies, built by
the same functions that build the enemy pack (pirates_enemies) with fewer sides to every round thing, and painted
in the scenery's paints. The pack itself is not touched: its builder is called with a stand-in that only collects
shapes.
"""
from contextlib import contextmanager

from .. import packkit
from ..modelkit import Node, Shape, euler
from . import pirates_enemies as E

KINDS = {'deckhand': ('henchman_1sh', E.deckhand), 'officer': ('henchman_2sh', E.officer), 'brute': ('henchman_4sh', E.brute),
         'sailor': ('henchman_shield', E.sailor)}
FOR_ENEMY = {'Normal': 'deckhand', 'Tough': 'officer', 'ChuckNorris': 'brute'}


class _Low(Shape):
    """A Shape that draws every round thing with fewer sides: the figures are seen for a second, at a distance."""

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


def parts(kind):
    """[(bone, material, triangles)] of one figure at low detail, from the pack's own builder."""
    if kind not in _CACHE:
        base, build = KINDS[kind]
        figure = _Figure(base)
        with _low_detail():
            build(figure, 'Body')
        _CACHE[kind] = [(bone, material, list(shape.triangles)) for bone, material, shape in figure.parts]
    return _CACHE[kind]


def paints(p, kind, cursed=True):
    body = {'deckhand': p.bone, 'officer': p.red, 'brute': p.green, 'sailor': p.wood}[kind]
    return body, p.moon if cursed else p.flame


def figure(node, p, kind='deckhand', arms_up=False, body=None):
    """Fill `node` with one figure of the crew, feet at the origin, facing +z."""
    paint, glow = paints(p, kind)
    paint = body or paint
    for bone, material, triangles in parts(kind):
        if arms_up and bone.endswith(('ForeArm', 'Hand')):
            continue
        node.shape(glow if material == packkit.GLOW else paint).triangles.extend(triangles)
    if arms_up:                                                                  # arms raised: hanging on to a rope
        for sign in (-1, 1):
            node.shape(paint).tube((sign * .2, 1.5, 0), (sign * .08, 2.15, .05), .05, sides=3)
    else:
        node.shape(p.iron).box((.62, 1.17, .18), (.04, .07, .36))               # the pistol in the right hand
    return node


def view_crew(modkit=True):
    from .pirates_palette import Palette
    p = Palette(modkit)
    root = Node('PiratesCrewView')
    for index, kind in enumerate(('deckhand', 'officer', 'brute', 'sailor')):
        figure(root.child(f'PiratesCrewView{index}', at=(index * 1.6 - 2.4, 0, 0)), p, kind)
    return root
