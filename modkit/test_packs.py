"""Asset packs without the game: python3 -m unittest discover -s modkit -p 'test_*.py'

The reader (kit/packs.py) must accept a well-formed pack and refuse everything else with a code and a message
that says where. These tests make one small good pack and then break it in every way the format forbids. They
need numpy and no game file. Applying a pack to the game is covered by test_cli.py when GUNKATA_ORIGINAL_OBB is set.
"""
import contextlib
import copy
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'kit'))
import gunkata_modkit as cli  # noqa: E402
from test_cli import run  # noqa: E402

try:
    import numpy as np
    import packs as PK
except ImportError:  # pragma: no cover - the reader needs numpy
    np = PK = None


def box(centre, half):
    """24 vertices, 24 normals, 12 triangles of an axis-aligned box, wound outward."""
    cx, cy, cz = centre
    P, N, T = [], [], []
    for axis in range(3):
        for sign in (-1.0, 1.0):
            n = [0.0, 0.0, 0.0]; n[axis] = sign
            u, v = [a for a in range(3) if a != axis]
            quad = []
            for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = [cx, cy, cz]; p[axis] += sign * half; p[u] += su * half; p[v] += sv * half
                quad.append(p)
            a, b, c = (np.array(q) for q in quad[:3])
            if np.cross(b - a, c - a) @ np.array(n) < 0:
                quad.reverse()
            k = len(P); P += quad; N += [n] * 4; T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    return np.array(P), np.array(N), np.array(T)


def good_pack():
    """(manifest, files) of a small valid pack: one Normal-slot enemy of three boxes on Head, Hips and LeftArm."""
    P, N, T, bone = [], [], [], []
    for i, centre in enumerate(((0, 1.6, 0), (0, 1.0, 0), (-0.4, 1.4, 0))):       # Teal on Head, the glow on Hips, Amber on LeftArm
        p, n, t = box(centre, 0.1)
        T.append(t + 24 * i); P.append(p); N.append(n); bone += [i] * 24
    data = PK.mesh_bytes(np.concatenate(P), np.concatenate(N), np.concatenate(T), bone, 'f4')
    manifest = {
        'format': 1, 'id': 'test.cubes', 'name': 'Cubes', 'version': '1.2.3', 'author': 'Someone', 'license': 'CC0-1.0',
        'description': 'Three boxes.',
        'requires': {'game': '1.6.0.2', 'kit': '0.8.0', 'features': ['enemy-set/1']},
        'provides': {'enemy_sets': ['Cubes'], 'prop_materials': ['(DoNotEdit)LiveMat_Paint_Teal']},
        'files': None,
        'enemy_sets': [{
            'name': 'Cubes', 'based_on': 'Normal',
            'materials': [{'name': 'Teal', 'kind': 'enemy_body', 'colour': [0.0, 0.4, 0.4]},
                          {'name': 'Amber', 'kind': 'enemy_glow', 'colour': [1.0, 0.6, 0.1]}],
            'meshes': {'body': {'file': 'meshes/body.mesh', 'float': 'f4', 'vertices': 72, 'triangles': 36, 'unity_name': 'Cube_geo',
                                'bones': ['Head', 'Hips', 'LeftArm'],
                                'submeshes': [{'material': 'Teal', 'triangles': 12}, {'material': 'stock:glow', 'triangles': 12},
                                              {'material': 'Amber', 'triangles': 12}]}},
            'enemies': [{'slot': 'Normal', 'base': 'henchman_1sh', 'prefab_name': 'Enemy_Cube', 'ragdoll_name': 'Ragdoll_Cube',
                         'mesh': 'body', 'scale': 1.1,
                         'death': {'detach': [{'bone': 'Head', 'name': 'Head_Detach', 'impulse': [0, 3, -1], 'spin': 5, 'variance': 0.5,
                                               'mass': 1.0}], 'mass_scale': 1.5}}]}],
        'prop_materials': [{'kind': 'paint', 'name': 'Teal', 'colour': [0.0, 0.4, 0.4]}]}
    return manifest, {'meshes/body.mesh': data}


