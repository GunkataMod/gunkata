"""The architecture of Rebel Run that its enemies stand on and come out of: a pourstone block with a roof terrace and
the gateway into the spaceport street; the emplacements of the ice world's trench line; the folk's platforms and log
walkways in the forest moon's trees, the empire's landing platform, sentry blockhouse and the bunker's deck.

Each place has one function, called by `saga.world_of` before the place's own repeating dressing (saga_world), so
that the dressing gives way to it: it records the raised spots it carries (`world.foot`, so `saga_world.pads` puts
no platform there), the stretches where a trench line or a row of trees must not be laid (`world.bays`), and its
ground (`saga_world.reserve`, `world.dressed`). The models are in this module too; the `view_*` functions at the
foot are for tools/model_view.py.

Everything is derived from the chart (`world.chart.raised`, `world.spots`) and the set pieces' plan, not from fixed
positions: a raised enemy the chart moves takes its structure with it. A raised enemy no rule can carry falls back to
saga_world's pad. Conventions as saga_models: a structure beside the lane has its lane face on +x at x = 0 (placed on
the left as it is, on the right turned 180, which also turns its z); metres; y up.

What each is modelled on (the original trilogy, from memory of the films and their reference books):
- pourstone_block: the domed, rounded plaster buildings of Mos Eisley and Anchorhead: thick battered walls, flat
  roofs with low rounded parapets, arched doorways, slit windows, outside stairs, vent stacks.
- bastion, df9_tower, p_tower, berm: Echo Base's outer defences on Hoth: trench lines in the snow faced with
  sandbags, emplacements of packed snow and cut ice blocks, the DF.9 anti-infantry turret (a squat armoured drum
  with a sloped top and one heavy barrel), the dish-topped P-tower laser.
- ring_platform, log_walkway, gallery, hollow_trunk: the Ewok village: plank platforms ringing the giant trunks,
  thatched conical huts of bark, log and plank walkways lashed between trees with rope hand lines, rope ladders.
- landing_platform, blockhouse, imperial_walkway, bunker_deck: the Empire's installation on Endor: the grey raised
  landing platform on splayed legs by the shield bunker, its elevated walkway, the slab-sided bunker front.
"""
from math import atan2, cos, degrees, radians, sin

from ..modelkit import Node, euler
from . import saga_models as M
from .saga_palette import Palette, SPEED
from .saga_world import reserve

LEDGE = .4            # the feet stand this far in from a structure's lane edge
SIDE_X = 4.5          # a raised enemy with |x| at least this stands beside the lane; nearer, over it
BIKE_CLEAR = 7.2      # below 2.6 m nothing nearer the lane than this where the speeder bikes weave


# ================================================================ helpers
def _local(side, dz):
    """A world offset along the route as the model's own z: a model on the right is turned 180."""
    return dz if side < 0 else -dz


def _groups(items, gap, key=lambda r: r[2]):
    out = []
    for item in sorted(items, key=key):
        if out and key(item) - key(out[-1][-1]) <= gap:
            out[-1].append(item)
        else:
            out.append([item])
    return out


def _spots(world, side, near, far, z0, z1):
    """Floor spots (standing points and run starts, World.spots) on `side` between |x| near and far."""
    return [(x, z) for x, z in world.spots if near <= side * x <= far and z0 <= z <= z1]


def _openings(spots, face, z0, z1, deep_max, wide=2.2, stand=.9):
    """Doorways in a structure's lane face where floor spots fall inside its footprint: (local-to-centre z, width,
    depth from the face). Merged where they overlap."""
    cuts = []
    for x, z in sorted(spots, key=lambda s: s[1]):
        deep = min(deep_max, max(1.4, abs(x) + stand - face))
        if cuts and z - wide / 2 <= cuts[-1][1] + .2:
            a, b, d = cuts[-1]
            cuts[-1] = (a, max(b, z + wide / 2), max(d, deep))
        else:
            cuts.append((z - wide / 2, z + wide / 2, deep))
    middle = (z0 + z1) / 2
    return [(max(a, z0 + .4) - middle, min(b, z1 - .4) - middle, d) for a, b, d in cuts if b > z0 + .4 and a < z1 - .4]


def _keep(world, side, z0, z1, out=9.0, step=2.0):
    """Tell World.lined that this stretch of a side is filled."""
    z = z0
    while z <= z1:
        world.dressed.append((side * out, z))
        z += step


def _claim(world, side, near, far, z0, z1, bay=True):
    """A structure's ground: the dressing keeps off it, the repeating dressing gives way to it."""
    reserve(world, side * (near + far) / 2, (z0 + z1) / 2, (far - near) / 2, (z1 - z0) / 2)
    if bay:
        world.bays.append((side, z0, z1))
    _keep(world, side, z0, z1)
    world.works.append((side, near, far, z0, z1))


def _clear(world, side, near, far, z0, z1):
    """Nothing of saga_works already stands there."""
    return not any(s == side and a < far and near < b and c < z1 and z0 < d for s, a, b, c, d in world.works)


def _carry(world, enemies, name):
    for x, y, z in enemies:
        world.foot(x, y, z, name)


def _side_raised(world, z0, z1, side, high=None):
    return [r for r in world.chart.raised if z0 <= r[2] < z1 and side * r[0] >= SIDE_X and (high is None or abs(r[1] - high) < 1.0)]


def _over_raised(world, z0, z1):
    return [r for r in world.chart.raised if z0 <= r[2] < z1 and abs(r[0]) < SIDE_X]


def _bike_zones(what):
    """(side, z0, z1) stretches the speeder bikes weave through low beside the lane (saga_stage.bike_pass: 14 m
    behind at 13 m/s, four seconds)."""
    zones = []
    for at, side, *_ in list(what.get('bikes', ())) + list(what.get('patrols', ())):
        zones.append((side, at * SPEED - 20.0, at * SPEED + 36.0))
    return zones


def _in(zones, side, z0, z1):
    return any(s == side and a < z1 and z0 < b for s, a, b in zones)


def _sandbags(shape, x, y, z0, z1, along='z', step=1.05):
    """A row of sandbags along z (or x) from z0 to z1 at (x, y)."""
    n = max(1, int(abs(z1 - z0) / step))
    for k in range(n):
        c = z0 + (z1 - z0) * (k + .5) / n
        if along == 'z':
            shape.box((x, y + .14, c), (.55, .28, abs(z1 - z0) / n * .96), taper=(.8, .88))
        else:
            shape.box((c, y + .14, x), (abs(z1 - z0) / n * .96, .28, .55), taper=(.88, .8))


# ================================================================ 1. the desert: models
def pourstone_block(node, p, length=6.5, depth=4.4, high=4.0, openings=(), reaches=(), dome=1, seed=0):
    """A two-storey building of Anchorhead or Mos Eisley (lane face on +x at x = 0, centred on z = 0): thick pourstone
    walls with rounded corners, arched doorways at the ground where people come out (`openings`: (z0, z1, depth)),
    slit windows, a flat roof at `high` that is a terrace, a low rounded parapet on its outer edge only, a dome over
    its far outer corner, a vent stack, an outside stair up its back. `reaches`: (z, x) a balcony on corbels carried
    over the road at the roof's height from the face out to x, its near edge at z (the gateway's walk)."""
    a, dark, steel = node.shape(p.sandstone), node.shape(p.black), node.shape(p.steel)
    lo, hi = -length / 2, length / 2
    cuts = sorted((max(lo, z0), min(hi, z1), d) for z0, z1, d in openings)
    door, top = 2.5, high - .02

    def mass(z0, z1, x0, x1, y0=0.0, y1=top):
        if z1 - z0 > .02 and x1 - x0 > .02:
            a.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0))

    z = lo
    for z0, z1, d in cuts + [(hi, hi, 0)]:
        mass(z, z0, -depth, 0)                                                       # solid between doorways
        if z1 > z0:
            mass(z0, z1, -depth, 0, door, top)                                       # the lintel
            mass(z0, z1, -depth, -d)                                                 # what is behind the room
            if d < depth - .05:
                dark.box((-d + .03, door / 2, (z0 + z1) / 2), (.05, door, z1 - z0))  # the dark room inside
            w = z1 - z0
            for sign in (-1, 1):                                                     # the arch's shoulders
                zc = (z0 + z1) / 2 + sign * w / 2
                a.plate([(-.3, door - .9, zc), (-.3, door, zc), (-.3, door, zc - sign * w * .32)], .6)
            dark.box((-.05, door - .02, (z0 + z1) / 2), (.1, .04, w * .3))
        z = z1
    # Rounded corners: a softened edge down each end of the face and along its top (the pourstone look).
    for zc in (lo, hi):
        a.tube((-.25, 0, zc), (-.25, top, zc), .32, sides=6)
    a.tube((-.2, top - .15, lo), (-.2, top - .15, hi), .18, sides=6)
    a.box((-depth / 2, .25, 0), (depth + .5, .5, length + .4), taper=(.96, .98))     # the battered plinth
    # Slit windows on the upper storey, between the doorways.
    zs = [lo + 1.0 + 1.6 * k for k in range(int((length - 1.2) / 1.6) + 1)]
    for zw in zs:
        if all(not (z0 - .4 < zw < z1 + .4) for z0, z1, _ in cuts) and lo + .6 < zw < hi - .6:
            dark.box((.01, 3.1, zw), (.05, .7, .28))
    # The roof: the terrace is the mass's top; a rounded parapet on the outer edge, the dome over the far outer
    # corner, a vent stack and a small antenna; nothing on the lane edge.
    a.box((-depth + .25, top + .3, 0), (.5, .6, length), taper=(.6, .97))
    a.tube((-depth + .25, top + .6, lo), (-depth + .25, top + .6, hi), .12, sides=6)
    if dome:
        zd = dome * (hi - 1.7)
        a.dome((-depth + 1.6, top, zd), (1.5, 1.4, 1.5), sides=10, bands=3, sweep=90)
        dark.box((-depth + 1.6 + 1.45, top + .45, zd), (.12, .8, .5))               # its doorway onto the terrace
    zv = -(hi - 1.2) if dome else 0.0
    steel.tube((-depth + .9, top, zv), (-depth + .9, top + 1.4, zv), .22, .18, sides=6)
    steel.lathe((-depth + .9, top + 1.4, zv), (-depth + .9, top + 1.55, zv), ((0, .3), (1, .3)), sides=6)
    steel.tube((-depth + .5, top, zv + 1.0), (-depth + .5, top + 3.2, zv + 1.0), .04, sides=4)
    steel.box((-depth + .5, top + 2.8, zv + 1.0), (.04, .04, .9))
    node.shape(p.amber).box((.04, door + .25, cuts[0][0] - .5 if cuts else 0), (.04, .16, .3))
    # The stair up the back: steps along the outer wall, from the near end up to the roof.
    n = 9
    for k in range(n):
        zs0 = lo + .4 + k * (length - 1.2) / n
        a.box((-depth - .55, (k + .5) * high / n / 2, zs0 + .3), (1.1, (k + .5) * high / n, (length - 1.2) / n))
    # Balconies carried out over the road: a thin deck at the roof's height on two plaster ribs (quarter arches
    # from the face), nothing in front of the feet.
    for zr, reach in reaches:
        a.box((reach / 2, high - .1, zr + .8), (reach, .2, 1.6))
        for dz in (.25, 1.35):
            a.plate([(0, high - 2.0, zr + dz), (0, high - .2, zr + dz), (reach - .1, high - .2, zr + dz),
                     (reach - .1, high - .42, zr + dz), (reach * .55, high - .75, zr + dz), (reach * .2, high - 1.35, zr + dz)], .3)
        node.shape(p.amber).box((reach - .05, high - .26, zr + .8), (.04, .05, 1.2))


