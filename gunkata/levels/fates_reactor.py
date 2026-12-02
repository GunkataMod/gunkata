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

from ..modelkit import Node, Shape, euler
from .fates_palette import AWAY, FULL, SPEED, TINY, awake, behind, passed
from .fates_places import CATWALK, FIRST_SIGNAL

HALF, TOP = 5.2, 7.0                 # the corridor: walls and ceiling
BAYS = 12                            # the corridor's bays, eight metres each, back from the mouth onto the shaft
SHUT_AHEAD = 14.0                   # s before it opens that a gate shuts: the player is ~47 m off, past the draw depth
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


def _corridor_door(node, p):
    """A doorway in the corridor's wall (face on +x, the wall's face at x = 0): a dark opening 1.6 m wide and 2.6 m
    tall in a deep steel frame standing 1.25 m proud of the wall, lit edges on its jambs and under its lintel, a red
    emitter slot at its sill. A droid standing beside the wall stands in front of it, as if he came out of it."""
    steel, black, pale, laser = (node.shape(m) for m in (p.steel, p.black, p.pale, p.laser))
    black.box((.03, 1.3, 0), (.06, 2.6, 1.6))
    for z in (-1.0, 1.0):
        steel.box((.62, 1.6, z), (1.24, 3.2, .4))
        pale.box((1.25, 1.35, z), (.02, 2.1, .06))
    steel.box((.62, 2.9, 0), (1.24, .6, 2.4))
    pale.box((.7, 2.59, 0), (.8, .02, 1.5))
    laser.box((.07, .05, 0), (.08, .04, 1.5))


def _corridor_floor(node, p):
    """Eight metres of the corridor's floor: plates, a lit seam either side, a dark centre strip."""
    node.shape(p.steel).box((0, -.2, 0), (HALF * 2, .4, 8.0))
    node.shape(p.black).box((0, .005, 0), (2.4, .01, 7.8))
    for x in (-3.1, 3.1):
        node.shape(p.laser).box((x, .01, 0), (.08, .02, 7.8))
    for z in (-3.95, 0.0):
        node.shape(p.white).box((0, .012, z), (HALF * 2 - .4, .02, .1))


def gate(p, name, shuts, opens, flash):
    # `shuts` None: the gate stands open from the start (it would open as the level starts); only its flash fires.
    """A gate frame across the corridor: two pylons at +-PYLON, a lintel, and two curtains of red light that close
    from the pylons toward the middle. -> (root, [(seconds, event id)]).

    Three moments, each its own event (no script waits: docs/worlds.md, "Set pieces must survive a restart"): at
    `shuts` the curtains stand shut (far down the hall), at `opens` they drop open as the player comes up, and at
    `flash` (a beat after the player is through) the hum-flash shows behind. A curtain is two nodes: the outer one
    rests open (thin to nothing at its pylon) and its `Shuts` event puts it at full width; the inner one rests at full
    width and its `Opens` event thins it to nothing, for good. Each event puts a constant value, so applying one twice,
    late, or after a run that stopped part-way gives the same picture; and whatever a previous run left, a curtain is
    open once its `Opens` has fired, so a wall with no obstacle behind it never stands where the player runs."""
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
        letter = "L" if side < 0 else "R"
        curtain = root.child(f'{name}Curtain{letter}', at=(side * (PYLON - .15), 0, 0), scale=off)
        sheet = curtain.child(f'{name}Curtain{letter}Sheet')
        if shuts is not None:
            curtain.tween(name + 'Shuts', [('S', FULL, FULL, .01)])
            sheet.tween(name + 'Opens', [('S', off, off, .01)])
        across = -side * (PYLON - .15)
        # A flat sheet of red light from floor to lintel height, as the film's are (it was twelve beams across, and
        # read as lines): a deep red field, a brighter heart across its middle, bright edges at its emitters.
        sheet.shape(p.veil).box((across / 2, 2.22, 0), (abs(across), 3.8, .03))
        sheet.shape(p.haze).box((across / 2, 2.22, -.02), (abs(across), 2.9, .012))
        for y in (.33, 4.11):
            sheet.shape(p.laser).box((across / 2, y, -.006), (abs(across), .025, .036))
    flare = root.child(name + 'Flash', at=(0, 2.2, .3), scale=.001)                  # the hum-flash behind the player
    flare.shape(p.laser).box((0, 0, 0), (PYLON * 2 - .4, 4.2, .1))
    flare.shape(p.pale).box((0, 0, -.06), (PYLON * 2 - .6, .2, .04))
    flare.tween(name + 'Flash', [('S', TINY, FULL, .04), ('S', FULL, TINY, .25)])
    events = [(round(flash, 4), name + 'Flash')]
    if shuts is not None:
        events = [(round(shuts, 4), name + 'Shuts'), (round(opens, 4), name + 'Opens')] + events
    return root, events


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
    # Eight-metre bays laid back from the mouth, so that the floor and the walls run right up to it.
    z = end - 8.0 * BAYS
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
        # drops open on the beat when the player is about five metres off, and flashes a beat after the player is
        # through.
        reach_at = (z - 5.0) / SPEED
        behind = [seconds - 2.5 for seconds, stands in droids if stands > z and (seconds - 2.5) * SPEED < z]
        if behind:
            reach_at = min(reach_at, *behind)
        opens = max(.2, (round(reach_at / beat) if not behind or reach_at == (z - 5.0) / SPEED else int(reach_at / beat)) * beat)
        closes = z / SPEED + beat
        # It shuts when the player is still SHUT_AHEAD seconds of running from where it opens (beyond the draw
        # depth), or at FIRST_SIGNAL for the gates near the start; the flash shows a beat after the player is through.
        first = max(FIRST_SIGNAL, opens - SHUT_AHEAD)
        name = f'FatesGate{index}'
        # A gate that would open as the level starts stands open from the start: only its flash fires.
        root, events = gate(p, name, first if opens >= FIRST_SIGNAL + .5 else None, opens, closes)
        world.stage(root, None, events[0][0], 0, z, wake=8.0, until=awake(closes + 1.0))
        world.events.extend(events)
    # The mouth of the corridor onto the shaft: a frame, and the floor running on into the catwalk.
    world.put(world.model('FatesShaftMouth', _mouth), 0, end)
    world.reactor_gates = gates                  # tier_catwalks keeps its doorways clear of the gates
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



