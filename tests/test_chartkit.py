import legacy_levels  # noqa: F401  pins the 3.x Derezzed for this module
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import json
import unittest

from gunkata.chartkit import Chart, SHIELD_PULL, stock_sequences
from gunkata.export import _receiver_counts
from gunkata.scenes import ENEMY_SETS, song_scene

DURATIONS = {"derezzed": 105.047, "genesis": 235.009, "emperor": 259.738}


def setUpModule():          # a test of the 3.x level: since 4.0.0 derezzed is the chase
    legacy_levels.pin()


def tearDownModule():
    legacy_levels.unpin()


def _components(node):
    yield from node.get("components", ())
    for child in node.get("children", ()):
        yield from _components(child)


class ChartKitTests(unittest.TestCase):
    def test_phrase_places_enemies_and_obstacles_on_the_beat(self):
        chart = Chart(120, 0.17, 60)
        chart.phrase(8, "n-1 t+2:bsE . |L&nN0 _ s+", mirror=True)
        rows = {round(float(row["time"]), 3): row for row in chart.beat_data()}
        first = rows[4.17]["targets"][0]
        self.assertEqual((first["enemyType"], first["placement"], first["enemySequence"]),
                         ("Normal", "1,0", "__DefaultEnemySequence"))
        # A mirrored runner on the right enters from the right.
        self.assertEqual([v[:6] for v in first["enemyOffset"].split(",")[4::2]], ["0.7071", "-0.707"])
        # A pop-in is written on the beat it should be shot on and appears a beat earlier.
        second = rows[4.17]["targets"][1]
        self.assertEqual((second["enemyType"], second["placement"], second["enemySequence"]),
                         ("Tough", "-2,0", "BeatSpawn_Stationary_Early"))
        self.assertEqual(rows[5.67]["obstacles"], [{"type": "Sidestep", "placement": "Right"}])
        self.assertEqual(rows[5.67]["targets"][0]["distance"], "Near")
        self.assertEqual(rows[6.17]["obstacles"], [{"type": "LimboShort", "placement": "Center"}])

    def test_shield_guard_uses_the_built_in_recipe(self):
        chart = Chart(120, 0.17, 60)
        chart.phrase(8, "s+")
        guard = chart.beat_data()[0]["targets"][0]
        offset = [float(v) for v in guard["enemyOffset"].split(",")]
        self.assertEqual((guard["enemyType"], guard["distance"], guard["placement"], guard["enemySequence"]),
                         ("Shield", "Middle", "0,0", "__DefaultShieldRun"))
        # Middle range is 12 m, so the guard finishes its run a metre in front of the rail.
        self.assertEqual((offset[0], offset[2]), (.5, SHIELD_PULL))

    def test_every_sequence_a_chart_can_name_is_a_stock_sequence(self):
        from gunkata.chartkit import SEQUENCES
        names = {sequence["name"] for sequence in stock_sequences()}
        self.assertLessEqual(set(SEQUENCES.values()), names)

    def test_drift_moves_beats_without_reordering_them(self):
        chart = Chart(150, 0.07, 120, drift=((0, 0), (100, -.06)))
        self.assertAlmostEqual(chart.time(50), 0.07 + 50 * .4 - .03)
        self.assertAlmostEqual(chart.beat_at(chart.time(77.5)), 77.5, places=4)

    def test_receiver_count_multiplies_parts_by_placed_copies(self):
        part = {"type": "LevelEventReceiver", "EventId": "Go", "ActionType": "ScriptedTweenTrigger"}
        model = {"key": "Ship", "object": {"name": "Ship", "components": [], "children": [
            {"name": "A", "components": [part], "children": [{"name": "B", "components": [part], "children": []}]}]}}
        placed = {"name": "Ship", "point": "0,0,0,0,0,0,1", "scale": "1,1,1"}
        art = {"propsDictionary": [model], "dynamicProps": [placed],
               "dynamicCullingRanges": [{"range": "0,1", "members": [placed]}]}
        self.assertEqual(_receiver_counts(art), {"Go": 4})


