"""3. The ship battle: the deck of a ship of the line locked alongside the black ship, at sea, at night.

The deck runs from the gangway out of the cave to the bow: worn planks, bulwarks either side with the guns run out
through their ports, coils of line, gratings, a capstan, the helm on its pedestal just aboard (its wheel spinning
loose), masts where the chart puts a pillar, white sails overhead. On the left, beyond a few metres of black water,
the black ship keeps pace alongside: her rail lined with her crew, her guns firing on the drums, grappling lines
from her rail to ours. Our guns on the left answer one by one as the player comes to them (one recoil, a flash and
smoke out over the water, a slow run-out again). Boarders swing across on ropes from her rigging and land on their
spots. A ball takes our mainmast: it falls across the deck, and the player ducks under it. Then the sea goes still
and the maelstrom opens on the right.
"""
from math import asin, cos, degrees, pi, radians, sin

from ..modelkit import Node, euler
from . import pirates_crowd as K
from . import pirates_ships as B
from ..obstacle_shells import UNDERSIDE
from .pirates_palette import AWAY, FULL, SPEED, TINY
from . import pirates_rigging as G
from .pirates_places import DECK, SEA

RAIL = 1.4                           # the bulwark's cap rail: height over the deck
ALONGSIDE_X, ALONGSIDE_SCALE = -14.8, 1.1
# She rides higher than the sea's surface would put her: from the deck only what is above our bulwark is ever seen,
# and her row of lit gun ports has to show over it.
ALONGSIDE_Y = SEA + 3.4


def _deck(node, p):
    """Eight metres of the deck between the bulwarks: planks with dark seams, the bulwarks and cap rail either side
    with their gun ports and the guns run out, belaying pins, the hull's side falling away to the sea outside."""
    wood, black, iron, bone, white = (node.shape(m) for m in (p.wood, p.black, p.iron, p.bone, p.white))
    wood.box((0, -.07, 0), (DECK * 2, .14, 8.0))
    for x in range(-6, 7):
        black.box((x * .9, .002, 0), (.03, .01, 8.0))                                    # the seams between the planks
    for sign in (-1, 1):
        x = sign * DECK
        wood.box((x + sign * .15, RAIL / 2, 0), (.3, RAIL, 8.0))                         # the bulwark
        wood.box((x + sign * .15, RAIL + .06, 0), (.5, .12, 8.0))                        # its cap rail
        wood.box((x + sign * .45, (RAIL + SEA) / 2, 0), (.2, RAIL - SEA, 8.0))           # the hull's side, down to the sea
        black.box((x + sign * .56, -1.2, 0), (.05, .3, 8.0))                             # a wale
        for z in (-2.0, 2.0):
            black.box((x + sign * .02, .85, z), (.32, .62, .7))                          # the gun port
        for z in (-3.2, -.2, 2.8):
            iron.box((x - sign * .05, 1.0, z), (.06, .05, .5))                           # pins with line belayed
            bone.box((x - sign * .1, .75, z), (.04, .5, .12))
    for z in (-3.0, 1.0):
        bone.lathe((-DECK + .7, 0, z), (-DECK + .7, .25, z), ((0, .35), (1, .3)), sides=6)   # coils of line
        bone.lathe((DECK - .7, 0, z + 2.0), (DECK - .7, .25, z + 2.0), ((0, .35), (1, .3)), sides=6)


def gun(node, p):
    """A gun on its carriage (pointing -x, out of the left side): a black barrel with a swelled breech and muzzle,
    a wooden carriage on four trucks, breeching rope."""
    iron, wood, bone, black = node.shape(p.iron), node.shape(p.wood), node.shape(p.bone), node.shape(p.black)
    iron.lathe((.9, .84, 0), (-1.3, .84, 0), ((0, .24), (.1, .26), (.3, .2), (.9, .16), (1, .2)), sides=7)
    iron.dome((.92, .84, 0), (.14, .14, .14), sides=5, bands=2, sweep=180)
    wood.box((.3, .45, 0), (1.3, .5, .7))
    wood.box((.75, .78, 0), (.35, .2, .6))                                          # the quoin under the breech
    for x in (-.2, .75):
        for z in (-.3, .3):
            black.tube((x, .16, z - .06), (x, .16, z + .06), .16, sides=6)
    bone.tube((.9, .7, -.4), (-.2, .7, -.6), .03, sides=3)
    bone.tube((.9, .7, .4), (-.2, .7, .6), .03, sides=3)


