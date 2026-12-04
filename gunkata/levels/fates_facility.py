"""4b. The Klegger mining facility on Mustafar: the architecture of the lava works (round 3).

The owner's headset run found the lava works "very barren, and most enemies are just coming out of nothing": the
causeway ran through open lava with the machinery 9-16 m off and the raised droids on bare pads on girder legs. In
the film the duel runs through the facility itself: a dark, angular complex of sloping black walls built into the
rock over the lava rivers, its main block holding the control centre and the conference room with a long band of
tall slanted windows lit orange from the lava below; narrow walkways and gantries without rails join its buildings;
long collection arms (great tubular trusses on piers) reach out over the rivers; collector towers with hoppers stand
in the flow. This module builds that complex round the chart, so that the droids stand on it and come out of it:

- buildings on the kerbs (`_building`): a ground floor with doorways (a runner's run starts inside one, a droid that
  appears in place stands framed in front of one), a balcony at 4 m along the face where a droid stands, the slanted
  window band above, a sloped roof, a forecourt of black rock joining it to the causeway;
- walkway bridges across the lane at 4 m (`_walkway`), on the buildings or on stair towers (`_stair_tower`), for the
  droids in the middle columns; a truss rises behind the figure, never in front of its feet;
- collector towers (`_collector_tower`) whose tops carry the droids 8 m up, and kerb towers (`_kerb_tower`) where
  nothing may cross overhead (the rank, the helmet);
- the pipe runs along the causeway's kerbs (`_pipe_run`) that the guards of each duel come charging down;
- the collection arm across the route (`_collection_arm`) and the landing platform on its stalk (`_landing_pad`).

Everything is placed from the chart (world.chart): change the chart and the facility follows it. `facility()` says
which raised spots it carries (world.footing) and returns the footprints the dressing, the fountains and the booms
must keep clear of. Conventions as the rest of the level: a thing beside the lane is built with its face on +x and
placed on the left as it is, on the right turned 180 degrees (which also mirrors its z).
"""
from math import cos, radians, sin

from ..modelkit import Node, euler
from .fates_palette import SPEED

FACE = 7.2                  # a building's lane face: a droid in column ±2 (x ±6) stands on its balcony, its deck to 5.6
APRON = 2.8                 # the causeway's edge, where a building's forecourt meets it
DECK = 4.0                  # a balcony's, a walkway's, a tower platform's top
THIN = .22                  # decks are thin: the eye looks at their underside
LIP = .3                    # a deck's near edge stands this far in front of the feet
STAIR_X = 6.3               # a stair tower's middle, for a walkway with no building at that end
REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}


