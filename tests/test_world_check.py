"""tools/check_world.py: each check flags a made-up fault and passes the same scene without it. No game data."""
from importlib.util import find_spec
import itertools
import math
import unittest

QA = bool(find_spec("numpy") and find_spec("PIL") and find_spec("scipy"))
if QA:
    import numpy as np

    from gunkata.modelkit import BODY, Node, prop
    from tools import check_world as W
    from tools.preview_scene import all_signals, matrix, parse_node


def placed(node, x=0.0, y=0.0, z=0.0, windows=((-math.inf, math.inf),)):
    model = parse_node(prop(node.name, node)["object"])
    return (node.name, np.array([x, y, z]), matrix((x, y, z), (0, 0, 0, 1), (1, 1, 1)), model,
            tuple(all_signals(model)), list(windows))


class FakeScene:
    def __init__(self, placements, events=(), duration=60.0, rows=(), colors=(), obstacle_set=None):
        self.placements = list(placements)
        self.events = dict(events)
        self.duration = duration
        self.world = []
        self.models = {item[0]: item[3] for item in self.placements}
        self.beat_data = list(rows)
        self.colors = list(colors)
        self.level = {"songLength": duration}
        if obstacle_set:
            self.level["obstacleSet"] = obstacle_set


def checker(scene):
    world = W.WorldCheck.__new__(W.WorldCheck)
    world.scene, world.allow, world.animated_detached, world.findings, world._static = scene, (), False, [], None
    return world


def rider(distance, start=1.0, end=31.0, height=20.0):
    """A plate that keeps pace with the player `distance` metres ahead and `height` up, from `start` to `end`."""
    root = Node("Sky")
    ride = root.child("SkyRide", at=(0, -90, 0))
    ride.shape(BODY).box((0, height, distance), (4.0, 1.0, .2))
    travel = (end - start) * 3.0
    ride.tween("SkyRides", [("T", (0, -90, 0), (0, 0, -travel), .01), ("T", (0, 0, -travel), (0, 0, 0), end - start - .02)])
    return placed(root, z=end * 3.0), {"SkyRides": [start]}


def tower(z, height):
    node = Node(f"Tower{z:g}")
    node.shape(BODY).box((0, height / 2, 0), (2.0, height, 2.0))
    return placed(node, x=0.0, z=z)