def _helm(node, p):
    """The helm's pedestal (front toward -z): a binnacle beside it with its lamp, the drum the tiller ropes wind on."""
    wood, gold, flame = node.shape(p.wood), node.shape(p.gold), node.shape(p.flame)
    wood.box((0, .7, .15), (.7, 1.4, .4))
    wood.tube((-.6, 1.35, .15), (.6, 1.35, .15), .2, sides=8)
    wood.box((0, .1, .15), (1.3, .2, .8))
    wood.box((-.9, .6, .4), (.45, 1.2, .45))
    flame.box((-.9, 1.32, .4), (.3, .24, .3))
    gold.dome((-.9, 1.44, .4), (.22, .14, .22), sides=6, bands=2, sweep=90)


def wheel(node, p):
    """The wheel itself, facing the player and turning about z: a rim, ten spokes running out past it into handles,
    a brass hub."""
    wood, gold = node.shape(p.wood), node.shape(p.gold)
    for k in range(10):
        a, b = 2 * pi * k / 10, 2 * pi * (k + 1) / 10
        wood.tube((.62 * cos(a), .62 * sin(a), 0), (.62 * cos(b), .62 * sin(b), 0), .045, sides=4)
        wood.tube((0, 0, 0), (.95 * cos(a), .95 * sin(a), 0), .03, .045, sides=4)
    gold.lathe((0, 0, -.08), (0, 0, .08), ((0, .12), (1, .12)), sides=6)


def _capstan(node, p):
    wood, iron = node.shape(p.wood), node.shape(p.iron)
    wood.lathe((0, 0, 0), (0, 1.1, 0), ((0, .5), (.3, .38), (.8, .4), (1, .55)), sides=8)
    for k in range(4):
        a = k * pi / 4
        wood.tube((-cos(a) * 1.1, .95, -sin(a) * 1.1), (cos(a) * 1.1, .95, sin(a) * 1.1), .04, sides=3)
    iron.lathe((0, 1.1, 0), (0, 1.2, 0), ((0, .56), (1, .5)), sides=8)


def _grating(node, p):
    wood, black = node.shape(p.wood), node.shape(p.black)
    wood.box((0, .05, 0), (2.0, .1, 2.4))
    for k in range(-3, 4):
        black.box((k * .25, .102, 0), (.05, .01, 2.2))
        black.box((0, .104, k * .3), (1.8, .01, .05))