# ---------------------------------------------------------------- the models
def _building(node, p, length, high, doors=(), balconies=(), depth=7.0, windows='band', spires=0, flip=False):
    """A block of the facility, face on +x at x = 0, from z = -length/2 to length/2 (mirrored when `flip`, for the
    right of the lane). `doors`: z of each doorway in the ground floor (2 m wide, 2.7 m tall, a dark passage 4.5 m
    deep behind it); `balconies`: (z0, z1) of each balcony at DECK along the face (1.6 m deep: a droid at 1.2 m
    stands 0.4 m behind its lip). Above the ground floor the conference-room band of tall slanted windows lit from
    the lava (`windows='band'`) or a row of slits (`'slits'`), then a sloped roof back to `high`."""
    m = -1 if flip else 1
    doors = sorted(((m * d[0], d[1]) if isinstance(d, tuple) else (m * d, 2.4)) for d in doors)     # (z, width)
    balconies = sorted((min(m * a, m * b), max(m * a, m * b)) for a, b in balconies)
    steel, black, ember, lava, pale = (node.shape(s) for s in (p.steel, p.black, p.ember, p.lava, p.pale))
    L = length / 2
    tall, back = 2.7, 4.5
    # The ground floor's face, 0.6 m thick, in pieces between the doorways.
    edges = [-L] + [v for z, wide in doors for v in (z - wide / 2, z + wide / 2)] + [L]
    for a, b in zip(edges[::2], edges[1::2]):
        if b - a > .05:
            steel.box((-.3, DECK / 2, (a + b) / 2), (.6, DECK, b - a))
    for z, wide in doors:
        steel.box((-.3, (tall + DECK) / 2, z), (.6, DECK - tall, wide))                        # the lintel
        black.box((-back, tall / 2, z), (.1, tall, wide))                                       # the passage: its back
        black.box((-back / 2 - .3, tall + .05, z), (back - .6, .1, wide))                       # its ceiling
        for s in (-1, 1):
            black.box((-back / 2 - .3, tall / 2, z + s * wide / 2), (back - .6, tall, .08))     # and its sides
            ember.box((.02, tall / 2, z + s * (wide / 2 + .05)), (.04, tall, .1))               # the frame, lit
        ember.box((.02, tall + .05, z), (.04, .1, wide + .2))
        black.box((.0, tall - .25, z), (.12, .5, wide - .1))                                    # the blast door, slid up
    # Buttresses down the face between the doorways, and a lit seam at the top of the ground floor.
    z = -L + 2.0
    while z < L - 1.0:
        if all(abs(z - d) > w / 2 + .5 for d, w in doors):
            black.box((.15, DECK / 2 - .2, z), (.3, DECK - .4, .5), taper=(.6, 1))
        z += 4.0
    ember.box((.02, DECK - .55, 0), (.04, .06, length))
    # Above: a sheer metre behind the balcony, then the slanted band, then the roof.
    steel.box((-.3, DECK + .5, 0), (.6, 1.0, length))
    if windows == 'band':
        lean, top = 1.5, 8.5
        ember.plate([(-.05, DECK + 1.0, -L), (-.05, DECK + 1.0, L), (-lean - .05, top, L), (-lean - .05, top, -L)], .06)
        z = -L
        while z <= L + .01:                                                                      # mullions
            black.plate([(.0, DECK + 1.0, z - .08), (.0, DECK + 1.0, z + .08), (-lean, top, z + .08), (-lean, top, z - .08)], .1)
            z += 1.2
        black.plate([(.02, DECK + 2.6, -L), (.02, DECK + 2.6, L), (-.66, DECK + 2.75, L), (-.66, DECK + 2.75, -L)], .08)
    else:
        lean, top = 1.0, DECK + 2.6
        steel.plate([(-.05, DECK + 1.0, -L), (-.05, DECK + 1.0, L), (-lean, top, L), (-lean, top, -L)], .1)
        z = -L + 1.5
        while z < L - 1.0:
            lava.plate([(.0, DECK + 1.5, z - .5), (.0, DECK + 1.5, z + .5), (-lean * .6, DECK + 2.2, z + .5), (-lean * .6, DECK + 2.2, z - .5)], .12)
            z += 3.0
    black.plate([(-lean, top, -L), (-lean, top, L), (-depth, high, L), (-depth, high, -L)], .12)          # the roof
    for z in (-L, L):                                                                                       # the ends
        steel.plate([(0, 0, z), (0, DECK + 1.0, z), (-lean, top, z), (-depth, high, z), (-depth, 0, z)], .2)
    steel.box((-depth, high / 2, 0), (.2, high, length))                                                  # the back
    for k in range(spires):                                                                                  # the spires
        z = (k - (spires - 1) / 2) * length * .5
        black.tube((-depth + .3, high - .6, z), (-depth + .3, high + 4.5, z), .4, .05, sides=5)
        lava.dome((-depth + .3, high + 4.5, z), (.15, .15, .15), sides=5, bands=2, sweep=180)
    # The balconies: thin decks on brackets against the wall, a lit strip under the lip; nothing in front of the feet.
    for a, b in balconies:
        steel.box((.8, DECK - THIN / 2, (a + b) / 2), (1.6, THIN, b - a))
        lava.box((1.58, DECK - THIN - .03, (a + b) / 2), (.04, .04, b - a))
        z = a + .3
        while z < b:
            steel.plate([(0, DECK - THIN, z), (.9, DECK - THIN, z), (0, DECK - 1.2, z)], .12)
            z += 2.0
    # The forecourt: black rock from the face to the causeway's edge, with a lit seam where the lava meets it.
    black.box(((FACE - APRON) / 2, -.04, 0), (FACE - APRON, .18, length))             # its top over the lava
    ember.box((FACE - APRON, .01, 0), (.1, .02, length))


def _walkway(node, p, x0, x1, backs=()):
    """A walkway bridge across the lane at DECK, from x0 to x1, its feet line at z = 0: the deck from LIP in front of
    the feet to a metre behind them, 0.22 m thick, a lit strip under its lip, and a truss rising behind the figures
    (its chords at deck level and 1.2 m up, along z = 0.85) behind each figure (`backs`: their x), three metres of
    it: a truss the whole width hid the droids beyond it on the balconies. No rail in front; no post in the lane."""
    steel, black, lava = node.shape(p.steel), node.shape(p.black), node.shape(p.lava)
    span, mid = x1 - x0, (x0 + x1) / 2
    steel.box((mid, DECK - THIN / 2, .35), (span, THIN, 1.3))
    lava.box((mid, DECK - THIN - .03, -LIP + .03), (span, .04, .04))
    for c in backs:
        a0, a1 = max(x0, c - 1.5), min(x1, c + 1.5)
        for y in (DECK + .05, DECK + 1.25):
            steel.box(((a0 + a1) / 2, y, .85), (a1 - a0, .12, .14))
        x, k = a0, 0
        while x < a1 - .01:
            step = min(1.5, a1 - x)
            steel.box((x, DECK + .65, .85), (.1, 1.2, .12))
            a, b = ((x, DECK + .05), (x + step, DECK + 1.25)) if k % 2 == 0 else ((x, DECK + 1.25), (x + step, DECK + .05))
            steel.tube((a[0], a[1], .85), (b[0], b[1], .85), .045, sides=3)
            x += step
            k += 1
        steel.box((a1, DECK + .65, .85), (.1, 1.2, .12))
    black.box((mid, DECK - THIN - .15, .85), (span, .3, .2))                                  # a keel behind the feet


