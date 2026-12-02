"""The kit's gun list: python3 -m unittest discover -s modkit -p 'test_*.py'

What holds without the game: the list is well formed, each gun's OBJ is the one its model code writes and fits the
hand and the barrel of the default pistol, the Magnum's, the Blaster's, the Flintlock's and the Revolver's shots are what the synthesiser gives every time and have the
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
    def test_the_list_is_the_boltgun_the_magnum_the_blaster_the_laser_sword_the_flintlock_the_revolver_and_every_id_is_a_guns_own(self):
        G = gun_module()
        self.assertEqual([gun['name'] for gun in G.GUNS], ['Boltgun', 'Magnum', 'Blaster', 'Laser Sword', 'Flintlock', 'Revolver'])
        self.assertEqual([gun['slot'] for gun in G.GUNS], [0, 1, 2, 3, 4, 5])
        self.assertEqual([G.base_of(gun) for gun in G.GUNS], ['pistol', 'pistol', 'pistol', 'sword', 'pistol', 'pistol'])
        for field in ('key', 'name', 'title', 'obj', 'mesh', 'player', 'display'):
            self.assertEqual(len({gun[field] for gun in G.GUNS}), len(G.GUNS), field)
        for field in ('state', 'state_id'):
            self.assertEqual(len({gun['sound'][field] for gun in G.GUNS}), len(G.GUNS), field)
        own = G.sound_set_guns(G.GUNS); self.assertEqual([g['name'] for g in own], ['Boltgun', 'Magnum', 'Blaster', 'Flintlock', 'Revolver'])
        self.assertEqual(len({G.shot_root(gun) for gun in own}), len(own))
        nodes = [set(range(G.node_base(gun), G.node_base(gun) + G.N_BRANCH - 1)) | {G.shot_root(gun)} for gun in own]
        media = [set(range(G.media_base(gun), G.media_base(gun) + G.N_MEDIA)) for gun in own]
        for i in range(len(own)):
            for j in range(i):
                self.assertFalse(nodes[i] & nodes[j] or media[i] & media[j], 'two guns share sound bank ids')
        # the switch's parameter list reserves three node ids and no more (README, "Adding a gun"); a later gun's shot
        # root is the kit's own id, and the build adds the switch a parameter entry for it
        self.assertEqual([G.shot_root(gun) for gun in own], [469617510, 401190565, 558452882, G.SHOT_ROOT_BASE + 4, G.SHOT_ROOT_BASE + 5])
        self.assertEqual([gun['sound'].get('root') for gun in own], [469617510, 401190565, 558452882, None, None])
        self.assertEqual([gun['sound']['state'] for gun in G.GUNS], ['SFX_07', 'SFX_08', 'SFX_09', 'SFX_16', 'SFX_10', 'SFX_11'])
        self.assertTrue(all(gun['sound']['state'] in G.PISTOL_STATES for gun in own), 'a kit pistol defaults to a melee weapon\'s state')
        sword = G.GUNS[3]      # melee only, its own melee sound set on a state no stock weapon has
        self.assertEqual((sword['base'], sword['sound'].get('reuse'), sword['muzzle'], sword['icon']), ('sword', None, None, None))
        self.assertEqual(G.melee_sound_guns(G.GUNS), [sword]); self.assertEqual(G.MELEE_STATES, ('SFX_16',))
        self.assertEqual((sword['sound']['state'], sword['sound'].get('own_state')), ('SFX_16', True))
        self.assertEqual(set(sword['sound']['melee']), set(G.MELEE_ORDER))
        # the headset, 2026-12-01: the DeflectPivot mid-blade, scaled 2.3, deflects along the whole blade "perfectly"; a
        # blade collider stopped blade deflection and killed nothing (gone). The default takes the first.
        self.assertEqual((sword['deflect_at'], sword['deflect_scale'], sword['blade_colour']), (0.58, 2.3, 'blue'))
        # the headset, 2026-12-02: Gun.pivot mid-blade killed with the blade, the muzzle points mid-blade or at the tip
        # deflected best; the final sword has the pivot and the tip together (the combination not yet played)
        self.assertEqual((sword['pivot_at'], sword['muzzle_at']), (0.58, 1.0))
        self.assertGreater(sword['muzzle_at'], sword['pivot_at'], 'the muzzle ahead of the pivot along the blade, as on every stock gun')
        for field in ('deflection_active', 'blade_collider'):
            self.assertIsNone(sword.get(field), field)
        # the first gun is the entry --gun-entry has always built: nothing about it may move
        first = G.GUNS[0]
        self.assertEqual((first['key'], first['mesh'], first['muzzle'], first['icon'], first['sound']['state'], first['sound']['root']),
                         ('gun_boltgun', 'Boltgun_geo', None, 'render', 'SFX_07', 469617510))
        self.assertEqual({gun['icon'] for gun in G.GUNS if G.base_of(gun) == 'pistol'}, {'render'}, 'every kit pistol has its own icon, none borrows a stock one')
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

    def test_the_blaster_obj_is_what_its_model_code_writes(self):
        with tempfile.TemporaryDirectory() as scratch:
            out = os.path.join(scratch, 'blaster.obj')
            subprocess.run([sys.executable, '-B', os.path.join(KIT, 'blaster_export.py'), out], check=True, capture_output=True)
            with open(out, 'rb') as new, open(os.path.join(KIT, 'blaster.obj'), 'rb') as kept:
                self.assertEqual(new.read(), kept.read(), 'kit/blaster.obj is stale: run kit/blaster_export.py (every gun-case hash changes)')

    def test_the_boltgun_obj_is_what_its_model_code_writes(self):
        with tempfile.TemporaryDirectory() as scratch:
            out = os.path.join(scratch, 'boltgun_mk2.obj')
            subprocess.run([sys.executable, '-B', os.path.join(KIT, 'boltgun_export.py'), out], check=True, capture_output=True)
            with open(out, 'rb') as new, open(os.path.join(KIT, 'boltgun_mk2.obj'), 'rb') as kept:
                self.assertEqual(new.read(), kept.read(), 'kit/boltgun_mk2.obj is stale: run kit/boltgun_export.py (every gun-case hash changes)')

    def test_the_laser_sword_obj_is_what_its_model_code_writes(self):
        with tempfile.TemporaryDirectory() as scratch:
            out = os.path.join(scratch, 'lasersword.obj')
            subprocess.run([sys.executable, '-B', os.path.join(KIT, 'lasersword_export.py'), out], check=True, capture_output=True)
            with open(out, 'rb') as new, open(os.path.join(KIT, 'lasersword.obj'), 'rb') as kept:
                self.assertEqual(new.read(), kept.read(), 'kit/lasersword.obj is stale: run kit/lasersword_export.py (every gun-case hash changes)')

    def test_the_flintlock_and_revolver_objs_are_what_their_model_code_writes(self):
        for name in ('flintlock', 'revolver'):
            with tempfile.TemporaryDirectory() as scratch:
                out = os.path.join(scratch, name + '.obj')
                subprocess.run([sys.executable, '-B', os.path.join(KIT, name + '_export.py'), out], check=True, capture_output=True)
                with open(out, 'rb') as new, open(os.path.join(KIT, name + '.obj'), 'rb') as kept:
                    self.assertEqual(new.read(), kept.read(), 'kit/%s.obj is stale: run kit/%s_export.py (every gun-case hash changes)' % (name, name))

    def test_the_laser_sword_is_true_size_in_the_stock_swords_hand(self):
        """In the stock sword's mesh space (blade along +Y): a 0.275 m hilt round the stock sword's grip, a 0.88 m blade
        above it, closed and wound outwards, every group a submesh, the deflect point on the blade."""
        G = gun_module()
        sys.path.insert(0, KIT)
        import pw_meshpatch as pm
        sword = G.gun_named('Laser Sword')
        P, N, UV, I, groups = pm.read_obj(os.path.join(KIT, sword['obj']), flip=False)
        self.assertEqual(set(groups), set(G.SWORD_SUBMESHES))
        self.assertEqual(sorted(set(G.SWORD_SUBMESHES.values())), [0, 1, 2, 3])
        self.assertEqual(len(G.SWORD_MATERIALS), 3)
        for colour, (core, sleeve) in G.BLADE_COLOURS.items():          # a white-hot core, a saturated see-through sleeve
            self.assertTrue(min(core[:3]) >= 0.8 and core[3] == 1.0 and max(sleeve[:3]) == 1.0 and min(sleeve[:3]) <= 0.2 and sleeve[3] == 0.55, colour)
            mats = G.sword_material_list(dict(blade_colour=colour)); self.assertEqual([m[2] for m in mats], [core, sleeve, G.BUTTON_RGBA])
        tris = P[I]
        self.assertGreater(float((tris[:, 0] * np.cross(tris[:, 1], tris[:, 2])).sum() / 6), 0, 'faces wound inwards')
        G_ = np.array(groups)
        hilt = P[np.isin(G_, ['body', 'lumen', 'button'])]; blade = P[np.isin(G_, ['core', 'glow']) & (P[:, 1] > 0.12)]   # not the clamp's lit dots
        ring = hilt[hilt[:, 1] > -0.13]                                       # without the D-ring hanging below
        self.assertTrue(0.270 <= np.ptp(ring[:, 1]) <= 0.280, np.ptp(ring[:, 1]))
        self.assertTrue(0.85 <= blade[:, 1].max() - ring[:, 1].max() <= 0.90, 'blade length')
        self.assertLess(np.abs(blade[:, [0, 2]]).max(), 0.018, 'the blade is a slim beam')
        grip = P[(G_ == 'lumen') & (P[:, 1] < -0.015)]                       # the T-tracks round the lower third
        self.assertTrue(-0.12 < grip[:, 1].min() and grip[:, 1].max() < -0.015)
        top_of_hilt, tip = ring[:, 1].max(), blade[:, 1].max()
        for variant in [sword] + G.SABER_TEST_VARIANTS:
            for k in ('pivot_at', 'muzzle_at'):
                if variant.get(k) is not None: self.assertTrue(top_of_hilt < variant[k] <= tip, (variant['name'], k))
            if variant.get('deflect_at') is not None:
                self.assertTrue(blade[:, 1].min() < variant['deflect_at'] < blade[:, 1].max(), 'the moved deflect point is on the blade')
                # the stock inner catch radius, scaled with the pivot, reaches from the hilt's top to the tip
                r = 0.20 * variant['deflect_scale']
                self.assertTrue(variant['deflect_at'] - r <= top_of_hilt + 0.01 and variant['deflect_at'] + r >= tip - 0.01, variant['name'])
        self.assertLessEqual(len(I), 1400, 'triangle budget')

    def test_each_gun_fits_the_hand_and_fires_from_its_barrel(self):
        """In the default pistol's mesh space: the hand (the grip pivot) is inside the grip, the barrel is on the
        stock barrel axis, the gun is closed and wound outwards, and it stays clear of the HUD beside the gun."""
        G = gun_module()
        sys.path.insert(0, KIT)
        import pw_meshpatch as pm
        hand, axis = np.array([0.0, -0.021, -0.059]), 0.052
        pistols = [gun for gun in G.GUNS if G.base_of(gun) == 'pistol']
        for gun in pistols:
            P, N, UV, I, groups = pm.read_obj(os.path.join(KIT, gun['obj']), flip=False)
            self.assertLessEqual(set(groups), {'body', 'magazine', 'lumen', 'slide', 'slide_dark'} | {p['group'] for p in G.action_parts(gun)}, gun['name'])
            self.assertGreater(P[P[:, 1] > 0.02][:, 2].min(), -0.0995, gun['name'] + ': it would cover the ammunition counter behind the gun')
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
        # Triangle budget: 1400, our own choice, for the first two pistols. The Blaster may spend up to 4500 triangles
        # and 8500 vertices, the Flintlock and the Revolver up to the largest stock player gun's 6986 triangles and
        # 8963 vertices: the game's own player guns run from 3410 (the default pistol whose mesh slot the kit's guns
        # take) to that, so each stays within what the game already draws in the hand. The only hard limit is the
        # mesh's 16-bit index (65535 vertices).
        for gun in pistols:
            P_, _, _, I_, _ = pm.read_obj(os.path.join(KIT, gun['obj']), flip=False)
            limit = {'Blaster': (4500, 8500), 'Flintlock': (6986, 8963), 'Revolver': (6986, 8963)}.get(gun['name'], (1400, 65535))
            self.assertLessEqual(len(I_), limit[0], gun['name'] + ': triangle budget')
            self.assertLessEqual(len(P_), limit[1], gun['name'] + ': vertex budget')
        self.assertGreater(magnum[magnum[:, 1] > 0.02][:, 2].min(), -0.0995, 'the Magnum would cover the ammunition counter behind the slide')
        blaster, _, _, _, groups = pm.read_obj(os.path.join(KIT, 'blaster.obj'), flip=False)
        self.assertGreater(blaster[blaster[:, 1] > 0.02][:, 2].min(), -0.0995, 'the Blaster would cover the ammunition counter')
        self.assertNotIn('slide', groups, 'a blaster has no action: nothing of it rides on the slide bone')
        scope = blaster[blaster[:, 1] > 0.075]
        self.assertGreater(scope[:, 0].mean(), 0.004, 'the scope sits on the right (+x), as on the film prop')
        self.assertGreater(np.ptp(scope[:, 2]), 0.14, 'the scope runs most of the gun\'s length')

    def test_the_flintlock_is_a_sea_service_pistol_at_true_size_with_its_lock_on_the_right(self):
        G = gun_module(); sys.path.insert(0, KIT)
        import pw_meshpatch as pm
        P, N, UV, I, groups = pm.read_obj(os.path.join(KIT, 'flintlock.obj'), flip=False); g = np.array(groups)
        self.assertTrue(0.40 <= np.ptp(P[:, 2]) <= 0.415, 'a 16-inch pistol (406 mm)')
        self.assertEqual(set(groups), {'body', 'lumen', 'magazine', 'hammer', 'frizzen'})
        self.assertNotIn('slide', groups, 'the slide bone slides straight back: nothing of a flintlock rides on it')
        lock = P[P[:, 1] > 0.085]                                       # the cock's jaws and the frizzen's top
        self.assertGreater(lock[:, 0].min(), 0.008, 'the lock is on the right (+x)')
        rod = P[g == 'magazine']                                        # the ramrod, under the barrel
        self.assertTrue(rod[:, 1].max() < 0.034 and np.ptp(rod[:, 2]) > 0.2, 'the ramrod lies under the fore-end')
        self.assertLess(P[:, 1].min(), -0.055, 'the stock sweeps down into the butt')
        hook = P[(P[:, 0] < -0.0175) & (P[:, 2] > 0.1)]; self.assertGreater(len(hook), 0, 'the belt hook stands off the left flank')

    def test_the_revolver_is_a_top_break_service_revolver_at_true_size(self):
        G = gun_module(); sys.path.insert(0, KIT)
        import pw_meshpatch as pm
        P, N, UV, I, groups = pm.read_obj(os.path.join(KIT, 'revolver.obj'), flip=False); g = np.array(groups)
        self.assertTrue(0.275 <= np.ptp(P[:, 2]) <= 0.29, 'a six-inch Mark VI is 286 mm long')
        self.assertEqual(set(groups), {'body', 'lumen', 'rounds', 'hammer', 'cylinder'})
        self.assertNotIn('slide', groups, 'the slide bone slides straight back: nothing of a revolver rides on it')
        rounds = P[g == 'rounds']                                       # six cartridges round the cylinder's axis
        import revolver_export as R
        r = np.hypot(rounds[:, 0], rounds[:, 1] - R.CYL_Y)
        self.assertLess(r.max(), R.CYL_R, 'the cartridges are inside the cylinder')
        self.assertAlmostEqual(R.CYL_Y + R.CHAMBER_R, G.gun_named('Revolver')['muzzle'][1], places=6, msg='the top chamber is in line with the bore')
        self.assertEqual(len(I[np.array([groups[i[0]] for i in I]) == 'rounds']) % 6, 0)


def _rot_x(pts, piv, deg):
    a = np.radians(deg); y, z = pts[:, 1] - piv[1], pts[:, 2] - piv[2]; out = pts.copy()
    out[:, 1] = piv[1] + y * np.cos(a) - z * np.sin(a); out[:, 2] = piv[2] + y * np.sin(a) + z * np.cos(a); return out


def _inside(pts, poly):
    """points (z, y) in a polygon of (z, y), by ray casting"""
    poly = np.array(poly); x, y = pts[:, 0], pts[:, 1]; hit = np.zeros(len(pts), bool)
    for (x1, y1), (x2, y2) in zip(poly, np.roll(poly, -1, 0)):
        if y1 == y2: continue
        hit ^= ((y1 > y) != (y2 > y)) & (x < x1 + (y - y1) * (x2 - x1) / (y2 - y1))
    return hit


def _samples(tris, n=40):
    w = np.random.default_rng(0).dirichlet([1, 1, 1], size=n)
    return np.vstack([np.einsum('sk,tkd->tsd', w, tris).reshape(-1, 3), tris.reshape(-1, 3)])


@unittest.skipUnless(KIT_RUNS, 'the kit needs numpy and UnityPy (modkit/requirements.txt)')
class MovingParts(unittest.TestCase):
    """The Flintlock's cock and frizzen and the Revolver's hammer and cylinder: OBJ groups on bones the kit adds, moved
    by the game's stock hammer script and a stock secondary animation of the slide (pw_gun.py, ACTION)."""

    def test_each_part_is_its_models_group_with_the_pivot_and_turn_its_model_code_names(self):
        G = gun_module(); sys.path.insert(0, KIT)
        import flintlock_export as F, revolver_export as R
        flint, rev = G.gun_named('Flintlock'), G.gun_named('Revolver')
        want = {('Flintlock', 'hammer'): (F.COCK_PIVOT, 'x', F.COCK_FALL, 0.0), ('Flintlock', 'frizzen'): (F.FRIZZEN_PIVOT, 'x', F.FRIZZEN_OPEN, 0.0),
                ('Revolver', 'hammer'): (R.pivot(R.HAMMER_PIVOT_PX), 'x', 0.0, -R.HAMMER_COCK),
                ('Revolver', 'cylinder'): (R.cylinder_pivot(), 'z', 0.0, -R.CYL_TURN), ('Revolver', 'rounds'): (R.cylinder_pivot(), 'z', 0.0, -R.CYL_TURN)}
        for gun in (flint, rev):
            self.assertFalse(gun['action']['shells'], gun['name'] + ': a muzzle-loader and a revolver throw no casing')
            self.assertEqual([p['role'] for p in G.action_parts(gun)], ['hammer', 'secondary'] + (['secondary'] if gun is rev else []))
            for part in G.action_parts(gun):
                pivot, axis, rest, target = want[(gun['name'], part['group'])]
                np.testing.assert_allclose(part['pivot'], pivot, atol=1e-5, err_msg=gun['name'] + ' ' + part['group'])
                self.assertEqual((part['axis'], part['rest'], part['target']), (axis, rest, target), gun['name'] + ' ' + part['group'])
        self.assertEqual(G.bone_map(rev), G.BONE_MAP + ',hammer=4,cylinder=5,rounds=6')
        rounds = G.action_parts(rev)[2]
        self.assertEqual((rounds['parent'], rounds['axis'], rounds['rest'], rounds['target'], rounds['pivot']),
                         ('magazine',) + tuple(G.action_parts(rev)[1][k] for k in ('axis', 'rest', 'target', 'pivot')),
                         'the rounds turn with the cylinder, and drop with the magazine bone')
        self.assertEqual(G.bone_map(G.gun_named('Magnum')), G.BONE_MAP, 'a gun without moving parts keeps the default pistol\'s bones')
        self.assertTrue(all(not G.action_parts(g) for g in G.GUNS if g['name'] not in ('Flintlock', 'Revolver')))
        self.assertEqual(len({p['bone'] for g in G.GUNS for p in G.action_parts(g)}), 5)

    def test_a_quaternion_turns_as_unitys_angle_axis(self):
        G = gun_module()
        q = G.quat('x', 90.0); self.assertAlmostEqual(q['x'], 2 ** -.5); self.assertAlmostEqual(q['w'], 2 ** -.5)
        self.assertEqual((q['y'], q['z']), (0.0, 0.0))
        # the default pistol's trigger script turns its trigger +29.7 degrees about x: its bottom swings back (-z)
        self.assertAlmostEqual(G.quat('x', 29.7)['x'], 0.2563, places=3)

    def test_the_flint_clears_the_frizzen_and_the_pan_through_the_whole_turn(self):
        """Cock and frizzen turn together, from fired (rest) to full cock and closed (target): at no moment between
        does any point of the cock beside the lock (x where the frizzen and pan are) lie inside them."""
        G = gun_module(); sys.path.insert(0, KIT)
        import flintlock_export as F
        parts = {p['group']: p for p in G.action_parts(G.gun_named('Flintlock'))}
        cock = _samples(np.array(F.flintlock()['hammer'].triangles, 'f8').reshape(-1, 3, 3))
        cock = cock[(cock[:, 0] > .0095) & (cock[:, 0] < .0185)]
        pz, py = F.PAN_Z, F.PAN_Y
        face = [(pz - .0080, py + .0010), (pz - .0015, py + .0010), (pz + .0040, py + .0160), (pz + .0110, py + .0285), (pz + .0180, py + .0375),
                (pz + .0185, py + .0415), (pz + .0115, py + .0410), (pz + .0035, py + .0320), (pz - .0045, py + .0185)]
        cover = [(pz - .0080, py + .0010), (pz + .0085, py + .0010), (pz + .0085, py + .0034), (pz - .0080, py + .0034)]
        pan = [(pz - .0085, py - .0043), (pz + .0085, py - .0043), (pz + .0085, py + .0007), (pz - .0085, py + .0007)]

        def turned(poly, piv, deg):
            q = _rot_x(np.array([[0.0, y, z] for z, y in poly]), piv, deg); return q[:, [2, 1]]
        h, fz = parts['hammer'], parts['frizzen']
        for t in np.linspace(0, 1, 41):
            c = _rot_x(cock, h['pivot'], h['rest'] + (h['target'] - h['rest']) * t)[:, [2, 1]]
            a = fz['rest'] + (fz['target'] - fz['rest']) * t
            for poly in (turned(face, fz['pivot'], a), turned(cover, fz['pivot'], a), pan):
                self.assertFalse(_inside(c, poly).any(), 'the flint passes through the frizzen or the pan at %.0f%% of the turn' % (100 * t))
        self.assertGreaterEqual(h['rest'] - h['target'], 25, 'the cock visibly falls')

    def test_the_hammer_cocks_clear_of_the_frame_and_the_cylinder_turns_one_chamber(self):
        G = gun_module(); sys.path.insert(0, KIT)
        import revolver_export as R
        parts = {p['group']: p for p in G.action_parts(G.gun_named('Revolver'))}
        g = R.revolver(); h = parts['hammer']
        hammer = _samples(np.array(g['hammer'].triangles, 'f8').reshape(-1, 3, 3))
        above = hammer[:, 1] > h['pivot'][1]                            # the spur and the post: what shows over the frame
        frame = [R.px(*p) for p in ((345, 495), (380, 482), (420, 467), (470, 451), (520, 431), (560, 410), (598, 378), (618, 345), (624, 242),
                                    (690, 240), (692, 488), (930, 493), (985, 478), (1022, 488), (1030, 515), (1012, 548), (975, 566), (900, 570),
                                    (820, 580), (700, 598), (600, 605), (535, 615), (515, 560), (505, 505))]
        before = _inside(hammer[above][:, [2, 1]], frame)
        for t in np.linspace(0, 1, 21):
            q = _rot_x(hammer[above], h['pivot'], h['rest'] + (h['target'] - h['rest']) * t)[:, [2, 1]]
            self.assertFalse((_inside(q, frame) & ~before).any(), 'the hammer\'s spur goes into the frame at %.0f%% of its travel' % (100 * t))
        spur = hammer[np.argmin(hammer[:, 2])]; cocked = _rot_x(spur[None], h['pivot'], h['target'])[0]
        self.assertLess(cocked[2], spur[2], 'cocking takes the spur back')
        c = parts['cylinder']; self.assertEqual(abs(c['target'] - c['rest']), 60.0, 'a six-shot cylinder turns one chamber')
        self.assertAlmostEqual(c['pivot'][1], R.CYL_Y, places=5); self.assertEqual(c['pivot'][0], 0.0)


