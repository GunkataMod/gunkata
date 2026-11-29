import io
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from test_export import ogg_identification_fixture
from gunkata.authoring import PlanError, load_plan, plan_stage
from gunkata.export import build_scene
from gunkata.melee import SEQUENCE, WINDUP
from gunkata.rhythm import planned_pacing


class AuthoringTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name) / "plan.json"
        self.plan = {
            "title": "Switchyard",
            "artist": "Test Artist",
            "bpm": 120,
            "offset": .1,
            "sections": [
                {"name": "Arrival", "start": 0, "end": 4},
                {"name": "Departure", "start": 4, "end": 8},
            ],
            "actions": [
                {"at": 1.25, "kind": "shoot", "lane": "center"},
                {"at": 2.6, "kind": "duck", "lane": "center"},
                {"at": 4.25, "kind": "punch", "lane": "right"},
                {"at": 4.65, "kind": "punch", "lane": "left", "enemy": "shield"},
                {"at": 5.5, "kind": "sidestep", "lane": "left"},
                {"at": 6.8, "kind": "shoot", "lane": "right", "lead": .8, "enemy": "armored"},
            ],
        }

    def compile(self, **updates):
        self.path.write_text(json.dumps({**self.plan, **updates}), encoding="utf-8")
        return load_plan(self.path, 8)

    def test_compiles_and_exports_all_four_actions(self):
        draft = self.compile(actions=list(reversed(self.plan["actions"])),
                             tempo_sections=[{"start": .1, "bpm": 120}, {"start": 4, "bpm": 150}])
        self.assertEqual(draft["counts"], {"target": 4, "duck": 1, "sidestep": 1})
        self.assertEqual(draft["events"][0]["time"], .60)
        melee = [event for event in draft["events"] if event.get("target_sequence", "").startswith(SEQUENCE)]
        self.assertEqual(len(melee), 2)
        for event in melee:
            self.assertAlmostEqual(event["impact_time"] - event["time"], WINDUP)
            self.assertEqual(event["target_position"][1], 0)
        self.assertAlmostEqual(draft["events"][-1]["beat"], 12.8)

        package = build_scene(draft, title=draft["title"], artist=draft["artist"],
                              stage=plan_stage(draft), audio=ogg_identification_fixture(8))
        with ZipFile(io.BytesIO(package)) as archive:
            level = json.loads(archive.read("level.pw"))
            chart, = level["maps"]
            rows = json.loads(archive.read(chart + ".pw_beat"))["beatData"]
            events = json.loads(archive.read(chart + ".pw_event"))
            art = json.loads(archive.read(level["sharedLevelArt"]))
            native = json.loads(archive.read(chart + ".pw_geo"))
            actions = [target for row in rows for target in row["targets"]]
            obstacles = [obstacle for row in rows for obstacle in row["obstacles"]]
        self.assertEqual(level["sceneDisplayName"], "Switchyard")
        self.assertEqual([action["enemyType"] for action in actions], ["Normal", "Normal", "Shield", "Tough"])
        self.assertEqual(actions[2]["shielded"], "False")
        self.assertEqual(obstacles, [{"type": "LimboShort", "placement": "Center"},
                                     {"type": "Sidestep", "placement": "Right"}])
        self.assertEqual(len(events["tempoSections"]), 2)
        self.assertEqual(art["colors"][1]["secondsStart"], 4)
        self.assertTrue(all(c["meshSizes"] == [6, 0] for c in native["chunkData"] if c["verts"]))

    def test_keeps_opposite_hand_punches_and_short_repeated_shots(self):
        draft = self.compile(actions=[
            {"at": 1, "kind": "shoot", "lane": "left"},
            {"at": 1.125, "kind": "shoot", "lane": "left"},
            {"at": 3, "kind": "punch", "lane": "center"},
            {"at": 3.35, "kind": "punch", "lane": "center"},
        ])
        self.assertEqual([e["hand"] for e in draft["events"] if "hand" in e], ["left", "right"])

    def test_pacing_uses_contact_and_separates_aiming_from_whole_body_recovery(self):
        pacing = planned_pacing(self.compile(), window=2)
        self.assertEqual(pacing["sections"], [("Arrival", 1, 0, 1), ("Departure", 1, 2, 1)])
        self.assertEqual((pacing["peak_attacks"], pacing["peak_movement"]), (2, 1))
        self.assertEqual(pacing["movement_rest"], (2.6, 5.5))
        self.assertEqual(pacing["attacks_during_rest"], 2)

    def test_reports_motion_and_same_hand_conflicts_at_intended_contact_time(self):
        cases = [
            ([{"at": 3, "kind": "punch", "lane": "left"},
              {"at": 3.4, "kind": "punch", "lane": "left"}], r"Actions 1 and 2 need 0\.65s"),
            ([{"at": 3, "kind": "punch", "lane": "left"},
              {"at": 3.2, "kind": "duck", "lane": "center"}], r"Actions 1 and 2 need 0\.44s"),
            ([{"at": 3, "kind": "sidestep", "lane": "left"},
              {"at": 3.6, "kind": "sidestep", "lane": "right"}], r"Actions 1 and 2 need 0\.7s"),
        ]
        for actions, expected in cases:
            with self.subTest(actions=actions):
                with self.assertRaisesRegex(PlanError, expected):
                    self.compile(actions=actions)

    def test_rejects_a_missing_section_or_an_impossible_windup(self):
        with self.assertRaisesRegex(PlanError, "Section 2 must start at 4s"):
            self.compile(sections=[self.plan["sections"][0], {"name": "Gap", "start": 4.1, "end": 8}])
        with self.assertRaisesRegex(PlanError, "Action 1 punch needs"):
            self.compile(actions=[{"at": 1, "kind": "punch", "lane": "left"}])
        with self.assertRaisesRegex(PlanError, "first tempo section"):
            self.compile(tempo_sections=[{"start": .2, "bpm": 120}])
        with self.assertRaisesRegex(PlanError, "finite"):
            self.compile(bpm=True)
        self.path.write_text("{oops", encoding="utf-8")
        with self.assertRaisesRegex(PlanError, "line 1, column 2"):
            load_plan(self.path, 8)


if __name__ == "__main__":
    unittest.main()
