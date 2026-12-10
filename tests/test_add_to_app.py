"""tools/add_to_app.py: handing a built level to the app's My levels inbox, and finding the app's data folder.

Everything here is synthetic: a few bytes named song.ogg are enough for the tool's light check. No real home folder
is touched (GUNKATA_APP_DATA and the other variables point into temporary folders).
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / 'tools' / 'add_to_app.py'
spec = importlib.util.spec_from_file_location('add_to_app', TOOL)
add = importlib.util.module_from_spec(spec)
spec.loader.exec_module(add)

PACK_ID = 'example.sentinel-squad'


def write_level(path, title='Song - World', song='song.ogg', with_song=True, level=None, packs=()):
    """A small ZIP shaped like a built level: level.pw, a few bytes of song, and the packs it names."""
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('level.pw', json.dumps(level if level is not None else
                                                {'sceneDisplayName': title, 'songLocation': song}))
        if with_song:
            archive.writestr(song, b'OggS fake')
        if packs:
            archive.writestr('gunkata.pw_meta', json.dumps({'format': 1, 'requires': {'packs': list(packs)}}))
    return path


def write_pack(folder, pack_id=PACK_ID):
    pack = folder / pack_id
    (pack / 'meshes').mkdir(parents=True)
    (pack / 'pack.json').write_text('{"id": "%s"}' % pack_id)
    (pack / 'meshes' / 'body.mesh').write_bytes(b'\x00\x01\x02')
    return pack


def own_pack(pack_id=PACK_ID):
    return {'id': pack_id, 'version': '1.0.0', 'sha256': '1' * 64}


class Run:
    """Run the tool's main() with GUNKATA_APP_DATA set; keep its exit status, stdout and stderr."""

    def __init__(self, data, *argv):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {'GUNKATA_APP_DATA': str(data)}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.status = add.main([str(arg) for arg in argv])
        self.out, self.err = out.getvalue(), err.getvalue()

    def json(self):
        return json.loads(self.out)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class HandOverTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(__import__('shutil').rmtree, self.tmp)
        self.data = self.tmp / 'Gunkata'
        (self.data / 'my-levels').mkdir(parents=True)
        (self.data / 'my-levels' / 'app-version').write_text('0.4.3\n')         # an app with My levels has run
        self.inbox = self.data / 'my-levels' / 'inbox'
        self.built = self.tmp / 'local scenes é'
        self.built.mkdir()

    def files_in_inbox(self):
        return sorted(str(path.relative_to(self.inbox)) for path in self.inbox.rglob('*'))

    def test_level_and_its_packs_are_copied_and_the_original_is_untouched(self):
        level = write_level(self.built / 'Song - World.zip', packs=[own_pack()])
        pack = write_pack(self.built / 'Song - World.packs')
        before = {path: (digest(path), os.stat(path).st_mtime_ns) for path in (level, pack / 'pack.json',
                                                                                  pack / 'meshes' / 'body.mesh')}
        run = Run(self.data, level)
        self.assertEqual(run.status, 0, run.err)
        self.assertEqual(self.files_in_inbox(), ['Song - World.packs', f'Song - World.packs/{PACK_ID}',
                                                 f'Song - World.packs/{PACK_ID}/meshes',
                                                 f'Song - World.packs/{PACK_ID}/meshes/body.mesh',
                                                 f'Song - World.packs/{PACK_ID}/pack.json', 'Song - World.zip'])
        self.assertEqual(digest(self.inbox / 'Song - World.zip'), before[level][0])
        self.assertEqual((self.inbox / 'Song - World.packs' / PACK_ID / 'meshes' / 'body.mesh').read_bytes(), b'\x00\x01\x02')
        for path, (sha, mtime) in before.items():
            self.assertTrue(path.is_file())
            self.assertEqual((digest(path), os.stat(path).st_mtime_ns), (sha, mtime))
        self.assertFalse(list(self.inbox.glob('*.part')))
        self.assertIn('My levels', run.out)
        self.assertIn('0.4.3', run.out)
        self.assertIn('never uploaded', run.out)
        self.assertNotIn('Warning', run.err)

    def test_kit_packs_need_no_folder(self):
        level = write_level(self.built / 'Kit.zip', packs=[{'id': 'gunkata.marines', 'version': '1.0.0',
                                                            'sha256': add.BUILTIN_PACK_SHA256[0]}])
        run = Run(self.data, level, '--json')
        self.assertEqual(run.status, 0, run.out)
        self.assertEqual(self.files_in_inbox(), ['Kit.zip'])
        self.assertIsNone(run.json()['copied'][0]['packs'])

    def test_no_app_folder(self):
        level = write_level(self.built / 'Song.zip')
        run = Run(self.tmp / 'nothing here', level)
        self.assertEqual(run.status, 2)
        self.assertIn('Open the Gunkata app once', run.err)
        self.assertIn(str(self.tmp / 'nothing here'), run.err)
        self.assertIn(add.APP_DOWNLOAD, run.err)
        self.assertFalse((self.tmp / 'nothing here').exists())
        run = Run(self.tmp / 'nothing here', level, '--json')
        self.assertEqual((run.status, run.json()['ok'], run.json()['code']), (2, False, 'no_app_folder'))

    def refused(self, path, code):
        run = Run(self.data, path, '--json')
        self.assertEqual(run.status, 1, run.out)
        report = run.json()
        self.assertFalse(report['ok'])
        self.assertEqual([problem['code'] for problem in report['problems']], [code])
        self.assertTrue(report['problems'][0]['message'])
        self.assertFalse([path for path in self.inbox.rglob('*') if path.is_file()] if self.inbox.exists() else [])
        return report

    def test_bad_files_are_refused(self):
        (self.built / 'notes.zip').write_text('not a zip at all')
        self.refused(self.built / 'notes.zip', 'not_a_zip')
        with zipfile.ZipFile(self.built / 'empty.zip', 'w') as archive:
            archive.writestr('readme.txt', 'hello')
        self.refused(self.built / 'empty.zip', 'not_a_level')
        self.refused(write_level(self.built / 'list.zip', level=[1, 2]), 'not_a_level')
        report = self.refused(write_level(self.built / 'packed.zip', with_song=False), 'no_audio')
        self.assertIn('already packed for sharing', report['problems'][0]['message'])
        self.refused(write_level(self.built / 'other.zip', song='other.ogg', with_song=False), 'no_audio')
        self.refused(self.built / 'missing.zip', 'not_found')
        self.refused(self.built, 'not_a_file')

    def test_named_song_is_found(self):
        self.assertEqual(Run(self.data, write_level(self.built / 'Other.zip', song='music/track.ogg')).status, 0)

    def test_missing_packs_are_refused(self):
        level = write_level(self.built / 'Song - World.zip', packs=[own_pack()])
        report = self.refused(level, 'packs_missing')
        self.assertIn('their folder was not found beside the ZIP', report['problems'][0]['message'])
        self.assertIn('Song - World.packs', report['problems'][0]['hint'])
        (self.built / 'Song - World.packs' / PACK_ID).mkdir(parents=True)      # the folder, but no pack.json
        self.refused(level, 'packs_missing')

    def test_links_are_refused(self):
        level = write_level(self.built / 'Song.zip', packs=[own_pack()])
        link = self.built / 'Link.zip'
        link.symlink_to(level)
        self.refused(link, 'symlink')
        pack = write_pack(self.built / 'Song.packs')
        secret = self.tmp / 'secret.txt'
        secret.write_text('private')
        (pack / 'meshes' / 'leak.mesh').symlink_to(secret)
        self.refused(level, 'unsafe_packs')
        (pack / 'meshes' / 'leak.mesh').unlink()
        (pack / 'pack.json').unlink()
        (pack / 'pack.json').symlink_to(secret)
        self.refused(level, 'packs_missing')
        # the whole packs folder a link to elsewhere
        other = self.tmp / 'elsewhere'
        write_pack(other)
        __import__('shutil').rmtree(self.built / 'Song.packs')
        (self.built / 'Song.packs').symlink_to(other)
        self.refused(level, 'unsafe_packs')

    def test_a_waiting_copy_is_replaced(self):
        level = write_level(self.built / 'Song - World.zip', title='First', packs=[own_pack()])
        write_pack(self.built / 'Song - World.packs')
        self.assertEqual(Run(self.data, level).status, 0)
        (self.inbox / 'Song - World.packs' / PACK_ID / 'stale.mesh').write_bytes(b'old')
        write_level(level, title='Second')                                      # rebuilt without packs
        run = Run(self.data, level, '--json')
        self.assertEqual(run.status, 0)
        self.assertTrue(run.json()['copied'][0]['replaced'])
        self.assertEqual(self.files_in_inbox(), ['Song - World.zip'])
        with zipfile.ZipFile(self.inbox / 'Song - World.zip') as archive:
            self.assertEqual(json.loads(archive.read('level.pw'))['sceneDisplayName'], 'Second')

    def test_several_levels_and_the_json_shape(self):
        first = write_level(self.built / 'One.zip', title='One - Place')
        second = write_level(self.built / 'Two.zip', title='')
        bad = write_level(self.built / 'Three.zip', with_song=False)
        run = Run(self.data, first, bad, second, '--json')
        self.assertEqual(run.status, 1)
        report = run.json()
        self.assertEqual(set(report), {'ok', 'data', 'inbox', 'copied', 'problems', 'warnings', 'next'})
        self.assertEqual(report['warnings'], [])
        self.assertEqual((report['ok'], report['data'], report['inbox']), (False, str(self.data), str(self.inbox)))
        self.assertEqual([entry['title'] for entry in report['copied']], ['One - Place', 'Two'])
        self.assertEqual(set(report['copied'][0]), {'source', 'title', 'zip', 'packs', 'pack_ids', 'replaced'})
        self.assertEqual(report['copied'][0]['zip'], str(self.inbox / 'One.zip'))
        self.assertEqual(report['problems'][0]['source'], str(bad))
        self.assertIn('My levels', report['next'])
        self.assertEqual(self.files_in_inbox(), ['One.zip', 'Two.zip'])

    def test_a_file_already_in_the_inbox_is_left_alone(self):
        self.inbox.mkdir(parents=True)
        level = write_level(self.inbox / 'Song.zip')
        sha = digest(level)
        run = Run(self.data, level, '--json')
        self.assertEqual((run.status, run.json()['problems'][0]['code']), (1, 'in_inbox'))
        self.assertEqual(digest(level), sha)


    def test_an_app_without_my_levels_gets_a_warning_and_the_copy(self):
        (self.data / 'my-levels' / 'app-version').unlink()
        level = write_level(self.built / 'Song.zip')
        run = Run(self.data, level)
        self.assertEqual(run.status, 0)
        self.assertIn('has not shown My levels yet', run.err)
        self.assertIn('0.4.3', run.err)
        self.assertTrue((self.inbox / 'Song.zip').is_file())
        run = Run(self.data, level, '--json')
        self.assertEqual(run.status, 0)
        self.assertEqual(len(run.json()['warnings']), 1)
        self.assertIn('0.4.3', run.json()['warnings'][0])

    def test_microsoft_store_python_is_warned_about(self):
        store = 'C:\\Users\\you\\AppData\\Local\\Microsoft\\WindowsApps\\python3.exe'
        self.assertEqual(len(add.warnings_for(self.data, 'win32', store)), 1)
        self.assertIn('Microsoft Store', add.warnings_for(self.data, 'win32', store)[0])
        self.assertEqual(add.warnings_for(self.data, 'win32', 'C:\\Python312\\python.exe'), [])
        self.assertEqual(add.warnings_for(self.data, 'darwin', '/opt/WindowsApps/python3'), [])
        with mock.patch.object(add.sys, 'platform', 'win32'), mock.patch.object(add.sys, 'executable', store):
            run = Run(self.data, write_level(self.built / 'Song.zip'), '--json')
        self.assertEqual(run.status, 0)
        self.assertIn('python.org', run.json()['warnings'][0])

    def test_an_inbox_that_is_a_link_is_refused(self):
        elsewhere = self.tmp / 'elsewhere'
        elsewhere.mkdir()
        self.inbox.symlink_to(elsewhere)
        level = write_level(self.built / 'Song.zip')
        run = Run(self.data, level, '--json')
        self.assertEqual((run.status, run.json()['problems'][0]['code']), (1, 'unsafe_inbox'))
        self.assertEqual(list(elsewhere.iterdir()), [])
        self.inbox.unlink()
        my_levels = self.data / 'my-levels'
        __import__('shutil').rmtree(my_levels)
        my_levels.symlink_to(elsewhere)
        run = Run(self.data, level, '--json')
        self.assertEqual((run.status, run.json()['problems'][0]['code']), (1, 'unsafe_inbox'))
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_an_inbox_that_is_a_file_is_refused(self):
        level = write_level(self.built / 'Song.zip')
        self.inbox.write_text('not a folder')
        run = Run(self.data, level, '--json')
        self.assertEqual((run.status, run.json()['problems'][0]['code']), (1, 'unsafe_inbox'))
        self.assertEqual(self.inbox.read_text(), 'not a folder')
        self.inbox.unlink()
        my_levels = self.data / 'my-levels'
        __import__('shutil').rmtree(my_levels)
        my_levels.write_text('not a folder')
        run = Run(self.data, level)
        self.assertEqual(run.status, 1)
        self.assertIn('is a file, not a folder', run.err)
        self.assertNotIn('Traceback', run.err)

    def test_a_link_planted_at_the_part_file_is_not_followed(self):
        outside = self.tmp / 'outside.txt'
        outside.write_text('keep me')
        self.inbox.mkdir(parents=True)
        (self.inbox / 'Song.zip.part').symlink_to(outside)
        level = write_level(self.built / 'Song.zip')
        self.assertEqual(Run(self.data, level).status, 0)
        self.assertEqual(outside.read_text(), 'keep me')
        self.assertEqual(digest(self.inbox / 'Song.zip'), digest(level))
        self.assertFalse(os.path.islink(self.inbox / 'Song.zip'))
        # the open itself is exclusive and does not follow a link at the destination
        (self.inbox / 'planted').symlink_to(outside)
        with self.assertRaises(OSError):
            add._copy_bytes(level, self.inbox / 'planted')
        (self.inbox / 'existing').write_bytes(b'x')
        with self.assertRaises(FileExistsError):
            add._copy_bytes(level, self.inbox / 'existing')
        self.assertEqual(outside.read_text(), 'keep me')

    def test_oversized_level_pw_is_refused(self):
        level = self.built / 'Huge.zip'
        with zipfile.ZipFile(level, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('level.pw', b' ' * (add.MAX_JSON_BYTES + 1))
            archive.writestr('song.ogg', b'OggS')
        report = self.refused(level, 'not_a_level')
        self.assertIn('larger than', report['problems'][0]['message'])
        meta = self.built / 'Meta.zip'
        with zipfile.ZipFile(meta, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('level.pw', '{}')
            archive.writestr('song.ogg', b'OggS')
            archive.writestr('gunkata.pw_meta', b' ' * (add.MAX_JSON_BYTES + 1))
        self.assertIn('gunkata.pw_meta is larger', self.refused(meta, 'not_a_level')['problems'][0]['message'])

    def test_two_zips_of_the_same_name_in_one_call(self):
        first = write_level(self.built / 'Song.zip', title='First')
        (self.built / 'other').mkdir()
        second = write_level(self.built / 'other' / 'Song.zip', title='Second')
        run = Run(self.data, first, second, '--json')
        self.assertEqual(run.status, 1)
        self.assertEqual([entry['title'] for entry in run.json()['copied']], ['First'])
        self.assertEqual(run.json()['problems'][0]['code'], 'same_name')
        with zipfile.ZipFile(self.inbox / 'Song.zip') as archive:
            self.assertEqual(json.loads(archive.read('level.pw'))['sceneDisplayName'], 'First')

    def test_copy_errors_say_what_happened(self):
        level = write_level(self.built / 'Song.zip')
        for error, words in ((PermissionError(13, 'Permission denied'), 'in use'),
                             (OSError(28, 'No space left on device'), 'No space left on device')):
            with mock.patch.object(add, '_copy_bytes', side_effect=error):
                run = Run(self.data, level, '--json')
            problem = run.json()['problems'][0]
            self.assertEqual((run.status, problem['code']), (1, 'copy_failed'))
            self.assertIn(words, problem['message'] + problem['hint'])
            self.assertFalse(list(self.inbox.glob('*.part')))
        self.assertNotIn('space on the disk', problem['hint'])

    def test_pack_ids_are_held_to_the_pattern(self):
        for bad in ('../escape', 'Upper.case', 'a' * 65, 'a..b', '-a', 'a/b'):
            level = write_level(self.built / 'Bad.zip', packs=[own_pack(bad)])
            self.refused(level, 'not_a_level')
        self.refused(write_level(self.built / 'Ok.zip', packs=[own_pack('a' * 64)]), 'packs_missing')   # a good id: only its folder is missing


class DataFolderTests(unittest.TestCase):
    """The same folder app/core/src/platform.rs (data_dir, pick_data_dir, home) picks, on each system."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(__import__('shutil').rmtree, self.tmp)

    def test_override(self):
        self.assertEqual(add.data_dir({'GUNKATA_APP_DATA': '/x/y', 'HOME': str(self.tmp)}, 'darwin'), Path('/x/y'))

    def test_macos(self):
        support = self.tmp / 'Library' / 'Application Support'
        environ = {'HOME': str(self.tmp), 'USERPROFILE': str(self.tmp / 'other')}
        self.assertEqual(add.data_dir(environ, 'darwin'), support / 'Gunkata')
        (support / 'WhipFit').mkdir(parents=True)                               # only the former folder: it is used
        self.assertEqual(add.data_dir(environ, 'darwin'), support / 'WhipFit')
        (support / 'Gunkata').mkdir()                                           # both: the current one
        self.assertEqual(add.data_dir(environ, 'darwin'), support / 'Gunkata')

    def test_windows(self):
        roaming, profile, home = self.tmp / 'Roaming', self.tmp / 'Profile', self.tmp / 'Home'
        self.assertEqual(add.data_dir({'APPDATA': str(roaming), 'USERPROFILE': str(profile)}, 'win32'), roaming / 'Gunkata')
        self.assertEqual(add.data_dir({'USERPROFILE': str(profile), 'HOME': str(home)}, 'win32'), profile / 'Gunkata')
        self.assertEqual(add.data_dir({'USERPROFILE': '', 'HOME': str(home)}, 'win32'), home / 'Gunkata')
        (roaming / 'WhipFit').mkdir(parents=True)
        self.assertEqual(add.data_dir({'APPDATA': str(roaming)}, 'win32'), roaming / 'WhipFit')

    def test_linux(self):
        environ = {'HOME': str(self.tmp), 'USERPROFILE': str(self.tmp / 'other')}
        self.assertEqual(add.data_dir(environ, 'linux'), self.tmp / '.local' / 'share' / 'gunkata')
        (self.tmp / '.local' / 'share' / 'whipfit').mkdir(parents=True)
        self.assertEqual(add.data_dir(environ, 'linux'), self.tmp / '.local' / 'share' / 'whipfit')
        xdg = self.tmp / 'xdg'
        self.assertEqual(add.data_dir(dict(environ, XDG_DATA_HOME=str(xdg)), 'linux'), xdg / 'gunkata')

    def test_home_order(self):
        both = {'HOME': '/h', 'USERPROFILE': '/u'}
        self.assertEqual(add.home(both, 'win32'), Path('/u'))
        self.assertEqual(add.home(both, 'darwin'), Path('/h'))
        self.assertEqual(add.home({'HOME': '', 'USERPROFILE': '/u'}, 'linux'), Path('/u'))
        self.assertIsNone(add.home({}, 'linux'))

    def test_builtin_packs_agree_with_the_kit(self):
        known = json.loads((ROOT / 'modkit' / 'known_builds.json').read_text())['builtin_packs']
        self.assertEqual(sorted(entry['sha256'] for entry in known), sorted(add.BUILTIN_PACK_SHA256))


if __name__ == '__main__':
    unittest.main()
