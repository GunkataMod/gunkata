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
    from tools.check_sightlines import (ACCEPTABLE, KIND_LETTERS, MUST_FIX, SEQUENCE_NAMES, GeometryIndex, MeshBatch,
                                        _judge, _landmark_names, _severity, _visibility, check, describe, identity,
                                        main as sightlines_main)
    from gunkata.chartkit import KINDS, SEQUENCES, Chart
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

    def test_a_see_through_pane_hides_nothing_and_a_solid_one_does(self):
        from gunkata.modelkit import BODY, Node, prop
        from tools.preview_scene import all_signals, matrix, parse_node

        def scene(material):
            node = Node("Pane")
            node.shape(material).box((0, 2.0, 0), (3.0, 4.0, .03))
            model = parse_node(prop(node.name, node)["object"])

            class Placed:
                world = []
                placements = [(node.name, np.array([0, 0, 6.0]), matrix((0, 0, 6.0), (0, 0, 0, 1), (1, 1, 1)), model,
                               tuple(all_signals(model)), [(-1e9, 1e9)])]

                def geometry(self, at, reference_z):
                    return iter(())
            return Placed()

        eye, enemy = np.array([0, 1.65, 0]), np.array([0, 1.04, 12])
        self.assertEqual(GeometryIndex(scene(BODY)).between(eye, enemy, 0, 0)["object"], "Pane")
        for material in ("(DoNotEdit)LiveMat_Glass_LaserWall", "(DoNotEdit)LiveMat_Additive_LaserGlow"):
            self.assertIsNone(GeometryIndex(scene(material)).between(eye, enemy, 0, 0), material)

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


    def test_a_line_names_the_enemy_as_the_chart_wrote_it(self):
        self.assertEqual(KIND_LETTERS, {name: letter for letter, name in KINDS.items()})
        self.assertEqual(SEQUENCE_NAMES, {name: short for short, name in SEQUENCES.items()})
        chart = Chart(150, 0.0, 60)         # at 150 BPM a pop-in is written two beats early: 0.8 s
        chart.phrase(8, "nF-2^ t+1 s-- m+:rideBeat cN0:bsE")
        chart.foe(20, 1, 0, "n", seq="bs", dx=1.35, dz=-2)
        found = [identity(target, float(row["time"]), 150) for row in chart.beat_data() for target in row["targets"]]
        self.assertEqual(sorted((who["written"], who["token"]) for who in found),
                         [(3.2, "nF-2^"), (3.6, "t+1"), (4.0, "s--"), (4.4, "m+:rideBeat"), (4.8, "cN0:bsE"),
                          (8.0, "n+1:bs (dx=1.35, dz=-2)")])
        raised = next(who for who in found if who["token"] == "nF-2^")
        self.assertEqual((raised["column"], raised["row"], raised["x"], raised["height"], raised["sequence"]),
                         (-2, 1, -6.0, 4.0, "BeatSpawn_Stationary"))

    def test_a_lean_past_an_obstacle_is_acceptable_and_everything_else_is_must_fix(self):
        def hit(name, middle):
            return {"object": name, "distance": 3.0, "point": [0, 1, 3], "middle": middle}

        def sample(hits, lean_clear=(), leaning=0.0, lean=True):
            eyes = {"left": {"torso": hits[0], "head": hits[1]}, "right": {"torso": hits[2], "head": hits[3]}}
            result = {"visibility": _severity(eyes), "eyes": eyes, "support": {"object": "Floor"},
                      "player_lean": leaning}
            if lean:
                result["lean"] = {side: {"visibility": "clear" if side in lean_clear else "blocked"}
                                  for side in ("left", "right")}
            return result

        left_pillar, wall = hit("ShellHotelPillar", -.375), hit("SaloonFront", 6.0)
        # On the open side of a pillar on the left half: the lean to the right, away from it, shows the enemy.
        (verdict, text), = _judge(sample([left_pillar, left_pillar, None, None], ["right"]), .4)
        self.assertEqual(verdict, ACCEPTABLE)
        self.assertIn("clear with a right lean", text)
        # The same enemy seen only by leaning toward the pillar is not the idiom.
        (verdict, text), = _judge(sample([left_pillar, left_pillar, None, None], ["left"]), .4)
        self.assertEqual(verdict, MUST_FIX)
        self.assertIn("toward the obstacle", text)
        # Hidden from the upright eyes is a fault even where a lean would uncover it, and the line says why...
        (verdict, text), = _judge(sample([left_pillar] * 4, ["right"]), .4)
        self.assertEqual(verdict, MUST_FIX)
        self.assertTrue(text.startswith("hidden by ShellHotelPillar [4/4 rays]; a right lean uncovers it, but upright"))
        # ...unless the player is at that pillar and already leaning that way.
        (verdict, text), = _judge(sample([left_pillar] * 4, ["right"], leaning=.2), .4)
        self.assertEqual(verdict, ACCEPTABLE)
        # Scenery asks for no lean, and with no --lean nothing can be called acceptable.
        self.assertEqual(_judge(sample([wall, wall, None, None], ["left"]), .4)[0][0], MUST_FIX)
        (verdict, text), = _judge(sample([left_pillar, left_pillar, None, None], lean=False), 0)
        self.assertEqual(verdict, MUST_FIX)
        self.assertIn("--lean 0.4", text)
        emerging = sample([wall, wall, None, None])
        emerging["moment"] = "appears"
        self.assertEqual(_judge(emerging, .4)[0][0], "emerges")
        emerging["moment"] = "due"
        self.assertEqual(_judge(emerging, .4)[0][0], MUST_FIX)
        floating = sample([None] * 4)
        floating["support"] = None
        self.assertEqual(_judge(floating, .4), [(MUST_FIX, "floating: no surface at feet")])
        self.assertEqual(_judge(sample([None] * 4), .4), [])

    def test_report_sorts_hidden_floating_and_run_in_enemies_and_sets_the_exit_status(self):
        def plane(corners):
            a, b, c, d = (np.asarray(corner, dtype=float) for corner in corners)
            return np.asarray([(a, b, c), (a, c, d)])

        chart = Chart(120, 0.0, 30)
        chart.phrase(12, "n0&n+2&n-2 . . . |C")       # the centre runner stands behind the pillar four beats on
        chart.phrase(24, "n-1^! . m- . b0")            # nothing under the raised one; riders and bombs may fly
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "sight.zip"
            path.write_bytes(build_scene(chart.draft([("Steady", 0, 30)]), title="Sight fixture",
                                         audio=ogg_identification_fixture(30)))

            def street(wall_x):
                geometry = GeometryIndex(Scene(path))
                geometry.store(MeshBatch.from_faces("Floor", plane([(-30, 0, 0), (30, 0, 0), (30, 0, 120), (-30, 0, 120)])))
                geometry.store(MeshBatch.from_faces("SaloonFront", plane([(wall_x, 0, 0), (wall_x, 6, 0),
                                                                          (wall_x, 6, 120), (wall_x, 0, 120)])))
                return geometry

            # A street whose right-hand fronts stand 7 m out: column +2 (x = 6) is in the street, but its
            # runner starts further out, behind the front. The synthetic default sequence of the tests
            # spawns 0.3375 s and 1.35 m back; the game's own spawns 1.25 s and 5 m back, at x = 11.
            report = check(path, lean=.4, geometry=street(7))
            by_token = {row["token"]: row for row in report["targets"]}
            self.assertEqual({token: row["verdict"] for token, row in by_token.items()},
                             {"n0": MUST_FIX, "n+2": "clear", "n-2": "clear", "n-1^": MUST_FIX,
                              "m-": "clear", "b0": "clear"})
            self.assertEqual((by_token["n-1^"]["written"], by_token["n-1^"]["time"]), (12.0, 11.5))
            self.assertEqual(by_token["n+2"]["run_in"]["start"], [7.35, 0.0, 30.0])
            self.assertEqual(by_token["n+2"]["run_in"]["objects"], ["SaloonFront"])
            self.assertIsNone(by_token["n-2"]["run_in"])
            self.assertEqual((report["must_fix"], report["acceptable"], report["run_ins"]), (2, 0, 1))
            head, *lines = describe(report)
            self.assertIn("2 must fix, 0 acceptable, 4 clear; 1 run-ins to check", head)
            self.assertEqual([line.split(" due at")[0].split(" appears at")[0].split(" starts at")[0]
                              .split(" body:")[0] for line in lines], [
                "MUST FIX      6.00s n0 (Normal, column 0, Middle, __DefaultEnemySequence)",
                "MUST FIX      6.00s n0 (Normal, column 0, Middle, __DefaultEnemySequence)",
                "RUN-IN        6.00s n+2 (Normal, column +2, Middle, __DefaultEnemySequence)",
                "MUST FIX     12.00s n-1^ (Normal, column -1, 4 m up, Middle, BeatSpawn_Stationary; appears 11.50s)"])
            self.assertIn("hidden by ObstacleSidestep [4/4 rays]", lines[0])
            self.assertIn("body: 0% of him visible when due (under 50%), hidden by ObstacleSidestep", lines[1])
            self.assertEqual((report["body_must_fix"], report["body_warn"]), (1, 0))
            lines.pop(1)
            self.assertRegex(lines[1], r"starts at x \+7\.3 m, 0\.33\d s before it arrives, hidden by SaloonFront$")
            self.assertIn("floating: no surface at feet", lines[2])
            self.assertFalse(any("hidden" in line and "visible" in line for line in lines))
            # With the fronts 12 m out the runner starts in the open.
            self.assertEqual(check(path, lean=.4, geometry=street(12))["run_ins"], 0)

            # The command exits 1 while anything must be fixed (this fixture has no floor of its own).
            import contextlib, io, sys
            argv, sys.argv = sys.argv, ["check_sightlines.py", str(path), "--lean", "0.4"]
            try:
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(sightlines_main(), 1)
            finally:
                sys.argv = argv
            self.assertIn("A level passes when it has no MUST FIX line", out.getvalue())

    def test_the_body_share_sees_a_head_over_a_lip_a_doorway_jamb_and_glass(self):
        from gunkata.modelkit import Node, prop
        from tools.check_sightlines import WARN, body_findings, body_measure, body_points
        from tools.preview_scene import all_signals, matrix, parse_node

        def box(lo, hi):
            return np.asarray(Scene._box(lo, hi), dtype=float)

        def scene(parts, panes=(), glass_solid=False):
            placed = []
            for name, centre, size in panes:
                node = Node(name)
                node.shape("(DoNotEdit)LiveMat_Glass_LaserWall").box((0, 0, 0), size)
                model = parse_node(prop(node.name, node)["object"])
                placed.append((name, np.array(centre), matrix(centre, (0, 0, 0, 1), (1, 1, 1)), model,
                               tuple(all_signals(model)), [(-1e9, 1e9)]))

            class Built:
                world = [(box(lo, hi), "body", name) for name, lo, hi in parts]
                placements = placed

                def geometry(self, at, reference_z):
                    return iter(())
            return GeometryIndex(Built(), glass_solid=glass_solid)

        def judged(geometry, feet):
            due, = body_measure(geometry.blockers, [("Normal", np.array(feet, float), 0.0)])
            return due, body_findings(None, due)

        # The one-hit henchman's 15 points: 0.1 to 1.7 m above his feet, 0.22 m either side across the line of sight.
        points = body_points("Normal", np.array([0, 4.0, 11]), np.array([0, 1.65, 0]))
        self.assertEqual(points.shape, (15, 3))
        np.testing.assert_allclose(sorted(set(np.round(points[:, 1], 3))), [4.1, 4.5, 4.9, 5.3, 5.7])
        np.testing.assert_allclose(sorted(set(np.round(points[:, 0], 3))), [-.22, 0, .22])

        slab = ("Ledge", (-3, 3.7, 10), (3, 4.0, 16))          # a ledge 4 m up, its front edge 10 m down the lane
        lip = ("Lip", (-3, 4.0, 9.9), (3, 5.2, 10.0))           # a 1.2 m parapet along that edge
        # Behind the lip only his head shows: the torso-and-head rays pass him, the body share does not.
        geometry = scene([slab, lip])
        self.assertEqual(_severity(_visibility(geometry, np.array([0, 4.0, 11]), 0, 0, 1.65, 0)), "partial")
        due, found = judged(geometry, (0, 4.0, 11))
        self.assertEqual(due["share"], .2)
        self.assertEqual(set(due["hidden_by"]), {"Lip", "Ledge"})     # the lowest rays meet the ledge's front
        self.assertIsNone(due["lean"])                          # scenery asks for no lean
        (verdict, text), = found
        self.assertEqual(verdict, MUST_FIX)
        self.assertTrue(text.startswith("body: 20% of him visible when due (under 50%), hidden by "), text)
        # At the front edge of a ledge with no lip he is seen whole.
        due, found = judged(scene([slab]), (0, 4.0, 10.2))
        self.assertEqual((due["share"], found), (1.0, []))
        # On the ground in a doorway, the jamb nearer the lane clips one side of him: a WARN, not a MUST FIX.
        due, found = judged(scene([("DoorJamb", (2.85, 0, 10.9), (3.5, 3, 11.0))]), (3, 0, 12))
        self.assertEqual(due["share"], .67)
        self.assertEqual([verdict for verdict, _ in found], [WARN])
        # Behind a pane of see-through glass he is seen whole, and the same pane drawn solid hides him.
        pane = [("GlassLip", (0, 4.6, 10.12), (6, 1.2, .04))]
        due, found = judged(scene([slab], pane), (0, 4.0, 10.25))
        self.assertEqual((due["share"], found), (1.0, []))
        self.assertLess(judged(scene([slab], pane, glass_solid=True), (0, 4.0, 10.25))[0]["share"], .5)
        # Even 1 m back from the edge the ledge's own front takes his feet.
        self.assertEqual(judged(scene([slab]), (0, 4.0, 11))[0]["share"], .8)
        # Appearance alone never makes a MUST FIX: under half when he appears and whole when due is a WARN.
        hidden, whole = {"share": .2, "hidden_by": ["Lip"], "lean": None}, {"share": 1.0, "hidden_by": [], "lean": None}
        self.assertEqual([verdict for verdict, _ in body_findings(hidden, whole)], [WARN])
        # A share stopped only by one of the game's pillars is judged at the lean past it, as the torso and head are.
        pillar = {"share": .2, "hidden_by": ["ShellPillar"], "lean": .93}
        self.assertEqual([verdict for verdict, _ in body_findings(None, pillar)], [ACCEPTABLE])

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
