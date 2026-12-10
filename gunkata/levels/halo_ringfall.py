"""Ringfall, milestone 1: the fourteen places of the revised Halo design, built EMPTY (no enemies, no obstacles,
no obstacle shells), to be measured and looked at beside the built-in levels before any enemy goes in.

Since version 4.0.0 this is the Halo level: `halo.build` always hands over to `build` here (GUNKATA_HALO_RINGFALL=places
builds the places empty). The design is the world spec (revision 2; examples/ringfall/05_world_spec.md) and its anchor
list; the anchors this module builds to are copied, as world coordinates only, into `halo_ringfall_anchors.json`
(our own design: no data of the built-in levels).

How the places are made: every wall, pier, tower and pylon is a set of axis-aligned solids; every bay, door, passage
and niche is carved out of them (a box minus a box), so a door is a real opening with a real passage behind it
(C2, C3). The solids are cut into chunks along the route and each chunk is one static model. Set pieces are the
level's own (halo_stage, halo_finale) with the arguments the design asks for: the dropship holds over the landing
zone (`carrier_drop(hold_until=...)`, C5), the gates part with a slit of light first (`gate(slit=...)`, C4), three
plates of the run drop away (`plate_drop`, C10).

Units are metres and seconds; the player rides at x = 0, z = 3 t.
"""
import json
import os
from math import atan2, ceil, cos, degrees, floor, hypot, radians, sin
from pathlib import Path

from ..modelkit import Node, euler
from ..places.geo import Geo as PlacesGeo
from ..places.kinds import _clear_of
from . import halo_places as L, halo_stage as S, halo_finale as F, halo_raiders as C
from .halo_chart import BPM, OFFSET
from .halo_palette import AWAY, FULL, SPEED, TINY, Palette

ON = bool(os.environ.get('GUNKATA_HALO_RINGFALL'))
PLACES_ONLY = os.environ.get('GUNKATA_HALO_RINGFALL') == 'places'      # milestone 1's empty build
DATA = json.loads(Path(__file__).with_name('halo_ringfall_anchors.json').read_text())
BEAT = 60.0 / BPM

# Milestone 2: anchors moved to the nearest placement that keeps the figure (same side, same beat, a real anchor),
# where revision 3's stand was behind a gate's frame, inside a tower's lip or on a track through the colonnade.
# (bar, beat, sign of x) -> {field: new value}; the report lists each before and after.
FIXES = {
    (49, 4, 1): {'start': [7.6, 212.76]},           # his start was inside the great door's frame: out of the gap from the side
    (50, 4, -1): {'z': 212.5, 'start': [-3.9, 212.5]},       # the man on the broken base, in front of the door's frame
    (82, 1, -1): {'z': 344.3, 'start': [-4.5, 344.3]},       # pier 6's balconies were behind the far gate's frame
    (82, 2, 1): {'z': 344.3, 'start': [4.5, 344.3]},
    (82, 3, -1): {'z': 345.0, 'start': [-4.5, 345.0]},
    (82, 4, 1): {'z': 345.0, 'start': [4.5, 345.0]},
    (43, 1, -1): {'x': -2.9, 'start': [-2.9, 197.02]},       # riders inside the colonnade, not through its bases
    (43, 3, 1): {'x': 2.9, 'start': [2.9, 199.09]},
    (54, 3, -1): {'x': -1.5, 'start': [-1.5, 229.61]},      # take 2: his ledge clears the window man behind him      # the wall-top man steps out 0.3 m: his ledge no longer hides the pair behind it
    (110, 3, -1): {'x': -9.0, 'start': [-12.54, 467.89], 'beat': 2.5, 't': 150.94, 'appear': 149.69},   # take 2: off the
    (110, 3, 1): {'x': 7.5, 'start': [11.04, 467.89], 'beat': 2.5, 't': 150.94, 'appear': 149.69},      # beam's line, half a beat earlier
    (143, 1, -1): {'x': -2.9, 'start': [-2.9, 610.82]},     # riders past the towers, not through them
    (143, 2, 1): {'x': 2.9, 'start': [2.9, 611.85]},
    (153, 3, -1): {'x': -6.0, 'start': [-6.0, 654.27], 'beat': 4, 't': 210.77, 'appear': 209.67},     # a beat later, clear of the triple (take 2)     # riders outside the plate tops and the standers' cover
    (153, 4, 1): {'x': 6.5, 'start': [6.5, 655.3], 'bar': 154, 'beat': 2, 't': 211.46, 'appear': 210.36},
    (154, 1, 1): {'x': 7.5, 'start': [7.5, 644.33]},       # the plate top he stands on, beyond the rider who ends below it
}
for _e in DATA['enemies']:
    if _e.get('lift'):
        continue                  # take 10: a row of the lift design is written in its final place (see the foot of this block)
    _fix = FIXES.get((_e['bar'], _e['beat'], 1 if _e['x'] > 0 else -1))
    if _fix:
        _e['before'] = {k: _e[k] for k in _fix}
        _e.update(_fix)
    # The take-1 fix lap: each row of the dropship's rain lands together on its kick as one line across the lane, 9.5 m
    # ahead, and is then dealt with one a beat in the design's order.
    if _e['place'] == 'lz' and _e['arrival'] == 'drop':
        # take 2: one line at one depth (9.5 m ahead of the kick), landing one a beat outside-in on the design's beats;
        # the third row has one champion (the first inner man), the other inner man is a grunt
        _kick = OFFSET + (_e['bar'] - 1) * 4 * BEAT
        # take 5: each row sweeps across the lane, neighbour to neighbour (the champion is still the inner left man,
        # 41.2), not outside-in: one-handed, the jump from one outside man to the other was the tightest moment
        _order = {37: (-5.5, -3.0, 3.0, 5.5), 39: (5.5, 3.0, -3.0, -5.5), 41: (-5.5, -3.0, 3.0, 5.5)}[_e['bar']]
        _e.setdefault('before', {}).update(z=_e['z'], x=_e['x'], what=_e['what'])
        _e['x'] = _order[int(_e['beat'] - 1.5 + .01)] if _e['beat'] >= 1.5 else _e['x']
        _e['what'] = 'elite' if (_e['bar'] == 41 and abs(_e['x']) < 4 and _e['x'] < 0) else 'grunt'
        _e['z'] = round(_kick * SPEED + 9.5, 2)
        _e['start'] = [_e['x'], _e['z']]
        _e['t'] = round(_kick + (_e['beat'] - 1.5) * BEAT, 3)          # take 4: he lands (and is due) on the beat
    # take 2: the corridor's window men stand in niches cut into the side walls at 4 m, not on ledges behind the frames
    if _e['place'] == 'corridor' and _e['kind'].startswith('ledge 4 m'):
        _e.setdefault('before', {})['x'] = _e['x']
        _e['x'] = 3.7 if _e['x'] > 0 else -3.7
        _e['start'] = [_e['x'], _e['start'][1]]
    # Every raised man on a pier's or a tower's balcony stands 0.3 m inside its lip, not 0.9: seen from the bridge,
    # the lip hid his body (the eyes check).
    if _e['y'] > 0 and _e['kind'].startswith(('balcony with a dark', 'ledge of a standing tower')):
        _e.setdefault('before', {})['x'] = _e['x']
        _e['x'] = (3.9 if _e['y'] < 8 else 3.75) * (1 if _e['x'] > 0 else -1)      # an 8 m man 0.15 m from the lip
        _e['start'] = [_e['x'], _e['start'][1]]


# Take 5 (the coordinator's design): two of the hand's tightest moments eased without changing their figure, and the
# snare's backbeat on beat 2 answered as a ladder: a one-hit man shot on 2, where the gun already points after the
# beat-1 action, in an anchor of the place. Introduced in the first drop's free bars, restated on its womp bar,
# once in the second break, and on both womp bars of the last drop so the top answers horn and snare.
def _t(bar, beat):
    return round(OFFSET + ((bar - 1) * 4 + beat - 1) * BEAT, 3)


EASED = {
    (82, 4): {'beat': 4.5},                                   # the far gate's two-hit: half a beat more after his pair
    (134, 3): {'x': -3.6, 'ahead': 7.0},                      # the stump man nearer the drop he follows
    (138, 3): {'ahead': 2.8},                                 # 1.7 m nearer: out of the line of the walker's beam of 138.4
}
for _e in DATA['enemies']:
    _fix = EASED.get((_e['bar'], _e['beat']))
    if _fix and not _e.get('lift'):
        _e.setdefault('before', {}).update({k: _e[k] for k in ('beat', 'x', 'z', 't', 'appear')})
        _e['beat'] = _fix.get('beat', _e['beat'])
        _e['x'] = _fix.get('x', _e['x'])
        _e['t'] = _t(_e['bar'], _e['beat'])
        if 'ahead' in _fix:
            _e['z'] = round(_e['t'] * SPEED + _fix['ahead'], 2)
        _e['start'] = [_e['x'], _e['z']]
        _e['appear'] = round(_e['t'] - 2 * BEAT, 3)
        _e['fires'] = round(_e['t'] + .31, 3) if _e.get('fires') else _e.get('fires')

# (bar, beat, place, x, y, metres ahead on his beat, kind, anchor)
BACKBEAT = [
    # The post-guard answers (77.2, 93.2, 133.2, 141.2, 157.2) were cut: the shield guard fills the view at the punch,
    # so nothing new can be read one beat later, and an unseen man who fires muddies the horn answer.
    # 76.2 cut too (take 5, the coordinator): he read as one more pier man and only lifted the first drop; bar 76 is
    # again the breath before the womp of 77
    # (76.3, the climb's second man, left out: with him the first drop's busiest window came within 0.08 of the last's)
    # 84.2 skipped: the far gate is still a slit until 84.3, and a man behind it is seen late (the eyes check)
    # 84.3 skipped too: the far gate opens on it and hides him, and the gatekeeper's burst ends just before
]
for _bar, _beat, _place, _x, _y, _ahead, _kind, _anchor in BACKBEAT:
    _tt = _t(_bar, _beat)
    _z = round(_tt * SPEED + _ahead, 2)
    DATA['enemies'].append({'bar': _bar, 'beat': _beat, 't': _tt, 'place': _place, 'arrival': 'pop', 'what': 'grunt',
                            'tier': 1, 'seq': 'bs', 'x': _x, 'y': _y, 'z': _z, 'start': [_x, _z],
                            'appear': round(_tt - 2 * BEAT, 3), 'fires': round(_tt + .31, 3), 'kind': _kind,
                            'anchor': _anchor, 'role': 'shoot', 'figure': 'BACKBEAT (take 5)'})
