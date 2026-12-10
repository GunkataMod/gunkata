"""More like this one: the person confirms one statement of a figure by ear; this finds and ranks the others.

    python3 -m gunkata hear like --audio local-scenes/song.wav --stems local-scenes/separated/htdemucs/song \\
        --bpm 120 --offset 0.17 --seed 23.92,25.71,26.22,27.05 -o local-scenes/ear/like

A seed is the times of the hits of one statement (seconds, or BAR:BEAT on the grid); a second `--seed` adds another
statement of the same figure. Two matchers score every instant of the recording against the seed:

- pitch: the semitones that rise at each seed hit and the new spectrum after it (what the bars around it lack), on
  each available layer (the mix, `other`, the six-stem `other` with guitar and piano, `bass`); the layer whose best
  matches fall most often on the seed's place in the bar is kept. It finds a figure played on the same notes.
- timbre: the shape of the new sound after each hit (its harmonic envelope, attack and octave bands, and how much
  of it is in the bass layer), independent of pitch, with the seed's rhythm. It finds a figure that changes note.

Each matcher's cutoff is the 99th percentile of its own score at 2000 random instants of the same song. A candidate
phrase is listed when either score is above its cutoff, ranked by the better of the two, measured as the share of
the way from the cutoff (0) to the seed's own level (1). The note length after each hit (held or short) is reported
beside it as a further cue for the ear. The click clip holds only the top few; the text file says how many more
were held back. Only numpy, scipy and ffmpeg are needed. Everything written derives from the recording: keep it in
local-scenes/.
"""
import json
import subprocess
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d
from scipy.signal import find_peaks, resample_poly

from . import drift as _drift

SR = 22050
HOP = 256
BINS_PER_SEMI = 3
N_SEMIS = 84                     # MIDI 24 (C1) to 107
FMIN = 32.70319566257483         # C1
Q = 1 / (2 ** (1 / (12 * BINS_PER_SEMI)) - 1)
NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']


def note_name(midi):
    """MIDI number as a note name, e.g. 45 -> A2."""
    return f'{NAMES[midi % 12]}{midi // 12 - 1}'


def fr(t):
    """Seconds to a frame index."""
    return int(round(t * SR / HOP))


def decode(path, sr=SR):
    """Decode any audio file to mono float32 with ffmpeg."""
    result = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'f32le', '-ac', '1', '-ar', str(sr),
                             'pipe:1'], check=True, stdout=subprocess.PIPE)
    return np.frombuffer(result.stdout, dtype='<f4').copy()


# ------------------------------------------------------------------------------------------------------------------
# constant-Q spectrogram (numpy and scipy only)
# ------------------------------------------------------------------------------------------------------------------

def _octave_kernel(freqs, sr):
    """Hann-windowed complex exponentials, each normalised to unit window sum and centred in a common frame."""
    lengths = np.ceil(Q * sr / freqs).astype(int)
    width = int(lengths.max()) | 1
    K = np.zeros((width, len(freqs)), np.complex64)
    for j, (f, n) in enumerate(zip(freqs, lengths)):
        w = np.hanning(n + 2)[1:-1]
        k = np.arange(n) - (n - 1) / 2
        a = (width - n) // 2
        K[a:a + n, j] = w / w.sum() * np.exp(-2j * np.pi * f * k / sr)
    return K, width


def cqt(x, sr=SR):
    """(252, frames) constant-Q magnitude, 3 bins a semitone from C1 over 7 octaves, hop 256 at 22050 Hz.

    Each octave is read from the signal halved in rate as often as the octave allows. The response of bin k is
    scaled by the square root of its filter length at the original rate, as a librosa CQT with scale=True is, so the
    spectral tilt (and every threshold tuned on it) is the same."""
    if sr != SR:
        raise ValueError(f'cqt expects {SR} Hz audio')
    n_frames = 1 + len(x) // HOP
    out = np.zeros((N_SEMIS * BINS_PER_SEMI, n_frames), np.float32)
    y = np.asarray(x, np.float32)
    rate = float(SR)
    hop = HOP
    per = 12 * BINS_PER_SEMI
    for octave in range(6, -1, -1):
        idx = np.arange(octave * per, (octave + 1) * per)
        freqs = FMIN * 2 ** (idx / per)
        K, width = _octave_kernel(freqs, rate)
        pad = width // 2
        yp = np.pad(y, (pad, pad + hop))
        need = (n_frames - 1) * hop + width
        if len(yp) < need:
            yp = np.pad(yp, (0, need - len(yp)))
        frames = np.lib.stride_tricks.as_strided(yp, (n_frames, width), (yp.strides[0] * hop, yp.strides[0]))
        re = frames @ K.real
        im = frames @ K.imag
        scale = np.sqrt(np.ceil(Q * SR / freqs) / 2).astype(np.float32)
        out[idx] = (np.sqrt(re * re + im * im) * scale).T
        if octave and hop % 2 == 0:
            y = resample_poly(y, 1, 2).astype(np.float32)
            rate /= 2
            hop //= 2
    return out


