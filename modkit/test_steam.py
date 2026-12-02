"""A game folder patched in place (the PC builds): python3 -m unittest discover -s modkit -p 'test_*.py'

Everything here runs on a made-up game folder: three small files stand in for the game's, and the kit's build and
verify are replaced by a stand-in that writes "patched" files, so what is tested is the part that touches a game
folder: status, the safety rules of patch and restore (kit/platforms/loose.py), and the JSON the app reads. The real
build of a Steam folder is checked by test_cli.py and by hand against a copy of the Steam files (docs/steam.md).
"""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'kit'))
import gunkata_modkit as cli  # noqa: E402
import platforms  # noqa: E402
from platforms import loose  # noqa: E402
from test_cli import run  # noqa: E402

FILES = {'Data/a.assets': b'original a' * 50, 'Data/level1': b'original level' * 20, 'Data/Banks/Global.bnk': b'original bank' * 9,
         'Data/resources.assets': b'never replaced' * 5}
REPLACED = ('Data/a.assets', 'Data/level1', 'Data/Banks/Global.bnk')


def sha(body):
    return hashlib.sha256(body).hexdigest()


def fake_build(status='supported'):
    return platforms.Build({'id': 'test-steam', 'status': status, 'experimental': True, 'format': 1,
                            'game': {'version': '9.9.9'},
                            'container': {'type': 'loose-files', 'files': {rel: {'sha256': sha(body)} for rel, body in FILES.items()}}})