def _rigging(node, p, variant=0):
    """What hangs over the deck between the masts the chart stands in the lane: a course yard and a topsail yard
    with white sails set and bellying forward, their sheets, a lantern swinging under the lower yard, and the ratlines
    (shrouds with their rungs) running up from the channels outboard of each side toward the tops, outside the gangways.
    All of it over 7 m or outboard of the gangways (the black ship lies close alongside)."""
    wood, white, bone, iron, flame, black = (node.shape(m) for m in (p.wood, p.white, p.bone, p.iron, p.flame, p.black))
    low = 11.5 + variant * .8
    wood.tube((-7.1, low, 0), (7.1, low, 0), .16, .1, sides=5)
    for k in range(6):                                                               # the course, set, bellying forward
        a, b = -6.6 + k * 2.2, -6.6 + (k + 1) * 2.2
        bend = 1.1 * sin(pi * (k + .5) / 6)
        white.plate([(a, low - .1, .1), (b, low - .1, .1), (b * 1.05, 7.6 + .3 * (k % 2), .3 + bend), (a * 1.05, 7.6 + .3 * ((k + 1) % 2), .3 + bend)], .04)
    wood.tube((-6.0, low + 6.0, 0), (6.0, low + 6.0, 0), .12, .08, sides=5)         # the topsail yard, and the topsail set
    for k in range(5):
        a, b = -5.6 + k * 2.24, -5.6 + (k + 1) * 2.24
        bend = .9 * sin(pi * (k + .5) / 5)
        white.plate([(a, low + 5.9, .1), (b, low + 5.9, .1), (b * 1.15, low + .5, .3 + bend), (a * 1.15, low + .5, .3 + bend)], .04)
    for x in (-6.1, 6.1):
        bone.tube((x, low, 0), (x * .97, low + 6.0, 0), .04, sides=3)                 # sheets
    iron.tube((1.5, low, 0), (1.5, low - 1.6, 0), .02, sides=3)                     # a lantern hung from the yard
    flame.lathe((1.5, low - 2.2, 0), (1.5, low - 1.6, 0), ((0, .14), (.5, .2), (1, .1)), sides=6)
    for sign in (-1, 1):                                                            # the shrouds and their ratlines,
        foot, head = sign * 8.2, sign * 6.2                                         # set up outboard on the channels,
        wood.box((sign * 7.7, .95, 0), (1.5, .16, 7.6))                             # clear of the gangways
        for dz in (-2.4, -1.2, 0.0, 1.2, 2.4):
            black.tube((foot, 1.05, dz * 1.3), (head, low - .2, dz * .5), .035, sides=3)
            black.lathe((foot, .85, dz * 1.3), (foot, 1.25, dz * 1.3), ((0, .12), (.5, .16), (1, .12)), sides=5)   # deadeyes
        for k in range(1, 9):
            f = k / 9
            x, y = foot + (head - foot) * f, 1.05 + (low - 1.25) * f
            black.tube((x, y, -3.1 * (1 - f) - 1.2 * f), (x, y, 3.1 * (1 - f) + 1.2 * f), .02, sides=3)


def _bell(node, p):
    """The ship's bell in its belfry frame beside the rail (face on +x)."""
    wood, gold, bone = node.shape(p.wood), node.shape(p.gold), node.shape(p.bone)
    for z in (-.5, .5):
        wood.box((0, 1.1, z), (.16, 2.2, .16))
    wood.box((0, 2.25, 0), (.3, .2, 1.3))
    gold.lathe((0, 1.35, 0), (0, 2.1, 0), ((0, .34), (.4, .24), (1, .12)), sides=8)
    bone.tube((0, 1.35, 0), (.25, .7, 0), .02, sides=3)


def _clutter(node, p, variant=0):
    """What lies against the bulwark (face on +x): casks, a coil of line, a bucket, shot in a garland, a rammer."""
    wood, bone, iron, black = node.shape(p.wood), node.shape(p.bone), node.shape(p.iron), node.shape(p.black)
    for k, (x, z) in enumerate(((-.3, -.6), (-.35, .2), (-.3, 1.0))[:2 + variant % 2]):
        wood.lathe((x, 0, z), (x, .85, z), ((0, .3), (.5, .35), (1, .3)), sides=7)
        iron.lathe((x, .2, z), (x, .25, z), ((0, .33), (1, .33)), sides=7)
    bone.lathe((.4, 0, -1.4), (.4, .22, -1.4), ((0, .4), (1, .35)), sides=7)
    wood.lathe((.3, 0, 1.6), (.3, .4, 1.6), ((0, .18), (1, .22)), sides=6)
    for k in range(5):
        black.dome((-.1, .05, -2.3 + k * .25), (.11, .11, .11), sides=5, bands=2, sweep=180)
    wood.box((-.2, .25, -2.9), (.3, .5, .3))                                         # a shot locker
    wood.tube((-.3, 0, 2.2), (-.5, 1.8, 2.5), .04, sides=3)                          # a rammer stood against the bulwark


