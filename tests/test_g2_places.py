"""Places-only scene behavior."""
import os
import unittest
from unittest.mock import patch

import sequence_fixture  # synthetic definitions for scene construction
from gunkata.places import places_only
from gunkata.scenes import song_scene



_EXTRAS = []


def setUpModule():          # the released Derezzed and Genesis use stock names beyond the chart kit's (sequence_fixture)
    import sequence_fixture
    context = sequence_fixture.with_extras()
    context.__enter__()
    _EXTRAS.append(context)


def tearDownModule():
    _EXTRAS.pop().__exit__(None, None, None)

class G2Places(unittest.TestCase):
    def test_places_only_scene_has_no_chart_events(self):
        """The shared pipeline removes targets and obstacles from the draft."""
        normal, _, _ = song_scene('derezzed', 105.05)
        empty, _, _ = song_scene('derezzed', 105.05, places_only=True)
        self.assertGreater(normal['counts']['target'], 0)
        self.assertEqual(sum(empty['counts'].values()), 0)
        with patch.dict(os.environ, {'GUNKATA_PLACES_ONLY': '1'}):
            self.assertTrue(places_only())
            env, _, _ = song_scene('derezzed', 105.05)
            self.assertEqual(sum(env['counts'].values()), 0)


if __name__ == '__main__':
    unittest.main()
