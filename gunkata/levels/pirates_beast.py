"""4. The sea beast: the last drop, and the end.

The beast's tentacles: thick, glossy, dark, tapering to curled tips, with rows of pale suckers on their inner faces.
On the drums coming in, the sea erupts on both sides of the ship and tentacles rear up out of it higher than the
yards; one rears up on alternate sides every bar and slams down across the rail beside the player. The obstacles
of the last drop are tentacles too: a tentacle bursts up through the deck where a pillar stands, and a loop of one
slams down across the deck where a bar is, its two ends diving through the planks. At the end the bow breaks and
tips down, the great maw rises out of the sea dead ahead (a round mouth, lip within lip, rows of hooked teeth all
pointing in), two tentacles close over the player from both sides, the sea comes up over the rail and over the
player's eyes, the light goes green, bubbles stream up, and then black.

Every obstacle here is a rising one (`Chart.rising`): the game's obstacle stays buried until the last moment and
comes up inside the tentacle, which is in place two and a half seconds before it (docs/worlds.md, "Building a prop
round an obstacle"). Up to the collider's height each is exactly the collider's size.
"""
from math import cos, pi, radians, sin

from ..modelkit import Node, euler
from ..obstacle_shells import UNDERSIDE
from .pirates_palette import AWAY, FULL, SPEED, TINY
from .pirates_places import DECK, SEA


def past(script, fired, z, margin=4.0, least=.3):
    """Seconds to wait after `script` (fired at `fired` s) before its node jumps back to rest (Node.tween's `restore`):
    once the player is `margin` metres past `z`, out of view behind them. A level played again without relaunching
    the game starts from the state the last run left (docs/worlds.md, "Set pieces must survive a replay")."""
    return max(least, (z + margin) / SPEED - fired - sum(step[-1] for step in script))

EYE = 1.65
LEAD = 4.2                           # a loop of tentacle across the deck is down this long before its bar: seen from 13 m off
PILLAR_LEAD = 2.6                    # one bursting up through the deck, this long before its pillar (it hides what is behind it)


def limb(skin, suckers, points, r0, r1, inner, sides=7, every=1, shine=None):
    """A tentacle along `points`, tapering from r0 to r1, with a row of suckers on the side toward `inner` (a unit
    vector, or a function of the point's index giving one), and if `shine` is given a wet highlight running along
    the side away from the suckers."""
    n = len(points) - 1
    for k in range(n):
        a, b = points[k], points[k + 1]
        ra, rb = r0 + (r1 - r0) * k / n, r0 + (r1 - r0) * (k + 1) / n
        skin.tube(a, b, ra, rb, sides=sides)
        if shine is not None and k < n - 1:
            d = inner(k) if callable(inner) else inner
            back = tuple(-v for v in d) if any(d) else (0, 1, 0)
            shine.tube(tuple(a[i] + back[i] * ra * .93 + (.0 if i != 1 else ra * .25) for i in range(3)),
                       tuple(b[i] + back[i] * rb * .93 + (.0 if i != 1 else rb * .25) for i in range(3)), ra * .12, rb * .12, sides=3)
        if suckers is not None and k % every == 0:
            d = inner(k) if callable(inner) else inner
            for f in (.3, .75):
                c = tuple(a[i] + (b[i] - a[i]) * f + d[i] * (ra * .92) for i in range(3))
                suckers.dome(c, (ra * .35, ra * .35, ra * .35), sides=5, bands=2, sweep=180)


def squircle(R, n=16):
    """(u, v) round a squircle of half size R: as round as a circle to the eye, but it holds a square of half size
    R / 2 ** .25 inside it (a circle would have to be 19% bigger to hold the same square)."""
    out = []
    for k in range(n):
        t = 2 * pi * (k + .5) / n
        c, s_ = cos(t), sin(t)
        out.append((R * (1 if c >= 0 else -1) * abs(c) ** .5, R * (1 if s_ >= 0 else -1) * abs(s_) ** .5))
    return out


def round_limb(shape, stations, axis, n=16):
    """A limb as a hull of squircle rings: `stations` are (position along the axis, R, (u0, v0) centre offset).
    axis 'y': rings in x-z (u = x, v = z); axis 'x': rings in y-z (u = y, v = z)."""
    rings = []
    for at, R, (u0, v0) in stations:
        ring = []
        for u, v in squircle(R, n):
            ring.append((u0 + u, at, v0 + v) if axis == 'y' else (at, u0 + u, v0 + v))
        rings.append(ring)
    shape.hull(rings)


def suckers(shape, axis, positions, R, angles, centre, size=.055):
    """Two rows of suckers on a round limb: at each position along the axis, a small cup on the skin at each of
    `angles` (degrees round the axis; 180 faces -z, the player)."""
    for at in positions:
        for a in angles:
            t = radians(a)
            c, s_ = cos(t), sin(t)
            u = R * (1 if c >= 0 else -1) * abs(c) ** .5
            v = R * (1 if s_ >= 0 else -1) * abs(s_) ** .5
            p = (centre[0] + u, at, centre[1] + v) if axis == 'y' else (at, centre[0] + u, centre[1] + v)
            shape.dome(p, (size, size, size), sides=6, bands=2, sweep=180)