DATA['enemies'].sort(key=lambda e: (e['bar'], e['beat']))
# Halo slice T (a test build): off unless GUNKATA_HALO_SLICE names a slice file (halo_ringfall_slice)
from . import halo_ringfall_slice as SLICE_T      # noqa: E402
if SLICE_T.ON:
    SLICE_T.apply(DATA)
# take 12: the hall's floor opens on a pit (the one idea of slice T kept; halo_ringfall_take12). Off with slice T.
from . import halo_ringfall_take12 as TK      # noqa: E402
TK.apply(DATA)
# take 9, the owner's verdict on take 8 ("they're kind of just running in from the side and then shooting"): where each
# man comes from and goes to (halo_ringfall_fronts). Due times and verbs are unchanged.
from . import halo_ringfall_fronts as FR      # noqa: E402
def _obstacle_times():
    from . import halo_ringfall_dress as D
    out = []
    for o in D.obstacles(DATA):
        bar, beat = D.MOVED.get((o['bar'], o['beat']), (o['bar'], o['beat']))
        code = {'gate': 'G', 'duck': 'D', 'bow': 'B'}.get(o['what'], o.get('where', 'C'))
        out.append((_t(bar, beat), code))
    return out


RESTAGED = FR.restage(DATA['enemies'], _obstacle_times())


def _part_balcony_pairs(enemies, apart=1.2):
    """take 14 (review B5): two raised men due on one instant on one stand read as one figure (94.56, 111.11, 112.49,
    118.70, 122.15 s). The second of each pair stops `apart` metres further out along his own run, still on his
    balcony, his run parallel to the other's; his beat and his verb are unchanged."""
    moved = []
    for i, a in enumerate(enemies):
        for b in enemies[i + 1:]:
            if a['y'] > 0 and b['y'] == a['y'] and abs(a['t'] - b['t']) < .02 and abs(a['x'] - b['x']) < .05 \
                    and abs(a['z'] - b['z']) < .05 and b['start'] == a['start']:
                sx, sz = b['start']
                ux, uz = sx - b['x'], sz - b['z']
                n = hypot(ux, uz)
                passage = (b.get('front') or {}).get('type') == 'passage'
                # on a pier (a passage across its face, lip at 2.9) the inner man steps in to 0.1 m from the lip and the
                # outer one out by the rest: 1.2 m further out, his torso was hidden by the next stand's lit floor
                inner = max(0.0, abs(a['x']) - 3.0) if passage else 0.0
                if inner:
                    a['parted'] = {'x': a['x'], 'z': a['z']}
                    a.update(x=round(a['x'] - ux / n * inner, 3), z=round(a['z'] - uz / n * inner, 3))
                d = (apart - inner) / abs(ux / n)
                b['parted'] = {'x': b['x'], 'z': b['z']}          # where he stood
                # his whole run moves out by the same step (the game's run is of a fixed length: a shorter one began
                # inside the pier's wall), so he still comes out of a door and runs the same line to his stand
                ox, oz = ux / n * d, uz / n * d
                more = 1.0 if passage else 0.0                                               # the pier's niche reaches past his
                b.update(x=round(b['x'] + ox, 3), z=round(b['z'] + oz, 3),                  # run's first step (check_paths)
                         start=[round(sx + ox + ux / n * more, 3), round(sz + oz + uz / n * more, 3)])
                if more:
                    # and 2 m deeper along the pier, his run parallel: nearer, the lit floor of the stand in front of
                    # his crossed the line to him all through his run (S1, the eyes)
                    # (0.6 m where 2 m would bring him within 2.5 m of a gate's wall: 112.49 ran into the far gate's)
                    deep = 2.0 if all(abs(g - b['z'] - 2.0) > 2.5 for g in (GREAT_DOOR, FAR_GATE, CONTROL_GATE, EXIT_GATE)) else .6
                    b.update(z=round(b['z'] + deep, 3), start=[b['start'][0], round(b['start'][1] + deep, 3)])
                    a['start'] = [b['start'][0], a['z']]   # one door line for the two, behind both runs (his own was on the other's run)
                moved.append((round(b['t'], 3), b['x'], b['z']))
    return moved


CHUNK = 8.28                       # the length of one static model along the route


def T(bar, beat=1.0):
    return OFFSET + ((bar - 1) * 4 + beat - 1) * BEAT


def Z(bar, beat=1.0):
    return T(bar, beat) * SPEED


# ---------------------------------------------------------------- the places (world_spec section 3)
# key: (first bar, last bar, kind, lane_half): lane_half is the distance from the lane's middle to the nearest solid
# at body height between bays (C1: a per-place value, not the builder's constant).
PLACES = (
    ('shore', 1, 20, 'open', None),
    ('pass', 21, 28, 'tight', 1.2),
    ('spans', 29, 36, 'tight', 1.2),
    ('lz', 37, 44, 'open', None),
    ('avenue', 45, 52, 'street', 3.5),
    ('corridor', 53, 60, 'tight', 1.2),
    ('ribbon', 61, 68, 'side', 3.6),
    ('crossing', 69, 84, 'side', 3.6),
    ('hall', 85, 100, 'hall', 4.5),
    ('control', 101, 108, 'open', None),
    ('snow', 109, 116, 'open', None),
    ('pylons', 117, 132, 'side', 2.8),           # relabelled (milestone 2): it measures side, as its counterparts do
    ('under', 133, 148, 'side', 2.8),
    ('run', 149, 164, 'side', None),
)
GREAT_DOOR, FAR_GATE, CONTROL_GATE, EXIT_GATE = 214.6, 347.4, 413.9, 446.5      # the gate planes (spec 3.5-3.10)
GATE_DEPTH = 1.6
PARTED = _part_balcony_pairs(DATA['enemies'])      # take 14 (here: it keeps clear of the gate planes)
# The release (the owner's list after the 2026-12-09 headset run): halo_release
from . import halo_release as REL      # noqa: E402
REL.apply(DATA)


def place_at(z):
    for key, first, last, kind, half in PLACES:
        if Z(first) - .01 <= z < Z(last + 1):
            return key
    return 'run' if z >= Z(149) else 'shore'


def lane_half(z):
    """C1: the lane's half width where the player is at z (None: open ground)."""
    key = place_at(z)
    return next(half for name, *_, half in PLACES if name == key)


def enemies(place=None):
    return [e for e in DATA['enemies'] if place is None or e['place'] == place]


# ---------------------------------------------------------------- solids, carving and chunks
class Geo(PlacesGeo):
    """gunkata/places' geometry (solids that carving cuts, carves, free shapes, openings) at this level's speed,
    with this level's materials and 8.28 m chunks."""

    def __init__(self):
        super().__init__(SPEED)

    def models(self, world, prefix='RF'):
        """Carve, merge and put the solids and free shapes into static chunk models."""
        # take 6 (the owner: "enviroments visuals took a serious downgrade"): each place's surfaces in the old level's
        # palette: pale stone cliffs with grey beds outdoors, the builders' pale plating over a gunmetal plinth inside
        split = []
        for box, mat in self.solids:
            x0, x1, y0, y1, z0, z1 = box
            if place_at((z0 + z1) / 2) in PLATED and mat in ('steel', 'rock') and y0 < 2.0 < y1:
                split += [((x0, x1, y0, 2.0, z0, z1), mat), ((x0, x1, 2.0, y1, z0, z1), mat)]
            else:
                split.append((box, mat))
        self.solids = [(box, _skin(mat, box[0], box[1], box[2], box[3], (box[4] + box[5]) / 2)) for box, mat in split]
        self.free = [(_skin(mat, c[0] - sz[0] / 2, c[0] + sz[0] / 2, c[1] - sz[1] / 2, c[1] + sz[1] / 2, c[2]), c, sz, yaw, taper, tilt)
                     for mat, c, sz, yaw, taper, tilt in self.free]
        mats = {'rock': world.p.rock, 'steel': world.p.steel, 'white': world.p.white, 'black': world.p.black,
                'bone': world.p.bone, 'navy': world.p.navy, 'glow': world.p.glow, 'blue': world.p.blue,
                'amber': world.p.amber, 'pale': world.p.pale, 'hot': world.p.hot, 'gold': world.p.gold,
                'cov': world.p.cov, 'red': world.p.red, 'ember': world.p.ember, 'green': world.p.green}
        return super().models(world, mats, prefix, CHUNK)


OUTSIDE = ('shore', 'pass', 'spans', 'lz', 'avenue', 'snow')
INSIDE = ('corridor', 'ribbon', 'crossing', 'hall', 'control')
FORERUNNER_OUT = ('shore', 'pylons', 'under', 'run', 'snow')      # steel out of doors: hulls and the builders' pylons
PLATED = INSIDE + FORERUNNER_OUT
FACILITY_GREY = ('ribbon', 'crossing', 'hall', 'control')       # take 14: no white plating from the bridge to the control room
BROWN_ROCK = ('shore', 'pass', 'spans')                         # release, item 1: brown rock, not bone


def _skin(mat, x0, x1, y0, y1, z):
    """take 6: the old level's palette by place. Outdoors the land is pale stone (bone) with its outer, higher beds in
    grey (steel); indoors the builders' metal is pale plating (white) above a gunmetal plinth below 2 m."""
    key = place_at(z)
    if key in BROWN_ROCK and mat in ('rock', 'bone'):
        # release, item 1 (the owner: "the rocks along the path are all, like, light tan, they should probably be
        # brown"; the caverns "look like sand ... light beach sand"): the land takes the act's main colour, a dark
        # saturated brown (family), instead of the bone paint; the high outer beds stay grey
        return 'steel' if mat == 'rock' and min(abs(x0), abs(x1)) >= 4.4 and y1 > 4.5 and key != 'pass' else 'rock'
    if key in FACILITY_GREY and mat == 'white':
        return 'steel'          # take 14: the piers' white caps too
    if key in OUTSIDE and mat == 'rock':
        return 'steel' if min(abs(x0), abs(x1)) >= 4.4 and y1 > 4.5 else 'bone'
    if key in INSIDE and mat in ('steel', 'rock'):
        if key in FACILITY_GREY:
            return 'steel'      # take 14: the white plating above 2 m went white in the headset (84-136 s): gunmetal
        return 'white' if y0 >= 2.0 else 'steel'
    if key in ('snow', 'pylons', 'under') and mat == 'steel' and y1 <= 3.0:
        return 'bone'           # the broken stumps of the field are pale stone, not dark blocks
    if key in ('pylons', 'under') and mat == 'steel' and y0 >= 2.0:
        return 'steel'          # take 9: the standing towers are the facility's grey, not glowing white (headset)
    if key in FORERUNNER_OUT and mat == 'steel' and y0 >= 2.0:
        return 'white'          # pale hulls on the shore, the builders' pale pylons in the snow, as the old level had
    return mat


