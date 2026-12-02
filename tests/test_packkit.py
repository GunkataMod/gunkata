"""A level's own enemies: building a pack from models, checking it, drawing it, and carrying it in a level."""
import sequence_fixture  # noqa: F401  synthetic enemy sequences
import skeleton_fixture  # synthetic skeletons: the tests need no game file
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from zipfile import ZipFile

from test_export import ogg_identification_fixture
from gunkata import packkit, scenes
from gunkata.export import build_scene
from gunkata.modelkit import Shape

ROOT = Path(__file__).resolve().parents[1]
TEST_PACK = ROOT / 'gunkata' / 'levels' / 'sentinels_test' / 'packs' / 'example.sentinel-squad'


def three_tiers(pack_id='tests.trio', set_name='Trio'):
    pack = packkit.EnemyPack(pack_id, set_name, author='Tester')
    group = pack.enemy_set(set_name)
    for name, colour in (('Slate', (.1, .16, .3)), ('Rust', (.55, .14, .04)), ('Ash', (.55, .55, .5))):
        group.body(name, colour)
    skeleton_fixture.figure(group.enemy('Normal', 'henchman_1sh'), 'Slate').cubes(20, (.08, .14))
    tough = skeleton_fixture.figure(group.enemy('Tough', 'henchman_2sh'), 'Rust', bulk=1.3)
    crest = Shape()
    crest.box(tuple(tough.joints['Head'] + (0, .34, 0)), (.05, .24, .3))
    tough.part('Head', 'Ash', crest).detach('Head', impulse=(0, 3, -1))
    heavy = skeleton_fixture.figure(group.enemy('Heavy', 'henchman_4sh', scale=1.1), 'Ash', bulk=1.7)
    for side, sign in (('Left', -1), ('Right', 1)):
        block = Shape()
        block.box(tuple(heavy.joints[side + 'Arm'] + (sign * .07, .06, 0)), (.34, .28, .36))
        heavy.part(side + 'Shoulder', 'Rust', block)
    heavy.detach('LeftShoulder', impulse=(-2, 2, 0)).detach('RightShoulder', impulse=(2, 2, 0)).mass_scale(1.5)
    return pack