def curl(base, up, out, high, turns=.8, steps=10, start=0.0):
    """Points of a tentacle that rises `high` metres from `base` and curls over toward `out` (a unit vector in x-z),
    the curl tightening toward the tip."""
    pts = []
    for k in range(steps + 1):
        f = k / steps
        a = start + turns * pi * f ** 1.6
        r = high * (1 - .45 * f)
        pts.append((base[0] + out[0] * r * (1 - cos(a)) * .6, base[1] + r * sin(a) * .9 + high * .1 * f,
                    base[2] + out[1] * r * (1 - cos(a)) * .6))
    return pts


# ---------------------------------------------------------------- the obstacles
def pillar_tentacle(world, name, cue, x, z, modkit=True):
    """A tentacle that bursts up through the deck where the game's pillar will rise (x, z): below 4 m a column
    exactly the pillar's width, round, its suckers flush on the face the player comes to; above, it rears on up and
    hooks over, its tip writhing. It is up LEAD seconds before the cue and sinks again after the player is past."""
    p = world.p
    half = (.75 if modkit else .86) / 2
    R = half * 2 ** .25 + .005                                                         # the smallest squircle that holds the pillar
    root = Node(name)
    body = root.child(name + 'Body', at=AWAY)
    skin, pale, red = body.shape(p.iron), body.shape(p.bone), body.shape(p.red)
    # Up to the collider's height a round, ringed column of flesh that holds the pillar inside it (at most 7 cm
    # proud of its faces); two rows of suckers up its near side, a wet highlight up its back edge.
    stations = []
    y = -2.0
    while y <= 4.3:
        stations.append((y, R + (.025 if int(round((y + 2) / .35)) % 2 else 0), (0, 0)))
        y += .35
    round_limb(skin, stations, 'y')
    suckers(pale, 'y', [.4 + k * .45 for k in range(8)], R + .01, (235, 305), (0, 0))
    red.tube((R * .7, -.5, R * .7), (R * .6, 4.0, R * .6), .05, sides=3)
    body.shape(p.moon).tube((-R * .72, -.5, R * .72), (-R * .65, 4.2, R * .65), .03, sides=3)
    top = body.child(name + 'Top', at=(0, 4.0, 0))
    pts = curl((0, 0, 0), None, ((1 if x > 0 else -1) * .35, -.6), 2.4, turns=1.1, steps=8)          # hooking back, away from the player
    limb(top.shape(p.iron), top.shape(p.bone), pts, R, .07, lambda k: (0, -1, 0) if k > 4 else ((1 if x > 0 else -1) * -1, 0, 0), shine=top.shape(p.moon))
    top.tween(name + 'Bursts', [('W', .5)] + [('R', (0, 0, 0), (8, 0, -10), .8), ('R', (8, 0, -10), (-6, 0, 8), .9), ('R', (-6, 0, 8), (0, 0, 0), .8)] * 3)
    low, up = (0, -6.5, 0), (0, 0, 0)
    body.tween(name + 'Bursts', [('T', AWAY, low, .01), ('T', low, up, .35), ('W', PILLAR_LEAD + .25), ('T', up, low, .5), ('T', low, AWAY, .01)])
    _splinters(root, p, name, name + 'Bursts', (0, 0, 0))
    hole = root.child(name + 'Hole', at=(0, .012, 0), scale=.001)
    hole.shape(p.black).lathe((0, 0, 0), (0, .01, 0), ((0, .75), (1, .75)), sides=8)
    hole.tween(name + 'Bursts', [('S', TINY, FULL, .1), ('W', PILLAR_LEAD + 1.0), ('S', FULL, TINY, .1)])
    world.stage(root, name + 'Bursts', cue - PILLAR_LEAD - .35, x, z, wake=3.0, until=cue + 3)


