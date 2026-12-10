import csv
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from tools import ear_clip


class EarClipTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.sr = 44100
        t = np.arange(6 * self.sr) / self.sr
        self.song = np.repeat((0.03 * np.sin(2 * np.pi * 220 * t))[:, None], 2, axis=1).astype(np.float32)
        self.rows = [dict(motif='M1', time_s='1', status='heard', note='first'),
                     dict(motif='M2', time_s='2', status='heard', note='second'),
                     dict(motif='M1', time_s='4', status='predicted', note='')]
        self.csv = self.root / 'motifs.csv'
        with self.csv.open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=self.rows[0].keys())
            w.writeheader()
            w.writerows(self.rows)
        self.audio = self.root / 'song.wav'
        wavfile.write(self.audio, self.sr, self.song)

    def test_click_times(self):
        self.assertEqual(ear_clip.click_times(self.rows), [(1., 'M1', False), (2., 'M2', False), (4., 'M1', True)])
        self.assertEqual(ear_clip.click_times(self.rows, 'M1', 1.5, 4.1), [(4., 'M1', True)])
        self.assertEqual(ear_clip.click_times(self.rows, start=1, end=2), [(1., 'M1', False)])

    def test_mix_and_slice(self):
        clicks = [(1, 1200, .3), (2, 1800, .3), (4, 2400, .15)]
        mixed = ear_clip.mix_clicks(self.song, self.sr, clicks)
        self.assertLessEqual(np.max(np.abs(mixed)), 10 ** (-1 / 20) + 1e-6)
        # Instead compare energy to adjacent windows, which contain only the tone.
        def rms(t):
            x = mixed[int(t * self.sr):int((t + .02) * self.sr)]
            return float(np.sqrt(np.mean(x * x)))
        for t, _, _ in clicks:
            self.assertGreater(rms(t), rms(t - .1) * 2)
        self.assertAlmostEqual(rms(3), rms(3.1), delta=.002)
        self.assertEqual(len(ear_clip.slice_audio(self.song, self.sr, -3, 2)), 2 * self.sr)
        self.assertEqual(len(ear_clip.slice_audio(self.song, self.sr, 5, 10)), self.sr)

    @unittest.skipUnless(shutil.which('ffmpeg'), 'ffmpeg required')
    def test_cli_wav_durations(self):
        out = self.root / 'out'
        self.assertEqual(ear_clip.main(['confirm', '--audio', str(self.audio), '--motifs', str(self.csv), '--motif', 'M1', '-o', str(out), '--wav']), 0)
        rate, x = wavfile.read(out / 'confirm_M1.wav')
        self.assertAlmostEqual(len(x) / rate, 6, delta=.05)
        self.assertIn('0:04.0 predicted', (out / 'confirm_M1.txt').read_text())
        stems = self.root / 'stems'
        stems.mkdir()
        wavfile.write(stems / 'other.wav', self.sr, self.song)
        self.assertEqual(ear_clip.main(['layers', '--stems', str(stems), '--at', '1', '--span', '4', '-o', str(out), '--wav']), 0)
        rate, x = wavfile.read(out / 'layer_other_0s.wav')
        self.assertAlmostEqual(len(x) / rate, 3, delta=.05)

    @unittest.skipUnless(shutil.which('ffmpeg'), 'ffmpeg required')
    def test_sparse_confirm_clip(self):
        """--window and --only make a short clip of chosen statements, and say where each stretch came from."""
        out = self.root / 'sparse'
        code = ear_clip.main(['confirm', '--audio', str(self.audio), '--motifs', str(self.csv), '--motif', 'M1',
                              '--only', '2', '--window', '3', '5', '-o', str(out), '--wav'])
        self.assertEqual(code, 0)
        rate, x = wavfile.read(out / 'confirm_M1.wav')
        self.assertAlmostEqual(len(x) / rate, 2, delta=.05)
        text = (out / 'confirm_M1.txt').read_text()
        self.assertIn('2: 0:04.0 predicted', text)
        self.assertNotIn('1: ', text)
        self.assertIn('clip 0:00.0 = recording 0:03.0', text)
        self.assertEqual(ear_clip.main(['confirm', '--audio', str(self.audio), '--motifs', str(self.csv),
                                        '--motif', 'M1', '--only', '9', '-o', str(out), '--wav']), 1)


if __name__ == '__main__':
    unittest.main()
