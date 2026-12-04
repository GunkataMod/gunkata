"""Architecture of the level `rapture` that enemies stand on and come out of: the core chamber, from the office door to the end window.

Raised enemies stand on built decks registered with World.deck (rapture_places.pads then puts no pad under them);
floor enemies step out of cover, climb up out of the pit or drop from the catwalks overhead (the figures of
rapture_stage's entrances, staged here), or run out of doorways.

What is built (the source game's power plant under the city, round its geothermal core: switch rooms, gantry
walkways on two levels, a transformer bank, cable racks, the core's ring catwalk):
- The switch room (from the office door to where the chamber opens, about 168-181 s): lines of switchgear cabinets
  either side of the catwalk, steel portal frames over it every six or seven metres, two of them carrying a gantry
  walkway at 4 m that the first two raised enemies stand on. The corridor's ducks and pillars stand in its gate.
- The transformer bank along the right, from where the chamber opens to its end: a 6.5 m wall of transformer
  housings, radiators and floodlamps, tesla machines on its roof, doorways at floor level that the runners and the
  right-hand figures come out of, an upper gallery at 4 m along its face (with a balcony where an enemy stands
  further in) and a door onto the gallery behind each enemy standing there. Gaps open onto the two cores, a ring
  catwalk round each.
- The pit gallery along the left, over the edge of the pit: a steel walkway at 4 m hung from the deco pylons that
  rise out of the pit (a beam into each pylon and a tie rod to its head), a cable rack along its back edge. Figures
  drop from it onto the floor below; those further out climb over the rail out of the pit.
- Catwalk bridges across the chamber at 4 m from gallery to gallery (the first runs on to the core's ring), thin
  decks so the giant reads through them; a figure drops from a bridge, or leaps off a gallery's lip, into the lane.
- Switchgear lines either side of the lane where the guards run (the giant's solo and the dome), cable reels and
  junction boxes beside the figures out on the floor.
Everything is placed from the chart's own spots, so a chart edit moves the architecture with the enemy.
"""
from math import atan2, cos, degrees, pi, sin

from ..modelkit import Node, euler, yaw_to
from . import rapture_crowd as C
from .rapture_palette import AWAY, SPEED
from .rapture_world import CORE_X, CORES, OPENS

DECK = 4.0                          # every walkway's surface
BANK, BANK_TOP, BANK_DEEP = 7.6, 6.5, 1.8   # the transformer bank: its face, its roof, its depth
LIP_R = 5.3                         # the right gallery's front edge
PIT_BACK, LIP_L = -7.5, -3.2        # the pit gallery: its back edge and its front edge
CAB, CAB_DEEP, CAB_HIGH, CAB_LONG = 2.4, 1.0, 2.6, 3.0   # the switchgear lines: face, depth, height, length
GANTRY = 4.6                        # the switch room's portal posts stand at +-this
RING_IN, RING_OUT = 3.9, 5.5        # the ring catwalk round a core: radii
FIRST = 600                         # entrance indices of this part: 600-899
REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
KIND = {'Normal': 'thug', 'Tough': 'gunman', 'ChuckNorris': 'gunman', 'Shield': 'bird'}


# ---------------------------------------------------------------- models
def switchgear(node, p, variant=0, long=CAB_LONG):
    """A line of switchgear cabinets (face on +x, 1 m deep, 2.6 m tall, `long` along the lane): steel panels with
    seams, a lit dial and a row of pilot lamps on each, a cornice, a cable tray on top with conduit rising to it."""
    steel, black, cyan, amber, brass, ember = (node.shape(m) for m in (p.steel, p.black, p.cyan, p.amber, p.brass, p.ember))
    steel.box((-CAB_DEEP / 2, CAB_HIGH / 2, 0), (CAB_DEEP, CAB_HIGH, long))
    black.box((-CAB_DEEP / 2 + .01, .06, 0), (CAB_DEEP + .04, .12, long + .02))                  # the plinth
    brass.box((-CAB_DEEP / 2 + .03, CAB_HIGH + .06, 0), (CAB_DEEP + .1, .12, long + .08))         # the cornice
    brass.box((.01, CAB_HIGH - .14, 0), (.02, .08, long))
    panels = 3
    for k in range(panels):
        z = -long / 2 + long * (k + .5) / panels
        if k:
            black.box((.006, 1.3, -long / 2 + long * k / panels), (.012, 2.3, .04))              # seams
        if (k + variant) % 3 == 1:                                                                 # a knife switch
            black.box((.01, 1.75, z), (.02, .7, .5))
            brass.box((.06, 1.75, z), (.08, .6, .07), rot=euler(x=-25))
            ember.box((.03, 2.25, z), (.04, .1, .1))
        else:
            cyan.box((.012, 1.9, z), (.02, .34, .34))                                              # the dial
            black.box((.02, 1.9, z), (.02, .2, .03), rot=euler(x=40 + 30 * k))                     # its needle
        amber.box((.012, 2.32, z), (.02, .07, .5))                                                 # a row of pilot lamps
        brass.box((.03, 1.15, z + .3), (.05, .22, .05))                                            # the handle
    black.box((-.35, CAB_HIGH + .32, 0), (.5, .1, long))                                           # the cable tray
    for z in (-long / 2 + .4, long / 2 - .4):
        black.box((-.35, CAB_HIGH + .2, z), (.06, .3, .06))
    node.shape(p.copper).tube((-.45, CAB_HIGH + .4, -long / 2), (-.45, CAB_HIGH + .4, long / 2), .06, sides=4)


