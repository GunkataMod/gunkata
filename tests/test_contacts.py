import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from test_export import ogg_identification_fixture
from gunkata.authoring import load_plan, plan_stage
from gunkata.export import build_scene

if find_spec("numpy") and find_spec("PIL"):
    from tools.check_contacts import check


@unittest.skipUnless(find_spec("numpy") and find_spec("PIL"), "Desktop QA dependencies are optional.")
class ContactTests(unittest.TestCase):
    @unittest.skip("The plan-file strike sequences were tuned to estimated range bands; chartkit's shield recipe replaces them.")
    def test_checks_intended_strike_and_separate_exported_surface_types(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            plan = base / "contact.json"
            package = base / "contact.zip"
            plan.write_text(json.dumps({
                "title": "Contact fixture", "bpm": 120,
                "sections": [{"name": "Yard", "start": 0, "end": 8}],
                "actions": [{"kind": "punch", "lane": "left", "at": 4},
                            {"kind": "sidestep", "lane": "right", "at": 5}],
            }), encoding="utf-8")
            draft = load_plan(plan, 8)
            package.write_bytes(build_scene(draft, title=draft["title"], stage=plan_stage(draft),
                                            audio=ogg_identification_fixture(8)))
            report = check(package, plan=plan)
            self.assertTrue(report["passed"])
            self.assertEqual(report["contacts"][0]["strike"], 4)
            self.assertEqual(len(report["contacts"][0]["samples"]), 13)
            self.assertEqual(len(report["sidesteps"][0]["probes"]), 3)

            broken = base / "no-collision.zip"
            with ZipFile(package) as source, ZipFile(broken, "w") as output:
                for name in source.namelist():
                    raw = source.read(name)
                    if name.endswith(".pw_geo"):
                        native = json.loads(raw)
                        native["chunkData"] = []
                        raw = json.dumps(native)
                    output.writestr(name, raw)
            report = check(broken, plan=plan)
            self.assertFalse(report["passed"])
            self.assertEqual(report["sample_failures"], {"collider_y": 13})
            self.assertTrue(all(p["visual_y"] == 0 and p["collider_y"] is None
                                for p in report["sidesteps"][0]["probes"]))
