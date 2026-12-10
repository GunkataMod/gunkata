"""The publishing line: what must never enter the repository, checked on every tracked and every new file.

The repository is public. It holds our code, our docs and the lessons in prose, and never: anything of the game's
(files, charts, geometry, per-level tables, anything that reconstructs a built-in level), audio, built ZIPs, the
owner's headset recordings, personal names, home paths, usernames, device serials, email addresses, anything from
`private/`, or paths into the maintainer's private study folders.

The files scanned are those git tracks plus those it would add (`git ls-files --cached --others --exclude-standard`),
so a new file is checked before anyone stages it. Personal names and the known device are given only as sha256 hashes
of lower-case words: the test itself must not carry them.

Some findings were already public before this test existed (the owner decided to leave per-level numbers that were
already published, and some public instructions name the project's own GitHub account). They are counted, per file and
per rule, in tests/fixtures/publish_line_allowances.json, so this test fails only on something NEW: a file that gains a
finding, or a finding in a file that had none. The lessons and the worked example (docs/lessons/, examples/) get no
allowance at all.

Run directly to print every finding:  python3 tests/test_publish_line.py --list
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
ALLOWANCES = ROOT / 'tests' / 'fixtures' / 'publish_line_allowances.json'
STRICT = ('docs/lessons/', 'examples/')          # no allowance: these must be clean
SELF = {'tests/test_publish_line.py', 'tests/fixtures/publish_line_allowances.json'}

# sha256 of lower-case words (and one two-word name) that identify the owner, his accounts, or his headset.
# A word of a file is hashed and compared; nothing here can be read back as the name.
PERSONAL = {
    '747c1f37196bf56374143a17d3108b4612e68187d91bae305ca4c6146aca658e',   # surname
    '7d54bd00576a4a740270558d1b75fdeb9641416b739029c990e9cfd897e577da',   # account handle
    '0efaa1803f66410ecd8f2703c0204ed81cde3a703787ae80786eee8cdc313612',   # mail handle
    '64b4d0f47c93ce23d157e68a58767356283dc9b63c459d45d0e0e39b3a64b9b9',   # computer user name
    '719ea4e4d8f1cb2a9b1c9c825734cad1bbf59a82d5bc7392637bb7ff3ef021c0',   # full name (two words)
}
DEVICES = {'211d146143749e4a845ff115d404372cb99a7a90086b69ac773cb37f4b0f409e'}   # the owner's headset serial

# The built-in levels' scene names (as the game files them, and as words). A table row that names one beside three
# or more numbers is a per-level table; a JSON key that is one and holds numbers is a per-level record.
SCENES = ('AnotherDay', 'BlackMagic', 'BlackMagic_Edit', 'DarkSkies', 'Death', 'DestinyIsCalling', 'DownloadTheFuture',
          'DownloadTheFutureREMIX', 'Embers', 'EverBurningFlame', 'FistFight', 'FullThrottle', 'GoodNews',
          'HalloweenParty', 'KickingUpDirt', 'LettingGo', 'Lilith', 'Majesty', 'MyMind', 'NobodyWantsYou', 'NotDeadYet',
          'PrettyWaste', 'RUAfraid', 'Religion', 'Replicants', 'Requiem', 'Revelations', 'SayMas', 'ShortChangeHero',
          'Shred', 'Soulbound', 'StrangeCreatures', 'SwordOfTruth', 'TheFall', 'TheGrave', 'TheHeatSeeker',
          'TheHighPriestess', 'TheOtherSonOfOdin', 'TheWayHome', 'Uprising', 'WellWasted', 'Work', 'Akuma', 'Arbiter')


def _spaced(name):
    return re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', name.replace('_Edit', ''))


SCENE_PATTERN = re.compile(r'\b(?:' + '|'.join(sorted({re.escape(n) for s in SCENES for n in (s, _spaced(s))},
                                                       key=len, reverse=True)) + r')\b')
NUMBER = re.compile(r'(?<![\w.])-?\d+(?:\.\d+)?%?(?![\w.])')

HOME = re.compile(r'(?:/Users/|/home/|[A-Za-z]:\\\\?Users\\\\?)(?!(?:you|your|name|USER|user|me|runner|RUNNER~1|Public|Shared|linuxbrew|\$|<|\{|\*)(?![\w.]))'
                  r'[A-Za-z0-9._-]+')
PRIVATE_STUDY = re.compile(r'~/\.gunkata|\.gunkata/(?:fun|tmp|review|updater|ship)|\bfun/gen/|\bfirstparty_look\b'
                           r'|\brules_audit/|\bmethod2/|\bmusic2body\b|\bfirstparty_data\b')
SECRET = re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----|minisign encrypted secret key|untrusted comment: rsign'
                    r'|TAURI_SIGNING_PRIVATE_KEY\s*=\s*\S{20,}')
EMAIL = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.([A-Za-z]{2,})\b')
NOT_MAIL_ENDINGS = {'png', 'jpg', 'jpeg', 'svg', 'webp', 'gif', 'ico', 'js', 'ts', 'json', 'css', 'py', 'rs', 'md',
                    'toml', 'html', 'wasm', 'mjs', 'cjs', 'map', 'txt'}
ALLOWED_MAIL = re.compile(r'(?:noreply|no-reply)@|@(?:example\.(?:com|org|net)|github\.com$)')
ADB_SERIAL = re.compile(r'\badb(?:\.exe)?\s+-s\s+([A-Za-z0-9]{8,})\b')
SERIAL_SHAPE = re.compile(r'\b(?=[A-Z0-9]{14}\b)(?=(?:[A-Z]*\d){4})(?=(?:\d*[A-Z]){4})[A-Z0-9]{14}\b')
COORDINATES = re.compile(r'-?\d+\.\d+\s*,\s*-?\d+\.\d+\s*,\s*-?\d+\.\d+')
MEDIA = {'.mp3', '.ogg', '.wav', '.flac', '.m4a', '.aac', '.opus', '.wem', '.bnk', '.mp4', '.mov', '.webm', '.mkv',
         '.zip', '.obb', '.apk', '.unity3d', '.7z', '.rar', '.tar', '.gz', '.tgz', '.pw', '.pw_art', '.pw_geo',
         '.pw_seq', '.pw_meta'}
ALLOWED_MEDIA = re.compile(r'modkit/kit/[a-z0-9_]+_cc0\.wav\Z')   # the kit's three CC0 recordings, cut into shots
COORDINATE_LIMIT = 200       # coordinate triples a doc may hold before it starts to describe a place point by point
# Binary arrays and model files are not read as text, so they could carry anything. The only ones the repository
# holds are trained weights under gunkata/data/models/ (the hear-salience model): .npz files of plain float arrays.
ARRAYS = {'.npz', '.npy', '.pt', '.pth', '.ckpt', '.onnx', '.pkl', '.pickle', '.h5', '.safetensors'}
ALLOWED_WEIGHTS = re.compile(r'gunkata/data/models/[a-z0-9_]+\.npz\Z')


def files():
    listed = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'], cwd=ROOT,
                            capture_output=True, check=True).stdout.decode()
    return sorted(path for path in listed.split('\0') if path and (ROOT / path).is_file())


def _words(line):
    words = re.findall(r'[A-Za-z0-9]+', line.lower())
    return words, [' '.join(pair) for pair in zip(words, words[1:])]


def scan_text(path, text):
    """Every finding in one file's text, as (rule, line number)."""
    found = []
    is_doc = path.startswith(('docs/', 'examples/'))
    triples = 0
    for number, line in enumerate(text.splitlines(), 1):
        if HOME.search(line):
            found.append(('home path', number))
        if PRIVATE_STUDY.search(line):
            found.append(('private study path', number))
        if 'private/' in line and not path.endswith('.gitignore'):
            found.append(('private folder', number))
        if SECRET.search(line):
            found.append(('secret key', number))
        words, pairs = _words(line)
        if any(hashlib.sha256(w.encode()).hexdigest() in PERSONAL for w in (*words, *pairs)):
            found.append(('personal name', number))
        if any(hashlib.sha256(w.encode()).hexdigest() in DEVICES for w in words):
            found.append(('device serial', number))
        for match in ADB_SERIAL.finditer(line):
            if match.group(1).upper() not in ('SERIAL',):
                found.append(('device serial', number))
        if SERIAL_SHAPE.search(line):
            found.append(('serial-shaped id', number))
        for match in EMAIL.finditer(line):
            if match.group(1).lower() not in NOT_MAIL_ENDINGS and not ALLOWED_MAIL.search(match.group(0)):
                found.append(('email address', number))
        if line.lstrip().startswith('|') and SCENE_PATTERN.search(line) and len(NUMBER.findall(line)) >= 3:
            found.append(('built-in level in a table row with numbers', number))
        if is_doc:
            triples += len(COORDINATES.findall(line))
    if triples > COORDINATE_LIMIT:
        found.append((f'more than {COORDINATE_LIMIT} coordinate triples in a doc', 0))
    if path.endswith('.json'):
        found += [('built-in level keyed to numbers in JSON', 0)] * _json_records(text)
    return found