def portal(node, p, deck=False):
    """A steel portal frame over the switch room (in the x-y plane, the player passing through): two riveted
    columns at +-GANTRY and a girder across at 6 m, a lit strip under it; with `deck`, no girder but a gantry
    walkway across at 4 m (grating, an edge beam, a handrail along its far edge only, a lit strip on its near face),
    a ladder up the left column, lamps on the column heads."""
    steel, black, cyan, amber, brass = (node.shape(m) for m in (p.steel, p.black, p.cyan, p.amber, p.brass))
    top = 5.4 if deck else 6.2
    for sx in (-1, 1):
        x = sx * GANTRY
        steel.box((x, top / 2, 0), (.5, top, .5))
        for y in (.15, top - .2):
            black.box((x, y, 0), (.58, .12, .58))
        cyan.box((x - sx * .26, 2.2, -.12), (.02, 2.6, .06))                                        # lit strip down its face
        if deck:
            brass.lathe((x, top, 0), (x, top + .2, 0), ((0, .18), (1, .1)), sides=6)
            amber.dome((x, top + .32, 0), (.16, .18, .16), sides=6, bands=2, sweep=180)
    if not deck:
        steel.box((0, top - .3, 0), (2 * GANTRY + .5, .6, .45))
        black.box((0, top - .3, -.23), (2 * GANTRY - .5, .1, .02))
        cyan.box((0, top - .62, -.1), (2 * GANTRY - .6, .04, .1))
        for sx in (-1, 1):                                                                          # knee braces
            steel.box((0, 0, 0), (1.3, .16, .16), rot=euler(z=sx * -40), at=(sx * (GANTRY - .55), top - 1.0, 0))
        return
    half, deep = GANTRY + .45, 2.4
    steel.box((0, DECK - .1, 0), (2 * half, .2, deep))
    for z in (-.8, -.27, .27, .8):
        black.box((0, DECK + .004, z), (2 * half - .1, .01, .05))
    for sz in (-1, 1):
        steel.box((0, DECK - .38, sz * (deep / 2 - .1)), (2 * half, .36, .14))                       # edge beams
    cyan.box((0, DECK - .12, -deep / 2 - .01), (2 * half, .06, .02))                                 # the lit near face
    z = deep / 2 - .06
    for k in range(7):
        x = -half + .2 + k * (2 * half - .4) / 6
        brass.tube((x, DECK, z), (x, DECK + 1.1, z), .035, sides=4)
    brass.tube((-half + .2, DECK + 1.1, z), (half - .2, DECK + 1.1, z), .04, sides=4)
    brass.tube((-half + .2, DECK + .55, z), (half - .2, DECK + .55, z), .025, sides=4)
    x = -GANTRY - .45                                                                               # the ladder
    for dz in (-.22, .22):
        steel.box((x, DECK / 2, dz), (.05, DECK, .05))
    for k in range(10):
        steel.box((x, .3 + k * .38, 0), (.04, .04, .44))


def tray_run(node, p, long=6.5):
    """A cable tray along the lane at the portals' height, cables in it."""
    node.shape(p.black).box((0, 0, 0), (.6, .1, long))
    for dx in (-.15, .0, .15):
        node.shape(p.copper if dx else p.steel).tube((dx, .1, -long / 2), (dx, .1, long / 2), .05, sides=4)


def bank_panel(node, p, variant=0, long=2.0):
    """One bay of the transformer bank (face on +x, BANK_DEEP deep, BANK_TOP tall, `long` along the lane):
    radiator fins or a cabinet below the gallery, a floodlamp or louvres above it, a brass cornice, insulators on
    the roof."""
    steel, black, cyan, amber, brass, pale = (node.shape(m) for m in (p.steel, p.black, p.cyan, p.amber, p.brass, p.pale))
    steel.box((-BANK_DEEP / 2, BANK_TOP / 2, 0), (BANK_DEEP, BANK_TOP, long))
    black.box((.01, .15, 0), (.04, .3, long))
    if variant % 2 == 0:                                                     # radiator fins
        for k in range(int(long / .4)):
            steel.box((.09, 1.8, -long / 2 + .2 + k * .4), (.18, 2.8, .06))
        black.box((.02, 3.35, 0), (.04, .12, long))
    else:                                                                    # a cabinet with a gauge and a warning lamp
        black.box((.006, 1.6, 0), (.012, 2.4, .03))
        cyan.box((.012, 2.3, -long / 4), (.02, .4, .4))
        amber.box((.012, 2.3, long / 4), (.02, .25, .5))
        node.shape(p.ember).box((.02, 2.95, 0), (.04, .12, .12))
    if variant % 2 == 0:                                                     # a floodlamp over the gallery
        steel.box((.2, 5.7, 0), (.4, .5, .8))
        pale.box((.41, 5.65, 0), (.02, .36, .66))
    else:
        for y in (5.0, 5.35, 5.7):
            black.box((.01, y, 0), (.03, .12, long * .7))
    brass.box((.03, BANK_TOP - .1, 0), (.1, .2, long))
    for z in (-long / 4, long / 4):
        brass.lathe((-BANK_DEEP / 2, BANK_TOP, z), (-BANK_DEEP / 2, BANK_TOP + .9, z),
                    ((0, .3), (.33, .2), (.66, .3), (1, .12)), sides=5)