# ------------------------------------------------------------------------------------------------------------------
# features shared by both matchers
# ------------------------------------------------------------------------------------------------------------------

W_RISE = 6       # frames (70 ms) before and after an instant for the rise
W_AFTER = 10     # frames (116 ms) after an instant for the sound that follows it


def db_semis(C):
    """Per-semitone dB (sum of three bins), 0 dB at the 99.5th percentile, floored at -80 dB."""
    S = C.reshape(N_SEMIS, BINS_PER_SEMI, -1).sum(1)
    ref = np.percentile(S, 99.5)
    return 20 * np.log10(np.maximum(S, ref * 1e-4) / ref)


def features(D):
    """R: dB after an instant minus before it, per semitone; A: mean dB in the 116 ms after it."""
    n = D.shape[1]
    cs = np.cumsum(np.pad(D, ((0, 0), (1, 0))), axis=1)
    f = np.arange(n)

    def mean(a, b):
        lo = np.clip(f + a, 0, n)
        hi = np.clip(f + b, 0, n)
        return (cs[:, hi] - cs[:, lo]) / np.maximum(hi - lo, 1)
    return mean(1, 1 + W_RISE) - mean(-W_RISE, 0), mean(0, W_AFTER)


def _shifted(n, bar_frames, ks=(1, 2, 3)):
    """Frame indices one, two and three bars before and after every frame."""
    for k in ks:
        for sign in (-1, 1):
            yield np.clip(np.round(np.arange(n) + sign * k * bar_frames).astype(int), 0, n - 1)


def novelty_spectrum(A, bar_s):
    """What is in the 116 ms after each instant that the same place one to three bars either side lacks (dB >= 0)."""
    others = [A[:, idx] for idx in _shifted(A.shape[1], bar_s * SR / HOP)]
    return np.maximum(A - np.median(others, 0), 0)


class Layer:
    """One source (the mix or a stem): its constant-Q spectrogram and the features read from it."""

    def __init__(self, name, C, bar_s):
        self.name, self.C, self.bar_s = name, C, bar_s
        self.D = db_semis(C)
        self.R, self.A = features(self.D)
        self.N = novelty_spectrum(self.A, bar_s)


# ------------------------------------------------------------------------------------------------------------------
# the pitch matcher
# ------------------------------------------------------------------------------------------------------------------

def _refine(R, t, k=4):
    """The frame within k of t where the most energy rises."""
    f = fr(t)
    return max(range(max(f - k, 0), min(f + k + 1, R.shape[1])), key=lambda g: np.maximum(R[:, g], 0).sum())


class RiseTemplate:
    """The semitones that rise most at the seed hits (its pitch and harmonics) and the sound that follows them."""

    def __init__(self, R, A, seeds, nbins=8):
        fs = [_refine(R, t) for t in seeds]
        T = np.mean([np.maximum(R[:, f], 0) for f in fs], 0)
        self.bins = np.argsort(-T)[:nbins]
        self.T = np.zeros_like(T)
        self.T[self.bins] = T[self.bins]
        P = np.mean([A[:, f] for f in fs], 0)
        self.P = P - P.mean()
        self.seed_frames = fs

    def score(self, R, A):
        """1.0 where the seed's semitones rise as much as at the seed, times the cosine of the sound after."""
        rise = (self.T[:, None] * np.maximum(R, 0)).sum(0) / (self.T ** 2).sum()
        Ac = A - A.mean(0, keepdims=True)
        cos = (self.P[:, None] * Ac).sum(0) / (np.linalg.norm(self.P) * np.linalg.norm(Ac, axis=0) + 1e-9)
        return rise * np.maximum(cos, 0)


def _contrast(s, bar_s, slack=3):
    """s minus the median of its best value at the same place one to three bars either side."""
    m = maximum_filter1d(s, 2 * slack + 1)
    return s - np.median([m[idx] for idx in _shifted(len(s), bar_s * SR / HOP)], 0)