def _stair_tower(node, p, high=DECK, flip=False, rail=True):
    """A lattice stair tower that carries the end of a walkway (centred on its origin, its lane side on +x): four
    corner posts, girts, a landing at the walkway, and flights of steps zigzagging down its outer side. `rail=False`:
    the posts stop at the landing, for a droid who stands on it (a rail round him would hide him)."""
    m = -1 if flip else 1
    steel, black, ember = node.shape(p.steel), node.shape(p.black), node.shape(p.ember)
    h = .7
    top = high + 1.2 if rail else high - THIN
    for sx in (-1, 1):
        for sz in (-1, 1):
            steel.tube((sx * h, 0, sz * h), (sx * h, top, sz * h), .07, sides=4)
    for y in (1.3, 2.6, high - .1, high + 1.2)[:4 if rail else 3]:
        for a, b in (((-h, -h), (h, -h)), ((h, -h), (h, h)), ((h, h), (-h, h)), ((-h, h), (-h, -h))):
            steel.tube((a[0], y, a[1]), (b[0], y, b[1]), .04, sides=3)
    steel.box((0, high - THIN / 2, 0), (1.6, THIN, 1.6))                                     # the landing
    black.box((0, .1, 0), (1.9, .2, 1.9))
    flights = ((0, .1, h + .05, 1.3), (1.3, 1.3, h + .05, 2.6), (2.6, 2.6, h + .05, high - .1))
    for k, (y0, _, x, y1) in enumerate(flights):                                                # the flights, on the far side
        z0, z1 = (-h, h) if k % 2 == 0 else (h, -h)
        black.plate([(-x - .45, y0, m * z0), (-x + .1, y0, m * z0), (-x + .1, y1, m * z1), (-x - .45, y1, m * z1)], .08)
        steps = 5
        for s in range(steps):
            f = (s + .5) / steps
            steel.box((-x - .18, y0 + (y1 - y0) * f + .05, m * (z0 + (z1 - z0) * f)), (.55, .04, .2))
    ember.box((h + .02, high - .5, 0), (.03, .06, 1.2))


def _collector_tower(node, p, high=8.0, passage=None, gallery=None, flip=False):
    """A collector tower in the flow (its lane face at x = 0, the body out to x = -3, from z = 0.3 to 3.3 behind a
    droid whose feet are at z = 0.6 on its top): a square steel shaft with lit seams, a deck on top whose near edge is
    in front of the feet, the hopper and its chute behind the figure, a pipe down into the lava. `passage`: z of a
    way through its base along x, for a droid who runs out of it. `gallery`: (x, z) of the feet of a droid on a gallery
    at DECK from its lane face (x from the face, z from the top's droid; the deck's edges 0.4 and 0.3 m in front of them)."""
    m = -1 if flip else 1
    steel, black, ember, lava = node.shape(p.steel), node.shape(p.black), node.shape(p.ember), node.shape(p.lava)
    z0, z1 = .3, 3.3
    cut = (passage - .8, passage + .8) if passage is not None else None
    base = min(z0, cut[0] - .6) if cut else z0          # a runner's way in front of the shaft: the base reaches forward
    pieces = [(base, z1)] if cut is None else [(base, max(base, cut[0])), (min(z1, cut[1]), z1)]
    for a, b in pieces:
        if b - a > .05:
            black.box((-1.5, 1.35, m * (a + b) / 2), (3.0, 2.7, b - a))
    if cut is not None:
        black.box((-1.5, 2.65, m * passage), (3.0, .1, 1.6))                    # the way through: its dark ceiling
        steel.box((-1.5, 2.85, m * passage), (3.0, .3, 1.7))                   # and its lintel
        ember.box((.03, 2.75, m * passage), (.04, .08, 1.8))
    steel.box((-1.5, (2.7 + high) / 2, m * (z0 + z1) / 2), (3.0, high - 2.7 - THIN, z1 - z0))
    for y in (2.7, DECK, 6.0):
        if y < high - .3:
            ember.box((.02, y, m * (z0 + z1) / 2), (.04, .06, z1 - z0 - .2))
    steel.box((-1.5, high - THIN / 2, m * (z0 + z1) / 2), (3.4, THIN, z1 - z0 + .3))               # the top: lip at z = 0.15
    if gallery is not None:
        # The gallery: from the lane face out to 0.4 m past the droid's feet (at x = gx, z = 0.6 + gz), from 0.3 m in
        # front of them back to the tower, with a lit lip; it stands out from the tower's face on a bracket.
        gx, gz = gallery
        out, a, b = gx + .4, .3 + gz, z1
        steel.box((out / 2, DECK - THIN / 2, m * (a + b) / 2), (out, THIN, b - a))
        lava.box((out - .02, DECK - THIN - .03, m * (a + b) / 2), (.04, .04, b - a))
        steel.box((-.4, DECK - .6, m * (a + z0) / 2), (.8, 1.2, max(.2, z0 - a)))          # a pier under it where it leaves the tower
        steel.plate([(0, DECK - THIN, m * (z0 + .9)), (out * .8, DECK - THIN, m * (z0 + .9)), (0, DECK - 1.6, m * (z0 + .9))], .12)
    # The hopper behind the figure: an inverted pyramid on legs, ore glowing in it, a chute down the far side.
    hz = m * (z1 - .9)
    black.box((-1.5, high + 1.3, hz), (2.4, 1.6, 1.4), taper=(1.4, 1.3))
    lava.box((-1.5, high + 2.12, hz), (2.6, .05, 1.6))
    steel.tube((-2.6, high + .4, hz), (-4.5, 1.0, hz), .25, sides=5)
    lava.box((-4.8, .03, hz), (1.4, .03, 1.4))


