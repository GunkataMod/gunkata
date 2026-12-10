"""Preview frames: the mod kit's enemy models in the simulator, and the moments a pack chooses to show."""
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

QA = bool(find_spec("numpy") and find_spec("PIL"))
if QA:
    import numpy as np
    from PIL import Image
    from test_export import ogg_identification_fixture
    from tools import enemy_models, preview_scene, share_level
    from gunkata.chartkit import Chart
    from gunkata.export import build_scene

EXPECTED = {
    'Marines': {'Normal': 'marine', 'Tough': 'sergeant', 'ChuckNorris': 'warlord', 'FlyingBomb': 'skull',
                'Shield': 'shield', 'Mounted Enemy': 'assault', 'Normal Turret': 'tarantula',
                'Minigun Turret': 'bastion'},
    'Programs': {'Normal': 'program', 'Tough': 'ptough', 'ChuckNorris': 'pheavy', 'FlyingBomb': 'bit',
                 'Shield': 'pshield', 'Mounted Enemy': 'cycle', 'Normal Turret': 'pylon',
                 'Minigun Turret': 'spire'},
}


@unittest.skipUnless(QA, "Desktop QA dependencies are optional.")
class EnemyModelTests(unittest.TestCase):
    def test_each_enemy_type_of_each_kit_set_has_its_own_model(self):
        for enemy_set, kinds in EXPECTED.items():
            for kind, key in kinds.items():
                self.assertEqual(enemy_models.model_key(enemy_set, kind), key)
        keys = [key for kinds in EXPECTED.values() for key in kinds.values()]
        self.assertEqual(len(set(keys)), len(keys))

    def test_stock_sets_and_unknown_kinds_get_the_plain_figure(self):
        for enemy_set, kind in (('Fantasy', 'Normal'), ('Robots', 'Shield'), ('Marines', 'Boss'), ('', 'Tough')):
            self.assertEqual(enemy_models.model_key(enemy_set, kind), enemy_models.GENERIC)
        colours = {colour for _, colour, _ in enemy_models.enemy_model('Robots', 'Tough')}
        self.assertEqual(colours, {'Generic', 'glow'})

    def test_the_built_in_normal_set_draws_its_tiers_and_the_shield_plainly_different(self):
        # Genesis uses the game's built-in people: one-hit plain, two-hit bigger, four-hit biggest, a shield drawn.
        height = {kind: max(float(t[..., 1].max()) for t, _, _ in enemy_models.enemy_model('Normal', kind))
                  for kind in ('Normal', 'Tough', 'ChuckNorris')}
        self.assertLess(height['Normal'], height['Tough'])
        self.assertLess(height['Tough'], height['ChuckNorris'])
        shield = {colour for _, colour, _ in enemy_models.enemy_model('Normal', 'Shield')}
        self.assertIn('GlowWhite', shield)

    def test_every_model_builds_stands_on_the_ground_and_is_painted_as_its_set(self):
        for enemy_set, kinds in EXPECTED.items():
            paint = 'Blue' if enemy_set == 'Marines' else 'Black'
            for kind in kinds:
                parts = enemy_models.enemy_model(enemy_set, kind)
                points = np.concatenate([triangles.reshape(-1, 3) for triangles, _, _ in parts])
                self.assertTrue(np.isfinite(points).all(), kind)
                self.assertGreater(len(points), 100, kind)
                low, high = points[:, 1].min(), points[:, 1].max()
                flying = kind in ('FlyingBomb', 'Mounted Enemy') and enemy_set == 'Marines' or kind == 'FlyingBomb'
                self.assertTrue((low > .5) if flying else abs(low) < .02, (enemy_set, kind, low))
                self.assertTrue(.3 < high - low < 3.6, (enemy_set, kind, high - low))
                colours = {colour for _, colour, _ in parts}
                self.assertTrue(colours <= set(enemy_models.COLOURS) | {'glow'}, colours)
                if kind != 'FlyingBomb':
                    self.assertIn(paint, colours, (enemy_set, kind))
                for _, colour, lit in parts:
                    self.assertEqual(lit, colour in enemy_models.LIT)

    def test_the_tiers_read_apart(self):
        height = lambda kind: max(t[..., 1].max() for t, _, _ in enemy_models.enemy_model('Marines', kind))
        self.assertGreater(height('Tough'), height('Normal') + .3)      # the sergeant's banner
        colours = lambda s, kind: {colour for _, colour, _ in enemy_models.enemy_model(s, kind)}
        self.assertIn('Red', colours('Marines', 'Tough'))
        self.assertIn('GlowRed', colours('Programs', 'Tough'))
        self.assertIn('GlowWhite', colours('Programs', 'ChuckNorris'))
        self.assertEqual(enemy_models.colour_of('glow', (1, 2, 3)), (1, 2, 3))
        self.assertEqual(enemy_models.edge_light('Black', (0, 0, 0)), (255, 110, 30))

    def test_enemy_bodies_are_drawn_as_the_headset_tints_them(self):
        # A headset run: the game shows an enemy as a shimmering silhouette, and a paint only tints it.
        blue = enemy_models.COLOURS['Blue']
        tinted = enemy_models.shown('Blue', (1, 2, 3))
        self.assertEqual(tinted, enemy_models.headset_tint(blue))
        spread = lambda rgb: max(rgb) - min(rgb)
        self.assertLess(spread(tinted), spread(blue))                    # less saturated than the paint
        self.assertEqual(max(range(3), key=lambda i: tinted[i]), 2)      # still reads as blue
        self.assertGreater(tinted[0], blue[0])                           # pulled toward the violet shimmer
        # Two paints stay apart, but closer than they were: colour alone does not carry a tier.
        distance = lambda a, b: sum((x - y) ** 2 for x, y in zip(a, b)) ** .5
        red = enemy_models.COLOURS['Red']
        self.assertLess(distance(tinted, enemy_models.headset_tint(red)), distance(blue, red))
        self.assertGreater(distance(tinted, enemy_models.headset_tint(red)), 40)
        # Glow parts are not tinted: the level's glow colour and the kit's own lights stay as bright as they are.
        self.assertEqual(enemy_models.shown('glow', (1, 2, 3)), (1, 2, 3))
        self.assertEqual(enemy_models.shown('GlowOrange', (1, 2, 3)), enemy_models.COLOURS['GlowOrange'])
        # A body is shaded nearly flat.
        self.assertLess(enemy_models.body_shade(1) - enemy_models.body_shade(0), .25)
        self.assertEqual(enemy_models.body_shade(5), enemy_models.body_shade(1))
        self.assertIn('tinted silhouettes', enemy_models.CAPTION)


