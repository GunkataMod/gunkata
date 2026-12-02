"""The layout study behind docs/layout.md: where the built-in levels stand their enemies and what they build round the lane.

    python3 tools/official_study/layout_study.py STUDY [--write-reference] [--ours KEY=ZIP ...]

STUDY is the study folder made from the player's own game (charts/ from its tools/decode_charts.py, layout/geo/ from
tools/official_study/geosets.py). Nothing from it is in the repository. Every Hard chart's enemies are measured with
the same code as tools/check_staging.py, on the level's own world (its GeoSet: the baked voxel mesh and static
props, which a custom level's .pw_geo also carries), and the per-level numbers go to STUDY/layout/reference_levels.json
(game-derived: it stays there). With --write-reference the spreads (10th percentile, median, 90th percentile over
the levels) and the pooled shares of each way of standing go to tools/official_study/layout_reference.json: aggregates
only, no chart or map content. Sequences come from the repository's local-data/sequences.json (python3 -m gunkata setup).
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import check_staging as cs      # noqa: E402

REPO = HERE.parent.parent


def playable(study):
    index = json.loads((study / 'charts' / 'INDEX.json').read_text())
    return [s['scene'] for s in index['scenes'] if s.get('playable')]


def geoset_grid(path):
    data = np.load(path)
    solid = (data['vis'] > 0) | (data['col'] > 0) | (data['prop'] > 0)
    grid = cs.Grid(0)
    grid.solid = solid
    grid.nz = solid.shape[0]
    grid.owner = np.full(solid.shape, -1, np.int32)
    return grid


def chart_enemies(chart, table):
    out = []
    for row in chart['beats']:
        for t in row['targets']:
            out.append(cs.make_enemy(row['time'], t['enemyType'], t['placement'][0], t['placement'][1], t['distance'],
                                     t['offset'], t['sequence'], table))
    return out


def measure_level(grid, enemies, rows, duration):
    for e in enemies:
        cs.stand(grid, e)
    for e in enemies:
        cs.measure(grid, e)
    wins = cs.windows(grid, duration * cs.SPEED)
    return wins, cs.signature(enemies, wins, cs.obstacle_gates(grid, rows), duration)


def pct(values):
    return [round(float(np.percentile(values, q)), 3) for q in (10, 50, 90)]


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('study', type=Path)
    parser.add_argument('--write-reference', action='store_true')
    args = parser.parse_args(argv)
    table = cs.sequence_table(json.loads((REPO / 'local-data' / 'sequences.json').read_text()))
    levels, stands = {}, Counter()
    medians, rolled = [], []
    for scene in playable(args.study):
        chart = json.loads((args.study / 'charts' / f'{scene}_Hard.json').read_text())
        grid = geoset_grid(args.study / 'layout' / 'geo' / f'{scene}_Hard.npz')
        enemies = chart_enemies(chart, table)
        rows = [{'time': r['time'], 'obstacles': r['obstacles'], 'dynamicObstacles': r['dynamicObstacles']}
                for r in chart['beats']]
        wins, sig = measure_level(grid, enemies, rows, chart['meta']['songLength'])
        stands.update(e.facts.get('stand') for e in enemies if e.raised and e.kind not in cs.FLYERS)
        medians.append(sig['side fill within 9 m median'])
        fills = [w['fill9'] for w in wins]
        rolled.append(float(np.percentile([np.mean(fills[i:i + 4]) for i in range(max(1, len(fills) - 3))], 10)))
        levels[scene] = sig
        print(scene, {k: round(v, 2) for k, v in sig.items()}, flush=True)
    (args.study / 'layout' / 'reference_levels.json').write_text(json.dumps(levels, indent=1))
    keys = sorted({k for s in levels.values() for k in s})
    spread = {k: pct([s[k] for s in levels.values() if k in s]) for k in keys}
    total = sum(stands.values())
    ref = {
        'about': ('Spreads (10th percentile, median, 90th percentile) of tools/check_staging.py\'s layout signature over '
                  f'the {len(levels)} built-in Hard levels of Pistol Whip 1.6.0.2, measured on each level\'s own baked '
                  'world (GeoSet), and the pooled share of raised enemies by what they stand on. barren_fill is the 10th '
                  'percentile over the levels of the median side fill within 9 m (bare pads and thin posts not counted). Aggregates only: no chart or map '
                  'content. Written by tools/official_study/layout_study.py.'),
        'levels': len(levels),
        'spread': spread,
        'barren_fill': round(float(np.percentile(medians, 10)), 3),
        'raised_stand_share': {k: round(v / total, 3) for k, v in stands.most_common()},
    }
    print(json.dumps(ref, indent=1))
    if args.write_reference:
        cs.REFERENCE.write_text(json.dumps(ref, indent=1) + '\n')
        print('wrote', cs.REFERENCE)


if __name__ == '__main__':
    main()
