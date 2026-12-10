"""Salience: which sixteenths of a song a first-party charter would most likely put something due on.

    python3 -m gunkata hear salience local-scenes/song.wav --bpm 120 --offset 0.17 [--downbeat 0] \\
        [--accents local-scenes/song.accents.json] [--grid-free] -o local-scenes/song.salience.json
    python3 -m gunkata hear salience local-scenes/song.wav --accents ... --against "local-scenes/Name.zip" \\
        -o local-scenes/song.salience-vs.json

A small convolutional network (gunkata/data/models/, card in salience.json) reads a 0.8 s window of the song's
log-mel spectrogram round every sixteenth of the grid, with the sixteenth's place in the bar, its loudness and a
two-bar timbre context, and gives a score from 0 to 1: how likely the game's own charters were to put an enemy or
obstacle due there. It was trained on the built-in levels' Hard charts and songs and tested on songs it had not
heard (docs/hearing.md, "A proposal map"). It is a hearing aid for the start of a level, read before the identity is
chosen beside the drum map and the motif table: a proposal the designer may overrule, never a chart. It does not
know what kind of thing goes on a sixteenth or on which side (measured: at chance).

Picks are the top-scoring sixteenths at the built-in charts' rate, ranked across the whole song: a quiet section can
get none even where a charter would put a few things.

Only numpy, scipy and ffmpeg are needed. The spectrogram reproduces the one the model was trained on (librosa's
mel filters and STFT, a soxr-like resampler); the forward pass is plain numpy. Everything written derives from the
recording: keep it in local-scenes/.
"""
import json
import math
import subprocess
from pathlib import Path

import numpy as np

from . import drift as _drift

SR, HOP, NFFT, NMEL, FMIN, FMAX, TOP_DB = 22050, 221, 1024, 64, 30.0, 11000.0, 90.0
HALF = 40                     # the window is 2 * HALF + 1 frames: +-0.4 s
MODELS = Path(__file__).resolve().parent.parent / 'data' / 'models'
VARIANTS = {'grid': 'salience.npz', 'grid-free': 'salience_gridfree.npz'}
CARD = MODELS / 'salience.json'
HEADS = ('act', 'enemy', 'punch', 'obstacle')
DRUM = 0.3                    # an accent-map kick or snare at least this strong counts as a drum hit


# ---------------------------------------------------------------- audio and features

def _probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries',
                          'stream=sample_rate,channels', '-of', 'json', str(path)], check=True,
                         stdout=subprocess.PIPE, stdin=subprocess.DEVNULL).stdout
    stream = json.loads(out)['streams'][0]
    return int(stream['sample_rate']), int(stream['channels'])


def resample(y, sr):
    """Polyphase resampling to SR with a long Kaiser filter whose cutoff is close to soxr's high-quality preset
    (what the training features used): the mel bands agree within about 0.5 dB on the top band, less below."""
    from scipy.signal import firwin, resample_poly
    if sr == SR:
        return np.asarray(y, np.float32)
    g = math.gcd(int(sr), SR)
    up, down = SR // g, int(sr) // g
    taps = firwin(2 * 48 * max(up, down) + 1, 0.965 / max(up, down), window=('kaiser', 12.0))
    return resample_poly(np.asarray(y, np.float64), up, down, window=taps).astype(np.float32)


def decode(path):
    """Mono float32 at SR (the channels averaged, as librosa does), and the duration in seconds."""
    sr, channels = _probe(path)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-map', '0:a:0', '-f', 'f32le', 'pipe:1'],
                         check=True, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL).stdout
    x = np.frombuffer(raw, '<f4').reshape(-1, channels).mean(1)
    return resample(x, sr), len(x) / sr


def _hz_to_mel(f):
    f = np.asarray(f, np.float64)
    mel = f / (200.0 / 3)
    log = f >= 1000.0
    return np.where(log, 15.0 + np.log(np.maximum(f, 1e-10) / 1000.0) / (np.log(6.4) / 27.0), mel)


