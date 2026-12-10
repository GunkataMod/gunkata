"""Load and validate a design folder without requiring game data."""
import csv
import json
import math
import re
from pathlib import Path
from .format import (
    Song, Section, Place, Figure, Design, DEFAULT_ENEMIES, DEFAULT_ARRIVALS,
    DEFAULT_BEHAVIOURS, DEFAULT_BEHAVIOUR_FOR_ARRIVAL,
)
COLUMNS = (
    'bar beat t section place figure kind what tier role x y ahead world_z where prop '
    'see_through lean_to anchor anchor_kind arrival seq angle from_side start_x '
    'start_ahead appears_s_before fires_s_from_due az el az_appear dist hidden_share '
    'run_tag note'
).split()
DERIVED = (
    't section place tier world_z start_x start_ahead appears_s_before '
    'fires_s_from_due az el az_appear dist'
).split()
AUTHORED = (
    'bar beat kind what role x y ahead where prop see_through lean_to anchor '
    'anchor_kind arrival seq angle from_side figure run_tag note'
).split()
MOTIFS = 'motif bar beat time_s step_of_figure confidence source status answer note'.split()

def find_design(key_or_path):
    p = Path(key_or_path)
    if p.is_dir() or p.is_absolute() or len(p.parts) > 1:
        return p
    return Path(__file__).resolve().parent.parent / 'levels' / key_or_path / 'design'

def derive(row, design):
    """Reproduce compose.py's E, O, S and bearing formulas."""
    r = dict(row)
    s = design.song
    bar = r['bar']
    beat = r['beat']
    t = s.t(bar, beat)
    r.update(t=round(t, 3),
        section=next((x.name for x in design.sections if x.first <= bar <= x.last), ''),
        place=next((x.key for x in design.places if x.first_bar <= bar <= x.last_bar), ''))
    r['world_z'] = round(t * s.speed + (r.get('ahead', 0) if r['kind'] == 'enemy' else 0), 2)
    if r['kind'] != 'enemy':
        return r
    r['tier'] = design.enemies[r['what']]['tier']
    arrival = design.arrivals[r['arrival']]
    lead = arrival['lead_s'] if 'lead_s' in arrival else arrival['lead_beats'] * s.beat_s
    (x, y, ahead) = (r['x'], r['y'], r['ahead'])
    if r['arrival'] in ('run', 'guard'):
        angle = math.radians(r.get('angle', 0))
        sx = x + r.get('from_side', 0) * 5 * math.sin(angle)
        sa = ahead + 5 * math.cos(angle) + lead * s.speed
    elif r['arrival'] == 'pop':
        (sx, sa) = (x, ahead + lead * s.speed)
    elif r['arrival'] == 'drop':
        (sx, sa) = (x, ahead + 0.5 * s.speed)
    else:
        (sx, sa) = (x, ahead + lead * (s.speed + 10))
    (r['start_x'], r['start_ahead']) = (round(sx, 2), round(sa, 2))
    r['appears_s_before'] = round(lead, 3)
    behaviour = design.behaviours[r['seq']]
    r['fires_s_from_due'] = (
        -lead + behaviour['fires_from_appear_s'] if 'fires_from_appear_s' in behaviour
        else behaviour.get('fires_s_from_due')
    )
    r['az'] = round(math.degrees(math.atan2(x, ahead)), 1)
    r['el'] = round(math.degrees(math.atan2(y + 1.2 - 1.6, math.hypot(x, ahead))), 1)
    r['az_appear'] = round(math.degrees(math.atan2(r['start_x'], r['start_ahead'])), 1)
    r['dist'] = round(math.hypot(x, ahead), 2)
    return r

def _drift(raw, problems):
    """Read song.drift: a list of [beat, seconds] pairs, as Chart(drift=...) takes them."""
    pairs = []
    for item in raw or []:
        try:
            pairs.append((float(item[0]), float(item[1])))
        except (TypeError, ValueError, IndexError):
            problems.append('design.json: drift must be a list of [beat, seconds] pairs.')
            return ()
    return tuple(sorted(pairs))

