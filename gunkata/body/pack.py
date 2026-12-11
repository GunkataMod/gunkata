"""Pack charts for the body model.

Top level: id, origin, song, duration, meta, grid, music, and sorted events.
Grid contains bpm, beat_times and bar starts. Music contains optional onset strengths,
step times, bar loudness and structure. Enemy events carry identity, type, hits,
cue/appearance/visibility/due/fire times, grid placement, arrival, position and a
world-metre path [time, x, y, z]. Obstacle events carry type, placement, contact
time, body side and gate or duck dimensions. Design events also carry staging and
source row tags. ZIP staging, scenery occlusion and support cannot be filled without
a local study: python3 -m gunkata study, not yet available. ZIP visibility uses only
spawn and 17 m fog. Built-in chart readers need that local study and are omitted.
Song maps contain symbolic observations, not measured onset strengths or repeat
similarities; those unavailable fields stay empty.
"""
import json
import math
from pathlib import Path
import zipfile

import numpy as np

from gunkata.design import load_design

SPEED, FOG = 3.0, 17.0
ETYPE = {'grunt': 'Normal', 'elite': 'Tough', 'brute': 'ChuckNorris', 'ghost': 'Normal'}
HITS = {'grunt': 1, 'elite': 2, 'brute': 4, 'ghost': 1}
GAME_SEQ = {'def': '__DefaultEnemySequence', 'rfs': 'Run Forward_Shoot', 'nofire': 'Run Forward_NoFire',
            'bs': 'BeatSpawn_Stationary', 'drop': '__RobotLand', 'rideLate': 'Rider_BeatFire', 'rideBeat': \
                'Rider_BeatFire', 'shield': '__DefaultShieldRun'}
PILLAR_X = {'L': -0.375, 'R': 0.375, 'EL': -0.7, 'ER': 0.7, 'C': 0.0}
PLACE = {'L': 'Left', 'R': 'Right', 'EL': 'EvenMoreLeft', 'ER': 'EvenMoreRight', 'C': 'Center'}