def arch_tentacle(world, name, cue, z, kind='LimboShort', modkit=True):
    """A loop of tentacle that slams down across the deck where the game's bar will rise: its two ends dive through
    the planks where the bar's posts stand, and between them it lies across the lane exactly where the beam is,
    round, 0.75 thick, its underside at the bar's. Its tip curls up beyond the left post. In place LEAD seconds
    before the cue; it heaves up and out of the deck after the player is past."""
    p = world.p
    under = UNDERSIDE[kind]
    if modkit:
        h, post, ends = .375, 1.625, 2.0                                               # the collider: beam half depth, posts, beam ends
    else:
        h, post, ends = .5, 1.68, 2.25                                                 # the Rocks bar the shell has to hide
    R = h * 2 ** .25 + .005
    cy = under + h - (0 if modkit else .03)
    root = Node(name)
    body = root.child(name + 'Body', at=AWAY)
    skin, pale = body.shape(p.iron), body.shape(p.bone)
    # A loop of the beast's arm over the lane: round and ringed, holding the bar's beam inside it (its lowest point
    # 7 cm under the bar's underside), its two ends round columns holding the posts and diving through the deck;
    # beyond the posts it thickens over the shoulders of the loop and runs down outside the lane into the planks.
    count = 14
    stations = [(-ends - .05 + (2 * ends + .1) * k / count, R + (.02 if k % 2 else 0), (cy, 0)) for k in range(count + 1)]
    round_limb(skin, stations, 'x')
    for sign in (-1, 1):
        round_limb(skin, [(-1.5, R, (sign * post, 0)), (cy - .2, R, (sign * post, 0)), (cy + .25, R * .9, (sign * post, 0))], 'y')
        skin.tube((sign * ends, cy + .15, 0), (sign * (ends + .55), cy + .2, 0), R, R * .95, sides=10)       # beyond the collider: free to swell
        skin.tube((sign * (ends + .55), cy + .2, 0), (sign * (ends + .75), -1.2, 0), R * .95, R * .8, sides=10)
    suckers(pale, 'x', [-1.75 + k * .35 for k in range(11)], R + .01, (200, 230), (cy, 0))     # two rows under its near side
    body.shape(p.moon).tube((-ends, cy + R * .93, -R * .3), (ends, cy + R * .93, -R * .3), .03, sides=3)   # the wet shine along its back
    for x in (-1.3, -.4, .5, 1.4):                                                     # rings of hide round it
        body.shape(p.red).tube((x, cy + R * .2, -R * .99), (x, cy + R * .99, -R * .2), .025, sides=3)
    tip = [(-ends - .7, cy + .3, 0), (-ends - .9, cy + 1.2, -.1), (-ends - .8, cy + 2.2, -.2), (-ends - .3, cy + 2.8, -.2), (-ends + .2, cy + 2.6, -.1)]
    limb(skin, pale, tip, R * .8, .06, (1, 0, 0), shine=body.shape(p.moon))
    above = (0, 9.0, 0)
    body.tween(name + 'Slams', [('T', AWAY, above, .01), ('T', above, (0, 0, 0), .22), ('T', (0, 0, 0), (0, -.15, 0), .06), ('T', (0, -.15, 0), (0, 0, 0), .1),
                                ('W', LEAD + .15), ('T', (0, 0, 0), (0, -3.2, 0), .3), ('T', (0, -3.2, 0), AWAY, .01)])
    for sign in (-1, 1):
        _splinters(root, p, f'{name}{"L" if sign < 0 else "R"}', name + 'Slams', (sign * (post + 1.0), 0, 0), wait=.22)
    world.stage(root, name + 'Slams', cue - LEAD - .4, 0, cue * SPEED + .5, wake=3.0, until=cue + 3)


def _splinters(root, p, name, signal, at, wait=0.0):
    """Planks thrown up and out where a tentacle comes through the deck."""
    for k in range(5):
        a = radians(k * 72 + 30)
        piece = root.child(f'{name}Splinter{k}', at=AWAY)
        piece.shape(p.wood).box((0, 0, 0), (.12, .1, .9), rot=euler(y=k * 40))
        out = (at[0] + cos(a) * 2.0, 2.4 + (k % 2), at[2] + sin(a) * 2.0)
        land = (at[0] + cos(a) * 3.0, .05, at[2] + sin(a) * 3.0)
        # Thrown on the event and gone as they land: no wait inside the script (a restart breaks waits).
        piece.tween(signal, [('T', AWAY, (at[0], .2, at[2]), .01), ('T', (at[0], .2, at[2]), out, .35), ('T', out, land, .45),
                             ('T', land, AWAY, .01)])


