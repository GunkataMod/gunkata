"""Gunkata Probe - Restart (level key `probe_restart`): a measuring instrument, not a level to play or share.

TEST LEVEL. Never pack it, submit it or add it to the library: it has no source recording (its audio is a click
track this module writes) and it exists to answer, from one recorded headset session, what the game does to a
custom level's props and scripts across a restart. Desktop checks prove only that it is well formed.

The player stands still and looks ahead. Every station is a gantry over the lane (or a panel beside it) with a big
label, rows of lamps and bars, and a bone-coloured frame the reader of the recording registers on:

- red is the mechanism under test, blue a reference driven by its own event with no wait (the most reliable thing
  we know), gold a clock lamp that flashes on its beat, bone the static frame, ticks and labels;
- a bar grows linearly from its left (or bottom) end, so its length in one frame says when it started;
- a lamp on a rail slides or jumps along it, so its place says which script step it is at.

Stations (z in metres, seen from about 18 m to 6 m away, i.e. (z - 18) / 3 to (z - 6) / 3 seconds into the run):

    START  z=16   0-3 s   Q1 persistence, Q2 snap-to-start, Q3 stale scripts, Q5 early events, Q8 game events
    Q7     z=30   4-8     two tween/receiver pairs on one node; a script that drives another node
    W      z=46   9-13    waits of 0.5, 1, 2 and 4 s against reference events (Q4)
    RP     z=60   14-18   one event name fired four times (Q6)
    P      z=72   18-22   lamp P (run 4: pause here for three seconds)
    PZ     z=84   22-26   what the pause did to a running bar and to a wait (Q4, real or song clock)
    WK     z=96   26-30   a 4 s wait on props woken at different times (Q4, streaming)
    R      z=108  30-34   lamp R at 33 s (restart / quit here), twins of the START sweepers for calibration
    W2     z=132  38-42   waits again, later in the run (Q4)

The probe map (`probe_map()`) lists every instrument with its world geometry and nominal times; the reader of the
recording (`python3 -m gunkata.probe_read`) uses it. `main()` writes the click track and every ZIP:

    python3 -m gunkata.levels.probe_restart local-scenes

writes local-scenes/probe-click.wav and "Gunkata Probe - Restart.zip" (Probe A, 250 events) plus the load probes
"Gunkata Probe - Load B/C/D.zip" (the same level with 500, 1000 and 2000 events) and "Gunkata Probe - Load
Props.zip" (Probe A with nested and tween-heavy props first in the load order). See PROBE_SCRIPT.md beside them.
"""
from dataclasses import replace
import json
import math
from pathlib import Path

from ..chartkit import Chart
from ..cinematic import Stage
from ..lighting import Family, Look, family_phases, stage_colours
from ..modelkit import BODY, FLAT_BLUE, FLAT_BONE, FLAT_GOLD, FLAT_RED, PAINT_BLACK, Node, prop
from ..terrain import street_geometry
from . import Level

KEY = 'probe_restart'
TITLE = 'Gunkata Probe - Restart'
BPM, OFFSET = 120, 0.0
BEAT = 60 / BPM
SPEED = 3.0
DURATION = 62.0                 # seconds of click track; the level is the whole of it
EYE = 1.65
LAST_SLICE = math.floor(DURATION * SPEED / 16) + 2
SWITCH = .01

# Planned moments (song seconds)
R_TIME = 33.0                   # lamp R: run 1 restart, run 3 quit to menu, run 4 stop
P_TIME = 19.0                   # lamp P: run 4 pauses here for a slow count of three
STALE_START = R_TIME - 3.0      # the long scripts that are mid-flight when the player restarts
END_SWEEP = 56.0                # a long script mid-flight when the level ends (restart from the results screen)
PERSIST_AT = 9.0                # Q1: props changed while the player is far away from them
EARLY = (0.05, 0.1, 0.25, 0.5, 1.0, 1.5, 2.0)
GAME_EVENTS = ('LevelStart', 'OnRestart', 'OnRestartGame', 'OnRestartSongDuringPause', 'LevelComplete',
               'LevelFail', 'LevelQuit', 'Restart')
TARGET_EVENTS = {'A': 250, 'B': 500, 'C': 1000, 'D': 2000}

# Lighting: near-black fog and a dark road, so that the flat colours stand off everything.
FAMILY = Family(acts=((0.0, Look('2A2E36', '06080C', 'E8F4FF')),),
                accent=Look('2A2E36', '06080C', 'E8F4FF'), enemy='000000', peak=None)

TEST, REF, CLOCK, FIDUCIAL, BOARD = FLAT_RED, FLAT_BLUE, FLAT_GOLD, FLAT_BONE, PAINT_BLACK
COLOURS = {TEST: 'red', REF: 'blue', CLOCK: 'gold', FIDUCIAL: 'bone'}

