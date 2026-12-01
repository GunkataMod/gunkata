"""The big models of the level `rapture`, each a fill(node, p) that builds into a Node.

Nothing here is copied from any game asset: every shape is built from boxes, tubes, lathes, domes and plates in this
file, after the look of a 1960 art-deco city under the sea. Things with a front face +z; things beside the lane
have their face on +x (docs/worlds.md). Render any of them with the view_* functions at the foot of the file:

    python3 tools/model_view.py view_bathysphere out.png --module gunkata.levels.rapture_models --modkit
"""
from math import acos, atan2, cos, pi, radians, sin, sqrt

from ..modelkit import Node, euler
from .rapture_palette import Palette


# ---------------------------------------------------------------- helpers
def sphere_plates(shape, centre, r, holes=(), lat=10, lon=18, thick=.08, y_min=None):
    """A sphere of radius `r` built of thin plates, so it is seen from inside as well as out. `holes`: (direction,
    half angle in degrees): facets whose middle is within that angle of the direction are left open."""
    cx, cy, cz = centre
    def point(i, j):
        th = pi * i / lat                     # 0 at the top
        ph = 2 * pi * j / lon
        return (sin(th) * cos(ph), cos(th), sin(th) * sin(ph))
    for i in range(lat):
        for j in range(lon):
            corners = [point(i, j), point(i, j + 1), point(i + 1, j + 1), point(i + 1, j)]
            mid = [sum(c[k] for c in corners) / 4 for k in range(3)]
            n = sqrt(sum(v * v for v in mid)) or 1
            mid = [v / n for v in mid]
            if y_min is not None and cy + mid[1] * r < y_min:
                continue
            if any(acos(max(-1, min(1, sum(a * b for a, b in zip(mid, d))))) < radians(angle) for d, angle in holes):
                continue
            pts = [(cx + c[0] * r, cy + c[1] * r, cz + c[2] * r) for c in corners]
            if i == 0:
                pts = [pts[0], pts[2], pts[3]]
            elif i == lat - 1:
                pts = [pts[0], pts[1], pts[2]]
            shape.plate(pts, thick)


def ring(shape, centre, axis, radius, width, thick, sides=24, start=0.0, sweep=360.0, hollow=False):
    """A band (a hoop) round `axis` ('x', 'y' or 'z') through `centre`: `width` along the axis, `thick` deep. Solid
    (a short cylinder) unless `hollow` or a part sweep: a hollow one is made of plates and seen through."""
    cx, cy, cz = centre
    if not hollow and sweep >= 360:
        d = {'x': (width / 2, 0, 0), 'y': (0, width / 2, 0), 'z': (0, 0, width / 2)}[axis]
        shape.lathe((cx - d[0], cy - d[1], cz - d[2]), (cx + d[0], cy + d[1], cz + d[2]), ((0, radius), (1, radius)),
                    sides=max(6, min(sides, 16)))
        return
    for k in range(sides):
        a0 = radians(start + sweep * k / sides)
        a1 = radians(start + sweep * (k + 1) / sides)
        def p(a, rr, off):
            u, v = cos(a) * rr, sin(a) * rr
            if axis == 'z':
                return (cx + u, cy + v, cz + off)
            if axis == 'x':
                return (cx + off, cy + u, cz + v)
            return (cx + u, cy + off, cz + v)
        for rr in (radius, radius - thick):
            shape.plate([p(a0, rr, -width / 2), p(a1, rr, -width / 2), p(a1, rr, width / 2), p(a0, rr, width / 2)], .02)


def disc(shape, centre, axis, radius, thick, sides=16):
    """A round plate, its face across `axis`."""
    cx, cy, cz = centre
    pts = []
    for k in range(sides):
        a = 2 * pi * k / sides
        u, v = cos(a) * radius, sin(a) * radius
        pts.append((cx + u, cy + v, cz) if axis == 'z' else (cx, cy + u, cz + v) if axis == 'x' else (cx + u, cy, cz + v))
    shape.plate(pts, thick)


def porthole(node, p, centre, axis, radius, sign=-1, glass=None, bolts=8):
    """A round window on a face across `axis` (the face looks toward `sign`): a brass rim, bolts, lit glass."""
    cx, cy, cz = centre
    off = lambda d: (cx, cy, cz + sign * d) if axis == 'z' else (cx + sign * d, cy, cz)
    ax = 'z' if axis == 'z' else 'x'
    ring(node.shape(p.brass), off(.03), ax, radius * 1.25, .12, radius * .3, sides=14)
    disc(node.shape(glass or p.amber), off(.11), ax, radius, .04, sides=14)
    for k in range(bolts):
        a = 2 * pi * k / bolts
        u, v = cos(a) * radius * 1.12, sin(a) * radius * 1.12
        at = (cx + u, cy + v, cz + sign * .1) if axis == 'z' else (cx + sign * .1, cy + u, cz + v)
        node.shape(p.steel).box(at, (.06, .06, .06))


