"""Shared loading for the official-chart study: a chart and its heard song on one bar grid."""
import bisect, glob, json
from pathlib import Path

import numpy as np

REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}      # metres ahead of the player at cue time (docs/format.md)
LEFT = {'Left', 'FarLeft', 'EvenMoreLeft'}
RIGHT = {'Right', 'FarRight', 'EvenMoreRight'}
BANDS = [(0, 100, '<100'), (100, 120, '100-119'), (120, 135, '120-134'), (135, 156, '135-155'), (156, 999, '>155')]


def band(bpm):
    return next(name for lo, hi, name in BANDS if lo <= bpm < hi)


class Song:
    """One scene: the heard bars plus the Easy/Normal/Hard charts laid on them."""

    def __init__(self, heard_path, charts_dir):
        h = json.loads(Path(heard_path).read_text())
        self.scene = h['scene']; self.h = h; self.bars = h['bars']; self.duration = h['duration']
        self.sections = h['sections']
        self.bar_starts = [b['time'] for b in self.bars]
        self.bpm = self.sections[-1][1]
        self.spb = 60 / self.bpm
        self.shift = (h['kick_lands_ms'] or 0) / 1000          # detector latency plus any grid offset
        self.on = {k: (np.array([t for t, _ in v]), np.array([s for _, s in v])) for k, v in h['onsets'].items()}
        self.charts = {}
        for d in ('Easy', 'Normal', 'Hard'):
            p = Path(charts_dir) / f'{self.scene}_{d}.json'
            if p.exists():
                self.charts[d] = self._events(json.loads(p.read_text()))
        self.meta = json.loads((Path(charts_dir) / f'{self.scene}_Hard.json').read_text())['meta']
        self.speed = self.meta.get('playerSpeed') or 3.0

    # ---- grid ----
    def bar_of(self, t):
        i = bisect.bisect_right(self.bar_starts, t + 1e-4) - 1
        return max(0, min(i, len(self.bars) - 1))

    def beat_in_bar(self, t):
        b = self.bars[self.bar_of(t)]
        return (t - b['time']) * b['bpm'] / 60

    def near(self, kind, t, window=None):
        ts, ss = self.on[kind]
        w = window or min(.045, self.spb / 4 * .45)
        t = t + self.shift
        lo, hi = np.searchsorted(ts, [t - w, t + w])
        return float(ss[lo:hi].max()) if hi > lo else 0.0

    def accent(self, t):
        """'both', 'kick', 'snare', 'tune' or 'none' at a moment."""
        k, s, m = self.near('kick', t), self.near('snare', t), self.near('tune', t)
        return 'both' if k >= .4 and s >= .4 else 'kick' if k >= .4 else 'snare' if s >= .4 else 'tune' if m >= .7 else 'none'

    # ---- chart ----
    def _events(self, chart):
        targets, obstacles = [], []
        speed = chart['meta'].get('playerSpeed') or 3.0
        for row in chart['beats']:
            t = row['time']
            group = len(row['targets'])
            for x in row['targets']:
                off = x['offset']
                e = {'t': t, 'type': x['enemyType'], 'dist': x['distance'], 'col': x['placement'][0], 'row': x['placement'][1],
                     'x': x['placement'][0] * 3 + off[0], 'dz': off[2], 'seq': x['sequence'], 'group': group,
                     'pop': x['sequence'].startswith('BeatSpawn'), 'fire': x.get('fireTimes') or [],
                     'flag_shield': x.get('shielded', False)}
                if e['type'] == 'Shield':
                    lag = max(0.0, REACH[e['dist']] + e['dz'] - 1.0) / speed
                    e['strike'] = t + lag if lag <= 4 else None    # further ones are set dressing, not whip targets
                targets.append(e)
            for o in row['obstacles']:
                side = 'L' if o['placement'] in LEFT else 'R' if o['placement'] in RIGHT else 'C'
                obstacles.append({'t': t, 'type': o['type'], 'side': side, 'place': o['placement']})
            for o in row['dynamicObstacles']:
                x = o['localOffset'][0]
                obstacles.append({'t': t, 'type': o['type'], 'side': 'L' if x < -.1 else 'R' if x > .1 else 'C',
                                  'place': 'dynamic'})
        # dodge cues: one per moment; a moment with pillars both sides is a gate
        dodges = []
        for t in sorted({o['t'] for o in obstacles}):
            here = [o for o in obstacles if o['t'] == t]
            types = {o['type'] for o in here}
            sides = {o['side'] for o in here if o['type'] == 'Sidestep'}
            kind = 'duck' if types & {'LimboTall', 'LimboShort'} else 'gate' if {'L', 'R'} <= sides else 'pillar'
            # the lean goes away from the pillar
            lean = None if kind != 'pillar' else 'R' if sides == {'L'} else 'L' if sides == {'R'} else 'C'
            dodges.append({'t': t, 'kind': kind, 'lean': lean, 'deep': 'LimboShort' in types})
        return {'targets': targets, 'obstacles': obstacles, 'dodges': dodges,
                'strikes': sorted(e['strike'] for e in targets if e.get('strike') is not None)}

    def per_bar(self, difficulty='Hard'):
        """Chart features of every bar."""
        c = self.charts[difficulty]
        rows = [{'targets': [], 'dodges': [], 'strikes': []} for _ in self.bars]
        for e in c['targets']:
            rows[self.bar_of(e['t'])]['targets'].append(e)
        for d in c['dodges']:
            rows[self.bar_of(d['t'])]['dodges'].append(d)
        for s in c['strikes']:
            rows[self.bar_of(s)]['strikes'].append(s)
        out = []
        for bar, r in zip(self.bars, rows):
            tg = r['targets']; shoot = [e for e in tg if e['type'] != 'Shield']
            dist = max(('Near', 'Middle', 'Far'), key=lambda d: sum(e['dist'] == d for e in shoot)) if shoot else None
            out.append({
                'n': len(tg), 'shoot': len(shoot), 'shield': len(tg) - len(shoot), 'strikes': len(r['strikes']),
                'heavy': sum(e['type'] == 'ChuckNorris' for e in tg), 'tough': sum(e['type'] == 'Tough' for e in tg),
                'wall': any(e['group'] >= 3 for e in tg), 'pair': any(e['group'] == 2 for e in tg),
                'pop': sum(e['pop'] for e in tg), 'far': sum(e['dist'] == 'Far' for e in shoot),
                'nearr': sum(e['dist'] == 'Near' for e in shoot),
                'pillar': sum(d['kind'] != 'duck' for d in r['dodges']), 'duck': sum(d['kind'] == 'duck' for d in r['dodges']),
                'dodges': len(r['dodges']), 'body': len(r['dodges']) + len(r['strikes']),
                'rest': not tg, 'empty': not tg and not r['dodges'] and not r['strikes'],
                'dist': dist, 'raised': bool(shoot) and np.mean([e['row'] for e in shoot]) >= .5,
                'wide': bool(shoot) and np.mean([abs(e['col']) for e in shoot]) >= 1.5,
                'cues': len({e['t'] for e in tg}), 'items': r})
        return out

    def span(self, difficulty='Hard'):
        """(first, last) bar that holds anything."""
        c = self.charts[difficulty]
        ts = [e['t'] for e in c['targets']] + [d['t'] for d in c['dodges']]
        return self.bar_of(min(ts)), self.bar_of(max(ts))


def load_all(heard_dir, charts_dir):
    return [Song(p, charts_dir) for p in sorted(glob.glob(f'{heard_dir}/*.json'))]
