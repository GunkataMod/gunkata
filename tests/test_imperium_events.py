import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import re
import unittest

from gunkata.export import _receiver_counts
from gunkata.imperium import ANKLE
from gunkata.imperium_events import BUNKER_LEAD, BURST_BARS, POD_FALL, POD_LEAD, TRACER_BARS, imperium_events
from gunkata.imperium_stage import (BOSS_CROUCH, BOSS_DEATH, BOSS_DEATH_SIGNAL, BOSS_DUCK, BOSS_FIRE, BOSS_PILLAR,
                                    BOSS_RIDERS_Y, BOSS_SIGNAL, BOSS_SINK, BOSS_STOMP, GATE_TITAN_AT,
                                    GATE_TITAN_SCALE, GATE_TITAN_SIGNAL, _leg_pose, gate_titan_prop)
from gunkata.modelkit import _apply, euler
from gunkata.scenes import emperor_chart, song_scene

DURATION = 259.738


def _xz(member):
    x, _, z = (float(v) for v in member["point"].split(",")[:3])
    return x, z


class ArrivalTests(unittest.TestCase):
    def setUp(self):
        self.chart = emperor_chart(DURATION)
        self.models, self.active, self.events = imperium_events(self.chart)

    def test_every_pod_and_bunker_has_its_own_model_signal_and_enemy(self):
        chart = self.chart
        self.assertEqual((len(chart.pods), len(chart.bunkers)), (4, 3))
        keys = [model["key"] for model in self.models]
        self.assertEqual(len(keys), len(set(keys)))
        signals = [signal for _, signal in self.events]
        self.assertEqual(len(signals), len(set(signals)))
        rows = sorted(chart.rows)
        for index, (appears, x, z) in enumerate(chart.pods):
            # The pod is down and its doors are open before the enemy appears.
            at = dict((signal, time) for time, signal in self.events)[f"ImperiumPodLands{index}"]
            self.assertAlmostEqual(at, appears - POD_LEAD)
            self.assertLess(at + POD_FALL + .03 + .2, appears)
            self.assertTrue(any(abs(time - appears) < 1e-4 for time in rows))
            # Behind its enemy and clear of the player's lane.
            self.assertGreater(abs(x), 2.5)
            self.assertAlmostEqual(z, appears * 3 + 14.3)
        for index, (appears, side, x, z) in enumerate(chart.bunkers):
            at = dict((signal, time) for time, signal in self.events)[f"ImperiumBunkerOpens{index}"]
            self.assertAlmostEqual(at, appears - BUNKER_LEAD)
            self.assertGreater(abs(x) - 1.3, 3.4)          # the door is outside the enemy, who is outside the lane
            self.assertEqual(x > 0, side > 0)

    def test_arrivals_are_pop_ins_written_on_the_beat(self):
        chart = self.chart
        for appears, *_ in (*chart.pods, *chart.bunkers):
            row = chart.rows[round(appears, 5)]
            self.assertTrue(any(t["enemySequence"] == "BeatSpawn_Stationary" for t in row["targets"]))

    def test_life_stays_out_of_the_lane(self):
        placed = {member["name"]: _xz(member) for member, _ in self.active}
        self.assertEqual(sum(name.startswith("ImperiumTracers") for name in placed), len(TRACER_BARS))
        self.assertEqual(sum(name.startswith("ImperiumFlankShells") for name in placed), len(BURST_BARS))
        self.assertIn("ImperiumThunderhawkPass", placed)

        def tweens(node, found):
            for part in node.get("components", ()):
                if part["type"] == "ScriptedTween":
                    found.append((node["name"], part["Script"]))
            for child in node.get("children", ()):
                tweens(child, found)
            return found

        for model in self.models:
            for name, script in tweens(model["object"], []):
                fields = script.rstrip(";").split(";")
                points = [[float(v) for v in f.split(",")] for f in fields if f.count(",") == 2]
                if name.startswith("Tracer"):
                    # Each flies over the trench well above head height, or waits far underground.
                    self.assertTrue(all(p[1] >= 7 or p[1] <= -30 for p in points))
                if name.startswith("SecondHawkFlight"):
                    self.assertTrue(all(p[1] >= 5 for p in points))
            if model["key"].startswith("ImperiumFlankShells"):
                for child in model["object"]["children"][0]["children"]:
                    values = child["components"][0]["values"].split(",")
                    self.assertGreaterEqual(abs(float(values[0])), 12)


