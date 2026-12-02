import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import re
import unittest

from gunkata.export import _receiver_counts
from gunkata.imperium import ANKLE
from gunkata.imperium_events import BUNKER_LEAD, BURST_BARS, POD_FALL, POD_LEAD, TRACER_BARS, imperium_events
from gunkata.imperium_stage import (BOSS_BURST_SIGNAL, BOSS_CROUCH, BOSS_CROUCH_SIGNAL, BOSS_DEATH, BOSS_DEATH_SIGNAL, BOSS_DUCK, BOSS_FIRE, BOSS_PILLAR,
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
        self.assertGreaterEqual(len(self.moves) / minutes, 20)              # squats and leans together (round 4)
        self.assertGreaterEqual(len(self.strikes) / minutes, 16)
        self.assertGreaterEqual(len(chart.hits) / minutes, 65)
        # From the verse to the Thunderhawk the longest spell without a body move is short.
        inside = [t for t in self.moves if 12 < t < 200]
        gaps = sorted(b - a for a, b in zip(inside, inside[1:]))
        self.assertLess(gaps[-1], 19)
        self.assertLess(gaps[-2], 14)

    def test_the_rampart_takes_cover_on_the_backbeat(self):
        # The round-4 identity (gunkata/imperium_chart.py): in the tom intro, the verse and the curtain wall and
        # barrage every lean is on the backbeat (beats 2 and 4: the toms, the snare), and in the half time on its
        # snare (beat 3). The body and the gun meet: a quarter or more of the dodge moments carry an enemy, and
        # some of the leans are compound (a breach, a lean under a shallow bar).
        chart = self.chart
        leans = [t for t in self.moves if any(o["type"] == "Sidestep" for o in
                                              (*chart.rows[t]["obstacles"], *chart.rows[t].get("dynamic", ())))]
        for t in leans:
            beat = chart.beat_at(t)
            bar, step = int(beat // 4) + 1, round(beat % 4, 2) % 4
            if bar <= 12 or 29 <= bar <= 36:
                self.assertIn(step, (1, 3), (bar, step))
            elif 87 <= bar <= 90:
                self.assertEqual(step, 2, bar)
        # Polish 2: the opening teaches the rampart one a bar (test_the_opening_teaches_the_rampart_calmly).
        self.assertGreaterEqual(sum(1 for t in leans if 1 <= chart.beat_at(t) / 4 + 1 < 13), 9)
        carried = [t for t in self.moves if chart.rows[t]["targets"]]
        self.assertGreaterEqual(len(carried) / len(self.moves), .25)
        compound = [t for t in self.moves if len((*chart.rows[t]["obstacles"], *chart.rows[t].get("dynamic", ()))) > 1]
        self.assertGreaterEqual(len(compound), 5)

    def test_the_polish_of_the_outside_review(self):
        # Round 4 polish: no hand twice inside two beats in the sequences the review named; the snare roll of bar 126
        # punched on every beat; the nave's four identical drum bars (57-60) one rampart cell four times (the Ash
        # field's bars 2-5 were too, until the owner's headset run found the opening overwhelming); the breach
        # carrying a defender in the verse; the volley on the last hit.
        chart, bar = self.chart, self.chart.bar
        hands = {}
        for h in chart.hits:
            if h[1] == "s":
                hands.setdefault(round(chart.beat_at(h[0]), 2), set()).add(-1 if h[2] < -.01 else 1 if h[2] > .01 else 0)
        for first, last in ((bar(27), bar(29)), (bar(71), bar(73))):
            moments = sorted(b for b in hands if first <= b < last)
            for a, b in zip(moments, moments[1:]):
                if b - a <= 1.01:
                    self.assertFalse(hands[a] & hands[b] - {0}, (a, b))
        self.assertEqual(sorted(b for b in hands if bar(126) <= b < bar(127)), [bar(126)])

        def cell(number):
            rows = [(round(chart.beat_at(t) - bar(number), 2), bool(row["obstacles"] or row.get("dynamic")))
                    for t, row in chart.rows.items() if bar(number) - .01 <= chart.beat_at(t) < bar(number + 1) - .01]
            moves = sorted(at for at, move in rows if move)
            shots = sorted({round(chart.beat_at(h[0]) - bar(number), 2) for h in chart.hits
                            if bar(number) - .01 <= chart.beat_at(h[0]) < bar(number + 1) - .01})
            return moves, shots

        for numbers in ((57, 58, 59, 60),):
            shapes = [cell(n) for n in numbers]
            self.assertTrue(all(shape == shapes[0] for shape in shapes), numbers)
            self.assertEqual(shapes[0], ([1.0, 3.0], [0.0, 1.0, 3.0]))
        # Polish 2: the barrage's breach (bar 36) no longer carries one: with an outer pillar on its open side two
        # beats before and after it, a defender there was hidden at his appearance or before his beat.
        for number, carries in ((12, True), (36, False)):
            breach = [row for t, row in chart.rows.items() if abs(chart.beat_at(t) - bar(number, 2)) < .01
                      and len(row["obstacles"]) == 2]
            carried = [h for h in chart.hits if abs(chart.beat_at(h[0]) - bar(number, 2)) < .01 and h[1] != "s"]
            self.assertTrue(breach, number)
            self.assertEqual(bool(carried), carries, number)
        last = max(h[0] for h in chart.hits)
        self.assertEqual(sorted(h[1] for h in chart.hits if abs(h[0] - last) < .01), ["c", "n", "n"])

    def test_the_opening_teaches_the_rampart_calmly(self):
        # Polish 2, after the owner's headset run ("a little overwhelming ... dodges crazy obstructing view"). In the
        # first eight bars one obstacle at a time (four beats or more apart) and never more than two enemies in view
        # (a pop-in from its appearance, a runner for the 1.25 s of its run); level-wide, an enemy a lean carries
        # stands on the pillar's open side: on its own side it was behind that pillar for its last quarter second.
        from gunkata.obstacle_shells import CENTRES

        chart, bar = self.chart, self.chart.bar
        opening = sorted(chart.beat_at(t) for t in self.moves if chart.beat_at(t) < bar(9))
        self.assertGreaterEqual(len(opening), 4)
        self.assertTrue(all(b - a >= 4 - .01 for a, b in zip(opening, opening[1:])), opening)
        windows = []
        for t, kind, *_, name in chart.hits:
            if kind != "s" and chart.beat_at(t) < bar(9):
                lead = chart.pop_lead * chart.unit if name.startswith("BeatSpawn") else 1.25
                windows.append((t - lead, t))
        for start, _ in windows:
            self.assertLessEqual(sum(a <= start + .01 <= b for a, b in windows), 2, start)
        for t, row in chart.rows.items():
            sides = {(CENTRES[o["placement"]] if "placement" in o else float(o["localOffset"].split(",")[0]))
                     for o in (*row["obstacles"], *row.get("dynamic", ())) if o["type"] == "Sidestep"}
            side = max(sides, key=abs, default=0.0)
            if abs(side) < .1:
                continue
            for h in chart.hits:
                if abs(h[0] - t) < .01 and h[1] != "s" and abs(h[2]) > .1:
                    self.assertLess(h[2] * side, 0, (round(t, 2), h))

    def test_the_round_three_chart_still_builds(self):
        # One line reverts the level (gunkata/scenes.py, EMPEROR_CHART): the chart before stays buildable.
        from gunkata.scenes import emperor_chart_r3

        old = emperor_chart_r3(DURATION)
        self.assertGreater(len(old.hits), 300)
        self.assertEqual(sum(h[1] == "s" for h in old.hits), 76)

    def test_strikes_come_in_punch_sequences(self):
        # A strike moment within two beats of the next belongs to its run. Half the strikes or more are in
        # runs of four or more (the punch sequences); the rest are short cells handed to and from shots. Every
        # strike alone is a guard for each hand (the stops, the missile, the breach, the boss) or a guard that a
        # lean carries: within a beat of a pillar (the walker's plate, the keep's plate, the demon gallery).
        moments = sorted({round(t, 3) for t in self.strikes})
        unit = self.chart.unit
        shots = sorted(h[0] for h in self.chart.hits if h[1] != "s")
        pillars = [t for t, row in self.chart.rows.items()
                   if any(o["type"] == "Sidestep" for o in (*row["obstacles"], *row.get("dynamic", ())))]
        # Hand-offs (docs/patterns.md, "Feel"): a quarter to a half of the strikes have a shot as the moment
        # just before or after them, within two beats.
        handed = 0
        for t in moments:
            before = [s for s in shots if t - 2 * unit - .01 <= s < t - .01]
            after = [s for s in shots if t + .01 < s <= t + 2 * unit + .01]
            nearest_strike_before = max((m for m in moments if m < t - .01), default=-9)
            nearest_strike_after = min((m for m in moments if m > t + .01), default=9e9)
            if (before and max(before) > nearest_strike_before) or (after and min(after) < nearest_strike_after):
                handed += 1
        self.assertGreaterEqual(handed / len(moments), .25)
        self.assertLessEqual(handed / len(moments), .55)
        runs, current = [], [moments[0]]
        for t in moments[1:]:
            if t - current[-1] <= 2 * self.chart.unit + .01:
                current.append(t)
            else:
                runs.append(current)
                current = [t]
        runs.append(current)
        long = sum(sum(abs(s - m) < 1e-3 for s in self.strikes for m in run) for run in runs if len(run) >= 4)
        self.assertGreaterEqual(long / len(self.strikes), .45)
        self.assertGreaterEqual(sum(len(run) >= 4 for run in runs), 5)
        for run in runs:
            if len(run) == 1:
                both = sum(abs(s - run[0]) < 1e-3 for s in self.strikes) == 2
                leaned = any(abs(run[0] - p) <= unit + .01 for p in pillars)
                # or a one-strike cell: a wall before it, a shot straight after it
                framed = any(0 < run[0] - s <= 3 * unit + .01 for s in shots) and \
                    any(0 < s - run[0] <= 2 * unit + .01 for s in shots)
                self.assertTrue(both or leaned or framed, run[0])
        # Each strike sits on a whole beat or on a drum of a fill: no 1.5-beat drift through a run.
        off = sum(abs(b - round(b)) > .06 for b in (self.chart.beat_at(t) for t in moments))
        self.assertLessEqual(off / len(moments), .15)

    def test_passages_are_given_to_one_verb_or_a_pair(self):
        # Round 4: the ramparts pair the body with the gun (a lean carrying an enemy is two verbs at once), so
        # fewer four-bar blocks are one verb than before; none mixes all three, and the volleys stay.
        lines, flags = self.chart.texture(0)
        self.assertTrue(all("few passages of one verb" in f for f in flags), flags)
        one, three = (float(v) for v in re.findall(r"(\d+)% ", lines[0])[:2])
        self.assertGreaterEqual(one, 20)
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
        # Each moment its own event (docs/worlds.md, "Set pieces must survive a restart"): the guns open (torso and
        # head); the stomp (the left thigh, shin and foot); the crouch (the walker, the right leg's three parts and
        # a fold joint inside each of the left leg's); the end (two thrown pieces) and their bursts as they land.
        self.assertEqual(counts[GATE_TITAN_SIGNAL], 2)
        self.assertEqual(counts[BOSS_SIGNAL], 3)
        self.assertEqual(counts[BOSS_CROUCH_SIGNAL], 7)
        self.assertEqual(counts[BOSS_DEATH_SIGNAL], 2)
        self.assertEqual(counts[BOSS_BURST_SIGNAL], 2)
        events = dict((name, time) for time, name in stage.events)
        self.assertEqual((events[GATE_TITAN_SIGNAL], events[BOSS_SIGNAL], events[BOSS_CROUCH_SIGNAL],
                          events[BOSS_DEATH_SIGNAL]), (BOSS_FIRE, BOSS_STOMP, BOSS_CROUCH, BOSS_DEATH))
        self.assertAlmostEqual(events[BOSS_BURST_SIGNAL], BOSS_DEATH + .98, places=3)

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