def _kerb_tower(node, p, passage=None, flip=False):
    """A squat collector tower on the causeway's kerb where nothing may cross overhead (its lane face at x = 0, the
    body out to x = -3): a deck at DECK cantilevered a metre over the lane side for a droid whose feet are at
    x = +0.6, z = 0.6 (the deck's edge 0.4 m in front of them), the hopper rising behind the figure, a way through the base at `passage` for a runner."""
    m = -1 if flip else 1
    steel, black, ember, lava = node.shape(p.steel), node.shape(p.black), node.shape(p.ember), node.shape(p.lava)
    z0, z1 = .3, 3.3
    cut = (passage - .8, passage + .8) if passage is not None else None
    pieces = [(z0, z1)] if cut is None else [(z0, max(z0, cut[0])), (min(z1, cut[1]), z1)]
    for a, b in pieces:
        if b - a > .05:
            black.box((-1.5, (DECK - THIN) / 2, m * (a + b) / 2), (3.0, DECK - THIN, b - a), taper=(.92, 1))
    if cut is not None:
        black.box((-1.5, 1.35, m * max(z0, min(z1, passage))), (3.0, .1, 1.6))
        ember.box((.03, 2.75, m * passage), (.04, .08, 1.8))
        steel.box((-1.5, 2.85, m * passage), (3.0, .3, 1.7))                                   # the lintel over the way
    steel.box((-1.0, DECK - THIN / 2, m * (z0 + .45)), (4.0, THIN, z1 - z0 + .3))           # the deck, to x = +1.0
    lava.box((.98, DECK - THIN - .03, m * (z0 + .45)), (.04, .04, z1 - z0 + .3))
    steel.plate([(0, DECK - THIN, m * .4), (1.0, DECK - THIN, m * .4), (0, DECK - 1.4, m * .4)], .12)   # its bracket
    # Behind the figure: a cabin with a lit slit and the hopper on its roof.
    black.box((-1.9, DECK + 1.3, m * 2.3), (2.2, 2.6, 2.0), taper=(.85, .9))
    ember.box((-.78, DECK + 1.6, m * 2.3), (.04, .3, 1.4))
    black.box((-1.9, DECK + 3.25, m * 2.3), (2.0, 1.4, 1.6), taper=(1.4, 1.3))
    lava.box((-1.9, DECK + 3.97, m * 2.3), (2.4, .05, 2.0))
    steel.tube((-3.0, DECK + 1.0, m * 2.3), (-5.0, .5, m * 2.3), .22, sides=5)