# ---------------------------------------------------------------- the beast beside the ship
def rears(world, name, at, side, z, slam=1.6, high=15.0):
    """A tentacle rears up out of the sea beside the ship (x = side * 11) to `high`, curling over toward the deck,
    and `slam` seconds later swings down across the rail beside the lane, then slides back into the sea."""
    p = world.p
    root = Node(name)
    pivot = root.child(name + 'Pivot')
    hinge = pivot.child(name + 'Hinge', at=AWAY)
    pts = curl((0, 0, 0), None, (-side * .35, .4), high, turns=.75, steps=11)
    limb(hinge.shape(p.iron), hinge.shape(p.bone), pts, 1.0, .1, (-side, 0, 0), shine=hinge.shape(p.moon))
    hinge.shape(p.red).tube((side * .5, 0, -.6), (side * .2, high * .6, -.6), .12, .05, sides=4)
    deep, up = (0, -high - 2.0, 0), (0, 0, 0)
    hinge.tween(name + 'Rears', [('T', AWAY, deep, .01), ('T', deep, up, .7), ('W', slam - .7), ('W', .9), ('T', up, deep, 1.0), ('T', deep, AWAY, .01)])
    # The slam: the whole limb swings over about its base toward the deck.
    pivot.tween(name + 'Rears', [('W', slam), ('R', (0, 0, 0), (0, 0, side * 14), .35), ('W', .55), ('R', (0, 0, side * 14), (0, 0, 0), .8)])
    spray = root.child(name + 'Spray', at=(0, 0, 0), scale=.001)
    spray.shape(p.moon).lathe((0, 0, 0), (0, 5.0, 0), ((0, 2.2), (.6, 1.4), (1, .2)), sides=7)
    spray.shape(p.white).lathe((0, 0, 0), (0, 1.6, 0), ((0, 3.2), (1, 2.2)), sides=7)
    spray.tween(name + 'Rears', [('S', TINY, FULL, .2), ('S', FULL, (1.2, .1, 1.2), 1.0), ('S', (1.2, .1, 1.2), TINY, .05)])
    world.stage(root, name + 'Rears', at, side * 11.0, z, wake=3.0, until=at + slam + 4, y=SEA)


def grips(world, name, at, side, z, dark_at=None):
    """A tentacle comes up out of the sea beside the ship and over the bulwark on `at`, and stays: it hooks over the
    cap rail, runs down the inside of the bulwark and coils on the deck's edge, its tip curled, well clear of the
    lane (no nearer than 4.6 m)."""
    p = world.p
    root = Node(name)
    body = root.child(name + 'Body', at=AWAY)
    pts = [(side * 9.0, -6.0, -1.0), (side * 8.6, -2.0, -.6), (side * 7.8, .8, -.2), (side * 7.0, 2.3, 0), (side * 6.3, 2.1, .2),
           (side * 5.8, 1.0, .4), (side * 5.4, .35, 1.0), (side * 4.9, .3, 1.9), (side * 4.75, .55, 2.5), (side * 5.0, .8, 2.7)]
    limb(body.shape(p.iron), body.shape(p.bone), pts, .55, .09, lambda k: (0, -1, 0) if k > 3 else (-side, 0, 0), shine=body.shape(p.moon))
    low = (0, -7.0, -2.0)
    script = [('T', AWAY, low, .01), ('T', low, (0, 0, 0), .6), ('T', (0, 0, 0), (0, -.15, 0), .15), ('T', (0, -.15, 0), (0, 0, 0), .2)]
    wait = past(script, at, z + 3.0)
    if dark_at is not None:                             # the last ones are passed only after the picture is black
        wait = min(wait, dark_at + .3 - at - .96)
    body.tween(name + 'Grips', script, restore=wait)
    _splinters(root, p, name, name + 'Grips', (side * 6.2, 0, 0), wait=.5)
    world.stage(root, name + 'Grips', at, 0, z, wake=3.0, until=(z + 10.0) / SPEED)


def eruption(world, name, at, z, count=6):
    """On the drums coming in: the sea bursts up on both sides of the ship and the beast's tentacles rear up out of
    it, higher than the yards, and stay, swaying, while the ship runs on past."""
    p = world.p
    for k in range(count):
        side = -1 if k % 2 == 0 else 1
        dz = 4.0 + 5.0 * k
        n = f'{name}{k}'
        root = Node(n)
        sway = root.child(n + 'Sway')
        body = sway.child(n + 'Body', at=AWAY)
        high = 17.0 + 3.0 * (k % 3)
        pts = curl((0, 0, 0), None, (-side * .6, -.3), high, turns=.7 + .1 * (k % 2), steps=11)
        limb(body.shape(p.iron), body.shape(p.bone), pts, 1.3, .12, (-side, 0, 0), shine=body.shape(p.moon))
        deep = (0, -high - 2.0, 0)
        steps = [('W', k * .08), ('T', AWAY, deep, .01), ('T', deep, (0, 0, 0), .8)]
        body.tween(n + 'Rears', steps, restore=max(past(steps, at, z + dz, margin=8.0), 15.0 - .9))
        sway.tween(n + 'Rears', [('W', 1.0)] + [('R', (0, 0, 0), (4, 0, side * 6), 1.6), ('R', (4, 0, side * 6), (-3, 0, -side * 4), 1.8),
                                                 ('R', (-3, 0, -side * 4), (0, 0, 0), 1.4)] * 3)
        spray = root.child(n + 'Spray', scale=.001)
        spray.shape(p.moon).lathe((0, 0, 0), (0, 7.0, 0), ((0, 3.0), (.6, 2.0), (1, .2)), sides=7)
        spray.tween(n + 'Rears', [('W', k * .08), ('S', TINY, FULL, .25), ('S', FULL, (1.3, .1, 1.3), 1.2), ('S', (1.3, .1, 1.3), TINY, .05)])
        world.stage(root, n + 'Rears', at, side * (13.0 + 2.0 * (k % 2)), z + dz, wake=3.0, until=max(at + 16.5, (z + dz + 12.0) / SPEED), y=SEA)