def bank_door(node, p, opening=1.8):
    """A doorway in the transformer bank (face on +x): a riveted frame standing proud of the wall, a lit lintel and
    jambs, a red lamp over it, a dark passage 2.3 m deep behind; the wall above it up to the roof."""
    steel, black, amber, ember = (node.shape(m) for m in (p.steel, p.black, p.amber, p.ember))
    high, back = 2.8, 2.35
    for sz in (-1, 1):
        steel.box((-back / 2 + .075, BANK_TOP / 2, sz * (opening / 2 + .3)), (back + .15, BANK_TOP, .6))
        amber.box((.16, high / 2, sz * (opening / 2 + .03)), (.02, high, .06))
    steel.box((-back / 2 + .075, (high + BANK_TOP) / 2, 0), (back + .15, BANK_TOP - high, opening))
    amber.box((.16, high + .04, 0), (.02, .06, opening))
    black.box((-back, high / 2, 0), (.1, high, opening))
    ember.dome((.2, high + .45, 0), (.12, .12, .12), sides=6, bands=2, sweep=180)
    black.box((.16, high + .25, 0), (.02, .2, opening * .8))


def gallery_door(node, p):
    """A door onto the gallery in the bank's face (face on +x): a frame proud of the wall, the dark of it open."""
    steel, black, amber = node.shape(p.steel), node.shape(p.black), node.shape(p.amber)
    for sz in (-1, 1):
        steel.box((.06, DECK + 1.2, sz * .62), (.12, 2.4, .2))
    steel.box((.06, DECK + 2.45, 0), (.12, .2, 1.44))
    black.box((.02, DECK + 1.15, 0), (.04, 2.3, 1.04))
    amber.box((.13, DECK + 2.4, 0), (.02, .06, 1.0))


def gallery_deck(node, p, long=8.0):
    """The bank's upper gallery (face on +x, from the wall out to LIP_R): grating, an edge beam under the lip with
    a lit strip on it, knee braces against the wall at each end, lamps hung under it."""
    steel, black, cyan, pale = (node.shape(m) for m in (p.steel, p.black, p.cyan, p.pale))
    w = BANK - LIP_R
    steel.box((w / 2, DECK - .1, 0), (w, .2, long))
    for x in (.6, 1.2, 1.8):
        black.box((x, DECK + .004, 0), (.05, .01, long - .1))
    steel.box((w - .08, DECK - .38, 0), (.16, .36, long))
    cyan.box((w + .01, DECK - .12, 0), (.02, .06, long))
    for z in (-long / 2 + .3, long / 2 - .3):
        steel.box((0, 0, 0), (2.0, .18, .18), rot=euler(z=33), at=(.84, DECK - .75, z))
    for z in (-long / 4, long / 4):
        steel.box((1.2, DECK - .32, z), (.5, .12, .5))
        pale.box((1.2, DECK - .4, z), (.4, .04, .4))


def pit_gallery(node, p, reach=1.0, long=8.0):
    """The walkway over the pit's edge on the left (face on +x, from PIT_BACK out to LIP_L): grating, a back girder
    carried by a beam into the deco pylon behind (`reach` metres back) and a tie rod from the pylon's head to the
    lip, a cable rack along the back edge (three trays of cable on posts), lamps hung under it."""
    steel, black, cyan, pale, copper, amber = (node.shape(m) for m in (p.steel, p.black, p.cyan, p.pale, p.copper, p.amber))
    w = LIP_L - PIT_BACK
    steel.box((w / 2, DECK - .1, 0), (w, .2, long))
    for x in (.7, 1.5, 2.3, 3.1, 3.8):
        black.box((x, DECK + .004, 0), (.05, .01, long - .1))
    steel.box((.05, DECK - .45, 0), (.3, .5, long))                                    # the back girder
    steel.box((w - .08, DECK - .38, 0), (.16, .36, long))                              # the lip beam
    cyan.box((w + .01, DECK - .12, 0), (.02, .06, long))
    steel.box((-reach / 2, DECK - .45, 0), (reach + .3, .5, .4))                       # the beam into the pylon
    steel.tube((-reach + .1, 8.4, 0), (w - .15, DECK, 0), .05, sides=4)                # the tie rod
    steel.box((w - .15, DECK + .05, 0), (.14, .14, .14))
    steel.box((-.08, DECK + 1.45, 0), (.1, 2.9, long))                                 # the screen behind the rack
    brass = node.shape(p.brass)
    for y in (DECK + .12, DECK + 2.85):
        brass.box((-.02, y, 0), (.04, .14, long))
    for k in range(5):                                                                 # the cable rack
        z = -long / 2 + k * long / 4
        if abs(z) < long / 2 - .01:
            steel.box((.2, DECK + 1.35, z), (.1, 2.7, .1))
    for y in (DECK + .9, DECK + 1.6, DECK + 2.3):
        black.box((.25, y, 0), (.5, .07, long))
        copper.tube((.15, y + .09, -long / 2), (.15, y + .09, long / 2), .06, sides=4)
        black.tube((.35, y + .08, -long / 2), (.35, y + .08, long / 2), .05, sides=4)
    amber.dome((.32, DECK + 2.75, 0), (.12, .14, .12), sides=6, bands=2, sweep=180)
    for z in (-long / 4, long / 4):
        steel.box((2.3, DECK - .32, z), (.5, .12, .5))
        pale.box((2.3, DECK - .4, z), (.4, .04, .4))