# ---------------------------------------------------------------- 3.1 the shore
def shore(G):
    end = Z(21)                                         # where the pass's walls close in
    # The torn mouth of his own lifeboat round the start.
    G.solid((-1.75, -1.35, 0, 2.5, -3.2, 1.9), 'steel')
    G.solid((1.35, 1.75, 0, 2.5, -3.2, .9), 'steel')
    G.solid((-1.75, .7, 2.5, 2.8, -3.2, 1.2), 'steel')
    G.panel('glow', (-1.36, -1.3, 1.2, 1.35, -3.0, 1.6))
    G.panel('ember', (1.3, 1.36, .4, 1.9, .4, .9))
    # The furrow ploughed in the sand: lips 0.3 m high at +-2.4.
    for side in (-1, 1):
        G.panel('bone', (side * 2.4, side * 2.6, 0, .08, 2.0, end - 4))          # the furrow's edge (its heaps: dress.shore)
    # The sea, left; the cliff, right, at 11.6.
    G.panel('blue', (-60.0, -11.0, -.06, -.01, -10, 92))              # the sea, lit (take 2)
    G.panel('steel', (-11.0, -9.6, -.05, -.005, -10, 92))
    heights = (9.0, 11.5, 8.5, 10.5, 12.0, 9.5, 11.0, 8.8, 10.2, 12.5, 9.0)
    z = -10.0
    for index, h in enumerate(heights):
        z1 = min(end, z + 9.0)
        G.solid((12.4 + (index % 3) * .5, 19.0, 0, h, z, z1), 'rock')
        z = z1
    # Wrecks A, B, E: pods with a blown hatch facing the player diagonally (their men come out of them).
    for e in enemies('shore'):
        if e['kind'].startswith('doorway (hatch') and e['z'] < Z(21) - 2:
            pod(G, e)
        elif e['kind'] == 'top of structure' and not e.get('front'):
            # Wrecks C, D: an upended pod, its tail flat and 1.2 m square at 4 m.
            x, y, z = e['x'], e['y'], e['z']
            # Broken hull ribs preserve the original footprint and the exact top
            # while leaving daylight through the lower wreck.
            for dz in (-2.4, -.8, .8):
                for side in (-1, 1):
                    G.solid((x + side * 1.24 - .16, x + side * 1.24 + .16,
                             0, 2.2, z + dz - .13, z + dz + .13), 'bone')
                G.solid((x - 1.4, x + 1.4, 1.9, 2.2, z + dz - .13, z + dz + .13), 'bone')
            G.solid((x - .9, x + .9, 2.2, y, z - .9, z + .9), 'bone')
            G.panel('black', (x - .75, x + .35, 2.2, 2.25, z - 1.05, z - 1.0))
            G.panel('ember', (x - .55, x + .3, 2.25, 2.32, z - 1.05, z - 1.0))
            G.openings.append((f"{e['bar']}.{e['beat']} tail top", 'top', 1.8, 0, x, z))
        elif e['arrival'] == 'guard':
            # Hull rings 1 and 4: the shield men walk out of them (inner clear 3 m).
            sx, sz = e['start']
            ring_arch(G, sz + .4, 1.5, 3.4, 'steel')
    # Wreck E is wedged in the mouth of the pass, a pod in a bay of the rock either side (its hatches face the
    # lane and the player): the bays are cut in pass_and_spans.


def pod(G, e, mat='steel'):
    """A crashed pod round a runner's start: its blown hatch opens toward the lane and the player."""
    sx, sz = e['start']
    x, z = e['x'], e['z']
    side = 1 if sx > 0 else -1
    near = abs(x) + 1.0                          # the hull's face nearest the lane
    back = abs(sx) + (.7 if e.get('lift') else 1.6)       # take 10: he starts at the back of the hatch's passage
    G.side_solid(side, near, back, 0, 2.9, z - .3, sz + 1.6, mat)
    G.side_solid(side, near + .4, back - .4, 2.9, 3.4, z + .2, sz + 1.2, mat)
    G.runway((sx, sz), (x, z), width=1.3, height=2.2)
    G.carve((side * near, side * (near + 1.0), 0, 2.2, z - .4, z + 1.3))      # the hatch, turned toward the lane
    G.panel('ember', (side * (near - .02), side * near, 2.25, 2.4, z - .3, z + 1.3))
    G.openings.append((f"{e['bar']}.{e['beat']} hatch", 'door', 1.7, 2.2, x, z))


def ring_arch(G, z, inner, tall, mat):
    """A torn hull ring across the lane: posts outside `inner`, an arch over at `tall`."""
    for side in (-1, 1):
        G.side_solid(side, inner, inner + .55, 0, tall, z - .35, z + .35, mat)
        G.panel('glow', (side * (inner - .02), side * inner, .3, tall - .3, z - .1, z + .1))
    G.solid((-inner - .55, inner + .55, tall, tall + .5, z - .35, z + .35), mat)
    G.openings.append((f'ring {z:.1f}', 'arch', inner * 2, tall, 0, z))


# ---------------------------------------------------------------- 3.2, 3.3 the pass and the spans
SPAN_FRONT = .15                   # take 6: a span's front edge this far in front of the men on it (was 1.25 m)


def pass_and_spans(G):
    z0, z1 = Z(21), 150.6
    spans = [e for e in enemies('spans') if e['kind'].startswith('bridge over') and not e.get('lift')]
    # take 10 (the lift design): the spans are lowered to 4 m; the man on each drops off its front edge to the floor
    low_spans = sorted(round(e['z'], 2) for e in enemies('spans') if e['kind'].startswith('bridge over') and e.get('lift'))
    lips = [e for e in enemies() if e['kind'] == 'wall top 8 m']
    span_z = []
    for z in sorted(round(e['z'], 1) for e in spans):     # take 6: men within 1.5 m in depth share one span, its front
        if not span_z or z - span_z[-1] > 1.5:              # edge just in front of the nearest of them
            span_z.append(z)
    for side in (-1, 1):
        # The rock wall at 1.2 m: 4 m tall, 8 m where a man stands on its lip and where a span rests on it.
        tall = [(z0, z1, 4.0)]
        for e in lips:
            if (e['x'] > 0) == (side > 0):
                tall.append((e['z'] - .55, e['z'] + 4.0, 8.0))
        for zc in span_z:
            G.side_solid(side, 2.2, 7.0, 4.0, 8.0, zc - SPAN_FRONT, zc + 3.2 - SPAN_FRONT, 'rock')     # the span rests on the wall 2.2 m out
        cuts = sorted({z0, z1, *(a for a, _, _ in tall[1:]), *(b for _, b, _ in tall[1:])})
        for a, b in zip(cuts, cuts[1:]):
            if b <= a:
                continue
            mid = (a + b) / 2
            h = max(height for lo, hi, height in tall if lo <= mid < hi)
            metal = a >= 116.0
            if metal:                                    # the builders' metal facing the rock under the spans
                G.side_solid(side, 1.2, 1.45, 0, h, a, b, 'steel')
                G.side_solid(side, 1.45, 7.0, 0, h, a, b, 'rock')
            else:
                G.side_solid(side, 1.2, 7.0, 0, h, a, b, 'rock')
        # Higher rock further out, for a skyline (not where a man stands on top).
        for index, z in enumerate(range(int(z0), int(z1), 8)):
            G.side_solid(side, 4.5, 9.0, 0, 5.2 + (index % 3) * 1.1, z, z + 7.0, 'rock')
    # Wreck E: a bay in the mouth's rock either side, out to 6 m, the pod's hatch at its back, his passage behind.
    for e in enemies('shore'):
        if e['z'] > Z(21) - 2:
            side = 1 if e['x'] > 0 else -1
            G.carve((side * 1.2, side * 6.0, 0, 4.0, Z(21) - .1, e['z'] + .9))
            G.runway(tuple(e['start']), (e['x'], e['z']), width=1.3, height=2.2)
            G.side_solid(side, 6.0, 6.3, 0, 2.6, e['z'] - 2.4, e['z'] + .9, 'steel')
            G.panel('ember', (side * 5.5, side * 6.0, 2.3, 2.45, e['z'] + .85, e['z'] + .9))
            G.openings.append((f"{e['bar']}.{e['beat']} pod bay", 'door', 1.7, 2.2, e['x'], e['z']))
    # Bays: the wall steps out to 3 m over 2 m, a door 1.75 m wide in the back face, lit amber, a passage behind.
    for e in enemies('pass') + enemies('spans'):
        side = 1 if e['x'] > 0 else -1
        label = f"{e['bar']}.{e['beat']}"
        if e['kind'] == 'doorway (bay 1.75 m)':
            run = e['arrival'] == 'run' and e.get('lift')       # take 10: his passage follows his run, not straight back
            G.bay(label, side, 1.2, 3.1, e['z'], front=4.2, door_x=2.2, lamp='amber',
                  run_start=tuple(e['start']) if run else None, stand_x=e['x'] if run else None)
        elif e['kind'].startswith('wall top'):
            # take 6: the face steps back under him so he stands 0.1 m from the edge (his legs were behind the lip)
            G.carve((side * 1.19, side * (abs(e['x']) - .05), 0, e['y'] + .01, e['z'] - 3.2, e['z'] + .9))
            G.openings.append((label + ' wall top', 'top', 1.0 if e['y'] == 4 else 1.0, 0, e['x'], e['z']))
    for zc in low_spans:
        # a narrow footbridge hung across the slot (the men on the wall tops beyond it are seen past its ends)
        G.solid((-.8, .8, 3.6, 4.0, zc + .3, zc + 1.6), 'steel')
        G.panel('glow', (-.7, .7, 3.56, 3.6, zc + .8, zc + 1.1))
        for s_ in (-1, 1):
            G.solid((s_ * .4 - .05, s_ * .4 + .05, 4.0, 10.4, zc + .9, zc + 1.0), 'steel')      # hung from the cave roof
        G.panel('glow', (-1.2, 1.2, 3.65, 3.75, zc + .28, zc + .3))
        G.openings.append((f'span {zc:.1f} (4 m)', 'span', 14.0, 0, 0, zc))
    # The spans: tops at 8 m, 2.5 m deep, wall to wall, no parapet on his side.
    for zc in span_z:
        G.solid((-7.0, 7.0, 7.4, 8.0, zc - SPAN_FRONT, zc + 2.5 - SPAN_FRONT), 'steel')
        G.panel('glow', (-6.9, 6.9, 7.36, 7.4, zc + 1.05 - SPAN_FRONT, zc + 1.45 - SPAN_FRONT))
        G.openings.append((f'span {zc:.1f}', 'span', 14.0, 0, 0, zc))
    # take 6 ("the cave area really doesn't [look like one]"): the pass and the spans under a roof of rock, broken by
    # shafts of light, rock closing in above the 8 m line and teeth hanging out of the lanes' sight; it ends 3 m short of
    # the magenta mouth, which is the bright opening ahead. Nothing of it is below 10.4 m over the lane or inside x 4.5
    # below that: every man's sight line stays as it was.
    for index, z in enumerate(range(86, 145, 6)):
        top = 11.6 + (index % 3) * .5
        G.solid((-8.5, 8.5, 10.4 + (index % 2) * .4, top, z, z + 4.2), 'rock')
        for side in (-1, 1):
            G.side_solid(side, 4.5 + (index % 2) * .4, 8.5, 8.6, 10.6, z - .5, z + 4.6, 'rock')
            G.shape('rock', (side * (5.4 + (index + (side > 0)) % 2 * .7), 9.5, z + 1.5 + side * .6), (1.1, 2.4, 1.0),
                    taper=(.25, .35))
        G.panel('glow', (-.6, .6, 10.36, 10.4, z + 4.2, z + 4.25))         # the lip of each shaft of light
    G.solid((-8.5, 8.5, 10.4, 13.0, 145.0, 147.6), 'rock')                 # the brow over the mouth
    # and lower brows of leaning rock either side, out of every sight line (|x| 2.6 or more), seen straight ahead
    for index, z in enumerate(range(84, 146, 9)):
        for side in (-1, 1):
            low = 6.0 + (index + (side > 0)) % 3 * .6
            G.side_solid(side, 2.6 + (index % 2) * .5, 8.5, low, 10.6, z, z + 5.0, 'steel')
    # The left wall ends 3 m short of the right: the first row of the landing zone is in view as the drums come in.
    G.carve((-7.5, -1.2, 0, 9.0, 147.8, z1 + .1))
    G.carve((2.4, 7.5, 0, 9.0, 148.6, z1 + .1))        # and the right wall's outer part (take 2): only the champion's top stays
    # take 6: faceted cliff relief on the skyline above the walls (written by GLM: halo_ringfall_cliffs)
    from . import halo_ringfall_cliffs as RC
    RC.faceted_faces(G, enemies, Z)
    # The magenta mouth: lit edges where the walls end.
    for side in (-1, 1):
        G.panel('glow', (side * 1.2, side * 7.0, 4.0, 4.15, z1 - .15, z1))
        G.panel('glow', (side * 1.18, side * 1.22, 0, 4.0, z1 - .4, z1))


