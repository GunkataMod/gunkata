"""Measure how a chart moves the player, in the same terms for built-in charts and ours.

    python3 tools/flow_metrics.py "local-scenes/Scene.zip" [more.zip ...] [--official DIR]

Each row is printed beside the 10th percentile, median and 90th percentile of the built-in Hard
charts. Those reference figures are statistics kept in `tools/official_study/flow_reference.json`,
so the comparison works from a fresh clone. `--official` points at a folder of decoded built-in
charts (JSON with a `beats` list) and measures them again instead; `--write-reference` saves the
result. The charts themselves are game data and are not part of this repository.
"""
import argparse
import glob
import json
from pathlib import Path
from statistics import median
import zipfile

REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
REFERENCE = Path(__file__).resolve().parent / 'official_study' / 'flow_reference.json'
# What each row means, printed under the table.
LEGEND = {
    'enemies/min': 'enemies over the whole length of the song',
    'strike share %': 'share of enemies that are shield guards (struck, not shot)',
    'body moves/min': 'moments with a pillar or a bar, a minute',
    'raised share %': 'share of shot enemies more than 2 m up',
    'aim swing, deg (median)': 'angle the aim turns between shots two beats apart or less',
    'big swings % (>40 deg)': 'share of those turns over 40 degrees',
    'strike groups': 'runs of guards that end at a shot',
    'strikes per group': 'guards in such a run, on average',
    'strikes handed to a shot %': 'share of those runs with the shot within two beats of the last guard',
    'shot/strike switches/min': 'changes between shooting and striking, a minute',
    'rest bars % (no enemy)': "share of four-beat bars, first cue to last, with no enemy in them "
                              "(charting.md's \"one bar in five\"; bars count from the first cue, "
                              "because the song's bar lines are not in the ZIP)",
    'long gaps % (2+ bars)': 'share of the song inside gaps of two bars or more with no enemy and no obstacle',
    'distinct bar shapes/min': 'different one-bar patterns of timing, action and side, a minute',
    'longest gap, s': 'longest time with no enemy and no obstacle',
}


def events_from_zip(path):
    with zipfile.ZipFile(path) as archive:
        level = json.loads(archive.read('level.pw'))
        rows = json.loads(archive.read(level['maps'][0] + '.pw_beat'))['beatData']
        bpm = float(level['tempo'])
        length = float(level['songLength'])
    events = []
    for row in rows:
        time = float(row['time'])
        for target in row['targets']:
            column, level_row = (int(v) for v in target['placement'].split(','))
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            events.append(_enemy(time, target['enemyType'], column, level_row, offset, target['distance']))
        for obstacle in (*row['obstacles'], *row.get('dynamicObstacles', ())):
            events.append({'time': time, 'kind': 'move', 'duck': obstacle['type'] != 'Sidestep'})
    return events, bpm, length


def events_from_official(path):
    data = json.loads(Path(path).read_text())
    meta = data['meta']
    events = []
    for row in data['beats']:
        for target in row['targets']:
            events.append(_enemy(row['time'], target['enemyType'], *target['placement'], target['offset'],
                                 target['distance']))
        for obstacle in (*row['obstacles'], *row['dynamicObstacles']):
            events.append({'time': row['time'], 'kind': 'move', 'duck': obstacle['type'] != 'Sidestep'})
    return events, meta['tempoSections'][-1]['bpm'], meta['songLength']


def _enemy(time, kind, column, row, offset, distance):
    return {'time': time, 'kind': 'strike' if kind == 'Shield' else 'shot', 'type': kind,
            'x': column * 3 + offset[0], 'y': row * 4 + offset[1], 'ahead': REACH[distance] + offset[2]}


def metrics(events, bpm, length):
    """Numbers that describe flow. Angles are what the aiming hand has to cover."""
    from math import atan2, degrees

    events = sorted(events, key=lambda e: e['time'])
    beat = 60 / bpm
    shots = [e for e in events if e['kind'] == 'shot' and e['type'] not in ('Mounted Enemy', 'FlyingBomb')]
    strikes = [e for e in events if e['kind'] == 'strike']
    moves = [e for e in events if e['kind'] == 'move']
    enemies = [e for e in events if e['kind'] != 'move']
    result = {}
    result['enemies/min'] = len(enemies) * 60 / length
    result['strike share %'] = 100 * len(strikes) / max(1, len(enemies))
    result['body moves/min'] = len({m['time'] for m in moves}) * 60 / length
    result['raised share %'] = 100 * sum(e['y'] > 2 for e in shots) / max(1, len(shots))

    def bearing(e):
        return degrees(atan2(e['x'], max(e['ahead'], 1))), degrees(atan2(e['y'] - 1.4, max(e['ahead'], 1)))

    turns = []
    for a, b in zip(shots, shots[1:]):
        if b['time'] - a['time'] <= 2 * beat + 1e-6:
            (ax, ay), (bx, by) = bearing(a), bearing(b)
            turns.append(((bx - ax) ** 2 + (by - ay) ** 2) ** .5)
    result['aim swing, deg (median)'] = median(turns) if turns else 0
    result['big swings % (>40 deg)'] = 100 * sum(t > 40 for t in turns) / max(1, len(turns))
    # Hand-offs: how often a group of strikes leads straight into a shot, and a shot run into a strike.
    groups, current = [], []
    for e in enemies:
        if e['kind'] == 'strike':
            current.append(e)
        elif current:
            groups.append((current, e))
            current = []
    handed = sum(1 for group, nxt in groups if nxt['time'] - group[-1]['time'] <= 2 * beat + 1e-6)
    result['strike groups'] = len(groups)
    result['strikes per group'] = (sum(len(g) for g, _ in groups) / len(groups)) if groups else 0
    result['strikes handed to a shot %'] = 100 * handed / max(1, len(groups))
    # Alternation between the two kinds of action per minute: the kata feel.
    kinds = [e['kind'] for e in enemies]
    result['shot/strike switches/min'] = sum(a != b for a, b in zip(kinds, kinds[1:])) * 60 / length
    # Rest bars: bars with no enemy between the first cue and the last. Obstacles alone do not fill a bar.
    start = events[0]['time'] if events else 0
    span = int((events[-1]['time'] - start) / (4 * beat) + 1e-6) + 1 if events else 0
    busy = {int((e['time'] - start) / (4 * beat) + 1e-6) for e in enemies}
    result['rest bars % (no enemy)'] = 100 * (span - len(busy)) / max(1, span)
    # Long gaps: share of the song inside gaps of two bars or more with nothing to do at all.
    times = sorted({e['time'] for e in events})
    gaps = [b - a for a, b in zip(times, times[1:]) if b - a >= 8 * beat - 1e-6]
    result['long gaps % (2+ bars)'] = 100 * sum(gaps) / length
    # Variety: how many different one-bar rhythm+action shapes the chart uses per minute.
    shapes = set()
    bars = {}
    for e in events:
        index = int((e['time'] - start) / (4 * beat) + 1e-6)
        step = round(((e['time'] - start) / beat - index * 4) * 2)
        side = 'c' if e['kind'] == 'move' or abs(e['x']) < 1 else ('l' if e['x'] < 0 else 'r')
        bars.setdefault(index, []).append((step, e['kind'][0], side, e.get('y', 0) > 2))
    for cells in bars.values():
        shapes.add(tuple(sorted(cells)))
    result['distinct bar shapes/min'] = len(shapes) * 60 / length
    longest = max((b - a for a, b in zip(times, times[1:])), default=0)
    result['longest gap, s'] = longest
    return result


