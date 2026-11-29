#!/usr/bin/env python3
"""A stand-in for the mod-kit helper (modkit/gunkata_modkit.py), with the same interface.

`build IN OUT --work DIR [--gun-entry]` writes IN plus a marker and OUT.json beside it;
`verify IN OUT --work DIR` checks that. `sequences IN OUT [--known-sha256 HASH]` writes the synthetic sequence cache
FAKE_PATCHER_SEQUENCES names, if IN is the stand-in original or a build of this fake kit whose hash the caller names
(the real helper also has a list of known builds; this one has none). Output is JSON lines like the real helper's.
FAKE_PATCHER_FAIL=build|verify makes that command fail. FAKE_PATCHER_KIT=old makes it an older kit with fewer features. Each call is appended to FAKE_PATCHER_LOG.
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


args = [arg for arg in sys.argv[1:] if arg != '--gun-entry']
gun_entry = '--gun-entry' in sys.argv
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
with open(os.environ['FAKE_PATCHER_LOG'], 'a') as log:
    log.write(command + (' --gun-entry' if gun_entry else '') + '\n')
if command == 'version':
    say(event='result', ok=True, tool='gunkata-modkit', kit_version=KIT_VERSION, game_version=os.environ.get('FAKE_PATCHER_GAME', '1.6.0.2'),
        source_sha256='0' * 64)
    sys.exit(0)
source, out = args[1], args[2]
if command == 'sequences':
    # The real helper reads the game file; this one checks it was given the stand-in original and
    # hands over the synthetic cache FAKE_PATCHER_SEQUENCES names. It records whether the input was there.
    body = open(source, 'rb').read() if os.path.isfile(source) else b''
    with open(os.environ['FAKE_PATCHER_LOG'] + '.sequences', 'a') as log:
        log.write(source + '\n')
    if not body.startswith(b'ORIGINAL') or (MARKER in body and sha(body) not in known):
        say(event='result', ok=False, code='not_original', message='This is neither the original Pistol Whip 1.6.0.2 game file nor a file Gunkata patched from it. Nothing was written.')
        sys.exit(2)
    say(event='progress', message='Reading the enemy sequences from your game file')
    cache = json.load(open(os.environ['FAKE_PATCHER_SEQUENCES']))
    json.dump(cache, open(out, 'w'), ensure_ascii=False, separators=(',', ':'))
    say(event='result', ok=True, output=out, count=len(cache['sequences']), game_version='1.6.0.2', read_from='patched' if MARKER in body else 'original')
    sys.exit(0)
if os.environ.get('FAKE_PATCHER_FAIL') == command:
    print('AssertionError: data.unity3d is not the 1.6.0.2 original', file=sys.stderr)
    say(event='result', ok=False, code='verify_failed' if command == 'verify' else 'kit_assertion',
        message='The kit stopped at a check: data.unity3d is not the 1.6.0.2 original')
    sys.exit(1)
original = open(source, 'rb').read()
patched = original + MARKER + (b'GUN ENTRY\n' if gun_entry else b'') + (b'OLD KIT\n' if OLD else b'')
if command == 'build':
    say(event='progress', message='extracting data.unity3d')
    open(out, 'wb').write(patched)
    record = dict(format=1, tool='gunkata-modkit', kit_version=KIT_VERSION, game_version='1.6.0.2', input_sha256=sha(original),
                  output_sha256=sha(patched), options={'gun_entry': gun_entry}, features=FEATURES)
    json.dump(record, open(out + '.json', 'w'))
    say(event='result', ok=True, **record)
elif command == 'verify':
    record = json.load(open(out + '.json'))
    if open(out, 'rb').read() not in (original + MARKER, original + MARKER + b'GUN ENTRY\n', original + MARKER + b'OLD KIT\n') or record['output_sha256'] != sha(open(out, 'rb').read()):
        say(event='progress', message='VERIFY FAILED')
        say(event='result', ok=False, code='verify_failed', message='The kit stopped at a check.')
        sys.exit(1)
    say(event='progress', message='VERIFY OK  (0s)')
    say(event='result', ok=True, verified=True, input_sha256=sha(original), output_sha256=record['output_sha256'], features=FEATURES)