# ---------------------------------------------------------------- 3.4 the landing zone
def landing(G):
    for e in enemies('lz'):
        if e['arrival'] == 'drop':
            G.panel('glow', (e['x'] - .5, e['x'] + .5, 0, .03, e['z'] - .5, e['z'] + .5))
            G.openings.append((f"{e['bar']}.{e['beat']} mark", 'mark', 1.0, 0, e['x'], e['z']))
        elif e['kind'].startswith('cover 1.6') and e.get('lift') and e['arrival'] == 'run':
            G.door_block(e, mat='cov', tall=1.6)                  # take 10: he runs out from behind the case stack
        elif e['kind'].startswith('cover 1.6'):
            G.stander(e, mat='cov', tall=1.6)                     # a case stack he stands up beside
        elif e['arrival'] == 'rider':
            G.panel('steel', (e['x'] - .25, e['x'] + .25, 0, .02, Z(41), Z(46)))
    # The valley: low rocks and the invaders' barricades out at 13 m and beyond.
    for index, z in enumerate(range(150, 182, 7)):
        for side in (-1, 1):
            G.solid((side * (13.0 + index % 2), side * (16.5 + index % 3), 0, 1.6 + (index + side) % 3, z, z + 4.0), 'rock')
    for z in (170.0, 176.0):
        G.solid((-15.5, -12.5, 0, 1.1, z, z + .8), 'steel')


# ---------------------------------------------------------------- 3.5 the avenue of spires
AVENUE_GAP0 = 187.93


def avenue(G):
    z0, z1 = Z(45), GREAT_DOOR - GATE_DEPTH / 2
    gaps = [AVENUE_GAP0 + 4.138 * k for k in range(-2, 7)]
    for side in (-1, 1):
        for a, b in zip(gaps, gaps[1:]):
            lo, hi = max(z0, a + .875), min(z1, b - .875)
            if hi - lo < .5:
                continue
            G.side_solid(side, 3.5, 5.0, 0, 3.0, lo, hi, 'rock')
            G.carve((side * 3.5, side * 4.6, 0, 3.0, hi - 1.6, hi))       # its corner cut back: the gap after it opens to the player
            mid = (lo + hi) / 2
            if any(abs(r['z'] - mid) < 2.8 and r['y'] > 0 and r['x'] * side > 0 for r in enemies('avenue')):
                continue
            # The spire: a prong leaning in from the base, meeting its twin 9 m up.
            G.shape('steel', (side * 3.3, 6.0, mid), (.7, 6.2, .9), yaw=0, taper=(.6, .7))
            G.panel('glow', (side * 3.48, side * 3.5, .4, 2.6, mid - .1, mid + .1))
        for a in gaps:
            if z0 < a < z1:
                G.openings.append((f'gap {a:.1f}', 'gap', 1.75, 3.0, side * 4.25, a))
        # The avenue's outer walls, beyond the fog's reach to the side.
        G.side_solid(side, 12.0, 14.0, 0, 6.0, z0, z1, 'rock')
    for a, b in zip(gaps, gaps[1:]):
        mid = (a + b) / 2
        if z0 < mid < z1:
            G.solid((-3.6, 3.6, 9.0, 9.6, mid - .4, mid + .4), 'steel')
    for e in enemies('avenue'):
        if e['kind'].startswith('cover'):
            G.door_block(e, mat='rock', tall=3.0) if e['arrival'] == 'run' else G.stander(e, mat='rock')
        elif e['kind'] == 'top of structure 4 m' and not e.get('front'):
            G.top(e['x'], e['y'], e['z'], size=1.5)
            G.openings.append((f"{e['bar']}.{e['beat']} broken base", 'top', 1.5, 0, e['x'], e['z']))
        elif e['kind'].startswith('gap between'):
            pass                                  # the colonnade's own gaps
        elif e['anchor'].startswith('spire base') and e['arrival'] == 'run':
            G.door_block(e, mat='rock', tall=3.0)


# ---------------------------------------------------------------- 3.6 the corridor
BULKHEADS = ((54, 3, 229.2), (58, 3, 245.6))          # (bar, beat it opens, plane)


def corridor(G):
    z0, z1 = GREAT_DOOR + GATE_DEPTH / 2, 250.5
    for side in (-1, 1):
        G.side_solid(side, 1.2, 9.0, 0, 5.0, z0, z1, 'rock')
        G.panel('white', (side * 1.17, side * 1.2, 3.4, 3.5, z0, 246.0))        # a strip of white light
    G.solid((-9.0, 9.0, 5.0, 5.5, z0, z1), 'steel')                              # the ceiling
    for e in enemies('corridor'):
        side = 1 if e['x'] > 0 else -1
        label = f"{e['bar']}.{e['beat']}"
        if e['kind'].startswith('doorway (1.75 m) in a face'):
            # Milestone 2 (the eyes check): each file of doors opens into a gallery the height of the corridor, its back
            # wall 0.6 m outside the runner's start, so a man is seen crossing it, not only for his last step.
            far = abs(e['start'][0]) + .8 if e['arrival'] == 'run' else 4.2      # take 2: his whole run in view
            G.carve((side * 1.2, side * max(far, 4.2), 0, 5.0, e['z'] - 4.7, max(e['start'][1], e['z']) + .3))
            G.bay(label, side, 1.2, 3.9, e['z'], front=5.6, top=3.6, door_x=3.0, stand_x=e['x'], passage=0,
                  run_start=tuple(e['start']) if e['arrival'] == 'run' else None)
        elif e['kind'] == 'wall top 4 m':
            # A ledge where the wall steps back above the door: its top at 4 m.
            G.carve((side * 1.2, side * 2.6, 4.0, 6.3, e['z'] - 3.6, e['z'] + 1.0))
            G.solid((side * 1.2, side * 2.8, 6.3, 6.7, e['z'] - 3.7, e['z'] + 1.1), 'steel')      # a clerestory over it
            G.panel('steel', (side * (abs(e['x']) - .32), side * (abs(e['x']) + .32), 3.7, 4.0, e['z'] - .62, e['z'] + .62))   # its floor
            G.openings.append((label + ' ledge', 'top', 1.4, 0, e['x'], e['z']))      # (no dark door behind: it hid the niche beyond)
    for bar, beat, plane in BULKHEADS:
        G.solid((-1.2, 1.2, 4.6, 5.0, plane, plane + .5), 'steel')                 # the lintel the leaves rise into
        G.openings.append((f'bulkhead {plane:.1f}', 'door', 2.4, 4.6, 0, plane))
        # Beyond it the corridor widens for 4 m with a ledge at 4 m on each side for the pair (spec 3.6).
        after = plane + .5
        ledge_z = [e['z'] for e in enemies('corridor') if e['kind'].startswith('ledge 4 m') and plane < e['z'] < plane + 6]
        if ledge_z:
            zc = ledge_z[0]
            G.carve((-3.4, 3.4, 0, 7.0, plane - 3.5, zc + 1.6))       # it widens before the bulkhead, so the pair is seen
            G.solid((-3.4, 3.4, 7.0, 7.5, plane - 3.5, zc + 1.6), 'steel')
            for side in (-1, 1):
                G.panel('steel', (side * 3.0, side * 3.4, 3.7, 4.0, zc - 1.1, zc + 1.1))         # a sill
                G.carve((side * 3.4, side * 4.6, 4.0, 6.6, zc - .9, zc + .9))                # the niche he stands in
                G.panel('steel', (side * 3.3, side * 4.6, 3.7, 4.0, zc - .9, zc + .9))     # its floor, whatever the gallery cut
                G.carve((side * 3.4, side * 4.0, 4.0, 6.6, zc - 3.0, zc))                    # opened toward the player
                G.dark_door(4.6, zc, side, y=4.0, wide=1.1, tall=2.2)
                G.openings.append((f'ledge {zc:.1f} {side:+d}', 'top', 2.0, 0, side * 2.2, zc))
    # The mouth onto the shaft: the ledge the corridor ends on.
    G.solid((-4.0, 4.0, -.6, 0.0, 246.0, 250.5), 'steel')
    # take 10: the second bulkhead's pair comes down a jetty out of the shaft's dark (their starts are beyond its mouth)
    far = [e['start'][1] for e in enemies('corridor') if e.get('lift') and e['start'][1] > 250.5]
    if far:
        G.solid((-1.6, 1.6, -.6, 0.0, 250.5, max(far) + 1.0), 'steel')
        for side in (-1, 1):
            G.panel('glow', (side * 1.55, side * 1.6, 0, .06, 250.5, max(far) + 1.0))