def _hut(node, p, door=2.2):
    """A lava collector's hut on a rock in the flow (face on +x at x = 0, centred on its origin along z): a squat
    sloped block of black plate, a lit doorway `door` metres wide facing the lane with a dark room behind it (wide
    enough for every droid who runs out of it), a vent stack."""
    steel, black, ember, lava, rock = (node.shape(s) for s in (p.steel, p.black, p.ember, p.lava, p.rock))
    h = door / 2 + 1.3                                   # half its length
    rock.box((-1.6, -.3, 0), (4.6, 1.0, 2 * h + .6), taper=(.85, .85))
    for z in (-(door / 2 + .65), door / 2 + .65):
        steel.box((-.3, 1.75, z), (.6, 3.5, 1.3))
    steel.box((-.3, 3.1, 0), (.6, .8, door))
    black.box((-2.9, 1.4, 0), (.1, 2.8, door))
    black.box((-1.6, 2.75, 0), (2.6, .1, door))
    for z in (-door / 2 - .05, door / 2 + .05):
        black.box((-1.6, 1.35, z), (2.6, 2.7, .1))
        ember.box((.02, 1.35, z), (.04, 2.7, .1))
    ember.box((.02, 2.72, 0), (.04, .08, door + .2))
    black.plate([(0, 3.5, -h), (0, 3.5, h), (-3.2, 4.4, h), (-3.2, 4.4, -h)], .14)
    for z in (-h, h):
        steel.plate([(0, 0, z), (0, 3.5, z), (-3.2, 4.4, z), (-3.2, 0, z)], .12)
    steel.box((-3.2, 2.2, 0), (.12, 4.4, 2 * h))
    black.tube((-2.4, 4.2, h - 1.0), (-2.4, 6.2, h - 1.0), .3, .22, sides=5)
    lava.dome((-2.4, 6.2, h - 1.0), (.24, .1, .24), sides=5, bands=2, sweep=180)


def _pipe_run(node, p, length=4.0):
    """A run of the facility's hot pipes along the causeway's kerb (centred on its origin, along z): two pipes low and
    one over them on saddles, glowing collars. 1.05 m tall: the guards of a duel charge down between
    two of them."""
    steel, black, lava, ember = node.shape(p.steel), node.shape(p.black), node.shape(p.lava), node.shape(p.ember)
    L = length / 2
    for x, y, r in ((-.18, .24, .16), (.18, .24, .16), (0, .8, .24)):
        steel.tube((x, y, -L), (x, y, L), r, sides=6)
    for z in (-L + .4, L - .4):
        black.box((0, .45, z), (.6, .9, .18))
    z = -L + 1.0
    while z < L:
        lava.tube((0, .8, z - .04), (0, .8, z + .04), .27, sides=6)
        z += 2.0
    ember.box((0, 1.05, 0), (.05, .02, length - .4))


def _collection_arm(node, p, span=30.0, high=9.5):
    """A collection arm crossing the route (along x, centred on its origin): the great tube of the arm with its rings
    and lit seams, on a pier at each end (one on the roof of a building, one in the lava), the collector's hopper and
    nozzle hanging over the river at the far end."""
    steel, black, ember, lava = node.shape(p.steel), node.shape(p.black), node.shape(p.ember), node.shape(p.lava)
    h = span / 2
    steel.tube((-h, high, 0), (h, high, 0), 1.25, sides=8)
    x = -h + 1.0
    while x < h:
        black.tube((x - .12, high, 0), (x + .12, high, 0), 1.42, sides=8)
        ember.tube((x + .6, high, 0), (x + .64, high, 0), 1.3, sides=8)
        x += 2.0
    for sx in (-1, 1):                                                                   # the piers
        black.box((sx * (h - 1.5), high / 2, 0), (2.0, high, 2.2), taper=(.7, .8))
        steel.box((sx * (h - 1.5), high + .2, 0), (2.8, 1.2, 3.0))
    steel.box((h + 1.4, high - 1.0, 0), (2.8, 2.6, 2.6), taper=(.6, .6))                 # the collector at its end
    steel.tube((h + 1.4, high - 2.4, 0), (h + 2.6, .4, 0), .35, .5, sides=6)
    lava.box((h + 2.6, .03, 0), (2.6, .03, 2.6))


def _landing_pad(node, p):
    """The facility's landing platform on its stalk, jutting out over the lava (face on +x): a round deck with a lit
    rim on a tapering column, braced back to the rock."""
    steel, black, ember, pale = node.shape(p.steel), node.shape(p.black), node.shape(p.ember), node.shape(p.pale)
    black.lathe((0, 0, 0), (0, 7.0, 0), ((0, 2.4), (.6, 1.2), (1, 1.0)), sides=8)
    steel.lathe((0, 7.0, 0), (0, 7.5, 0), ((0, 5.5), (1, 5.8)), sides=12)
    ember.lathe((0, 7.5, 0), (0, 7.55, 0), ((0, 5.7), (1, 5.7)), sides=12)
    pale.lathe((0, 7.52, 0), (0, 7.56, 0), ((0, 1.2), (1, 1.2)), sides=8)
    black.tube((-.9, 5.5, 0), (-6.0, .5, 0), .5, sides=5)