def _sea(node, p):
    """Sixteen metres of the open sea either side of the ship: dark water, moonlit ripples, a line of foam where
    it breaks on the hull."""
    navy, moon, white = node.shape(p.navy), node.shape(p.moon), node.shape(p.white)
    for sign in (-1, 1):
        navy.box((sign * 26.0, SEA, 0), (38.0, .2, 16.0))
        white.box((sign * (DECK + 1.0), SEA + .1, 0), (.6, .1, 16.0))
        for x, z, w in ((11.0, -4.0, 3.0), (17.0, 3.0, 4.0), (24.0, -2.0, 5.0), (14.0, 6.0, 2.0)):
            moon.box((sign * x, SEA + .12, z), (.15, .02, w))


def alongside(world, name, start, end, volleys, leaves):
    """The black ship alongside on the left, keeping pace from `start` to `end`: her crew lining her rail, grapnel
    lines across to ours, a rolling broadside from her starboard side on each of `volleys`; on `leaves` she sheers
    off, out and away into the dark."""
    p = world.p
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    travel = (end - start) * SPEED
    ride.tween(name + 'Rides', [('T', AWAY, (0, 0, 0), .01), ('T', (0, 0, 0), (0, 0, travel), end - start - .02), ('T', (0, 0, travel), AWAY, .01)])
    away = ride.child(name + 'Away')
    ship = away.child(name + 'Ship', at=(ALONGSIDE_X, ALONGSIDE_Y, 6.0), scale=ALONGSIDE_SCALE)
    B.black_ship(ship, p)
    sway = []
    for _ in range(int((end - start) / 6.0)):
        sway += [('R', (0, 0, 0), (.8, 0, -1.6), 3.0), ('R', (.8, 0, -1.6), (0, 0, 0), 3.0)]
    ship.tween(name + 'Rides', sway)
    # The crew along her waist rail, and the grapnel lines from it to ours.
    for k in range(7):
        z = -8.0 + k * 2.6
        crew = ship.child(f'{name}Crew{k}', at=(5.0, 4.4, z), rot=euler(y=90))
        K.figure(crew, p, ('deckhand', 'deckhand', 'brute', 'deckhand', 'deckhand', 'deckhand', 'brute')[k], arms_up=k % 3 == 1)   # skeletons along her rail
    for k, z in enumerate((-6.0, 1.0, 8.0)):
        rail = (ALONGSIDE_X + 5.0 * ALONGSIDE_SCALE, ALONGSIDE_Y + 5.3 * ALONGSIDE_SCALE, 6.0 + z * ALONGSIDE_SCALE)
        ours = (-DECK - .3, RAIL + .15, rail[2] + 1.0)
        away.shape(p.bone).tube(rail, ours, .035, sides=3)
        away.shape(p.iron).box(ours, (.3, .2, .3))
    B.broadside(ship, p, name + 'Fires', 1, [at - start for at in volleys], size=.75, world=world, start=start)
    world.events.append((round(start, 4), name + 'Fires'))
    # Sheering off: she turns away to port and falls astern.
    off = leaves - start
    away.tween(name + 'Leaves', [('T', (0, 0, 0), (-14.0, 0, -12.0), 5.0)])
    world.events.append((round(leaves, 4), name + 'Leaves'))
    world.stage(root, name + 'Rides', start, 0, start * SPEED, wake=1.0, until=end + 1)


def our_gun(world, name, at, z, side=-1):
    """One of our guns on the left, run out through its port: on `at` it fires (a flash and smoke out over the
    water), leaps back inboard on its breeching, and is slowly run out again."""
    p = world.p
    root = Node(name)
    carriage = root.child(name + 'Carriage', at=(0, 0, 0), rot=euler(y=0 if side < 0 else 180))
    gun(carriage, p)
    out, back = (0, 0, 0), (1.4, 0, 0)
    carriage.tween(name + 'Fires', [('T', out, back, .12), ('W', .6), ('T', back, out, 1.4)])
    f = root.child(name + 'Flash', at=(side * 1.6, .84, 0), rot=euler(y=180 if side < 0 else 0), scale=.001)
    B.flash(f, p, 1.1)
    f.tween(name + 'Fires', [('S', TINY, FULL, .06), ('S', FULL, (1.5, 1.5, 1.5), .4), ('S', (1.5, 1.5, 1.5), TINY, .3)])
    world.stage(root, name + 'Fires', at, side * (DECK - 1.1), z, wake=4.0, until=at + 3)


