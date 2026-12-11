"""Module-scoped pin for tests of the 3.x Derezzed grid level.

Since 4.0.0 `derezzed` builds the chase (gunkata/levels/derezzed_chase.py). A test module of the old level calls `pin()`
in its setUpModule and `unpin()` in its tearDownModule, so the switch never leaks into other modules.
"""
import os

SWITCHES = {'GUNKATA_DEREZZED_CHASE': '0'}
_SAVED = []


def pin():
    _SAVED.append({name: os.environ.get(name) for name in SWITCHES})
    os.environ.update(SWITCHES)


def unpin():
    for name, value in _SAVED.pop().items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