# ================================================================ 1. the desert: placing
def desert_works(world, what):
    """The desert and the spaceport street (0-54 s): a pourstone block with a roof terrace for each raised trooper
    beside the lane on the left (or the right where the ore-crawler does not pass), its balcony carried over the road
    for one nearer the lane; doorways in its face wherever somebody stands or starts a run at its foot."""
    _setup(world)
    where = what['where']
    z0, z1 = where['desert'][0], where['bay'][0] - 1.0
    path = what.get('crawler') or ()
    crawl = (path[0][1] - 16.0, path[-1][1] + 16.0) if path else (0.0, 0.0)
    for side in (-1, 1):
        beside = _side_raised(world, z0, z1, side)
        over = [r for r in _over_raised(world, z0, z1) if r[0] * side > 0]
        for group in _groups(beside + over, 8.0):
            lo = min(r[2] for r in group) - 1.8
            hi = max(r[2] for r in group) + 2.6
            if side > 0 and crawl[0] < hi and lo < crawl[1]:
                continue                                         # the crawler grinds along here with its ramp down
            if hi - lo < 6.0:
                hi = lo + 6.0
            near = [r for r in group if abs(r[0]) >= SIDE_X]
            face = min(abs(r[0]) for r in near) - LEDGE if near else 5.6
            depth = 4.4
            if not _clear(world, side, face - .5, face + depth + 1.6, lo, hi):
                continue
            middle = (lo + hi) / 2
            spots = _spots(world, side, face - .6, face + depth + .6, lo, hi)
            cuts = _openings(spots, face, lo, hi, depth + .1)
            cuts = [(_local(side, a), _local(side, b), d) if side < 0 else (_local(side, b), _local(side, a), d) for a, b, d in cuts]
            reaches = []
            for x, y, z in group:
                if abs(x) < SIDE_X:
                    reach = face - (abs(x) - LEDGE)
                    zl = _local(side, z - .3 - middle) if side < 0 else _local(side, z - .3 - middle) - 1.6
                    reaches.append((round(zl, 2), round(reach, 2)))
            name = world.model(f'SagaWorksBlock{len(world.works)}', pourstone_block, length=hi - lo, depth=depth,
                               openings=tuple(cuts), reaches=tuple(reaches), dome=1 if side < 0 else -1)
            world.side(name, side, face, middle)
            _claim(world, side, face, face + depth + 1.2, lo, hi)
            _carry(world, group, name)


# ================================================================ 2. the ice: models
def _ice_face(white, steel, x_top, x_foot, z0, z1, y0, y1, seed=0):
    """Courses of cut ice blocks on a battered face (the face leans from x_foot at y = 0 to x_top at the top)."""
    rows = max(1, int((y1 - y0) / .62))
    lean = degrees(atan2(x_foot - x_top, 4.0))
    for r in range(rows):
        y = y0 + (r + .5) * (y1 - y0) / rows
        x = x_foot + (x_top - x_foot) * y / 4.0
        z = z0 - .6 * ((r + seed) % 2)
        while z < z1 - .1:
            a, b = max(z, z0), min(z + 1.25, z1)
            if b - a > .12:
                white.box((0, 0, 0), (.08, (y1 - y0) / rows * .9, b - a - .06), rot=euler(z=lean), at=(x + .02, y, (a + b) / 2))
            z += 1.25


def df9_tower(node, p, at=(0, 0, 0), turn=0.0):
    """A DF.9 anti-infantry turret: a squat armoured drum on a base, sloped armour on top, one heavy barrel. Gun +x."""
    steel, white, dark = node.shape(p.steel), node.shape(p.white), node.shape(p.black)
    r = euler(y=turn)
    steel.lathe((0, 0, 0), (0, .5, 0), ((0, 1.15), (1, 1.05)), sides=10, rot=r, at=at)
    steel.lathe((0, .5, 0), (0, 2.5, 0), ((0, 1.0), (.8, .9), (1, .82)), sides=10, rot=r, at=at)
    steel.lathe((0, 2.5, 0), (0, 3.1, 0), ((0, .86), (1, .45)), sides=10, rot=r, at=at)
    white.lathe((0, 3.1, 0), (0, 3.16, 0), ((0, .46), (1, .4)), sides=10, rot=r, at=at)       # snow on its top
    steel.box((.75, 2.35, 0), (.8, .7, .9), taper=(.8, .8), rot=r, at=at)                    # the gun's mantlet
    steel.tube((1.1, 2.4, 0), (2.9, 2.5, 0), .13, .11, sides=6, rot=r, at=at)                # the barrel
    dark.box((.9, 1.75, 0), (.25, .14, .9), rot=r, at=at)                                   # the gunner's slit
    node.shape(p.amber).box((0, 3.2, 0), (.12, .12, .12), rot=r, at=at)
    for y in (.9, 1.6):
        dark.lathe((0, y, 0), (0, y + .05, 0), ((0, 1.01 - y * .05), (1, 1.01 - y * .05)), sides=10, rot=r, at=at)


def p_tower(node, p, at=(0, 0, 0), turn=0.0):
    """A dish-topped P-tower laser: a stem on a base and a big dish turned out over the lane with its emitter."""
    steel, white, blue = node.shape(p.steel), node.shape(p.white), node.shape(p.blue)
    r = euler(y=turn)
    steel.lathe((0, 0, 0), (0, .6, 0), ((0, .9), (1, .8)), sides=8, rot=r, at=at)
    steel.tube((0, .6, 0), (0, 2.0, 0), .35, .3, sides=8, rot=r, at=at)
    white.lathe((.0, 2.0, 0), (.9, 3.2, 0), ((0, .25), (.45, 1.2), (1, 1.55)), sides=12, rot=r, at=at)
    blue.tube((.3, 2.5, 0), (1.9, 3.3, 0), .12, .07, sides=6, rot=r, at=at)
    node.shape(p.cyan).box((.5, 1.4, 0), (.06, .2, .5), rot=r, at=at)


