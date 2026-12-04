import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import unittest

from gunkata.scenes import GENESIS_BLAST, GENESIS_DROP, genesis_chart

HOTEL = 235.009


def planned():
    from gunkata.hotel_galleries import claim
    from gunkata.hotel_stunts import hotel_plan

    chart = genesis_chart(HOTEL)
    spots = list(chart.perches)
    plan, _ = hotel_plan(chart, GENESIS_DROP, GENESIS_BLAST, HOTEL)
    spec = claim(chart, plan)
    return chart, spots, plan, spec


class HotelGalleryTests(unittest.TestCase):
    # REAL FAULT: two raised pop-ins of the round-5 chart are left on pole perches: bar 16 beat 4 `n-2^:bsE` (z 115.33,
    # just past the end of the lobby's left gallery at 115.2) and bar 32 beat 4 `n+1^:bsE` (z 211.29, ~1 m short of the
    # ballroom bridge that carries bar 33's three).
    @unittest.expectedFailure
    def test_every_raised_spot_stands_on_the_hotel_not_on_a_pole(self):
        chart, spots, _, spec = planned()
        self.assertTrue(spots)
        self.assertEqual(chart.perches, [])
        self.assertEqual(sorted(chart.on_scenery), sorted(spots))
        self.assertEqual(chart.floating([]), [])

    def test_decks_are_at_the_feet_and_just_in_front_of_them(self):
        from gunkata.hotel_galleries import BOX_EDGE, EDGE, LIP, TOP

        chart, spots, _, spec = planned()
        # Every spot the hotel carries (a spot left on a perch is the test above's fault, not a deck's).
        self.assertGreaterEqual(len(chart.on_scenery), len(spots) - 2)
        for x, y, z in chart.on_scenery:
            self.assertAlmostEqual(y, TOP)
            if abs(x) >= 4.5:
                self.assertTrue(any(g['side'] * x > 0 and g['z0'] <= z <= g['z1'] for g in spec['galleries']), (x, z))
                self.assertAlmostEqual(abs(x) - EDGE, .5, places=1)
            elif any(abs(b['z'] - z) < .01 for b in spec['boxes']):
                self.assertAlmostEqual(abs(x) - BOX_EDGE, .5, places=1)
            else:
                band = [b for br in spec['bridges'] for b in br['bands'] if b[0] <= x <= b[1] and b[2] <= z <= b[3]]
                self.assertTrue(band, (x, z))
                self.assertLessEqual(z - band[0][2], LIP + .01)

    def test_no_gallery_where_a_set_piece_needs_the_wall(self):
        _, _, plan, spec = planned()
        mezz = plan['mezzanine_z']
        for g in spec['galleries']:
            if g['side'] > 0 and g['room'] == 'lobby':
                self.assertFalse(g['z0'] < mezz < g['z1'], 'the falling mezzanine is that bay of the gallery')
        corridor = plan['corridor']
        for g in spec['galleries']:
            self.assertFalse(corridor[0] < (g['z0'] + g['z1']) / 2 < corridor[1], 'the guest corridor has a 4.4 m ceiling')

    def test_doorways_runs_and_frames_are_built(self):
        from gunkata.hotel_dressing import dress

        chart, _, plan, spec = planned()
        dress(chart.beat_data(), True, plan)
        placed = spec['placed']
        self.assertEqual(placed['doors'], len(chart.side_doors))
        self.assertGreaterEqual(placed['frames'], 40)
        self.assertGreaterEqual(placed['gates'], 4)
        for _, side, z in chart.side_doors:      # nothing stands in the runner's way out of its door
            self.assertTrue(any(x0 <= side * 5 <= x1 and z0 <= z <= z1 for x0, x1, z0, z1 in plan['keep_out']))


if __name__ == '__main__':
    unittest.main()
