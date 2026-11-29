import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
from io import BytesIO
import json
import unittest
from zipfile import ZipFile

from test_export import ogg_identification_fixture
from tools.review_choreography import FOCUS, review
from gunkata.battlefield import battlefield
from gunkata.productions import BRIEFINGS, PALETTE_CUES, song_scene
from gunkata.export import build_scene
from gunkata.fortress import LINTEL_DUCK, LINTEL_RELEASE, LINTEL_SIGNAL
from gunkata.grid_rhythm import DEBRIS_DODGE, ESCAPE_DODGES, MOVES
from gunkata.grid_chase import FLYOVERS, LANE_GATES, LIMBO_CENTER_AHEAD
from gunkata.grid_finale import HAZARDS
from gunkata.melee import SEQUENCE, WINDUP
from gunkata.siege_choreography import CHARGE_LEAD, COUNTER_LEAD, EXCHANGES, emperor_draft
from gunkata.terrain import ROAD_Y, SLICE, street_geometry
from gunkata.track_choreography import TRACKS, track_draft


class SongSceneTests(unittest.TestCase):
    def test_featured_set_pieces_have_a_lead_in_and_clear_focus(self):
        lengths = {"derezzed": 105.047, "genesis": 235.009, "emperor": 259.738}
        for track, duration in lengths.items():
            draft, stage = song_scene(track, duration)
            report = review(draft, stage.events, FOCUS[track])
            for window in report["focus_windows"]:
                self.assertTrue(window["ready"], window)

    def test_native_street_runs_through_the_whole_song_with_matching_seams(self):
        for name, track in TRACKS.items():
            plan = track_draft(name, track.duration)
            geo = street_geometry(plan, name)
            self.assertEqual(geo["chunkSlices"][0]["id"], -1)
            self.assertGreater((geo["chunkSlices"][-1]["id"] + 1) * SLICE, 3 * track.duration)
            self.assertEqual(len(geo["chunkData"]), 36 * len(geo["chunkSlices"]))
            prior = None
            for segment in geo["chunkSlices"]:
                self.assertEqual(sum(segment["meshSizes"]), len(segment["tris"]))
                self.assertLess(max(segment["tris"]), len(segment["verts"]))
                points = [tuple(map(float, v.split(","))) for v in segment["verts"]]
                # The first 12 quads form the cross-section of the street.
                cross_section = points[:48]
                leading = {(x, y) for x, y, z in cross_section if z == 0}
                trailing = {(x, y) for x, y, z in cross_section if z == SLICE}
                self.assertIn((0, ROAD_Y), leading)
                if prior is not None:
                    self.assertEqual(prior, leading)
                prior = trailing

    def test_city_archive_preserves_spatial_chart_lighting_and_motion(self):
        for name, track in TRACKS.items():
            plan, stage = song_scene(name, track.duration)
            data = build_scene(plan, title=name, audio=ogg_identification_fixture(track.duration), stage=stage)
            with ZipFile(BytesIO(data)) as archive:
                level = json.loads(archive.read("level.pw"))
                chart, = level["maps"]
                art = json.loads(archive.read(level["sharedLevelArt"]))
                beats = json.loads(archive.read(chart + ".pw_beat"))["beatData"]
                seqs = json.loads(archive.read(level["sequenceDictionary"]))["sequences"]
                geometry = json.loads(archive.read(chart + ".pw_geo"))
                cues = json.loads(archive.read(chart + ".pw_event"))["eventsData"][1]["events"]
                self.assertEqual(archive.read(level["art"]), stage.cover)
                self.assertTrue(stage.cover.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertTrue(all(s["tris"] for s in geometry["chunkSlices"]))
            self.assertTrue(all(p["mainColor"] != p["fogColor"] != p["glowColor"] for p in art["colors"]))
            self.assertEqual((level["previewTime"], level["description"]), BRIEFINGS[name])
            for at, _, main, fog, glow, fade in PALETTE_CUES[name]:
                cue = next(section for section in art["colors"] if section["secondsStart"] == at)
                self.assertEqual((cue["mainColor"], cue["fogColor"], cue["glowColor"], cue["transitionTime"]),
                                 (main, fog, glow, fade))
            for before, after in zip(art["colors"], art["colors"][1:]):
                self.assertEqual(before["secondsEnd"], after["secondsStart"])
                self.assertEqual(before["end"] + 1, after["start"])
            if name == "emperor":
                self.assertEqual(level["obstacleSet"], "Castle")
                self.assertEqual(level["materialPropertiesSet"], "Castle")
                self.assertTrue(all(section["enemyColor"] for section in art["colors"]))
                lintel_beat = next(row for row in beats if float(row["time"]) == LINTEL_DUCK)
                self.assertIn({"type": "LimboShort", "placement": "Center"}, lintel_beat["obstacles"])
                self.assertIn((LINTEL_RELEASE, LINTEL_SIGNAL), stage.events)
            self.assertNotIn("GunkataGridRail", {m["key"] for m in art["propsDictionary"]})
            # Every moving part needs its own firing of the event it listens for.
            self.assertEqual({cue["payload"] for cue in cues}, {event for _, event in stage.events})
            self.assertGreaterEqual(len(cues), len(stage.events))
            self.assertEqual(len({cue["startSample"] for cue in cues}), len(cues))
            targets = [target for beat in beats for target in beat["targets"]]
            self.assertEqual({t["distance"] for t in targets}, {"Near", "Middle", "Far"})
            for target in targets:
                if not target["enemySequence"].startswith("GunkataBikeRide"):
                    self.assertEqual(target["placement"].split(",")[1], "0")
                    self.assertEqual(float(target["enemyOffset"].split(",")[1]), ROAD_Y)
            self.assertGreaterEqual(sum(len(b["targets"]) > 1 for b in beats), 3)
            self.assertEqual({s["name"] for s in seqs}, {t["enemySequence"] for t in targets})
            for t in targets:
                if t["enemySequence"] == "Approach":
                    self.assertEqual(t["distance"], "Far")
                    self.assertTrue(t["placement"].endswith(",0"))

    def test_derezzed_responds_to_the_drum_break_and_return(self):
        plan, _ = song_scene("derezzed", 105.047)
        targets = [e for e in plan["events"] if e["kind"] == "target"]
        times = sorted(e.get("intended_hit", e["time"]) for e in targets)
        self.assertFalse(any(11.17 <= t < 16.17 for t in times))
        self.assertLessEqual(sum(79.17 <= t < 89.17 for t in times), 3)
        self.assertGreaterEqual(sum(92.17 <= t < 102.17 for t in times), 14)
        self.assertTrue(any(abs(b - a - .25) < .001 and abs(c - b - .25) < .001
                            for a, b, c in zip(times, times[1:], times[2:])))

    def test_melee_approaches_serialize_before_their_hits(self):
        draft, stage = song_scene("emperor", 259.738)
        audio = ogg_identification_fixture(draft["duration"])
        with ZipFile(BytesIO(build_scene(draft, title="emperor", audio=audio, stage=stage))) as archive:
            level = json.loads(archive.read("level.pw"))
            chart, = level["maps"]
            beats = json.loads(archive.read(chart + ".pw_beat"))["beatData"]
            sequences = json.loads(archive.read(level["sequenceDictionary"]))["sequences"]
        melee_names = {name for seq in sequences if (name := seq["name"]).startswith(
            (SEQUENCE, "GunkataSiegeCharge", "GunkataSiegeCounter"))}
        for sequence in sequences:
            if sequence["name"] not in melee_names:
                continue
            first, contact, wait = sequence["enemySequence"]
            self.assertEqual([step["enemyAction"] for step in (first, contact, wait)],
                             ["EnemyActionMove", "EnemyActionMove", "EnemyActionWait"])
            self.assertEqual(first["properties"]["LocalEndingPoint"], contact["properties"]["LocalStartingPoint"])
            self.assertEqual(contact["properties"]["LocalEndingPoint"], wait["properties"]["LocalStartingPoint"])
            hold = .55 if sequence["name"].startswith("GunkataSiegeCounter") else .44
            self.assertAlmostEqual(float(contact["properties"]["Duration"]), hold)
            end = wait["properties"]
            self.assertGreater(float(end["SequenceStartTime"]) + float(end["Duration"]), CHARGE_LEAD)
        moments = [(float(beat["time"]), target["distance"], target["enemyType"])
                   for beat in beats for target in beat["targets"] if target["enemySequence"] in melee_names]
        leads = {"charge": CHARGE_LEAD, "counter": COUNTER_LEAD, "whip": WINDUP}
        expected = sorted((round(impact - leads[kind], 6), "Near", "Normal" if kind == "whip" else "Shield")
                          for _, _, hits in EXCHANGES for impact, kind, _ in hits if kind in leads)
        self.assertEqual(moments, expected)

    def test_grid_stutter_uses_three_separate_contacts_with_no_dodge(self):
        draft, _ = song_scene("derezzed", TRACKS["derezzed"].duration)
        contacts = [event for event in draft["events"] if
                    "intended_hit" in event and 49 < event["intended_hit"] < 51]
        self.assertEqual([(e["intended_hit"], e["lane"]) for e in contacts],
                         [(49.189, "right"), (49.940, "left"), (50.692, "right")])
        self.assertTrue(all(event["enemy_type"] == "Shield" for event in contacts))
        self.assertFalse(any(event["kind"] != "target" and 48.15 < event["time"] < 53.74
                             for event in draft["events"]))
        reprise = [event for event in draft["events"] if event.get("landmark", "").startswith("Viaduct stutter")]
        self.assertEqual([(e["intended_hit"], e["lane"]) for e in reprise],
                         [(66.429, "left"), (67.182, "right"), (67.936, "left")])
        moves = [event for event in draft["events"] if event["kind"] != "target"]
        self.assertEqual(len(moves), len(MOVES))
        self.assertTrue(any(e["time"] == DEBRIS_DODGE and e["lane"] == "right" for e in moves))

    def test_grid_viaduct_has_one_readable_burst_between_the_strikes(self):
        draft, stage = song_scene("derezzed", TRACKS["derezzed"].duration)
        result = review(draft, stage.events, FOCUS["derezzed"])
        self.assertEqual(result["static_movement_peak_8s"], 7)
        bodies = [event for event in draft["events"] if event["kind"] != "target" and 55 <= event["time"] < 63.2]
        self.assertEqual([event["lane"] for event in bodies],
                         ["left", "right", "left", "center", "left", "right", "center"])
        for cue, movement, signal, _ in FLYOVERS:
            self.assertIn((cue, signal), stage.events)
            self.assertGreaterEqual(movement - cue, .5)

    def test_grid_counterpunches_follow_ducks_and_land_on_the_open_side(self):
        draft, stage = song_scene("derezzed", TRACKS["derezzed"].duration)
        close = [e for e in draft["events"] if e.get("target_sequence", "").startswith("GunkataGridCounter")]
        self.assertEqual([(e["intended_hit"], e["lane"]) for e in close],
                         [(7.164, "left"), (59.176, "left"), (63.171, "right"),
                          (73.174, "left"), (75.174, "right"), (77.180, "left")])
        for event, (_, duck, _, _) in zip(close[1:3], FLYOVERS):
            self.assertGreater(event["intended_hit"] - duck, .8)
        for event, (step, _, side) in zip(close[3:], ESCAPE_DODGES):
            self.assertGreaterEqual(event["intended_hit"] - step, .9)
            self.assertEqual(event["lane"], "left" if side < 0 else "right")
        for sequence in draft["target_sequences"]:
            if sequence["name"].startswith("GunkataGridCounter"):
                self.assertAlmostEqual(float(sequence["enemySequence"][1]["properties"]["Duration"]), .55)
        for start, at, blocked_side, name in HAZARDS:
            self.assertIn((start, "Gunkata" + name + "Drops"), stage.events)
            self.assertIn((at, "sidestep", -blocked_side), MOVES)

    def test_grid_ships_have_native_ducks_and_share_the_collider_plane(self):
        duration = TRACKS["derezzed"].duration
        draft, stage = song_scene("derezzed", duration)
        data = build_scene(draft, title="Grid Pursuit", audio=ogg_identification_fixture(duration), stage=stage)
        with ZipFile(BytesIO(data)) as archive:
            level = json.loads(archive.read("level.pw"))
            chart, = level["maps"]
            art = json.loads(archive.read(level["sharedLevelArt"]))
            beat = json.loads(archive.read(chart + ".pw_beat"))["beatData"]
        self.assertEqual(level["obstacleSet"], "Normal")
        for cue, movement, signal, _ in FLYOVERS:
            row, = [row for row in beat if abs(float(row["time"]) - movement) < 1e-5]
            self.assertEqual(row["obstacles"], [{"type": "LimboShort", "placement": "Center"}])
            self.assertEqual(row["dynamicObstacles"], [])
            ship, = [member for group in art["dynamicCullingRanges"] for member in group["members"]
                     if member["name"] == signal.removeprefix("Gunkata")]
            x, y, z = map(float, ship["point"].split(",")[:3])
            self.assertEqual((x, y), (0, ROAD_Y))
            self.assertAlmostEqual(z, movement * 3 + LIMBO_CENTER_AHEAD, delta=.005)

    def test_mod_kit_chandelier_is_collider_width_up_to_head_height(self):
        from gunkata.hotel_setpieces import COLLIDER, _slim_chandelier
        from gunkata.modelkit import BODY, GLOW, Node

        node = Node("Chandelier")
        _slim_chandelier(node.shape(BODY), node.shape(GLOW))
        points = [point for _, triangle in node.world_triangles() for point in triangle]
        # It rests 0.12 m up once landed. To 2.1 m it is the collider's width; the tiers above reach wider and to 4 m.
        low = [abs(x) for x, y, _ in points if y + .12 <= 2.1]
        self.assertGreaterEqual(max(low), COLLIDER / 2)
        self.assertLessEqual(max(low), COLLIDER / 2 + .02)
        self.assertLessEqual(min(y for _, y, _ in points) + .12, 0)
        self.assertGreater(max(abs(x) for x, y, _ in points if 2.4 < y + .12 < 4.3), .9)

    def test_emperor_finale_resets_grid_at_recorded_downbeat(self):
        plan = emperor_draft(259.738)
        rate = 48000
        data = build_scene(plan, title="Iron Siege", audio=ogg_identification_fixture(plan["duration"], rate),
                           stage=battlefield(plan, siege=True))
        with ZipFile(BytesIO(data)) as archive:
            chart, = json.loads(archive.read("level.pw"))["maps"]
            event_map = json.loads(archive.read(chart + ".pw_event"))
            sections = event_map["tempoSections"]
            events = next(t["events"] for t in event_map["eventsData"] if t["track"] == "Event")
            self.assertIn({"startSample": "9601680", "endSample": "9601680",
                           "payload": "AshfieldFleetPass"}, events)
            manifest = json.loads(archive.read("level.pw"))
            art = json.loads(archive.read(manifest["sharedLevelArt"]))
            self.assertEqual(sum(p["name"] == "AshfieldWarbandOutpost" for p in art["staticProps"]), 4)
            beat = json.loads(archive.read(chart + ".pw_beat"))["beatData"]
            targets = [target for row in beat for target in row["targets"]]
            self.assertEqual({t["distance"] for t in targets}, {"Far", "Middle", "Near"})
            self.assertTrue(all(t["placement"].endswith(",0") for t in targets))
        self.assertEqual([s["startSample"] for s in sections], [3360, 9676560])
        self.assertTrue(all(s["samplesPerBeat"] == 19200 for s in sections))