# ---------------------------------------------------------------- the bathysphere
BATHY_R = 2.5                        # the sphere's radius; its middle is BATHY_Y above its feet
BATHY_Y = 2.75
DOOR_R = 1.25                        # the round door, on the -z face (toward the player)


def bathysphere(node, p, open_through=False):
    """The city's bathysphere: a riveted copper sphere on a cradle ring, a round door on the face toward the player
    under three fish-mouth ornaments, a big round window either side, small portholes round its shoulders, bands of
    rivets, a stepped crown with a lamp and the shackle for its cable. -> the door node (hinged on its left edge).
    With `open_through` there is a doorway on the far side too, and a floor inside, so the player can walk through."""
    c = (0, BATHY_Y, 0)
    holes = [((0, -.45, -1), 27)]
    if open_through:
        holes.append(((0, -.45, 1), 27))
    sphere_plates(node.shape(p.copper), c, BATHY_R, holes=holes + [((1, .05, 0), 16), ((-1, .05, 0), 16)], lat=12, lon=20)
    brass, steel, black = node.shape(p.brass), node.shape(p.steel), node.shape(p.black)
    # Bands of rivets: the equator and two meridians.
    ring(brass, c, 'y', BATHY_R + .06, .22, .1, sides=24)
    for turn in (40, 140):
        a = radians(turn)
        for k in range(20):
            th = 2 * pi * k / 20
            x, y = sin(th) * (BATHY_R + .05), cos(th) * (BATHY_R + .05)
            if abs(y) < .5 and False:
                continue
            brass.box((x * cos(a), c[1] + y, x * sin(a)), (.18, .18, .18))
    for k in range(24):                                                            # rivets on the equator band
        a = 2 * pi * k / 24
        steel.box((cos(a) * (BATHY_R + .12), c[1], sin(a) * (BATHY_R + .12)), (.07, .07, .07))
    # The big side windows: a heavy brass collar round lit glass.
    for sx in (-1, 1):
        x = sx * (BATHY_R * cos(radians(16)) + .05)
        ring(brass, (x, c[1] + .1, 0), 'x', .85, .3, .25, sides=16)
        disc(node.shape(p.amber), (x + sx * .17, c[1] + .1, 0), 'x', .7, .03, sides=14)
        for k in range(10):
            a = 2 * pi * k / 10
            steel.box((x + sx * .16, c[1] + .1 + cos(a) * .78, sin(a) * .78), (.08, .08, .08))
    # Small portholes round the shoulders.
    for turn in (35, 90, 145, 215, 270, 325):
        a = radians(turn)
        e = radians(38)
        d = (cos(e) * cos(a), sin(e), cos(e) * sin(a))
        at = tuple(cv + dv * (BATHY_R + .02) for cv, dv in zip(c, d))
        disc(node.shape(p.amber), at, 'y', .26, .05, sides=10)
        node.shape(p.brass).lathe(tuple(cv + dv * (BATHY_R - .05) for cv, dv in zip(c, d)), tuple(cv + dv * (BATHY_R + .1) for cv, dv in zip(c, d)),
                                  ((0, .34), (1, .32)), sides=10)
    # The door's frame and the three fish mouths over it.
    dz = -sqrt(BATHY_R ** 2 - .45 ** 2 * BATHY_R ** 2) - .05
    dy = c[1] - .45 * BATHY_R
    ring(brass, (0, dy, dz + .05), 'z', DOOR_R + .2, .35, .3, sides=16, hollow=True)
    for k in range(12):
        a = 2 * pi * k / 12
        steel.box((cos(a) * (DOOR_R + .1), dy + sin(a) * (DOOR_R + .1), dz - .13), (.09, .09, .09))
    for k, x in enumerate((-.8, 0.0, .8)):
        y = dy + DOOR_R + .55 + (.15 if k == 1 else 0)
        brass.lathe((x, y, dz + .55), (x, y + .02, dz - .35), ((0, .14), (.6, .2), (1, .3)), sides=8)     # a flared fish mouth
        black.lathe((x, y + .02, dz - .36), (x, y + .02, dz - .37), ((0, .22), (1, .22)), sides=8)
        brass.box((x, y + .3, dz + .3), (.06, .35, .4), taper=(.4, 1))                              # its fin
    # The crown: a stepped cap, a lamp, the shackle.
    top = c[1] + BATHY_R
    brass.lathe((0, top - .35, 0), (0, top + .25, 0), ((0, 1.1), (.5, .9), (1, .7)), sides=12)
    node.shape(p.copper).lathe((0, top + .25, 0), (0, top + .75, 0), ((0, .62), (1, .42)), sides=12)
    brass.lathe((0, top + .75, 0), (0, top + 1.0, 0), ((0, .5), (1, .3)), sides=10)
    node.shape(p.pale).dome((0, top + 1.0, -.0), (.22, .3, .22), sides=8, bands=2, sweep=180)
    for sx in (-1, 1):
        steel.tube((sx * .3, top + 1.0, 0), (0, top + 1.6, 0), .06, sides=5)
    steel.tube((0, top + 1.55, 0), (0, top + 1.75, 0), .12, sides=6)
    node.shape(p.ember).dome((.0, top + .5, -.62), (.1, .1, .1), sides=6, bands=2, sweep=180)              # a running light
    # The cradle: a ring under it on four short legs.
    ring(steel, (0, .55, 0), 'y', 2.0, .25, .2, sides=20)
    for turn in (45, 135, 225, 315):
        a = radians(turn)
        steel.box((cos(a) * 1.9, .28, sin(a) * 1.9), (.3, .55, .3))
    if open_through:
        dz2 = -dz
        ring(brass, (0, dy, dz2 - .05), 'z', DOOR_R + .2, .35, .3, sides=16, hollow=True)
        node.shape(p.wood).box((0, .48, 0), (2.3, .06, 4.6))                                     # the floor inside
        for sx in (-1, 1):                                                                   # benches either side
            node.shape(p.red).box((sx * 1.55, 1.1, 0), (.5, .18, 2.0))
            node.shape(p.wood).box((sx * 1.6, .8, 0), (.45, .5, 2.0))
        node.shape(p.brass).box((0, 0, 0), (.1, .9, .1), rot=euler(z=-25), at=(-1.2, 1.9, -.2))             # the lever
        node.shape(p.ember).dome((-1.0, 2.35, -.2), (.08, .08, .08), sides=5, bands=2, sweep=180)
        node.shape(p.pale).box((0, BATHY_Y + 1.8, 0), (.3, .06, .3))                           # a lamp in the roof
    door = node.child(node.name + 'Door', at=(-DOOR_R, dy, dz - .02))
    disc(door.shape(p.copper), (DOOR_R, 0, 0), 'z', DOOR_R, .12, sides=20)
    ring(door.shape(p.brass), (DOOR_R, 0, -.08), 'z', DOOR_R * .95, .08, .15, sides=20)
    disc(door.shape(p.amber), (DOOR_R, .25, -.16), 'z', .38, .03, sides=12)                # its little window
    ring(door.shape(p.brass), (DOOR_R, .25, -.1), 'z', .48, .08, .12, sides=12)
    door.shape(p.steel).tube((DOOR_R - .5, -.55, -.12), (DOOR_R + .5, -.55, -.12), .05, sides=5)   # its handle
    return door


