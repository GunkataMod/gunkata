"""1. The reactor: a corridor of red laser gates, then a catwalk over the bottomless generator shaft.

The corridor: steel walls 5.2 m out and a ceiling at 7 m, a gate frame at every obstacle and every few metres
between. Each gate holds two curtains of red light that close from its pylons on a beat and open on the next,
over and over as the player comes up, and are open by the time the player is eleven metres off; a gate with one
of the game's pillars or bars in it opens to leave that part burning (the shell, fates_places, is the laser column
or beam that stays). The shaft: the corridor opens onto a catwalk four metres either side of the lane, over a pit
with no floor; the reactor's columns of light rise out of the dark either side, catwalks cross high overhead, the
shaft's walls are tiers of lit galleries. On the drop the destroyers come rolling down the catwalk as wheels and
unfold where they stop. At the end of the shaft a blast door parts.
"""
from math import cos, pi, radians, sin

from ..modelkit import Node, euler
from .fates_palette import AWAY, FULL, SPEED, TINY
from .fates_places import CATWALK

HALF, TOP = 5.2, 7.0                 # the corridor: walls and ceiling
PYLON = 4.55                         # a gate's pylons stand this far out
SHAFT = 19.0                         # the shaft's walls: far off, so that either side of the catwalk is open dark
DOOR_HALF = 6.0


# ---------------------------------------------------------------- the corridor
def _corridor_bay(node, p):
    """Eight metres of one wall of the corridor (face on +x, the wall's face at x = 0) and its half of the ceiling:
    dark plates between ribs, a red emitter slot at the foot, pale lights in the ribs, a lit cornice."""
    steel, black, laser, pale, white = (node.shape(m) for m in (p.steel, p.black, p.laser, p.pale, p.white))
    steel.box((-.6, TOP / 2, 0), (1.2, TOP, 8.0))
    for z in (-3.0, -1.0, 1.0, 3.0):
        black.box((.02, 3.3, z), (.04, 4.4, 1.7))                                   # recessed panels
        white.box((.03, 5.95, z), (.05, .5, 1.7))
    for z in (-4.0, 0.0):
        steel.box((.25, TOP / 2, z), (.5, TOP, .5))                                 # ribs
        pale.box((.51, 3.6, z), (.02, 2.8, .12))
    laser.box((.04, .35, 0), (.04, .1, 7.6))                                         # the emitter slot along the foot
    pale.box((.06, 6.5, 0), (.03, .08, 7.8))
    steel.box((HALF / 2 - .3, TOP + .3, 0), (HALF - .6, .6, 8.0))                     # its half of the ceiling
    pale.box((HALF - 1.4, TOP - .02, 0), (.3, .04, 7.0))


def _corridor_floor(node, p):
    """Eight metres of the corridor's floor: plates, a lit seam either side, a dark centre strip."""
    node.shape(p.steel).box((0, -.2, 0), (HALF * 2, .4, 8.0))
    node.shape(p.black).box((0, .005, 0), (2.4, .01, 7.8))
    for x in (-3.1, 3.1):
        node.shape(p.laser).box((x, .01, 0), (.08, .02, 7.8))
    for z in (-3.95, 0.0):
        node.shape(p.white).box((0, .012, z), (HALF * 2 - .4, .02, .1))


