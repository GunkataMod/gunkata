"""Name the figures a chart is made of, bar by bar, and measure how varied it is.

    python3 tools/chart_patterns.py "local-scenes/Song - World.zip"           # one built level
    python3 tools/chart_patterns.py --track saga                              # a registered level, from its code
    python3 tools/chart_patterns.py --track saga --reference                  # beside the built-in spread
    python3 tools/chart_patterns.py --compare --track derezzed genesis halo   # how alike levels are
    python3 tools/chart_patterns.py CHART.json --features FEATURES.json      # a decoded built-in chart

The same tokeniser reads a built level ZIP, a registered level (its `Chart`, built from the code
with no audio), and a decoded built-in chart (JSON with a `beats` list, as made from the player's
own game; none is in this repository). Every enemy and obstacle becomes an event on the beat grid,
and the events become what the body does: shots (with aim direction), strikes (with the hand),
leans (with the side) and squats. Figures are found in that stream (docs/patterns.md has the list
and what each is for), each bar is labelled with the figures in it, and the chart gets an identity
signature and variety figures. `--reference` prints each figure beside the 10th percentile,
median and 90th percentile of the built-in Hard charts, kept as aggregates in
`tools/official_study/pattern_reference.json` (no chart content).

Times are the beat the charter attached to the music: a built-in pop-in's appearance (it is put
on the beat), and for this project's charts the beat the token was written on (chartkit shows a
pop-in a beat or two early, so the ZIP's row is moved back by that lead).
"""
import argparse
from collections import Counter, defaultdict
import json
from math import atan2, ceil, degrees, log, sqrt
from pathlib import Path
import sys
import zipfile

REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
RANGE_LETTER = {'Near': 'N', 'Middle': '', 'Far': 'F'}
KIND_LETTER = {'Normal': 'n', 'Tough': 't', 'ChuckNorris': 'c', 'Shield': 's', 'FlyingBomb': 'b',
               'Mounted Enemy': 'm', 'Normal Turret': 'u', 'Minigun Turret': 'g', 'Boss': 'c', 'Trap Enemy': 'n'}
HITS = {'n': 1, 't': 2, 'c': 4, 'b': 1, 'm': 1, 'u': 1, 'g': 3, 's': 1}
PILLAR_CODE = {'Left': 'L', 'Right': 'R', 'Center': 'C', 'FarLeft': 'FL', 'FarRight': 'FR',
               'EvenMoreLeft': 'EL', 'EvenMoreRight': 'ER'}
PILLAR_X = {'L': -.375, 'R': .375, 'C': 0.0, 'FL': -.6, 'FR': .6, 'EL': -.7, 'ER': .7}
REFERENCE = Path(__file__).resolve().parent / 'official_study' / 'pattern_reference.json'
EYE = 1.6


def sequence_family(name):
    """A sequence's broad behaviour: how the enemy enters and when it can be shot."""
    if name.startswith('BeatSpawn') or name.startswith('ONBEAT'):
        return 'popin'
    if 'RobotLand' in name:
        return 'drop'
    if 'Gallop' in name or 'Canter' in name or 'Horse' in name:
        return 'rider'
    if 'Shield' in name:
        return 'guard'
    if 'Flying' in name:
        return 'flyer'
    if name.startswith(('Stationary', 'JustShoot', 'JustWait', '_Crouch', '_Standing', 'Dance', 'Scared')):
        return 'stand'
    if 'Strafe' in name or 'Zig' in name or 'FWD_RGHT' in name:
        return 'strafe'
    if 'Walk' in name or 'Crawl' in name:
        return 'walk'
    return 'runner'


# The nearest short name of gunkata/chartkit.py's SEQUENCES for a stock sequence, so that a
# built-in passage can be written out in phrase notation and pasted.
def short_sequence(name, kind):
    exact = {'__DefaultEnemySequence': 'def', '__DefaultEnemySequence_EarlyFire': 'early',
             '__DefaultEnemySequence_NoFire': 'nofire', 'BeatSpawn_Stationary': 'bs',
             'BeatSpawn_Stationary_Early': 'bsE', 'BeatSpawn_Stationary_NoFire': 'bsN',
             'BeatSpawn_Stationary_AimOnly': 'aim', 'Stationary_Early': 'stE', 'Stationary_ShootOnce': 'once',
             'Run Forward_Shoot': 'rfs', 'Run_Shoot_Stop': 'rss', 'Run_BeatShoot_Stop': 'rbs',
             'BeatSpawn_Run_Shoot_Stop': 'brss', 'Walk_Shoot_Stop': 'walk', '__Long Run': 'long',
             'Dance_01': 'dance', '__DefaultShieldRun': 'shield', '__RobotLand': 'drop',
             'Gallop_Forward_NoShoot': 'bomb', 'Gallop_Forward_ShootEarly': 'ride',
             'Gallop_Forward_ShootLate': 'rideLate', 'Gallop_Forward_BeatShoot': 'rideBeat'}
    if name in exact:
        return exact[name]
    family = sequence_family(name)
    if family == 'popin':
        return 'bsE' if 'Early' in name else 'bsN' if 'NoFire' in name else 'brss' if 'Run' in name else 'bs'
    if family == 'drop':
        return 'drop'
    if family == 'rider':
        return 'rideBeat' if 'Beat' in name else 'rideLate' if 'Late' in name else 'ride'
    if family == 'stand':
        return 'once' if 'Once' in name else 'stE'
    if family == 'walk':
        return 'walk'
    if family == 'guard':
        return 'shield'
    return 'early' if 'Early' in name else 'rss' if 'Stop' in name else 'def'


# --------------------------------------------------------------------------
# Reading charts
# --------------------------------------------------------------------------
BAR_SNAP = 1e-3          # beats