# 5 x 7 pixel font for the labels (rows top to bottom, '#' lit)
FONT = {
    '0': ('.###.', '#...#', '#..##', '#.#.#', '##..#', '#...#', '.###.'),
    '1': ('..#..', '.##..', '..#..', '..#..', '..#..', '..#..', '.###.'),
    '2': ('.###.', '#...#', '....#', '...#.', '..#..', '.#...', '#####'),
    '3': ('####.', '....#', '....#', '.###.', '....#', '....#', '####.'),
    '4': ('...#.', '..##.', '.#.#.', '#..#.', '#####', '...#.', '...#.'),
    '5': ('#####', '#....', '####.', '....#', '....#', '#...#', '.###.'),
    '6': ('.###.', '#....', '#....', '####.', '#...#', '#...#', '.###.'),
    '7': ('#####', '....#', '...#.', '..#..', '.#...', '.#...', '.#...'),
    '8': ('.###.', '#...#', '#...#', '.###.', '#...#', '#...#', '.###.'),
    '9': ('.###.', '#...#', '#...#', '.####', '....#', '....#', '.###.'),
    'A': ('.###.', '#...#', '#...#', '#####', '#...#', '#...#', '#...#'),
    'B': ('####.', '#...#', '#...#', '####.', '#...#', '#...#', '####.'),
    'C': ('.###.', '#...#', '#....', '#....', '#....', '#...#', '.###.'),
    'D': ('####.', '#...#', '#...#', '#...#', '#...#', '#...#', '####.'),
    'E': ('#####', '#....', '#....', '####.', '#....', '#....', '#####'),
    'K': ('#...#', '#..#.', '#.#..', '##...', '#.#..', '#..#.', '#...#'),
    'P': ('####.', '#...#', '#...#', '####.', '#....', '#....', '#....'),
    'Q': ('.###.', '#...#', '#...#', '#...#', '#.#.#', '#..#.', '.##.#'),
    'R': ('####.', '#...#', '#...#', '####.', '#.#..', '#..#.', '#...#'),
    'S': ('.####', '#....', '#....', '.###.', '....#', '....#', '####.'),
    'T': ('#####', '..#..', '..#..', '..#..', '..#..', '..#..', '..#..'),
    'W': ('#...#', '#...#', '#...#', '#.#.#', '#.#.#', '##.##', '#...#'),
    'X': ('#...#', '#...#', '.#.#.', '..#..', '.#.#.', '#...#', '#...#'),
    'U': ('#...#', '#...#', '#...#', '#...#', '#...#', '#...#', '.###.'),
    'N': ('#...#', '##..#', '#.#.#', '#..##', '#...#', '#...#', '#...#'),
    'Z': ('#####', '....#', '...#.', '..#..', '.#...', '#....', '#####'),
    '.': ('.....', '.....', '.....', '.....', '.....', '.##..', '.##..'),
    '-': ('.....', '.....', '.....', '#####', '.....', '.....', '.....'),
    ' ': ('.....',) * 7,
}


def text(shape, label, left, top, z, pixel, depth=.05):
    """Block letters of `label` with their top-left corner at (left, top), facing -z, one box per lit run."""
    x = left
    for char in label:
        rows = FONT[char]
        for r, row in enumerate(rows):
            c = 0
            while c < 5:
                if row[c] != '#':
                    c += 1
                    continue
                start = c
                while c < 5 and row[c] == '#':
                    c += 1
                width = (c - start) * pixel
                shape.box((x + start * pixel + width / 2, top - (r + .5) * pixel, z), (width, pixel, depth))
        x += 6 * pixel
    return x


class Probe:
    """Collects props, placements, events and the instrument map of one build of the probe."""

    def __init__(self):
        self.props, self.dynamic, self.events, self.instruments = [], [], [], []
        self.order = []                 # (key, placement, range) in load order

    def place(self, key, root, z, lo=-1, hi=LAST_SLICE, x=0.0):
        point = f'{x:.5g},0,{z:.6g},0,0,0,1'
        member = {'name': key, 'point': point, 'scale': '1,1,1'}
        self.props.append(prop(key, root))
        self.order.append((key, member, f'{lo},{hi}'))
        return member

    def fire(self, at, signal):
        self.events.append((round(at, 4), signal))

    def instrument(self, ident, kind, station, question, colour, geometry, **nominal):
        self.instruments.append({'id': ident, 'kind': kind, 'station': station, 'question': question,
                                 'colour': COLOURS.get(colour, colour), **geometry, **nominal})

    def art(self):
        dynamic = [{'range': rng, 'members': [member]} for _, member, rng in self.order]
        return {'propsDictionary': self.props, 'staticProps': [], 'dynamicProps': [],
                'staticCullingRanges': [], 'dynamicCullingRanges': dynamic}


# -- parts ------------------------------------------------------------------------------------------------------------
def board(root, x0, x1, y0, y1, z, legs=True):
    """A black board facing the player with a bone frame (the reader's fiducial), and legs to the ground."""
    root.shape(BOARD).box(((x0 + x1) / 2, (y0 + y1) / 2, z + .08), (x1 - x0, y1 - y0, .1))
    frame = root.shape(FIDUCIAL)
    w = .1
    for y in (y0 + w / 2, y1 - w / 2):
        frame.box(((x0 + x1) / 2, y, z), (x1 - x0, w, .06))
    for x in (x0 + w / 2, x1 - w / 2):
        frame.box((x, (y0 + y1) / 2, z), (w, y1 - y0, .06))
    if legs and y0 > .2:
        for x in (x0 - .15, x1 + .15):
            root.shape(BODY).box((x, y0 / 2 + (y1 - y0) / 2, z + .1), (.25, y1, .25))


def bulb(parent, name, at, colour, size=.42, rest_on=False):
    """A lamp: a socket (dark, static) and a bulb node at `at` (off = scale 0.001)."""
    parent.shape(BODY).box((at[0], at[1], at[2] + .06), (size + .14, size + .14, .06))
    node = parent.child(name, at=at, scale=1.0 if rest_on else .001)
    node.shape(colour).box((0, 0, 0), (size, size, size * .5))
    return node


def rail(parent, x0, x1, y, z, ticks=()):
    """The track a sliding lamp runs along, with bone ticks at the given x."""
    parent.shape(BODY).box(((x0 + x1) / 2, y, z + .07), (x1 - x0 + .5, .5, .04))
    for x in ticks:
        parent.shape(FIDUCIAL).box((x, y - .3, z), (.05, .1, .05))


def bar(parent, name, x, y, z, length, colour, vertical=False, thick=.3):
    """A bar node anchored at (x, y) that grows to `length` along +x (or +y); rests empty (scale .001)."""
    if vertical:
        parent.shape(BODY).box((x, y + length / 2, z + .07), (thick + .1, length + .1, .04))
        node = parent.child(name, at=(x, y, z), scale=(1, .001, 1))
        node.shape(colour).box((0, length / 2, 0), (thick, length, .12))
    else:
        parent.shape(BODY).box((x + length / 2, y, z + .07), (length + .1, thick + .1, .04))
        node = parent.child(name, at=(x, y, z), scale=(.001, 1, 1))
        node.shape(colour).box((length / 2, 0, 0), (length, thick, .12))
    return node