def gate(p, name, signal, cycles, z_open=None, shut=False):
    """A gate frame across the corridor: two pylons at +-PYLON, a lintel, and two curtains of red light that close
    from the pylons toward the middle and open again. `cycles` [(close, open), ...] are seconds after `signal`. The
    curtains rest open (thin to nothing at their pylons)."""
    root = Node(name)
    steel, laser, pale, black = root.shape(p.steel), root.shape(p.laser), root.shape(p.pale), root.shape(p.black)
    for side in (-1, 1):
        x = side * PYLON
        steel.box((x + side * .2, TOP / 2, 0), (.6, TOP, .8))
        black.box((x - side * .11, 2.2, 0), (.04, 4.0, .4))
        laser.box((x - side * .12, 2.2, -.2), (.03, 3.9, .04))                        # the emitter's lit edge
        steel.box((x + side * .35, .3, 0), (.9, .6, 1.2), taper=(.8, .8))
    steel.box((0, TOP - .4, 0), (PYLON * 2 + .8, .8, .8))
    pale.box((0, TOP - .82, -.2), (PYLON * 2 - 1.0, .05, .04))
    laser.box((0, TOP - .82, .0), (PYLON * 2 - 1.2, .04, .5))
    off = (.001, 1, 1)
    for side in (-1, 1):
        curtain = root.child(f'{name}Curtain{"L" if side < 0 else "R"}', at=(side * (PYLON - .15), 0, 0), scale=FULL if shut else off)
        across = -side * (PYLON - .15)
        # A flat sheet of red light from floor to lintel height, as the film's are (it was twelve beams across, and
        # read as lines): a deep red field, a brighter heart across its middle, bright edges at its emitters.
        curtain.shape(p.veil).box((across / 2, 2.22, 0), (abs(across), 3.8, .03))
        curtain.shape(p.haze).box((across / 2, 2.22, -.02), (abs(across), 2.9, .012))
        for y in (.33, 4.11):
            curtain.shape(p.laser).box((across / 2, y, -.006), (abs(across), .025, .036))
        steps, clock = [], 0.0
        if shut:                                                            # it stands shut; drops open; snaps back behind
            open_at, close_at = cycles[0]
            steps = [('W', max(.01, open_at)), ('S', FULL, off, .06), ('W', max(.01, close_at - open_at - .12)), ('S', off, FULL, .06)]
        else:
            for close, open_ in cycles:
                steps += [('W', max(.01, close - clock)), ('S', off, FULL, .06), ('W', max(.01, open_ - close - .12)), ('S', FULL, off, .06)]
                clock = open_
        if steps:
            curtain.tween(signal, steps)
    if shut:                                                                # the hum-flash as it slams shut behind
        flash = root.child(name + 'Flash', at=(0, 2.2, .3), scale=.001)
        flash.shape(p.laser).box((0, 0, 0), (PYLON * 2 - .4, 4.2, .1))
        flash.shape(p.pale).box((0, 0, -.06), (PYLON * 2 - .6, .2, .04))
        open_at, close_at = cycles[0]
        flash.tween(signal, [('W', max(.01, close_at)), ('S', TINY, FULL, .04), ('S', FULL, TINY, .25)])
    return root


def gate_spots(chart, start, end, at_obstacles):
    """Where the gate frames stand: at every obstacle row of the corridor and between them, no more than seven
    metres apart. -> sorted z."""
    marks = sorted(z for z in at_obstacles if start < z < end)
    out, z = [], start + 4.0
    for mark in marks + [end]:
        while mark - z > 7.0:
            z += 6.0
            out.append(z)
        out.append(mark)
        z = mark
    return sorted(set(round(z, 2) for z in out if z < end - 1))