class FlowTests(unittest.TestCase):
    """The Basilica's identity: a siege barrage, and the level that works the body hardest.

    Gunfire in walls and volleys, squats and leans under the shells between them, and the charges met
    hand to hand in punch sequences, not a strike handed to a shot in every bar.
    """

    def setUp(self):
        self.chart = emperor_chart(DURATION)
        self.moves = sorted(t for t, row in self.chart.rows.items() if row["obstacles"] or row.get("dynamic"))
        self.strikes = sorted(h[0] for h in self.chart.hits if h[1] == "s")

    def test_the_body_works_under_fire(self):
        chart, minutes = self.chart, DURATION / 60
        ducks = [t for t in self.moves if any(o["type"] != "Sidestep" for o in
                                               (*chart.rows[t]["obstacles"], *chart.rows[t].get("dynamic", ())))]
        self.assertGreaterEqual(len(ducks) / minutes, 5.5)                  # twice the squats it had
        self.assertGreaterEqual(len(self.moves) / minutes, 14)              # squats and leans together
        self.assertGreaterEqual(len(self.strikes) / minutes, 16)
        self.assertGreaterEqual(len(chart.hits) / minutes, 65)
        # From the verse to the Thunderhawk the longest spell without a body move is short.
        inside = [t for t in self.moves if 12 < t < 200]
        gaps = sorted(b - a for a, b in zip(inside, inside[1:]))
        self.assertLess(gaps[-1], 19)
        self.assertLess(gaps[-2], 14)

    def test_strikes_come_in_punch_sequences(self):
        # A strike moment within two beats of the next belongs to its run. Most strikes are in runs of four or
        # more; every strike alone is a guard for each hand (the stops, the missile, the breach, the boss) or
        # one of the two set-piece guards beside a plate (the walker's, the keep's).
        moments = sorted({round(t, 3) for t in self.strikes})
        runs, current = [], [moments[0]]
        for t in moments[1:]:
            if t - current[-1] <= 2 * self.chart.unit + .01:
                current.append(t)
            else:
                runs.append(current)
                current = [t]
        runs.append(current)
        long = sum(sum(abs(s - m) < 1e-3 for s in self.strikes for m in run) for run in runs if len(run) >= 4)
        self.assertGreaterEqual(long / len(self.strikes), .65)
        self.assertGreaterEqual(sum(len(run) >= 4 for run in runs), 5)
        plates = [round(t, 1) for t in (68.863, 249.653)]
        for run in runs:
            if len(run) == 1:
                both = sum(abs(s - run[0]) < 1e-3 for s in self.strikes) == 2
                self.assertTrue(both or round(run[0], 1) in plates, run[0])

    def test_passages_are_given_to_one_verb_or_a_pair(self):
        lines, flags = self.chart.texture(0)
        self.assertEqual(flags, [])
        one, three = (float(v) for v in re.findall(r"(\d+)% ", lines[0])[:2])
        self.assertGreaterEqual(one, 40)
        self.assertLessEqual(three, 5)
        # Volleys: a run of a dozen shots or more with neither a strike nor a dodge between.
        events = sorted({(round(h[0], 2), "strike" if h[1] == "s" else "shot") for h in self.chart.hits}
                        | {(round(t, 2), "move") for t in self.moves})
        longest, run, last = 0, 0, None
        for _, kind in events:
            run = run + 1 if kind == last else 1
            last = kind
            if kind == "shot":
                longest = max(longest, run)
        self.assertGreaterEqual(longest, 12)


