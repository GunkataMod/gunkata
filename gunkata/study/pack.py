"""The event pack of each built-in Hard chart: one event per enemy and obstacle, with its timing, position, arrival
and staging, on the song's grid (what gunkata/body reads, and what derive.py lays against the places).

    python3 -m gunkata study --only pack

Reads the study's charts/ and layout/out/, and, when `study songs --features` has measured the song, music/ and
structure/ (per-sixteenth onsets and bar loudness). Without them the grid is the chart's own tempo sections and the
pack carries no music. Writes pack/<Scene>.json.
"""
import ast, csv, json, math

import numpy as np

from . import common as C
from .layout import layout_lib as L

SPEED = 3.0
FOG = 17.0          # m: beyond this an enemy is not seen (docs/charting.md: ~15-17 m)
REACT = 0.45        # s: least time between a pop-in's appearance and the beat it is shot on
HITS = {'Normal': 1, 'Tough': 2, 'ChuckNorris': 4, 'Shield': 1, 'Mounted Enemy': 1, 'FlyingBomb': 1,
        'Normal Turret': 1, 'Minigun Turret': 3, 'Boss': 8}
PILLAR_X = {'Center': 0.0, 'Left': -0.375, 'Right': 0.375, 'FarLeft': -0.6, 'FarRight': 0.6,
            'EvenMoreLeft': -0.7, 'EvenMoreRight': 0.7}

# ---------------------------------------------------------------- sequences: first shot after spawn

def _fire_offsets():
    from gunkata import sequences as _sequences
    data = json.load(open(_sequences.cache_path()))
    out = {}
    for s in data['sequences']:
        times = [float(a['properties'].get('SequenceStartTime', 0)) for a in s['enemySequence']
                 if a['enemyAction'] in ('EnemyActionFire', 'EnemyActionAimAndFire')]
        out[s['name']] = min(times) if times else None
    return out


FIRE = None


# ---------------------------------------------------------------- music

def music_table(name):
    """Per-sixteenth onsets for a recording (music/<name>.csv), its bar loudness and structure (structure/<name>.json),
    both written by `study songs --features`. None when the song has not been measured."""
    if not (C.OUT / 'music' / f'{name}.csv').is_file():
        return None
    rows = list(csv.DictReader(open(C.OUT / 'music' / f'{name}.csv')))
    layers = ('kick', 'snare', 'hats', 'crash', 'bass', 'other', 'vocals', 'mix')
    m = {'step_t': [round(float(r['t']), 3) for r in rows]}
    for l in layers:
        m[l] = [round(float(r[l]), 2) for r in rows]
    bar_db = {}
    for r in rows:
        if r['bar'] not in ('', 'None'):
            bar_db.setdefault(int(r['bar']), float(r['bar_db']))
    m['bar_db'] = [bar_db.get(i) for i in range(max(bar_db) + 1)] if bar_db else []
    # bar of step 0 (music bars may start before or after beat 0)
    m['step_bar'] = [int(r['bar']) if r['bar'] not in ('', 'None') else None for r in rows]
    st = json.load(open(C.OUT / 'structure' / f'{name}.json'))
    conv = {}
    for k in ('segments', 'repeat_of', 'novelty', 'events'):
        v = st.get(k)
        if isinstance(v, str):
            try:
                v = ast.literal_eval(v)
            except Exception:
                v = None
        conv[k] = v
    m['segments'] = conv['segments']
    m['repeat_of'] = conv['repeat_of']
    m['structure_events'] = conv['events']
    m['bpm'] = float(st['bpm'])
    return m