@unittest.skipUnless(QA, "Desktop QA dependencies are optional.")
class WorldCheckTests(unittest.TestCase):
    def test_a_part_that_keeps_pace_is_found_from_its_tween(self):
        sky, events = rider(30.0)
        found = W.rides(FakeScene([sky], events))
        self.assertEqual([(r.node, round(r.start, 2), round(r.end, 2)) for r in found], [("SkyRide", 1.01, 30.99)])
        # The same plate moving at 2 m/s does not ride.
        slow = Node("Slow")
        part = slow.child("SlowPart")
        part.shape(BODY).box((0, 0, 0), (1, 1, 1))
        part.tween("Go", [("T", (0, 0, 0), (0, 0, 20), 10.0)])
        self.assertEqual(W.rides(FakeScene([placed(slow)], {"Go": [1.0]})), [])

    def test_draw_depth_flags_a_rider_past_47_m_and_passes_one_at_32(self):
        for distance, verdicts in ((55.0, [W.MUST_FIX]), (32.0, [])):
            sky, events = rider(distance)
            world = checker(FakeScene([sky], events))
            world.depth()
            self.assertEqual([f.verdict for f in world.findings if f.check == "depth"], verdicts, distance)

    def test_draw_depth_notes_a_still_prop_never_within_reach(self):
        far = Node("FarHill")
        far.shape(BODY).box((0, 5, 0), (10, 10, 10))
        world = checker(FakeScene([placed(far, x=80.0, z=30.0), tower(60.0, 4.0)]))
        world.depth()
        self.assertEqual([(f.subject, f.verdict) for f in world.findings], [("FarHill", W.NOTE)])

    def test_scenery_that_passes_through_a_rider_is_a_crossing(self):
        sky, events = rider(20.0, height=6.0)
        for height, crossed in ((10.0, True), (3.0, False)):
            world = checker(FakeScene([sky, tower(60.0, height)], events))
            world.rides()
            warns = [f for f in world.findings if f.verdict == W.WARN]
            self.assertEqual(bool(warns), crossed, height)
            if crossed:
                self.assertEqual(warns[0].other, "Tower60")
                self.assertAlmostEqual(warns[0].at, (60.0 - 20.0) / 3.0, delta=.5)
        # The level's code can allow it, with a reason.
        world = checker(FakeScene([sky, tower(60.0, 10.0)], events))
        world.allow = (("rides", "Sky/SkyRide", "a test"),)
        world.rides()
        self.assertEqual({f.verdict for f in world.findings}, {W.ALLOWED})

    def test_a_part_that_stands_off_its_body_is_detached(self):
        def box(centre, size):
            c, h = np.array(centre, float), np.array(size, float) / 2
            v = [c + h * np.array(k) for k in itertools.product((-1, 1), repeat=3)]
            faces = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1),
                     (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
            return np.array([[v[i] for i in f] for f in faces])

        mast = box((0, 2, 0), (.2, 4, .2))
        dish_on = box((0, 4.2, 0), (1, .4, 1))           # sits on the mast's top
        dish_off = box((0, 4.55, 0), (1, .4, 1))         # 0.35 m above it, as in the headset
        self.assertEqual(W.detached_parts(np.concatenate([mast, dish_on])), [])
        (gap, _, count, _), = W.detached_parts(np.concatenate([mast, dish_off]))
        self.assertAlmostEqual(gap, .35, places=2)
        self.assertEqual(count, 12)
        # A beam through a post touches it.
        self.assertEqual(W.detached_parts(np.concatenate([mast, box((0, 2, 0), (2, .2, .2))])), [])

    def test_dead_air_at_the_end_warns_above_twelve_seconds(self):
        rows = [{"time": 50.0, "targets": [{}], "obstacles": []}]
        for duration, verdict in ((62.1, W.WARN), (57.5, W.NOTE), (52.0, W.NOTE)):
            # The last colour cue fades until the end: it counts from its start.
            colors = [{"secondsStart": 40.0, "transitionTime": duration - 40.0}]
            world = checker(FakeScene([], {"Last": [49.0]}, duration=duration, rows=rows, colors=colors))
            world.ending()
            (finding,) = world.findings
            self.assertEqual(finding.verdict, verdict)
            self.assertAlmostEqual(finding.data["dead_air"], duration - 50.0)


    # ---- what stands over each obstacle (mod-kit builds: the game's obstacles are invisible)
    CUE = 10.0                                      # the obstacle's centre is at z = 10 x 3 + 0.5

    def cover(self, placements, rows, events=(), obstacle_set="Hidden"):
        world = checker(FakeScene(placements, events, rows=rows, obstacle_set=obstacle_set))
        world.cover()
        return world.findings

    def pillar_row(self):
        return [{"time": self.CUE, "targets": [], "obstacles": [{"type": "Sidestep", "placement": "Right"}]}]

    def pillar_shell(self, name="Shell", x=.375, wide=.75):
        node = Node(name)
        node.shape(BODY).box((0, 2.0, 0), (wide, 4.0, .75))
        return placed(node, x=x, z=self.CUE * 3.0 + .5)

    def verdicts(self, findings):
        return sorted((f.check, f.verdict) for f in findings)

    def test_an_obstacle_with_its_shell_over_it_is_covered(self):
        self.assertEqual(self.verdicts(self.cover([self.pillar_shell()], self.pillar_row())), [("cover", W.NOTE)])
        # A bar and its posts, each exactly the collider's size.
        bar = Node("BarShell")
        bar.shape(BODY).box((0, 1.375 + .375, 0), (4.0, .75, .75))
        for x in (-1.625, 1.625):
            bar.shape(BODY).box((x, 1.0, 0), (.75, 2.0, .75))
        rows = [{"time": self.CUE, "targets": [], "obstacles": [{"type": "LimboShort"}]}]
        self.assertEqual(self.verdicts(self.cover([placed(bar, z=self.CUE * 3.0 + .5)], rows)), [("cover", W.NOTE)])

    def test_a_see_through_pane_over_an_obstacle_is_cover(self):
        # The player sees a pane of glass or of added light: it marks the obstacle as well as a solid shell does.
        for material in ("(DoNotEdit)LiveMat_Glass_LaserWall", "(DoNotEdit)LiveMat_Additive_LaserGlow"):
            node = Node("ShellPane")
            node.shape(material).box((0, 2.0, 0), (.75, 4.0, .75))
            pane = placed(node, x=.375, z=self.CUE * 3.0 + .5)
            self.assertEqual(self.verdicts(self.cover([pane], self.pillar_row())), [("cover", W.NOTE)], material)

    def test_an_obstacle_with_nothing_over_it_is_bare(self):
        for placements in ([], [self.pillar_shell(x=1.4)]):          # nothing at all, or a prop beside the collider
            findings = self.cover(placements, self.pillar_row())
            (bare,) = [f for f in findings if f.check == "bare"]
            self.assertEqual(bare.verdict, W.MUST_FIX)
            self.assertAlmostEqual(bare.at, self.CUE)
            self.assertEqual(bare.data["covered"], 0.0)
        # The level's code can allow it, by the obstacle or by the part over it.
        world = checker(FakeScene([], rows=self.pillar_row(), obstacle_set="Hidden"))
        world.allow = (("bare", "Sidestep Right at 10.00s", "a test"),)
        world.cover()
        self.assertEqual([f.verdict for f in world.findings if f.check == "bare"], [W.ALLOWED])

    def test_a_prop_that_arrives_just_before_contact_is_late(self):
        root = Node("Drop")
        body = root.child("DropBody", at=(0, 30, 0))                  # rests 30 m up
        body.shape(BODY).box((0, 2.0, 0), (.75, 4.0, .75))
        body.tween("DropFalls", [("T", (0, 30, 0), (0, 0, 0), .2)])
        prop_ = placed(root, x=.375, z=self.CUE * 3.0 + .5)
        for fired, verdicts in ((self.CUE - .4, [("cover", W.NOTE), ("late", W.WARN)]),
                                (self.CUE - 2.0, [("cover", W.NOTE)]),
                                (self.CUE + .5, [("bare", W.MUST_FIX), ("cover", W.NOTE)])):
            self.assertEqual(self.verdicts(self.cover([prop_], self.pillar_row(), {"DropFalls": [fired]})), verdicts, fired)

    def test_a_prop_wider_than_its_collider_on_the_open_side_is_a_note(self):
        # The pillar stands right of centre: the player passes on its left. Round limbs within 12 cm are fine.
        for wide, x, noted in ((.95, .375, False), (1.4, .375 - .325, True), (1.4, .375 + .325, False)):
            findings = self.cover([self.pillar_shell(wide=wide, x=x)], self.pillar_row())
            self.assertEqual(any(f.check == "oversize" for f in findings), noted, (wide, x))
            self.assertFalse([f for f in findings if f.verdict in (W.MUST_FIX, W.WARN)], (wide, x))

    def test_a_stock_build_is_not_checked_for_cover(self):
        (finding,) = self.cover([], self.pillar_row(), obstacle_set="Rocks")
        self.assertEqual((finding.check, finding.verdict), ("cover", W.NOTE))
        self.assertIn("stock", finding.text)

    # ---- a second run from the state the first left (the fates laser panes, round 3)
    def pane(self, script, rest=1.0, z=30.0, windows=((-1, 3),)):
        """A pane on an obstacle 30 m down the lane, lit at rest (`rest`), switched by `script` on 'PaneCycles' at 5 s."""
        root = Node("Pane")
        field = root.child("PaneField", scale=rest)
        field.shape(BODY).box((0, 2.0, 0), (.75, 3.2, .03))
        field.tween("PaneCycles", script)
        return checker(FakeScene([placed(root, z=z, windows=windows)], {"PaneCycles": [5.0]}, duration=40.0))

    def replay(self, world):
        world.replay()
        return [f for f in world.findings if f.verdict != W.NOTE]

    def test_a_pane_that_ends_the_run_out_is_missing_on_a_replay(self):
        lit, off = (1, 1, 1), (1, .001, 1)
        (finding,) = self.replay(self.pane([("W", 2.0), ("S", lit, off, .04)]))
        self.assertEqual((finding.check, finding.verdict, finding.subject), ("replay", W.MUST_FIX, "Pane/PaneField"))
        self.assertIn("hidden on a replay", finding.text)
        self.assertAlmostEqual(finding.data["until"], 7.0)       # the second run shows it out until its step comes
        self.assertEqual(finding.at, 0.0)

    def test_a_pane_put_back_at_the_end_is_the_same_on_every_run(self):
        lit, off = (1, 1, 1), (1, .001, 1)
        self.assertEqual(self.replay(self.pane([("W", 2.0), ("S", lit, off, .04), ("W", 1.0), ("S", off, lit, .01)])), [])
        # Node.tween's `restore` writes the same put-back.
        self.assertEqual(self.replay(self.pane([("W", 2.0), ("S", lit, off, .04)] + W_restore(lit, off))), [])

    def test_a_part_that_ends_away_from_rest_out_of_view_is_a_note(self):
        # A part that leaves the run 90 m under the ground and rests there too is not a finding; one that only
        # differs where nobody can see it before its step comes round again is a note.
        root = Node("Deep")
        part = root.child("DeepPart", at=(0, -90, 0))
        part.shape(BODY).box((0, 0, 0), (1, 1, 1))
        part.tween("DeepGoes", [("T", (0, -90, 0), (0, -80, 0), 1.0)])
        world = checker(FakeScene([placed(root, z=300.0, windows=((15, 20),))], {"DeepGoes": [90.0]}, duration=120.0))
        world.replay()
        self.assertEqual([(f.check, f.verdict) for f in world.findings], [("replay", W.NOTE)])

    def test_a_tween_still_running_at_the_end_warns(self):
        lit, off = (1, 1, 1), (1, .001, 1)
        world = self.pane([("W", 30.0), ("S", lit, off, .04), ("W", 10.0), ("S", off, lit, .01)])
        findings = self.replay(world)
        # Cut off by the end it never plays its put-back: it is out on a replay too.
        self.assertEqual(sorted((f.check, f.verdict) for f in findings), [("replay", W.MUST_FIX), ("replay", W.WARN)])
        (running,) = [f for f in findings if f.verdict == W.WARN]
        self.assertAlmostEqual(running.data["finishes"], 45.05)
        self.assertIn("past the end of the level", running.text)


    # ---- a restart part-way with the first run's scripts still running (the fates corridor, round 3 recording)
    def restart(self, world):
        world.restart()
        return [f for f in world.findings if f.verdict == W.MUST_FIX]

    def test_a_switch_after_a_long_wait_lands_in_view_after_a_restart(self):
        # Fired at 1 s, out at 4 s and lit again a second later: restarted at 2 s, the old script's switch lands
        # (4 - 2) - 1 = 1 s into the second run, when the pane 10 m ahead is in view and should be lit.
        lit, off = (1, 1, 1), (1, .001, 1)
        root = Node("Pane")
        field = root.child("PaneField")
        field.shape(BODY).box((0, 2.0, 0), (.75, 3.2, .03))
        field.tween("PaneCycles", [("W", 3.0), ("S", lit, off, .04), ("W", 1.0), ("S", off, lit, .01)])
        world = checker(FakeScene([placed(root, z=10.0)], {"PaneCycles": [1.0]}, duration=40.0))
        (finding,) = self.restart(world)
        self.assertEqual((finding.check, finding.subject), ("restart", "Pane/PaneField"))
        self.assertIn("still running", finding.text)

    def test_the_same_switch_as_its_own_event_survives_a_restart(self):
        lit, off = (1, 1, 1), (1, .001, 1)
        root = Node("Pane")
        out = root.child("PaneOut")
        out.tween("PaneOut", [("S", off, off, .01), ("W", .99), ("S", lit, lit, .01)])
        out.child("PaneField").shape(BODY).box((0, 2.0, 0), (.75, 3.2, .03))
        world = checker(FakeScene([placed(root, z=10.0)], {"PaneOut": [4.0]}, duration=40.0))
        self.assertEqual(self.restart(world), [])
        self.assertEqual([f.verdict for f in world.findings], [])          # and no script over the limit

    def test_a_long_script_is_counted(self):
        world = self.pane([("W", 3.0), ("S", (1, 1, 1), (1, .001, 1), .04)])
        world.restart()
        (warn,) = [f for f in world.findings if f.verdict == W.WARN]
        self.assertEqual(warn.data["count"], 1)
        self.assertAlmostEqual(W.script_seconds("W3;SPaneField;1,1,1;1,0.001,1;0.04;"), 3.04)

def W_restore(rest, end):
    """The steps `Node.tween(..., restore=1.0)` appends to a script that ends at `end` (scale)."""
    from gunkata.modelkit import restore_steps
    node = Node("PaneField")
    return restore_steps(node, [("S", rest, end, .04)], 1.0)


if __name__ == "__main__":
    unittest.main()