def swings_across(world, index, appears, x, z, kind='deckhand'):
    """A boarder swings down onto its spot on a rope from our yards, where it becomes the enemy on its second. The
    black ship's crew are already on our gangways: the boarder stands on the inner edge of the gangway across the
    waist from its spot (the left one for a spot right of the middle, the right one for a spot left of it), swings
    down across the waist in one second, lands, and is scaled away as the enemy appears; the rope swings back empty.
    The rope's length is what carries the figure from the gangway's height (4 m) to the deck at its spot. Once the
    player is past, everything is put back as it was (a replay starts from rest)."""
    p = world.p
    name = f'PiratesSwing{index}'
    root = Node(name)
    start = 5.4 if x < -.2 else -5.4                                    # where it stands, on the far gangway's edge
    rel = start - x
    high = (rel * rel + 4.05 ** 2) / (2 * 4.05)                         # the rope that drops it 4.05 m over `rel`
    lean = degrees(asin(max(-1.0, min(1.0, rel / high))))              # the rope's angle at the start
    pivot = root.child(name + 'Pivot', at=(0, high, 0), rot=euler(z=lean))
    pivot.shape(p.bone).tube((0, 0, 0), (0, -high + 2.1, 0), .03, sides=3)
    body = pivot.child(name + 'Body', at=(0, -high, 0))
    K.figure(body, p, kind, arms_up=True)
    fired = appears - 1.1
    past = (z + 4.0) / SPEED                                             # the player is past the spot
    over = -.07 * lean
    steps = [('R', (0, 0, lean), (0, 0, over), .95), ('R', (0, 0, over), (0, 0, 0), .05), ('W', .05),
             ('R', (0, 0, 0), (0, 0, .7 * lean), 1.2), ('T', (0, high, 0), AWAY, .01)]
    pivot.tween(name + 'Swings', steps, restore=max(.1, past - fired - 2.26))
    body.tween(name + 'Swings', [('W', .96), ('S', FULL, TINY, .02)], restore=max(.1, past - fired - .98))
    world.stage(root, name + 'Swings', fired, x, z, wake=2.0, until=max(appears + 3, past + 1.0))