class SceneTests(unittest.TestCase):
    def test_song_scenes_build_clean_charts_on_stock_sequences(self):
        names = {sequence["name"] for sequence in stock_sequences()}
        for track, duration in DURATIONS.items():
            with self.subTest(track=track):
                draft, stage, review = song_scene(track, duration)
                self.assertNotIn("!", review)
                self.assertEqual(stage.enemy_set, ENEMY_SETS[track])
                targets = [t for row in draft["beat_data"] for t in row["targets"]]
                self.assertGreater(len(targets) * 60 / duration, 52)
                self.assertLessEqual({t["enemySequence"] for t in targets}, names)
                for target in targets:
                    column, row = (int(v) for v in target["placement"].split(","))
                    self.assertLessEqual(abs(column), 3)
                    self.assertIn(row, (0, 1, 2))
                    if row:
                        # Nobody runs along a perch: raised enemies appear in place.
                        self.assertIn("Stationary", target["enemySequence"])
                    if target["enemyType"] == "Shield":
                        self.assertEqual(column, 0)
                        self.assertLessEqual(abs(float(target["enemyOffset"].split(",")[0])), .8)
                raised = sum(int(t["placement"].split(",")[1]) > 0 for t in targets)
                strikes = sum(t["enemyType"] == "Shield" for t in targets)
                self.assertGreater(raised, len(targets) * .08)
                # Each level's own strike share, from its identity (docs/patterns.md, "Identity"), not one
                # house rule for all: the Basilica meets each charge hand to hand in punch sequences.
                # The reworked charts spend fewer strikes in fewer, longer runs: the Grid is a gun level now.
                least = {"emperor": .12, "derezzed": .08}.get(track, .12)
                self.assertGreater(strikes, len(targets) * least)
                self.assertGreaterEqual(sum(len(row["targets"]) >= 3 for row in draft["beat_data"]), 1)
                perch_count = sum(member["name"].startswith(("Perch", "Span")) for group in stage.art["staticCullingRanges"]
                                  for member in group["members"])
                if track == "emperor":
                    # The Basilica stands its raised enemies on built works (gunkata/basilica_works.py): the
                    # build refuses a floating enemy, and only a few keep a perch, where a set piece moves.
                    self.assertLessEqual(perch_count, raised * .15)
                elif track == "derezzed":
                    # The Grid builds a deck under every raised enemy in its places (gunkata/grid_places.py,
                    # tests/test_grid_places.py): no hex pad is left.
                    self.assertEqual(perch_count, 0)
                elif track == "genesis":
                    # The hotel stands its raised enemies on galleries, opera boxes and bridges built from the
                    # chart's spots (gunkata/hotel_galleries.py, tests/test_hotel_galleries.py): no pole perch.
                    self.assertEqual(perch_count, 0)
                else:
                    self.assertGreaterEqual(perch_count, raised * .6)
                # Enemies that fire a quarter second after appearing are capped at 30% of the shooters
                # (gunkata/levels/r5/__init__.py, temper_early).
                shooters = [t for t in targets if t["enemyType"] != "Shield"]
                early = sum(t["enemySequence"] == "BeatSpawn_Stationary_Early" for t in shooters)
                self.assertLessEqual(early, .30 * len(shooters))
                self.assertTrue(all(group["members"] for key in ("staticCullingRanges", "dynamicCullingRanges")
                                    for group in stage.art[key]))
                times = [float(row["time"]) for row in draft["beat_data"]]
                self.assertEqual(times, sorted(times))
                json.dumps(stage.art)

    def test_ships_land_long_before_their_duck_bars(self):
        from gunkata.grid_chase import FLYOVERS

        draft, stage, _ = song_scene("derezzed", DURATIONS["derezzed"])
        # The bars under the ships rise at the last moment, which only the Rocks set can do.
        self.assertEqual(stage.obstacle_set, "Rocks")
        ducks = {round(float(row["time"]), 2) for row in draft["beat_data"]
                 if any(o["type"] == "LimboShort" for o in row["dynamicObstacles"])}
        plain = sum(len(row["obstacles"]) for row in draft["beat_data"])
        shells = sum(member["name"].startswith("Shell") for group in stage.art["staticCullingRanges"]
                     for member in group["members"])
        self.assertEqual(shells, plain)
        for cue, move, signal, _ in FLYOVERS:
            self.assertIn(round(move, 2), ducks)
            self.assertGreaterEqual(move - cue, 4.5)       # down with about three seconds to spare
            self.assertIn(signal, {name for _, name in stage.events})
            # Nobody on the floor stands in or beyond the landed ship: they are on pads or on its wings, or
            # they are Near and two seconds or more short of it (the sightline check sees those clear).
            for row in draft["beat_data"]:
                if move - 3.5 < float(row["time"]) <= move:
                    for target in row["targets"]:
                        if target["enemyType"] != "Shield":
                            height = int(target["placement"].split(",")[1]) * 4 + float(target["enemyOffset"].split(",")[1])
                            if target.get("distance") == "Near" and float(row["time"]) <= move - 2:
                                continue
                            self.assertGreater(height, 2)

    def test_a_guard_must_not_run_through_a_later_obstacle(self):
        chart = Chart(120, 0.0, 60)
        chart.phrase(8, "|R |L s- |L", .5)          # dodge, dodge, punch is fine; the pillar after it is not
        _, problems = chart.report()
        self.assertEqual(sum("runs through" in p for p in problems), 1)
        later = Chart(120, 0.0, 60)
        later.phrase(8, "s- . |L")
        text, problems = later.report()
        self.assertFalse(any("runs through" in p for p in problems))
        self.assertIn("note: punch leads into a dodge", text)

    def test_pop_ins_appear_ahead_and_crowding_is_reported(self):
        chart = Chart(150, 0.0, 60)
        self.assertEqual(chart.pop_lead, 2)
        chart.phrase(8, "n0^ . s0&n+2 . n-3&n-2&n-1&n0&n+1&n+2&n+3")
        self.assertEqual(sorted(round(float(row["time"]), 2) for row in chart.beat_data()), [2.4, 4.0, 4.8])
        _, problems = chart.report()
        self.assertTrue(any("strike" in p or "guard" in p for p in problems))
        self.assertTrue(any("7 shooters on one beat" in p for p in problems))

    def test_shooter_groups_are_notes_until_seven(self):
        chart = Chart(120, 0.0, 30)
        chart.phrase(8, "n-2&n-1&n0&n+1")
        text, problems = chart.report()
        self.assertIn("note: 4 shooters on one beat", text)
        self.assertFalse(any("shooters" in p for p in problems))
        chart.phrase(12, "n-2&n-1&n0&n+1")
        self.assertIn("more than about one beat a minute", chart.report()[0])

    def test_fast_guard_has_two_beats_before_a_dodge(self):
        chart = Chart(180, 0.0, 30)
        chart.phrase(8, "s- . |L", .75)
        self.assertTrue(any("runs through" in p for p in chart.report()[1]))

    def test_accent_report_lists_strikes_and_shots_that_land_on_nothing(self):
        chart = Chart(120, 0.0, 60)
        chart.phrase(8, "n-1 t+2^ s+ cN0:bsE", .5)          # 4.0, 4.25, 4.5 and 4.75 s
        cells = [{"time": 4.0, "kick": 1, "snare": 0, "tune": 0}, {"time": 4.25, "kick": 0, "snare": 0, "tune": .1},
                 {"time": 4.5, "kick": 0, "snare": 0, "tune": 1}, {"time": 4.75, "kick": 0, "snare": 0, "tune": .5}]
        self.assertEqual(chart.against({"grid": cells}), [
            "  strikes on a drum hit: 0/1; shots on a drum or note: 2/3",
            "  strikes with no drum under them (aim for 70% or more on a drum; consider moving these; time, bar and beat by Chart.bar, token):",
            "       4.50s  bar 3 beat 2  s+",            # a note alone does not carry a strike
            "  shots with no drum or note under them (aim for 75% or more on one; consider moving these; time, bar and beat by Chart.bar, token):",
            "       4.25s  bar 3 beat 1.5  t+2^"])
        self.assertEqual(chart.bar(3, 1.5), 8.5)
        cells[1]["tune"] = cells[2]["snare"] = 1
        self.assertEqual(chart.against({"grid": cells}),
                         ["  strikes on a drum hit: 1/1; shots on a drum or note: 3/3"])

    def test_level_list_fields_are_whole_numbers(self):
        import io
        import zipfile

        from gunkata.export import build_scene
        from test_export import ogg_identification_fixture

        draft, stage, _ = song_scene("emperor", DURATIONS["emperor"])
        data = build_scene(draft, title="T", stage=stage, audio=ogg_identification_fixture(DURATIONS["emperor"]))
        level = json.loads(zipfile.ZipFile(io.BytesIO(data)).read("level.pw"))
        # The game's level list skips a level whose previewTime is not an integer.
        self.assertIsInstance(level["previewTime"], int)

    def test_a_raised_enemy_must_stand_on_something(self):
        from gunkata.perches import perches

        chart = Chart(150, 0.07, 60)
        chart.phrase(8, "n-1^ n0^^ nF+2^ b0^ m-")
        _, placements = perches("basilica", chart.perches)
        self.assertEqual(chart.floating(placements), [])
        # Take one perch away and the enemy that stood on it is reported.
        self.assertEqual(len(chart.floating(placements[1:])), 1)
        # A trailing `!` leaves the perch out and is taken as a promise that scenery is there.
        bare = Chart(150, 0.07, 60)
        bare.phrase(8, "n0^^!")
        self.assertEqual((bare.perches, len(bare.on_scenery), bare.floating([])), ([], 1, []))
        # None of the shipped charts relies on that promise.
        import inspect

        from gunkata import scenes
        self.assertNotIn("^!", inspect.getsource(scenes))

    def test_emperor_mod_kit_build_paints_and_hides_while_stock_stays_stock(self):
        stock_draft, stock, _ = song_scene("emperor", DURATIONS["emperor"])
        draft, stage, _ = song_scene("emperor", DURATIONS["emperor"], modkit=True)
        # Stock: the Castle set's own stone, no shells, and no material a stock game lacks.
        self.assertEqual((stock.obstacle_set, stage.obstacle_set), ("Castle", "Hidden"))
        self.assertNotIn("LiveMat_Paint", json.dumps(stock.art))
        self.assertNotIn("LiveMat_Flat", json.dumps(stock.art))
        self.assertEqual(sum(len(row["dynamicObstacles"]) for row in stock_draft["beat_data"]), 0)
        self.assertFalse(any(m["name"].startswith("Shell") for g in stock.art["staticCullingRanges"] for m in g["members"]))
        # Mod kit: the nine obstacles inside dodge props rise unseen (two of them the gate Warhound's foot
        # and ram bar), every other one has a shell, and the four beam props (three yokes and the lintel)
        # get the bar's end posts. The ram bar brings its own.
        painted = json.dumps(stage.art)
        for name in ("Paint_Blue", "Paint_Red", "Paint_Gold", "Paint_Bone", "Paint_Gunmetal", "Flat_Gold"):
            self.assertIn("LiveMat_" + name, painted)
        plain = sum(len(row["obstacles"]) for row in draft["beat_data"])
        rising = sum(len(row["dynamicObstacles"]) for row in draft["beat_data"])
        names = [m["name"] for g in stage.art["staticCullingRanges"] for m in g["members"]]
        self.assertEqual(rising, 9)
        self.assertEqual(plain + rising, sum(len(row["obstacles"]) for row in stock_draft["beat_data"]))
        self.assertEqual(sum(n.startswith("ShellBasilicaPiers") for n in names), 4)
        self.assertEqual(sum(n.startswith("Shell") for n in names), plain + 4)
        self.assertIn("ImperiumBanner", names)

    def test_warhound_guns_show_a_flash_and_a_tracer_with_each_recoil(self):
        from gunkata.imperium_stage import (BOSS_FIRE, GATE_SHOTS, GATE_TITAN_SIGNAL, HIDE, MUZZLES, PLASMA_LAG,
                                            SHOT_GAP, STRIDER_SHOTS, STRIDER_SIGNAL, STRIDER_WALKS, gate_titan_prop,
                                            shot_signal)

        _, stage, _ = song_scene("emperor", DURATIONS["emperor"])
        counts = _receiver_counts(stage.art)
        events = dict((name, at) for at, name in stage.events)
        # Torso and head turn on the first event; each shot of each arm is its own event, heard by three joints:
        # the arm's recoil, its flash and its tracer (docs/worlds.md, "Set pieces must survive a restart").
        self.assertEqual(counts[GATE_TITAN_SIGNAL], 2)
        self.assertEqual(counts[STRIDER_SIGNAL], 6)               # the walk: walker, torso, both legs and shins
        for signal, fired, shots in ((GATE_TITAN_SIGNAL, BOSS_FIRE, GATE_SHOTS),
                                     (STRIDER_SIGNAL, STRIDER_WALKS, STRIDER_SHOTS)):
            for label, lag in (("R", 0.0), ("L", PLASMA_LAG)):
                for shot in range(shots):
                    name = shot_signal(signal, label, shot)
                    self.assertEqual(counts[name], 3, name)
                    self.assertAlmostEqual(events[name], fired + lag + shot * SHOT_GAP, places=3)

        def scripts(node, found):
            for part in node.get("components", ()):
                if part["type"] == "ScriptedTween":
                    found[node["name"]] = part["Script"]
            for child in node.get("children", ()):
                scripts(child, found)
            return found

        found = scripts(gate_titan_prop()["object"], {})
        for label in ("R", "L"):
            for shot in range(GATE_SHOTS):
                parts = [f"TitanArm{label}" + (f"Shot{shot}" if shot else ""), f"TitanFlash{label}Shot{shot}",
                         f"TitanTracer{label}Shot{shot}"]
                for part in parts:
                    self.assertNotIn(";W", ";" + found[part])
                recoil, flash, tracer = (found[part].rstrip(";").split(";") for part in parts)
                # Each a fraction of a second, and over before the next shot.
                for fields in (recoil, flash, tracer):
                    self.assertLess(sum(float(v) for v in fields[3::4]), SHOT_GAP)
                # The tracer comes up from where it waits to the muzzle and flies straight along the barrel.
                up = [float(v) for v in tracer[2].split(",")]
                far = [float(v) for v in tracer[6].split(",")]
                self.assertEqual(up, [-v for v in HIDE])
                self.assertEqual(far[:2], up[:2])
                self.assertGreaterEqual(up[2] - far[2], 40 / 1.3)
                self.assertEqual(tracer[-2], "0,0,0")                    # and back down: ends where it began
        self.assertTrue(all(m in MUZZLES for m in ("L", "R")))

    def test_emperor_stages_the_imperial_models(self):
        _, stage, _ = song_scene("emperor", DURATIONS["emperor"])
        keys = {model["key"] for model in stage.art["propsDictionary"]}
        self.assertLessEqual({"ImperiumThunderhawk", "ImperiumWarhoundStrider", "ImperiumWarhoundGate"}, keys)
        # No Marine statues beside the route: the mod kit's enemies are Marines, and a statue reads as a target.
        self.assertNotIn("ImperiumMarine", json.dumps(stage.art))
        self.assertNotIn("FortressFractureCarrier", keys)
        counts = _receiver_counts(stage.art)
        # Flight path, bank, five thrown sections, five tumbles, the blast and the missile's flash.
        self.assertEqual(counts["ImperiumHawkInbound"], 2)
        self.assertEqual(counts["ImperiumHawkBreaks"], 12)
        # The missile, its trail and its launch: in the air for a second or so and gone on the hit.
        from gunkata.imperium_stage import HAWK_BREAKS, MISSILE_FLIGHT
        self.assertEqual(counts["ImperiumHawkMissile"], 3)
        launch, = [at for at, name in stage.events if name == "ImperiumHawkMissile"]
        self.assertTrue(1.0 <= MISSILE_FLIGHT <= 1.5)
        self.assertAlmostEqual(launch + .01 + MISSILE_FLIGHT, HAWK_BREAKS, places=3)
        hawk, = [m for m in stage.art["propsDictionary"] if m["key"] == "ImperiumThunderhawk"]
        script, = [c["Script"] for c in _components(hawk["object"]) if c.get("Name") == "ImperiumHawkMissileHawkMissile"]
        self.assertEqual(sum(float(v) for v in script.rstrip(";").split(";")[3::4][:2]), .01 + MISSILE_FLIGHT)


if __name__ == "__main__":
    unittest.main()