# ---------------------------------------------------------------- the lighthouse's bust and banner
def founder_bust(node, p, paint=None):
    """A giant bronze bust of the city's founder, about six metres tall, facing +z: a long face with a strong jaw,
    hair swept straight back, a pencil moustache, deep-set eyes under a heavy brow, ears, a stiff collar, the lapels
    of a double-breasted suit and a tie, on a stepped plinth."""
    b = node.shape(paint or p.brass)
    dark = node.shape(p.black)
    # The plinth.
    node.shape(p.stone).box((0, .4, 0), (4.6, .8, 3.0))
    node.shape(p.stone).box((0, 1.0, 0), (4.0, .4, 2.6), taper=(.95, .95))
    # Shoulders and chest of the suit, the lapels, collar and tie.
    b.hull([[(-2.3, 1.2, -1.0), (2.3, 1.2, -1.0), (2.3, 1.2, 1.0), (-2.3, 1.2, 1.0)],
            [(-2.4, 2.6, -1.0), (2.4, 2.6, -1.0), (2.4, 2.6, 1.05), (-2.4, 2.6, 1.05)],
            [(-1.9, 3.2, -.8), (1.9, 3.2, -.8), (1.9, 3.2, .8), (-1.9, 3.2, .8)],
            [(-.75, 3.45, -.5), (.75, 3.45, -.5), (.75, 3.45, .6), (-.75, 3.45, .6)]])
    for sx in (-1, 1):
        b.plate([(sx * .15, 3.35, 1.0), (sx * .95, 3.2, .95), (sx * 1.35, 2.2, 1.12), (sx * .45, 1.7, 1.2)], .1)      # the lapels
        b.plate([(sx * .12, 3.75, .55), (sx * .62, 3.55, .55), (sx * .55, 3.3, .8), (sx * .1, 3.35, .85)], .08)      # the collar's wings
    b.plate([(-.18, 3.3, 1.08), (.18, 3.3, 1.08), (.25, 2.2, 1.2), (0, 1.9, 1.22), (-.25, 2.2, 1.2)], .1)          # the tie
    b.box((0, 3.28, 1.06), (.36, .26, .12))                                                                       # its knot
    # Neck and head.
    b.lathe((0, 3.3, .05), (0, 4.1, .1), ((0, .62), (1, .56)), sides=10)
    b.lathe((0, 3.95, .1), (0, 5.95, .05), ((0, .5), (.15, .7), (.45, .78), (.75, .74), (.92, .58), (1, .3)), sides=14, squash=.86)
    b.box((0, 4.15, .55), (.95, .5, .5), taper=(.75, .95))                                                         # the jaw
    b.box((0, 3.95, .62), (.42, .22, .3))                                                                          # the chin
    b.box((0, 4.95, .78), (.24, .55, .3), taper=(.6, 1.0), top_shift=(0, -.08))                                   # the nose
    b.box((0, 5.32, .74), (1.15, .16, .22))                                                                       # the brow
    for sx in (-1, 1):
        dark.box((sx * .3, 5.13, .74), (.3, .14, .1))                                                              # eye sockets
        b.box((sx * .3, 5.13, .79), (.18, .07, .06))
        b.box((sx * .82, 4.95, .0), (.14, .55, .35), taper=(.8, .8))                                               # ears
        b.box((0, 0, 0), (.34, .05, .06), rot=euler(z=sx * -8), at=(sx * .2, 4.55, .8))                                          # the moustache
        b.box((sx * .5, 4.3, .5), (.08, .4, .3))                                                                   # hollow cheeks
    b.dome((0, 5.6, -.15), (.82, .55, .95), sides=12, bands=3, sweep=90)                                          # hair swept back
    for k in range(5):
        b.box((0, 0, 0), (.08, .1, 1.3), rot=euler(x=-10), at=((k - 2) * .28, 5.95, -.1))                                        # combed ridges
    return node