def bastion(node, p, length=6.5, deep=4.0, high=4.0, openings=(), gun='df9', seed=0):
    """An emplacement on the trench line (lane face on +x: x = 0 at the top, the foot splayed 0.6 m toward the lane):
    a mound of packed snow faced with courses of cut ice blocks, flat on top with snow, a DF.9 turret or a P-tower dish
    on its outer half, sandbags along its outer edge and ends (none on the lane edge), a timber ladder and a dark
    doorway in its back on the trench side. `openings`: (z0, z1, depth) dugouts through its face at the ground."""
    white, steel, dark, sand = node.shape(p.white), node.shape(p.steel), node.shape(p.black), node.shape(p.adobe)
    lo, hi = -length / 2, length / 2
    foot, top, door = .6, high - .1, 2.3
    cuts = sorted((max(lo + .3, a), min(hi - .3, b), d) for a, b, d in openings)

    def mass(z0, z1, x0, y0=0.0, y1=top):
        """A slice of the mound from its battered lane face back to its back face, between y0 and y1."""
        if z1 - z0 < .02:
            return
        f0 = x0 if x0 is not None else foot * (1 - y0 / high)
        f1 = x0 if x0 is not None else foot * (1 - y1 / high)
        back0, back1 = -deep - .5 * (1 - y0 / high), -deep - .5 * (1 - y1 / high)
        steel.hull([[(back0, y0, z0), (f0, y0, z0), (f0, y0, z1), (back0, y0, z1)],
                    [(back1, y1, z0), (f1, y1, z0), (f1, y1, z1), (back1, y1, z1)]])

    z = lo
    for z0, z1, d in cuts + [(hi, hi, 0)]:
        mass(z, z0, None)
        _ice_face(white, steel, 0.0, foot, z, z0, 0, top, seed)
        if z1 > z0:
            mass(z0, z1, None, door, top)
            _ice_face(white, steel, 0.0, foot, z0, z1, door, top, seed + 1)
            if d < deep:
                mass(z0, z1, -d, 0, door)
                dark.box((-d + .03, door / 2, (z0 + z1) / 2), (.05, door, z1 - z0))
            for zt in (z0 + .08, z1 - .08):                                          # the dugout's timber frame
                steel.box((foot * (1 - door / 2 / high) - .1, door / 2, zt), (.16, door, .12))
            steel.box((foot * .4, door + .06, (z0 + z1) / 2), (.2, .14, z1 - z0 + .1))
        z = z1
    # Ends: snow banked against them.
    for zc, sign in ((lo, -1), (hi, 1)):
        white.plate([(-deep - .45, .02, zc), (foot - .05, .02, zc), (-.05, top - .02, zc), (-deep + .05, top - .02, zc)], .1)
        for k in range(1, 6):
            y = k * top / 6
            steel.box((-deep / 2 + foot / 2 * (1 - y / high), y, zc + sign * .055), (deep + .4 - foot * y / high, .05, .02))
            for j in range(3):
                xj = -deep + .4 + (deep - .2) * (j + .5 * (k % 2)) / 3
                steel.box((xj, y - top / 12, zc + sign * .055), (.05, top / 6, .02))
        white.dome((-deep / 2, 0, zc), (deep / 2 + .6, 1.6, .9), sides=8, bands=2, sweep=90)
    white.box((-deep / 2 + .05, top + .05, 0), (deep + .1, .1, length - .1))            # snow on the top
    # Sandbags along the outer edge and the two ends, none on the lane edge.
    _sandbags(sand, -deep + .3, top + .1, lo + .3, hi - .3)
    _sandbags(sand, -deep + .3, top + .38, lo + .8, hi - .8)
    for zc in (lo + .3, hi - .3):
        _sandbags(sand, zc, top + .1, -deep + .6, -deep * .55, along='x')
    # The gun on the outer half.
    if gun == 'df9':
        df9_tower(node, p, at=(-deep + 1.5, top + .1, 0))
    elif gun == 'dish':
        p_tower(node, p, at=(-deep + 1.4, top + .1, 0))
    # The back: a ladder up out of the trench and a dark doorway into the mound.
    for zl in (hi - 1.6, hi - 1.0):
        steel.box((-deep - .58, high / 2, zl), (.1, high, .08))
    for k in range(7):
        steel.box((-deep - .58, .45 + k * .55, hi - 1.3), (.08, .06, .6))
    dark.box((-deep - .5, 1.0, lo + 1.6), (.1, 2.0, 1.1))
    node.shape(p.amber).box((-deep - .52, 2.2, lo + 1.6), (.06, .1, .3))


def berm(node, p, length=8.0):
    """A length of the trench line (as saga_models.trench, any length): a berm of snow faced with sandbags (lip at
    x = 0, face on +x), the dark cut behind it, timber props. Nothing over 1.2 m."""
    white, steel, dark, sand = node.shape(p.white), node.shape(p.steel), node.shape(p.black), node.shape(p.adobe)
    white.box((-.9, .35, 0), (1.8, .7, length), taper=(.6, .96))
    _sandbags(sand, -.55, .68, -length / 2 + .1, length / 2 - .1)
    _sandbags(sand, -.55, .94, -length / 2 + .6, length / 2 - .6, step=2.1)
    dark.box((-2.6, -.02, 0), (1.6, .06, length))
    for k in range(int(length / 3.6) + 1):
        steel.box((-1.85, .4, -length / 2 + .4 + k * 3.6), (.14, .8, .14))


def crates(node, p, variant=0):
    """Supply crates of the base snowed in beside the trench: two or three, under 1.2 m."""
    steel, white, dark = node.shape(p.steel), node.shape(p.white), node.shape(p.black)
    for k, (x, z, w, h, turn) in enumerate(((0, 0, 1.0, .8, 8), (.2, 1.1, .9, .7, -12), (-.1, .45, .8, .4, 20))[:2 + variant % 2]):
        y = .8 if k == 2 else 0
        steel.box((x, y + h / 2, z), (w, h, w * .9), rot=euler(y=turn))
        dark.box((x, y + h / 2, z), (w + .02, .06, w * .92), rot=euler(y=turn))
    white.dome((0, 0, .5), (1.1, .5, 1.3), sides=8, bands=2, sweep=90)


def revetment(node, p):
    """A snowspeeder parked in a horseshoe revetment of ice blocks and sandbags (face on +x, open to the lane)."""
    white, sand = node.shape(p.white), node.shape(p.adobe)
    for k in range(7):
        a = radians(90 + k * 30)
        white.box((2.6 * sin(a) - 1.5, .7, 2.6 * cos(a)), (1.4, 1.4, 1.2), rot=euler(y=degrees(a)))
        sand.box((2.6 * sin(a) - 1.5, 1.55, 2.6 * cos(a)), (1.2, .3, .9), rot=euler(y=degrees(a)), taper=(.8, .85))
    ship = node.child(node.name + 'Ship', at=(-1.4, .5, 0), rot=euler(y=30))
    M.snow_speeder(ship, p)


def fallen_df9(node, p):
    """A DF.9 turret blown off its base, lying on its side in the snow, black scorch round it."""
    tilt = node.child(node.name + 'Tilt', at=(0, 1.0, 0), rot=euler(z=-80, y=25))
    df9_tower(tilt, p, at=(0, -1.0, 0))
    node.shape(p.black).box((.8, .01, 0), (3.6, .02, 3.0), taper=(.6, .6))
    node.shape(p.white).dome((-.6, 0, -1.4), (1.2, .6, 1.0), sides=7, bands=2, sweep=90)


# ================================================================ 2. the ice: placing
def ice_works(world, what):
    """The trench line in front of the base (58-106 s): an emplacement of snow and ice blocks under every raised
    trooper beside the lane, close ones on a side grouped; the trench line runs into its flanks; the big walker's feet
    kept clear over its whole path; the base's outer works in the open stretches."""
    _setup(world)
    from . import saga_stage as S
    where = what['where']
    start, end = where['ice']
    path = what.get('walker') or ()
    # The walker's feet over its whole path go into World.spots, so no dressing stands where it treads; its
    # stretch of the route (both sides while it stands and comes in, the left out to 32 m as it walks off) is kept.
    keep_out = []
    if path:
        t = path[0][0]
        while t <= path[-1][0]:
            world.spots.extend(S.walker_feet(path, t))
            t += .4
        zw = path[1][2]
        keep_out.append((zw - 4.9, zw + 6.6))
    fallen = (world.chart.fallen[0] * SPEED + .5 - 12.0) if world.chart.fallen else end
    limit = min(fallen, where['generator'] - 16.0) if 'generator' in where else fallen
    built = []
    for side in (-1, 1):
        groups = _groups(_side_raised(world, start + 4, limit, side), 8.0)
        for index, group in enumerate(groups):
            lo = min(r[2] for r in group) - 2.6
            hi = max(r[2] for r in group) + 2.6
            if hi - lo < 6.5:
                lo, hi = (lo + hi) / 2 - 3.25, (lo + hi) / 2 + 3.25
            for a, b in keep_out:                                 # shorten it off the walker's stretch
                if lo < b and a < hi:
                    if all(r[2] > b + .6 for r in group):
                        lo = b
                    elif all(r[2] < a - .6 for r in group):
                        hi = a
                    else:
                        lo = None
                        break
            if lo is None or hi > limit + 2.6 or (side > 0 and start + 2 < hi and lo < start + 34):
                continue                                         # under the walker, past the fallen one, the hangar
            face = min(abs(r[0]) for r in group) - LEDGE
            deep = 4.0
            if not _clear(world, side, face - .7, face + deep + .6, lo, hi):
                continue
            middle = (lo + hi) / 2
            spots = _spots(world, side, face - .7, face + deep + 1.0, lo, hi)
            cuts = _openings(spots, face, lo, hi, deep + 1.0, wide=1.8)
            cuts = [(_local(side, a), _local(side, b)) [::(1 if side < 0 else -1)] + (d,) for a, b, d in cuts]
            gun = ('df9', 'dish')[(index + (side > 0)) % 2]
            name = world.model(f'SagaWorksBastion{len(world.works)}', bastion, length=hi - lo, deep=deep, openings=tuple(cuts),
                               gun=None, seed=index)
            world.side(name, side, face, middle)
            _claim(world, side, face - .6, face + deep + .6, lo, hi)
            _carry(world, group, name)
            built.append((side, lo, hi))
    _trench_ends(world, start, end, built)
    _outer_works(world, start, limit, keep_out)