def _bank(node, p, length=16.0):
    """The high ground: a bank of black volcanic sand rising from the causeway's left kerb (face on +x, centred on
    its origin along z), lava trickling down gullies in it."""
    black, rock, lava = node.shape(p.black), node.shape(p.rock), node.shape(p.lava)
    L = length / 2
    black.hull([[(-.0, 0, -L), (-.0, 0, L), (-1.5, 0, L), (-1.5, 0, -L)],
                [(-2.5, 1.6, -L), (-2.5, 1.4, L), (-4.0, 1.7, L), (-4.0, 1.9, -L)],
                [(-9.0, 7.0, -L), (-9.0, 6.4, L), (-11.0, 6.6, L), (-11.0, 7.2, -L)]])
    for k, z in enumerate((-L * .6, 0.0, L * .55)):
        lava.plate([(-.6, .3, z - .1), (-.6, .3, z + .1), (-8.0, 6.3, z + .3), (-8.0, 6.3, z - .2)], .06)
        x = -3.0 - k
        rock.box((x, 1.6 + (-x - 2.5) * .83 - .1, z + 1.2), (1.4, 1.2, 1.6), taper=(.5, .6), rot=euler(y=30 * k))


# ---------------------------------------------------------------- placing it round the chart
def _spots(chart):
    """Raised spots, floor spots and run starts of the chart: ([(x, y, z)], [(x, z, seq, t)], [(x, z, start_x, start_z)])."""
    floors, runs = [], []
    for seconds, row in chart.rows.items():
        for target in row['targets']:
            if target['enemyType'] in ('Shield', 'FlyingBomb', 'Mounted Enemy'):
                continue
            col, level = (int(v) for v in target['placement'].split(','))
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            if level or abs(offset[1]) > .5:
                continue
            x, z = col * 3 + offset[0], seconds * SPEED + REACH[target['distance']] + offset[2]
            seq = target['enemySequence']
            floors.append((x, z, seq, seconds))
            if not seq.startswith(('BeatSpawn', '__RobotLand')):
                if col:
                    runs.append((x, z, x + (5.0 if col > 0 else -5.0), z))
                else:
                    runs.append((x, z, x, z + 5.0))
    return list(chart.raised), floors, runs


def guard_spawns(chart):
    """z where each guard appears (1.25 s before its cue, 10 m ahead of the player) and its x."""
    out = []
    for seconds, row in chart.rows.items():
        for target in row['targets']:
            if target['enemyType'] == 'Shield':
                offset = [float(v) for v in target['enemyOffset'].split(',')]
                out.append((offset[0], (seconds - 1.25) * SPEED + 10.0))
    return sorted(out, key=lambda s: s[1])


# The facility's blocks along the route, from the chart's places (z from where['lava'][0], the dock hatch):
# (name, side, from, to, high, windows, spires). The control centre faces the gatehouse walkway; the pump station
# feeds the collection arm; the outbuildings line the river where the barge breaks away (the right stays open for it).
BLOCKS = (('FatesControlCentre', -1, 26.0, 63.0, 13.0, 'band', 2),
          ('FatesPumpStation', -1, 64.0, 89.5, 7.5, 'slits', 0),   # to 89.5: 100 b1.5's droid stands on its balcony
          ('FatesCollector', 1, 66.0, 90.0, 6.5, 'slits', 0),
          ('FatesWorkshop0', -1, 90.0, 102.0, 6.0, 'slits', 0),
          ('FatesWorkshop1', -1, 106.0, 122.0, 7.0, 'band', 0))


