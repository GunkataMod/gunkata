"""Halo Theme - Ring Assault, the release (2026-12-09 headset run of "A, as approved": "very good ... if you fix the
problems that I listed ... that one is ready to publish"). Exactly his list, nothing else:

  2  the two-hit on the left after the drop (57.66) had a rider right behind him: he stands nearer the lane middle,
     the rider's line (fixed by the avenue's bases) now beside him, not behind;
  3  men stacked on one spot or one sight line (63.87 left, the owner's pair, and the others like it): each moved
     along his own run, or his landing mark moved, to stand clear;
  4  the horn answers: every guard is hittable ON the horn's measured attack (see HORN below);
  5  the pit's men stay below the track (the owner: "I do love them down there"); what stopped his shots at floor
     level was the level's own floor collider over the pit (halo_ringfall.ground). GUNKATA_HALO_PIT=raised builds
     the fallback in which they stand on the pit's far rim at floor level, same due times;
  7  the walker field's first trio on the right is three one-hit men (the elite became a grunt);
  8  the first dropship's second set on the right: the runner out of the case stack no longer stands among them;
  6  the hologram chamber has a floor left and right of the walkway (dress);
  1, 9  colours (halo_ringfall._skin and family; halo_ringfall_dress._amber_core).
Due times are unchanged except the horn answers (item 4)."""
import os

PIT_MODE = os.environ.get('GUNKATA_HALO_PIT', 'below')        # 'raised': the fallback build of item 5

BPM, OFFSET = 174, 0.077
BEAT = 60.0 / BPM
SPEED = 3.0

# ---------------------------------------------------------------- item 4: the horn, measured
# The attacks were measured on the recording's separated "other" layer (htdemucs_6s), in the horn's own pitch bands
# (G#1/G#2 for its first notes, A#1/A#2 for the held last note: the note change at the third hit is the clearest
# event in every statement), as the steepest 40 ms rise of the band's energy, and read against the averaged
# spectrogram of the eight triple statements (local-scenes/release3/final/HALO_FIXES.md has the table and method).
# Offsets are seconds from the old pin (the bar's beat 1 for a lone womp and a triple's first hit).
#   lone womp: measured attack per statement
#   triple: hit 1 measured per statement; hit 2 (a soft re-entry of the G#, spread 0.39-0.59 s over the statements
#   and the two measures) at the pooled median, +0.489 s (beat 2.42; it was pinned on 2.5); hit 3 at the A#'s attack,
#   measured per statement, about +0.70 s (beat 3.0: it was pinned on 4.25, 0.42 s late, the owner's "especially the
#   last hit")
LONE = {93.87: -.013, 104.905: -.063, 115.939: -.041, 126.974: -.006,
        182.146: -.045, 193.18: -.041, 204.215: -.017, 215.249: -.013}
TRIPLE = {98.008: (-.014, .489, .668), 109.043: (-.020, .489, .715), 120.077: (-.015, .489, .696),
          131.111: (-.017, .489, .700), 186.284: (-.014, .489, .695), 197.318: (-.018, .489, .693),
          208.353: (-.061, .489, .725), 219.387: (-.069, .489, .703)}
PIN_STEPS = (0.0, 1.5 * BEAT, 3.25 * BEAT)          # the old pins: beats 1, 2.5 and 4.25 of the bar
# A guard ends his run 1.0 m in front of the player on his cue and stands; the player's fist reaches him at about
# 0.9 m, 0.033 s later (the player moves at 3 m/s). His cue is put that much before the attack.
REACH_LAG = (1.0 - 0.9) / SPEED
# ... except where that would bring the guard within a second of the three shooters before him (chartkit's crowding
# rule): his cue on the attack itself, hittable 0.033 s after it (inside the 40 ms asked for)
ON_THE_ATTACK = (186.284,)