def bridge(node, p, x0, x1, deep=2.4, rail=True):
    """A catwalk bridge across the chamber at 4 m (in the x-y plane, from x0 to x1): a grating deck 0.2 m thick on
    two edge beams, a handrail on posts along its far edge only, a lit strip on its near face, a lamp under it."""
    steel, black, cyan, brass, pale = (node.shape(m) for m in (p.steel, p.black, p.cyan, p.brass, p.pale))
    w, c = x1 - x0, (x0 + x1) / 2
    steel.box((c, DECK - .1, 0), (w, .2, deep))
    for z in (-deep / 3, 0.0, deep / 3):
        black.box((c, DECK + .004, z), (w - .1, .01, .05))
    for sz in (-1, 1):
        steel.box((c, DECK - .36, sz * (deep / 2 - .08)), (w, .32, .16))
    cyan.box((c, DECK - .12, -deep / 2 - .01), (w, .06, .02))
    if rail:
        z = deep / 2 - .06
        n = max(2, int(w / 1.6))
        for k in range(n + 1):
            x = x0 + .15 + k * (w - .3) / n
            brass.tube((x, DECK, z), (x, DECK + 1.1, z), .035, sides=4)
        brass.tube((x0 + .15, DECK + 1.1, z), (x1 - .15, DECK + 1.1, z), .04, sides=4)
        brass.tube((x0 + .15, DECK + .55, z), (x1 - .15, DECK + .55, z), .025, sides=4)
    steel.box((c, DECK - .58, 0), (.5, .12, .5))
    pale.box((c, DECK - .66, 0), (.4, .04, .4))


def balcony(node, p, long=2.6, x0=3.1, x1=LIP_R + .1, anchor=(BANK, BANK_TOP - .3)):
    """A balcony out from the right gallery to x `x0` (built in place): a grating deck on an edge beam, a lit lip,
    two tie rods up to the bank's cornice. Placed with a yaw of 180 it is a balcony out from the pit gallery on the
    left (x1 then the pit gallery's lip, `anchor` the top of the screen behind its cable rack)."""
    steel, black, cyan = (node.shape(m) for m in (p.steel, p.black, p.cyan))
    steel.box(((x0 + x1) / 2, DECK - .1, 0), (x1 - x0, .2, long))
    z = -long / 2 + .6
    while z < long / 2 - .3:
        black.box(((x0 + x1) / 2, DECK + .004, z), (x1 - x0 - .1, .01, .05))
        z += .7
    steel.box((x0 + .08, DECK - .36, 0), (.16, .32, long))
    cyan.box((x0 - .01, DECK - .12, 0), (.02, .06, long))
    for sz in (-1, 1):
        steel.tube((x0 + .15, DECK, sz * (long / 2 - .1)), (anchor[0], anchor[1], sz * (long / 2 - .1)), .05, sides=4)


def core_ring(node, p):
    """The ring catwalk round a core at 4 m (centred on the core): a grating annulus, a lit outer edge, posts."""
    steel, cyan, black = node.shape(p.steel), node.shape(p.cyan), node.shape(p.black)
    n = 16
    for k in range(n):
        a, b = 2 * pi * k / n, 2 * pi * (k + 1) / n
        q = lambda r, t: (r * cos(t), DECK - .1, r * sin(t))
        steel.plate([q(RING_IN, a), q(RING_OUT, a), q(RING_OUT, b), q(RING_IN, b)], .2)
        m = (a + b) / 2
        cyan.box((RING_OUT * cos(m), DECK - .12, RING_OUT * sin(m)), (.08, .06, RING_OUT * 2 * pi / n), rot=euler(y=-degrees(m)))
        if k % 4 == 0:
            black.box(((RING_IN + RING_OUT) / 2 * cos(a), DECK - 2.0, (RING_IN + RING_OUT) / 2 * sin(a)), (.3, 4.0, .3))


def core_apron(node, p):
    """The steel floor round a core's foot beyond the lane's catwalk (centred on the core): plates, seams, a lit
    ring round the core."""
    node.shape(p.steel).box((0, -.1, 0), (2 * (CORE_X - 7.0), .2, 16.0))
    for z in (-4.0, 0.0, 4.0):
        node.shape(p.black).box((0, .004, z), (2 * (CORE_X - 7.0) - .2, .01, .05))
    node.shape(p.cyan).lathe((0, 0, 0), (0, .03, 0), ((0, RING_IN + .4), (1, RING_IN + .4)), sides=16)


def cable_reel(node, p):
    """A cable reel stood on the floor (axis along z): two steel flanges, copper cable wound between."""
    steel, copper = node.shape(p.steel), node.shape(p.copper)
    for z in (-.45, .45):
        steel.lathe((0, .75, z - .05), (0, .75, z + .05), ((0, .75), (1, .75)), sides=10)
    copper.lathe((0, .75, -.4), (0, .75, .4), ((0, .55), (1, .55)), sides=10)
    steel.box((0, .06, 0), (1.3, .12, 1.1))