def mast_falls(world, name, shot, cue, modkit=True):
    """The mainmast, standing at the left of the deck, is shot through at `shot`: a flash at its foot, and it falls
    to the right across the deck and lands on the casks at the bar's posts, its middle exactly the bar's beam: round,
    0.75 across, its underside at the bar's (1.375 m). The game's bar rises inside it at `cue`."""
    p = world.p
    z = cue * SPEED + .5
    foot_x, pivot_y = -4.6, 1.75
    stump = world.model('PiratesMastStump', lambda node, p: (node.shape(p.wood).tube((0, 0, 0), (0, pivot_y + .3, 0), .4, .36, sides=8),
                                                            node.shape(p.wood).tube((0, pivot_y + .3, 0), (.15, pivot_y + .9, .1), .3, .05, sides=5)))
    world.put(stump, foot_x, z)
    for x in (-1.625, 1.625):                                                            # casks at the bar's posts, there all along
        world.put(world.model('PiratesPostCasks', _post_casks), x, z)
    root = Node(name)
    mast = root.child(name + 'Spar', at=(0, pivot_y, 0))
    wood, white, iron, bone = mast.shape(p.wood), mast.shape(p.white), mast.shape(p.iron), mast.shape(p.bone)
    from .pirates_beast import round_limb, squircle
    h = .375 if modkit else .5
    R = h * 2 ** .25 + .005
    along = -foot_x                                                                     # the lane's middle, along the spar
    cy = UNDERSIDE['LimboShort'] + h - (0 if modkit else .03)
    cx = -(cy - pivot_y)                                                                # in the spar's frame -x is up
    ends = 2.0 if modkit else 2.25
    # The spar: round, and where it lies over the lane just big enough to hold the bar's beam (its lowest point
    # 7 cm under the bar's underside); iron bands round it; beyond the lane it tapers to the masthead.
    round_limb(wood, [(along - ends - .3, R, (cx, 0)), (along + ends + .3, R, (cx, 0))], 'y')
    wood.tube((cx, 0, 0), (cx, along - ends - .3, 0), .42, R, sides=12)
    wood.tube((cx, along + ends + .3, 0), (cx, 18.0, 0), R, .2, sides=12)
    for d in (-1.4, 0.0, 1.4):
        round_limb(iron, [(along + d - .06, R + .02, (cx, 0)), (along + d + .06, R + .02, (cx, 0))], 'y')
    # Wreckage over it, all above the beam or beyond its ends: a broken yard lying across it, a torn sail draped
    # over the top and down its back, shrouds tangled over it and down outside the lane.
    top = cx - R                                                                        # local x of the spar's top
    wood.tube((top - .2, along - 1.8, -.6), (top - .35, along + 1.6, .9), .14, .1, sides=6)
    for k in range(5):
        y0, y1 = along - 1.6 + k * .7, along - 1.6 + (k + 1) * .7
        white.plate([(top - .05, y0, -.1), (top - .05, y1, -.1), (top + .25 + .1 * (k % 2), y1, .7), (top + .3, y0, .75)], .03)
    for d in (-2.6, 2.7):
        bone.tube((top - .1, along + d * .3, -.2), (cx + .2, along + d, .4), .03, sides=3)
        bone.tube((cx + .2, along + d, .4), (cx + 1.7, along + d * 1.05, .8), .03, sides=3)
    for k in range(2):                                                                  # the yards: the lower one shot
        y = 9.0 + k * 5.5                                                               # through, its far arm gone (it
        far = .4 if k == 0 else 6.0 - k * 1.5                                           # would sweep the skids it falls past)
        wood.tube((0, y, -6.0 + k * 1.5), (0, y, far), .14, .09, sides=5)
        white.tube((0, y - .25, -5.6 + k * 1.5), (0, y - .25, far - .4), .3, .22, sides=6)
    wood.tube((0, 9.0, .4), (.25, 9.3, .75), .1, .03, sides=4)                         # its splintered end
    wood.box((0, 7.0, 0), (1.8, .14, 1.6))
    bone.tube((0, 7.0, .7), (-2.0, -1.6, 1.0), .03, sides=3)
    mast.tween(name + 'Falls', [('W', .25), ('R', (0, 0, 0), (0, 0, -40), .7), ('R', (0, 0, -40), (0, 0, -90), .35),
                                ('R', (0, 0, -90), (0, 0, -86), .1), ('R', (0, 0, -86), (0, 0, -90), .1),
                                ('W', cue - shot + 2.0), ('T', (0, pivot_y, 0), AWAY, .01)], restore=.5)
    blast = root.child(name + 'Blast', at=(0, pivot_y, 0), scale=.001)
    B.flash(blast, p, 1.0)
    blast.tween(name + 'Falls', [('S', TINY, FULL, .06), ('S', FULL, (1.6, 1.6, 1.6), .35), ('S', (1.6, 1.6, 1.6), TINY, .3)])
    world.stage(root, name + 'Falls', shot, foot_x, z, wake=8.0, until=cue + 5)


def _post_casks(node, p):
    """Casks smashed under the mast's weight where a bar's post stands: round, bellied, as big as they must be to
    hold the post inside them (at most 7 cm proud of it), staves sprung at the top, hoops of iron."""
    from .pirates_beast import round_limb
    wood, iron = node.shape(p.wood), node.shape(p.iron)
    R = .375 * 2 ** .25 + .005
    round_limb(wood, [(0.0, R, (0, 0)), (.5, R + .04, (0, 0)), (1.0, R, (0, 0)), (1.5, R + .04, (0, 0)), (2.02, R, (0, 0))], 'y')
    for y in (.15, .85, 1.15, 1.85):
        round_limb(iron, [(y - .03, R + .025, (0, 0)), (y + .03, R + .025, (0, 0))], 'y')
    for k in range(6):                                                                  # staves sprung out of the top
        u = radians(k * 60 + 15)
        wood.tube((cos(u) * R * .8, 2.0, sin(u) * R * .8), (cos(u) * R * 1.0, 2.35 + .1 * (k % 2), sin(u) * R * 1.0), .05, .03, sides=3)