@unittest.skipUnless(QA, "Desktop QA dependencies are optional.")
class PreviewSceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        chart = Chart(120, 0.0, 40)
        chart.phrase(8, "n0 . . .")                     # one enemy at 4 s
        chart.phrase(40, "n-1&t0&s+ . n-1&n1 .")            # a crowd from 20 s
        chart.event(12, "FixtureCue")
        draft = chart.draft([("Steady", 0, 40)])
        cls.package = Path(cls.folder.name) / "level.zip"
        cls.package.write_bytes(build_scene(draft, title="Preview fixture", audio=ogg_identification_fixture(40)))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def scene(self, enemy_set='Marines', **options):
        scene = preview_scene.Scene(self.package, encounters=True, **options)
        scene.enemy_set = enemy_set
        return scene

    def on_stage(self, scene):
        return next(float(at) for at in np.arange(15, 25, .25) if len(list(scene.visible_targets(float(at)))) >= 3)

    def test_stand_ins_are_the_default_and_the_flag_draws_the_sets_models(self):
        plain = self.scene()
        self.assertFalse(plain.enemy_models)
        at = self.on_stage(plain)
        self.assertEqual({material for _, material, _ in plain.target_markers(at)}, {'target marker'})
        for enemy_set, paint in (('Marines', 'Blue'), ('Programs', 'Black'), ('Normal', 'Bone')):
            drawn = list(self.scene(enemy_set, enemy_models=True).target_markers(at))
            materials = {material for _, material, _ in drawn}
            self.assertTrue(all(material.startswith('enemy model|') for material in materials))
            self.assertIn(f'enemy model|{paint}|0', materials)
            self.assertEqual({label for _, _, label in drawn}, {target['enemyType'] for target, _, _ in plain.visible_targets(at)})

    def test_a_model_stands_where_the_stand_in_stood_and_faces_the_player(self):
        at = self.on_stage(self.scene())
        feet = [foot for _, foot, _ in self.scene().visible_targets(at)]
        scene = self.scene(enemy_models=True)
        target, foot, facing = next(iter(scene.visible_targets(at)))
        drawn = [t for t, _, label in scene.target_markers(at)][:len(enemy_models.enemy_model('Marines', target['enemyType']))]
        points = np.concatenate([t.reshape(-1, 3) for t in drawn])
        self.assertTrue(np.allclose(points[:, [0, 2]].mean(0), foot[[0, 2]], atol=.6))
        self.assertAlmostEqual(float(points[:, 1].min()), float(foot[1]), delta=.05)
        for _, _, turned in scene.visible_targets(at):               # charted facings: none has its back to the camera
            self.assertLess((turned @ np.array((0, 0, 1.0)))[2], 1e-6)
        self.assertEqual(len(feet), len(list(scene.visible_targets(at))))

    def test_the_frame_reports_enemy_pixels_either_way_and_the_cli_takes_the_flag(self):
        at = self.on_stage(self.scene())
        for options in ({}, {'enemy_models': True}):
            _, stats = preview_scene.render(self.scene(**options), at, (96, 54), eye_x=0, eye_y=1.65, speed=3.0, fov=72)
            self.assertGreater(stats['enemy_percent'], 0)
            for key in stats:
                self.assertIn(key, preview_scene.LEGEND)
        self.assertIn('--enemy-models', preview_scene.LEGEND)

    def test_without_the_kits_code_the_stand_ins_are_drawn(self):
        with mock.patch.object(enemy_models, 'unavailable', return_value='ModuleNotFoundError: pw_marine'), \
                mock.patch('sys.stderr'):
            scene = self.scene(enemy_models=True)
        self.assertFalse(scene.enemy_models)

    def test_the_densest_moment_is_the_crowd_not_the_lone_enemy(self):
        scene = self.scene()
        moments = preview_scene.crowd_moments(scene)
        self.assertTrue(moments)
        score, best = moments[0]
        self.assertGreaterEqual(len(list(scene.visible_targets(best))), 3)
        self.assertTrue(15 < best < 25, best)
        self.assertTrue(all(abs(a - b) >= 3 for _, a in moments for _, b in moments if a != b))
        self.assertGreater(score, max((s for s, at in moments if at < 10), default=0))

    def test_a_set_pieces_peak_is_while_its_prop_is_moving_in_view(self):
        scene = self.scene()
        fired = 6.0
        scene.events = {'FixtureCue': [fired]}
        box = np.asarray(scene._box((-2, 0, -2), (2, 4, 2)))
        node = preview_scene.Node('Lift', preview_scene.values('0,0,0,0,0,0,1,1,1,1'), ((box, 'LiveMat_Props'),), (),
                                  (('FixtureCue', 'TLift;0,0,0;0,3,0;2.0'),))
        centre = np.array((0.0, 0.0, 3 * fired + 14))
        scene.placements.append(('Lift', centre, preview_scene.matrix(centre, np.array((0, 0, 0, 1.0)), np.ones(3)),
                                 node, node.signals, [(-10 ** 9, 10 ** 9)]))
        self.assertEqual(preview_scene.script_span('W0.5;TLift;0,0,0;0,3,0;2.0'), 2.5)
        (score, peak), = preview_scene.set_piece_moments(scene)
        self.assertTrue(fired < peak <= fired + 2, (fired, peak))
        self.assertIn('Lift', scene.moving_props(peak))
        self.assertNotIn('Lift', scene.moving_props(fired - 1))
        _, stats = preview_scene.render(scene, peak, (96, 54), eye_x=0, eye_y=1.65, speed=3.0, fov=72)
        self.assertGreater(stats['set_piece_percent'], 1)
        moments = preview_scene.preview_moments(scene, 2, fov=72, size=(96, 54))
        self.assertEqual(moments, sorted(moments))
        self.assertTrue(any(abs(at - peak) < .01 for at in moments), moments)       # the set piece
        self.assertTrue(any(15 < at < 25 for at in moments), moments)               # and the crowd

    def test_frames_are_scored_for_what_they_show(self):
        base = {'approximate_camera_envelope_contacts': [], 'frame_geometry_percent': 80, 'close_percent': 0,
                'enemy_percent': 0, 'set_piece_percent': 0}
        appeal = lambda **changes: preview_scene.frame_appeal({**base, **changes})
        self.assertEqual(appeal(), 0)                                               # an empty lane
        self.assertGreater(appeal(enemy_percent=4), appeal(enemy_percent=1))
        self.assertGreater(appeal(enemy_percent=4, set_piece_percent=10), appeal(enemy_percent=4) + appeal(set_piece_percent=10))
        self.assertEqual(appeal(enemy_percent=4, approximate_camera_envelope_contacts=['Wall']), 0)
        self.assertLess(appeal(enemy_percent=4, close_percent=18), appeal(enemy_percent=4) / 2)
        self.assertLess(appeal(set_piece_percent=60), appeal(set_piece_percent=20))
        self.assertEqual(preview_scene._spaced([(3, 10.0), (5, 11.0), (2, 30.0), (0, 50.0)], 3, 5), [(5, 11.0), (2, 30.0)])

    def test_a_level_with_nothing_to_show_gets_evenly_spaced_frames(self):
        scene = self.scene()
        scene.beat_data, scene.events = [], {}
        self.assertEqual(preview_scene.preview_moments(scene, 3), [10.0, 20.0, 30.0])


