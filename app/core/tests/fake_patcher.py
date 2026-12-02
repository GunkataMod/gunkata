#!/usr/bin/env python3
"""A stand-in for the mod-kit helper (modkit/gunkata_modkit.py), with the same interface.

`build IN OUT --work DIR [--gun-entry] [--opaque-see-through]` writes IN plus a marker and OUT.json beside it;
`verify IN OUT --work DIR` checks that. `sequences IN OUT [--known-sha256 HASH]` writes the synthetic sequence cache
FAKE_PATCHER_SEQUENCES names, if IN is the stand-in original or a build of this fake kit whose hash the caller names
(the real helper also has a list of known builds; this one has none). Output is JSON lines like the real helper's.
FAKE_PATCHER_FAIL=build|verify makes that command fail. FAKE_PATCHER_KIT=old makes it an older kit with fewer features. Each call is appended to FAKE_PATCHER_LOG.

Asset packs, as the real helper has them: `build` and `verify` take `--packs builtin PATH...` (the bytes and the hash of
a build depend on the set of packs, not on their order), `packs validate PATH...`, `packs list FILE [--sha256 H]` and
`packs key --packs ...`. A pack here is a folder with a pack.json: {"id", "version", "name", "author", "provides":
{"enemy_sets": [...]}, "files": {name: {"bytes", "sha256"}}}. The stand-in checks the listed files against their hashes
and refuses a pack whose pack.json has "invalid": true (`bad_pack`), as the real reader refuses a malformed one. The
kit's own packs are the two the real known_builds.json lists. A build with packs is logged as "build --packs ID ...".
"""
import hashlib
import json
import os
import sys

MARKER = b'\nPATCHED BY THE FAKE KIT\n'
FEATURES = ['obstacleSet:Hidden', 'materials:Flat', 'materials:Paint', 'enemySet:Marines', 'enemySet:Programs']
# An older kit, for the tests of "Update Gunkata on your game": FAKE_PATCHER_KIT=old.
OLD = os.environ.get('FAKE_PATCHER_KIT') == 'old'
KIT_VERSION = '0.0.0-old' if OLD else '0.0.0-fake'
if OLD:
    FEATURES = ['obstacleSet:Hidden', 'materials:Flat']


def say(**record):
    print(json.dumps(record), flush=True)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def refuse(code, message, status=2, **extra):
    say(event='result', ok=False, code=code, message=message, **extra)
    sys.exit(status)


with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'modkit', 'known_builds.json'), encoding='utf-8') as file:
    BUILTIN = [dict(id=entry['id'], version=entry['version'], sha256=entry['sha256'], name=entry['folder'].capitalize(), author='Gunkata',
                    provides={'enemy_sets': [entry['folder'].capitalize()], 'prop_materials': []}, builtin=True)
               for entry in json.load(file)['builtin_packs']]


def read_pack(path):
    """One pack folder, checked the way the stand-in checks: its files against their hashes, and the "invalid" mark."""
    try:
        raw = open(os.path.join(path, 'pack.json'), 'rb').read()
        described = json.loads(raw)
    except (OSError, ValueError):
        refuse('bad_pack', f'{path} is not a pack this kit can use: no_pack: it has no pack.json.', pack=path, pack_error='no_pack')
    if described.get('invalid'):
        refuse('bad_pack', f'{path} is not a pack this kit can use: enemy_sets[0].meshes.body: a triangle is degenerate or wound against its normal.',
               pack=path, pack_error='bad_mesh')
    for name, entry in described.get('files', {}).items():
        try:
            body = open(os.path.join(path, *name.split('/')), 'rb').read()
        except OSError:
            refuse('bad_pack', f'{path} is not a pack this kit can use: files.{name}: the file is not in the pack.', pack=path, pack_error='missing_file')
        if len(body) != entry.get('bytes') or sha(body) != entry.get('sha256'):
            refuse('bad_pack', f'{path} is not a pack this kit can use: files.{name}: the file does not have the size and sha256 that pack.json records.',
                   pack=path, pack_error='wrong_hash')
    return dict(id=described['id'], version=described['version'], sha256=sha(raw), name=described.get('name', ''), author=described.get('author', ''),
                license=described.get('license', ''), provides=described.get('provides', {'enemy_sets': [], 'prop_materials': []}), builtin=False,
                bytes=len(raw), triangles=12, path=path)


