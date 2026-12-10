"""Paper geometry checks using small, hand-built scenes."""
import unittest

from gunkata.places.anchors import Anchor
from gunkata.places.check import _intersects, check_places, measured_opening
from gunkata.places.geo import Geo


def anchor(x=0, z=40, kind='door', raw=None):
    return Anchor('stand', kind, 'test', x, 0, z, None, 0, 'stands', 1, 1, 'test', raw or {})


def boxes(geo):
    return [box for box, _ in geo.solids]


class PaperPlacesTests(unittest.TestCase):
    def test_registered_door_outward_on_same_side(self):
        for door_x, found in ((5.3, True), (-5.3, False)):
            with self.subTest(door_x=door_x):
                geo = Geo()
                geo.openings.append(('door', 'door', 1.5, 2.2, door_x, 40))
                opening = check_places(geo, [anchor(x=3.4)])[0]['opening']
                self.assertEqual(opening['found'], found)
                self.assertEqual(opening['by'], 'registered' if found else 'geometry')

    def test_measured_opening_and_missing_walls(self):
        geo = Geo()
        geo.solid((2.5, 3.5, 0, 2, 37, 39.2))
        geo.solid((2.5, 3.5, 0, 2, 40.7, 43))
        a = anchor(x=3)
        self.assertEqual(measured_opening(boxes(geo), a), 1.5)
        self.assertIsNone(measured_opening(boxes(geo)[:1], a))
        above = Geo()
        above.solid((2.5, 3.5, 0, 2, 37, 39.2))
        above.solid((2.5, 3.5, 2.1, 3, 40.7, 43))
        self.assertIsNone(measured_opening(boxes(above), a))

    def test_centre_staged_opening(self):
        opening = check_places(Geo(), [anchor()])[0]['opening']
        self.assertTrue(opening['ok'])
        self.assertEqual(opening['by'], 'staged model')

    def test_sight_uses_beat_position_when_present(self):
        geo = Geo()
        geo.solid((-1, 1, 0, 2, 28.5, 29.5))
        self.assertTrue(check_places(geo, [anchor(raw={'t': 10.0})])[0]['seen_from_12m'])
        self.assertFalse(check_places(geo, [anchor()])[0]['seen_from_12m'])

    def test_visible_head_is_enough(self):
        geo = Geo()
        geo.solid((-1, 1, 0, 1.4, 35, 36))
        wall = boxes(geo)[0]
        self.assertTrue(_intersects((0, 1.65, 30), (0, 1.04, 40), wall))
        self.assertFalse(_intersects((0, 1.65, 30), (0, 1.64, 40), wall))
        self.assertTrue(check_places(geo, [anchor(raw={'t': 10.0})])[0]['seen_from_12m'])


if __name__ == '__main__':
    unittest.main()
