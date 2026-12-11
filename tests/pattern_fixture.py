"""Synthetic charts in the study's chart format, so the pattern library's tests need no game file.

The real charts are read from the player's own game by `python3 -m gunkata study` and are not in the repository.
These are written by hand for the tests: made-up levels ("SynthA", ...) holding planted figures at known beats. They
copy only the shape of a study chart (meta.scene, meta.difficulty, meta.tempoSections, beats[].time/beat/targets/
obstacles/dynamicObstacles), not any level's content.

    from tests.pattern_fixture import write_study, chart
    study = write_study(tmpdir, {'SynthA': chart('SynthA', 120, [(0, 'duck'), (1, 'punch', {})])})

An item is (beat, kind) or (beat, kind, options). Kinds: 'shot' (an enemy to be shot; options x, y, ahead, type,
seq), 'punch' (a close runner in the path), 'guard' (a shield guard), 'drop' (a man dropping in), 'duck' (a bar),
'post' (a lean post; option place: Left, Right, Center, FarLeft, ...).
"""
import json
from pathlib import Path

DEFAULTS = {
    'shot': dict(x=3.0, y=0.0, ahead=12.0, type='Normal', seq='BeatSpawn_Stationary'),
    'punch': dict(x=0.0, y=0.0, ahead=1.0, type='Normal', seq='__DefaultEnemySequence'),
    'guard': dict(x=0.5, y=0.0, ahead=1.0, type='Shield', seq='__DefaultShieldRun'),
    'drop': dict(x=-3.0, y=0.0, ahead=12.0, type='Normal', seq='__RobotLand'),
}


def _target(kind, opts):
    o = dict(DEFAULTS[kind], **opts)
    col, row = round(o['x'] / 3.0), round(o['y'] / 4.0)
    return {'enemyType': o['type'], 'distance': 'Middle', 'placement': [float(col), float(row)],
            'offset': [o['x'] - 3.0 * col, o['y'] - 4.0 * row, o['ahead'] - 12.0, 0.0, 0.0, 0.0, 1.0],
            'sequence': o['seq'], 'fireTimes': [], 'isShielded': False}


def chart(scene, bpm, items, difficulty='Hard'):
    """A chart dict: every item on its beat, at `bpm` from time 0."""
    beats = {}
    for item in items:
        beat, kind = item[0], item[1]
        opts = item[2] if len(item) > 2 else {}
        g = beats.setdefault(beat, {'time': round(beat * 60.0 / bpm, 6), 'beat': float(beat), 'targets': [],
                                    'obstacles': [], 'dynamicObstacles': []})
        if kind == 'duck':
            g['obstacles'].append({'type': 'LimboTall', 'placement': 'Center', 'column': 0})
        elif kind == 'post':
            g['obstacles'].append({'type': 'Sidestep', 'placement': opts.get('place', 'Left'), 'column': 0})
        else:
            g['targets'].append(_target(kind, opts))
    return {'meta': {'scene': scene, 'difficulty': difficulty, 'trackName': '%s_%s' % (scene, difficulty),
                     'tempoSections': [{'name': 'main', 'startTime': 0.0, 'bpm': float(bpm), 'beatsPerMeasure': 4}]},
            'beats': [beats[b] for b in sorted(beats)]}


def write_study(folder, charts):
    """Write {scene: chart} as <folder>/charts/<Scene>_<Difficulty>.json; -> the study folder."""
    study = Path(folder)
    (study / 'charts').mkdir(parents=True, exist_ok=True)
    for scene, c in charts.items():
        (study / 'charts' / ('%s_%s.json' % (scene, c['meta']['difficulty']))).write_text(json.dumps(c))
    return study


# A planted braid: one bar with every eighth a move and all three verbs (shot shot, punch, dodge, shot, punch, dodge,
# dodge), used by the braid tests.
BRAID = [(0, 'shot'), (0.5, 'shot', {'x': -3.0}), (1, 'punch'), (1.5, 'post', {'place': 'Left'}),
         (2, 'shot', {'x': 6.0}), (2.5, 'guard'), (3, 'duck'), (3.5, 'post', {'place': 'Right'})]
