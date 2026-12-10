"""Entrances for Ring Assault: places for enemies to come from, near the lane. Off unless GUNKATA_HALO_ENTRANCES=1.

A trial set of world additions (the level's default build, its tests and its released slices are unchanged while the
switch is off). With it on:

  * a doorway in the builders' fin behind every figure on a ledge: a dark door in the fin's lane face, a hood over
    the figure (the lintel of its doorway) and two jambs behind it, outside every sight line to it;
  * a portal at each figure on a builders' bridge: a lintel from the emitter post beside the figure over its head;
  * a chest-high stump beside every floor enemy that appears where it stands off the lane (a pop-in or a
    stand-in 1.5 to 7.5 m out) with nothing beside it: a sheared builders' pylon in the open places, a console
    block in the vault, the hall and the control room; placed on the far side of the figure, never between it and
    the lane, and only where it hides nobody;
  * room kept clear for the energy barricades, so a figure can step out from behind one in the snow canyon too;
  * the shared entrance builder (gunkata/footholds.py, docs/layout.md "Entrances") in the builders' style: a wall
    with a dark door behind a floor enemy that appears in the open, a doorway across a side runner's run, a gate over
    the lane behind anything that appears in it; and the shared carving, which opens enemy paths through the canyon's
    repeated dressing. Kept clear of the bridge of light (nothing to stand on beside it) and of the walker's stomp.

Every part is tested by the shared code against the enemies' sight lines and paths before it is kept; the hand-made
parts here use the level's own sight-line test (halo_places._blocks).
"""
import os

from ..footholds import Footholds, Style, _frame, _panel
from .halo_palette import Palette

ON = os.environ.get('GUNKATA_HALO_ENTRANCES') == '1'
SPEED = 3.0
REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}

HOOD = (2.45, 2.75)            # the lintel over a figure: underside and top above its feet
DOOR = (1.1, 2.3)              # a dark door in a fin: width along the route, height


class Builders(Style):
    """The builders' architecture of the ring: gunmetal slabs, a white plinth, a seam of blue light; dark doors."""
    name, describe = 'ring-builders', "the ring builders' gunmetal slabs, white plinths, seams of light, dark doors"

    def palette(self, modkit):
        p = Palette(modkit)
        return {'mass': p.steel, 'deck': p.steel, 'trim': p.blue, 'dark': p.black, 'metal': p.white}

    def mass(self, s, lo, hi, role, face):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        s.box('mass', lo, hi)
        if role in ('terrace', 'tower', 'pier', 'back', 'jamb') and y1 - y0 > 1.5:
            s.box('metal', (x0 - .06, y0, z0 - .06), (x1 + .06, y0 + .4, z1 + .06))             # the white plinth
        if role == 'lintel':
            s.box('trim', (x0, y0 - .03, z0 + .05), (x1, y0, z1 - .05))                        # light under it

    def door(self, s, face, centre, width, height, passage=False):
        if passage:
            _frame(s, 'mass', face, centre, width, height, bar=.24, depth=.32)
            return
        _panel(s, 'dark', face, centre, width, height, .08)
        along, bottom = centre
        _panel(s, 'trim', face, (along, bottom + height + .2), width * .7, .06, .1)            # a seam over the door


def settings(keep_clear):
    """The shared entrance builder's settings for this level: `keep_clear` (seconds from, to) spans."""
    return Footholds(style=Builders(), carve=True, entrances=True, keep_clear=tuple(keep_clear),
                     no_carve=('Ring*Gate*', 'RingWalker*', 'RingGatehouse*', 'RingLedge*', 'RingSpan*', 'Shell*'))


def fin_door(steel, white, line, black, side, x_in, y, z0, z1, fin_out):
    """A doorway in the fin behind a figure on a ledge (the figure stands at |x| = x_in + 0.5, the fin's lane face at
    x_in + fin_out[0]). Nothing of it is between the lane and the figure: the jambs stand behind the figure's line."""
    zc = (z0 + z1) / 2
    face = x_in + fin_out[0]
    black.box((side * (face - .02), y + DOOR[1] / 2, zc), (.06, DOOR[1], DOOR[0]))
    line.box((side * (face - .04), y + DOOR[1] + .2, zc), (.04, .06, DOOR[0] * .8))
    inner = x_in + .1                                      # the hood reaches from the fin to over the figure's head
    steel.box((side * (inner + face) / 2, y + sum(HOOD) / 2, zc), (face - inner + .1, HOOD[1] - HOOD[0], 1.5))
    line.box((side * (inner + face) / 2, y + HOOD[0] - .02, zc - .7), (face - inner, .04, .04))
    for dz in (-.82, .82):                                 # jambs behind the figure's line (x_in + .85 and out)
        steel.box((side * (x_in + .85 + face) / 2, y + HOOD[0] / 2, zc + dz), (face - x_in - .85, HOOD[0], .18))
        white.box((side * (x_in + .85 + face) / 2, y + .15, zc + dz), (face - x_in - .8, .3, .26))