class BossTests(unittest.TestCase):
    def test_boss_times_are_the_charts_beats(self):
        chart = emperor_chart(DURATION)
        bar = chart.bar
        for seconds, beat in ((BOSS_FIRE, bar(139)), (BOSS_STOMP, bar(141, 3)), (BOSS_CROUCH, bar(142)),
                              (BOSS_PILLAR, bar(144, 3)), (BOSS_DUCK, bar(145)), (BOSS_DEATH, bar(145, 3))):
            self.assertAlmostEqual(seconds, chart.time(beat), delta=.002)

    def test_the_passage_is_dodge_dodge_punch_with_the_gunners_on_the_bar(self):
        for modkit in (False, True):
            chart = emperor_chart(DURATION, modkit)
            rows = {round(t, 2): row for t, row in chart.rows.items()}
            pillar, duck = rows[round(BOSS_PILLAR, 2)], rows[round(BOSS_DUCK, 2)]
            for row, kind in ((pillar, "Sidestep"), (duck, "LimboShort")):
                found = [o["type"] for o in (*row["obstacles"], *row.get("dynamic", ()))]
                self.assertEqual(found, [kind])
            strike = rows[round(BOSS_DEATH, 2)]["targets"]
            self.assertEqual(sum(t["enemyType"] == "Shield" for t in strike), 2)
            # Once the foot is down nobody is on the floor until the player is through: only the two on the bar.
            for seconds, row in chart.rows.items():
                if BOSS_STOMP + .1 < seconds < BOSS_DUCK + .1:
                    for target in row["targets"]:
                        offset = [float(v) for v in target["enemyOffset"].split(",")]
                        self.assertAlmostEqual(offset[1], BOSS_RIDERS_Y)
                        self.assertGreater(offset[0], 1.3)                       # right of the tilt plate
                        self.assertAlmostEqual(seconds * 3 + 12 + offset[2], BOSS_DUCK * 3 + .5, places=3)
                        self.assertGreater(seconds, BOSS_CROUCH + .45)           # the bar has stopped moving

    def test_the_ram_bar_and_the_stanchion_are_the_colliders(self):
        # Once the hull is down the bar's underside is the duck bar's, and the left foot's stanchion is the pillar.
        left, foot = _leg_pose(-1, (-1.46 / GATE_TITAN_SCALE, ANKLE[1],
                                    (BOSS_PILLAR * 3 + .5 - GATE_TITAN_AT * 3) / GATE_TITAN_SCALE + .35))
        self.assertTrue(all(abs(v) < 80 for v in left))
        flat = euler(*foot)
        leg, shin = euler(x=left[0], z=left[1]), euler(x=left[2])
        up = _apply(leg, _apply(shin, _apply(flat, (0, 1, 0))))
        self.assertAlmostEqual(up[1], 1.0, places=5)                              # the foot stays flat on the ground
        _, stage, _ = song_scene("emperor", DURATION)
        counts = _receiver_counts(stage.art)
        self.assertEqual(counts[GATE_TITAN_SIGNAL], 8)
        self.assertEqual(counts[BOSS_SIGNAL], 7)             # the walker, and each leg's thigh, shin and foot
        self.assertEqual(counts[BOSS_DEATH_SIGNAL], 4)       # two thrown pieces and their bursts
        events = dict((name, time) for time, name in stage.events)
        self.assertEqual((events[GATE_TITAN_SIGNAL], events[BOSS_SIGNAL], events[BOSS_DEATH_SIGNAL]),
                         (BOSS_FIRE, BOSS_STOMP, BOSS_DEATH))

        def find(node, name):
            if node["name"] == name:
                return node
            for child in node.get("children", ()):
                found = find(child, name)
                if found:
                    return found

        hips = find(gate_titan_prop()["object"], "TitanHips")
        lows = [float(v.split(",")[1]) for child in hips["children"] if "verts" in str(child)
                for part in child["components"] if part["type"] == "MeshFilter" for v in part["verts"]]
        hips_y = float(hips["components"][0]["values"].split(",")[1])
        lowest = (min(lows) + hips_y - BOSS_SINK) * GATE_TITAN_SCALE
        self.assertAlmostEqual(lowest, 0.0, delta=.03)       # the stabilisers reach the ground


if __name__ == "__main__":
    unittest.main()
