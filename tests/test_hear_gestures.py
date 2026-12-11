"""tools/hear_gestures.py on synthetic audio: a layer that drops out and returns, a gated stutter, a riser,
a held note, a repeating figure. No recording is used."""
import importlib.util
import unittest
from pathlib import Path

try:
    import numpy as np
    import scipy  # noqa: F401
    HAVE = True
except Exception:                                       # pragma: no cover
    HAVE = False

ROOT = Path(__file__).resolve().parents[1]
SR = 22050


def _tool():
    import sys
    sys.path.insert(0, str(ROOT / 'tools'))
    spec = importlib.util.spec_from_file_location('hear_gestures', ROOT / 'tools' / 'hear_gestures.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _kick(n=int(0.18 * SR)):
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * (50 + 60 * np.exp(-t * 30)) * t) * np.exp(-t * 22)


def _tone(f, dur, amp=0.3):
    t = np.arange(int(dur * SR)) / SR
    y = sum(np.sin(2 * np.pi * f * h * t) / h for h in (1, 2, 3, 4))
    env = np.minimum(1, t / 0.01) * np.minimum(1, (dur - t) / 0.02)
    return amp * y * env


def _drums(dur, beat=0.5, out=()):
    y = np.zeros(int(dur * SR))
    k = _kick()
    t = 0.0
    while t < dur - 0.3:
        if not any(a <= t < b for a, b in out):
            i = int(t * SR)
            y[i:i + len(k)] += 0.8 * k
        t += beat
    return y


def _melody(dur, beat=0.5, pitches=(220, 262, 330, 294, 247, 392, 349, 196)):
    y = np.zeros(int(dur * SR))
    for j in range(int(dur / beat)):
        x = _tone(pitches[j % len(pitches)], beat * 0.9)
        y[int(j * beat * SR):int(j * beat * SR) + len(x)] += x
    return y


def _of(rep, kind, layer=None):
    return [e for e in rep['gestures'] if e['type'] == kind and (layer is None or e['layer'] == layer)]


@unittest.skipUnless(HAVE, 'numpy and scipy are needed')
class HearGestures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.G = _tool()

    def test_dropout_and_return(self):
        dur = 20.0
        drums = _drums(dur, out=[(8.0, 12.0)])
        other = _melody(dur)
        rep = self.G.analyse({'mix': (drums + other).astype(np.float32), 'drums': drums.astype(np.float32),
                              'other': other.astype(np.float32)}, bpm=120, offset=0.0)
        d = _of(rep, 'DROPOUT', 'drums')
        self.assertEqual(len(d), 1, d)
        self.assertLess(abs(d[0]['start'] - 7.7), 0.5)           # the last hit's tail ends a little after 7.5
        self.assertLess(abs(d[0]['end'] - 12.0), 0.15)
        r = _of(rep, 'RETURN', 'drums')
        self.assertEqual(len(r), 1)
        self.assertLess(abs(r[0]['start'] - 12.0), 0.15)
        self.assertEqual(_of(rep, 'DROPOUT', 'other'), [])
        self.assertEqual(_of(rep, 'STUTTER'), [])

    def test_single_hit_in_the_gap(self):
        dur = 20.0
        drums = _drums(dur, out=[(8.0, 10.0), (10.5, 13.0)])   # one hit at 10.0 alone in the gap
        other = _melody(dur)
        rep = self.G.analyse({'mix': (drums + other).astype(np.float32), 'drums': drums.astype(np.float32),
                              'other': other.astype(np.float32)}, bpm=120, offset=0.0)
        h = _of(rep, 'SINGLE_HIT', 'drums')
        self.assertEqual(len(h), 1, h)
        self.assertLess(abs(h[0]['start'] - 10.0), 0.15)
        d = _of(rep, 'DROPOUT', 'drums')
        self.assertEqual(len(d), 1)
        self.assertEqual(len(d[0]['hits']), 1)

    def test_gated_stutter(self):
        dur = 20.0
        other = _melody(dur)
        a, b = int(8.0 * SR), int(10.0 * SR)
        chord = _tone(220, 2.0) + _tone(277, 2.0) + _tone(330, 2.0)
        t = np.arange(b - a) / SR
        gate = ((t % 0.125) < 0.07).astype(float)              # sixteenths at 120 BPM
        other[a:b] = chord[:b - a] * gate
        drums = _drums(dur)
        rep = self.G.analyse({'mix': (drums + other).astype(np.float32), 'drums': drums.astype(np.float32),
                              'other': other.astype(np.float32)}, bpm=120, offset=0.0)
        s = [e for e in _of(rep, 'STUTTER') if e.get('kind') == 'gate']
        self.assertTrue(s, rep['gestures'])
        self.assertTrue(all(e['start'] > 7.0 and e['end'] < 11.0 for e in s), s)
        self.assertTrue(any(abs(e['period'] - 0.125) < 0.02 for e in s), s)

    def test_riser_and_impact(self):
        from scipy.signal import chirp
        dur = 20.0
        t = np.arange(int(dur * SR)) / SR
        other = 0.25 * np.sin(2 * np.pi * 300 * t)
        a, b = int(6.0 * SR), int(12.0 * SR)
        tt = np.arange(b - a) / SR
        other[a:b] = 0.25 * chirp(tt, f0=300, f1=5000, t1=6.0, method='logarithmic')
        other[b:] = 0.0
        drums = _drums(dur, out=[(0.0, 12.0)])
        mix = other + drums
        mix[b:] += 0.5 * _melody(dur)[b:]
        rep = self.G.analyse({'mix': mix.astype(np.float32), 'drums': drums.astype(np.float32),
                              'other': other.astype(np.float32)}, bpm=120, offset=0.0)
        r = _of(rep, 'RISER')
        self.assertTrue(any(e['start'] < 9.0 and e['end'] > 9.0 for e in r), r)
        self.assertFalse(any(e['end'] < 5.0 for e in r), r)
        self.assertTrue(any(abs(e['start'] - 12.0) < 0.3 for e in _of(rep, 'ENTRY', 'drums') + _of(rep, 'IMPACT')), rep['gestures'])

    def test_held_note_and_ostinato(self):
        dur = 24.0
        other = _melody(dur)                                   # an eight-note figure: two bars at 120 BPM
        a = int(16.0 * SR)
        other[a:] = 0
        held = _tone(330, 4.0)
        other[a:a + len(held)] = held
        rep = self.G.analyse({'mix': other.astype(np.float32), 'other': other.astype(np.float32),
                              'drums': (_drums(dur) * 0.5).astype(np.float32)}, bpm=120, offset=0.0)
        h = _of(rep, 'HELD', 'other')
        self.assertTrue(any(abs(e['start'] - 16.0) < 0.1 and e['end'] - e['start'] > 3.0 for e in h), h)
        o = _of(rep, 'OSTINATO', 'other')
        self.assertTrue(any(e['period_bars'] == 2 and e['count'] >= 3 for e in o), o)

    def test_mix_alone(self):
        dur = 20.0
        mix = _drums(dur, out=[(8.0, 12.0)]) + _melody(dur)
        rep = self.G.analyse({'mix': mix.astype(np.float32)}, bpm=120, offset=0.0)
        self.assertFalse(rep['stems'])
        d = _of(rep, 'DROPOUT', 'the low end')
        self.assertEqual(len(d), 1, d)
        self.assertLess(abs(d[0]['end'] - 12.0), 0.2)


if __name__ == '__main__':
    unittest.main()