@unittest.skipIf(PK is None, 'the pack reader needs numpy (modkit/requirements.txt)')
class Reader(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.count = 0

    def write(self, manifest, files, raw=None, keep_files=False):
        """a pack folder; `raw` replaces the bytes of pack.json; keep_files leaves manifest['files'] as given."""
        self.count += 1
        folder = os.path.join(self.dir.name, 'pack%d' % self.count)
        listed = manifest.get('files') if keep_files else None
        PK.write_pack(folder, manifest, files)
        if keep_files or raw is not None:
            with open(os.path.join(folder, 'pack.json'), 'wb') as file:
                file.write(raw if raw is not None else PK.dump_json(dict(manifest, files=listed)))
        return folder

    def load(self, folder, **options):
        return PK.load(folder, kit_version=options.pop('kit_version', '0.8.0'), **options)

    def refused(self, code, manifest=None, files=None, contains=None, **how):
        good = good_pack()
        folder = self.write(manifest or good[0], files if files is not None else good[1], **how)
        with self.assertRaises(PK.PackError) as caught:
            self.load(folder)
        self.assertEqual(caught.exception.code, code, str(caught.exception))
        if contains:
            self.assertIn(contains, str(caught.exception))
        return str(caught.exception)

    def changed(self, edit):
        manifest, files = good_pack()
        manifest = copy.deepcopy(manifest)
        files = dict(files)
        edit(manifest, files)
        return manifest, files

    # ---- the good pack
    def test_a_good_pack_loads_and_says_what_it_holds(self):
        manifest, files = good_pack()
        pack = self.load(self.write(manifest, files))
        self.assertEqual((pack.id, pack.version, pack.builtin), ('test.cubes', '1.2.3', False))
        self.assertEqual(pack.provides, {'enemy_sets': ['Cubes'], 'prop_materials': ['(DoNotEdit)LiveMat_Paint_Teal']})
        mesh = pack.sets[0]['enemies'][0]['mesh']
        self.assertEqual((mesh.P.shape, mesh.T.shape, mesh.P.dtype.str), ((72, 3), (36, 3), '<f8'))
        self.assertEqual(pack.sets[0]['enemies'][0]['slots'], ['Teal', 'stock:glow', 'Amber'])
        self.assertEqual(pack.triangles, 36)

    def test_the_pack_is_named_by_the_sha256_of_pack_json(self):
        manifest, files = good_pack()
        folder = self.write(manifest, files)
        with open(os.path.join(folder, 'pack.json'), 'rb') as file:
            self.assertEqual(self.load(folder).sha256, hashlib.sha256(file.read()).hexdigest())

    def test_a_zip_is_the_same_pack_as_its_folder(self):
        manifest, files = good_pack()
        folder = self.write(manifest, files)
        archive = os.path.join(self.dir.name, 'pack.zip')
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as out:
            out.write(os.path.join(folder, 'pack.json'), 'pack.json')
            out.write(os.path.join(folder, 'meshes', 'body.mesh'), 'meshes/body.mesh')
        a, b = self.load(folder), self.load(archive)
        self.assertEqual((a.sha256, a.bytes, a.provides), (b.sha256, b.bytes, b.provides))
        self.assertTrue((a.sets[0]['meshes']['body'].P == b.sets[0]['meshes']['body'].P).all())

    def test_writing_a_pack_twice_gives_the_same_bytes(self):
        manifest, files = good_pack()
        a, b = self.write(manifest, files), self.write(manifest, files)
        for name in ('pack.json', os.path.join('meshes', 'body.mesh')):
            with open(os.path.join(a, name), 'rb') as one, open(os.path.join(b, name), 'rb') as two:
                self.assertEqual(one.read(), two.read())

    # ---- files, paths, hashes
    def test_a_missing_hash_is_refused(self):
        manifest, files = good_pack()
        listed = {'meshes/body.mesh': {'bytes': len(files['meshes/body.mesh'])}}
        self.refused('missing_hash', dict(manifest, files=listed), files, keep_files=True)

    def test_a_wrong_hash_is_refused(self):
        manifest, files = good_pack()
        listed = {'meshes/body.mesh': {'bytes': len(files['meshes/body.mesh']), 'sha256': '0' * 64}}
        self.refused('wrong_hash', dict(manifest, files=listed), files, keep_files=True)

    def test_a_file_changed_after_the_pack_was_written_is_refused(self):
        manifest, files = good_pack()
        folder = self.write(manifest, files)
        with open(os.path.join(folder, 'meshes', 'body.mesh'), 'r+b') as file:
            file.write(b'\x01')
        with self.assertRaises(PK.PackError) as caught:
            self.load(folder)
        self.assertEqual(caught.exception.code, 'wrong_hash')

    def test_a_file_that_is_not_listed_is_refused(self):
        manifest, files = good_pack()
        folder = self.write(manifest, files)
        with open(os.path.join(folder, 'extra.bin'), 'wb') as file:
            file.write(b'x')
        with self.assertRaises(PK.PackError) as caught:
            self.load(folder)
        self.assertEqual(caught.exception.code, 'unlisted_file')

    def test_a_listed_file_that_is_missing_is_refused(self):
        manifest, files = good_pack()
        folder = self.write(manifest, files)
        os.remove(os.path.join(folder, 'meshes', 'body.mesh'))
        with self.assertRaises(PK.PackError) as caught:
            self.load(folder)
        self.assertEqual(caught.exception.code, 'missing_file')

    def test_paths_that_leave_the_pack_are_refused(self):
        for name in ('../body.mesh', '/etc/passwd', 'meshes/../../x.mesh', 'a/b/c.mesh', 'C:\\x.mesh', 'meshes\\body.mesh', 'Meshes/BODY.mesh'):
            def edit(manifest, files, name=name):
                manifest['enemy_sets'][0]['meshes']['body']['file'] = name
            self.refused('bad_path', *self.changed(edit), contains='file')
            manifest, files = good_pack()
            listed = {name: {'bytes': 1, 'sha256': '0' * 64}}
            self.refused('bad_path', dict(manifest, files=listed), files, keep_files=True)

    def test_a_zip_entry_outside_the_pack_is_refused_and_nothing_is_written(self):
        manifest, files = good_pack()
        folder = self.write(manifest, files)
        for name in ('../evil.mesh', '/tmp/evil.mesh', 'meshes/../../evil.mesh'):
            archive = os.path.join(self.dir.name, 'evil.zip')
            with zipfile.ZipFile(archive, 'w') as out:
                out.write(os.path.join(folder, 'pack.json'), 'pack.json')
                out.writestr(name, b'x')
            before = sorted(os.listdir(self.dir.name))
            with self.assertRaises(PK.PackError) as caught:
                self.load(archive)
            self.assertEqual(caught.exception.code, 'bad_path')
            self.assertEqual(sorted(os.listdir(self.dir.name)), before, 'the reader never unpacks anything')
            self.assertFalse(os.path.exists('/tmp/evil.mesh'))

    @unittest.skipIf(os.name == 'nt', 'needs symbolic links')
    def test_a_link_in_a_pack_folder_is_refused(self):
        manifest, files = good_pack()
        folder = self.write(manifest, files)
        target = os.path.join(self.dir.name, 'outside.mesh')
        os.replace(os.path.join(folder, 'meshes', 'body.mesh'), target)
        os.symlink(target, os.path.join(folder, 'meshes', 'body.mesh'))
        with self.assertRaises(PK.PackError) as caught:
            self.load(folder)
        self.assertEqual(caught.exception.code, 'bad_path')

    def test_something_that_is_not_a_pack_is_refused(self):
        for kind in ('folder', 'file'):
            path = os.path.join(self.dir.name, 'thing%d' % self.count); self.count += 1
            if kind == 'folder':
                os.makedirs(path)
            else:
                with open(path, 'wb') as file:
                    file.write(b'not a zip')
            with self.assertRaises(PK.PackError) as caught:
                self.load(path)
            self.assertIn(caught.exception.code, ('no_pack', 'bad_zip'))
        with self.assertRaises(PK.PackError):
            self.load(os.path.join(self.dir.name, 'missing'))

    # ---- size limits
    def test_an_oversized_mesh_is_refused(self):
        def more_vertices(manifest, files):
            manifest['enemy_sets'][0]['meshes']['body']['vertices'] = PK.MAX_MESH_VERTICES + 1
        self.refused('bad_number', *self.changed(more_vertices), contains='vertices')

        def more_triangles(manifest, files):
            manifest['enemy_sets'][0]['meshes']['body']['triangles'] = PK.MAX_MESH_TRIANGLES + 1
        self.refused('bad_number', *self.changed(more_triangles), contains='triangles')

    def test_an_oversized_file_is_refused(self):
        def edit(manifest, files):
            files['meshes/body.mesh'] = bytes(PK.MAX_FILE_BYTES + 1)
        self.refused('too_large', *self.changed(edit))

    def test_an_oversized_pack_json_is_refused(self):
        manifest, files = good_pack()
        self.refused('too_large', manifest, files, raw=b'{"format": 1, "pad": "' + b'x' * PK.MAX_JSON_BYTES + b'"}')

    def test_a_mesh_file_of_the_wrong_length_is_refused(self):
        def edit(manifest, files):
            files['meshes/body.mesh'] += b'\0'
        self.refused('bad_mesh', *self.changed(edit), contains='bytes')

    def test_too_many_of_anything_is_refused(self):
        def edit(manifest, files):
            manifest['enemy_sets'] = manifest['enemy_sets'] * (PK.MAX_SETS + 1)
        self.refused('too_many', *self.changed(edit))

        def materials(manifest, files):
            manifest['enemy_sets'][0]['materials'] = [dict(manifest['enemy_sets'][0]['materials'][0], name='M%d' % i) for i in range(PK.MAX_MATERIALS + 1)]
        self.refused('too_many', *self.changed(materials))

    # ---- numbers
    def test_nan_and_infinity_are_refused_in_json(self):
        manifest, files = good_pack()
        good = PK.dump_json(dict(manifest, files={'meshes/body.mesh': {'bytes': len(files['meshes/body.mesh']),
                                                                      'sha256': hashlib.sha256(files['meshes/body.mesh']).hexdigest()}}))
        for word in (b'NaN', b'Infinity', b'-Infinity'):
            raw = good.replace(b'"scale": 1.1', b'"scale": ' + word)
            self.assertNotEqual(raw, good)
            self.refused('bad_number', manifest, files, raw=raw)
        self.refused('bad_number', manifest, files, raw=good.replace(b'"scale": 1.1', b'"scale": 1e999'), contains='finite')

    def test_nan_in_a_mesh_is_refused(self):
        for value in (float('nan'), float('inf')):
            def edit(manifest, files, value=value):
                data = bytearray(files['meshes/body.mesh'])
                data[0:4] = np.array([value], '<f4').tobytes()
                files['meshes/body.mesh'] = bytes(data)
            self.refused('bad_number', *self.changed(edit), contains='finite')

    def test_numbers_outside_their_ranges_are_refused(self):
        def far(manifest, files):
            data = bytearray(files['meshes/body.mesh'])
            data[0:4] = np.array([PK.MAX_COORD * 2], '<f4').tobytes()
            files['meshes/body.mesh'] = bytes(data)
        self.refused('out_of_range', *self.changed(far))
        for path, value in ((('enemies', 0, 'scale'), 3.0), (('materials', 0, 'colour'), [0.5, 0.5, 1.5]),
                            (('enemies', 0, 'death', 'detach', 0, 'mass'), 500), (('enemies', 0, 'death', 'detach', 0, 'impulse'), [0, 40, 0]),
                            (('enemies', 0, 'death', 'mass_scale'), 0.0)):
            def edit(manifest, files, path=path, value=value):
                at = manifest['enemy_sets'][0]
                for key in path[:-1]:
                    at = at[key]
                at[path[-1]] = value
            self.refused('out_of_range', *self.changed(edit), contains=str(path[-1]))

    def test_a_number_must_be_a_number(self):
        for value in (True, '1.0', None, [1]):
            def edit(manifest, files, value=value):
                manifest['enemy_sets'][0]['enemies'][0]['scale'] = value
            manifest, files = self.changed(edit)
            if value is None:
                continue                                         # null reads as "not given": the default applies
            self.refused('bad_number', manifest, files, contains='scale')

    # ---- names and references
    def test_an_unknown_bone_is_refused(self):
        def edit(manifest, files):
            manifest['enemy_sets'][0]['meshes']['body']['bones'][2] = 'Tail'
        self.refused('unknown_bone', *self.changed(edit), contains='Tail')

        def index(manifest, files):
            manifest['enemy_sets'][0]['meshes']['body']['bones'] = ['Head', 'Hips']
        self.refused('unknown_bone', *self.changed(index))

        def detach(manifest, files):
            manifest['enemy_sets'][0]['enemies'][0]['death']['detach'][0]['bone'] = 'Neck'
        self.refused('unknown_bone', *self.changed(detach), contains='Neck')

    def test_an_unknown_base_prefab_is_refused(self):
        for base in ('boss', 'henchman_9sh', '44119', ''):
            def edit(manifest, files, base=base):
                manifest['enemy_sets'][0]['enemies'][0]['base'] = base
            self.refused('bad_choice', *self.changed(edit), contains='base')

        def raw_ids(manifest, files):
            manifest['enemy_sets'][0]['enemies'][0]['live'] = 44119
        self.refused('unknown_key', *self.changed(raw_ids), contains='live')

    def test_a_base_fills_its_own_slot_only(self):
        def edit(manifest, files):
            manifest['enemy_sets'][0]['enemies'][0]['slot'] = 'Heavy'
        self.refused('bad_choice', *self.changed(edit), contains='Normal')

    def test_unknown_materials_meshes_and_stock_sets_are_refused(self):
        def material(manifest, files):
            manifest['enemy_sets'][0]['meshes']['body']['submeshes'][2]['material'] = 'Purple'
        self.refused('unknown_material', *self.changed(material), contains='Purple')

        def mesh(manifest, files):
            manifest['enemy_sets'][0]['enemies'][0]['mesh'] = 'torso'
        self.refused('unknown_mesh', *self.changed(mesh), contains='torso')

        def based_on(manifest, files):
            manifest['enemy_sets'][0]['based_on'] = 'Outlaws'
        self.refused('bad_choice', *self.changed(based_on), contains='based_on')

    def test_duplicate_names_are_refused(self):
        def materials(manifest, files):
            manifest['enemy_sets'][0]['materials'].append(dict(manifest['enemy_sets'][0]['materials'][0]))
        self.refused('duplicate', *self.changed(materials), contains='Teal')

        def slots(manifest, files):
            manifest['enemy_sets'][0]['enemies'].append(dict(manifest['enemy_sets'][0]['enemies'][0], prefab_name='Other', ragdoll_name='Other_Rag'))
        self.refused('duplicate', *self.changed(slots), contains='Normal')

        def sets(manifest, files):
            manifest['enemy_sets'].append(manifest['enemy_sets'][0])
        self.refused('duplicate', *self.changed(sets))

        def prefabs(manifest, files):
            manifest['enemy_sets'][0]['enemies'][0]['ragdoll_name'] = 'Enemy_Cube'
        self.refused('duplicate', *self.changed(prefabs), contains='Enemy_Cube')

        def props(manifest, files):
            manifest['prop_materials'] = manifest['prop_materials'] * 2
        self.refused('duplicate', *self.changed(props))

    def test_a_json_key_given_twice_is_refused(self):
        manifest, files = good_pack()
        good = PK.dump_json(dict(manifest, files={'meshes/body.mesh': {'bytes': len(files['meshes/body.mesh']),
                                                                      'sha256': hashlib.sha256(files['meshes/body.mesh']).hexdigest()}}))
        raw = good.replace(b'"id": "test.cubes"', b'"id": "test.cubes", "id": "gunkata.marines"')
        self.refused('bad_json', manifest, files, raw=raw, contains='twice')
        self.refused('bad_json', manifest, files, raw=good[:-20])
        self.refused('bad_json', manifest, files, raw=b'\xff\xfe')
        self.refused('bad_type', manifest, files, raw=b'[1, 2]')

    def test_unknown_keys_are_refused_at_every_level(self):
        for path in ((), ('requires',), ('enemy_sets', 0), ('enemy_sets', 0, 'materials', 0), ('enemy_sets', 0, 'meshes', 'body'),
                     ('enemy_sets', 0, 'meshes', 'body', 'submeshes', 0), ('enemy_sets', 0, 'enemies', 0),
                     ('enemy_sets', 0, 'enemies', 0, 'death'), ('enemy_sets', 0, 'enemies', 0, 'death', 'detach', 0), ('prop_materials', 0)):
            def edit(manifest, files, path=path):
                at = manifest
                for key in path:
                    at = at[key]
                at['script'] = 'import os'
            self.refused('unknown_key', *self.changed(edit), contains='script')

    def test_reserved_names_are_refused(self):
        def pack_id(manifest, files):
            manifest['id'] = 'gunkata.cubes'
        self.refused('reserved', *self.changed(pack_id), contains='gunkata.')
        for name in ('Marines', 'Programs', 'Normal', 'Robots'):
            def edit(manifest, files, name=name):
                manifest['enemy_sets'][0]['name'] = name
                manifest['provides']['enemy_sets'] = [name]
            self.refused('reserved', *self.changed(edit), contains=name)

        def rank(manifest, files):
            manifest['enemy_sets'][0]['enemies'][0]['rank'] = 3
        self.refused('reserved', *self.changed(rank), contains='rank')

        def prop(manifest, files):
            manifest['prop_materials'][0]['name'] = 'Gunmetal'
            manifest['provides']['prop_materials'] = ['(DoNotEdit)LiveMat_Paint_Gunmetal']
        self.refused('reserved', *self.changed(prop), contains='Gunmetal')

    # ---- see-through prop materials (kit 0.10, feature prop-materials/2)
    def see_through(self, manifest, files):
        manifest['requires']['features'] = ['enemy-set/1', 'prop-materials/2']
        manifest['prop_materials'] = [{'kind': 'glass', 'name': 'Wall', 'colour': [1.0, 0.1, 0.05], 'opacity': 0.45},
                                      {'kind': 'additive', 'name': 'Wall', 'colour': [0.8, 0.05, 0.02]}]
        manifest['provides']['prop_materials'] = ['(DoNotEdit)LiveMat_Additive_Wall', '(DoNotEdit)LiveMat_Glass_Wall']

    def test_glass_and_additive_materials_load_with_their_feature(self):
        pack = self.load(self.write(*self.changed(self.see_through)))
        self.assertEqual(pack.provides['prop_materials'], ['(DoNotEdit)LiveMat_Additive_Wall', '(DoNotEdit)LiveMat_Glass_Wall'])
        glass, additive = pack.prop_materials
        self.assertEqual((glass['kind'], glass['opacity'], glass['material']), ('Glass', 0.45, '(DoNotEdit)LiveMat_Glass_Wall'))
        self.assertEqual((additive['kind'], 'opacity' in additive), ('Additive', False))
        self.assertEqual(PK.PROP_KIND_ORDER, ('Flat', 'Paint', 'Glass', 'Additive'),
                         'the order packs write their prop materials in: a new kind goes last, so older builds keep their bytes')

    def test_a_see_through_material_needs_its_feature_and_glass_its_opacity(self):
        def no_feature(manifest, files):
            self.see_through(manifest, files); manifest['requires']['features'] = ['enemy-set/1', 'prop-materials/1']
        self.refused('bad_choice', *self.changed(no_feature), contains='prop-materials/2')

        def no_opacity(manifest, files):
            self.see_through(manifest, files); del manifest['prop_materials'][0]['opacity']
        self.refused('missing_key', *self.changed(no_opacity), contains='opacity')
        for value in (0.0, 1.0, 0.99, '0.5'):
            def bad_opacity(manifest, files, value=value):
                self.see_through(manifest, files); manifest['prop_materials'][0]['opacity'] = value
            with self.subTest(opacity=value):
                manifest, files = self.changed(bad_opacity)
                with self.assertRaises(PK.PackError):
                    self.load(self.write(manifest, files))

        def opacity_elsewhere(manifest, files):
            self.see_through(manifest, files); manifest['prop_materials'][1]['opacity'] = 0.5
        self.refused('unknown_key', *self.changed(opacity_elsewhere), contains='opacity')

    def test_an_older_kit_refuses_a_see_through_material(self):
        manifest, files = self.changed(self.see_through)
        old = dict(PK.__dict__)
        try:
            PK.FEATURES = ('enemy-set/1', 'prop-materials/1')         # kit 0.9's list
            with self.assertRaises(PK.PackError) as caught:
                self.load(self.write(manifest, files))
            self.assertEqual(caught.exception.code, 'unsupported')
        finally:
            PK.FEATURES = old['FEATURES']

    def test_names_must_match_their_patterns(self):
        for path, value in ((('id',), 'Has Spaces'), (('id',), '../x'), (('version',), '1.0'), (('version',), 'v1.0.0'),
                            (('enemy_sets', 0, 'name'), 'cubes'), (('enemy_sets', 0, 'name'), 'Cu bes'),
                            (('enemy_sets', 0, 'enemies', 0, 'prefab_name'), 'Enemy/../Cube'),
                            (('enemy_sets', 0, 'meshes', 'body', 'unity_name'), 'x' * 80)):
            def edit(manifest, files, path=path, value=value):
                at = manifest
                for key in path[:-1]:
                    at = at[key]
                at[path[-1]] = value
            manifest, files = self.changed(edit)
            folder = self.write(manifest, files)
            with self.assertRaises(PK.PackError) as caught:
                self.load(folder)
            self.assertIn(caught.exception.code, ('bad_name', 'bad_text'), (path, value))

    def test_provides_must_say_what_the_pack_holds(self):
        def edit(manifest, files):
            manifest['provides']['enemy_sets'] = ['Cubes', 'Spheres']
        self.refused('bad_choice', *self.changed(edit), contains='provides')

    def test_unused_things_are_refused(self):
        def material(manifest, files):
            manifest['enemy_sets'][0]['materials'].append({'name': 'Spare', 'kind': 'enemy_glow', 'colour': [1, 1, 1]})
        self.refused('unused', *self.changed(material), contains='Spare')

        def file(manifest, files):
            files['meshes/spare.mesh'] = b'spare'
        self.refused('unused', *self.changed(file), contains='spare')

    # ---- meshes
    def test_a_mesh_wound_the_wrong_way_is_refused(self):
        def edit(manifest, files):
            data = bytearray(files['meshes/body.mesh'])
            tri = np.frombuffer(bytes(data[-36 * 6:]), '<u2').reshape(-1, 3)[:, ::-1]
            data[-36 * 6:] = tri.astype('<u2').tobytes()
            files['meshes/body.mesh'] = bytes(data)
        self.refused('bad_mesh', *self.changed(edit), contains='wound')

    def test_an_index_past_the_vertices_is_refused(self):
        def edit(manifest, files):
            data = bytearray(files['meshes/body.mesh'])
            data[-2:] = np.array([500], '<u2').tobytes()
            files['meshes/body.mesh'] = bytes(data)
        self.refused('bad_mesh', *self.changed(edit), contains='vertex 500')

    def test_submeshes_must_add_up_and_follow_the_stock_rules(self):
        def count(manifest, files):
            manifest['enemy_sets'][0]['meshes']['body']['submeshes'][0]['triangles'] = 11
        self.refused('bad_mesh', *self.changed(count))

        def glow(manifest, files):
            subs = manifest['enemy_sets'][0]['meshes']['body']['submeshes']
            subs[1]['material'], subs[2]['material'] = 'Amber', 'stock:glow'
        self.refused('bad_choice', *self.changed(glow), contains='stock:glow')

    def test_a_detached_piece_needs_its_own_bone(self):
        def edit(manifest, files):
            data = bytearray(files['meshes/body.mesh'])
            at = 72 * 6 * 4                                       # the bone bytes: put half of the head box on another bone
            data[at:at + 14] = bytes([1] * 14)
            files['meshes/body.mesh'] = bytes(data)
        self.refused('bad_mesh', *self.changed(edit), contains='piece')

    # ---- what the kit can apply
    def test_a_pack_for_a_newer_kit_or_another_game_is_refused(self):
        def kit(manifest, files):
            manifest['requires']['kit'] = '9.0.0'
        self.refused('unsupported', *self.changed(kit), contains='9.0.0')

        def game(manifest, files):
            manifest['requires']['game'] = '1.7.0'
        self.refused('unsupported', *self.changed(game), contains='1.7.0')

        def feature(manifest, files):
            manifest['requires']['features'] = ['enemy-set/2']
        self.refused('unsupported', *self.changed(feature), contains='enemy-set/2')

        def fmt(manifest, files):
            manifest['format'] = 2
        self.refused('unsupported', *self.changed(fmt))

    def test_reserved_content_types_are_named_and_refused(self):
        for key in PK.RESERVED_CONTENT:
            def edit(manifest, files, key=key):
                manifest[key] = []
            self.refused('unsupported', *self.changed(edit), contains=key)

    def test_options_the_base_does_not_allow_are_refused(self):
        def gun(manifest, files):
            manifest['enemy_sets'][0]['enemies'][0]['gun'] = {'mode': 'swap', 'mesh': 'body'}
        self.refused('bad_choice', *self.changed(gun), contains='gun')

        def shield(manifest, files):
            manifest['enemy_sets'][0]['enemies'][0]['shield'] = 'body'
        self.refused('bad_choice', *self.changed(shield), contains='shield')

        def share(manifest, files):
            manifest['enemy_sets'][0]['enemies'][0]['ragdoll'] = {'share': 'Tough'}
            del manifest['enemy_sets'][0]['enemies'][0]['ragdoll_name']
        self.refused('bad_choice', *self.changed(share), contains='ragdoll')

        def tint(manifest, files):
            manifest['enemy_sets'][0]['shots'] = {'projectile': {'shape': {'kind': 'radial', 'scale': 0.5}, 'mesh_name': 'A', 'prefab_name': 'B'},
                                                  'cheap': {'shape': {'kind': 'slug'}, 'mesh_name': 'C', 'prefab_name': 'D'},
                                                  'flash': {'mesh': 'body', 'material_name': 'E', 'prefab_name': 'F'}}
        self.refused('bad_choice', *self.changed(tint), contains='kind')

    # ---- several packs in one build
    def test_two_packs_with_the_same_set_or_id_do_not_go_together(self):
        manifest, files = good_pack()
        first = self.load(self.write(manifest, files))
        other = dict(manifest, id='other.cubes', prop_materials=[], provides={'enemy_sets': ['Cubes']})
        with self.assertRaises(PK.PackError) as caught:
            PK.check_together([first, self.load(self.write(other, files))])
        self.assertEqual(caught.exception.code, 'pack_conflict')
        self.assertIn('test.cubes', str(caught.exception)); self.assertIn('other.cubes', str(caught.exception))
        with self.assertRaises(PK.PackError) as caught:
            PK.check_together([first, self.load(self.write(dict(manifest, version='2.0.0'), files))])
        self.assertEqual(caught.exception.code, 'pack_conflict')

    def test_packs_are_put_in_the_order_of_their_ids(self):
        manifest, files = good_pack()

        def renamed(pack_id, set_name):
            m = copy.deepcopy(manifest); m['id'] = pack_id; m['enemy_sets'][0]['name'] = set_name
            m['provides'] = {'enemy_sets': [set_name]}; m['prop_materials'] = []
            return self.load(self.write(m, files))
        a, b, c = renamed('zeta.one', 'Zetas'), renamed('alpha.two', 'Alphas'), renamed('mid.three', 'Mids')
        self.assertEqual([p.id for p in PK.check_together([a, b, c])], ['alpha.two', 'mid.three', 'zeta.one'])
        self.assertEqual([p.id for p in PK.check_together([c, a, b])], ['alpha.two', 'mid.three', 'zeta.one'])


@unittest.skipIf(PK is None, 'the pack reader needs numpy (modkit/requirements.txt)')
class BuiltIn(unittest.TestCase):
    """The kit's own packs and the example: the folders in the repository are the ones known_builds.json records."""

    def test_the_built_in_packs_are_the_recorded_ones(self):
        own = cli.builtin_packs()
        self.assertEqual([entry['id'] for entry in own], ['gunkata.marines', 'gunkata.programs'])
        for entry, pack in zip(own, cli.load_packs(None)):
            self.assertEqual((pack.id, pack.version, pack.sha256, pack.builtin), (entry['id'], entry['version'], entry['sha256'], True))
        marines, programs = cli.load_packs(['builtin:programs', 'builtin:marines'])
        self.assertEqual((marines.provides['enemy_sets'], programs.provides['enemy_sets']), (['Marines'], ['Programs']))
        self.assertEqual(sorted(e['slot'] for e in marines.sets[0]['enemies']),
                         sorted(['Normal', 'Tough', 'Heavy', 'FlyingBomb', 'MinigunTurret', 'Shield', 'Turret', 'Mounted', 'Trap']))

    def test_a_built_in_pack_under_another_hash_loses_its_reserved_names(self):
        folder = os.path.join(cli.PACKS_DIR, 'marines')
        with self.assertRaises(PK.PackError) as caught:
            PK.load(folder, kit_version=cli.KIT_VERSION)          # without the kit's list of its own hashes
        self.assertEqual(caught.exception.code, 'reserved')

    def test_the_packs_hold_data_files_and_nothing_else(self):
        for folder in [os.path.join(cli.PACKS_DIR, entry['folder']) for entry in cli.builtin_packs()] + [os.path.join(HERE, 'examples', 'sentinels')]:
            for root, _, names in os.walk(folder):
                for name in names:
                    self.assertTrue(name == 'pack.json' or name.endswith('.mesh'), os.path.join(root, name))

    def test_the_example_pack_loads_as_a_third_party_pack(self):
        pack = PK.load(os.path.join(HERE, 'examples', 'sentinels'), kit_version=cli.KIT_VERSION)
        self.assertEqual((pack.id, pack.builtin, pack.provides['enemy_sets']), ('example.sentinels', False, ['Sentinels']))
        self.assertEqual([(e['slot'], e['base']) for e in pack.sets[0]['enemies']], [('Normal', 'henchman_1sh')])
        self.assertEqual([p.id for p in PK.check_together([pack] + cli.load_packs(None))], ['gunkata.marines', 'gunkata.programs', 'example.sentinels'],
                         "the kit's own packs are applied first, then the others by id")

    def test_see_through_sources_are_described_for_quest_and_steam(self):
        """Steam 1.6.0.3 has the two source materials byte for byte as Quest (read from the Steam files, 2026-12-02):
        its description names the same ids, names, sizes and shaders, so see-through materials are real there too."""
        import platforms
        for build_id in ('quest-1.6.0.2', 'steam-windows-1.6.0.3'):
            found = platforms.load(build_id).layout('see_through_materials')
            self.assertEqual({kind: (found[kind]['material'], found[kind]['material_name'], found[kind]['material_size'],
                                     found[kind]['shader'], found[kind]['shader_name']) for kind in ('Glass', 'Additive')},
                             {'Glass': (89, 'OvershieldGunDisplay', 1280, 923, 'Unlit/TransparentColor'),
                              'Additive': (6, 'WFX_M_StretchPalet', 200, 925, 'WFX/Additive Alpha8')}, build_id)
        with open(os.path.join(HERE, 'kit', 'pw_packs.py'), encoding='utf-8') as file:
            text = file.read()
        self.assertIn('K.standins(packs)', text, 'apply() says which see-through materials it builds opaque')
        self.assertNotIn("PackError('unsupported'", text, 'apply() no longer refuses see-through kinds where they are not described')

    def test_the_reader_runs_no_code_and_needs_no_game_library(self):
        with open(os.path.join(HERE, 'kit', 'packs.py'), encoding='utf-8') as file:
            text = file.read()
        for word in ('eval(', 'exec(', 'pickle', 'importlib', '__import__', 'subprocess', 'extractall', 'os.system', ' compile('):
            self.assertNotIn(word, text)
        imports = sorted(set(re.findall(r'(?m)^\s*(?:import|from)\s+([A-Za-z_][\w.]*)', text)))
        self.assertEqual(imports, ['hashlib', 'json', 'math', 'numpy', 'os', 'pack_bases', 're', 'stat', 'zipfile'])
        with open(os.path.join(HERE, 'kit', 'pack_bases.py'), encoding='utf-8') as file:
            self.assertEqual(re.findall(r'(?m)^\s*(?:import|from)\s+\S+', file.read()), ['import platforms'],
                             'the allow-list is data: its one import is the build description it takes object ids from')
        for name, imports in (('__init__.py', ['.', 'struct']), ('quest_1_6_0_2.py', ['json']), ('steam_windows_1_6_0_3.py', ['json'])):
            with open(os.path.join(HERE, 'kit', 'platforms', name), encoding='utf-8') as file:
                self.assertEqual(sorted(re.findall(r'(?m)^\s*(?:import|from)\s+(\S+)', file.read())), imports,
                                 'the build descriptions are JSON, read with the standard library')


@unittest.skipIf(PK is None, 'the pack reader needs numpy (modkit/requirements.txt)')
class CommandLine(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def test_validate_describes_good_packs_and_refuses_bad_ones(self):
        status, _, result = run('packs', 'validate', os.path.join(cli.PACKS_DIR, 'marines'), os.path.join(HERE, 'examples', 'sentinels'))
        self.assertEqual((status, result['ok'], [p['id'] for p in result['packs']]), (0, True, ['gunkata.marines', 'example.sentinels']))
        self.assertEqual([p['builtin'] for p in result['packs']], [True, False])
        manifest, files = good_pack()
        manifest['enemy_sets'][0]['enemies'][0]['base'] = 'dragon'
        folder = os.path.join(self.dir.name, 'bad')
        PK.write_pack(folder, manifest, files)
        status, _, result = run('packs', 'validate', folder)
        self.assertEqual((status, result['ok'], result['code'], result['pack_error']), (2, False, 'bad_pack', 'bad_choice'))
        self.assertIn('dragon', result['message'])

    def test_the_build_key_names_a_set_of_packs_whatever_order_they_are_given_in(self):
        sentinels = os.path.join(HERE, 'examples', 'sentinels')
        one = run('packs', 'key', '--packs', 'builtin', sentinels)[2]
        two = run('packs', 'key', '--packs', sentinels, 'builtin:programs', 'builtin:marines')[2]
        self.assertEqual(one['build_key'], two['build_key'])
        self.assertEqual([p['id'] for p in one['packs']], ['gunkata.marines', 'gunkata.programs', 'example.sentinels'])
        default, base, legacy = run('packs', 'key')[2], run('packs', 'key', '--packs')[2], run('packs', 'key', '--legacy-pistol-swap')[2]
        self.assertEqual(len({one['build_key'], default['build_key'], base['build_key'], legacy['build_key']}), 4)
        self.assertEqual((base['packs'], [p['id'] for p in default['packs']]), ([], ['gunkata.marines', 'gunkata.programs']))

    def test_packs_that_clash_are_refused_before_anything_is_built(self):
        manifest, files = good_pack()
        a, b = os.path.join(self.dir.name, 'a'), os.path.join(self.dir.name, 'b')
        PK.write_pack(a, manifest, files)
        PK.write_pack(b, dict(manifest, id='other.cubes'), files)
        status, _, result = run('packs', 'key', '--packs', a, b)
        self.assertEqual((status, result['code']), (2, 'pack_conflict'))
        self.assertEqual(run('packs', 'key', '--packs', 'builtin:dragons')[2]['code'], 'no_pack')
        self.assertEqual(run('packs', 'key', '--packs', os.path.join(self.dir.name, 'missing'))[2]['code'], 'bad_pack')

    def test_list_reads_the_packs_of_a_build_from_the_json_beside_it(self):
        built = os.path.join(self.dir.name, 'game.obb')
        with open(built, 'wb') as file:
            file.write(b'built')
        digest = hashlib.sha256(b'built').hexdigest()
        packs = [{'id': 'example.sentinels', 'version': '1.0.0', 'sha256': 'a' * 64, 'name': 'Sentinels', 'provides': {'enemy_sets': ['Sentinels']}}]
        record = {'format': 1, 'tool': cli.TOOL, 'kit_version': '0.8.0', 'game_version': '1.6.0.2', 'output_sha256': digest,
                  'base': {'kit_version': '0.8.0', 'features': list(cli.BASE_FEATURES)}, 'packs': packs, 'build_key': 'k',
                  'features': list(cli.BASE_FEATURES) + ['enemySet:Sentinels']}
        with open(built + '.json', 'w') as file:
            json.dump(record, file)
        for target in (built, built + '.json'):
            status, _, result = run('packs', 'list', target, '--sha256', digest)
            self.assertEqual((status, result['packs'], result['base']['kit_version'], result['matches']), (0, packs, '0.8.0', True))
        self.assertFalse(run('packs', 'list', built, '--sha256', '0' * 64)[2]['matches'])
        self.assertEqual(run('status', built)[2]['packs'], packs)
        # a JSON written by a kit before packs: the two sets were part of the kit itself
        old = {'format': 1, 'tool': cli.TOOL, 'kit_version': '0.7.0', 'output_sha256': digest,
               'features': list(cli.BASE_FEATURES) + ['enemySet:Marines', 'enemySet:Programs']}
        with open(built + '.json', 'w') as file:
            json.dump(old, file)
        self.assertEqual([p['id'] for p in run('packs', 'list', built)[2]['packs']], ['gunkata.marines', 'gunkata.programs'])
        with open(built + '.json', 'w') as file:
            file.write('{"tool": "other"}')
        self.assertEqual(run('packs', 'list', built)[2]['code'], 'no_description')

    def test_verify_refuses_other_packs_than_the_build_records(self):
        original, built = os.path.join(self.dir.name, 'original.obb'), os.path.join(self.dir.name, 'game.obb')
        for path, body in ((original, b'original'), (built, b'built')):
            with open(path, 'wb') as file:
                file.write(body)
        record = {'tool': cli.TOOL, 'input_sha256': hashlib.sha256(b'original').hexdigest(), 'output_sha256': hashlib.sha256(b'built').hexdigest(),
                  'packs': [{'id': 'example.sentinels', 'version': '1.0.0', 'sha256': 'a' * 64}]}
        with open(built + '.json', 'w') as file:
            json.dump(record, file)
        status, _, result = run('verify', original, built, '--work', self.dir.name)
        self.assertEqual((status, result['code']), (2, 'packs_mismatch'))
        self.assertIn('example.sentinels', result['message'])

    def test_bases_prints_the_allow_list_without_object_ids(self):
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            self.skipTest('the kit needs UnityPy (modkit/requirements.txt)')
        status, _, result = run('packs', 'bases')
        self.assertEqual(status, 0)
        self.assertEqual(result['bases']['henchman_1sh']['slot'], 'Normal')
        self.assertIn('Head', result['bases']['henchman_1sh']['bones'])
        self.assertNotIn('live', json.dumps(result))


LEVEL_PACKS = [os.path.join(os.path.dirname(HERE), 'gunkata', 'levels', *rel.split('/')) for rel in
               ('saga/packs/maintheme.legion', 'fates/packs/duelfates.automatons')]
STEAM = 'steam-windows-1.6.0.3'


def without_see_through(K):
    """The kit's build description with its see-through sources taken out (as Steam's was before 2026-12-02): a
    context manager."""
    doc = K.P.doc

    class Swap:
        def __enter__(self):
            K.P.doc = dict(doc, layouts={k: v for k, v in doc['layouts'].items() if k != 'see_through_materials'})

        def __exit__(self, *exc):
            K.P.doc = doc
    return Swap()


def bare_description(build):
    """`build` (a platforms.Build) with its see-through sources taken out: a description such as Steam's was before
    2026-12-02, for the stand-in path that stays as the fallback."""
    import platforms
    return platforms.Build(dict(build.doc, layouts={k: v for k, v in build.doc['layouts'].items() if k != 'see_through_materials'}))


@unittest.skipIf(PK is None, 'the pack reader needs numpy (modkit/requirements.txt)')
class SeeThroughWithoutSources(unittest.TestCase):
    """Reported from Steam (app 0.4.0, kit 0.10.0): "The patcher refused: PackError: the build steam-windows-1.6.0.3 has
    no see-through prop materials ...; the packs maintheme.legion ask for them". A build description without
    layouts.see_through_materials (Steam's then) makes each glass and additive material an opaque stand-in of the same
    name, a Flat clone in the material's colour, so the level's names resolve and the level installs. Since 2026-12-02
    Steam's description has the sources and the stand-ins are the fallback: for a description without them (here a
    synthetic one, `bare`) and for the option opaque_see_through (--opaque-see-through) on any build.
    The full build of both level packs on real game data is in test_cli.py (Quest data with the sources taken out,
    and a Steam folder when GUNKATA_STEAM_FOLDER names one)."""

    def setUp(self):
        self.K = cli.load_kit()
        import platforms
        self.steam, self.quest = platforms.load(STEAM), platforms.load('quest-1.6.0.2')
        self.bare = bare_description(self.steam)
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def level_packs(self):
        return cli.load_packs(LEVEL_PACKS)

    def test_both_level_packs_are_valid_on_every_platform(self):
        self.addCleanup(setattr, cli, 'PLATFORM', None)        # run() with --platform leaves it set in this process
        for path in LEVEL_PACKS:
            for platform in ((), ('--platform', STEAM)):
                with self.subTest(pack=os.path.basename(path), platform=platform):
                    status, _, result = run(*platform, 'packs', 'validate', path)
                    self.assertEqual((status, result['ok']), (0, True), result)
        self.assertIn('prop-materials/2', PK.FEATURES)

    STANDINS = ['(DoNotEdit)LiveMat_Glass_LaserWall', '(DoNotEdit)LiveMat_Additive_LaserGlow', '(DoNotEdit)LiveMat_Additive_BlastGlow',
                '(DoNotEdit)LiveMat_Additive_RingFire', '(DoNotEdit)LiveMat_Additive_CoreWhite']

    def test_both_real_descriptions_have_the_sources_and_a_bare_one_has_none(self):
        self.assertTrue(self.K.translucent_supported(self.steam))
        self.assertTrue(self.K.translucent_supported(self.quest))
        self.assertFalse(self.K.translucent_supported(self.bare))

    def test_the_two_level_packs_get_five_stand_ins_only_without_sources_or_with_the_option(self):
        packs = self.level_packs()
        self.assertEqual(self.K.standins(packs, self.bare), self.STANDINS)
        self.assertEqual(self.K.standins(packs, self.quest), [])
        self.assertEqual(self.K.standins(packs, self.steam), [], 'real see-through clones on Steam since 2026-12-02')
        for build in (self.quest, self.steam):
            self.assertEqual(self.K.standins(packs, build, opaque=True), self.STANDINS, '--opaque-see-through on %s' % build.id)
            self.assertEqual(self.K.standins(packs, build, opaque=False), [])
        names = [name for pack in packs for name in pack.provides['prop_materials']]
        self.assertTrue(set(self.STANDINS) <= set(names), 'a stand-in has the name the level uses')

    def test_the_option_holds_for_one_build_or_verify_only(self):
        import argparse
        K = self.K
        self.assertFalse(K.OPAQUE_SEE_THROUGH)
        with K.see_through_option(argparse.Namespace(opaque_see_through=True)):
            self.assertTrue(K.OPAQUE_SEE_THROUGH)
            self.assertFalse(K.translucent_supported())
            self.assertEqual(K.standins(self.level_packs()), self.STANDINS)
        self.assertFalse(K.OPAQUE_SEE_THROUGH, 'switched off again after the block')
        self.assertTrue(K.translucent_supported())
        with K.see_through_option(argparse.Namespace()):              # a caller that does not know the option: off
            self.assertTrue(K.translucent_supported())

    def test_the_option_is_recorded_and_changes_the_build_key(self):
        import argparse
        plain = cli._options(argparse.Namespace())
        opaque = cli._options(argparse.Namespace(opaque_see_through=True))
        self.assertNotIn('opaque_see_through', cli._recorded_options(plain), 'absent from the record of a default build')
        self.assertEqual(cli._recorded_options(opaque)['opaque_see_through'], True)
        self.assertNotEqual(cli.build_key('0' * 64, plain, []), cli.build_key('0' * 64, opaque, []))
        status, _, result = run('packs', 'key', '--opaque-see-through')
        self.assertEqual((status, result['options'].get('opaque_see_through')), (0, True), result)
        self.assertNotIn('opaque_see_through', run('packs', 'key')[2]['options'])
        K = self.K
        self.assertEqual(cli._standins(K, self.level_packs(), opaque), {'see_through_opaque': 5})
        self.assertEqual(cli._standins(K, self.level_packs(), plain), {})
        self.assertTrue(any('opaque_see_through' in line for line in cli.describe_build(K, opaque, [])[2]))

    def test_verify_takes_the_option_from_the_record_and_refuses_a_contradiction(self):
        import argparse
        self.assertEqual(cli._verify_options(argparse.Namespace(), {'options': {'opaque_see_through': True}}), {'opaque_see_through': True})
        self.assertEqual(cli._verify_options(argparse.Namespace(opaque_see_through=True), {'options': {'opaque_see_through': True}}),
                         {'opaque_see_through': True})
        self.assertEqual(cli._verify_options(argparse.Namespace(), {'options': {'gun_case': True}}), {'gun_case': True})
        with self.assertRaises(cli.Refusal) as caught:
            cli._verify_options(argparse.Namespace(opaque_see_through=True), {'options': {'gun_case': True}})
        self.assertEqual(caught.exception.code, 'options_mismatch')

    def test_the_stand_in_colour_is_the_material_colour_with_its_hue_kept(self):
        self.assertEqual(self.K.standin_colour((1.0, 0.1, 0.05)), (1.0, 0.1, 0.05))      # glass: the tint at full opacity
        self.assertEqual(self.K.standin_colour((0.7, 0.05, 0.02)), (0.7, 0.05, 0.02))    # additive: the light it adds
        self.assertEqual(self.K.standin_colour((2.0, 1.0, 0.5)), (1.0, 0.5, 0.25), 'scaled as a whole, never clipped towards white')

    def test_apply_makes_flat_clones_under_the_see_through_names_instead_of_refusing(self):
        manifest = {'format': 1, 'id': 'test.panes', 'name': 'Panes', 'version': '1.0.0', 'author': 'Someone', 'license': 'CC0-1.0',
                    'requires': {'game': '1.6.0.2', 'kit': '0.10.0', 'features': ['prop-materials/1', 'prop-materials/2']},
                    'provides': {'prop_materials': ['(DoNotEdit)LiveMat_Additive_Glow', '(DoNotEdit)LiveMat_Flat_Veil', '(DoNotEdit)LiveMat_Glass_Wall']},
                    'files': None,
                    'prop_materials': [{'kind': 'flat', 'name': 'Veil', 'colour': [0.46, 0.02, 0.03]},
                                       {'kind': 'glass', 'name': 'Wall', 'colour': [1.0, 0.1, 0.05], 'opacity': 0.5},
                                       {'kind': 'additive', 'name': 'Glow', 'colour': [0.7, 0.05, 0.02]}]}
        path = os.path.join(self.dir.name, 'panes')
        PK.write_pack(path, manifest, {})
        pack = PK.load(path, kit_version=cli.KIT_VERSION, game_version=cli.GAME_VERSION)
        import pw_packs
        K = self.K
        calls = []

        class File:
            objects = {1: None}

        bf = type('Bundle', (), {'files': {K.SA1: File(), K.RES: File()}})()

        def add_flat(bf_, colours=None, have=36, kind='Flat'):
            for name, rgb in colours:
                calls.append((kind, name, tuple(rgb), have))
                top = max(bf_.files[K.SA1].objects); bf_.files[K.SA1].objects.update({top + 1: None, top + 2: None})
        saved = K.add_flat_materials, K.add_paint_materials
        K.add_flat_materials = add_flat
        K.add_paint_materials = lambda *a, **k: self.fail('no paint in this pack')
        out = io.StringIO()
        try:
            with without_see_through(K), contextlib.redirect_stdout(out):
                self.assertFalse(K.translucent_supported())
                ledger = pw_packs.apply(bf, [pack])
        finally:
            K.add_flat_materials, K.add_paint_materials = saved
        self.assertEqual(calls, [('Flat', 'Veil', (0.46, 0.02, 0.03), None), ('Glass', 'Wall', (1.0, 0.1, 0.05), None),
                                 ('Additive', 'Glow', (0.7, 0.05, 0.02), None)])
        self.assertEqual([what for _, what, _, _ in ledger], ['prop materials Flat', 'prop materials Glass', 'prop materials Additive'])
        self.assertIn('2 see-through prop materials built OPAQUE on quest-1.6.0.2, which has no see-through materials', out.getvalue())
        self.assertTrue(K.translucent_supported(), 'the description is put back')
        # the same with the sources described and --opaque-see-through
        import argparse
        calls.clear(); out = io.StringIO()
        K.add_flat_materials = add_flat
        K.add_paint_materials = lambda *a, **k: self.fail('no paint in this pack')
        try:
            with K.see_through_option(argparse.Namespace(opaque_see_through=True)), contextlib.redirect_stdout(out):
                pw_packs.apply(bf, [pack])
        finally:
            K.add_flat_materials, K.add_paint_materials = saved
        self.assertEqual([c[:2] for c in calls], [('Flat', 'Veil'), ('Glass', 'Wall'), ('Additive', 'Glow')])
        self.assertIn('2 see-through prop materials built OPAQUE on quest-1.6.0.2, as --opaque-see-through asks', out.getvalue())
        self.assertTrue(K.translucent_supported())


if __name__ == '__main__':
    unittest.main()