def _mel_to_hz(m):
    m = np.asarray(m, np.float64)
    f = m * (200.0 / 3)
    return np.where(m >= 15.0, 1000.0 * np.exp((np.log(6.4) / 27.0) * (m - 15.0)), f)


def mel_filters(sr=SR, n_fft=NFFT, n_mels=NMEL, fmin=FMIN, fmax=FMAX):
    """librosa.filters.mel with its defaults (Slaney scale and area normalisation), in float32."""
    fft = np.fft.rfftfreq(n_fft, 1.0 / sr)
    pts = _mel_to_hz(np.linspace(_hz_to_mel(fmin), _hz_to_mel(fmax), n_mels + 2))
    fdiff = np.diff(pts)
    ramps = pts[:, None] - fft[None, :]
    w = np.zeros((n_mels, len(fft)))
    for i in range(n_mels):
        w[i] = np.maximum(0, np.minimum(-ramps[i] / fdiff[i], ramps[i + 2] / fdiff[i + 1]))
    w *= (2.0 / (pts[2:n_mels + 2] - pts[:n_mels]))[:, None]
    return w.astype(np.float32)


def log_mel(y):
    """Frames x 64 log-mel in dB, 0 at the song's loudest cell and floored 90 dB below it (librosa's
    melspectrogram with a centred, zero-padded periodic Hann STFT, then power_to_db(ref=max, top_db=90)), rounded
    through float16 as the training cache stored it."""
    y = np.pad(np.asarray(y, np.float32), NFFT // 2)
    frames = 1 + (len(y) - NFFT) // HOP
    window = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(NFFT) / NFFT)).astype(np.float32)
    fb = mel_filters()
    out = np.empty((frames, NMEL), np.float32)
    step = 4096
    for a in range(0, frames, step):
        idx = np.arange(NFFT)[None, :] + HOP * np.arange(a, min(frames, a + step))[:, None]
        spec = np.fft.rfft(y[idx] * window, axis=1)
        power = (spec.real ** 2 + spec.imag ** 2).astype(np.float32)
        out[a:a + len(idx)] = power @ fb.T
    db = 10.0 * np.log10(np.maximum(out, 1e-10)) - 10.0 * np.log10(max(1e-10, float(out.max())))
    db = np.maximum(db, db.max() - TOP_DB)
    return db.astype(np.float16).astype(np.float32)


def features(mel, step_t, phase, bpm, grid_free=False):
    """What the network reads per sixteenth: the z-scored mel (padded for the windows), each cell's centre frame,
    and the context vector (bar phase one-hot, loudness over a beat and two bars, mean timbre over two bars)."""
    mel = np.asarray(mel, np.float32)
    melz = (mel - mel.mean(0)) / (mel.std(0) + 1e-3)
    loud = mel.mean(1)
    fr = np.clip(np.round(np.asarray(step_t) * SR / HOP).astype(int), 0, len(mel) - 1)
    beat = 60.0 / float(bpm)
    cs = np.concatenate([[0], np.cumsum(loud)])
    csm = np.vstack([np.zeros((1, NMEL)), np.cumsum(melz, 0)])

    def win(sec):
        w = max(1, int(sec * SR / HOP))
        return np.clip(fr - w, 0, len(mel)), np.clip(fr + w + 1, 0, len(mel))

    lo, hi = win(beat)
    l1 = (cs[hi] - cs[lo]) / np.maximum(hi - lo, 1)
    lo, hi = win(8 * beat)
    l8 = (cs[hi] - cs[lo]) / np.maximum(hi - lo, 1)
    ctxmel = (csm[hi] - csm[lo]) / np.maximum(hi - lo, 1)[:, None]

    def z(a):
        return (a - a.mean()) / (a.std() + 1e-6)

    ph = np.eye(16, dtype=np.float32)[np.asarray(phase).astype(int) % 16]
    if grid_free:
        ph[:] = 0
    ctx = np.hstack([ph, z(l1)[:, None], z(l8)[:, None], ctxmel]).astype(np.float32)
    return {'melz': np.pad(melz, ((HALF, HALF), (0, 0))).astype(np.float32), 'centre': fr + HALF, 'ctx': ctx,
            'loud8': l8}


