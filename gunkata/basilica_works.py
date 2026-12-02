"""Scrap Basilica's built works: the walls, gatehouses, galleries and broken arches its enemies stand on.

The chart decides where the raised enemies stand; this module builds the architecture of the place under them
(docs/layout.md, "Raised enemies stand on architecture") and takes each enemy it carries off the perch list, so
no pole perch is added there. A cluster of raised spots becomes one structure:

- a spot at x +-6, 4 m up: a wall-walk on the tower or curtain wall behind it (a fire-step in the trench, a
  scaffold landing in the Mechanicus yards);
- a spot 8 m up: a gallery over the gate between two towers;
- spots at x +-3 (or 0), 4 m up, on both sides: a battlemented bridge over the lane; on one side only: the
  broken haunch of a fallen arch, its stump on that side's tower.

Every deck's lane edge stands half a metre in front of the figure and nothing solid stands in front of its feet;
the wall rises behind it. Towers stand at |x| >= 7.6 so the floor columns +-1 and +-2 run free beneath, and a
deck's underside is above 3.5 m. The guard runs get gateways: a pair of piers at |x| 1.9-2.5 with a pointed arch
over the lane where the guards start their run, so they charge out of a gate, not out of nothing.

`works(chart, modkit)` returns the models, their placements and notes; `claim(chart, decks)` moves the spots
the decks carry from `chart.perches` to `chart.on_scenery`. Optional parts (gateways, cover) are dropped where
they would hide an enemy in the second before its beat or stand in a runner's path.
"""
from math import acos, cos, floor, pi, sin, sqrt
from random import Random

from .modelkit import (BODY, FLAT_GOLD, GLOW, PAINT_BLACK, PAINT_GOLD, PAINT_GUNMETAL, PAINT_RED,
                       Node, Shape, prop)

SPEED = 3.0
EYE = 1.65
REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
POP = ('BeatSpawn', '__RobotLand')

TOWER_IN, TOWER_OUT = 7.6, 10.6      # tower faces, |x|
WALK_EDGE = 5.45                      # a wall-walk's lane edge, |x|: half a metre in front of a figure at x +-6
HAUNCH_EDGE = 2.45                    # a broken arch's end: half a metre in front of a figure at x +-3
DECK = .4                             # deck thickness
GATE_IN, GATE_OUT = 1.9, 2.5          # a guard gateway's piers, |x|

# Places along the route (seconds of the player's ride): the style of what is built there.
PLACES = (
    (0.0, 12.9, 'stone', 'gate'),       # the ash field's outer gatehouse
    (12.9, 40.1, 'trench', 'gate'),     # the trench: revetments with fire-steps
    (40.1, 64.1, 'stone', 'gate'),      # the curtain wall and the battery's gatehouse
    (64.1, 76.9, 'stone', 'ruin'),      # the slag walker's broken chantry
    (76.9, 89.7, 'forge', 'gate'),      # the winch yard: Sector Mechanicus scaffolds
    (89.7, 112.0, 'stone', 'front'),    # the basilica's west front and its rood screen
    (112.0, 137.7, 'stone', 'ruin'),    # the ruined east end of the nave
    (137.7, 188.8, 'forge', 'gate'),    # the foundry and the hangar
    (188.8, 224.0, 'stone', 'ruin'),    # the processional way, the breach, the sanctuary
    (224.0, 260.0, 'stone', 'drum'),    # the keep's barbican: drum towers
)

# Where moving set pieces pass: (z from, z to, sides). Side 0 is anything over the lane; -1/1 a tower on that side.
CLEAR = (
    (129.0, 146.0, (-1, 0, 1)),     # the Split Curtain crossing
    (196.0, 227.0, (0, 1)),         # the slag walker (right), its kicked plate and its sweeps over the lane
    (436.0, 447.0, (-1, 0, 1)),     # the crusher clamp
    (610.0, 640.0, (-1, 0, 1)),     # the breach: the Thunderhawk, the lintel, the doors, the Shattered Breach
    (680.0, 704.0, (-1, 0, 1)),     # the gate Warhound's legs and hull
    (744.0, 770.0, (-1, 0, 1)),     # the boarding yoke and the keep portal
)


# The four great crossings (gunkata/basilica_architecture.py): their portal piers are the towers there.
CROSSINGS = (45.8 * SPEED, 72.5 * SPEED, 210.2 * SPEED, 252.5 * SPEED)


def crossing(z, side):
    return any(abs(z - c) < 4.5 for c in CROSSINGS)


def _place(z):
    seconds = (z - 12.0) / SPEED
    for place in PLACES:
        if place[0] <= seconds < place[1]:
            return place
    return PLACES[-1]


def style_at(z):
    return _place(z)[2]


def variant_at(z):
    return _place(z)[3]


def cleared(z0, z1, side):
    return any(z0 < b and a < z1 and side in sides for a, b, sides in CLEAR)


# --------------------------------------------------------------------------
# The chart's enemies as positions and paths
# --------------------------------------------------------------------------
class Foe:
    def __init__(self, cue, kind, seq, x, y, z, appear):
        self.cue, self.kind, self.seq, self.x, self.y, self.z, self.appear = cue, kind, seq, x, y, z, appear
        pop = seq.startswith(POP)
        if kind == 'Mounted Enemy':
            self.path = (z - 30.0, z + 10.0)
        elif kind == 'FlyingBomb' or pop:
            self.path = (z, z)
        else:
            self.path = (z, z + 6.0)

    @property
    def shot(self):
        return self.kind not in ('Shield', 'FlyingBomb')

    def at(self, t):
        """Where it is at time t (a runner closes its last five metres over the second and a quarter)."""
        if self.path[1] == self.path[0] or self.kind == 'Mounted Enemy':
            return self.x, self.y, self.z
        f = min(1.0, max(0.0, (self.cue - t) / 1.25))
        return self.x, self.y, self.z + 5.0 * f


def foes(chart):
    out = []
    for seconds, row in chart.rows.items():
        for target, act in zip(row['targets'], row.get('acts', ())):
            col, level = (int(v) for v in target['placement'].split(','))
            off = [float(v) for v in target['enemyOffset'].split(',')]
            x, y = col * 3.0 + off[0], level * 4.0 + off[1]
            z = seconds * SPEED + REACH[target['distance']] + off[2]
            out.append(Foe(act[0], target['enemyType'], target['enemySequence'], x, y, z, seconds))
    return out


def obstacles(chart):
    """(z, x, kind) of every obstacle, at its shell's place."""
    out = []
    for seconds, row in chart.rows.items():
        z = seconds * SPEED + .5
        for o in row['obstacles']:
            x = {'Left': -.375, 'Right': .375, 'FarLeft': -.6, 'FarRight': .6, 'EvenMoreLeft': -.7,
                 'EvenMoreRight': .7}.get(o['placement'], 0.0)
            out.append((z, x, o['type']))
        for o in row.get('dynamic', ()):
            out.append((z, float(o['localOffset'].split(',')[0]), o['type']))
    return out


# --------------------------------------------------------------------------
# Boxes: what each part occupies, for the sight-line and path tests
# --------------------------------------------------------------------------
def _ray_hits(box, a, b):
    (x0, y0, z0), (x1, y1, z1) = box
    t0, t1 = 0.0, 1.0
    for k, lo, hi in ((0, x0, x1), (1, y0, y1), (2, z0, z1)):
        d = b[k] - a[k]
        if abs(d) < 1e-9:
            if not lo <= a[k] <= hi:
                return False
            continue
        u, v = (lo - a[k]) / d, (hi - a[k]) / d
        if u > v:
            u, v = v, u
        t0, t1 = max(t0, u), min(t1, v)
        if t0 > t1:
            return False
    return t1 > .02 and t0 < .97