def horn_onsets():
    """[(old pin, measured attack, 'lone' or 'triple N')] for every horn statement."""
    out = [(t, round(t + d, 3), 'lone') for t, d in LONE.items()]
    for t, offs in TRIPLE.items():
        for step, (pin, d) in enumerate(zip(PIN_STEPS, offs)):
            out.append((round(t + pin, 3), round(t + d, 3), f'triple {step + 1}'))
    return sorted(out)


# The owner on the measured re-pin (headset, 2026-12-09 late): "now the two are way too early and stacked". Then, on
# click clips of approved A's triple: "the second two clicks are early. They needed to be like a quarter second
# later ... especially the last one". The triple's second and third answers are approved A's chart times (beats 2.5
# and 4.25) moved LATER: option 3 (default) a quarter second each; GUNKATA_HALO_HORN=4: hit 2 a quarter, hit 3 three
# eighths. Hit 1 and the lone womps stay on the measured attack.
TRIPLE_LATER = {'3': (0.25, 0.25), '4': (0.25, 0.375)}[os.environ.get('GUNKATA_HALO_HORN', '3')]


def triple_times():
    """{approved A's chart time: the release's chart time} for every triple's second and third answer."""
    out = {}
    for t in TRIPLE:
        for pin, later in zip(PIN_STEPS[1:], TRIPLE_LATER):
            out[round(t + pin, 3)] = round(t + pin + later, 3)
    return out


def one_swing_pairs():
    """No guard pair of the release is one swing any more (the triple's answers are separate punches again)."""
    return []


def _retime(e, t_new):
    dt = t_new - e['t']
    e['release'] = {'t': e['t'], 'beat': e['beat'], 'z': e['z']}
    e['t'] = round(t_new, 3)
    e['beat'] = 1 + (t_new - OFFSET) / BEAT - (e['bar'] - 1) * 4
    e['z'] = round(e['z'] + SPEED * dt, 3)                   # still 1.0 m in front of the player on his cue
    e['start'] = [e['start'][0], round(e['start'][1] + SPEED * dt, 3)]
    if e.get('appear') is not None:
        e['appear'] = round(e['appear'] + dt, 3)


def _find(enemies, t, x=None, what=None, tol=.012, z=None):
    hits = [e for e in enemies if abs(e['t'] - t) < tol and (x is None or abs(e['x'] - x) < .05)
            and (what is None or e['what'] == what) and (z is None or abs(e['z'] - z) < .05)]
    if len(hits) != 1:
        raise ValueError(f'halo_release: expected one row at {t} x {x} {what}, found {len(hits)}')
    return hits[0]


def _shift(e, dx=0.0, dz=0.0, why=''):
    """Move a man's stand and his whole run (the stock run is of a fixed length) by (dx, dz)."""
    e.setdefault('release', {}).update(x=e['x'], z=e['z'], start=list(e['start']), why=why)
    e['x'] = round(e['x'] + dx, 3)
    e['z'] = round(e['z'] + dz, 3)
    e['start'] = [round(e['start'][0] + dx, 3), round(e['start'][1] + dz, 3)]


# (t, x, what, dx, dz, why): item 2 (the rider), item 3 (stacks) and item 8 (the dropship's second set)
MOVES = [
    (57.663, -2.0, 'elite', 1.4, 0.0, "item 2: the rider's line (x -2.9) ran straight behind him; he stands at x -0.6, "
                                      "the rider beside him"),
    (50.249, -4.0, 'grunt', 1.0, 0.0, 'item 3: the dropship row of three on the left, 1.5 m apart, read as a stack'),
    (50.249, -2.5, 'grunt', 1.0, 0.0, 'item 3: (the row spread to 2.5 m and 1.5 m sideways)'),
    (53.698, -4.0, 'grunt', 1.0, 0.0, 'item 3: the second row on the left, the same'),
    (53.698, -2.5, 'grunt', 1.0, 0.0, 'item 3: (the same)'),
    (63.87, -3.0, 'grunt', 1.212, -0.7, "item 3, the owner's pair: 0.64 m from the man beside him; 1.4 m further "
                                        "along his own run"),
    (61.111, 3.0, 'grunt', -1.0, 0.0, 'item 3: 1.1 m from the man due with him on the same side; 1 m further in'),
    (183.525, -1.6, 'grunt', 1.6, 0.0, "item 3: the walker's belly drop, 0.4 m beside the man behind him; into the "
                                       "lane in front of the player"),
    (188.87, 3.0, 'grunt', 0.0, -1.5, 'item 3: the hull pair on the right 0.6 m apart, one behind the other; he '
                                     'stands 1.5 m nearer (inward, he stood behind the lance of 189.4)'),
    (52.146, 2.0, 'grunt', 0.0, -3.0, "item 8: he ran in among the second set's landing marks (four, not three); he "
                                      "stands 3 m nearer, 3.4 m from them"),
]


