"""Shared loading for the layout study: first-party charts + GeoSet grids, and our built ZIPs, on one grid.

Grid: 0.5 m cells, x -16..16, y -6..26, z from -16 (index = (v - origin) / 0.5), arrays indexed [z, y, x].
"""
import json, math, os
from functools import lru_cache
from pathlib import Path

import numpy as np

from .. import common as C

STUDY = str(C.OUT or C.default_dir())     # the study folder (configure() before importing)
REPO = C.REPO
CELL = 0.5
X0, Y0, Z0 = -16.0, -6.0, -16.0
DEPTH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
SPEED = 3.0


def quat_m(q):
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


@lru_cache(None)
def sequences():
    from gunkata import sequences as _sequences
    data = json.load(open(_sequences.cache_path()))
    out = {}
    for s in data['sequences']:
        moves, ends = [], []
        for a in s['enemySequence']:
            p = a['properties']
            st, du = float(p.get('SequenceStartTime', 0)), float(p.get('Duration', 0))
            ends.append(st + du)
            if a['enemyAction'] == 'EnemyActionMove':
                first = np.array([float(v) for v in p.get('LocalStartingPoint', '0,0,0').split(',')])
                last = np.array([float(v) for v in (p.get('LocalEndingPoint') or p.get('destinationPoint', '0,0,0')).split(',')])
                moves.append((st, du, first, last))
        moves.sort(key=lambda m: m[0])
        lead = float(s.get('playerActionLerp', 0)) * max(ends, default=0)
        out[s['name']] = (moves, lead)
    return out


def pose(moves, t):
    off = np.zeros(3)
    for st, du, a, b in moves:
        if st > t:
            break
        f = min(1, (t - st) / du) if du > 0 else 1
        off = a + (b - a) * f
        if f < 1:
            break
    return off


def load_chart(scene, diff='Hard'):
    return json.load(open(f'{STUDY}/charts/{scene}_{diff}.json'))


def make_enemy(cue, etype, col, row, dist, offset, seq, flags=None):
    moves, lead = sequences().get(seq, ([], 0.0))
    R = quat_m(offset[3:7]) if len(offset) >= 7 else np.eye(3)
    A = np.array([3.0 * col, 4.0 * row, cue * SPEED + DEPTH.get(dist, 12.0)]) + np.asarray(offset[:3], float)
    e = {'cue': cue, 'type': etype, 'col': col, 'row': row, 'dist': dist, 'seq': seq, 'A': A, 'R': R,
         'moves': moves, 'lead': lead, 'spawn_t': cue - lead}
    e.update(flags or {})
    e['S'] = enemy_at(e, e['spawn_t'])
    return e


def enemies_of(chart):
    out = []
    for b in chart['beats']:
        for t in b['targets']:
            out.append(make_enemy(b['time'], t['enemyType'], t['placement'][0], t['placement'][1], t['distance'],
                                  t['offset'], t['sequence'],
                                  {'noGround': t.get('noGround'), 'noCarve': t.get('noCarve'),
                                   'shielded': t.get('isShielded')}))
    return out


def enemy_at(e, t):
    rel = min(max(t - e['spawn_t'], 0.0), e['lead']) if e['lead'] else 0.0
    return e['A'] + e['R'] @ (pose(e['moves'], rel) - pose(e['moves'], e['lead']))


def path(e, n=12):
    if not e['lead']:
        return np.array([e['A']])
    return np.array([enemy_at(e, e['spawn_t'] + e['lead'] * i / n) for i in range(n + 1)])


def obstacles_of(chart):
    out = []
    for b in chart['beats']:
        for o in b['obstacles'] + b['dynamicObstacles']:
            out.append({'t': b['time'], 'z': b['time'] * SPEED + .5, 'type': o['type'],
                        'placement': o.get('placement', 'Center')})
    return out


def load_geo(scene, diff='Hard'):
    d = np.load(f'{STUDY}/layout/geo/{scene}_{diff}.npz')
    meta = json.loads(bytes(d['meta']))
    solid = (d['vis'] > 0) | (d['col'] > 0) | (d['prop'] > 0)
    return {'solid': solid, 'vis': d['vis'], 'prop': d['prop'] > 0, 'far': d['far'].astype(np.float32),
            'cubes': d['cubes'], 'meta': meta}


def idx(p):
    return (int(math.floor((p[2] - Z0) / CELL)), int(math.floor((p[1] - Y0) / CELL)), int(math.floor((p[0] - X0) / CELL)))


def playable():
    d = json.load(open(f'{STUDY}/charts/INDEX.json'))
    return [s['scene'] for s in d['scenes'] if s.get('playable')]