def blocks_view(boxes, foes_, shrink=-.1):
    """The foes a set of boxes would hide at their beat or half a second before (knee, chest and head)."""
    hidden = []
    if not boxes:
        return hidden
    zmin, zmax = min(b[0][2] for b in boxes) - .5, max(b[1][2] for b in boxes) + .5
    for foe in foes_:
        if not foe.shot or foe.z + 6 < zmin or foe.appear * SPEED > zmax or foe.z - zmin > 60:
            continue
        for t in (foe.appear, foe.appear + .5, foe.cue):
            x, y, z = foe.at(t)
            if z - t * SPEED < 1.0:
                continue
            for h, eye in ((h, (ex, EYE, t * SPEED)) for h in (1.04, 1.64) for ex in (-.032, .032)):
                target = (x, y + h, z)
                if any(_ray_hits(((b[0][0] + shrink, b[0][1] + shrink, b[0][2] + shrink),
                                  (b[1][0] - shrink, b[1][1] - shrink, b[1][2] - shrink)), eye, target)
                       for b in boxes):
                    hidden.append(foe)
                    break
            else:
                continue
            break
    return hidden


def in_path(boxes, foes_, margin=.15):
    """The floor foes whose run passes through one of the boxes."""
    found = []
    if not boxes:
        return found
    zmin, zmax = min(b[0][2] for b in boxes) - 1, max(b[1][2] for b in boxes) + 1
    for foe in foes_:
        if foe.y > .5 or foe.kind == 'FlyingBomb' or foe.path[1] < zmin - 30 or foe.path[0] > zmax + 1:
            continue
        width = .45 if foe.kind == 'Mounted Enemy' else .3
        z0, z1 = foe.path
        for (bx0, by0, bz0), (bx1, by1, bz1) in boxes:
            if by0 > 2.3:
                continue
            if bx0 - margin - width < foe.x < bx1 + margin + width and bz0 - margin < z1 and z0 < bz1 + margin:
                found.append(foe)
                break
    return found


# --------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------
class Kit:
    """The materials of one style, for the patched game (paints) or the stock game (prop and glow)."""

    def __init__(self, modkit, style, variant='gate'):
        self.modkit, self.style, self.variant = modkit, style, variant
        if modkit:
            self.stone = BODY
            self.steel = PAINT_GUNMETAL
            self.gold = PAINT_GOLD
            self.icon = FLAT_GOLD
            self.dark = PAINT_BLACK
            # Sandbags take the place's own stone tint: bone paint read white in the headset, beside the enemies
            # that rise from behind them.
            self.bone = BODY
            self.cloth = PAINT_RED
            self.lip = FLAT_GOLD
        else:
            self.stone = self.steel = self.dark = self.bone = self.cloth = BODY
            self.gold = BODY
            self.icon = self.lip = GLOW


# --------------------------------------------------------------------------
# Gothic shapes
# --------------------------------------------------------------------------
def pointed(half, spring, rise, steps=7):
    """Points of a pointed (two-centred) arch's intrados from the left springing to the right one."""
    tall = max(half * 1.21, rise)
    centre = (tall * tall - half * half) / (2 * half)
    radius = centre + half
    top = acos(centre / radius)
    left = [(-(radius * cos(top * i / steps) - centre), spring + radius * sin(top * i / steps) * rise / tall)
            for i in range(steps + 1)]
    right = [(-x, y) for x, y in reversed(left[:-1])]
    return left + right


def spandrel(shape, half, spring, rise, top, near, far, x=0.0):
    """The wall of an arched opening: from the springings up to `top`, with the pointed arch cut out of it."""
    arch = pointed(half, spring, rise)
    mid = len(arch) // 2
    # Each half as a simple polygon: the arc from the springing to the crown, then up to the top and back.
    for outline in (arch[:mid + 1] + [(0.0, top), (-half, top)], arch[mid:] + [(half, top), (0.0, top)]):
        shape.profile([(px + x, py) for px, py in outline], near, far, axis='z')


def merlons(shape, x0, x1, y, z0, z1, *, axis='x', gaps=(), height=1.1, size=1.0):
    """Battlements along x (or z) from x0 to x1 at height y, leaving crenels at `gaps` (1.8 m wide)."""
    length = x1 - x0
    count = max(1, int(length / (size * 2)))
    pitch = length / count
    for i in range(count):
        a = x0 + i * pitch + pitch * .25
        b = a + pitch * .5
        if any(a - .9 < g < b + .9 for g in gaps):
            continue
        if axis == 'x':
            shape.box(((a + b) / 2, y + height / 2, (z0 + z1) / 2), (b - a, height, z1 - z0))
        else:
            shape.box(((z0 + z1) / 2, y + height / 2, (a + b) / 2), (z1 - z0, height, b - a))


# --------------------------------------------------------------------------
# One structure
# --------------------------------------------------------------------------
class Structure:
    """A node in local coordinates about (0, 0, zc), with the boxes it occupies and the decks it offers."""

    def __init__(self, name, zc, kit):
        self.root, self.zc, self.kit = Node(name), zc, kit
        self.boxes, self.decks = [], []

    def shape(self, material):
        return self.root.shape(material)

    def mark(self):
        return (len(self.boxes), len(self.decks), {m: len(sh.triangles) for m, sh in self.root.shapes.items()})

    def rollback(self, mark):
        boxes, decks, tris = mark
        del self.boxes[boxes:], self.decks[decks:]
        for material, shape in list(self.root.shapes.items()):
            del shape.triangles[tris.get(material, 0):]

    def hides(self, mark, enemies, carried):
        """The enemies (other than those in `carried`) the parts added since `mark` would hide."""
        new = self.boxes[mark[0]:]
        others = [f for f in enemies if not any(abs(f.x - p[0]) < .1 and abs(f.y - p[1]) < .1 and abs(f.z - p[2]) < .1
                                                for p in carried)]
        return blocks_view(new, others)

    def box(self, material, center, size, *, solid=True, **kw):
        self.shape(material).box(center, size, **kw)
        if solid:
            self.occupy(center, size)

    def occupy(self, center, size):
        (x, y, z), (a, b, c) = center, size
        self.boxes.append(((x - a / 2, y - b / 2, self.zc + z - c / 2), (x + a / 2, y + b / 2, self.zc + z + c / 2)))

    def deck(self, x0, x1, top, z0, z1):
        self.decks.append((min(x0, x1), max(x0, x1), top, self.zc + z0, self.zc + z1))


