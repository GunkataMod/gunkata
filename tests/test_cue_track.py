import importlib.util, os, subprocess, tempfile, unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

spec = importlib.util.spec_from_file_location('cue_track', Path(__file__).resolve().parents[1] / 'tools' / 'cue_track.py')
ct = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ct)


def sine(path, secs, freq, sr=48000, amp=0.5):
    t = np.arange(int(secs * sr)) / sr
    wavfile.write(path, sr, (np.sin(2 * np.pi * freq * t) * amp * 32767).astype(np.int16))


class CueTrackTest(unittest.TestCase):
    def test_parse_and_plan(self):
        cues = ct.parse_cues(['  1.000  bar 0  shot  enemy', '1.100 PUNCH x', 'junk', '2.0 lean wall', '2.02 lean wall', '5 duck'])
        self.assertEqual(cues, [(1.0, 'shot'), (1.1, 'punch'), (2.0, 'lean'), (2.02, 'lean'), (5.0, 'duck')])
        kept, merged, dropped = ct.plan(cues)
        self.assertEqual(kept, [(1.1, 'punch'), (2.0, 'lean'), (5.0, 'duck')])
        self.assertEqual((merged, dropped), (1, 1))

    def test_mix_two_cues(self):
        with tempfile.TemporaryDirectory() as td:
            song, words = os.path.join(td, 'song.wav'), Path(td, 'words')
            words.mkdir()
            sine(song, 3.0, 220)
            for w in ('punch', 'shot', 'lean', 'duck'):
                sine(str(words / (w + '.wav')), 0.2, 1000)
            cues = os.path.join(td, 'c.txt')
            Path(cues).write_text('1.0 shot a\n2.0 PUNCH b\n')
            out = os.path.join(td, 'o.wav')
            r = ct.main(['--audio', song, '--cues', cues, '-o', out, '--words', str(words)])
            self.assertEqual((r['cues'], r['voiced'], r['dropped']), (2, 2, 0))
            sr, y = wavfile.read(out)
            y = y.astype(np.float32) / 32768
            loud = np.abs(y[int(1.0 * sr):int(1.2 * sr)]).max()
            quiet = np.abs(y[int(1.5 * sr):int(1.7 * sr)]).max()
            self.assertGreater(loud, 0.8)
            self.assertLess(quiet, 0.2)


    def test_cue_lines_from_events(self):
        events = [
            {'kind': 'obstacle', 'otype': 'duck_deep', 'placement': 'Center', 't': 2.0, 'bar': 1, 'pos': 0.0},
            {'kind': 'obstacle', 'otype': 'pillar', 'placement': 'Left', 't': 3.0, 'bar': 1, 'pos': 2.0, 'gate': False},
            {'kind': 'obstacle', 'otype': 'pillar', 'placement': 'EvenMoreLeft', 't': 4.0, 'bar': 2, 'pos': 0.0,
             'gate': True},
            {'kind': 'obstacle', 'otype': 'pillar', 'placement': 'EvenMoreRight', 't': 4.0, 'bar': 2, 'pos': 0.0,
             'gate': True},
            {'kind': 'guard', 't_due': 5.0, 'bar': 2, 'pos': 2.0, 'x_due': 0.5},
            {'kind': 'enemy', 't_due': 1.0, 'bar': 0, 'pos': 2.0, 'hits': 2, 'x_due': -3, 'y_due': 0, 'ahead_due': 9,
             'arrival': 'runs_in', 't_first_fire': None},
        ]
        lines = ct.cue_lines(events)
        self.assertTrue(lines[0].startswith('#'))
        self.assertEqual(len(lines), 6)                       # header, shot, duck, lean, one gate note, punch
        self.assertIn('gate', lines[4])
        self.assertIn('fires no', lines[1])
        self.assertEqual(ct.parse_cues(lines), [(1.0, 'shot'), (2.0, 'duck'), (3.0, 'lean'), (5.0, 'punch')])

    def test_a_close_four_hit_that_never_fires_is_a_punch(self):
        close = {'kind': 'enemy', 't_due': 6.0, 'bar': 3, 'pos': 0.0, 'hits': 4, 'x_due': 0.5, 'y_due': 0,
                 'ahead_due': 1.0, 'arrival': 'runs_in', 't_first_fire': None}
        far = dict(close, t_due=7.0, ahead_due=6.0)
        firing = dict(close, t_due=8.0, t_first_fire=7.5)
        two_hit = dict(close, t_due=9.0, hits=2)
        lines = ct.cue_lines([close, far, firing, two_hit])
        self.assertEqual(ct.parse_cues(lines), [(6.0, 'punch'), (7.0, 'shot'), (8.0, 'shot'), (9.0, 'shot')])

    def test_voice_video(self):
        with tempfile.TemporaryDirectory() as td:
            words = Path(td, 'words')
            words.mkdir()
            for w in ('punch', 'shot', 'lean', 'duck'):
                sine(str(words / (w + '.wav')), 0.2, 1000)
            video, out = os.path.join(td, 'v.mp4'), os.path.join(td, 'o.mp4')
            subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                            'color=c=black:s=64x48:d=1.5:r=10', '-f', 'lavfi', '-i', 'sine=f=220:d=1.5',
                            '-shortest', '-c:v', 'mpeg4', '-c:a', 'aac', video], check=True)
            cues = os.path.join(td, 'c.txt')
            Path(cues).write_text('0.5 shot a\n')
            ct.main(['--video', video, '--cues', cues, '-o', out, '--words', str(words)])
            probe = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,codec_name',
                                    '-of', 'csv=p=0', out], capture_output=True, text=True, check=True).stdout
            self.assertIn('mpeg4,video', probe)
            self.assertIn('aac,audio', probe)
            wav = os.path.join(td, 'o.wav')
            subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-i', out, '-ac', '1', '-ar', '48000', wav],
                           check=True)
            sr, y = wavfile.read(wav)
            y = y.astype(np.float32) / 32768
            self.assertGreater(np.abs(y[int(.55 * sr):int(.65 * sr)]).max(), 0.6)
            self.assertLess(np.abs(y[int(1.0 * sr):int(1.2 * sr)]).max(), 0.4)

    def test_audio_required_without_video(self):
        with self.assertRaises(SystemExit):
            ct.main(['--cues', 'x.txt', '-o', 'o.wav', '--words', '.'])


if __name__ == '__main__':
    unittest.main()