def banner(node, p, wide=5.0, long=7.0, paint=None):
    """A long cloth banner hanging from a brass rod (facing -z, toward the player): deep red with a gold border, a
    gold sunburst at its head and three rules of gold standing in for its slogan."""
    red, gold = node.shape(paint or p.red), node.shape(p.brass)
    gold.tube((-wide / 2 - .3, 0, 0), (wide / 2 + .3, 0, 0), .08, sides=6)
    for sx in (-1, 1):
        gold.dome((sx * (wide / 2 + .35), 0, 0), (.16, .16, .16), sides=6, bands=2, sweep=180)
    pts = [(-wide / 2, -.1, 0), (wide / 2, -.1, 0), (wide / 2, -long, 0), (0, -long - .9, 0), (-wide / 2, -long, 0)]
    red.plate(pts, .05)
    for a, b in zip(pts, pts[1:] + pts[:1]):
        gold.tube((a[0], a[1], -.04), (b[0], b[1], -.04), .07, sides=4)
    for k in range(9):                                                         # the sunburst
        ang = radians(200 + k * 17.5)
        gold.box((0, 0, 0), (.06, .9, .02), rot=euler(z=k * 17.5 - 70), at=(cos(ang) * .65, -1.4 + sin(ang) * .65 + .65, -.05))
    gold.dome((0, -1.25, -.04), (.4, .4, .05), sides=10, bands=2, sweep=90)
    for k, w in enumerate((.8, .62, .7)):
        gold.box((0, -2.9 - k * .9, -.05), (wide * w, .28, .02))


