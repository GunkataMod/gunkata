#!/usr/bin/env python3
"""Hand a level you built to the Gunkata app, for its "My levels" page.

    python3 tools/add_to_app.py "local-scenes/Song - World.zip" [more.zip ...] [--json]

Copies each built level ZIP (the one ``python3 -m gunkata cinematic`` writes, with the song in it) into the app's
inbox, ``my-levels/inbox/`` in the app's data folder, with the level's own enemy packs (``Name.packs/<id>/``
beside the ZIP) when it brings any. The next time the Gunkata app starts, or its window comes back to the front,
it checks each one and lists it under My levels, where the person presses Install. This tool does not need the
app to be running, never talks to a headset or the game, and never uploads anything.

The checks here are light: a regular file (not a link), a ZIP with ``level.pw`` and the song it names, and the
level's own packs beside it. The app checks every level again, fully, before it lists it.

The original ZIP and its packs are only read: never changed, moved or deleted. The packs folder is copied first,
then the ZIP as ``<name>.zip.part``, renamed to ``<name>.zip`` when complete, so the app never sees half a file.
A ZIP of the same name already waiting in the inbox is replaced.

The data folder is found exactly as the app finds it (``app/core/src/platform.rs``, ``data_dir``):
``GUNKATA_APP_DATA`` when set; else on macOS ``~/Library/Application Support/Gunkata``, on Windows
``%APPDATA%\\Gunkata``, on Linux ``$XDG_DATA_HOME/gunkata`` or ``~/.local/share/gunkata``, each with its former
name (``WhipFit``, ``whipfit``) when only that folder exists.

Exit status: 0 every ZIP was copied; 1 a file was refused (the others are still copied), or the app's
``my-levels`` folder or its inbox is a link (nothing is copied); 2 the app's data folder does not exist (open the
Gunkata app once, then run this again). Two ZIPs of the same file name in one call: the second is refused.

Warnings do not change the exit status: the app has not shown My levels yet (no ``my-levels/app-version``, which
app 0.4.3 and newer write), or the Python running this is the Microsoft Store one on Windows, which may keep what
it writes under %APPDATA% where the app cannot see it. Standard library only, Python 3.9 or newer.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import zipfile

APP_DOWNLOAD = 'https://github.com/GunkataMod/gunkata/releases/latest'
MIN_APP_VERSION = '0.4.3'
MAX_ZIP_BYTES = 256 * 1024 * 1024        # the app refuses a larger level (mine::inspect)
META_NAME = 'gunkata.pw_meta'            # the entry of a built level that records the packs it needs
PACK_ID = re.compile(r'[a-z0-9]+(?:[.-][a-z0-9]+)*')     # the only pack ids joined to a path (at most 64 characters)
MAX_PACK_ID = 64
MAX_JSON_BYTES = 16 * 1024 * 1024        # level.pw and gunkata.pw_meta are read only up to this
VERSION_MARKER = 'app-version'           # my-levels/app-version: written by app 0.4.3 and newer when it reads My levels
MAX_PACK_FILES = 256                     # a sanity bound for the copy; the app holds packs to far less
MAX_PACK_BYTES = 64 * 1024 * 1024
# The kit's own packs, by the sha256 of their pack.json: every Gunkata game has them, so a level never carries
# them. The app decides the same way, by hash (app/core/src/packs.rs, is_builtin). modkit/known_builds.json is the
# authority; tests/test_add_to_app.py checks that this copy agrees with it.
BUILTIN_PACK_SHA256 = (
    '7ad54a48eb664efe6b6e15753355716ee9774b931cd4656b8f4feca7a58d0466',   # gunkata.marines 1.0.0
    '2cdc7cfdfe26657840a679b20225ae0418ede18a0eeec45c565c4d00b8f2cc25',   # gunkata.programs 1.0.0
)


class Refused(Exception):
    """A file this tool will not hand over. `code` names the reason, `hint` says what to do."""

    def __init__(self, code, message, hint=''):
        super().__init__(message)
        self.code, self.message, self.hint = code, message, hint


# ---- the app's data folder: the same rules as app/core/src/platform.rs

def home(environ=None, platform=None):
    """The home folder as platform.rs names it: USERPROFILE before HOME on Windows, HOME first elsewhere."""
    environ = os.environ if environ is None else environ
    platform = sys.platform if platform is None else platform
    names = ('USERPROFILE', 'HOME') if platform == 'win32' else ('HOME', 'USERPROFILE')
    for name in names:
        if environ.get(name):
            return Path(environ[name])
    return None


def pick_data_dir(base, name, legacy):
    """`name` under `base`, unless only the folder of the app's former name (`legacy`) exists there."""
    current, old = Path(base) / name, Path(base) / legacy
    return old if not current.exists() and old.is_dir() else current