class NoveltyTemplate:
    """The seed's new spectrum (pitches and timbre the bars around it lack), matched by cosine and strength."""

    def __init__(self, N, seeds, lo=28, hi=96, k=4):
        self.sl = slice(lo - 24, hi - 24)
        fs = []
        for t in seeds:
            f = fr(t)
            fs.append(max(range(max(f - k, 0), min(f + k + 1, N.shape[1])), key=lambda g: N[self.sl, g].sum()))
        self.V = np.mean([N[self.sl, f] for f in fs], 0)
        self.seed_frames = fs

    def score(self, N):
        """Cosine with the seed's new spectrum, times its strength up to the seed's."""
        X = N[self.sl]
        nx = np.linalg.norm(X, axis=0)
        cos = (self.V[:, None] * X).sum(0) / (np.linalg.norm(self.V) * nx + 1e-9)
        return cos * np.minimum(nx / (np.linalg.norm(self.V) + 1e-9), 1.0)


class TransposedNoveltyTemplate(NoveltyTemplate):
    """The same new spectrum on another note: shifted up to seven semitones either way, the best cosine kept."""

    def __init__(self, V, sl):
        self.V, self.sl = V, sl

    def score(self, N):
        X = N[self.sl]
        nx = np.linalg.norm(X, axis=0) + 1e-9
        best = np.full(X.shape[1], -1.0)
        for k in range(-7, 8):
            V = np.roll(self.V, k)
            if k > 0:
                V[:k] = 0
            elif k < 0:
                V[k:] = 0
            best = np.maximum(best, (V[:, None] * X).sum(0) / (np.linalg.norm(V) * nx + 1e-9))
        return best * np.minimum(nx / (np.linalg.norm(self.V) + 1e-9), 1.0)


def _note_scores(layer, per_note, how):
    """One curve per note of the figure, 1.0 at the seed: rise, new spectrum or their mean."""
    out = []
    for seeds in per_note:
        tr = RiseTemplate(layer.R, layer.A, seeds)
        sr = _contrast(tr.score(layer.R, layer.A), layer.bar_s)
        tn = NoveltyTemplate(layer.N, seeds)
        sn = tn.score(layer.N)
        a = sr / (np.median([sr[f] for f in tr.seed_frames]) or 1e-9)
        b = sn / (np.median([sn[f] for f in tn.seed_frames]) or 1e-9)
        out.append({'mean': (a + b) / 2, 'rise': a, 'new': b}[how])
    return out


def _figure_curve(layer, statements, how, slack_s=0.035):
    """(curve, offsets, note curves): the figure's score with its first note at each frame."""
    nnotes = len(statements[0])
    per_note = [[st[i] for st in statements] for i in range(nnotes)]
    offs = [float(np.mean([st[i] - st[0] for st in statements])) for i in range(nnotes)]
    notes = _note_scores(layer, per_note, how)
    n = layer.R.shape[1]
    sl = max(1, int(slack_s * SR / HOP))
    fig = np.zeros(n)
    for o, s in zip(offs, notes):
        m = maximum_filter1d(s, 2 * sl + 1)
        fig += m[np.clip(np.arange(n) + int(round(o * SR / HOP)), 0, n - 1)]
    return fig / nnotes, offs, notes


VIEWS = [('other', 'mean'), ('other', 'rise'), ('other', 'new'), ('other6', 'mean'), ('other6', 'new'),
         ('mix', 'new'), ('mix', 'mean'), ('bass', 'mean'), ('bass', 'rise'), ('bass', 'new')]


def on_phase(t, seed_t, bar_s, tol=0.06):
    """True when t falls at the seed's place in the bar, within tol seconds."""
    d = (t - seed_t) % bar_s
    return min(d, bar_s - d) <= tol


def _peaks(curve, gap_s):
    """Local maxima at least gap_s apart."""
    idx, _ = find_peaks(curve, distance=max(1, int(gap_s * SR / HOP)))
    return idx


def choose_view(layers, statements, bar_s, k=12):
    """Rank the views by the share of their k best matches (away from the seed) at the seed's place in the bar."""
    rows = []
    seed_t = statements[0][0]
    span = statements[0][-1] - statements[0][0]
    for src, how in VIEWS:
        if src not in layers:
            continue
        fig, offs, notes = _figure_curve(layers[src], statements, how)
        top = [f for f in _peaks(fig, max(0.1, span + 0.15)) if abs(f * HOP / SR - seed_t) > 0.5]
        top = sorted(top, key=lambda f: -fig[f])[:k]
        share = float(np.mean([on_phase(f * HOP / SR, seed_t, bar_s) for f in top])) if top else 0.0
        rows.append(dict(share=share, src=src, how=how, curve=fig, offs=offs, notes=notes))
    if not rows:
        raise ValueError('no audio layer to listen to')
    return sorted(rows, key=lambda r: -r['share'])


