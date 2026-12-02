"""tools/check_paths.py and chartkit's flying-bomb rules, on synthetic levels. No game data."""
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
from importlib.util import find_spec
import unittest

from gunkata.chartkit import BOMB_REACH, Chart

QA = bool(find_spec("numpy") and find_spec("PIL"))
if QA:
    import numpy as np

    from tools import check_paths as P
    from tools.check_sightlines import identity


def box(lo, hi):
    """Twelve triangles of an axis-aligned box."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    c = [np.array(p, dtype=float) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
    quads = ((0, 1, 2, 3), (5, 4, 7, 6), (4, 0, 3, 7), (1, 5, 6, 2), (3, 2, 6, 7), (4, 5, 1, 0))
    return np.asarray([tri for q in quads for tri in ((c[q[0]], c[q[1]], c[q[2]]), (c[q[0]], c[q[2]], c[q[3]]))])


class FakeScene:
    def __init__(self, chart, walls=()):
        self.beat_data = chart.beat_data()
        self.placements = []
        self.world = [(box(lo, hi), "world", name) for name, lo, hi in walls]

    def geometry(self, at, reference_z):
        return iter(())


def paths():
    found = P.sequence_paths(sequence_fixture.sequences())
    # The game's own default run: playerActionLerp 0.0909 of 13.75 s, so it spawns at the start of its 5 m run.
    # (The fixture's shortened waits would put the spawn part way along.)
    found["__DefaultEnemySequence"].lead = 1.25
    return found


@unittest.skipUnless(QA, "Desktop QA dependencies are optional.")
class PathTests(unittest.TestCase):
    def runner(self):
        chart = Chart(120, 0.0, 60)           # beat 20 is 10 s: a Middle enemy stands at z 30 + 12 = 42
        chart.phrase(20, "n-2")               # runs in from the left: spawns at x -11, arrives at x -6
        return chart

    def test_a_sequence_runs_on_the_sum_of_its_durations_and_spawns_its_lead_early(self):
        path = P.sequence_paths(sequence_fixture.sequences())["__DefaultEnemySequence"]
        self.assertAlmostEqual(path.total, 3.75)
        self.assertAlmostEqual(path.lead, .09 * path.total, places=6)
        np.testing.assert_allclose(path.at(0), [0, 0, 0])
        np.testing.assert_allclose(path.at(.625), [0, 0, 2.5])
        np.testing.assert_allclose(path.at(10), [0, 0, 5])
        gallop = paths()["Gallop_Forward_NoShoot"]
        self.assertEqual(gallop.despawn, 4.0)
        self.assertAlmostEqual(gallop.length, 40.0)

    def test_the_runner_starts_five_metres_out_to_its_side_and_stands_on_its_grid_point_on_the_cue(self):
        enemy, = P.enemies(FakeScene(self.runner()), paths(), 120)
        np.testing.assert_allclose(enemy.position(enemy.cue), [-6, 0, 42], atol=1e-6)
        np.testing.assert_allclose(enemy.position(enemy.spawn), [-11, 0, 42], atol=1e-6)

    def test_a_wall_across_the_run_in_is_must_fix_and_the_open_lane_is_clean(self):
        chart = self.runner()
        wall = ("SaloonWall", (-8.65, 0, 39), (-8.35, 4, 45))
        found, _ = P.check_scene(FakeScene(chart, [wall]), paths(), 120, moving=False)
        self.assertEqual([(f.verdict, f.kind, f.part, f.through) for f in found],
                         [(P.MUST_FIX, "runs through", "SaloonWall", True)])
        self.assertIn("n-2", P.line(found[0]))
        clean, _ = P.check_scene(FakeScene(chart, [("FarWall", (-14, 0, 39), (-13, 4, 45))]), paths(), 120,
                                 moving=False)
        self.assertEqual(clean, [])

    def test_the_ground_under_its_feet_is_not_a_clip_and_a_wall_behind_a_hill_is_not_seen(self):
        floor = ("Floor", (-20, -.5, 0), (20, 0, 80))
        found, _ = P.check_scene(FakeScene(self.runner(), [floor]), paths(), 120, moving=False)
        self.assertEqual(found, [])
        # A screen between the player and the run hides the wall the enemy passes through: a note, not a fault.
        screen = ("Screen", (-30, 0, 33), (-1.5, 8, 33.2))
        wall = ("SaloonWall", (-8.65, 0, 39), (-8.35, 4, 45))
        found, _ = P.check_scene(FakeScene(self.runner(), [screen, wall]), paths(), 120, moving=False)
        self.assertEqual({(f.verdict, f.part) for f in found}, {(P.NOTE, "SaloonWall")})

    def test_a_bomb_in_the_lane_reaches_the_player_and_one_in_grid_column_one_does_not(self):
        chart = Chart(120, 0.0, 60)
        chart.phrase(20, "b-1 b0 b+1^ bv")
        offsets = [target["enemyOffset"].split(",")[:2] for row in chart.beat_data() for target in row["targets"]]
        self.assertEqual(offsets, [["-0.5", "1"], ["0", "1"], ["0.5", "1.5"], ["0", "0.5"]])
        self.assertEqual([chart._hit_token(hit) for hit in chart.hits], ["b-1", "b0", "b+1", "b0"])
        self.assertEqual(chart._bombs(), [])
        found, _ = P.check_scene(FakeScene(chart), paths(), 120, moving=False)
        self.assertEqual(found, [])
        # The old meaning of b-1: grid column -1, three metres out. It flies straight past.
        chart.foe(40, 1, 0, "b", "M", "bomb", dy=1.0)
        problem, = chart._bombs()
        self.assertIn("20.00s: a flying bomb passes 3.0 m", problem)
        found, _ = P.check_scene(FakeScene(chart), paths(), 120, moving=False)
        self.assertEqual([(f.verdict, f.kind) for f in found], [(P.MUST_FIX, "never reaches")])
        self.assertGreater(found[0].depth, BOMB_REACH)
        # Turned toward the rail, as the built-in charts turn their few off-centre bombs, it comes at the player.
        aimed = Chart(120, 0.0, 60)
        aimed.foe(40, 1, 0, "b", "M", "bomb", dy=1.0, yaw=180 + 14)
        self.assertEqual(aimed._bombs(), [])

    def test_a_bomb_line_names_its_lane(self):
        chart = Chart(120, 0.0, 60)
        chart.phrase(20, "b-1 b+1")
        names = [identity(target, float(row["time"]), 120)["token"] for row in chart.beat_data()
                 for target in row["targets"]]
        self.assertEqual(names, ["b-1", "b+1"])


if __name__ == "__main__":
    unittest.main()
