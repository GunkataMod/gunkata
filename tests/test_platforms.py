"""The build descriptions (modkit/kit/platforms), the loose-files container, the probe and the comparison.

None of this needs a game file: the Unity data is a small hand-made stand-in with the byte layouts the tools parse.
"""
import collections
import hashlib
import io
import json
import os
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for folder in (ROOT / 'modkit' / 'kit', ROOT / 'tools', ROOT / 'gunkata'):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import platforms                       # noqa: E402
from platforms import loose            # noqa: E402
import probe_game                      # noqa: E402
import compare_probe                   # noqa: E402

QUEST, STEAM = 'quest-1.6.0.2', 'steam-windows-1.6.0.3'


# ------------------------------------------------------------------------------------------- descriptions
class Descriptions(unittest.TestCase):
    def test_the_quest_build_is_the_default_and_the_only_supported_one(self):
        self.assertEqual(platforms.DEFAULT, QUEST)
        self.assertEqual(platforms.available(), [QUEST, STEAM])
        quest, steam = platforms.load(QUEST), platforms.load(STEAM)
        self.assertTrue(quest.supported)
        self.assertEqual((steam.supported, steam.buildable, steam.doc['status'], steam.doc.get('experimental')), (True, True, 'supported', True))
        self.assertEqual(quest.container('type'), 'obb-zip')
        self.assertEqual(steam.container('type'), 'loose-files')
        self.assertEqual(platforms.active().id, QUEST)

    def test_the_quest_description_holds_the_recorded_hashes(self):
        quest = platforms.load(QUEST)
        with open(ROOT / 'modkit' / 'known_builds.json', encoding='utf-8') as file:
            known = json.load(file)
        original = [entry['sha256'] for entry in known['files'] if entry['kind'] == 'original']
        self.assertEqual([quest.container('sha256')], original)
        self.assertEqual(quest.doc['game']['version'], known['supported_game_version'])

    def test_every_build_describes_the_same_objects(self):
        quest, steam = platforms.load(QUEST), platforms.load(STEAM)
        self.assertEqual(sorted(quest.objects), sorted(steam.objects))
        self.assertEqual(sorted(quest.doc['scripts']), sorted(steam.doc['scripts']))
        for build in (quest, steam):
            for symbol, entry in build.objects.items():
                self.assertIsInstance(entry['path_id'], int, (build.id, symbol))
                self.assertIn(entry['resolve'], platforms.RESOLVE)
                self.assertIn(entry['file'], build.files)
            for base in build.doc['pack_bases']['bases'].values():
                for key in ('live', 'rag'):
                    self.assertIn(base[key], build.objects)
            for name, script in build.doc['scripts'].items():
                self.assertIn(script['ref'], build.objects, name)
                self.assertIsInstance(script['script_id'], int, (build.id, name))

    def test_a_build_without_a_usable_description_is_refused(self):
        with self.assertRaises(platforms.PlatformError):
            platforms.load('steam-linux')
        stub = platforms.Build({'id': 'x', 'status': 'stub', 'container': {'type': 'loose-files'}})
        with self.assertRaises(platforms.PlatformError):
            stub.require_buildable()
        with self.assertRaises(platforms.PlatformError):
            platforms.select(STEAM) if platforms.active().id != STEAM else platforms.select(QUEST)

    def test_the_kit_takes_its_ids_from_the_description(self):
        import pack_bases
        quest = platforms.load(QUEST)
        self.assertEqual(pack_bases.BASES['henchman_1sh']['live'], quest.obj('script_ref.Enemy'))
        self.assertEqual(pack_bases.SHOTS['Robots']['flash'], quest.obj('muzzle_flash.Robots'))
        for name in ('pw_modkit.py', 'pw_marine.py', 'pw_fx.py', 'pw_gun.py', 'pw_packs.py', 'pack_bases.py'):
            text = (ROOT / 'modkit' / 'kit' / name).read_text(encoding='utf-8')
            for entry in quest.objects.values():
                if entry['path_id'] > 30000:        # an id of this size in the source would be a pinned object
                    self.assertNotRegex(text, r'(?<![\d.])%d(?![\d.])' % entry['path_id'], name)

    def test_the_sequence_reader_and_the_description_name_the_same_scripts(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('gunkata_sequences_for_test', ROOT / 'gunkata' / 'sequences.py')
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        quest = platforms.load(QUEST)
        self.assertEqual({name: pid for pid, name in module.SCRIPTS.items()}, quest.doc['sequences']['scripts'])
        self.assertEqual(module.DATA_NAME, quest.container('data', 'entry'))
        self.assertEqual(module.GAME_VERSION, quest.doc['game']['version'])

    def test_the_probe_carries_the_kits_own_list(self):
        self.assertEqual(probe_game.TARGETS, json.loads(json.dumps(platforms.load(QUEST).probe_targets())),
                         'run: python3 tools/probe_game.py --update-targets')
        for target in probe_game.TARGETS['objects'].values():
            self.assertNotIn('path_id', target)


# ------------------------------------------------------------------------------------------- stand-in Unity data
def _string(text):
    raw = text.encode()
    return struct.pack('<I', len(raw)) + raw + b'\0' * (-len(raw) % 4)


def _pptr(file_id, path_id):
    return struct.pack('<iq', file_id, path_id)


class Obj:
    def __init__(self, kind, raw):
        self.type = collections.namedtuple('T', 'name')(kind)
        self.raw, self.byte_size = raw, len(raw)

    def get_raw_data(self):
        return self.raw

    def read_typetree(self):
        raise NotImplementedError('the stand-in has no type trees')


class File:
    def __init__(self, name, externals=()):
        self.name, self.objects, self.unity_version = name, {}, '2022.3.62f2'
        self.externals = [collections.namedtuple('E', 'path name')(path, None) for path in externals]
        self.target_platform, self._enable_type_tree = 19, False

    def game_object(self, pid, name, components):
        self.objects[pid] = Obj('GameObject', struct.pack('<I', len(components)) + b''.join(_pptr(0, c) for c in components)
                                + struct.pack('<I', 0) + _string(name))

    def transform(self, pid, owner, children=(), father=0):
        self.objects[pid] = Obj('Transform', _pptr(0, owner) + b'\0' * 40 + struct.pack('<I', len(children))
                                + b''.join(_pptr(0, c) for c in children) + _pptr(0, father))

    def behaviour(self, pid, owner, script, name='', body=b'', script_file=1):
        self.objects[pid] = Obj('MonoBehaviour', _pptr(0, owner) + struct.pack('<I', 1) + _pptr(script_file, script) + _string(name) + body)

    def named(self, pid, kind, name, body=b''):
        self.objects[pid] = Obj(kind, _string(name) + body)

    def script(self, pid, cls, namespace='', assembly='Assembly-CSharp'):
        self.objects[pid] = Obj('MonoScript', _string(cls) + struct.pack('<i', 0) + b'\0' * 16 + _string(cls) + _string(namespace) + _string(assembly))


def stand_in(script_ids=(101, 102), extra=b'', with_scripts=True):
    """Two serialized files: scripts (MonoScript objects) and assets with one enemy prefab, a database, a mesh, a material."""
    scripts = File('globalgamemanagers.assets')
    if with_scripts:
        scripts.script(script_ids[0], 'Enemy')
        scripts.script(script_ids[1], 'EnemyDatabase')
        for i in range(60):
            scripts.script(1000 + i, 'Filler%d' % i)
    scripts.named(7, 'Shader', 'Cloudhead/Test')
    assets = File('sharedassets1.assets', externals=['globalgamemanagers.assets'])
    assets.game_object(1, 'Enemy_Henchmen_1SH', [2, 3])
    assets.transform(2, 1, children=[5])
    assets.behaviour(3, 1, script_ids[0], body=b'\x01' * 64 + extra)
    assets.game_object(4, 'Hips', [5])
    assets.transform(5, 4, father=2)
    assets.behaviour(6, 0, script_ids[1], name='EnemyDB', body=b'\x02' * 100)
    assets.named(8, 'Mesh', 'enm_1SH_Henchmen_geo_LOD2', b'\x03' * 32)
    assets.named(9, 'Material', '(DoNotEdit)LiveMat_Enemies', _pptr(1, 7) + b'\x04' * 8)
    return {'globalgamemanagers.assets': scripts, 'sharedassets1.assets': assets}


TARGETS = {'objects': {
    'enemy': {'file': 'sharedassets1.assets', 'class': 'MonoBehaviour', 'on': 'Enemy_Henchmen_1SH', 'script': 'Enemy', 'features': ['enemy_packs'], 'tree': True},
    'enemy_db': {'file': 'sharedassets1.assets', 'class': 'MonoBehaviour', 'name': 'EnemyDB', 'script': 'EnemyDatabase', 'features': ['enemy_packs']},
    'mesh': {'file': 'sharedassets1.assets', 'class': 'Mesh', 'name': 'enm_1SH_Henchmen_geo_LOD2', 'features': ['enemy_packs']},
    'material': {'file': 'sharedassets1.assets', 'class': 'Material', 'name': '(DoNotEdit)LiveMat_Enemies', 'features': ['materials']},
    'shader': {'file': 'globalgamemanagers.assets', 'class': 'Shader', 'via': 'material', 'features': ['materials']},
    'gone': {'file': 'sharedassets1.assets', 'class': 'Mesh', 'name': 'not_there', 'features': ['gun']}},
    'scripts': {'Enemy': {'ref': 'enemy', 'sizes': [96]}, 'EnemyDatabase': {'ref': 'enemy_db', 'sizes': [140]}}, 'sequence_scripts': []}


def probe(files, reference_scripts=None):
    with redirect_stderr(io.StringIO()):
        report, _ = probe_game.probe_objects(files, TARGETS, reference_scripts)
    report.update(tool='gunkata-probe', game={'version': '1', 'unity_version': '2022.3.62f2'}, sound_banks={})
    return json.loads(json.dumps(report))


class ProbeObjects(unittest.TestCase):
    def test_objects_are_found_by_class_and_name_with_sizes_and_hashes_only(self):
        files = stand_in()
        report = probe(files)
        enemy = report['objects']['enemy']
        self.assertEqual((enemy['found'], enemy['matches'][0]['path_id'], enemy['matches'][0]['bytes']), (1, 3, 96))
        self.assertEqual(enemy['matches'][0]['script'], {'file': 'globalgamemanagers.assets', 'path_id': 101, 'class': 'Enemy'})
        self.assertEqual(enemy['matches'][0]['sha256'], hashlib.sha256(files['sharedassets1.assets'].objects[3].raw).hexdigest())
        self.assertEqual(enemy['matches'][0]['tree'], {'objects': 5, 'kinds': {'Enemy@96': 1, 'GameObject': 2, 'Transform': 2}})
        self.assertEqual(report['objects']['material']['matches'][0]['shader'],
                         {'file': 'globalgamemanagers.assets', 'path_id': 7, 'name': 'Cloudhead/Test'})
        self.assertEqual(report['objects']['shader']['via']['shaders'][0]['path_id'], 7)
        self.assertEqual(report['objects']['gone']['found'], 0)
        self.assertEqual(report['scripts']['Enemy']['found'][0]['instances'], {'sharedassets1.assets': {'96': 1}})
        self.assertEqual(report['serialized']['sharedassets1.assets']['classes']['GameObject'], 2)
        text = json.dumps(report)
        self.assertNotIn('\\u0001\\u0001', text)
        self.assertNotIn('AQEB', text, 'no object bytes in the report, in any encoding')

    def test_script_classes_are_named_from_the_kits_record_when_the_scripts_file_is_absent(self):
        files = stand_in(with_scripts=False)
        del files['globalgamemanagers.assets']
        report = probe(files, ('globalgamemanagers.assets', {'Enemy': 101, 'EnemyDatabase': 102}))
        self.assertEqual(report['objects']['enemy']['matches'][0]['script']['class'], 'Enemy')
        self.assertIn('record', report['script_names']['from'])
        self.assertEqual(report['scripts']['EnemyDatabase']['found'][0]['instances'], {'sharedassets1.assets': {'140': 1}})

    def test_the_description_is_checked_against_the_data_by_name(self):
        files = stand_in()
        doc = {'id': 't', 'status': 'supported', 'container': {'type': 'loose-files'}, 'files': {'sa1': 'sharedassets1.assets', 'scripts': 'globalgamemanagers.assets'},
               'objects': {'enemy': {'file': 'sa1', 'path_id': 3, 'class': 'MonoBehaviour', 'on': 'Enemy_Henchmen_1SH', 'script_id': 101, 'size': 96, 'resolve': 'owner'},
                           'mesh': {'file': 'sa1', 'path_id': 8, 'class': 'Mesh', 'name': 'enm_1SH_Henchmen_geo_LOD2', 'size': 64, 'resolve': 'name'},
                           'material': {'file': 'sa1', 'path_id': 9, 'class': 'Material', 'name': '(DoNotEdit)LiveMat_Enemies', 'resolve': 'name'},
                           'shader': {'file': 'scripts', 'path_id': 7, 'class': 'Shader', 'via': 'material', 'resolve': 'pinned'}},
               'scripts': {'Enemy': {'ref': 'enemy', 'script_id': 101, 'sizes': [96]}}}
        for file in files.values():                 # what the kit reads of UnityPy's objects
            for pid, o in file.objects.items():
                o.byte_start, o.reader = 0, _Reader(o.raw)
        self.assertEqual(platforms.crosscheck(platforms.Build(doc), files),
                         {'by_name': 3, 'by_owner': 1, 'pinned': 0, 'absent_file': 0, 'scripts': 1})
        doc['objects']['mesh']['path_id'] = 9
        with self.assertRaises(platforms.PlatformError):
            platforms.crosscheck(platforms.Build(doc), files)
        doc['objects']['mesh']['path_id'] = 8
        doc['objects']['shader']['path_id'] = 6
        with self.assertRaises(platforms.PlatformError):
            platforms.crosscheck(platforms.Build(doc), files)


class _Reader:
    def __init__(self, raw):
        self.raw, self.Position = raw, 0

    def read_bytes(self, n):
        return self.raw[self.Position:self.Position + n]


class Comparison(unittest.TestCase):
    def test_the_same_shapes_with_other_ids_work_as_they_are(self):
        result = compare_probe.compare(probe(stand_in()), probe(stand_in(script_ids=(201, 202))))
        self.assertEqual(result['objects']['enemy']['status'], 'same_shape')
        self.assertEqual(result['objects']['mesh']['status'], 'same_content')
        self.assertEqual(result['scripts']['Enemy']['status'], 'same')
        self.assertEqual(result['features']['enemy_packs']['verdict'], compare_probe.OK)
        self.assertEqual(result['features']['gun']['verdict'], compare_probe.LOOK, 'an object missing on both sides is still missing')
        text = compare_probe.render(result, 'a.json', 'b.json')
        self.assertIn('LIKELY WORKS AS IS', text)
        self.assertIn('NEEDS INVESTIGATION', text)

    def test_another_size_needs_new_offsets_and_a_missing_object_needs_a_look(self):
        other = stand_in(extra=b'\x09' * 12)
        result = compare_probe.compare(probe(stand_in()), probe(other))
        self.assertEqual(result['objects']['enemy']['status'], 'different_size')
        self.assertEqual(result['scripts']['Enemy']['status'], 'different')
        self.assertEqual(result['features']['enemy_packs']['verdict'], compare_probe.OFFSETS)
        del other['sharedassets1.assets'].objects[6]
        result = compare_probe.compare(probe(stand_in()), probe(other))
        self.assertEqual(result['objects']['enemy_db']['status'], 'missing')
        self.assertEqual(result['features']['enemy_packs']['verdict'], compare_probe.LOOK)

    def test_the_committed_reports_give_the_committed_verdict(self):
        folder = ROOT / 'docs' / 'platforms'
        with open(folder / 'quest-1.6.0.2.probe.json', encoding='utf-8') as file:
            quest = json.load(file)
        with open(folder / 'steam-windows-1.6.0.3.probe.json', encoding='utf-8') as file:
            steam = json.load(file)
        self.assertEqual((quest['game']['version'], quest['self_test']['ok'], quest['targets_from']), ('1.6.0.2', True, QUEST))
        self.assertEqual((steam['game']['version'], steam['steam']['last_owner']), ('1.6.0.3', 'omitted'))
        result = compare_probe.compare(quest, steam, platforms.load(QUEST))
        self.assertEqual({feature: entry['verdict'] for feature, entry in result['features'].items()},
                         {feature: compare_probe.OK for feature in compare_probe.FEATURES})
        self.assertEqual(result['sequences']['verdict'], compare_probe.OK)
        draft = compare_probe.draft_description(result, quest, steam, platforms.load(QUEST), STEAM)
        described = platforms.load(STEAM)
        self.assertEqual({s: (e['file'], e['path_id']) for s, e in draft['objects'].items()},
                         {s: (e['file'], e['path_id']) for s, e in described.objects.items()},
                         'the Steam description is what the comparison of the two committed reports gives')
        self.assertEqual({k: v['sha256'] for k, v in draft['container']['files'].items()},
                         {k: v['sha256'] for k, v in described.container('files').items()})
        for report in (quest, steam):
            text = json.dumps(report)
            for word in ('/Users/', 'C:\\\\Users\\\\', 'LastOwner', os.path.expanduser('~')):
                self.assertNotIn(word, text.replace('C:/Users/Public', ''))


# ------------------------------------------------------------------------------------------- the probe, on a folder
ACF = '''"AppState"
{
\t"appid"\t\t"1079800"
\t"name"\t\t"Pistol Whip"
\t"StateFlags"\t\t"4"
\t"installdir"\t\t"Pistol Whip"
\t"LastOwner"\t\t"76561190000000001"
\t"buildid"\t\t"123456"
\t"InstalledDepots"
\t{
\t\t"1079801"
\t\t{
\t\t\t"manifest"\t\t"555"
\t\t\t"size"\t\t"10"
\t\t}
\t}
}
'''


def bank(media=((11, 8), (12, 4)), nodes=((4, 100, b'\0' * 4), (2, 200, b'\0' * 8))):
    def chunk(tag, body):
        return tag + struct.pack('<I', len(body)) + body
    didx, data, at = b'', b'', 0
    for ident, length in media:
        didx += struct.pack('<III', ident, at, length)
        data += b'\x55' * length
        at += length
    hirc = struct.pack('<I', len(nodes)) + b''.join(struct.pack('<BII', kind, 4 + len(body), ident) + body for kind, ident, body in nodes)
    return chunk(b'BKHD', struct.pack('<II', 140, 77) + b'\0' * 8) + chunk(b'DIDX', didx) + chunk(b'DATA', data) + chunk(b'HIRC', hirc)


class ProbeFolder(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.library = Path(self.dir.name) / 'home' / 'Jane Doe' / 'SteamLibrary'
        self.game = self.library / 'steamapps' / 'common' / 'Pistol Whip'
        data = self.game / 'Pistol Whip_Data'
        (data / 'il2cpp_data' / 'Metadata').mkdir(parents=True)
        (data / 'StreamingAssets' / 'Audio' / 'GeneratedSoundBanks' / 'Windows' / 'English(US)').mkdir(parents=True)
        (data / 'StreamingAssets' / 'aa').mkdir()
        (self.game / 'Pistol Whip.exe').write_bytes(b'MZ')
        (self.game / 'GameAssembly.dll').write_bytes(b'MZ dll')
        (data / 'globalgamemanagers').write_bytes(b'\0' * 48 + b'2022.3.62f2\0' + b'\0' * 64)
        (data / 'sharedassets1.assets').write_bytes(b'SECRET GAME DATA' * 10)
        (data / 'app.info').write_text('Cloudhead Games, Ltd.\nPistol Whip\n')
        (data / 'il2cpp_data' / 'Metadata' / 'global-metadata.dat').write_bytes(b'\xaf\x1b\xb1\xfa' + struct.pack('<i', 31) + b'CustomLevelLoader level.pw')
        (data / 'StreamingAssets' / 'aa' / 'song.bundle').write_bytes(b'x' * 100)
        (data / 'StreamingAssets' / 'Audio' / 'GeneratedSoundBanks' / 'Windows' / '123.wem').write_bytes(b'w' * 10)
        (data / 'StreamingAssets' / 'Audio' / 'GeneratedSoundBanks' / 'Windows' / 'English(US)' / 'Global.bnk').write_bytes(bank())
        (self.library / 'steamapps' / 'appmanifest_1079800.acf').write_text(ACF)

    def run_probe(self, *args):
        out = Path(self.dir.name) / 'report.json'
        with redirect_stderr(io.StringIO()) as err:
            status = probe_game.main(['--path', str(self.game), '--out', str(out), '--no-objects', *args])
        return status, out.read_text(encoding='utf-8'), err.getvalue()

    def test_the_report_holds_facts_and_nothing_personal(self):
        before = {str(p): p.read_bytes() for p in self.game.rglob('*') if p.is_file()}
        status, text, said = self.run_probe()
        report = json.loads(text)
        self.assertEqual(status, 0)
        self.assertIn('never copies, uploads or prints game data', said.splitlines()[0])
        self.assertEqual(report['notice'], probe_game.NOTICE)
        self.assertEqual(report['game']['platform'], 'steam-windows')
        self.assertEqual(report['game']['unity_version'], '2022.3.62f2')
        self.assertEqual(report['game']['scripting_backend']['kind'], 'il2cpp')
        self.assertEqual(report['game']['scripting_backend']['metadata_version'], 31)
        self.assertEqual(report['game']['install_folder'], '<steam library>/steamapps/common/Pistol Whip')
        self.assertEqual(report['steam'], {'found': True, 'last_owner': 'omitted', 'file': 'appmanifest_1079800.acf', 'appid': '1079800',
                                           'name': 'Pistol Whip', 'buildid': '123456', 'installdir': 'Pistol Whip', 'stateflags': '4',
                                           'installed_depots': {'1079801': '555'}})
        files = {entry['path']: entry for entry in report['files']}
        data = files['Pistol Whip_Data/sharedassets1.assets']
        self.assertEqual((data['bytes'], data['sha256']), (160, hashlib.sha256(b'SECRET GAME DATA' * 10).hexdigest()))
        self.assertNotIn('sha256', files['Pistol Whip_Data/StreamingAssets/aa/song.bundle'])
        self.assertNotIn('sha256', files['Pistol Whip_Data/StreamingAssets/Audio/GeneratedSoundBanks/Windows/123.wem'])
        global_bank = report['sound_banks']['Pistol Whip_Data/StreamingAssets/Audio/GeneratedSoundBanks/Windows/English(US)/Global.bnk']
        self.assertEqual((global_bank['bank_version'], global_bank['media'], global_bank['hirc_objects']), (140, 2, 2))
        self.assertEqual(report['loader_evidence']['names_present']['CustomLevelLoader'], True)
        for word in ('Jane', 'Doe', '76561190000000001', 'LastOwner', 'SECRET', self.dir.name, os.path.expanduser('~')):
            self.assertNotIn(word, text)
        self.assertEqual(before, {str(p): p.read_bytes() for p in self.game.rglob('*') if p.is_file()}, 'the game folder is only read')
        self.assertEqual(sorted(p.name for p in self.game.parent.iterdir()), ['Pistol Whip'])

    def test_a_folder_outside_a_library_has_no_manifest(self):
        loose_copy = Path(self.dir.name) / 'elsewhere'
        os.rename(self.game, loose_copy)
        self.game = loose_copy
        status, text, _ = self.run_probe()
        report = json.loads(text)
        self.assertEqual((report['game']['platform'], report['steam']['found']), ('pc-windows', False))

    def test_user_folders_are_scrubbed_from_anything_that_reaches_the_report(self):
        redact = probe_game.Redactor(str(self.game), str(self.library))
        self.assertEqual(redact.path(str(self.game / 'x')), '<steam library>/steamapps/common/Pistol Whip/x')
        self.assertEqual(redact.scrub('C:\\Users\\Jane Doe\\AppData /home/bob/.steam C:/Users/Public/PistolWhip'),
                         'C:\\Users\\<user>\\AppData /home/<user>/.steam C:/Users/Public/PistolWhip')

    def test_the_bank_facts_say_whether_the_kits_ids_are_there(self):
        facts = probe_game.bank_facts(bank(), {'pistol_events': [100, 999], 'pistol_switch': 200, 'sfx01_root': 5, 'sfx01_state': 7,
                                               'bolter_layers': [['kick', [11, 13]]]})
        self.assertEqual([node['present'] for node in facts['kit_ids']['pistol_events']], [True, False])
        self.assertEqual(facts['kit_ids']['pistol_switch'], {'id': 200, 'present': True, 'type': 2, 'bytes': 12})
        self.assertEqual(facts['kit_ids']['bolter_layers'], {'kick': [{'id': 11, 'in_bank': True, 'bytes': 8}, {'id': 13, 'in_bank': False, 'bytes': None}]})


# ------------------------------------------------------------------------------------------- loose files
def supported_build(files):
    return platforms.Build({'id': 'test-loose', 'status': 'supported', 'container': {'type': 'loose-files', 'files': files}})


class LooseFiles(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.game = Path(self.dir.name) / 'common' / 'Pistol Whip'
        (self.game / 'Data' / 'Banks').mkdir(parents=True)
        self.files = {'Data/a.assets': b'original a' * 50, 'Data/Banks/Global.bnk': b'original bank' * 9, 'Data/untouched': b'stay'}
        for relative, body in self.files.items():
            (self.game / relative).write_bytes(body)
        self.new = Path(self.dir.name) / 'built'
        self.new.mkdir()
        (self.new / 'a.assets').write_bytes(b'patched a' * 60)
        (self.new / 'Global.bnk').write_bytes(b'patched bank' * 9)
        self.replacements = {'Data/a.assets': str(self.new / 'a.assets'), 'Data/Banks/Global.bnk': str(self.new / 'Global.bnk')}
        self.build = supported_build({relative: {'sha256': hashlib.sha256(self.files[relative]).hexdigest()} for relative in self.replacements})
        self.backup = Path(loose.backup_dir(self.game))

    def read(self, relative):
        return (self.game / relative).read_bytes()

    def test_it_is_switched_off_for_every_build_that_is_not_supported(self):
        # Steam is supported now (it patches a folder in place); the Quest build is one file, and a stub is never used.
        for build in (platforms.load(QUEST), platforms.Build({'id': 's', 'status': 'stub', 'container': {'type': 'loose-files'}})):
            for call in (lambda: loose.install(build, self.game, self.replacements), lambda: loose.restore(build, self.game)):
                with self.assertRaises(loose.LooseError) as caught:
                    call()
                self.assertEqual(caught.exception.code, 'disabled')
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.read('Data/a.assets'), self.files['Data/a.assets'])

    def test_install_saves_the_originals_beside_the_game_then_replaces_and_checks(self):
        result = loose.install(self.build, self.game, self.replacements, record={'kit_version': 'x'})
        self.assertEqual(self.read('Data/a.assets'), b'patched a' * 60)
        self.assertEqual(self.read('Data/untouched'), b'stay')
        self.assertEqual(self.backup, self.game.parent / 'Pistol Whip.gunkata-backup')
        self.assertEqual((self.backup / 'files' / 'Data' / 'a.assets').read_bytes(), self.files['Data/a.assets'])
        self.assertEqual(result['files']['Data/a.assets'], hashlib.sha256(b'patched a' * 60).hexdigest())
        self.assertEqual(loose.verify(self.game)['verified'], True)
        originals = {relative: info['sha256'] for relative, info in self.build.container('files').items()}
        self.assertEqual(loose.status(self.game, originals)['state'], 'patched')
        self.assertEqual(sorted(p.name for p in (self.game / 'Data').iterdir()), ['Banks', 'a.assets', 'untouched'], 'no temporary file is left')

    def test_restore_puts_the_originals_back_and_keeps_the_backup(self):
        loose.install(self.build, self.game, self.replacements)
        restored = loose.restore(self.build, self.game)
        self.assertEqual(restored['restored'], ['Data/Banks/Global.bnk', 'Data/a.assets'])
        for relative in self.replacements:
            self.assertEqual(self.read(relative), self.files[relative])
        self.assertTrue((self.backup / 'files' / 'Data' / 'a.assets').is_file(), 'the backup is never deleted')
        self.assertFalse((self.backup / 'installed.json').exists())
        loose.install(self.build, self.game, self.replacements)            # and again, from the same backup
        self.assertEqual(self.read('Data/a.assets'), b'patched a' * 60)
        self.assertEqual((self.backup / 'files' / 'Data' / 'a.assets').read_bytes(), self.files['Data/a.assets'])

    def test_a_file_that_is_not_the_original_is_refused_before_anything_is_written(self):
        (self.game / 'Data' / 'Banks' / 'Global.bnk').write_bytes(b'something else')
        with self.assertRaises(loose.LooseError) as caught:
            loose.install(self.build, self.game, self.replacements)
        self.assertEqual(caught.exception.code, 'not_original')
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.read('Data/a.assets'), self.files['Data/a.assets'])

    def test_the_backup_is_never_overwritten_and_a_damaged_one_stops_everything(self):
        loose.install(self.build, self.game, self.replacements)
        saved = self.backup / 'files' / 'Data' / 'a.assets'
        loose.install(self.build, self.game, self.replacements)            # patched over patched: the saved original stays
        self.assertEqual(saved.read_bytes(), self.files['Data/a.assets'])
        saved.write_bytes(b'tampered')
        for call in (lambda: loose.install(self.build, self.game, self.replacements), lambda: loose.restore(self.build, self.game),
                     lambda: loose.verify(self.game)):
            with self.assertRaises(loose.LooseError) as caught:
                call()
            self.assertEqual(caught.exception.code, 'backup_damaged')
        self.assertEqual(saved.read_bytes(), b'tampered', 'not even a damaged backup is written to')

    def test_a_failure_while_installing_puts_the_originals_back(self):
        real = loose.sha256
        calls = []

        def flaky(path):
            if str(path).startswith(str(self.game)) and Path(path).read_bytes().startswith(b'patched bank'):
                calls.append(path)
                return 'not the hash'
            return real(path)
        loose.sha256 = flaky
        try:
            with self.assertRaises(loose.LooseError) as caught:
                loose.install(self.build, self.game, self.replacements)
        finally:
            loose.sha256 = real
        self.assertEqual(caught.exception.code, 'hash_mismatch')
        self.assertTrue(calls)
        for relative in self.replacements:
            self.assertEqual(self.read(relative), self.files[relative])
        self.assertFalse((self.backup / 'installed.json').exists())
        self.assertTrue((self.backup / 'manifest.json').is_file())

    def test_paths_may_not_leave_the_game_folder(self):
        outside = Path(self.dir.name) / 'common' / 'other.txt'
        outside.write_bytes(b'x')
        for relative in ('../other.txt', '/etc/passwd', 'Data/../../other.txt', 'Data\\a.assets', 'C:/x', ''):
            build = supported_build({relative: {'sha256': hashlib.sha256(b'x').hexdigest()}})
            with self.assertRaises(loose.LooseError) as caught:
                loose.install(build, self.game, {relative: str(self.new / 'a.assets')})
            self.assertEqual(caught.exception.code, 'bad_path', relative)
        self.assertEqual(outside.read_bytes(), b'x')
        with self.assertRaises(loose.LooseError) as caught:                 # a file the description does not list
            loose.install(self.build, self.game, {'Data/untouched': str(self.new / 'a.assets')})
        self.assertEqual(caught.exception.code, 'bad_path')

    def test_verify_notices_when_steam_put_a_file_back(self):
        loose.install(self.build, self.game, self.replacements)
        (self.game / 'Data' / 'a.assets').write_bytes(self.files['Data/a.assets'])
        with self.assertRaises(loose.LooseError) as caught:
            loose.verify(self.game)
        self.assertEqual(caught.exception.code, 'hash_mismatch')


# ------------------------------------------------------------------------------------------- the real files, when here
@unittest.skipUnless(os.path.isdir(os.environ.get('GUNKATA_STEAM_FOLDER', '')), 'set GUNKATA_STEAM_FOLDER to a Steam copy of the game to build')
class SteamBuild(unittest.TestCase):
    def test_the_kit_builds_and_verifies_the_steam_files_into_a_folder(self):
        import subprocess
        try:
            import numpy, UnityPy  # noqa: F401
        except ImportError:
            self.skipTest('building needs numpy and UnityPy (modkit/requirements.txt)')
        game = os.environ['GUNKATA_STEAM_FOLDER']
        tool = str(ROOT / 'modkit' / 'gunkata_modkit.py')
        with tempfile.TemporaryDirectory(dir=os.environ.get('GUNKATA_BUILD_SCRATCH') or None) as scratch:
            out, work = os.path.join(scratch, 'out'), os.path.join(scratch, 'work')
            for command in ('build', 'verify'):
                done = subprocess.run([sys.executable, tool, '--platform', STEAM, command, game, out, '--work', work], capture_output=True, text=True)
                result = json.loads(done.stdout.strip().splitlines()[-1])
                self.assertEqual((done.returncode, result['ok']), (0, True), result)
            self.assertEqual(len(result['files']), 3)
            for relative, entry in result['files'].items():
                self.assertEqual(entry['before']['sha256'], platforms.load(STEAM).container('files')[relative]['sha256'])


if __name__ == '__main__':
    unittest.main()