def _read_design_json(folder, problems, number):
    """Read the song grid and sections."""
    try:
        data = json.loads((folder / 'design.json').read_text(encoding='utf-8'))
        if data.get('schema') != 'gunkata.design/1':
            problems.append('design.json: unknown schema.')
    except (OSError, ValueError) as e:
        problems.append(f'design.json: cannot read file: {e}.')
        data = {}
    sd = data.get('song', {})
    bpm = number(sd.get('bpm'), 'design.json', 1, 'bpm', default=120)
    if bpm <= 0:
        problems.append('design.json: bpm must be positive.')
        bpm = 120
    song = Song(bpm,
        number(sd.get('offset', 0), 'design.json', 1, 'offset', default=0),
        number(sd.get('speed', 3), 'design.json', 1, 'speed', default=3),
        number(sd.get('first_bar', 1), 'design.json', 1, 'first_bar', True, 1),
        number(sd.get('last_bar'), 'design.json', 1, 'last_bar', True, 1),
        _drift(sd.get('drift'), problems))
    sections = []
    for (i, v) in enumerate(data.get('sections', []), 1):
        try:
            sections.append(Section(v['name'], int(v['first']), int(v['last']), v.get('rest', False)))
        except (KeyError, ValueError, TypeError):
            problems.append(f'design.json section {i}: invalid section.')
    return (data, sd, song, sections)

def _read_places(folder, problems, number, read_csv, song, sections):
    """Read the places and validate the tiling."""
    places = []
    columns = 'key first_bar last_bar name kind hue lane_half act anchors note'.split()
    for i, v in enumerate(read_csv(folder / 'places.csv', columns), 2):
        a = number(v.get('first_bar'), 'places.csv', i, 'first_bar', True)
        b = number(v.get('last_bar'), 'places.csv', i, 'last_bar', True)
        lane = number(v['lane_half'], 'places.csv', i, 'lane_half') if v.get('lane_half') else None
        if v.get('kind', '').split(' ')[0].rstrip(',') not in (
            'open', 'tight', 'hall', 'street', 'void', 'side', 'mixed'
        ):
            problems.append(f"places.csv row {i}: unknown kind {v.get('kind', '')}.")
        if a is not None and b is not None:
            anchors = [x.strip() for x in v.get('anchors', '').split(';') if x.strip()]
            places.append(Place(
                v.get('key', ''), a, b, v.get('name', ''), v.get('kind', ''),
                v.get('hue', ''), lane, v.get('act', ''), anchors, v.get('note', ''),
            ))
    for bar in range(song.first_bar, song.last_bar + 1):
        if sum((p.first_bar <= bar <= p.last_bar for p in places)) != 1:
            problems.append(f'places.csv: bar {bar} is in no place or more than one place.')
        if sum((p.first <= bar <= p.last for p in sections)) != 1:
            problems.append(f'design.json: bar {bar} is in no section or more than one section.')
    return places

def _read_loudness(folder, problems, number, read_csv, sd, song, d):
    """Read the loudness class for each bar."""
    loudpath = sd.get('song_map') or sd.get('loudness')
    if not loudpath:
        problems.append('design.json: song needs a loudness file or song map.')
    else:
        path = folder / loudpath
        if path.suffix.lower() == '.json':
            from gunkata.hear.song_map import load_map
            try:
                rows = load_map(path)['rows']
            except (OSError, ValueError) as exc:
                problems.append(f'{loudpath}: cannot read song map: {exc}.')
                rows = []
        else:
            rows = read_csv(path, ['bar', 'loudness_class'])
        for (i, v) in enumerate(rows, 2):
            bar = number(v.get('bar'), str(loudpath), i, 'bar', True)
            if v.get('loudness_class') not in ('quiet', 'mid', 'loud'):
                problems.append(f'{loudpath} row {i}: unknown loudness class.')
            if bar is not None:
                d.loudness[bar] = v.get('loudness_class', '')
        for bar in range(song.first_bar, song.last_bar + 1):
            if bar not in d.loudness:
                problems.append(f'{loudpath}: missing bar {bar}.')