# ---------------------------------------------------------------- the bronze giant
def giant_statue(node, p):
    """A towering bronze figure in the art-deco manner, about 26 m tall, facing +x (toward the lane on the left): a
    muscular man, legs apart on a ledge of rock, both arms raised above his head holding up a long banner between his
    fists, chin lifted. Stylised: smooth planes, a squared chest, a stepped base. Its feet are at y 0."""
    b = node.shape(p.brass)
    s = 1.0
    # Legs, apart, and the hips.
    for sz in (-1, 1):
        b.tube((0, 0, sz * 2.6), (0, 6.5, sz * 1.7), 1.0, 1.35, sides=8)       # shins
        b.tube((0, 6.5, sz * 1.7), (0, 12.0, sz * 1.1), 1.35, 1.7, sides=8)    # thighs
        b.box((.5, .4, sz * 2.7), (2.6, .8, 1.3))                              # feet
    b.hull([[(-1.6, 11.5, -2.4), (1.4, 11.5, -2.4), (1.4, 11.5, 2.4), (-1.6, 11.5, 2.4)],
            [(-1.5, 13.5, -2.2), (1.4, 13.5, -2.2), (1.4, 13.5, 2.2), (-1.5, 13.5, 2.2)]])
    # The torso: a squared chest wider than the hips, the waist pinched.
    b.hull([[(-1.3, 13.4, -1.9), (1.2, 13.4, -1.9), (1.2, 13.4, 1.9), (-1.3, 13.4, 1.9)],
            [(-1.5, 16.5, -2.6), (1.6, 16.5, -2.6), (1.6, 16.5, 2.6), (-1.5, 16.5, 2.6)],
            [(-1.4, 18.6, -3.0), (1.5, 18.6, -3.0), (1.5, 18.6, 3.0), (-1.4, 18.6, 3.0)],
            [(-1.0, 19.3, -1.6), (1.0, 19.3, -1.6), (1.0, 19.3, 1.6), (-1.0, 19.3, 1.6)]])
    for sz in (-1, 1):
        b.box((1.55, 17.4, sz * 1.25), (.3, 1.6, 2.0))                          # the planes of the chest
        b.box((1.35, 15.0, sz * .7), (.25, .8, 1.1))                            # the stomach's blocks
        b.box((1.35, 14.1, sz * .7), (.25, .7, 1.0))
        # Arms raised: shoulder, upper arm up and out, forearm up, the fist.
        b.dome((0, 18.5, sz * 3.0), (1.3, 1.2, 1.3), sides=8, bands=3, sweep=180)
        b.tube((0, 18.8, sz * 3.2), (.2, 23.2, sz * 4.0), 1.0, .85, sides=8)
        b.tube((.2, 23.2, sz * 4.0), (.4, 27.0, sz * 3.6), .85, .7, sides=8)
        b.box((.5, 27.6, sz * 3.6), (1.2, 1.3, 1.1))
    # The head, lifted.
    b.lathe((0, 19.2, 0), (0, 20.2, 0), ((0, .8), (1, .75)), sides=8)
    b.lathe((-.1, 19.9, 0), (.3, 22.6, 0), ((0, .7), (.3, .95), (.7, .95), (1, .55)), sides=10, squash=.9)
    b.box((.85, 21.0, 0), (.5, .9, .4), taper=(.7, 1))                          # nose and brow
    b.box((.8, 20.3, 0), (.5, .4, 1.2))                                         # the jaw
    # The banner between his fists: brass rod, cloth falling in two waves.
    b.tube((.5, 28.0, -4.6), (.5, 28.0, 4.6), .25, sides=8)
    red = node.shape(p.red)
    for k in range(6):
        z0, z1 = -3.6 + k * 1.2, -2.4 + k * 1.2
        dx = .35 * (k % 2)
        red.plate([(.55 + dx, 27.8, z0), (.55 + dx, 27.8, z1), (.75 - dx, 23.5, z1), (.75 + dx, 23.5, z0)], .12)
    for k, w in enumerate((5.0, 4.0)):
        b.box((.95, 26.4 - k * 1.2, 0), (.05, .35, w))                          # the slogan's rules, in gold
    # Floodlights on the ledge throwing light up the figure, and lamps along the banner's rod.
    for sz in (-3.2, 0.0, 3.2):
        node.shape(p.steel).box((2.6, .3, sz), (.6, .6, .6))
        node.shape(p.amber).dome((2.6, .65, sz), (.35, .2, .35), sides=6, bands=2, sweep=90)
        node.shape(p.gold).box((0, 0, 0), (.06, 11.0, .06), rot=euler(z=12), at=(1.4, 6.0, sz * .5))
    for sz in (-4.4, -2.2, 0.0, 2.2, 4.4):
        node.shape(p.amber).dome((.5, 28.3, sz), (.22, .22, .22), sides=6, bands=2, sweep=180)
    # The base: a stepped rock ledge.
    node.shape(p.stone).box((0, -1.5, 0), (6.5, 3.0, 8.5), taper=(.85, .9))
    node.shape(p.stone).box((0, -5.5, 0), (8.5, 5.0, 10.0), taper=(.8, .85))


