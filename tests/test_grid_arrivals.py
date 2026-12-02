"""Grid Pursuit: how its enemies arrive, the carrier's finale and the life in the middle distance."""
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import unittest

from gunkata import grid_arrivals as arrivals
from gunkata.chartkit import SHIELD_PULL
from gunkata.grid_chase import FLYOVERS
from gunkata.grid_craft import GridPalette
from gunkata.grid_life import DECK_TOP
from gunkata.scenes import derezzed_chart, song_scene

DURATION = 105.047


def _props(stage, prefix):
    return [m for m in stage.art["propsDictionary"] if m["key"].startswith(prefix)]


def _placed(stage):
    members = [m for key in ("staticCullingRanges", "dynamicCullingRanges") for g in stage.art[key] for m in g["members"]]
    return {m["name"]: [float(v) for v in m["point"].split(",")[:3]] for m in members}


class GridArrivals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart = derezzed_chart(DURATION)
        cls.stages = {kit: song_scene("derezzed", DURATION, modkit=kit)[1] for kit in (False, True)}

    def test_every_raised_pop_in_has_a_beam_or_a_pod(self):
        raised = arrivals.spots(self.chart.beat_data())
        self.assertGreater(len(raised), 20)
        pods = self.chart.arrivals["pods"]
        for stage in self.stages.values():
            events = {name: seconds for seconds, name in stage.events}
            placed = _placed(stage)
            beams = [(events["Gunkata" + m["key"]], placed[m["key"]]) for m in _props(stage, "GridRezBeam")]
            for seconds, x, y, z in raised:
                by_pod = any(abs(seconds - p[0]) < .02 and abs(x - p[1]) < .1 for p in pods)
                # A beam strikes half a second before the figure appears, in the same moment's group.
                by_beam = any(abs(seconds - arrivals.BEAM_LEAD - cue) < .01 for cue, _ in beams)
                self.assertTrue(by_pod or by_beam, f"nothing brings the enemy at {seconds:.2f}s")
        # Wing crews stand lower than a pad and still get one.
        self.assertTrue(any(abs(y - 2.32) < .01 for _, _, y, _ in raised))

    def test_each_dropped_heavy_falls_out_of_a_pod_overhead(self):
        drops = [(float(row["time"]), t) for row in self.chart.beat_data() for t in row["targets"]
                 if t["enemySequence"] == "__RobotLand"]
        self.assertEqual([t["enemyType"] for _, t in drops], ["ChuckNorris"] * 4)
        hovering = [p for p in self.chart.arrivals["pods"] if p[4]]
        self.assertEqual(sorted(round(p[0], 2) for p in hovering), sorted(round(s, 2) for s, _ in drops))
        for seconds, x, y, z, hover, _ in hovering:
            self.assertGreaterEqual(hover, 4.4)      # the sequence starts 4.4 m above where it lands

    def test_runner_pods_land_where_the_run_starts(self):
        runners = [p for p in self.chart.arrivals["pods"] if not p[4] and not p[2]]
        self.assertEqual([p[1] for p in runners], [-11.0, 11.0])
        for seconds, *_ in runners:
            # Open before the first lean of the level's first shots is over.
            self.assertLess(seconds, 19.5)

    def test_crews_stand_on_the_wings_of_a_ship_that_has_landed(self):
        crew = sorted(self.chart.on_scenery, key=lambda spot: spot[2])
        self.assertEqual(len(crew), 4)
        for index, (x, y, z) in enumerate(crew):
            cue, bar, *_ = FLYOVERS[index // 2]
            self.assertAlmostEqual(abs(x), 3.6)          # the wing runs from 2.45 to 5.35 m out, top at 2.32 m
            self.assertAlmostEqual(y, 2.32)
            self.assertAlmostEqual(z, bar * 3 + .5 - .3, places=3)
        times = sorted(float(r["time"]) for r in self.chart.beat_data() for t in r["targets"]
                       if abs(float(t["enemyOffset"].split(",")[1]) - 2.32) < .01)
        for index, appears in enumerate(times):
            cue, bar, *_ = FLYOVERS[index // 2]
            self.assertGreater(appears, cue + 2.2 + .5)   # down and still for half a second
            self.assertLess(appears, bar - 1.0)           # and the ship does not lift until the player is under it

    def test_the_lift_is_up_and_still_before_its_squad_appears(self):
        models, active, events = arrivals.lift_deck(79.67, 251.0, GridPalette())
        script = models[0]["object"]["children"][0]["children"][-1]["components"][1]["Script"]
        import re

        # One motion on its cue, no wait, and up for good (nothing is put back after a wait: docs/worlds.md,
        # "Set pieces must survive a restart"); it ends half a second before the squad appears.
        self.assertNotIn(";W", ";" + script)
        moving = sum(float(d) for d in re.findall(r"[TRS][^;]+;[^;]+;[^;]+;([^;]+);", script))
        self.assertLessEqual(moving, 1.0)
        self.assertLessEqual(events[0][0] + moving, 79.67 - .5)
        self.assertTrue(script.rstrip(";").endswith("0,0,0;0.15"))
        wall = [s for s in arrivals.spots(self.chart.beat_data()) if abs(s[0] - self.chart.arrivals["lift"]) < .01]
        self.assertEqual(sorted(s[1] for s in wall), [-3.0, 0.0, 3.0])

    def test_the_finale_keeps_its_strikes_and_answers_the_carrier(self):
        at = self.chart.time
        strikes = sorted(round(float(row["time"]), 2) for row in self.chart.beat_data() for t in row["targets"]
                         if t["enemyType"] == "Shield" and float(row["time"]) > 92)
        self.assertEqual(strikes, [round(at(b), 2) for b in (184, 184, 192, 195, 202, 202)])
        plan = self.chart.arrivals
        busy = {round(float(row["time"]), 2) for row in self.chart.beat_data() if row["targets"] or row["obstacles"]}
        hits = {round(h[0], 2) for h in self.chart.hits}
        for seconds, side, ahead in plan["bolts"]:
            self.assertNotIn(round(seconds, 2), hits)     # the guns fire in the rests
            self.assertGreaterEqual(ahead, 9)
        self.assertAlmostEqual(plan["core"], at(202))      # the last strike
        self.assertTrue(busy)
        for stage in self.stages.values():
            placed = _placed(stage)
            for model in _props(stage, "GridCarrierBolt"):
                self.assertGreaterEqual(abs(placed[model["key"]][0]), 5)      # beside the lane, never in it
            self.assertGreater(placed["GridCarrierCore"][1], 9)
            # Further ahead than the player gets before the music ends.
            self.assertGreater(placed["GridCarrierCore"][2], DURATION * 3)

    def test_middle_distance_life_stays_out_of_the_lane(self):
        for stage in self.stages.values():
            placed = _placed(stage)
            self.assertEqual(len(_props(stage, "GridCrossTraffic")), 4)
            self.assertEqual(len(_props(stage, "GridFlight")), 5)
            for model in _props(stage, "GridSearchlight"):
                self.assertGreaterEqual(abs(placed[model["key"]][0]), 12)
        self.assertGreater(DECK_TOP - .3, 8.0)
        # No causeway within three metres in front of a pad at 8 m: it would stand between the eye and the enemy.
        high = [z for _, _, y, z in arrivals.spots(self.chart.beat_data()) if y > 7]
        for seconds, *_ in self.chart.life["causeways"]:
            self.assertFalse(any(-1 < z - seconds * 3 < 4 for z in high))

    def test_nobody_touches_a_light_cycles_wall(self):
        from gunkata.chartkit import Chart, stock_sequences
        from gunkata.grid_setpieces import cycle_walls, straighten, wall_crossings

        # The check itself: a runner in column 1 comes in from eight metres out, through a wall at 6.2 m
        # that a cycle is laying as it overtakes; one in column 2 would stand a hand's width from it.
        # The synthetic test sequences are short, so their lead-in is too: give every run-in the game's own
        # second and a quarter, in which a runner covers the five metres from its side of the road.
        sequences = []
        for sequence in stock_sequences():
            ends = [float(a["properties"].get("SequenceStartTime", 0)) + float(a["properties"].get("Duration", 0))
                    for a in sequence["enemySequence"]]
            runs = any(a["enemyAction"] == "EnemyActionMove" for a in sequence["enemySequence"])
            lerp = 1.25 / max(ends) if runs and sequence["name"].startswith("__Default") else sequence["playerActionLerp"]
            sequences.append({**sequence, "playerActionLerp": lerp})
        chart = Chart(120, 0.0, 60)
        chart.phrase(20, "n+1 . n+2 n-1")
        passes = [(6.5, 6.2, False)]          # level with the player at 6.5 s, and past the enemies as they come in
        (first, until, lane, nose, speed), = cycle_walls(passes)
        self.assertTrue(first < 6.5 < 11.5 < until and lane == 6.2)
        self.assertAlmostEqual(nose + speed * (6.5 - first), 6.5 * 3, places=3)
        data = chart.beat_data()
        found = wall_crossings(data, sequences, passes)
        self.assertEqual(len(found), 2)
        self.assertIn("column 1 runs into", found[0])
        self.assertIn("column 2", found[1])
        # Turned to run straight down its column, the first no longer crosses; the second is still a hand's width from it.
        self.assertEqual(straighten(data, sequences, passes), 2)
        left = wall_crossings(data, sequences, passes)
        self.assertEqual(len(left), 1)
        self.assertIn("column 2", left[0])
        self.assertEqual(wall_crossings(data, sequences, [(6.5, 7.0, False)]), [])
        self.assertEqual(wall_crossings(data, sequences, [(40.0, 6.2, False)]), [])      # no wall there at that time

        # The level: every pass is in the chart, no enemy's path meets a wall while it is there, and the
        # runners that would have crossed one come straight down their columns.
        from unittest import mock

        with mock.patch("gunkata.scenes.stock_sequences", return_value=sequences):
            level = derezzed_chart(DURATION)
        self.assertEqual(len(level.cycle_passes), 9)
        self.assertGreaterEqual(level.straightened, 3)
        self.assertEqual(wall_crossings(level.beat_data(), sequences, level.cycle_passes), [])
        for stage in self.stages.values():
            self.assertEqual(len(_props(stage, "GridLightCycle")), 9)
            for name, (x, _, _) in _placed(stage).items():
                if name.startswith("GridSentinel"):
                    # A tripod's feet reach 2.75 m in from its centre: clear of a wall at 7 m.
                    self.assertGreater(abs(x) - 2.75, 7.0 + .5)
        floor_wide = [float(row["time"]) for row in level.beat_data() for t in row["targets"]
                      if abs(int(t["placement"].split(",")[0])) == 2 and t["placement"].endswith(",0")]
        for first, until, lane, *_ in cycle_walls(level.cycle_passes):
            if any(first - 1 < at < until for at in floor_wide):
                self.assertGreaterEqual(abs(lane), 6.9)        # a metre outside whoever stands in column 2

    def test_the_chart_is_a_duel_of_one_verb_passages(self):
        """The level's identity (docs/patterns.md): a shooting level, its punches in three blocks that grow."""
        c = self.chart
        hits = [(round(c.beat_at(h[0]), 2), h) for h in c.hits]
        guards = [(beat, h[2]) for beat, h in hits if h[1] == "s"]
        # Punch runs are cells on the kick (docs/patterns.md, "Feel"): the stutter two, two, then a pair a beat
        # apart, wider (left, right, left wide, right wide); the escape lane one lean-punch cell a bar three times
        # (an outer pillar on the kick, guards on the next beat and the bar's last), the third ending on both
        # hands on the snare; the carrier's six.
        self.assertEqual([b for b, _ in guards], [102, 104, 106, 107, 139, 141, 143, 145, 147, 149, 149,
                                                  184, 184, 192, 195, 202, 202])
        self.assertEqual([x > 0 for b, x in guards if b < 110], [False, True, False, True])
        self.assertEqual(sorted({round(abs(x) * 3, 1) for b, x in guards if b < 110}), [.5, .8])      # two widths
        self.assertTrue(all(x == 0 for b, x in guards if 138 < b < 149))
        self.assertTrue(all(b == int(b) for b, _ in guards))                 # every strike on a whole beat
        # Each run is handed to a shot on the side of its last strike, up high where no guard covers it,
        # and the stutter has one shot between its strikes; nobody else shoots inside a run.
        shots = {b: h for b, h in hits if h[1] != "s"}
        self.assertEqual(sorted(b for b in shots if 101 < b < 110), [105, 109])
        self.assertGreater(shots[109][2], 0)
        self.assertFalse([b for b in shots if 138 < b < 151])
        self.assertGreater(shots[151][2], 0)
        self.assertTrue(all(shots[b][3] > 0 for b in (105, 109, 151)))
        # Round 4 (the light-cycle turn): the body moves where the drums play. From the drop to the break every
        # dodge is on a whole beat (the kick or the snare), the only ones in the bar the drums stop are the
        # gunship's footwork (100, 101), the outer pillar before each backbeat guard stays (clear of the centred
        # guards' path), and so do the ducks under the ships (116, 124).
        rows = [r for r in c.beat_data() if r["obstacles"] or r["dynamicObstacles"]]
        dodges = sorted({round(c.beat_at(float(r["time"])), 2) for r in rows})
        loud = [b for b in dodges if 66 <= b <= 160]
        self.assertEqual(loud, [67, 71, 73, 75, 78, 85, 89, 93, 97, 100, 101, 111, 115, 116, 118, 123, 124, 125,
                                127, 138, 142, 146, 153, 156])
        self.assertTrue(all(b == int(b) for b in loud))
        self.assertFalse([b for b in loud if 98 <= b < 102 and b not in (100, 101)])
        self.assertEqual({o["placement"] for r in rows if 138 <= c.beat_at(float(r["time"])) <= 149
                          for o in r["obstacles"]}, {"EvenMoreLeft", "EvenMoreRight"})
        # Rest where the drums are gone: the drumless head (bars 6-16) has at most a move a bar, two whole empty
        # bars (30-33, 54-57) and the bar before the drop holds nothing to shoot; the break (bars 41-46) is
        # footwork with a few carried, and nothing at all 174-179 but the heavy's air.
        self.assertLessEqual(len([b for b in dodges if 22 <= b < 66]), 11)
        self.assertFalse([b for b in dodges if 30 <= b < 34 or 54 <= b < 58])
        self.assertFalse([b for b, h in hits if 62 <= b < 66])
        self.assertLessEqual(len([b for b in dodges if 161 <= b < 184]), 5)
        # The turn: each statement is a lean on a snare carrying an enemy on its open side, then the shots walk
        # across, the last on the pillar's side within a beat and a half: at the drop (the rider is the last),
        # twice in the arena, four times as the duel's cell (one per bar of the repeated drum bar), on the
        # loudest bar and twice in the tension peak.
        pillar_side = {}
        for r in rows:
            for o in r["obstacles"]:
                pillar_side[round(c.beat_at(float(r["time"])), 2)] = -1 if "Left" in o["placement"] else 1
        for lean in (67, 71, 75, 85, 89, 93, 97, 127, 153, 156):
            side = pillar_side[lean]
            carried = [h for b, h in hits if b == lean and h[1] != "s"]
            self.assertTrue(carried and all(h[2] * side < 0 for h in carried), lean)
            self.assertTrue([b for b, h in hits if lean < b <= lean + 1.5 and h[2] * side > 0], lean)
        # Compound dodges (a pillar with a bar, two pillars): on the snare or kick of the slalom, the head's close,
        # the build's last bar, the turn's end, the loudest bars and the break's close.
        compound = sorted(round(c.beat_at(float(r["time"])), 2) for r in rows
                          if len(r["obstacles"]) + len(r["dynamicObstacles"]) > 1)
        self.assertEqual(compound, [13, 34, 62, 78, 118, 182])
        # The speed: streams of four shots half a beat apart (the duel's cell is the same stream on the same beats
        # of four bars, alternate sides), and near Toughs from alternate sides at the peak; then the heavy on the
        # one kick of the half-valley and a whole bar of air.
        shots = sorted({b for b, h in hits if h[1] != "s"})
        streams = [b for b in shots if all(b + .5 * i in shots for i in range(4))]
        self.assertEqual(streams, [85, 89, 93, 97, 153, 156])
        self.assertEqual([pillar_side[b] for b in (85, 89, 93, 97)], [-1, 1, -1, 1])
        rush = [(b, h[2]) for b, h in hits if h[1] == "t" and 126 <= b <= 131]
        self.assertEqual([x > 0 for _, x in rush], [True, False])
        self.assertEqual([b for b, h in hits if h[1] == "c" and 126 <= b < 138], [130])
        self.assertFalse([b for b, _ in hits if 130 < b < 138])

        # The body works at least as hard as round 3's chart: strikes, leans and squats a minute.
        def workout(chart):
            data = chart.beat_data()
            body = sum(len(r["obstacles"]) + len(r["dynamicObstacles"]) for r in data)
            body += sum(t["enemyType"] == "Shield" for r in data for t in r["targets"])
            return body / (DURATION / 60)

        from gunkata.scenes import derezzed_chart_r3

        self.assertGreaterEqual(workout(c), workout(derezzed_chart_r3(DURATION)))

    def test_the_round_3_chart_still_builds(self):
        """One line reverts the level (DEREZZED_CHART = 'r3' in gunkata/scenes.py): the old chart still builds."""
        from unittest import mock

        from gunkata.scenes import derezzed_chart_r3

        old = derezzed_chart_r3(DURATION)
        self.assertEqual(len(old.beat_data()), len({r["time"] for r in old.beat_data()}))
        with mock.patch("gunkata.scenes.DEREZZED_CHART", "r3"):
            chart, stage, _ = song_scene("derezzed", DURATION, modkit=True)
        self.assertFalse(derezzed_chart(DURATION).beat_data() == chart["beat_data"])
        self.assertIn("GridRecognizer", {m["key"] for m in stage.art["propsDictionary"]})

    def test_the_ending_answers_the_last_strike_and_lets_out_into_the_arcade(self):
        """The ride into the portal and out into the arcade (gunkata/grid_portal.py): nothing to shoot or dodge
        after the last strike, the white closes round the eye a beat before the final hit, drains away on it
        to the arcade, which stands to the end; every script of the ending is short and has no wait in it."""
        import json
        import re

        at, finale = self.chart.time, self.chart.finale
        last = max(float(row["time"]) for row in self.chart.beat_data() if row["targets"] or row["obstacles"])
        self.assertAlmostEqual(last, at(202))                          # the last guards, both hands
        self.assertAlmostEqual(finale["strike"], at(202))
        self.assertAlmostEqual(finale["white"], at(205))
        self.assertAlmostEqual(finale["hit"], at(206))                 # the final hit, 103.17 s
        self.assertGreaterEqual(DURATION - last, 3.5)                  # nearly four seconds with nothing left to do
        for stage in self.stages.values():
            events = dict((name, t) for t, name in stage.events)
            self.assertAlmostEqual(events["GunkataGridRecognizerDerez"], finale["strike"] + .25)
            self.assertAlmostEqual(events["GunkataGridPortalFlare"], at(204))
            self.assertAlmostEqual(events["GunkataGridPortalWhiteClose"], finale["white"])
            self.assertAlmostEqual(events["GunkataGridPortalWhiteDrain"], finale["hit"])      # its own event, its own node
            # The arcade appears once the white has closed (0.31 s) and before it drains on the hit.
            self.assertTrue(finale["white"] + .31 < events["GunkataGridArcadeHall"] < finale["hit"])
            placed = _placed(stage)
            self.assertLess(placed["GridPortal"][2] - at(196) * 3, 47)       # inside the draw depth by the heavy
            self.assertEqual(placed["GridPortal"][0], 0)
            # The arcade's front wall is behind the eye when it appears; its back wall is ahead at the end.
            self.assertLess(placed["GridArcade"][2], events["GunkataGridArcadeHall"] * 3)
            self.assertGreater(placed["GridArcade"][2] + 14, DURATION * 3 + 3)
            for key in ("GridPortal", "GridPortalWhite", "GridRecognizerShatter", "GridRecognizer", "GridArcade"):
                model = next(m for m in stage.art["propsDictionary"] if m["key"] == key)
                for script in re.findall(r'"Script": "([^"]*)"', json.dumps(model)):
                    # No wait in any of them (docs/worlds.md, "Set pieces must survive a restart"), each about a
                    # second or less (the Recognizer's landing, which is older than this ending, is 2.1 s).
                    self.assertNotIn(";W", ";" + script, f"{key}: {script[:60]}")
                    length = sum(float(v) for v in re.findall(r";([0-9.]+);(?=[TRSW]|$)", script))
                    self.assertLessEqual(length, 2.1 if script.startswith("TGridRecognizerLand") else 1.25,
                                         f"{key}: {script[:60]}")
            # What stands at rest is what is true if no event came: the portal standing, the white and the arcade
            # collapsed to nothing, the Recognizer landed and whole.
            def rest(key, node_name):
                def find(node):
                    if node["name"] == node_name:
                        return node
                    return next((hit for child in node.get("children", ()) for hit in [find(child)] if hit), None)
                model = next(m for m in stage.art["propsDictionary"] if m["key"] == key)
                values = find(model["object"])["components"][0]["values"]
                return [float(v) for v in values.split(",")[7:10]]
            self.assertEqual(rest("GridPortalWhite", "GridPortalWhiteClose"), [.003] * 3)
            self.assertEqual(rest("GridArcade", "GridArcadeHall"), [.003] * 3)
            self.assertEqual(rest("GridRecognizer", "GridRecognizerDerez"), [1.0] * 3)

    def test_guards_are_untouched(self):
        pulls = {float(t["enemyOffset"].split(",")[2]) for row in self.chart.beat_data() for t in row["targets"]
                 if t["enemyType"] == "Shield"}
        self.assertEqual(pulls, {SHIELD_PULL})


if __name__ == "__main__":
    unittest.main()