# ------------------------------------------------------------------------------------------------------------------
# the timbre matcher
# ------------------------------------------------------------------------------------------------------------------

HARM = np.array([0, 12, 19, 24, 28, 31, 34, 36])
SER = np.array([0, 12, 19, 24, 28, 31])


def timbre_features(mix, bass=None, other=None):
    """Per frame: the new sound's harmonic envelope, attack and octave bands (pitch-free), its bass share, onset."""
    N, R = mix.N, mix.R
    n = N.shape[1]
    lo, hi = 4, 40
    hs = np.stack([N[m + SER].sum(0) if m + SER.max() < N_SEMIS else np.zeros(n) for m in range(lo, hi)])
    f0 = lo + hs.argmax(0)
    idx = np.clip(f0[None, :] + HARM[:, None], 0, N_SEMIS - 1)
    env = np.take_along_axis(N, idx, 0)
    env = env / (np.linalg.norm(env, axis=0) + 1e-9)
    rh = np.take_along_axis(np.maximum(R, 0), idx, 0).sum(0)
    att = np.stack([np.roll(rh, -lag) for lag in range(-3, 9)])
    att = att / (np.linalg.norm(att, axis=0) + 1e-9)
    cols = np.arange(n)
    bands = np.stack([N[np.clip(f0 + 12 * k, 0, N_SEMIS - 1), cols] + N[np.clip(f0 + 12 * k + 7, 0, N_SEMIS - 1), cols]
                      for k in range(5)])
    bands = bands / (np.linalg.norm(bands, axis=0) + 1e-9)
    if bass is not None and other is not None:
        nb = np.linalg.norm(bass.N, axis=0)
        no = np.linalg.norm(other.N, axis=0)
        stem = nb / (nb + no + 1e-9)
    else:
        stem = np.zeros(n)
    onset = rh / (np.percentile(rh, 99) + 1e-9)
    return dict(env=env, att=att, bands=bands, stem=stem, onset=onset, N=N)


def _z(x):
    """Robust z-score over the whole song."""
    med = np.median(x)
    return (x - med) / (np.median(np.abs(x - med)) * 1.4826 + 1e-9)


def _timbre_seed_frames(F, times, k=4):
    """Each seed hit moved to the strongest onset within k frames."""
    n = len(F['onset'])
    return [max(range(max(fr(t) - k, 0), min(fr(t) + k + 1, n)), key=lambda g: F['onset'][g]) for t in times]


def timbre_note_curve(F, frames):
    """How unusually like the seed hits each instant is: five cues z-scored over the song, plus the seed's new
    spectrum matched at any transposition."""
    def unit(key):
        v = np.mean([F[key][:, f] for f in frames], 0)
        return v / (np.linalg.norm(v) + 1e-9)
    ss = float(np.mean([F['stem'][f] for f in frames]))
    cues = [_z(unit('env') @ F['env']), _z(unit('att') @ F['att']), _z(unit('bands') @ F['bands']),
            _z(-np.abs(F['stem'] - ss)), _z(np.log1p(F['onset'] * 10))]
    base = np.mean([np.clip(c, -3, 6) for c in cues], 0)
    sl = slice(4, 72)
    trans = np.mean([TransposedNoveltyTemplate(F['N'][sl, f].copy(), sl).score(F['N']) for f in frames], 0)
    return (base * 5 + np.clip(_z(trans), -3, 6)) / 6


# ------------------------------------------------------------------------------------------------------------------
# both matchers on one seed
# ------------------------------------------------------------------------------------------------------------------

def _null_level(curve, level, n_frames, rng_seed=0, draws=2000, q=99):
    """The q-th percentile of curve/level at random instants (5 s in from either end)."""
    dur = n_frames * HOP / SR
    times = np.random.default_rng(rng_seed).uniform(min(5, dur / 4), max(dur - 5, dur * 3 / 4), draws)
    return float(np.percentile([curve[min(fr(t), n_frames - 1)] / level for t in times], q))


def _note_length(D, R, f, floor_db=6, cap_s=1.5):
    """Seconds the sound that rises at frame f stays within floor_db of its level just after the rise."""
    f = min(max(f, 0), D.shape[1] - 1)
    bins = np.argsort(-np.maximum(R[:, f], 0))[:3]
    n = D.shape[1]
    level = D[bins, f + 1:min(f + 4, n)].mean() if f + 1 < n else D[bins, f].mean()
    g = f + 1
    while g < min(n, f + int(cap_s * SR / HOP)) and D[bins, g].mean() >= level - floor_db:
        g += 1
    return (g - f) * HOP / SR