def bulkhead_leaves(world, bar, beat, plane):
    """C4: the two leaves of a bulkhead rise into the ceiling on their beat, white light behind them."""
    p = world.p
    name = f'RFBulkhead{bar}'
    root = Node(name)
    for side in (-1, 1):
        leaf = root.child(f'{name}Leaf{"L" if side < 0 else "R"}')
        leaf.shape(p.steel).box((side * .6, 2.3, 0), (1.2, 4.6, .3))
        leaf.shape(p.white).box((side * .6, 2.3, -.16), (.9, 3.8, .04))
        leaf.shape(p.blue).box((side * .02, 2.3, -.17), (.04, 4.4, .04))
        leaf.tween(name + 'Opens', [('T', (0, 0, 0), (0, .15, 0), .15), ('T', (0, .15, 0), (0, 4.8, 0), .35), ('W', 7.0), ('T', (0, 4.8, 0), (0, 0, 0), .01)])
    # It opens as the man behind it starts his run (he spawns 1.25 s before his beat, a beat before the design's 54.3 /
    # 58.3): otherwise he would run through the leaves.
    at = min(T(bar, beat), min(e['appear'] for e in enemies('corridor') if e['arrival'] == 'run' and abs(e['x']) < .1
                               and plane < e['start'][1] < plane + 6) - .3)
    if TK.ON:
        # take 13: every runner whose run crosses the plane (an 11 m punch run too, and a man 1 m off the centre line)
        # finds the leaves up 0.5 s before he spawns behind them (they take 0.5 s to rise)
        at = min(T(bar, beat), min(min(e['appear'], e['t'] - 1.25) for e in enemies('corridor')
                                   if e['arrival'] == 'run' and abs(e['x']) < 1.5 and e['z'] < plane < e['z'] + 12) - 1.1)
    world.stage(root, name + 'Opens', at, 0, plane + .25, wake=6.0, until=at + 10)


# ---------------------------------------------------------------- 3.7, 3.8 the shaft: the bridge of light and the crossing
def _group(stands, key):
    groups = {}
    for e in stands:
        groups.setdefault(key(e), []).append(e)
    return groups


def pier(G, label, side, stands, top=14.0, base=-40.0, face=3.6, mat='steel', niche=1.4, ground=False):
    """C6: one pier (or tower) with a balcony for each stand: gunkata/places' Geo.pier. -> (z0, z1)"""
    return G.pier(label, side, stands, top=top, base=base, face=face, mat=mat, niche=niche, ground=ground)


def shaft(G):
    z0, z1 = 248.5, FAR_GATE - GATE_DEPTH / 2
    # The bridge of light is not static geometry (take 6): it is the old level's set piece, its spans running out across
    # the shaft on their cue (world(): S.bridge_lights), with its emitters hanging either side. Take 5's flat strip
    # read as plain floor and never appeared.
    # The shaft's walls, far off, dark, with climbing lines of light.
    for side in (-1, 1):
        G.side_solid(side, 13.5, 15.0, -40.0, 40.0, z0, z1, 'steel')
        for z in range(252, int(z1), 12):
            G.panel('blue', (side * 13.46, side * 13.5, -30.0, 30.0, z, z + .25))
    stands = [e for e in enemies('ribbon') + enemies('crossing') if e['kind'].startswith('balcony') and abs(e['x']) >= 1.0]
    # take 10 (the lift design): piers by side and by depth (stands within 4 m of each other share a pier); their lane
    # face at 2.9, so the men who run across the face stand on its floors; deep enough to hide each man's door
    groups = {}
    for side in (-1, 1):
        mine = sorted((e for e in stands if (e['x'] > 0) == (side > 0)), key=lambda e: e['z'])
        clusters = []
        for e in mine:
            if clusters and e['z'] - clusters[-1][-1]['z'] < 4.0:
                clusters[-1].append(e)
            else:
                clusters.append([e])
        for index, members in enumerate(clusters):
            name = f"pier {'L' if side < 0 else 'R'}{index + 1}"
            face = 2.9 if any(e.get('lift') for e in members) else 3.6
            # take 10: the niche (and its dark door) reaches back past each man's start: he runs out of it, not through it
            niche = max([1.4] + [abs(e['start'][0]) + .7 - face for e in members if e.get('lift')])
            a, b = groups[(name, side)] = pier(G, name, side, members, face=face, niche=niche)
            back = max([abs(e['start'][0]) + 1.4 for e in members] + [face + 3.5])
            G.side_solid(side, face + 3.4, back, -40.0, 14.0, a, b, 'steel')
            for e in members:       # take 6: the pier's face steps back under each man's feet (only his head showed)
                if abs(e['x']) - .05 > face:
                    G.carve((side * (face - .02), side * (abs(e['x']) - .05), e['y'] - .6, e['y'] + .01, e['z'] - 3.0, e['z'] + .8))
    # Pier pairs are joined by an arch at 5 m with a lit underside.
    for (name, side), (a, b) in groups.items():
        partner = next((v for (n, sd), v in groups.items() if sd > 0 and v[0] < b + 1.0 and a < v[1] + 1.0), None)
        if side < 0 and partner:
            c, d = partner
            mid = (max(a, c) + min(b, d)) / 2
            G.solid((-3.6, 3.6, 11.0, 12.0, mid - 1.0, mid + 1.0), 'steel')     # high: under it the balconies are seen
            G.panel('glow', (-3.6, 3.6, 10.95, 11.0, mid - 1.0, mid + 1.0))
    # A lit arch on the bridge where each shield man of the crossing comes out (spec 3.8).
    for e in enemies('crossing'):
        if e['arrival'] == 'guard' and e['beat'] == 1:
            zc = e['start'][1] + .6
            if not any(a - .5 < zc < b + .5 for a, b in groups.values()):
                for side in (-1, 1):
                    G.side_solid(side, 3.0, 3.6, 0, 11.0, zc - .4, zc + .4, 'steel')
                G.solid((-3.6, 3.6, 11.0, 11.7, zc - .4, zc + .4), 'steel')       # high (take 2): the 8 m men are seen under it
                G.panel('glow', (-3.0, 3.0, 10.96, 11.0, zc - .4, zc + .4))
                G.openings.append((f"arch {zc:.1f}", 'arch', 6.0, 4.5, 0, zc))
    # The island's pillar of light at mid-shaft, out to the left.
    G.shape('glow', (-10.5, 0.0, 318.0), (1.2, 70.0, 1.2))
    G.solid((-12.5, -8.5, -2.0, -.4, 315.0, 321.0), 'steel')
    # The wall the far gate is set in, above and below it.
    G.solid((-15.0, 15.0, L.GATE_TOP, 40.0, FAR_GATE - .6, FAR_GATE + 1.4), 'steel')
    G.solid((-15.0, 15.0, -40.0, -.6, FAR_GATE - .6, FAR_GATE + 1.4), 'steel')


