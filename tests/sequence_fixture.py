"""Synthetic enemy sequences for the tests, so the tests need no game file.

The real definitions are read from the player's own game by `python3 -m gunkata setup` and are not
in the repository. These are written by hand for the tests: the stock names a chart can use, each with
a short, rounded description of what the sequence does (how far it runs, when it first fires), in the
shape of a `.pw_seq` entry. They are not the game's data and a level built with them is for tests only.

Import this module before building anything: it points gunkata.sequences at the synthetic file.
"""
import atexit
import json
import os
import tempfile

from gunkata.sequences import CACHE_ENV, FORMAT

# name: (playerActionLerp, steps). A step is ('move', metres forward or (x, y, z), seconds[, speed[, facing]]),
# ('wait', seconds), or a bare action: 'aim', 'fire', 'stop', 'face', 'loose', 'despawn', or an animation name.
RIDE = ('loose', ('move', 3, .3, 5))
SEQUENCES = {
    '__DefaultEnemySequence': (.09, [('move', 5, 1.25), 'aim', ('wait', .5), 'fire', ('wait', 2), 'fire']),
    '__DefaultEnemySequence_EarlyFire': (.11, ['fire', 'aim', ('move', 5, 1.25), ('wait', .5), 'fire']),
    '__DefaultEnemySequence_NoFire': (.73, [('move', 5, 1.25), 'aim', ('wait', .5)]),
    '__DefaultShieldRun': (1, ['ShieldRun', ('move', 5, 1.25, 1, 'Custom'), 'face', 'Shield']),
    '__Long Run': (0, [('move', 15, 3.75)]),
    '__RobotLand': (.22, [('move', (0, -4.4, 0), .28, 3, 'Player'), 'Land', ('wait', 1), 'aim', 'fire']),
    'BeatSpawn_Run_Shoot_Stop': (0, ['aim', ('move', 2, .5), 'fire', ('move', 2, .5), 'fire', ('move', 2, .5),
                                     ('wait', 1), 'fire']),
    'BeatSpawn_Stationary': (0, ['aim', ('wait', 1), 'fire', ('wait', 1), 'fire']),
    'BeatSpawn_Stationary_AimOnly': (0, ['aim', ('wait', 5)]),
    'BeatSpawn_Stationary_Early': (0, ['aim', ('wait', .25), 'fire']),
    'BeatSpawn_Stationary_NoFire': (0, ['Guard']),
    'Dance_01': (.1, ['Dance_01']),
    'Gallop_Forward_BeatShoot': (.19, [*RIDE, ('move', 4.5, .45, 5), 'fire', 'stop', ('move', 32.5, 3.25, 5),
                                       'despawn']),
    'Gallop_Forward_NoShoot': (.26, ['loose', ('move', 40, 4, 5), 'despawn']),
    'Gallop_Forward_ShootEarly': (.26, [*RIDE, 'fire', ('move', 2, .2, 5), 'fire', ('move', 35, 3.5, 5), 'despawn']),
    'Gallop_Forward_ShootLate': (.26, [*RIDE, ('move', 4.5, .45, 5), 'fire', 'stop', ('move', 32.5, 3.25, 5),
                                       'despawn']),
    'Run Forward_Shoot': (.9, ['aim', ('move', 3, .75), 'fire', ('move', 2, .5), 'fire']),
    'Run_BeatShoot_Stop': (.5, ['aim', ('move', 2, .5), 'fire', 'stop', ('move', 2, .5), ('wait', 1)]),
    'Run_Shoot_Stop': (1, ['aim', ('move', 2, .5), 'fire', ('move', 2, .5), 'fire', ('move', 2, .5), ('wait', 1),
                           'fire']),
    'Stationary_Early': (.1, ['aim', ('wait', .25), 'fire']),
    'Stationary_ShootOnce': (1, ['aim', ('wait', 1), 'fire', 'stop']),
    'Walk_Shoot_Stop': (1, ['aim', ('move', 2, 1, 0), 'fire', ('move', 2, 1, 0), 'fire', ('move', 1, .5, 0),
                            ('wait', 1), 'fire']),
}
# Stock names that levels being reworked use beyond the chart kit's short names (SEQUENCES stays exactly those: see
# test_sequences). tools/build_hashes.py adds these while it builds, through `with_extras`.
LEVEL_EXTRAS = {
    'Run_BeatShoot_Continue': (.5, ['aim', ('move', 2, .5), 'fire', ('move', 2, .5), ('wait', 1)]),
    '_Standing Cover_NOSHOOT': (0, ['aim', ('wait', 5)]),                   # up from cover, no fire
}
ACTIONS = {'aim': 'EnemyActionAimStart', 'fire': 'EnemyActionFire', 'stop': 'EnemyActionStopFiring',
           'face': 'EnemyActionFacePlayerStart', 'loose': 'EnemyActionAimWithoutFacing',
           'despawn': 'EnemyActionDespawn'}


