"""loose.py - the "loose files" container: a game installed as a folder of files (the PC builds), patched in place.

The Quest build is one OBB file, and the kit writes a patched COPY of it. A PC build is a folder Steam owns, and
the game only reads that folder, so the files have to be replaced where they are. This module does that with the
rules the app keeps for the Quest file, and nothing else: it copies, hashes and renames. It knows nothing about
Unity and imports the standard library only.

    <library>/steamapps/common/Pistol Whip/                 the game folder (never deleted, never emptied)
    <library>/steamapps/common/Pistol Whip.gunkata-backup/  beside it: the originals of every file that is replaced
        manifest.json     which files, with the size and sha256 each had when it was saved
        installed.json    present while a patch is installed: the sha256 each replaced file has now
        files/...         the originals, at their paths relative to the game folder

The rules:
  * A game folder is patched only when each file to be replaced is the ORIGINAL (its sha256 is the one the build
    description records), or is the Gunkata build recorded in installed.json (or one the caller names as a known
    Gunkata build) AND its original is in an intact backup. Anything else stops with `not_original` and nothing is
    written: a file Steam updated, a file changed by hand, a build whose backup is gone.
  * A file is saved before it is replaced, and only if it is the original. The saved copy is hashed against the
    recorded original before any file of the game is touched.
  * The backup is never deleted and never overwritten. A saved file that no longer has its recorded hash stops
    everything with `backup_damaged`.
  * A replacement is copied to a temporary name in the same folder and renamed over the game's file, so a file is
    either the old one or the new one, never half of each.
  * After installing, every replaced file is hashed again. If one is wrong, or anything fails on the way, the
    originals are put back from the backup before the error is reported.
  * `restore` puts every saved original back, checks the hashes and keeps the backup.
  * Paths are relative to the game folder and may not leave it; links are refused.

Enabled only for a build description of this container type whose status is "supported": `install` and `restore`
take the build description and refuse any other (`disabled`). steam_windows_1_6_0_3.py is "supported" and marked
experimental (kit 0.9.0): proven in a Windows VM to boot, list and run a custom level; not yet played in a headset.
Whether the game is running is the caller's check (gunkata_modkit.py refuses `game_running` on Windows when
"Pistol Whip.exe" is in the task list, and the app checks before it calls); on Windows a replace over a file the
game holds open also fails, and the originals are then put back. See docs/steam.md.
"""
import hashlib
import json
import os
import shutil

FORMAT = 1
TOOL = 'gunkata-modkit'
BACKUP_SUFFIX = '.gunkata-backup'
PART_SUFFIX = '.gunkata-part'
MANIFEST, INSTALLED, FILES = 'manifest.json', 'installed.json', 'files'
CONTAINER = 'loose-files'


