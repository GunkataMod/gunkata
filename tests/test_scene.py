import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from gunkata.scene import inspect_scene, SceneError


class SceneTests(unittest.TestCase):
    def test_inspection_and_archive_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'sample.zip'
            with zipfile.ZipFile(path, 'w') as z:
                z.writestr('level.pw', json.dumps({'sceneDisplayName': 'Synthetic'}))
                z.writestr('normal.pw_beat', json.dumps({'beatData': [
                    {'time': 1, 'targets': [{'enemyType': 'Normal'}], 'obstacles': []},
                    {'time': 3.5, 'targets': [], 'obstacles': [{'type': 'Wall', 'placement': 'Left'}]},
                ]}))
                z.writestr('untouched.bin', b'example')
            before = path.read_bytes()
            report = inspect_scene(path)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(report['scene_name'], 'Synthetic')
            self.assertEqual(report['beat_data'][0]['targets'], 1)
            self.assertEqual(report['beat_data'][0]['obstacle_placements'], {'Left': 1})
            self.assertEqual(report['beat_data'][0]['last_time'], 3.5)

    def test_real_world_trailing_commas_and_timing_windows(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("level.pw", '{"sceneDisplayName":"Retain ,} safely",}')
                archive.writestr(
                    "hard/hard.pw_beat",
                    '{"beatData":[{"time":"30.75", "obstacles":['
                    '{"type":"LimboShort","placement":"Center",},],"targets":[],},],}',
                )
            report = inspect_scene(path)
            self.assertEqual(report["scene_name"], "Retain ,} safely")
            self.assertEqual(report["beat_data"][0]["activity_windows"], [
                {"start": 30, "targets": 0, "obstacles": 1},
            ])
            self.assertEqual(report["warnings"], [])

    def test_malformed_data_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'broken.zip'
            with zipfile.ZipFile(path, 'w') as z:
                z.writestr('bad.pw_beat', 'not json')
            self.assertTrue(inspect_scene(path)['warnings'])

    def test_invalid_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'bad.zip'
            path.write_text('no')
            with self.assertRaises(SceneError):
                inspect_scene(path)

if __name__ == '__main__':
    unittest.main()