def column_pulses(world, name, x, z, beats, high=26.0, low=-30.0, rise=1.19):
    """Rings of light that climb one of the reactor's columns, one leaving the depths for each of `beats` (seconds),
    passing the catwalk on the beat and reaching the top in a little over a second: the reactor's pulse, on the kick.

    One ring to each beat, each its own event: it rises and drops back into the depths in one 1.2 s script, so a
    restart part-way leaves no ring running on into the next run (docs/worlds.md, "Set pieces must survive a
    restart"); the four rings that cycled through a 7-10 s script with waits did."""
    p = world.p
    root = Node(name)
    lead = rise * -low / (high - low)                   # seconds from leaving the depths to passing the catwalk (y 0)
    for k, at in enumerate(beats):
        ring = root.child(f'{name}Ring{k}', at=(0, low, 0))
        ring.shape(p.blue).lathe((0, -.3, 0), (0, .3, 0), ((0, 2.0), (.5, 2.35), (1, 2.0)), sides=10)
        signal = f'{name}Beat{k}'
        ring.tween(signal, [('T', (0, low, 0), (0, high, 0), rise), ('T', (0, high, 0), (0, low, 0), .01)])
        world.events.append((round(at - lead, 4), signal))
    world.stage(root, None, beats[0] - lead, x, z, wake=2.0, until=beats[-1] + 4)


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
    """A destroyer curled up into its wheel, as in the film, and so visibly the droid that unfolds from it: its
    ribbed back plates closed into the rim (the same plates as the enemy's back, fates_enemies.back_plates), the hub
    ball at the centre, a front leg folded flat across each side with its pointed claw tucked toward the hub, a
    blaster laid along each side with its twin barrels, the red photoreceptor of the tucked head beside the hub, and
    the dark inside of the shell behind them. Two halves (left and right), so it can open as it unfolds."""
    from .fates_enemies import back_plates
    halves = []
    rim = WHEEL - .03
    ring = [(rim * sin(k * 2 * pi / 12), rim * cos(k * 2 * pi / 12)) for k in range(13)]
    for side in (-1, 1):
        half = node.child(f'{name}Half{"L" if side < 0 else "R"}')
        inner = half.child(f'{name}Half{"L" if side < 0 else "R"}Body')
        copper, black, laser = inner.shape(p.red), inner.shape(p.black), inner.shape(p.laser)
        plates = Shape()
        back_plates(plates, ring, [.115] * 13, crown=.05, depth=.11, gap=.08, lip=.025)
        copper.merge(plates, at=(side * .12, 0, 0))                                     # half the rim's width
        black.tube((side * .02, 0, 0), (side * .2, 0, 0), rim - .05, sides=14)          # the dark inside of the shell
        x = side * .22                                                                  # the side face the limbs lie on
        copper.dome((0, 0, 0), (.3, .12, .3), sides=10, bands=3, sweep=90, rot=euler(z=-90 * side), at=(side * .17, 0, 0))   # the hub
        # a front leg folded flat: thigh up from the hub to a knee by the rim, the shin back down, the claw tucked in
        socket, knee, ankle, tip = (x, -.16, .22), (x, .5, .46), (x, .34, -.2), (x, .1, -.3)
        copper.tube(socket, knee, .04, .034, sides=5)
        copper.dome(knee, (.055, .055, .055), sides=6, bands=2, sweep=180)
        copper.tube(knee, ankle, .036, .03, sides=5)
        copper.hull([[(x - .02, ankle[1] + dy * .06, ankle[2] + dz * .04) for dy, dz in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                     [(x - .02, tip[1] + dy * .006, tip[2] + dz * .006) for dy, dz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]])
        # the blaster laid along the lower side: the fat ribbed casing and twin barrels
        copper.lathe((x, -.5, -.36), (x, -.5, .16), ((0, .05), (.1, .07), (.35, .07), (.4, .078), (.6, .078), (.65, .07), (1, .06)), sides=6)
        for dy in (.03, -.03):
            copper.tube((x, -.5 + dy, .14), (x, -.5 + dy, .44), .018, sides=4)
        # the column from the hub up to the head, tucked under the top of the rim, and the arm down to the blaster
        for k in range(3):
            copper.box((x, .26 + k * .1, -.08 - k * .03), (.04, .065, .1))
        head = (x, .58, -.2)
        copper.hull([[(x - side * .02, head[1] + dy, head[2] + dz) for dy, dz in ((-.12, -.03), (-.12, .04), (.12, .05), (.12, -.04))],
                     [(x + side * .05, head[1] + dy * .8, head[2] + dz * .8) for dy, dz in ((-.12, -.03), (-.12, .04), (.12, .05), (.12, -.04))]])
        laser.box((x + side * .06, head[1] + .05, head[2] + .02), (.02, .05, .05))   # the head's red photoreceptor
        copper.tube((x, .2, -.2), (x, -.44, -.3), .028, sides=4)                         # the upper arm
        # the back leg folded along the back of the hub, its claw tucked under
        copper.tube((x - side * .03, -.12, -.24), (x - side * .03, -.06, -.62), .034, sides=5)
        copper.dome((x - side * .03, -.06, -.62), (.045, .045, .045), sides=6, bands=2, sweep=180)
        copper.tube((x - side * .03, -.06, -.62), (x - side * .03, -.36, -.42), .03, sides=5)
        laser.box((side * .33, .06, .1), (.03, .06, .06))                              # the eye of the hub: lit as before
        for dy in (.03, -.03):
            laser.box((x, -.5 + dy, .45), (.03, .03, .02))                              # the muzzles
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
        slide = [('T', (0, 0, 0), (side * .12, 0, 0), .2), ('W', .15), ('T', (side * .12, 0, 0), out, seconds)]
        leaf.tween(name + 'Opens', slide, restore=behind(slide, opens, z))              # shut again once passed
    world.stage(root, name + 'Opens', opens, 0, z, wake=8.0, until=max(z / SPEED + 2, passed(z) + 1.5))


# ---------------------------------------------------------------- the upper tier (round 3)
#
# The film's generator is a stack of narrow catwalks without rails at many heights, crossing the shaft and running
# along it, joined at the collars of the columns of light. The upper tier is built from the chart: a catwalk crossing
# the shaft over the lane wherever a droid stands up over the lane, a catwalk along the shaft wherever droids stand
# out over the pit, the generator's conduit couplings (pylons and an arch over the catwalk) wherever a droideka's run
# starts, and a console bank behind every droid standing on a ledge at the catwalk's edge. Every deck is thin and has
# no rail; what stands on it stands behind the droid; and nothing optional is placed between the player's eye and an
# enemy the player must see (_hides).
TIER = 4.0                           # the upper tier's decks: their tops are four metres up, where raised droids stand
COLLAR = 3.6                         # the landing round a light column where a catwalk of the tier joins it
SPAN = 4.0                           # one piece of a catwalk of the tier
REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
CARGO = ((21, -1), (36, 1))          # (bar, side) of fates.world_of's cargo lifts: the tier keeps out of their way
PYLON_TOP = 2.2                      # a coupling's pylons: under the eye line to a droid up on the tier
RUN = 5.0                            # a guard appears this far beyond where it is struck, and runs straight in


def _girder(steel, pale, length, along, across, toward, high=1.5, bays=2):
    """A lattice girder `length` long whose bottom chord is at deck level: along x at z = `across`, or along z at
    x = `across`; its lit strip faces `toward` (-1 or +1 on the other axis): the droid standing in front of it."""
    at = (lambda u, y, w=0.0: (u, y, across + w)) if along == 'x' else (lambda u, y, w=0.0: (across + w, y, u))
    size = (lambda u, y, w: (u, y, w)) if along == 'x' else (lambda u, y, w: (w, y, u))
    half = length / 2
    steel.box(at(0, -.08), size(length, .2, .26))                                  # bottom chord, on the deck
    steel.box(at(0, high), size(length, .18, .22))                                 # top chord
    pale.box(at(0, high, toward * .12), size(length - .1, .04, .02))               # its lit strip
    step = length / bays
    for k in range(bays + 1):
        steel.box(at(-half + k * step, high / 2), size(.12, high, .12))            # posts
    for k in range(bays):
        u0, u1 = -half + k * step, -half + (k + 1) * step
        y0, y1 = (0.0, high) if k % 2 == 0 else (high, 0.0)
        steel.tube(at(u0, y0), at(u1, y1), .05, sides=4)                           # Warren diagonals


def _tier_span(node, p, girder=True):
    """Four metres of a catwalk of the upper tier crossing the shaft (along x). The deck's top is at y = 0 and its
    lane-facing edge at z = -0.3, at the droid's toes: a deck 0.2 m thick with no rail, a lit lip and a warning band
    along its edge; a keel under its back half and the walk's lattice girder along its far edge, both behind the
    droid."""
    steel, gold, blue, pale = (node.shape(m) for m in (p.steel, p.gold, p.blue, p.pale))
    steel.box((0, -.1, .4), (SPAN, .2, 1.4))                                       # z -0.3 .. 1.1
    gold.box((0, .006, -.15), (SPAN, .012, .16))
    blue.box((0, -.12, -.31), (SPAN, .06, .04))
    steel.box((0, -.35, .8), (SPAN, .3, .14))                                      # keel, behind the feet
    if girder:
        _girder(steel, pale, SPAN, 'x', 1.24, -1)


def _tier_walk(node, p, girder=True):
    """Four metres of a catwalk of the upper tier running along the shaft (along z; face on +x, the lane's side).
    The deck's top is at y = 0, its lane edge at x = +0.4, in front of the droid's feet at x = 0; it runs out to
    x = -1.4. The keel and the lattice girder are on its outer edge, behind the droid."""
    steel, gold, blue, pale = (node.shape(m) for m in (p.steel, p.gold, p.blue, p.pale))
    steel.box((-.5, -.1, 0), (1.8, .2, SPAN))
    gold.box((.25, .006, 0), (.16, .012, SPAN))
    blue.box((.41, -.12, 0), (.04, .06, SPAN))
    steel.box((-.9, -.35, 0), (.14, .3, SPAN))
    if girder:
        _girder(steel, pale, SPAN, 'z', -1.55, 1)


def _tier_collar(node, p):
    """The landing round a column of light where a catwalk of the tier joins it (centred on the column, its top at
    y = 0): a ring of deck under the column's own collar, lit round its rim, on four brackets."""
    steel, blue, gold = node.shape(p.steel), node.shape(p.blue), node.shape(p.gold)
    steel.lathe((0, -.22, 0), (0, 0, 0), ((0, COLLAR), (1, COLLAR)), sides=14)
    blue.lathe((0, -.17, 0), (0, -.09, 0), ((0, COLLAR + .04), (1, COLLAR + .04)), sides=14)
    for turn in range(14):                                                          # warning bands at its rim
        a = radians(turn * 360 / 14 + 360 / 28)
        gold.box((cos(a) * (COLLAR - .2), .006, sin(a) * (COLLAR - .2)), (.3, .012, .7), rot=euler(y=-turn * 360 / 14 - 360 / 28))
    for turn in range(4):
        a = radians(turn * 90)
        steel.box((cos(a) * 2.4, -.9, sin(a) * 2.4), (.3, 1.4, .3), taper=(1, .4))


def _tier_hanger(node, p):
    """Two rods from a catwalk of the tier (a _tier_walk's outer edge, y = 0) up to the bridge ten metres up."""
    steel = node.shape(p.steel)
    for z in (-.8, .8):
        steel.tube((-1.2, 0, z), (-1.2, 6.0, z), .045, sides=4)
        steel.box((-1.2, .1, z), (.2, .2, .2))
        steel.box((-1.2, 5.9, z), (.2, .2, .2))


def _coupling_pylon(node, p):
    """One pylon of a power coupling on the catwalk (its inner face, toward the lane, on -x at x = -0.45): a tapered
    steel housing 2.6 m tall at the catwalk's edge with a glowing slot down its inner face, a band of the columns'
    light round its top, and a bracket under it hanging off the catwalk."""
    steel, black, pale, blue = (node.shape(m) for m in (p.steel, p.black, p.pale, p.blue))
    steel.box((0, PYLON_TOP / 2, 0), (.9, PYLON_TOP, .8), taper=(.8, .85))
    black.box((-.415, 1.2, 0), (.04, 1.5, .36))
    pale.box((-.43, 1.2, 0), (.02, 1.3, .1))
    blue.box((0, 1.75, 0), (.8, .08, .74))
    blue.box((0, PYLON_TOP + .03, 0), (.74, .06, .7))
    steel.box((.05, -.7, 0), (.5, 1.4, .5), taper=(1, .5))


def _coupling_arch(node, p, inner=2.05, outer=2.65, cy=None):
    """The arch of a power coupling over the catwalk (in the x-y plane, springing from the pylons' tops at y = 2.6):
    steel segments, a band of blue light round its inner face, a lamp at its crown."""
    steel, blue, pale = node.shape(p.steel), node.shape(p.blue), node.shape(p.pale)
    cy = PYLON_TOP if cy is None else cy
    steps = 10
    for k in range(steps):
        a, b = pi * k / steps, pi * (k + 1) / steps
        q = lambda angle, r: (r * cos(angle), cy + r * sin(angle), 0)
        steel.plate([q(a, inner), q(b, inner), q(b, outer), q(a, outer)], .5)
        if k % 2 == 0:
            blue.plate([(x, y, -.26) for x, y, _ in (q(a, inner + .1), q(b, inner + .1), q(b, inner + .22), q(a, inner + .22))], .03)
    pale.box((0, cy + outer - .1, -.27), (.4, .14, .04))


def _bay_console(node, p):
    """A bank of consoles hanging off the shaft side of a ledge (face on +x, the lane's side), behind the droid who
    stands at x = 0: a housing 2.3 m tall, its lit screens facing the lane, on a strut into the dark."""
    steel, black, blue, laser = (node.shape(m) for m in (p.steel, p.black, p.blue, p.laser))
    steel.box((-1.2, 1.15, 0), (.9, 2.3, 1.3), taper=(.85, 1))
    black.box((-.76, 1.35, 0), (.03, .9, 1.0))
    blue.box((-.745, 1.55, -.22), (.02, .26, .4))
    blue.box((-.745, 1.55, .25), (.02, .26, .36))
    laser.box((-.745, 1.0, 0), (.02, .06, .9))
    steel.box((-.95, -.25, 0), (1.4, .5, 1.4))
    steel.tube((-1.2, -.4, 0), (-1.6, -6.0, .3), .09, sides=5)


# ---------------------------------------------------------------- what the player must see
def _sights(chart):
    """[(times, feet)] for every enemy the player has to see where it stands (not the guards, who run down the
    middle, nor flyers and riders): the moments it is in view standing, and where its feet are."""
    out = []
    for seconds, row in chart.rows.items():
        for target in row['targets']:
            if target['enemyType'] in ('Shield', 'FlyingBomb', 'Mounted Enemy'):
                continue
            col, level = (int(v) for v in target['placement'].split(','))
            off = [float(v) for v in target['enemyOffset'].split(',')]
            feet = (col * 3 + off[0], level * TIER + off[1], seconds * SPEED + REACH[target['distance']] + off[2])
            if target['enemySequence'].startswith('BeatSpawn'):
                times = [seconds + k * .2 for k in range(8)]          # appears, is shot a beat or two later, and after
            else:
                times = [seconds - .2, seconds, seconds + .25, seconds + .5]
            out.append((times, feet))
    return out


def _cuts(box, eye, goal, skip=.3):
    """Whether the segment from `eye` to `goal` (all but its last `skip` metres) passes through `box` (lo, hi)."""
    d = [goal[k] - eye[k] for k in range(3)]
    n = sum(v * v for v in d) ** .5
    t0, t1 = 0.0, 1.0 - skip / max(n, skip + 1e-6)
    lo, hi = box
    for k in range(3):
        if abs(d[k]) < 1e-9:
            if not lo[k] <= eye[k] <= hi[k]:
                return False
            continue
        a, b = (lo[k] - eye[k]) / d[k], (hi[k] - eye[k]) / d[k]
        if a > b:
            a, b = b, a
        t0, t1 = max(t0, a), min(t1, b)
        if t0 > t1:
            return False
    return True


def _hides(boxes, sights):
    """Whether any of `boxes` [(lo, hi)] stands between the player's eye (upright or leaning 0.4 m) and the knees,
    chest or head of an enemy while it is in view."""
    zlo, zhi = min(b[0][2] for b in boxes), max(b[1][2] for b in boxes)
    for times, feet in sights:
        if feet[2] < zlo:
            continue
        for t in times:
            ez = t * SPEED
            if ez > zhi or ez > feet[2]:
                continue
            for lean in (-.4, 0.0, .4):
                eye = (lean, 1.65, ez)
                for h in (.6, 1.04, 1.64):
                    goal = (feet[0], feet[1] + h, feet[2])
                    if any(_cuts(box, eye, goal) for box in boxes):
                        return True
    return False


def _box(x0, x1, y0, y1, z0, z1):
    return (min(x0, x1), min(y0, y1), min(z0, z1)), (max(x0, x1), max(y0, y1), max(z0, z1))


# ---------------------------------------------------------------- the upper tier itself
def _columns(where):
    """(x, z) of the shaft's columns of light, the z of its bridges overhead and of its ring frames (as shaft())."""
    start, end = where['shaft']
    columns, bridges, rings = [], [], []
    index, z = 0, start + 10.0
    while z < end - 4:
        columns.append(((-1 if index % 2 == 0 else 1) * 9.6, z))
        if index % 2 == 0:
            bridges.append(z + 6.0)
        if index % 3 == 1:
            rings.append(z + 8.0)
        index += 1
        z += 12.0
    return columns, bridges, rings


def tier_catwalks(world, where):
    """The generator's upper tier: the structures that carry the reactor's raised droids (world.footing for each),
    the power couplings the droidekas come out of, the consoles behind the droids on the catwalk's ledges, and the
    doorways in the corridor's walls the droids there stand in front of. Called from fates.world_of after shaft()
    and before fates_places.pads(), which puts a bare pad only under a raised spot nothing here carries.
    -> {'carried': [(x, y, z, structure)], 'couplings': [z], 'consoles': [(x, z)], 'doors': [(x, z)]}"""
    chart, p = world.chart, world.p
    sights = _sights(chart)
    columns, bridges, rings = _columns(where)
    shaft_from, shaft_to = where['shaft']
    corridor_from, corridor_to = where['corridor']
    bars = [float(row['time']) * SPEED + .5 for row in chart.beat_data()
            if any(o['type'] != 'Sidestep' for o in row['obstacles'])]
    lifts = [(side, chart.time(chart.bar(bar)) * SPEED + 14.0) for bar, side in CARGO]
    gates = getattr(world, 'reactor_gates', ())
    report = {'carried': [], 'couplings': [], 'consoles': [], 'doors': []}
    collars = set()

    def collar(cx, cz):
        if (cx, cz) not in collars:
            collars.add((cx, cz))
            world.put(world.model('FatesTierCollar', _tier_collar), cx, cz, TIER)

    def optional(name, fill, boxes, x, z, y=0.0, yaw=0.0, **more):
        """Place a part nobody stands on unless it would hide an enemy. -> placed?"""
        if _hides(boxes, sights):
            return False
        world.put(world.model(name, fill, **more), x, z, y, yaw)
        return True

    spots = sorted({(round(x, 2), round(y, 2), round(z, 2)) for x, y, z in chart.raised
                    if corridor_from < z < shaft_to - 3.0 and abs(y - TIER) < .3}, key=lambda s: s[2])

    def lay(pieces, first, last):
        """Lay a catwalk of `pieces` [(deck box, girder box, place(girder))]: those from `first` to `last` carry
        droids and are always laid; from there it runs on outward each way for as long as its deck hides nobody.
        Each piece keeps its girder unless that hides somebody. -> (index of the first laid, of the last laid)"""
        def put(k):
            deck, girder, place = pieces[k]
            place(girder is not None and not _hides([girder], sights))
        for k in range(first, last + 1):
            put(k)
        lo, hi = first, last
        while lo > 0 and not _hides([pieces[lo - 1][0]], sights):
            lo -= 1
            put(lo)
        while hi < len(pieces) - 1 and not _hides([pieces[hi + 1][0]], sights):
            hi += 1
            put(hi)
        return lo, hi

    # 1. Crossings: a catwalk over the lane for every raised droid within 4.5 m of the middle, from the shaft's wall
    # (or a column's collar) to the other; where its deck would hide a droid further on, it stops short.
    crossings = []
    for x, y, z in spots:
        if abs(x) > 4.5:
            continue
        for group in crossings:
            if abs(group[0][2] - z) < .6:
                group.append((x, y, z))
                break
        else:
            crossings.append([(x, y, z)])
    for group in crossings:
        z = min(s[2] for s in group)                       # the nearest droid's toes are at the deck's edge
        inside = z < corridor_to
        ends, joints = [], []
        for side in (-1, 1):
            joint = [] if inside else [(cx, cz) for cx, cz in columns if cx * side > 0 and abs(cz - (z + .4)) < COLLAR + .4]
            joints.append(joint[0] if joint else None)
            ends.append(side * HALF if inside else joint[0][0] - side * (COLLAR - .4) if joint else side * (SHAFT + .5))
        count = max(1, int(-(-(ends[1] - ends[0]) // SPAN)))
        step = (ends[1] - ends[0] - SPAN) / (count - 1) if count > 1 else 0.0
        centres = [ends[0] + SPAN / 2 + k * step for k in range(count)] if count > 1 else [(ends[0] + ends[1]) / 2]
        pieces = []
        for cx in centres:
            deck = _box(cx - SPAN / 2, cx + SPAN / 2, TIER - .55, TIER + .02, z - .35, z + 1.1)
            girder = _box(cx - SPAN / 2, cx + SPAN / 2, TIER - .2, TIER + 1.6, z + 1.1, z + 1.4)
            pieces.append((deck, girder, lambda keep, cx=cx: world.put(
                world.model('FatesTierSpan' if keep else 'FatesTierSpanOpen', _tier_span, girder=keep), cx, z, TIER)))
        under = [k for k, cx in enumerate(centres) if any(abs(cx - x) < SPAN / 2 + .1 for x, _, _ in group)]
        lo, hi = lay(pieces, min(under), max(under))
        for k, joint in ((0, joints[0]), (len(pieces) - 1, joints[1])):
            if joint and lo <= k <= hi:
                collar(*joint)
        for x, y, zz in group:
            world.footing(x, y, zz, 'FatesTierSpan')
            report['carried'].append((x, y, zz, 'FatesTierSpan'))

    # 2. Walks along the shaft for the droids out over the pit, joined to the columns' collars on their way.
    walks = {}
    for x, y, z in spots:
        if abs(x) > 4.5:
            walks.setdefault((1 if x > 0 else -1, round(abs(x) * 2) / 2), []).append(z)
    for (side, out), zs in sorted(walks.items()):
        runs = [[zs[0]]]
        for z in zs[1:]:
            if z - runs[-1][-1] < 26.0:
                runs[-1].append(z)
            else:
                runs.append([z])
        x, yaw = side * out, (0.0 if side < 0 else 180.0)
        for run in runs:
            z0, z1 = run[0] - 3.0, run[-1] + 3.0
            inside = run[0] < corridor_to
            if not inside:
                for cx, cz in columns:                  # reach on to a column of light just beyond either end
                    if cx * side > 0 and z0 - 8.0 < cz < z0:
                        z0 = cz - 1.0
                    if cx * side > 0 and z1 < cz < z1 + 8.0:
                        z1 = cz + 1.0
                z0, z1 = max(z0, shaft_from + 2.0), min(z1, shaft_to - 4.0)
            count = max(1, int(-(-(z1 - z0) // SPAN)))
            pieces, under, gaps = [], [], []
            for k in range(count):
                cz = z0 + SPAN / 2 + k * SPAN
                carries = any(abs(cz - z) < SPAN / 2 + .1 for z in run)
                if carries:
                    under.append(k)
                lift = not inside and any(s == side and abs(cz - lz) < SPAN / 2 + 3.2 for s, lz in lifts)
                near_column = [] if inside else [(cx, c) for cx, c in columns if cx * side > 0 and abs(c - cz) < SPAN / 2 + COLLAR]
                plain = inside or near_column or any(abs(cz - rz) < SPAN / 2 + .8 for rz in rings)
                deck = _box(side * (out - .45), side * (out + 1.4), TIER - .55, TIER + .02, cz - SPAN / 2, cz + SPAN / 2)
                if lift and not carries:
                    deck = _box(-40, 40, -40, 40, cz - .1, cz + .1)     # the cargo lift rises here: the walk stops
                girder = None if plain else _box(side * (out + 1.4), side * (out + 1.7), TIER - .2, TIER + 1.6, cz - SPAN / 2, cz + SPAN / 2)

                def place(keep, cz=cz, near_column=near_column):
                    world.put(world.model('FatesTierWalk' if keep else 'FatesTierWalkOpen', _tier_walk, girder=keep), x, cz, TIER, yaw)
                    for column in near_column:
                        collar(*column)
                    for bz in bridges:
                        if not inside and abs(bz - cz) <= SPAN / 2:
                            optional('FatesTierHanger', _tier_hanger,
                                     [_box(side * (out + 1.1), side * (out + 1.3), TIER, TIER + 6, bz - .9, bz + .9)], x, bz, TIER, yaw)
                pieces.append((deck, girder, place))
            lay(pieces, min(under), max(under))
            for z in run:
                world.footing(x, TIER, z, 'FatesTierWalk')
                report['carried'].append((x, TIER, z, 'FatesTierWalk'))

    # 3. Power couplings where the droidekas' runs start: a pylon either side of the catwalk, an arch over it.
    starts = []
    for seconds, row in chart.rows.items():
        for target in row['targets']:
            if target['enemyType'] != 'Shield':
                continue
            off = [float(v) for v in target['enemyOffset'].split(',')]
            z = seconds * SPEED + REACH[target['distance']] + off[2] + RUN
            if shaft_from + 1.0 < z < where['door'] - 2.1:
                starts.append(z + .6)                  # just behind where it appears: it comes out of the coupling
    from .fates_places import floor_spots
    for x, y, z in floor_spots(chart):         # a droid standing in the middle of the catwalk steps out of one
        if abs(x) < 1.2 and 4.0 < z < where['door'] - 2.1:          # (in the corridor too: framed in a coupling)
            starts.append(z + 1.0)
    frames = []
    for z in sorted(starts):
        if frames and z - frames[-1][-1] < 1.6:
            frames[-1].append(z)
        else:
            frames.append([z])
    # An arch over the first coupling of each run of them (the mouth the duel comes out of) and over every third
    # after it; pylons alone between, so the shaft stays open overhead.
    last, count = -99.0, 0
    for group in frames:
        z = sum(group) / len(group)
        count = 0 if z - last > 4.0 else count + 1
        last = z
        if any(abs(z - b) < 1.6 for b in bars) or any(abs(z - g) < 1.2 for g in gates) or corridor_to - 1.5 < z < shaft_from + 1.0:
            continue
        placed = 0
        for side in (-1, 1):
            if not world.free(side * 2.4, z, 1.0):
                continue
            pylon = _box(side * 1.95, side * 2.85, -.2, PYLON_TOP + .1, z - .45, z + .45)
            placed += optional('FatesCouplingPylon', _coupling_pylon, [pylon], side * 2.4, z, 0.0, 0.0 if side > 0 else 180.0)
        if placed == 2 and count % 3 == 0:
            optional('FatesCouplingArch', _coupling_arch, [_box(-2.7, 2.7, PYLON_TOP, PYLON_TOP + 2.7, z - .3, z + .3)], 0, z)
        if placed:
            report['couplings'].append(round(z, 2))

    # 4. Consoles behind the droids who stand on a ledge off the catwalk's edge.
    seen = set()
    for x, y, z in floor_spots(chart):
        if not (shaft_from < z < shaft_to - 3.0) or abs(x) < CATWALK - .3 or (round(x, 1), round(z, 1)) in seen:
            continue
        seen.add((round(x, 1), round(z, 1)))
        side = 1 if x > 0 else -1
        if any(s == side and abs(z - lz) < 3.5 and abs(x) > 5 for s, lz in lifts):
            continue
        box = _box(side * (abs(x) + .75), side * (abs(x) + 1.65), -.5, 2.3, z - .65, z + .65)
        if optional('FatesBayConsole', _bay_console, [box], x, z + .25, 0.0, 0.0 if side < 0 else 180.0):
            report['consoles'].append((x, round(z, 2)))

    # 5. Doorways in the corridor's walls behind the droids who stand beside them.
    for x, y, z in floor_spots(chart):
        if not (corridor_from < z < corridor_to - 2.0) or abs(x) < 2.5 or (round(x, 1), round(z, 1)) in seen:
            continue
        seen.add((round(x, 1), round(z, 1)))
        side = 1 if x > 0 else -1
        if any(abs(z - g) < 1.8 for g in gates) or any(abs(z - dz) < 3.0 and dx * side > 0 for dx, dz in report['doors']):
            continue
        box = _box(side * (HALF - 1.25), side * HALF, 0, 3.2, z - 1.25, z + 1.25)
        if optional('FatesCorridorDoor', _corridor_door, [box], side * HALF, z, 0.0, 0.0 if side < 0 else 180.0):
            report['doors'].append((side * HALF, round(z, 2)))
    # and one in every second bay of each wall, between the gates, where nobody stands or runs
    z = corridor_to - 8.0 * BAYS + 4.0 + 8.0
    while z < corridor_to - 6.0:
        for side in (-1, 1):
            if any(abs(z - g) < 1.8 for g in gates) or any(abs(z - dz) < 3.0 and dx * side > 0 for dx, dz in report['doors']):
                continue
            if not world.free(side * (HALF - .5), z, 1.6):
                continue
            box = _box(side * (HALF - 1.25), side * HALF, 0, 3.2, z - 1.25, z + 1.25)
            if optional('FatesCorridorDoor', _corridor_door, [box], side * HALF, z, 0.0, 0.0 if side < 0 else 180.0):
                report['doors'].append((side * HALF, round(z, 2)))
        z += 16.0
    return report


def view_tier(modkit=True):
    """The upper tier's parts together, for tools/model_view.py: a crossing over a stretch of catwalk with a droid's
    power coupling, a walk along the left joined to a column's collar, a console bank on the right."""
    from .fates_palette import Palette
    p = Palette(modkit)
    root = Node('FatesTierView')
    _catwalk(root.child('Walk0', at=(0, 0, 0)), p)
    _catwalk(root.child('Walk1', at=(0, 0, 8)), p)
    for k, x in enumerate((-4.0, 0.0, 4.0)):
        _tier_span(root.child(f'Span{k}', at=(x, TIER, 6.0)), p)
    for k, z in enumerate((-2.0, 2.0)):
        _tier_walk(root.child(f'Side{k}', at=(-6.0, TIER, z)), p)
    _tier_collar(root.child('Collar', at=(-9.6, TIER, -6.0)), p)
    root.child('Column', at=(-9.6, 0, -6.0)).shape(p.pale).tube((0, -2.0, 0), (0, 9.0, 0), 1.6, sides=10)
    for side in (-1, 1):
        _coupling_pylon(root.child(f'Pylon{side}', at=(side * 2.4, 0, -1.0), rot=euler(y=0 if side > 0 else 180)), p)
    _coupling_arch(root.child('Arch', at=(0, 0, -1.0)), p)
    _bay_console(root.child('Console', at=(3.0, 0, 2.5), rot=euler(y=180)), p)
    return root
