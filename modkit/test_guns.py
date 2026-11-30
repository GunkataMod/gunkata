"""The kit's gun list: python3 -m unittest discover -s modkit -p 'test_*.py'

What holds without the game: the list is well formed, each gun's OBJ is the one its model code writes and fits the
hand and the barrel of the default pistol, the Magnum's shot is what the synthesiser gives every time and has the
levels the bank check asks for, each gun's icon is drawn in the stock icons' style, and the command line names the
builds. With GUNKATA_ORIGINAL_OBB set to the original 1.6.0.2 game file (and the Python that has UnityPy and numpy)
the default build (the gun case) is built to its recorded hash and verified, and the legacy pistol swap is built to
the hash of the build players installed before 0.9.0.
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gunkata_modkit as cli  # noqa: E402
from test_cli import run  # noqa: E402

KIT = os.path.join(HERE, 'kit')

try:
    import numpy as np
    import UnityPy  # noqa: F401
    KIT_RUNS = True
except ImportError:
    KIT_RUNS = False


def gun_module():
    return cli.load_kit().import_gun()


@unittest.skipUnless(KIT_RUNS, 'the kit needs numpy and UnityPy (modkit/requirements.txt)')
class GunList(unittest.TestCase):
    def test_the_list_is_the_boltgun_then_the_magnum_and_every_id_is_a_guns_own(self):
        G = gun_module()
        self.assertEqual([gun['name'] for gun in G.GUNS], ['Boltgun', 'Magnum'])
        self.assertEqual([gun['slot'] for gun in G.GUNS], [0, 1])
        for field in ('key', 'name', 'title', 'obj', 'mesh', 'player', 'display'):
            self.assertEqual(len({gun[field] for gun in G.GUNS}), len(G.GUNS), field)
        for field in ('state', 'state_id', 'root'):
            self.assertEqual(len({gun['sound'][field] for gun in G.GUNS}), len(G.GUNS), field)
        nodes = [set(range(G.node_base(gun), G.node_base(gun) + G.N_BRANCH - 1)) for gun in G.GUNS]
        media = [set(range(G.media_base(gun), G.media_base(gun) + G.N_MEDIA)) for gun in G.GUNS]
        self.assertFalse(nodes[0] & nodes[1] or media[0] & media[1], 'two guns share sound bank ids')
        # the first gun is the entry --gun-entry has always built: nothing about it may move
        first = G.GUNS[0]
        self.assertEqual((first['key'], first['mesh'], first['muzzle'], first['icon'], first['sound']['state'], first['sound']['root']),
                         ('gun_boltgun', 'Boltgun_geo', None, 'render', 'SFX_07', 469617510))
        self.assertEqual({gun['icon'] for gun in G.GUNS}, {'render'}, 'every kit gun has its own icon, none borrows a stock one')
        self.assertEqual((G.node_base(first), G.media_base(first)), (G.NEW_NODE_BASE, G.K.NEW_MEDIA_BASE))

    def test_a_wwise_state_id_is_the_hash_of_its_name(self):
        def fnv(text):
            value = 2166136261
            for byte in text.lower().encode():
                value = ((value * 16777619) & 0xFFFFFFFF) ^ byte
            return value
        for gun in gun_module().GUNS:
            self.assertEqual(fnv(gun['sound']['state']), gun['sound']['state_id'], gun['name'])

    def test_the_options_name_none_one_or_all(self):
        G = gun_module()
        self.assertEqual(G.guns_for(), [])
        self.assertEqual(G.guns_for(gun_entry=True), G.GUNS[:1])
        self.assertEqual(G.guns_for(gun_case=True), G.GUNS)
        with self.assertRaises(AssertionError):
            G.guns_for(True, True)

    def test_the_magnum_obj_is_what_its_model_code_writes(self):
        with tempfile.TemporaryDirectory() as scratch:
            out = os.path.join(scratch, 'magnum.obj')
            subprocess.run([sys.executable, '-B', os.path.join(KIT, 'magnum_export.py'), out], check=True, capture_output=True)
            with open(out, 'rb') as new, open(os.path.join(KIT, 'magnum.obj'), 'rb') as kept:
                self.assertEqual(new.read(), kept.read(), 'kit/magnum.obj is stale: run kit/magnum_export.py (every gun-case hash changes)')

    def test_the_boltgun_obj_is_what_its_model_code_writes(self):
        with tempfile.TemporaryDirectory() as scratch:
            out = os.path.join(scratch, 'boltgun_mk2.obj')
            subprocess.run([sys.executable, '-B', os.path.join(KIT, 'boltgun_export.py'), out], check=True, capture_output=True)
            with open(out, 'rb') as new, open(os.path.join(KIT, 'boltgun_mk2.obj'), 'rb') as kept:
                self.assertEqual(new.read(), kept.read(), 'kit/boltgun_mk2.obj is stale: run kit/boltgun_export.py (every gun-case hash changes)')

    def test_each_gun_fits_the_hand_and_fires_from_its_barrel(self):
        """In the default pistol's mesh space: the hand (the grip pivot) is inside the grip, the barrel is on the
        stock barrel axis, the gun is closed and wound outwards, and it stays clear of the HUD beside the gun."""
        G = gun_module()
        sys.path.insert(0, KIT)
        import pw_meshpatch as pm
        hand, axis = np.array([0.0, -0.021, -0.059]), 0.052
        for gun in G.GUNS:
            P, N, UV, I, groups = pm.read_obj(os.path.join(KIT, gun['obj']), flip=False)
            self.assertLessEqual(set(groups), {'body', 'magazine', 'lumen', 'slide', 'slide_dark'}, gun['name'])
            tris = P[I]
            volume = float((tris[:, 0] * np.cross(tris[:, 1], tris[:, 2])).sum() / 6)
            self.assertGreater(volume, 0, gun['name'] + ': faces wound inwards')
            self.assertLess(np.abs(P[:, 0]).max(), 0.022, gun['name'] + ': wider than the HUD beside the gun allows')
            near = P[np.abs(P[:, 1] - hand[1]) < 0.03]
            self.assertTrue(near[:, 2].min() < hand[2] < near[:, 2].max(), gun['name'] + ': the hand is not on the grip')
            self.assertLess(P[:, 2].min(), -0.09)
            self.assertGreater(P[:, 2].max(), 0.10)
            front = P[P[:, 2] > P[:, 2].max() - 0.004]
            self.assertLess(abs(front[:, 1].mean() - axis), 0.004, gun['name'] + ': the barrel end is off the barrel axis')
            if gun['muzzle']:
                self.assertEqual(gun['muzzle'][:2], (0.0, axis))
                self.assertLess(abs(gun['muzzle'][2] - P[:, 2].max()), 0.002, gun['name'] + ': the muzzle point is not at the barrel end')
        magnum = pm.read_obj(os.path.join(KIT, 'magnum.obj'), flip=False)[0]
        self.assertTrue(0.95 <= np.ptp(magnum[:, 2]) / 0.204 <= 1.10, 'the Magnum is about as long as the stock pistol')
        for gun in G.GUNS:
            self.assertLessEqual(len(pm.read_obj(os.path.join(KIT, gun['obj']), flip=False)[3]), 1400, gun['name'] + ': triangle budget')
        self.assertGreater(magnum[magnum[:, 1] > 0.02][:, 2].min(), -0.0995, 'the Magnum would cover the ammunition counter behind the slide')


@unittest.skipUnless(KIT_RUNS, 'the kit needs numpy and UnityPy (modkit/requirements.txt)')
class Icons(unittest.TestCase):
    def test_each_icon_is_a_white_side_on_silhouette_on_the_stock_dark_square(self):
        G = gun_module()
        for gun in G.GUNS:
            icon = G.render_icon(os.path.join(KIT, gun['obj']))
            self.assertEqual((icon.shape, icon.dtype.str), ((G.ICON_SIZE, G.ICON_SIZE, 4), '|u1'))
            self.assertTrue((icon[..., 3] == 255).all() and (icon[..., 0] == icon[..., 1]).all() and (icon[..., 1] == icon[..., 2]).all())
            grey = icon[..., 0].astype(int)
            self.assertEqual((grey.min(), grey.max()), (G.ICON_BG, G.ICON_FG))
            self.assertTrue((grey[0] == G.ICON_BG).all() and (grey[-1] == G.ICON_BG).all(), 'the gun stays inside the square')
            solid = np.nonzero(grey > 140)
            width, height = np.ptp(solid[1]) / G.ICON_SIZE, np.ptp(solid[0]) / G.ICON_SIZE
            self.assertTrue(0.55 < width <= G.ICON_SPAN + 0.01 and height <= G.ICON_TALL + 0.01, (gun['name'], width, height))
            barrel = solid[1].max(); self.assertGreater(barrel, G.ICON_SIZE / 2, 'the muzzle points right, as in the stock icons')
            self.assertTrue((G.render_icon(os.path.join(KIT, gun['obj'])) == icon).all(), 'the same OBJ gives the same pixels')


@unittest.skipUnless(KIT_RUNS, 'the kit needs numpy and UnityPy (modkit/requirements.txt)')
class GunSounds(unittest.TestCase):
    """The samples the gun-case guns bring (kit/gun_sounds.py): formats, no DC, silent ends, the same bytes each time."""
    LAYERS = (('trigger', 1), ('kick', 2), ('boom', 1), ('tail', 2))

    def test_every_shot_sample_has_its_length_no_dc_and_a_silent_end(self):
        G = gun_module(); S = G.S
        for name, synth, dur, peak in (('Boltgun', S.synth_boltgun, S.BOLTER_DUR, S.BOLTER_PEAK), ('Magnum', S.synth_magnum, S.MAGNUM_DUR, None)):
            for layer, channels in self.LAYERS:
                for variant in range(1 if layer == 'trigger' else 5):
                    x = synth(layer, variant, channels); y = x.astype(float) / 32767.0
                    self.assertEqual((x.dtype.str, x.shape), ('<i2', (int(48000 * dur[layer]), channels)), (name, layer))
                    if peak: self.assertAlmostEqual(np.abs(y).max(), peak[layer], places=3)
                    self.assertTrue(0.2 < np.abs(y).max() <= 1.0, (name, layer, variant))
                    self.assertLess(abs(y.mean()), 1e-3); self.assertFalse(x[-1].any()); self.assertLess(np.abs(y[-48:]).max(), 0.01)
                    self.assertLessEqual(S.DELAY[layer] + len(x) / 48000, S.MAX_SHOT, 'the shot has to be over')
            self.assertLess(np.argmax(np.abs(synth('boom', 0, 1).astype(float) / 32767).max(axis=1) > 0.3) / 48000, 0.012, name + ': a shot starts at once')

    def test_the_same_take_is_the_same_samples_and_two_takes_differ(self):
        S = gun_module().S
        for synth in (S.synth_boltgun, S.synth_magnum):
            self.assertTrue((synth('boom', 2, 1) == synth('boom', 2, 1)).all())
            self.assertFalse((synth('boom', 2, 1) == synth('boom', 3, 1)).all())

    def test_the_two_shots_are_about_as_loud_as_each_other(self):
        S = gun_module().S

        def level(synth):
            out = np.zeros(int(1.3 * 48000))
            for layer, channels in self.LAYERS:
                x = synth(layer, 0, channels).astype(float).mean(axis=1) / 32768.0; at = int(S.DELAY[layer] * 48000)
                out[at:at + len(x)] += x * 10 ** (S.GAIN_DB[layer] / 20)
            return 20 * np.log10(np.sqrt((out[:24000] ** 2).mean()))
        self.assertLess(abs(level(S.synth_magnum) - level(S.synth_boltgun)), 6.0, 'dB apart over the first half second')

    def test_a_reload_is_one_whole_sample_and_a_silent_second_one(self):
        S = gun_module().S
        for synth in (S.synth_magnum_reload, S.synth_boltgun_reload):
            for variant in range(5):
                x = synth('reload', variant, 2); y = x.astype(float) / 32767.0
                self.assertEqual((x.dtype.str, x.shape[1]), ('<i2', 2)); self.assertTrue(0.5 < len(x) / 48000 < 1.5)
                self.assertLess(abs(y.mean()), 1e-3); self.assertFalse(x[-1].any()); self.assertLess(np.abs(y[-48:]).max(), 0.01)
            for variant in range(6):
                self.assertFalse(synth('reload3d', variant, 1).any())

    def test_the_recordings_are_in_the_kit_and_named_as_sources(self):
        S = gun_module().S
        for name in S.SOUND_FILES:
            self.assertTrue(os.path.isfile(os.path.join(KIT, name)), name); self.assertIn(name, cli.KIT_SOURCES)
        self.assertIn('gun_sounds.py', cli.KIT_SOURCES); self.assertIn('boltgun_mk2.obj', cli.KIT_SOURCES)


@unittest.skipUnless(KIT_RUNS, 'the kit needs numpy and UnityPy (modkit/requirements.txt)')
class SoundSwitches(unittest.TestCase):
    """What holds without the game: the pistol's sound switches are pinned with their evidence, and the ids of a gun's
    own branches never meet another gun's or another slot's."""

    def test_the_pinned_switches_name_their_events_by_hash(self):
        G = gun_module()
        self.assertEqual([e['what'] for e in G.PISTOL_SOUND_SWITCHES], ['reload', 'melee hit', 'melee swing', 'weapon swap', 'deflection mod, hand impact'])
        for e in G.PISTOL_SOUND_SWITCHES + G.OTHER_SHOT_SWITCHES:
            self.assertEqual(G.fnv1(e['event']), e['event_id'], e['event'])
        self.assertEqual((G.fnv1('PlayerWeaponSoundSet'), G.fnv1('PlayerWeaponType'), G.fnv1('Pistol')),
                         (G.SWITCH_GROUP, G.WEAPON_TYPE_GROUP, G.WEAPON_TYPE_PISTOL))
        switches = {G.K.PISTOL_SWITCH} | {e['switch'] for e in G.PISTOL_SOUND_SWITCHES}
        switches |= {s for e in G.OTHER_SHOT_SWITCHES for s in e['switches']}
        self.assertEqual(len(switches), 1 + 5 + 6)
        self.assertEqual(G.SLOTS['reload']['switch'], 381371464)
        self.assertEqual([(layer, len(ids)) for layer, ids in G.SLOTS['reload']['layers']], [('reload', 5), ('reload3d', 6)])

    def test_own_branch_ids_are_each_guns_and_slots_own(self):
        G = gun_module(); nodes, media = [], []
        for gun in G.GUNS:
            for slot in G.SLOT_ORDER:
                n = G.N_BRANCH - 1 if slot == 'shot' else G.GUN_STRIDE      # a shot's root is the id the switch reserves
                nodes.append(set(range(G.node_base(gun, slot), G.node_base(gun, slot) + n)))
                media.append(set(range(G.media_base(gun, slot), G.media_base(gun, slot) + (G.N_MEDIA if slot == 'shot' else G.GUN_STRIDE))))
        for ids in (nodes, media):
            self.assertEqual(len(set().union(*ids)), sum(len(x) for x in ids), 'two branches share ids')
        self.assertLess(max(max(x) for x in media), 1 << 30)
        self.assertEqual([G.bkhd_padding(n) for n in (32, 43, 54, 4)], [0, 12, 8, 0])
        self.assertEqual([[s for s, _, _ in G.own_slots(g)] for g in G.GUNS], [['shot', 'reload']] * 2, 'both guns bring a shot and a reload')


class SoundBank(unittest.TestCase):
    """Needs the game's sound bank (read from GUNKATA_ORIGINAL_OBB): the kit guns' states of the switches a pistol
    reaches play what SFX_01 plays, and a gun may bring its own reload."""

    def setUp(self):
        original = os.environ.get('GUNKATA_ORIGINAL_OBB', '')
        if not os.path.isfile(original) or not KIT_RUNS:
            self.skipTest('set GUNKATA_ORIGINAL_OBB to the original game file (and use the Python with numpy and UnityPy)')
        import zipfile
        self.G = gun_module()
        with zipfile.ZipFile(original) as z: self.bank = z.read(self.G.K.BANK_NAME)

    def test_the_default_guns_hit_swing_and_swap_as_the_default_pistol_and_reload_as_themselves(self):
        G, K = self.G, self.G.K
        new = G.add_pistol_sound_sets(self.bank, G.GUNS); G.verify_pistol_sound_sets(self.bank, new, G.GUNS)
        A, B = K.bnk_parse(self.bank), K.bnk_parse(new)
        for e in G.PISTOL_SOUND_SWITCHES:
            before, after = dict(G._switch_parts(self.bank, A, e['switch'])['states']), dict(G._switch_parts(new, B, e['switch'])['states'])
            for gun in G.GUNS:
                own = {G.SLOTS[slot]['switch']: root for slot, root, _ in G.own_slots(gun)}      # the reload is the gun's own
                want = [own[e['switch']]] if e['switch'] in own else before[K.SFX01_STATE]
                self.assertEqual(after[gun['sound']['state_id']], want, (e['what'], gun['name']))
            self.assertEqual({s: v for s, v in after.items() if s not in {g['sound']['state_id'] for g in G.GUNS}},
                             {s: v for s, v in before.items() if s not in {g['sound']['state_id'] for g in G.GUNS}})
        cls = G.sound_set_switches(self.bank, A)
        self.assertEqual((len(cls['group']), len(cls['by_type']), len(cls['shots'])), (36, 24, 6))

    def test_a_gun_may_bring_its_own_reload(self):
        import copy
        G = self.G

        def placeholder(layer, variant, channels, sr=48000):      # a test signal, not a sound of any gun
            t = np.arange(int(sr * (0.2 + 0.01 * variant))) / sr
            y = np.sin(2 * np.pi * (300 + 50 * variant) * t) * np.sin(np.pi * t / t[-1]) ** 2
            y -= y.mean(); y *= np.sin(np.pi * t / t[-1]); y[-1] = 0
            return np.round(np.repeat(y[:, None], channels, 1) * 0.5 * 32767).astype('<i2')
        G.SYNTHS['test placeholder'] = (placeholder, None, None)
        try:
            for which in ([0, 1], [0]):
                guns = copy.deepcopy(G.GUNS)
                for i, gun in enumerate(guns):
                    gun['sound'].pop('own', None)
                    if i in which: gun['sound']['own'] = {'reload': {'synth': 'test placeholder'}}
                new = G.add_pistol_sound_sets(self.bank, guns); G.verify_pistol_sound_sets(self.bank, new, guns)
                B = G.K.bnk_parse(new); states = dict(G._switch_parts(new, B, G.SLOTS['reload']['switch'])['states'])
                for i, gun in enumerate(guns):
                    want = [G.node_base(gun, 'reload')] if i in which else [G.SLOTS['reload']['root']]
                    self.assertEqual(states[gun['sound']['state_id']], want)
                self.assertEqual(B['c'][b'DATA'][0] % 16, 0)
        finally:
            del G.SYNTHS['test placeholder']


class CommandLine(unittest.TestCase):
    @unittest.skipUnless(KIT_RUNS, 'the kit needs numpy and UnityPy (modkit/requirements.txt)')
    def test_guns_lists_the_guns_and_the_builds_that_have_them(self):
        status, _, result = run('guns')
        self.assertEqual((status, result['ok']), (0, True), result)
        self.assertEqual([gun['name'] for gun in result['guns']], ['Boltgun', 'Magnum'])
        self.assertEqual(result['builds'], {'default': ['Boltgun', 'Magnum'], '--legacy-pistol-swap': []})

    def test_the_gun_case_is_the_default_and_the_legacy_swap_is_a_build_of_its_own(self):
        keys = [run('packs', 'key', *flags)[2] for flags in ((), ('--gun-case',), ('--gun-entry',), ('--legacy-pistol-swap',))]
        self.assertEqual(len({key['build_key'] for key in keys}), 2, '--gun-case and --gun-entry are accepted and mean the default')
        self.assertEqual([key['options'] for key in keys], [{'gun_entry': False, 'gun_case': True}] * 3 + [{'gun_entry': False, 'legacy_pistol_swap': True}])
        for flag in ('--gun-entry', '--gun-case'):
            status, _, result = run('packs', 'key', '--legacy-pistol-swap', flag)
            self.assertEqual((status, result['code']), (2, 'bad_options'))

    def test_the_new_default_is_recorded_as_desktop_verified_and_every_older_build_as_older(self):
        known = cli.known_builds()
        reference = known['reference_builds']
        self.assertEqual((reference['default_status'], reference['legacy_pistol_swap']['default']),
                         ('desktop-verified', '57a87be070f978fc9ca98195facb741cca19a8d6eeee817b7c874f072e5bae9d'))
        entries = {entry['sha256']: entry for entry in known['files']}
        self.assertEqual((entries[reference['default']]['gun_layout'], entries[reference['default']]['kit_version']), ('gun-case', cli.KIT_VERSION))
        for entry in known['files']:
            if entry['kind'] == 'patched' and entry['sha256'] not in reference['by_packs'].values():
                self.assertTrue(cli.is_older(entry['kit_version'], entry['gun_layout']), entry['label'])
        self.assertIn('magnum.obj', cli.KIT_SOURCES)


class Builds(unittest.TestCase):
    """Needs the game: the default build (the gun case) and the legacy pistol swap have their recorded hashes."""

    def setUp(self):
        self.original = os.environ.get('GUNKATA_ORIGINAL_OBB', '')
        if not os.path.isfile(self.original):
            self.skipTest('set GUNKATA_ORIGINAL_OBB to the original game file to build')
        if not KIT_RUNS:
            self.skipTest('building needs numpy and UnityPy (modkit/requirements.txt)')

    def test_the_legacy_pistol_swap_is_the_build_players_installed_before_0_9(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get('GUNKATA_BUILD_SCRATCH') or None) as scratch:
            out = os.path.join(scratch, 'out', 'game.obb')
            status, _, result = run('build', self.original, out, '--work', os.path.join(scratch, 'work'), '--legacy-pistol-swap')
            self.assertEqual((status, result['ok']), (0, True), result)
            self.assertEqual(result['output_sha256'], cli.known_builds()['reference_builds']['legacy_pistol_swap']['default'])
            self.assertEqual((result['options'], result['names']['guns'], result['gun_layout']), ({'gun_entry': False, 'legacy_pistol_swap': True}, [], 'pistol-swap'))
            found = run('status', out)[2]
            self.assertEqual((found['kind'], found['gun_layout'], found['older']), ('patched', 'pistol-swap', True))

    def test_the_default_is_the_gun_case_with_its_recorded_hash_and_verifies(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get('GUNKATA_BUILD_SCRATCH') or None) as scratch:
            out, work = os.path.join(scratch, 'out', 'game.obb'), os.path.join(scratch, 'work')
            status, progress, result = run('build', self.original, out, '--work', work)
            self.assertEqual((status, result['ok']), (0, True), result)
            self.assertEqual(result['output_sha256'], cli.known_builds()['reference_builds']['default'])
            self.assertEqual((result['options'], result['names']['guns']), ({'gun_entry': False, 'gun_case': True}, ['Boltgun', 'Magnum']))
            self.assertEqual(result['features'], cli.known_builds()['kit_features'], 'the gun case adds nothing a level names')
            self.assertEqual(result['build_key'], run('packs', 'key')[2]['build_key'])
            found = run('status', out)[2]
            self.assertEqual((found['kind'], found['gun_layout'], found['older']), ('patched', 'gun-case', False))
            status, progress, result = run('verify', self.original, out, '--work', work)
            self.assertEqual((status, result['ok'], result['verified']), (0, True, True), result)
            said = '\n'.join(progress)
            for line in ('gun case: Boltgun, Magnum), byte for byte', 'deep check: the 6961 objects of the kit\'s own packs', '286 gun case',
                         'BulletSpawn and TrueMuzzle at the gun\'s muzzle', 'state SFX_08, Magnum', 'SFX_01 untouched',
                         'Texture2D', 'holds the render'):
                self.assertIn(line, said)
            self.assertNotIn("(742, 'Mesh')", said, 'the default pistol keeps its mesh')


if __name__ == '__main__':
    unittest.main()