def _tower(s, side, z0, z1, height, seed):
    """A gatehouse tower at |x| 7.6-10.6: plinth, courses, battlements and a pinnacle; its lane face plain."""
    k, rng = s.kit, Random(seed)
    xc, w, d = side * (TOWER_IN + TOWER_OUT) / 2, TOWER_OUT - TOWER_IN, z1 - z0
    zc = (z0 + z1) / 2
    if k.style == 'forge':
        _scaffold(s, side, z0, z1, height, seed)
        return
    stone = k.stone
    if k.variant == 'drum':
        # A drum tower of the keep's barbican: round, with a ring of merlons and a conical cap.
        r = min(w, d) / 2 + .3
        s.shape(stone).tube((xc, 0, zc), (xc, height, zc), r + .25, r, sides=12)
        s.occupy((xc, height / 2, zc), (2 * r, height, 2 * r))
        s.shape(stone).tube((xc, height, zc), (xc, height + .35, zc), r + .35, sides=12)
        for i in range(8):
            a = i * pi / 4 + pi / 8
            s.box(stone, (xc + cos(a) * (r + .1), height + .85, zc + sin(a) * (r + .1)), (.6, .9, .6))
        s.shape(stone).tube((xc, height + .35, zc), (xc, height + 4.6, zc), r - .2, .05, sides=12)
        s.shape(k.cloth).profile(((0, 0), (1.6, -.25), (1.6, -1.1), (0, -1.0)), -.02, .02, axis='z',
                                 at=(xc, height + 4.4, zc))
        s.shape(stone).tube((xc, height + 3.0, zc), (xc, height + 5.6, zc), .05, sides=4)
        return
    ruin = k.variant == 'ruin'
    top = height * (.72 + .2 * rng.random()) if ruin and rng.random() < .6 else height
    s.box(stone, (xc, top / 2, zc), (w, top, d))
    s.box(stone, (xc, .4, zc), (w + .5, .8, d + .5))
    for y in (3.3, top - 1.4):
        s.box(stone, (xc - side * .1, y, zc), (w + .3, .22, d + .3))
    # Stepped buttresses on the outer face: the gothic silhouette from the lane.
    for zz in (z0 + .5, z1 - .5):
        s.box(stone, (side * (TOWER_OUT + .45), top * .3, zz), (.9, top * .6, .7))
        s.box(stone, (side * (TOWER_OUT + .25), top * .7, zz), (.5, top * .2, .6))
    if ruin and top < height:
        # A broken top: jagged stumps of the upper storey, and its stones fallen at the foot.
        for i in range(3):
            zz = z0 + (i + .5) * d / 3
            peak = top + .6 + 1.6 * rng.random()
            s.shape(stone).profile(((zz - d / 6, top), (zz + d / 6, top), (zz + d / 12, peak), (zz - d / 12, top + .4)),
                                   xc - w / 2, xc + w / 2, axis='x')
        for i in range(4):
            s.box(stone, (side * (TOWER_OUT + 1.2 + rng.random()), .3, z0 + rng.random() * d),
                  (.9, .6, .8), rot=None, solid=False)
        return
    # Battlements round the top: merlons on the lane face and the two ends.
    merlons(s.shape(stone), z0, z1, top, side * TOWER_IN - .25, side * TOWER_IN + .25, axis='z', height=1.0)
    s.occupy((xc, top + .5, zc), (w, 1.0, d))
    for zz in (z0 + .3, z1 - .3):
        s.box(stone, (xc, top + .5, zz), (w, 1.0, .6))
    # A pinnacle on the outer corner.
    px, pz = side * (TOWER_OUT - .5), z0 + .5 + rng.uniform(0, 1.0)
    s.shape(stone).tube((px, top, pz), (px, top + 3.2 + rng.uniform(0, 1.2), pz), .55, .05, sides=6)
    # A lancet window high on the lane face, dark, with a hood moulding.
    if top > 9:
        s.shape(k.dark).profile([(zz, yy) for zz, yy in ((-.35, 0), (.35, 0), (.35, 1.6), (0, 2.1), (-.35, 1.6))],
                                side * TOWER_IN - side * .03, side * TOWER_IN - side * .06, axis='x',
                                at=(0, top - 4.2, zc))


def _scaffold(s, side, z0, z1, height, seed):
    """A Sector Mechanicus scaffold tower: four stanchions, bracing, a clad back wall, hazard-striped bands."""
    k = s.kit
    x_in, x_out = side * TOWER_IN, side * TOWER_OUT
    steel = k.steel
    for x in (x_in + side * .2, x_out - side * .2):
        for z in (z0 + .2, z1 - .2):
            s.box(steel, (x, height / 2, z), (.4, height, .4))
    # Cladding on the outer half: the wall that rises behind whoever stands on the landing.
    xc = side * (TOWER_IN + 1.6 + (TOWER_OUT - TOWER_IN - 1.6) / 2)
    s.box(steel, (xc, height / 2 + .5, (z0 + z1) / 2), (TOWER_OUT - TOWER_IN - 1.6, height - 1.0, z1 - z0 - .4))
    # Diagonal bracing on the lane face between landings.
    shape = s.shape(steel)
    for y0, y1 in ((0, 3.6), (4.0, 7.6)):
        if y1 > height:
            break
        shape.tube((x_in + side * .2, y0 + .3, z0 + .2), (x_in + side * .2, y1 - .2, z1 - .2), .08, sides=4)
        shape.tube((x_in + side * .2, y0 + .3, z1 - .2), (x_in + side * .2, y1 - .2, z0 + .2), .08, sides=4)
    for y in range(4, int(height) + 1, 4):
        s.box(steel, ((x_in + x_out) / 2, y - .2, (z0 + z1) / 2), (abs(x_out - x_in), .3, z1 - z0))
    # A roof and a stack.
    s.box(steel, ((x_in + x_out) / 2, height + .15, (z0 + z1) / 2), (abs(x_out - x_in) + .4, .3, z1 - z0 + .4))
    sx = side * (TOWER_OUT - .8)
    shape.tube((sx, height, z1 - .9), (sx, height + 4.0, z1 - .9), .45, .38, sides=8)
    s.shape(k.lip).tube((sx, height + 4.0, z1 - .9), (sx, height + 4.15, z1 - .9), .42, sides=8)


def _walk(s, side, z0, z1, edge=WALK_EDGE):
    """A wall-walk (fire-step, landing) at 4 m on the lane face of the tower or wall, the edge lit and open."""
    k = s.kit
    x_edge, x_wall = side * edge, side * TOWER_IN
    xc, w = (x_edge + x_wall) / 2, abs(x_wall - x_edge)
    material = k.steel if k.style == 'forge' else k.stone
    s.box(material, (xc, 4.0 - DECK / 2, (z0 + z1) / 2), (w, DECK, z1 - z0))
    s.deck(x_edge, x_wall, 4.0, z0, z1)
    # Corbels against the wall, not under the feet.
    count = max(2, int((z1 - z0) / 1.7) + 1)
    for i in range(count):
        z = z0 + .25 + i * (z1 - z0 - .5) / (count - 1)
        # A stepped corbel: three courses, each standing further out from the wall.
        for step, (reach, y) in enumerate(((.5, 2.75), (1.0, 3.15), (1.5, 3.5))):
            s.box(material, (x_wall - side * reach / 2, y, z), (reach, .38, .45), solid=False)
    # The lit lip under the edge: thin, below the feet, so nothing stands in front of them.
    s.box(k.lip, (x_edge + side * .02, 3.72, (z0 + z1) / 2), (.05, .07, z1 - z0), solid=False)
    if k.style == 'forge':
        from .imperium import hazard
        yellow, black = hazard(-(z1 - z0) / 2, (z1 - z0) / 2, 3.62, 3.98, 0)
        rot = ((0, 0, -side), (0, 1, 0), (side, 0, 0))
        s.shape(k.lip).merge(yellow, rot, (x_edge - side * .01, 0, (z0 + z1) / 2))
        s.shape(k.dark).merge(black, rot, (x_edge - side * .01, 0, (z0 + z1) / 2))


def _doorway(s, side, z, y=4.0):
    """A dark pointed doorway in the wall behind a figure: where it stepped out from."""
    k = s.kit
    x = side * (TOWER_IN - .02)
    outline = ((-.6, 0), (.6, 0), (.6, 1.7), (0, 2.5), (-.6, 1.7))
    s.shape(k.dark).profile([(zz, yy) for zz, yy in outline], x, x - side * .04, axis='x', at=(0, y, z - s.zc))
    frame = ((-.85, 0), (.85, 0), (.85, 1.8), (0, 2.85), (-.85, 1.8))
    s.shape(k.stone if k.style != 'forge' else k.steel).profile(
        [(zz, yy) for zz, yy in frame], x + side * .0, x - side * .02, axis='x', at=(0, y, z - s.zc))


