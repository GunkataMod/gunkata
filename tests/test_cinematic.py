from io import BytesIO
import json
import unittest
from zipfile import ZipFile

from test_export import ogg_identification_fixture
from gunkata.cinematic import draft, stage
from gunkata.export import build_scene


class CinematicTests(unittest.TestCase):
    def test_cinematic_scene_resolves_models_and_on_beat_event(self):
        arrangement = draft()
        scenery = stage(arrangement, motion=True)
        audio = ogg_identification_fixture(96)
        data = build_scene(arrangement, title="Night Run", audio=audio, stage=scenery)
        with ZipFile(BytesIO(data)) as scene:
            self.assertIsNone(scene.testzip())
            manifest = json.loads(scene.read("level.pw"))
            chart, = manifest["maps"]
            art = json.loads(scene.read(manifest["sharedLevelArt"]))
            events = json.loads(scene.read(chart + ".pw_event"))
            beat = json.loads(scene.read(chart + ".pw_beat"))["beatData"]
        self.assertEqual(len(art["colors"]), 4)
        self.assertIn("Tough", {target["enemyType"] for event in beat for target in event["targets"]})
        self.assertEqual(sum(len(event["obstacles"]) for event in beat), 19)
        models = {item["key"]: item["object"] for item in art["propsDictionary"]}
        for prop in art["staticProps"] + art["dynamicProps"]:
            self.assertIn(prop["name"], models)
            self.assertGreaterEqual(abs(float(prop["point"].split(",")[0])), 7)
        moving_model = models[art["dynamicProps"][0]["name"]]["children"][0]
        receiver = next(c for c in moving_model["components"] if c["type"] == "LevelEventReceiver")
        cue, = next(t for t in events["eventsData"] if t["track"] == "Event")["events"]
        self.assertEqual(cue["payload"], receiver["EventId"])
        self.assertEqual(int(cue["startSample"]), 64 * 44100)
        self.assertEqual(cue["startSample"], cue["endSample"])

    def test_scene_recovery_keeps_the_break_clear(self):
        events = draft()["events"]
        self.assertFalse(any(48 <= event["time"] < 55 for event in events))
        self.assertFalse(any(event["kind"] != "target" and abs(event["time"] - target["time"]) < 0.75
                             for event in events for target in events if target["kind"] == "target"))

    def test_private_charts_require_the_measured_recordings(self):
        from gunkata.track_choreography import track_draft

        for name, length, bpm, limits in (
            ("derezzed", 105.047, 120, (33.17, 79.17, 92.17)),
            ("genesis", 235.009, 117, (38.692, 184.845, 216.365)),
        ):
            with self.subTest(track=name):
                arrangement = track_draft(name, length)
                self.assertEqual(arrangement["bpm"], bpm)
                self.assertEqual(tuple(p["start"] for p in arrangement["phases"][1:]), limits)
                self.assertLess(arrangement["events"][-1]["time"], length)
                with self.assertRaisesRegex(ValueError, "expects"):
                    track_draft(name, length + 5)

    def test_battlefield_uses_distinct_choreography_and_original_world(self):
        from gunkata.battlefield import battlefield
        from gunkata.cinematic import siege_draft

        arrangement = siege_draft()
        art = battlefield(arrangement)
        self.assertEqual(art.enemy_set, "Fantasy")
        self.assertNotEqual(arrangement["events"], draft()["events"])
        names = {model["key"] for model in art.art["propsDictionary"]}
        self.assertIn("AshfieldDropship", names)
        self.assertIn("AshfieldCarrier", names)
        self.assertTrue(all(placement["name"] in names for placement in art.art["staticProps"]))
