"""tools/check_staging.py on made-up scenery: each measurement on a case built for it. No game data."""
from importlib.util import find_spec
import json
import math
from pathlib import Path
import unittest

QA = bool(find_spec("numpy") and find_spec("scipy"))
if QA:
    import numpy as np

    from tools import check_staging as cs

REFERENCE = Path(__file__).resolve().parent.parent / "tools" / "official_study" / "layout_reference.json"


def box(lo, hi):
    """Twelve triangles of an axis-aligned box."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    c = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    quads = ((0, 1, 2, 3), (5, 4, 7, 6), (4, 0, 3, 7), (1, 5, 6, 2), (3, 2, 6, 7), (4, 5, 1, 0))
    return np.array([(c[q[0]], c[q[i]], c[q[i + 1]]) for q in quads for i in (1, 2)], float)


def ground(grid, length=120.0):
    grid.mark(box((-16, -.2, -10), (16, 0, length)), "ground")


def enemy(cue=10.0, column=1, row=0, sequence="Stand", table=None, offset=(0, 0, 0, 0, 1, 0, 0)):
    return cs.make_enemy(cue, "Normal", column, row, "Middle", list(offset), sequence, table or {})


def measured(grid, *enemies):
    for e in enemies:
        cs.stand(grid, e)
    for e in enemies:
        cs.measure(grid, e)
    return enemies


@unittest.skipUnless(QA, "Desktop QA dependencies are optional.")
class StandTests(unittest.TestCase):
    """What a raised enemy (column +1, row 1: x 3, y 4, z 42 at a cue of 10 s) stands on."""

    def setUp(self):
        self.grid = cs.Grid(120)
        ground(self.grid)
        self.e = enemy(column=1, row=1)
        self.assertTrue(self.e.raised)

    def kind(self):
        measured(self.grid, self.e)
        return self.e.facts["stand"]

    def test_a_deck_on_a_thin_pole_is_a_bare_pad(self):
        self.grid.mark(box((2.25, 3.8, 41.5), (3.75, 4.0, 42.5)), "PerchHotel4")
        self.grid.mark(box((2.9, 0, 42.4), (3.1, 3.8, 42.6)), "PerchHotel4")
        self.assertEqual(self.kind(), "pole-pad")
        self.assertTrue(self.e.facts["bare_pad"])
        self.assertEqual(self.e.facts["stand_on"], "PerchHotel4")

    def test_a_slab_in_mid_air_is_a_floating_pad(self):
        self.grid.mark(box((2.25, 3.5, 41.25), (3.75, 4.0, 42.75)), "Slab")
        self.assertEqual(self.kind(), "floating-pad")

    def test_the_same_slab_against_a_wall_reads_as_part_of_it(self):
        self.grid.mark(box((2.25, 3.5, 41.25), (3.75, 4.0, 42.75)), "Slab")
        self.grid.mark(box((4.6, 0, 36), (6.6, 9, 48)), "Tower")         # 0.85 m behind the slab
        self.assertEqual(self.kind(), "slab")
        self.assertFalse(self.e.facts["bare_pad"])

    def test_a_balcony_on_a_building_that_rises_past_it_is_a_ledge(self):
        self.grid.mark(box((4.0, 0, 34), (9.0, 10, 50)), "Building")
        self.grid.mark(box((2.0, 3.6, 34), (4.0, 4.0, 50)), "Building")
        self.assertEqual(self.kind(), "ledge")

    def test_a_roof_with_nothing_above_is_a_top(self):
        self.grid.mark(box((1.5, 0, 36), (8.0, 4.0, 48)), "Block")
        self.assertEqual(self.kind(), "top")

    def test_a_deck_across_the_lane_is_a_bridge(self):
        e = enemy(column=0, row=1)
        self.grid.mark(box((-6, 3.6, 40.5), (6, 4.0, 43.5)), "Bridge")
        for x in (-6.5, 5.5):
            self.grid.mark(box((x, 0, 40.5), (x + 1, 3.6, 43.5)), "Bridge")
        measured(self.grid, e)
        self.assertEqual(e.facts["stand"], "bridge")

    def test_nothing_under_the_feet(self):
        self.assertEqual(self.kind(), "none")


@unittest.skipUnless(QA, "Desktop QA dependencies are optional.")
class AppearanceTests(unittest.TestCase):
    """A ground enemy at column +1 (x 3) appearing 12 m ahead of the player."""

    def setUp(self):
        self.grid = cs.Grid(120)
        ground(self.grid)

    def test_appearing_in_the_open_is_out_of_nothing(self):
        e, = measured(self.grid, enemy())
        self.assertTrue(e.facts["nothing"])
        self.assertIsNone(e.facts["near_spawn"])

    def test_a_wall_beside_it_is_something_to_come_out_of(self):
        self.grid.mark(box((4.0, 0, 40), (5.0, 3.0, 45)), "Wall")
        e, = measured(self.grid, enemy())
        self.assertFalse(e.facts["nothing"])
        self.assertLessEqual(e.facts["near_spawn"], 1.5)

    def test_a_thin_post_or_a_perch_pole_is_not(self):
        self.grid.mark(box((4.0, 0, 41.9), (4.15, 4.0, 42.05)), "LampPost")
        e, = measured(self.grid, enemy())
        self.assertTrue(e.facts["nothing"])

    def test_a_kerb_lower_than_a_metre_is_not(self):
        self.grid.mark(box((4.0, 0, 38), (5.0, .4, 46)), "Kerb")
        e, = measured(self.grid, enemy())
        self.assertTrue(e.facts["nothing"])

    def test_a_runner_that_starts_behind_a_wall_is_hidden_when_it_appears(self):
        # Runs 4 m from x 7 to x 3 in one second; a wall between the eye and its start hides it.
        table = {"Run": ([(0.0, 1.0, np.array([4.0, 0, 0]), np.array([0.0, 0, 0]))], 1.0)}
        e = enemy(sequence="Run", table=table, offset=(0, 0, 0, 0, 0, 0, 1))
        self.assertAlmostEqual(e.spawn[0], 7.0)
        self.grid.mark(box((4.5, 0, 36), (5.0, 3.0, 40)), "Wall")
        measured(self.grid, e)
        self.assertGreaterEqual(e.facts["hidden"], .67)
        self.assertFalse(e.facts["nothing"])
        self.assertAlmostEqual(e.facts["run"], 4.0)

    def test_far_appearances_and_drops_are_not_out_of_nothing(self):
        far = cs.make_enemy(10.0, "Normal", 1, 0, "Far", [0, 0, 0, 0, 1, 0, 0], "Stand", {})
        table = {"Drop": ([(0.0, 1.0, np.array([0, 4.0, 0]), np.array([0.0, 0, 0]))], 1.0)}
        drop = enemy(sequence="Drop", table=table)
        measured(self.grid, far, drop)
        self.assertFalse(far.facts["nothing"])
        self.assertFalse(drop.facts["nothing"])


@unittest.skipUnless(QA, "Desktop QA dependencies are optional.")
class StretchTests(unittest.TestCase):
    def test_windows_count_buildings_but_not_bare_pads(self):
        grid = cs.Grid(60)
        ground(grid, 60)
        grid.mark(box((3, 0, 0), (9, 6, 20)), "Building")          # the first 20 m have a building on the right
        e = enemy(cue=10.0, column=1, row=1)                       # a perch further on, at z 42
        grid.mark(box((2.25, 3.8, 41.5), (3.75, 4.0, 42.5)), "Perch")
        grid.mark(box((2.9, 0, 42.4), (3.1, 3.8, 42.6)), "Perch")
        measured(grid, e)
        wins = cs.windows(grid, 60)
        self.assertGreater(wins[0]["fill9"], .2)
        self.assertEqual(wins[4]["fill9"], 0.0)

    def test_barren_needs_a_long_empty_stretch(self):
        wins = [{"z": z, "t": z / 3, "fill9": 0.0 if 30 <= z < 120 else .4, "roof": 0.0} for z in range(0, 150, 10)]
        found = cs.barren(wins, [], .017, 10.0)
        self.assertEqual(len(found), 1)
        start, end, count = found[0]
        self.assertGreater(end - start, 10.0)
        self.assertEqual(cs.barren(wins, [], .017, 60.0), [])

    def test_lonely_flags_enemies_standing_in_empty_space(self):
        grid = cs.Grid(200)
        ground(grid, 200)
        crowd = [enemy(cue=t, column=c) for t in range(5, 40, 2) for c in (-1, 1)]
        measured(grid, *crowd)
        wins = cs.windows(grid, 200)
        found = cs.lonely(wins, crowd, 10.0)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0][2], found[0][3])
        # The same crowd with walls along both sides is not lonely.
        for x in (-5.0, 4.0):
            grid.mark(box((x, 0, 0), (x + 1, 3, 200)), "Wall")
        measured(grid, *crowd)
        self.assertEqual(cs.lonely(cs.windows(grid, 200), crowd, 10.0), [])


@unittest.skipUnless(QA, "Desktop QA dependencies are optional.")
class ReferenceTests(unittest.TestCase):
    def test_kind_bounds_out_of_nothing(self):
        report = {"reference": {"spread": {}}, "signature": {"out of nothing share": .5}}
        self.assertIn("out of nothing share", cs.too_far(report))
        report["level_kind"] = "open"
        self.assertNotIn("out of nothing share", cs.too_far(report))
        report["level_kind"] = "built"
        self.assertIn("out of nothing share", cs.too_far(report))

    def test_the_reference_holds_aggregates_for_every_signature_number(self):
        ref = json.loads(REFERENCE.read_text())
        self.assertEqual(set(ref), {"about", "levels", "spread", "barren_fill", "raised_stand_share"})
        grid = cs.Grid(60)
        ground(grid, 60)
        e, = measured(grid, enemy())
        sig = cs.signature([e], cs.windows(grid, 60), .5, 20.0)
        self.assertLessEqual(set(sig), set(ref["spread"]))
        for low, mid, high in ref["spread"].values():
            self.assertTrue(low <= mid <= high)
        self.assertTrue(all(isinstance(v, float) for v in ref["raised_stand_share"].values()))

    def test_the_report_names_each_finding(self):
        grid = cs.Grid(60)
        ground(grid, 60)
        pad = enemy(column=1, row=1)
        grid.mark(box((2.25, 3.8, 41.5), (3.75, 4.0, 42.5)), "PerchGrid4")
        grid.mark(box((2.9, 0, 42.4), (3.1, 3.8, 42.6)), "PerchGrid4")
        loner = enemy(cue=12.0, column=-1)
        measured(grid, pad, loner)
        wins = cs.windows(grid, 60)
        report = {"enemies": [pad, loner], "windows": wins, "barren": [(0.0, 20.0, 2)], "lonely": [],
                  "signature": cs.signature([pad, loner], wins, None, 20.0), "reference": {"spread": {}}}
        text = cs.describe(report)
        self.assertIn("WARN perch", text)
        self.assertIn("PerchGrid4", text)
        self.assertIn("WARN nothing  12.00s", text)
        self.assertIn("WARN barren", text)
        self.assertIn("1 of 1 raised enemies on bare pads", text)


if __name__ == "__main__":
    unittest.main()