def _stepped_deck(s, material, top, thick, z0, z1, figs, x0=-TOWER_IN, x1=TOWER_IN):
    """A deck from x0 to x1 whose near edge steps to stand 0.8 m in front of each figure, no more: a spine
    2.1 m deep along the far side, and a tongue forward to each figure that stands nearer. A deck that ran
    the whole width at the nearest figure's edge would hide the feet of the figures behind it."""
    spine = max(z0, z1 - 2.1)
    s.box(material, ((x0 + x1) / 2, top - thick / 2, (spine + z1) / 2), (x1 - x0, thick, z1 - spine))
    s.deck(x0, x1, top, spine, z1)
    for x, z in figs:
        if z - .8 < spine - .05:
            a, b = max(x0, x - 1.1), min(x1, x + 1.1)
            s.box(material, ((a + b) / 2, top - thick / 2, (z - .8 + spine) / 2), (b - a, thick, spine - z + .8))
            s.deck(a, b, top, z - .8, spine)


def _gallery(s, z0, z1, gaps, *, aquila=True, figs=(), arch=True):
    """A gallery at 8 m over the gate between the towers: a pointed arch below, a crenellated screen behind."""
    k = s.kit
    zc, d = (z0 + z1) / 2, z1 - z0
    if k.style == 'forge':
        _gantry(s, 8.0, z0, z1, gaps, figs)
        return
    stone = k.stone
    _stepped_deck(s, stone, 8.0, DECK + .3, z0, z1, figs)
    # The arch on the far face, 0.7 m thick, springing at 3.2 m and rising to the deck's underside; the near face
    # is the deck's own edge, so nobody on a wall-walk under it is hidden by the arch.
    if arch:
        spandrel(s.shape(stone), TOWER_IN, 3.2, 4.0, 7.55, z1 - .7, z1)
        curve = pointed(TOWER_IN, 3.2, 4.0)
        for (xa, ya), (xb, yb) in zip(curve, curve[1:]):
            s.occupy(((xa + xb) / 2, (min(ya, yb) + 7.55) / 2, z1 - .35), (abs(xb - xa), 7.55 - min(ya, yb), .7))
        for side in (-1, 1):
            s.occupy((side * (TOWER_IN - .8), 5.2, z1 - .35), (1.6, 4.0, .7))
    else:
        # A flying gallery: the deck carried on deep corbels from the towers, open beneath.
        for side in (-1, 1):
            for step, reach in enumerate((.6, 1.2, 1.8)):
                s.box(stone, (side * (TOWER_IN - reach / 2), 6.6 + step * .35, z1 - .5), (reach, .36, .8))
    if k.variant == 'front':
        # The west front: a gable over the gallery with a rose window, its tracery in stone over dark glass.
        s.shape(stone).profile(((-TOWER_IN, 8.0), (TOWER_IN, 8.0), (TOWER_IN, 11.0), (0, 16.5), (-TOWER_IN, 11.0)),
                               z1 - .6, z1, axis='z')
        s.occupy((0, 10.5, z1 - .3), (2 * TOWER_IN, 5.0, .6))
        cy = 12.1
        s.shape(k.dark).tube((0, cy, z1 - .62), (0, cy, z1 - .64), 2.3, sides=16)
        for i in range(16):
            a0, a1 = i * pi / 8, (i + 1) * pi / 8
            s.shape(stone).profile(((2.3 * cos(a0), cy + 2.3 * sin(a0)), (2.75 * cos(a0), cy + 2.75 * sin(a0)),
                                    (2.75 * cos(a1), cy + 2.75 * sin(a1)), (2.3 * cos(a1), cy + 2.3 * sin(a1))),
                                   z1 - .9, z1 - .6, axis='z')
        for i in range(8):
            a = i * pi / 4
            s.shape(stone).tube((.3 * cos(a), cy + .3 * sin(a), z1 - .75), (2.3 * cos(a), cy + 2.3 * sin(a), z1 - .75),
                                .09, sides=4)
        s.shape(k.icon).tube((0, cy, z1 - .8), (0, cy, z1 - .7), .32, sides=8)
        for side in (-1, 1):
            s.shape(stone).tube((side * 6.4, 11.0, z1 - .3), (side * 6.4, 15.0, z1 - .3), .45, .05, sides=6)
        return
    if k.variant == 'ruin':
        # A broken screen: the wall stands to different heights between the figures, no eagle left on it.
        rng = Random(int(s.zc))
        x = -TOWER_IN
        while x < TOWER_IN - .2:
            w = min(1.2 + rng.random(), TOWER_IN - x)
            if not any(x - .9 < g < x + w + .9 for g in gaps):
                h = .6 + 1.8 * rng.random()
                s.shape(stone).profile(((x, 8.0), (x + w, 8.0), (x + w, 8.0 + h * .7), (x + w * .4, 8.0 + h)),
                                       z1 - .6, z1, axis='z')
            x += w
        return
    # The screen behind the figures: a wall with merlons between them and an eagle in its face.
    s.box(stone, (0, 8.0 + 1.0, z1 - .3), (2 * TOWER_IN, 2.0, .6))
    merlons(s.shape(stone), -TOWER_IN, TOWER_IN, 10.0, z1 - .6, z1, gaps=gaps, height=.9)
    if aquila:
        from .imperium import aquila as eagle
        eagle(s.shape(k.icon), at=(0, 9.35, z1 - .62), scale=3.2, depth=.05)


def _gantry(s, top, z0, z1, gaps, figs=()):
    """A crane gantry over the lane: two box girders, a grated deck, a hazard-striped face and a hook."""
    k = s.kit
    zc, d = (z0 + z1) / 2, z1 - z0
    _stepped_deck(s, k.steel, top, DECK, z0, z1, figs)
    z0 = max(z0, z1 - 2.1)
    zc, d = (z0 + z1) / 2, z1 - z0
    for zz in (z0 + .25, z1 - .25):
        s.box(k.steel, (0, top - DECK - .45, zz), (2 * TOWER_IN, .9, .5))
    from .imperium import hazard
    yellow, black = hazard(-TOWER_IN, TOWER_IN, top - DECK - .9, top - DECK, 0)
    s.shape(k.lip).merge(yellow, at=(0, 0, z0 - .01))
    s.shape(k.dark).merge(black, at=(0, 0, z0 - .01))
    # A railing of thin posts behind the figures (not in front), and a cab at one end.
    for x in range(-7, 8):
        if any(abs(x - g) < 1.0 for g in gaps):
            continue
        s.box(k.steel, (x, top + .55, z1 - .15), (.08, 1.1, .08), solid=False)
    s.box(k.steel, (0, top + 1.05, z1 - .15), (2 * TOWER_IN, .08, .08), solid=False)
    s.box(k.steel, (-5.8, top + 1.3, zc), (2.2, 2.6, d - .4))
    s.box(k.lip, (-5.8, top + 1.7, z0 + .19), (1.6, .5, .02), solid=False)