def junction_box(node, p):
    """A junction box on the floor: a steel cabinet 1.7 m tall, a lit dial, a red lamp, hazard stripes, a conduit
    up out of it."""
    steel, black, cyan, ember, amber = (node.shape(m) for m in (p.steel, p.black, p.cyan, p.ember, p.amber))
    steel.box((0, .85, 0), (.8, 1.7, 1.2))
    black.box((0, .08, 0), (.84, .16, 1.24))
    for x in (-.41, .41):
        cyan.box((x, 1.25, 0), (.02, .3, .3))
        for k in range(3):
            amber.box((x, .35, -.4 + k * .4), (.02, .1, .25), rot=euler(x=40))
    ember.dome((0, 1.72, 0), (.1, .1, .1), sides=6, bands=2, sweep=180)
    steel.tube((0, 1.7, .3), (0, 3.6, .3), .08, sides=5)


# ---------------------------------------------------------------- entrances
def _figure(world, name, appears, x, y, z, path, kind):
    """As rapture_stage._entrance, staged at height `y` (a figure on a gallery): moves along `path` ((x, y, z)
    offsets from its spot with seconds, ending at (0, 0, 0)), arrives on the spot as the enemy appears and is gone
    on that second. It rests far under the floor and goes back there, so a replay starts clean."""
    root = Node(name)
    walk = root.child(name + 'Walk', at=AWAY)
    dx, dz = -path[-2][0][0], -path[-2][0][2]
    body = walk.child(name + 'Body', rot=euler(y=yaw_to(dx, dz) if abs(dx) + abs(dz) > .01 else 180))
    C.splicer(body, world.p, kind)
    points = [step[0] for step in path]
    seconds = sum(step[1] for step in path[:-1])
    steps = [('T', AWAY, points[0], .01)] + [('T', a, b, s) for (a, s), (b, _) in zip(path, path[1:])]
    steps += [('T', (0, 0, 0), AWAY, .01)]
    walk.tween(name + 'Goes', steps)
    world.stage(root, name + 'Goes', appears - seconds - .02, x, z, wake=3.0, until=appears + 2, y=y)


def _enemies(chart, z0, z1):
    out = []
    for seconds, row in sorted(chart.rows.items()):
        for target, act in zip(row['targets'], row.get('acts', ())):
            col, level = (int(v) for v in target['placement'].split(','))
            off = [float(v) for v in target['enemyOffset'].split(',')]
            x, y, z = col * 3 + off[0], level * 4 + off[1], seconds * SPEED + REACH[target['distance']] + off[2]
            if z0 <= z <= z1:
                out.append({'due': act[0], 'appears': seconds, 'kind': target['enemyType'], 'x': x, 'y': y, 'z': z,
                            'col': col, 'seq': target['enemySequence']})
    return out