# ---------------------------------------------------------------- the beast takes the ship, bar by bar
def through_grating(world, name, at, side, z, high=7.0):
    """A tentacle bursts up through a hatch grating beside the lane (x = side * 4.7) and stands writhing, its tip
    hooked over, the grating's timbers thrown up round it."""
    p = world.p
    root = Node(name)
    sway = root.child(name + 'Sway')
    body = sway.child(name + 'Body', at=AWAY)
    pts = curl((0, 0, 0), None, (side * .5, .3), high, turns=1.0, steps=9)
    limb(body.shape(p.iron), body.shape(p.bone), pts, .5, .08, (-side, 0, 0), shine=body.shape(p.moon))
    deep = (0, -high - 1.0, 0)
    script = [('T', AWAY, deep, .01), ('T', deep, (0, 0, 0), .45)]
    body.tween(name + 'Bursts', script, restore=past(script, at, z))
    sway.tween(name + 'Bursts', [('W', .5)] + [('R', (0, 0, 0), (6, 0, side * 8), 1.1), ('R', (6, 0, side * 8), (-5, 0, -side * 5), 1.2),
                                               ('R', (-5, 0, -side * 5), (0, 0, 0), 1.0)] * 2)
    world.put(world.model('PiratesBrokenGrating', _broken_grating), side * 4.7, z)
    _splinters(root, p, name, name + 'Bursts', (0, 0, 0))
    world.stage(root, name + 'Bursts', at, side * 4.7, z, wake=3.0, until=max(at + 8.0, (z + 8.0) / SPEED))


def _broken_grating(node, p):
    wood, black = node.shape(p.wood), node.shape(p.black)
    black.box((0, .01, 0), (1.6, .02, 2.0))
    for k in range(4):
        wood.box((0, 0, 0), (1.6, .08, .12), rot=euler(z=18 + 12 * k, y=20 * k), at=(.2 * (k - 1.5), .3, .5 * (k - 1.5)))


def mast_wrapped(world, name, at, snaps, side, z, high=16.0):
    """The mainmast beside the lane (x = side * 4.9): from `at` a tentacle climbs it in a spiral, coil over coil;
    on `snaps` the mast breaks at the coils and its top falls out over the side, away from the lane, sails and all."""
    p = world.p
    x = side * 4.9
    root = Node(name)
    wood, white = root.shape(p.wood), root.shape(p.white)
    wood.tube((0, 0, 0), (0, 7.0, 0), .42, .38, sides=8)                            # the mast's foot, which stays
    top = root.child(name + 'Top', at=(0, 7.0, 0))
    top.shape(p.wood).tube((0, 0, 0), (0, high - 7.0, 0), .38, .2, sides=8)
    for k, (y, span) in enumerate(((2.5, 6.0), (6.5, 4.6))):
        top.shape(p.wood).tube((-span, y, 0), (span, y, 0), .12, sides=5)
        for j in range(4):
            a, b = -span + .2 + j * (2 * span - .4) / 4, -span + .2 + (j + 1) * (2 * span - .4) / 4
            top.shape(p.white).plate([(a, y - .1, .1), (b, y - .1, .1), (b, y - 3.4, .5), (a, y - 3.4, .5)], .04)
    script = [('R', (0, 0, 0), (0, 0, -side * 15), .25), ('R', (0, 0, -side * 15), (0, 0, -side * 95), .9), ('T', (0, 7.0, 0), (side * 2.0, 1.0, 0), .4)]
    top.tween(name + 'Snaps', script, restore=past(script, snaps, z))
    coil = root.child(name + 'Coil', at=(0, -9.0, 0))
    pts = []
    for k in range(26):                                                             # a spiral up the mast to the break
        f = k / 25
        u = f * 5.5 * pi
        pts.append((cos(u) * .75, .2 + f * 8.0, sin(u) * .75 + (.0 if cos(u) > -2 else 0)))
    pts = [(side * 3.0, -2.0, 0)] + pts
    limb(coil.shape(p.iron), coil.shape(p.bone), pts, .4, .12, lambda k: (0, 0, 0) if k == 0 else (-cos(k * 5.5 * pi / 25) * .0, 0, 0), every=3, shine=coil.shape(p.moon))
    climb = [('T', (0, -9.0, 0), (0, 0, 0), 2.4)]
    coil.tween(name + 'Climbs', climb, restore=past(climb, at, z))
    world.events.append((round(snaps, 4), name + 'Snaps'))
    world.stage(root, name + 'Climbs', at, x, z, wake=8.0, until=max(snaps + 12, (z + 8.0) / SPEED))