def _read_bars(folder, problems, notes, number, read_csv, song, d):
    """Read and derive each authored row."""
    mismatches = []
    for (i, v) in enumerate(read_csv(folder / 'bars.csv', ['bar', 'beat', 'kind', 'what']), 2):
        if v.get('kind') == 'reload':
            continue
        r = dict(v)
        bar = number(v.get('bar'), 'bars.csv', i, 'bar', True)
        beat = number(v.get('beat'), 'bars.csv', i, 'beat')
        if bar is None or beat is None:
            continue
        r.update(bar=bar, beat=beat)
        if not song.first_bar <= bar <= song.last_bar:
            problems.append(f'bars.csv row {i}: bar {bar} is outside the song.')
        if not 1 <= beat < 5:
            problems.append(f'bars.csv row {i}: beat must be at least 1 and less than 5.')
        elif abs(beat * 4 - round(beat * 4)) > 1e-08:
            notes.append(f'bars.csv row {i}: beat is not a quarter beat.')
        kind = r.get('kind')
        valid = True
        if kind not in ('enemy', 'obstacle', 'setpiece'):
            problems.append(f'bars.csv row {i}: unknown kind {kind}.')
            continue
        if not r.get('what'):
            problems.append(f'bars.csv row {i}: missing what.')
            valid = False
        if kind == 'enemy':
            for key in ('role', 'anchor', 'anchor_kind', 'arrival'):
                if not r.get(key):
                    problems.append(f'bars.csv row {i}: missing {key}.')
                    valid = False
            for key in ('x', 'y', 'ahead', 'angle', 'from_side'):
                r[key] = number(v.get(key) or ('0' if key in ('angle', 'from_side') else None), 'bars.csv', i, key)
                if r[key] is None:
                    valid = False
            if r.get('what') not in d.enemies:
                problems.append(f"bars.csv row {i}: unknown enemy {r.get('what')}.")
                valid = False
            if r.get('arrival') not in d.arrivals:
                problems.append(f"bars.csv row {i}: unknown arrival {r.get('arrival')}.")
                valid = False
            r['seq'] = r.get('seq') or d.default_behaviour.get(r.get('arrival'), '')
            if r['seq'] not in d.behaviours:
                problems.append(f"bars.csv row {i}: unknown seq {r['seq']}.")
                valid = False
        elif kind == 'obstacle':
            if r.get('what') not in ('pillar', 'duck', 'bow', 'gate'):
                problems.append(f"bars.csv row {i}: unknown obstacle {r.get('what')}.")
                valid = False
            if r.get('what') == 'pillar' and r.get('where') not in ('L', 'R', 'C', 'EL', 'ER'):
                problems.append(f"bars.csv row {i}: unknown pillar where {r.get('where')}.")
                valid = False
            val = r.get('see_through', '').lower()
            if val not in ('', 'true', 'false', '1', '0', 'yes', 'no'):
                problems.append(f'bars.csv row {i}: invalid see_through.')
            r['see_through'] = val in ('true', '1', 'yes')
        elif not r.get('note'):
            problems.append(f'bars.csv row {i}: missing note.')
        if not valid:
            continue
        try:
            r = derive(r, d)
        except (KeyError, TypeError, ValueError) as e:
            problems.append(f'bars.csv row {i}: invalid arrival or behaviour: {e}.')
            continue
        for col in DERIVED:
            if v.get(col, '') == '':
                continue
            actual = r.get(col)
            try:
                tolerance = 1e-06 if col == 'fires_s_from_due' else 0.011
                differs = actual is None or abs(float(v[col]) - float(actual)) > tolerance
            except (ValueError, TypeError):
                differs = str(actual) != v[col]
            if differs:
                mismatches.append(f'derived column {col} at {bar}.{beat:g}: file {v[col]}, recomputed {actual}')
        if r.get('hidden_share'):
            r['hidden_share'] = number(r['hidden_share'], 'bars.csv', i, 'hidden_share')
        d.rows.append(r)
    d.rows.sort(key=lambda r: (r['t'], r['kind'] != 'obstacle'))
    notes.extend(mismatches[:20])
    if len(mismatches) > 20:
        notes.append(f'{len(mismatches) - 20} more derived column differences.')
    if not d.rows:
        notes.append('bars.csv has no rows.')

def _read_motifs(folder, problems, number, read_csv, song, d):
    """Read the motif statements."""
    for (i, v) in enumerate(read_csv(folder / 'motifs.csv', MOTIFS), 2):
        bar = number(v.get('bar'), 'motifs.csv', i, 'bar', True)
        beat = number(v.get('beat'), 'motifs.csv', i, 'beat')
        tm = number(v.get('time_s'), 'motifs.csv', i, 'time_s')
        if bar is None or beat is None or tm is None:
            continue
        if v.get('answer') and (not song.first_bar <= bar <= song.last_bar or not 1 <= beat < 5):
            problems.append(f'motifs.csv row {i}: answer is outside the song.')
        if v.get('answer') not in ('', 'punch', 'shoot', 'dodge', 'any'):
            problems.append(f'motifs.csv row {i}: unknown answer.')
        v.update(bar=bar, beat=beat, time_s=tm)
        d.motifs.append(v)

