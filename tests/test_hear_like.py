"""`hear like` on synthetic audio: a stab figure over a riff, found again from one statement."""
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from gunkata.hear import like

SR = like.SR
BPM = 120.0
BAR = 240 / BPM


def tone(midi, seconds, harmonics=(1, .6, .45, .3, .2), decay=3.0):
    """A plucked or brassy note: a few harmonics under an exponential decay with a 5 ms attack."""
    t = np.arange(int(seconds * SR)) / SR
    f = 440 * 2 ** ((midi - 69) / 12)
    x = sum(a * np.sin(2 * np.pi * f * (k + 1) * t) for k, a in enumerate(harmonics))
    env = np.minimum(t / .005, 1) * np.exp(-decay * t)
    return (x * env).astype(np.float32)


def song(bars=36, every=4, first=3, figure=((1, 0), (2.5, 0), (4.25, 0)), transpose=None, seed=0):
    """A bed of soft bass and riff notes on every beat, with a loud horn figure every `every` bars from `first`.
    Returns (audio, the figure's statements as lists of seconds)."""
    rng = np.random.default_rng(seed)
    x = np.zeros(int((bars + 1) * BAR * SR), np.float32)

    def add(t, sound, gain):
        i = int(t * SR)
        n = min(len(sound), len(x) - i)
        x[i:i + n] += gain * sound[:n]
    for b in range(bars):
        for beat in range(4):
            t = b * BAR + beat * BAR / 4
            add(t, tone(36 + (beat % 2) * 7, .3, (1, .3), 8), .25)
            add(t + BAR / 8, tone(60 + (b + beat) % 3, .15, (1, .5, .2), 12), .12)
        x[int(b * BAR * SR):int((b + 1) * BAR * SR)] += rng.normal(0, .004, int(BAR * SR)).astype(np.float32)
    statements = []
    for k, b in enumerate(range(first, bars - 1, every)):
        shift = transpose[k % len(transpose)] if transpose else 0
        st = []
        for beat, note in figure:
            t = b * BAR + (beat - 1) * BAR / 4
            add(t, tone(55 + note + shift, .45, (1, .9, .8, .6, .5, .4, .3), 2.0), .6)
            st.append(round(t, 3))
        statements.append(st)
    return x / np.abs(x).max() * .8, statements


def layers_of(x):
    """The mix as the only layer."""
    return {'mix': like.Layer('mix', like.cqt(x), BAR)}


def found(result, statements, top, tol=.06):
    """Statements (other than the seed) whose every hit a top candidate clicks within tol."""
    out = 0
    for st in statements[1:]:
        if any(all(abs(a - b) <= tol for a, b in zip(c['notes'], st)) for c in result['candidates'][:top]):
            out += 1
    return out


class TestCQT(unittest.TestCase):
    def test_a_sine_peaks_on_its_semitone(self):
        t = np.arange(SR) / SR
        for midi in (45, 69, 93):
            x = np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * t).astype(np.float32)
            C = like.cqt(x)
            S = C.reshape(like.N_SEMIS, 3, -1).sum(1)[:, 20:-20].mean(1)
            self.assertEqual(int(np.argmax(S)) + 24, midi)

    def test_frames_and_scale(self):
        x = np.zeros(SR * 2, np.float32)
        C = like.cqt(x)
        self.assertEqual(C.shape, (252, 1 + len(x) // like.HOP))
        self.assertEqual(float(C.max()), 0.0)


class TestMoreLike(unittest.TestCase):
    def test_finds_a_three_note_figure_from_one_statement(self):
        x, statements = song()
        result = like.more_like(layers_of(x), [statements[0]], BAR, like.Grid(BPM, 0))
        self.assertEqual(found(result, statements, top=len(statements) - 1), len(statements) - 1)
        top = result['candidates'][0]
        self.assertTrue(top['on_phase'])
        self.assertLess(abs((top['beat'] - 1 + 2) % 4 - 2), .05)      # on beat 1, within a few milliseconds
        self.assertIn(top['by'], ('pitch', 'timbre'))
        self.assertGreater(top['strength'], 0)

    def test_finds_a_figure_that_changes_note(self):
        x, statements = song(transpose=(0, 5, -3, 2))
        result = like.more_like(layers_of(x), [statements[0]], BAR)
        self.assertGreaterEqual(found(result, statements, top=len(statements) + 2), len(statements) - 2)

    def test_a_bed_with_no_figure_gives_little(self):
        x, statements = song(first=40)
        self.assertEqual(statements, [])
        result = like.more_like(layers_of(x), [[3 * BAR, 3 * BAR + .75]], BAR)
        self.assertLessEqual(sum(c['strength'] > .5 for c in result['candidates']), 2)

    def test_note_length_tells_held_from_short(self):
        x, statements = song()
        layer = layers_of(x)['mix']
        held = like._note_length(layer.D, layer.R, like.fr(statements[1][0]))
        short = like._note_length(layer.D, layer.R, like.fr(1 * BAR + BAR / 8))
        self.assertGreater(held, short)


class TestStrength(unittest.TestCase):
    def test_a_matcher_whose_cutoff_is_above_the_seed_ranks_nothing(self):
        # Two seeds whose average level fell below the song's own 99th percentile once gave strengths of 1e8.
        m = dict(curve=np.array([0.5, 1.1, 1.3, 0.9]), cutoff=1.02)
        s, strength = like._strength(m, 2)
        self.assertAlmostEqual(s, 1.3)
        self.assertLessEqual(strength, 0)

    def test_strength_is_zero_at_the_cutoff_and_one_at_the_seed(self):
        m = dict(curve=np.array([0.0, 0.6, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]), cutoff=0.6)
        self.assertAlmostEqual(like._strength(m, 1, slack=0)[1], 0)
        self.assertAlmostEqual(like._strength(m, 8, slack=0)[1], 1)


class TestInputOutput(unittest.TestCase):
    def test_parse_seed(self):
        g = like.Grid(120, .1, downbeat=1)
        self.assertEqual(like.parse_seed('1.5, 0.5'), [.5, 1.5])
        self.assertAlmostEqual(like.parse_seed('2:1', g)[0], .1 + .5 + 2.0)
        self.assertEqual(g.bar_beat(.6 + 2.25), (2, 1.5))
        with self.assertRaises(ValueError):
            like.parse_seed('2:1')

    def test_writes_list_table_and_clip(self):
        x, statements = song(bars=20)
        result = like.more_like(layers_of(x), [statements[0]], BAR, like.Grid(BPM, 0))
        folder = Path(tempfile.mkdtemp())
        try:
            audio = folder / 'song.wav'
            wavfile.write(str(audio), SR, x)
            text = like.write_outputs(result, audio if shutil.which('ffmpeg') else None, folder / 'like', top=2,
                                      wav=True)
            self.assertIn('candidates above a cutoff', text)
            self.assertTrue((folder / 'like.csv').read_text().startswith('motif,bar,beat,time_s'))
            self.assertTrue((folder / 'like.json').exists())
            if shutil.which('ffmpeg'):
                self.assertTrue((folder / 'like.wav').stat().st_size > 1000)
        finally:
            shutil.rmtree(folder)


if __name__ == '__main__':
    unittest.main()
