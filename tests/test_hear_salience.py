"""hear salience: the numpy spectrogram, the numpy network, the proposal map, the comparison with a chart, the map
column, the shipped weights and card, and the retraining step's data side. Synthetic audio only; no torch needed."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import wave

import numpy as np

from gunkata.hear import cli, salience as S, song_map
from gunkata.study import common as C, salience as study_salience

BPM, OFFSET, SECONDS = 120.0, 0.5, 24.0


def write_song(path, sr=44100):
    """A quiet noise bed, a low thump on every beat and a bright stab on the third sixteenth of every bar."""
    rng = np.random.RandomState(0)
    n = int(SECONDS * sr)
    y = 0.003 * rng.randn(n)
    beat = 60.0 / BPM
    t = np.arange(int(0.12 * sr)) / sr
    thump = np.sin(2 * np.pi * 60 * t) * np.exp(-t * 30)
    stab = sum(np.sin(2 * np.pi * f * t) for f in (880, 1320, 1760)) * np.exp(-t * 18) / 3
    k = 0
    while OFFSET + k * beat / 4 < SECONDS - 0.2:
        at = int((OFFSET + k * beat / 4) * sr)
        if k % 4 == 0:
            y[at:at + len(t)] += 0.6 * thump
        if k % 16 == 2:
            y[at:at + len(t)] += 0.5 * stab
        k += 1
    pcm = (np.clip(y, -1, 1) * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def accents():
    beat = 60.0 / BPM
    grid = [{'beat': k / 4, 'time': OFFSET + k * beat / 4, 'kick': 0.9 if k % 4 == 0 else 0.0, 'snare': 0.0}
            for k in range(int((SECONDS - OFFSET) / (beat / 4)))]
    bars = [{'bar': b + 1, 'beat': 4 * b, 'time': OFFSET + 4 * b * beat, 'pattern': 'K...K...K...K...',
             'level': -10.0, 'notes': []} for b in range(int((SECONDS - OFFSET) / (4 * beat)))]
    return {'bpm': BPM, 'offset': OFFSET, 'bars': bars, 'grid': grid}


def tiny_model(path, channels=(2, 3, 3, 2), hidden=5, nctx=82, seed=1):
    rng = np.random.RandomState(seed)
    arrays, cin = {}, 1
    for i, c in enumerate(channels):
        arrays[f'conv{i}_w'] = rng.randn(c, cin, 3, 3).astype(np.float32) * 0.5
        arrays[f'conv{i}_b'] = rng.randn(c).astype(np.float32) * 0.1
        cin = c
    arrays['fc1_w'] = rng.randn(hidden, cin * 5 + nctx).astype(np.float32) * 0.3
    arrays['fc1_b'] = rng.randn(hidden).astype(np.float32) * 0.1
    arrays['fc2_w'] = rng.randn(4, hidden).astype(np.float32) * 0.3
    arrays['fc2_b'] = rng.randn(4).astype(np.float32) * 0.1
    np.savez(path, **arrays)
    return arrays


def naive_forward(m, patch, ctx):
    """The network written out loop by loop (PyTorch's conv, floor max-pool, adaptive average pool to 5 x 1)."""
    x = patch[None].astype(np.float64)                        # C, H, W
    for i in range(4):
        w, b = m[f'conv{i}_w'], m[f'conv{i}_b']
        C_, H, W = x.shape
        p = np.pad(x, ((0, 0), (1, 1), (1, 1)))
        y = np.zeros((len(w), H, W))
        for o in range(len(w)):
            y[o] = b[o]
            for c in range(C_):
                for dy in range(3):
                    for dx in range(3):
                        y[o] += w[o, c, dy, dx] * p[c, dy:dy + H, dx:dx + W]
        x = np.maximum(y, 0)
        if i < 3:
            C_, H, W = x.shape
            x = x[:, :H // 2 * 2, :W // 2 * 2].reshape(C_, H // 2, 2, W // 2, 2).max((2, 4))
    C_, H, W = x.shape
    pooled = np.zeros((C_, 5))
    for j in range(5):
        a, z = int(np.floor(j * H / 5)), int(np.ceil((j + 1) * H / 5))
        pooled[:, j] = x[:, a:z].mean((1, 2))
    h = np.maximum(np.concatenate([pooled.reshape(-1), ctx]) @ m['fc1_w'].T + m['fc1_b'], 0)
    return h @ m['fc2_w'].T + m['fc2_b']


class Spectrogram(unittest.TestCase):
    def test_mel_filters_match_librosa(self):
        """librosa.filters.mel(sr=22050, n_fft=1024, n_mels=64, fmin=30, fmax=11000), values recorded from it."""
        fb = S.mel_filters()
        self.assertEqual(fb.shape, (64, 513))
        self.assertEqual(fb.argmax(1)[[0, 1, 10, 32, 63]].tolist(), [4, 6, 27, 96, 485])
        np.testing.assert_allclose(fb.max(1)[[0, 10, 32, 63]], [0.0176099, 0.0172947, 0.0090412, 0.0018186], atol=2e-7)
        self.assertAlmostEqual(float(fb.sum()), 2.972362, places=5)

    def test_log_mel_puts_a_tone_in_its_band(self):
        t = np.arange(S.SR * 2) / S.SR
        mel = S.log_mel(0.5 * np.sin(2 * np.pi * 1000 * t))
        self.assertEqual(mel.shape, (1 + S.SR * 2 // S.HOP, 64))
        self.assertAlmostEqual(float(mel.max()), 0.0, places=4)
        self.assertGreaterEqual(float(mel.min()), -S.TOP_DB)
        band = int(np.argmax(mel[len(mel) // 2]))
        self.assertEqual(band, int(np.argmax(S.mel_filters()[:, int(round(1000 * S.NFFT / S.SR))])))

    def test_resample_keeps_pitch_and_level(self):
        for sr in (44100, 48000):
            t = np.arange(sr) / sr
            y = S.resample(np.sin(2 * np.pi * 1000 * t), sr)
            self.assertEqual(len(y), int(np.ceil(sr * S.SR / sr)))
            spec = np.abs(np.fft.rfft(y[2000:-2000] * np.hanning(len(y) - 4000)))
            peak = np.fft.rfftfreq(len(y) - 4000, 1 / S.SR)[np.argmax(spec)]
            self.assertAlmostEqual(peak, 1000, delta=3)
            self.assertAlmostEqual(float(np.sqrt(np.mean(y[2000:-2000] ** 2))), 2 ** -0.5, delta=0.01)


class Network(unittest.TestCase):
    def test_numpy_forward_matches_the_layer_by_layer_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            arrays = tiny_model(Path(tmp) / 'tiny.npz')
            model = S.load_model(path=Path(tmp) / 'tiny.npz')
        rng = np.random.RandomState(3)
        patches = rng.randn(3, 2 * S.HALF + 1, 64).astype(np.float32)
        ctx = rng.randn(3, 82).astype(np.float32)
        got = S.forward(model, patches, ctx)
        for i in range(3):
            np.testing.assert_allclose(got[i], naive_forward(arrays, patches[i], ctx[i]), rtol=1e-4, atol=1e-4)

    @unittest.skipUnless(study_salience.torch_works(), 'no working PyTorch here (it is not needed)')
    def test_export_and_numpy_forward_match_torch(self):
        import torch
        from gunkata.study import salience_train
        torch.manual_seed(0)
        net = salience_train.make_net(82)
        for m in net.modules():
            if isinstance(m, torch.nn.BatchNorm2d):
                m.running_mean.uniform_(-1, 1)
                m.running_var.uniform_(0.5, 2)
        net.eval()
        with tempfile.TemporaryDirectory() as tmp:
            salience_train.export(net.state_dict(), Path(tmp) / 'w.npz')
            model = S.load_model(path=Path(tmp) / 'w.npz')
        x = torch.randn(4, 2 * S.HALF + 1, 64)
        c = torch.randn(4, 82)
        with torch.no_grad():
            want = net(x, c).numpy()
        np.testing.assert_allclose(S.forward(model, x.numpy(), c.numpy()), want, atol=1e-4)


class ShippedModel(unittest.TestCase):
    def test_weights_and_card(self):
        card = S.load_card()
        for variant, name in S.VARIANTS.items():
            path = S.MODELS / name
            self.assertEqual(card['files'][variant], name)
            self.assertLess(path.stat().st_size, 1_000_000)
            with np.load(path, allow_pickle=False) as z:
                self.assertEqual(sum(z[k].size for k in z.files), 98484)
                self.assertTrue(all(z[k].dtype == np.float32 for k in z.files))
                self.assertEqual(z['fc1_w'].shape, (128, 64 * 5 + 82))
        held = card['held_out']
        self.assertGreater(held['average_precision']['model'], held['average_precision']['bar_phase_x_loudness'])
        self.assertLess(held['agreement']['p10'], held['agreement']['mean'])
        self.assertLess(held['agreement']['mean'], held['agreement']['p90'])
        self.assertTrue(0.05 < card['built_in_rate'] < 0.2)
        self.assertIn('chance', held['kind_and_side'])


class ProposalMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.song = Path(cls.tmp.name) / 'song.wav'
        write_song(cls.song)
        cls.decoded = S.decode(cls.song)
        cls.result = S.salience(cls.song, BPM, OFFSET, 0, accents=accents(), decoded=cls.decoded)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_decode(self):
        y, seconds = self.decoded
        self.assertAlmostEqual(seconds, SECONDS, places=3)
        self.assertEqual(len(y), int(np.ceil(SECONDS * S.SR)))

    def test_cells_picks_and_sections(self):
        r = self.result
        n = int((SECONDS - OFFSET) / (15 / BPM))
        self.assertEqual(r['cells_total'], n)
        self.assertEqual(sum(c['pick'] for c in r['cells']), r['picks_total'])
        self.assertEqual(r['picks_total'], int(round(S.load_card()['built_in_rate'] * n)))
        self.assertEqual(r['cells'][0]['bar'], 1)
        self.assertEqual(r['cells'][2]['beat'], 1.5)
        self.assertEqual([s['section'] for s in r['sections']], ['bars 1-8', 'bars 9-16'])
        self.assertEqual(sum(s['picks'] for s in r['sections']), r['picks_total'])
        picks = [c['score'] for c in r['cells'] if c['pick']]
        rest = [c['score'] for c in r['cells'] if not c['pick']]
        self.assertGreaterEqual(min(picks), max(rest))

    def test_sounds_score_above_silence_and_the_stab_is_music_the_drums_do_not_show(self):
        cells = self.result['cells']
        sounding = [c['score'] for c in cells if c['cell'] % 4 == 0 or c['cell'] % 16 == 2]
        silent = [c['score'] for c in cells if c['cell'] % 4 not in (0, 2)]
        self.assertGreater(np.mean(sounding), np.mean(silent))
        for u in self.result['unshown']:
            self.assertNotEqual(int(round(float(u['at'].split(':')[1]) * 4 - 4)) % 4, 0)    # never on a kick

    def test_grid_free_and_a_given_model(self):
        free = S.salience(self.song, BPM, OFFSET, 0, grid_free=True, decoded=self.decoded)
        self.assertEqual(free['variant'], 'grid-free')
        self.assertIsNone(free['unshown'])
        with tempfile.TemporaryDirectory() as tmp:
            tiny_model(Path(tmp) / 'tiny.npz')
            tiny = S.salience(self.song, BPM, OFFSET, 0, model_path=Path(tmp) / 'tiny.npz', decoded=self.decoded)
        self.assertEqual(tiny['cells_total'], free['cells_total'])

    def test_downbeat_moves_the_bar_phase(self):
        g = S.Grid(BPM, OFFSET, 1)
        self.assertEqual(g.bar_beat(4), (1, 1.0))
        self.assertEqual(g.bar_beat(0), (0, 4.0))
        _, _, phase = g.cells(4.0)
        self.assertEqual(int(phase[4]), 0)

    def test_against_a_chart(self):
        r = self.result
        picks = [c for c in r['cells'] if c['pick']]
        times = [picks[0]['t'], picks[1]['t'] + 0.01] + [c['t'] for c in r['cells'][:6] if not c['pick']]
        found = S.against(r, times, top=50)
        due = len({int(np.argmin([abs(c['t'] - t) for c in r['cells']])) for t in times})
        self.assertEqual(found['due_cells'], due)
        self.assertAlmostEqual(found['agreement_exact'], round(2 / due, 3))
        answered = {picks[0]['cell'], picks[1]['cell']}
        listed = {round(u['t'], 3) for u in found['unanswered']}
        for c in r['cells']:
            if c['cell'] in answered:
                self.assertNotIn(c['t'], listed)
        self.assertIn('quiet section can get none', found['caveat'])
        self.assertTrue(all(w['due'] > w['picks'] for w in found['busy_where_model_rests']))

    def test_cli_and_the_map_column(self):
        out = Path(self.tmp.name) / 'song.salience.json'
        acc = Path(self.tmp.name) / 'song.accents.json'
        acc.write_text(json.dumps(accents()))
        pack = Path(self.tmp.name) / 'chart.json'
        pack.write_text(json.dumps({'events': [{'kind': 'enemy', 't_due': OFFSET + 1.0},
                                               {'kind': 'obstacle', 't_contact': OFFSET + 2.0}]}))
        buf = io.StringIO()
        with mock.patch.object(S, 'decode', return_value=self.decoded), contextlib.redirect_stdout(buf):
            code = cli.main(['salience', str(self.song), '--accents', str(acc), '--against', str(pack), '-o', str(out)])
        self.assertEqual(code, 0)
        data = json.loads(out.read_text())
        self.assertEqual(data['grid'], {'bpm': BPM, 'offset': OFFSET, 'downbeat': 0})
        self.assertEqual(data['against']['due_cells'], 2)
        self.assertIn('Music the drum map does not show', buf.getvalue())
        found = song_map.song_map(accents(), salience=data)
        self.assertEqual(found['columns'][-1], 'salience')
        line = found['rows'][0]['salience']
        self.assertEqual(len(line), 16)
        self.assertEqual(line.count('#'), sum(c['pick'] for c in data['cells'] if c['bar'] == 1))
        self.assertNotIn('salience', song_map.song_map(accents())['columns'])


class Retraining(unittest.TestCase):
    def test_labels_from_an_event_pack(self):
        pack = {'grid': {'bpm': 120.0, 'beat_times': [0.0, 0.5, 1.0, 1.5, 2.0]},
                'events': [{'kind': 'enemy', 't_due': 0.5}, {'kind': 'guard', 't_due': 1.0},
                           {'kind': 'obstacle', 't_contact': 1.26}, {'kind': 'enemy', 'range': 'Near', 't_due': 1.75},
                           {'kind': 'enemy', 't_due': 1.06}]}
        step_t, phase, lab, bpm = study_salience.labels_from_pack(pack)
        self.assertEqual(len(step_t), 17)
        self.assertEqual(phase[16], 0)
        self.assertEqual(np.where(lab[:, 0])[0].tolist(), [4, 8, 10, 14])     # 1.06 s shares 1.0 s's sixteenth
        self.assertEqual(np.where(lab[:, 2])[0].tolist(), [8, 14])
        self.assertEqual(np.where(lab[:, 3])[0].tolist(), [10])
        self.assertEqual(bpm, 120.0)

    def test_labels_from_chart_cues(self):
        chart = {'meta': {'songLength': 4.0, 'tempoSections': [{'startTime': 0.0, 'bpm': 120.0}]},
                 'beats': [{'time': 1.0, 'targets': [{'enemyType': 'Shield', 'distance': 'Middle'}],
                            'obstacles': [], 'dynamicObstacles': []},
                           {'time': 2.0, 'targets': [], 'obstacles': [{'type': 'Sidestep'}], 'dynamicObstacles': []}]}
        step_t, phase, lab, bpm = study_salience.labels_from_chart(chart)
        self.assertAlmostEqual(step_t[1] - step_t[0], 0.125)
        self.assertEqual(np.where(lab[:, 0])[0].tolist(), [8, 16])
        self.assertEqual(lab[8, 2], 1)
        self.assertEqual(lab[16, 3], 1)

    def test_without_torch_the_message_says_what_to_do(self):
        with mock.patch.dict(os.environ, {}, clear=False), \
                mock.patch.object(study_salience, 'torch_works', return_value=False):
            os.environ.pop('GUNKATA_TORCH_PYTHON', None)
            with self.assertRaises(C.StudyError) as caught:
                study_salience.torch_python(None)
        self.assertIn('shipped weights make retraining unnecessary', str(caught.exception))
        self.assertIn('--torch-python', str(caught.exception))
        self.assertEqual(study_salience.torch_python('/x/python'), '/x/python')


if __name__ == '__main__':
    unittest.main()