def _bridge(s, z0, z1, gaps, figs=()):
    """A battlemented bridge at 4 m over the lane between the towers: a low segmental arch below, merlons behind."""
    k = s.kit
    zc, d = (z0 + z1) / 2, z1 - z0
    if k.style == 'forge':
        _gantry(s, 4.0, z0, z1, gaps, figs)
        return
    stone = k.stone
    _stepped_deck(s, stone, 4.0, DECK, z0, z1, figs)
    z0 = max(z0, z1 - 2.1)
    zc, d = (z0 + z1) / 2, z1 - z0
    # The arch ring on both faces: a segment from 2.0 m at the towers to the deck's underside.
    half, sag = TOWER_IN, 1.55
    radius = (half * half + sag * sag) / (2 * sag)
    for near, far in ((z0, z0 + .5), (z1 - .5, z1)):
        points = [(x, 2.05 + sqrt(radius * radius - x * x) - (radius - sag)) for x in
                  [-half + i * 2 * half / 10 for i in range(11)]]
        for (xa, ya), (xb, yb) in zip(points, points[1:]):
            s.shape(stone).profile(((xa, ya), (xb, yb), (xb, 3.66), (xa, 3.66)), near, far, axis='z')
    for side in (-1, 1):
        s.occupy((side * (half - .4), 2.85, zc), (.8, 1.6, d))
    s.occupy((0, 3.5, zc), (2 * half, .2, d))
    merlons(s.shape(stone), -TOWER_IN, TOWER_IN, 4.0, z1 - .45, z1, gaps=gaps, height=1.0)
    s.box(stone, (0, 4.15, z1 - .22), (2 * TOWER_IN, .3, .45), solid=False)
    s.box(k.lip, (0, 3.72, z0 - .02), (2 * TOWER_IN - .4, .07, .04), solid=False)


def _haunch(s, side, z0, z1, seed, edge=HAUNCH_EDGE):
    """The broken haunch of a fallen arch: a deck at 4 m from the tower to a ragged end at |x| 2.45."""
    k, rng = s.kit, Random(seed)
    zc, d = (z0 + z1) / 2, z1 - z0
    x_end, x_wall = side * edge, side * TOWER_IN
    material = k.steel if k.style == 'forge' else k.stone
    s.box(material, ((x_end + x_wall) / 2, 4.0 - DECK / 2, zc), (abs(x_wall - x_end), DECK, d))
    s.deck(x_end, x_wall, 4.0, z0, z1)
    # The surviving quarter of the arch under it, from the tower at 2.3 m to the deck at the end.
    pts = [(x_wall + (x_end - x_wall) * f, 2.3 + 1.3 * sin(f * pi / 2)) for f in [i / 8 for i in range(9)]]
    for near, far in ((z0, z0 + .55), (z1 - .55, z1)):
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            s.shape(material).profile(((xa, ya), (xb, yb), (xb, 3.66), (xa, 3.66)), near, far, axis='z')
    s.occupy((x_wall - side * .4, 3.0, zc), (.8, 1.4, d))
    s.occupy((x_wall - side * 1.6, 3.3, zc), (2.4, .7, d))
    # The break: a few voussoirs hanging past the end, below the deck, and fallen blocks beside the lane.
    if k.style != 'forge':
        for i in range(3):
            y = 3.3 - i * .35
            s.box(material, (x_end - side * (.15 + .1 * i), y, zc + rng.uniform(-.6, .6)), (.5, .45, .6),
                  solid=False)
    # The far edge: a low battlement behind the figure.
    merlons(s.shape(material), min(x_end, x_wall), max(x_end, x_wall), 4.0, z1 - .4, z1,
            gaps=(side * 3.0,), height=.9)


# --------------------------------------------------------------------------
# The trench: revetments the length of the place
# --------------------------------------------------------------------------
def trench_wall(name, side, z0, z1, kit, steps, seed):
    """A plasteel-and-sandbag revetment at |x| 7.2 with timber fire-steps at 4 m and dugout mouths at its foot.

    `steps` are (z from, z to) of the fire-steps. Returns a Structure placed at z0."""
    s = Structure(name, z0, kit)
    rng = Random(seed)
    k = kit
    length = z1 - z0
    face = side * 7.2
    # The revetment: a wall of plasteel sheets between timber posts, 4.6 m high, an earth bank behind it.
    s.box(k.steel, (side * 8.2, 2.3, length / 2), (2.0, 4.6, length))
    s.box(k.stone, (side * 11.0, 2.0, length / 2), (3.6, 4.0, length), taper=(.55, 1), top_shift=(side * .8, 0))
    posts = int(length / 2.4)
    for i in range(posts + 1):
        z = i * length / posts
        s.box(k.stone, (face - side * .12, 2.4, z), (.24, 4.8, .24), solid=False)
    # Sandbag parapet along the top, its courses offset.
    for row in range(3):
        y = 4.6 + row * .36
        count = int(length / 1.1)
        for i in range(count):
            z = (i + .5 * (row % 2)) * length / count + rng.uniform(-.05, .05)
            if z > length - .3:
                continue
            s.shape(k.bone).box((side * (7.9 + .05 * row), y + .17, z), (.75, .34, 1.0), taper=(.8, .85))
    s.occupy((side * 7.9, 5.1, length / 2), (.8, 1.1, length))
    # Fire-steps: timber platforms cantilevered on brackets, their edge half a metre in front of the figure.
    for a, b, edge in steps:
        a, b = a - z0, b - z0
        s.box(k.stone, (side * (edge + 7.2) / 2, 4.0 - .15, (a + b) / 2), (7.2 - edge, .3, b - a))
        s.deck(side * edge, side * 7.2, 4.0, a, b)
        for z in (a + .3, b - .3):
            s.shape(k.stone).tube((face - side * .1, 2.6, z), (side * (edge + .3), 3.82, z), .09, sides=4)
        s.box(k.lip, (side * (edge + .02), 3.75, (a + b) / 2), (.05, .07, b - a), solid=False)
        # A ladder up to it, against the wall.
        lz = b + .4
        for x_off in (-.25, .25):
            s.box(k.stone, (face - side * .15, 2.0, lz + x_off), (.08, 4.0, .08), solid=False)
        for y in range(1, 4):
            s.box(k.stone, (face - side * .15, y, lz), (.06, .06, .5), solid=False)
    # Dugout mouths at the foot of the wall every 8 m: dark, framed in timber.
    z = 4.0
    while z < length - 2:
        if not any(a - z0 - 1.5 < z < b - z0 + 1.5 for a, b, _ in steps):
            s.shape(k.dark).box((face - side * .02, 1.0, z), (.04, 2.0, 1.4))
            s.box(k.stone, (face - side * .1, 2.1, z), (.2, .22, 2.0), solid=False)
            for dz in (-.8, .8):
                s.box(k.stone, (face - side * .1, 1.05, z + dz), (.2, 2.1, .2), solid=False)
        z += 8.0
    return s


# --------------------------------------------------------------------------
# Guard gateways
# --------------------------------------------------------------------------
def gateway(name, zc, kit, *, arch=True, seed=0):
    """Two piers at |x| 1.9-2.5 with a pointed arch over the lane: the guards' runs start in its mouth."""
    s = Structure(name, zc, kit)
    k = kit
    forge = k.style == 'forge'
    material = k.steel if forge else k.stone
    for side in (-1, 1):
        x = side * (GATE_IN + GATE_OUT) / 2
        s.box(material, (x, 2.3, 0), (GATE_OUT - GATE_IN, 4.6, 1.2))
        s.box(material, (x, .3, 0), (GATE_OUT - GATE_IN + .3, .6, 1.5), solid=False)
        s.box(material, (x, 4.7, 0), (GATE_OUT - GATE_IN + .25, .25, 1.4), solid=False)
        if forge:
            from .imperium import hazard
            yellow, black = hazard(-.3, .3, .2, 1.4, 0)
            s.shape(k.lip).merge(yellow, at=(x, 0, -.61))
            s.shape(k.dark).merge(black, at=(x, 0, -.61))
    if arch:
        half = GATE_OUT - .3
        arc = pointed(half, 4.8, 2.4, steps=5)
        shape = s.shape(material)
        for (xa, ya), (xb, yb) in zip(arc, arc[1:]):
            # Each voussoir a short block along the curve, its outer edge 0.45 m out.
            def out(px, py):
                cx, cy = 0.0, 4.8
                dx, dy = px - cx, py - cy
                n = sqrt(dx * dx + dy * dy) or 1
                return px + dx / n * .45, py + dy / n * .45
            shape.profile(((xa, ya), (xb, yb), out(xb, yb), out(xa, ya)), -.35, .35, axis='z')
        s.occupy((0, 6.2, 0), (2 * half, 1.0, .7))
        for side in (-1, 1):
            s.occupy((side * (half - .5), 5.3, 0), (1.0, 1.2, .7))
    return s


