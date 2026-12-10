"""tools/check_lane.py on a synthetic scene: a box in the lane is reported, one beside it is not, a shell is excluded."""
from types import SimpleNamespace
import sys
import unittest

import numpy as np

sys.path.insert(0, "tools")
import check_lane                                   # noqa: E402
from preview_scene import Node                      # noqa: E402


def box_node(name, lo, hi):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    tris = check_lane.Scene._box((x0, y0, z0), (x1, y1, z1))
    return Node(name, np.array([0, 0, 0, 0, 0, 0, 1, 1, 1, 1], float), ((np.asarray(tris), "LiveMat_Paint_Red"),), (), ())


def scene_with(*props, beats=()):
    placements = [(n.name, np.zeros(3), np.eye(4), n, (), [(-10 ** 9, 10 ** 9)]) for n in props]
    return SimpleNamespace(world=[], placements=placements, events={}, duration=30.0, beat_data=list(beats))


class LaneTest(unittest.TestCase):
    def run_band(self, scene, half=.45):
        return check_lane.band(scene, half, .15, 1.9, .2, 3.0)

    def test_box_in_lane_is_reported(self):
        found = self.run_band(scene_with(box_node("Counter", (-.3, 0, 30), (1.1, 1.05, 31))))
        self.assertEqual(len(found), 1)
        hit = next(iter(found.values()))[0]
        self.assertAlmostEqual(hit.t0, (30 - .2) / 3, places=2)

    def test_box_beside_lane_is_not(self):
        self.assertFalse(self.run_band(scene_with(box_node("Wall", (1.0, 0, 30), (2, 3, 31)))))

    def test_floor_and_ceiling_are_not(self):
        self.assertFalse(self.run_band(scene_with(box_node("Carpet", (-2, -.1, 0), (2, .05, 90)),
                                                  box_node("Ceiling", (-2, 2.5, 0), (2, 3, 90)))))

    def test_shell_is_excluded(self):
        self.assertFalse(self.run_band(scene_with(box_node("ShellHotelPillar", (-.3, 0, 30), (.3, 3, 31)))))

    def test_prop_on_an_obstacle_beat_is_excluded(self):
        row = {"time": 10.0, "obstacles": [{"type": "Sidestep", "localOffset": "0,0,0"}]}   # collider at z 30.5 +-.375
        self.assertFalse(self.run_band(scene_with(box_node("GEN001", (-.3, 0, 30.2), (.3, 2, 30.8)), beats=[row])))
        self.assertTrue(self.run_band(scene_with(box_node("GEN001", (-.3, 0, 30.2), (.3, 2, 30.8)))))

    def test_brush_band_is_wider(self):
        scene = scene_with(box_node("Rail", (.6, 0, 30), (.7, 1.2, 31)))
        self.assertFalse(self.run_band(scene))
        self.assertTrue(self.run_band(scene, half=.8))


if __name__ == "__main__":
    unittest.main()