@unittest.skipUnless(KIT_RUNS, 'the kit needs numpy and UnityPy (modkit/requirements.txt)')
class Icons(unittest.TestCase):
    def test_each_icon_is_a_white_side_on_silhouette_on_the_stock_dark_square(self):
        G = gun_module()
        for gun in [g for g in G.GUNS if g['icon'] == 'render']:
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
        shots = [('Boltgun', S.synth_boltgun, S.BOLTER_DUR, S.BOLTER_PEAK), ('Magnum', S.synth_magnum, S.MAGNUM_DUR, None)]
        shots += [('Blaster ' + name, S.make_blaster_shot(name), S.blaster_dur(name), None) for name in S.BLASTER_SHOTS]
        shots += [(name, S.make_recorded_shot(name), S.RECORDED_DUR, None) for name in S.RECORDED_SHOTS]
        for name, synth, dur, peak in shots:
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
        for synth in (S.synth_boltgun, S.synth_magnum, S.synth_blaster, S.synth_flintlock, S.synth_revolver):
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
        for name in S.BLASTER_SHOTS:            # every Blaster candidate is levelled to the Magnum, the loudest accepted shot
            self.assertLess(abs(level(S.make_blaster_shot(name)) - level(S.synth_magnum)), 1.0, name)
        for name in S.RECORDED_SHOTS:           # and every Flintlock and Revolver candidate
            self.assertLess(abs(level(S.make_recorded_shot(name)) - level(S.synth_magnum)), 1.0, name)
        self.assertEqual((S.FLINTLOCK_SHOT, S.REVOLVER_SHOT), ('flintlock pan', 'revolver service'))
        self.assertEqual((S.FLINTLOCK_RELOAD, S.REVOLVER_RELOAD), ('flintlock ratchet', 'revolver break'))

    def test_the_blaster_shot_sweeps_down(self):
        """the cable's sweep: the high band peaks before the low band (high frequencies arrive first)."""
        S = gun_module().S
        low, high = S._blaster_parts(S.BLASTER_SHOT, 0, 0)
        f = np.fft.rfftfreq(len(high), 1 / 48000)
        def peak_time(lo, hi):
            x = np.fft.irfft(np.fft.rfft(low + high) * ((f >= lo) & (f < hi)), len(high))
            return np.argmax(np.abs(x)) / 48000
        self.assertLess(peak_time(4000, 8000), peak_time(1000, 2000))
        self.assertLess(peak_time(1000, 2000), peak_time(300, 600))

    def test_a_reload_is_one_whole_sample_and_a_silent_second_one(self):
        S = gun_module().S
        for synth in ((S.synth_magnum_reload, S.synth_boltgun_reload) + tuple(S.make_blaster_reload(name) for name in S.BLASTER_RELOADS)
                      + tuple(S.make_recorded_reload(name) for name in S.RECORDED_RELOADS)):
            for variant in range(5):
                x = synth('reload', variant, 2); y = x.astype(float) / 32767.0
                self.assertEqual((x.dtype.str, x.shape[1]), ('<i2', 2)); self.assertTrue(0.5 < len(x) / 48000 < 1.5)
                self.assertLess(abs(y.mean()), 1e-3); self.assertFalse(x[-1].any()); self.assertLess(np.abs(y[-48:]).max(), 0.01)
            for variant in range(6):
                self.assertFalse(synth('reload3d', variant, 1).any())

    def test_the_laser_swords_sounds_have_the_stock_formats_no_dc_and_silent_ends(self):
        """Every candidate of every Laser Sword event, at the channel counts and rates of the stock samples they stand in
        for; the same take twice is the same samples. NOT approved by ear: candidate A of each is wired in."""
        S = gun_module().S
        self.assertEqual((S.LASERSWORD_SWING, S.LASERSWORD_HIT, S.LASERSWORD_IGNITE, S.LASERSWORD_IMPACT), ('A', '2', 'A', 'A'))
        # stored lengths: each sample is stored lower by the game's pitch on its layer (LASERSWORD_GAME_CENTS), so longer
        cases = [('swing', S.LASERSWORD_SWINGS, [('blade', 1, 48000, (.8, 2.0)), ('heavy', 1, 48000, (.8, 2.4)), ('light', 1, 48000, (.8, 2.6)), ('medium', 1, 36000, (.8, 2.6))]),
                 ('hit', S.LASERSWORD_HITS, [('hit', 1, 48000, (.3, .7))]),
                 ('swap', S.LASERSWORD_IGNITES, [('ignite', 2, 48000, (.9, 2.0)), ('click', 1, 44100, (.5, 1.2))]),
                 ('impact', S.LASERSWORD_IMPACTS, [('impact', 1, 44100, (.2, .6))])]
        self.assertEqual([sorted(d) for d in (S.LASERSWORD_SWINGS, S.LASERSWORD_IGNITES, S.LASERSWORD_IMPACTS)], [['A', 'B', 'C']] * 3)
        self.assertEqual(sorted(S.LASERSWORD_HITS), ['1', '2', '3', '4'], 'four kinds of hit for the owner to choose from')
        self.assertEqual({k: len(v) for k, v in S.LASERSWORD_FITS.items()}, {'swing': 11, 'ignite': 1}, 'a fitted take for every swing sample')
        self.assertTrue(all(2 <= len(v) <= 3 for v in S.LASERSWORD_HIT_KINDS.values()) and len(S.LASERSWORD_PEWS) == 4)
        for name in S.LASERSWORD_HITS:              # a hit reads within a quarter second: short
            for v in range(3): self.assertLessEqual(len(S.lasersword_hit_take(name, v)) / 48000, .46)
        for name in S.LASERSWORD_IMPACTS:           # one clean deflection, under 0.4 s
            for v in range(4): self.assertLess(len(S.lasersword_impact_take(name, v)) / 48000, .4)
        for event, names, layers in cases:
            for name in names:
                synth = S.make_lasersword(event, name)
                for layer, ch, sr, (lo, hi) in layers:
                    x = synth(layer, 1, ch, sr); y = x.astype(float) / 32768.0
                    self.assertEqual((x.dtype.str, x.shape[1]), ('<i2', ch)); self.assertTrue(lo < len(x) / sr < hi, (event, name, layer, len(x) / sr))
                    self.assertLess(abs(y.mean()), 1e-3); self.assertFalse(x[-1].any()); self.assertLess(np.abs(y[-48:]).max(), 0.01)
                    self.assertTrue(0.2 < np.abs(y).max() <= 0.91, (event, name, layer))
                    self.assertTrue((synth(layer, 1, ch, sr) == x).all(), 'the same take is the same samples')
        for synth, layer in ((S.synth_lasersword_hit, 'hit'), (S.synth_lasersword_swing, 'blade'), (S.synth_lasersword_impact, 'impact')):
            x0, x1 = synth(layer, 0, 1), synth(layer, 1, 1)
            self.assertFalse(len(x0) == len(x1) and (x0 == x1).all(), 'two takes differ')

    def test_the_recordings_are_in_the_kit_and_named_as_sources(self):
        S = gun_module().S
        for name in S.SOUND_FILES:
            self.assertTrue(os.path.isfile(os.path.join(KIT, name)), name); self.assertIn(name, cli.KIT_SOURCES)
        self.assertIn('gun_sounds.py', cli.KIT_SOURCES); self.assertIn('boltgun_mk2.obj', cli.KIT_SOURCES); self.assertIn('blaster.obj', cli.KIT_SOURCES)
        for name in ('flintlock.obj', 'revolver.obj'): self.assertIn(name, cli.KIT_SOURCES)
        self.assertEqual(len(S.SOUND_FILES), 3 + 6 + 4)
        with open(os.path.join(KIT, 'gun_sounds.py')) as f: header = f.read().split('\"\"\"')[1]
        for name in S.SOUND_FILES: self.assertIn(name, header, 'every recording is named with its source in the header')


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
        for gun in G.sound_set_guns(G.GUNS):
            for slot in G.SLOT_ORDER:
                n = G.N_BRANCH - 1 if slot == 'shot' else G.GUN_STRIDE      # a shot's root is reserved or the kit's own
                nodes.append(set(range(G.node_base(gun, slot), G.node_base(gun, slot) + n)) | ({G.shot_root(gun)} if slot == 'shot' else set()))
                media.append(set(range(G.media_base(gun, slot), G.media_base(gun, slot) + (G.N_MEDIA if slot == 'shot' else G.GUN_STRIDE))))
        for ids in (nodes, media):
            self.assertEqual(len(set().union(*ids)), sum(len(x) for x in ids), 'two branches share ids')
        self.assertLess(max(max(x) for x in media), 1 << 30)
        self.assertEqual([G.bkhd_padding(n) for n in (32, 43, 54, 4)], [0, 12, 8, 0])
        self.assertEqual([[s for s, _, _ in G.own_slots(g)] for g in G.sound_set_guns(G.GUNS)], [['shot', 'reload']] * 5, 'every gun with a sound set brings a shot and a reload')

    def test_the_melee_switches_are_pinned_and_a_melee_sets_ids_meet_no_pistols(self):
        G = gun_module()
        self.assertEqual(G.MELEE_ORDER, ('swing', 'hit', 'swap', 'impact'))
        for slot in G.MELEE_ORDER:
            e = G.MELEE_SLOTS[slot]; self.assertEqual(G.fnv1(e['event']), e['event_id'], e['event'])
        self.assertEqual(G.WEAPON_TYPE_MELEE, G.fnv1('Melee'))
        self.assertEqual([[len(ids) for _, ids in G.MELEE_SLOTS[s]['layers']] for s in G.MELEE_ORDER], [[5, 6, 6, 6], [3], [1, 1], [4]])
        self.assertEqual([G.MELEE_SLOTS[s]['template_state'] for s in G.MELEE_ORDER], ['SFX_15', 'SFX_15', 'SFX_15', 'SFX_01'])
        self.assertEqual({e['switch'] for e in G.MELEE_SLOTS.values()} & ({G.K.PISTOL_SWITCH} | {e['switch'] for e in G.PISTOL_SOUND_SWITCHES}), set())
        pistol_nodes, pistol_media = set(), set()
        for slot_k in range(64):                                  # every slot a pistol could have
            gun = dict(slot=slot_k, sound={})
            pistol_nodes |= set(range(G.node_base(gun), G.node_base(gun) + G.N_BRANCH - 1)) | {G.SHOT_ROOT_BASE + slot_k}
            pistol_nodes |= set(range(G.node_base(gun, 'reload'), G.node_base(gun, 'reload') + G.GUN_STRIDE))
            pistol_media |= set(range(G.media_base(gun), G.media_base(gun) + G.N_MEDIA)) | set(range(G.media_base(gun, 'reload'), G.media_base(gun, 'reload') + G.GUN_STRIDE))
        for gun in G.ALL_GUNS:
            for slot in G.MELEE_ORDER:
                nodes = set(range(G.melee_node_base(gun, slot), G.melee_node_base(gun, slot) + G.GUN_STRIDE))
                media = set(range(G.melee_media_base(gun, slot), G.melee_media_base(gun, slot) + G.GUN_STRIDE))
                self.assertFalse(nodes & pistol_nodes or media & pistol_media, (gun['name'], slot))
                self.assertLess(max(media), 1 << 30)

    def test_eight_kit_pistols_can_each_have_their_own_shot_and_reload(self):
        """SFX_07 .. SFX_14: the states a kit pistol may take. For eight guns on them (slots 0..7) every branch id, root and
        media id is that gun's own, and the kit's own shot roots lie past every slot's range."""
        G = gun_module()
        self.assertEqual(G.PISTOL_STATES, tuple('SFX_%02d' % i for i in range(7, 15)))
        guns = [dict(slot=k, sound=dict(state=st, state_id=G.fnv1(st), synth='blaster', own={'reload': {'synth': 'blaster reload'}}))
                for k, st in enumerate(G.PISTOL_STATES)]
        for k in range(3): guns[k]['sound']['root'] = G.GUNS[k]['sound']['root']
        ids = []
        for gun in guns:
            ids.append(set(range(G.node_base(gun), G.node_base(gun) + G.N_BRANCH - 1)) | {G.shot_root(gun)})
            ids.append(set(range(G.node_base(gun, 'reload'), G.node_base(gun, 'reload') + G.GUN_STRIDE)))
        self.assertEqual(len(set().union(*ids)), sum(len(x) for x in ids))
        ranges = set().union(*ids) - {G.shot_root(g) for g in guns}
        self.assertLess(max(ranges), G.SHOT_ROOT_BASE, 'the kit\'s own shot roots lie past every branch range')
        self.assertLess(max(G.shot_root(g) for g in guns), G.SHOT_ROOT_BASE + G.GUN_STRIDE)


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
        self.assertEqual(new, G.add_pistol_sound_sets(self.bank, G.sound_set_guns(G.GUNS)), 'the Laser Sword changes nothing of the pistol sets')
        A, B = K.bnk_parse(self.bank), K.bnk_parse(new)
        own_guns = G.sound_set_guns(G.GUNS)
        for e in G.PISTOL_SOUND_SWITCHES:
            before, after = dict(G._switch_parts(self.bank, A, e['switch'])['states']), dict(G._switch_parts(new, B, e['switch'])['states'])
            for gun in own_guns:
                own = {G.SLOTS[slot]['switch']: root for slot, root, _ in G.own_slots(gun)}      # the reload is the gun's own
                want = [own[e['switch']]] if e['switch'] in own else before[K.SFX01_STATE]
                self.assertEqual(after[gun['sound']['state_id']], want, (e['what'], gun['name']))
            self.assertEqual({s: v for s, v in after.items() if s not in {g['sound']['state_id'] for g in own_guns}},
                             {s: v for s, v in before.items() if s not in {g['sound']['state_id'] for g in own_guns}})
        cls = G.sound_set_switches(self.bank, A)
        self.assertEqual((len(cls['group']), len(cls['by_type']), len(cls['shots'])), (36, 24, 6))

    def test_eight_kit_pistols_each_get_their_own_shot_and_every_other_switch_stays_byte_identical(self):
        """The shot switch reserves three node ids; for a gun past them the build adds a parameter entry like SFX_01's
        node's. Eight pistols on SFX_07 .. SFX_14 (the kit's five and three more), each with its own shot and reload:
        the bank verifies (every stock item but the six pistol switches byte-identical, the 30 other switches
        untouched), and the shot switch has exactly the stock parameter entries followed by one SFX_01-like entry per
        unreserved root."""
        import copy
        G, K = self.G, self.G.K
        guns = [g for g in G.GUNS]
        for k, st in enumerate(G.PISTOL_STATES[5:]):
            g = copy.deepcopy(G.gun_named('Blaster')); g.update(slot=len(guns), key='test_%d' % k, name='Test %d' % k)
            g['sound'] = dict(state=st, state_id=G.fnv1(st), synth='blaster', own={'reload': {'synth': 'blaster reload'}})
            guns.append(g)
        own = G.sound_set_guns(guns); self.assertEqual(len(own), 8)
        new = G.add_pistol_sound_sets(self.bank, guns); G.verify_pistol_sound_sets(self.bank, new, guns)
        A, B = K.bnk_parse(self.bank), K.bnk_parse(new)
        sa, sb = G._switch_parts(self.bank, A, K.PISTOL_SWITCH), G._switch_parts(new, B, K.PISTOL_SWITCH)
        extra = [G.shot_root(g) for g in own if G.shot_root(g) not in sa['params']]
        self.assertEqual(len(extra), 5); self.assertEqual(sb['params'], sa['params'] + extra)
        self.assertEqual(len(sb['kids']), 6 + 8)
        for g in own: self.assertEqual(dict(sb['states'])[g['sound']['state_id']], [G.shot_root(g)])
        cls = G.sound_set_switches(self.bank, A); item = lambda x, P_, k: x[P_['items'][k][1] - 9:P_['items'][k][1] + P_['items'][k][2]]
        for sid in cls['other']:
            self.assertEqual(item(self.bank, A, (K.SWITCH, sid)), item(new, B, (K.SWITCH, sid)), sid)
        with self.assertRaises(AssertionError):                   # a pistol may not take a stock pistol's state
            bad = copy.deepcopy(G.gun_named('Flintlock')); bad['sound'].update(state='SFX_02', state_id=G.fnv1('SFX_02'))
            G.add_pistol_sound_sets(self.bank, [bad])

    def test_the_laser_sword_brings_its_own_melee_set_and_nothing_else_moves(self):
        """The default guns: the pistol sets, then the Laser Sword's own set on SFX_16 in the four melee switches; every
        other item of the bank as the pistol step leaves it, and a variant of the sword brings nothing more."""
        import copy
        G, K = self.G, self.G.K
        new = G.add_sound_sets(self.bank, G.GUNS); G.verify_sound_sets(self.bank, new, G.GUNS)
        self.assertEqual(new, G.add_sound_sets(self.bank, G.ALL_GUNS), 'a test variant brings no set of its own')
        mid = G.add_pistol_sound_sets(self.bank, G.GUNS); A, B = K.bnk_parse(mid), K.bnk_parse(new)
        sword = G.gun_named('Laser Sword'); item = lambda x, P_, k: x[P_['items'][k][1] - 9:P_['items'][k][1] + P_['items'][k][2]]
        for slot in G.MELEE_ORDER:
            e = G.MELEE_SLOTS[slot]; before, after = G._switch_parts(mid, A, e['switch']), G._switch_parts(new, B, e['switch'])
            self.assertEqual(dict(before['states'])[sword['sound']['state_id']], [])
            self.assertEqual(dict(after['states'])[sword['sound']['state_id']], [G.melee_node_base(sword, slot)])
            self.assertEqual(after['params'], before['params'] + [G.melee_node_base(sword, slot)])
        melee = {e['switch'] for e in G.MELEE_SLOTS.values()}
        self.assertEqual([k for k in A['order'] if item(mid, A, k) != item(new, B, k)], [(K.SWITCH, x) for x in sorted(melee, key=lambda x: A['order'].index((K.SWITCH, x)))])
        self.assertEqual(B['c'][b'DATA'][0] % 16, 0)
        with self.assertRaises(AssertionError):                   # a melee weapon may not take a stock melee weapon's state
            bad = copy.deepcopy(sword); bad['sound'].update(state='SFX_15', state_id=G.fnv1('SFX_15'))
            G.add_melee_sound_sets(self.bank, [bad])

    def test_the_laser_swords_samples_are_stored_lower_by_the_pitch_the_game_plays_them_at(self):
        """The template containers pitch their layers (the swing's blade +230 cents, its speed layers +480 / +680 with a
        random range, the hit +480, the swap's click -830, the impact +460): gun_sounds stores every sample that much
        lower, so this table has to be the bank's."""
        G = self.G; bk = G.K.bnk_parse(self.bank)
        for slot in G.MELEE_ORDER:
            for layer, (cents, rnd, db) in G.melee_layer_pitch(self.bank, bk, slot).items():
                self.assertEqual((G.S.LASERSWORD_GAME_CENTS[layer], G.S.LASERSWORD_GAME_DB[layer]), (cents, db), (slot, layer))
        self.assertEqual(G.melee_layer_pitch(self.bank, bk, 'swing')['heavy'][1], (-100.0, 100.0), 'the stock random pitch stays')
        self.assertEqual(G.S.LASERSWORD_STORE_DB, {'heavy': -9.0}, 'the heavy layer plays 9 dB above the others')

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
                guns = copy.deepcopy(G.sound_set_guns(G.GUNS))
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