# ---------------------------------------------------------------- 3.9 the gallery hall
def hall(G):
    z0, z1 = FAR_GATE + GATE_DEPTH / 2, CONTROL_GATE - GATE_DEPTH / 2
    for side in (-1, 1):
        G.side_solid(side, 4.5, 10.0, 0, 3.7, z0, z1, 'rock')                 # below the balcony
        G.side_solid(side, 5.2, 10.0, 3.7, 8.0, z0, z1, 'rock')               # above it the wall stands back
        G.side_solid(side, 3.4, 5.2, 3.7, 4.0, z0, CONTROL_GATE, 'steel')     # the balcony, lip at 3.4, no parapet
        G.panel('glow', (side * 5.17, side * 5.2, 6.6, 6.75, z0, z1))          # lit from behind
        G.panel('glow', (side * 3.38, side * 3.4, 3.7, 3.8, z0, z1))
    G.solid((-10.0, 10.0, 8.0, 8.6, z0, z1), 'steel')                          # the roof
    # take 10 (the lift design, Requiem_P2): a gallery across the hall at 4 m, its men out of doors at its ends
    gallery = [e for e in enemies('hall') if e.get('front', {}).get('gallery')]
    if gallery:
        ga, gb = min(e['z'] for e in gallery) - .7, max(e['z'] for e in gallery) + .8
        G.solid((-5.2, 5.2, 3.6, 4.0, ga, gb), 'steel')
        G.panel('glow', (-5.0, 5.0, 3.56, 3.6, ga + .2, ga + .35))
        G.panel('glow', (-5.0, 5.0, 3.56, 3.6, gb - .35, gb - .2))
    taken = []
    for e in enemies('hall'):
        side = 1 if e['x'] > 0 else -1
        label = f"{e['bar']}.{e['beat']}"
        if e.get('front'):
            taken.append((side, e['z']))
            if e.get('parted') and e['y'] == 4:
                # take 14: the outer man of a parted pair stands 1.2 m further out than the lip: the lip is cut back in
                # front of him (only short of his partner's stand), so more than his head shows over it
                G.carve((side * 3.39, side * (abs(e['x']) - .1), 3.6, 4.01, e['z'] - 6.0, e['parted']['z'] - .45))
            continue                      # take 9: halo_ringfall_fronts builds his door and his run along the balcony
        if e['kind'].startswith('doorway (1.75 m) under the balcony') or (e['arrival'] == 'run' and abs(e['x']) >= 3.0):
            G.bay(label, side, 4.5, 6.1, e['z'], front=1.6, back=.9, top=3.0, door_x=5.3, stand_x=e['x'], passage=2.5,
                  run_start=tuple(e['start']) if e['arrival'] == 'run' else None)
            taken.append((side, e['z']))
            if e.get('lift'):
                taken.append((side, e['start'][1]))       # take 10: no rhythm door across his run either
        elif e['kind'].startswith('cover') and e['arrival'] == 'pop':
            G.stander(e, mat='steel')
            taken.append((side, e['z']))
        elif e['y'] == 4:
            # take 6: the balcony's lip steps back under him (he stood 0.4 m behind it: only his head showed)
            G.carve((side * 3.39, side * (abs(e['x']) - .05), 3.6, 4.01, e['z'] - 2.6, e['z'] + .8))
            G.carve((side * 5.2, side * 5.8, 4.0, 6.3, e['z'] - .6, e['z'] + .6))
            G.end_door(side * 5.5, e['z'] + .6, y=4.0, wide=.6, tall=2.3)
            G.dark_door(5.8, e['z'], side, y=4.0, wide=1.2, tall=2.2)
            G.openings.append((label + ' balcony', 'balcony', 1.6, 0, e['x'], e['z']))
            taken.append((side, e['z']))
        elif e['arrival'] == 'run':
            # A punch runner out of a door of the other wall: an alcove, and a jamb on the player's side of him.
            sx, sz = e['start']
            ux, uz = e['x'] - sx, e['z'] - sz
            n = hypot(ux, uz)
            back = (sx - ux / n * 3.2, sz - uz / n * 3.2)
            G.runway(back, (sx, sz), width=1.4, height=2.4, back=.4)
            G.solid((side * 3.0, side * 4.5, 0, 3.0, sz - 1.5, sz - 1.0), 'rock')
            if abs(back[0]) + .6 >= 2.4:
                # take 14: not for the gatekeeper (135.94 s), who walks out of the control gate down the centre line:
                # his "side door" was a black slab 0.6 m left of the lane centre on the control-room walkway (RF050)
                G.dark_door(abs(back[0]) + .6, back[1], side, wide=1.2, tall=2.2)
            G.openings.append((label + ' side door', 'door', 1.4, 2.4, sx, sz))
            taken.append((side, sz))
        elif e['arrival'] == 'guard' and e['beat'] == 1 and e['bar'] > 85:
            pass
    # A door under the balcony every 8.28 m a side, where no man needs one: the gallery's rhythm.
    for side in (-1, 1):
        z = z0 + 4.14
        while z < z1 - 2.0:
            if all(abs(z - b) > 2.6 for s, b in taken if s == side) and not TK.in_pit(z, 1.0):
                G.carve((side * 4.5, side * 5.3, 0, 2.4, z - .7, z + .7))
                G.dark_door(5.3, z, side, wide=1.4, tall=2.4)
            z += 8.28
    # Four open arches at the horn's places: ribs under the roof, a lit soffit, legs against the walls.
    for e in enemies('hall'):
        if e['arrival'] == 'guard' and e['beat'] == 1:
            zc = e['start'][1]
            G.solid((-4.5, 4.5, 7.2, 8.0, zc - .5, zc + .5), 'steel')
            G.panel('glow', (-4.0, 4.0, 7.16, 7.2, zc - .5, zc + .5))
            for side in (-1, 1):
                G.side_solid(side, 4.25, 4.5, 0, 7.2, zc - .5, zc + .5, 'steel')     # take 6: slimmer: it hid the balcony men
            G.openings.append((f'arch {zc:.1f}', 'arch', 7.8, 7.2, 0, zc))
    # The wall the control room gate is set in, above it.
    G.solid((-10.0, 10.0, L.GATE_TOP, 14.0, CONTROL_GATE - .6, CONTROL_GATE + 1.4), 'steel')


# ---------------------------------------------------------------- 3.10 the control room
def control(G):
    z0, z1 = CONTROL_GATE + GATE_DEPTH / 2, EXIT_GATE - GATE_DEPTH / 2
    G.panel('steel', (-2.4, 2.4, -.2, 0.0, z0 - .8, z1 + .8))                   # the walkway (take 14: gunmetal, not FLAT_BONE)
    for side in (-1, 1):
        G.panel('glow', (side * 2.3, side * 2.45, 0, .08, z0 - .8, z1 + .8))   # its lit edges
        G.panel('amber', (side * 2.3, side * 2.45, -.9, -.2, z0 - .8, z1 + .8))
    centre = (z0 + z1) / 2
    # The sphere's wall, 12.5 m out: beyond the fog, not what the place is.
    for index in range(16):
        a = radians(index * 22.5)
        x, z = 12.5 * sin(a), centre + 12.5 * cos(a)
        if abs(x) < 11.0:
            continue
        G.shape('steel', (x, 4.0, z), (5.0, 22.0, .8), yaw=degrees(a) + 90)
    G.shape('gold', (0.0, -1.6, 430.6), (6.0, .4, 6.0))                         # the dais under the hologram
    G.solid((-2.4, 2.4, -.6, 0.0, z1 - .2, EXIT_GATE + 2.0), 'steel')          # take 10: the exit's threshold (its brute)
    G.solid((-15.0, 15.0, L.GATE_TOP, 20.0, EXIT_GATE - .6, EXIT_GATE + 1.4), 'steel')


# ---------------------------------------------------------------- 3.11-3.13 the snow, the pylon field, under the walker
def column(G, x, z, tall, wide=1.2, mat='steel', long=None):
    """A column with its light: gunkata/places' Geo.column."""
    G.column(x, z, tall, wide=wide, mat=mat, long=long)


def snowfield(G):
    z0, z1 = EXIT_GATE + GATE_DEPTH / 2, Z(149)
    G.panel('white', (-40.0, 40.0, -.05, -.005, z1, z1 + 75.0))                 # snow over the plating on the run
    # take 6: before the run the old level's snow ground lies along the lane (snow, a track of bare rock, ruts), the
    # ground beyond it the palette's land colour: two tones (halo_ringfall_look puts the props)
    for side in (-1, 1):
        # take 6 ("can't tell it's outside"): the continuous band of rock either side is broken into low drifts of
        # rock with gaps, so the far ridges and towers (halo_ringfall_look) stand clear above them
        for index, z in enumerate(range(int(z0), int(z1 + 70), 9)):
            if (index + (side > 0)) % 3 == 1:
                continue
            G.solid((side * (18.0 + index % 3), side * (21.5 + index % 2 * 1.5), 0, 1.2 + index % 3 * .5, z, z + 5.5), 'rock')
    for e in enemies('snow'):
        if e['arrival'] == 'rider':
            G.panel('steel', (e['x'] - .25, e['x'] + .25, 0, .02, e['z'] - 6, e['z'] + 14))
        elif e['kind'].startswith('cover'):
            G.door_block(e) if e['arrival'] == 'run' else G.stander(e)


def stands_field(G, place):
    """The column field of 3.12 and 3.13: a stump at each floor man's start, a standing pylon under each man up on
    one (flat top at 4 or 8 m), and stumps and pylons between, two to four in view, none inside x -1.9..+1.9."""
    used = []                                       # (x, z, radius) of everything built here
    runs = []
    for e in enemies(place):
        label = f"{e['bar']}.{e['beat']}"
        if e['y'] in (4, 8) and 'pylon' in e['anchor']:
            # take 6: an 8 m pylon stands half a metre behind its man, so he is at its front edge
            column(G, e['x'], e['z'] + (.5 if e['y'] == 8 else 0.0), e['y'], wide=1.4)
            used.append((e['x'], e['z'], 1.01))
            G.openings.append((label + f" pylon {e['y']} m", 'top', 1.4, 0, e['x'], e['z']))
        elif e['kind'].startswith('cover') or 'stump' in e['anchor']:
            if e['arrival'] == 'run' and e.get('peak_v2'):
                # take 2: the peak runs' men come out from beside a stump (seen half a second before they fire)
                sx, sz = e['start']
                dx, dz = e['x'] - sx, e['z'] - sz
                n = hypot(dx, dz)
                px, pz = -dz / n, dx / n
                if px * sx < 0:
                    px, pz = -px, -pz
                G.shape('steel', (sx + px * 1.05, .9, sz + pz * 1.05), (1.0, 1.8, 1.0), taper=(.85, .9))
                used.append((sx + px * 1.05, sz + pz * 1.05, .8))
            elif e['arrival'] == 'run' and SLICE_T.inside(e):
                pass                      # Halo slice T: his door block stood in a transplanted man's line of sight
            elif e['arrival'] == 'run':
                cx, cz = G.door_block(e)
                used.append((cx, cz, 1.4))
            elif e['arrival'] == 'pop':
                cx, cz = G.stander(e, tall=1.8 if '1.8' in e['kind'] else 1.6)
                used.append((cx, cz, .9))
        if e['arrival'] in ('run', 'guard'):
            runs.append((tuple(e['start']), (e['x'], e['z'])))
        runs.append(((0.0, e['appear'] * SPEED), (e['x'], e['z'] - .8)))        # his sight line
        if e['y'] == 0:
            used.append((e['x'], e['z'], 1.0))
    used += FR.footprints(DATA['enemies'], place)
    return used, runs


