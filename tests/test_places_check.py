"""Test paper approximations, which do not replace a headset check."""
import unittest

from gunkata.places import Geo, check_places
from gunkata.places.check import summary
from gunkata.places.kinds import void
from test_places_kinds import anchor


class CheckTests(unittest.TestCase):
    """Check independent failure cases and their summary."""

    def test_paper_failures(self):
        """Detect unsupported stands, blocked routes and sight, and narrow doors."""
        geo = Geo()
        void(geo, 0, 20, [])
        over_void = anchor('floor', 4, 10)
        self.assertFalse(check_places(geo, [over_void])[0]['stands'])
        geo = Geo()
        geo.solid((3, 5, 0, 2, 4, 6))
        runner = anchor('floor', 7, 5)
        runner.start = (4, 5)
        runner.arrival = 'run'
        self.assertFalse(check_places(geo, [runner])[0]['runway_clear'])
        geo = Geo()
        geo.solid((-2, 2, 0, 3, -4, -3))
        person = anchor('floor', 0, 5)
        self.assertFalse(check_places(geo, [person])[0]['seen_from_12m'])
        geo = Geo()
        door = anchor('door', 4, 5)
        geo.openings.append(('narrow', 'door', .5, 2, 4, 5))
        record = check_places(geo, [door])[0]
        self.assertEqual(record['opening']['width'], .5)
        self.assertFalse(record['opening']['ok'])
        self.assertEqual(summary([record]), {'anchors': 1, 'stands': 0, 'opening': 1,
                                             'runway_clear': 0, 'seen_from_12m': 0})
