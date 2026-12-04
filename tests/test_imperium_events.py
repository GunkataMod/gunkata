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
        # Round 5: the pod wall of bar 66 (one each side); a bunker in the trench verse (9), two at the last stand (111).
        self.assertEqual((len(chart.pods), len(chart.bunkers)), (2, 3))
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
    """The Basilica's identity (round 5, gunkata/levels/r5/emperor.py and the plan in its docstring): a siege.

    The level opens on the gun alone; the body works hard in a few passages on the song's best moments (the trench
    chorus, the walker, the nave, the demon gallery, the half time, the Warhound, the breakdown, the Thunderhawk, the
    gallop) and the gun works alone for long stretches between. THE WALL (four or five knights inside 1.5 s, clear
    before, an empty bar after) is the signature, seven times. Strikes trace the drums in a few punch runs.
    """

    # Passages the plan gives to the gun alone, and those that work the body (bars, first to one past the last).
    GUN_ALONE = ((1, 17), (26, 41), (63, 73), (79, 87), (111, 119), (133, 141))
    BODY = ((17, 25), (41, 49), (55, 63), (73, 79), (87, 91), (97, 101), (103, 109), (119, 121), (150, 159))
    WALLS = ((16, 1), (26, 1), (33, 1), (66, 1), (101, 1), (127, 1))

    def setUp(self):
        self.chart = emperor_chart(DURATION)
        self.moves = sorted(t for t, row in self.chart.rows.items() if row["obstacles"] or row.get("dynamic"))
        self.strikes = sorted(h[0] for h in self.chart.hits if h[1] == "s")

    def _in(self, first, stop):
        bar = self.chart.bar
        return [t for t in self.moves if bar(first) - .01 <= self.chart.beat_at(t) < bar(stop) - .01]

    def test_the_body_works_in_its_passages_and_the_gun_between(self):
        chart, minutes = self.chart, DURATION / 60
        ducks = [t for t in self.moves if any(o["type"] != "Sidestep" for o in
                                               (*chart.rows[t]["obstacles"], *chart.rows[t].get("dynamic", ())))]
        self.assertGreaterEqual(len(ducks) / minutes, 3.5)                  # 4.2 a minute (round 4: 5.5 or more)
        self.assertGreaterEqual(len(self.moves) / minutes, 14)              # squats and leans together: 16.6
        self.assertGreaterEqual(len(chart.hits) / minutes, 65)              # 74
        self.assertTrue(37 <= len(self.strikes) <= 49, len(self.strikes))   # 43 (round 4 had 16 a minute)
        for first, stop in self.GUN_ALONE:
            self.assertEqual(self._in(first, stop), [], (first, stop))
        for first, stop in self.BODY:
            self.assertGreaterEqual(len(self._in(first, stop)), 4, (first, stop))
        self.assertGreaterEqual(len(self._in(103, 109)), 14)                # the breakdown: the body is the kit
        # From the trench chorus to the gallop no spell without a body move is longer than half a minute.
        inside = [t for t in self.moves if 12 < t < 250]
        gaps = sorted(b - a for a, b in zip(inside, inside[1:]))
        self.assertLess(gaps[-1], 31)
        self.assertLess(gaps[-2], 21)

    def test_the_rampart_takes_cover_on_the_backbeat(self):
        # The rampart taught in the trench chorus (17-24) and at full strength in the nave (55-62): every lean on the
        # backbeat (beats 2 and 4, the snare); in the half time (87-90) on its snare (beat 3). Some dodges carry an
        # enemy (a Near knight on the open side), and a few are compound (a squat with a lean).
        chart = self.chart
        leans = [t for t in self.moves if any(o["type"] == "Sidestep" for o in
                                              (*chart.rows[t]["obstacles"], *chart.rows[t].get("dynamic", ())))]
        for t in leans:
            beat = chart.beat_at(t)
            bar, step = int(beat // 4) + 1, round(beat % 4, 2) % 4
            if 17 <= bar <= 24 or 55 <= bar <= 62:
                self.assertIn(step, (1, 3), (bar, step))
            elif 87 <= bar <= 90:
                self.assertEqual(step, 2, bar)
        self.assertGreaterEqual(sum(1 for t in leans if 17 <= chart.beat_at(t) / 4 + 1 < 25), 7)
        carried = [t for t in self.moves if chart.rows[t]["targets"]]
        self.assertGreaterEqual(len(carried) / len(self.moves), .16)       # 19%
        compound = [t for t in self.moves if len((*chart.rows[t]["obstacles"], *chart.rows[t].get("dynamic", ()))) > 1]
        self.assertGreaterEqual(len(compound), 3)

    def test_the_walls_and_the_nave(self):
        # THE WALL: four knights or more inside 1.5 s of its downbeat, nothing in the 1.5 s before it, the bar after
        # it empty; at 16, 26, 33, 66 (the pods), 101, 127 and on the last hit. The nave (55-62): dodge bars (cover on
        # both snares) answered by shoot bars (the kicks). No hand twice inside three beats. The missile (126) is the
        # level's only moment with both hands. The ending: the last wall, the heavy half a beat after, no strike.
        chart, bar = self.chart, self.chart.bar
        shooters = [h for h in chart.hits if h[1] != "s"]
        for number, beat in self.WALLS:
            t = chart.time(bar(number, beat))
            self.assertGreaterEqual(sum(t - .01 <= h[0] <= t + 1.5 for h in shooters), 4, number)
            # No shooter in the 1.5 s before (the stop's centred guard sits 1.43 s before the chorus wall of 26), except
            # where the plan leads into it: the pod wall of 66 comes 1.25 s after the last rider of 65's stream, and
            # the Warhound's wall of 101 0.8 s after the knight the lean of bar 100 carries.
            clear = {66: 1.0, 101: .6}.get(number, 1.5)
            self.assertFalse([h for h in shooters if t - clear <= h[0] < t - .01], number)
            self.assertFalse([h for h in chart.hits if bar(number + 1) - .01 <= chart.beat_at(h[0]) < bar(number + 2) - .01],
                             number)
        hands = {}
        for h in chart.hits:
            if h[1] == "s":
                hands.setdefault(round(chart.beat_at(h[0]), 2), []).append(-1 if h[2] < -.01 else 1 if h[2] > .01 else 0)
        moments = sorted(hands)
        for a, b in zip(moments, moments[1:]):
            if b - a < 3 - .01:
                self.assertFalse(set(hands[a]) & set(hands[b]) - {0}, (a, b))
        self.assertEqual([b for b in moments if len(hands[b]) > 1], [bar(126)])
        self.assertEqual(sorted(hands[bar(126)]), [-1, 1])

        def cell(number):
            rows = [(round(chart.beat_at(t) - bar(number), 2), bool(row["obstacles"] or row.get("dynamic")))
                    for t, row in chart.rows.items() if bar(number) - .01 <= chart.beat_at(t) < bar(number + 1) - .01]
            moves = sorted(at for at, move in rows if move)
            shots = sorted({round(chart.beat_at(h[0]) - bar(number), 2) for h in chart.hits
                            if bar(number) - .01 <= chart.beat_at(h[0]) < bar(number + 1) - .01})
            return moves, shots

        for number in (55, 57, 59):
            self.assertEqual(cell(number)[0], [1.0, 3.0], number)
            moves, shots = cell(number + 1)
            self.assertEqual(moves, [], number + 1)
            self.assertTrue({0.0, 2.0} <= set(shots), number + 1)
        last = max(h[0] for h in chart.hits)
        self.assertEqual([h[1] for h in chart.hits if abs(h[0] - last) < .01], ["c"])
        wall = [h for h in chart.hits if abs(chart.beat_at(h[0]) - (chart.beat_at(last) - .5)) < .01]
        self.assertEqual(sorted(h[1] for h in wall), ["n", "n", "n"])
        self.assertTrue(all(chart.beat_at(t) < bar(155) for t in self.strikes))

    def test_the_opening_is_the_gun_alone_and_calm(self):
        # The owner's headset run of round 4 ("a little overwhelming ... dodges crazy obstructing view"): the first
        # sixteen bars have no dodge; the rampart is taught in bar 17 one lean a bar (four beats apart). In the first
        # sixteen bars never more than two enemies in view (a pop-in from its appearance, a runner for the 1.25 s of
        # its run), except in bar 7, the top of the opening's count axis (a pair of runners on 2 and on 4): four at
        # most there. Level-wide, an enemy a lean carries stands on the pillar's open side: on its own side it was behind
        # that pillar for its last quarter second. Pop-ins appear on the beat they are written on, and at most 30% of
        # the shooters fire early (temper_early).
        from gunkata.obstacle_shells import CENTRES

        chart, bar = self.chart, self.chart.bar
        self.assertEqual(chart.pop_lead, 0)
        shooters = [t for row in chart.rows.values() for t in row["targets"] if t.get("enemyType") != "Shield"]
        early = sum(t["enemySequence"] == "BeatSpawn_Stationary_Early" for t in shooters)
        self.assertLessEqual(early / len(shooters), .30)
        self.assertFalse([t for t in self.moves if chart.beat_at(t) < bar(17) - .01])
        taught = sorted(chart.beat_at(t) for t in self._in(17, 19))
        self.assertEqual(len(taught), 2)
        self.assertGreaterEqual(taught[1] - taught[0], 4 - .01)
        windows = []
        for t, kind, *_, name in chart.hits:
            if kind != "s" and chart.beat_at(t) < bar(17):
                lead = chart.pop_lead * chart.unit if name.startswith("BeatSpawn") else 1.25
                windows.append((t - lead, t))
        for start, end in windows:
            most = 4 if bar(7) - .01 <= chart.beat_at(end) < bar(8) - .01 else 2
            self.assertLessEqual(sum(a <= start + .01 <= b for a, b in windows), most, start)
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

    def test_the_round_four_chart_still_builds_through_its_switch(self):
        # GUNKATA_EMPEROR_CHART=r4 builds the chart before round 5 (gunkata/imperium_chart.py).
        import os
        from unittest import mock

        from gunkata.imperium_chart import emperor_chart_r4

        with mock.patch.dict(os.environ, {"GUNKATA_EMPEROR_CHART": "r4"}):
            old = emperor_chart(DURATION)
        self.assertEqual(len(old.hits), len(emperor_chart_r4(DURATION).hits))
        self.assertEqual((len(old.pods), len(old.bunkers)), (4, 3))
        self.assertNotEqual(len(old.hits), len(self.chart.hits))

    def test_strikes_come_in_punch_runs_on_the_drums(self):
        # A strike moment within two beats of the next belongs to its run. Four runs of four or more (the guitars at 36,
        # the charge's fill at 85, the sanctuary at 133 and 134) hold 40% or more of the strikes; the rest are short
        # cells handed to and from shots. Every strike alone is a guard for each hand, a guard that a lean carries
        # (within a beat of a pillar), a one-strike cell framed by shots, or a centred guard at a cadence.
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
        self.assertGreaterEqual(long / len(self.strikes), .40)             # 44%
        self.assertGreaterEqual(sum(len(run) >= 4 for run in runs), 4)
        starts = sorted(round(self.chart.beat_at(run[0]) / 4 + 1) for run in runs if len(run) >= 4)
        self.assertEqual(starts, [36, 85, 133, 135], starts)
        for run in runs:
            if len(run) == 1:
                both = sum(abs(s - run[0]) < 1e-3 for s in self.strikes) == 2
                leaned = any(abs(run[0] - p) <= unit + .01 for p in pillars)
                # or a one-strike cell: a wall before it, a shot straight after it
                framed = any(0 < run[0] - s <= 3 * unit + .01 for s in shots) and \
                    any(0 < s - run[0] <= 2 * unit + .01 for s in shots)
                # or a centred guard at a cadence (the stop of 25, the snare roll's end at 110, the walker going up)
                centred = [h for h in self.chart.hits if abs(h[0] - run[0]) < 1e-3 and h[1] == "s" and abs(h[2]) < .01]
                self.assertTrue(both or leaned or framed or centred, run[0])
        # Each strike sits on a whole beat or on a drum of a fill (the stops, the snare roll, the bursts): a fifth
        # at most off the whole beat.
        off = sum(abs(b - round(b)) > .06 for b in (self.chart.beat_at(t) for t in moments))
        self.assertLessEqual(off / len(moments), .20)                      # 17%

    def test_passages_are_given_to_one_verb_with_a_fused_climax(self):
        # Round 5: one verb per passage, the dodge passages carrying knights; all three verbs at once only at the
        # walker, the nave's edges and the gallop. The volleys stay.
        lines, flags = self.chart.texture(0)
        one, three = (float(v) for v in re.findall(r"(\d+)% ", lines[0])[:2])
        self.assertGreaterEqual(one, 30)                                    # 35%
        self.assertLessEqual(three, 14)                                     # 12% (round 4: 5% or less)
        # Volleys: a run of a dozen shots or more with neither a strike nor a dodge between.
        events = sorted({(round(h[0], 2), "strike" if h[1] == "s" else "shot") for h in self.chart.hits}
                        | {(round(t, 2), "move") for t in self.moves})
        longest, run, last = 0, 0, None
        for _, kind in events:
            run = run + 1 if kind == last else 1
            last = kind
            if kind == "shot":
                longest = max(longest, run)
        self.assertGreaterEqual(longest, 24)                                # 32


class BossTests(unittest.TestCase):
    def test_boss_times_are_the_charts_beats(self):
        chart = emperor_chart(DURATION)
        bar = chart.bar
        for seconds, beat in ((BOSS_FIRE, bar(139)), (BOSS_STOMP, bar(141, 3)), (BOSS_CROUCH, bar(142)),
                              (BOSS_PILLAR, bar(144, 3)), (BOSS_DUCK, bar(145)), (BOSS_DEATH, bar(145, 3))):
            self.assertAlmostEqual(seconds, chart.time(beat), delta=.002)

    def test_the_passage_is_dodge_dodge_guard_with_the_gunners_on_the_bar(self):
        # Round 5: round 4's figure, ending on one centred guard as the walker goes up (round 4 had one per hand).
        for modkit in (False, True):
            chart = emperor_chart(DURATION, modkit)
            rows = {round(t, 2): row for t, row in chart.rows.items()}
            pillar, duck = rows[round(BOSS_PILLAR, 2)], rows[round(BOSS_DUCK, 2)]
            for row, kind in ((pillar, "Sidestep"), (duck, "LimboShort")):
                found = [o["type"] for o in (*row["obstacles"], *row.get("dynamic", ()))]
                self.assertEqual(found, [kind])
            strike = rows[round(BOSS_DEATH, 2)]["targets"]
            self.assertEqual([t["enemyType"] for t in strike], ["Shield"])
            self.assertEqual(float(strike[0]["enemyOffset"].split(",")[0]), 0.0)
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