class Grid:
    """Beat times and bar lines. `beat_of(t)` interpolates; outside the list it extends the edge tempo."""

    def __init__(self, beats, bar_starts, bpm=None):
        self.beats = list(beats)
        self.bar_starts = sorted(bar_starts)
        self.bpm = bpm or (60 / ((self.beats[-1] - self.beats[0]) / max(1, len(self.beats) - 1)))
        # A grid whose first bar is a short pickup before the first downbeat (tools/song_features.py writes one
        # when the level's downbeat is not beat 0) counts that pickup as bar 0, so bar 1 starts on the downbeat.
        s = self.bar_starts
        self.pickup = int(len(s) >= 3 and s[0] == 0 and s[1] - s[0] < s[2] - s[1])

    def number(self, index):
        """The bar number to print for a bar index: 1 is the bar that starts on the first downbeat at or after
        beat 0 (as `Chart.texture` and a `Grid.regular` count from the level's downbeat); a pickup is bar 0."""
        return index + 1 - self.pickup

    @classmethod
    def regular(cls, bpm, offset, duration, downbeat=0, drift=()):
        unit = 60 / bpm
        n = int((duration - offset) / unit) + 8
        times = []
        for i in range(n):
            shift = 0.0
            if drift:
                pts = sorted(drift)
                if i <= pts[0][0]:
                    shift = pts[0][1]
                elif i >= pts[-1][0]:
                    shift = pts[-1][1]
                else:
                    for (b0, s0), (b1, s1) in zip(pts, pts[1:]):
                        if b0 <= i <= b1:
                            shift = s0 + (s1 - s0) * (i - b0) / (b1 - b0)
                            break
            times.append(offset + i * unit + shift)
        first = downbeat % 4
        return cls(times, list(range(int(first), n, 4)), bpm)

    @classmethod
    def from_features(cls, features):
        grid = features['grid']
        bpm = grid['sections'][-1]['bpm'] if grid.get('sections') else None
        return cls(grid['beats'], grid['barStarts'], bpm)

    def beat_of(self, t):
        b = self.beats
        if t <= b[0]:
            return (t - b[0]) / (b[1] - b[0])
        if t >= b[-1]:
            return len(b) - 1 + (t - b[-1]) / (b[-1] - b[-2])
        lo, hi = 0, len(b) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if b[mid] <= t:
                lo = mid
            else:
                hi = mid
        return lo + (t - b[lo]) / (b[hi] - b[lo])

    def bar_of(self, beat):
        """(bar index, beat inside the bar, beats in the bar) for a grid beat.

        A beat within BAR_SNAP of a whole beat is taken as that beat: a ZIP's row times are rounded to 10 µs, so a
        cue written on a bar line can read as 3.99999 beats into the bar before."""
        whole = round(beat)
        if abs(beat - whole) < BAR_SNAP:
            beat = float(whole)
        s = self.bar_starts
        if not s or beat < s[0]:
            first = s[0] if s else 0
            k = int((first - beat) // 4) + 1 if beat < first else 0
            return -k, beat - (first - 4 * k), 4
        lo, hi = 0, len(s)
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if s[mid] <= beat:
                lo = mid
            else:
                hi = mid
        length = (s[lo + 1] - s[lo]) if lo + 1 < len(s) else 4
        if lo == len(s) - 1 and beat - s[lo] >= length:
            extra = int((beat - s[lo]) // 4)
            return lo + extra, beat - s[lo] - 4 * extra, 4
        return lo, beat - s[lo], length


def _enemy(t, kind_name, col, row, offset, distance, sequence, shielded=False):
    kind = KIND_LETTER.get(kind_name, 'n')
    dx, dy, dz = offset[0], offset[1], offset[2]
    x = col * 3 + dx
    y = row * 4 + dy
    ahead = REACH.get(distance, 12.0) + dz
    event = {'t': t, 'what': 'enemy', 'kind': kind, 'x': x, 'col': x / 3, 'h': y / 4, 'y': y,
             'range': distance, 'ahead': ahead, 'seq': sequence, 'fam': sequence_family(sequence),
             'shielded': bool(shielded), 'hits': HITS.get(kind, 1)}
    if kind == 's':
        # A guard that stops short of the player is struck when the player reaches it.
        event['contact'] = t + max(0.0, ahead - 1.0) / 3.0
        event['hand'] = 'L' if x < -.05 else 'R' if x > .05 else 'C'
    if kind == 'm':
        event['side'] = 'L' if x < 0 else 'R'
    return event


def _obstacles(t, obstacles, dynamic):
    events = []
    codes = []
    for o in obstacles:
        if o['type'] == 'Sidestep':
            codes.append(PILLAR_CODE.get(o['placement'], 'C'))
        elif o['type'] in ('LimboShort', 'LimboTall'):
            events.append({'t': t, 'what': 'duck', 'deep': o['type'] == 'LimboShort',
                           'code': '_' if o['type'] == 'LimboShort' else '-'})
        else:
            events.append({'t': t, 'what': 'other', 'code': o['type']})
    for o in dynamic:
        kind = o['type']
        local = o.get('localOffset', (0, 0, 0))
        if isinstance(local, str):
            local = [float(v) for v in local.split(',')]
        if kind == 'Sidestep':
            x = float(local[0])
            codes.append('C' if abs(x) < .2 else ('L' if x < 0 else 'R'))
        elif kind in ('LimboShort', 'LimboTall', 'TunnelShort', 'TunnelTall'):
            deep = kind.endswith('Short')
            events.append({'t': t, 'what': 'duck', 'deep': deep, 'code': '_' if deep else '-'})
        else:
            events.append({'t': t, 'what': 'other', 'code': kind})
    if codes:
        xs = [PILLAR_X[c] for c in codes]
        left = any(x < -.1 for x in xs)
        right = any(x > .1 for x in xs)
        if 'EL' in codes and 'ER' in codes and len(codes) == 2:
            side, code = 'G', 'G'
        elif left and right:
            side, code = 'G', 'G'
        elif left:
            side = 'R'      # a pillar on the left: lean right
        elif right:
            side = 'L'
        else:
            side = 'C'
        code = 'G' if side == 'G' else '+'.join(sorted(set(codes)))
        events.append({'t': t, 'what': 'lean', 'side': side, 'code': code, 'codes': codes})
    return events


def read_official(path):
    """Events of a decoded built-in chart (JSON with `beats` and `meta`)."""
    data = json.loads(Path(path).read_text()) if not isinstance(path, dict) else path
    events = []
    for row in data['beats']:
        t = row['time']
        for target in row['targets']:
            col, level = target['placement']
            events.append(_enemy(t, target['enemyType'], col, level, target['offset'], target['distance'],
                                 target['sequence'], target.get('isShielded')))
        events += _obstacles(t, row['obstacles'], row.get('dynamicObstacles', ()))
    meta = data['meta']
    return events, {'bpm': meta['tempoSections'][-1]['bpm'], 'length': meta['songLength'],
                    'name': meta.get('trackName', Path(str(path)).stem), 'source': 'official'}


def pop_lead_beats(bpm):
    """Beats chartkit shows a pop-in before the beat it is written on: `Chart.pop_lead` (one up to 126 BPM, two
    above, never under about half a second). Taken from chartkit itself so the two cannot disagree."""
    try:
        from gunkata.chartkit import Chart
    except ImportError:             # run from outside the repository: the same rule, written out
        return max(1, ceil(.5 / (60 / bpm) - .05))
    return Chart(bpm, 0.0, 1.0).pop_lead


def _pop_lead(bpm):
    """The pop-in lead in seconds at a steady tempo."""
    return pop_lead_beats(bpm) * 60 / bpm


def _rows_to_events(rows, bpm, popin_lead=True, lead_beats=None):
    """`lead_beats`: the chart's own pop-in lead when it is known (a chart may set `Chart.pop_lead`, 0 for pop-ins
    that appear on their written beat as the built-in charts' do); else chartkit's default for the tempo."""
    if lead_beats is None:
        lead_beats = pop_lead_beats(bpm) if popin_lead else 0
    lead = lead_beats * 60 / bpm
    events = []
    for row in rows:
        t = float(row['time'])
        for target in row['targets']:
            col, level = (int(v) for v in str(target['placement']).split(','))
            offset = [float(v) for v in str(target['enemyOffset']).split(',')]
            seq = target['enemySequence']
            shift = lead if (seq.startswith('BeatSpawn') or '__RobotLand' in seq) else 0.0
            e = _enemy(t + shift, target['enemyType'], col, level, offset, target['distance'], seq,
                       str(target.get('shielded')) == 'True')
            if shift:
                # The row is `lead_beats` grid beats early; on a drifting grid that is not a fixed number of
                # seconds, so `actions` counts the lead in beats from the row's own time.
                e['row_t'], e['lead_beats'] = t, lead_beats
            events.append(e)
        events += _obstacles(t, row['obstacles'], row.get('dynamicObstacles', row.get('dynamic', ())))
    return events


def read_zip(path, popin_lead=True):
    """Events of a level ZIP this project built (chartkit moves pop-ins early; that is undone)."""
    with zipfile.ZipFile(path) as archive:
        level = json.loads(archive.read('level.pw'))
        rows = json.loads(archive.read(level['maps'][0] + '.pw_beat'))['beatData']
    bpm = float(level['tempo'])
    return _rows_to_events(rows, bpm, popin_lead), {'bpm': bpm, 'length': float(level['songLength']),
                                                     'name': level.get('sceneDisplayName', Path(path).stem),
                                                     'source': 'zip'}


def read_track(key, duration=None):
    """Events, info and grid of a registered level, from its chart code (no audio, no game file)."""
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from gunkata import scenes
    if key not in scenes.BUILDERS:
        raise SystemExit(f'No level {key}. Registered: {", ".join(scenes.BUILDERS)}')
    if duration is None:
        duration = _guess_duration(key)
    chart, _, _ = scenes.BUILDERS[key](duration, True)
    events = _rows_to_events(chart.beat_data(), chart.bpm, popin_lead=True, lead_beats=chart.pop_lead)
    # The rows of a pop-in are early by the chart's own lead; the written beat is in `acts`.
    downbeat = scenes.DOWNBEATS.get(key, 0)
    n = int(duration / chart.unit) + 8
    grid = Grid([chart.time(i) for i in range(n)], list(range(int(downbeat) % 4, n, 4)), chart.bpm)
    sections = [(name, chart.time(beat)) for name, beat in chart.sections]
    return events, {'bpm': chart.bpm, 'length': duration, 'name': key, 'source': 'track',
                    'sections': sections}, grid


def _guess_duration(key):
    """The level's audio length: the study's features, an accent map, or the end of the chart plus a little."""
    for path in (Path.home() / '.gunkata/tmp/study/features/ours' / f'{key}.json',
                 Path(__file__).resolve().parents[1] / 'local-scenes' / f'{key}.accents.json'):
        if path.exists():
            try:
                return float(json.loads(path.read_text())['duration'])
            except (KeyError, ValueError):
                pass
    return 600.0


def infer_grid(events, bpm, length, downbeat=None):
    """A regular grid whose phase best fits the event times (bars counted from the first cue's beat)."""
    unit = 60 / bpm
    import cmath
    vec = sum(cmath.exp(2j * cmath.pi * (e['t'] / unit)) for e in events) or 1
    phase = (cmath.phase(vec) / (2 * cmath.pi)) % 1.0
    offset = phase * unit
    grid = Grid.regular(bpm, offset, length + 4 * unit, 0)
    if downbeat is None:
        first = min((e['t'] for e in events if e['what'] == 'enemy'), default=offset)
        downbeat = int(round(grid.beat_of(first))) % 4
    return Grid.regular(bpm, offset, length + 4 * unit, downbeat)


# --------------------------------------------------------------------------
# What the body does
# --------------------------------------------------------------------------
def actions(events, grid):
    """The player's actions in time order: shots, strikes, leans, squats.

    Each action has `t`, `beat` (grid), `verb` (shoot, strike, lean, duck, gate), and for shots
    the aim azimuth and elevation in degrees and the hit count; for strikes the hand; for leans
    the side the body goes to.
    """
    out = []
    for e in events:
        if e['what'] == 'enemy':
            if e['kind'] == 's':
                t = e['contact']
                out.append({'t': t, 'verb': 'strike', 'hand': e['hand'], 'src': e})
            else:
                ahead = max(2.0, e['ahead'] - (1.5 if e['fam'] == 'popin' else 0.0))
                out.append({'t': e['t'], 'verb': 'shoot', 'az': degrees(atan2(e['x'], ahead)),
                            'el': degrees(atan2(e['y'] + (1.0 if e['kind'] == 'b' else 1.2) - EYE, ahead)),
                            'col': e['col'], 'h': e['h'], 'hits': e['hits'], 'src': e})
        elif e['what'] == 'lean':
            out.append({'t': e['t'], 'verb': 'gate' if e['side'] == 'G' else 'lean', 'side': e['side'], 'src': e})
        elif e['what'] == 'duck':
            out.append({'t': e['t'], 'verb': 'duck', 'deep': e['deep'], 'src': e})
    out.sort(key=lambda a: a['t'])
    for e in events:
        e['beat'] = (grid.beat_of(e['row_t']) + e['lead_beats']) if 'lead_beats' in e else grid.beat_of(e['t'])
    for a in out:
        src = a['src']
        a['beat'] = src['beat'] if a['verb'] == 'shoot' else grid.beat_of(a['t'])
    for e in events:
        # In phrase notation a guard is written on the beat it reaches the player.
        e['nbeat'] = grid.beat_of(e['contact']) if 'contact' in e else e['beat']
    return out


def verb_class(a):
    return {'shoot': 'S', 'strike': 'K', 'lean': 'D', 'duck': 'D', 'gate': 'D'}[a['verb']]


# --------------------------------------------------------------------------
# Figures
# --------------------------------------------------------------------------
FAMILIES = {
    # shooting
    'sweep': 'three or more single shots a beat or less apart stepping one way across the lane',
    'zigzag': 'four or more single shots alternating left and right of centre',
    'spot': 'three or more single shots on one spot',
    'staircase': 'three or more single shots climbing or falling a row each',
    'stream': 'four or more shot cues half a beat or less apart',
    'pair': 'two enemies on one cue',
    'wall': 'three or more enemies on one cue',
    'popburst': 'four or more pop-ins inside two beats',
    'lone-heavy': 'a heavy with nobody else within two beats',
    'near-rush': 'three or more Near enemies inside two bars',
    'far-perch': 'a Far enemy one row up or more',
    'call-response': 'a group on one side answered within four beats by a group on the other',
    'rider': 'a rider galloping past',
    'bomb': 'a flying bomb',
    # footwork
    'slalom': 'three or more leans alternating sides, four beats apart or less',
    'lean-run': 'three or more leans to one side in a row',
    'duck-run': 'two or more squats inside four beats',
    'lean-duck': 'leans and squats mixed, three or more dodges inside two bars',
    'gate': 'a narrow gate or pillars on both halves',
    'lone-dodge': 'one dodge with no other within four beats',
    # melee
    'strike-chain': 'two or more strikes two beats apart or less',
    'double-strike': 'a guard for each hand on one cue',
    'lone-strike': 'a strike with no other within two beats',
    # mixed
    'strike-handoff': 'a strike followed within two beats by a shot',
    'shot-into-strike': 'a shot followed within two beats by a strike',
    'strike-shot-weave': 'three or more changes between shooting and striking inside two bars',
    'lean-shot': 'a shot within a beat of a lean, on the side the lean carries the body to',
    'duck-shot': 'a shot within a beat of a squat',
    'lean-strike': 'a strike within a beat of a lean, on the lean side',
    'duck-strike': 'a strike within two beats after a squat',
    'dodge-on-cue': 'an obstacle and an enemy on the same cue',
    'three-verb': 'shooting, striking and dodging inside two bars',
    # air
    'rest': 'a bar with no enemy',
    'long-rest': 'two or more bars in a row with no enemy',
}
GROUPS = {
    'shooting': ['sweep', 'zigzag', 'spot', 'staircase', 'stream', 'pair', 'wall', 'popburst', 'lone-heavy',
                 'near-rush', 'far-perch', 'call-response', 'rider', 'bomb'],
    'footwork': ['slalom', 'lean-run', 'duck-run', 'lean-duck', 'gate', 'lone-dodge'],
    'melee': ['strike-chain', 'double-strike', 'lone-strike'],
    'mixed': ['strike-handoff', 'shot-into-strike', 'strike-shot-weave', 'lean-shot', 'duck-shot', 'lean-strike',
              'duck-strike', 'dodge-on-cue', 'three-verb'],
    'air': ['rest', 'long-rest'],
}


def _cues(acts):
    """Shot actions grouped by moment: lists of shots within 0.03 beat."""
    shots = [a for a in acts if a['verb'] == 'shoot']
    groups = []
    for a in shots:
        if groups and abs(a['beat'] - groups[-1][0]['beat']) < .03:
            groups[-1].append(a)
        else:
            groups.append([a])
    return groups


def figures(acts, events):
    """Figure instances: dicts with family, start and end beat, and a few parameters."""
    found = []

    def add(family, start, end, **params):
        found.append({'family': family, 'start': start, 'end': end, **params})

    cues = _cues(acts)
    singles = [g[0] for g in cues if len(g) == 1]
    # Runs of single-shot cues a beat or less apart: sweeps, zigzags, spots, staircases.
    runs, run = [], []
    for g in cues:
        if len(g) == 1 and run and g[0]['beat'] - run[-1]['beat'] <= 1.01:
            run.append(g[0])
        else:
            if len(run) >= 3:
                runs.append(run)
            run = [g[0]] if len(g) == 1 else []
    if len(run) >= 3:
        runs.append(run)
    for run in runs:
        _shape_run(run, add)
    for g in cues:
        beat = g[0]['beat']
        if len(g) == 2:
            cols = sorted(a['col'] for a in g)
            add('pair', beat, beat, symmetric=abs(cols[0] + cols[1]) < .3, span=round(cols[1] - cols[0], 1))
        elif len(g) >= 3:
            cols = [a['col'] for a in g]
            hs = [a['h'] for a in g]
            shape = ('stack' if max(hs) - min(hs) >= .9 and max(cols) - min(cols) < 1.1 else
                     'arc' if max(hs) - min(hs) >= .9 else 'line')
            add('wall', beat, beat, size=len(g), width=round(max(cols) - min(cols), 1), shape=shape,
                heavy=any(a['src']['kind'] == 'c' for a in g))
    # Streams: shot cues half a beat or less apart.
    stream = []
    for g in cues:
        if stream and g[0]['beat'] - stream[-1] <= .51:
            stream.append(g[0]['beat'])
        else:
            if len(stream) >= 4:
                add('stream', stream[0], stream[-1], length=len(stream))
            stream = [g[0]['beat']]
    if len(stream) >= 4:
        add('stream', stream[0], stream[-1], length=len(stream))
    # Pop-in bursts.
    pops = sorted(e['beat'] for e in events if e['what'] == 'enemy' and e['fam'] == 'popin' and e['kind'] != 's')
    i = 0
    while i < len(pops):
        j = i
        while j + 1 < len(pops) and pops[j + 1] - pops[i] <= 2.0:
            j += 1
        if j - i + 1 >= 4:
            add('popburst', pops[i], pops[j], size=j - i + 1)
            i = j + 1
        else:
            i += 1
    # Heavies on their own, near rushes, far perches, riders, bombs.
    enemies = [e for e in events if e['what'] == 'enemy']
    for e in enemies:
        if e['kind'] == 'c':
            if not any(o is not e and abs(o['beat'] - e['beat']) <= 2 for o in enemies):
                add('lone-heavy', e['beat'], e['beat'], range=e['range'])
        if e['kind'] == 'm':
            add('rider', e['beat'], e['beat'], side=e.get('side'))
        if e['kind'] == 'b':
            add('bomb', e['beat'], e['beat'])
        if e['range'] == 'Far' and e['h'] >= .5 and e['kind'] in 'ntcug':
            add('far-perch', e['beat'], e['beat'])
    near = sorted(e['beat'] for e in enemies if e['range'] == 'Near' and e['kind'] in 'ntc')
    i = 0
    while i < len(near):
        j = i
        while j + 1 < len(near) and near[j + 1] - near[i] <= 8:
            j += 1
        if j - i + 1 >= 3:
            add('near-rush', near[i], near[j], size=j - i + 1)
            i = j + 1
        else:
            i += 1
    # Call and response: a one-sided group, then a group on the other side.
    side_groups = []
    for g in cues:
        side = _side_of(g)
        if side in 'LR':
            if side_groups and side_groups[-1]['side'] == side and g[0]['beat'] - side_groups[-1]['end'] <= 1.01:
                side_groups[-1]['end'] = g[0]['beat']
                side_groups[-1]['n'] += len(g)
            else:
                side_groups.append({'side': side, 'start': g[0]['beat'], 'end': g[0]['beat'], 'n': len(g)})
        else:
            side_groups.append({'side': 'C', 'start': g[0]['beat'], 'end': g[0]['beat'], 'n': len(g)})
    for a, b in zip(side_groups, side_groups[1:]):
        if a['side'] in 'LR' and b['side'] in 'LR' and a['side'] != b['side'] and a['n'] >= 2 and b['n'] >= 2 \
                and b['start'] - a['end'] <= 4.01 and abs(a['n'] - b['n']) <= 1:
            add('call-response', a['start'], b['end'], size=a['n'])
    # Footwork.
    dodges = [a for a in acts if a['verb'] in ('lean', 'duck', 'gate')]
    leans = [a for a in dodges if a['verb'] == 'lean' and a['side'] in 'LR']
    run = []
    for a in leans:
        if run and a['beat'] - run[-1]['beat'] <= 4.01 and a['side'] != run[-1]['side']:
            run.append(a)
        else:
            if len(run) >= 3:
                add('slalom', run[0]['beat'], run[-1]['beat'], length=len(run),
                    gap=round(min(b['beat'] - a2['beat'] for a2, b in zip(run, run[1:])), 2))
            run = [a]
    if len(run) >= 3:
        add('slalom', run[0]['beat'], run[-1]['beat'], length=len(run),
            gap=round(min(b['beat'] - a2['beat'] for a2, b in zip(run, run[1:])), 2))
    run = []
    for a in leans:
        if run and a['beat'] - run[-1]['beat'] <= 4.01 and a['side'] == run[-1]['side']:
            run.append(a)
        else:
            if len(run) >= 3:
                add('lean-run', run[0]['beat'], run[-1]['beat'], length=len(run))
            run = [a]
    if len(run) >= 3:
        add('lean-run', run[0]['beat'], run[-1]['beat'], length=len(run))
    ducks = [a for a in dodges if a['verb'] == 'duck']
    run = []
    for a in ducks:
        if run and a['beat'] - run[-1]['beat'] <= 4.01:
            run.append(a)
        else:
            if len(run) >= 2:
                add('duck-run', run[0]['beat'], run[-1]['beat'], length=len(run))
            run = [a]
    if len(run) >= 2:
        add('duck-run', run[0]['beat'], run[-1]['beat'], length=len(run))
    i = 0
    while i < len(dodges):
        j = i
        while j + 1 < len(dodges) and dodges[j + 1]['beat'] - dodges[i]['beat'] <= 8:
            j += 1
        window = dodges[i:j + 1]
        if len(window) >= 3 and any(a['verb'] == 'duck' for a in window) and any(a['verb'] == 'lean' for a in window):
            add('lean-duck', window[0]['beat'], window[-1]['beat'], length=len(window))
            i = j + 1
        else:
            i += 1
    for a in dodges:
        if a['verb'] == 'gate':
            add('gate', a['beat'], a['beat'])
        if not any(b is not a and abs(b['beat'] - a['beat']) <= 4 for b in dodges):
            add('lone-dodge', a['beat'], a['beat'], verb=a['verb'])
    # Melee.
    strikes = [a for a in acts if a['verb'] == 'strike']
    run = []
    for a in strikes:
        if run and a['beat'] - run[-1]['beat'] <= 2.01:
            run.append(a)
        else:
            _strike_run(run, add)
            run = [a]
    _strike_run(run, add)
    for a, b in zip(strikes, strikes[1:]):
        if abs(a['beat'] - b['beat']) < .03 and a['hand'] != b['hand']:
            add('double-strike', a['beat'], a['beat'])
    # Mixed.
    shots = [a for a in acts if a['verb'] == 'shoot']
    for k in strikes:
        after = [s for s in shots if 0 < s['beat'] - k['beat'] <= 2.01]
        before = [s for s in shots if 0 < k['beat'] - s['beat'] <= 2.01]
        if after:
            add('strike-handoff', k['beat'], after[0]['beat'],
                same_side=(after[0]['col'] < 0) == (k['hand'] == 'L') if k['hand'] != 'C' else None)
        if before:
            add('shot-into-strike', before[-1]['beat'], k['beat'])
    for d in dodges:
        if d['verb'] == 'lean':
            near_shots = [s for s in shots if abs(s['beat'] - d['beat']) <= 1.01]
            if any((s['col'] < -.1 and d['side'] == 'L') or (s['col'] > .1 and d['side'] == 'R') for s in near_shots):
                add('lean-shot', d['beat'], d['beat'])
            near_k = [k for k in strikes if abs(k['beat'] - d['beat']) <= 1.01]
            if any(k['hand'] == d['side'] for k in near_k):
                add('lean-strike', d['beat'], d['beat'])
        if d['verb'] == 'duck':
            if any(abs(s['beat'] - d['beat']) <= 1.01 for s in shots):
                add('duck-shot', d['beat'], d['beat'])
            if any(0 <= k['beat'] - d['beat'] <= 2.01 for k in strikes):
                add('duck-strike', d['beat'], d['beat'])
    enemy_beats = [e['beat'] for e in enemies]
    for d in dodges:
        if any(abs(b - d['beat']) < .03 for b in enemy_beats):
            add('dodge-on-cue', d['beat'], d['beat'])
    # Weaves: within two bars, three or more switches between shooting and striking.
    sk = [a for a in acts if a['verb'] in ('shoot', 'strike')]
    i = 0
    while i < len(sk):
        j, switches = i, 0
        while j + 1 < len(sk) and sk[j + 1]['beat'] - sk[i]['beat'] <= 8:
            if sk[j + 1]['verb'] != sk[j]['verb']:
                switches += 1
            j += 1
        if switches >= 3:
            add('strike-shot-weave', sk[i]['beat'], sk[j]['beat'], switches=switches)
            i = j + 1
        else:
            i += 1
    found.sort(key=lambda f: (f['start'], f['family']))
    return found


def _side_of(group):
    xs = [a['col'] for a in group]
    if all(x < -.1 for x in xs):
        return 'L'
    if all(x > .1 for x in xs):
        return 'R'
    return 'C'


def _shape_run(run, add):
    cols = [a['col'] for a in run]
    hs = [a['h'] for a in run]
    steps = [b - a for a, b in zip(cols, cols[1:])]
    hsteps = [b - a for a, b in zip(hs, hs[1:])]
    start, end = run[0]['beat'], run[-1]['beat']
    if all(abs(s) < .2 for s in steps) and all(abs(s) < .2 for s in hsteps):
        add('spot', start, end, length=len(run))
        return
    mono = (all(s >= -.05 for s in steps) or all(s <= .05 for s in steps)) and any(abs(s) > .2 for s in steps) \
        and all(abs(s) <= 1.6 for s in steps)
    if mono:
        inward = abs(cols[-1]) < abs(cols[0])
        cross = cols[0] * cols[-1] < -.01
        add('sweep', start, end, length=len(run), direction='cross' if cross else 'in' if inward else 'out',
            rises=hs[-1] - hs[0] > .4)
    signs = [1 if c > .1 else -1 if c < -.1 else 0 for c in cols]
    if len(run) >= 4 and all(a * b == -1 for a, b in zip(signs, signs[1:])):
        add('zigzag', start, end, length=len(run))
    if (all(s >= .4 for s in hsteps) or all(s <= -.4 for s in hsteps)):
        add('staircase', start, end, length=len(run), up=hsteps[0] > 0)


def _strike_run(run, add):
    if not run:
        return
    if len(run) == 1:
        add('lone-strike', run[0]['beat'], run[0]['beat'], hand=run[0]['hand'])
        return
    gaps = [round(b['beat'] - a['beat'], 2) for a, b in zip(run, run[1:])]
    hands = ''.join(a['hand'] for a in run)
    alternate = all(a != b for a, b in zip(hands, hands[1:]) if a != 'C' and b != 'C')
    add('strike-chain', run[0]['beat'], run[-1]['beat'], length=len(run), gaps=gaps, hands=hands,
        alternate=alternate)


# --------------------------------------------------------------------------
# Bars
# --------------------------------------------------------------------------
def bars(acts, events, grid, found=None, first=None, last=None):
    """One dict per bar from the first cue's bar to the last: actions, figures, shape keys."""
    found = figures(acts, events) if found is None else found
    if not acts:
        return []
    enemies = [e for e in events if e['what'] == 'enemy']
    lo = grid.bar_of(min(e['beat'] for e in enemies) if enemies else acts[0]['beat'])[0] if first is None else first
    hi = grid.bar_of(max(a['beat'] for a in acts))[0] if last is None else last
    rows = {i: {'bar': i, 'acts': [], 'enemies': [], 'families': Counter()} for i in range(lo, hi + 1)}
    for a in acts:
        b, pos, _ = grid.bar_of(a['beat'])
        if b in rows:
            rows[b]['acts'].append((pos, a))
    for e in enemies:
        b, pos, _ = grid.bar_of(e['beat'])
        if b in rows:
            rows[b]['enemies'].append((pos, e))
    for f in found:
        b0 = grid.bar_of(f['start'])[0]
        b1 = grid.bar_of(f['end'])[0]
        for b in range(b0, b1 + 1):
            if b in rows:
                rows[b]['families'][f['family']] += 1
    ordered = [rows[i] for i in sorted(rows)]
    for i, row in enumerate(ordered):
        if not row['enemies']:
            row['families']['rest'] += 1
            if (i > 0 and not ordered[i - 1]['enemies']) or (i + 1 < len(ordered) and not ordered[i + 1]['enemies']):
                row['families']['long-rest'] += 1
        verbs = {verb_class(a) for _, a in row['acts']}
        row['verbs'] = ''.join(sorted(verbs))
        row['key'] = bar_key(row)
        row['mirror_key'] = bar_key(row, mirror=True)
        row['rhythm'] = rhythm_key(row)
    # Three verbs inside two bars.
    for i, row in enumerate(ordered):
        both = set(row['verbs']) | (set(ordered[i + 1]['verbs']) if i + 1 < len(ordered) else set())
        if {'S', 'K', 'D'} <= both:
            row['families']['three-verb'] += 1
    return ordered


def _token_of(a, mirror=False):
    sign = -1 if mirror else 1
    v = a['verb']
    if v == 'shoot':
        e = a['src']
        return f"{e['kind']}{RANGE_LETTER[e['range']]}{round(e['col'] * sign):+d}{'^' * max(0, round(e['h']))}"
    if v == 'strike':
        return 'K' + {'L': 'R', 'R': 'L', 'C': 'C'}[a['hand']] if mirror else 'K' + a['hand']
    if v == 'lean':
        return 'D' + ({'L': 'R', 'R': 'L'}.get(a['side'], a['side']) if mirror else a['side'])
    if v == 'gate':
        return 'DG'
    return 'V'


def bar_key(row, mirror=False):
    """The bar's content on a half-beat grid, exact to the column and height."""
    cells = defaultdict(list)
    for pos, a in row['acts']:
        cells[round(pos * 2) / 2].append(_token_of(a, mirror))
    return ' '.join(f'{k:g}:' + '&'.join(sorted(v)) for k, v in sorted(cells.items()))


def rhythm_key(row):
    """Only when each verb happens: the bar's rhythm of shooting, striking and dodging."""
    cells = defaultdict(set)
    for pos, a in row['acts']:
        cells[round(pos * 2) / 2].add(verb_class(a))
    return ' '.join(f'{k:g}:' + ''.join(sorted(v)) for k, v in sorted(cells.items()))


def _shift_key(row):
    """The bar with columns made relative to its first shot and heights to its lowest: transposition."""
    shots = [(pos, a) for pos, a in row['acts'] if a['verb'] == 'shoot']
    if not shots:
        return None
    c0 = round(shots[0][1]['col'])
    h0 = min(round(a['h']) for _, a in shots)
    cells = defaultdict(list)
    for pos, a in row['acts']:
        if a['verb'] == 'shoot':
            tok = f"{a['src']['kind']}{round(a['col']) - c0:+d}/{round(a['h']) - h0}"
        else:
            tok = _token_of(a)
        cells[round(pos * 2) / 2].append(tok)
    return ' '.join(f'{k:g}:' + '&'.join(sorted(v)) for k, v in sorted(cells.items()))


def repeats(rows):
    """For each bar with enemies, how it relates to the nearest earlier bar that it repeats.

    Returns a list parallel to rows: None (first of its kind, or a rest) or (kind, distance in bars),
    kind being 'same', 'mirror', 'shifted' (columns or heights moved together), or 'rhythm' (same
    rhythm of verbs, different places).
    """
    out = []
    seen = defaultdict(list)
    for i, row in enumerate(rows):
        if not row['enemies']:
            out.append(None)
            continue
        found = None
        for kind, key in (('same', row['key']), ('mirror', row['mirror_key']), ('shifted', _shift_key(row)),
                          ('rhythm', row['rhythm'])):
            if key is None:
                continue
            tag = (kind if kind != 'mirror' else 'same', key)
            if seen.get(tag):
                found = (kind, i - seen[tag][-1])
                break
        out.append(found)
        seen[('same', row['key'])].append(i)
        sk = _shift_key(row)
        if sk:
            seen[('shifted', sk)].append(i)
        seen[('rhythm', row['rhythm'])].append(i)
    return out


# --------------------------------------------------------------------------
# Phrase notation
# --------------------------------------------------------------------------
def notation(events, grid, start_beat, end_beat, step=None, mirror_to_left=False):
    """The events between two grid beats, as phrase tokens (gunkata/chartkit.py) on `step` beats.

    `mirror_to_left` mirrors the passage if its first side-taking event is on the right, so that
    figures of one family read alike. Returns (step, text, mirrored).
    """
    def at(e):
        return e.get('nbeat', e['beat'])
    window = [e for e in events if start_beat - .01 <= at(e) < end_beat - .01]
    if step is None:
        step = .5 if any(abs((at(e) - start_beat) * 2 - round((at(e) - start_beat) * 2)) < .05
                         and abs((at(e) - start_beat) - round(at(e) - start_beat)) > .1 for e in window) else 1.0
        if any(abs((at(e) - start_beat) / .5 - round((at(e) - start_beat) / .5)) > .2 for e in window):
            step = .25
    mirror = False
    if mirror_to_left:
        for e in sorted(window, key=at):
            x = e.get('x', PILLAR_X.get(e.get('code', ''), 0) * -1 if e['what'] == 'lean' else 0)
            if e['what'] == 'lean':
                x = -1 if e['side'] == 'R' else 1 if e['side'] == 'L' else 0
            if abs(x) > .05:
                mirror = x > 0
                break
    n = max(1, int(round((end_beat - start_beat) / step)))
    cells = [[] for _ in range(n)]
    for e in window:
        k = int(round((at(e) - start_beat) / step))
        if 0 <= k < n:
            cells[k].append(event_token(e, mirror))
    text = ' '.join('&'.join(c) if c else '.' for c in cells)
    return step, text, mirror


def event_token(e, mirror=False):
    sign = -1 if mirror else 1
    if e['what'] == 'duck':
        return e['code']
    if e['what'] == 'lean':
        if e['code'] == 'G':
            return '|G'
        flip = {'L': 'R', 'R': 'L', 'FL': 'FR', 'FR': 'FL', 'EL': 'ER', 'ER': 'EL', 'C': 'C'}
        return '&'.join('|' + (flip[c] if mirror else c) for c in e['codes'])
    if e['what'] == 'other':
        return '_'
    k = e['kind']
    if k == 's':
        dx = e['x'] * sign
        side = '0' if abs(dx) < .2 else ('-' if dx < 0 else '+') * (1 if abs(dx) < .65 else 2)
        return 's' + side
    if k == 'm':
        return 'm-' if e['x'] * sign < 0 else 'm+'
    col = round(e['col'] * sign)
    col_text = '0' if col == 0 else f'{col:+d}'
    up = round(e['h'])
    height = '^' * up if up > 0 else 'v' * -up
    if k == 'b':
        return f'b{col_text}' + '^' * max(0, round((e['y'] - 1.0) / .6))
    token = f"{k}{RANGE_LETTER[e['range']]}{col_text}{height}"
    short = short_sequence(e['seq'], k)
    usual = {'u': 'once', 'g': 'bs'}.get(k, 'bs' if up > 0 else 'def')
    return token if short == usual else f'{token}:{short}'


# --------------------------------------------------------------------------
# Signature and variety
# --------------------------------------------------------------------------
def analyse(events, grid, info):
    acts = actions(events, grid)
    found = figures(acts, events)
    rows = bars(acts, events, grid, found)
    return {'info': info, 'events': events, 'acts': acts, 'figures': found, 'bars': rows,
            'signature': signature(events, acts, found, rows, grid, info), 'grid': grid}


def signature(events, acts, found, rows, grid, info):
    """The chart's identity and internal variety, as named numbers (see SIGNATURE_LEGEND)."""
    enemies = [e for e in events if e['what'] == 'enemy']
    if not enemies or not rows:
        return {}
    first = min(a['t'] for a in acts)
    last = max(a['t'] for a in acts)
    minutes = max(.5, (last - first) / 60)
    shots = [a for a in acts if a['verb'] == 'shoot']
    strikes = [a for a in acts if a['verb'] == 'strike']
    leans = [a for a in acts if a['verb'] in ('lean', 'gate')]
    ducks = [a for a in acts if a['verb'] == 'duck']
    n_act = max(1, len(acts))
    sig = {
        'enemies/min': len(enemies) / minutes,
        'shots/min': len(shots) / minutes,
        'strikes/min': len(strikes) / minutes,
        'leans/min': len(leans) / minutes,
        'squats/min': len(ducks) / minutes,
        'dodge share %': 100 * (len(leans) + len(ducks)) / n_act,
        'strike share %': 100 * len(strikes) / n_act,
        'raised share %': 100 * sum(a['h'] >= .5 for a in shots) / max(1, len(shots)),
        'near share %': 100 * sum(e['range'] == 'Near' for e in enemies) / len(enemies),
        'far share %': 100 * sum(e['range'] == 'Far' for e in enemies) / len(enemies),
        'wide share %': 100 * sum(abs(e['col']) >= 1.9 for e in enemies if e['kind'] != 's') / max(1, len(shots)),
        'tough share %': 100 * sum(e['kind'] == 't' for e in enemies) / len(enemies),
        'heavy share %': 100 * sum(e['kind'] == 'c' for e in enemies) / len(enemies),
        'pop-in share %': 100 * sum(e['fam'] == 'popin' for e in enemies) / len(enemies),
        'sequences used': len({e['seq'] for e in enemies}),
    }
    # Verb flow: consecutive actions (simultaneous ones merged).
    seq = []
    for a in acts:
        v = verb_class(a)
        if seq and abs(a['beat'] - seq[-1][1]) < .03:
            if v not in seq[-1][0]:
                seq[-1] = (seq[-1][0] + v, seq[-1][1])
            continue
        seq.append((v, a['beat']))
    changes = sum(1 for (a, _), (b, _) in zip(seq, seq[1:]) if a != b)
    sig['verb changes %'] = 100 * changes / max(1, len(seq) - 1)
    longest, cur = 0, 0
    for v, _ in seq:
        cur = cur + 1 if v == 'S' else 0
        longest = max(longest, cur)
    sig['longest shot run'] = longest
    # Aim.
    swings = [abs(b['az'] - a['az']) for a, b in zip(shots, shots[1:]) if b['beat'] - a['beat'] <= 2.01]
    sig['aim swing deg'] = sorted(swings)[len(swings) // 2] if swings else 0.0
    # Bars.
    n = len(rows)
    sig['rest bars %'] = 100 * sum(not r['enemies'] for r in rows) / n
    sig['mixed bars %'] = 100 * sum(len(r['verbs']) >= 2 for r in rows) / n
    sig['three-verb bars %'] = 100 * sum(r['families']['three-verb'] > 0 for r in rows) / n
    sig['dodge bars %'] = 100 * sum('D' in r['verbs'] for r in rows) / n
    sig['strike bars %'] = 100 * sum('K' in r['verbs'] for r in rows) / n
    # Figures per minute.
    counts = Counter(f['family'] for f in found)
    for fam in FAMILIES:
        if fam in ('rest', 'long-rest', 'three-verb'):
            continue
        sig[f'fig {fam}/min'] = counts[fam] / minutes
    # Variety inside the chart.
    rep = repeats(rows)
    live = [r for r in rows if r['enemies']]
    sig['distinct bars/min'] = len({r['key'] for r in live}) / minutes
    sig['distinct rhythms/min'] = len({r['rhythm'] for r in live}) / minutes
    kinds = Counter(x[0] for x in rep if x)
    sig['repeat bars %'] = 100 * sum(kinds.values()) / max(1, len(live))
    sig['exact repeats %'] = 100 * kinds['same'] / max(1, len(live))
    sig['mirrored repeats %'] = 100 * kinds['mirror'] / max(1, len(live))
    gaps = sorted(x[1] for x in rep if x and x[0] in ('same', 'mirror', 'shifted'))
    sig['bars to a return (median)'] = gaps[len(gaps) // 2] if gaps else 0
    # Ideas: a bar's leading figure family; a change of idea is a change of that label.
    labels = [idea_of(r) for r in rows]
    changes = sum(1 for a, b in zip(labels, labels[1:]) if a != b)
    sig['idea changes/min'] = changes / minutes
    fam_rates = [counts[f] for f in FAMILIES if f not in ('rest', 'long-rest')]
    total = sum(fam_rates) or 1
    sig['figure entropy'] = -sum((c / total) * log(c / total, 2) for c in fam_rates if c)
    sig['figure families used'] = sum(1 for c in fam_rates if c)
    sig.update(texture(rows, found, strikes))
    sig.update(feel(acts, events))
    return sig


# What the moment-to-moment feel measures are (docs/patterns.md, "Feel"). Each was a difference between the
# built-in charts and ours, or between our charts before and after the one-verb rechart, in the study of
# 1 December 2026; the reference spreads are in official_study/feel_reference.json.
FEEL_LEGEND = {
    'trigger pulls/min': 'shots a minute, each counted by the hits it needs (a Tough two, a heavy four)',
    'one-beat steps %': 'share of the gaps between consecutive moments that are exactly one beat',
    'half-beat steps %': 'share of the gaps that are half a beat or less (a flurry)',
    'two-beat steps %': 'share of the gaps that are exactly two beats',
    'time in gaps over 2 s %': 'share of the chart spent in gaps of over two seconds with nothing to do (air)',
    'strikes handed to a shot %': 'strikes with a shot as the moment just before or just after, within two beats',
    'strikes beside a lean %': 'strikes within a beat of a lean',
    'strikes off the beat %': 'strikes whose contact is not on a whole beat',
    'aim stays %': 'consecutive shots (two beats apart or less) in the same column at the same height; aim for 8% or more (R097: p10 8.1%)',
    'aim crosses centre %': 'consecutive shots that swing from one side of the lane to the other',
    'enemies off the grid %': 'enemies (not guards, riders or bombs) moved off their 3 m grid point sideways, '
                              'in depth or in height; aim for 15–45% (R098: reference median 28.5%)',
    'spots used': 'different (column, height, range) spots that enemies stand on',
}


def _moments(acts):
    out = []
    for a in acts:
        v = verb_class(a)
        if out and abs(a['beat'] - out[-1][0]) < .03:
            out[-1][1].add(v)
        else:
            out.append([a['beat'], {v}, a['t']])
    return out


def feel(acts, events):
    """Moment-to-moment feel: pulse, air, hand-offs round the strikes, aim path and placement (FEEL_LEGEND)."""
    out = {}
    if not acts:
        return out
    mom = _moments(acts)
    minutes = max(.5, (mom[-1][2] - mom[0][2]) / 60)
    shots = [a for a in acts if a['verb'] == 'shoot']
    out['trigger pulls/min'] = sum(a['hits'] for a in shots) / minutes
    gaps = [b[0] - a[0] for a, b in zip(mom, mom[1:])]
    n = max(1, len(gaps))
    out['one-beat steps %'] = 100 * sum(abs(g - 1) < .06 for g in gaps) / n
    out['half-beat steps %'] = 100 * sum(g <= .56 for g in gaps) / n
    out['two-beat steps %'] = 100 * sum(abs(g - 2) < .06 for g in gaps) / n
    secs = [b[2] - a[2] for a, b in zip(mom, mom[1:])]
    span = max(1e-6, mom[-1][2] - mom[0][2])
    out['time in gaps over 2 s %'] = 100 * sum(s for s in secs if s > 2) / span
    # Strikes and what is round them.
    handed = beside = 0
    strike_moments = [i for i, m in enumerate(mom) if 'K' in m[1]]
    for i in strike_moments:
        before = mom[i - 1] if i else None
        after = mom[i + 1] if i + 1 < len(mom) else None
        if (before and 'S' in before[1] and mom[i][0] - before[0] <= 2.01) or \
                (after and 'S' in after[1] and after[0] - mom[i][0] <= 2.01):
            handed += 1
    leans = [a['beat'] for a in acts if a['verb'] in ('lean', 'gate')]
    strikes = [a for a in acts if a['verb'] == 'strike']
    for a in strikes:
        if any(abs(a['beat'] - b) <= 1.01 for b in leans):
            beside += 1
    out['strikes handed to a shot %'] = 100 * handed / max(1, len(strike_moments))
    out['strikes beside a lean %'] = 100 * beside / max(1, len(strikes))
    out['strikes off the beat %'] = 100 * sum(abs(a['beat'] - round(a['beat'])) > .06 for a in strikes) / max(1, len(strikes))
    # Aim path between consecutive shots.
    stay = cross = pairs = 0
    for a, b in zip(shots, shots[1:]):
        if b['beat'] - a['beat'] > 2.01:
            continue
        pairs += 1
        ca, cb = round(a['col']), round(b['col'])
        if ca == cb and round(a['h']) == round(b['h']):
            stay += 1
        if ca * cb < 0:
            cross += 1
    out['aim stays %'] = 100 * stay / max(1, pairs)
    out['aim crosses centre %'] = 100 * cross / max(1, pairs)
    # Placement.
    placed = [e for e in events if e['what'] == 'enemy' and e['kind'] not in ('s', 'b', 'm')]
    off = 0
    for e in placed:
        dx = abs(e['col'] - round(e['col'])) > .05
        dz = abs(e['ahead'] - REACH.get(e['range'], 12.0)) > .25
        dy = abs(e['h'] - round(e['h'])) > .05
        off += dx or dz or dy
    out['enemies off the grid %'] = 100 * off / max(1, len(placed))
    out['spots used'] = len({(round(e['col']), round(e['h']), e['range']) for e in placed})
    return out


def blocks_of(rows, size=4):
    """Consecutive blocks of `size` bars: (first bar index, Counter of verb classes, leading idea)."""
    out = []
    for i in range(0, len(rows) - size + 1, size):
        c = Counter()
        ideas = Counter()
        for r in rows[i:i + size]:
            for _, a in r['acts']:
                c[verb_class(a)] += 1
            ideas[idea_of(r)] += 1
        out.append((i, c, ideas.most_common(1)[0][0]))
    return out


def block_kind(c):
    """What a four-bar block is given to: one verb (85% or more of its actions), two, or all three."""
    total = sum(c.values())
    if total < 3:
        return 'air'
    top, n = c.most_common(1)[0]
    if n / total >= .85:
        return {'S': 'shoot', 'K': 'strike', 'D': 'dodge'}[top]
    used = ''.join(sorted(v for v in 'SKD' if c[v] / total >= .15))
    return {'DS': 'shoot+dodge', 'KS': 'shoot+strike', 'DK': 'strike+dodge'}.get(used, 'all three')


def texture(rows, found, strikes):
    """How the chart groups its verbs into passages, the measure that separates ours from the built-in charts."""
    out = {}
    blocks = blocks_of(rows)
    kinds = Counter(block_kind(c) for _, c, _ in blocks)
    live = sum(v for k, v in kinds.items() if k != 'air') or 1
    out['one-verb blocks %'] = 100 * sum(kinds[k] for k in ('shoot', 'strike', 'dodge')) / live
    out['all-three blocks %'] = 100 * kinds['all three'] / live
    out['block ideas'] = len({idea for _, c, idea in blocks if block_kind(c) != 'air'})
    for verb, name in (('K', 'strike'), ('D', 'dodge')):
        has = [verb in r['verbs'] for r in rows]
        p = sum(has) / max(1, len(has))
        follow = [b for a, b in zip(has, has[1:]) if a]
        out[f'{name} clustering'] = (sum(follow) / len(follow)) / p if follow and p else 0.0
    if strikes:
        lone = sum(1 for f in found if f['family'] == 'lone-strike')
        long_runs = sum(f['length'] for f in found if f['family'] == 'strike-chain' and f['length'] >= 4)
        out['lone strikes %'] = 100 * lone / len(strikes)
        out['strikes in runs of 4+ %'] = 100 * long_runs / len(strikes)
        out['centre guards %'] = 100 * sum(a['hand'] == 'C' for a in strikes) / len(strikes)
    else:
        out['lone strikes %'] = out['strikes in runs of 4+ %'] = out['centre guards %'] = 0.0
    return out


IDEA_ORDER = ['strike-shot-weave', 'three-verb', 'lean-strike', 'strike-chain', 'double-strike', 'lean-shot',
              'slalom', 'lean-duck', 'duck-run', 'lean-run', 'wall', 'popburst', 'stream', 'call-response',
              'sweep', 'zigzag', 'staircase', 'spot', 'near-rush', 'lone-heavy', 'pair', 'lone-strike',
              'duck-shot', 'lone-dodge', 'rest']


def idea_of(row):
    for fam in IDEA_ORDER:
        if row['families'][fam]:
            return fam
    return 'shots'


def family_vector(sig):
    return {k[4:-4]: v for k, v in sig.items() if k.startswith('fig ')}


def cosine(a, b):
    keys = set(a) | set(b)
    dot = sum(a.get(k, 0) * b.get(k, 0) for k in keys)
    na = sqrt(sum(v * v for v in a.values()))
    nb = sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


IDENTITY_KEYS = ['enemies/min', 'strikes/min', 'leans/min', 'squats/min', 'raised share %', 'near share %',
                 'far share %', 'wide share %', 'tough share %', 'heavy share %', 'pop-in share %',
                 'verb changes %', 'aim swing deg', 'rest bars %', 'mixed bars %', 'dodge bars %', 'strike bars %']


def distance(sig_a, sig_b, spread):
    """Distance between two signatures: identity numbers scaled by the built-in spread, plus figure mix."""
    total, n = 0.0, 0
    for k in IDENTITY_KEYS:
        lo, mid, hi = spread.get(k, (0, 0, 1))
        scale = max(1e-6, (hi - lo) / 2.56)        # the 10-90 range of a normal spread
        total += ((sig_a.get(k, 0) - sig_b.get(k, 0)) / scale) ** 2
        n += 1
    numbers = sqrt(total / n)
    mix = 1 - cosine(family_vector(sig_a), family_vector(sig_b))
    return numbers, mix


FEEL_REFERENCE = REFERENCE.with_name('feel_reference.json')


def load_reference():
    """The built-in spreads: pattern_reference.json, with the feel spreads (feel_reference.json) merged into its
    `signature` and `signature_melee`."""
    if not REFERENCE.exists():
        return None
    ref = json.loads(REFERENCE.read_text())
    if FEEL_REFERENCE.exists():
        extra = json.loads(FEEL_REFERENCE.read_text())
        ref['signature'].update(extra['signature'])
        ref['signature_melee'].update(extra['signature_melee'])
    return ref


def write_feel_reference(study, out=None):
    """Aggregate the feel numbers of the built-in Hard charts in a study folder (charts/, features/) into
    feel_reference.json: the 10th percentile, median and 90th percentile, and the same over the seven melee charts.
    Aggregates only; no chart content."""
    study = Path(study)
    index = json.loads((study / 'charts' / 'INDEX.json').read_text())
    melee = {'GoodNews', 'HalloweenParty', 'Majesty', 'SayMas', 'Shred', 'Soulbound', 'TheWayHome'}
    values, values_melee = defaultdict(list), defaultdict(list)
    names = []
    for scene in index['scenes']:
        if not scene.get('playable'):
            continue
        name = scene['scene']
        events, info = read_official(study / 'charts' / f'{name}_Hard.json')
        grid = Grid.from_features(json.loads((study / 'features' / f'{name}.json').read_text()))
        numbers = feel(actions(events, grid), events)
        names.append(name)
        for k, v in numbers.items():
            values[k].append(v)
            if name in melee:
                values_melee[k].append(v)

    def spread(vals):
        s = sorted(vals)

        def q(p):
            k = (len(s) - 1) * p
            lo, hi = int(k), min(len(s) - 1, int(k) + 1)
            return round(s[lo] + (s[hi] - s[lo]) * (k - lo), 2)
        return [q(.1), q(.5), q(.9)]
    data = {'about': 'Feel numbers (tools/chart_patterns.py FEEL_LEGEND) of the built-in Hard charts of Pistol Whip '
                     '1.6.0.2: 10th percentile, median, 90th percentile. Aggregates only.',
            'charts': len(names),
            'signature': {k: spread(v) for k, v in values.items()},
            'signature_melee': {k: spread(v) for k, v in values_melee.items()}}
    Path(out or FEEL_REFERENCE).write_text(json.dumps(data, indent=1) + '\n')
    return data


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------
def bar_lines(result, sections=()):
    grid = result['grid']
    rows = result['bars']
    rep = repeats(rows)
    lines = []
    marks = sorted(sections, key=lambda s: s[1])
    shown = set()
    for row, r in zip(rows, rep):
        start = grid.bar_starts[row['bar']] if 0 <= row['bar'] < len(grid.bar_starts) else None
        t = grid.beats[start] if start is not None and start < len(grid.beats) else float('nan')
        for name, at in marks:
            if name not in shown and at <= t + .05:
                lines.append(f'  -- {name}')
                shown.add(name)
        fams = [f for f in IDEA_ORDER + sorted(FAMILIES) if row['families'].get(f)]
        seen, ordered = set(), []
        for f in fams:
            if f not in seen:
                seen.add(f)
                ordered.append(f)
        count = len(row['enemies'])
        verbs = row['verbs'] or '-'
        tag = f'{r[0]} of -{r[1]}' if r else ''
        lines.append(f'  bar {grid.number(row["bar"]):3d} {t:7.2f}s  {count:2d} en  {verbs:<3} {tag:<15} ' + ', '.join(ordered))
    return lines


SIGNATURE_LEGEND = {
    'verb changes %': 'share of consecutive actions that change verb (shoot, strike, dodge)',
    'longest shot run': 'most shot cues in a row with no strike or dodge between',
    'mixed bars %': 'bars with two or more verbs',
    'three-verb bars %': 'bars that, with the next bar, hold shooting, striking and dodging',
    'repeat bars %': 'bars that repeat an earlier bar exactly, mirrored, shifted, or in rhythm only',
    'distinct bars/min': 'different bar contents (columns and heights exact), a minute',
    'distinct rhythms/min': 'different bar rhythms of verbs, a minute',
    'idea changes/min': "changes of a bar's leading figure from one bar to the next, a minute",
    'figure entropy': 'bits: how evenly the chart spreads over the figure families (higher is more varied)',
    'figure families used': 'how many of the families occur at all',
}


def print_result(result, reference=None, show_bars=True, sections=()):
    sig = result['signature']
    info = result['info']
    print(f"{info['name']}: {info['bpm']:g} BPM, {len(result['bars'])} bars charted")
    if show_bars:
        print('\nBar by bar (enemies, verbs S shoot K strike D dodge, repeat of an earlier bar, figures):')
        for line in bar_lines(result, sections or info.get('sections', ())):
            print(line)
    spread = (reference or {}).get('signature', {})
    melee = (reference or {}).get('signature_melee', {})
    print('\nIdentity and variety' + (' (built-in Hard charts: 10th percentile, median, 90th; then the median of '
                                       'the seven melee charts)' if spread else ''))
    for k, v in sig.items():
        if k.startswith('fig '):
            continue
        ref = spread.get(k)
        flag = ''
        if ref:
            flag = '  low' if v < ref[0] else '  HIGH' if v > ref[2] else ''
            ref_text = f'{ref[0]:7.1f} {ref[1]:7.1f} {ref[2]:7.1f}' + (f'   {melee[k][1]:7.1f}' if k in melee else '')
        else:
            ref_text = ''
        print(f'  {k:<28} {v:8.1f}   {ref_text}{flag}')
    print('\nFigures a minute' + (' (built-in: share of charts using it, median rate where used)' if spread else ''))
    fam_ref = (reference or {}).get('families', {})
    for fam in FAMILIES:
        key = f'fig {fam}/min'
        if key not in sig:
            continue
        v = sig[key]
        ref = fam_ref.get(fam)
        extra = f'   {ref["charts_using_%"]:5.0f}% of charts, {ref["median_rate_where_used"]:5.2f}/min' if ref else ''
        mark = ''
        if ref and v == 0 and ref['charts_using_%'] >= 60:
            mark = '  never here'
        print(f'  {fam:<20} {v:6.2f}{extra}{mark}')
    print('\n' + '\n'.join(f'  {k}: {v}' for k, v in {**SIGNATURE_LEGEND, **FEEL_LEGEND}.items()))


def load(path=None, track=None, features=None, accents=None, downbeat=None):
    """(events, info, grid) for a ZIP, a decoded built-in chart or a registered level."""
    if track:
        events, info, grid = read_track(track)
        return events, info, grid
    path = Path(path)
    if path.suffix == '.zip':
        events, info = read_zip(path)
    else:
        events, info = read_official(path)
    if features:
        grid = Grid.from_features(json.loads(Path(features).read_text()))
    elif accents:
        acc = json.loads(Path(accents).read_text())
        grid = Grid.regular(acc['bpm'], acc['offset'], acc['duration'], downbeat or 0, acc.get('drift') or ())
    else:
        grid = infer_grid(events, info['bpm'], info['length'], downbeat)
    return events, info, grid


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('charts', nargs='*', help='level ZIPs or decoded built-in chart JSONs')
    parser.add_argument('--track', nargs='*', default=[], help='registered level keys (built from the code)')
    parser.add_argument('--features', help='a features JSON giving the bar lines (one chart only)')
    parser.add_argument('--accents', help='an accent map from tools/listen.py --json, for the grid of a ZIP')
    parser.add_argument('--downbeat', type=int, help='beat index of a bar line (ZIP without --accents)')
    parser.add_argument('--reference', action='store_true', help='print the built-in spread beside each figure')
    parser.add_argument('--compare', action='store_true', help='pairwise similarity of all the charts given')
    parser.add_argument('--no-bars', action='store_true', help='leave out the bar-by-bar list')
    parser.add_argument('--write-feel-reference', metavar='STUDY',
                        help='remake official_study/feel_reference.json from a study folder (charts/, features/)')
    args = parser.parse_args(argv)
    if args.write_feel_reference:
        data = write_feel_reference(args.write_feel_reference)
        print(f"{FEEL_REFERENCE}: {data['charts']} charts, {len(data['signature'])} numbers")
        return 0
    reference = load_reference() if (args.reference or args.compare) else None
    if (args.reference or args.compare) and reference is None:
        print(f'No reference figures at {REFERENCE}.', file=sys.stderr)
    results = []
    for key in args.track:
        events, info, grid = load(track=key)
        results.append(analyse(events, grid, info))
    for path in args.charts:
        events, info, grid = load(path, features=args.features, accents=args.accents, downbeat=args.downbeat)
        results.append(analyse(events, grid, info))
    if not results:
        parser.error('give a chart or --track KEY')
    if args.compare:
        compare(results, reference)
        return 0
    for result in results:
        print_result(result, reference if args.reference else None, show_bars=not args.no_bars)
        print()
    return 0


def compare(results, reference):
    spread = (reference or {}).get('signature', {})
    names = [r['info']['name'][:18] for r in results]
    print('Pairwise sameness. Each cell: figure-mix similarity % (cosine of figures a minute) / '
          'identity distance (built-in spreads; under 1.0 is closer than most pairs of built-in charts).')
    if reference and 'pairs' in reference:
        p = reference['pairs']
        print(f"Built-in Hard charts, pairs: figure-mix similarity median {p['mix_similarity_%'][1]:.0f}% "
              f"(10th {p['mix_similarity_%'][0]:.0f}%, 90th {p['mix_similarity_%'][2]:.0f}%); identity distance "
              f"median {p['distance'][1]:.2f} (10th {p['distance'][0]:.2f}, 90th {p['distance'][2]:.2f}).")
    print(' ' * 20 + ''.join(f'{n[:10]:>12}' for n in names))
    sims, dists = [], []
    for i, a in enumerate(results):
        cells = []
        for j, b in enumerate(results):
            if i == j:
                cells.append(f'{"-":>12}')
                continue
            d, mix = distance(a['signature'], b['signature'], spread)
            cells.append(f'{(1 - mix) * 100:5.0f}%/{d:4.2f}'.rjust(12))
            if j > i:
                sims.append((1 - mix) * 100)
                dists.append(d)
        print(f'{names[i]:<20}' + ''.join(cells))
    if sims:
        sims.sort()
        dists.sort()
        print(f'\nThese charts: figure-mix similarity median {sims[len(sims) // 2]:.0f}%, identity distance median '
              f'{dists[len(dists) // 2]:.2f}.')
        if reference and 'pairs' in reference:
            p = reference['pairs']
            if sims[len(sims) // 2] > p['mix_similarity_%'][2]:
                print('  ! these charts are more alike in their figure mix than 90% of pairs of built-in charts')
            if dists[len(dists) // 2] < p['distance'][0]:
                print('  ! these charts are closer in identity than 90% of pairs of built-in charts')


if __name__ == '__main__':
    sys.exit(main())