def maelstrom(world, name, start, end, x=22.0, radius=14.0):
    """The maelstrom beyond the right rail, keeping pace: a great round wall of water on the far side of it, its top
    curling over in a crest of foam, streaked and turning; the sea inside it sloping away into a dark funnel; a
    green light deep in the throat. The near side is left open, so the wall stands across the sea on the right, the
    ship on its rim."""
    p = world.p
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    travel = (end - start) * SPEED
    ride.tween(name + 'Rides', [('T', AWAY, (0, 0, 0), .01), ('T', (0, 0, 0), (0, 0, travel), end - start - .02), ('T', (0, 0, travel), AWAY, .01)])
    pool = ride.child(name + 'Pool', at=(x, SEA, 10.0))
    spin = pool.child(name + 'Spin')
    navy, moon, white, sea = spin.shape(p.navy), spin.shape(p.moon), spin.shape(p.white), pool.shape(p.sea)
    segs = 24
    for k in range(segs):
        a0, a1 = 2 * pi * k / segs, 2 * pi * (k + 1) / segs
        mid = (a0 + a1) / 2
        if cos(mid) < -.35:                                                           # the near side, toward the ship: open
            continue
        rim = lambda a, r, y: (cos(a) * r, y, sin(a) * r)
        high = 9.0 + 2.5 * sin(3 * mid) ** 2
        navy.plate([rim(a0, radius, 0), rim(a1, radius, 0), rim(a1, radius * 1.04, high), rim(a0, radius * 1.04, high)], .2)   # the wall
        white.plate([rim(a0, radius * 1.04, high), rim(a1, radius * 1.04, high), rim(a1, radius * .95, high + .8), rim(a0, radius * .95, high + .8)], .15)  # its crest
        for j in range(3):                                                            # streaks of foam slanting up the wall
            y0 = 1.0 + j * 2.6
            moon.plate([rim(a0, radius * .99, y0), rim(a1, radius * .99, y0 + 1.6), rim(a1, radius * .99, y0 + 1.9), rim(a0, radius * .99, y0 + .3)], .05)
        navy.plate([rim(a0, radius, 0), rim(a1, radius, 0), rim(a1, 4.0, -9.0), rim(a0, 4.0, -9.0)], .1)               # the slope into the funnel
    sea.dome((0, -9.5, 0), (3.6, 1.2, 3.6), sides=8, bands=2, sweep=180)
    turn = [('R', (0, 0, 0), (0, 120, 0), 4.0), ('R', (0, 120, 0), (0, 240, 0), 4.0), ('R', (0, 240, 0), (0, 360, 0), 4.0)]
    spin.tween(name + 'Rides', turn * int((end - start) / 12.0 + 1))
    world.stage(root, name + 'Rides', start, 0, start * SPEED, wake=1.0, until=end + 1)


