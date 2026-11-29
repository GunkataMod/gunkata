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
        fields = script.rstrip(";").split(";")
        moving = sum(float(fields[i]) for i in range(3, len(fields), 4))
        self.assertLessEqual(events[0][0] + moving, 79.67 - .5)
        wall = [s for s in arrivals.spots(self.chart.beat_data()) if abs(s[0] - self.chart.arrivals["lift"]) < .01]
        self.assertEqual(sorted(s[1] for s in wall), [-3.0, 0.0, 3.0])

    def test_the_finale_keeps_its_strikes_and_answers_the_carrier(self):
        at = self.chart.time
        strikes = sorted(round(float(row["time"]), 2) for row in self.chart.beat_data() for t in row["targets"]
                         if t["enemyType"] == "Shield" and float(row["time"]) > 92)
        self.assertEqual(strikes, [round(at(b), 2) for b in (184, 184, 192, 195, 206, 206)])
        plan = self.chart.arrivals
        busy = {round(float(row["time"]), 2) for row in self.chart.beat_data() if row["targets"] or row["obstacles"]}
        hits = {round(h[0], 2) for h in self.chart.hits}
        for seconds, side, ahead in plan["bolts"]:
            self.assertNotIn(round(seconds, 2), hits)     # the guns fire in the rests
            self.assertGreaterEqual(ahead, 9)
        self.assertAlmostEqual(plan["core"], at(206))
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

    def test_guards_are_untouched(self):
        pulls = {float(t["enemyOffset"].split(",")[2]) for row in self.chart.beat_data() for t in row["targets"]
                 if t["enemyType"] == "Shield"}
        self.assertEqual(pulls, {SHIELD_PULL})


if __name__ == "__main__":
    unittest.main()
