"""The release gate for levels' own enemy packs: python3 -m unittest discover -s modkit -p 'test_*.py'

Every pack under gunkata/levels/*/packs/* must be usable on EVERY build of the game the kit ships a description for
(kit/platforms/: Quest 1.6.0.2 and Steam 1.6.0.3), so a level that one platform would refuse, or would draw with
opaque stand-ins in place of its see-through materials, fails the suite before it is released.

Without game files the static gates run for every platform, each in its own process (the kit binds a build of the
game when it is imported): the pack reader accepts each pack (format, limits, the kit and game versions it requires,
the features it requires, the bases it names in that build's allow-list), the packs go together, and each see-through
material is built as a real see-through clone there. With the game files (GUNKATA_ORIGINAL_OBB for Quest,
GUNKATA_STEAM_FOLDER for Steam, and the Python that has UnityPy and numpy) all of them, with the kit's own packs, are
also built and verified (the deep check included) on each platform; a skipped test says which platform could not be
built and why.
"""
import glob
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'kit'))
import gunkata_modkit as cli  # noqa: E402
import platforms  # noqa: E402

LEVEL_PACKS = sorted(path for path in glob.glob(os.path.join(os.path.dirname(HERE), 'gunkata', 'levels', '*', 'packs', '*'))
                     if os.path.isfile(os.path.join(path, 'pack.json')))
# the game files a build of each platform reads, by the environment variable that names them
GAME_FILES = {'quest-1.6.0.2': ('GUNKATA_ORIGINAL_OBB', os.path.isfile, 'the original 1.6.0.2 OBB'),
              'steam-windows-1.6.0.3': ('GUNKATA_STEAM_FOLDER', os.path.isdir, 'a Steam 1.6.0.3 game folder (only read)')}

# run in each platform's own process: validation and the see-through gate, as the kit itself decides them there
GATE = r'''
import json, sys
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[1] + '/kit')
import gunkata_modkit as cli
cli.PLATFORM = sys.argv[2]
build = cli.platform_build()
packs = cli.load_packs(sys.argv[3:])
PK = cli.load_pack_reader()
PK.check_together(packs)
K = cli.load_kit()
print(json.dumps({'platform': K.P.id, 'packs': [p.id for p in packs], 'features': sorted({f for p in packs for f in p.requires['features']}),
                  'kit_features': list(PK.FEATURES), 'see_through': [x['material'] for p in packs for x in p.prop_materials
                                                                     if x['kind'] in K.TRANSLUCENT],
                  'sources': sorted(K.translucent_sources()), 'standins': K.standins(packs)}))
'''


def kit(platform, *args):
    """(exit status, progress messages, result) of one command of the kit's command line, in its own process."""
    done = subprocess.run([sys.executable, cli.__file__, '--platform', platform, *args], capture_output=True, text=True)
    lines = [json.loads(line) for line in done.stdout.splitlines() if line.startswith('{')]
    if not lines:
        raise AssertionError('no result from %s %s: %s' % (platform, args[0], done.stderr[-2000:]))
    return done.returncode, [line['message'] for line in lines[:-1]], lines[-1]


try:
    import numpy  # noqa: F401
except ImportError:  # pragma: no cover - the pack reader needs numpy
    numpy = None


@unittest.skipIf(numpy is None, 'NOT CHECKED on any platform: the pack reader needs numpy (modkit/requirements.txt)')
class LevelPacksOnEveryPlatform(unittest.TestCase):

    def test_the_gate_knows_every_platform_the_kit_ships(self):
        self.assertEqual(sorted(platforms.available()), sorted(GAME_FILES),
                         'a new build description: add the game files it is built from to GAME_FILES')
        self.assertTrue(LEVEL_PACKS, 'no level packs found under gunkata/levels/*/packs/')

    def test_every_level_pack_validates_on_every_platform(self):
        for platform in sorted(GAME_FILES):
            for path in LEVEL_PACKS:
                with self.subTest(platform=platform, pack=os.path.relpath(path, os.path.dirname(HERE))):
                    status, _, result = kit(platform, 'packs', 'validate', path)
                    self.assertEqual((status, result['ok']), (0, True), result)

    def test_the_level_packs_go_together_and_see_through_is_real_on_every_platform(self):
        for platform in sorted(GAME_FILES):
            with self.subTest(platform=platform):
                done = subprocess.run([sys.executable, '-c', GATE, HERE, platform, 'builtin', *LEVEL_PACKS], capture_output=True, text=True)
                self.assertEqual(done.returncode, 0, done.stderr[-3000:])
                got = json.loads(done.stdout.strip().splitlines()[-1])
                self.assertEqual(got['platform'], platform)
                self.assertLessEqual(set(got['features']), set(got['kit_features']), 'a pack needs a feature this kit does not have')
                if got['see_through']:
                    self.assertEqual(got['sources'], ['Additive', 'Glass'], '%s has no see-through sources: %s would be opaque there'
                                     % (platform, ', '.join(got['see_through'])))
                self.assertEqual(got['standins'], [], 'see-through materials built as opaque stand-ins on %s' % platform)

    def test_every_level_pack_builds_and_verifies_on_every_platform(self):
        missing = []
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            self.skipTest('NOT BUILT on any platform (%s): building needs the Python with UnityPy and numpy '
                          '(modkit/requirements.txt); the static gates ran' % ', '.join(sorted(GAME_FILES)))
        built = []
        for platform, (variable, exists, what) in sorted(GAME_FILES.items()):
            game = os.environ.get(variable, '')
            if not exists(game):
                missing.append('%s (set %s to %s)' % (platform, variable, what))
                continue
            with self.subTest(platform=platform), \
                    tempfile.TemporaryDirectory(dir=os.environ.get('GUNKATA_BUILD_SCRATCH') or None) as scratch:
                loose = platforms.load(platform).container('type') == 'loose-files'
                out = os.path.join(scratch, 'out') if loose else os.path.join(scratch, 'out', 'game.obb')
                work = os.path.join(scratch, 'work')
                packs = ('--packs', 'builtin', *LEVEL_PACKS)
                status, progress, result = kit(platform, 'build', game, out, '--work', work, *packs)
                self.assertEqual((status, result['ok']), (0, True), result)
                self.assertNotIn('see_through_opaque', result, 'see-through materials built opaque on %s' % platform)
                status, progress, result = kit(platform, 'verify', game, out, '--work', work, *packs)
                self.assertEqual((status, result['ok'], result['verified']), (0, True, True), result)
                self.assertTrue(any(line.startswith('deep check: ') for line in progress), 'the deep check ran on %s' % platform)
                self.assertTrue(any(line.startswith('VERIFY OK') for line in progress))
                built.append(platform)
        if missing:
            self.skipTest('NOT BUILT on %s; built and verified on: %s. The static gates ran for every platform.'
                          % ('; '.join(missing), ', '.join(built) or 'none'))


if __name__ == '__main__':
    unittest.main()