def apply(data):
    enemies = data['enemies']
    # item 4: the horn answers
    moved = triple_times()
    for pin, onset, what in horn_onsets():
        e = _find(enemies, pin, what='jackal')
        if what in ('triple 2', 'triple 3'):
            _retime(e, moved[min(moved, key=lambda k: abs(k - pin))])     # approved A's time, then later (his ear)
        else:
            _retime(e, onset - (0.0 if pin in ON_THE_ATTACK else REACH_LAG))
    # items 2, 3, 8
    for t, x, what, dx, dz, why in MOVES:
        t, z = t if isinstance(t, tuple) else (t, None)
        _shift(_find(enemies, t, x, what, z=z), dx, dz, why)
    # item 7: the walker field's first trio on the right: the elite was too much in the second they are in view
    e = _find(enemies, 161.111, 3.5, 'elite')
    e['release'] = {'what': 'elite', 'why': 'item 7: three one-hit men'}
    e['what'], e['tier'] = 'grunt', 1
    # item 5, the fallback: the pit's men at floor level on the pit's far rim (the hall's floor beyond it)
    if PIT_MODE == 'raised':
        from .halo_ringfall_take12 import PIT
        for e in enemies:
            if (e.get('front') or {}).get('type') == 'pit':
                e['release'] = {'y': e['y'], 'z': e['z'], 'start': list(e['start'])}
                e['y'] = 0
                e['z'] = round(PIT[1] + 1.2, 2)
                e['start'] = [e['x'], round(e['z'] + 5.0, 2)]
                e['kind'] = "the pit's far rim at floor level (fallback: men below the floor could not be shot)"
                e['front'] = {'type': 'rim'}
    enemies.sort(key=lambda e: (e['bar'], e['beat']))


# ---------------------------------------------------------------- item 6: the hologram chamber's floor
def dress(G, control_gate, exit_gate, gate_depth):
    """A lower floor left and right of the walkway (it dropped into a void: "it just drops off ... it creates a
    cavern"), 1.8 m down, from the walkway's edge to the sphere's wall, with a lit edge along it, and a railing
    along both sides of the walkway."""
    z0, z1 = control_gate + gate_depth / 2 - .8, exit_gate - gate_depth / 2 + .8
    for side in (-1, 1):
        G.side_solid(side, 2.45, 12.8, -2.2, -1.8, z0, z1, 'steel')
        G.panel('glow', (side * 2.5, side * 2.62, -1.8, -1.76, z0, z1))              # the floor's lit inner edge
        G.panel('amber', (side * 6.0, side * 6.1, -1.8, -1.79, z0, z1))              # a line of lamps down it
        G.panel('steel', (side * 2.42, side * 2.48, .95, 1.02, z0, z1))              # the railing's top rail
        z = z0 + .5
        while z < z1:
            G.panel('steel', (side * 2.42, side * 2.48, 0.0, .95, z - .04, z + .04))  # its posts
            z += 2.0


def grass(G, z1):
    """item 1: the shore's ground stays green (the owner: "it is all green, it looks a lot like I'm on the Halo Ring")
    now that its main colour, which the ground takes, is the rocks' brown: a dark green turf over it."""
    G.panel('green', (-48.0, 48.0, 0.0, .012, -20.0, z1))