def corridor(world, where, beat):
    """The laser corridor from the start to the shaft. Gates close and open on the beat as the player comes up."""
    p = world.p
    start, end = where['corridor']
    bay, floor_key = world.model('FatesCorridorBay', _corridor_bay), world.model('FatesCorridorFloor', _corridor_floor)
    z = -12.0
    while z < end - 4:
        for side in (-1, 1):
            world.side(bay, side, HALF, z + 4.0)
        world.put(floor_key, 0, z + 4.0)
        z += 8.0
    rows = [float(row['time']) * SPEED + .5 for row in world.chart.beat_data() if row['obstacles']]
    gates = gate_spots(world.chart, 2.0, end, rows)
    # Where and when the droids stand. A solid curtain hides what is beyond it, so there a gate opens before any droid
    # behind it comes into view (2.5 s before he is shot), not only as the player comes up. A see-through curtain
    # (red glass, fates_palette.GATES) shows him through it, as the film's walls show the duel beyond them: it opens
    # as the player comes up, on the beat, and tools/check_sightlines.py does not count the glass as cover.
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    droids = [] if p.see_through else [
        (seconds, seconds * SPEED + reach[target['distance']] + float(target['enemyOffset'].split(',')[2]))
        for seconds, row in world.chart.rows.items() for target in row['targets']]
    for index, z in enumerate(gates):
        # Every gate stands shut, a full-width curtain of red light, five or six of them receding down the hall. Each
        # drops open on the beat when the player is about five metres off, and
        # snaps shut again a beat after the player is through.
        reach_at = (z - 5.0) / SPEED
        behind = [seconds - 2.5 for seconds, stands in droids if stands > z and (seconds - 2.5) * SPEED < z]
        if behind:
            reach_at = min(reach_at, *behind)
        opens = max(.2, (round(reach_at / beat) if not behind or reach_at == (z - 5.0) / SPEED else int(reach_at / beat)) * beat)
        closes = z / SPEED + beat
        first = max(.1, opens - 6.0)
        name = f'FatesGate{index}'
        world.stage(gate(p, name, name + 'Opens', [(opens - first, closes - first)], shut=True), name + 'Opens', first, 0, z,
                    wake=8.0, until=closes + 1)
    # The mouth of the corridor onto the shaft: a frame, and the floor running on into the catwalk.
    world.put(world.model('FatesShaftMouth', _mouth), 0, end)
    return gates


def _mouth(node, p):
    """The end of the corridor on the shaft: a massive frame round the opening (its face toward the player)."""
    steel, laser, pale = node.shape(p.steel), node.shape(p.laser), node.shape(p.pale)
    for side in (-1, 1):
        steel.box((side * (HALF + 2.0), 4.0, .5), (4.0, 14.0, 1.0))
        pale.box((side * (HALF + .1), 3.5, -.02), (.06, 5.0, .04))
    steel.box((0, TOP + 2.5, .5), (HALF * 2 + 8, 5.0, 1.0))
    laser.box((0, TOP + .3, -.02), (HALF * 2 - .4, .08, .04))


# ---------------------------------------------------------------- the generator shaft
def _catwalk(node, p):
    """Eight metres of the catwalk: a steel deck four metres either side of the lane, warning bands along its edges,
    a low rail, trusses under it running down into the dark."""
    steel, black, gold, pale, blue = (node.shape(m) for m in (p.steel, p.black, p.gold, p.pale, p.blue))
    steel.box((0, -.15, 0), (CATWALK * 2, .3, 8.0))
    for x in (-1.1, 1.1):
        black.box((x, .004, 0), (.6, .01, 7.8))
    for side in (-1, 1):
        gold.box((side * (CATWALK - .25), .006, 0), (.3, .012, 8.0))
        blue.box((side * (CATWALK - .02), -.05, 0), (.04, .08, 8.0))
        pale.box((side * (CATWALK - .1), -.32, 0), (.06, .04, 8.0))
        for z in (-3.0, 1.0):
            steel.box((side * (CATWALK + .05), .2, z), (.1, .4, .1))                  # stubs of a rail: a rail hides riders
        steel.box((side * (CATWALK - .4), -1.6, 0), (.2, 2.6, 8.0), taper=(1, 1))              # a girder under each edge
        steel.tube((side * (CATWALK - .4), -.4, -3.6), (side * .6, -2.8, 0), .07, sides=4)     # a truss between them
        steel.tube((side * (CATWALK - .4), -.4, 3.6), (side * .6, -2.8, 0), .07, sides=4)
    steel.box((0, -2.9, 0), (1.4, .3, 8.0))
    pale.box((0, -3.08, 0), (.4, .04, 7.6))
    for side in (-1, 1):                                                   # its lit edges, seen from beside it
        blue.box((side * CATWALK, -.17, 0), (.06, .06, 8.0))