def _numeric(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return True
    if isinstance(value, list):
        return bool(value) and all(_numeric(v) for v in value)
    if isinstance(value, dict):
        return any(_numeric(v) for v in value.values())
    return False


def _json_records(text):
    """How many objects key a built-in level's scene name to numbers (a per-level record)."""
    try:
        data = json.loads(text)
    except ValueError:
        return 0
    count, stack = 0, [data]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            for key, value in item.items():
                if isinstance(key, str) and SCENE_PATTERN.fullmatch(key.split('_Hard')[0].split('_Normal')[0]) \
                        and _numeric(value):
                    count += 1
                stack.append(value)
        elif isinstance(item, list):
            stack.extend(item)
    return count


def scan(path):
    findings = []
    if path.startswith('private/'):
        findings.append(('file under private/', 0))
    suffix = Path(path).suffix.lower()
    if suffix in MEDIA and not ALLOWED_MEDIA.match(path):
        findings.append(('audio, video, archive or level file', 0))
    if suffix in ARRAYS and not (ALLOWED_WEIGHTS.match(path) and weights_only(ROOT / path)):
        findings.append(('binary arrays outside the model weights', 0))
    try:
        data = (ROOT / path).read_bytes()
    except OSError:
        return findings
    if b'\0' in data[:8192]:
        return findings
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        return findings
    return findings + scan_text(path, text)


def weights_only(path):
    """An .npz that opens without pickles and holds only float arrays: weights, not tables of anything."""
    import numpy as np
    try:
        with np.load(path, allow_pickle=False) as z:
            return bool(z.files) and all(z[k].dtype.kind == 'f' for k in z.files)
    except (OSError, ValueError):
        return False


def tally():
    counts = {}
    for path in files():
        if path in SELF:
            continue
        for rule, _ in scan(path):
            counts.setdefault(path, {}).setdefault(rule, 0)
            counts[path][rule] += 1
    return counts


class PublishLineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.counts = tally()
        cls.allowed = json.loads(ALLOWANCES.read_text())['files']

    def test_nothing_new_crosses_the_line(self):
        new = []
        for path, rules in self.counts.items():
            for rule, count in rules.items():
                allowed = 0 if path.startswith(STRICT) else self.allowed.get(path, {}).get(rule, 0)
                if count > allowed:
                    new.append(f'{path}: {rule} ({count}, allowed {allowed})')
        self.assertFalse(new, 'Across the publishing line (python3 tests/test_publish_line.py --list shows the lines):'
                         '\n  ' + '\n  '.join(new))

    def test_the_lessons_and_the_worked_example_have_no_allowance(self):
        self.assertFalse([p for p in self.allowed if p.startswith(STRICT)])

    def test_the_rules_catch_what_they_are_for(self):
        cases = {
            'home path': 'see /Users/' + 'someone/Desktop/song.mp3',
            'private study path': 'read ~/.gun' + 'kata/fun/gen/notes.md',
            'email address': 'write to somebody@' + 'mail.example-host.io',
            'device serial': 'adb -s 1WMHH' + 'A1234567 push',
            'serial-shaped id': 'device 3AB4C' + 'D5678EF90',
            'built-in level in a table row with numbers': '| Majes' + 'ty | 39 | 12.5 | 7 |',
            'secret key': '-----BEGIN ' + 'PRIVATE KEY-----',
        }
        for rule, line in cases.items():
            with self.subTest(rule=rule):
                self.assertIn(rule, [r for r, _ in scan_text('docs/x.md', line)])
        self.assertEqual(scan_text('docs/x.md', 'adb -s SERIAL push, see /Users/you/song.mp3, icon@2x.png, '
                                   'noreply@anthropic.com, one level in prose: Majesty works the body hard.'), [])
        self.assertIn('built-in level keyed to numbers in JSON',
                      [r for r, _ in scan_text('x.json', json.dumps({'levels': {'Shred': [1, 2, 3]}}))])
        self.assertTrue(ALLOWED_WEIGHTS.match('gunkata/data/models/salience.npz'))
        self.assertFalse(ALLOWED_WEIGHTS.match('gunkata/data/reference/levels.npz'))
        import tempfile
        import numpy as np
        with tempfile.TemporaryDirectory() as tmp:
            np.savez(Path(tmp) / 'w.npz', w=np.zeros(3, np.float32))
            np.savez(Path(tmp) / 't.npz', w=np.zeros(3, np.float32), names=np.array(['Shred']))
            self.assertTrue(weights_only(Path(tmp) / 'w.npz'))
            self.assertFalse(weights_only(Path(tmp) / 't.npz'))
        doc = '\n'.join(f'{i}.5, 1.25, -3.0' for i in range(COORDINATE_LIMIT + 1))
        self.assertTrue(any('coordinate' in r for r, _ in scan_text('docs/x.md', doc)))

    def test_personal_words_are_only_hashes(self):
        source = Path(__file__).read_text()
        for digest in PERSONAL | DEVICES:
            self.assertEqual(len(digest), 64)
        # The test's own text passes its own scan (it is left out of the tally only for its pattern strings).
        self.assertFalse([r for r, _ in scan_text('tests/x.py', source) if r in ('personal name', 'device serial',
                                                                               'email address', 'home path')])


def _list():
    for path in files():
        if path in SELF:
            continue
        for rule, number in scan(path):
            print(f'{path}:{number}: {rule}')


def _write_allowances():
    counts = tally()
    record = {'about': ('Findings already in the repository when the publishing-line test was written, counted per file '
                        'and rule. The owner decided that per-level numbers already public stay; the other entries '
                        'are public instructions and links that name the project\'s own account. A count may only '
                        'fall. docs/lessons/ and examples/ get no allowance.'),
              'files': {p: r for p, r in sorted(counts.items()) if not p.startswith(STRICT)}}
    ALLOWANCES.write_text(json.dumps(record, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__':
    if sys.argv[1:] == ['--list']:
        _list()
    elif sys.argv[1:] == ['--write-allowances']:
        _write_allowances()
    else:
        unittest.main()