def data_dir(environ=None, platform=None):
    """Where the Gunkata app keeps its data on this computer."""
    environ = os.environ if environ is None else environ
    platform = sys.platform if platform is None else platform
    if 'GUNKATA_APP_DATA' in environ:
        return Path(environ['GUNKATA_APP_DATA'])
    base_home = home(environ, platform) or Path('.')
    if platform == 'darwin':
        return pick_data_dir(base_home / 'Library' / 'Application Support', 'Gunkata', 'WhipFit')
    if platform == 'win32':
        base = Path(environ['APPDATA']) if 'APPDATA' in environ else base_home
        return pick_data_dir(base, 'Gunkata', 'WhipFit')
    base = Path(environ['XDG_DATA_HOME']) if 'XDG_DATA_HOME' in environ else base_home / '.local' / 'share'
    return pick_data_dir(base, 'gunkata', 'whipfit')


def inbox_dir(data):
    return Path(data) / 'my-levels' / 'inbox'


# ---- the light checks

def packs_folder(level_zip):
    """Where the level builder writes a level's own packs: `Name.zip` -> `Name.packs`."""
    return level_zip.with_name(level_zip.stem + '.packs')


def _read_bounded(archive, name, level_zip):
    """One small entry of the ZIP, refused when it says, or turns out, to be larger than MAX_JSON_BYTES."""
    too_large = Refused('not_a_level', f'{level_zip.name}: its {name} is larger than {MAX_JSON_BYTES // (1024 * 1024)} MB, '
                                       'which no built level has.', 'Build the level again.')
    if archive.getinfo(name).file_size > MAX_JSON_BYTES:
        raise too_large
    with archive.open(name) as entry:
        data = entry.read(MAX_JSON_BYTES + 1)
    if len(data) > MAX_JSON_BYTES:
        raise too_large
    return data


def inspect(level_zip):
    """Check one built level lightly. -> {'title', 'packs': [pack ids of its own, to copy]}; raises Refused."""
    try:
        info = os.lstat(level_zip)
    except OSError:
        raise Refused('not_found', f'{level_zip} was not found.', 'Give the path of the ZIP the level builder wrote.')
    if stat.S_ISLNK(info.st_mode):
        raise Refused('symlink', f'{level_zip} is a link, not the level itself.', 'Give the path of the ZIP itself.')
    if not stat.S_ISREG(info.st_mode):
        raise Refused('not_a_file', f'{level_zip} is not a file.', 'Give the path of the ZIP the level builder wrote.')
    if info.st_size > MAX_ZIP_BYTES:
        raise Refused('too_large', f'{level_zip.name} is {info.st_size // (1024 * 1024)} MB; the app takes levels up to '
                                   f'{MAX_ZIP_BYTES // (1024 * 1024)} MB.', 'Check that this is a built level.')
    hint = 'Give the ZIP "python3 -m gunkata cinematic" wrote, the one with the song in it.'
    try:
        with zipfile.ZipFile(level_zip) as archive:
            names = set(archive.namelist())
            if 'level.pw' not in names:
                raise Refused('not_a_level', f'{level_zip.name} is not a built Pistol Whip level: it has no level.pw.', hint)
            try:
                level = json.loads(_read_bounded(archive, 'level.pw', level_zip).decode('utf-8-sig'))
            except (ValueError, UnicodeDecodeError):
                level = None
            if not isinstance(level, dict):
                raise Refused('not_a_level', f'{level_zip.name} is not a built Pistol Whip level: its level.pw is not a '
                                             'JSON object.', hint)
            song = level.get('songLocation') if isinstance(level.get('songLocation'), str) and level.get('songLocation') else 'song.ogg'
            if song not in names:
                raise Refused('no_audio', f'{level_zip.name} has no {song}. It looks like a level that was already packed '
                                          'for sharing.', 'Give the built level, the one with the song in it.')
            packs = []
            if META_NAME in names:
                try:
                    listed = json.loads(_read_bounded(archive, META_NAME, level_zip).decode('utf-8-sig'))['requires']['packs']
                    ok = isinstance(listed, list) and all(isinstance(entry, dict) and isinstance(entry.get('id'), str)
                                                          for entry in listed)
                except (ValueError, UnicodeDecodeError, KeyError, TypeError):
                    ok = False
                if not ok:
                    raise Refused('not_a_level', f'{level_zip.name}: its {META_NAME} does not list the level\'s packs as '
                                                 '{"requires": {"packs": [{"id", "version", "sha256"}]}}.',
                                  'Build the level again.')
                for entry in listed:
                    if entry.get('sha256') in BUILTIN_PACK_SHA256:
                        continue
                    if len(entry['id']) > MAX_PACK_ID or not PACK_ID.fullmatch(entry['id']):
                        raise Refused('not_a_level', f'{level_zip.name} names an enemy pack "{entry["id"]}", which is not a '
                                                     'pack id.', 'Build the level again.')
                    packs.append(entry['id'])
    except zipfile.BadZipFile:
        raise Refused('not_a_zip', f'{level_zip.name} is not a ZIP file.', hint)
    except OSError as error:
        raise Refused('unreadable', f'{level_zip.name} could not be read: {error.strerror or error}.', hint)
    title = level.get('sceneDisplayName') if isinstance(level.get('sceneDisplayName'), str) else ''
    found = {'title': title.strip() or level_zip.stem, 'packs': packs, 'packs_folder': None}
    if packs:
        folder = packs_folder(level_zip)
        if os.path.islink(folder):
            raise Refused('unsafe_packs', f'{folder} is a link; the level\'s packs must be a real folder beside the ZIP.',
                          'Put the folder the level builder wrote beside the ZIP.')
        for pack_id in packs:
            pack = folder / pack_id
            if os.path.islink(pack) or os.path.islink(pack / 'pack.json') or not (pack / 'pack.json').is_file():
                raise Refused('packs_missing', 'This level brings its own enemies, and their folder was not found beside '
                                               f'the ZIP: {pack / "pack.json"} is missing.',
                              f'Put the folder "{folder.name}" the level builder wrote (with "{pack_id}" inside it) next to '
                              f'"{level_zip.name}", or build the level again.')
        found['packs_folder'] = folder
    return found