def places(world, where, helm_at, beast_from):
    """The deck from the gangway to the bow, the sea either side, gratings, the capstan, the helm; and its
    architecture (pirates_rigging): the gangways, the skids, the breaks with their doors, the hoods and pumps."""
    p = world.p
    start, end = where['deck']
    world.deck_works = G.build(world, where, start + 1.0, min(end, where.get('under', end)), beast_from)
    deck, sea = world.model('PiratesDeck', _deck), world.model('PiratesSea', _sea)
    grating, capstan = world.model('PiratesGrating', _grating), world.model('PiratesCapstan', _capstan)
    guns = world.model('PiratesGun', gun)
    z, index = start, 0
    while z < end:
        world.put(deck, 0, z + 4.0)
        if index % 2 == 0:
            world.put(sea, 0, z + 8.0)
        world.put(world.model(f'PiratesRigging{index % 2}', _rigging, index % 2), 0, z + 4.0)
        if z < beast_from:
            world.put(guns, DECK - 1.1, z + 4.0, yaw=180)                                  # the right side's guns, run out
        if index % 4 == 2 and world.free(4.6, z + 6.0, 1.8):
            world.put(capstan if index % 8 == 2 else grating, 4.6, z + 6.0)
        index += 1
        z += 8.0
    helm_z = start + 10.0
    world.put(world.model('PiratesHelm', _helm), 4.3, helm_z)
    root = Node('PiratesWheel')
    w = root.child('PiratesWheelSpin', at=(0, 1.35, -.12))
    wheel(w, p)
    spin = [('R', (0, 0, 0), (0, 0, 170), .5), ('R', (0, 0, 170), (0, 0, 340), .5), ('R', (0, 0, -20), (0, 0, 160), .6)]
    past = (helm_z + 4.0) / SPEED                                                  # the player is past the helm
    turns = max(1, min(8, int((past - helm_at) / 1.6)))
    w.tween('PiratesWheelSpins', spin * turns, restore=max(.1, past - helm_at - 1.6 * turns))
    world.stage(root, 'PiratesWheelSpins', helm_at, 4.3, helm_z, wake=4.0, until=max(helm_at + 14, past + 1.0))
    world.put(world.model('PiratesBell', _bell), 5.6, start + 22.0, yaw=180)
    clutter = [world.model(f'PiratesClutter{v}', _clutter, v) for v in range(2)]
    z, index = start + 4.0, 0
    while z < end:
        for side in (-1, 1):
            zz = z + (3.0 if side > 0 else 0.0)
            if world.free(side * 5.6, zz, 1.9):
                world.side(clutter[(index + (side > 0)) % 2], side, 5.6, zz)
        index += 1
        z += 7.0


def deck_hit(world, name, at, x, z):
    """A ball from the black ship strikes our bulwark: a flash, a cloud of smoke, planks and splinters thrown up and
    inboard (never into the lane: they fall short of 3.5 m from it)."""
    p = world.p
    side = -1 if x < 0 else 1
    root = Node(name)
    blast = root.child(name + 'Flash', at=(0, 1.2, 0), scale=.001)
    blast.shape(p.flame).dome((0, 0, 0), (.9, 1.0, .9), sides=7, bands=3, sweep=180)
    for k in range(6):
        u = radians(k * 60)
        blast.shape(p.fire).tube((0, 0, 0), (cos(u) * 1.8, 1.0 + .6 * (k % 2), sin(u) * 1.8), .35, .04, sides=4)
    blast.tween(name + 'Hits', [('S', TINY, FULL, .06), ('S', FULL, (1.3, 1.3, 1.3), .3), ('S', (1.3, 1.3, 1.3), TINY, .25)])
    smoke = root.child(name + 'Smoke', at=(side * .4, 1.8, 0), scale=.001)               # smoke, out over the rail
    for k in range(3):
        smoke.shape(p.iron).dome((side * .3 * k, .4 * k, (k - 1) * .4), (.55, .5, .55), sides=6, bands=2, sweep=180)
    smoke.tween(name + 'Hits', [('W', .15), ('S', TINY, (.7, .7, .7), .2), ('S', (.7, .7, .7), (1.2, 1.6, 1.2), 1.2), ('S', (1.2, 1.6, 1.2), TINY, .3)])
    for k in range(6):
        piece = root.child(f'{name}Splinter{k}', at=AWAY)
        piece.shape(p.wood).box((0, 0, 0), (.1, .08, .8), rot=euler(y=k * 33))
        out = (-side * (.6 + .3 * k), 2.6 + (k % 3) * .5, (k - 2.5) * .7)
        land = (-side * (1.0 + .3 * k), .05, (k - 2.5) * 1.1)
        piece.tween(name + 'Hits', [('T', AWAY, (0, 1.2, 0), .01), ('T', (0, 1.2, 0), out, .35), ('T', out, land, .4), ('T', land, AWAY, .01)])
    world.stage(root, name + 'Hits', at, x, z, wake=2.0, until=at + 4)
