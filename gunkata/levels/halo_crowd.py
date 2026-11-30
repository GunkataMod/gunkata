"""A crowd of invaders for the scout car's gunner to mow down: scenery, not enemies.

The game's own enemies can only be killed by the player, so the crowd is made of props: low-polygon copies of the
level's own Grunts, Jackals and Elites, built by the same functions that build the enemy pack (halo_enemies), with
fewer sides to every tube and ball, posed, and painted in the scenery's paints (real colour, where the game's
enemies are tinted silhouettes under their shimmer). The pack itself is not touched: its builders are called here
with a stand-in for the pack's enemy object that only collects the shapes.

Each figure stands where the crowd is massed beside the car's path, clear of the lane and of every spot a real enemy
stands on or runs in from. The gunner swings the gun across them in bursts on the drums; tracer streams from the
muzzle to each in turn, and each is knocked down, or thrown up and apart, as its burst reaches it, and is gone
within half a second.
"""
from contextlib import contextmanager
from math import cos, radians, sin

import numpy as np

from .. import packkit
from ..modelkit import Node, Shape
from . import halo_enemies as E
from .halo_palette import SPEED

KINDS = {'grunt': (E.grunt, 'robot_1sh'), 'jackal': (E.jackal, 'robot_shield'), 'elite': (E.elite, 'robot_2sh')}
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


def _paint(p, material):
    return {'Orange': p.gold, 'Blue': p.navy, 'Teal': p.green, 'Fur': p.bone, 'Violet': p.navy, 'Steel': p.steel,
            'PlasmaGreen': p.glow, 'PlasmaBlue': p.blue, 'ShieldCyan': p.blue, 'StrapRed': p.ember}.get(material, p.glow)


def figure(node, p, kind, pose='aim', tank=None):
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
        shape = target.shape(_paint(p, material))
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
        put(tank if tank is not None and bone == 'Spine1' else node, material, triangles, side)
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
        put(node, 'ShieldCyan', disc.triangles)
    return node


def view_crowd(modkit=True):
    """Six figures in a row, for tools/model_view.py."""
    from .halo_palette import Palette
    p = Palette(True)
    root = Node('CrowdView')
    for index, (kind, pose) in enumerate((('grunt', 'aim'), ('grunt', 'panic'), ('grunt', 'both'), ('jackal', 'aim'), ('elite', 'aim'), ('grunt', 'stand'))):
        figure(root.child(f'CrowdView{index}', at=(index * 1.4 - 3.5, 0, 0)), p, kind, pose)
    return root


# ---------------------------------------------------------------- where the crowd stands, and when each one falls
LANE = 6.6                  # nobody of the crowd stands nearer the middle of the road than this
OUTER = 9.6                 # nor further out: the canyon's dressing and walls begin beyond it
CROWD = (('grunt', 'aim'), ('grunt', 'panic'), ('grunt', 'aim'), ('jackal', 'aim'), ('grunt', 'both'), ('grunt', 'aim'),
         ('elite', 'aim'), ('grunt', 'panic'), ('grunt', 'aim'), ('grunt', 'both'), ('jackal', 'aim'), ('grunt', 'aim'),
         ('grunt', 'panic'), ('elite', 'aim'), ('grunt', 'aim'), ('grunt', 'both'))


def crowd_spots(world, at, side, near=5.0, far=21.0, count=16):
    """Where the crowd of the car pass that is level with the player at `at` stands: [(x, z in the world, kind, pose)],
    nearest first. A loose block beside the car's path on its side, `near` to `far` metres ahead of where the player
    is at `at`, on spots no enemy stands on or runs in from (World.spots)."""
    found = []
    rows, step = 0, 1.1
    z = near
    while z <= far and len(found) < count:
        for k, x in enumerate((6.9, 8.0, 9.1) if rows % 2 == 0 else (7.45, 8.55, 9.5)):
            jitter = ((rows * 7 + k * 3) % 5 - 2) * .12
            spot = (side * (x + jitter * .5), at * SPEED + z + jitter)
            if LANE <= abs(spot[0]) <= OUTER and world.free(*spot, radius=1.15):
                found.append(spot)
        rows += 1
        z += step
    found = found[:count]
    return [(x, z, *CROWD[index % len(CROWD)]) for index, (x, z) in enumerate(found)]


def drum_hits(chart, start, end):
    """The kicks and snares of the half-time groove between two seconds: beats 1, 2, 3-and and 4 of each bar."""
    hits, bar = [], int(chart.beat_at(start) // 4) - 1
    while True:
        for beat in (0.0, 1.0, 2.5, 3.0):
            at = chart.time(bar * 4 + beat)
            if at > end:
                return hits
            if at >= start:
                hits.append(at)
        bar += 1


def schedule(crowd, hits, car_front, flight=.11, rounds=3, gap=.086):
    """When each figure of the crowd falls and how: [(seconds, 'shot' | 'run over', [(seconds a round leaves), ...])].

    The bursts are on the drum hits; each burst kills the next figures in order from the nearest, so the line of
    deaths travels away up the road with the tracer. Whoever the car would reach before its burst is run over.
    `car_front(z)` is the second the front of the car reaches z."""
    plan = []
    per = max(1, -(-len(crowd) // max(1, len(hits))))
    for index, (_, z, _, _) in enumerate(crowd):
        hit = hits[min(len(hits) - 1, index // per)]
        lag = (index % per) * gap * 1.6
        rounds_at = [hit + lag + k * gap * .5 for k in range(rounds)]
        dies = rounds_at[0] + flight
        reached = car_front(z) - .15
        if reached < dies:
            plan.append((reached, 'run over', []))
        else:
            plan.append((dies, 'shot', rounds_at))
    return plan