def grow(length_axis, seconds, back=False):
    empty = (.001, 1, 1) if length_axis == 0 else (1, .001, 1)
    steps = [('S', empty, (1, 1, 1), seconds)]
    if back:
        steps.append(('S', (1, 1, 1), empty, seconds))
    return steps


def flash():
    """A clock lamp: lit on its beat, out again 0.35 s later (one step, no wait)."""
    return [('S', (1, 1, 1), (.001, .001, .001), .35)]


def const(kind, value):
    return [(kind, value, value, SWITCH)]


def world(point, z):
    return [round(point[0], 4), round(point[1], 4), round(point[2] + z, 4)]


# -- stations ---------------------------------------------------------------------------------------------------------
PITCH = .42                     # m between rows of a gantry


def gantry(probe, key, label, z, rows, clock_beats=(), y0=2.7):
    """An overhead board: its title at the top left, `rows` rows PITCH apart (filled by the caller) and an optional
    clock row of eight gold lamps that flash on `clock_beats`. -> (root, [row y from the top])."""
    count = len(rows) + (1 if clock_beats else 0)
    top = y0 + .3 + PITCH * count + .95
    root = Node(key)
    board(root, -6.6, 6.6, y0, top, -.05)
    title = root.shape(FIDUCIAL)
    text(title, label, -6.35, top - .1, -.1, .11)
    ys = [top - 1.0 - PITCH * i for i in range(count)]
    for y, name in zip(ys, rows):
        text(root.shape(FIDUCIAL), name, -6.35, y + .21, -.1, .06)
    if clock_beats:
        y = ys[-1]
        for k, at in enumerate(clock_beats):
            x = -4.2 + k * 1.3
            node = bulb(root, f'{key}Clock{k}', (x, y, -.15), CLOCK, size=.36)
            signal = f'{key}Ck{k}'
            node.tween(signal, flash())
            probe.fire(at, signal)
            probe.instrument(f'{key}.clock{k}', 'bulb', label, 'clock', CLOCK, {'at': world((x, y, -.15), z)},
                             fires=at)
    return root, ys