def _read_identity(problems, markdown, d):
    """Read the identity prose and numbers."""
    identity = markdown('identity.md')
    block = re.search('```json\\s*(.*?)\\s*```', identity, re.S)
    if block:
        try:
            d.identity['numbers'] = json.loads(block.group(1))
        except ValueError:
            problems.append('identity.md: invalid JSON block.')
    else:
        problems.append('identity.md: missing JSON block.')
    identity = re.sub(r'<!--.*?-->', '', identity, flags=re.S)
    clean = re.sub('```json\\s*.*?\\s*```', '', identity, flags=re.S)
    for match in re.finditer('^##\\s+(.+?)\\s*\\n(.*?)(?=^##\\s|\\Z)', clean, re.M | re.S):
        d.identity['sections'][match.group(1).strip()] = match.group(2).strip()

def _read_palette(markdown, d):
    """Read the figure palette."""
    palette = markdown('palette.md')
    for match in re.finditer('^##\\s+(.+?)\\s*\\n(.*?)(?=^##\\s|\\Z)', palette, re.M | re.S):
        values = {}
        prose = []
        for line in match.group(2).strip().splitlines():
            m = re.match('-\\s*(use|stands in|comes out of|ladder|also):\\s*(.*)', line, re.I)
            if m:
                values[m.group(1).lower()] = m.group(2)
            else:
                prose.append(line)
        d.palette.append(Figure(
            match.group(1).strip(), values.get('use', ''), values.get('stands in', ''),
            values.get('comes out of', ''), values.get('ladder', ''), '\n'.join(prose).strip(),
            tuple(x.strip() for x in values.get('also', '').split(';') if x.strip()),
        ))

def load_design(folder):
    folder = Path(folder)
    problems = []
    notes = []

    def read_csv(path, required):
        try:
            with path.open(newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                fields = reader.fieldnames or []
                for name in required:
                    if name not in fields:
                        problems.append(f'{path.name}: missing required column {name}.')
                return list(reader)
        except (OSError, csv.Error, UnicodeError) as e:
            problems.append(f'{path.name}: cannot read file: {e}.')
            return []

    def number(value, path, row, name, integer=False, default=None):
        try:
            n = float(value)
            if not math.isfinite(n) or (integer and (not n.is_integer())):
                raise ValueError()
            return int(n) if integer else n
        except (TypeError, ValueError):
            problems.append(f'{path} row {row}: {name} must be a number.')
            return default
    (data, sd, song, sections) = _read_design_json(folder, problems, number)
    places = _read_places(folder, problems, number, read_csv, song, sections)
    d = Design(folder,
        data.get('key', ''),
        data.get('title', ''),
        data.get('level_kind', 'open'),
        song,
        sections,
        places,
        data.get('enemies', DEFAULT_ENEMIES),
        data.get('arrivals', DEFAULT_ARRIVALS),
        data.get('behaviours', DEFAULT_BEHAVIOURS),
        data.get('default_behaviour', DEFAULT_BEHAVIOUR_FOR_ARRIVAL),
        data.get('rules', {}),
        {},
        [],
        [],
        {'sections': {}, 'numbers': {}},
        [],
        problems,
        notes)
    _read_loudness(folder, problems, number, read_csv, sd, song, d)
    _read_bars(folder, problems, notes, number, read_csv, song, d)
    _read_motifs(folder, problems, number, read_csv, song, d)

    def markdown(name):
        try:
            return (folder / name).read_text(encoding='utf-8')
        except (OSError, UnicodeError) as e:
            problems.append(f'{name}: cannot read file: {e}.')
            return ''
    _read_identity(problems, markdown, d)
    _read_palette(markdown, d)
    return d

def write_bars_csv(design, path, rows=None):
    rows = design.rows if rows is None else rows
    columns = list(COLUMNS)
    for row in rows:
        for key in row:
            if key not in columns:
                columns.append(key)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