def pos(path, t):
    if t <= path[0][0]:
        return path[0][1:]
    for a, b in zip(path, path[1:]):
        if a[0] <= t <= b[0]:
            f = (t - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 1
            return [a[i] + (b[i] - a[i]) * f for i in (1, 2, 3)]
    return path[-1][1:]


def convert(rows, drop=lambda r: False, patch=lambda r: r):
    ev, n = [], 0
    for r in rows:
        if drop(r):
            continue
        r = patch(dict(r))
        t = r['t']
        tag = {'bar': r['bar'], 'beat': r['beat'], 'figure': r.get('figure'), 'what': r['what'], 'role': r.get('role')}
        if r['kind'] == 'enemy':
            x, y, ahead = r['x'], float(r['y']), r['ahead']
            z = SPEED * t + ahead
            arr, sq = r['arrival'], r['seq']
            guard = arr == 'guard' or r['what'] == 'jackal'     # a shield man is a guard however he arrives
            st = {'hidden_at_spawn': 0.0, 'near_spawn': 1.0, 'lintel': False, 'emerge_t': None, 'stand': 'ground',
                  'staging': 'near-structure', 'out_of_nothing': False}
            ta = t - r['appears_s_before']
            if arr == 'pop':
                path = [[ta, x, y, z]]
                arrival = 'pops_in'
                st.update(stand='facade' if y > 0.5 else 'ground', staging='by-structure')
            elif arr == 'drop':
                path = [[ta, x, y + 4.0, z], [t, x, y, z]]
                arrival = 'drops'
                st.update(hidden_at_spawn=1.0, emerge_t=0.1, staging='hidden-drop', lintel=True)
            else:
                path = [[ta, r['start_x'], y, SPEED * ta + r['start_ahead']], [t, x, y, z]]
                arrival = 'rides' if arr == 'rider' else 'runs_in'
                st.update(staging='hidden-run' if arr == 'run' else 'open+run')
            fire = (t + r['fires_s_from_due']) if r.get('fires_s_from_due') is not None else None
            kind = 'guard' if guard else 'enemy'
            etype = 'Shield' if kind == 'guard' else ETYPE[r['what']]
            hits = 1 if kind == 'guard' else HITS[r['what']]
            tv = ta
            if pos(path, tv)[2] - SPEED * tv > FOG:
                while pos(path, tv)[2] - SPEED * tv > FOG and tv < t:
                    tv += 0.02
            if st['emerge_t'] is not None:
                tv = max(tv, ta + st['emerge_t'])
            xv, yv, zv = pos(path, tv)
            ev.append({'id': f'e{n}', 'kind': kind, 'etype': etype, 'hits': hits, 't_cue': t, 't_appear': ta,
                       't_first_fire': fire, 't_visible': tv, 't_due': t, 'col': round(x / 3.0), 'row': \
                           int(round(y / 4)),
                       'range': 'Near' if ahead < 6 else 'Middle', 'seq': GAME_SEQ[sq], 'arrival': arrival,
                       'run_m': 5.0 if arrival == 'runs_in' else 0.0, 'drop_m': 4.0 if arrival == 'drops' else 0.0,
                       'x_due': x, 'y_due': y, 'ahead_due': ahead, 'x_visible': xv, 'y_visible': yv,
                       'ahead_visible': zv - SPEED * tv, 'path': path, 'staging': st, 'gen': tag})
        elif r['kind'] == 'obstacle':
            w = r['what']
            if w in ('pillar', 'gate'):
                for p in ([r['where']] if w == 'pillar' else ['EL', 'ER']):
                    ev.append({'id': f'o{n}', 'kind': 'obstacle', 'otype': 'pillar', 'placement': PLACE[p],
                               'x_center': PILLAR_X[p], 't': t, 't_contact': t, 'gate': w == 'gate',
                               'body_side': 'centre' if w == 'gate' else ('right' if PILLAR_X[p] < 0 else \
                                   'left'), 'gen': tag})
                    n += 1
            else:
                deep = w == 'duck'
                ev.append({'id': f'o{n}', 'kind': 'obstacle', 'otype': 'duck_deep' if deep else 'duck_shallow',
                           'placement': 'Center', 'underside_m': 1.375 if deep else 1.525, 't': t, 't_contact': t,
                           'gate': False, 'gen': tag})
        n += 1
    ev.sort(key=lambda e: (e.get('t_due', e.get('t_contact')), e['id']))
    return ev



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




ZIP_PILLAR_X = {"Center": 0.0, "Left": -0.375, "Right": 0.375, "FarLeft": -0.6,
            "FarRight": 0.6, "EvenMoreLeft": -0.7, "EvenMoreRight": 0.7}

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
                cx = ZIP_PILLAR_X.get(o['placement'], 0.0)
                ev['x_center'] = cx
                ev['body_side'] = 'either' if cx == 0 else ('right' if cx < 0 else 'left')
                if gate:
                    ev['body_side'] = 'centre'
            if otype.startswith('duck'):
                ev['underside_m'] = 1.375 if otype == 'duck_deep' else 1.525
            out.append(ev)
            i += 1
    return out



def chart_grid(bpm, start, duration, first_bar=0):
    """Build a constant-tempo grid when no tracked music grid is supplied."""
    n = max(2, int((duration - start) * bpm / 60) + 8)
    bt = [round(start + i * 60 / bpm, 3) for i in range(n)]
    bars = [{'bar': first_bar + i // 4, 'beat': i, 't': bt[i]} for i in range(0, n, 4)]
    return {'bpm': bpm, 'beat_times': bt, 'bars': bars, 'beats_per_bar': 4}



def due_marks(path):
    """Designer's due times a level recorded for enemies it gave a spawn lead of their own (`gunkata_due.pw_meta` in
    the ZIP, or a sidecar '<zip name without .zip>.due.json' beside it in the same format, for a level that keeps its
    ZIP to the members known to load): {(cue, 'col,row', sequence): due}. Empty for a level with neither."""
    rows = None
    try:
        with zipfile.ZipFile(path) as archive:
            if 'gunkata_due.pw_meta' in archive.namelist():
                rows = json.loads(archive.read('gunkata_due.pw_meta'))['due']
    except (OSError, ValueError, KeyError, zipfile.BadZipFile):
        return {}
    if rows is None:
        side = Path(str(path)[:-4] + '.due.json') if str(path).endswith('.zip') else None
        if not side or not side.exists():
            return {}
        try:
            rows = json.loads(side.read_text())['due']
        except (OSError, ValueError, KeyError):
            return {}
    return {(round(r['cue'], 3), r['placement'], r['seq']): r['due'] for r in rows}


def zip_grid(path, scene, bpm):
    """The level's own beat grid: its tempo sections (start sample and samples a beat over the soundtrack's
    sample rate), so beats fall where the game puts them. Falls back to a grid from zero when unreadable."""
    try:
        from tools.preview_scene import chart_name, record
        with zipfile.ZipFile(path) as archive:
            sections = record(archive, chart_name(scene.level, None) + '.pw_event').get('tempoSections') or []
            header = archive.read(scene.level['songLocation'])[:64]
        at = header.find(b'\x01vorbis') + 12
        rate = int.from_bytes(header[at:at + 4], 'little') if at >= 12 else 0
        if not sections or rate <= 0:
            return chart_grid(bpm, 0, scene.duration)
        bt = []
        for i, sec in enumerate(sections):
            t0, step = sec['startSample'] / rate, sec['samplesPerBeat'] / rate
            end = sections[i + 1]['startSample'] / rate if i + 1 < len(sections) else scene.duration + 8 * step
            n = 0
            while t0 + n * step < end - 1e-6:
                bt.append(round(t0 + n * step, 4))
                n += 1
        if len(bt) < 2:
            return chart_grid(bpm, 0, scene.duration)
        bars = [{'bar': i // 4, 'beat': i, 't': bt[i]} for i in range(0, len(bt), 4)]
        return {'bpm': bpm, 'beat_times': bt, 'bars': bars, 'beats_per_bar': 4}
    except (KeyError, ValueError, OSError, zipfile.BadZipFile, TypeError):
        return chart_grid(bpm, 0, scene.duration)


def grid_from_song_map(music):
    """Use each tracked bar's actual start and end to reconstruct quarter beats."""
    bars = music.get('grid', [])
    if not bars:
        return None
    times = []
    starts = []
    for bar in bars:
        starts.append({'bar': bar['bar'], 'beat': len(times), 't': bar['start']})
        width = (bar['end'] - bar['start']) / 4
        times.extend(round(bar['start'] + width * step, 3) for step in range(4))
    return {'bpm': music['bpm'], 'beat_times': times, 'bars': starts, 'beats_per_bar': 4}

def music_fields(music):
    """Translate the available song-map observations without inventing strengths."""
    fields = {k: [] for k in ('kick', 'snare', 'hats', 'crash', 'bass', 'other', 'vocals',
                               'mix', 'step_t', 'bar_db', 'segments', 'repeat_of', 'structure_events')}
    if music is None:
        return fields
    rows = music.get('rows', [])
    if rows:
        ref = music.get('loud_ref_db', 0)
        fields['bar_db'] = [None] * (max(r['bar'] for r in rows) + 1)
        for row in rows:
            fields['bar_db'][row['bar']] = row['loudness_db'] - ref
    fields['segments'] = [{'startBar': s['first'], 'endBar': s['last'] + 1, 'label': s['letter']}
                          for s in music.get('sections', [])]
    return fields


def music_from_loudness(design):
    """Convert the design's bar classes and sections to music observations."""
    levels = {'quiet': -12, 'mid': -6, 'loud': 0}
    return {'rows': [{'bar': bar, 'loudness_db': levels[value]} for bar, value in sorted(design.loudness.items())],
            'loud_ref_db': 0,
            'sections': [{'first': s.first, 'last': s.last, 'letter': s.name} for s in design.sections]}


def from_design(design, music=None):
    """Convert a loaded design or design folder to a pack chart."""
    if isinstance(design, (str, Path)):
        design = load_design(design)
    if design.problems:
        raise ValueError('Invalid design: ' + '; '.join(design.problems))
    source = 'song map' if music is not None else False
    if music is None:
        data = json.loads((design.folder / 'design.json').read_text(encoding='utf-8'))
        map_name = data.get('song', {}).get('song_map')
        path = design.folder / map_name if map_name else None
        if path and path.suffix.lower() == '.json' and path.exists():
            from gunkata.hear.song_map import load_map
            music = load_map(path)
            source = 'song map'
        elif design.loudness:
            music = music_from_loudness(design)
            source = 'loudness classes'
    song = design.song
    duration = song.t(song.last_bar + 1)
    grid = (grid_from_song_map(music) if music else None) or chart_grid(song.bpm, song.offset, duration, 1)
    return {'id': design.key, 'origin': 'paper', 'song': design.title, 'duration': duration,
            'meta': {'paper': True, 'music_available': source}, 'grid': grid,
            'music': music_fields(music), 'events': convert(design.rows)}


def from_zip(path, music=None):
    """Convert a built ZIP; staging and occlusion are unavailable without a study."""
    from tools.preview_scene import Scene, record      # only a ZIP needs the renderer's reader
    scene = Scene(path, encounters=True)
    bpm = float(scene.level.get('tempo') or 120)
    grid = (grid_from_song_map(music) if music else None) or zip_grid(path, scene, bpm)
    clock = Clock(grid)
    with zipfile.ZipFile(path) as archive:
        dictionary = record(archive, scene.level['sequenceDictionary'])
    fire = {}
    for seq in dictionary['sequences']:
        times = [float(a['properties'].get('SequenceStartTime', 0)) for a in seq['enemySequence']
                 if a['enemyAction'] in ('EnemyActionFire', 'EnemyActionAimAndFire')]
        fire[seq['name']] = min(times) if times else None
    hits = {'Tough': 2, 'ChuckNorris': 4, 'Minigun Turret': 3, 'Boss': 8}
    kinds = {'Shield': 'guard', 'FlyingBomb': 'bomb', 'Mounted Enemy': 'rider',
             'Normal Turret': 'turret', 'Minigun Turret': 'turret', 'Boss': 'boss'}
    pop_lead = max(1, math.ceil(.5 / (60 / bpm) - .05))     # Chart.pop_lead
    marks = due_marks(path)
    events = []
    obs = []
    for row in scene.beat_data:
        cue = float(row['time'])
        for o in list(row['obstacles']) + list(row.get('dynamicObstacles', [])):
            obs.append({'t': cue, 'type': o['type'], 'placement': o.get('placement', 'Center')})
        for target in row['targets']:
            seq = target['enemySequence']
            typ = target['enemyType']
            kind = kinds.get(typ, 'enemy')
            lead = scene.target_leads.get(seq, 0)
            spawn = cue - lead
            moves = scene.target_moves.get(seq, ())
            rels = {0.0, lead}
            for start, dur, _, _ in moves:
                rels.update(v for v in (start, start + dur) if 0 <= v <= lead)
            path_points = []
            for rel in sorted(rels):
                point, _ = scene.target_place(target, cue, spawn + rel)
                path_points.append([round(spawn + rel, 3)] + [round(float(v), 2) for v in point])
            dx = path_points[-1][1] - path_points[0][1]
            dz = path_points[-1][3] - path_points[0][3]
            run = round(math.hypot(dx, dz), 2)
            dy = path_points[-1][2] - path_points[0][2]
            arrival = ('flies' if kind == 'bomb' else 'rides' if kind == 'rider' else
                       'drops' if dy < -1.5 else 'rises' if dy > 1 else 'runs_in' if run > .75 else
                       'pops_in' if seq.startswith('BeatSpawn') else 'stands')
            # A drop (__RobotLand) is cued pop_lead beats before its written beat like a pop-in (Chart.foe), lands
            # 0.28 s after the cue and is shot on the written beat: its due is that beat, not the cue (take 7 fix:
            # its arrival reads 'drops', which used to fall through to due = cue, 0.8 s early at 150 BPM).
            if kind != 'guard' and (arrival in ('pops_in', 'stands') or seq.startswith('__RobotLand')):
                if (round(cue, 3), target['placement'], seq) in marks:
                    due = marks[(round(cue, 3), target['placement'], seq)]     # a lead of its own, recorded
                elif seq.startswith(('BeatSpawn', '__RobotLand')):
                    # Chart.foe wrote the cue pop_lead beats before the designer's beat; the ZIP does not record
                    # the lead, so the chart's default at this tempo stands (no level sets its own). The designer's
                    # time keeps an off-grid (measured) note where it was put.
                    due = clock.time(clock.beat(cue) + pop_lead)
                else:
                    due = cue       # written on the designer's time; only its appearance runs ahead
            else:
                due = cue
            vis = spawn
            for _ in range(400):
                if pos(path_points, vis)[2] - SPEED * vis <= FOG:
                    break
                vis += .02
            else:
                vis = spawn
            x, y, z = pos(path_points, due)
            xv, yv, zv = pos(path_points, vis)
            beat = clock.beat(cue)
            bar, bp = clock.bar_pos(beat)
            col, rownum = (int(float(v)) for v in target['placement'].split(','))
            ft = fire.get(seq)
            events.append({'id': 'e' + str(len(events)), 'kind': kind, 'etype': typ, 'hits': hits.get(typ, 1),
                           't_cue': round(cue, 3), 'beat_cue': round(beat, 3), 'bar': bar, 'pos': round(bp, 3),
                           't_appear': round(spawn, 3), 't_visible': round(vis, 3), 't_due': round(due, 3),
                           'beat_due': round(clock.beat(due), 3), 't_first_fire': round(spawn + ft, 3) if ft \
                               is not None else None,
                           'col': col, 'row': rownum, 'range': target['distance'], 'seq': seq, 'arrival': arrival,
                           'run_m': run, 'drop_m': round(max(0, -dy), 2), 'x_due': round(x, 2), 'y_due': round(y, 2),
                           'ahead_due': round(z - SPEED * due, 2), 'x_visible': round(xv, 2), 'y_visible': round(yv, 2),
                           'ahead_visible': round(zv - SPEED * vis, 2), 'path': path_points})
    events += obstacle_events(obs, clock, 0)
    events.sort(key=lambda e: (e.get('t_due', e.get('t_contact')), e['id']))
    return {'id': Path(path).stem, 'origin': 'ours', 'song': scene.level.get('sceneDisplayName'),
            'duration': scene.duration, 'meta': {'zip': str(path), 'title': scene.level.get('sceneDisplayName'),
            'tempo': bpm, 'music_available': music is not None, 'staging_available': False},
            'grid': grid, 'music': music_fields(music), 'events': events}


def load(path_or_dict):
    """Load pack JSON or accept an already loaded chart."""
    if isinstance(path_or_dict, dict):
        return path_or_dict
    return json.loads(Path(path_or_dict).read_text(encoding='utf-8'))


def save(chart, path):
    """Write a pack chart as JSON."""
    Path(path).write_text(json.dumps(chart, separators=(',', ':')), encoding='utf-8')
