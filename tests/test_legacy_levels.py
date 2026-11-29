"""Levels exported before the project was renamed (mapper "WhipFit", names prefixed "WhipFit") are still read."""
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZIP_DEFLATED, ZipFile

from test_export import ogg_identification_fixture
from gunkata.authoring import load_plan, plan_stage
from gunkata.export import build_scene
from gunkata.scene import inspect_scene

QA = bool(find_spec("numpy") and find_spec("PIL"))
if QA:
    from tools.check_contacts import CONTACT_SEQUENCES, check as check_contacts
    from tools.check_sightlines import check as check_sightlines
    from tools.flow_metrics import events_from_zip, metrics
    from tools.preview_scene import Scene


def as_old_export(package, output, mapper="WhipFit"):
    """Rewrite a fresh export the way the exporter wrote it under the former name: tag, file names, event names."""
    with ZipFile(package) as source, ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for name in source.namelist():
            body = source.read(name)
            if not name.endswith((".ogg", ".png")):
                body = body.replace(b"Gunkata", mapper.encode())
            archive.writestr(name.replace("Gunkata", mapper), body)
    return output


class LegacyLevelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        base = Path(cls.folder.name)
        cls.plan = base / "plan.json"
        cls.plan.write_text(json.dumps({
            "title": "Legacy fixture", "bpm": 120,
            "sections": [{"name": "Yard", "start": 0, "end": 8}],
            "actions": [{"kind": "shoot", "lane": "left", "at": 3}, {"kind": "punch", "lane": "left", "at": 4},
                        {"kind": "sidestep", "lane": "right", "at": 5}],
        }), encoding="utf-8")
        draft = load_plan(cls.plan, 8)
        cls.new = base / "new.zip"
        cls.new.write_bytes(build_scene(draft, title=draft["title"], stage=plan_stage(draft),
                                        audio=ogg_identification_fixture(8)))
        cls.old = as_old_export(cls.new, base / "old.zip")
        cls.foreign = as_old_export(cls.new, base / "foreign.zip", mapper="Someone")

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_new_exports_carry_the_new_name_and_the_fixture_carries_the_old_one(self):
        with ZipFile(self.new) as archive:
            level = json.loads(archive.read("level.pw"))
            self.assertEqual(level["mapper"], "Gunkata")
            self.assertTrue(all(name.rsplit("/", 1)[-1].startswith("Gunkata-") for name in level["maps"]))
            self.assertFalse(any(b"WhipFit" in archive.read(name) or "WhipFit" in name for name in archive.namelist()))
        with ZipFile(self.old) as archive:
            level = json.loads(archive.read("level.pw"))
            self.assertEqual(level["mapper"], "WhipFit")
            self.assertTrue(all(name.rsplit("/", 1)[-1].startswith("WhipFit-") for name in level["maps"]))
            self.assertFalse(any(b"Gunkata" in archive.read(name) or "Gunkata" in name for name in archive.namelist()))

    def test_inspect_reads_an_old_export(self):
        old, new = inspect_scene(self.old), inspect_scene(self.new)
        self.assertEqual(old.pop("scene_name"), "Legacy fixture")
        self.assertEqual((old.pop("archive"), new.pop("archive"), new.pop("scene_name")),
                         (str(self.old), str(self.new), "Legacy fixture"))
        self.assertEqual(json.dumps(old, sort_keys=True).replace("WhipFit", "Gunkata"), json.dumps(new, sort_keys=True))

    @unittest.skipUnless(QA, "Desktop QA dependencies are optional.")
    def test_the_simulator_and_sightlines_read_an_old_export(self):
        old, new = Scene(self.old), Scene(self.new)
        self.assertEqual(old.level["mapper"], "WhipFit")
        self.assertEqual(len(old.beat_data), len(new.beat_data))
        report, fresh = check_sightlines(self.old), check_sightlines(self.new)
        self.assertEqual((report.pop("archive"), fresh.pop("archive")), (str(self.old), str(self.new)))
        self.assertTrue(report["targets"])
        self.assertEqual(json.dumps(report, sort_keys=True, default=str).replace("WhipFit", "Gunkata"),
                         json.dumps(fresh, sort_keys=True, default=str))
        with self.assertRaisesRegex(ValueError, "exported by Gunkata"):
            Scene(self.foreign)

    @unittest.skipUnless(QA, "Desktop QA dependencies are optional.")
    def test_contacts_read_an_old_export_and_its_sequence_names(self):
        self.assertIn("WhipFitCloseQuarters", CONTACT_SEQUENCES)
        self.assertIn("GunkataCloseQuarters", CONTACT_SEQUENCES)
        old, new = check_contacts(self.old, plan=self.plan), check_contacts(self.new, plan=self.plan)
        self.assertEqual((len(old["contacts"]), old["contacts"][0]["sequence"]), (1, "WhipFitCloseQuartersLeft"))
        self.assertEqual((old.pop("package"), new.pop("package")), (str(self.old), str(self.new)))
        self.assertEqual(json.dumps(old, sort_keys=True, default=str).replace("WhipFit", "Gunkata"),
                         json.dumps(new, sort_keys=True, default=str))
        with self.assertRaisesRegex(ValueError, "exported by Gunkata"):
            check_contacts(self.foreign, plan=self.plan)

    @unittest.skipUnless(QA, "Desktop QA dependencies are optional.")
    def test_flow_metrics_read_an_old_export(self):
        self.assertEqual(events_from_zip(self.old), events_from_zip(self.new))
        self.assertEqual(metrics(*events_from_zip(self.old)), metrics(*events_from_zip(self.new)))


if __name__ == "__main__":
    unittest.main()