def _pack_files(pack):
    """Every regular file under one pack folder, as relative paths. Refuses links and anything else odd."""
    out, total = [], 0
    for root, dirs, files in os.walk(pack, followlinks=False):
        for name in dirs + files:
            path = Path(root) / name
            mode = os.lstat(path).st_mode
            if stat.S_ISLNK(mode):
                raise Refused('unsafe_packs', f'{path} is a link. A pack holds plain files only.',
                              'Put the pack folder the level builder wrote beside the ZIP.')
            if name in files:
                if not stat.S_ISREG(mode):
                    raise Refused('unsafe_packs', f'{path} is not a plain file.', 'Put the pack folder the level builder '
                                                                                  'wrote beside the ZIP.')
                total += os.lstat(path).st_size
                out.append(path.relative_to(pack))
    if len(out) > MAX_PACK_FILES or total > MAX_PACK_BYTES:
        raise Refused('packs_too_large', f'{pack} holds {len(out)} files of {total} bytes; that is not an enemy pack.',
                      'Put the pack folder the level builder wrote beside the ZIP.')
    return out


# ---- the copy

def _copy_bytes(source, destination):
    """Copy a file into a NEW file: created exclusively and never through a link, so a link planted at the destination
    after it was cleared makes the copy fail instead of writing somewhere else."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
    with open(source, 'rb') as reader:
        handle = os.open(destination, flags, 0o644)
        with os.fdopen(handle, 'wb') as writer:
            shutil.copyfileobj(reader, writer, 1024 * 1024)


def _remove(path):
    if os.path.islink(path) or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def hand_over(level_zip, inbox):
    """Copy one checked level into the inbox. -> a record of what was copied; raises Refused."""
    level_zip = Path(level_zip)
    found = inspect(level_zip)
    try:
        if level_zip.resolve().parent == inbox.resolve():
            raise Refused('in_inbox', f'{level_zip} is already in the app\'s inbox.', 'Open Gunkata: it reads the inbox '
                                                                                     'when it starts.')
    except OSError:
        pass
    plan = {pack_id: _pack_files(found['packs_folder'] / pack_id) for pack_id in found['packs']}
    name = level_zip.stem
    target, part = inbox / (name + '.zip'), inbox / (name + '.zip.part')
    target_packs, packs_part = inbox / (name + '.packs'), inbox / (name + '.packs.part')
    replaced = target.exists() or os.path.islink(target)
    inbox.mkdir(parents=True, exist_ok=True)
    try:
        for stale in (target, part, target_packs, packs_part):
            _remove(stale)
        if plan:
            for pack_id, files in plan.items():
                for relative in files:
                    destination = packs_part / pack_id / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    _copy_bytes(found['packs_folder'] / pack_id / relative, destination)
            os.replace(packs_part, target_packs)
        _copy_bytes(level_zip, part)
        os.replace(part, target)
    except OSError as error:
        for stale in (part, packs_part):
            try:
                _remove(stale)
            except OSError:
                pass
        if isinstance(error, PermissionError):
            hint = ('A file may be in use or the folder may not be writable: close any program that has the level or '
                    'the inbox open (the Gunkata app importing it, an editor, a file viewer), then try again.')
        else:
            hint = 'The error above is what the system said; fix that, then try again.'
        raise Refused('copy_failed', f'Could not copy {level_zip.name} into {inbox}: {error}.', hint)
    return {'source': str(level_zip), 'title': found['title'], 'zip': str(target),
            'packs': str(target_packs) if plan else None, 'pack_ids': sorted(plan), 'replaced': replaced}


NEXT_STEP = ('Next: open Gunkata (version {version} or newer), go to My levels and press Install. A Quest must be plugged '
             'in, or, in the Windows app, Pistol Whip installed from Steam on this PC. The level holds the song: it is '
             'never uploaded, submitted or sent to anyone, and goes only where you install it.')


def unsafe_inbox(data):
    """A sentence when my-levels or its inbox is a link (the copy could land anywhere) or not a folder, else None."""
    for folder in (Path(data) / 'my-levels', inbox_dir(data)):
        if os.path.islink(folder):
            return f'{folder} is a link, not a folder. Nothing was copied, so that nothing lands outside the app\'s folder.'
        if folder.exists() and not folder.is_dir():
            return f'{folder} is a file, not a folder. Nothing was copied.'
    return None


def warnings_for(data, platform=None, executable=None):
    """Things the person should know that do not stop the copy."""
    platform = sys.platform if platform is None else platform
    executable = sys.executable if executable is None else executable
    out = []
    if not (Path(data) / 'my-levels' / VERSION_MARKER).is_file():
        out.append(f'This Gunkata app has not shown My levels yet: My levels needs app {MIN_APP_VERSION} or newer. If '
                   f'the app has no My levels page, update it ({APP_DOWNLOAD}); the level waits in the inbox and is picked '
                   'up when an app with My levels opens.')
    if platform == 'win32' and 'windowsapps' in str(executable).lower():
        out.append('This is the Microsoft Store Python, which may keep files it writes under %APPDATA% in a private '
                   'folder of its own, where the Gunkata app would not see them (not verified). If the level does not '
                   'appear under My levels, run this with Python from python.org instead (for example '
                   '"py tools\\add_to_app.py ..."), or use "Add a level I built" in the app.')
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('levels', nargs='+', type=Path, metavar='LEVEL.zip', help='A built level ZIP (several allowed).')
    parser.add_argument('--json', action='store_true', help='Print one JSON object instead of sentences.')
    args = parser.parse_args(argv)

    data = data_dir()
    if not data.is_dir():
        message = f'The Gunkata app\'s folder was not found on this computer (looked for {data}).'
        hint = (f'Open the Gunkata app once, then run this again. The app is at {APP_DOWNLOAD} '
                f'(My levels needs version {MIN_APP_VERSION} or newer).')
        if args.json:
            print(json.dumps({'ok': False, 'code': 'no_app_folder', 'message': message, 'hint': hint,
                              'looked_in': str(data), 'copied': [], 'problems': [], 'warnings': []}, indent=1))
        else:
            print(message, file=sys.stderr)
            print(hint, file=sys.stderr)
        return 2

    inbox = inbox_dir(data)
    copied, problems = [], []
    unsafe = unsafe_inbox(data)
    warnings = [] if unsafe else warnings_for(data)
    if not args.json:
        for warning in warnings:
            print(f'Warning: {warning}', file=sys.stderr)
    names = set()
    for level_zip in args.levels:
        try:
            if unsafe:
                raise Refused('unsafe_inbox', unsafe, 'Remove that link or file; the app makes the folder again when it opens.')
            if Path(level_zip).stem.lower() in names:
                raise Refused('same_name', f'{level_zip} has the same file name as a level already copied in this run, and '
                                           'would replace it in the inbox.', 'Rename one of the two files and copy it again.')
            record = hand_over(level_zip, inbox)
            names.add(Path(level_zip).stem.lower())
        except Refused as refused:
            problems.append({'source': str(level_zip), 'code': refused.code, 'message': refused.message,
                             'hint': refused.hint})
            if not args.json:
                print(f'Not copied: {refused.message}', file=sys.stderr)
                if refused.hint:
                    print(f'  {refused.hint}', file=sys.stderr)
            continue
        copied.append(record)
        if not args.json:
            print(f'Copied "{record["title"]}" ({Path(record["source"]).name}) to {record["zip"]}'
                  + (' (replacing the copy that was waiting)' if record['replaced'] else '') + '.')
            if record['packs']:
                print(f'  with its enemy packs ({", ".join(record["pack_ids"])}) in {record["packs"]}.')
    next_step = NEXT_STEP.format(version=MIN_APP_VERSION) if copied else ''
    if args.json:
        print(json.dumps({'ok': not problems, 'data': str(data), 'inbox': str(inbox), 'copied': copied,
                          'problems': problems, 'warnings': warnings, 'next': next_step}, indent=1))
    elif copied:
        print('The original files were not changed.')
        print(next_step)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