# ---------------------------------------------------------------- the city
def tower(node, p, high=30.0, wide=7.0, sign='pink', variant=0, below=40.0, lit=None):
    """An art-deco tower of the city rising from the sea floor `below` metres down (its face on +x, toward the lane on
    the left): a broad shaft with setbacks near the top, vertical piers between columns of lit windows, a stepped
    crown with a spire, a ring of light at each setback, and a neon blade sign down its face."""
    stone, brass, teal = node.shape(p.stone), node.shape(p.brass), node.shape(p.teal)
    lit = lit or node                                    # the windows and the neon: a node of their own to switch on
    win, black = lit.shape(p.amber), node.shape(p.black)
    neon = lit.shape({'pink': p.neon_pink, 'teal': p.neon_teal, 'green': p.neon_green}[sign])
    tiers = ((wide, -below, high * .62), (wide * .78, high * .62, high * .8), (wide * .55, high * .8, high * .92))
    for k, (w, y0, y1) in enumerate(tiers):
        (teal if (k + variant) % 3 == 1 else stone).box((0, (y0 + y1) / 2, 0), (w, y1 - y0, w))
        brass.box((0, y1 + .15, 0), (w + .3, .3, w + .3))
        node.shape(p.glow).box((w / 2 + .17, y1 - .2, 0), (.04, .12, w * .9))          # a lit cornice line
        # Piers and windows on the face toward the lane (+x) and the two ends.
        lo = max(y0, -12.0)
        columns = max(3, int(w / 1.3))
        for c in range(columns):
            z = -w / 2 + (c + .5) * w / columns
            brass.box((w / 2 + .1, (lo + y1) / 2, z - w / columns / 2), (.2, y1 - lo, .18))
            y = lo + 1.0
            while y < y1 - 1.2:
                if (int(y * 7) + c + variant) % 5 != 0:                                     # most windows lit
                    win.box((w / 2 + .03, y, z), (.04, 1.4, w / columns * .55))
                else:
                    black.box((w / 2 + .03, y, z), (.04, 1.4, w / columns * .55))
                y += 2.6
        for sz in (-1, 1):
            for c in range(max(2, columns - 2)):
                x = -w / 2 + (c + .5) * w / max(2, columns - 2)
                y = lo + 1.0
                while y < y1 - 1.2:
                    if (int(y * 5) + c + variant) % 4:
                        win.box((x, y, sz * (w / 2 + .03)), (w / max(2, columns - 2) * .5, 1.4, .04))
                    y += 2.6
    # The crown and spire.
    w = wide * .55
    top = high * .92 + .3
    brass.box((0, top + .6, 0), (w * .75, 1.2, w * .75), taper=(.75, .75))
    brass.box((0, top + 1.8, 0), (w * .5, 1.2, w * .5), taper=(.6, .6))
    brass.tube((0, top + 2.4, 0), (0, top + 7.5, 0), .25, .03, sides=6)
    node.shape(p.pale).dome((0, top + 2.6, 0), (.35, .35, .35), sides=6, bands=2, sweep=180)
    for k in range(4):                                                                    # deco fins at the crown
        a = radians(45 + 90 * k)
        brass.box((cos(a) * w * .42, top + 1.0, sin(a) * w * .42), (.2, 2.4, .2), taper=(1, .3))
    # The neon blade sign: a tall board standing out from the face, lit letters as bars, an arrow.
    y0 = high * .25
    black.box((wide / 2 + .9, y0 + 4.0, -wide * .25), (1.4, 9.0, .25))
    neon.box((wide / 2 + .9, y0 + 4.0, -wide * .25 - .14), (1.5, 9.1, .04))
    for k in range(6):
        neon.box((wide / 2 + .9, y0 + .8 + k * 1.35, -wide * .25 - .16), (.8 - .1 * (k % 2), .7, .04))
    for k in range(2):
        neon.box((wide / 2 + .9, y0 - .6 - k * .5, -wide * .25 - .16), (.5 - k * .2, .12, .04))


def glass_tube_link(node, p, length=24.0, high=8.0):
    """A glass tube high between two towers, running across the lane far overhead (along x, its middle at the
    origin): brass rings every three metres, lit glass, a lit walkway inside."""
    navy, brass, cyan = node.shape(p.navy), node.shape(p.brass), node.shape(p.neon_teal)
    for k in range(int(length / 3) + 1):
        x = -length / 2 + k * 3
        ring(brass, (x, high, 0), 'x', 1.6, .3, .25, sides=12, hollow=True)
    for a in range(0, 360, 60):
        y, z = high + sin(radians(a)) * 1.5, cos(radians(a)) * 1.5
        navy.box((0, y, z), (length, .05, .05))
    cyan.box((0, high - 1.2, 0), (length, .06, .8))
    node.shape(p.pale).box((0, high - 1.1, 0), (length, .04, .1))