def lifts(world, name, at, side, z, cargo='gun'):
    """A tentacle comes up over the rail, wraps a gun (or one of our crew) on the deck beside the lane, lifts it high
    and flings it out over the side."""
    from . import pirates_crowd as K
    from . import pirates_deck as D
    p = world.p
    root = Node(name)
    swing = root.child(name + 'Swing', at=(side * 9.0, -6.0, 0))
    arm = swing.child(name + 'Arm')
    pts = [(0, 0, 0), (-side * .5, 4.0, 0), (-side * 2.0, 6.5, 0), (-side * 3.6, 7.0, 0), (-side * 4.4, 6.0, 0), (-side * 4.6, 5.0, 0)]
    limb(arm.shape(p.iron), arm.shape(p.bone), pts, .7, .2, (0, -1, 0), shine=arm.shape(p.moon))
    held = arm.child(name + 'Held', at=(-side * 4.6, 4.6, 0))
    if cargo == 'gun':
        g = held.child(name + 'Gun', at=(0, -1.0, 0), rot=euler(y=0 if side < 0 else 180))
        D.gun(g, p)
    else:
        f = held.child(name + 'Man', at=(0, -2.1, 0), rot=euler(z=side * 20))
        K.figure(f, p, 'sailor', arms_up=True, body=p.wood)
    # It rises out of the sea with its prize already wrapped (taken off the deck in the dark of the smoke), lifts it
    # high over the rail, holds it a moment, and throws it out over the side.
    script = [('T', (side * 9.0, -12.0, 0), (side * 9.0, -1.0, 0), .8), ('T', (side * 9.0, -1.0, 0), (side * 9.0, 2.5, 0), .9),
              ('W', .8), ('T', (side * 9.0, 2.5, 0), (side * 14.0, -10.0, 0), 1.1)]
    swing.tween(name + 'Lifts', script, restore=past(script, at, z))
    throw = [('W', 2.5), ('R', (0, 0, 0), (0, 0, side * 50), .9)]
    arm.tween(name + 'Lifts', throw, restore=past(throw, at, z))
    world.stage(root, name + 'Lifts', at, 0, z, wake=3.0, until=max(at + 5, (z + 8.0) / SPEED))


def water_sheets(world, name, start, end, every=1.1):
    """The sea comes over the bow and runs back along the deck at the player: sheets of foam-streaked water an inch
    deep sliding toward the eye, one after another, from `start` to `end`."""
    p = world.p
    at, index = start, 0
    while at < end:
        n = f'{name}{index}'
        root = Node(n)
        sheet = root.child(n + 'Sheet', at=AWAY)
        sheet.shape(p.navy).box((0, .03, 0), (11.0, .04, 2.6))
        for x in (-4.0, -1.5, 1.0, 3.5):
            sheet.shape(p.moon).box((x, .06, -1.0 + (x % 2)), (1.6, .02, .2))
        a, b = (0, 0, 22.0), (0, 0, -3.0)
        sheet.tween(n + 'Runs', [('T', AWAY, a, .01), ('T', a, b, 1.6), ('T', b, AWAY, .01)])
        world.stage(root, n + 'Runs', at, 0, at * SPEED + 4.0, wake=2.0, until=at + 2.5)
        index += 1
        at += every


# ---------------------------------------------------------------- the end
def maw(node, p, r=6.5):
    """The beast's mouth, facing -z: four lips one inside another, each a thick ring set deeper than the last and
    ringed with hooked teeth that point in toward the throat, dark flesh between, the throat black; short tendrils
    round the outer lip."""
    lips = [(r, 0.0, p.iron, .75), (r * .78, 1.0, p.red, .6), (r * .57, 2.0, p.iron, .5), (r * .38, 2.9, p.red, .4)]
    for k, (radius, depth, paint, thick) in enumerate(lips):
        segs = 18
        for j in range(segs):
            a0, a1 = 2 * pi * j / segs, 2 * pi * (j + 1) / segs
            node.shape(paint).tube((cos(a0) * radius, sin(a0) * radius, depth), (cos(a1) * radius, sin(a1) * radius, depth), thick, sides=5)
        teeth = 20 - k * 3
        for j in range(teeth):
            a = 2 * pi * (j + .5 * (k % 2)) / teeth
            root_ = (cos(a) * (radius - thick * .5), sin(a) * (radius - thick * .5), depth - .1)
            tip = (cos(a) * radius * .66, sin(a) * radius * .66, depth + .7)
            node.shape(p.bone).tube(root_, tip, .3 - k * .05, .02, sides=4)
        if k < 3:                                                                       # dark flesh between this lip and the next
            inner = lips[k + 1][0]
            for j in range(segs):
                a0, a1 = 2 * pi * j / segs, 2 * pi * (j + 1) / segs
                node.shape(p.black).plate([(cos(a0) * radius, sin(a0) * radius, depth + .3), (cos(a1) * radius, sin(a1) * radius, depth + .3),
                                           (cos(a1) * inner, sin(a1) * inner, lips[k + 1][1] + .3), (cos(a0) * inner, sin(a0) * inner, lips[k + 1][1] + .3)], .05)
    node.shape(p.black).plate([(cos(2 * pi * j / 12) * r * .4, sin(2 * pi * j / 12) * r * .4, 3.4) for j in range(12)], .1)
    for j in range(10):                                                                 # tendrils round the outer lip
        a = 2 * pi * (j + .3) / 10
        base = (cos(a) * (r + .5), sin(a) * (r + .5), -.2)
        tip = (cos(a) * (r + 3.0), sin(a) * (r + 3.0), -1.6)
        node.shape(p.iron).tube(base, tip, .35, .05, sides=4)