def facility(world, where, keep=(), rank=None, overhead_until=None):
    """Build the facility round the chart. `keep`: (z0, z1, side) stretches the set pieces need (the gantry
    collapses, the tower, the barge), where no building goes; `rank`: (z0, z1) of the rank of droids (no walkway
    crosses it); `overhead_until`: z after which nothing crosses over the lane (the helmet). Returns the footprints
    [(z0, z1, side, x_in, x_out)] that the dressing, the fountains and the booms keep clear of."""
    p = world.p
    start, end = where['lava']
    raised, floors, runs = _spots(world.chart)
    raised = [r for r in raised if start < r[2] < end]
    floors = [f for f in floors if start < f[1] < end]
    runs = [r for r in runs if start < r[1] < end]
    footprints = []
    blocked = lambda z0, z1, side: any(a < z1 and z0 < b and s == side for a, b, s in keep)

    # 1. The blocks, with a door where a runner starts inside one, or a droid appears in front of its face.
    blocks = []
    for name, side, a, b, high, windows, spires in BLOCKS:
        z0, z1 = start + a, start + b
        if blocked(z0, z1, side):
            continue
        mid = (z0 + z1) / 2
        doors = [sz for x, z, sx, sz in runs if side * sx > FACE - .5 and z0 + 1.5 < sz < z1 - 1.5]
        doors += [z for x, z, seq, _ in floors if side * x > FACE - 2.2 and seq.startswith('BeatSpawn') and z0 + 1.5 < z < z1 - 1.5]
        merged = []                         # one doorway, wide enough for all of them, for spots close together
        for z in sorted(doors):
            if merged and z - merged[-1][-1] < 3.0:
                merged[-1].append(z)
            else:
                merged.append([z])
        merged = [((group[0] + group[-1]) / 2, group[-1] - group[0] + 2.4) for group in merged]     # (z, width)
        decks = []
        for x, y, z in raised:
            if abs(y - DECK) < .3 and abs(side * x - (FACE - 1.2)) < .35 and z0 + 1.0 < z < z1 - 1.0:
                decks.append((z - 1.6, z + 2.2))
                world.footing(x, y, z, name)
        joined = []
        for a_, b_ in sorted(decks):
            if joined and a_ <= joined[-1][1] + 1.0:
                joined[-1] = (joined[-1][0], max(joined[-1][1], b_))
            else:
                joined.append((max(z0 + .2, a_), b_))
        joined = [(a_, min(z1 - .2, b_)) for a_, b_ in joined]
        node = Node(name)
        _building(node, p, z1 - z0, high, doors=[(z - mid, w) for z, w in merged], balconies=[(a_ - mid, b_ - mid) for a_, b_ in joined],
                  windows=windows, spires=spires, flip=side > 0)
        world.models[name] = node
        world.side(name, side, FACE, mid)
        footprints.append((z0, z1, side, FACE - .4, FACE + 8.0))
        footprints.append((z0, z1, side, APRON, FACE))                     # the forecourt
        blocks.append((side, z0, z1))
    in_block = lambda side, z: any(s == side and a < z < b for s, a, b in blocks)

    # 2. Droids 8 m up stand on collector towers; those over the middle columns on walkways (or, where nothing may
    # cross the lane, on kerb towers).
    towers = 0

    def kerb_tower(x, y, z, side):
        nonlocal towers
        name = f'FatesKerbTower{towers}'
        towers += 1
        node = Node(name)
        face = abs(x) + .6
        passage = None
        for rx, rz, sx, sz in runs:
            if side * rx > 0 and side * sx > face and z < rz < z + 3.6:
                passage = rz - z + .6
        _kerb_tower(node, p, passage=passage, flip=side > 0)
        world.models[name] = node
        world.side(name, side, face, z - .6)
        world.footing(x, y, z, name)
        footprints.append((z - .5, z + 3.5, side, face, face + 4.0))

    for x, y, z in sorted(raised, key=lambda r: -r[1]):          # the towers' tops first: their galleries take the rest
        if world.carried(x, y, z):
            continue
        side = 1 if x > 0 else -1
        runner = [sz for rx, rz, sx, sz in runs if abs(sz - (z + 1.8)) < 2.0 and side * sx > abs(x) - 1.5]
        if abs(y - 2 * DECK) < .3:
            name = f'FatesCollectorTower{towers}'
            towers += 1
            node = Node(name)
            face = abs(x) - 1.5
            passage = None
            for rx, rz, sx, sz in runs:
                if side * sx > face and z - 1.4 < rz < z + 3.0:
                    passage = rz - z + .6
            gallery = None
            for x2, y2, z2 in raised:           # a droid at DECK beside it, over the lane: on the tower's gallery
                if abs(y2 - DECK) < .3 and side * x2 > 0 and abs(x2) < face and -3.0 < z2 - z < .3 and not world.carried(x2, y2, z2):
                    gallery = (face - abs(x2), z2 - z)
                    world.footing(x2, y2, z2, name)
            _collector_tower(node, p, high=y, passage=passage, gallery=gallery, flip=side > 0)
            world.models[name] = node
            world.side(name, side, face, z - .6)
            world.footing(x, y, z, name)
            footprints.append((min(z - .5, z + (passage if passage is not None else 0) - 2.0), z + 3.5, side, face, face + 5.0))
        elif abs(y - DECK) < .3 and getattr(world.chart, 'stair_footings', False) and abs(abs(x) - 6.0) < .35:
            # (Only for a chart that asks for it: r4alt's volley.) A droid in column ±2 where no block stands on its
            # side: on the landing of a stair tower of its own, its lip 0.4 m in front of the feet.
            name = world.model(f'FatesStairPerch{"R" if side > 0 else "L"}', _stair_tower, flip=side > 0, rail=False)
            world.side(name, side, abs(x) + .4, z)
            world.footing(x, y, z, name)
            footprints.append((z - 1.0, z + 1.0, side, abs(x) - .4, abs(x) + 1.2))
        elif abs(y - DECK) < .3 and abs(abs(x) - 6.0) < .35:
            # A droid in column ±2 where no block's balcony carries him (no block on that side there, or he stands
            # within a metre of its end): a kerb tower of the works of his own, its deck out over the kerb to his feet.
            kerb_tower(x, y, z, side)
        elif abs(y - DECK) < .3 and abs(x) < 4.6:
            over = (rank and rank[0] - 2 < z < rank[1] + 2) or (overhead_until and z > overhead_until)
            if over:
                kerb_tower(x, y, z, side)
                continue
            # A walkway from whatever stands at each end: a block's balcony face, a tower, or a stair tower of its own.
            ends = []
            for s in (-1, 1):
                if in_block(s, z):
                    ends.append(s * FACE)
                else:
                    ends.append(s * STAIR_X)
                    name = world.model(f'FatesStairTower{"R" if s > 0 else "L"}', _stair_tower, flip=s > 0)
                    world.side(name, s, STAIR_X, z + .35)
                    footprints.append((z - .5, z + 1.2, s, STAIR_X - 1.0, STAIR_X + 1.0))
            name = f'FatesWalkway{towers}'
            towers += 1
            node = Node(name)
            backs = [x]
            world.footing(x, y, z, name)
            for x2, y2, z2 in raised:                       # anyone else standing on the same deck
                if abs(y2 - DECK) < .3 and abs(z2 - z) < .3 and abs(x2) < abs(ends[0]) and not world.carried(x2, y2, z2):
                    world.footing(x2, y2, z2, name)
                    backs.append(x2)
            _walkway(node, p, ends[0], ends[1], backs)
            world.models[name] = node
            world.put(name, 0, z)

    # 3. The pipe runs the guards charge down: a 4 m run either side wherever a guard appears, unless somebody
    # stands or runs in there.
    def clear(x, z, radius=1.7):
        """Nobody stands within `radius` of (x, z) on the floor, and no run passes it."""
        if any(abs(fx - x) < radius and abs(fz - z) < radius for fx, fz, _, _ in floors):
            return False
        for fx, fz, sx, sz in runs:
            lo, hi = min(fx, sx) - radius, max(fx, sx) + radius
            if lo < x < hi and min(fz, sz) - radius < z < max(fz, sz) + radius:
                return False
        return True

    seen = set()
    pipe = world.model('FatesPipeRun', _pipe_run)
    for gx, gz in guard_spawns(world.chart):
        if not start + 4 < gz < end:
            continue
        cell = round((gz - start) / 4.0)
        if cell in seen:
            continue
        seen.add(cell)
        z = start + cell * 4.0
        for s in (-1, 1):
            if clear(s * 2.55, z - 1.4) and clear(s * 2.55, z + 1.4):
                world.put(pipe, s * 2.55, z)

    # 4. A hut on a rock in the lava wherever a droid runs in from beyond the causeway and no block stands there:
    # its run starts inside, behind the door (piers() lays the gangway from the kerb to it).
    groups = []                             # run starts within 4 m of each other share a hut, one door for all
    for fx, fz, sx, sz in sorted(runs, key=lambda r: (r[2] > 0, r[3])):
        side = 1 if sx > 0 else -1
        if abs(sx) < APRON + 1.5 or in_block(side, sz) or any(a - 1 < sz < b + 1 and s_ == side and inner < abs(sx) < outer
                                                                 for a, b, s_, inner, outer in footprints):
            continue
        # A set piece's stretch is 16 m about it; a hut keeps clear of its middle 6 m (a collapsing gantry's island is
        # 5 m across; it falls, splashes and throws its debris away from the lane, beyond where a hut stands).
        if any(a + 5 < sz + 2.4 and sz - 2.4 < b - 5 and s_ == side for a, b, s_ in keep):
            continue
        if groups and groups[-1][0] == side and sz - groups[-1][2] < 4.0:
            groups[-1][2] = sz
            groups[-1][3] = max(groups[-1][3], abs(sx))
        else:
            groups.append([side, sz, sz, abs(sx)])
    for side, a, b, out in groups:
        door = round(b - a + 2.2, 1)
        name = world.model(f'FatesHut{door:g}', _hut, door)
        world.side(name, side, out - .9, (a + b) / 2)
        half = door / 2 + 1.3
        footprints.append(((a + b) / 2 - half, (a + b) / 2 + half, side, out - 1.0, out + 3.5))
    return footprints


def landmarks(world, where, rank=None, helmet=None):
    """What stands beyond the buildings: the collection arm over the pump station's stretch, the landing platform off
    the control centre, the high ground from the rank on."""
    start, end = where['lava']
    world.put(world.model('FatesCollectionArm', _collection_arm), 1.0, start + 77.5)
    world.side(world.model('FatesLandingPad', _landing_pad), -1, 18.0, start + 50.0)
    if rank:                                                    # the high ground, from beyond the rank to the helmet
        z = rank[1] + 12.0
        while z < (helmet if helmet else end) - 6.0:
            world.side(world.model('FatesBank', _bank), -1, 9.0, z)
            z += 16.0