class Folder(unittest.TestCase):
    """The command line's status, patch and restore on a made-up game folder."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        root = Path(self.dir.name)
        self.game = root / 'steamapps' / 'common' / 'Pistol Whip'
        for rel, body in FILES.items():
            (self.game / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.game / rel).write_bytes(body)
        self.work = root / 'work'
        self.backup = Path(loose.backup_dir(self.game))
        self.build = fake_build()
        self.builds, self.verified, self.generation = [], [], [0]
        saved = {name: getattr(cli, name) for name in ('platform_build', 'build_folder', 'verify_folder', 'game_running', 'known_builds')}
        self.addCleanup(lambda: [setattr(cli, name, value) for name, value in saved.items()])
        real_known = saved['known_builds']
        self.extra_known = []
        cli.platform_build = lambda: self.build
        cli.game_running = lambda: False
        cli.known_builds = lambda: dict(real_known(), folder_builds=real_known().get('folder_builds', []) + self.extra_known)

        def build_folder(args, build, originals=None):
            self.builds.append((args, originals))
            self.generation[0] += 1
            out = Path(args.out)
            assert not out.exists() or not os.listdir(out), 'the staging folder is fresh'
            files = {}
            for rel in REPLACED:
                src = Path(originals, *rel.split('/')) if originals and Path(originals, *rel.split('/')).is_file() else self.game / rel
                assert sha(src.read_bytes()) == sha(FILES[rel]), 'the build reads the originals'
                body = b'patched %d ' % self.generation[0] + rel.encode() + (b' legacy' if args.legacy_pistol_swap else b'')
                (out / rel).parent.mkdir(parents=True, exist_ok=True)
                (out / rel).write_bytes(body)
                files[rel] = {'before': {'sha256': sha(FILES[rel]), 'bytes': len(FILES[rel])}, 'after': {'sha256': sha(body), 'bytes': len(body)}}
            options = cli._recorded_options(cli._options(args))
            return {'files': files, 'kit_version': cli.KIT_VERSION, 'kit_source_sha256': 'x', 'platform': build.id, 'game_version': '9.9.9',
                    'input_sha256': 'y', 'options': options, 'packs': [], 'build_key': 'key%d' % self.generation[0], 'features': ['f'],
                    'names': {}, 'gun_layout': cli.gun_layout(options)}
        cli.build_folder = build_folder
        cli.verify_folder = lambda args, build, originals=None: self.verified.append(originals) or {'verified': True}

    def read(self, rel):
        return (self.game / rel).read_bytes()

    def patch(self, *more):
        return run('patch', str(self.game), '--work', str(self.work), '--packs', *more)

    def test_status_of_untouched_files_is_original(self):
        status, progress, result = run('status', str(self.game))
        self.assertEqual((status, result['ok'], result['state'], result['can_restore']), (0, True, 'original', False))
        self.assertEqual(result['backup'], {'folder': str(self.backup), 'present': False, 'intact': None, 'files': []})
        self.assertEqual(result['files'], {rel: sha(body) for rel, body in FILES.items()})
        self.assertIn('game_running', result)

    def test_patch_saves_the_originals_first_then_replaces_and_says_which_build_is_there(self):
        status, progress, result = self.patch()
        self.assertEqual((status, result['ok'], result['state'], result['previous']), (0, True, 'patched', 'original'), result)
        self.assertEqual((result['build_key'], result['kit_version'], result['gun_layout'], result['older']), ('key1', cli.KIT_VERSION, 'gun-case', False))
        for rel in REPLACED:
            self.assertTrue(self.read(rel).startswith(b'patched 1'))
            self.assertEqual((self.backup / 'files' / rel).read_bytes(), FILES[rel])
        self.assertEqual(self.read('Data/resources.assets'), FILES['Data/resources.assets'])
        self.assertEqual(self.builds[0][1], None, 'built from the game folder, which held the originals')
        self.assertEqual(self.verified, [None], 'verified before it was installed')
        self.assertFalse((self.work / 'gunkata-staged').exists(), 'the staging folder is cleared')
        installed = json.loads((self.backup / 'installed.json').read_text())
        self.assertEqual((installed['build_key'], installed['gun_layout']), ('key1', 'gun-case'))
        self.assertTrue(any('Saving the originals' in line for line in progress))
        status, _, again = run('status', str(self.game))
        self.assertEqual((again['state'], again['build_key'], again['can_restore'], again['backup']['intact']), ('patched', 'key1', True, True))

    def test_an_update_builds_from_the_saved_originals_and_never_touches_the_backup(self):
        self.patch('--legacy-pistol-swap')
        status, _, first = run('status', str(self.game))
        self.assertEqual((first['gun_layout'], first['older']), ('pistol-swap', True), 'a pistol swap is an older build: offer the update')
        saved = {rel: (self.backup / 'files' / rel).stat().st_mtime_ns for rel in REPLACED}
        status, _, result = self.patch()
        self.assertEqual((status, result['state'], result['previous'], result['build_key'], result['older']), (0, 'patched', 'patched', 'key2', False))
        self.assertEqual(self.builds[1][1], str(self.backup / 'files'), 'the second build read the originals from the backup')
        self.assertEqual(self.verified[1], str(self.backup / 'files'))
        self.assertTrue(self.read('Data/a.assets').startswith(b'patched 2'))
        self.assertEqual({rel: (self.backup / 'files' / rel).stat().st_mtime_ns for rel in REPLACED}, saved, 'the backup is never rewritten')

    def test_patch_and_restore_refuse_while_the_game_runs(self):
        cli.game_running = lambda: True
        for args in (('patch', str(self.game), '--work', str(self.work), '--packs'), ('restore', str(self.game))):
            status, _, result = run(*args)
            self.assertEqual((status, result['ok'], result['code']), (2, False, 'game_running'))
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.read('Data/a.assets'), FILES['Data/a.assets'])

    def test_files_that_are_neither_original_nor_a_gunkata_build_are_refused_before_anything_is_written(self):
        (self.game / 'Data/level1').write_bytes(b'Steam updated this')
        status, _, result = run('status', str(self.game))
        self.assertEqual(result['state'], 'unknown')
        status, _, result = self.patch()
        self.assertEqual((status, result['code']), (2, 'not_original'))
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.builds, [], 'not even built')

    def test_a_patched_file_changed_afterwards_is_refused_and_the_backup_kept(self):
        self.patch()
        (self.game / 'Data/a.assets').write_bytes(b'Steam put something else here')
        self.assertEqual(run('status', str(self.game))[2]['state'], 'unknown')
        status, _, result = self.patch()
        self.assertEqual((status, result['code']), (2, 'not_original'))
        self.assertEqual((self.backup / 'files' / 'Data/a.assets').read_bytes(), FILES['Data/a.assets'])
        status, _, result = run('restore', str(self.game))           # restore still puts every original back
        self.assertEqual((status, result['state']), (0, 'original'), result)

    def test_restore_puts_the_originals_back_checks_them_and_keeps_the_backup(self):
        self.patch()
        status, progress, result = run('restore', str(self.game))
        self.assertEqual((status, result['ok'], result['state'], sorted(result['restored'])), (0, True, 'original', sorted(REPLACED)))
        for rel, body in FILES.items():
            self.assertEqual(self.read(rel), body)
        self.assertTrue((self.backup / 'manifest.json').is_file() and (self.backup / 'files' / 'Data/a.assets').is_file())
        self.assertFalse((self.backup / 'installed.json').exists())
        self.assertEqual(run('restore', str(self.game))[2]['state'], 'original', 'restoring twice is harmless')

    def test_a_damaged_backup_stops_patch_and_restore(self):
        self.patch()
        (self.backup / 'files' / 'Data/level1').write_bytes(b'damaged')
        self.assertFalse(run('status', str(self.game))[2]['backup']['intact'])
        for args in (('patch', str(self.game), '--work', str(self.work), '--packs'), ('restore', str(self.game))):
            status, _, result = run(*args)
            self.assertEqual((status, result['code']), (2, 'backup_damaged'), result)
        self.assertEqual((self.backup / 'files' / 'Data/level1').read_bytes(), b'damaged', 'not even a damaged backup is written to')

    def test_the_work_folder_may_not_be_in_the_game_folder(self):
        status, _, result = run('patch', str(self.game), '--work', str(self.game / 'work'), '--packs')
        self.assertEqual((status, result['code']), (2, 'bad_work'))

    def test_a_build_that_is_not_supported_cannot_patch_or_restore(self):
        self.build = fake_build('desktop-verified')
        for args in (('patch', str(self.game), '--work', str(self.work), '--packs'), ('restore', str(self.game))):
            self.assertEqual(run(*args)[2]['code'], 'disabled')
        self.assertFalse(self.backup.exists())

    def test_a_known_build_with_its_backup_is_recognised_without_the_installed_record(self):
        self.patch()
        (self.backup / 'installed.json').unlink()
        self.assertEqual(run('status', str(self.game))[2]['state'], 'unknown')
        self.extra_known.append({'platform': self.build.id, 'label': 'Gunkata %s default' % cli.KIT_VERSION, 'kit_version': cli.KIT_VERSION, 'gun_layout': 'gun-case',
                                 'files': {rel: sha(self.read(rel)) for rel in REPLACED}})
        status, _, result = run('status', str(self.game))
        self.assertEqual((result['state'], result['source'], result['older']), ('patched', 'known_builds', False))
        status, _, result = self.patch()                             # and it can be updated from its backup
        self.assertEqual((status, result['state'], self.builds[-1][1]), (0, 'patched', str(self.backup / 'files')), result)

    def test_the_steam_description_is_supported_and_experimental(self):
        steam = platforms.load('steam-windows-1.6.0.3')
        self.assertEqual((steam.doc['status'], steam.doc['experimental'], steam.supported), ('supported', True, True))
        self.assertEqual(sorted(steam.container('files')), ['Pistol Whip_Data/StreamingAssets/Audio/GeneratedSoundBanks/Windows/English(US)/Global.bnk',
                                                            'Pistol Whip_Data/level1', 'Pistol Whip_Data/resources.assets',
                                                            'Pistol Whip_Data/sharedassets1.assets'])
        version = run('version')[2]
        self.assertIn({'id': 'steam-windows-1.6.0.3', 'status': 'supported', 'experimental': True}, version['platforms'])

    def test_on_quest_patch_and_restore_are_refused(self):
        self.build = platforms.load('quest-1.6.0.2')
        self.assertEqual(run('patch', str(self.game), '--work', str(self.work), '--packs')[2]['code'], 'bad_platform')
        self.assertEqual(run('restore', str(self.game))[2]['code'], 'bad_platform')


class Rules(unittest.TestCase):
    """kit/platforms/loose.py itself."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.game = Path(self.dir.name) / 'Pistol Whip'
        for rel, body in FILES.items():
            (self.game / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.game / rel).write_bytes(body)
        self.new = Path(self.dir.name) / 'new'
        self.new.mkdir()
        self.replacements = {}
        for rel in REPLACED:
            (self.new / rel.replace('/', '_')).write_bytes(b'new ' + rel.encode())
            self.replacements[rel] = str(self.new / rel.replace('/', '_'))
        self.build = fake_build()
        self.backup = Path(loose.backup_dir(self.game))
        self.originals = {rel: sha(body) for rel, body in FILES.items()}

    def test_the_backup_is_written_and_checked_before_any_game_file_changes(self):
        real = loose._copy_into_place
        order = []

        def copy(source, target):
            order.append('backup' if str(target).startswith(str(self.backup)) else 'game')
            if order[-1] == 'backup' and len(order) == 2:
                raise OSError('disk full')
            return real(source, target)
        loose._copy_into_place = copy
        try:
            with self.assertRaises(OSError):
                loose.install(self.build, self.game, self.replacements)
        finally:
            loose._copy_into_place = real
        self.assertEqual(order, ['backup', 'backup'], 'no game file is replaced while the backup is incomplete')
        for rel, body in FILES.items():
            self.assertEqual((self.game / rel).read_bytes(), body)

    def test_a_status_names_patched_files_and_originals_beside_them(self):
        loose.install(self.build, self.game, self.replacements)
        self.assertEqual(loose.status(self.game, self.originals)['state'], 'patched', 'resources.assets is original beside the build')
        (self.game / 'Data/resources.assets').write_bytes(b'changed')
        self.assertEqual(loose.status(self.game, self.originals)['state'], 'unknown')

    def test_a_patched_file_without_a_record_is_accepted_only_when_the_caller_knows_it(self):
        loose.install(self.build, self.game, self.replacements)
        (self.backup / 'installed.json').unlink()
        with self.assertRaises(loose.LooseError) as caught:
            loose.install(self.build, self.game, self.replacements)
        self.assertEqual(caught.exception.code, 'not_original')
        known = {rel: {sha((self.game / rel).read_bytes())} for rel in REPLACED}
        loose.install(self.build, self.game, self.replacements, known_patched=known)
        self.assertEqual(loose.status(self.game, self.originals)['state'], 'patched')


