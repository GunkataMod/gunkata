"""--as-headset: no red collider boxes on a Hidden-obstacle-set scene; a Rocks-set scene is unchanged."""
import tempfile
import unittest
from pathlib import Path

from tools import build_hashes
from tools.preview_scene import Scene


def _scene(modkit):
    from gunkata.export import build_scene
    from gunkata.scenes import song_scene

    build_hashes._prepare()
    draft, stage, _ = song_scene('derezzed', 105.047, modkit=modkit)
    data = build_scene(draft, title='headset probe', artist='x', stage=stage, audio=build_hashes.stand_in(105.047))
    folder = tempfile.mkdtemp()
    path = Path(folder) / 'probe.zip'
    path.write_bytes(data)
    return Scene(path, encounters=True)


def _boxes(scene):
    return sum(1 for at in (20.0, 25.0, 30.0, 35.0, 40.0, 45.0, 50.0) for _ in (scene.obstacles(at) or ()))



_EXTRAS = []


def setUpModule():          # the released Derezzed uses stock names beyond the chart kit's (sequence_fixture)
    import sequence_fixture
    context = sequence_fixture.with_extras()
    context.__enter__()
    _EXTRAS.append(context)


def tearDownModule():
    _EXTRAS.pop().__exit__(None, None, None)

class AsHeadsetTests(unittest.TestCase):
    def test_hidden_set_drops_the_boxes_and_rocks_keeps_them(self):
        hidden, rocks = _scene(True), _scene(False)
        self.assertEqual(hidden.level.get('obstacleSet'), 'Hidden')
        self.assertEqual(rocks.level.get('obstacleSet'), 'Rocks')
        self.assertFalse(hidden.as_headset)
        shown_hidden, shown_rocks = _boxes(hidden), _boxes(rocks)
        self.assertGreater(shown_hidden, 0)
        self.assertGreater(shown_rocks, 0)
        hidden.as_headset = rocks.as_headset = True
        self.assertEqual(_boxes(hidden), 0)
        self.assertEqual(_boxes(rocks), shown_rocks)


if __name__ == '__main__':
    unittest.main()