def measure_official(folder):
    """Percentiles of every metric over the built-in Hard charts in `folder`, as a reference record."""
    rows = []
    for path in sorted(glob.glob(str(Path(folder) / '*_Hard.json'))):
        events, bpm, length = events_from_official(path)
        if length > 100 and sum(e['kind'] != 'move' for e in events) > 60 and bpm < 400:
            rows.append(metrics(events, bpm, length))
    if not rows:
        raise ValueError(f'No built-in Hard charts (*_Hard.json) found in {folder}.')
    reference = {}
    for key in rows[0]:
        values = sorted(row[key] for row in rows)
        reference[key] = [round(values[len(values) // 10], 2), round(median(values), 2),
                          round(values[-1 - len(values) // 10], 2)]
    return {
        'about': 'Percentiles of the flow metrics over the built-in Pistol Whip 1.6.0.2 Hard charts. '
                 'Statistics only: no chart content. Produced by '
                 '`python3 tools/flow_metrics.py --official DIR --write-reference` from decoded charts, '
                 'with the same metrics() that measures a level.',
        'charts': len(rows),
        'selection': 'every *_Hard chart longer than 100 s with more than 60 enemies and a tempo under 400 BPM',
        'columns': ['10th percentile', 'median', '90th percentile'],
        'metrics': reference,
    }


def load_reference(path=REFERENCE):
    return json.loads(Path(path).read_text())


def table(results, reference):
    """The printed report: one row per metric, the reference beside it, then what each row means."""
    figures = reference.get('metrics', {})
    keys = list(results[0][1]) if results else list(figures)
    width = max(len(key) for key in keys)
    lines = [' ' * width + ' ' + ' '.join(f'{name[:14]:>15}' for name, _ in results)
             + '    built-in Hard: 10th  median  90th']
    for key in keys:
        line = f'{key:<{width}}' + ''.join(f'{values[key]:>16.1f}' for _, values in results)
        if key in figures:
            low, mid, high = figures[key]
            line += f'      {low:8.1f} {mid:7.1f} {high:6.1f}'
        lines.append(line)
    lines.append('')
    if figures:
        lines.append(f'Reference: {reference["charts"]} built-in Hard charts ({reference["source"]}). A figure outside '
                     'the 10th to 90th range is unusual, not wrong: check it is what you meant.')
        lines.append('Most built-in charts have no shield guards, so the four strike rows have a median of 0: '
                     'a melee level sits above their range on purpose.')
    else:
        lines.append('No reference figures found.')
    lines.append('Rows:')
    lines.extend(f'  {key}: {LEGEND[key]}' for key in keys if key in LEGEND)
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('scenes', nargs='*', type=Path)
    parser.add_argument('--official', type=Path,
                        help='Folder of decoded built-in charts (*_Hard.json): measure them again instead of '
                             'using the saved reference.')
    parser.add_argument('--write-reference', action='store_true',
                        help=f'With --official: save the percentiles to {REFERENCE.name}.')
    args = parser.parse_args()
    if args.write_reference and not args.official:
        parser.error('--write-reference needs --official DIR.')
    if args.official:
        reference = measure_official(args.official)
        if args.write_reference:
            body = json.dumps(reference, indent=1)
            for key, figures in reference['metrics'].items():       # one metric a line
                body = body.replace(json.dumps(figures, indent=1).replace('\n', '\n  '), json.dumps(figures))
            REFERENCE.write_text(body + '\n')
        reference['source'] = f'measured now from {args.official}'
    elif REFERENCE.exists():
        reference = load_reference()
        reference['source'] = f'saved in tools/official_study/{REFERENCE.name}'
    else:
        reference = {}
    results = [(path.stem, metrics(*events_from_zip(path))) for path in args.scenes]
    if not results and not reference:
        parser.error('Give a level ZIP.')
    print(table(results, reference))


if __name__ == '__main__':
    main()
