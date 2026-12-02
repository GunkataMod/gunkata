"""The kit's command line without the game: python3 -m unittest discover -s modkit -p 'test_*.py'

Building needs the player's game file, so most of these cover what must hold for any file. One test builds:
set GUNKATA_ORIGINAL_OBB to the original 1.6.0.2 game file (and run with the Python that has UnityPy and numpy)
to check that the default build still has the recorded hash. Without the file it is skipped.
"""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gunkata_modkit as cli  # noqa: E402


def run(*args):
    """(exit status, progress messages, result) of one command."""
    out = io.StringIO()
    real = cli._REAL_STDOUT
    cli._REAL_STDOUT = out
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            status = cli.main(list(args))
    finally:
        cli._REAL_STDOUT = real
    records = [json.loads(line) for line in out.getvalue().splitlines()]
    assert all(record['event'] in ('progress', 'result') for record in records)
    assert [record['event'] for record in records].count('result') == 1 and records[-1]['event'] == 'result'
    return status, [record['message'] for record in records[:-1]], records[-1]


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.file = os.path.join(self.dir.name, 'game.obb')
        with open(self.file, 'wb') as file:
            file.write(b'not the game')
        self.digest = hashlib.sha256(b'not the game').hexdigest()

    def test_version_names_the_kit_and_the_one_game_version(self):
        status, _, result = run('version')
        self.assertEqual((status, result['ok'], result['game_version']), (0, True, '1.6.0.2'))
        self.assertEqual(len(result['source_sha256']), 64)
        self.assertEqual(result['source_sha256'], cli.source_digest(), 'the digest does not depend on when it is asked')

    def test_known_builds_holds_hashes_only(self):
        known = cli.known_builds()
        originals = [entry for entry in known['files'] if entry['kind'] == 'original']
        self.assertEqual([entry['game_version'] for entry in originals], ['1.6.0.2'])
        for entry in known['files']:
            self.assertLessEqual({'features', 'game_version', 'kind', 'label', 'sha256'}, set(entry))
            self.assertLessEqual(set(entry), {'features', 'game_version', 'kind', 'label', 'sha256', 'kit_version', 'gun_layout', 'packs', 'status'})
            self.assertRegex(entry['sha256'], '^[0-9a-f]{64}$')
            if entry['kind'] == 'patched':
                self.assertIn(entry['gun_layout'], ('gun-case', 'pistol-swap', 'gun-entry'))
                self.assertRegex(entry['kit_version'], r'^\d+\.\d+\.\d+$')
        for entry in known['folder_builds']:
            self.assertEqual(sorted(entry), ['files', 'gun_layout', 'kit_version', 'label', 'packs', 'platform', 'status'])
            self.assertTrue(all(len(value) == 64 for value in entry['files'].values()))
        for entry in known['builtin_packs']:
            self.assertEqual(sorted(entry), ['folder', 'id', 'sha256', 'version'])
            self.assertRegex(entry['sha256'], '^[0-9a-f]{64}$')
        by_packs = {key: value for key, value in known['reference_builds']['by_packs'].items() if key != 'note'}
        self.assertEqual(by_packs[' '.join(entry['id'] for entry in known['builtin_packs'])], known['reference_builds']['default'],
                         'the default build is the base and the built-in packs')
        for value in by_packs.values():
            self.assertRegex(value, '^[0-9a-f]{64}$')

    def test_an_older_gunkata_build_is_named_as_one(self):
        known = cli.known_builds()
        legacy = known['reference_builds']['legacy_pistol_swap']['default']
        entry = [entry for entry in known['files'] if entry['sha256'] == legacy][0]
        self.assertEqual((entry['gun_layout'], cli.is_older(entry['kit_version'], entry['gun_layout'])), ('pistol-swap', True))
        new = [entry for entry in known['files'] if entry['sha256'] == known['reference_builds']['default']][0]
        self.assertEqual((new['gun_layout'], new['kit_version'], cli.is_older(new['kit_version'], new['gun_layout'])), ('gun-case', cli.KIT_VERSION, False))
        # a JSON beside a build made by an older kit, or without the gun case, says the same
        for options, version, older in (({'gun_entry': False}, cli.KIT_VERSION, True), ({'gun_entry': False, 'gun_case': True}, '0.8.0', True),
                                        ({'gun_entry': False, 'gun_case': True}, cli.KIT_VERSION, False)):
            with open(self.file + '.json', 'w') as file:
                json.dump({'format': 1, 'tool': cli.TOOL, 'kit_version': version, 'output_sha256': self.digest, 'options': options}, file)
            result = run('status', self.file)[2]
            self.assertEqual(result['older'], older, (options, version))

    def test_an_unknown_file_is_unknown(self):
        status, progress, result = run('status', self.file)
        self.assertEqual((status, result['kind'], result['sha256'], result['features']), (0, 'unknown', self.digest, []))
        self.assertTrue(progress)

    def test_a_build_is_recognised_from_the_json_beside_it(self):
        record = {'format': 1, 'tool': cli.TOOL, 'kit_version': '9.9', 'game_version': '1.6.0.2',
                  'output_sha256': self.digest, 'features': ['obstacleSet:Hidden']}
        with open(self.file + '.json', 'w') as file:
            json.dump(record, file)
        _, _, result = run('status', self.file)
        self.assertEqual((result['kind'], result['source'], result['features']), ('patched', 'sidecar', ['obstacleSet:Hidden']))
        # The JSON describes one exact file: after any change to the file it no longer applies.
        with open(self.file, 'ab') as file:
            file.write(b'!')
        self.assertEqual(run('status', self.file)[2]['kind'], 'unknown')
        # A JSON written before the project was renamed (tool "whipfit-modkit") is still believed.
        with open(self.file + '.json', 'w') as file:
            json.dump(dict(record, tool='whipfit-modkit', output_sha256=hashlib.sha256(b'not the game!').hexdigest()), file)
        self.assertEqual(run('status', self.file)[2]['kind'], 'patched')
        # And a JSON from some other tool is not believed.
        with open(self.file + '.json', 'w') as file:
            json.dump(dict(record, tool='something-else', output_sha256=hashlib.sha256(b'not the game!').hexdigest()), file)
        self.assertEqual(run('status', self.file)[2]['kind'], 'unknown')

    def test_only_the_original_game_file_is_patched(self):
        out = os.path.join(self.dir.name, 'out', 'game.obb')
        status, _, result = run('build', self.file, out, '--work', os.path.join(self.dir.name, 'work'))
        self.assertEqual((status, result['ok'], result['code']), (2, False, 'not_original'))
        self.assertIn('Nothing was written', result['message'])
        self.assertFalse(os.path.exists(out) or os.path.exists(out + '.json') or os.path.exists(out + '.part'))
        self.assertEqual(run('build', self.file, self.file, '--work', self.dir.name)[2]['code'], 'same_file')

    def test_verify_needs_the_description_and_matching_hashes(self):
        other = os.path.join(self.dir.name, 'patched.obb')
        with open(other, 'wb') as file:
            file.write(b'patched')
        self.assertEqual(run('verify', self.file, other, '--work', self.dir.name)[2]['code'], 'no_description')
        with open(other + '.json', 'w') as file:
            json.dump({'tool': cli.TOOL, 'input_sha256': self.digest, 'output_sha256': '0' * 64}, file)
        self.assertEqual(run('verify', self.file, other, '--work', self.dir.name)[2]['code'], 'hash_mismatch')
        self.assertEqual(run('status', os.path.join(self.dir.name, 'missing'))[2]['code'], 'no_file')

    def test_sequences_are_read_only_from_a_game_file_the_kit_knows(self):
        out = os.path.join(self.dir.name, 'cache', 'sequences.json')
        status, _, result = run('sequences', self.file, out)
        self.assertEqual((status, result['ok'], result['code']), (2, False, 'not_original'))
        self.assertIn('Nothing was written', result['message'])
        self.assertFalse(os.path.exists(out))
        self.assertEqual(run('sequences', os.path.join(self.dir.name, 'missing'), out)[2]['code'], 'no_file')

    def test_the_sequences_of_the_real_game_file_are_the_cache_setup_writes(self):
        original = os.environ.get('GUNKATA_ORIGINAL_OBB', '')
        if not os.path.isfile(original):
            self.skipTest('set GUNKATA_ORIGINAL_OBB to the original game file')
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            self.skipTest('reading the game file needs UnityPy (modkit/requirements.txt)')
        out = os.path.join(self.dir.name, 'sequences.json')
        status, _, result = run('sequences', original, out)
        self.assertEqual((status, result['ok']), (0, True), result)
        with open(out, encoding='utf-8') as file:
            cache = json.load(file)
        self.assertEqual([entry['name'] for entry in cache['sequences']], result['names'])
        self.assertEqual(result['count'], len(result['names']))
        self.assertIn('__DefaultEnemySequence', result['names'])
        self.assertTrue(all(entry['enemySequence'] or entry['name'] for entry in cache['sequences']))
        self.assertEqual(cache['source']['game_version'], '1.6.0.2')

    def test_a_patched_game_file_gives_the_sequences_of_the_original(self):
        """The kit's patches leave the sequence database alone: a known build reads exactly like the original."""
        original = os.environ.get('GUNKATA_ORIGINAL_OBB') or os.path.expanduser(
            '~/PistolWhipBolterMod/original/main.2105.com.cloudheadgames.pistolwhip.obb')
        patched = os.environ.get('GUNKATA_PATCHED_OBB') or os.path.expanduser(
            '~/PistolWhipBolterMod/modkit/out6/main.2105.com.cloudheadgames.pistolwhip.obb')
        if not (os.path.isfile(original) and os.path.isfile(patched)):
            self.skipTest('needs the original game file and a build of the kit (GUNKATA_ORIGINAL_OBB, GUNKATA_PATCHED_OBB)')
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            self.skipTest('reading the game file needs UnityPy (modkit/requirements.txt)')
        read = {}
        for label, path in (('original', original), ('patched', patched)):
            before = (os.path.getsize(path), os.path.getmtime(path))
            out = os.path.join(self.dir.name, label + '.json')
            status, _, result = run('sequences', path, out)
            self.assertEqual((status, result['ok'], result['read_from']), (0, True, label), result)
            self.assertEqual((os.path.getsize(path), os.path.getmtime(path)), before, 'the game file is only read')
            with open(out, encoding='utf-8') as file:
                read[label] = json.load(file)['sequences']
        self.assertGreater(len(read['original']), 100)
        self.assertEqual(read['patched'], read['original'])

    def test_the_steam_folder_gives_the_sequences_and_a_folder_that_is_not_the_game_is_refused(self):
        """Steam 1.6.0.3 keeps its sequence database in the loose files: read with the build's own script ids, the
        same 115 definitions as the Quest 1.6.0.2 file (the app relies on that: a level charted on one plays on the other)."""
        out = os.path.join(self.dir.name, 'steam.json')
        # The kit binds itself to one build of the game per process: a Steam command runs in its own.
        def steam(*args):
            import subprocess
            done = subprocess.run([sys.executable, cli.__file__, '--platform', 'steam-windows-1.6.0.3', *args], capture_output=True, text=True)
            return done.returncode, None, json.loads(done.stdout.strip().splitlines()[-1])
        status, _, result = steam('sequences', self.dir.name, out)
        self.assertEqual((status, result['code']), (2, 'not_original'))
        self.assertIn('Verify integrity of game files', result['message'])
        self.assertFalse(os.path.exists(out))
        game = os.environ.get('GUNKATA_STEAM_FOLDER', '')
        if not os.path.isdir(game):
            self.skipTest('set GUNKATA_STEAM_FOLDER to a Steam copy of the game to read its sequences')
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            self.skipTest('reading the game files needs UnityPy (modkit/requirements.txt)')
        status, _, result = steam('sequences', game, out)
        self.assertEqual((status, result['ok'], result['read_from'], result['game_version']), (0, True, 'original', '1.6.0.3'), result)
        with open(out, encoding='utf-8') as file:
            steam = json.load(file)['sequences']
        self.assertEqual(len(steam), 115)
        self.assertIn('__DefaultEnemySequence', result['names'])
        quest = os.environ.get('GUNKATA_ORIGINAL_OBB', '')
        if os.path.isfile(quest):
            out_quest = os.path.join(self.dir.name, 'quest.json')
            run('sequences', quest, out_quest)
            with open(out_quest, encoding='utf-8') as file:
                self.assertEqual(steam, json.load(file)['sequences'], 'Steam 1.6.0.3 and Quest 1.6.0.2 have the same enemy sequences')

    def test_a_build_the_caller_vouches_for_is_read_and_any_other_file_is_not(self):
        reader = cli.load_sequence_reader()
        self.assertIn(cli.known_builds()['reference_builds']['default'], reader.known_patched_builds())
        self.assertNotIn(cli.known_builds()['files'][0]['sha256'], reader.known_patched_builds(), 'the original is not a build')
        # A zip with a data file that is not the game's: refused, unless its hash is one the caller names
        # (then it is read, and fails at the first structure that is not the game's).
        import zipfile
        fake = os.path.join(self.dir.name, 'fake.obb')
        with zipfile.ZipFile(fake, 'w') as archive:
            archive.writestr(reader.DATA_NAME, b'not unity data')
        out = os.path.join(self.dir.name, 'out.json')
        self.assertEqual(run('sequences', fake, out)[2]['code'], 'not_original')
        self.assertIn('headset', run('sequences', fake, out)[2]['message'])
        self.assertFalse(os.path.exists(out))

    def test_tangents_do_not_depend_on_the_blas_or_the_memory_layout(self):
        """The Windows helper built other bytes than the Mac one: the tangents went through the BLAS dot kernel, whose
        rounding differs by CPU and, on x64, by the arrays' alignment. They are plain arithmetic now: the same input
        at another address gives the same bytes, and the dot is the unfused left-to-right sum."""
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(cli.__file__)), 'kit'))
        import numpy as np
        import pw_meshpatch as pm
        rng = np.random.default_rng(7)
        P = rng.normal(size=(60, 3)); N = rng.normal(size=(60, 3)); N /= np.linalg.norm(N, axis=1)[:, None]
        UV = rng.random(size=(60, 2)); I = rng.integers(0, 60, size=(80, 3))
        first = pm.tangents(P, N, UV, I).astype('f4').tobytes()
        for shift in (1, 3):
            buffer = np.zeros(60 * 3 + shift); moved = buffer[shift:].reshape(60, 3); moved[:] = N
            self.assertEqual(pm.tangents(P.copy(), moved, UV, I).astype('f4').tobytes(), first)
        a, b = (0.1, -0.2, 0.3), (1e-3, 4.0, 2.7)
        self.assertEqual(pm._dot3(a, b), (0.1 * 1e-3 + -0.2 * 4.0) + 0.3 * 2.7)

    def test_a_mesh_is_the_same_mesh_within_rounding_noise_and_not_otherwise(self):
        """verify compares a regenerated mesh with the written one: rounding noise of the kind measured between macOS
        and Windows passes; a moved vertex, a changed index, a changed bone index or another vertex count fails."""
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(cli.__file__)), 'kit'))
        import copy
        import numpy as np
        import pw_meshpatch as pm
        channel = lambda fmt, dim: {'stream': 0, 'offset': 0, 'format': fmt, 'dimension': dim}
        channels = [channel(0, 3), channel(0, 3), channel(0, 4)] + [channel(0, 0)] * 9 + [channel(0, 0), channel(10, 1)]
        def mesh(pos, normal, bone, idx):
            d = {'m_Name': 'm', 'm_IndexFormat': 0, 'm_IndexBuffer': np.asarray(idx, '<u2').tobytes(),
                 'm_SubMeshes': [{'indexCount': len(idx)}], 'm_LocalAABB': {'m_Center': {'x': 0.5, 'y': 0.0, 'z': 0.0}},
                 'm_VertexData': {'m_VertexCount': len(pos), 'm_Channels': copy.deepcopy(channels), 'm_DataSize': b''}}
            # offsets within the stream, in channel order
            at = 0
            for c in d['m_VertexData']['m_Channels']:
                if c['dimension'] & 0xF:
                    c['offset'] = at; at += pm.FMT[c['format']][1] * (c['dimension'] & 0xF)
            tangent = np.concatenate([np.cross(normal, [0, 1, 0]), -np.ones((len(pos), 1))], 1)
            pm.encode(d, dict(pos=np.asarray(pos, 'f4'), normal=np.asarray(normal, 'f4'), tangent=tangent.astype('f4'), bi=np.asarray(bone, '<u4')[:, None]))
            return d
        pos = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [12.5, 3, -40]]
        normal = [[0, 0, 1], [0, 0, 1], [0, 0, 1], [0.6, 0, 0.8]]
        base = mesh(pos, normal, [0, 0, 1, 2], [0, 1, 2, 1, 3, 2])
        self.assertEqual(pm.mesh_close(base, copy.deepcopy(base)), (0.0, ''))
        noisy = [[1.65e-17, 6.5e-16, 1], [0, 0, 1], [-4.5e-18, 0, 1], [0.6, 0, 0.8]]   # the measured noise
        worst, why = pm.mesh_close(base, mesh(pos, noisy, [0, 0, 1, 2], [0, 1, 2, 1, 3, 2]))
        self.assertEqual(why, ''); self.assertLess(worst, 1e-15)
        far = copy.deepcopy(base); far['m_LocalAABB']['m_Center']['x'] = 0.5 + 3e-8   # float32 rounding of a bound
        self.assertEqual(pm.mesh_close(base, far)[1], '')
        moved = [list(p) for p in pos]; moved[3][2] += 1e-4
        self.assertIn('pos differs', pm.mesh_close(base, mesh(moved, normal, [0, 0, 1, 2], [0, 1, 2, 1, 3, 2]))[1])
        self.assertIn('m_IndexBuffer', pm.mesh_close(base, mesh(pos, normal, [0, 0, 1, 2], [0, 1, 2, 1, 2, 3]))[1])
        self.assertIn('bi differs', pm.mesh_close(base, mesh(pos, normal, [0, 0, 1, 1], [0, 1, 2, 1, 3, 2]))[1])
        self.assertRegex(pm.mesh_close(base, mesh(pos[:3], normal[:3], [0, 0, 1], [0, 1, 2, 1, 0, 2]))[1], 'm_VertexCount|m_IndexBuffer')
        bent = [[0, 0, 1], [0, 0, 1], [0, 0, 1], [0.6, 1e-3, 0.8]]
        self.assertIn('normal differs', pm.mesh_close(base, mesh(pos, bent, [0, 0, 1, 2], [0, 1, 2, 1, 3, 2]))[1])

    def test_a_45_degree_face_may_take_either_projection_and_nothing_else_may_differ(self):
        """Seen on Windows: the Warlord written from its pack data and regenerated from the model code took the other
        planar UV projection on a face whose normal has two equal components. That is allowed there, and only there."""
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(cli.__file__)), 'kit'))
        import copy
        import numpy as np
        import pw_meshpatch as pm
        r = 0.70710677
        channel = lambda fmt, dim: {'stream': 0, 'offset': 0, 'format': fmt, 'dimension': dim}
        def mesh(normal, uv, tangent):
            chans = [channel(0, 3), channel(0, 3), channel(0, 4), channel(0, 0), channel(0, 2)] + [channel(0, 0)] * 9
            at = 0
            for c in chans:
                if c['dimension']:
                    c['offset'] = at; at += 4 * c['dimension']
            d = {'m_Name': 'm', 'm_IndexFormat': 0, 'm_IndexBuffer': np.array([0, 1, 2], '<u2').tobytes(),
                 'm_VertexData': {'m_VertexCount': 3, 'm_Channels': chans, 'm_DataSize': b''}}
            pm.encode(d, dict(pos=np.array([[0, 0, 0], [0, 1, 0], [1, 0, -1]], 'f4'), normal=np.asarray(normal, 'f4'),
                              tangent=np.asarray(tangent, 'f4'), uv0=np.asarray(uv, 'f4')))
            return d
        tie = [[r, 0, r]] * 3
        written = mesh(tie, [[0.5, 0.5], [0.5, 0.95], [0.05, 0.5]], [[0, 0, 1, -1]] * 3)
        other = mesh(tie, [[0.5, 0.5], [0.95, 0.5], [0.5, 0.05]], [[1, 0, 0, -1]] * 3)
        self.assertEqual(pm.mesh_close(written, other)[1], '', 'either projection of a tied face')
        plain = [[0, 0, 1]] * 3
        self.assertIn('uv0 differs', pm.mesh_close(mesh(plain, [[0.5, 0.5], [0.5, 0.95], [0.05, 0.5]], [[1, 0, 0, -1]] * 3),
                                                   mesh(plain, [[0.5, 0.5], [0.95, 0.5], [0.5, 0.05]], [[1, 0, 0, -1]] * 3))[1], 'not on a face without a tie')
        self.assertIn('normal differs', pm.mesh_close(written, mesh([[r, 0, r], [r, 0, r], [0, 0, 1]], [[0.5, 0.5]] * 3, [[1, 0, 0, -1]] * 3))[1])

    def test_the_kit_source_names_no_machine(self):
        kit = os.path.join(os.path.dirname(os.path.abspath(cli.__file__)), 'kit')
        for name in sorted(name for name in os.listdir(kit) if os.path.isfile(os.path.join(kit, name))):
            if name.endswith('.wav'): continue                 # the guns' recordings (gun_sounds.SOUND_FILES): audio, no text
            with open(os.path.join(kit, name), encoding='utf-8') as file:
                text = file.read()
            for word in ('/Users/', '/home/', 'C:\\Users'):
                self.assertNotIn(word, text, name)