def _small_skull():
    from .imperium import skull
    bone, dark = Shape(), Shape()
    skull(bone, dark, scale=.5, depth=.04)
    return bone


# --------------------------------------------------------------------------
# Assembly
# --------------------------------------------------------------------------
def _clusters(spots, gap=4.0):
    groups = []
    for spot in sorted(spots, key=lambda p: p[2]):
        if groups and spot[2] - groups[-1][-1][2] < gap:
            groups[-1].append(spot)
        else:
            groups.append([spot])
    return groups


def build(chart, modkit=False):
    """Plan every structure for this chart. Returns (structures, notes)."""
    enemies = foes(chart)
    obstacles_ = obstacles(chart)
    pillars = [z for z, x, kind in obstacles_ if kind == 'Sidestep']
    structures, notes = [], []
    spots = [p for p in chart.perches if abs(p[1] - 4.0) < .3 or abs(p[1] - 8.0) < .3]
    index = 0
    trench_steps = {-1: [], 1: []}
    for group in _clusters(spots, 5.0):
        zs = [p[2] for p in group]
        z0, z1 = min(zs) - 1.25, max(zs) + 1.3
        zc = (z0 + z1) / 2
        style = style_at(zc)
        kit = Kit(modkit, style, variant_at(zc))
        sides_walk = {s: [p for p in group if abs(p[1] - 4) < .3 and p[0] * s >= 4.5] for s in (-1, 1)}
        high = [p for p in group if abs(p[1] - 8) < .3]
        low_in = [p for p in group if abs(p[1] - 4) < .3 and abs(p[0]) < 4.5]
        if style == 'trench' and not high and not low_in:
            for side, ps in sides_walk.items():
                for p in ps:
                    trench_steps[side].append((p[2] - 1.25, p[2] + 1.3, min(WALK_EDGE, abs(p[0]) - .55)))
            continue
        s = Structure(f'BasilicaWorks{index:02d}', zc, kit)
        index += 1
        towers = set()
        kept = []
        low_sides = {side: [p for p in low_in if p[0] * side > 1] for side in (-1, 1)}
        centre = [p for p in low_in if abs(p[0]) <= 1]
        span = lambda ps, before=1.25: (min(p[2] for p in ps) - before, max(p[2] for p in ps) + 1.3)

        def attempt(build_part, carried):
            """Add a part; take it away again if it would hide anyone it does not carry."""
            mark = s.mark()
            build_part()
            hidden = s.hides(mark, enemies, carried)
            if hidden:
                s.rollback(mark)
                kept.extend(carried)
                notes.append(f'{s.root.name}: a part for z {carried[0][2]:.1f} would hide the {hidden[0].kind} at '
                             f'{hidden[0].cue:.2f}s: left out')
                return False
            return True

        for low_in in _clusters(low_in, 5.0):
            low_sides = {side: [p for p in low_in if p[0] * side > 1] for side in (-1, 1)}
            centre = [p for p in low_in if abs(p[0]) <= 1]
            a, b = span(low_in, .9)
            over_pillar = any(a - .4 < z < b + .4 for z in pillars)
            both = (low_sides[-1] and low_sides[1]) or centre
            done = False
            if both and not over_pillar and not cleared(a, b, 0):
                done = attempt(lambda: _bridge(s, a - zc, b - zc, [p[0] for p in low_in],
                                               [(p[0], p[2] - zc) for p in low_in]), low_in)
                if done:
                    towers |= {-1, 1}
                else:
                    kept[:] = [p for p in kept if p not in low_in]
            if not done:
                for side, ps in low_sides.items():
                    if not ps:
                        continue
                    a2, b2 = span(ps, .9)
                    if cleared(a2, b2, side):
                        kept += ps
                        continue
                    if attempt(lambda: _haunch(s, side, a2 - zc, b2 - zc, index, min(abs(p[0]) for p in ps) - .55), ps):
                        towers.add(side)
                kept += centre
        for high in _clusters(high, 5.0):
            a, b = span(high, .8)
            if cleared(a, b, 0):
                kept += high
            else:
                for arch in (True, False):
                    if attempt(lambda: _gallery(s, a - zc, b - zc, [p[0] for p in high],
                                                figs=[(p[0], p[2] - zc) for p in high], arch=arch), high):
                        towers |= {-1, 1}
                        kept[:] = [p for p in kept if p not in high]
                        break
        for side, ps in sides_walk.items():
            if not ps:
                continue
            a, b = span(ps)
            if cleared(a, b, side):
                kept += ps
                continue

            def walk():
                _walk(s, side, a - zc, b - zc, min(WALK_EDGE, min(abs(p[0]) for p in ps) - .55))
                for p in ps:
                    _doorway(s, side, p[2])
            if attempt(walk, ps):
                towers.add(side)
        for p in kept:
            notes.append(f'z {p[2]:.1f} x {p[0]:+.0f} y {p[1]:.0f}: kept on a perch')
        for side in towers:
            if cleared(z0, z1, side) or crossing(zc, side):
                continue
            height = 11.5 if high else 9.0
            mark = s.mark()
            _tower(s, side, z0 - .6 - zc, z1 + .6 - zc, height + (index % 3) * .8, index * 7 + side)
            hidden = s.hides(mark, enemies, group)
            if hidden:
                notes.append(f'{s.root.name}: its tower on side {side} may hide the {hidden[0].kind} at {hidden[0].cue:.2f}s')
        if not s.decks:
            continue
        structures.append(s)
    # The trench's revetments: one wall a side over the whole trench, fire-steps where the figures stand.
    for side, steps in trench_steps.items():
        if steps:
            z_from = min(st[0] for st in steps) - 10.0
            z_to = max(st[1] for st in steps) + 6.0
            # In pieces of about 12 m, so each is culled with its own stretch of the route.
            count = max(1, round((z_to - z_from) / 12))
            for i in range(count):
                a = z_from + i * (z_to - z_from) / count
                b = z_from + (i + 1) * (z_to - z_from) / count
                mine = [(max(a, c), min(b, d), e) for c, d, e in sorted(steps) if c < b and a < d]
                structures.append(trench_wall(f'BasilicaTrench{"L" if side < 0 else "R"}{i}', side, a, b,
                                              Kit(modkit, 'trench'), mine, 31 + side + i))
    # Gateways for the guard runs: one wherever a guard starts its run with nothing built near.
    built = [b for s in structures for b in s.boxes]
    guards = sorted((f for f in enemies if f.kind == 'Shield'), key=lambda f: f.z)
    gates = []
    for guard in guards:
        start = guard.z + 5.0
        if any(abs(start - g) < 2.6 for g in gates):
            continue
        near = any(b[0][2] - 2 < start < b[1][2] + 2 and min(abs(b[0][0]), abs(b[1][0])) < 2.6 and b[0][1] < 2.5
                   for b in built)
        if near:
            continue
        zc = start + .4
        kit = Kit(modkit, style_at(zc))
        for arch in (True, False):
            g = gateway(f'BasilicaGate{len(gates):02d}', zc, kit, arch=arch, seed=len(gates))
            if any(abs(z - zc) < 1.4 for z in pillars):
                break
            if cleared(zc - 1, zc + 1, 0):
                break
            if in_path(g.boxes, enemies) or blocks_view(g.boxes, enemies):
                continue
            structures.append(g)
            gates.append(zc)
            break
    # Gate posts at the obstacles: a column each side of a pillar or bar, so the player dodges in a gateway.
    for z, x, kind in sorted(set(obstacles_)):
        if cleared(z - 1, z + 1, 0) or any(abs(z - g) < 2.0 for g in gates):
            continue
        g = Structure(f'BasilicaPosts{len(structures):02d}', z, Kit(modkit, style_at(z)))
        _column(g, -2.4, 0.0, Random(len(gates) % 3))
        _column(g, 2.4, 0.0, Random(len(gates) % 3 + 5))
        if not in_path(g.boxes, enemies) and not blocks_view(g.boxes, enemies):
            structures.append(g)
            gates.append(z)
    # Aisles: where nobody stands or runs near the lane's edge, an arcade at |x| 2.3 a side, pier and arch every
    # 3.2 m, so the player runs a narrow aisle of the nave instead of an open road (docs/layout.md, "Go narrow").
    built = [b for s_ in structures for b in s_.boxes]
    for side in (-1, 1):
        run = []
        z = 30.0
        last = max(f.z for f in enemies) + 10
        while z < last:
            kit = Kit(modkit, style_at(z), variant_at(z))
            g = Structure(f'BasilicaAisle{len(structures):02d}', z, kit)
            _aisle_bay(g, side)
            ok = (not cleared(z - 2, z + 2, 0) and not cleared(z - 2, z + 2, side)
                  and not any(b[0][2] - .5 < z + 1.6 and z - 1.6 < b[1][2] + .5 and b[0][0] < side * 2.3 < b[1][0]
                              for b in built)
                  and not any(abs(z - oz) < 1.2 for oz, ox, kind in obstacles_)
                  and not in_path(g.boxes, enemies) and not blocks_view(g.boxes, enemies))
            if ok:
                structures.append(g)
            z += 3.2
    # Arcades: piers at |x| 7.4 along the stretches with nothing built beside the lane.
    built = [b for s_ in structures for b in s_.boxes]
    for start, end in ARCADES:
        z = start * SPEED + 12.0
        while z < end * SPEED + 12.0:
            if not cleared(z - 1, z + 1, 0) and not any(
                    b[0][2] - 3 < z < b[1][2] + 3 and min(abs(b[0][0]), abs(b[1][0])) > 5 for b in built):
                g = Structure(f'BasilicaPier{len(structures):02d}', z, Kit(modkit, style_at(z)))
                for side in (-1, 1):
                    mark = g.mark()
                    _pier(g, side * 7.4, Random(int(z / 7) % 3 + side))
                    if in_path(g.boxes[mark[0]:], enemies) or blocks_view(g.boxes[mark[0]:], enemies):
                        g.rollback(mark)
                if g.boxes:
                    structures.append(g)
            z += 7.0
    structures += _breastworks(structures, enemies, obstacles_, modkit)
    return structures, notes