def whale(node, p):
    """A humpback whale, nose toward +z, about sixteen metres long: a long body tapering to the tail stock, the throat
    grooves, very long white flippers with knobbed leading edges, broad flukes, a small dorsal fin, knobs on the head."""
    body, belly, pale = node.shape(p.steel), node.shape(p.white), node.shape(p.bone)
    body.lathe((0, 0, -8.5), (0, 0, 7.5), ((0, .25), (.12, .9), (.35, 1.75), (.6, 2.0), (.82, 1.7), (.95, 1.1), (1, .45)), sides=12, squash=.78)
    belly.lathe((0, -.75, -3.0), (0, -.75, 7.2), ((0, .4), (.4, 1.5), (.8, 1.3), (1, .3)), sides=10, squash=.35)
    for k in range(7):
        pale.box(((k - 3) * .28, -1.45, 4.6), (.05, .05, 4.0))                     # throat grooves
    for sx in (-1, 1):
        belly.plate([(sx * 1.3, -.6, 3.6), (sx * 6.4, -2.2, .6), (sx * 6.1, -2.3, .1), (sx * 1.3, -.8, 2.2)], .16)   # the long flippers
        for k in range(4):
            pale.dome((sx * (2.2 + k * 1.0), -.9 - k * .38, 3.2 - k * .75), (.14, .14, .14), sides=5, bands=2, sweep=180)
        body.plate([(0, 0, -8.2), (sx * 3.6, -.2, -10.6), (sx * 2.4, -.2, -9.6), (sx * .6, 0, -10.0)], .14)        # the flukes
        node.shape(p.black).dome((sx * 1.55, -.1, 4.8), (.14, .12, .14), sides=6, bands=2, sweep=180)              # the eye
    body.plate([(0, 1.2, -2.0), (0, 1.9, -3.2), (0, 1.1, -3.6)], .2)                                               # dorsal fin
    for k in range(6):
        pale.dome(((k % 2 - .5) * .7, 1.0 - k * .05, 6.6 - k * .45), (.12, .1, .12), sides=5, bands=2, sweep=180)


def gallery_rib(node, p, half=8.6, top=9.4):
    """One deco rib of a glass gallery (in the x-y plane): a brass arch on teal feet, a stepped keystone with a lit
    fan, the glass's leading running four metres either way, a lamp at each foot."""
    brass, cyan, pale, teal = node.shape(p.brass), node.shape(p.neon_teal), node.shape(p.pale), node.shape(p.teal)
    steps = 16
    pt = lambda a, g=0.0: ((half + .4 + g) * cos(a), (top + g) * sin(a))
    for i in range(steps):
        a, b = pi * i / steps, pi * (i + 1) / steps
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = pt(a), pt(b), pt(b, .5), pt(a, .5)
        brass.plate([(x0, y0, 0), (x1, y1, 0), (x2, y2, 0), (x3, y3, 0)], .45)
    for deg in (15, 35, 55, 75, 90, 105, 125, 145, 165):
        x, y = pt(radians(deg), .08)
        node.shape(p.navy).box((x, y, 4.0), (.08, .08, 7.6))
    cyan.box((pt(radians(90), .1)[0], top - .05, 4.0), (.4, .05, 7.6))
    for sx in (-1, 1):
        teal.box((sx * (half + .55), .9, 0), (1.0, 1.8, .9))
        brass.box((sx * (half + .55), 1.85, 0), (1.1, .12, 1.0))
        pale.dome((sx * (half + .05), 1.95, 0), (.2, .26, .2), sides=6, bands=2, sweep=180)
        for k in range(3):                                                        # the arch's stepped haunches
            brass.box((sx * (half + .2 - k * .25), 2.6 + k * .5, 0), (.5, .5, .55))
    brass.box((0, top + .5, 0), (1.2, 1.0, .6), taper=(.6, 1))                       # the keystone
    for k in range(5):
        a = radians(30 + k * 30)
        node.shape(p.amber).box((0, 0, 0), (.06, .8, .05), rot=euler(z=90 - (30 + k * 30)), at=(cos(a) * .55, top + .7 + sin(a) * .55, -.32))


def gallery_floor(node, p, half=8.6):
    """Eight metres of a gallery's floor: teal and cream tiles in a chevron, brass edges, lines of light."""
    teal, bone, brass, cyan, black = (node.shape(m) for m in (p.teal, p.bone, p.brass, p.neon_teal, p.black))
    node.shape(p.steel).box((0, -.15, 0), (half * 2 + 1.0, .3, 8.0))
    for k in range(4):
        z = -3.0 + k * 2.0
        for sx in (-1, 1):
            bone.plate([(0, .01, z), (sx * 1.6, .01, z + 1.0), (sx * 1.6, .01, z + 1.5), (0, .01, z + .5)], .012)
            teal.plate([(sx * 1.6, .01, z + 1.0), (sx * 3.2, .01, z), (sx * 3.2, .01, z + .5), (sx * 1.6, .01, z + 1.5)], .012)
    for sx in (-1, 1):
        cyan.box((sx * 3.3, .016, 0), (.07, .012, 7.8))
        black.box((sx * 5.6, .01, 0), (4.4, .012, 7.8))
        brass.box((sx * (half + .2), .12, 0), (.5, .24, 8.0))


