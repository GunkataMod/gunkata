"""Measure how a chart moves the player, in the same terms for built-in charts and ours.

    python3 tools/flow_metrics.py "local-scenes/Scene.zip" [more.zip ...] [--official DIR]

`--official` points at a folder of decoded built-in charts (JSON with a `beats`
list) and prints their median and 10th-90th percentile range beside each scene.
Game data is not part of this repository.
"""
import argparse
import glob
import json
from pathlib import Path
from statistics import median
import zipfile

REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}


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
    # Rests: share of the song inside gaps of two bars or more with nothing to do.
    times = sorted({e['time'] for e in events})
    gaps = [b - a for a, b in zip(times, times[1:]) if b - a >= 8 * beat - 1e-6]
    result['rest share %'] = 100 * sum(gaps) / length
    # Variety: how many different one-bar rhythm+action shapes the chart uses per minute.
    shapes = set()
    start = events[0]['time'] if events else 0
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('scenes', nargs='*', type=Path)
    parser.add_argument('--official', type=Path, help='Folder of decoded built-in charts (*_Hard.json).')
    args = parser.parse_args()
    reference = {}
    if args.official:
        rows = []
        for path in sorted(glob.glob(str(args.official / '*_Hard.json'))):
            events, bpm, length = events_from_official(path)
            if length > 100 and sum(e['kind'] != 'move' for e in events) > 60 and bpm < 400:
                rows.append(metrics(events, bpm, length))
        for key in rows[0]:
            values = sorted(row[key] for row in rows)
            reference[key] = (values[len(values) // 10], median(values), values[-1 - len(values) // 10])
    results = [(path.stem, metrics(*events_from_zip(path))) for path in args.scenes]
    keys = list(results[0][1]) if results else list(reference)
    width = max(len(key) for key in keys)
    print(' ' * width, *(f'{name[:14]:>15}' for name, _ in results), '   built-in Hard: 10th  median  90th')
    for key in keys:
        line = f'{key:<{width}}' + ''.join(f'{values[key]:>16.1f}' for _, values in results)
        if key in reference:
            low, mid, high = reference[key]
            line += f'      {low:8.1f} {mid:7.1f} {high:6.1f}'
        print(line)


if __name__ == '__main__':
    main()