class PinnedModels(unittest.TestCase):
    """The kit's own packs were generated from kit/pinned_models/ (modkit/tools/export_packs.py), and `verify` compares
    a default build with that code. A build itself runs none of it: it reads the packs."""

    def test_the_pinned_model_code_is_the_recorded_one(self):
        self.assertEqual(cli.pinned_models_digest(), cli.known_builds()['reference_builds']['pinned_models_sha256'],
                         'kit/pinned_models/ changed: every patch hash changes with it. See kit/pinned_models/__init__.py.')

    def test_the_kit_does_not_import_the_level_package(self):
        kit = os.path.join(os.path.dirname(os.path.abspath(cli.__file__)), 'kit')
        for folder, names in ((kit, cli.KIT_SOURCES), (os.path.join(kit, 'pinned_models'), cli.PINNED_MODELS)):
            for name in names:
                if name.endswith('.py'):
                    with open(os.path.join(folder, name), encoding='utf-8') as file:
                        text = file.read()
                    self.assertNotRegex(text, r'(?m)^\s*(from|import) gunkata\b', name)

    def test_the_default_build_has_the_recorded_hash(self):
        original = os.environ.get('GUNKATA_ORIGINAL_OBB', '')
        if not os.path.isfile(original):
            self.skipTest('set GUNKATA_ORIGINAL_OBB to the original game file to build')
        try:
            import numpy, UnityPy  # noqa: F401
        except ImportError:
            self.skipTest('building needs numpy and UnityPy (modkit/requirements.txt)')
        with tempfile.TemporaryDirectory(dir=os.environ.get('GUNKATA_BUILD_SCRATCH') or None) as scratch:
            out = os.path.join(scratch, 'out', 'game.obb')
            status, _, result = run('build', original, out, '--work', os.path.join(scratch, 'work'))
            self.assertEqual((status, result['ok']), (0, True), result)
            self.assertEqual(result['output_sha256'], cli.known_builds()['reference_builds']['default'])
            self.assertEqual(cli.sha256_file(out), result['output_sha256'])
            self.assertEqual((result['options'], result['gun_layout'], result['names']['guns']), ({'gun_entry': False, 'gun_case': True}, 'gun-case', ['Boltgun', 'Magnum', 'Blaster', 'Laser Sword', 'Flintlock', 'Revolver']))
            self.assertEqual([(pack['id'], pack['sha256']) for pack in result['packs']],
                             [(entry['id'], entry['sha256']) for entry in cli.known_builds()['builtin_packs']])
            self.assertEqual(result['features'][-2:], ['enemySet:Marines', 'enemySet:Programs'])
            self.assertEqual(result['build_key'], run('packs', 'key')[2]['build_key'])
            self.assertFalse([name for name in sys.modules if name.startswith('pinned_models')],
                             'a build reads the packs and never runs the model code')

    def test_a_third_party_pack_builds_and_verifies_without_any_kit_code_for_it(self):
        """The base and the example pack alone: one enemy from 14 kB of data, the other slots those of the stock set."""
        original = os.environ.get('GUNKATA_ORIGINAL_OBB', '')
        if not os.path.isfile(original):
            self.skipTest('set GUNKATA_ORIGINAL_OBB to the original game file to build')
        try:
            import numpy, UnityPy  # noqa: F401
        except ImportError:
            self.skipTest('building needs numpy and UnityPy (modkit/requirements.txt)')
        pack = os.path.join(os.path.dirname(os.path.abspath(cli.__file__)), 'examples', 'sentinels')
        with tempfile.TemporaryDirectory(dir=os.environ.get('GUNKATA_BUILD_SCRATCH') or None) as scratch:
            out, work = os.path.join(scratch, 'out', 'game.obb'), os.path.join(scratch, 'work')
            status, _, result = run('build', original, out, '--work', work, '--packs', pack)
            self.assertEqual((status, result['ok']), (0, True), result)
            self.assertEqual(result['output_sha256'], cli.known_builds()['reference_builds']['by_packs']['example.sentinels'])
            self.assertEqual(([pack['id'] for pack in result['packs']], result['names']['enemy_sets']), (['example.sentinels'], ['Sentinels']))
            self.assertEqual(result['features'], list(cli.BASE_FEATURES) + ['enemySet:Sentinels'])
            listed = run('packs', 'list', out, '--sha256', result['output_sha256'])[2]
            self.assertEqual((listed['matches'], listed['packs']), (True, result['packs']))
            # verify wants exactly the packs the build records
            self.assertEqual(run('verify', original, out, '--work', work)[2]['code'], 'packs_mismatch')
            status, progress, result = run('verify', original, out, '--work', work, '--packs', pack)
            self.assertEqual((status, result['ok'], result['verified']), (0, True, True), result)
            self.assertTrue(any('equal an independent rebuild' in line for line in progress))
            self.assertTrue(any('519 pack example.sentinels' in line for line in progress), 'every added object is accounted to its pack')


    def test_see_through_prop_materials_build_and_verify(self):
        """A pack of two see-through prop materials only: clones of stock sharedassets1 materials, checked field by field."""
        original = os.environ.get('GUNKATA_ORIGINAL_OBB', '')
        if not os.path.isfile(original):
            self.skipTest('set GUNKATA_ORIGINAL_OBB to the original game file to build')
        try:
            import numpy, UnityPy  # noqa: F401
            PK = cli.load_pack_reader()
        except ImportError:
            self.skipTest('building needs numpy and UnityPy (modkit/requirements.txt)')
        manifest = {'format': 1, 'id': 'test.panes', 'name': 'Panes', 'version': '1.0.0', 'author': 'Someone', 'license': 'CC0-1.0',
                    'requires': {'game': '1.6.0.2', 'kit': '0.10.0', 'features': ['prop-materials/2']},
                    'provides': {'prop_materials': ['(DoNotEdit)LiveMat_Additive_Beam', '(DoNotEdit)LiveMat_Glass_Pane']},
                    'files': None,
                    'prop_materials': [{'kind': 'glass', 'name': 'Pane', 'colour': [1.0, 0.1, 0.05], 'opacity': 0.4},
                                       {'kind': 'additive', 'name': 'Beam', 'colour': [0.9, 0.05, 0.02]}]}
        with tempfile.TemporaryDirectory(dir=os.environ.get('GUNKATA_BUILD_SCRATCH') or None) as scratch:
            pack = os.path.join(scratch, 'panes')
            PK.write_pack(pack, manifest, {})
            out, work = os.path.join(scratch, 'out', 'game.obb'), os.path.join(scratch, 'work')
            status, _, result = run('build', original, out, '--work', work, '--packs', pack)
            self.assertEqual((status, result['ok']), (0, True), result)
            status, progress, result = run('verify', original, out, '--work', work, '--packs', pack)
            self.assertEqual((status, result['ok'], result['verified']), (0, True, True), result)
            lines = [line for line in progress if 'see-through material' in line]
            self.assertEqual(len(lines), 2, lines)
            self.assertIn('OvershieldGunDisplay clone, shader sharedassets1.assets#923, queue 3003', lines[0])
            self.assertIn('WFX_M_StretchPalet clone, shader sharedassets1.assets#925, queue 3004', lines[1])
            self.assertTrue(any('4 pack test.panes' in line for line in progress), 'two RefMat/LiveMat pairs, accounted to the pack')

    LEVEL_PACKS = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(cli.__file__))), 'gunkata', 'levels', *rel.split('/'))
                   for rel in ('saga/packs/maintheme.legion', 'fates/packs/duelfates.automatons')]
    STANDINS = ['(DoNotEdit)LiveMat_Glass_LaserWall', '(DoNotEdit)LiveMat_Additive_LaserGlow', '(DoNotEdit)LiveMat_Additive_BlastGlow',
                '(DoNotEdit)LiveMat_Additive_RingFire', '(DoNotEdit)LiveMat_Additive_CoreWhite']

    def test_see_through_materials_without_their_sources_are_opaque_stand_ins_that_verify(self):
        """The Steam report, on Quest data: the two level packs with see-through materials, built from a description
        without layouts.see_through_materials (as Steam's was before 2026-12-02), give five Flat clones under the see-through names; verify
        accepts them. Before kit 0.10.0's fix the build stopped with PackError "... has no see-through prop materials"."""
        original = os.environ.get('GUNKATA_ORIGINAL_OBB', '')
        if not os.path.isfile(original):
            self.skipTest('set GUNKATA_ORIGINAL_OBB to the original game file to build')
        try:
            import numpy, UnityPy  # noqa: F401
        except ImportError:
            self.skipTest('building needs numpy and UnityPy (modkit/requirements.txt)')
        K = cli.load_kit(); doc = K.P.doc
        K.P.doc = dict(doc, layouts={k: v for k, v in doc['layouts'].items() if k != 'see_through_materials'})
        try:
            with tempfile.TemporaryDirectory(dir=os.environ.get('GUNKATA_BUILD_SCRATCH') or None) as scratch:
                out, work = os.path.join(scratch, 'out', 'game.obb'), os.path.join(scratch, 'work')
                status, progress, result = run('build', original, out, '--work', work, '--packs', *self.LEVEL_PACKS)
                self.assertEqual((status, result['ok'], result['see_through_opaque']), (0, True, 5), result)
                self.assertTrue(set(self.STANDINS) <= set(result['names']['materials']))
                self.assertTrue(any('5 see-through prop materials built OPAQUE' in line for line in progress))
                with open(out + '.json', encoding='utf-8') as file:
                    self.assertEqual(json.load(file)['see_through_opaque'], 5, 'the record beside the build says so too')
                status, progress, result = run('verify', original, out, '--work', work, '--packs', *self.LEVEL_PACKS)
                self.assertEqual((status, result['ok'], result['verified'], result['see_through_opaque']), (0, True, True, 5), result)
                lines = [line for line in progress if 'OPAQUE stand-in' in line]
                self.assertEqual([line.split('"')[1] for line in lines], self.STANDINS)
                self.assertTrue(all('HighEnd/Glow' in line for line in lines))
        finally:
            K.P.doc = doc

    def test_the_level_packs_build_and_verify_on_a_steam_folder(self):
        """The command the Steam player's app ran, on a real Steam 1.6.0.3 game folder (only read; the build goes to a
        folder outside it): every built-in pack and both level packs. Since 2026-12-02 the Steam description has the
        see-through sources, so the five see-through materials are real clones there, checked field by field against
        the Steam files by verify, with the deep check; --opaque-see-through gives the five stand-ins again, recorded
        in the JSON beside the build, and verify reads it from there. GUNKATA_STEAM_FOLDER names the folder."""
        folder = os.environ.get('GUNKATA_STEAM_FOLDER', '')
        if not os.path.isdir(folder):
            self.skipTest('set GUNKATA_STEAM_FOLDER to a Steam 1.6.0.3 game folder to build')
        try:
            import numpy, UnityPy  # noqa: F401
        except ImportError:
            self.skipTest('building needs numpy and UnityPy (modkit/requirements.txt)')
        packs = ('--packs', 'builtin', *self.LEVEL_PACKS)
        with tempfile.TemporaryDirectory(dir=os.environ.get('GUNKATA_BUILD_SCRATCH') or None) as scratch:
            out, work = os.path.join(scratch, 'out'), os.path.join(scratch, 'work')
            status, progress, result = steam('build', folder, out, '--work', work, *packs)
            self.assertEqual((status, result['ok'], 'see_through_opaque' in result), (0, True, False), result)
            self.assertNotIn('opaque_see_through', result['options'])
            self.assertTrue(set(self.STANDINS) <= set(result['names']['materials']))
            status, progress, result = steam('verify', folder, out, '--work', work, *packs)
            self.assertEqual((status, result['ok'], result['verified'], 'see_through_opaque' in result), (0, True, True, False), result)
            lines = [line for line in progress if 'see-through material' in line]
            self.assertEqual([line.split('"')[1] for line in lines], self.STANDINS)
            self.assertEqual([line.split(': ')[1].split(',')[0] for line in lines],
                             ['OvershieldGunDisplay clone'] + ['WFX_M_StretchPalet clone'] * 4)
            self.assertTrue(all('OPAQUE' not in line for line in progress))
            self.assertTrue(any(line.startswith('deep check: ') for line in progress), 'the deep check ran')
            self.assertTrue(any(line.startswith('VERIFY OK') for line in progress))
            # the fallback: --opaque-see-through
            out2 = os.path.join(scratch, 'out-opaque')
            status, progress, result = steam('build', folder, out2, '--work', work, '--opaque-see-through', *packs)
            self.assertEqual((status, result['ok'], result['see_through_opaque'], result['options'].get('opaque_see_through')),
                             (0, True, 5, True), result)
            self.assertTrue(any('5 see-through prop materials built OPAQUE on steam-windows-1.6.0.3, as --opaque-see-through asks' in line
                                for line in progress))
            with open(out2 + '.json', encoding='utf-8') as file:
                self.assertEqual(json.load(file)['options']['opaque_see_through'], True, 'recorded beside the build')
            status, progress, result = steam('verify', folder, out2, '--work', work, *packs)
            self.assertEqual((status, result['ok'], result['verified'], result['see_through_opaque']), (0, True, True, 5), result)
            lines = [line for line in progress if 'OPAQUE stand-in' in line]
            self.assertEqual([line.split('"')[1] for line in lines], self.STANDINS)
            self.assertTrue(all('built with --opaque-see-through' in line for line in lines))
            self.assertEqual(steam('verify', folder, out, '--work', work, '--opaque-see-through', *packs)[2]['code'], 'options_mismatch',
                             'a see-through build is not verified as an opaque one')

    def test_patch_puts_the_level_packs_into_a_copy_of_a_steam_folder(self):
        """patch, on a copy of the real Steam folder (an APFS clone on a Mac: no space used), with every built-in pack and
        both level packs: built, verified, the originals saved and the files replaced; see-through materials real. Then
        --opaque-see-through over it (from the saved originals), then restore."""
        folder = os.environ.get('GUNKATA_STEAM_FOLDER', '')
        if not os.path.isdir(folder):
            self.skipTest('set GUNKATA_STEAM_FOLDER to a Steam 1.6.0.3 game folder to patch a copy of it')
        try:
            import numpy, UnityPy  # noqa: F401
        except ImportError:
            self.skipTest('building needs numpy and UnityPy (modkit/requirements.txt)')
        packs = ('--packs', 'builtin', *self.LEVEL_PACKS)
        with tempfile.TemporaryDirectory(dir=os.environ.get('GUNKATA_BUILD_SCRATCH') or None) as scratch:
            game = os.path.join(scratch, 'steamapps', 'common', 'Pistol Whip')
            copy_tree(folder, game)
            work = os.path.join(scratch, 'work')
            self.assertEqual(steam('status', game)[2]['state'], 'original')
            status, progress, result = steam('patch', game, '--work', work, *packs)
            self.assertEqual((status, result['ok'], result['state'], 'see_through_opaque' in result), (0, True, 'patched', False), result)
            self.assertTrue(any('VERIFY OK' in line for line in progress))
            status, progress, result = steam('patch', game, '--work', work, '--opaque-see-through', *packs)
            self.assertEqual((status, result['ok'], result['state'], result['see_through_opaque'], result['options'].get('opaque_see_through')),
                             (0, True, 'patched', 5, True), result)
            status, _, result = steam('restore', game)
            self.assertEqual((status, result['ok'], result['state']), (0, True, 'original'), result)


def steam(*args):
    """(exit status, progress messages, result) of one command of the kit's command line for Steam 1.6.0.3, in its own
    process (the kit binds a build of the game when it is imported)."""
    import subprocess
    done = subprocess.run([sys.executable, cli.__file__, '--platform', 'steam-windows-1.6.0.3', *args], capture_output=True, text=True)
    lines = [json.loads(line) for line in done.stdout.splitlines() if line.startswith('{')]
    return done.returncode, [line['message'] for line in lines[:-1]], lines[-1]


def copy_tree(source, target):
    """A copy of a game folder. On a Mac a copy-on-write clone (cp -c), which takes no space; elsewhere a plain copy."""
    import shutil, subprocess
    os.makedirs(os.path.dirname(target), exist_ok=True)
    if sys.platform == 'darwin' and subprocess.run(['cp', '-cR', source, target], capture_output=True).returncode == 0:
        return
    shutil.copytree(source, target)


if __name__ == '__main__':
    unittest.main()