def grid_from_music(m):
    """beat times (one per quarter note) and the bar starts, from the music table's sixteenth grid."""
    st = np.array(m['step_t'])
    beat_t = st[::4]
    bars = []
    last = None
    for i in range(0, len(st), 4):
        b = m['step_bar'][i]
        if b is not None and b != last and (i // 4) % 1 == 0:
            bars.append({'bar': b, 'beat': i // 4, 't': float(st[i])})
            last = b
    return {'bpm': m['bpm'], 'beat_times': [round(float(t), 3) for t in beat_t], 'bars': bars,
            'beats_per_bar': 4, 'sixteenth_steps': len(st)}


class Clock:
    def __init__(self, grid):
        self.bt = np.array(grid['beat_times'])
        self.bars = grid['bars']
        self.bar_beats = np.array([b['beat'] for b in self.bars])
        self.bar_ids = [b['bar'] for b in self.bars]

    def beat(self, t):
        bt = self.bt
        if t <= bt[0]:
            return float((t - bt[0]) / (bt[1] - bt[0]))
        if t >= bt[-1]:
            return float(len(bt) - 1 + (t - bt[-1]) / (bt[-1] - bt[-2]))
        return float(np.interp(t, bt, np.arange(len(bt))))

    def time(self, beat):
        bt = self.bt
        i = int(math.floor(beat))
        if i < 0:
            return float(bt[0] + beat * (bt[1] - bt[0]))
        if i >= len(bt) - 1:
            return float(bt[-1] + (beat - len(bt) + 1) * (bt[-1] - bt[-2]))
        return float(bt[i] + (beat - i) * (bt[i + 1] - bt[i]))

    def bar_pos(self, beat):
        beat = round(beat, 3)
        k = int(np.searchsorted(self.bar_beats, beat + 1e-3, side='right')) - 1
        if k < 0:
            return int(self.bar_ids[0] + math.floor((beat - self.bar_beats[0]) / 4)), (beat - self.bar_beats[0]) % 4
        return int(self.bar_ids[k]), float(beat - self.bar_beats[k])

    def next_beat_after(self, t):
        b = self.beat(t)
        return self.time(math.ceil(b - 1e-6))


# ---------------------------------------------------------------- events

def nothing(rec, t_spawn):
    """dump_ours.nothing(): seen as it appears, nothing >= 1 m tall within 2 m, within 18 m, not dropping."""
    near = rec['S'][2] - SPEED * t_spawn
    return (rec['type'] != 'FlyingBomb' and rec['hidden_at_spawn'] < .67 and
            (rec['near_spawn'] is None or rec['near_spawn'] > 2.0) and near < 18.0 and rec['dy'] > -1.5)


def path_points(e):
    """Key points [t, x, y, z] of the enemy's movement: spawn, every move boundary, arrival; linear between."""
    ts = e['spawn_t']
    times = {0.0, e['lead']}
    for st, du, a, b in e['moves']:
        for v in (st, st + du):
            if 0 <= v <= e['lead']:
                times.add(v)
    pts = []
    for rel in sorted(times):
        p = L.enemy_at(e, ts + rel)
        pts.append([round(ts + rel, 3), round(float(p[0]), 2), round(float(p[1]), 2), round(float(p[2]), 2)])
    return pts


def pos_at(path, t):
    if t <= path[0][0]:
        return path[0][1:]
    for a, b in zip(path, path[1:]):
        if a[0] <= t <= b[0]:
            f = (t - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 1
            return [a[i] + (b[i] - a[i]) * f for i in (1, 2, 3)]
    return path[-1][1:]


def ahead(path, t):
    return pos_at(path, t)[2] - SPEED * t


def time_when_ahead(path, d, t0):
    """First time >= t0 at which the enemy is d metres or less ahead of the player (the player rides at 3 m/s)."""
    t = t0
    for _ in range(400):
        if ahead(path, t) <= d:
            return round(t, 3)
        t += 0.02
    return None


def enemy_event(e, rec, clock, idx, due_rule=None):
    etype = e['type']
    kind = {'Shield': 'guard', 'FlyingBomb': 'bomb', 'Mounted Enemy': 'rider', 'Normal Turret': 'turret',
            'Minigun Turret': 'turret', 'Boss': 'boss'}.get(etype, 'enemy')
    path = path_points(e)
    run, dy = rec['run'], rec['dy']
    seq = e['seq'] or ''
    if kind == 'bomb':
        arrival = 'flies'
    elif kind == 'rider':
        arrival = 'rides'
    elif dy < -1.5:
        arrival = 'drops'
    elif dy > 1.0:
        arrival = 'rises'
    elif run > 0.75:
        arrival = 'runs_in'
    elif seq.startswith('BeatSpawn'):
        arrival = 'pops_in'
    else:
        arrival = 'stands'            # appears in place at its cue without a BeatSpawn sequence (Stationary, turrets)
    t_cue = e['cue']
    t_appear = e['spawn_t']
    if kind == 'guard':
        t_due = t_cue                 # a guard is written at contact (it ends its run ~1 m ahead on its cue)
    elif arrival in ('pops_in', 'stands'):
        t_due = clock.next_beat_after(t_appear + REACT)
        if due_rule is not None:        # a built ZIP's own rule (the designer's time); the study passes none
            t_due = due_rule(e, seq, t_cue, t_due, clock)
    elif due_rule is not None and seq.startswith('__RobotLand'):
        # A built ZIP's drop is cued pop_lead beats before its written beat (Chart.foe) and lands 0.28 s after the
        # cue: it is due on the written beat like a pop-in (2026-12-09; before, a drop read due at its cue, 0.8 s
        # early at 150 BPM). The study of the built-in charts passes no due_rule and is unchanged.
        t_due = due_rule(e, seq, t_cue, t_cue, clock)
    else:
        t_due = t_cue
    # when it can first be seen: in the fog distance, and out from behind scenery
    t_vis = t_appear
    if ahead(path, t_vis) > FOG:
        t_vis = time_when_ahead(path, FOG, t_vis) or t_vis
    hidden = rec.get('hidden_at_spawn', 0) >= .67
    if hidden:
        if rec.get('emerge_t') is not None:
            t_vis = max(t_vis, t_appear + rec['emerge_t'])
        else:
            t_vis = max(t_vis, min(t_due, t_cue) - 0.3)
    global FIRE
    if FIRE is None:
        FIRE = _fire_offsets()
    fo = FIRE.get(seq)
    t_fire = round(t_appear + fo, 3) if fo is not None else None
    x, y, z = pos_at(path, t_due)
    xa, ya, za = pos_at(path, t_vis)
    beat_cue = clock.beat(t_cue)
    bar, pos = clock.bar_pos(beat_cue)
    beat_due = clock.beat(t_due)
    ev = {'id': f'e{idx}', 'kind': kind, 'etype': etype, 'hits': HITS.get(etype, 1),
          't_cue': round(t_cue, 3), 'beat_cue': round(beat_cue, 3), 'bar': bar, 'pos': round(pos, 3),
          't_appear': round(t_appear, 3), 't_visible': round(t_vis, 3), 't_due': round(t_due, 3),
          'beat_due': round(beat_due, 3), 't_first_fire': t_fire,
          'col': e['col'], 'row': e['row'], 'range': e['dist'], 'seq': seq, 'arrival': arrival,
          'run_m': run, 'drop_m': round(-dy, 2) if dy < 0 else 0.0,
          'x_due': round(x, 2), 'y_due': round(y, 2), 'ahead_due': round(z - SPEED * t_due, 2),
          'x_visible': round(xa, 2), 'y_visible': round(ya, 2), 'ahead_visible': round(za - SPEED * t_vis, 2),
          'path': path,
          'staging': {k: rec.get(k) for k in ('staging', 'hidden_at_spawn', 'near_spawn', 'near_action', 'stand',
                                               'support_name', 'framed', 'lintel', 'emerge', 'emerge_t',
                                               'path_inside', 'elevated')}}
    ev['staging']['out_of_nothing'] = bool(nothing(rec, t_appear))
    return ev


def obstacle_events(obstacles, clock, start):
    groups = {}
    for o in obstacles:
        groups.setdefault(round(o['t'], 3), []).append(o)
    out = []
    i = start
    for t, os_ in sorted(groups.items()):
        pills = [o for o in os_ if o['type'] == 'Sidestep']
        places = {o['placement'] for o in pills}
        gate = ('EvenMoreLeft' in places and 'EvenMoreRight' in places) or \
               ('FarLeft' in places and 'FarRight' in places) or ('Left' in places and 'Right' in places)
        beat = clock.beat(t)
        bar, pos = clock.bar_pos(beat)
        for o in os_:
            typ = o['type']
            if typ == 'Sidestep':
                otype = 'pillar'
            elif typ == 'LimboShort':
                otype = 'duck_deep'
            elif typ == 'LimboTall':
                otype = 'duck_shallow'
            else:
                otype = 'other:' + typ
            ev = {'id': f'o{i}', 'kind': 'obstacle', 'otype': otype, 'placement': o['placement'],
                  't': round(t, 3), 't_contact': round(t, 3), 'beat': round(beat, 3), 'bar': bar,
                  'pos': round(pos, 3), 'gate': bool(gate and otype == 'pillar')}
            if otype == 'pillar':
                cx = PILLAR_X.get(o['placement'], 0.0)
                ev['x_center'] = cx
                ev['body_side'] = 'either' if cx == 0 else ('right' if cx < 0 else 'left')
                if gate:
                    ev['body_side'] = 'centre'
            if otype.startswith('duck'):
                ev['underside_m'] = 1.375 if otype == 'duck_deep' else 1.525
            out.append(ev)
            i += 1
    return out


def chart_grid(bpm, start, duration):
    n = int((duration - start) * bpm / 60) + 8
    bt = [round(start + i * 60 / bpm, 3) for i in range(n)]
    return {'bpm': bpm, 'beat_times': bt, 'bars': [{'bar': i // 4, 'beat': i, 't': bt[i]} for i in range(0, n, 4)],
            'beats_per_bar': 4, 'note': 'grid from the chart\'s own tempo section (music grid disagrees)'}


# Charts whose cues do not sit on the music table's tracked grid (measured: under 60% of cues within 0.15 beat of a
# sixteenth or third). Soulbound: the tracked grid is 95 BPM, the chart is written at 100: use the chart's grid.
# Lilith: off both grids (its chart's own beat numbers fall on .61/.91); kept on the music grid and flagged.
CHART_GRID = {'Soulbound': (100.0, 0.0)}
GRID_FLAG = {'Lilith': 'cues do not sit on the music grid or the chart grid; bar/beat positions unreliable, times are fine'}


def assemble(cid, origin, song, duration, enemies, recs, obstacles, music_name, meta):
    m = music_table(music_name)
    if m is None:
        grid = koreography_grid(meta['_chart'], duration)
    else:
        grid = grid_from_music(m)
    meta = {k: v for k, v in meta.items() if k != '_chart'}
    if cid in CHART_GRID:
        grid = chart_grid(*CHART_GRID[cid], duration)
    if cid in GRID_FLAG:
        grid['note'] = GRID_FLAG[cid]
    clock = Clock(grid)
    assert len(enemies) == len(recs), (cid, len(enemies), len(recs))
    evs = []
    for i, (e, r) in enumerate(zip(enemies, recs)):
        assert abs(e['cue'] - r['t']) < 0.01, (cid, i, e['cue'], r['t'])
        evs.append(enemy_event(e, r, clock, i))
    evs += obstacle_events(obstacles, clock, 0)
    evs.sort(key=lambda v: (v.get('t_due', v.get('t_contact')), v['id']))
    if m is None:
        return {'id': cid, 'origin': origin, 'song': song, 'duration': round(duration, 2), 'meta': meta,
                'grid': grid, 'music': None, 'events': evs}
    music = {k: m[k] for k in ('kick', 'snare', 'hats', 'crash', 'bass', 'other', 'vocals', 'mix', 'bar_db',
                               'segments', 'repeat_of', 'structure_events')}
    music['step_t'] = m['step_t']
    music['step_t0'] = m['step_t'][0]
    music['steps_per_beat'] = 4
    music['source'] = f'music/{music_name}.csv, structure/{music_name}.json'
    return {'id': cid, 'origin': origin, 'song': song, 'duration': round(duration, 2), 'meta': meta,
            'grid': grid, 'music': music, 'events': evs}


def koreography_grid(chart, duration):
    """The chart's own Koreography tempo grid (used when the song has not been measured): beats from the tempo
    sections, a bar every four beats from the first."""
    secs = sorted({round(s['startTime'], 4): s for s in chart['meta']['tempoSections']}.items())
    secs = [s for _, s in secs] or [{'startTime': 0.0, 'bpm': 120.0}]
    bt = []
    for i, s in enumerate(secs):
        end = secs[i + 1]['startTime'] if i + 1 < len(secs) else duration + 8 * 60 / s['bpm']
        t = s['startTime']
        while t < end - 1e-6:
            bt.append(round(t, 3))
            t += 60 / s['bpm']
    return {'bpm': secs[0]['bpm'], 'beat_times': bt, 'bars': [{'bar': i // 4, 'beat': i, 't': bt[i]} for i in range(0, len(bt), 4)],
            'beats_per_bar': 4, 'note': 'grid from the chart\'s Koreography tempo sections (song not measured)'}


def build_builtin(scene):
    chart = L.load_chart(scene)
    lay = json.load(open(C.OUT / 'layout' / 'out' / f'{scene}_Hard.json'))
    en = L.enemies_of(chart)
    obst = [{'t': o['t'], 'type': o['type'], 'placement': o['placement']} for o in L.obstacles_of(chart)]
    meta = {'scene': scene, 'difficulty': 'Hard', 'source': f'study/charts/{scene}_Hard.json + layout/out',
            'staging_instrument': 'study layout analyze.py on the decoded first-party GeoSet (static world)', '_chart': chart}
    return assemble(scene, 'builtin', scene, chart['meta']['songLength'], en, lay['enemies'], obst, scene, meta)


def write(d):
    C.PACK.mkdir(parents=True, exist_ok=True)
    p = C.PACK / f"{d['id']}.json"
    json.dump(d, open(p, 'w'), separators=(',', ':'), default=float)
    ne = sum(e['kind'] != 'obstacle' for e in d['events'])
    print(f"{d['id']:28s} {ne:4d} enemies {len(d['events']) - ne:4d} obstacles", flush=True)


def main(scenes=None):
    for s in (scenes or C.LEVELS):
        write(build_builtin(s))
