"""Grid Pursuit's places: every raised enemy stands on architecture built for it, not on a bare pad."""
import legacy_levels  # noqa: F401  pins the 3.x Derezzed for this module
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import unittest

from gunkata import grid_places as gp
from gunkata.grid_craft import GridPalette
from gunkata.scenes import derezzed_chart, song_scene

DURATION = 105.047


def setUpModule():          # a test of the 3.x level: since 4.0.0 derezzed is the chase
    legacy_levels.pin()


def tearDownModule():
    legacy_levels.unpin()


class GridPlaces(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart = derezzed_chart(DURATION)
        cls.raised = list(cls.chart.perches)
        cls.kit = gp.Kit(GridPalette(True))
        cls.models, cls.static, cls.active, cls.events = gp.places(cls.chart, GridPalette(True), DURATION, kit=cls.kit)

    def test_every_raised_spot_is_carried_by_the_world(self):
        # Every spot the chart writes above the floor is claimed by a place; none is left to a hex pad.
        self.assertGreater(len(self.raised), 30)
        self.assertEqual(self.chart.perches, [])
        for spot in self.raised:
            self.assertIn(spot, self.chart.on_scenery)

    def test_a_claimed_spot_has_a_deck_at_its_feet(self):
        # The deck's top is at the figure's feet (within 3 cm), under it: a ledge, a platform, a ramp, a
        # bridge. The Recognizer (moving) and the derez wall's lintel and the lift deck (other modules) aside.
        moving = [s for s in self.raised if s[2] > 300 or abs(s[1] - 5.2) < .05 or 250 < s[2] < 252]
        for spot in self.raised:
            if spot in moving:
                continue
            self.assertTrue(gp.surfaces(self.kit, spot), f'nothing under {spot}')

    def test_no_place_stands_in_the_lane(self):
        # Nothing static of the places stands in the lane up to well over head height (|x| < 1.85 m, under 3.4 m).
        for member in self.static:
            key = member['name']
            px, py, pz, _, qy, _, qw = (float(v) for v in member['point'].split(','))
            sx = float(member['scale'].split(',')[0])
            for _, tri in self.kit.nodes[key].world_triangles():
                for a, b, c in tri:
                    x = (-a if abs(qy) > .7 else a) * sx + px
                    if b + py < 3.4:
                        self.assertGreaterEqual(abs(x), 1.85 - 1e-6, f'{key} at {member["point"]}')

    def test_runners_from_the_side_come_out_of_doorways(self):
        doors = [m for m in self.static if m['name'].endswith('Door')]
        self.assertGreaterEqual(len(doors), 6)
        for z, side, x in gp.side_runs(self.chart.beat_data()):
            if 108 < z < 247:
                near = [m for m in doors if abs(float(m['point'].split(',')[2]) - z) < 1.6
                        and float(m['point'].split(',')[0]) * side > 0]
                self.assertTrue(near, f'no doorway where the runner at z {z:.1f} starts')

    def test_the_recognizer_lands_and_rests_landed(self):
        (model,), ((member, wake),) = self.models[-1:], self.active
        (cue, signal), (lands, land), (breaks, derez) = self.events
        # Each change is its own event on its own node, with no wait in a script (docs/worlds.md, "Set pieces must
        # survive a restart"): it jumps up out of sight on the first, comes down on the second, and breaks into
        # blocks a quarter second after the last strike (grid_portal.shatter) on the third, and stays gone.
        self.assertEqual((signal, land, derez), ('GunkataGridRecognizer', 'GunkataGridRecognizerLand',
                                                 'GunkataGridRecognizerDerez'))
        self.assertAlmostEqual(breaks, self.chart.finale['strike'] + .25)
        self.assertEqual(model['key'], 'GridRecognizer')
        craft = model['object']['children'][0]['children'][0]
        landing = craft['children'][0]
        hull = landing['children'][0]
        scripts = [node['components'][1]['Script'] for node in (craft, landing, hull)]
        for script in scripts:
            self.assertNotIn(';W', ';' + script)
            self.assertEqual(sum(c['type'] == 'ScriptedTween' for c in craft['components']), 1)
        up, down, shrink = scripts
        self.assertEqual(up, 'TGridRecognizerCraft;0,34,30;0,34,30;0.01;')        # a switch: the same start and end
        self.assertTrue(down.startswith('TGridRecognizerLand;0,0,0;'))
        self.assertTrue(down.rstrip(';').endswith('0,-34,-30;0.5'))             # landed: up and down cancel
        self.assertEqual(shrink, 'SGridRecognizerDerez;1,1,1;0.003,0.003,0.003;0.06;')
        # It rests landed (no offset on any of the three): the enemies on it never stand on air.
        for node in (craft, landing, hull):
            self.assertTrue(node['components'][0]['values'].startswith('0,0,0,'))
        first = min((s[2] - 12) / 3 for s in self.raised if s[2] > 305)
        self.assertLess(cue, lands)
        self.assertLessEqual(lands + 2.1, first - .5)       # still before anyone appears on it

    def test_the_song_scene_has_no_pads(self):
        _, stage, _ = song_scene('derezzed', DURATION, modkit=True)
        names = {m['name'] for g in stage.art['staticCullingRanges'] for m in g['members']}
        self.assertFalse([n for n in names if n.startswith(('Perch', 'Span'))])
        self.assertIn('GridRecognizer', {m['key'] for m in stage.art['propsDictionary']})


if __name__ == '__main__':
    unittest.main()