def _breastwork(s, side):
    """A low breastwork a defender rises behind or runs out from: broken masonry with a coping (sandbags in
    the trench, a striped plasteel barrier in the forges), 1.8 m along x, 1.2 m high, 0.8 m deep."""
    k = s.kit
    if k.style == 'trench':
        for row in range(4):
            for i in range(2):
                s.shape(k.bone).box((side * (-.45 + .9 * i + .22 * (row % 2) - .11), .15 + row * .3, 0),
                                    (.85, .3, .75), taper=(.8, .85))
        s.occupy((0, .6, 0), (1.8, 1.2, .8))
        return
    if k.style == 'forge':
        s.box(k.steel, (0, .6, 0), (1.8, 1.2, .5))
        s.box(k.steel, (0, .08, 0), (1.9, .16, .8), solid=False)
        from .imperium import hazard
        yellow, black = hazard(-.85, .85, .7, 1.1, 0)
        s.shape(k.lip).merge(yellow, at=(0, 0, -.26))
        s.shape(k.dark).merge(black, at=(0, 0, -.26))
        s.occupy((0, .6, 0), (1.8, 1.2, .8))
        return
    # A fallen stretch of parapet: a wall with a coping, a merlon on its outer end, a block broken off.
    s.box(k.stone, (0, .55, 0), (1.8, 1.1, .8))
    s.box(k.stone, (0, 1.15, 0), (1.95, .14, .9), solid=False)
    s.box(k.stone, (side * .6, 1.55, 0), (.55, .7, .7))
    s.box(k.stone, (-side * 1.1, .22, .2), (.5, .44, .55), solid=False)


def _breastworks(structures, enemies, obstacles_, modkit):
    """Where a floor enemy beside the lane appears with nothing built within 2 m (out of nothing), a breastwork:
    just behind a pop-in, so it rises from cover, or beside a runner's first steps, so it runs out from cover.
    Each is dropped if it would hide anyone or stand in a run."""
    built = [b for s in structures for b in s.boxes]
    found, placed = [], []

    def near(px, pz, boxes, reach=2.2):
        for (x0, y0, z0), (x1, y1, z1) in boxes:
            # What check_staging counts: a body at least 1 m2 in plan that rises 1 m above the floor.
            if y1 < 1.0 or y0 > 3.0 or (x1 - x0) * (z1 - z0) < 1.0:
                continue
            dx = max(x0 - px, 0.0, px - x1)
            dz = max(z0 - pz, 0.0, pz - z1)
            if dx * dx + dz * dz <= reach * reach:
                return True
        return False

    for foe in sorted(enemies, key=lambda f: f.z):
        if not foe.shot or foe.y > .5 or foe.kind == 'Mounted Enemy' or abs(foe.x) < 2.6:
            continue
        side = 1 if foe.x > 0 else -1
        pop = foe.path[0] == foe.path[1]
        px, pz = foe.x, foe.z + (0.0 if pop else 5.0)
        if near(px, pz, built + placed):
            continue
        # Beside it on the outside, clear of its own run (a pop-in steps out from behind it, a runner starts
        # there); failing that, just behind it, or further out and back.
        spots = ((px + side * 1.65, pz + (.5 if pop else .3)), (px, pz + 1.1) if pop else (px + side * 1.65, pz + 1.5),
                 (px + side * 2.4, pz + 1.6))
        for cx, cz in spots:
            if cleared(cz - 1.5, cz + 1.5, side) or cleared(cz - 1.5, cz + 1.5, 0) or crossing(cz, side):
                continue
            if any(abs(cz - oz) < 2.0 and abs(cx) < 3.4 for oz, ox, kind in obstacles_):
                continue            # clear of the gate posts at an obstacle (|x| 2.4)
            s = Structure(f'BasilicaBreastwork{len(structures) + len(found):02d}', cz,
                          Kit(modkit, style_at(cz), 'ruin'))
            _breastwork(s, side)
            for i, ((x0, y0, z0), (x1, y1, z1)) in enumerate(s.boxes):
                s.boxes[i] = ((x0 + cx, y0, z0), (x1 + cx, y1, z1))
            s.xc = cx           # placed at (cx, 0, cz): one model per style and side, shared
            if any(o[0][0] - .1 < n[1][0] and n[0][0] < o[1][0] + .1 and o[0][2] - .1 < n[1][2]
                   and n[0][2] < o[1][2] + .1 and o[0][1] < 1.4 for n in s.boxes for o in built + placed):
                continue            # it would stand inside something already built
            if in_path(s.boxes, enemies) or blocks_view(s.boxes, enemies, shrink=-.35):
                continue
            found.append(s)
            placed += s.boxes
            break
    return found


