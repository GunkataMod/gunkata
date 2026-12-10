"""tools/frame_strip.py: who counts as on screen, and a tiled sheet from a tiny generated video."""
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, "tools")
import frame_strip as fs                              # noqa: E402


def foe(i, appear, due, x, ahead_at_due):
    z = 3.0 * due + ahead_at_due                      # stands still in the world
    return {'id': f'e{i}', 'kind': 'enemy', 't_appear': appear, 't_due': due, 'path': [[appear, x, 0.0, z]]}


class OnScreenTest(unittest.TestCase):
    def test_counts(self):
        e = foe(0, 5, 10, 0.0, 6.0)
        self.assertEqual(fs.on_screen([e], {}, 4.9), 0)            # not spawned
        self.assertEqual(fs.on_screen([e], {}, 8.0), 1)
        self.assertEqual(fs.on_screen([e], {}, 10.2), 1)           # until due + 0.3
        self.assertEqual(fs.on_screen([e], {}, 10.4), 0)
        self.assertEqual(fs.on_screen([e], {'e0': 7.0}, 8.0), 0)   # taken earlier by the honest player
        self.assertEqual(fs.on_screen([e], {'e0': None}, 10.4), 1)  # a miss stays while in view

    def test_view_cone_and_range(self):
        self.assertEqual(fs.on_screen([foe(0, 0, 10, 8.0, 4.0)], {}, 9.0), 0)    # 63 degrees off
        self.assertEqual(fs.on_screen([foe(0, 0, 10, 0.0, 6.0)], {}, 0.0), 0)    # 36 m away at t 0
        self.assertEqual(fs.on_screen([foe(0, 0, 10, 0.0, 0.1)], {}, 10.0), 0)   # behind the eye

    def test_times(self):
        self.assertEqual(fs.times(1, 3, 1), [1, 2, 3])
        self.assertEqual(fs.times(0, 1, .5), [0, .5, 1])


class SheetTest(unittest.TestCase):
    def test_sheet(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as td:
            video, out = os.path.join(td, 'v.mp4'), os.path.join(td, 's.png')
            subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                            'testsrc=s=160x90:d=2:r=10', '-c:v', 'mpeg4', video], check=True)
            counts = fs.strip(video, [foe(0, 0, 1, 0.0, 6.0)], {}, 0, 1.5, .5, out, 'test')
            self.assertEqual([n for _, n in counts], [1, 1, 1, 0])
            im = Image.open(out)
            self.assertEqual(im.width, 4 * fs.TILE_W)


if __name__ == "__main__":
    unittest.main()