@unittest.skipUnless(KIT_RUNS, 'the kit needs numpy and UnityPy (modkit/requirements.txt)')
class SaberTestVariants(unittest.TestCase):
    """A headset test aid, never by default: the three Laser Swords played on 2026-12-02, beside the final one."""

    def test_each_variant_is_the_laser_sword_with_its_experiment(self):
        G = gun_module(); sword = G.gun_named('Laser Sword')
        piv, mid, tip = G.SABER_TEST_VARIANTS
        self.assertEqual([g['name'] for g in G.SABER_TEST_VARIANTS], ['Laser Sword (pivot fwd)', 'Laser Sword (muzzle mid)', 'Laser Sword (muzzle tip)'])
        # each the Laser Sword of 2026-12-01 (its deflect configuration too) with one change, as played on 2026-12-02;
        # the final Laser Sword is the first and the third together, so the first alone is its fallback
        self.assertEqual([(g.get('pivot_at'), g.get('muzzle_at')) for g in (piv, mid, tip)], [(0.58, None), (None, 0.58), (None, 1.0)])
        self.assertEqual((sword['pivot_at'], sword['muzzle_at']), (piv['pivot_at'], tip['muzzle_at']))
        self.assertNotIn('blue', [g['blade_colour'] for g in G.SABER_TEST_VARIANTS])
        for g in G.SABER_TEST_VARIANTS:
            self.assertEqual((g['deflect_at'], g['deflect_scale'], g.get('blade_collider')), (0.58, 2.3, None))
        # four swords, four blade colours, so they tell apart in the case
        self.assertEqual([g['blade_colour'] for g in [sword] + G.SABER_TEST_VARIANTS], ['blue', 'red', 'green', 'yellow'])
        same = ('base', 'obj', 'muzzle', 'icon')
        for variant in G.SABER_TEST_VARIANTS:
            self.assertEqual({k: variant[k] for k in same}, {k: sword[k] for k in same})
            self.assertEqual((variant['sound']['state'], variant['sound'].get('reuse'), variant.get('deflection_active')), ('SFX_16', True, None),
                             'a variant plays the Laser Sword\'s set and brings none')
        self.assertEqual(G.ALL_GUNS, G.GUNS + G.SABER_TEST_VARIANTS)
        for field in ('key', 'name', 'title', 'mesh', 'player', 'display', 'slot'):
            self.assertEqual(len({g[field] for g in G.ALL_GUNS}), len(G.ALL_GUNS), field)
        self.assertEqual(G.sound_set_guns(G.ALL_GUNS), G.sound_set_guns(G.GUNS))
        self.assertEqual(G.melee_sound_guns(G.ALL_GUNS), G.melee_sound_guns(G.GUNS))

    def test_the_variants_are_only_built_on_request_and_only_with_the_gun_case(self):
        G = gun_module()
        self.assertEqual(G.guns_for(gun_case=True), G.GUNS)
        self.assertEqual(G.guns_for(gun_case=True, saber_test_variants=True), G.ALL_GUNS)
        with self.assertRaises(AssertionError):
            G.guns_for(gun_entry=True, saber_test_variants=True)
        plain, test = run('packs', 'key')[2], run('packs', 'key', '--saber-test-variants')[2]
        self.assertNotEqual(plain['build_key'], test['build_key'])
        self.assertEqual(test['options'], {'gun_entry': False, 'gun_case': True, 'saber_test_variants': True})
        self.assertEqual(plain['options'], {'gun_entry': False, 'gun_case': True})
        status, _, result = run('packs', 'key', '--legacy-pistol-swap', '--saber-test-variants')
        self.assertEqual((status, result['code']), (2, 'bad_options'))

    def test_the_forgiving_deflector_is_opt_in_global_and_quest_only(self):
        G = gun_module()
        plain, opt = run('packs', 'key')[2], run('packs', 'key', '--forgiving-deflector')[2]
        self.assertNotEqual(plain['build_key'], opt['build_key'])
        self.assertEqual(opt['options'], {'gun_entry': False, 'gun_case': True, 'forgiving_deflector': True})
        self.assertEqual(run('packs', 'key', '--legacy-pistol-swap', '--forgiving-deflector')[2]['code'], 'bad_options')
        import json
        done = subprocess.run([sys.executable, cli.__file__, '--platform', 'steam-windows-1.6.0.3', 'packs', 'key', '--forgiving-deflector'],
                              capture_output=True, text=True)              # its own process: the platform binds the kit once
        result = json.loads(done.stdout.splitlines()[-1])
        self.assertEqual((done.returncode, result['code']), (2, 'bad_options'))
        d = G.DEFLECTOR; self.assertEqual((d['object'], d['at'], d['stock'][1:4]), (38039, 80, [0.2, 0.23, 1.25]))
        self.assertTrue(d['forgiving']['inner'] > 0.2 and d['forgiving']['outer'] > 0.23 and d['forgiving']['min_swing'] < 1.25)


