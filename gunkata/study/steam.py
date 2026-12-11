"""The study's source in a Steam game folder (Pistol Whip 1.6.0.3 for Windows), read only.

The Quest game file packs its serialized files in one data.unity3d; a Steam folder keeps the same files loose in
`Pistol Whip_Data/`. The charts step reads the same five files from either (DATA_FILES), and recognises classes by the
class names of the folder's own globalgamemanagers.assets (charts.CLASS_NAMES), as the mod kit's `sequences` command
does for the enemy sequences.

The version check is the mod kit's: every file the kit's description of steam-windows-1.6.0.3 lists
(modkit/kit/platforms/steam_windows_1_6_0_3.py) must have its original sha256. A folder the kit has set up has the
originals of the files it replaced in the backup beside it (`<game folder>.gunkata-backup/files/`); they are read
from there, after the same check. Anything else is refused, and nothing is written. Only the charts are read from a
Steam folder so far; the worlds and their grids are read from the Quest file only.
"""
import hashlib
import os
from pathlib import Path

from . import common as C

BUILD_ID = 'steam-windows-1.6.0.3'
DATA_FOLDER = 'Pistol Whip_Data'
DATA_FILES = ('sharedassets1.assets', 'level1', 'sharedassets2.assets', 'level2', 'resources.assets')
SCRIPTS_FILE = 'globalgamemanagers.assets'
BACKUP_SUFFIX, BACKUP_FILES = '.gunkata-backup', 'files'


def build():
    """The mod kit's description of the Steam build (identification only: names and hashes)."""
    import sys
    if str(C.REPO) not in sys.path:
        sys.path.insert(0, str(C.REPO))
    from modkit.kit.platforms.steam_windows_1_6_0_3 import BUILD
    return BUILD


def is_folder(path):
    return Path(path).expanduser().is_dir()


def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 22), b''):
            h.update(chunk)
    return h.hexdigest()


def resolve(game_dir, log=print):
    """{file name: path to read} for DATA_FILES and SCRIPTS_FILE, after the version check; raises StudyError."""
    game_dir = Path(game_dir).expanduser().resolve()
    doc = build()
    data = game_dir / DATA_FOLDER
    if not data.is_dir():
        raise C.StudyError('%s is not a Steam Pistol Whip folder (it has no %s). Give the folder Steam installed: in '
                           'Steam, right-click Pistol Whip, Manage, Browse local files.' % (game_dir, DATA_FOLDER))
    backup = Path(str(game_dir).rstrip('/\\') + BACKUP_SUFFIX) / BACKUP_FILES
    paths, from_backup = {}, []
    for rel, info in sorted(doc['container']['files'].items()):
        here = game_dir.joinpath(*rel.split('/'))
        if here.is_file() and here.stat().st_size == info['bytes'] and _sha256(here) == info['sha256']:
            paths[rel] = here
            continue
        saved = backup.joinpath(*rel.split('/'))
        if saved.is_file() and saved.stat().st_size == info['bytes'] and _sha256(saved) == info['sha256']:
            paths[rel] = saved
            from_backup.append(rel.rsplit('/', 1)[-1])
            continue
        raise C.StudyError('%s is not the original of Pistol Whip %s (Steam), and no saved original was found beside '
                           'the folder. The study reads the original files only: let Steam verify the game files '
                           '(Properties, Installed Files, "Verify integrity of game files"), or restore them with '
                           'Gunkata, then try again. Nothing was written.' % (rel, doc['game']['version']))
    out = {}
    for name in DATA_FILES + (SCRIPTS_FILE,):
        rel = '%s/%s' % (DATA_FOLDER, name)
        path = paths.get(rel) or data / name
        if not Path(path).is_file():
            raise C.StudyError('The game folder has no %s. Let Steam verify the game files. Nothing was written.' % rel)
        out[name] = str(path)
    log('game folder: Steam %s, the original files%s (read only)'
        % (doc['game']['version'], ' (%s from the Gunkata backup beside it)' % ', '.join(from_backup) if from_backup else ''))
    return out


def chart_cache(game_dir, log=print):
    """The chart reader's cache (cache.build) of a Steam folder, with its script class names."""
    from . import cache
    paths = resolve(game_dir, log)
    c = cache.build([paths[n] for n in DATA_FILES])
    c['scripts'] = cache.script_names(paths[SCRIPTS_FILE])
    return c