def start_station(probe):
    """START at z=16: seen from the fade-in to about 3 s. Every part is awake for the whole level."""
    z = 16.0
    rows = ('Q2', 'Q2', 'Q3', 'Q3', 'Q3')
    root, ys = gantry(probe, 'PrStart', 'START', z, rows, clock_beats=tuple(1.0 + .5 * k for k in range(6)), y0=3.4)
    xa, xb, xc = -2.0, 4.0, -4.5                       # Q2: start, end, rest of the test lamp
    rail(root, -4.8, 6.2, ys[0], -.1, ticks=(xc, xa, xb))
    rail(root, -4.8, 6.2, ys[1], -.1, ticks=(xc, xa, xb))
    test = bulb(root, 'PrQ2Test', (xc, ys[0], -.15), TEST, rest_on=True)
    test.tween('PrQ2T', [('T', (xa, ys[0], -.15), (xb, ys[0], -.15), 2.0)])
    ref = bulb(root, 'PrQ2Ref', (xa, ys[1], -.15), REF, rest_on=True)
    ref.tween('PrQ2R', [('T', (xa, ys[1], -.15), (xb, ys[1], -.15), 2.0)])
    probe.fire(1.5, 'PrQ2T')
    probe.fire(1.5, 'PrQ2R')
    probe.instrument('Q2.test', 'rail', 'START', 'Q2', TEST,
                     {'p0': world((-4.8, ys[0], -.15), z), 'p1': world((6.2, ys[0], -.15), z)},
                     rest=(xc + 4.8) / 11, start=(xa + 4.8) / 11, end=(xb + 4.8) / 11, fires=1.5, seconds=2.0)
    probe.instrument('Q2.ref', 'rail', 'START', 'Q2', REF,
                     {'p0': world((-4.8, ys[1], -.15), z), 'p1': world((6.2, ys[1], -.15), z)},
                     rest=(xa + 4.8) / 11, start=(xa + 4.8) / 11, end=(xb + 4.8) / 11, fires=1.5, seconds=2.0)
    # Q3: a 40 s sweep and a twenty-step stepper (one step a second, by waits) started three seconds before R,
    # and a second sweep started at END_SWEEP that is still running when the level ends.
    for row, name, at in ((2, 'Sweep', STALE_START), (4, 'EndSweep', END_SWEEP)):
        y = ys[row]
        rail(root, -5.8, 5.8, y, -.1, ticks=[-5.6] + [-5.0 + i for i in range(11)])
        node = bulb(root, f'Pr{name}', (-5.6, y, -.15), TEST, rest_on=True)
        node.tween(f'Pr{name}Go', [('T', (-5.0, y, -.15), (5.0, y, -.15), 40.0)])
        probe.fire(at, f'Pr{name}Go')
        probe.instrument(f'Q3.{name.lower()}', 'rail', 'START', 'Q3', TEST,
                         {'p0': world((-5.8, y, -.15), z), 'p1': world((5.8, y, -.15), z)},
                         rest=.2 / 11.6, start=.8 / 11.6, end=10.8 / 11.6, fires=at, seconds=40.0)
    y = ys[3]
    rail(root, -5.8, 5.8, y, -.1, ticks=[-5.6] + [-5.0 + .5 * i for i in range(20)])
    node = bulb(root, 'PrStep', (-5.6, y, -.15), TEST, size=.36, rest_on=True)
    steps = []
    for k in range(20):
        if k:
            steps.append(('W', 1.0))
        spot = (-5.0 + .5 * k, y, -.15)
        steps.append(('T', spot, spot, SWITCH))
    node.tween('PrStepGo', steps)
    probe.fire(STALE_START, 'PrStepGo')
    probe.instrument('Q3.step', 'rail', 'START', 'Q3', TEST,
                     {'p0': world((-5.8, y, -.15), z), 'p1': world((5.8, y, -.15), z)},
                     rest=.2 / 11.6, start=.8 / 11.6, end=10.3 / 11.6, fires=STALE_START, steps=20, every=1.0)

    # Left panel: Q5, seven bars started by events at 0.05 ... 2.0 s, each growing 2 m in 4 s.
    board(root, -7.2, -2.6, .1, 3.25, -.05, legs=False)
    text(root.shape(FIDUCIAL), 'Q5', -7.0, 3.12, -.1, .1)
    for i, at in enumerate(EARLY):
        x = -6.6 + .6 * i
        node = bar(root, f'PrEarly{i}', x, .35, -.15, 2.0, TEST, vertical=True, thick=.34)
        node.tween(f'PrE{i}', grow(1, 4.0))
        probe.fire(at, f'PrE{i}')
        probe.instrument(f'Q5.early{i}', 'bar', 'START', 'Q5', TEST,
                         {'p0': world((x, .35, -.15), z), 'p1': world((x, 2.35, -.15), z)},
                         fires=at, seconds=4.0)
    for k in range(9):
        root.shape(FIDUCIAL).box((-7.05, .35 + .25 * k, -.1), (.16, .04, .05))
    # Right panel: Q1 (changed at PERSIST_AT, far behind the player), Q8 (game event names nobody fires here) and
    # a control lamp fired at 2.5 s.
    board(root, 2.6, 7.2, .1, 3.25, -.05, legs=False)
    text(root.shape(FIDUCIAL), 'Q1', 2.8, 3.12, -.1, .1)
    ps = bulb(root, 'PrPersistS', (3.4, 2.45, -.15), TEST)
    ps.tween('PrPS', const('S', (1, 1, 1)))
    rail(root, 4.2, 6.8, 2.45, -.1, ticks=(4.4, 6.6))
    pt = bulb(root, 'PrPersistT', (4.4, 2.45, -.15), TEST, rest_on=True)
    pt.tween('PrPT', const('T', (6.6, 2.45, -.15)))
    probe.fire(PERSIST_AT, 'PrPS')
    probe.fire(PERSIST_AT, 'PrPT')
    probe.instrument('Q1.scale', 'bulb', 'START', 'Q1', TEST, {'at': world((3.4, 2.45, -.15), z)}, fires=PERSIST_AT)
    probe.instrument('Q1.move', 'rail', 'START', 'Q1', TEST,
                     {'p0': world((4.2, 2.45, -.15), z), 'p1': world((6.8, 2.45, -.15), z)},
                     rest=.2 / 2.6, end=2.4 / 2.6, fires=PERSIST_AT)
    text(root.shape(FIDUCIAL), 'Q8', 2.8, 1.95, -.1, .1)
    for i, name in enumerate(GAME_EVENTS):
        x, y = 3.4 + 1.05 * (i % 4), 1.35 - .75 * (i // 4)
        node = bulb(root, f'PrGame{i}', (x, y, -.15), CLOCK, size=.38)
        node.tween(name, const('S', (1, 1, 1)))
        probe.instrument(f'Q8.{name}', 'bulb', 'START', 'Q8', CLOCK, {'at': world((x, y, -.15), z)}, listens=name)
    node = bulb(root, 'PrControl', (6.6, 2.0, -.15), REF, size=.3)
    node.tween('PrCtl', const('S', (1, 1, 1)))
    probe.fire(2.5, 'PrCtl')
    probe.instrument('Q8.control', 'bulb', 'START', 'Q8', REF, {'at': world((6.6, 2.0, -.15), z)}, fires=2.5)
    probe.place('PrStart', root, z)


def dual_station(probe):
    """Q7 at z=30 (4-8 s). One node with two tween/receiver pairs (A: move left, added first; B: double in size,
    fired first), and four carriers whose scripts name another node: a child, a sibling, a node of another prop,
    the carrier's own parent. Each has a blue twin driven directly at the same moment."""
    z = 30.0
    root, ys = gantry(probe, 'PrDual', 'Q7', z, ('AB', 'AB', 'X', 'X'), clock_beats=tuple(4.0 + .5 * k for k in range(8)))
    # The dual lamp: rests at x=0; A moves it to x=-2 at 5.0 s; B scales it to 2 at 4.5 s.
    y = ys[0]
    rail(root, -3.0, 3.0, y, -.1, ticks=(-2.0, 0.0))
    dual = bulb(root, 'PrDualLamp', (0.0, y, -.15), TEST, size=.3, rest_on=True)
    dual.tween('PrDualA', const('T', (-2.0, y, -.15)))
    dual.tween('PrDualB', const('S', (2, 2, 2)))
    probe.fire(4.5, 'PrDualB')
    probe.fire(5.0, 'PrDualA')
    probe.instrument('Q7.dual', 'rail', 'Q7', 'Q7', TEST,
                     {'p0': world((-3.0, y, -.15), z), 'p1': world((3.0, y, -.15), z)},
                     rest=3 / 6, end=1 / 6, size_rest=.3, size_b=.6, fires_b=4.5, fires_a=5.0)
    y = ys[1]
    rail(root, -3.0, 3.0, y, -.1, ticks=(-2.0, 0.0))
    ra = bulb(root, 'PrDualRefA', (0.0, y, -.15), REF, size=.3, rest_on=True)
    ra.tween('PrDualRA', const('T', (-2.0, y, -.15)))
    rb = bulb(root, 'PrDualRefB', (2.4, y, -.15), REF, size=.3, rest_on=True)
    rb.tween('PrDualRB', const('S', (2, 2, 2)))
    probe.fire(4.5, 'PrDualRB')
    probe.fire(5.0, 'PrDualRA')
    probe.instrument('Q7.dualref', 'rail', 'Q7', 'Q7', REF,
                     {'p0': world((-3.0, y, -.15), z), 'p1': world((1.6, y, -.15), z)},
                     rest=3 / 4.6, end=1 / 4.6, fires=5.0)
    probe.instrument('Q7.dualrefb', 'bulb', 'Q7', 'Q7', REF, {'at': world((2.4, y, -.15), z)},
                     size_rest=.3, size_b=.6, fires=4.5)
    # Cross-node: four columns; in each a bone carrier box, a red target that the carrier's script raises 0.5 m,
    # and a blue twin raised by its own event at the same time.
    other = Node('PrDualOther')
    lift = .45
    y = ys[3]
    times = {'child': 5.5, 'sibling': 6.0, 'other': 6.5, 'parent': 7.0}
    for i, scope in enumerate(('child', 'sibling', 'other', 'parent')):
        x = -4.0 + 2.6 * i
        target_name = f'PrX{scope.title()}Target'
        if scope == 'parent':
            target = root.child(target_name, at=(x, y, -.15))
            target.shape(TEST).box((0, 0, 0), (.36, .36, .18))
            carrier = target.child(f'PrX{scope.title()}Carrier', at=(.5, 0, 0))
        else:
            carrier = root.child(f'PrX{scope.title()}Carrier', at=(x + .5, y, -.15))
            if scope == 'child':
                target = carrier.child(target_name, at=(-.5, 0, 0))
            elif scope == 'sibling':
                target = root.child(target_name, at=(x, y, -.15))
            else:
                target = other.child(target_name, at=(x, y, -.15))
            target.shape(TEST).box((0, 0, 0), (.36, .36, .18))
        carrier.shape(FIDUCIAL).box((0, 0, 0), (.16, .16, .16))
        here, up = tuple(target.at), (target.at[0], target.at[1] + lift, target.at[2])
        signal = f'PrX{scope.title()}'
        carrier.components.extend((
            {'type': 'ScriptedTween', 'Name': f'{signal}{carrier.name}',
             'Script': f'T{target_name};{_v(up)};{_v(up)};{SWITCH};'},
            {'type': 'LevelEventReceiver', 'EventId': signal, 'ActionType': 'ScriptedTweenTrigger'}))
        probe.fire(times[scope], signal)
        twin = bulb(root, f'PrX{scope.title()}Twin', (x + 1.1, y, -.15), REF, size=.36, rest_on=True)
        twin.tween(f'{signal}Ref', const('T', (x + 1.1, y + lift, -.15)))
        probe.fire(times[scope], f'{signal}Ref')
        root.shape(BODY).box((x, y + lift / 2, -.08), (.5, .9 + lift, .04))
        root.shape(BODY).box((x + 1.1, y + lift / 2, -.08), (.5, .9 + lift, .04))
        for at_x in (x, x + 1.1):
            root.shape(FIDUCIAL).box((at_x - .3, y + lift, -.1), (.08, .04, .05))
        tz = -.15
        probe.instrument(f'Q7.x{scope}', 'rail', 'Q7', 'Q7', TEST,
                         {'p0': world((x, y - .2, tz), z), 'p1': world((x, y + lift + .2, tz), z)},
                         rest=.2 / (lift + .4), end=(lift + .2) / (lift + .4), fires=times[scope], scope=scope)
        probe.instrument(f'Q7.x{scope}ref', 'rail', 'Q7', 'Q7', REF,
                         {'p0': world((x + 1.1, y - .2, -.15), z), 'p1': world((x + 1.1, y + lift + .2, -.15), z)},
                         rest=.2 / (lift + .4), end=(lift + .2) / (lift + .4), fires=times[scope])
    probe.place('PrDual', root, z)
    probe.place('PrDualOther', other, z)


def _v(point):
    return ','.join(f'{value:.4f}'.rstrip('0').rstrip('.') for value in point)


def wait_station(probe, key, label, z, t0, waits, clock_beats):
    """Bars in pairs: red [wait w, grow 10 s] fired at t0, blue [grow 10 s] fired at t0 + w. 8 m in 10 s."""
    root, ys = gantry(probe, key, label, z, [f'{w:g}'.replace('0.', '.') for w in waits for _ in (0, 1)],
                      clock_beats=clock_beats)
    for i, w in enumerate(waits):
        for j, (colour, kind) in enumerate(((TEST, 'test'), (REF, 'ref'))):
            y = ys[2 * i + j]
            node = bar(root, f'{key}{kind.title()}{i}', -4.0, y, -.15, 8.0, colour, thick=.28)
            signal = f'{key}{kind[0].upper()}{i}'
            node.tween(signal, ([('W', w)] if kind == 'test' else []) + grow(0, 10.0))
            probe.fire(t0 if kind == 'test' else t0 + w, signal)
            probe.instrument(f'{label}.{kind}{w:g}', 'bar', label, 'Q4', colour,
                             {'p0': world((-4.0, y, -.15), z), 'p1': world((4.0, y, -.15), z)},
                             fires=t0, wait=w if kind == 'test' else 0.0, starts=t0 + w, seconds=10.0)
        for k in range(11):
            root.shape(FIDUCIAL).box((-4.0 + .8 * k, ys[2 * i] + .2, -.1), (.04, .08, .05))
    probe.place(key, root, z)


def repeat_station(probe):
    """Q6 at z=60 (14-18 s): one event name fired at 14, 15, 16 and 17 s on a bar that grows and empties (0.8 s);
    below it four blue bars, each with its own event at one of those times."""
    z = 60.0
    times = (14.0, 15.0, 16.0, 17.0)
    root, ys = gantry(probe, 'PrRep', 'RP', z, ('RP', '1', '2', '3', '4'), clock_beats=tuple(14.0 + .5 * k for k in range(8)))
    node = bar(root, 'PrRepTest', -4.0, ys[0], -.15, 6.0, TEST)
    node.tween('PrRep', grow(0, .4, back=True))
    for at in times:
        probe.fire(at, 'PrRep')
    probe.instrument('Q6.repeat', 'bar', 'RP', 'Q6', TEST,
                     {'p0': world((-4.0, ys[0], -.15), z), 'p1': world((2.0, ys[0], -.15), z)},
                     fires=list(times), seconds=.8)
    for i, at in enumerate(times):
        node = bar(root, f'PrRepRef{i}', -4.0, ys[i + 1], -.15, 6.0, REF)
        node.tween(f'PrRepR{i}', grow(0, .4, back=True))
        probe.fire(at, f'PrRepR{i}')
        probe.instrument(f'Q6.ref{i}', 'bar', 'RP', 'Q6', REF,
                         {'p0': world((-4.0, ys[i + 1], -.15), z), 'p1': world((2.0, ys[i + 1], -.15), z)},
                         fires=[at], seconds=.8)
    probe.place('PrRep', root, z)


def mark_station(probe, key, label, z, at, clock_beats, signal):
    """A big letter and a big lamp beside it that lights (and stays lit) at `at`; two free rows under them.
    -> (root, [y of the two free rows])."""
    root, ys = gantry(probe, key, label, z, ('',) * 7, clock_beats=clock_beats)
    text(root.shape(FIDUCIAL), label, -1.6, ys[0] + .3, -.1, .3)
    node = bulb(root, f'{key}Lamp', (2.6, ys[2], -.2), TEST, size=1.1)
    node.tween(signal, const('S', (1, 1, 1)))
    probe.fire(at, signal)
    probe.instrument(f'{label}.lamp', 'bulb', label, 'cue', TEST, {'at': world((2.6, ys[2], -.2), z)}, fires=at)
    return root, ys[5:7]


def pause_station(probe):
    """P at z=72 (lamp P at P_TIME) and PZ at z=84 (22-26 s): a 10 s bar with no wait fired at 18.5 s, a [wait 4,
    grow 6] bar fired at 18.5 s and its blue reference fired at 22.5 s. In run 4 the player pauses at P for about
    three seconds: a script ticked by real time runs on through the pause, one ticked by the game's clock does not."""
    root, _ = mark_station(probe, 'PrPause', 'P', 72.0, P_TIME, tuple(18.0 + .5 * k for k in range(8)), 'PrPLamp')
    probe.place('PrPause', root, 72.0)
    z = 84.0
    root, ys = gantry(probe, 'PrPz', 'PZ', z, ('RUN', 'W4', 'W4'), clock_beats=tuple(22.0 + .5 * k for k in range(8)))
    names = {'Run': 'PrPzRun', 'Wait': 'PrPzWait', 'Ref': 'PrPzRef'}
    t0 = 18.5
    for row, (name, colour, script, at, wait, seconds) in enumerate((
            ('Run', TEST, grow(0, 10.0), t0, 0.0, 10.0),
            ('Wait', TEST, [('W', 4.0)] + grow(0, 6.0), t0, 4.0, 6.0),
            ('Ref', REF, grow(0, 6.0), t0 + 4.0, 0.0, 6.0))):
        node = bar(root, f'PrPz{name}', -4.0, ys[row], -.15, 8.0, colour, thick=.28)
        node.tween(names[name], script)
        probe.fire(at, names[name])
        probe.instrument(f'PZ.{name.lower()}', 'bar', 'PZ', 'Q4', colour,
                         {'p0': world((-4.0, ys[row], -.15), z), 'p1': world((4.0, ys[row], -.15), z)},
                         fires=at, wait=wait, starts=at + wait, seconds=seconds)
    for k in range(11):
        root.shape(FIDUCIAL).box((-4.0 + .8 * k, ys[0] + .2, -.1), (.04, .08, .05))
    probe.place('PrPz', root, z)


WAKE_RANGES = (-1, 4, 5, 6, 7)


def wake_station(probe):
    """WK at z=96 (26-30 s): five [wait 4, grow 10 s] bars fired at 22 s and their references fired at 26 s, each
    pair a prop of its own whose culling range starts at slice -1, 4, 5, 6 or 7 (the board itself is always awake).
    If a script's clock starts when its prop wakes rather than when its event fires, the pairs part differently."""
    z, t0, w = 96.0, 22.0, 4.0
    labels = [f'K{lo}' if lo >= 0 else 'K-' for lo in WAKE_RANGES for _ in (0, 1)]
    root, ys = gantry(probe, 'PrWake', 'WK', z, labels, clock_beats=tuple(26.0 + .5 * k for k in range(8)))
    for i, lo in enumerate(WAKE_RANGES):
        pair = Node(f'PrWakePair{i}')
        for j, (colour, kind) in enumerate(((TEST, 'test'), (REF, 'ref'))):
            y = ys[2 * i + j]
            node = bar(pair, f'PrWake{kind.title()}{i}', -4.0, y, -.15, 8.0, colour, thick=.28)
            signal = f'PrWk{kind[0].upper()}{i}'
            node.tween(signal, ([('W', w)] if kind == 'test' else []) + grow(0, 10.0))
            probe.fire(t0 if kind == 'test' else t0 + w, signal)
            probe.instrument(f'WK.{kind}{i}', 'bar', 'WK', 'Q4', colour,
                             {'p0': world((-4.0, y, -.15), z), 'p1': world((4.0, y, -.15), z)},
                             fires=t0, wait=w if kind == 'test' else 0.0, starts=t0 + w, seconds=10.0, wake_slice=lo)
        probe.place(f'PrWakePair{i}', pair, z, lo=lo, hi=max(lo, 0) + 6)
    probe.place('PrWake', root, z)


def restart_station(probe):
    """R at z=108 (30-34 s): lamp R at R_TIME, and twins of the START sweep and stepper started at the same moment,
    seen running, which calibrate what the START ones show in the next run."""
    root, ys = mark_station(probe, 'PrR', 'R', 108.0, R_TIME, tuple(30.0 + .5 * k for k in range(8)), 'PrRLamp')
    z = 108.0
    for row, name in zip(ys, ('Sweep', 'Step')):
        rail(root, -5.8, 5.8, row, -.1, ticks=[-5.6] + [-5.0 + i for i in range(11)])
        node = bulb(root, f'PrR{name}', (-5.6, row, -.15), REF, size=.36, rest_on=True)
        if name == 'Sweep':
            node.tween('PrRSweepGo', [('T', (-5.0, row, -.15), (5.0, row, -.15), 40.0)])
        else:
            steps = []
            for k in range(20):
                if k:
                    steps.append(('W', 1.0))
                spot = (-5.0 + .5 * k, row, -.15)
                steps.append(('T', spot, spot, SWITCH))
            node.tween('PrRStepGo', steps)
        probe.fire(STALE_START, f'PrR{name}Go')
        probe.instrument(f'R.{name.lower()}', 'rail', 'R', 'Q3', REF,
                         {'p0': world((-5.8, row, -.15), z), 'p1': world((5.8, row, -.15), z)},
                         rest=.2 / 11.6, start=.8 / 11.6, fires=STALE_START,
                         **({'seconds': 40.0, 'end': 10.8 / 11.6} if name == 'Sweep' else {'steps': 20, 'every': 1.0}))
    probe.place('PrR', root, z)


def clock_gantries(probe):
    """Plain clock gantries where no station is in view, so that a clock lamp is always near the middle of the
    view: eight gold lamps that flash on the beats while the gantry is between 18 and 6 m away."""
    for z in (120.0, 144.0, 156.0, 168.0, 180.0):
        first = (z - 18) / SPEED
        key = f'PrClock{int(z)}'
        root, _ = gantry(probe, key, f'{int(first)}', z, (), clock_beats=tuple(first + .5 * k for k in range(8)))
        probe.place(key, root, z)


# -- load probes --------------------------------------------------------------------------------------------------------
LOAD_DEPTHS = (1, 4, 16, 64)
LOAD_TWEENS = (1, 10, 100, 500)


def load_props(probe):
    """Probe 'Props': nesting depth 1, 4, 16, 64 (a chain of nodes, a box at the end) and tween counts 1, 10, 100,
    500 (that many child nodes, each with a tween and a receiver for an event nobody fires), in that order, first in
    the props dictionary and in the culling groups, so the loader's counter names them 1 to 8."""
    out = []
    for index, depth in enumerate(LOAD_DEPTHS):
        key = f'PrLoadDepth{depth}'
        root = Node(key)
        node = root
        for d in range(depth - 1):
            node = node.child(f'{key}N{d}', at=(0, .02, 0))
        node.shape(FIDUCIAL).box((0, .4, 0), (.4, .8, .4))
        out.append((key, root, 20.0 + 6 * index))
    for index, count in enumerate(LOAD_TWEENS):
        key = f'PrLoadTweens{count}'
        root = Node(key)
        root.shape(TEST).box((0, .4, 0), (.4, .8, .4))
        for i in range(count):
            child = root.child(f'{key}N{i}', at=(0, 0, 0))
            child.tween(f'PrNever{count}x{i}', const('S', (1, 1, 1)))
        out.append((key, root, 44.0 + 6 * index))
    return out


def padding(probe, total):
    """Event/receiver pairs on hidden props under the road (25 to a prop), each event fired once between 1.5 s and
    the end, until the level fires `total` events."""
    missing = total - len(probe.events)
    if missing < 0:
        raise ValueError(f'The probe already fires {len(probe.events)} events, more than {total}.')
    prop_index = 0
    for start in range(0, missing, 25):
        count = min(25, missing - start)
        key = f'PrPad{prop_index}'
        root = Node(key)
        times = [1.5 + (DURATION - 3.0) * (start + i + .5) / missing for i in range(count)]
        for i, at in enumerate(times):
            child = root.child(f'{key}N{i}', at=(0, 0, 0), scale=.001)
            child.shape(BODY).box((0, 0, 0), (.05, .05, .05))
            child.tween(f'{key}E{i}', const('S', (.001, .001, .001)))
            probe.fire(at, f'{key}E{i}')
        z = min(DURATION * SPEED, times[0] * SPEED + 6)
        lo = max(-1, math.floor(times[0] * SPEED / 16) - 2)
        hi = math.floor(times[-1] * SPEED / 16) + 3
        probe.place(key, root, z, lo=lo, hi=hi, x=-1.0)
        prop_index += 1
    # The props sit 3 m under the road.
    for key, member, _ in probe.order:
        if key.startswith('PrPad'):
            parts = member['point'].split(',')
            parts[1] = '-3'
            member['point'] = ','.join(parts)


# -- the level --------------------------------------------------------------------------------------------------------
def probe_chart(duration):
    """Two enemies that never fire, late and to the sides, so the level has targets like any other."""
    c = Chart(BPM, OFFSET, duration)
    c.section('Stand still', 88)
    c.phrase(88, 'n-2:bsN . . . . . . . . . . . n+2:bsN')
    return c


def assemble(variant='A'):
    """-> Probe with every station, for variant 'A' (250 events), 'B', 'C', 'D' (500, 1000, 2000) or 'Props'
    (A plus the nested and tween-heavy props, first in the load order)."""
    probe = Probe()
    if variant == 'Props':
        for key, root, z in load_props(probe):
            probe.place(key, root, z, x=-9.0)
    start_station(probe)
    dual_station(probe)
    wait_station(probe, 'PrWait', 'W', 46.0, 5.0, (.5, 1.0, 2.0, 4.0), tuple(9.5 + .5 * k for k in range(8)))
    repeat_station(probe)
    pause_station(probe)
    wake_station(probe)
    restart_station(probe)
    wait_station(probe, 'PrWait2', 'W2', 132.0, 34.0, (1.0, 2.0, 4.0), tuple(38.0 + .5 * k for k in range(8)))
    clock_gantries(probe)
    padding(probe, TARGET_EVENTS.get(variant, TARGET_EVENTS['A']))
    return probe


def build(duration, modkit=False, variant='A'):
    """(chart, phases, stage) for song_scene."""
    chart = probe_chart(duration)
    phases = family_phases(FAMILY, duration)
    colors, lighting = stage_colours(FAMILY, phases)
    probe = assemble(variant)
    stage = Stage(colors=colors, art=probe.art(), events=tuple(probe.events), lighting=lighting,
                  enemy_color=FAMILY.enemy)
    plan = {'duration': duration, 'phases': [{'name': name, 'start': start, 'end': end} for name, start, end in phases]}
    return chart, phases, replace(stage, geometry=street_geometry(plan, KEY, themed=True))


def probe_map(variant='A'):
    """What the reader of the recording needs: the instruments, the planned moments and the event list."""
    probe = assemble(variant)
    return {'level': TITLE, 'variant': variant, 'bpm': BPM, 'speed': SPEED, 'eye': EYE, 'duration': DURATION,
            'r_time': R_TIME, 'p_time': P_TIME, 'stale_start': STALE_START, 'end_sweep': END_SWEEP,
            'persist_at': PERSIST_AT, 'early': list(EARLY), 'game_events': list(GAME_EVENTS),
            'instruments': probe.instruments, 'events': sorted(probe.events),
            'load_order': [key for key, _, _ in probe.order]}


LEVEL = Level(
    key=KEY,
    title=TITLE,
    version='1.0.0',
    artist='Gunkata',
    builder=build,
    enemy_set='Normal',                             # needs no pack: the game's own set, present in every game file
    downbeat=0,
    briefing=(4, 'TEST LEVEL, not for sharing: stations of lamps that measure what a restart does to props.'),
    family=FAMILY,
    districts=((9, .45, 12),) * len(FAMILY.acts),
    # tools/check_world.py's `restart` MUST FIX lines are the probe's purpose too: long scripts mid-flight at a
    # planned restart (they cannot be allowed here; read them as the list of what the recording will show).
    checks_allow=(('replay', 'Pr*', 'a measuring level: every lamp ends the run changed on purpose, so the next '
                                    'run shows whether the game kept it (Q1, Q2)'),),
)


# -- the click track and the ZIPs ---------------------------------------------------------------------------------------
CLICK_RATE = 44100


def beat_code(k):
    """The pitch of beat k's tone: a fixed pseudo-random walk over 24 semitones, so that any three seconds of the
    track are unlike any other three seconds (the reader lines the recording up by them)."""
    return 440.0 * 2 ** (((k * 7 + (k * k) % 11 + (k // 4) * 5) % 24) / 12)


def click_track(duration=DURATION, rate=CLICK_RATE):
    """Mono float samples: a click on every beat (louder on the bar), a 70 ms tone whose pitch codes the beat, a low
    long tone at P_TIME and a high double beep at R_TIME. Generated here: no recording of anyone's."""
    import numpy as np

    n = int(round(duration * rate))
    out = np.zeros(n)
    t = np.arange(int(.08 * rate)) / rate
    rng = np.random.default_rng(7)
    noise = rng.uniform(-1, 1, int(.006 * rate)) * np.exp(-np.arange(int(.006 * rate)) / (.0015 * rate))
    beats = int(duration / BEAT)
    for k in range(beats):
        at = int(round((OFFSET + k * BEAT) * rate))
        loud = .9 if k % 4 == 0 else .55
        out[at:at + len(noise)] += loud * noise[:max(0, n - at)]
        tone = .35 * np.sin(2 * np.pi * beat_code(k) * t) * np.exp(-t / .03)
        out[at:at + len(t)] += tone[:max(0, n - at)]

    def tone_at(start, freq, seconds, level):
        a = int(round(start * rate))
        tt = np.arange(int(seconds * rate)) / rate
        env = np.minimum(1, tt / .01) * np.minimum(1, (seconds - tt) / .02)
        out[a:a + len(tt)] += level * np.sin(2 * np.pi * freq * tt) * env

    tone_at(P_TIME + .1, 220.0, .6, .5)
    for start in (R_TIME + .05, R_TIME + .25):
        tone_at(start, 1760.0, .12, .5)
    return np.clip(out, -1, 1)


def write_click(path):
    import wave

    import numpy as np

    samples = (click_track() * 32000).astype(np.int16)
    with wave.open(str(path), 'wb') as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(CLICK_RATE)
        handle.writeframes(samples.tobytes())
    return path


VARIANT_TITLES = {'A': TITLE, 'B': 'Gunkata Probe - Load B', 'C': 'Gunkata Probe - Load C',
                  'D': 'Gunkata Probe - Load D', 'Props': 'Gunkata Probe - Load Props'}


def build_zip(folder, variant='A', overwrite=False):
    """Write one probe ZIP into `folder` (the Gunkata build) with the click track. -> path."""
    from tempfile import TemporaryDirectory

    from .. import productions, scenes
    from ..audio import convert_to_ogg
    from ..export import write_scene

    folder = Path(folder)
    wav = folder / 'probe-click.wav'
    if not wav.exists():
        write_click(wav)
    title = VARIANT_TITLES[variant]
    out = folder / f'{title}.zip'
    if out.exists():
        if not overwrite:
            raise FileExistsError(out)
        out.unlink()
    key = KEY if variant == 'A' else f'{KEY}_{variant.lower()}'
    if key != KEY:
        # The variants are the same level with a different builder: registered for this build only.
        for table in (scenes.SONGS, scenes.VERSIONS, scenes.ENEMY_SETS, scenes.DOWNBEATS, scenes.LEVEL_PACKS,
                      productions.FAMILIES, productions.BRIEFINGS, productions.PALETTE_CUES):
            if KEY in table:
                table[key] = table[KEY]
        from .. import terrain
        if KEY in terrain.DISTRICTS:
            terrain.DISTRICTS[key] = terrain.DISTRICTS[KEY]
        scenes.SONGS[key] = (title, 'Gunkata')
        scenes.BUILDERS[key] = lambda duration, modkit=False, v=variant: build(duration, modkit, v)
    draft, stage, report = scenes.song_scene(key, DURATION, modkit=True)
    with TemporaryDirectory(prefix='gunkata-probe-') as tmp:
        encoded = Path(tmp) / 'song.ogg'
        convert_to_ogg(wav, encoded)
        write_scene(out, draft, title=title, artist='Gunkata', audio_path=encoded, stage=stage)
    return out


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description='Write the restart probe ZIPs and the click track.')
    parser.add_argument('folder', type=Path, nargs='?', default=Path('local-scenes'))
    parser.add_argument('--variants', nargs='+', default=['A', 'B', 'C', 'D', 'Props'])
    parser.add_argument('--overwrite', action='store_true')
    args = parser.parse_args(argv)
    args.folder.mkdir(parents=True, exist_ok=True)
    for variant in args.variants:
        path = build_zip(args.folder, variant, overwrite=args.overwrite)
        print(f'{path}  {path.stat().st_size / 1e6:.2f} MB')
    (args.folder / 'probe-restart.map.json').write_text(json.dumps(probe_map('A'), indent=1))


if __name__ == '__main__':
    main()