def take_packs(args):
    """Remove `--packs TOKEN...` from args. -> the packs in the order they are applied (the kit's own, then by id), or None when not given."""
    if '--packs' not in args:
        return None
    at = args.index('--packs')
    end = at + 1
    while end < len(args) and not args[end].startswith('--'):
        end += 1
    tokens = args[at + 1:end]
    del args[at:end]
    packs = []
    for token in tokens:
        packs += BUILTIN if token == 'builtin' else [read_pack(token)]
    for index, pack in enumerate(packs):
        for other in packs[index + 1:]:
            if pack['id'] == other['id'] or set(pack['provides'].get('enemy_sets', [])) & set(other['provides'].get('enemy_sets', [])):
                refuse('pack_conflict', f"These packs cannot go into one build: {pack['id']} and {other['id']}. Nothing was written.", pack_error='pack_conflict')
    return sorted(packs, key=lambda pack: (not pack['builtin'], pack['id']))


def record_of(pack):
    return {key: pack[key] for key in ('id', 'version', 'sha256', 'name', 'provides')}


args = [arg for arg in sys.argv[1:] if arg not in ('--gun-entry', '--opaque-see-through')]
gun_entry = '--gun-entry' in sys.argv
# Settings' "Draw see-through materials solid": recorded in the build's options and key, as the real kit does.
opaque = '--opaque-see-through' in sys.argv
if '--work' in args:
    at = args.index('--work')
    os.makedirs(args[at + 1], exist_ok=True)
    open(os.path.join(args[at + 1], 'scratch'), 'w').close()
    del args[at:at + 2]
known = []
while '--known-sha256' in args:
    at = args.index('--known-sha256')
    known.append(args[at + 1])
    del args[at:at + 2]
command = args[0]
if command == 'packs':
    with open(os.environ['FAKE_PATCHER_LOG'], 'a', encoding='utf-8', newline='\n') as log:
        log.write('packs ' + args[1] + '\n')
    if args[1] == 'validate':
        say(event='result', ok=True, packs=[read_pack(path) for path in args[2:]], pack_format=1, kit_version=KIT_VERSION)
    elif args[1] == 'list':
        wanted = args[args.index('--sha256') + 1] if '--sha256' in args else None
        try:
            record = json.load(open(args[2] if args[2].endswith('.json') else args[2] + '.json', encoding='utf-8'))
            assert record.get('tool') == 'gunkata-modkit' and isinstance(record.get('output_sha256'), str)
        except (OSError, ValueError, AssertionError):
            refuse('no_description', f'{args[2]} is not the JSON this kit writes beside a build.')
        answer = dict(output_sha256=record['output_sha256'], game_version=record.get('game_version'), base={'kit_version': record.get('kit_version')},
                      packs=record.get('packs', []), features=record.get('features', []), build_key=record.get('build_key'),
                      options=record.get('options', {}))
        if wanted:
            answer['matches'] = wanted.lower() == record['output_sha256']
        say(event='result', ok=True, **answer)
    else:
        chosen = take_packs(args)
        say(event='result', ok=True, build_key=sha(' '.join(pack['sha256'] for pack in (BUILTIN if chosen is None else chosen)).encode()))
    sys.exit(0)
packs = take_packs(args)
extra = [pack for pack in (packs or []) if not pack['builtin']]
with open(os.environ['FAKE_PATCHER_LOG'], 'a', encoding='utf-8', newline='\n') as log:
    log.write(command + (' --gun-entry' if gun_entry else '') + (' --opaque-see-through' if opaque else '') + (' --packs ' + ' '.join(pack['id'] for pack in extra) if extra else '') + '\n')
if command == 'version':
    say(event='result', ok=True, tool='gunkata-modkit', kit_version=KIT_VERSION, game_version=os.environ.get('FAKE_PATCHER_GAME', '1.6.0.2'),
        source_sha256='0' * 64)
    sys.exit(0)