class PackKitTests(unittest.TestCase):
    def setUp(self):
        self.scratch = Path(tempfile.mkdtemp(prefix='gunkata-packkit-test-'))
        self.addCleanup(shutil.rmtree, self.scratch, ignore_errors=True)

    def refused(self, build):
        with self.assertRaises(packkit.PackKitError) as caught:
            build()
        return str(caught.exception)

    def test_models_become_a_pack_the_kit_accepts(self):
        pack = three_tiers().write(self.scratch / 'trio')
        self.assertEqual((pack.id, pack.provides['enemy_sets']), ('tests.trio', ['Trio']))
        rows = {slot: (base, death) for _, slot, base, _, death in packkit.stats(pack)}
        self.assertEqual(rows, {'Normal': ('henchman_1sh', 'cubes'), 'Tough': ('henchman_2sh', 'detach'), 'Heavy': ('henchman_4sh', 'detach')})
        # Submesh 0 is the body paint and submesh 1 the level's glow, as the game swaps its shield materials in.
        for enemy in pack.sets[0]['enemies']:
            materials = [material for material, _ in enemy['mesh'].submeshes]
            self.assertEqual(materials[1], packkit.GLOW)
            self.assertEqual(pack.sets[0]['materials'][materials[0]]['kind'], 'enemy_body')
        self.assertEqual(packkit.readability(self.scratch / 'trio'), [])

    def test_the_same_models_give_the_same_bytes(self):
        first = three_tiers().write(self.scratch / 'a')
        second = three_tiers().write(self.scratch / 'b')
        self.assertEqual(first.sha256, second.sha256)
        for name in sorted(path.relative_to(self.scratch / 'a') for path in (self.scratch / 'a').rglob('*') if path.is_file()):
            self.assertEqual((self.scratch / 'a' / name).read_bytes(), (self.scratch / 'b' / name).read_bytes())

    def test_a_model_without_a_glow_element_is_refused_in_plain_words(self):
        pack = packkit.EnemyPack('tests.dull', 'Dull', author='Tester')
        group = pack.enemy_set('Dull')
        group.body('Paint', (.2, .2, .2))
        enemy = group.enemy('Normal', 'henchman_1sh')
        box = Shape()
        box.box(tuple(enemy.joints['Spine2']), (.4, .3, .25))
        enemy.part('Spine2', 'Paint', box)
        self.assertIn('no glow element', self.refused(lambda: pack.write(self.scratch / 'dull')))
        self.assertFalse((self.scratch / 'dull').exists())

    def test_mistakes_are_named_where_they_are_made(self):
        pack = packkit.EnemyPack('tests.wrong', 'Wrong', author='Tester')
        group = pack.enemy_set('Wrong')
        group.body('Paint', (.2, .2, .2))
        self.assertIn('fills the slot Tough', self.refused(lambda: group.enemy('Normal', 'henchman_2sh')))
        self.assertIn('no base', self.refused(lambda: group.enemy('Normal', 'dragon')))
        self.assertIn('outside', self.refused(lambda: group.enemy('Heavy', 'henchman_4sh', scale=3)))
        enemy = group.enemy('Normal', 'henchman_1sh')
        self.assertIn('not a bone', self.refused(lambda: enemy.part('Tail', 'Paint', Shape())))
        self.assertIn('no material', self.refused(lambda: enemy.part('Head', 'Chrome', Shape())))
        self.assertIn('three numbers from 0 to 1', self.refused(lambda: group.body('Hot', (255, 0, 0))))
        self.assertIn('cannot be an enemy set name', self.refused(lambda: pack.enemy_set('Marines')))
        self.assertIn('allows', self.refused(lambda: group.enemy('Tough', 'robot_2sh').gun(Shape(), muzzle=(0, 0, .3))))

    def test_a_model_over_the_triangle_limit_is_refused_with_the_limit(self):
        pack = packkit.EnemyPack('tests.dense', 'Dense', author='Tester')
        group = pack.enemy_set('Dense')
        group.body('Paint', (.2, .2, .2))
        enemy = skeleton_fixture.figure(group.enemy('Normal', 'henchman_1sh'), 'Paint')
        ball = Shape()
        ball.dome(tuple(enemy.joints['Spine2']), (.3, .3, .3), sides=48, bands=40)
        enemy.part('Spine2', 'Paint', ball)
        message = self.refused(lambda: pack.write(self.scratch / 'dense'))
        self.assertIn('3000', message)
        self.assertIn('fewer sides', message)

    def test_the_kit_reader_has_the_last_word(self):
        pack = packkit.EnemyPack('gunkata.mine', 'Mine', author='Tester')       # an id kept for the kit
        group = pack.enemy_set('Mine')
        group.body('Paint', (.2, .2, .2))
        skeleton_fixture.figure(group.enemy('Normal', 'henchman_1sh'), 'Paint')
        self.assertIn('reserved', self.refused(lambda: pack.write(self.scratch / 'mine')))
        self.assertFalse((self.scratch / 'mine').exists())

    def test_the_pack_of_the_test_level_is_valid_and_readable(self):
        pack = packkit.load_pack(TEST_PACK)
        self.assertEqual(pack.provides['enemy_sets'], ['Sentinels'])
        self.assertEqual({slot for _, slot, _, _, _ in packkit.stats(pack)}, {'Normal', 'Tough', 'Heavy'})
        self.assertEqual({death for _, _, _, _, death in packkit.stats(pack)}, {'cubes', 'detach'})
        self.assertEqual(packkit.readability(TEST_PACK), [])

    def test_tiers_that_look_alike_are_reported(self):
        pack = packkit.EnemyPack('tests.twins', 'Twins', author='Tester')
        group = pack.enemy_set('Twins')
        group.body('Paint', (.2, .2, .2))
        skeleton_fixture.figure(group.enemy('Normal', 'henchman_1sh'), 'Paint')
        skeleton_fixture.figure(group.enemy('Tough', 'henchman_2sh'), 'Paint')
        pack.write(self.scratch / 'twins')
        warnings = packkit.readability(self.scratch / 'twins')
        self.assertTrue(any('painted alike' in warning for warning in warnings), warnings)

    def test_a_preview_is_drawn_with_the_simulators_models(self):
        notes = packkit.preview(TEST_PACK, self.scratch / 'sheet.png')
        self.assertEqual(len(notes), 3)
        self.assertEqual((self.scratch / 'sheet.png').read_bytes()[:8], b'\x89PNG\r\n\x1a\n')
        models = packkit._enemy_models()
        # The sheet says it is a preview: three rows, then the line about the headset's tinted silhouettes.
        sheet, _ = models.pack_sheet(TEST_PACK, size=120)
        self.assertEqual(sheet.size, (360, 3 * 120 + 26))
        self.assertGreater(len(set(sheet.crop((0, 360, 360, 386)).getdata())), 1)
        self.assertEqual(models.CAPTION, 'Preview. In the headset enemies appear as tinted silhouettes.')
        # Bodies are drawn in the headset's tint, not the pack's paint; the pack's own glow is left alone.
        self.assertNotEqual(models.shown('Sentinels:Crimson', (0, 0, 0)), models.COLOURS['Sentinels:Crimson'])
        tough = models.enemy_model('Sentinels', 'Tough')
        self.assertIn('Sentinels:Crimson', {colour for _, colour, _ in tough})
        # A slot the pack leaves alone is the stock enemy, drawn as the plain figure.
        self.assertEqual(models.enemy_model('Sentinels', 'Shield'), models.build(models.GENERIC))

    def test_the_headset_sheet_shows_dim_bodies_bright_glows_and_forty_pixel_figures(self):
        import numpy as np
        pack = packkit.EnemyPack('tests.dim', 'Dimmed', author='Tester')
        group = pack.enemy_set('Dimmed')
        group.body('Pale', (.8, .8, .8))                     # a pale paint: the headset still shows it dim
        group.glow('Void', (0, 0, 0))                        # a black glow is drawn true black
        enemy = skeleton_fixture.figure(group.enemy('Normal', 'henchman_1sh'), 'Pale')
        vent = Shape()
        vent.box(tuple(enemy.joints['Spine2'] + (0, 0, .14)), (.2, .06, .02))
        enemy.part('Spine2', 'Void', vent)
        folder = self.scratch / 'dim'
        pack.write(folder)
        output = self.scratch / 'headset.png'
        notes = packkit.preview(folder, output, 200, headset=True, glow=(255, 255, 255), background=(100, 100, 100))
        self.assertEqual(notes, ['Dimmed / Normal'])
        self.assertEqual(output.read_bytes()[:8], b'\x89PNG\r\n\x1a\n')
        models = packkit._enemy_models()
        sheet, _ = models.headset_sheet(folder, size=200, glow=(255, 255, 255), background=(100, 100, 100))
        pixels = np.asarray(sheet).astype(int)
        near = pixels[20:200]
        figure = np.any(near != 100, axis=2)
        white = np.all(near == 255, axis=2)                   # the level's glow, exactly
        black = np.all(near == 0, axis=2)                     # the pack's black glow
        self.assertTrue(white.any() and black.any())
        body = figure & ~white & ~black
        self.assertGreater(body.sum(), 10 * white.sum())
        self.assertLess(near[body].sum(axis=1).max(), 3 * 255 * .6)    # bodies dim, glow brightest
        plain, _ = models.pack_sheet(folder, size=200, glow=(255, 255, 255))
        plain_body = np.asarray(plain).astype(int)[20:200, :200]
        self.assertGreater(np.percentile(plain_body[np.any(plain_body != (40, 42, 50), axis=2)].sum(axis=1), 50),
                           np.percentile(near[body].sum(axis=1), 50))
        # The far row: the figure at fighting distance, about 40 pixels tall.
        far = np.any(pixels[200:200 + models.FAR_HEIGHT + 24] != 100, axis=2)
        rows = np.nonzero(far.any(axis=1))[0]
        self.assertTrue(36 <= rows.max() - rows.min() + 1 <= 44, rows.max() - rows.min() + 1)
        self.assertIn('desk approximation', models.HEADSET_CAPTION)

    def test_the_plain_preview_is_unchanged_by_default(self):
        models = packkit._enemy_models()
        first, _ = models.pack_sheet(TEST_PACK, size=120)
        notes = packkit.preview(TEST_PACK, self.scratch / 'plain.png', 120)
        from PIL import Image
        with Image.open(self.scratch / 'plain.png') as again:
            self.assertEqual(list(first.convert('RGB').getdata()), list(again.convert('RGB').getdata()))
        self.assertEqual(len(notes), 3)

    def test_a_level_records_its_packs_and_builds_only_with_valid_ones(self):
        resolved = packkit.resolve(scenes.LEVEL_PACKS['sentinels_test'], 'Sentinels', key='sentinels_test')
        self.assertEqual([(entry['id'], entry['builtin']) for entry in resolved], [('example.sentinel-squad', False)])
        draft, stage, report = scenes.song_scene('sentinels_test', 40.0, modkit=True)
        self.assertIn('enemy packs: example.sentinel-squad 1.0.0', report)
        scene = build_scene(draft, title='T', artist='A', audio=ogg_identification_fixture(40.0), stage=stage)
        with ZipFile(BytesIO(scene)) as archive:
            self.assertEqual(json.loads(archive.read('level.pw'))['enemySet'], 'Sentinels')
            meta = json.loads(archive.read(packkit.META_NAME))
            self.assertFalse([name for name in archive.namelist() if name.endswith('.mesh') or 'pack.json' in name])
        self.assertEqual(meta['requires']['packs'], [{'id': 'example.sentinel-squad', 'version': '1.0.0',
                                                      'sha256': packkit.load_pack(TEST_PACK).sha256,
                                                      'name': 'Sentinel Squad', 'enemy_sets': ['Sentinels']}])
        # The stock-game build names no pack and carries no record.
        draft, stage, _ = scenes.song_scene('sentinels_test', 40.0, modkit=False)
        with ZipFile(BytesIO(build_scene(draft, title='T', artist='A', audio=ogg_identification_fixture(40.0), stage=stage))) as archive:
            self.assertNotIn(packkit.META_NAME, archive.namelist())
        # Its enemy kinds are the ones the pack fills.
        used = {target['enemyType'] for beat in draft['events'] for target in beat.get('targets', ())} if 'events' in draft else set()
        self.assertLessEqual(used, {'Normal', 'Tough', 'ChuckNorris'})

    def test_a_level_with_an_invalid_pack_does_not_build(self):
        broken = Path(shutil.copytree(TEST_PACK, self.scratch / 'broken'))
        mesh = next((broken / 'meshes').iterdir())
        mesh.write_bytes(mesh.read_bytes()[:-2] + b'\xff\xff')
        saved = scenes.LEVEL_PACKS['sentinels_test']
        scenes.LEVEL_PACKS['sentinels_test'] = (str(broken),)
        try:
            with self.assertRaises(ValueError) as caught:
                scenes.song_scene('sentinels_test', 40.0, modkit=True)
            self.assertIn('Enemy packs', str(caught.exception))
            self.assertIn('wrong_hash', str(caught.exception))
            scenes.LEVEL_PACKS['sentinels_test'] = ()                   # an enemy set nothing provides
            with self.assertRaises(ValueError) as caught:
                scenes.song_scene('sentinels_test', 40.0, modkit=True)
            self.assertIn('no pack provides the enemy set', str(caught.exception))
            scenes.LEVEL_PACKS['sentinels_test'] = (str(self.scratch / 'nowhere'),)
            with self.assertRaises(ValueError) as caught:
                scenes.song_scene('sentinels_test', 40.0, modkit=True)
            self.assertIn('pack build', str(caught.exception))
        finally:
            scenes.LEVEL_PACKS['sentinels_test'] = saved

    def test_the_kits_own_sets_are_recorded_the_same_way(self):
        resolved = packkit.resolve((), 'Marines')
        self.assertEqual([(entry['id'], entry['builtin']) for entry in resolved], [('gunkata.marines', True)])
        own = {entry['id']: entry for entry in packkit.builtin_packs()}
        self.assertEqual(packkit.meta(resolved)['requires']['packs'][0]['sha256'], own['gunkata.marines']['sha256'])
        self.assertEqual(packkit.resolve((), 'Normal'), [])
        # Two packs that provide one set cannot share a game: the level is refused, not one of them picked.
        skeleton_fixture.small_pack(self.scratch / 'other', 'tests.other', 'Sentinels')
        with self.assertRaises(packkit.PackKitError) as caught:
            packkit.resolve((str(TEST_PACK), str(self.scratch / 'other')), 'Sentinels')
        self.assertIn('one game build', str(caught.exception))

    def test_a_levels_own_packs_are_copied_beside_the_zip_and_the_kits_are_not(self):
        resolved = packkit.resolve((str(TEST_PACK), 'gunkata.programs'), 'Sentinels')
        beside = packkit.copy_beside(resolved, self.scratch / 'Level Name.zip')
        self.assertEqual(beside, self.scratch / 'Level Name.packs')
        self.assertEqual([entry.name for entry in beside.iterdir()], ['example.sentinel-squad'])
        self.assertEqual(packkit.load_pack(beside / 'example.sentinel-squad').sha256, packkit.load_pack(TEST_PACK).sha256)
        self.assertIsNone(packkit.copy_beside(packkit.resolve((), 'Programs'), self.scratch / 'Other.zip'))

    def test_the_levels_own_packs_carry_no_franchise_names(self):
        # The owner's rule: a pack's public names (id, set, description, file, prefab and detach names) stay generic;
        # the models may still be modelled after anything, and comments in the builders may say what.
        words = ('covenant', 'grunt', 'elite', 'brute', 'jackal', 'monitor', 'imperial', 'trooper', 'speeder', 'droid',
                 'destroyer', 'b1_', 'b2_', 'agent', 'cursed', 'davy', 'jones', 'dutchman', 'kraken', 'splicer', 'big daddy')
        packs = sorted((ROOT / 'gunkata' / 'levels').glob('*/packs/*/pack.json'))
        self.assertGreaterEqual(len(packs), 7)
        for path in packs:
            text = (path.parent.name + ' ' + path.read_text()).lower()
            text += ' '.join(entry.name.lower() for entry in path.parent.rglob('*'))
            for word in words:
                self.assertNotIn(word, text, f'{path.parent.name}: "{word}"')

    def test_the_scaffolded_enemies_build(self):
        from gunkata.levels.scaffold import scaffold_enemies

        (self.scratch / 'gunkata' / 'levels').mkdir(parents=True)
        module = scaffold_enemies('zz_pack_check', 'tests.zz', 'Zedders', author='Tester', root=self.scratch)
        spec = importlib.util.spec_from_file_location('gunkata.levels.zz_pack_check_enemies', module)
        made = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(made)
        pack = made.enemy_pack().write(self.scratch / 'zz')
        self.assertEqual(pack.provides['enemy_sets'], ['Zedders'])
        self.assertEqual(packkit.readability(self.scratch / 'zz'), [])
        with self.assertRaises(ValueError):
            scaffold_enemies('zz_pack_check', 'gunkata.mine', 'Zedders', root=self.scratch)


if __name__ == '__main__':
    unittest.main()