# ---------------------------------------------------------------- the fit
def fit(world, where, chart, what):
    """Build this part of the route round the chart's enemies. Called by rapture.world_of before the shells and
    pads, after the places themselves."""
    a = where['core'][0]
    opens = a + OPENS                              # the switch room ends and the chamber opens: the giant rises here
    end = where['boss'] - 8.0                       # the bank and the galleries end before the giant's ring
    foes = _enemies(chart, a, where['window'])
    raised = [e for e in foes if e['y'] > 1]
    floor = [e for e in foes if e['y'] <= 1 and e['kind'] not in ('Shield', 'FlyingBomb')]
    runners = [e for e in floor if not e['seq'].startswith('BeatSpawn') and e['col']]
    popins = [e for e in floor if e['seq'].startswith('BeatSpawn')]
    guards = [e for e in foes if e['kind'] == 'Shield']
    index = [FIRST]

    def nxt():
        index[0] += 1
        return index[0]

    def left_gallery(z):
        return gallery_from <= z <= gallery_to

    # The pit gallery's bays hang from the deco pylons (rapture_world.chamber: every 8 m from a + 6, x -9.2 / -10.4).
    gallery_from, gallery_to = None, None
    left_raised = [e for e in raised if e['z'] > opens and e['x'] < 0]
    if left_raised:
        last = max(e['z'] for e in left_raised) + 3.0
        k = 0
        while a + 6.0 + 8.0 * k - 4.0 < last:
            z = a + 6.0 + 8.0 * k
            if z - 4.0 >= opens:
                reach = 1.0 + (k % 2) * 1.2
                world.side(world.model(f'RapturePitGallery{k % 2}', pit_gallery, reach=reach), -1, -PIT_BACK, z)
                gallery_from = z - 4.0 if gallery_from is None else gallery_from
                gallery_to = z + 4.0
            k += 1
        world.deck(PIT_BACK, LIP_L, gallery_from, gallery_to)

    # ---- the switch room: portals over the catwalk, two of them carrying a gantry where an enemy waits
    gantries = sorted(e['z'] - .5 for e in raised if e['z'] < opens)
    ducks = [float(r['time']) * SPEED + .5 for r in chart.beat_data()
             if a < float(r['time']) * SPEED + .5 < opens and any(o['type'] != 'Sidestep' for o in r['obstacles'])]
    frames = [(z, True) for z in gantries]
    for z in ducks:
        if all(abs(z - g) > 3.5 for g in gantries):
            frames.append((z, False))
    for z in (a + 2.4, opens - 1.6):
        if all(abs(z - f[0]) > 4.0 for f in frames):
            frames.append((z, False))
    frames.sort()
    filled = []
    for (z0, d0), (z1, d1) in zip(frames, frames[1:]):
        filled.append((z0, d0))
        if z1 - z0 > 8.5:
            filled.append(((z0 + z1) / 2, False))
    filled.append(frames[-1])
    for z, deck in filled:
        world.put(world.model('RaptureGantry' if deck else 'RapturePortal', portal, deck=deck), 0, z)
        if deck:
            world.deck(-GANTRY - .45, GANTRY + .45, z - 1.2, z + 1.2)
    tray = world.model('RaptureTrayRun', tray_run)
    for (z0, _), (z1, _) in zip(filled, filled[1:]):
        for sx in (-1, 1):
            world.put(tray, sx * GANTRY, (z0 + z1) / 2, y=6.25)

    # ---- switchgear lines either side of the lane: through the switch room, and where the guards run
    near = [(e['x'], e['z']) for e in floor] + [(e['x'] + (1.5 if e['x'] > 0 else -1.5) * s, e['z']) for e in runners for s in (1, 2)]

    seen = [e for e in foes if e['kind'] not in ('Shield', 'FlyingBomb') and abs(e['x']) > CAB]

    def clear(side, z):
        """Nobody stands or runs where a cabinet would be, and no cabinet stands between the player and anyone
        beyond the line while they are up (feet and head, from the eye, from when they appear to their beat)."""
        for x, ez in near:
            if 1.2 < side * x < 6.2 and abs(ez - z) < CAB_LONG / 2 + 1.0:
                return False
        z0, z1 = z - CAB_LONG / 2 - .3, z + CAB_LONG / 2 + .3
        for e in seen:
            if side * e['x'] <= CAB:
                continue
            for k in range(6):
                eye = (e['appears'] + (e['due'] - e['appears'] + .1) * k / 5) * SPEED
                for h in (e['y'] + .15, e['y'] + 1.7):
                    for wall in (CAB, CAB + CAB_DEEP):
                        f = wall / abs(e['x'])
                        cz, cy = eye + (e['z'] - eye) * f, 1.65 + (h - 1.65) * f
                        if z0 < cz < z1 and cy < CAB_HIGH + .45:
                            return False
        return True

    stretches = [(a + 1.5, opens + .5)]
    if guards:
        runs, start, prev = [], None, None
        for g in sorted(guards, key=lambda e: e['z']):
            if start is None or g['z'] - prev > 12:
                if start is not None:
                    runs.append((start, prev))
                start = g['z']
            prev = g['z']
        runs.append((start, prev))
        stretches += [(z0 + 1.0, z1 + 6.5) for z0, z1 in runs if z0 > opens and z1 - z0 > 3]
    stretches.sort()
    joined = []
    for z0, z1 in stretches:
        if joined and z0 < joined[-1][1] + 1:
            joined[-1][1] = max(joined[-1][1], z1)
        else:
            joined.append([z0, z1])
    stretches = joined
    for z0, z1 in stretches:
        z, k = z0 + CAB_LONG / 2, 0
        while z + CAB_LONG / 2 <= z1:
            for side in (-1, 1):
                if clear(side, z) and not (side > 0 and opens < z and any(abs(z - (a + dz)) < 3 for dz in CORES)):
                    world.side(world.model(f'RaptureSwitchgear{(k + (side > 0)) % 2}', switchgear, variant=(k + (side > 0)) % 2), side, CAB, z)
            z += CAB_LONG + .5
            k += 1

    # ---- the transformer bank along the right, its doorways and its gallery
    cores = [a + dz for dz in CORES]
    bridges = sorted({round(e['z'], 1) for e in raised if e['z'] > opens and
                      (abs(e['x']) < 2.5 or any(f is not e and abs(f['z'] - e['z']) < .6 and f['x'] * e['x'] < 0 for f in raised))})
    to_core = {zb: any(abs(zb - c) < 8 for c in cores) for zb in bridges}
    gaps = [(c - 2.2, c + 2.2) for c in cores] + [(zb - 1.9, zb + 1.9) for zb in bridges if to_core[zb]]
    in_gap = lambda z, m=0.0: any(g0 - m <= z <= g1 + m for g0, g1 in gaps)
    doors = sorted([e['z'] for e in runners if e['x'] > 0 and opens < e['z'] < end and not in_gap(e['z'], 1.2)] +
                   [e['z'] for e in popins if e['x'] > 4.8 and opens < e['z'] < end and not in_gap(e['z'], 1.2)])
    merged = []
    for z in doors:
        if merged and z - merged[-1][1] < 2.4:
            merged[-1][1] = z
        else:
            merged.append([z, z])
    bays = []                                                         # (centre, opening)
    for z0, z1 in merged:
        bays.append(((z0 + z1) / 2, max(1.8, z1 - z0 + 1.4)))
    for c, op in bays:
        world.side(world.model(f'RaptureBankDoor{int(op * 10)}', bank_door, opening=op), 1, BANK, c)
    blocked = [(c - op / 2 - .05, c + op / 2 + .05) for c, op in bays] + gaps
    z, k = opens, 0
    while z < end:
        for long in (2.0, 1.0):
            if z + long <= end + .01 and all(z + long <= b0 or z >= b1 for b0, b1 in blocked):
                world.side(world.model(f'RaptureBankPanel{k % 2}{int(long)}', bank_panel, variant=k % 2, long=long), 1, BANK, z + long / 2)
                z += long
                k += 1
                break
        else:
            z += .5
    long = 8.0
    z = opens
    while z < end:
        world.side(world.model('RaptureGalleryDeck', gallery_deck, long=long), 1, BANK, z + long / 2)
        z += long
    world.deck(LIP_R, BANK, opens, z)
    for c in cores:                                                    # the ring catwalk round each core, its floor
        world.put(world.model('RaptureCoreRing', core_ring), CORE_X, c)
        world.put(world.model('RaptureCoreApron', core_apron), CORE_X, c)
    # The tesla machines stand on the bank's roof (rapture_world.chamber leaves them to this part from `opens`).

    # ---- raised enemies: bridges, the galleries, a balcony; each comes out onto its spot
    ride = what['giant'][1] * SPEED + 12.0             # beyond this the giant rides ahead over the lane: no handrail up into it
    for zb in bridges:
        x1 = CORE_X - RING_OUT + .3 if to_core[zb] else LIP_R + .2
        rail = zb < ride
        world.put(world.model(f'RaptureBridge{int(x1 * 10)}{"" if rail else "Low"}', bridge, LIP_L - .1, x1, rail=rail), 0, zb)
        world.deck(PIT_BACK if gallery_from is not None and left_gallery(zb) else LIP_L - .1, x1, zb - 1.2, zb + 1.2)   # it joins the pit gallery
    # Balconies: out from the right gallery for whoever stands further in than its lip, out from the pit gallery's
    # lip for whoever stands further in than that; each reaches 0.45 m past its figure's feet (no less far than
    # x 3.1 on the right), and figures within 3 m of each other along the lane share one. Each deck joins its
    # gallery's, so it is registered out to the gallery's back.
    lone = [e for e in raised if e['z'] >= opens and not any(abs(e['z'] - zb) < .7 for zb in bridges)]
    for side, wants in ((1, [e for e in lone if e['x'] > 0 and e['x'] - .35 < LIP_R]),
                        (-1, [e for e in lone if e['x'] < 0 and e['x'] + .35 > LIP_L and gallery_from is not None and left_gallery(e['z'])])):
        groups = []
        for e in sorted(wants, key=lambda e: e['z']):
            if groups and e['z'] - groups[-1][-1]['z'] < 3.0:
                groups[-1].append(e)
            else:
                groups.append([e])
        for group in groups:
            z0, z1 = min(e['z'] for e in group) + .2 - 1.3, max(e['z'] for e in group) + .2 + 1.3
            reach = round(min([3.1 if side > 0 else 9.0] + [abs(e['x']) - .45 for e in group]), 2)
            long, mid = round(z1 - z0, 2), (z0 + z1) / 2
            if side > 0:
                name = 'RaptureBalcony' if (reach, long) == (3.1, 2.6) else f'RaptureBalcony{int(reach * 100)}_{int(long * 100)}'
                world.put(world.model(name, balcony, long=long, x0=reach), 0, mid)
                world.deck(reach, BANK, z0, z1)
            else:
                name = f'RapturePitBalcony{int(reach * 100)}_{int(long * 100)}'
                world.put(world.model(name, balcony, long=long, x0=reach, x1=-LIP_L + .1, anchor=(-PIT_BACK - .05, DECK + 2.75)),
                          0, mid, yaw=180)
                world.deck(PIT_BACK, -reach, z0, z1)
    for e in raised:
        x, z = e['x'], e['z']
        kind = KIND.get(e['kind'], 'thug')
        name = f'RaptureCoreIn{nxt()}'
        if z < opens:                                                  # the switch room's gantry: along it from its end
            sx = -1 if x < 0 else 1
            _figure(world, name, e['appears'], x, DECK, z, [((sx * GANTRY - x, 0, .4), .8), ((0, 0, 0), 0)], kind)
        elif any(abs(z - zb) < .7 for zb in bridges):                  # a bridge: along it from its gallery end
            to = LIP_L - 1.2 if x < 0 else LIP_R + .8
            _figure(world, name, e['appears'], x, DECK, z, [((to - x, 0, .3), .8), ((0, 0, 0), 0)], kind)
        elif x < 0:                                                    # the pit gallery: from behind a cabinet on it
            if not left_gallery(z):
                continue
            if x + .35 > LIP_L:                                       # out on its balcony: along it from the gallery
                _figure(world, name, e['appears'], x, DECK, z, [((LIP_L - 1.2 - x, 0, .3), .8), ((0, 0, 0), 0)], kind)
                continue
            world.put(world.model('RaptureJunctionBox', junction_box), x - 1.7, z + .7, y=DECK)
            _figure(world, name, e['appears'], x, DECK, z, [((-1.6, 0, 2.1), .9), ((0, 0, 0), 0)], kind)
        else:
            world.side(world.model('RaptureGalleryDoor', gallery_door), 1, BANK, z + .9)
            _figure(world, name, e['appears'], x, DECK, z, [((BANK - .3 - x, 0, .9), .9), ((0, 0, 0), 0)], kind)

    # ---- floor figures: out of the doorways, over the rail out of the pit, down from the walkways, round cover
    reel, box = world.model('RaptureCableReel', cable_reel), world.model('RaptureJunctionBox', junction_box)
    paths = [(e['x'], e['z']) for e in floor] + [(x, e['z']) for e in runners for x in
                                                  [e['x'] + (1 if e['x'] > 0 else -1) * d * .5 for d in range(1, 11)]]

    def cover_free(cx, cz, own):
        """Nobody else stands or runs within 1.4 m of a prop there, and it is not in front of anyone (nearer the
        lane at the same depth)."""
        for x, z in paths:
            if (x, z) == own:
                continue
            if abs(x - cx) < 1.4 and abs(z - cz) < 1.4:
                return False
            if abs(z - cz) < 1.2 and abs(cx) < abs(x) and cx * x > 0:
                return False
        return PIT_BACK + .4 < cx < BANK - .8

    for e in popins:
        x, z, t = e['x'], e['z'], e['appears']
        if z < opens:
            continue
        kind = KIND.get(e['kind'], 'thug')
        name = f'RaptureCoreIn{nxt()}'
        over = [zb for zb in bridges if abs(zb - z) < 1.3]
        if abs(x) < 1.5 and over:                                     # down from the bridge overhead
            zb = over[0]
            _figure(world, name, t, x, 0.0, z, [((0, DECK, zb - z + .1), .12), ((.1, DECK - .5, (zb - z) * .6), .33),
                                                  ((0, 0, 0), 0)], kind)
        elif abs(x) < 1.5:                                            # a leap down off a gallery's lip into the lane
            lip = LIP_L - .45 if gallery_from is not None and left_gallery(z) else LIP_R + .45
            _figure(world, name, t, x, 0.0, z, [((lip - x, DECK, .6), .15), ((lip * .8 - x, DECK + .2, .45), .2),
                                                  ((0, 0, 0), 0)], kind)
        elif x <= -4.8:                                               # up out of the pit, over the rail
            path = [((-8.7 - x, -2.4, .3), .45), ((-7.75 - x, .2, .25), .25), ((-7.0 - x, 1.3, .15), .22),
                    ((-6.35 - x, 0, .05), .2), ((0, 0, 0), 0)]
            if x > -6.3:
                _figure(world, name, t, x, 0.0, z, path, kind)
            else:
                _figure(world, name, t, x, 0.0, z, path[:3] + [((0, 0, 0), 0)], kind)
        elif x < 0 and gallery_from is not None and left_gallery(z):  # down off the pit gallery's edge
            _figure(world, name, t, x, 0.0, z, [((LIP_L - .45 - x, DECK, .5), .15), ((LIP_L + .3 - x, DECK - .3, .3), .3),
                                                  ((0, 0, 0), 0)], kind)
        elif x > 4.8 and z < end and not in_gap(z, 1.2):              # out of a doorway in the bank
            c = min(bays, key=lambda b: abs(b[0] - z))[0]
            _figure(world, name, t, x, 0.0, z, [((BANK + .6 - x, 0, c - z), .9), ((0, 0, 0), 0)], kind)
        else:                                                          # from behind a reel or a junction box beside it
            sx = 1 if x > 0 else -1
            for cx, cz in ((x + sx * 1.55, z + .7), (x + sx * 1.45, z + 1.5), (x + sx * 2.2, z + .2)):
                if cover_free(cx, cz, (x, z)):
                    world.put(reel if int(z) % 2 else box, cx, cz, yaw=90 if sx > 0 else -90)
                    _figure(world, name, t, x, 0.0, z, [((cx - x + sx * .1, 0, cz - z + .9), .8), ((0, 0, 0), 0)], kind)
                    break


# ---------------------------------------------------------------- views (tools/model_view.py)
def _view(fill, *args, **more):
    from .rapture_palette import Palette
    root = Node('RaptureView' + fill.__name__)
    fill(root, Palette(True), *args, **more)
    return root


def view_switchgear():
    return _view(switchgear)


def view_gantry():
    return _view(portal, deck=True)


def view_bank():
    """A stretch of the transformer bank as the right side of the lane: panels, a doorway, the gallery over them."""
    from .rapture_palette import Palette
    p = Palette(True)
    root = Node('RaptureViewBank')
    for k, z in enumerate((-3.0, -1.0, 3.0)):
        bank_panel(root.child(f'RaptureViewBankPanel{k}', at=(0, 0, z)), p, variant=k % 2)
    bank_door(root.child('RaptureViewBankDoor', at=(0, 0, 1.0)), p)
    gallery_deck(root.child('RaptureViewBankDeck'), p)
    gallery_door(root.child('RaptureViewBankGalleryDoor', at=(0, 0, -2.0)), p)
    return root


def view_pit_gallery():
    return _view(pit_gallery)


def view_bridge():
    return _view(bridge, LIP_L - .1, LIP_R + .2)