class LooseError(Exception):
    """A refusal with a code: disabled, no_folder, bad_path, not_original, backup_damaged, no_backup, no_space,
    hash_mismatch, not_installed."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def require_enabled(build):
    """Only a supported build description of this container type may patch a folder."""
    doc = getattr(build, 'doc', None) or {}
    if doc.get('status') != 'supported' or (doc.get('container') or {}).get('type') != CONTAINER:
        raise LooseError('disabled', 'Patching a game folder in place is switched off: there is no supported build '
                         'description for a game installed as loose files yet (docs/steam.md).')


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as file:
        for block in iter(lambda: file.read(1 << 22), b''):
            digest.update(block)
    return digest.hexdigest()


def backup_dir(game_dir):
    """The backup folder: beside the game folder, never inside it (Steam's "verify" only looks inside)."""
    game_dir = os.path.abspath(game_dir)
    return game_dir.rstrip('/\\') + BACKUP_SUFFIX


def _inside(root, relative):
    """The absolute path of `relative` under `root`; refuses anything that is not a plain path inside it."""
    if not isinstance(relative, str) or not relative or os.path.isabs(relative) or '\\' in relative or relative.startswith('/'):
        raise LooseError('bad_path', '%r is not a relative path with forward slashes.' % (relative,))
    parts = relative.split('/')
    if any(part in ('', '.', '..') for part in parts) or ':' in relative:
        raise LooseError('bad_path', '%r may not leave the game folder.' % relative)
    path = os.path.join(root, *parts)
    walk = root
    for part in parts:
        walk = os.path.join(walk, part)
        if os.path.islink(walk):
            raise LooseError('bad_path', '%r goes through a link.' % relative)
    return path


def _read_json(path):
    try:
        with open(path, encoding='utf-8') as file:
            return json.load(file)
    except (OSError, ValueError):
        return None


def _write_json(path, value):
    part = path + PART_SUFFIX
    with open(part, 'w', encoding='utf-8') as file:
        json.dump(value, file, indent=1, sort_keys=True)
        file.write('\n')
        file.flush()
        os.fsync(file.fileno())
    os.replace(part, path)


def _replace(part, target, tries=5):
    """os.replace, tried again for a few seconds when Windows says the target is in use (a virus scanner that has just
    opened it, say). A file that stays in use fails as before."""
    import time
    for attempt in range(tries):
        try:
            os.replace(part, target)
            return
        except PermissionError:
            if attempt == tries - 1:
                raise
            time.sleep(0.5 * (attempt + 1))


def _copy_into_place(source, target):
    """Copy `source` to a temporary name beside `target`, then rename it over `target`."""
    os.makedirs(os.path.dirname(target), exist_ok=True)
    part = target + PART_SUFFIX
    try:
        with open(source, 'rb') as src, open(part, 'wb') as dst:
            shutil.copyfileobj(src, dst, 1 << 22)
            dst.flush()
            os.fsync(dst.fileno())
        _replace(part, target)
    finally:
        if os.path.exists(part):
            os.remove(part)


def _need_space(folder, wanted):
    os.makedirs(folder, exist_ok=True)
    free = shutil.disk_usage(folder).free
    if free < wanted:
        raise LooseError('no_space', 'This needs about %.1f GB free in %s; there are %.1f GB. Nothing was written.'
                         % (wanted / 1e9, folder, free / 1e9))


def read_backup(game_dir):
    """-> the manifest of the backup beside `game_dir`, checked file by file, or None when there is no backup."""
    folder = backup_dir(game_dir)
    manifest = _read_json(os.path.join(folder, MANIFEST))
    if manifest is None:
        return None
    if manifest.get('format') != FORMAT or not isinstance(manifest.get('files'), dict):
        raise LooseError('backup_damaged', 'The backup in %s has a manifest this kit cannot read. It was not touched.' % folder)
    for relative, entry in manifest['files'].items():
        saved = _inside(os.path.join(folder, FILES), relative)
        if not os.path.isfile(saved) or os.path.getsize(saved) != entry['bytes'] or sha256(saved) != entry['sha256']:
            raise LooseError('backup_damaged', 'The saved original of %s in %s is missing or changed. It was not touched.'
                             % (relative, folder))
    return manifest


def status(game_dir, originals):
    """What the files named in `originals` ({relative path: sha256 of the original}) are right now.

    -> {'state': 'original' | 'patched' | 'unknown' | 'missing', 'files': {relative: sha256 or None},
        'backup': bool, 'installed': record or None}. Reads only."""
    game_dir = os.path.abspath(game_dir)
    if not os.path.isdir(game_dir):
        raise LooseError('no_folder', '%s is not a folder.' % game_dir)
    found = {}
    for relative in sorted(originals):
        path = _inside(game_dir, relative)
        found[relative] = sha256(path) if os.path.isfile(path) else None
    installed = _read_json(os.path.join(backup_dir(game_dir), INSTALLED))
    mine = (installed or {}).get('files') if isinstance((installed or {}).get('files'), dict) else {}
    if any(value is None for value in found.values()):
        state = 'missing'
    elif all(found[r] == originals[r] for r in originals):
        state = 'original'
    elif mine and set(mine) <= set(found) and all(found[r] == (mine[r] if r in mine else originals[r]) for r in originals):
        state = 'patched'                             # every replaced file is the installed one, every other the original
    else:
        state = 'unknown'
    return {'state': state, 'files': found, 'backup': os.path.isfile(os.path.join(backup_dir(game_dir), MANIFEST)), 'installed': installed}


def backup(game_dir, originals):
    """Save the original of every file in `originals` ({relative path: sha256}) beside the game folder.

    A file already saved is checked and left alone; a file is saved only while the game still has the original.
    -> the manifest. Never deletes or overwrites a saved file."""
    game_dir = os.path.abspath(game_dir)
    if not os.path.isdir(game_dir):
        raise LooseError('no_folder', '%s is not a folder.' % game_dir)
    folder = backup_dir(game_dir)
    manifest = read_backup(game_dir) or {'format': FORMAT, 'tool': TOOL, 'files': {}}
    todo = []
    for relative in sorted(originals):
        if relative in manifest['files']:
            if manifest['files'][relative]['sha256'] != originals[relative]:
                raise LooseError('backup_damaged', 'The backup holds another file as the original of %s. It was not touched.' % relative)
            continue
        path = _inside(game_dir, relative)
        if not os.path.isfile(path):
            raise LooseError('not_original', '%s is missing from the game folder. Nothing was written.' % relative)
        todo.append((relative, path))
    for relative, path in todo:                       # every check before the first write
        if sha256(path) != originals[relative]:
            raise LooseError('not_original', '%s is not the original file of this build of the game, and there is no '
                             'saved original of it. Let Steam verify the game files, then try again. Nothing was written.' % relative)
    if todo:
        _need_space(folder, sum(os.path.getsize(path) for _, path in todo) + (64 << 20))
    for relative, path in todo:
        saved = _inside(os.path.join(folder, FILES), relative)
        if os.path.exists(saved):                     # a file without a manifest entry: never overwrite, never trust
            raise LooseError('backup_damaged', '%s is already in the backup but not in its manifest. It was not touched.' % relative)
        _copy_into_place(path, saved)
        if sha256(saved) != originals[relative]:
            raise LooseError('hash_mismatch', 'The copy of %s in the backup does not match the original.' % relative)
        manifest['files'][relative] = {'bytes': os.path.getsize(saved), 'sha256': originals[relative]}
        _write_json(os.path.join(folder, MANIFEST), manifest)
    return manifest


def _put_back(game_dir, manifest, only=None):
    folder = backup_dir(game_dir)
    for relative, entry in sorted(manifest['files'].items()):
        if only is not None and relative not in only:
            continue
        target = _inside(game_dir, relative)
        if os.path.isfile(target) and os.path.getsize(target) == entry['bytes'] and sha256(target) == entry['sha256']:
            continue
        _copy_into_place(_inside(os.path.join(folder, FILES), relative), target)
        if sha256(target) != entry['sha256']:
            raise LooseError('hash_mismatch', '%s could not be restored: the copy does not match the saved original.' % relative)


def install(build, game_dir, replacements, record=None, known_patched=None):
    """Replace files of the game folder. `replacements` = {relative path: path of the new file}.

    The originals' hashes come from the build description (container.files[relative].sha256). A file that is not the
    original may be replaced only when its original is in the backup and the file is the build installed.json records,
    or one of `known_patched` ({relative: set of sha256 of known Gunkata builds}). Each file is saved first (backup),
    then replaced, then hashed again; on any failure the originals are put back.
    -> {'files': {relative: sha256 of the new file}, 'backup': folder}"""
    require_enabled(build)
    game_dir = os.path.abspath(game_dir)
    described = build.doc['container'].get('files') or {}
    originals = {}
    for relative, new_file in replacements.items():
        if relative not in described or not described[relative].get('sha256'):
            raise LooseError('bad_path', '%s is not a file the build description lets the kit replace.' % relative)
        if not os.path.isfile(new_file):
            raise LooseError('no_folder', '%s does not exist.' % new_file)
        originals[relative] = described[relative]['sha256']
    now = status(game_dir, originals)
    manifest = read_backup(game_dir)
    saved = set((manifest or {}).get('files', {}))
    recorded = ((now.get('installed') or {}).get('files') or {}) if isinstance((now.get('installed') or {}).get('files'), dict) else {}
    for relative in originals:                        # not the original: only a known Gunkata build whose original is saved
        current = now['files'][relative]
        if current == originals[relative]:
            continue
        known = current is not None and (recorded.get(relative) == current or current in (known_patched or {}).get(relative, ()))
        if relative not in saved or not known:
            raise LooseError('not_original', '%s is neither the original file of this build of the game nor a Gunkata build whose '
                             'original is saved. Let Steam verify the game files, then try again. Nothing was written.' % relative)
    wanted = {relative: sha256(new_file) for relative, new_file in replacements.items()}
    _need_space(game_dir, sum(os.path.getsize(path) for path in replacements.values()) + (64 << 20))
    manifest = backup(game_dir, {r: h for r, h in originals.items() if now['files'][r] == h or r not in saved})
    folder = backup_dir(game_dir)
    try:
        for relative, new_file in sorted(replacements.items()):
            _copy_into_place(new_file, _inside(game_dir, relative))
        got = {relative: sha256(_inside(game_dir, relative)) for relative in replacements}
        if got != wanted:
            raise LooseError('hash_mismatch', 'A replaced file does not have the bytes that were built. The originals were put back.')
        _write_json(os.path.join(folder, INSTALLED), dict(record or {}, format=FORMAT, tool=TOOL, build=build.id, files=got))
    except BaseException:
        _put_back(game_dir, manifest, only=set(replacements))
        if os.path.exists(os.path.join(folder, INSTALLED)):
            os.remove(os.path.join(folder, INSTALLED))
        raise
    return {'files': got, 'backup': folder}


def verify(game_dir):
    """The installed files still have the hashes recorded when they were installed, and the backup is whole."""
    manifest = read_backup(game_dir)
    if manifest is None:
        raise LooseError('no_backup', 'There is no backup beside %s.' % os.path.abspath(game_dir))
    installed = _read_json(os.path.join(backup_dir(game_dir), INSTALLED))
    if not installed:
        raise LooseError('not_installed', 'No patch is recorded for %s.' % os.path.abspath(game_dir))
    for relative, digest in installed['files'].items():
        path = _inside(os.path.abspath(game_dir), relative)
        if not os.path.isfile(path) or sha256(path) != digest:
            raise LooseError('hash_mismatch', '%s is not the file that was installed (Steam may have restored or updated it).' % relative)
    return {'verified': True, 'files': installed['files']}


def restore(build, game_dir):
    """Put every saved original back and check it. The backup stays where it is."""
    require_enabled(build)
    game_dir = os.path.abspath(game_dir)
    manifest = read_backup(game_dir)
    if manifest is None:
        raise LooseError('no_backup', 'There is no backup beside %s. Steam can restore the game: Properties > Installed Files > '
                         '"Verify integrity of game files".' % game_dir)
    _put_back(game_dir, manifest)
    record = os.path.join(backup_dir(game_dir), INSTALLED)
    if os.path.exists(record):
        os.remove(record)
    return {'restored': sorted(manifest['files']), 'backup': backup_dir(game_dir)}
