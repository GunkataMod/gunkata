"""Synthetic enemy skeletons for the tests, so the tests need no game file.

The real joints are read from the player's own game by `python3 -m gunkata setup --game-file` and are not in the
repository. These are written for the tests: a figure of ordinary human proportions with its arms out and down,
with every bone name the kit's allow-list has for each base. They are not the game's data, and a pack built on
them is for tests only.

Import this module before building a pack: it points gunkata.packkit at the synthetic file.
`small_pack(folder, ...)` writes a little valid pack on them.
"""
import atexit
import json
import os
from pathlib import Path
import sys
import tempfile

from gunkata import packkit

sys.path.insert(0, str(packkit.KIT))
import pack_bases  # noqa: E402

_SIDE = {'Shoulder': (.07, 1.52, -.02), 'Arm': (.21, 1.50, -.04), 'ForeArm': (.41, 1.36, -.05), 'Hand': (.64, 1.20, .03),
         'UpLeg': (.10, .98, 0), 'Leg': (.10, .54, 0), 'Foot': (.10, .10, -.04), 'ToeBase': (.10, .01, .12)}
_SPINE = {'Hips': (0, 1.05, 0), 'Spine': (0, 1.16, 0), 'Spine1': (0, 1.29, 0), 'Spine2': (0, 1.43, 0),
          'Neck': (0, 1.60, 0), 'Head': (0, 1.70, 0)}


def _joints(bones, lift=0.0):
    out = {}
    for bone in bones:
        if bone in _SPINE:
            x, y, z = _SPINE[bone]
        else:
            sign = -1 if bone.startswith('Left') else 1
            rest = bone[4:] if bone.startswith('Left') else bone[5:]
            base = next((point for name, point in _SIDE.items() if rest == name), None)
            if base is None:                                    # fingers and gun joints: at the hand
                base = tuple(value + .02 * (index % 5) for index, value in enumerate(_SIDE['Hand']))
            x, y, z = sign * base[0], base[1], base[2]
        out[bone] = [x, round(y + (lift if y > 1.1 else 0), 5), z]
    return out


def skeletons():
    bases = {}
    for name, base in pack_bases.BASES.items():
        entry = {}
        if base['bones'] is not None and 'Hips' in base['bones']:
            entry = {'joints': _joints(base['bones'], .08 if '2sh' in name or '4sh' in name else 0), 'bounds': [[-.8, 0, -.2], [.8, 1.9, .25]]}
        elif base['bones'] is not None:
            entry = {'joints': {bone: [0, .02 * index, 0] for index, bone in enumerate(base['bones'])}, 'bounds': [[-.1, -.1, -.1], [.1, .2, .1]]}
        if 'mount' in base:
            entry['mount'] = {'joints': {bone: [0, 1.0, .05 * index] for index, bone in enumerate(base['mount']['bones'])}}
        if base.get('parts'):
            entry['parts'] = {part: [[-.3, 0, -.3], [.3, .6, .3]] for part in base['parts']}
        bases[name] = entry
    return bases


_folder = tempfile.mkdtemp(prefix='gunkata-test-skeletons-')
_path = os.path.join(_folder, 'skeletons.json')
with open(_path, 'w') as file:
    json.dump({'version': packkit.SKELETON_FORMAT, 'game_version': 'synthetic', 'bases': skeletons()}, file)
os.environ[packkit.SKELETONS_ENV] = _path
atexit.register(lambda: __import__('shutil').rmtree(_folder, ignore_errors=True))


def figure(enemy, paint, bulk=1.0):
    """A body of tubes and boxes on any humanoid base, with one glow light. Enough to be a valid enemy."""
    import numpy as np
    from gunkata.modelkit import Shape

    J = enemy.joints
    t = lambda point: tuple(float(value) for value in point)
    for side in ('Left', 'Right'):
        for bone, start, end in ((side + 'UpLeg', J[side + 'UpLeg'], J[side + 'Leg']), (side + 'Arm', J[side + 'Arm'], J[side + 'ForeArm'])):
            shape = Shape()
            shape.tube(t(start), t(end), .07 * bulk, sides=6)
            enemy.part(bone, paint, shape)
    shape = Shape()
    shape.box(t((J['Spine2'] + J['Neck']) / 2), (.44 * bulk, .3, .25))
    enemy.part('Spine2', paint, shape)
    shape = Shape()
    shape.box(t(J['Head'] + np.array((0, .11, 0))), (.2, .23, .21))
    enemy.part('Head', paint, shape)
    shape = Shape()
    shape.box(t(J['Head'] + np.array((0, .12, .11))), (.16, .04, .02))
    enemy.part('Head', packkit.GLOW, shape)
    return enemy


def small_pack(folder, pack_id='tests.wardens', set_name='Wardens', version='1.0.0', colour=(.5, .1, .1)):
    """Write a small valid pack: one enemy in the Normal slot. -> the kit's Pack"""
    pack = packkit.EnemyPack(pack_id, set_name, version=version, author='Tester')
    group = pack.enemy_set(set_name)
    group.body('Paint', colour)
    figure(group.enemy('Normal', 'henchman_1sh'), 'Paint')
    return pack.write(Path(folder))