def _text(value):
    return f'{value:.6f}'.rstrip('0').rstrip('.') or '0'


def _point(point):
    return ','.join(_text(value) for value in point)


def _entry(name, lerp, steps):
    at, here, actions = 0, (0, 0, 0), []
    for step in steps:
        kind, *values = (step,) if isinstance(step, str) else step
        start, length, own = here, 0, {}
        if kind == 'move':
            by, length, speed, facing = (*values, 1, 'Forward')[:4]
            by = by if isinstance(by, tuple) else (0, 0, by)
            here = tuple(a + b for a, b in zip(here, by))
            own = {'destinationPoint': _point(here), 'destionationRotation': '', 'speed': str(speed),
                   'isOverrideAnimationSpeed': 'False', 'animationSpeedOverride': '0', 'facing': facing}
            action = 'EnemyActionMove'
        elif kind == 'wait':
            length = values[0]
            own, action = {'waitTime': _text(length)}, 'EnemyActionWait'
        elif kind in ACTIONS:
            action = ACTIONS[kind]
        else:
            own, action = {'action': kind, 'triggerHash': '0'}, 'EnemyActionInstant'
        actions.append({'enemyAction': action, 'properties': {
            **own, 'Duration': _text(length),
            'LocalStartingPoint': _point(start), 'LocalStartingRotation': '0,0,0,1',
            'LocalEndingPoint': _point(here), 'LocalEndingRotation': '0,0,0,1',
            'SequenceStartTime': _text(at)}})
        at += length
    return {'name': name, 'playerActionLerp': lerp, 'enemySequence': actions}


def sequences():
    entries = [_entry(name, lerp, steps) for name, (lerp, steps) in SEQUENCES.items()]
    return sorted(entries, key=lambda entry: entry['name'].lower())


def _install():
    handle, path = tempfile.mkstemp(prefix='gunkata-test-sequences-', suffix='.json')
    with os.fdopen(handle, 'w') as stream:
        json.dump({'version': FORMAT, 'source': {'game_version': 'synthetic test fixture'},
                   'sequences': sequences()}, stream)
    os.environ[CACHE_ENV] = path
    atexit.register(lambda: os.path.exists(path) and os.remove(path))
    return path


PATH = _install()


_EXTRAS_PATH = []


def with_extras():
    """A context in which the cache also holds LEVEL_EXTRAS (the released levels' further stock names); restored after."""
    import contextlib

    @contextlib.contextmanager
    def context():
        if not _EXTRAS_PATH:
            handle, path = tempfile.mkstemp(prefix='gunkata-test-sequences-extras-', suffix='.json')
            entries = sequences() + [_entry(name, lerp, steps) for name, (lerp, steps) in LEVEL_EXTRAS.items()]
            with os.fdopen(handle, 'w') as stream:
                json.dump({'version': FORMAT, 'source': {'game_version': 'synthetic test fixture'},
                           'sequences': sorted(entries, key=lambda entry: entry['name'].lower())}, stream)
            atexit.register(lambda: os.path.exists(path) and os.remove(path))
            _EXTRAS_PATH.append(path)
        previous = os.environ.get(CACHE_ENV)
        os.environ[CACHE_ENV] = _EXTRAS_PATH[0]
        try:
            yield
        finally:
            if previous is None:
                os.environ.pop(CACHE_ENV, None)
            else:
                os.environ[CACHE_ENV] = previous
    return context()