def throat(node, p, r=2.9, length=22.0):
    """The throat behind the maw (toward +z): a dark tunnel, ribbed with rings of red flesh and pale teeth set in its
    walls, narrowing as it goes."""
    for k in range(8):
        z = 3.0 + k * length / 8
        radius = r * (1 - .25 * k / 8)
        segs = 14
        for j in range(segs):
            a0, a1 = 2 * pi * j / segs, 2 * pi * (j + 1) / segs
            node.shape(p.red if k % 2 else p.iron).tube((cos(a0) * radius, sin(a0) * radius, z), (cos(a1) * radius, sin(a1) * radius, z), .32, sides=5)
            node.shape(p.black).plate([(cos(a0) * radius * 1.08, sin(a0) * radius * 1.08, z - 1.4), (cos(a1) * radius * 1.08, sin(a1) * radius * 1.08, z - 1.4),
                                       (cos(a1) * radius * 1.08, sin(a1) * radius * 1.08, z + 1.4), (cos(a0) * radius * 1.08, sin(a0) * radius * 1.08, z + 1.4)], .06)
        for j in range(0, segs, 2):
            a = 2 * pi * (j + .5) / segs
            node.shape(p.bone).tube((cos(a) * radius, sin(a) * radius, z), (cos(a) * radius * .7, sin(a) * radius * .7, z + .5), .14, .02, sides=4)


def view_maw(modkit=True):
    from .pirates_palette import Palette
    root = Node('PiratesMawView')
    maw(root.child('M', at=(0, 7.0, 0)), Palette(modkit))
    return root


def bow_breaks(world, name, at, z, length=16.0, heaves=None, dark_at=None):
    """The bow, from `z` on, breaks from the ship at `at` and tips down toward the sea: a section of deck, its
    bulwarks and its bowsprit, hinged at its near edge."""
    p = world.p
    root = Node(name)
    hinge = root.child(name + 'Hinge')
    wood, black = hinge.shape(p.wood), hinge.shape(p.black)
    wood.box((0, -.07, length / 2), (DECK * 2, .14, length))
    for x in range(-6, 7):
        black.box((x * .9, .002, length / 2), (.03, .01, length))
    for sign in (-1, 1):
        wood.box((sign * (DECK + .15), .7, length / 2), (.3, 1.4, length))
        wood.box((sign * (DECK + .45), (1.4 + SEA) / 2, length / 2), (.2, 1.4 - SEA, length))
    wood.tube((0, 2.0, length), (0, 6.0, length + 10.0), .4, .2, sides=6)
    breaks = [('R', (-14, 0, -2), (8, 0, -3), .35), ('R', (8, 0, -3), (30, 0, 4), 1.3)]
    if heaves is None:
        hinge.tween(name + 'Breaks', breaks, restore=(dark_at - at - 1.65 + .4) if dark_at else None)
    else:
        # Before it breaks, the deck ahead heaves up into a slope: the stern is going down, the bow rising. One script
        # on one event for the hinge (heave, hold, break), put back at rest once the picture is black.
        script = [('R', (0, 0, 0), (-9, 0, 2), 1.6), ('R', (-9, 0, 2), (-14, 0, -2), 1.2), ('W', max(.01, at - heaves - 2.8))] + breaks
        hinge.tween(name + 'Heaves', script, restore=max(.3, dark_at + .4 - heaves - sum(step[-1] for step in script)) if dark_at else None)
    world.stage(root, name + 'Breaks', at, 0, z, wake=6.0 + (at - heaves if heaves else 0), until=at + 8)
    if heaves is not None:
        world.events.append((round(heaves, 4), name + 'Heaves'))