def _shaft_wall(node, p):
    """Sixteen metres of the shaft's wall (face on +x): dark, far taller than the eye can follow, with lit galleries
    in tiers above and below the catwalk and buttresses between."""
    steel, white, pale, blue, laser = (node.shape(m) for m in (p.steel, p.white, p.pale, p.blue, p.laser))
    steel.box((-1.5, -10.0, 0), (3.0, 60.0, 16.0))
    for y in (-24, -20, -16, -12, -8.0, -4.0, .5, 6.0, 11.5, 17.0):
        white.box((.3, y, 0), (1.0, .6, 16.0), taper=(.5, 1))
        (pale if y < 0 else blue).box((.82, y - .1, 0), (.06, .45 if y < 0 else .2, 15.6))     # tiers of light going down
    for z in (-4.0, 4.0):
        steel.profile([(.0, -34), (2.4, -34), (1.3, 2), (2.2, 24), (0, 24)], z - 1.0, z + 1.0, axis='z', bevel=.2)
        laser.box((1.5, 3.0, z), (.05, 6.0, .2))
    for z, y in ((-6.0, 3.0), (2.0, 8.6), (6.5, -2.4), (-1.0, -7.6), (5.0, 14.2), (-6.5, 13.4)):
        pale.box((.06, y, z), (.04, 1.1, 1.8))


def _light_column(node, p, high=26.0, low=-40.0):
    """One of the reactor's columns of light: a shaft of pale energy rising out of the pit, held in steel collars."""
    pale, blue, steel, white = node.shape(p.pale), node.shape(p.blue), node.shape(p.steel), node.shape(p.white)
    pale.tube((0, low, 0), (0, high, 0), 1.6, sides=10)                             # the light itself
    for turn in range(6):                                                           # threads of blue running in it
        a = radians(turn * 60 + 15)
        blue.box((cos(a) * 1.61, (low + high) / 2, sin(a) * 1.61), (.08, high - low, .08))
    for k, y in enumerate((-30.0, -22.0, -15.0, -9.0, -4.0)):            # collars of light going down: dimmer with depth
        (pale, blue, blue, white, steel)[4 - k].lathe((0, y - .25, 0), (0, y + .25, 0), ((0, 3.2 - k * .1), (1, 3.2 - k * .1)), sides=12)
    for y in (-14.0, -5.0, 4.5, 13.0, 21.0):
        steel.lathe((0, y - .8, 0), (0, y + .8, 0), ((0, 1.9), (.25, 2.3), (.75, 2.3), (1, 1.9)), sides=10)
        white.lathe((0, y - .05, 0), (0, y + .05, 0), ((0, 2.34), (1, 2.34)), sides=10)
        for turn in range(4):
            a = radians(45 + turn * 90)
            steel.box((cos(a) * 2.7, y, sin(a) * 2.7), (.8, .5, .5), rot=euler(y=-45 - turn * 90))


def _bridge(node, p, span=24.0):
    """A catwalk across the shaft high overhead (along x), ten metres up."""
    steel, pale, gold = node.shape(p.steel), node.shape(p.pale), node.shape(p.gold)
    steel.box((0, 10.0, 0), (span, .4, 2.2))
    steel.box((0, 9.3, 0), (span, 1.0, .3))
    gold.box((0, 10.21, -1.0), (span, .02, .14))
    pale.box((0, 9.75, -1.12), (span - 2, .06, .03))
    for x in range(-int(span / 2) + 2, int(span / 2) - 1, 4):
        steel.box((x, 10.7, -1.0), (.08, 1.0, .08))


def _side_deck(node, p):
    """A lower catwalk platform at the edge of the shaft (face on +x): a deck on brackets, consoles, a lamp."""
    steel, pale, laser, white = node.shape(p.steel), node.shape(p.pale), node.shape(p.laser), node.shape(p.white)
    steel.box((1.8, -.15, 0), (3.6, .3, 6.0))
    steel.box((.6, -1.4, 0), (1.2, 2.2, 5.0), taper=(.3, 1))
    for z in (-2.0, .5):
        steel.box((1.0, .6, z), (.6, 1.2, 1.0), taper=(.8, .7))
        laser.box((1.32, 1.0, z), (.02, .2, .6))
        white.box((1.31, .55, z), (.02, .3, .7))
    pale.box((3.55, .02, 0), (.04, .04, 6.0))


