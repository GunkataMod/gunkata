"""Figures that are scenery, not enemies: agents leaping from car to car, the pale twins, a squad of police running
across the lobby, the agent on the roof who fires the slowed bullets.

The game's own enemies can only be the chart's, so these are props: low-polygon copies of the level's own guards,
troopers and agents, built by the same functions that build the enemy pack (matrix_enemies), with fewer sides to
every tube and ball, posed, and painted in the scenery's paints. The pack itself is not touched: its builders are
called here with a stand-in for the pack's enemy object that only collects the shapes. (The method is the one of
halo_crowd, copied here.)
"""
from contextlib import contextmanager
from math import cos, radians, sin

import numpy as np

from .. import packkit
from ..modelkit import Node, Shape
from . import matrix_enemies as E
from .matrix_palette import SPEED

KINDS = {'guard': (E.guard, 'henchman_1sh'), 'trooper': (E.trooper, 'henchman_2sh'), 'agent': (E.agent, 'henchman_4sh'),
         'riot': (E.riot, 'henchman_shield')}
ARM_BONES = ('Arm', 'ForeArm', 'Hand')


class _Low(Shape):
    """A Shape that draws every round thing with fewer sides: the crowd is seen at ten to twenty metres."""

    def tube(self, *args, **more):
        more['sides'] = 3
        return super().tube(*args, **more)

    def lathe(self, *args, **more):
        more['sides'] = 4
        return super().lathe(*args, **more)

    def dome(self, *args, **more):
        more['sides'] = 5
        more['bands'] = 2
        return super().dome(*args, **more)


class _Figure:
    """Stands in for packkit.Enemy: keeps the parts by bone, the gun and the shield, and ignores the rest."""

    def __init__(self, base, scale):
        self.base, self.scale = base, scale
        self.joints = packkit.joints(base)
        self.parts, self.gun_shape, self.shield_shapes = [], None, None

    def part(self, bone, material, shape):
        self.parts.append((bone, material, shape))
        return self

    def gun(self, shape, muzzle=None):
        self.gun_shape = shape
        return self

    def shield(self, body, glow):
        self.shield_shapes = (body, glow)
        return self

    def __getattr__(self, name):              # detach, static_materials, mass_scale ...: nothing to keep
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
    """(scale, joints, [(bone, material, triangles)], gun triangles, shield (body, glow) or None) of one kind."""
    if kind not in _CACHE:
        build, _ = KINDS[kind]
        group = _Group()
        with _low_detail():
            build(group)
        f = group.figure
        _CACHE[kind] = (f.scale, f.joints, [(bone, material, list(shape.triangles)) for bone, material, shape in f.parts],
                        list(f.gun_shape.triangles) if f.gun_shape else [], f.shield_shapes and tuple(list(s.triangles) for s in f.shield_shapes))
    return _CACHE[kind]


def _turn(axis_from, axis_to):
    """The rotation matrix that turns unit vector `axis_from` onto `axis_to`."""
    a, b = np.asarray(axis_from, float), np.asarray(axis_to, float)
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v, c = np.cross(a, b), float(a @ b)
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


# Where each arm's hand points, in the figure's own frame (+z ahead, +x its left... the pack's: left is -x).
POSES = {
    'aim': {'Right': (0.1, -.05, 1.0), 'Left': (-.45, -.85, .35)},        # pistol held out at the car
    'both': {'Right': (.15, -.1, 1.0), 'Left': (-.15, -.1, 1.0)},         # two hands forward
    'panic': {'Right': (.5, .85, .2), 'Left': (-.5, .85, .2)},            # arms thrown up
    'stand': {},                                                          # as built
}


def _paint(p, material, twin=False):
    if twin:
        return {'Skin': p.bone, 'Lens': p.black, 'Tie': p.white, 'Hair': p.white}.get(material, p.white)
    return {'Shirt': p.blue, 'Tactical': p.black, 'Suit': p.black, 'Riot': p.steel, 'Skin': p.bone, 'Hair': p.black,
            'Lens': p.black, 'Tie': p.black, 'Visor': p.cyan, 'Steel': p.steel}.get(material, p.white)


def figure(node, p, kind, pose='aim', tank=None, twin=False):
    """Fill `node` with one crowd figure, feet at the origin, facing +z. With `tank` (a Node), a Grunt's tank is
    put on that node instead, so that it can be thrown clear."""
    scale, J, parts, gun, shield = figure_parts(kind)
    turns = {}
    for side, aim_to in POSES[pose].items():
        shoulder, hand = J[side + 'Arm'], J[side + 'Hand']
        turns[side] = (shoulder, _turn(hand - shoulder, aim_to))
    hand_of = {}
    for side in ('Left', 'Right'):
        point = J[side + 'Hand']
        if side in turns:
            pivot, matrix = turns[side]
            point = pivot + matrix @ (point - pivot)
        hand_of[side] = point
    S = lambda point: tuple(float(v) * scale for v in point)

    def put(target, material, triangles, side=None, at=None):
        shape = target.shape(_paint(p, material, twin))
        for triangle in triangles:
            points = [np.asarray(point, float) for point in triangle]
            if side in turns:
                pivot, matrix = turns[side]
                points = [pivot + matrix @ (point - pivot) for point in points]
            if at is not None:
                points = [point + at for point in points]
            shape.triangles.append(tuple(S(point) for point in points))

    for bone, material, triangles in parts:
        side = next((s for s in ('Left', 'Right') if bone.startswith(s) and bone[len(s):] in ARM_BONES), None)
        put(node, material, triangles, side)
    # The gun is a plain block in the hand and the shield a flat disc: at this distance their outline is all there is.
    hand, aim_to = hand_of['Right'], np.asarray(POSES[pose].get('Right', (0, -.3, 1)), float)
    aim_to = aim_to / np.linalg.norm(aim_to)
    block = Shape()
    block.box((0, 0, .12), (.07, .1, .3))
    put(node, 'Steel', [tuple(tuple(_turn((0, 0, 1), aim_to) @ np.asarray(q, float)) for q in tri) for tri in block.triangles], at=hand)
    if shield:
        disc = Shape()
        centre = hand_of['Left'] + np.array([0, .05, .12])
        disc.plate([tuple(centre + np.array([cos(radians(a)) * .5, sin(radians(a)) * .5, 0])) for a in range(0, 360, 45)], .03)
        put(node, 'Visor', disc.triangles)
    return node




POSES.update({
    'leap': {'Right': (.35, .5, .6), 'Left': (-.55, .4, .5)},             # arms flung out in a leap
    'fire': {'Right': (0.0, .05, 1.0), 'Left': (-.2, -.9, .2)},           # one arm straight at the player
})


def view_figures(modkit=True):
    """A row of figures, for tools/model_view.py."""
    from .matrix_palette import Palette
    p = Palette(True)
    root = Node('FigureView')
    for index, (kind, pose, twin) in enumerate((('agent', 'fire', False), ('agent', 'leap', False), ('agent', 'stand', True),
                                               ('trooper', 'aim', False), ('guard', 'panic', False), ('riot', 'aim', False))):
        figure(root.child(f'FigureView{index}', at=(index * 1.4 - 3.5, 0, 0)), p, kind, pose, twin=twin)
    return root