def pylon_fields(G):
    z0, z1 = Z(117), Z(149)
    used, runs = [], []
    for place in ('snow', 'pylons', 'under'):
        u, r = stands_field(G, place)
        used += u
        runs += r
    # The two towers (C6): the first drop's piers out in the snow, ledges at 0, 4, 8 m with dark doors.
    towers = [e for e in enemies('under') if e['kind'].startswith('ledge of a standing tower')]
    spans = []
    for side in (-1, 1):
        mine = [e for e in towers if (e['x'] > 0) == (side > 0)]
        niche = max([1.4] + [abs(e['start'][0]) + .7 - 3.6 for e in mine if e.get('lift') and e['arrival'] == 'run'])
        a, b = pier(G, 'tower', side, mine, top=14.0, base=0.0, mat='steel', niche=niche)
        back = max([abs(e['start'][0]) + 1.4 for e in mine if e.get('lift')] + [7.1])
        G.side_solid(side, 7.0, back, 0.0, 14.0, a, b, 'steel')           # take 10: deep enough to hide the floor doors
        spans.append((a, b))
        used.append((side * 5.3, (a + b) / 2, 4.0))
        used.append((side * 5.3, a - 2.0, 2.0))
    a = min(s[0] for s in spans) - 1.5
    G.solid((-7.1, 7.1, 11.0, 12.0, a + 1.5, a + 3.0), 'steel')                # the arch between them, over the 8 m ledges
    G.panel('glow', (-3.6, 3.6, 10.95, 11.0, a + 1.5, a + 3.0))
    G.openings.append((f'tower arch {a + 2.2:.1f}', 'arch', 7.2, 5.0, 0, a + 2.2))
    # The rubble with a gap in it for the horn's three of 144.
    for side in (-1, 1):
        G.solid((side * 1.3, side * 2.3, 0, 1.0, 601.5, 603.5), 'rock')
    # Milestone 2: rows and clusters with a rhythm (halo_ringfall_dress.field), not scatter.
    from . import halo_ringfall_dress as D
    D.field(G, None, used, runs, _clear_of)


# ---------------------------------------------------------------- 3.14 the run
def run(G):
    z0, z1 = Z(149), Z(165) + 8
    G.panel('steel', (-3.0, 3.0, -.04, .0, z0, z1))                             # the causeway of plates
    for z in range(int(z0), int(z1), 3):
        G.panel('black', (-3.0, 3.0, .0, .01, z, z + .06))
    used, runs = [], []
    for e in enemies('run'):
        label = f"{e['bar']}.{e['beat']}"
        if e['kind'].startswith('slab top 4 m'):
            side = 1 if e['x'] > 0 else -1
            if not e.get('front'):                  # take 10: a lift runner has his own plate (it stood in a rider's view)
                G.top(e['x'] + side * .3, e['y'], e['z'], size=1.3, mat='steel')
            if e.get('front'):
                pass                                # take 10: his plate is built with his door (halo_ringfall_fronts)
            elif not any(r['arrival'] == 'rider' and abs(r['z'] - e['z']) < 12 for r in enemies('run')):
                G.shape('steel', (side * 5.6, 2.4, e['z'] + .4), (.4, 5.2, 3.2), yaw=0, taper=(1, .7))
            elif abs(e['x']) > 6.0:
                # take 5: the man moved out past the rider (154.1, x 7.5) stood on a bare pad: his plate goes out
                # with him, beyond the rider's track
                G.shape('steel', (side * (abs(e['x']) + .3), 2.4, e['z'] + .4), (.4, 5.2, 3.2), yaw=0, taper=(1, .7))
            used.append((e['x'], e['z'], 1.4))
            G.openings.append((label + ' plate top', 'top', 1.5, 0, e['x'], e['z']))
        elif e['kind'].startswith('slab edge'):
            side = 1 if e['x'] > 0 else -1
            G.solid((side * 5.2, side * 8.0, 0, .6, e['z'] - 1.3, e['z'] + 1.3), 'steel')
            used.append((e['x'], e['z'], 1.0))
        elif e['kind'].startswith('cover'):
            cx, cz = G.stander(e, tall=1.6) if e['arrival'] == 'pop' else G.door_block(e)
            used.append((cx, cz, .9))
        elif e['arrival'] == 'guard' and e['beat'] == 1:
            zc = e['start'][1] + 1.0
            for side in (-1, 1):
                G.shape('steel', (side * 2.3, 1.2, zc), (.3, 2.6, 2.4), yaw=side * 18, taper=(1, .6))
            G.panel('glow', (-1.2, 1.2, .0, .02, zc - .6, zc + .6))
        if e['arrival'] in ('run', 'guard', 'rider'):
            runs.append((tuple(e['start']), (e['x'], e['z'])))
        if e['y'] == 0:
            used.append((e['x'], e['z'], 1.0))
    used += FR.footprints(DATA['enemies'], 'run')
    from . import halo_ringfall_dress as D
    D.run_plates(G, None, used, runs, _clear_of)


def paths(G):
    """C3: every runner's straight run, start to stand, is carved out of whatever solid it crosses."""
    for e in enemies():
        if e['y'] > 0:
            continue                      # take 9: a ledge runner's passage is carved at his floor (halo_ringfall_fronts)
        if e['arrival'] in ('run', 'guard') and tuple(e['start']) != (e['x'], e['z']):
            G.runway(tuple(e['start']), (e['x'], e['z']), width=1.1, height=2.3, back=.4)


def plate_drop(world, name, at, side, ahead=13.0):
    """C10: a plate of the ring's plating beside the causeway tilts and drops away on the kick; nobody on it. It
    rests in place until its cue, and is back in place once the player is well past it (a replay starts with it)."""
    p = world.p
    root = Node(name)
    fall = root.child(name + 'Fall')
    tilt = fall.child(name + 'Tilt', at=(side * 6.5, 0, ahead))
    tilt.shape(p.steel).box((side * 1.0, -.15, 0), (4.0, .3, 4.0))
    tilt.shape(p.glow).box((side * -.95, -.05, 0), (.1, .12, 4.0))
    z = at * SPEED + ahead
    gone = (z + 8.0) / SPEED
    tilt.tween(name + 'Drops', [('R', (0, 0, 0), (0, 0, -side * 35), .45), ('W', max(.05, gone - at - .45)), ('R', (0, 0, -side * 35), (0, 0, 0), .01)])
    fall.tween(name + 'Drops', [('W', .25), ('T', (0, 0, 0), (0, -26, 0), 1.6), ('W', max(.05, gone - at - 1.85)), ('T', (0, -26, 0), (0, 0, 0), .01)])
    world.stage(root, name + 'Drops', at, 0, at * SPEED, wake=3.0, until=gone + 1.0)


def fly_over(world, name, at, a, b, seconds):
    """The invaders' dropship (the carrier model) crossing the sky from a to b, relative to where the player is at
    `at`; outdoors only."""
    root = Node(name)
    craft = root.child(name + 'Fly', at=AWAY)
    C.carrier(craft, world.p)
    S.legs(S.fly(craft, name + 'Goes', [a, b], [seconds])) if hasattr(S, 'legs') else S.fly(craft, name + 'Goes', [a, b], [seconds])
    world.stage(root, name + 'Goes', at, 0, at * SPEED, wake=1.5, until=at + seconds + 1)


