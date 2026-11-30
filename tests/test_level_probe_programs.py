import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
from io import BytesIO
import json
import unittest
from zipfile import ZipFile

from test_export import ogg_identification_fixture
from gunkata.export import build_scene
from gunkata.scenes import SONGS, song_scene

KEY = 'probe_programs'
DURATION = 60.0


class ProbeProgramsLevelTests(unittest.TestCase):
    def test_every_difficulty_builds_for_both_games(self):
        for modkit in (False, True):
            for difficulty in ('Hard', 'Normal', 'Easy'):
                with self.subTest(modkit=modkit, difficulty=difficulty):
                    draft, stage, _ = song_scene(KEY, DURATION, modkit=modkit, difficulty=difficulty)
                    scene = build_scene(draft, title=SONGS[KEY][0], artist=SONGS[KEY][1],
                                        audio=ogg_identification_fixture(DURATION), stage=stage)
                    with ZipFile(BytesIO(scene)) as archive:
                        level = json.loads(archive.read('level.pw'))
                        self.assertEqual(level['sceneDisplayName'], SONGS[KEY][0])
                        self.assertIsInstance(level['previewTime'], int)
                        art = json.loads(archive.read(level['sharedLevelArt']))
                    for ranges in ('staticCullingRanges', 'dynamicCullingRanges'):
                        self.assertTrue(all(group['members'] for group in art[ranges]))

    # Add tests for this level's own invariants here: a set piece's lead-in, an enemy that must stay
    # visible, a rest the chart must keep. tests/test_chartkit.py has examples.


if __name__ == '__main__':
    unittest.main()
