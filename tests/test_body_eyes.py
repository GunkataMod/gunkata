"""Eye model and honest-shot handoff on a synthetic ZIP."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

import sequence_fixture  # synthetic sequence definitions
from gunkata.body import eyes, pack
from gunkata.chartkit import Chart
from gunkata.export import build_scene
from test_export import ogg_identification_fixture
from tools import preview_scene


class EyesTests(unittest.TestCase):
    def test_zip_visibility_and_preview_handoff(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            chart = Chart(120, 0, 20)
            chart.phrase(8, 'n0 . . . n0 . . .')
            draft = chart.draft([('Steady', 0, 20)])
            original = folder / 'original.zip'
            original.write_bytes(build_scene(draft, title='Eyes fixture', audio=ogg_identification_fixture(20)))
            scene = preview_scene.Scene(original, encounters=True)
            events = pack.from_zip(original)['events']
            self.assertEqual(len(events), 2)
            # A broad wall in front of the second enemy only, after the first shot.
            second = events[1]
            wall_z = second['path'][-1][3] - 2
            geo_name = preview_scene.chart_name(scene.level) + '.pw_geo'
            package = folder / 'wall.zip'
            with zipfile.ZipFile(original) as src, zipfile.ZipFile(package, 'w') as dst:
                for name in src.namelist():
                    data = src.read(name)
                    if name == geo_name:
                        geo = json.loads(data)
                        geo['chunkSlices'] = []
                        geo['chunkData'] = [{'id': '0,0,0', 'verts': [
                            f'-30,-2,{wall_z}', f'30,-2,{wall_z}', f'30,10,{wall_z}', f'-30,10,{wall_z}'],
                            'tris': [0, 1, 2, 0, 2, 3]}]
                        data = json.dumps(geo).encode()
                    dst.writestr(name, data)
            world = eyes.World(package)
            converted = pack.from_zip(package)
            report = eyes.look(world, converted)
            self.assertEqual(len(report['targets']), 2)
            self.assertNotIn(report['targets'][0]['flag'], ('UNSEEN', 'LATE'))
            self.assertIn(report['targets'][1]['flag'], ('UNSEEN', 'LATE'))
            # The body share: the same function, points and moments as tools/check_sightlines.py, the same numbers.
            from tools import check_sightlines
            self.assertIs(eyes.body_measure, check_sightlines.body_measure)
            self.assertEqual([(t['body_due'], t['body_flag']) for t in report['targets']],
                             [(1.0, ''), (0.0, 'MUST FIX')])
            self.assertEqual(report['summary']['body_must_fix'], 1)
            sight = check_sightlines.check(package, lean=.4)
            keys = eyes.scene_keys(world, converted)
            by_key = {(round(t['time'], 4), t['index']): t['body'] for t in sight['targets']}
            for t in report['targets']:
                at, index = keys[t['id']]
                body = by_key[(round(at, 4), index)]
                self.assertEqual((t['body_appear'], t['body_due']), (body['appear'], body['due']))
            output = folder / 'shots.json'
            subprocess.run([sys.executable, '-m', 'gunkata.body.eyes', str(package), '--honest-shots', str(output)],
                           check=True, capture_output=True, text=True)
            data = json.loads(output.read_text())
            self.assertEqual(set(data['honest']), set(data['keys']))
            image = folder / 'preview.png'
            subprocess.run([sys.executable, 'tools/preview_scene.py', str(package), str(image), '--encounters',
                            '--times', '4', '--honest-shots', str(output)], check=True, capture_output=True, text=True)
            self.assertTrue(image.exists())


if __name__ == '__main__':
    unittest.main()
