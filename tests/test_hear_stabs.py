"""Synthetic checks for the audio stab finder (gunkata/hear/stabs.py). No recording is used."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from gunkata.hear import cli, stabs

SR = stabs.SR
BPM = 120
BAR = 240 / BPM
SIXTEENTH = BAR / 16


def tone(freq, dur, attack=.005, decay=None, saw=False, amp=.3):
    t = np.arange(int(dur * SR)) / SR
    wave = (sum(np.sin(2 * np.pi * freq * k * t) / k for k in range(1, 12)) if saw
            else np.sin(2 * np.pi * freq * t) + .5 * np.sin(4 * np.pi * freq * t))
    env = np.minimum(1, t / attack)
    if decay:
        env = env * np.exp(-t / decay)
    return amp * wave * env


def horn(freq, dur=.4):
    """A low brass-like note: a sawtooth with a slow attack."""
    return tone(freq, dur, attack=.02, decay=.25, saw=True, amp=.25)


def song(bars=40, stab=True, triple=True, drums=True, seed=0):
    """A riff on sixteenths 2, 6 and 14 of every bar (a bed), a kick on 1 and 3, a low horn on beat 1 of every
    bar 5 mod 8, and a three-note horn figure on sixteenths 0, 6 and 13 of every eighth bar."""
    rng = np.random.default_rng(seed)
    x = np.zeros(int((bars * BAR + 1) * SR))

    def add(t, sound):
        i = int(round(t * SR))
        x[i:i + len(sound)] += sound[:len(x) - i]
    truth = []
    for b in range(bars):
        t0 = b * BAR
        for step, f in ((2, 440), (6, 494), (14, 392)):
            add(t0 + step * SIXTEENTH, tone(f, .25, decay=.06, amp=.2))
        if drums:
            for step in (0, 8):
                n = int(.05 * SR)
                add(t0 + step * SIXTEENTH, .5 * rng.standard_normal(n) * np.exp(-np.arange(n) / SR / .01))
        if stab and (b + 1) % 8 == 5:
            add(t0, horn(110, .5))
            truth.append(('stab', b + 1, 0, t0))
        if triple and (b + 1) % 8 == 0:
            for step, f in ((0, 98), (6, 110), (13, 131)):
                add(t0 + step * SIXTEENTH, horn(f, .35))
                truth.append(('triple', b + 1, step, t0 + step * SIXTEENTH))
    x += .003 * rng.standard_normal(len(x))
    pattern = 'K.......K.......' if drums else '................'
    accents = {'bpm': BPM, 'offset': 0, 'bars': [{'bar': b + 1, 'beat': b * 4, 'time': b * BAR, 'pattern': pattern,
                                                  'level': -5, 'notes': []} for b in range(bars)]}
    return accents, x.astype(np.float32), truth


def heard_times(found, prefix='S'):
    return np.array([s.time for m in found if m.name.startswith(prefix) for s in m.statements if s.evidence])


def matched(truth, times, tolerance=.06):
    return [t for t in truth if len(times) and np.min(np.abs(times - t[3])) <= tolerance]


class StabsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.accents, cls.audio, cls.truth = song()
        cls.found = stabs.find_stabs(cls.accents, {'mix': cls.audio})

    def test_lone_stab_every_eight_bars(self):
        stab = next(m for m in self.found if m.period_bars == 8 and 0 in m.steps and 5 in m.bars)
        self.assertEqual([b for b in stab.bars], [5, 13, 21, 29, 37])
        self.assertEqual(stab.confidence, 'sure')
        hits = [t for t in self.truth if t[0] == 'stab']
        self.assertEqual(len(matched(hits, heard_times([stab]))), len(hits))

    def test_figure_in_the_bed_rhythm(self):
        # The first and last notes of the figure are found; the middle one shares its sixteenth with a riff
        # note in every bar and is the case docs/hearing.md says is missed.
        figure = next(m for m in self.found if m.period_bars == 8 and 8 in m.bars)
        times = heard_times([figure])
        for step in (0, 13):
            hits = [t for t in self.truth if t[0] == 'triple' and t[2] == step]
            self.assertEqual(len(matched(hits, times)), len(hits), step)

    def test_bed_alone_lists_nothing(self):
        accents, audio, _ = song(stab=False, triple=False)
        self.assertEqual([m for m in stabs.find_stabs(accents, {'mix': audio}) if m.name.startswith('S')], [])

    def test_drumless_passage_lists_its_hits(self):
        accents, audio, truth = song(bars=24, triple=False, drums=False)
        found = stabs.find_stabs(accents, {'mix': audio})
        drumless = [m for m in found if m.name.startswith('D')]
        self.assertEqual(len(drumless), 1)
        self.assertEqual(drumless[0].period_bars, 0)
        self.assertIn('no kick or snare', drumless[0].description)
        self.assertEqual(len(matched(truth, heard_times(found, 'D'))), len(truth))
        self.assertLessEqual(len(drumless[0].statements), 2 * 24)
        found = stabs.find_stabs(accents, {'mix': audio}, drumless=False)
        self.assertFalse(any(m.name.startswith('D') for m in found))

    def test_six_stem_folder_and_cli(self):
        accents, audio, _ = song(bars=24, triple=False)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            stems = p / 'stems'
            stems.mkdir()
            for name, part in (('other', audio * .5), ('guitar', audio * .25), ('piano', audio * .25),
                               ('bass', audio * .1), ('vocals', audio * 0), ('drums', audio * 0)):
                wavfile.write(str(stems / f'{name}.wav'), SR, part.astype(np.float32))
            wavfile.write(str(p / 'mix.wav'), SR, audio)
            sources = stabs.load_sources(p / 'mix.wav', stems)
            self.assertEqual(sorted(sources), ['bass', 'mix', 'other'])
            self.assertLess(np.max(np.abs(sources['other'][:len(audio)] - audio)), 1e-3)
            (p / 'a.json').write_text(json.dumps(accents))
            args = ['stabs', '--accents', str(p / 'a.json'), '--audio', str(p / 'mix.wav'), '--stems', str(stems),
                    '-o', str(p / 'out.csv'), '--markdown', str(p / 'out.md')]
            self.assertEqual(cli.main(args), 0)
            first = (p / 'out.csv').read_text()
            self.assertEqual(cli.main(args), 0)
            self.assertEqual(first, (p / 'out.csv').read_text())
            with (p / 'out.csv').open() as f:
                rows = list(csv.DictReader(f))
            self.assertTrue(any(r['motif'].startswith('S') and r['bar'] == '5' and r['beat'] == '1' for r in rows))
            self.assertIn('ear check', (p / 'out.md').read_text())
            self.assertEqual(cli.main(['stabs', '--accents', str(p / 'a.json'), '-o', str(p / 'x.csv')]), 1)


if __name__ == '__main__':
    unittest.main()