def portal(steel, line, x_post, x_fig, y, z):
    """A lintel from the emitter post beside a figure on a bridge to over the figure's head."""
    side = 1 if x_post > x_fig else -1
    steel.box((x_post, y + (1.8 + HOOD[1]) / 2, z), (.5, HOOD[1] - 1.8, .5))          # the post carried up to it
    a, b = x_fig - side * .35, x_post
    lo, hi = min(a, b), max(a, b)
    steel.box(((lo + hi) / 2, y + sum(HOOD) / 2, z), (hi - lo, HOOD[1] - HOOD[0], .9))
    line.box(((lo + hi) / 2, y + HOOD[0] - .02, z - .4), (hi - lo - .2, .04, .04))


def back_portal(steel, white, line, x_fig, y, z):
    """Where no post fits beside a figure on a bridge: a post 0.9 m behind it and a hood forward over its head."""
    steel.box((x_fig, y + HOOD[1] / 2, z + .9), (.5, HOOD[1], .5), taper=(.7, .7))
    white.box((x_fig, y + .12, z + .9), (.65, .24, .65))
    steel.box((x_fig, y + sum(HOOD) / 2, z + .35), (.9, HOOD[1] - HOOD[0], 1.6))
    line.box((x_fig, y + HOOD[0] - .02, z - .4), (.7, .04, .04))


def _console(node, p):
    """A builders' console block, waist to chest high, for the interiors (face on +x)."""
    steel, white, line = node.shape(p.steel), node.shape(p.white), node.shape(p.blue)
    steel.box((0, .7, 0), (1.0, 1.4, 1.5), taper=(.85, .9))
    white.box((0, .12, 0), (1.15, .24, 1.65))
    line.box((.51, 1.1, 0), (.04, .06, 1.1))


def cover_stumps(world, where, places):
    """Something to stand by for every floor enemy that appears where it stands, 1.5 to 7.5 m off the lane, with
    nothing placed within 2 m of it yet: a stump on its far side (1.3 m further out, 0.4 m beyond it in depth)."""
    chart = world.chart
    sights = places._sights(chart)
    stump = world.model('RingRuinBare', places._ruin, False)
    snow_stump = world.model('RingRuin', places._ruin)
    console = world.model('RingConsole', _console)
    placed = 0
    for x, z in pop_ins(chart):
        side = 1 if x > 0 else -1
        if not 1.5 <= abs(x) <= 7.5:
            continue
        place = places._place_of(where, z)
        if place == 'shaft' and abs(x) + 1.3 > places.WING_OUT - .2:   # beside the bridge of light: only on its galleries (gen2)
            continue
        sx, sz = x + side * 1.3, z + .4
        box = (tuple(sorted((sx - .7, sx + .7))), (0.0, 1.9), (sz - .8, sz + .8))
        if places._blocks(sights, box, [(x, 0, z)]) or not world.free(sx, sz, .9):
            continue
        name = console if place in ('vault', 'hall', 'control') else (snow_stump if place == 'canyon' else stump)
        world.put(name, sx, sz, yaw=0 if side < 0 else 180)
        world.spots += [(sx, sz)]
        placed += 1
    return placed


def pop_ins(chart):
    """(x, z) where every floor enemy that appears in place (a BeatSpawn or Stationary sequence, row 0) stands."""
    out = []
    for seconds, row in chart.rows.items():
        for target in row['targets']:
            if target['enemyType'] in ('Shield', 'FlyingBomb', 'Mounted Enemy'):
                continue
            col, level = (int(v) for v in target['placement'].split(','))
            if level or not target['enemySequence'].startswith(('BeatSpawn', 'Stationary')):
                continue
            off = [float(v) for v in target['enemyOffset'].split(',')]
            out.append((col * 3 + off[0], seconds * SPEED + REACH[target['distance']] + off[2]))
    return out
