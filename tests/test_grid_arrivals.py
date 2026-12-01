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
        # Four guards for each hand in turn on the kick, eight centred (backbeat, then every beat), the carrier's six.
        self.assertEqual([b for b, _ in guards], [102, 104, 106, 107.5, 139, 141, 143, 145, 146, 147, 148, 149,
                                                  184, 184, 192, 195, 206, 206])
        self.assertEqual([x > 0 for b, x in guards if b < 110], [False, True, False, True])
        self.assertTrue(all(x == 0 for b, x in guards if 138 < b < 150))
        # No shot inside a punch block, and a beat and a half of air after each.
        for first, last in ((102, 107.5), (139, 149)):
            self.assertFalse([b for b, h in hits if h[1] != "s" and first - 1 < b < last + 2])
        # From the drop to the break the dodges are few and placed: footwork while the kick is out, an outer
        # pillar before each backbeat guard (clear of the centred guards' path), and the ducks under the ships.
        rows = [r for r in c.beat_data() if r["obstacles"] or r["dynamicObstacles"]]
        dodges = sorted({round(c.beat_at(float(r["time"])), 2) for r in rows})
        self.assertEqual([b for b in dodges if 66 <= b <= 160], [100, 101, 116, 124, 138, 140, 142, 144])
        self.assertEqual({o["placement"] for r in rows if 138 <= c.beat_at(float(r["time"])) <= 145
                          for o in r["obstacles"]}, {"EvenMoreLeft", "EvenMoreRight"})
        # The speed: streams of four shots half a beat apart, and a near rush of Toughs from alternate sides.
        shots = sorted({b for b, h in hits if h[1] != "s"})
        streams = [b for b in shots if all(b + .5 * i in shots for i in range(4))]
        self.assertEqual(streams, [82, 90, 152, 156])
        rush = [(b, h[2]) for b, h in hits if h[1] == "t" and 128 <= b <= 131]
        self.assertEqual([x for _, x in rush], [1, -1, 1, -1])
        # The body works at least as hard as before the rechart: 28 leans and squats a minute between them.
        minutes = c.duration / 60 if hasattr(c, "duration") else DURATION / 60
        moves = sum(len(r["obstacles"]) + len(r["dynamicObstacles"]) for r in c.beat_data())
        self.assertGreaterEqual(moves / minutes, 28)

    def test_guards_are_untouched(self):
        pulls = {float(t["enemyOffset"].split(",")[2]) for row in self.chart.beat_data() for t in row["targets"]
                 if t["enemyType"] == "Shield"}
        self.assertEqual(pulls, {SHIELD_PULL})


if __name__ == "__main__":
    unittest.main()