def _matcher(name, curve, level, n_frames, lag, note_frames):
    """A matcher's curve with its seed level, its cutoff and the lag measured at the seed."""
    p99 = _null_level(curve, level, n_frames)
    return dict(name=name, curve=curve / level, cutoff=p99, lag=lag, note_frames=note_frames)


def _strength(m, frame, slack=3):
    """(score relative to the seed, share of the way from the cutoff to the seed's level) near a frame."""
    c = m['curve']
    lo = max(0, frame - slack)
    s = float(c[lo:frame + slack + 1].max()) if lo < len(c) else float('-inf')
    return s, (s - m['cutoff']) / (1 - m['cutoff']) if m['cutoff'] < 1 else -1.0  # seed below its own noise: no evidence


def pitch_matcher(layers, statements, bar_s):
    """The pitch matcher on the view whose best matches recur at the seed's place in the bar."""
    rows = choose_view(layers, statements, bar_s)
    best = rows[0]
    layer = layers[best['src']]
    seed = statements[0]
    f0 = fr(seed[0])
    level = float(best['curve'][max(0, f0 - 4):f0 + 5].max())
    sl = max(1, int(0.035 * SR / HOP))

    def note_frames(anchor):
        out = []
        for o, s in zip(best['offs'], best['notes']):
            c = min(max(anchor + int(round(o * SR / HOP)), 0), len(s) - 1)
            lo = max(c - sl, 0)
            out.append(lo + int(np.argmax(s[lo:c + sl + 1])))
        return out
    peaks = _peaks(best['curve'], max(0.1, seed[-1] - seed[0] + 0.15))
    f0 = int(min(peaks, key=lambda f: abs(f - f0))) if len(peaks) else f0
    lag = [g * HOP / SR - t for g, t in zip(note_frames(f0), seed)]
    m = _matcher('pitch', best['curve'], level or 1.0, layer.R.shape[1], lag, note_frames)
    m.update(view=f"{best['src']}/{best['how']}", share=best['share'],
             views=[(r['src'], r['how'], round(r['share'], 2)) for r in rows], layer=layer,
             gap=max(0.1, seed[-1] - seed[0] + 0.15))
    return m


def timbre_matcher(layers, statements, bar_s):
    """The timbre-and-rhythm matcher on the mix, with the bass and other layers for the bass share."""
    mix = layers.get('mix') or layers.get('other')
    F = timbre_features(mix, layers.get('bass'), layers.get('other'))
    frames = [f for st in statements for f in _timbre_seed_frames(F, st)]
    s = timbre_note_curve(F, frames)
    seed = statements[0]
    offs = [int(round((x - seed[0]) * SR / HOP)) for x in seed]
    n = len(s)
    m7 = maximum_filter1d(s, 7)
    ph = np.mean([m7[np.clip(np.arange(n) + o, 0, n - 1)] for o in offs], 0)
    f0 = _timbre_seed_frames(F, seed[:1])[0]
    level = float(ph[max(0, f0 - 4):f0 + 5].max())

    def note_frames(anchor):
        out = []
        for o in offs:
            c = min(max(anchor + o, 0), n - 1)
            lo = max(c - 3, 0)
            out.append(lo + int(np.argmax(s[lo:c + 4])))
        return out
    anchor0 = max(range(max(0, f0 - 4), min(n, f0 + 5)), key=lambda g: ph[g])
    lag = [g * HOP / SR - t for g, t in zip(note_frames(anchor0), seed)]
    m = _matcher('timbre', ph, level if level > 0 else 1.0, n, lag, note_frames)
    top = [f for f in _peaks(ph, max(0.12, seed[-1] - seed[0] + 0.12)) if abs(f * HOP / SR - seed[0]) > 0.5]
    top = sorted(top, key=lambda f: -ph[f])[:12]
    share = float(np.mean([on_phase(f * HOP / SR - lag[0], seed[0], bar_s) for f in top])) if top else 0.0
    m.update(layer=mix, gap=0.12, share=share)
    return m