def _pipes(node, p):
    """A bundle of pipes along the wall of the shaft (face on +x), with valves."""
    steel, gold, blue = node.shape(p.steel), node.shape(p.gold), node.shape(p.blue)
    for y, r in ((-1.2, .35), (-.2, .3), (.7, .22)):
        steel.tube((0, y, -8.0), (0, y, 8.0), r, sides=8)
    for z in (-5.0, 3.0):
        gold.lathe((0, -1.6, z), (0, 1.2, z), ((0, .45), (1, .45)), sides=8)
        blue.box((.46, -.2, z), (.02, .4, .2))


def _deep_crossing(node, p, span=34.0):
    """A catwalk crossing the shaft far below the lane (along x), lit along its edges: what shows the drop."""
    steel, blue, pale, laser = node.shape(p.steel), node.shape(p.blue), node.shape(p.pale), node.shape(p.laser)
    for y, k in ((-7.0, 1.0), (-15.0, .8)):
        steel.box((0, y, 0), (span, .4, 2.0 * k))
        blue.box((0, y + .22, -1.0 * k), (span, .05, .05))
        blue.box((0, y + .22, 1.0 * k), (span, .05, .05))
        for x in range(-int(span / 2) + 2, int(span / 2) - 1, 3):
            pale.box((x, y - .25, 0), (.3, .06, .3))



def column_pulses(world, name, x, z, beats, high=26.0, low=-30.0):
    """Rings of light that climb one of the reactor's columns, one leaving the depths on each of `beats` (seconds)
    and rising past the catwalk to the top in a second and a half: the reactor's pulse, on the kick."""
    p = world.p
    root = Node(name)
    first = beats[0]
    rings = 4
    for k in range(rings):
        ring = root.child(f'{name}Ring{k}', at=(0, low, 0))
        ring.shape(p.blue).lathe((0, -.3, 0), (0, .3, 0), ((0, 2.0), (.5, 2.35), (1, 2.0)), sides=10)
        mine = beats[k::rings]
        steps, clock = [], 0.0
        for at in mine:
            steps += [('W', max(.01, at - first - clock - .9)), ('T', (0, low, 0), (0, high, 0), 1.8)]
            clock = at - first + .9
        ring.tween(name + 'Beats', steps)
    world.stage(root, name + 'Beats', first - .9, x, z, wake=2.0, until=beats[-1] + 2)


def _ring_frame(node, p, radius=7.5):
    """A great ring of the generator standing over the catwalk (in the x-y plane, its centre 3 m up): steel segments,
    a band of blue light round its inner face, clamps where it meets the catwalk's girders, lamps at its quarters."""
    steel, blue, pale, laser = node.shape(p.steel), node.shape(p.blue), node.shape(p.pale), node.shape(p.laser)
    cy, steps = 3.0, 24
    for index in range(steps):
        a, b = 2 * pi * index / steps, 2 * pi * (index + 1) / steps
        q = lambda angle, r: (r * cos(angle), cy + r * sin(angle), 0)
        steel.plate([q(a, radius), q(b, radius), q(b, radius + 1.1), q(a, radius + 1.1)], 1.2)
        if index % 2 == 0:
            blue.plate([(x, y, -.62) for x, y, _ in (q(a, radius + .2), q(b, radius + .2), q(b, radius + .5), q(a, radius + .5))], .04)
    for turn in (45, 135, 225, 315):
        a = radians(turn)
        pale.box((cos(a) * (radius + .55), cy + sin(a) * (radius + .55), -.64), (.6, .6, .06))
    for side in (-1, 1):
        x = side * (CATWALK + .4)
        steel.box((x, -1.5, 0), (1.0, 3.0, 1.4))
        laser.box((x, -.4, -.72), (.6, .08, .04))