# ---------------------------------------------------------------- the network, in numpy

def load_model(variant='grid', path=None):
    path = Path(path) if path else MODELS / VARIANTS[variant]
    with np.load(path) as z:
        return {k: z[k].astype(np.float32) for k in z.files}


def _conv(x, w, b):
    """3x3 convolution, padding 1, channels last: x (B, H, W, C), w (O, C, 3, 3), then ReLU."""
    B, H, W, C = x.shape
    p = np.pad(x, ((0, 0), (1, 1), (1, 1), (0, 0)))
    cols = np.lib.stride_tricks.sliding_window_view(p, (3, 3), axis=(1, 2))     # B, H, W, C, 3, 3
    y = cols.reshape(B * H * W, C * 9) @ w.reshape(len(w), -1).T + b
    return np.maximum(y, 0).reshape(B, H, W, len(w))


def _pool(x):
    B, H, W, C = x.shape
    return x[:, :H // 2 * 2, :W // 2 * 2].reshape(B, H // 2, 2, W // 2, 2, C).max((2, 4))


def forward(model, patches, ctx):
    """Logits (B, 4) for mel windows (B, 81, 64) and contexts (B, nctx). Batch-norm is folded into the
    convolutions; the max-pools floor odd sizes; the last pool averages to 5 time bins (PyTorch's adaptive rule)."""
    x = patches[..., None]
    for i in range(4):
        x = _conv(x, model[f'conv{i}_w'], model[f'conv{i}_b'])
        if i < 3:
            x = _pool(x)
    B, H, W, C = x.shape
    bins = [x[:, (j * H) // 5:-((-(j + 1) * H) // 5)].mean((1, 2)) for j in range(5)]
    h = np.stack(bins, 2).reshape(B, C * 5)
    h = np.maximum(np.hstack([h, ctx]) @ model['fc1_w'].T + model['fc1_b'], 0)
    return h @ model['fc2_w'].T + model['fc2_b']


def predict(model, feats, batch=96):
    """Probabilities (cells, 4): act, enemy, punch, obstacle. The proposal map uses act."""
    centre, ctx, melz = feats['centre'], feats['ctx'], feats['melz']
    ar = np.arange(-HALF, HALF + 1)
    out = []
    for a in range(0, len(centre), batch):
        c = centre[a:a + batch]
        logits = forward(model, melz[c[:, None] + ar], ctx[a:a + batch])
        out.append(1.0 / (1.0 + np.exp(-logits)))
    return np.vstack(out) if out else np.zeros((0, len(HEADS)), np.float32)


# ---------------------------------------------------------------- the song's grid

class Grid:
    """A constant grid: cell k is offset + k sixteenths; bar 1 starts at offset + downbeat beats."""

    def __init__(self, bpm, offset, downbeat=0, drift=()):
        self.bpm, self.offset, self.downbeat = float(bpm), float(offset), int(downbeat)
        self.step = 15.0 / self.bpm
        self.drift = sorted((float(b), float(s)) for b, s in drift)    # tools/listen.py --drift: beats from the offset

    def cell_time(self, k):
        """Seconds of cell k (a sixteenth), with the drift correction of its beat."""
        return self.offset + k * self.step + _drift.shift(self.drift, k / 4)

    def cells(self, duration):
        k = np.arange(max(0, int((duration - self.offset) / self.step)))
        t = self.offset + k * self.step
        if self.drift:
            t = t + np.array([_drift.shift(self.drift, i / 4) for i in k])
            k = k[t < duration]
            t = t[:len(k)]
        return k, t, (k - 4 * self.downbeat) % 16

    def bar_beat(self, k):
        rel = int(k) - 4 * self.downbeat
        return rel // 16 + 1, (rel % 16) / 4 + 1

    def label(self, k):
        bar, beat = self.bar_beat(k)
        return f'{bar}:{beat:g}'


def load_card():
    return json.loads(CARD.read_text(encoding='utf-8'))


def drum_cells(accents):
    """{cell index: (kick, snare)} from an accent map's grid (cells counted from its offset)."""
    out = {}
    for c in accents.get('grid', []):
        out[int(round(float(c['beat']) * 4))] = (float(c.get('kick', 0) or 0), float(c.get('snare', 0) or 0))
    return out


def sections_from(song_map, grid, n):
    """[(name, first cell, last cell)] from a hear-map JSON's sections, else eight-bar phrases."""
    if song_map:
        bars = {b['bar']: b for b in song_map['grid']}
        out = []
        for s in song_map['sections']:
            a = int(round((bars[s['first']]['start'] - grid.offset) / grid.step))
            z = int(round((bars[s['last']]['end'] - grid.offset) / grid.step)) - 1
            out.append((f"{s['letter']} bars {s['first']}-{s['last']}", max(0, a), min(n - 1, z)))
        return [s for s in out if s[2] >= s[1]]
    out = []
    # Phrases of eight bars from bar 1 (the downbeat). A pickup before it joins the first phrase.
    for b0 in range(1, grid.bar_beat(n - 1)[0] + 1, 8):
        cells = [k for k in range(n) if (b0 if b0 > 1 else -10**9) <= grid.bar_beat(k)[0] < b0 + 8]
        if cells:
            out.append((f'bars {b0}-{b0 + 7}', cells[0], cells[-1]))
    return out


def salience(audio, bpm, offset, downbeat=0, *, drift=(), grid_free=False, accents=None, song_map=None, model_path=None,
             decoded=None):
    """The proposal map of one recording: per sixteenth a score and its percentile in the song, the picks at the
    built-in rate, per-section density, and the picks with no kick or snare in the accent map."""
    card = load_card()
    variant = 'grid-free' if grid_free else 'grid'
    y, duration = decoded if decoded is not None else decode(audio)
    mel = log_mel(y)
    grid = Grid(bpm, offset, downbeat, drift)
    k, step_t, phase = grid.cells(duration)
    if not len(k):
        raise ValueError('the grid has no sixteenths inside the recording: check --offset')
    feats = features(mel, step_t, phase, bpm, grid_free=grid_free)
    probs = predict(load_model(variant, model_path), feats)
    score = probs[:, 0]
    pct = 100.0 * np.argsort(np.argsort(score, kind='stable'), kind='stable') / len(score)
    rate = float(card['built_in_rate'])
    n_pick = int(round(rate * len(score)))
    pick = np.zeros(len(score), bool)
    pick[np.argsort(-score, kind='stable')[:n_pick]] = True
    drums = drum_cells(accents) if accents else None
    cells = []
    for i in range(len(k)):
        bar, beat = grid.bar_beat(i)
        row = {'cell': int(i), 't': round(float(step_t[i]), 3), 'bar': bar, 'beat': beat,
               'score': round(float(score[i]), 4), 'pct': round(float(pct[i]), 1), 'pick': bool(pick[i])}
        if drums is not None:
            kick, snare = drums.get(i, (0.0, 0.0))
            row['kick'], row['snare'] = kick, snare
        cells.append(row)
    sections = []
    for name, a, z in sections_from(song_map, grid, len(k)):
        minutes = (z - a + 1) * grid.step / 60
        sections.append({'section': name, 'first_cell': a, 'last_cell': z, 't0': round(float(step_t[a]), 2),
                         't1': round(float(step_t[z] + grid.step), 2), 'picks': int(pick[a:z + 1].sum()),
                         'picks_per_min': round(float(pick[a:z + 1].sum() / minutes), 1),
                         'mean_pct': round(float(pct[a:z + 1].mean()), 1)})
    unshown = None
    if drums is not None:
        unshown = [c for c in sorted(cells, key=lambda c: -c['score'])
                   if c['pick'] and c['kick'] < DRUM and c['snare'] < DRUM]
    return {'about': 'Salience proposal map (python3 -m gunkata hear salience). A hearing aid read before the '
                     'identity is chosen; a proposal, never a chart. Picks are ranked across the whole song.',
            'audio': Path(str(audio)).name, 'variant': variant, 'model_card': card['name'] + ' ' + card['version'],
            'grid': {'bpm': grid.bpm, 'offset': grid.offset, 'downbeat': grid.downbeat,
                     **({'drift': [list(d) for d in grid.drift]} if grid.drift else {})},
            'built_in_rate': rate, 'cells_total': len(k), 'picks_total': int(n_pick),
            'drum_map': drums is not None, 'cells': cells, 'sections': sections,
            'unshown': [{'t': c['t'], 'at': f"{c['bar']}:{c['beat']:g}", 'score': c['score'], 'pct': c['pct']}
                        for c in unshown] if unshown is not None else None}


# ---------------------------------------------------------------- against a design or a built level

def _bar_map(grid, duration):
    """A song-map-shaped grid for gunkata.body.pack, so a ZIP's pop-ins are timed on the song's beats."""
    beat = 4 * grid.step
    first = grid.bar_beat(0)[0]
    bars = []
    b = first
    while True:
        start = grid.cell_time(4 * (grid.downbeat + (b - 1) * 4))
        if start > duration + 4 * beat:
            break
        bars.append({'bar': b, 'start': start, 'end': start + 4 * beat})
        b += 1
    return {'bpm': grid.bpm, 'grid': bars}


def due_times(source, grid=None, duration=None):
    """Times things are due in a chart: an event pack JSON (gunkata.body format), a built ZIP or a design folder.
    A ZIP carries no grid offset: give the song's grid, or pop-ins snap to beats counted from zero."""
    p = Path(source)
    if p.suffix.lower() == '.json':
        chart = json.loads(p.read_text(encoding='utf-8'))
    elif p.suffix.lower() == '.zip':
        from gunkata.body import pack
        chart = pack.from_zip(str(p), music=_bar_map(grid, duration) if grid else None)
    else:
        from gunkata.body import pack
        from gunkata.design.load import find_design
        chart = pack.from_design(find_design(source))
    out = []
    for e in chart['events']:
        t = e.get('t_contact', e.get('t')) if e.get('kind') == 'obstacle' else e.get('t_due')
        if t is not None:
            out.append(float(t))
    return sorted(out)


def against(result, times, top=15):
    """What the model would answer that the chart leaves empty, and where the chart is busy while the model
    rests, with the share of due sixteenths that land on picks."""
    cells = result['cells']
    grid = Grid(**result['grid'])
    n = len(cells)
    st = np.array([c['t'] for c in cells])
    pick = np.array([c['pick'] for c in cells])
    busy = np.zeros(n, bool)
    for t in times:
        if t > st[-1] + 0.1 or t < st[0] - 0.1:
            continue
        busy[int(np.argmin(np.abs(st - t)))] = True
    near_busy = busy | np.roll(busy, 1) | np.roll(busy, -1)
    near_pick = pick | np.roll(pick, 1) | np.roll(pick, -1)
    due = np.where(busy)[0]
    exact = float(pick[due].mean()) if len(due) else float('nan')
    within = float(near_pick[due].mean()) if len(due) else float('nan')
    unanswered = []
    for i in sorted(np.where(pick & ~near_busy)[0], key=lambda i: -cells[i]['score'])[:top]:
        c = cells[i]
        drum = []
        if c.get('kick', 0) >= DRUM:
            drum.append(f"kick {c['kick']:.2f}")
        if c.get('snare', 0) >= DRUM:
            drum.append(f"snare {c['snare']:.2f}")
        unanswered.append({'t': c['t'], 'at': f"{c['bar']}:{c['beat']:g}", 'score': c['score'], 'pct': c['pct'],
                           'drums': ', '.join(drum) if result['drum_map'] else 'no drum map given',
                           'no_drum': result['drum_map'] and not drum})
    windows = []
    last = grid.bar_beat(n - 1)[0]
    bars = np.array([grid.bar_beat(i)[0] for i in range(n)])
    for b0 in range(1, last + 1, 2):
        m = (bars >= (b0 if b0 > 1 else -10**9)) & (bars < b0 + 2)
        if m.any():
            windows.append({'bars': f'{b0}-{b0 + 1}', 'due': int(busy[m].sum()), 'picks': int(pick[m].sum()),
                            'mean_score': round(float(np.mean([cells[i]['score'] for i in np.where(m)[0]])), 3)})
    rests = sorted(windows, key=lambda w: (w['picks'] - w['due'], w['bars']))
    card = load_card()
    return {'due_cells': int(len(due)), 'agreement_exact': round(exact, 3), 'agreement_within_one': round(within, 3),
            'built_in_held_out': card['held_out']['agreement'],
            'unanswered': unanswered,
            'busy_where_model_rests': [w for w in rests if w['due'] > w['picks']][:8],
            'model_busier_than_chart': [w for w in sorted(windows, key=lambda w: (w['due'] - w['picks'], w['bars']))
                                        if w['picks'] > w['due']][:6],
            'caveat': CAVEAT}


CAVEAT = ('Picks are ranked across the whole song at the built-in rate, so a quiet section can get none: an empty '
          'stretch of picks is not advice to leave the passage empty. The model was trained on the built-in charts, '
          'which answer the drums more than this project does; disagreement is a question for the designer, '
          'not a fault.')


# ---------------------------------------------------------------- text

def summary_lines(result, comparison=None, top=15):
    g = result['grid']
    lines = [f"Salience ({result['variant']} model) of {result['audio']}: {result['cells_total']} sixteenths at "
             f"{g['bpm']:g} BPM, offset {g['offset']:g} s, downbeat {g['downbeat']}; {result['picks_total']} picks "
             f"(the built-in rate, {100 * result['built_in_rate']:.1f}% of sixteenths), ranked across the whole song.",
             '', 'Per section: picks a minute (the built-in charts\' rate if the song were charted like them), '
             'and the section\'s mean percentile.']
    for s in result['sections']:
        lines.append(f"  {s['section']:<22} {s['t0']:7.2f}-{s['t1']:7.2f}s  {s['picks']:4d} picks  "
                     f"{s['picks_per_min']:5.1f}/min  mean pct {s['mean_pct']:4.1f}")
    if result['unshown'] is None:
        lines += ['', 'Music the drum map does not show: give --accents to list the picks with no kick or snare.']
    else:
        lines += ['', f"Music the drum map does not show: {len(result['unshown'])} picks with no kick or snare "
                      f"(strongest first, up to {top}):"]
        for c in result['unshown'][:top]:
            lines.append(f"  {c['at']:>8} {c['t']:8.2f}s  score {c['score']:.3f}  pct {c['pct']:5.1f}")
    if comparison:
        lo, mid, hi = (comparison['built_in_held_out'][k] for k in ('p10', 'mean', 'p90'))
        lines += ['', f"Against the chart: {comparison['due_cells']} sixteenths with something due; "
                      f"{100 * comparison['agreement_exact']:.0f}% on a pick ({100 * comparison['agreement_within_one']:.0f}% "
                      f"within a sixteenth). Built-in charts against the model, held out: {100 * mid:.0f}% "
                      f"({100 * lo:.0f}-{100 * hi:.0f}% at the 10th-90th percentile).",
                  'High-salience moments with nothing due within a sixteenth (strongest first):']
        for u in comparison['unanswered']:
            lines.append(f"  {u['at']:>8} {u['t']:8.2f}s  score {u['score']:.3f}  pct {u['pct']:5.1f}  {u['drums'] or 'no drum'}")
        lines.append('Two-bar stretches busy where the model rests (due / picks):')
        for w in comparison['busy_where_model_rests']:
            lines.append(f"  bars {w['bars']:>9}  {w['due']:3d} / {w['picks']:3d}")
        lines += ['', comparison['caveat']]
    return lines
