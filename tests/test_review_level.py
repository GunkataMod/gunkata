"""Whole-level review, simulator timing and output safety."""
import sequence_fixture  # noqa: F401
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
from unittest import mock

from test_one_hand import fixture
from tools import preview_scene, review_level


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.package = fixture(self.root / 'level.zip')

    def scene(self):
        return preview_scene.Scene(self.package, encounters=True, difficulty='Hard')

    def test_multi_hit_timing_and_default_span(self):
        scene = self.scene()
        self.assertEqual(scene.hit_gap, .18)
        row = next(row for row in scene.beat_data if any(t['enemyType'] == 'Tough' for t in row['targets']))
        index, target = next((i, t) for i, t in enumerate(row['targets']) if t['enemyType'] == 'Tough')
        cue = float(row['time'])
        lead = scene.target_leads.get(target['enemySequence'], 0)
        old_gone = cue + (.15 if lead else scene.pop_grace)
        self.assertAlmostEqual(scene.target_span(cue, index, target)[1], old_gone)
        scene.kill_marks = True
        scene.hit_gap = .35
        appears, kill, _ = scene.target_span(cue, index, target)
        due = cue if lead else cue + scene.pop_grace - .05
        first = max(due, scene.arrival_end(target['enemySequence'], cue), appears + scene.LEAST_SHOWN)
        self.assertGreaterEqual(kill + 1e-9, first + .35)
        marks = list(scene.kill_marks_at(kill - .35 + .001))
        self.assertTrue(any(material == 'kill flash|255,120,40' and kind == 'Tough'
                            for _, material, kind in marks))
        scene.honest = {(round(cue, 3), index): kill + 1}
        self.assertAlmostEqual(scene.target_span(cue, index, target)[1], kill + 1.35)

    def test_review_preset(self):
        out = self.root / 'sheet.png'
        with mock.patch.object(preview_scene, 'contact_sheet', return_value=[]) as contact:
            with mock.patch.object(sys, 'argv', ['preview_scene', str(self.package), str(out), '--review',
                                                '--times', '1', '--hit-gap', '.35']):
                preview_scene.main()
        scene = contact.call_args.args[0]
        self.assertTrue(scene.review and scene.encounters and scene.kill_marks and scene.enemy_models)
        self.assertEqual(scene.hit_gap, .35)

    def invoke(self, *args):
        return subprocess.run([sys.executable, 'tools/review_level.py', str(self.package), *map(str, args)],
                              capture_output=True, text=True)

    def test_no_video_and_refusals(self):
        output = self.root / 'review'
        result = self.invoke('-o', output, '--no-video', '--range', 0, 6, '--sheet-every', 3)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(all((output / name).is_file() for name in ('sheet_01.png', 'one_hand.txt', 'README.txt')))
        self.assertIn('Simple scheduler (0.12 and 0.18 s)', (output / 'one_hand.txt').read_text())
        self.assertIn('0.18 s apart', (output / 'README.txt').read_text())
        self.assertNotEqual(self.invoke('-o', output, '--no-video').returncode, 0)
        self.assertNotEqual(self.invoke('-o', review_level.ROOT / 'forbidden-review', '--no-video').returncode, 0)
        self.assertEqual(self.invoke('-o', output, '--no-video', '--overwrite', '--sheet-every', 6).returncode, 0)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg and ffprobe are required')
    def test_video_has_audio_and_video(self):
        ogg = self.root / 'silence.ogg'
        subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-f', 'lavfi', '-i',
                        'anullsrc=r=44100:cl=stereo', '-t', '6', '-c:a', 'vorbis',
                        '-strict', 'experimental', str(ogg)], check=True)
        fixture(self.package, ogg.read_bytes())
        output = self.root / 'video'
        result = self.invoke('-o', output, '--range', 0, 3, '--parts', 2, '--fps', 1, '--sheet-every', 3)
        self.assertEqual(result.returncode, 0, result.stderr)
        probe = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type', '-of', 'json',
                                str(output / 'desk video.mp4')], capture_output=True, text=True, check=True)
        self.assertEqual({s['codec_type'] for s in json.loads(probe.stdout)['streams']}, {'audio', 'video'})
        self.assertEqual(sorted(p.name for p in output.iterdir()),
                         ['README.txt', 'desk video.mp4', 'one_hand.txt', 'sheet_01.png'])


if __name__ == '__main__':
    unittest.main()