if __name__ == '__main__':
    unittest.main()


class NonEnglishWindowsTests(unittest.TestCase):
    """A report from a German Windows: the task list answered in the console's code page and the patcher stopped."""

    def _with_tasklist(self, answer):
        import subprocess
        from types import SimpleNamespace
        real_name, real_run = os.name, subprocess.run
        os.name = 'nt'
        subprocess.run = lambda *a, **k: SimpleNamespace(stdout=answer)
        try:
            return cli.game_running()
        finally:
            os.name, subprocess.run = real_name, real_run

    def test_a_task_list_that_is_not_utf8_is_read(self):
        german = 'INFORMATION: Es werden keine Aufgaben mit den angegebenen Kriterien ausgef\u00fchrt.\r\n'.encode('cp850')
        self.assertIs(self._with_tasklist(german), False)
        running = ('"%s","1234","Console","1","812.000 K"\r\n' % cli.GAME_EXE).encode('cp850')
        self.assertIs(self._with_tasklist(german + running), True)
        self.assertIs(self._with_tasklist(None), False)

    def test_what_the_app_reads_is_ascii(self):
        import io
        real = cli._REAL_STDOUT
        cli._REAL_STDOUT = io.StringIO()
        try:
            cli.emit({'path': 'C:\\Users\\J\u00fcrgen\\Pistol Whip'})
            line = cli._REAL_STDOUT.getvalue()
        finally:
            cli._REAL_STDOUT = real
        line.encode('ascii')
        self.assertEqual(json.loads(line)['path'], 'C:\\Users\\J\u00fcrgen\\Pistol Whip')
