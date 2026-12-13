"""The optional low-deck rehearsal must preserve the released clock and every approach."""
from copy import deepcopy
import json
import math
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from gunkata.levels import derezzed_chase_clearance as clearance
from tests.test_level_derezzed_chase import take


class ChaseClearanceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.release = json.loads(Path(clearance.__file__).with_name('derezzed_chase_take23.json').read_text())

    def test_take_switch_changes_only_eight_approaches_and_is_reversible(self):
        before = deepcopy(self.release)
        with take(24) as chase:
            self.assertTrue(chase.slice_t.TAKE23)
            self.assertTrue(chase.slice_t.TAKE24)
            self.assertEqual(chase.slice_t.load(), before)  # distant scenery still uses the old cut-outs
            actual = chase.DATA
            expected = clearance.arrange(before['enemies'], chase.SPEED)
            self.assertEqual(before, self.release)
            self.assertEqual(actual, dict(before, enemies=expected))
            self.assertEqual(len(expected), 135)
            changed = {}
            spatial = {'x', 'y', 'ahead', 'world_z', 'z', 'start', 'start_x', 'start_ahead', 'dist', 'angle'}
            for old, new in zip(before['enemies'], expected):
                if old == new:
                    continue
                self.assertEqual(old.keys(), new.keys())
                self.assertLessEqual({k for k in old if old[k] != new[k]}, spatial)
                t = new['t']
                sx, sz = new['start']
                self.assertEqual(sx, new['start_x'])
                self.assertAlmostEqual(sz - new['appear'] * chase.SPEED, new['start_ahead'], places=3)
                self.assertAlmostEqual(new['z'], t * chase.SPEED + new['ahead'], places=3)
                self.assertEqual(new['world_z'], new['z'])
                length = math.hypot(sx - new['x'], sz - new['z'])
                self.assertAlmostEqual(length, {103.16: 4.33, 103.66: 6}.get(t, 5), delta=.002)
                changed[t] = (new['x'], new['y'], new['ahead'])
            self.assertEqual(changed, {
                41.15: (0, 0, 1), 42.16: (2.4, 0, 8), 46.16: (-3.5, 0, 5.8),
                55.66: (-2.6, 4, 9), 65.92: (3.5, -2.5, 9), 66.19: (-3.7, -2.5, 9),
                103.16: (.5, 0, 1), 103.66: (-2.5, 0, 9),
            })
        with take(23) as chase:
            self.assertFalse(chase.slice_t.TAKE24)
            self.assertEqual(chase.DATA, self.release)

    def test_reject_a_missing_or_ambiguous_anchor(self):
        rows = self.release['enemies']
        guard, = [r for r in rows if r['t'] == 41.15]
        with self.assertRaisesRegex(ValueError, 'Missing.*41.15'):
            clearance.arrange([r for r in rows if r is not guard], 3)
        with self.assertRaisesRegex(ValueError, 'Duplicate.*41.15'):
            clearance.arrange(rows + [guard], 3)

    def test_a_reused_timestamp_cannot_redirect_another_action(self):
        for field, value in [('seq', 'def'), ('y', 4), ('role', 'shoot'), ('beat', 4.75),
                             ('chart_beat', 80), ('arrival', 'run')]:
            with self.subTest(field=field):
                rows = deepcopy(self.release['enemies'])
                guard = next(r for r in rows if r['t'] == 41.15)
                guard[field] = value
                with self.assertRaisesRegex(ValueError, 'Changed.*41.15'):
                    clearance.arrange(rows, 3)

    def test_later_edits_to_a_rehearsal_cannot_move_the_original(self):
        rows = deepcopy(self.release['enemies'])
        trial = clearance.arrange(rows, 3)
        for original, new in zip(rows, trial):
            self.assertIsNot(new, original)
            self.assertIsNot(new['start'], original['start'])
            new['start'][0] += 1
        self.assertEqual(rows, self.release['enemies'])

    def test_low_pair_has_open_floor_on_both_sides_from_start_to_finish(self):
        with take(24) as chase:
            rows = chase.DATA['enemies']
            right, left = [r for r in rows if r['t'] in (65.92, 66.19)]
            self.assertLess(left['x'], 0)
            self.assertGreater(right['x'], 0)
            floors = chase.slice_t.ground_voids(rows)
            for row in (right, left):
                for z in (row['z'], row['start'][1]):
                    self.assertTrue(any(lo < z < hi for lo, hi in floors))
                    road = chase.slice_t.road_one_sided(z - .01, z + .01, 6., rows)
                    self.assertTrue(road)
                    for l, r, _, _ in road:
                        self.assertEqual((-chase.slice_t.ROAD_NARROW, chase.slice_t.ROAD_NARROW), (l, r))

    def test_deck_opens_on_the_tap_and_stays_clear_through_both_answers(self):
        world = SimpleNamespace(p=SimpleNamespace(ally='hull', glow='rim'), stage=Mock())
        clearance.reveal(world)
        world.stage.assert_called_once()
        (root, signal, at, x, z), options = world.stage.call_args
        self.assertEqual((signal, at, x, z), ('ViaductLeftDrop', 65.16, -3.93, 207.36))
        self.assertEqual(options['y'], -2.5)
        blade, = root.children
        tween, receiver = blade.components
        self.assertEqual(receiver['EventId'], signal)
        self.assertEqual(set(blade.shapes), {'rim', 'hull'})
        top = max(y for shape in blade.shapes.values() for tri in shape.triangles for _, y, _ in tri)
        self.assertLess(top + options['y'], 0)
        steps = tween['Script'].rstrip(';').split(';')
        self.assertEqual(steps[::4], ['T' + blade.name] * 3)
        self.assertEqual(steps[1::4], ['0,0,0', '0,-2.53,0', '0,-2.7,0'])
        self.assertEqual(steps[2::4], ['0,-2.53,0', '0,-2.7,0', '0,0,0'])
        self.assertLess(top - 2.53, 0)
        down, drift, reset = map(float, steps[3::4])
        self.assertAlmostEqual(at + down, 65.538)
        self.assertGreater(at + down + drift, 66.19)
        self.assertLess(at + down + drift + reset, options['until'])
