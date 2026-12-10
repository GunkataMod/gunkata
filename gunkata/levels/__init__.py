"""Levels that register themselves.

Every module in this folder that defines `LEVEL = Level(...)` is a level the build accepts:
`python3 -m gunkata cinematic OUT.zip --track KEY --audio SONG`. Nothing else has to be edited.
`python3 -m gunkata new-level KEY --title "Song" --artist "Artist"` writes such a module and a test
for it (`gunkata/levels/scaffold.py`).

The three example levels predate this folder and are written straight into the registries in
`gunkata/scenes.py`, `gunkata/productions.py` and `gunkata/terrain.py`. `install()` adds every
`LEVEL` found here to those same registries, so the rest of the code sees one list.
"""
from dataclasses import dataclass
from importlib import import_module
import pkgutil
import re

KEY_PATTERN = re.compile(r'[a-z][a-z0-9_]*\Z')
VERSION_PATTERN = re.compile(r'\d+\.\d+\.\d+\Z')
NOT_LEVELS = ('scaffold',)


@dataclass(frozen=True)
class Level:
    """One level's registration. Only the first four fields are required.

    `builder(duration, modkit=False)` returns `(chart, phases, stage)` (docs/worlds.md).
    """
    key: str
    title: str                      # the level's name in the game; the version is its own field below
    artist: str
    builder: object
    enemy_set: str = 'Normal'       # docs/worlds.md, "Enemy sets"
    downbeat: float = 0             # beat index of any bar line of the chart
    briefing: tuple = (0, '')       # (whole seconds where the menu preview starts, description)
    perch_style: str = None         # a style in gunkata/perches.py; needed once an enemy is raised
    shell_style: str = None         # a style in gunkata/obstacle_shells.py; the obstacle set becomes Rocks
    palette_cues: tuple = ()        # hand-written colour cues, the fallback
    family: object = None           # gunkata.lighting.Family: colour cues from the accent map
    districts: tuple = None         # for terrain.street_geometry: one (half width, bank, skyline) per phase
    modkit_enemy_set: str = None    # what the default (Gunkata) build uses instead; --stock keeps enemy_set
    modkit_shell_style: str = None
    modkit_perch_style: str = None
    ends: float = 0                 # seconds: the level ends here, before the recording does (0 = the whole recording).
                                    # The build cuts the song there with a short fade; a shared level's audio is
                                    # fitted to that length when it is installed
    version: str = '1.0.0'          # the level's own version, for the share manifest; raise it when you revise
    packs: tuple = ()               # asset packs the Gunkata build needs (docs/packs.md): a built-in pack's id, or a
                                    # pack folder relative to this folder ('KEY/packs/<id>'). The kit's own two
                                    # sets need no entry. The pack that provides modkit_enemy_set must be here.
    footholds: object = None        # gunkata/footholds.py: a style name ('masonry', 'scaffold', 'timber', 'rock',
                                    # 'crates', 'neon') or footholds.Footholds(style, ...). The build then stands
                                    # every raised enemy on architecture it makes, opens enemy paths through the
                                    # level's repeated scenery and gives enemies doorways (docs/layout.md). None: off
    checks_allow: tuple = ()        # findings of tools/check_world.py made on purpose: (check, name pattern, reason)
                                    # triples, e.g. ('rides', 'RingEvac/RingEvacFly', 'the player is inside it, in the
                                    # dark'). The pattern is matched (fnmatch) against the line's subject or, for a
                                    # ride, the scenery it meets. Give a reason the next person can check.


def discover():
    """{key: Level} for every module in this folder that defines LEVEL."""
    found = {}
    for info in sorted(pkgutil.iter_modules(__path__), key=lambda item: item.name):
        if info.name in NOT_LEVELS or info.name.startswith('_'):
            continue
        try:
            module = import_module(f'{__name__}.{info.name}')
        except Exception as error:
            raise ImportError(f'gunkata/levels/{info.name}.py could not be loaded '
                              f'({type(error).__name__}: {error}). Fix or remove it.') from error
        level = getattr(module, 'LEVEL', None)
        if level is None:
            continue
        problem = _problem(level, info.name)
        if problem or level.key in found:
            raise ValueError(f'gunkata/levels/{info.name}.py: ' + (problem or f'the key {level.key} is used twice.'))
        found[level.key] = level
    return found