@unittest.skipUnless(QA, "Desktop QA dependencies are optional.")
class PackPreviewTests(unittest.TestCase):
    package = None

    @classmethod
    def setUpClass(cls):
        PreviewSceneTests.setUpClass()
        cls.package = PreviewSceneTests.package
        cls.scratch = Path(PreviewSceneTests.folder.name)

    @classmethod
    def tearDownClass(cls):
        PreviewSceneTests.tearDownClass()

    def test_pack_frames_use_the_models_and_the_chosen_moments_unless_told_otherwise(self):
        folder = self.scratch / 'frames'
        folder.mkdir()
        with mock.patch.object(share_level, 'PREVIEW_SIZE', (96, 54)):
            names = share_level.preview_frames(self.package, folder, 40.0, count=2)
            self.assertEqual(names, ['preview-1.png', 'preview-2.png'])
            with Image.open(folder / 'preview-1.png') as picture:
                self.assertEqual(picture.size, (96, 54))
            models = np.asarray(Image.open(folder / 'preview-2.png').convert('RGB')).copy()
            share_level.preview_frames(self.package, folder, 40.0, count=2, enemy_models=False)
            stand_ins = np.asarray(Image.open(folder / 'preview-2.png').convert('RGB'))
            self.assertFalse(np.array_equal(models, stand_ins))
            amber = lambda picture: int(((abs(picture.astype(int) - (255, 166, 47)).sum(axis=2)) < 150).sum())
            self.assertGreater(amber(stand_ins), amber(models))
            self.assertEqual(share_level.preview_frames(self.package, folder, 40.0, times=[21.0]), ['preview-1.png'])
        self.assertTrue(share_level.pack.__kwdefaults__['preview_models'])

    def test_previews_can_be_rendered_again_without_touching_the_level(self):
        folder = self.scratch / 'preview-fixture'
        folder.mkdir()
        (folder / 'level.gunkata.zip').write_bytes(b'the shared level')
        for index in (1, 2, 3, 4):
            (folder / f'preview-{index}.png').write_bytes(b'old')
        manifest = {'format': share_level.FORMAT, 'title': 'Preview fixture', 'slug': 'preview-fixture',
                    'files': {'level': 'level.gunkata.zip', 'level_sha256': 'abc',
                              'previews': [f'preview-{index}.png' for index in (1, 2, 3, 4)]}}
        share_level.write_manifest(folder, manifest)
        with mock.patch.object(share_level, 'PREVIEW_SIZE', (96, 54)):
            names = share_level.repreview(self.package, folder, times=[21.0, 22.0])
            self.assertEqual(names, ['preview-1.png', 'preview-2.png'])
            self.assertEqual(sorted(path.name for path in folder.glob('preview-*.png')), names)
            after = json.loads((folder / 'manifest.json').read_text())
            self.assertEqual(after, {**manifest, 'files': {**manifest['files'], 'previews': names}})
            self.assertEqual((folder / 'level.gunkata.zip').read_bytes(), b'the shared level')
            self.assertEqual(share_level.main(['previews', str(self.package), str(folder), '--stand-ins']), 0)
            self.assertEqual(len(list(folder.glob('preview-*.png'))), 3)
            share_level.write_manifest(folder, {**manifest, 'title': 'Another level'})
            with self.assertRaises(share_level.ShareError) as refused:
                share_level.repreview(self.package, folder)
            self.assertEqual(refused.exception.code, 'wrong_level')


if __name__ == '__main__':
    unittest.main()