def more_like(layers, statements, bar_s, grid=None):
    """Every candidate statement either matcher scores above its cutoff, ranked by the better strength."""
    if len({len(st) for st in statements}) != 1:
        raise ValueError('every seed statement needs the same number of hits')
    seed = statements[0]
    span = seed[-1] - seed[0]
    matchers = [pitch_matcher(layers, statements, bar_s), timbre_matcher(layers, statements, bar_s)]
    anchors = []
    for m in matchers:
        for f in _peaks(m['curve'], m['gap']):
            if m['curve'][f] > m['cutoff']:
                anchors.append(f * HOP / SR - m['lag'][0])
    D, R = matchers[0]['layer'].D, matchers[0]['layer'].R
    seed_len = [_note_length(D, R, f) for f in matchers[0]['note_frames'](fr(seed[0] + matchers[0]['lag'][0]))]
    cands = []
    dur = D.shape[1] * HOP / SR
    for a in sorted(set(round(x, 3) for x in anchors)):
        if a < 0 or a + span > dur - 0.2:
            continue
        row = dict(time=a, scores={}, strengths={})
        for m in matchers:
            s, st = _strength(m, fr(a + m['lag'][0]))
            row['scores'][m['name']], row['strengths'][m['name']] = round(float(s), 2), round(float(st), 2)
        row['by'] = max(row['strengths'], key=row['strengths'].get)
        row['strength'] = row['strengths'][row['by']]
        m = matchers[0] if row['strengths']['pitch'] > 0 else matchers[1]
        frames = m['note_frames'](fr(a + m['lag'][0]))
        row['notes'] = sorted(round(g * HOP / SR - lag, 3) for g, lag in zip(frames, m['lag']))
        pf = matchers[0]['note_frames'](fr(a + matchers[0]['lag'][0]))
        row['lengths'] = [round(_note_length(D, R, f), 2) for f in pf]
        row['on_phase'] = bool(on_phase(a, seed[0], bar_s))
        row['seed'] = bool(any(abs(a - st[0]) < max(0.06, min(0.25, span / 2 + 0.06)) for st in statements))
        cands.append(row)
    # A figure that recurs, recurs at the same place in the bar: phrases there come first, each group ranked by the
    # better matcher. Two anchors closer than the figure's span are one phrase read at two alignments: the first in
    # that order is kept.
    cands.sort(key=lambda r: (not r['on_phase'], -r['strength']))
    kept, stretch = [], max(span, 0.0) + 0.12
    for r in cands:
        if r['strength'] > 0 and all(abs(r['time'] - k['time']) > stretch for k in kept):
            kept.append(r)
    for r in kept:
        # The share is measured to the seed's level; a matcher cutoff close to that level inflates it, and a
        # phrase stronger than the seed overshoots it. Ranking used the raw numbers; the list shows at most 1.
        r['strengths'] = {k: min(1.0, v) for k, v in r['strengths'].items()}
        r['strength'] = min(1.0, r['strength'])
        held = [x > 0.35 for x in r['lengths']]
        r['length'] = 'held' if all(held) else 'short' if not any(held) else 'mixed'
        if grid:
            r['bar'], r['beat'] = grid.bar_beat(r['notes'][0])
    pm, tm = matchers
    return dict(seed=[list(st) for st in statements], seed_lengths=[round(x, 2) for x in seed_len],
                seed_length='held' if all(x > 0.35 for x in seed_len) else
                'short' if not any(x > 0.35 for x in seed_len) else 'mixed',
                pitch=dict(view=pm['view'], phase_share=round(pm['share'], 2), views=pm['views'],
                           cutoff=round(pm['cutoff'], 3)),
                timbre=dict(cutoff=round(tm['cutoff'], 3), phase_share=round(tm['share'], 2)),
                candidates=[r for r in kept if not r['seed']], seeds_found=[r for r in kept if r['seed']])


# ------------------------------------------------------------------------------------------------------------------
# input and output
# ------------------------------------------------------------------------------------------------------------------