# ---------------------------------------------------------------- views
def _view(fill, name, modkit=True, **more):
    root = Node(name)
    fill(root, Palette(modkit), **more)
    return root


def view_bathysphere(modkit=True):
    return _view(bathysphere, 'RaptureViewBathy')


def view_bathysphere_open(modkit=True):
    return _view(bathysphere, 'RaptureViewBathyOpen', open_through=True)


def view_bust(modkit=True):
    root = _view(founder_bust, 'RaptureViewBust')
    banner(root.child('Banner', at=(0, -.2, 1.9)), Palette(modkit), wide=3.6, long=4.0)
    return root


def view_giant(modkit=True):
    return _view(giant_statue, 'RaptureViewGiant')


def view_tower(modkit=True):
    return _view(tower, 'RaptureViewTower', below=10.0)


def view_whale(modkit=True):
    return _view(whale, 'RaptureViewWhale')


def view_rib(modkit=True):
    root = _view(gallery_rib, 'RaptureViewRib')
    gallery_floor(root.child('Floor', at=(0, 0, 4.0)), Palette(modkit))
    return root


def neon_logo(node, p, kind=0):
    """A neon sign of the city on a deco post (face on +x, toward the lane on the left): a black board in a brass
    frame and a lit outline of the city's own devising: 0 a fish, 1 a cocktail glass, 2 a seahorse, 3 a star with
    an arrow, 4 a crescent moon with a dot."""
    neon = node.shape((p.neon_pink, p.neon_teal, p.neon_green, p.amber, p.neon_pink)[kind % 5])
    edge = node.shape((p.neon_teal, p.neon_pink, p.amber, p.neon_teal, p.neon_green)[kind % 5])
    node.shape(p.steel).tube((-.3, -12.0, 0), (-.3, 0, 0), .15, sides=6)
    node.shape(p.black).box((0, 2.2, 0), (.2, 3.6, 3.6))
    node.shape(p.brass).box((-.02, 2.2, 0), (.24, 3.8, 3.8))
    for a, b in (((.4, 1.8), (.4, -1.8)), ((4.0, 1.8), (4.0, -1.8)), ((.4, -1.8), (4.0, -1.8)), ((.4, 1.8), (4.0, 1.8))):
        edge.tube((.12, a[0], a[1]), (.12, b[0], b[1]), .05, sides=4)
    def line(points, closed=False):
        pts = points + ([points[0]] if closed else [])
        for (y0, z0), (y1, z1) in zip(pts, pts[1:]):
            neon.tube((.14, y0 + .6, z0), (.14, y1 + .6, z1), .07, sides=4)
    if kind % 5 == 0:
        line([(1.6, -1.0), (2.2, -.2), (1.6, .9), (1.0, -.2)], True)
        line([(1.6, -1.0), (2.1, -1.5), (1.1, -1.5)], True)
        neon.box((.14, 2.4, .4), (.02, .14, .14))
    elif kind % 5 == 1:
        line([(2.5, -1.0), (2.5, 1.0), (1.6, 0.0)], True)
        line([(1.6, 0.0), (.6, 0.0)])
        line([(.6, -.6), (.6, .6)])
        neon.box((.14, 2.8, .5), (.02, .18, .18))
    elif kind % 5 == 2:
        line([(2.7, -.2), (2.6, .4), (2.2, .5), (1.9, .1), (1.4, .2), (.9, -.1), (.7, -.5), (.9, -.8), (1.1, -.5)])
        line([(2.6, .4), (2.4, .9)])
    elif kind % 5 == 3:
        for k in range(5):
            a0, a1 = radians(90 + k * 144), radians(90 + (k + 1) * 144)
            line([(1.8 + sin(a0) * .9, cos(a0) * .9), (1.8 + sin(a1) * .9, cos(a1) * .9)])
        line([(.8, -1.4), (.8, 1.2)])
        line([(1.0, 1.0), (.8, 1.4), (.6, 1.0)])
    else:
        pts = [(1.8 + sin(radians(a)) * 1.0, cos(radians(a)) * 1.0) for a in range(30, 331, 30)]
        line(pts)
        neon.box((.14, 2.4, -.5), (.02, .2, .2))


def tube_train(node, p):
    """A little lit car of the city's tube railway: a rounded capsule with a row of lit windows."""
    node.shape(p.brass).lathe((-1.6, 0, 0), (1.6, 0, 0), ((0, .1), (.15, .55), (.85, .55), (1, .1)), sides=8)
    for x in (-1.0, -.4, .2, .8):
        node.shape(p.amber).box((x, .2, 0), (.35, .2, 1.12))
    node.shape(p.pale).dome((1.6, 0, 0), (.1, .15, .15), sides=6, bands=2, sweep=180)