def _trench_ends(world, start, end, built):
    """The trench loop (saga_world.ice) leaves out each eight-metre bay a bastion stands in: lay the trench line on up
    to the bastion's flanks, leaving a gap wherever somebody runs or stands at it."""
    from .saga_world import TRENCH
    for side, lo, hi in built:
        k0 = int((lo - start) // 8)
        k1 = int((hi - start - 1e-6) // 8)
        for a, b in ((start + 8 * k0, lo), (hi, start + 8 * (k1 + 1))):
            if any(s == side and x0 < b and a < x1 for s, x0, x1 in [(s, l, h) for s, l, h in built if (l, h) != (lo, hi)]):
                continue
            pieces, z = [], a
            runs = sorted(z for x, z in _spots(world, side, 2.0, 12.0, a - 1, b + 1))
            for zr in runs + [b + 1.2]:
                if zr - 1.2 - z > 1.0:
                    pieces.append((z, min(b, zr - 1.2)))
                z = max(z, zr + 1.2)
            for z0, z1 in pieces:
                if z1 - z0 > 1.0:
                    world.side(world.model(f'SagaWorksBerm{round(z1 - z0, 1)}', berm, length=round(z1 - z0, 1)), side, TRENCH, (z0 + z1) / 2)


def _outer_works(world, start, limit, keep_out):
    """Echo Base's outer works in the open stretches: crates snowed in on the lane side of the trench, a snowspeeder
    in its revetment and a toppled turret on the left, beyond them DF.9 towers on the snow."""
    stacks = [world.model(f'SagaWorksCrates{v}', crates, v) for v in range(2)]
    tower = world.model('SagaWorksDF9', lambda node, p: df9_tower(node, p))
    fallen = world.model('SagaWorksFallenDF9', fallen_df9)
    bay = world.model('SagaWorksRevetment', revetment)
    k = 0
    z = start + 6.0
    while z < limit:
        for side in (-1, 1):
            if any(a - 2 < z < b + 2 for a, b in keep_out) or not _clear(world, side, 0, 20, z - 3, z + 3):
                continue
            if side > 0 and z < start + 36:
                continue                                         # the hangar's cliff
            world.dress(stacks[(k + (side > 0)) % 2], side * 6.4, z + 1.5 * side, yaw=25 * k, radius=1.0)
            if (k + (side > 0)) % 2 == 0:
                world.dress(tower, side * 11.0, z + 3.0, yaw=0 if side < 0 else 180, radius=1.6)
        k += 1
        z += 9.0
    for z in (start + 20.0, start + 96.0):
        if z < limit and _clear(world, -1, 0, 20, z - 4, z + 4) and not any(a - 4 < z < b + 4 for a, b in keep_out):
            world.dress(bay, -11.6, z, yaw=0, radius=2.0)
    for z in (start + 32.0, limit - 6.0):
        if _clear(world, -1, 0, 20, z - 3, z + 3) and not any(a - 4 < z < b + 4 for a, b in keep_out):
            world.dress(fallen, -8.4, z, yaw=30, radius=1.4)


# ================================================================ 3. the forest moon: models
def _hut(node, p, x, z, high, r=.95, face=0.0):
    """A hut of the folk: a round wall of bark slabs, a tall cone of thatch, a dark doorway facing `face` degrees."""
    bark, thatch, dark = node.shape(p.bark), node.shape(p.gold), node.shape(p.black)
    bark.lathe((x, high, z), (x, high + 1.3, z), ((0, r), (1, r * .95)), sides=8)
    thatch.lathe((x, high + 1.2, z), (x, high + 3.0, z), ((0, r * 1.35), (.25, r * 1.0), (1, .05)), sides=8)
    a = radians(face)
    dark.box((x + r * .97 * cos(a), high + .55, z + r * .97 * sin(a)), (.12, 1.1, .55), rot=euler(y=-face))


def ring_platform(node, p, R=4.0, high=4.0, trunk=1.4):
    """A platform of the folk ringing a giant trunk (centred on the trunk; the lane on +x): a plank deck at `high`,
    log struts from the trunk under it, two thatched huts and a rope rail on its outer half (none on the lane
    side), a lantern by the trunk, a rope ladder down the trunk's outer side."""
    wood, bark, rope, dark = node.shape(p.adobe), node.shape(p.bark), node.shape(p.bark), node.shape(p.black)
    wood.lathe((0, high - .2, 0), (0, high, 0), ((0, R), (1, R)), sides=14)
    for k in range(7):                                             # plank joints on the deck
        a = radians(-90 + k * 30)
        dark.box(((R * .55) * cos(a), high + .005, (R * .55) * sin(a)), (R * .8, .01, .04), rot=euler(y=-degrees(a)))
    bark.lathe((0, high - .32, 0), (0, high - .2, 0), ((0, R - .05), (1, R - .1)), sides=14)
    for k in range(6):
        a = radians(30 + k * 60)
        bark.tube((trunk * 1.02 * cos(a), high - 2.4, trunk * 1.02 * sin(a)), ((R - .5) * cos(a), high - .25, (R - .5) * sin(a)), .13, sides=5)
    # The outer half: rail posts and a rope, two huts.
    posts = [radians(a) for a in range(110, 260, 25)]
    for a in posts:
        bark.tube(((R - .15) * cos(a), high, (R - .15) * sin(a)), ((R - .15) * cos(a), high + 1.05, (R - .15) * sin(a)), .06, sides=4)
    for a0, a1 in zip(posts, posts[1:]):
        rope.tube(((R - .15) * cos(a0), high + .95, (R - .15) * sin(a0)), ((R - .15) * cos(a1), high + .95, (R - .15) * sin(a1)), .025, sides=3)
    for a in (150, 215):
        ar = radians(a)
        hx, hz = (trunk + (R - trunk) * .55) * cos(ar), (trunk + (R - trunk) * .55) * sin(ar)
        _hut(node, p, hx, hz, high, r=min(.95, (R - trunk) * .38), face=a - 180 + 40)
    node.shape(p.amber).box((trunk * 1.05 * cos(radians(30)), high + .5, trunk * 1.05 * sin(radians(30))), (.18, .26, .18))
    for dz in (-.3, .3):                                           # the rope ladder down the outer side
        rope.tube((-trunk - .15, .1, dz), (-trunk - .15, high - .2, dz), .025, sides=3)
    for k in range(int(high / .45)):
        rope.box((-trunk - .15, .3 + k * .45, 0), (.04, .04, .6))


def log_walkway(node, p, x0=-8.0, x1=8.0, high=4.0, rail=True):
    """A walkway of the folk along x from x0 to x1 at `high` (its near edge at z = 0, 1.2 m deep): planks on two
    lashed logs, a rope hand line on posts along its far side only, lashings, hanger ropes up to the trees."""
    wood, bark, dark = node.shape(p.adobe), node.shape(p.bark), node.shape(p.black)
    span = x1 - x0
    wood.box(((x0 + x1) / 2, high - .08, .6), (span, .16, 1.2))
    for z in (.18, 1.02):
        bark.tube((x0, high - .27, z), (x1, high - .27, z), .14, sides=6)
    n = max(2, int(span / 1.4))
    for k in range(n + 1):
        x = x0 + span * k / n
        dark.box((x, high + .005, .6), (.05, .012, 1.2))
        if rail:
            bark.tube((x, high, 1.12), (x, high + 1.0, 1.12), .035, sides=4)
    if rail:
        bark.tube((x0, high + .95, 1.12), (x1, high + .95, 1.12), .025, sides=3)
    for x in (x0 + .4, x1 - .4):
        for z in (.1, 1.1):
            bark.tube((x, high, z), (x * 1.05, high + 6.0, z), .03, sides=3)


def gallery(node, p, length=12.0, deep=3.4, high=4.0, posts=(), spurs=(), huts=()):
    """A long platform of the folk beside the lane at `high` (lane edge on +x at x = 0, centred on z = 0), lashed to
    the trees behind it: a plank deck on log joists, posts at its back with knee braces, a rope rail along its back,
    huts behind it; `spurs`: (z, reach, wide) plank landings carried out over the road on log struts."""
    wood, bark, dark = node.shape(p.adobe), node.shape(p.bark), node.shape(p.black)
    wood.box((-deep / 2, high - .09, 0), (deep, .18, length))
    for x in (-.25, -deep + .25):
        bark.tube((x, high - .3, -length / 2), (x, high - .3, length / 2), .16, sides=6)
    n = max(2, int(length / 1.2))
    for k in range(n + 1):
        dark.box((-deep / 2, high + .005, -length / 2 + length * k / n), (deep, .012, .05))
    for z in posts:
        bark.tube((-deep + .3, 0, z), (-deep + .3, high + 1.1, z), .2, .17, sides=6)
        bark.tube((-deep + .3, high - 1.9, z), (-.5, high - .32, z), .1, sides=5)               # knee brace
    zs = sorted(posts)
    for z0, z1 in zip(zs, zs[1:]):
        bark.tube((-deep + .3, high + 1.0, z0), (-deep + .3, high + 1.0, z1), .03, sides=3)
    for z, reach, wide in spurs:
        wood.box((reach / 2, high - .08, z + wide / 2), (reach + .1, .16, wide))
        bark.tube((reach, high - .25, z + .1), (-.2, high - .25, z + .1), .12, sides=5)
        bark.tube((reach, high - .25, z + wide - .1), (-.2, high - .25, z + wide - .1), .12, sides=5)
        bark.tube((-.15, high - 1.35, z + wide / 2), (reach - .4, high - .3, z + wide / 2), .09, sides=5)       # its strut
        node.shape(p.amber).box((.05, high - .22, z + wide / 2), (.05, .06, .5))
    for z in huts:
        _hut(node, p, -deep - 1.1, z, high - .2, r=1.0, face=0)
        wood.lathe((-deep - 1.1, high - .2, z), (-deep - 1.1, high, z), ((0, 1.4), (1, 1.4)), sides=10)


def broken_trunk(node, p, R=1.6, high=4.0):
    """A giant tree snapped off (centred on the trunk, the lane on +x): flat where the folk have cut it level on the
    lane side, jagged splinters on its outer half, moss, buttress roots on its outer side."""
    bark, wood, moss, dark = node.shape(p.bark), node.shape(p.adobe), node.shape(p.green), node.shape(p.black)
    bark.lathe((0, 0, 0), (0, high - .05, 0), ((0, R * 1.08), (.3, R * 1.0), (1, R)), sides=10)
    wood.lathe((0, high - .05, 0), (0, high, 0), ((0, R * .98), (1, R * .92)), sides=10)
    dark.lathe((0, high, 0), (0, high + .005, 0), ((0, R * .5), (1, R * .5)), sides=10)          # the heart rings
    wood.lathe((0, high + .005, 0), (0, high + .01, 0), ((0, R * .3), (1, R * .3)), sides=8)
    for k, (a, tall, w) in enumerate(((150, 1.6, .7), (180, 1.1, .6), (205, 1.8, .55), (230, .9, .7), (125, .7, .5), (255, 1.2, .45))):
        ar = radians(a)
        bark.box(((R - .25) * cos(ar), high + tall / 2, (R - .25) * sin(ar)), (.35, tall, w), rot=euler(y=-a), taper=(.3, .2))
    for k in range(6):
        a = radians(k * 60 + 15)
        dark.box((R * .99 * cos(a), high * .5, R * .99 * sin(a)), (.08, high * .85, .1), rot=euler(y=-degrees(a)))
    moss.dome((-R * .6, high, R * .3), (.8, .3, .7), sides=6, bands=2, sweep=90)
    moss.dome((R * .7, .9, -R * .5), (.7, .9, .6), sides=6, bands=2, sweep=90)
    for a in (140, 200, 250):
        ar = radians(a)
        bark.plate([(R * .8 * cos(ar), 2.2, R * .8 * sin(ar)), ((R + 1.4) * cos(ar), 0, (R + 1.4) * sin(ar)), (R * .9 * cos(ar), 0, R * .9 * sin(ar))], .4)


def hollow_trunk(node, p, high=3.6):
    """The hollow foot of a dead giant tree (centred on the hollow, the lane on +x), open on the lane side: what the
    folk's paths and the troopers come out of. The hollow is clear from its middle out through the opening."""
    bark, moss, dark = node.shape(p.bark), node.shape(p.green), node.shape(p.black)
    r0, r1 = 1.15, 1.6
    for k in range(10):
        a = k * 36 + 18
        if abs(((a + 180) % 360) - 180) < 50:
            continue                                               # the opening, toward +x
        ar = radians(a)
        tall = high * (.75 + .25 * ((k * 7) % 3) / 2)
        bark.box(((r0 + r1) / 2 * cos(ar), tall / 2, (r0 + r1) / 2 * sin(ar)), (r1 - r0, tall, .98), rot=euler(y=-a), taper=(.8, .9))
    dark.lathe((0, .0, 0), (0, .02, 0), ((0, r0), (1, r0)), sides=10)
    dark.box((-r0 + .05, 1.2, 0), (.05, 2.4, 1.6))
    for a in (130, 230):
        ar = radians(a)
        bark.plate([(r1 * cos(ar), 1.6, r1 * sin(ar)), ((r1 + 1.2) * cos(ar), 0, (r1 + 1.2) * sin(ar)), (r1 * cos(ar), 0, r1 * sin(ar))], .35)
    moss.dome((-r1 + .2, high * .9, .4), (.6, .3, .6), sides=6, bands=2, sweep=90)


def landing_platform(node, p, length=12.0, wide=8.0, high=4.0):
    """The empire's landing platform (lane edge on +x at x = 0, centred on z = 0): a grey deck with cut corners at
    `high` on four splayed legs, girders under it, a ramp down from its outer side, lamps and a sensor mast on its
    outer edge, landing lights round its rim."""
    steel, dark, white = node.shape(p.steel), node.shape(p.black), node.shape(p.white)
    c = 1.8
    L = length / 2
    outline = [(0, -L + c), (0, L - c), (-c, L), (-wide + c, L), (-wide, L - c), (-wide, -L + c), (-wide + c, -L), (-c, -L)]
    steel.profile(outline, high - .22, high, axis='y')
    dark.profile([(x * .86 - wide * .07, z * .86) for x, z in outline], high, high + .01, axis='y')
    steel.profile([(x * .7 - wide * .15, z * .7) for x, z in outline], high + .01, high + .015, axis='y')
    for z in (-L * .55, 0, L * .55):                                                       # girders under it
        steel.box((-wide / 2, high - .45, z), (wide - .6, .45, .3))
    steel.box((-wide / 2, high - .45, 0), (.3, .45, length - 1.2))
    for x, z in ((-1.4, -L + 1.6), (-1.4, L - 1.6), (-wide + 1.4, -L + 1.6), (-wide + 1.4, L - 1.6)):
        out_x = -.9 if x > -wide / 2 else -wide - 1.0
        steel.tube((x, high - .5, z), (out_x + (x - out_x) * .35, 0, z * 1.18), .22, .3, sides=6)
        steel.box((out_x + (x - out_x) * .35, .15, z * 1.18), (.9, .3, .9))
    # The ramp from the outer side down to the ground.
    steel.plate([(-wide, high - .05, -1.3), (-wide, high - .05, 1.3), (-wide - 6.5, .05, 1.3), (-wide - 6.5, .05, -1.3)], .14)
    for z in (-1.3, 1.3):
        steel.tube((-wide - 6.5, .9, z), (-wide, high + .9, z), .04, sides=4)
    # Lamps and a sensor mast on the outer edge; landing lights round the rim (on its edge, not above it).
    for z in (-L + c + .4, L - c - .4):
        steel.tube((-wide + .3, high, z), (-wide + .3, high + 1.6, z), .06, sides=4)
        node.shape(p.amber).box((-wide + .3, high + 1.7, z), (.25, .2, .25))
    steel.tube((-wide + c, high, L - .6), (-wide + c, high + 5.0, L - .6), .07, sides=4)
    steel.box((-wide + c, high + 4.2, L - .6), (.08, .5, 1.4))
    node.shape(p.ember).box((-wide + c, high + 5.1, L - .6), (.15, .15, .15))
    for k in range(9):
        z = -L + c + (length - 2 * c) * k / 8
        node.shape(p.amber).box((.02, high - .12, z), (.04, .06, .3))
    white.box((-wide / 2, high + .02, 0), (.12, .005, length * .5))


def blockhouse(node, p, length=5.5, deep=3.6, high=4.0, openings=()):
    """A square sentry blockhouse of the empire (lane face on +x at x = 0): grey slab walls, a flat roof at `high`
    whose lane edge is a ledge, slit windows, a parapet at its back, a lamp and an antenna; open doorways in its lane
    face (`openings`: (z0, z1, depth), clear inside from the face back to `depth`), a shut door where there is none."""
    steel, dark = node.shape(p.steel), node.shape(p.black)
    lo, hi = -length / 2, length / 2
    door = 2.5
    cuts = sorted((max(lo + .3, a), min(hi - .3, b), d) for a, b, d in openings)
    z = lo
    for z0, z1, d in cuts + [(hi, hi, 0)]:
        if z0 - z > .02:
            steel.box((-deep / 2, high / 2, (z + z0) / 2), (deep, high, z0 - z))
        if z1 > z0:
            steel.box((-deep / 2, (door + high) / 2, (z0 + z1) / 2), (deep, high - door, z1 - z0))
            if d < deep:
                steel.box((-(d + deep) / 2, door / 2, (z0 + z1) / 2), (deep - d, door, z1 - z0))
                dark.box((-d + .03, door / 2, (z0 + z1) / 2), (.05, door, z1 - z0))
            steel.box((.05, door + .07, (z0 + z1) / 2), (.15, .14, z1 - z0 + .3))
            node.shape(p.ember).box((.13, door + .2, (z0 + z1) / 2), (.04, .08, .5))
        z = z1
    steel.box((-deep / 2, high - .1, 0), (deep + .2, .2, length + .2))
    steel.box((-deep + .2, high + .35, 0), (.4, .7, length))
    if not cuts:
        dark.box((.0, 1.1, 0), (.06, 2.2, 1.3))
        steel.box((.05, 2.3, 0), (.15, .14, 1.6))
    for z in (-length / 2 + .8, length / 2 - .8):
        dark.box((.0, 2.8, z), (.06, .22, .9))
    node.shape(p.ember).box((.03, 2.55, 0), (.04, .1, .6))
    steel.tube((-deep + .5, high, length / 2 - .5), (-deep + .5, high + 3.0, length / 2 - .5), .05, sides=4)
    steel.box((-deep + .5, high + 2.6, length / 2 - .5), (.06, .06, 1.0))


def imperial_walkway(node, p, x0=-6.0, x1=6.0, high=4.0):
    """An elevated walkway of the empire along x (its near edge at z = 0, 1.2 m deep): a grey deck, a truss under its
    far side, a rail along its far side only, lights under its near lip."""
    steel = node.shape(p.steel)
    span = x1 - x0
    steel.box(((x0 + x1) / 2, high - .1, .6), (span, .2, 1.2))
    steel.box(((x0 + x1) / 2, high - .5, 1.1), (span, .12, .12))
    n = max(2, int(span / 1.5))
    for k in range(n):
        xa, xb = x0 + span * k / n, x0 + span * (k + 1) / n
        steel.tube((xa, high - .2, 1.1), (xb, high - .5, 1.1), .04, sides=4)
        steel.tube((xa, high, 1.15), (xa, high + 1.0, 1.15), .03, sides=4)
    steel.tube((x0, high + 1.0, 1.15), (x1, high + 1.0, 1.15), .03, sides=4)
    for k in range(n):
        node.shape(p.amber).box((x0 + span * (k + .5) / n, high - .22, .03), (.3, .04, .04))


def bunker_deck(node, p, length=5.0, deep=4.4, high=4.0):
    """A sentry deck on the bunker's front (lane edge on +x at x = 0): a concrete slab at `high` carried on two piers
    at its back against the bunker, a parapet and lamps on its outer edge, a stair down at its far end."""
    steel, dark = node.shape(p.steel), node.shape(p.black)
    steel.box((-deep / 2, high - .12, 0), (deep, .24, length))
    for z in (-length / 2 + .5, length / 2 - .5):
        steel.box((-deep + .6, (high - .24) / 2, z), (1.2, high - .24, .7), taper=(.9, .9))
        steel.box((-deep + 1.6, high - .6, z), (2.2, .5, .3), taper=(1, .5))
    steel.box((-deep + .2, high + .4, 0), (.3, .8, length))
    for z in (-length / 2 + .4, length / 2 - .4):
        node.shape(p.amber).box((-deep + .2, high + .9, z), (.2, .2, .2))
    dark.box((-deep / 2, high + .005, 0), (deep - .4, .01, .06))
    node.shape(p.ember).box((.02, high - .2, 0), (.04, .06, length - .6))


# ================================================================ 3. the forest moon: placing
def _tree(world, side, x, z, variant=2):
    """A giant tree whose buttress roots stand either side of the lane direction, not at it."""
    yaw = (54 - 15 * variant) if side < 0 else (234 - 15 * variant)
    world.put(world.model(f'SagaTree{variant}', M.giant_tree, variant), x, z, yaw=yaw)


def _trunk_r(variant):
    return (1.6, 1.9, 1.4)[variant % 3]


def forest_works(world, what):
    """The forest moon (106 s to the end): the folk's ring platforms on the trunks beside the lane, their log
    walkways and landings over it, a long platform over the drummers, a snapped trunk in the battle; the empire's
    landing platform, its walkway and sentry blockhouse in the clearing, the bunker's deck; the hollow trunks the
    runners come out of."""
    _setup(world)
    chart = world.chart
    where = what['where']
    start, end = where['forest']
    bikes = _bike_zones(what)
    scout_at, crush = what.get('scout', (0.0, 0.0))
    battle = (scout_at * SPEED - 4, crush * SPEED + 30) if scout_at else (0.0, 0.0)
    walker_z = (scout_at * SPEED + 24.0 - 3.0, crush * SPEED + 11.0 + 10.0) if scout_at else (0.0, 0.0)
    glide = ()
    if what.get('gliders'):
        first = what['gliders'][0] - 3.0
        glide = (first * SPEED + 9.0 + 3.0 * (what['gliders'][0] - first) - 4.0,
                 first * SPEED + 9.0 + 3.0 * (what['gliders'][-1] - first) + 6.0)
    t77 = chart.time(chart.bar(77))
    drum_z = t77 * SPEED + 16.0
    drums = [(8.2, drum_z), (9.0, drum_z + 1.6), (8.4, drum_z + 3.4), (9.4, drum_z + 14.0), (8.6, drum_z + 15.8)]
    world.spots.extend(drums)
    boxes = [(1 if x > 0 else -1, z) for _, x, z in chart.door]
    bunker_z = where['bunker']
    blow_door = (bunker_z - 2.0, bunker_z + 3.6)                    # where the bunker's door is thrown on the blast
    clearing = where.get('clearing', (end, end))[0]

    def blocked(side, z0, z1, x_far=14.0):
        if side < 0 and battle[0] < z1 and z0 < battle[1] and (walker_z[0] < z1 and z0 < walker_z[1] or glide and glide[0] < z1 and z0 < glide[1]):
            return True
        if any(s == side and z - 4.5 < z1 and z0 < z + 4.5 for s, z in boxes):
            return True
        if side > 0 and bunker_z - 12 < z1 and z0 < bunker_z + 12:
            return True
        return not _clear(world, side, 0, x_far, z0, z1)

    rings = []                                                     # (side, x, z, R, high)

    def ring(side, z, high, edge, carried, name_hint):
        variant = 2 if _in(bikes, side, z - 6, z + 6) else (int(z) // 7) % 3
        R = 4.0
        cx = edge + R
        lo, hi = z - R + .6, z + R - .6
        if blocked(side, lo, hi):
            return None
        name = world.model(f'SagaWorksRing{round(R, 1)}h{round(high)}t{variant}', ring_platform, R=R, high=high,
                           trunk=_trunk_r(variant) * .97)
        world.put(name, side * cx, z, yaw=0 if side < 0 else 180)
        _tree(world, side, side * cx, z, variant)
        _claim(world, side, edge, cx + R, lo, hi)
        _carry(world, carried, name)
        rings.append((side, cx, z, R, high))
        return name

    # 1. The clearing: the empire's landing platform on the left, carrying the troopers beside the lane there; a
    #    sentry blockhouse on the right and an elevated walkway between them over the road.
    pillars = [float(row['time']) * SPEED + .5 for row in chart.beat_data() for o in row['obstacles'] if o['type'] == 'Sidestep']
    left = [r for r in _side_raised(world, clearing - 16, bunker_z - 14, -1)]
    pad_group = _groups(left, 10.0)[0] if left else []
    if pad_group:
        lo = min(r[2] for r in pad_group) - 2.0
        hi = max(r[2] for r in pad_group) + 2.0
        if hi - lo < 8.0:
            lo, hi = (lo + hi) / 2 - 4.0, (lo + hi) / 2 + 4.0
        # The battle's ground (the scout walker's fall and its margin) ends just short of the first trooper here: the
        # platform starts where it ends rather than giving way to it altogether.
        if lo < walker_z[1] < min(r[2] for r in pad_group) - 1.0 and hi - walker_z[1] >= 8.0:
            lo = walker_z[1] + .05
        edge = min(abs(r[0]) for r in pad_group) - LEDGE
        high = pad_group[0][1]
        if not blocked(-1, lo, hi, 20.0):
            name = world.model(f'SagaWorksLanding{round(hi - lo, 1)}', landing_platform, length=hi - lo, high=high)
            world.side(name, -1, edge, (lo + hi) / 2)
            _claim(world, -1, edge, edge + 15.0, lo - 1, hi + 1)
            _carry(world, pad_group, name)
            # The blockhouse on the right after the pillbox, carrying a trooper beside the lane there.
            right = [r for r in _side_raised(world, lo - 2, hi + 8, 1)]
            zb = max([z + 3.6 for s, z in boxes if s > 0 and lo - 6 < z < hi + 2] + [lo + 2.0])
            if right:
                zb = max(zb, min(r[2] for r in right) - 2.4)
            zb_hi = zb + 5.5
            carried = [r for r in right if zb + .3 <= r[2] <= zb_hi - .3]
            if carried:
                zb_hi = max(zb_hi, max(r[2] for r in carried) + 1.0)
            edge_r = min([abs(r[0]) for r in carried] + [6.0]) - LEDGE
            if _clear(world, 1, 0, 12, zb, zb_hi) and not any(s > 0 and z > zb - 3.5 and z < zb_hi + 3.5 for s, z in boxes):
                mid = (zb + zb_hi) / 2
                cuts = _openings(_spots(world, 1, edge_r - .6, edge_r + 4.2, zb, zb_hi), edge_r, zb, zb_hi, 3.7, wide=1.6)
                cuts = tuple((-b, -a, d) for a, b, d in cuts)
                bh = world.model(f'SagaWorksBlockhouse{len(world.works)}', blockhouse, length=zb_hi - zb, high=high, openings=cuts)
                world.side(bh, 1, edge_r, (zb + zb_hi) / 2)
                _claim(world, 1, edge_r, edge_r + 3.8, zb, zb_hi)
                _carry(world, carried, bh)
                # The walkway between them, where no pillar's young trunk rises through it.
                for zw in sorted((zb + .4 + k * .5 for k in range(int((min(hi, zb_hi) - zb - 1.6) / .5) + 1)), key=lambda q: abs(q - (zb + 1.0))):
                    if all(abs(zw + .6 - zp) > 1.4 for zp in pillars):
                        wk = world.model(f'SagaWorksImperialWalk{round(edge + edge_r, 1)}', imperial_walkway, x0=-edge, x1=edge_r)
                        world.put(wk, 0, zw)
                        break

    # 2. Walkways and landings over the lane for the troopers there.
    for group in _groups(_over_raised(world, start, end), 7.0):
        high = group[0][1]
        zs = [r[2] for r in group]
        lo, hi = min(zs) - 1.0, max(zs) + 2.0
        sides_open = [s for s in (-1, 1) if not blocked(s, lo - 3, hi + 3)]
        if len(sides_open) == 2 and len(group) <= 2:
            # Lashed between two trees, one each side, ringed at the walkway's height.
            zc = sum(zs) / len(zs)
            ok = True
            for side in (-1, 1):
                near = [r for r in rings if r[0] == side and abs(r[2] - zc) < r[3] + 1.0 and r[4] == high]
                if not near and ring(side, zc, high, BIKE_CLEAR - .6, [], 'anchor') is None:
                    ok = False
            if not ok:
                continue
            for x, y, z in group:
                side = 1 if x > 0 else -1
                behind = [r for r in world.chart.raised if z < r[2] <= z + 12.0 and abs(r[1] - y) < 1.0]
                if behind:
                    # Somebody else up high close behind: a deck right across would cross the eye line to them, so
                    # this one is a landing out from this side's ring that stops short of the middle.
                    x0, x1 = (-7.0, -.6) if side < 0 else (.6, 7.0)
                    name = world.model(f'SagaWorksLogLanding{"L" if side < 0 else "R"}', log_walkway, x0=x0, x1=x1, high=high)
                else:
                    name = world.model('SagaWorksLogWalk', log_walkway, x0=-7.0, x1=7.0, high=high)
                world.put(name, 0, z - .3)
                world.foot(x, y, z, name)
        # Otherwise a landing out from one side's structure: see the galleries and rings below.

    # 3. Beside the lane: a long platform of the folk where troopers stand close together on one side (carrying the
    #    landings over the lane on that side too), a ring platform round a trunk for one or two, a snapped trunk
    #    where the battle keeps the trees back.
    # Troopers high up (8 m): a ring platform of the folk at their height round a trunk beside the lane, whatever
    # stands below it (a long platform at 4 m is lashed to the same trunk).
    for side in (-1, 1):
        for group in _groups([r for r in _side_raised(world, start, end, side) if r[1] >= 6.0], 4.0):
            zc = sum(r[2] for r in group) / len(group)
            high = group[0][1]
            edge = min(abs(r[0]) for r in group) - LEDGE
            if blocked(side, zc - 3.4, zc + 3.4, 0.0) and not _clear(world, side, 0, 14, zc - 3.4, zc + 3.4):
                continue
            variant = 2 if _in(bikes, side, zc - 6, zc + 6) else 0
            name = world.model(f'SagaWorksRing4.0h{round(high)}t{variant}', ring_platform, R=4.0, high=high, trunk=_trunk_r(variant) * .97)
            world.put(name, side * (edge + 4.0), zc, yaw=0 if side < 0 else 180)
            _tree(world, side, side * (edge + 4.0), zc, variant)
            world.high_trees.append((side, edge + 4.0, zc))
            _keep(world, side, zc - 3, zc + 3)
            world.bays.append((side, zc - 3.4, zc + 3.4))
            _carry(world, group, name)
    for side in (-1, 1):
        beside = [r for r in _side_raised(world, start, end, side) if not world.carried(*r) and r[1] < 6.0]
        over = [r for r in _over_raised(world, start, end) if r[0] * side > 0 and not world.carried(*r)]
        for group in _groups(beside, 9.0):
            zs = [r[2] for r in group]
            high = group[0][1]
            edge = min(abs(r[0]) for r in group) - LEDGE
            if side > 0 and bunker_z - 12 < sum(zs) / len(zs) < bunker_z + 12:
                # The bunker's sentry deck, clear of where its door is thrown.
                late = [r for r in group if r[2] >= blow_door[1] + .3]
                if late:
                    lo2 = min(r[2] for r in late) - .3
                    hi2 = max(lo2 + 5.0, max(r[2] for r in late) + 2.0)
                    if _clear(world, side, 0, 12, lo2, hi2):
                        deck = world.model(f'SagaWorksBunkerDeck{round(hi2 - lo2, 1)}', bunker_deck, length=hi2 - lo2, deep=10.0 - edge + .4, high=high)
                        world.side(deck, side, edge, (lo2 + hi2) / 2)
                        _claim(world, side, edge, 10.4, lo2, hi2, bay=False)
                        _carry(world, late, deck)
                ok = [r for r in group if r[2] <= blow_door[0] - .3]
                if not ok:
                    continue
                hi = min(max(r[2] for r in ok) + 1.0, blow_door[0])
                lo = hi - max(5.0, hi - min(r[2] for r in ok) + 1.0)
                name = world.model(f'SagaWorksBunkerDeck{round(hi - lo, 1)}', bunker_deck, length=hi - lo, deep=10.0 - edge + .4, high=high)
                world.side(name, side, edge, (lo + hi) / 2)
                _claim(world, side, edge, 10.4, lo, hi, bay=False)
                _carry(world, ok, name)
                continue
            if len(group) >= 3 or max(zs) - min(zs) > 4.0:
                lo, hi = min(zs) - 2.5, max(zs) + 2.5
                mine = [r for r in over if lo - 3.0 < r[2] < hi + 3.0] + \
                       [r for r in _over_raised(world, start, end) if r[0] * side < 0 and lo + .4 < r[2] < hi - 1.2 and
                        blocked(-side, r[2] - 2, r[2] + 2) and not world.carried(*r)]
                lo = min([lo] + [r[2] - 1.0 for r in mine])
                hi = max([hi] + [r[2] + 2.0 for r in mine])
                if blocked(side, lo, hi, 12.0):
                    continue
                deep = 3.4
                posts = []
                middle = (lo + hi) / 2
                floor = _spots(world, side, edge - 1, edge + deep + 1.5, lo, hi)
                z = lo + .5
                while z < hi:
                    if all(abs(z - fz) > 1.1 for fx, fz in floor):
                        posts.append(_local(side, z - middle))
                        z += 4.0
                    else:
                        z += .5
                spurs = []
                for x, y, zz in mine:
                    reach = edge - (abs(x) - LEDGE)
                    zl = _local(side, zz - .3 - middle)
                    spurs.append((round(zl if side < 0 else zl - 1.3, 2), round(reach, 2), 1.3))
                trunks = [z for s, x, z in world.high_trees if s == side and lo - 4 < z < hi + 4]
                posts = [q for q in posts if all(abs(middle + _local(side, q) - z) > 2.4 for z in trunks)]
                huts = [_local(side, z - middle) for z in (lo + 2.5, hi - 2.5) if all(abs(z - fz) > 2 for fx, fz in floor)
                        and all(abs(z - t) > 4.5 for t in trunks)]
                name = world.model(f'SagaWorksGallery{len(world.works)}', gallery, length=hi - lo, deep=deep, high=high,
                                   posts=tuple(posts), spurs=tuple(spurs), huts=tuple(huts[:2]))
                world.side(name, side, edge, middle)
                _claim(world, side, edge, edge + deep + 2.5, lo, hi)
                for k, zt in enumerate((lo + 3.0, hi - 2.0)):
                    if world.free(side * (edge + deep + 3.4), zt, 2.2) and all(abs(zt - t) > 6 for t in trunks):
                        _tree(world, side, side * (edge + deep + 3.6), zt, k % 3)
                _carry(world, group + mine, name)
                continue
            zc = sum(zs) / len(zs)
            if side < 0 and battle[0] < zc < battle[1]:
                # The battle keeps the trees back: a snapped trunk, its top cut level by the folk.
                R = 1.6
                lo, hi = zc - R - 1.2, zc + R + .8
                if not _clear(world, side, 0, 12, lo, hi) or (walker_z[0] < hi and lo < walker_z[1]):
                    continue
                name = world.model('SagaWorksBrokenTrunk', broken_trunk, R=R, high=high)
                world.put(name, side * (edge + R), zc, yaw=0 if side < 0 else 180)
                _claim(world, side, edge, edge + 2 * R + 1.4, lo, hi)
                _carry(world, group, name)
                continue
            if ring(side, zc, high, edge, group, 'ring') is None:
                continue
            # A landing out over the lane from the ring for a trooper there whose far side is blocked.
            for x, y, z in over:
                if abs(z - zc) < 4.0 - .3 and blocked(-side, z - 2, z + 2) and not world.carried(x, y, z):
                    # Its root runs back onto the ring's deck: past the deck's rim where the walkway's nearer edge
                    # (towards the trunk) crosses it, with a lashing's overlap.
                    dz = max(0.0, abs(z - zc) - .3)
                    root = max(edge + 1.2, edge + 4.0 - (16.0 - min(dz, 3.9) ** 2) ** .5 + .45)
                    name = world.model(f'SagaWorksLanding{round(root - abs(x) + LEDGE, 1)}', log_walkway, x0=-root,
                                       x1=-(abs(x) - LEDGE), high=high, rail=False)
                    world.put(name, 0, z - .3, yaw=0 if side < 0 else 180) if side < 0 else world.put(name, 0, z + .9, yaw=180)
                    world.foot(x, y, z, name)
    _runner_sources(world, start, end, bikes, blocked)
    _backdrops(world)


def kiosk(node, p):
    """A rooftop stairhead of the desert's pourstone (the lane on +x): a small rounded block with a dark doorway onto
    the terrace, a little dome on it."""
    a, dark = node.shape(p.sandstone), node.shape(p.black)
    a.box((0, 1.1, 0), (1.3, 2.2, 1.5), taper=(.92, .92))
    a.dome((0, 2.2, 0), (.7, .55, .8), sides=8, bands=2, sweep=90)
    dark.box((.66, .95, 0), (.04, 1.9, .7))


def folk_hut(node, p):
    """A small hut of the folk on a platform or walkway (the lane on +x), its doorway toward the lane."""
    _hut(node, p, 0, 0, 0, r=.6, face=0)


def console(node, p):
    """An Imperial sensor console on a deck (the lane on +x): a grey cabinet, screens and lights on its lane side."""
    steel, dark = node.shape(p.steel), node.shape(p.black)
    steel.box((0, .8, 0), (1.1, 1.6, 1.1), taper=(.9, .9))
    steel.box((.1, 1.7, 0), (.9, .2, 1.2))
    dark.box((.53, 1.15, 0), (.04, .5, .8))
    node.shape(p.cyan).box((.55, 1.15, .2), (.02, .3, .3))
    node.shape(p.ember).box((.55, .5, -.3), (.02, .08, .08))


def _hides(world, bx, by, bz, own, half=.75, tall=2.6):
    """Whether a backdrop (a box about (bx, by, bz)) would stand in the eye line to any other enemy appearing behind
    it: lines from a player 9 to 13 m short of each enemy, upright or leaning 0.4 m, to its feet, middle and head."""
    for x, y, z in list(world.chart.raised):
        if (x, y, z) == own or not bz - 1.0 < z < bz + 16.0:
            continue
        for back in (9.0, 11.0, 13.0):
            for lean in (-.4, 0.0, .4):
                for up in (.3, 1.0, 1.7):
                    e, t = (lean, 1.6, z - back), (x, y + up, z)
                    for k in range(1, 40):
                        f = k / 40
                        px, py, pz = (e[i] + (t[i] - e[i]) * f for i in range(3))
                        if abs(px - bx) < half and abs(pz - bz) < half and by < py < by + tall:
                            return True
    return False


def _backdrops(world):
    """Something of the place rising just behind every trooper a structure carries, as on a ledge with a wall at its
    back: a stairhead on a pourstone roof, a turret on a bastion, a hut of the folk on a platform or walkway, a
    console on the empire's decks. They stand a little outside each trooper, away from the lane."""
    kinds = (('SagaWorksBlock', 'SagaWorksKiosk', kiosk, 1.25), ('SagaWorksBastion', None, None, 1.9),
             ('SagaWorksRing', 'SagaWorksFolkHut', folk_hut, 1.3), ('SagaWorksGallery', 'SagaWorksFolkHut', folk_hut, 1.3),
             ('SagaWorksLog', 'SagaWorksFolkHut', folk_hut, 1.6), ('SagaWorksLandingL', 'SagaWorksFolkHut', folk_hut, 1.6),
             ('SagaWorksBrokenTrunk', 'SagaWorksFolkHut', folk_hut, 1.3), ('SagaWorksLanding', 'SagaWorksConsole', console, 1.3),
             ('SagaWorksBlockhouse', 'SagaWorksConsole', console, 1.3), ('SagaWorksBunkerDeck', 'SagaWorksConsole', console, 1.3))
    guns = 0
    for x, y, z, name in world.footings:
        if not name.startswith('SagaWorks'):
            continue
        side = 1 if x > 0 else -1
        for prefix, model, fill, out in kinds:
            if name.startswith(prefix):
                break
        else:
            continue
        if abs(x) < SIDE_X and prefix in ('SagaWorksLanding', 'SagaWorksBlock'):
            model, fill, out = ('SagaWorksFolkHut', folk_hut, 1.6) if prefix == 'SagaWorksLanding' else ('SagaWorksKiosk', kiosk, 1.6)
        at, bz = x + side * out, z + (.3 if abs(x) < SIDE_X else 0.0)
        if _hides(world, at, y, bz, (x, y, z)):
            at, bz = x, z + 1.6                                  # behind it along the route instead
            if abs(x) < SIDE_X and _hides(world, at, y, bz, (x, y, z)):
                continue
            if abs(x) >= SIDE_X and (_hides(world, at, y, bz, (x, y, z)) or prefix in ('SagaWorksLog', 'SagaWorksLandingL')):
                continue
        if prefix == 'SagaWorksBastion':
            gun = (df9_tower, p_tower)[guns % 2]
            guns += 1
            key = world.model(f'SagaWorksGun{guns % 2}', lambda node, p, g=gun: g(node, p))
            world.put(key, at, bz, y=y, yaw=0 if side < 0 else 180)
            continue
        world.put(world.model(model, fill), at, bz, y=y, yaw=0 if side < 0 else 180)


def _runner_sources(world, start, end, bikes, blocked):
    """A hollow trunk at the start of every side-entry run across the forest floor that has nothing to come out of."""
    from .halo_places import World       # noqa: F401  (the run starts follow World.__init__'s rule)
    hollow = world.model('SagaWorksHollowTrunk', hollow_trunk)
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    for seconds, row in world.chart.rows.items():
        for target in row['targets']:
            if target['enemyType'] in ('Shield', 'FlyingBomb', 'Mounted Enemy'):
                continue
            col, level = (int(v) for v in target['placement'].split(','))
            if level or not col or target['enemySequence'].startswith(('BeatSpawn', '__RobotLand')):
                continue
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            side = 1 if col > 0 else -1
            x, z = col * 3 + offset[0] + side * 5.0, seconds * SPEED + reach[target['distance']] + offset[2]
            if not start + 4 < z < end - 10:
                continue
            if _in(bikes, side, z - 2, z + 2) and abs(x) < BIKE_CLEAR + 1.6:
                continue
            if blocked(side, z - 1.8, z + 1.8):
                continue
            others = [(a, b) for a, b in world.spots if abs(b - z) < 2.2 and abs(a - x) < 2.2 and not (abs(b - z) < .05 and side * (a - x) <= 0)]
            if others:
                continue
            world.put(hollow, x, z, yaw=0 if side < 0 else 180)
            _claim(world, side, abs(x) - 1.6, abs(x) + 2.8, z - 1.8, z + 1.8, bay=False)


def _setup(world):
    if not hasattr(world, 'works'):
        world.works = []                 # (side, |x| near, |x| far, z0, z1) of each structure placed here
        world.high_trees = []            # (side, |x|, z) of the trunks carrying platforms at 8 m


# ================================================================ views for tools/model_view.py
def _view(name, build, *args, **more):
    node = Node(name)
    build(node, Palette(True), *args, **more)
    return node


def view_pourstone_block():
    return _view('PourstoneBlock', pourstone_block, length=8.0, openings=((-1.2, 1.0, 1.6),), reaches=((-3.8, 3.0),))


def view_bastion():
    return _view('Bastion', bastion, length=7.0, openings=((.4, 2.2, 5.0),))


def view_bastion_dish():
    return _view('BastionDish', bastion, length=7.0, gun='dish')


def view_df9():
    return _view('DF9', df9_tower)


def view_outer_works():
    node = Node('OuterWorks')
    p = Palette(True)
    revetment(node.child('Rev', at=(0, 0, 0)), p)
    fallen_df9(node.child('Fallen', at=(3, 0, 6)), p)
    crates(node.child('Crates', at=(3, 0, -4)), p)
    return node


def view_ring_platform():
    node = _view('RingPlatform', ring_platform, R=4.0, trunk=1.36)
    M.giant_tree(node, Palette(True), 2)
    return node


def view_log_walkway():
    return _view('LogWalkway', log_walkway)


def view_gallery():
    return _view('Gallery', gallery, length=16.0, posts=(-7.5, -3.5, .5, 4.5), spurs=((-6.0, 3.0, 1.3), (2.0, 3.0, 1.3)), huts=(-5.0, 5.0))


def view_broken_trunk():
    return _view('BrokenTrunk', broken_trunk)


def view_hollow_trunk():
    return _view('HollowTrunk', hollow_trunk)


def view_landing_platform():
    return _view('LandingPlatform', landing_platform, length=11.0)


def view_blockhouse():
    return _view('Blockhouse', blockhouse)


def view_imperial_walkway():
    return _view('ImperialWalkway', imperial_walkway)


def view_bunker_deck():
    return _view('BunkerDeck', bunker_deck)