# ---------------------------------------------------------------- the ground, the palette, the walker, the build
def ground(duration, voids, cut=()):
    """The .pw_geo: a floor collider everywhere, and a visible ground that drops away over the shaft and the
    control room's void (halo_places.ground, with more than one void)."""
    from ..export import VERSION
    from ..terrain import SLICE, _face, _mesh

    last = int((duration * SPEED + 60) // SLICE) + 1
    slices, chunks = [], []
    for index in range(-1, last + 1):
        z = index * SLICE
        mesh = _mesh(index)
        for near in (z, z + SLICE / 2):
            far = near + SLICE / 2
            mid = (near + far) / 2
            y = -46.0 if any(a < mid < b for a, b in voids) else -.06
            _face(mesh, ((-48, y, near), (-48, y, far), (48, y, far), (48, y, near)), (0, 0, z))
        slices.append(mesh)
        for cy in range(-3, 3):
            for cx in range(-3, 3):
                chunk = _mesh(f'{cx},{cy},{index}')
                if cy == 0 and cx in (-1, 0) and not any(a < z + SLICE / 2 < b for a, b in TK.all_voids()):
                    # release, item 5 ("can't shoot through the floor ... it stops at floor level"): this collider
                    # floor is what the game's shots hit. It was left out only for a chunk whose middle lay in a void,
                    # so the pit (z 379-390) kept it at y 0 all over: Halo's own build cuts it out exactly over the
                    # pit (`cut`); the other levels that build their ground here pass no cut and are unchanged
                    low, high = (-6, 0) if cx == -1 else (0, 6)
                    for a, b in _floor_spans(z, z + SLICE, cut):
                        _face(chunk, ((low, 0, a), (low, 0, b), (high, 0, b), (high, 0, a)), (cx * SLICE, cy * SLICE, z))
                chunks.append(chunk)
    return {'version': VERSION, 'chunkData': chunks, 'chunkSlices': slices}


def _floor_spans(z0, z1, voids):
    """The parts of [z0, z1) outside every void (a, b)."""
    spans = [(z0, z1)]
    for a, b in voids:
        spans = [piece for lo, hi in spans for piece in ((lo, min(hi, a)), (max(lo, b), hi)) if piece[1] - piece[0] > 1e-6]
    return spans


def family():
    from ..lighting import Family, Look
    from .halo import BOARDED
    storm1 = (Look('F2F6FF', 'B8F6FF', 'FFFFFF'), Look('7A2FB8', '3A1B7A', 'FF9CF2'), Look('2FD0FF', '1B6A9A', 'FFFFFF'),
              Look('FFFFFF', 'CFE2FF', 'FFFFFF'), Look('3F3FD8', '1B1B6A', 'B8F6FF'))
    storm2 = (Look('FFFFFF', 'FFD0E8', 'FFFFFF'), Look('9CFF8A', '3A6A2F', 'FFFFFF'), Look('A82F6E', '5A1B3A', 'FFE08A'),
              Look('FFFFFF', 'E8C8FF', 'FFFFFF'), Look('5F2F9A', '2A1B4A', '9CFF8A'))
    # release, item 1: the main colour (what the land and the ground take) of the first three acts is a dark, saturated
    # brown (under 0.45 brightness even on the bright cues); the shore's grass is a green turf (halo_release.grass)
    acts = [(0.0, Look('5A3A1E', '78B070', 'FFD890')),            # the shore: brown rock, green turf and haze (was 3F9A4A)
            (27.66, Look('5E3C1C', '6A4626', 'FFE9A8')),          # the pass: brown rock (was 8A5A2B, haze A8743A)
            (38.70, Look('5C3426', '6A3A44', 'FFC8E8')),          # under the spans: brown turning magenta (was 8A4A3A, A85A6A)
            (49.73, Look('5E2F8C', '8A3F92', 'F29CFF')),          # the landing zone: purple, magenta
            (60.77, Look('4F3A9E', '7A52B8', 'E8F0FF')),          # the avenue: purple, the door white
            (71.80, Look('4C5E78', '27364F', 'DDF2FF')),          # the corridor: steel blue
            (82.84, Look('2B3F8A', '16224F', '7FE8FF'))]          # the bridge of light: indigo, cyan
    acts += [(round(93.87 + .55 * i, 2), look) for i, look in enumerate(storm1)]
    acts += [(96.63, Look('2F5FB8', '1B3A7A', '1FA0CC')),         # the crossing: electric blue (take 14: glow saturated, not B8F6FF)
             (104.90, Look('2F7FB0', '1B4F7A', '2A8FCC')),        # the island (take 14: glow saturated, not white)
             (115.94, Look('3F6A68', '21403F', '2FCC9A')),        # the hall: cold green (take 14: glow saturated, not C4FFEC)
             (138.01, Look('5C4B2C', '3A2F1B', 'FFC850')),        # the control room: gold
             (149.04, Look('6B3F92', 'B8643C', 'FFB866')),        # the snow: violet snow, orange sky
             (160.08, Look('5F3F9A', 'A85A4A', '9CFF8A'))]        # the pylon field: violet, green beam
    acts += [(round(182.15 + .55 * i, 2), look) for i, look in enumerate(storm2)]
    acts += [(184.90, Look('6A2F6E', '8A3A4A', '9CFF8A')),        # under the walker: blood violet
             (198.70, Look('7C3A5E', 'D2562C', 'FFE08A')),        # the sky burns
             (204.21, Look('8A3A2E', 'E0622A', 'FFE08A')),        # the run: burning red-orange
             (216.63, Look('6A3A3A', 'B8643C', 'FFE08A')),        # the fade
             (round(BOARDED - .5, 2), Look('000000', '000000', '000000'))]
    return Family(acts=tuple(acts), accent=Look('9DBFE8', 'CFE2FF', 'FFFFFF'), enemy='000000', peak=93.87,
                  hits=(27.66, 157.32, 182.15))


def walker_path():
    """The walker: in from the right on the roll, keeping pace with its near legs about 8 m to the right, turning in
    at 131.3 to stand astride the lane, its body over z 552-572; the player passes under it and leaves it behind."""
    pace = 20.0                                      # its middle (take 2: further out, off the pylon men's line)
    return [
        (T(109), (24.0, Z(109) + 30.0), -28),       # take 6: in frame from the snow's first bars (was x 34, 21 m on)
        (T(115) - 1.4, (pace, (T(115) - 1.4) * SPEED + 12.0), 0),
        (T(117), (pace, Z(117) + 10.0), 0),
        (T(129), (pace, Z(129) + 10.0), 0),
        (T(131, 3) - 1.4, (6.0, 559.0), 0),
        (T(131, 3), (0.0, 562.0), 0),
        (T(141), (0.0, 562.0), 0),
        (T(141) + 14.0, (0.0, 568.0), 0),
    ]


def _grey_gate(p, *args, **kw):
    """take 14: the facility's gates (halo_places.gate) with gunmetal leaves, not white ones (white in the headset)."""
    from .halo_ringfall_dress import _repaint
    return _repaint(p, {'white': p.steel, 'pale': p.blue}, L.gate, p, *args, **kw)


def world(chart, modkit):
    p = Palette(modkit)
    w = L.World(p, chart)
    G = Geo()
    shore(G)
    pass_and_spans(G)
    landing(G)
    avenue(G)
    corridor(G)
    shaft(G)
    hall(G)
    control(G)
    snowfield(G)
    pylon_fields(G)
    run(G)
    REL.dress(G, CONTROL_GATE, EXIT_GATE, GATE_DEPTH)          # release, item 6: the hologram chamber's floor
    REL.grass(G, Z(21))                                        # release, item 1: the shore's turf over its brown ground
    from . import halo_ringfall_dress as D
    D.shore(G, w)
    D.canyon(G, w)
    D.builders(G, w)
    from . import halo_ringfall_look as LOOK
    LOOK.dress(G, w)
    FR.build(G, DATA['enemies'])
    if SLICE_T.ON:
        SLICE_T.build(G)
    TK.build(G, DATA['enemies'])
    paths(G)
    w.box_count = G.models(w)
    w.geo = G
    # -- set pieces (spec 3.1-3.14), at their times
    S.lifeboat_fall(w, 0, T(3), -1)
    S.cruiser_pass(w, T(9), T(18))
    fly_over(w, 'RFDropshipCross', T(18), (-60.0, 22.0, 14.0), (70.0, 30.0, 26.0), 3.4)       # toward the cliffs
    # take 9: the two strafing flyers crossed the cave's roof and walls (headset): removed; the high dropship crossings stay
    fly_over(w, 'RFDropshipSlot', T(29), (0.0, 15.0, -24.0), (0.0, 19.0, 70.0), 3.6)           # down the slot
    lz = [e for e in enemies('lz') if e['arrival'] == 'drop']
    low, S.CARRIER_Y = S.CARRIER_Y, 6.5                # the spec's hull height (its drops no longer touch the prongs)
    S.carrier_drop(w, 1, [(e['appear'], e['x'], e['z']) for e in lz], x=0.0, z=169.0, first=49.405, hold_until=T(43))   # first: the beat the 49.73 guard stood on, not a man of the drop
    S.CARRIER_Y = low
    S.car_pass(w, 'RFCar', T(44), -1)
    # take 13: the three gates a brute comes out of open earlier (halo_ringfall_take12.GATES): fully open 0.5 s and more
    # before he reaches the leaves (the owner on take 12: "brutes running clipping through a door that hadn't opened")
    cue, slit = TK.gate('great', T(50, 3), T(52) - T(50, 3) - .9)
    w.stage(L.gate(p, 'RFGreatDoor', 'RFGreatDoorParts', opens=.9, half=2.4, wall=13.0, slit=slit),
            'RFGreatDoorParts', cue, 0, GREAT_DOOR, wake=9.0, until=T(53) + 8)
    for bar, beat, plane in BULKHEADS:
        bulkhead_leaves(w, bar, beat, plane)
    # take 6: the bridge of light appears: its first spans run out across the shaft ahead of the player, a beat before
    # he steps onto it; the rest are there beyond them. Its emitters hang under its edges every 8 m.
    S.bridge_lights(w, {'ledge': 248.0, 'far_door': FAR_GATE}, T(60, 2))
    emitter = w.model('RingBridgeEmitter', L._bridge_emitter)
    for z in range(252, int(FAR_GATE) - 2, 8):
        w.put(emitter, 0, z)
    S.shaft_wake(w, 'RFShaftWake', T(69))
    cue, slit = TK.gate('far', T(82, 3) - SLICE_T.gate_lead('far'), T(84, 3) - T(82, 3) - .9)
    w.stage(_grey_gate(p, 'RFFarGate', 'RFFarGateParts', opens=.9, half=SLICE_T.gate_half('far', 2.4), wall=13.5, slit=slit),
            'RFFarGateParts', cue, 0, FAR_GATE, wake=9.0, until=T(86) + 8)
    cue, slit = TK.gate('control', T(98, 3) - SLICE_T.gate_lead('control'), T(100, 3) - T(98, 3) - .9)
    w.stage(_grey_gate(p, 'RFControlGate', 'RFControlGateParts', opens=.9, half=SLICE_T.gate_half('control', 2.4), wall=10.0, slit=slit),
            'RFControlGateParts', cue, 0, CONTROL_GATE, wake=9.0, until=T(102) + 8)
    D.hologram(w, T(101), T(105), 430.6, T(109))
    w.stage(_grey_gate(p, 'RFExitGate', 'RFExitGateParts', opens=.9, half=2.4, wall=13.0, slit=T(107) - T(106) - .9),
            'RFExitGateParts', T(106), 0, EXIT_GATE, wake=9.0, until=T(110) + 8)
    path = walker_path()
    S.walker(w, chart, path, hatch=T(132, 3))
    S.car_pass(w, 'RFCarLast', T(154), 1, lane=10.0, snow=True)        # outside the riders' track
    for index, bar in enumerate((149, 153, 157)):
        plate_drop(w, f'RFPlate{index}', T(bar), (1, -1, 1)[index])
    # The ring was cut at the owner's decision (take 4): it could not be made to read as a ring from the lane.
    F.glassing(w, 'RFCapital', T(143), chart.duration, (T(145), T(149), T(153), T(161)))
    from .halo import HOLD
    F.evacuation(w, T(157), HOLD, chart.duration)
    if not PLACES_ONLY:
        D.shells(w, chart, path)
    return w


def build(duration, modkit=False):
    """(chart, phases, stage): the places with no chart (C11): no enemy, no obstacle, no shell."""
    from ..chartkit import Chart
    from ..cinematic import Stage
    from ..lighting import family_phases, stage_colours
    if PLACES_ONLY:
        chart = Chart(BPM, OFFSET, duration)
        chart.lances, chart.beams, chart.belly = [], [], []
    else:
        from . import halo_ringfall_dress as D
        chart = D.chart(duration, DATA)
    fam = family()
    phases = family_phases(fam, duration)
    colors, lighting = stage_colours(fam, phases)
    w = world(chart, modkit)
    stage = Stage(colors=colors, art=w.art(), events=tuple(sorted(w.events)), lighting=lighting, enemy_color=fam.enemy,
                  geometry=ground(duration, ((248.5, FAR_GATE), (CONTROL_GATE + .8, EXIT_GATE - .8)) + tuple(TK.all_voids()),
                                  cut=tuple(TK.all_voids())),
                  obstacle_set='Hidden' if modkit else 'Rocks')
    return chart, phases, stage