def _column(s, x, z, rng):
    """A broken gothic column on a square plinth: an octagonal shaft, a capital, its top snapped off."""
    k = s.kit
    if k.style == 'forge':
        s.box(k.steel, (x, 2.6, z), (.55, 5.2, .55))
        s.box(k.steel, (x, .25, z), (.9, .5, .9))
        from .imperium import hazard
        yellow, black = hazard(-.27, .27, .5, 1.5, 0)
        s.shape(k.lip).merge(yellow, at=(x, 0, z - .28))
        s.shape(k.dark).merge(black, at=(x, 0, z - .28))
        s.shape(k.lip).box((x, 5.25, z), (.3, .12, .3))
        return
    height = 3.6 + rng.uniform(0, 2.2)
    s.box(k.stone, (x, .35, z), (1.0, .7, 1.0))
    s.shape(k.stone).tube((x, .7, z), (x, height, z), .34, .3, sides=8)
    s.occupy((x, (.7 + height) / 2, z), (.62, height - .7, .62))
    if height > 4.8:
        s.box(k.stone, (x, height + .2, z), (.85, .4, .85), taper=(1.15, 1.15))
    else:
        s.shape(k.stone).profile(((-.34, 0), (.34, 0), (.1, .5), (-.2, .3)), z - .3, z + .3, axis='z',
                                 at=(x, height, 0))


def _aisle_bay(s, side):
    """One bay of an aisle arcade at |x| 2.3: a pier at the near end and a pointed arch to the next pier."""
    k = s.kit
    x = side * 2.3
    if k.style == 'forge':
        s.box(k.steel, (x, 2.2, 0), (.45, 4.4, .45))
        s.box(k.steel, (x, 4.25, 1.6), (.35, .5, 3.2))
        s.box(k.lip, (x - side * .23, 4.25, 1.6), (.02, .12, 3.0), solid=False)
        # A plasteel barrier between the stanchions, striped on the lane side.
        s.box(k.steel, (x, .5, 1.6), (.3, 1.0, 2.75))
        from .imperium import hazard
        yellow, black = hazard(-1.3, 1.3, .55, .95, 0)
        rot = ((0, 0, -side), (0, 1, 0), (side, 0, 0))
        s.shape(k.lip).merge(yellow, rot, (x - side * .16, 0, 1.6))
        s.shape(k.dark).merge(black, rot, (x - side * .16, 0, 1.6))
        return
    if k.style == 'trench':
        # A timber frame shoring the trench: two posts and a cap, sandbags piled between them.
        s.box(k.stone, (x, 1.7, 0), (.3, 3.4, .3))
        s.box(k.stone, (x, 3.5, 1.6), (.3, .3, 3.4))
        for row in range(3):
            for i in range(3):
                s.shape(k.bone).box((x, .17 + row * .32, .6 + i * .95 + .45 * (row % 2) - .2), (.4, .32, .85),
                                    taper=(.8, .85))
        s.occupy((x, .5, 1.6), (.4, 1.0, 2.8))
        return
    s.box(k.stone, (x, .3, 0), (.8, .6, .8), solid=False)
    # A low parapet between the piers, with a coping: the aisle's screen wall.
    s.box(k.stone, (x, .45, 1.6), (.35, .9, 2.75))
    s.box(k.stone, (x, .95, 1.6), (.45, .12, 2.75), solid=False)
    s.box(k.stone, (x, 1.9, 0), (.55, 3.8, .7))
    s.box(k.stone, (x, 3.9, 0), (.75, .25, .85), solid=False)
    # The arch along the aisle, from this pier to the next.
    arc = pointed(1.6, 3.9, 1.3, steps=4)
    for (za, ya), (zb, yb) in zip(arc, arc[1:]):
        s.shape(k.stone).profile(((za + 1.6, ya), (zb + 1.6, yb), (zb + 1.6, 5.6), (za + 1.6, 5.6)),
                                 x - .25, x + .25, axis='x')
    s.occupy((x, 4.75, 1.6), (.5, 1.7, 3.2))


def _pier(s, x, rng):
    """A nave arcade pier at |x| 7.4: a clustered shaft with a stepped buttress outside and a pinnacle."""
    k = s.kit
    side = 1 if x > 0 else -1
    if k.style == 'forge':
        s.box(k.steel, (x, 4.5, 0), (.6, 9.0, .6))
        s.box(k.steel, (x + side * .9, 3.0, 0), (1.2, 6.0, .4))
        s.shape(k.steel).tube((x, 8.8, 0), (x - side * 4.0, 8.8, 0), .2, sides=6)
        s.shape(k.lip).box((x - side * .32, 2.2, 0), (.04, 1.2, .3))
        return
    height = 8.5 + rng.uniform(0, 2.5)
    s.box(k.stone, (x, .4, 0), (1.5, .8, 1.5))
    s.box(k.stone, (x, height / 2, 0), (1.1, height, 1.1))
    for dz in (-.6, .6):
        s.shape(k.stone).tube((x - side * .35, .8, dz), (x - side * .35, height - .8, dz), .22, sides=6)
    s.box(k.stone, (x + side * 1.2, height * .35, 0), (1.4, height * .7, .8), taper=(.35, 1),
          top_shift=(-side * .4, 0))
    s.box(k.stone, (x, height + .25, 0), (1.4, .5, 1.4))
    s.shape(k.stone).tube((x, height + .5, 0), (x, height + 2.8, 0), .45, .04, sides=4)


# Stretches (seconds) lined with arcade piers: the nave, the demon gallery and the charge; the foundry floor; the
# processional way to the breach; the sanctuary.
ARCADES = ((95.0, 137.0), (150.0, 176.0), (188.0, 205.0), (211.0, 224.0))


def claim(chart, structures):
    """Move every raised spot a deck carries from the perch list to the scenery list. Returns how many."""
    decks = [d for s in structures for d in s.decks]
    kept, moved = [], 0
    for spot in chart.perches:
        x, y, z = spot
        if any(x0 + .25 <= x <= x1 - .25 and abs(y - top) < .05 and a <= z <= b for x0, x1, top, a, b in decks):
            chart.on_scenery.append(spot)
            moved += 1
        else:
            kept.append(spot)
    chart.perches[:] = kept
    return moved


def works(chart, modkit=False):
    """Build the works for this chart: (models, placements, notes). Claims the spots it carries."""
    from .cinematic import _placement

    structures, notes = build(chart, modkit)
    enemies = foes(chart)
    for s in structures:
        hidden = blocks_view(s.boxes, enemies)
        hidden = [f for f in hidden if not any(x0 - .3 <= f.x <= x1 + .3 and abs(f.y - top) < .3 and a <= f.z <= b
                                               for x0, x1, top, a, b in s.decks)]
        for f in hidden:
            notes.append(f'{s.root.name}: may hide the {f.kind} at {f.cue:.2f}s (x {f.x:+.1f}, y {f.y:.0f})')
        for f in in_path(s.boxes, enemies):
            notes.append(f'{s.root.name}: stands in the run of the {f.kind} at {f.cue:.2f}s (x {f.x:+.1f})')
    claimed = claim(chart, structures)
    notes.insert(0, f'{claimed} raised spots on built works, {len(chart.perches)} left on perches')
    # Structures with the same geometry (posts, piers, gateways of one style) share one model.
    import json
    models, placements, keys = [], [], {}
    for s in structures:
        name = s.root.name
        s.root.name = 'X'
        body = json.dumps(s.root.to_json(), sort_keys=True)
        s.root.name = name
        if body not in keys:
            keys[body] = name
            models.append(prop(name, s.root))
        placements.append(_placement(keys[body], getattr(s, 'xc', 0), 0, s.zc))
    return models, placements, notes
