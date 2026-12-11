"""Grid Pursuit: how its enemies arrive, the carrier's finale and the life in the middle distance."""
import legacy_levels  # noqa: F401  pins the 3.x Derezzed for this module
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import unittest

from gunkata import grid_arrivals as arrivals
from gunkata.chartkit import SHIELD_PULL
from gunkata.grid_chase import FLYOVERS
from gunkata.grid_craft import GridPalette
from gunkata.grid_life import DECK_TOP
from gunkata.scenes import derezzed_chart, song_scene

DURATION = 105.047


def setUpModule():          # a test of the 3.x level: since 4.0.0 derezzed is the chase
    legacy_levels.pin()


def tearDownModule():
    legacy_levels.unpin()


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
        # Round 6: a Near Tough over the disc arena (bar 13), the heavy in the half-valley (33), the carrier's Tough (49).
        self.assertEqual([t["enemyType"] for _, t in sorted(drops, key=lambda d: d[0])], ["Tough", "ChuckNorris", "Tough"])
        self.assertEqual([round(self.chart.beat_at(s), 2) for s, _ in sorted(drops, key=lambda d: d[0])], [50, 130, 196])
        hovering = [p for p in self.chart.arrivals["pods"] if p[4]]
        self.assertEqual(sorted(round(p[0], 2) for p in hovering), sorted(round(s, 2) for s, _ in drops))
        for seconds, x, y, z, hover, _ in hovering:
            self.assertGreaterEqual(hover, 4.4)      # the sequence starts 4.4 m above where it lands

    def test_every_landing_pod_opens_round_an_enemy_written_there(self):
        # Round 6 has no runner pods (its runners come in from the side); every pod that lands opens on the moment
        # an enemy is written in its column and row: the disc arena's pods, then the carrier's two escorts on the pylons.
        landing = [p for p in self.chart.arrivals["pods"] if not p[4]]
        self.assertEqual(len(landing), 12)
        rows = self.chart.beat_data()
        for seconds, x, y, *_ in landing:
            at = {t["placement"] for r in rows if abs(float(r["time"]) - seconds) < .02 for t in r["targets"]}
            self.assertIn(f"{round(x / 3)},{round(y / 4)}", at, f"nobody in the pod at {seconds:.2f}s")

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
        # Round 6: both hands as it arrives (184), a punch on the open side of each fin (192, 195); no strike at the
        # end, where a Tough either side goes with the core (202).
        self.assertEqual(strikes, [round(at(b), 2) for b in (184, 184, 192, 195)])
        plan = self.chart.arrivals
        busy = {round(float(row["time"]), 2) for row in self.chart.beat_data() if row["targets"] or row["obstacles"]}
        hits = {round(h[0], 2): h for h in self.chart.hits}
        for seconds, side, ahead in plan["bolts"]:
            # The guns never fire on a strike; the one shot on a bolt is its answer, one up on the pylon (190).
            hit = hits.get(round(seconds, 2))
            self.assertTrue(hit is None or (hit[1] != "s" and round(self.chart.beat_at(seconds)) == 190), seconds)
            self.assertGreaterEqual(ahead, 9)
        self.assertTrue(any(h[1] != "s" and h[3] > 0 for h in self.chart.hits if abs(h[0] - at(190)) < .01))
        self.assertAlmostEqual(plan["core"], at(202))
        self.assertEqual(sorted((h[1], h[2] > 0) for h in self.chart.hits if abs(h[0] - at(202)) < .01),
                         [("t", False), ("t", True)])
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

    def test_the_chart_is_a_duel_of_passages_round_the_turn(self):
        """The level's identity, round 6 (gunkata/levels/r5/derezzed.py, its plan): the light-cycle duel at speed with
        a body. Each passage has one verb; the TURN (a lean on the snare carrying one on its open side, then the gun
        drawn back across to the pillar's side) is the signature; the WALL closes the two big body passages; the
        punches are one block in the escape lane and the carrier's answers."""
        c = self.chart
        self.assertEqual(c.pop_lead, 0)                       # pop-ins appear on the beat they are written on
        hits = [(round(c.beat_at(h[0]), 2), h) for h in c.hits]
        guards = [(beat, h[2]) for beat, h in hits if h[1] == "s"]
        # Strikes: 13 (11 to 15), in two blocks: the escape lane (bars 35-37: an outer pillar on each bar's kick,
        # three guards after it, the middle one leaning to the lean's far side) and the carrier (184, 192, 195).
        self.assertTrue(11 <= len(guards) <= 15, len(guards))
        self.assertEqual([b for b, _ in guards], [139, 140, 141, 143, 144, 145, 147, 148, 149, 184, 184, 192, 195])
        self.assertTrue(all(b == int(b) for b, _ in guards))                 # every strike on a whole beat
        self.assertEqual([x for b, x in guards if b in (139, 141, 143, 145, 147, 148)], [0] * 6)
        self.assertEqual([x > 0 for b, x in guards if b in (140, 144, 149)], [False, True, True])
        self.assertFalse([b for b, h in hits if 137 < b < 152 and h[1] != "s"])     # the block is all fists
        rows = [r for r in c.beat_data() if r["obstacles"] or r["dynamicObstacles"]]
        pillar = {}
        for r in rows:
            for o in r["obstacles"]:
                pillar[round(c.beat_at(float(r["time"])), 2)] = o["placement"]
        self.assertEqual([pillar[b] for b in (138, 142, 146)], ["EvenMoreLeft", "EvenMoreRight", "EvenMoreLeft"])
        # The body's passages: the launch slalom (bars 1-5), the turn's four leans (21-24), the viaduct under the
        # ships with its WALL (28-32), the escape lane's pillars, the data trench with its WALL (42-45), the fins.
        dodges = sorted({round(c.beat_at(float(r["time"])), 2) for r in rows})
        self.assertEqual(dodges, [3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17, 18, 85, 89, 93, 97, 115, 116, 117,
                                  118, 119, 123, 124, 125, 126, 127, 128, 138, 142, 146, 166, 168, 169, 170, 171,
                                  172, 174, 175, 176, 177, 178, 179, 180, 181, 191, 194, 200])
        compound = sorted(round(c.beat_at(float(r["time"])), 2) for r in rows
                          if len(r["obstacles"]) + len(r["dynamicObstacles"]) > 1)
        self.assertEqual(compound, [15, 17, 126, 128, 170, 178, 180])
        # The WALL each way, a duck between (32), and a duck after each (45).
        for wall in ((126, 128), (178, 180)):
            self.assertEqual({pillar[b] for b in wall}, {"EvenMoreLeft", "EvenMoreRight"})
        self.assertEqual([pillar[b] for b in (127, 179, 181)], ["Center"] * 3)
        # The TURN: a lean carrying one on its open side, then within a beat and a half one on the pillar's side:
        # four times in the club (21-24) and with fists at the fins (191, 194).
        for lean in (85, 89, 93, 97, 191, 194):
            side = -1 if "Left" in pillar[lean] else 1
            carried = [h for b, h in hits if b == lean and h[1] != "s"]
            self.assertTrue(carried and all(h[2] * side < 0 for h in carried), lean)
            self.assertTrue([b for b, h in hits if lean < b <= lean + 1.5 and h[2] * side > 0], lean)
        self.assertEqual([pillar[b] for b in (85, 89, 93, 97)], ["Left", "Right", "Left", "Right"])
        # Round the falling plate (200) the lean carries one on its open side and the stream walks in to the centre.
        self.assertEqual([(b, h[2] > 0) for b, h in hits if 200 <= b < 202], [(200, True), (201, True), (201.5, False)])
        self.assertEqual(pillar[200], "Left")
        # The fill cell: half-beat streams of four walking in (38, 39).
        shots = sorted({b for b, h in hits if h[1] != "s"})
        streams = [b for b in shots if all(b + .5 * i in shots for i in range(4))]
        self.assertTrue({152, 155} <= set(streams), streams)
        # Rests: bar 6 empty as the drums leave, 16 empty before the drop, nothing in the gunship's bar (25) after
        # the turn's last on its downbeat, and the half-valley (33-34) only the heavy and one patient far one.
        self.assertFalse([b for b, _ in hits if 22 <= b < 26 or 62 <= b < 66 or 98 < b < 102])
        self.assertEqual([(b, h[1]) for b, h in hits if 130 <= b < 138], [(130, "c"), (136, "n")])
        # At most 30% of the shooters fire early (levels/r5 temper_early).
        shooters = [t for r in c.beat_data() for t in r["targets"] if t["enemyType"] != "Shield"]
        early = sum(t["enemySequence"] == "BeatSpawn_Stationary_Early" for t in shooters)
        self.assertLessEqual(early, .3 * len(shooters))

        # Body work: strikes, leans and squats a minute, measured 39.4 (round 4's was 44.6: round 6 concentrates it).
        def workout(chart):
            data = chart.beat_data()
            body = sum(len(r["obstacles"]) + len(r["dynamicObstacles"]) for r in data)
            body += sum(t["enemyType"] == "Shield" for r in data for t in r["targets"])
            return body / (DURATION / 60)

        self.assertGreaterEqual(workout(c), 39.0)

    def test_the_round_4_chart_still_builds(self):
        """GUNKATA_DEREZZED_CHART=r4 reverts the level to the chart before round 5/6: it still builds."""
        import os
        from unittest import mock

        with mock.patch.dict(os.environ, {"GUNKATA_DEREZZED_CHART": "r4"}):
            old = derezzed_chart(DURATION)
            chart, stage, _ = song_scene("derezzed", DURATION, modkit=True)
        self.assertEqual(len(old.beat_data()), len({r["time"] for r in old.beat_data()}))
        self.assertEqual(old.beat_data(), chart["beat_data"])
        self.assertFalse(self.chart.beat_data() == chart["beat_data"])
        self.assertIn("GridRecognizer", {m["key"] for m in stage.art["propsDictionary"]})

    def test_the_ending_answers_the_core_and_lets_out_into_the_arcade(self):
        """The ride into the portal and out into the arcade (gunkata/grid_portal.py): nothing to shoot or dodge
        after the core goes (a Tough either side, 202), the white closes round the eye a beat before the final hit, drains away on it
        to the arcade, which stands to the end; every script of the ending is short and has no wait in it."""
        import json
        import re

        at, finale = self.chart.time, self.chart.finale
        last = max(float(row["time"]) for row in self.chart.beat_data() if row["targets"] or row["obstacles"])
        self.assertAlmostEqual(last, at(202))                          # the last Toughs, one each side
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