source, out = args[1], args[2]
if command == 'sequences':
    # The real helper reads the game file; this one checks it was given the stand-in original and
    # hands over the synthetic cache FAKE_PATCHER_SEQUENCES names. It records whether the input was there.
    body = open(source, 'rb').read() if os.path.isfile(source) else b''
    with open(os.environ['FAKE_PATCHER_LOG'] + '.sequences', 'a', encoding='utf-8', newline='\n') as log:
        log.write(source + '\n')
    if not body.startswith(b'ORIGINAL') or (MARKER in body and sha(body) not in known):
        say(event='result', ok=False, code='not_original', message='This is neither the original Pistol Whip 1.6.0.2 game file nor a file Gunkata patched from it. Nothing was written.')
        sys.exit(2)
    say(event='progress', message='Reading the enemy sequences from your game file')
    cache = json.load(open(os.environ['FAKE_PATCHER_SEQUENCES'], encoding='utf-8'))
    json.dump(cache, open(out, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, separators=(',', ':'))
    say(event='result', ok=True, output=out, count=len(cache['sequences']), game_version='1.6.0.2', read_from='patched' if MARKER in body else 'original')
    sys.exit(0)
if os.environ.get('FAKE_PATCHER_FAIL') == command:
    print('AssertionError: data.unity3d is not the 1.6.0.2 original', file=sys.stderr)
    say(event='result', ok=False, code='verify_failed' if command == 'verify' else 'kit_assertion',
        message='The kit stopped at a check: data.unity3d is not the 1.6.0.2 original')
    sys.exit(1)
original = open(source, 'rb').read()
patched = original + MARKER + (b'GUN ENTRY\n' if gun_entry else b'') + (b'OLD KIT\n' if OLD else b'') + (b'OPAQUE\n' if opaque else b'') \
    + b''.join(b'PACK ' + pack['sha256'].encode() + b'\n' for pack in extra)
applied = ([] if OLD else BUILTIN if packs is None else packs)
FEATURES = FEATURES + [f'enemySet:{name}' for pack in extra for name in pack['provides'].get('enemy_sets', [])]
build_key = sha(('key ' + ' '.join(pack['sha256'] for pack in applied) + (' gun' if gun_entry else '') + (' opaque' if opaque else '')).encode())
if command == 'build':
    say(event='progress', message='Checking that this is the original game file')
    say(event='progress', message='extracting data.unity3d')
    open(out, 'wb').write(patched)
    record = dict(format=1, tool='gunkata-modkit', kit_version=KIT_VERSION, game_version='1.6.0.2', input_sha256=sha(original),
                  output_sha256=sha(patched), options=dict({'gun_entry': gun_entry}, **({'opaque_see_through': True} if opaque else {})), features=FEATURES,
                  packs=[record_of(pack) for pack in applied], build_key=build_key)
    json.dump(record, open(out + '.json', 'w', encoding='utf-8', newline='\n'))
    say(event='result', ok=True, **record)
elif command == 'verify':
    record = json.load(open(out + '.json', encoding='utf-8'))
    if [pack['sha256'] for pack in record.get('packs', [])] != [pack['sha256'] for pack in applied]:
        refuse('packs_mismatch', 'This file was built with other asset packs than the ones given.')
    body = open(out, 'rb').read()
    tail = b''.join(b'PACK ' + pack['sha256'].encode() + b'\n' for pack in extra)
    # Like the real kit, verify takes --opaque-see-through from the record beside the build, not from its own arguments.
    solid = b'OPAQUE\n' if (record.get('options') or {}).get('opaque_see_through') else b''
    if body not in (original + MARKER + solid + tail, original + MARKER + b'GUN ENTRY\n' + solid + tail, original + MARKER + b'OLD KIT\n' + solid + tail) \
            or record['output_sha256'] != sha(body):
        say(event='progress', message='VERIFY FAILED')
        say(event='result', ok=False, code='verify_failed', message='The kit stopped at a check.')
        sys.exit(1)
    say(event='progress', message='VERIFY OK  (0s)')
    say(event='result', ok=True, verified=True, input_sha256=sha(original), output_sha256=record['output_sha256'], features=FEATURES,
        packs=[record_of(pack) for pack in applied])