def _problem(level, module):
    if not isinstance(level, Level):
        return 'LEVEL must be a gunkata.levels.Level.'
    if not KEY_PATTERN.match(level.key):
        return f'the key {level.key!r} must be lower-case letters, digits and underscores.'
    if not callable(level.builder):
        return 'LEVEL.builder must be a function (duration, modkit=False) -> (chart, phases, stage).'
    preview = level.briefing[0]
    if not VERSION_PATTERN.match(str(level.version)):
        return f'the version {level.version!r} must be three numbers, like 1.0.0.'
    if isinstance(level.packs, str) or not all(isinstance(ref, str) and ref for ref in level.packs):
        return 'LEVEL.packs must be a tuple of pack ids or pack folders, like (\'KEY/packs/yourname.pack\',).'
    from_checks = ('depth', 'rides', 'detached', 'menu', 'ending', 'cover', 'bare', 'late', 'oversize', 'replay', 'paths')
    for item in level.checks_allow:
        if (not isinstance(item, tuple) or len(item) != 3 or item[0] not in from_checks
                or not all(isinstance(part, str) and part.strip() for part in item)):
            return ('each entry of LEVEL.checks_allow must be (check, name pattern, reason), the check one of '
                    + ', '.join(from_checks) + ', and every part written out.')
    if preview != int(preview):
        return 'the preview time in LEVEL.briefing must be a whole number of seconds (docs/format.md, "The level list").'
    if level.footholds is not None:
        from ..footholds import settings_of
        try:
            settings_of(level.footholds)
        except ValueError as error:
            return f'LEVEL.footholds: {error}'
    return None


_installed = False


def install():
    """Add every LEVEL in this folder to the registries the build reads. Safe to call repeatedly."""
    global _installed
    if _installed:
        return
    _installed = True
    from .. import productions, scenes, terrain

    for key, level in discover().items():
        if key in scenes.SONGS:
            raise ValueError(f'gunkata/levels: the key {key} belongs to one of the example levels. Choose another.')
        scenes.SONGS[key] = (level.title, level.artist)
        scenes.VERSIONS[key] = level.version
        scenes.BUILDERS[key] = level.builder
        scenes.ENEMY_SETS[key] = level.enemy_set
        scenes.DOWNBEATS[key] = level.downbeat
        if level.ends:
            scenes.ENDS[key] = level.ends
        for table, value in ((scenes.PERCH_STYLES, level.perch_style), (scenes.SHELL_STYLES, level.shell_style),
                             (scenes.OBSTACLE_SETS, 'Rocks' if level.shell_style else None),
                             (scenes.MODKIT_ENEMY_SETS, level.modkit_enemy_set),
                             (scenes.MODKIT_SHELL_STYLES, level.modkit_shell_style),
                             (scenes.MODKIT_PERCH_STYLES, level.modkit_perch_style),
                             (productions.FAMILIES, level.family), (terrain.DISTRICTS, level.districts)):
            if value is not None:
                table[key] = value
        scenes.LEVEL_PACKS[key] = tuple(level.packs)
        if level.footholds is not None:
            scenes.FOOTHOLDS[key] = level.footholds
        if level.checks_allow:
            scenes.WORLD_ALLOW[key] = tuple(level.checks_allow)
        productions.BRIEFINGS[key] = (int(level.briefing[0]), level.briefing[1])
        productions.PALETTE_CUES[key] = tuple(level.palette_cues)


# -- small helpers for a level module (docs/worlds.md) ---------------------------------------------
def placement(key, x, y, z, yaw=0.0, scale=1.0):
    """One placed copy of the model `key`. `yaw` in degrees turns it about the vertical."""
    from math import cos, radians, sin

    half = radians(yaw) / 2
    return {'name': key, 'point': f'{x:.5g},{y:.4g},{z:.6g},0,{sin(half):.5g},0,{cos(half):.5g}',
            'scale': f'{scale:g},{scale:g},{scale:g}'}


def static_ranges(placements, behind=4, ahead=2):
    """Static culling ranges, one per 16 m slice: each prop exists from `behind` slices before its own."""
    from math import floor

    cells = {}
    for member in placements:
        cells.setdefault(floor(float(member['point'].split(',')[2]) / 16), []).append(member)
    return [{'range': f'{max(-1, cell - behind)},{cell + ahead}', 'members': members}
            for cell, members in sorted(cells.items())]


def awake(active):
    """Dynamic culling ranges for `(placement, wake_seconds)` pairs: each animated prop exists from two
    slices before the player's slice at `wake_seconds` (give a time before its first cue) to four past it."""
    from ..scenes import _awake

    return _awake(active)