def cargo_lift(world, name, at, side, z, figures=6, seconds=7.0):
    """A cargo platform rising out of the pit beside the catwalk with a squad of battle droids standing on it (props,
    in the scenery's paints), up past the catwalk and on out of sight above."""
    from .fates_crowd import figure
    p = world.p
    root = Node(name)
    lift = root.child(name + 'Lift', at=AWAY)
    lift.shape(p.steel).box((0, -.25, 0), (4.2, .5, 5.0))
    lift.shape(p.gold).box((0, .01, -2.45), (4.0, .02, .2))
    lift.shape(p.blue).box((0, -.52, 0), (4.3, .06, 5.1))
    for sx in (-1, 1):
        lift.shape(p.steel).box((sx * 2.0, 2.5, 2.3), (.25, 5.5, .25))
    lift.shape(p.steel).box((0, 5.2, 2.3), (4.2, .3, .3))
    for k in range(figures):
        droid = lift.child(f'{name}Droid{k}', at=((k % 3 - 1) * 1.2, 0, (k // 3) * 1.5 - .8), rot=euler(y=-90 * side))
        figure(droid, p)
    low, high = (0, -14.0, 0), (0, 16.0, 0)
    lift.tween(name + 'Rises', [('T', AWAY, low, .01), ('T', low, (0, -1.0, 0), seconds * .45), ('T', (0, -1.0, 0), (0, .6, 0), seconds * .2),
                                ('T', (0, .6, 0), high, seconds * .35), ('T', high, AWAY, .01)])
    world.stage(root, name + 'Rises', at, side * 8.6, z, wake=2.0, until=at + seconds + 1)


def deep_patrol(world, name, at, z, y=-7.0, seconds=9.0, count=5, side=1):
    """A squad of battle droids marching across the shaft on a catwalk far below the player (scenery)."""
    from .fates_crowd import figure
    p = world.p
    root = Node(name)
    walk = root.child(name + 'Walk', at=AWAY)
    for k in range(count):
        droid = walk.child(f'{name}Droid{k}', at=(-k * 1.3 * side, 0, (k % 2) * .5), rot=euler(y=90 * side))
        figure(droid, p)
    a, b = (-side * 18.0, y + .2, 0), (side * 18.0, y + .2, 0)
    walk.tween(name + 'Marches', [('T', AWAY, a, .01), ('T', a, b, seconds), ('T', b, AWAY, .01)])
    world.stage(root, name + 'Marches', at, 0, z, wake=2.0, until=at + seconds + 1)


def _round_pit(node, p, radius=7.0):
    """The round pit at the end of the catwalk (centred on its own origin): a wide ring of deck round a bottomless
    hole, a lit rim, a red glow far down in it."""
    steel, blue, laser, pale = node.shape(p.steel), node.shape(p.blue), node.shape(p.laser), node.shape(p.pale)
    for k in range(20):
        a, b = 2 * pi * k / 20, 2 * pi * (k + 1) / 20
        q = lambda angle, r, y=0.0: (r * cos(angle), y, r * sin(angle))
        steel.plate([q(a, radius), q(b, radius), q(b, radius + 2.6), q(a, radius + 2.6)], .4)
        blue.tube((radius * cos(a), .02, radius * sin(a)), (radius * cos(b), .02, radius * sin(b)), .06, sides=3)
        laser.tube((radius * .8 * cos(a), -14.0, radius * .8 * sin(a)), (radius * .8 * cos(b), -14.0, radius * .8 * sin(b)), .3, sides=3)


def shaft(world, where):
    """The shaft: the catwalk, the walls, the columns of light, the bridges overhead, decks and pipes below."""
    start, end = where['shaft']
    walk = world.model('FatesCatwalk', _catwalk)
    z = start
    while z < end + 4:
        world.put(walk, 0, z + 4.0)
        z += 8.0
    wall = world.model('FatesShaftWall', _shaft_wall)
    z = start + 8.0
    while z < end + 8:
        for side in (-1, 1):
            world.side(wall, side, SHAFT, z)
        z += 16.0
    column, bridge = world.model('FatesLightColumn', _light_column), world.model('FatesOverBridge', _bridge)
    deck, pipes = world.model('FatesSideDeck', _side_deck), world.model('FatesPipes', _pipes)
    index = 0
    z = start + 10.0
    while z < end - 4:
        side = -1 if index % 2 == 0 else 1
        world.put(column, side * 9.6, z)                                   # a column of light every twelve metres, side to side
        if index % 2 == 0:
            world.put(bridge, 0, z + 6.0)
        world.side(deck, -side, 8.2, z + 4.0, y=-3.5 - 2.0 * (index % 3))
        world.side(pipes, side, 12.6, z + 6.0, y=-2.0 + (index % 3) * 3.0)
        world.put(world.model('FatesDeepCrossing', _deep_crossing), 0, z + 2.0)
        if index % 3 == 1:
            world.put(world.model('FatesRingFrame', _ring_frame), 0, z + 8.0)
        index += 1
        z += 12.0


# ---------------------------------------------------------------- the destroyers that roll in
WHEEL = .85                          # the rolled-up destroyer's radius


def wheel(node, p, name):
    """A destroyer rolled up into a wheel: a rim of copper plates round curled limbs, its head tucked in the hub.
    Two halves (left and right), so it can open as it unfolds."""
    halves = []
    for side in (-1, 1):
        half = node.child(f'{name}Half{"L" if side < 0 else "R"}')
        inner = half.child(f'{name}Half{"L" if side < 0 else "R"}Body')
        copper, black, laser = inner.shape(p.red), inner.shape(p.black), inner.shape(p.laser)
        x0, x1 = (0, side * .3)
        for index in range(12):                                          # the rim: twelve plates
            a, b = index * 2 * pi / 12, (index + 1) * 2 * pi / 12
            out = [(x0, WHEEL * cos(a), WHEEL * sin(a)), (x1, WHEEL * cos(a), WHEEL * sin(a)),
                   (x1, WHEEL * cos(b), WHEEL * sin(b)), (x0, WHEEL * cos(b), WHEEL * sin(b))]
            copper.plate(out, .09)
        # The destroyer curled up: its arched spine is the rim (plates above), the legs folded in across the face,
        # a cannon tucked along each side, the crest lights round the rim.
        copper.tube((x1 * .9, 0, 0), (x1 * .95, 0, 0), WHEEL * .88, sides=12)           # the shell's underside, copper
        for turn in (20, 140, 260):                                                     # three legs folded in, claws at the hub
            a = radians(turn)
            black.tube((x1 * 1.05, cos(a) * .7, sin(a) * .7), (x1 * 1.05, cos(a + 1.6) * .25, sin(a + 1.6) * .25), .05, sides=4)
        copper.tube((x1 * 1.0, -.2, -.5), (x1 * 1.0, -.2, .45), .07, sides=6)          # a cannon tucked along the side
        copper.tube((x1, 0, 0), (x1 * 1.15, 0, 0), .16, sides=8)
        laser.box((x1 * 1.16, 0, 0), (.02, .14, .05))                                  # the eye slit
        for turn in (60, 100, 140, 180):                                                # the crest lights on the rim
            a = radians(turn)
            laser.box((x1 * .5, cos(a) * (WHEEL + .05), sin(a) * (WHEEL + .05)), (.1, .08, .08))
        halves.append((half, inner, side))
    return halves


def roll_in(world, index, appears, x, z, seconds=1.8):
    """A destroyer comes rolling up the catwalk from beside and just ahead of the player, overtakes, swings in to its
    spot twelve metres ahead and stops there as the enemy appears (the pop-in's own second), opening up as it does.
    -> nothing; staged on `world`."""
    p = world.p
    name = f'FatesRoller{index}'
    root = Node(name)
    move = root.child(name + 'Move', at=AWAY)
    spin = move.child(name + 'Spin')
    halves = wheel(spin, p, name)
    start = appears - seconds
    # It stops a fifth of a second before the destroyer appears, opens and is gone as it does: nothing of the wheel
    # stands round the figure (an arrival effect stands behind the figure, never around it).
    roll = seconds - .2
    side = -1 if x < 0 else 1 if x > 0 else (1 if index % 2 else -1)
    # Relative to the spot: the player is (12 + 3 * seconds) metres back when it starts; it starts 2.5 m ahead of
    # the player and out at the catwalk's edge, then swings in.
    first = (side * 1.5 - x, WHEEL, -(12.0 + SPEED * seconds) + 2.5)
    bend = (side * 1.5 - x, WHEEL, -4.0)
    run = abs(first[2]) + 1.0
    move.tween(name + 'Rolls', [('T', AWAY, first, .01), ('T', first, bend, (roll - .01) * .7), ('T', bend, (0, WHEEL, 0), (roll - .01) * .3),
                                ('W', .2), ('T', (0, WHEEL, 0), AWAY, .01)])
    turns = -run / (2 * pi * WHEEL) * 360.0
    steps, angle = [], 0.0
    pieces = max(1, int(abs(turns) // 150) + 1)
    for _ in range(pieces):
        nxt = angle - turns / pieces
        steps.append(('R', (angle, 0, 0), (nxt, 0, 0), (roll - .01) / pieces))
        angle = nxt
    spin.tween(name + 'Rolls', [('W', .01)] + steps)
    for half, inner, side in halves:                                     # it opens on its spot and is gone as the destroyer appears
        half.tween(name + 'Rolls', [('W', roll), ('R', (0, 0, 0), (0, 0, -side * 70), .16)])
        inner.tween(name + 'Rolls', [('W', roll + .02), ('S', FULL, TINY, .16)])
    shrink = root.child(name + 'Spark', at=(0, WHEEL + .3, 1.2), scale=.001)
    shrink.shape(p.laser).dome((0, 0, 0), (.9, .9, .9), sides=7, bands=2, sweep=180)
    shrink.shape(p.pale).dome((0, 0, 0), (.5, .5, .5), sides=6, bands=2, sweep=180)
    shrink.tween(name + 'Rolls', [('W', roll), ('S', TINY, FULL, .06), ('S', FULL, TINY, .25)])
    world.stage(root, name + 'Rolls', start, x, z, wake=2.0, until=appears + 3)


def view_wheel(modkit=True):
    from .fates_palette import Palette
    root = Node('FatesWheelView')
    wheel(root.child('W', at=(0, WHEEL, 0)), Palette(modkit), 'W')
    return root


# ---------------------------------------------------------------- the blast door
def blast_door(world, name, z, opens, seconds=1.4):
    """The blast door at the end of the shaft: a massive frame with two leaves that part sideways. Opens at `opens`."""
    p = world.p
    root = Node(name)
    steel, laser, pale, gold, black = (root.shape(m) for m in (p.steel, p.laser, p.pale, p.gold, p.black))
    for side in (-1, 1):
        steel.box((side * (DOOR_HALF + 4.0), 3.0, 0), (8.0, 30.0, 2.0))
        gold.box((side * (DOOR_HALF + .3), 3.0, -1.02), (.3, 9.0, .04))
        laser.box((side * (DOOR_HALF + .9), 4.0, -1.04), (.08, 6.0, .04))
    steel.box((0, 13.0, 0), (DOOR_HALF * 2 + 2, 8.0, 2.0))
    steel.box((0, -10.0, 0), (DOOR_HALF * 2 + 2, 20.0, 2.0))
    pale.box((0, 8.6, -1.02), (DOOR_HALF * 2, .1, .04))
    for side in (-1, 1):
        leaf = root.child(f'{name}Leaf{"L" if side < 0 else "R"}')
        s = leaf.shape(p.steel)
        s.box((side * DOOR_HALF / 2, 4.5, 0), (DOOR_HALF, 9.0, .8))
        for y in (1.5, 3.5, 5.5, 7.5):
            leaf.shape(p.black).box((side * DOOR_HALF / 2, y, -.42), (DOOR_HALF - .6, .5, .04))
        leaf.shape(p.gold).box((side * .15, 4.5, -.43), (.3, 8.6, .04))
        leaf.shape(p.laser).box((side * DOOR_HALF / 2, 8.4, -.44), (DOOR_HALF - .8, .1, .03))
        out = (side * (DOOR_HALF + .4), 0, 0)
        leaf.tween(name + 'Opens', [('T', (0, 0, 0), (side * .12, 0, 0), .2), ('W', .15), ('T', (side * .12, 0, 0), out, seconds)])
    world.stage(root, name + 'Opens', opens, 0, z, wake=8.0, until=z / SPEED + 2)