class CommandLine(unittest.TestCase):
    @unittest.skipUnless(KIT_RUNS, 'the kit needs numpy and UnityPy (modkit/requirements.txt)')
    def test_guns_lists_the_guns_and_the_builds_that_have_them(self):
        status, _, result = run('guns')
        self.assertEqual((status, result['ok']), (0, True), result)
        self.assertEqual([gun['name'] for gun in result['guns']], ['Boltgun', 'Magnum', 'Blaster', 'Laser Sword', 'Flintlock', 'Revolver'])
        self.assertEqual([gun['base'] for gun in result['guns']], ['pistol', 'pistol', 'pistol', 'sword', 'pistol', 'pistol'])
        self.assertEqual(result['guns'][3]['sound'], 'own melee set')
        self.assertEqual(result['builds'], {'default': ['Boltgun', 'Magnum', 'Blaster', 'Laser Sword', 'Flintlock', 'Revolver'], '--legacy-pistol-swap': []})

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
        self.assertIn('magnum.obj', cli.KIT_SOURCES); self.assertIn('blaster.obj', cli.KIT_SOURCES); self.assertIn('lasersword.obj', cli.KIT_SOURCES)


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
            self.assertEqual((result['options'], result['names']['guns']), ({'gun_entry': False, 'gun_case': True}, ['Boltgun', 'Magnum', 'Blaster', 'Laser Sword', 'Flintlock', 'Revolver']))
            self.assertEqual(result['features'], cli.known_builds()['kit_features'], 'the gun case adds nothing a level names')
            self.assertEqual(result['build_key'], run('packs', 'key')[2]['build_key'])
            found = run('status', out)[2]
            self.assertEqual((found['kind'], found['gun_layout'], found['older']), ('patched', 'gun-case', False))
            status, progress, result = run('verify', self.original, out, '--work', work)
            self.assertEqual((status, result['ok'], result['verified']), (0, True, True), result)
            said = '\n'.join(progress)
            for line in ('gun case: Boltgun, Magnum, Blaster, Laser Sword, Flintlock, Revolver), byte for byte', 'deep check: the 6961 objects of the kit\'s own packs', '860 gun case', '2 moving parts (gunkata_cock, gunkata_frizzen)', '3 moving parts (gunkata_hammer, gunkata_cylinder, gunkata_rounds)',
                         'BulletSpawn and TrueMuzzle at the gun\'s muzzle', 'state SFX_08, Magnum', 'state SFX_09, Blaster', 'state SFX_10, Flintlock', 'state SFX_11, Revolver', 'SFX_01 untouched',
                         'Texture2D', 'holds the render', 'Laser Sword: GunSkinUnlockData', 'type 4', 'Gun.deflectionActive 0 on the clone',
                         "(moved: blade y 0.580), scale 2.30", 'transforms moved for pivot_at 0.58, muzzle_at 1.00',
                         'Laser Sword -> SFX_16', 'in 4 submeshes, no bones', 'WwiseStateReference', 'the 4 melee switches gained SFX_16 (Laser Sword)'):
                self.assertIn(line, said)
            self.assertNotIn("(742, 'Mesh')", said, 'the default pistol keeps its mesh')


if __name__ == '__main__':
    unittest.main()