def the_end(world, name, rises, under, black, z_under):
    """The maw rises out of the sea dead ahead at `rises`; two tentacles close over the player; at `under` the sea
    comes up over the rail and over the eyes; green light and bubbles; black at `black`. Everything here keeps
    pace with the player from `rises` on, so it closes round the eye however far the player has run."""
    p = world.p
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    end = black + 1.0                                   # the level ends 1.2 s into the black: everything stops inside it
    travel = (end - rises) * SPEED
    ride.tween(name + 'Comes', [('T', AWAY, (0, 0, 0), .01), ('T', (0, 0, 0), (0, 0, travel), end - rises - .06),
                                ('T', (0, 0, travel), AWAY, .01)])
    # The maw, rising ahead and coming on.
    # The maw rises ahead, then closes over the player: on the last blow it comes on at the eye, the rings of
    # teeth sweep past the edges of the view, and the throat's dark rings rush by after them.
    mouth = ride.child(name + 'Maw', at=(0, -9.0, 15.0))
    maw(mouth, p)
    throat(mouth, p)
    swallow = under + .9
    mouth.tween(name + 'Comes', [('T', (0, -9.0, 15.0), (0, 2.6, 14.0), 1.1), ('T', (0, 2.6, 14.0), (0, 2.2, 11.0), under - rises - 1.1),
                                 ('T', (0, 2.2, 11.0), (0, EYE, -1.5), swallow - under), ('T', (0, EYE, -1.5), (0, EYE, -17.0), 1.0)])
    # Two tentacles over the player, from either side, closing.
    # Each rises from the sea beside the ship, arches up and over high above the deck and hooks down; they close in
    # over the player's head, never in front of the eyes, until the sea is over them.
    for sign in (-1, 1):
        arm = ride.child(f'{name}Arm{"L" if sign < 0 else "R"}', at=(sign * 10.0, SEA, 4.0))
        pts = [(0, -1.0, 0), (-sign * .5, 4.0, 0), (-sign * 2.0, 8.5, -.5), (-sign * 4.5, 11.5, -.8), (-sign * 7.5, 12.4, -.6),
               (-sign * 9.6, 11.2, -.2), (-sign * 10.4, 9.6, .2), (-sign * 10.0, 8.6, .4)]
        limb(arm.shape(p.iron), arm.shape(p.bone), pts, 1.1, .14, lambda k: (0, -1, 0) if k > 2 else (-sign, 0, 0), shine=arm.shape(p.moon))
        arm.tween(name + 'Comes', [('R', (0, 0, 0), (0, 0, -sign * 4), under - rises), ('R', (0, 0, -sign * 4), (0, 0, -sign * 10), black - under)])
    # The sea, rising past the eye: a broad surface faced both ways, foam where it is breaking.
    sea = ride.child(name + 'Sea', at=(0, SEA - 1.0, 0))
    sea.shape(p.navy).plate([(-30, 0, -12), (30, 0, -12), (30, 0, 40), (-30, 0, 40)], .08)
    for x in (-7.0, -4.0, 4.0, 7.0):
        sea.shape(p.white).box((x, .1, 8.0), (.8, .1, 30.0))
    sea.tween(name + 'Comes', [('W', under - rises), ('T', (0, SEA - 1.0, 0), (0, .9, 0), .6), ('W', .85), ('T', (0, .9, 0), (0, 3.4, 0), .35)])
    # Under: green light all round, bubbles streaming up past the eye.
    green = ride.child(name + 'Green', scale=.001)
    _lining(green.shape(p.green), 2.8, .2, 3.1, -1.6, 8.0)
    green.tween(name + 'Comes', [('W', under - rises + 1.6), ('S', TINY, FULL, .1)])
    for k in range(10):
        b = ride.child(f'{name}Bubble{k}', at=AWAY)
        b.shape(p.moon).dome((0, 0, 0), (.06 + .02 * (k % 3),) * 3, sides=6, bands=3, sweep=180)
        x, z = (k % 5 - 2) * .55, 1.2 + (k // 5) * 1.1 + (k % 2) * .4
        rise = [('W', under - rises + 1.6 + k * .05), ('T', AWAY, (x, .2, z), .01), ('T', (x, .2, z), (x * 1.3, 4.5, z), 1.1)]
        b.tween(name + 'Comes', rise + [('T', (x * 1.3, 4.5, z), AWAY, .01)])
    dark = ride.child(name + 'Dark', scale=.001)
    _lining(dark.shape(p.black), 2.2, .3, 2.9, -1.0, 6.0)
    dark.tween(name + 'Comes', [('W', black - rises), ('S', TINY, FULL, .1)])
    world.stage(root, name + 'Comes', rises, 0, rises * SPEED, wake=2.0, until=end + 1)


def _lining(shape, w, lo, hi, z0, z1):
    """A box round the eye, every face a plate thick enough to be seen from inside and out."""
    for corners in (((-w, lo, z0), (w, lo, z0), (w, lo, z1), (-w, lo, z1)), ((-w, hi, z0), (w, hi, z0), (w, hi, z1), (-w, hi, z1)),
                    ((-w, lo, z0), (-w, hi, z0), (-w, hi, z1), (-w, lo, z1)), ((w, lo, z0), (w, hi, z0), (w, hi, z1), (w, lo, z1)),
                    ((-w, lo, z0), (w, lo, z0), (w, hi, z0), (-w, hi, z0)), ((-w, lo, z1), (w, lo, z1), (w, hi, z1), (-w, hi, z1))):
        shape.plate(corners, .06)