class Grid:
    """A constant grid: bar 1 starts at offset + downbeat beats."""

    def __init__(self, bpm, offset, downbeat=0, beats_per_bar=4, drift=()):
        self.beat = 60.0 / bpm
        self.bpm, self.offset, self.downbeat = bpm, offset, downbeat
        self.start = offset + downbeat * self.beat
        self.per = beats_per_bar
        self.drift = sorted(drift)      # (beat, seconds) as tools/listen.py --drift: beats count from the offset

    @property
    def bar_s(self):
        return self.beat * self.per

    def time(self, bar, beat=1.0):
        index = self.downbeat + (bar - 1) * self.per + beat - 1
        return self.offset + index * self.beat + _drift.shift(self.drift, index)

    def bar_beat(self, t):
        b = round(_drift.beat_at(t, self.bpm, self.offset, self.drift) - self.downbeat, 2)
        return int(b // self.per) + 1, round(b % self.per + 1, 2)


def parse_seed(text, grid=None):
    """'23.92,25.71' (seconds) or '72:1,72:2.5' (bar:beat on the grid) to a sorted list of seconds."""
    out = []
    for part in text.replace(' ', '').split(','):
        if ':' in part:
            if grid is None:
                raise ValueError('a BAR:BEAT seed needs the grid: give --bpm and --offset (or --track)')
            bar, beat = part.split(':')
            out.append(grid.time(int(bar), float(beat)))
        else:
            out.append(float(part))
    if not out:
        raise ValueError('empty seed')
    return sorted(out)


def seed_from_csv(spec):
    """'motifs.csv:M1:3' (the file, a motif, its 3rd statement) to that statement's hit times. A statement the tools
    only predicted has not been heard: refused, because a seed is what the person confirmed by ear."""
    import csv
    try:
        path, motif, number = spec.rsplit(':', 2)
        number = int(number)
    except ValueError:
        raise ValueError(f'--seed-from wants FILE.csv:MOTIF:N (the motif\'s Nth statement), got {spec!r}') from None
    with open(path, newline='', encoding='utf-8') as f:
        rows = [r for r in csv.DictReader(f) if r['motif'] == motif]
    if not rows:
        raise ValueError(f'--seed-from: no motif {motif} in {path}')
    statements, last = [], 0
    for r in rows:
        step = int(r.get('step_of_figure') or 1)
        if not statements or step <= last:
            statements.append([])
        statements[-1].append(r)
        last = step
    if not 1 <= number <= len(statements):
        raise ValueError(f'--seed-from: {motif} has {len(statements)} statements, not {number}')
    chosen = statements[number - 1]
    if any(r['status'].strip().lower() == 'predicted' for r in chosen):
        raise ValueError(f'statement {number} of {motif} is marked predicted: nothing heard it. Play it to the person '
                         '(tools/ear_clip.py confirm), mark its rows confirmed in the CSV, then use it as a seed.')
    return sorted(float(r['time_s']) for r in chosen)


def load_layers(audio=None, stems=(), bar_s=2.0, log=print):
    """The mix and the stem layers a Demucs folder offers: other, other6 (a six-stem folder's other alone,
    with other = other + guitar + piano when no four-stem folder gives one) and bass."""
    raw = {}
    for folder in map(Path, stems or ()):
        six = (folder / 'guitar.wav').exists()
        if six and (folder / 'other.wav').exists():
            raw.setdefault('other6', [folder / 'other.wav'])
        parts = [folder / f'{n}.wav' for n in (('other', 'guitar', 'piano') if six else ('other',))]
        parts = [p for p in parts if p.exists()]
        if parts and 'other' not in raw and not six:
            raw['other'] = parts
        elif parts and six:
            raw.setdefault('_other_six', parts)
        if (folder / 'bass.wav').exists():
            raw.setdefault('bass', [folder / 'bass.wav'])
    if '_other_six' in raw:
        six = raw.pop('_other_six')
        raw.setdefault('other', six)
    if audio:
        raw['mix'] = [Path(audio)]
    if not raw:
        raise ValueError('no audio: give --audio, --stems or both')
    layers = {}
    for name, paths in raw.items():
        xs = [decode(p) for p in paths]
        n = max(len(x) for x in xs)
        x = sum(np.pad(v, (0, n - len(v))) for v in xs)
        log(f'  listening to {name} ({", ".join(p.name for p in paths)})')
        layers[name] = Layer(name, cqt(x), bar_s)
    n = min(layer.C.shape[1] for layer in layers.values())
    for layer in layers.values():
        if layer.C.shape[1] != n:
            layer.D, layer.R, layer.A, layer.N = (a[:, :n] for a in (layer.D, layer.R, layer.A, layer.N))
    return layers


def _clock(t):
    tenths = round(t * 10)
    return f'{tenths // 600}:{(tenths % 600) / 10:04.1f}'


def describe(result, top):
    """The ranked list as plain text."""
    lines = [f"Seed: {', '.join(f'{t:.2f}' for t in result['seed'][0])} s"
             + (f" (+{len(result['seed']) - 1} more statement)" if len(result['seed']) > 1 else '')
             + f"; its hits are {result['seed_length']} ({', '.join(f'{x:.2f}' for x in result['seed_lengths'])} s).",
             f"Pitch matcher: view {result['pitch']['view']} (best matches at the seed's place in the bar: "
             f"{result['pitch']['phase_share']:.0%}); cutoff {result['pitch']['cutoff']:.2f} of the seed's level.",
             f"Timbre matcher: cutoff {result['timbre']['cutoff']:.2f} of the seed's level.",
             'Strength: 0 = at a matcher\'s cutoff, 1 = at the seed\'s own level or above it (capped at 1); '
             'higher is more like the seed.',
             '', 'rank  time     at          strength  by      pitch  timbre  place  length  hits (s)']
    for i, r in enumerate(result['candidates'], 1):
        at = f"bar {r['bar']} b{r['beat']:g}" if 'bar' in r else ''
        mark = '  ' if i <= top else ' -'
        lines.append(f"{i:3}{mark} {_clock(r['notes'][0]):>6}  {at:<11} {r['strength']:8.2f}  {r['by']:<6} "
                     f"{r['scores']['pitch']:5.2f}  {r['scores']['timbre']:6.2f}  "
                     f"{'on ' if r['on_phase'] else 'off'}    {r['length']:<6}  "
                     + ', '.join(f'{x:.2f}' for x in r['notes']))
    held = max(0, len(result['candidates']) - top)
    lines += ['', f"{len(result['candidates'])} candidates above a cutoff; the click clip holds the top "
              f"{min(top, len(result['candidates']))}" + (f" and holds back {held} (marked -)." if held else '.'),
              'strength: 0 at the cutoff (the 99th percentile of the score at random instants of this song), 1 at '
              "the seed's own level or above it (capped at 1). place: on or off the seed's place in the bar. length: the hits held "
              '(over 0.35 s) or short.',
              'These are candidates for the ear, not findings. Ask the person which clicks fall on the sound.']
    return '\n'.join(lines)


def write_outputs(result, audio, out, top=8, wav=False, only=None, windows=()):
    """out.txt (the ranked list), out.json, out.csv (motif-table columns) and the click clip of the top few."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    text = describe(result, top)
    Path(str(out) + '.txt').write_text(text + '\n', encoding='utf-8')
    Path(str(out) + '.json').write_text(json.dumps(result, indent=1), encoding='utf-8')
    import csv
    with open(str(out) + '.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['motif', 'bar', 'beat', 'time_s', 'step_of_figure', 'confidence', 'source', 'status', 'answer',
                    'note'])
        for t in result['seed'][0]:
            w.writerow(['seed', '', '', f'{t:.3f}', '', 'sure', 'by ear', 'confirmed', '', 'the seed'])
        for i, r in enumerate(result['candidates'][:top], 1):
            for j, t in enumerate(r['notes'], 1):
                w.writerow([f'L{i}', r.get('bar', ''), r.get('beat', ''), f'{t:.3f}', j, f"{r['strength']:.2f}",
                            f"hear like ({r['by']})", 'predicted', '', f"rank {i}"])
    if audio:
        start = _click_clip(result, audio, Path(str(out) + ('.wav' if wav else '.m4a')), top, wav, only, windows)
        if isinstance(start, list):
            text += ('\n\nThe click clip holds only the stretches below (a high click on each seed hit, a lower one '
                     'on each hit of the chosen candidates):\n' + '\n'.join(start))
        else:
            text += (f"\n\nThe click clip starts at {_clock(start)} of the recording: a high click on each seed hit, "
                     'a lower click on each hit of the top candidates. Add its start to a time in the clip.')
        Path(str(out) + '.txt').write_text(text + '\n', encoding='utf-8')
    return text


def _click_clip(result, audio, path, top, wav, only=None, windows=()):
    """The recording from just before the seed to just after the last kept candidate, with a high click on each
    seed hit and a lower click on each hit of the top candidates."""
    import sys
    tools = Path(__file__).resolve().parents[2] / 'tools'
    sys.path.insert(0, str(tools))
    import ear_clip
    song = ear_clip._decode(audio)
    clicks = [(t, 2400, 1.0) for t in result['seed'][0]]
    ranked = list(enumerate(result['candidates'], 1))
    chosen = [(i, r) for i, r in ranked if i in only] if only else ranked[:top]
    if only and max(only) > len(ranked):
        raise ValueError(f'--only {max(only)}: the list has {len(ranked)} candidates')
    for _, r in chosen:
        clicks += [(t, 1500, 0.8) for t in r['notes']]
    if only or windows:
        # A short sparse clip: the chosen rows (by rank) and/or chosen stretches of the recording.
        spans = ear_clip.check_windows(windows, len(song) / ear_clip.SR) or [
            (max(0.0, min(r['notes']) - 3), max(r['notes']) + 3) for _, r in chosen]
        audio_out, where = ear_clip.sparse_clip(song, ear_clip.SR, spans, clicks)
        ear_clip._write(path, audio_out, wav)
        return ear_clip.window_lines(where)
    times = [t for t, _, _ in clicks]
    start, end = max(0.0, min(times) - 4), max(times) + 4
    part = ear_clip.slice_audio(song, ear_clip.SR, start, end)
    ear_clip._write(path, ear_clip.mix_clicks(part, ear_clip.SR, [(t - start, f, g) for t, f, g in clicks]), wav)
    return start
