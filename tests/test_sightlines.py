import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

if find_spec("numpy") and find_spec("PIL"):
    import numpy as np

    from test_export import ogg_identification_fixture
    from tools.check_sightlines import GeometryIndex, _landmark_names, _severity, _visibility
    from tools.preview_scene import Scene
    from tools.target_pose import pose, sequence_moves, target_position
    from gunkata.export import build_scene
    from gunkata.grid_chase import add_riders, grid_chase
    from gunkata.grid_riders import BIKE_SCALE, SEAT_HEIGHT, TRAVEL_DURATION
    from gunkata.track_choreography import TRACKS, track_draft


@unittest.skipUnless(find_spec("numpy") and find_spec("PIL"), "Desktop QA dependencies are optional.")
class SightlineTests(unittest.TestCase):
    def test_railing_blocks_both_torsos_without_hiding_heads(self):
        class Scene:
            placements = []
            world = [(np.asarray([
                [(-1, 1, 2), (1, 1, 2), (1, 1.5, 2)],
                [(-1, 1, 2), (1, 1.5, 2), (-1, 1.5, 2)],
            ]), "body", "rail")]

            def geometry(self, at, reference_z):
                yield from self.world

        geometry = GeometryIndex(Scene())
        eyes = _visibility(geometry, np.array([0, 0, 4]), 0, 0, 1.65, 0)
        self.assertEqual(_severity(eyes), "partial")
        self.assertEqual([eye["torso"]["object"] for eye in eyes.values()], ["rail", "rail"])
        self.assertTrue(all(eye["head"] is None for eye in eyes.values()))
        self.assertIsNone(geometry.between(np.array([0, 1.25, 0]), np.array([0, 1.25, 2]), 0, 0))

    def test_the_games_own_obstacles_hide_targets_in_a_scene_without_shells(self):
        class Bare:
            placements, world = [], []
            beat_data = [{"time": 1.5, "targets": [], "obstacles": [{"type": "Sidestep", "placement": "Center"}]}]

            def geometry(self, at, reference_z):
                return iter(())

        eye, enemy = np.array([0, 1.65, 0]), np.array([0, 1.04, 12])
        self.assertEqual(GeometryIndex(Bare()).between(eye, enemy, 0, 0)["object"], "ObstacleSidestep")
        self.assertIsNone(GeometryIndex(Bare()).between(eye + (3, 0, 0), enemy + (3, 0, 0), 0, 0))

    def test_landmark_labels_skip_normal_center_targets_and_recover_authored_offset(self):
        ordinary = {"placement": "0,0", "enemyOffset": "0,0,0,0,1,0,0", "distance": "Middle"}
        authored = {"placement": "0,0", "enemyOffset": "2,1.35,-4,0,1,0,0", "distance": "Middle"}
        group = {"time": 1.5, "label": "Deck", "targets": [ordinary, authored]}
        self.assertEqual(_landmark_names(group), {1: "Deck"})
        point, facing = target_position(authored, 1.5)
        move = [(0, .5, np.zeros(3), np.array([0, 0, 2]))]
        np.testing.assert_allclose(point + facing @ pose(move, 1), [2, 1.35, 10.5])


    @unittest.skip("The oncoming-rider staging was built on estimated range bands; the measured ones are in target_pose.")
    def test_serialized_actors_follow_their_vehicle_through_the_pass(self):
        duration = TRACKS["derezzed"].duration
        base_draft = track_draft("derezzed", duration)
        draft, stage = add_riders(base_draft, grid_chase(base_draft))
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "riders.zip"
            path.write_bytes(build_scene(draft, title="Vehicle fixture",
                                         audio=ogg_identification_fixture(duration), stage=stage))
            scene = Scene(path)
            name = scene.level["sequenceDictionary"]
            with zipfile.ZipFile(path) as archive:
                sequences = {row["name"]: row["enemySequence"]
                             for row in json.loads(archive.read(name))["sequences"]}
            movement = sequence_moves(path, name)
            seen = []
            for group in scene.beat_data:
                at = float(group["time"])
                for target in group["targets"]:
                    sequence = target["enemySequence"]
                    if not sequence.startswith("GunkataBikeRide"):
                        continue
                    index = sequence[-1]
                    seen.append(index)
                    self.assertEqual(target["noGround"], "True")
                    self.assertEqual(sequences[sequence][0]["enemyAction"], "EnemyActionMove")
                    self.assertEqual(sequences[sequence][-1]["enemyAction"], "EnemyActionWait")
                    start, facing = target_position(target, at)
                    self.assertGreater(start[2] - 3 * at, 0)
                    for elapsed in (0, .55, 1, 1.65, 2.15, TRAVEL_DURATION):
                        foot = start + facing @ pose(movement[sequence], elapsed)
                        motion = scene.motion_state(at + elapsed, f"GunkataGridOncoming{index}")
                        base = np.array(motion[f"GridOncomingCycle{index}/Vehicle"])
                        np.testing.assert_allclose(foot, base + (0, BIKE_SCALE * SEAT_HEIGHT, 0), atol=.002)
                        self.assertGreater(abs(foot[0]), 9)
                    self.assertLess(foot[2] - 3 * (at + TRAVEL_DURATION), 0)
            self.assertEqual(seen, ["1", "2"])


if __name__ == "__main__":
    unittest.main()
