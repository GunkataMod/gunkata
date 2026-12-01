"""Level posters: a picture made from the level's own models, lettered like a film poster.

`tools/make_poster.py KEY` is the way in. A level with a recipe (`gunkata/poster/recipes/KEY.py`, a function
`poster(ctx)` that returns the master as a float image) gets that; any other level gets the generic poster
(`gunkata/poster/generic.py`), built from a hero model the level names, its haze layers, its lighting family
and its title. The master is 1152 x 2048 (9:16); the game's cover is the master reduced to 180 x 320.

This module imports nothing heavy: numpy, scipy and Pillow are loaded when a poster is made.
"""
import pkgutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SCENES = REPO / 'local-scenes'
MASTER = (1152, 2048)


def recipes():
    """The keys that have a recipe of their own, without importing them."""
    return sorted(info.name for info in pkgutil.iter_modules([str(HERE / 'recipes')]) if not info.name.startswith('_'))


class Context:
    """What a recipe may ask for while it draws.

    scene(name): a built level (a ZIP) to take props from, read by the desktop simulator. It is `scene_path` when
    one was given (`--scene`), else local-scenes/NAME. When neither exists it returns None, adds a note, and the
    recipe leaves out what it would have taken from it.
    """

    def __init__(self, key, scene_path=None):
        self.key, self.scene_path, self.notes = key, Path(scene_path) if scene_path else None, []
        self._scene = None

    def scene(self, name):
        if self._scene is not None:
            return self._scene
        path = self.scene_path or SCENES / name
        if not path.exists():
            self.notes.append(f'{self.key}: no built level at {path}; the props taken from it are left out '
                              f'(give one with --scene)')
            return None
        from . import render
        self._scene = render.load_scene(path)
        return self._scene


def make(key, *, scene=None, generic_options=None):
    """The master of a level's poster as a float image (H, W, 3), and notes. A recipe if there is one, else the
    generic poster with `generic_options` (keyword arguments of generic.poster)."""
    from . import fonts

    fonts.NOTES.clear()
    ctx = Context(key, scene)
    if key in recipes() and not generic_options:
        from importlib import import_module
        import numpy as np
        rgb = np.clip(import_module(f'{__name__}.recipes.{key}').poster(ctx), 0, 1)
    else:
        from . import generic
        rgb = generic.poster(key, **(generic_options or {}))
    return rgb, ctx.notes + sorted(set(fonts.NOTES))


def to_png(rgb, path):
    """Write a float image as an 8-bit PNG."""
    from . import render
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    render.to_image(rgb).save(path)
    return path
