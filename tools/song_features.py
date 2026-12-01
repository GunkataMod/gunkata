"""The music of one recording, bar by bar on a level's beat grid: what tools/pattern_advisor.py reads.

    VENV/bin/python tools/song_features.py SONG.wav --stems local-scenes/separated/htdemucs/SONG \
        --bpm 128 --offset 0.023 [--downbeat 0] [--drift 40:-0.003,56:-0.013] -o local-scenes/SONG.features.json
    VENV/bin/python tools/song_features.py SONG.wav --stems DIR --track KEY -o OUT.json   # grid of a registered level

The stems are demucs's htdemucs output for the same file (drums, bass, other, vocals; see CLAUDE.md step 2).
The grid is the level's: its BPM, offset, drift and downbeat (`--track` reads them from the level's code).
Every field of the output is described in docs/patterns.md ("The features file"). The output derives from the
recording, so keep it in local-scenes/.

It needs its own Python (3.12) with librosa, essentia and basic-pitch; the builder's python3 does not have them:

    python3.12 -m venv ~/.gunkata/study-venv
    ~/.gunkata/study-venv/bin/pip install librosa soundfile scipy numpy essentia scikit-learn onnxruntime mir_eval pretty_midi resampy
    ~/.gunkata/study-venv/bin/pip install --no-deps basic-pitch

The analysis (onsets on the separated stems, loudness, notes, chords, risers, rolls, structure) was written for
the study of the built-in charts and is used unchanged here, so a new song is measured the way they were.
"""
import argparse, json, math, os, sys, time, traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault('OMP_NUM_THREADS', '1')
import numpy as np
import scipy.ndimage as ndi
import scipy.signal as sig
import scipy.stats as st
import librosa

SR = 22050
HOP = 128                       # drum/onset analysis hop: 5.8 ms
# detector latency, measured on synthetic kicks/snares/hats at known times (tools/calibrate_onsets.py):
# the band-flux detector (n_fft 1024, centred frames) fires 16.9 ms early; librosa's onset_strength 9.4 ms late
LAT_BAND = 0.0169
LAT_GENERIC = -0.0094
LHOP = 512                      # loudness/spectral hop: 23 ms
STEMS = ('drums', 'bass', 'other', 'vocals')
NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
r3 = lambda x: None if x is None or (isinstance(x, float) and not math.isfinite(x)) else round(float(x), 3)
r2 = lambda x: None if x is None or (isinstance(x, float) and not math.isfinite(x)) else round(float(x), 2)


def db(x, ref=1.0, floor=1e-6):
    return 20 * np.log10(np.maximum(x, floor) / ref)


def load(path, sr=SR):
    y, _ = librosa.load(str(path), sr=sr, mono=True)
    return y.astype(np.float32)


def stem_path(d, s):
    for ext in ('.flac', '.wav', '.ogg'):
        p = Path(d) / f'{s}{ext}'
        if p.exists():
            return p
    raise FileNotFoundError(f'{d}/{s}')


# ------------------------------------------------------------------ grid
class Grid:
    def __init__(self, g, duration):
        self.beats = np.asarray(g['beats'], float)
        self.bpm_at = np.asarray(g['beatsPerMeasure'], int)
        self.bar_starts = list(g['barStarts'])
        self.sections = g.get('sections', [])
        self.duration = duration
        b = self.beats
        # sixteenth steps: four per beat, linearly between beat times (the last beat uses the previous beat length)
        nxt = np.append(b[1:], b[-1] + (b[-1] - b[-2]))
        self.steps = (b[:, None] + (nxt - b)[:, None] * np.arange(4)[None, :] / 4).ravel()
        self.step_beat = np.repeat(np.arange(len(b)), 4)
        self.beat_len = nxt - b
        # bars
        bars = []
        for i, s in enumerate(self.bar_starts):
            e = self.bar_starts[i + 1] if i + 1 < len(self.bar_starts) else len(b)
            bars.append((s, e))
        self.bars = bars
        self.bar_of_beat = np.zeros(len(b), int)
        for i, (s, e) in enumerate(bars):
            self.bar_of_beat[s:e] = i
        self.beat_in_bar = np.array([bi - bars[self.bar_of_beat[bi]][0] for bi in range(len(b))])

    def step_window(self, i):
        return min(0.045, self.beat_len[self.step_beat[i]] / 4 * 0.45)


# ------------------------------------------------------------------ onsets
def band_flux(S, freqs, lo, hi, maxf=3):
    idx = (freqs >= lo) & (freqs < hi)
    L = np.log1p(100 * S[idx])
    ref = ndi.maximum_filter1d(L, maxf, axis=0) if maxf > 1 else L        # superflux-style vibrato suppression
    fl = np.maximum(0, L[:, 1:] - ref[:, :-1]).sum(0)
    return np.concatenate([[0], fl])


def pick(env, hop, sr, min_gap=0.035, rel=0.04):
    """Onset times and strengths from an envelope: local maxima above an adaptive threshold."""
    if not np.any(env > 0):
        return np.zeros(0), np.zeros(0)
    fps = sr / hop
    w = max(1, int(0.02 * fps))
    mx = ndi.maximum_filter1d(env, 2 * w + 1)
    avg = ndi.uniform_filter1d(env, int(0.25 * fps) | 1)
    norm = np.percentile(env[env > 0], 99.5) if np.any(env > 0) else 1
    cand = np.where((env == mx) & (env > avg * 1.3 + rel * norm))[0]
    keep, last = [], -1e9
    for c in cand:
        if c - last >= min_gap * fps:
            keep.append(c); last = c
        elif env[c] > env[keep[-1]]:
            keep[-1] = c; last = c
    keep = np.array(keep, int)
    t = keep * hop / sr
    s = env[keep] / (norm + 1e-12)
    return t, np.clip(s, 0, 2)


def drums_onsets(y):
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=HOP))
    f = librosa.fft_frequencies(sr=SR, n_fft=1024)
    out = {}
    kick = band_flux(S, f, 25, 130, 1)
    snare_lo = band_flux(S, f, 150, 400)
    snare_hi = band_flux(S, f, 1000, 5000)
    hats = band_flux(S, f, 7000, 11025)
    raw = {'kick': pick(kick, HOP, SR, 0.06),
           'snare': pick(0.3 * snare_lo / (snare_lo.max() + 1e-9) + snare_hi / (snare_hi.max() + 1e-9), HOP, SR, 0.05),
           'hats': pick(hats, HOP, SR, 0.03)}
    out['drums_all'] = pick(band_flux(S, f, 25, 11025), HOP, SR, 0.03)
    # Each band detector also fires on other drums' transients (an electronic kick's click reaches 1-11 kHz).
    # Keep a detection only if its band's energy behaves like that drum just after the onset:
    #   kick : 25-130 Hz rises 6 dB+ over the 50 ms before and reaches within 25 dB of the band's loud level
    #   snare: 1-5 kHz stays up 15-60 ms after the onset (a click decays 12 dB+ within 20 ms), rises 6 dB+
    #   hats : 7-11 kHz rises 5 dB+, is not a 20 ms click, and is not just the top of a snare/clap
    fps = SR / HOP
    def band_db(lo, hi):
        e = db(np.sqrt((S[(f >= lo) & (f < hi)] ** 2).sum(0)), 1, 1e-7)
        return e - np.percentile(e, 99)
    E = {'low': band_db(25, 130), 'mid': band_db(1000, 5000), 'high': band_db(7000, 11025)}
    def w(k, i, a, b):
        i0 = max(0, i + int(a * fps)); i1 = max(i0 + 1, i + int(b * fps))
        seg = E[k][i0:i1]
        return float(seg.mean()) if len(seg) else -99.0
    tags = {}
    for k, (ts, ss) in raw.items():
        keep = []
        for j, t in enumerate(ts):
            i = int(round(t * fps))
            pre = {b: w(b, i, -0.06, -0.01) for b in E}
            if k == 'kick':
                ok = w('low', i, 0.0, 0.06) - pre['low'] >= 6 and w('low', i, 0.0, 0.06) > -25
            elif k == 'snare':
                sus = w('mid', i, 0.015, 0.06)
                click = w('mid', i, 0.0, 0.01) - w('mid', i, 0.02, 0.05)
                ok = sus - pre['mid'] >= 6 and sus > -22 and click < 12
            else:
                sus = w('high', i, 0.005, 0.04)
                click = w('high', i, 0.0, 0.01) - w('high', i, 0.02, 0.04)
                midsus = w('mid', i, 0.015, 0.06)
                ok = sus - pre['high'] >= 5 and sus > -25 and click < 15 and not (midsus > sus + 3 and midsus > -15)
            keep.append(ok)
        keep = np.array(keep, bool)
        out[k] = (ts[keep], ss[keep])
        tags[k] = dict(detected=int(len(ts)), kept=int(keep.sum()))
    out = {k: (t + LAT_BAND, s) for k, (t, s) in out.items()}
    out['_tags'] = tags
    # crash/cymbal: a high-band onset whose energy stays up for 300 ms or more
    hi = S[(f >= 5000)].sum(0)
    hi_db = db(hi, hi.max())
    fps = SR / HOP
    cr_t, cr_s, cr_decay = [], [], []
    for t, s in zip(raw['hats'][0] + LAT_BAND, raw['hats'][1]):
        i = max(0, int((t - LAT_BAND) * fps))
        a = hi_db[i:i + int(0.6 * fps)]
        if len(a) < 5:
            continue
        peak = a[:int(0.03 * fps) + 1].max()
        # time for the high band to fall 12 dB below its peak
        below = np.where(a < peak - 12)[0]
        dec = (below[0] if len(below) else len(a)) / fps
        if dec >= 0.3 and peak > -30 and s > 0.25:
            cr_t.append(t); cr_s.append(s); cr_decay.append(dec)
    out['crash'] = (np.array(cr_t), np.array(cr_s))     # (hat times already corrected)
    out['_crash_decay'] = np.array(cr_decay)
    # snare/hat/kick spectral balance per drum onset (for kick/snare/both tagging)
    return out, S, f


def generic_onsets(y, min_gap=0.05):
    env = librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP, lag=1, max_size=3)
    t, s = pick(env, HOP, SR, min_gap)
    return (t + LAT_GENERIC, s), env


# ------------------------------------------------------------------ pitch
def notes_from_f0(times, f0, voiced, min_dur=0.07, split=0.7):
    """Segment an f0 contour (Hz, NaN when unvoiced) into notes: [start, end, midi (median), mean voicing]."""
    midi = librosa.hz_to_midi(np.where(voiced & np.isfinite(f0) & (f0 > 0), f0, np.nan))
    notes, cur = [], []
    for i, m in enumerate(midi):
        if np.isnan(m):
            if cur:
                notes.append(cur); cur = []
            continue
        if cur and abs(m - np.median(midi[cur])) > split:
            notes.append(cur); cur = []
        cur.append(i)
    if cur:
        notes.append(cur)
    out = []
    for n in notes:
        t0, t1 = times[n[0]], times[n[-1]] + (times[1] - times[0])
        if t1 - t0 >= min_dur:
            out.append([r3(t0), r3(t1), r2(np.median(midi[n]))])
    return out


def melodic_shape(notes):
    """Per-note interval, plus runs (3+ notes moving the same way), repeated notes and leaps (> 4 semitones)."""
    ivs, runs, reps, leaps = [], [], [], []
    for a, b in zip(notes, notes[1:]):
        ivs.append(round(round(b[2]) - round(a[2])))
    i = 0
    while i < len(ivs):
        if ivs[i] == 0:
            i += 1; continue
        d = np.sign(ivs[i]); j = i
        while j + 1 < len(ivs) and np.sign(ivs[j + 1]) == d and abs(ivs[j + 1]) <= 4:
            j += 1
        if j - i + 2 >= 3:
            runs.append(dict(start=notes[i][0], end=notes[j + 1][1], notes=j - i + 2, direction='up' if d > 0 else 'down',
                             semitones=int(sum(ivs[i:j + 1]))))
        i = j + 1
    for k, v in enumerate(ivs):
        if v == 0:
            reps.append(notes[k + 1][0])
        if abs(v) > 4:
            leaps.append([notes[k + 1][0], int(v)])
    return ivs, runs, reps, leaps


def basic_pitch_notes(path):
    import logging
    logging.getLogger().setLevel(logging.ERROR)
    from basic_pitch.inference import predict
    from basic_pitch import ICASSP_2022_MODEL_PATH
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):
        _, _, ev = predict(str(path), ICASSP_2022_MODEL_PATH)
    return sorted([[r3(s), r3(e), int(p), r3(a)] for s, e, p, a, *_ in ev])


def melodia(path):
    import essentia.standard as es
    a = es.MonoLoader(filename=str(path), sampleRate=44100)()
    a = es.EqualLoudness()(a)
    f0, conf = es.PredominantPitchMelodia(frameSize=2048, hopSize=128, sampleRate=44100)(a)
    t = np.arange(len(f0)) * 128 / 44100
    return t, np.asarray(f0), np.asarray(conf)


# ------------------------------------------------------------------ harmony
def chord_templates():
    T, names = [], []
    for root in range(12):
        for q, iv in (('', (0, 4, 7)), ('m', (0, 3, 7))):
            v = np.zeros(12); v[[(root + i) % 12 for i in iv]] = 1; v[root] += 0.5
            T.append(v / np.linalg.norm(v)); names.append(NOTE_NAMES[root] + q)
    return np.array(T), names


def key_estimate(chroma_mean):
    maj = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
    mnr = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
    best = None
    for r in range(12):
        for q, prof in (('major', maj), ('minor', mnr)):
            c = np.corrcoef(chroma_mean, np.roll(prof, r))[0, 1]
            if best is None or c > best[0]:
                best = (c, NOTE_NAMES[r] + ' ' + q)
    return dict(key=best[1], correlation=r3(best[0]))


# ------------------------------------------------------------------ structure
def checkerboard_novelty(S, L):
    n = len(S); k = np.zeros((2 * L, 2 * L))
    g = sig.windows.gaussian(2 * L, L / 2)
    G = np.outer(g, g)
    k[:L, :L] = 1; k[L:, L:] = 1; k[:L, L:] = -1; k[L:, :L] = -1
    k *= G
    pad = np.pad(S, L, mode='constant')
    nov = np.array([np.sum(pad[i:i + 2 * L, i:i + 2 * L] * k) for i in range(n)])
    nov = np.maximum(nov, 0)
    return nov / (nov.max() + 1e-12)


def segment_labels(X, bounds, thresh=0.25):
    """Label segments (bar ranges) by agglomerative clustering of their mean feature vectors (cosine)."""
    from scipy.cluster.hierarchy import fcluster, linkage
    means = np.array([X[a:b].mean(0) for a, b in zip(bounds[:-1], bounds[1:])])
    if len(means) < 2:
        return ['A'] * len(means)
    Z = linkage(means, method='average', metric='cosine')
    cl = fcluster(Z, t=thresh, criterion='distance')
    order, labels = {}, []
    for c in cl:
        if c not in order:
            order[c] = chr(ord('A') + len(order)) if len(order) < 26 else f'S{len(order)}'
        labels.append(order[c])
    return labels


# ------------------------------------------------------------------ main analysis
def analyse(name, stems_dir, mix_path, grid_json, out_path):
    t_start = time.time()
    errors = {}
    g = json.loads(Path(grid_json).read_text())
    mix = load(mix_path)
    dur = len(mix) / SR
    G = Grid(g, dur)
    nb, ns = len(G.beats), len(G.steps)
    stem_y = {s: load(stem_path(stems_dir, s)) for s in STEMS}
    n = min(len(mix), *(len(v) for v in stem_y.values()))
    mix = mix[:n]
    for s in STEMS:
        stem_y[s] = stem_y[s][:n]

    # ---- loudness frames
    def rms(y):
        return librosa.feature.rms(y=y, frame_length=2048, hop_length=LHOP, center=True)[0]
    R = {'mix': rms(mix), **{s: rms(stem_y[s]) for s in STEMS}}
    ft = librosa.frames_to_time(np.arange(len(R['mix'])), sr=SR, hop_length=LHOP)
    loud_ref = float(np.percentile(R['mix'], 95)) or 1.0

    def seg_db(key, t0, t1, ref=loud_ref):
        i0, i1 = np.searchsorted(ft, [t0, t1])
        a = R[key][i0:max(i0 + 1, i1)]
        return float(db(np.sqrt(np.mean(a ** 2)), ref, ref * 1e-4)) if len(a) else -80.0

    # ---- onsets
    ons = {}
    try:
        dr, Sd, fd = drums_onsets(stem_y['drums'])
        crash_decay = dr.pop('_crash_decay'); drum_tags = dr.pop('_tags')
        ons.update(dr)
    except Exception as e:
        errors['drums'] = repr(e); crash_decay = np.zeros(0); drum_tags = None
    envs = {}
    for s in ('bass', 'other', 'vocals'):
        try:
            (t, sv), env = generic_onsets(stem_y[s], 0.06 if s == 'bass' else 0.05)
            # an onset only counts if the stem is audible there (avoid bleed): stem level within 30 dB of mix
            keep = np.array([seg_db(s, x - 0.02, x + 0.08) > -40 for x in t], bool) if len(t) else np.zeros(0, bool)
            ons[s] = (t[keep], sv[keep]); envs[s] = env
        except Exception as e:
            errors[s] = repr(e)
    try:
        (t, sv), env = generic_onsets(mix, 0.04); ons['mix'] = (t, sv)
    except Exception as e:
        errors['mix'] = repr(e)

    def strength_at(kind, tq, w):
        if kind not in ons or not len(ons[kind][0]):
            return 0.0
        ts, ss = ons[kind]
        lo, hi = np.searchsorted(ts, [tq - w, tq + w])
        return float(ss[lo:hi].max()) if hi > lo else 0.0

    kinds = [k for k in ('kick', 'snare', 'hats', 'crash', 'drums_all', 'bass', 'other', 'vocals', 'mix') if k in ons]
    steps = {k: [r2(strength_at(k, tq, G.step_window(i))) for i, tq in enumerate(G.steps)] for k in kinds}

    # ---- alignment: strong kicks against the chart grid (nearest half beat)
    align = None
    if 'kick' in ons and len(ons['kick'][0]):
        kt, ks = ons['kick']
        strong = kt[ks >= np.percentile(ks, 50)]
        devs, where = [], []
        for x in strong:
            bi = np.searchsorted(G.beats, x) - 1
            if bi < 0 or bi >= nb:
                continue
            frac = (x - G.beats[bi]) / G.beat_len[bi]
            half = frac * 2 % 1
            d = (half - 1 if half > 0.5 else half) * G.beat_len[bi] / 2
            devs.append(d * 1000); where.append(x)
        if devs:
            devs = np.array(devs); where = np.array(where)
            q = [np.median(devs[(where >= dur * i / 4) & (where < dur * (i + 1) / 4)]) if np.any((where >= dur * i / 4) & (where < dur * (i + 1) / 4)) else None for i in range(4)]
            align = dict(kick_lands_ms=r2(np.median(devs)), middle_half_ms=r2(np.percentile(devs, 75) - np.percentile(devs, 25)),
                         per_quarter_ms=[r2(x) for x in q], strong_kicks=int(len(devs)),
                         note='median distance of strong kick onsets (top half by strength) from the nearest half beat of the grid; positive = late. Onset detector latency is about +3 to +6 ms (hop 5.8 ms).')

    # ---- spectral features (mix and other) per frame
    Sm = np.abs(librosa.stft(mix, n_fft=2048, hop_length=LHOP))
    fm = librosa.fft_frequencies(sr=SR, n_fft=2048)
    cen = librosa.feature.spectral_centroid(S=Sm, sr=SR)[0]
    roll = librosa.feature.spectral_rolloff(S=Sm, sr=SR, roll_percent=0.85)[0]
    flat = librosa.feature.spectral_flatness(S=Sm)[0]
    bright = Sm[fm >= 3000].sum(0) / (Sm.sum(0) + 1e-9)
    hf_noise = db(np.sqrt((Sm[fm >= 4000] ** 2).sum(0)), loud_ref * 50)
    flux = np.concatenate([[0], np.maximum(0, np.diff(np.log1p(100 * Sm), axis=1)).sum(0)])
    So = np.abs(librosa.stft(stem_y['other'], n_fft=2048, hop_length=LHOP))
    cen_other = librosa.feature.spectral_centroid(S=So, sr=SR)[0]

    # ---- harmony: chroma of the harmonic stems
    harm = stem_y['other'] + stem_y['bass'] + 0.5 * stem_y['vocals']
    try:
        chroma = librosa.feature.chroma_cqt(y=harm, sr=SR, hop_length=LHOP)
    except Exception as e:
        errors['chroma'] = repr(e); chroma = np.zeros((12, len(ft)))
    mfcc = librosa.feature.mfcc(S=librosa.power_to_db(librosa.feature.melspectrogram(S=Sm ** 2, sr=SR)), n_mfcc=13)

    def frames(t0, t1):
        i0, i1 = np.searchsorted(ft, [t0, t1])
        return slice(i0, max(i0 + 1, i1))

    # ---- pitch: bass (pYIN), lead (Melodia on 'other'), vocals (pYIN), polyphonic notes (basic-pitch)
    pitch = {}
    # (bass: pYIN's voicing collapses on sub-bass, so the bass line is basic-pitch's notes reduced to one voice, below)
    try:
        tt, f0, conf = melodia(stem_path(stems_dir, 'other'))
        pitch['lead'] = notes_from_f0(tt, f0, f0 > 0, min_dur=0.06)
    except Exception as e:
        errors['lead_pitch'] = repr(e)
    voc_voiced = None
    try:
        f0, vf, vp = librosa.pyin(stem_y['vocals'], fmin=70, fmax=1000, sr=SR, frame_length=2048, hop_length=256)
        tt = librosa.times_like(f0, sr=SR, hop_length=256)
        vfr = vf & (vp > 0.5)
        # voicing only counts where the vocal stem is audible
        vr = librosa.feature.rms(y=stem_y['vocals'], frame_length=2048, hop_length=256)[0][:len(vfr)]
        vfr = vfr & (db(vr, loud_ref) > -35)
        pitch['vocals'] = notes_from_f0(tt, f0, vfr)
        voc_voiced = (tt, vfr)
    except Exception as e:
        errors['vocal_pitch'] = repr(e)
    poly = {}
    for s in ('other', 'bass', 'vocals'):
        try:
            poly[s] = basic_pitch_notes(stem_path(stems_dir, s))
        except Exception as e:
            errors[f'basic_pitch_{s}'] = repr(e)
    # drop notes where their stem is barely audible (separation bleed, room rumble): stem level over the note > -40 dB
    stem_of = {'bass': 'bass', 'lead': 'other', 'vocals': 'vocals', 'other': 'other'}
    for k in list(poly):
        poly[k] = [n for n in poly[k] if seg_db(stem_of[k], n[0], max(n[1], n[0] + 0.03)) > -40]
    for k in list(pitch):
        pitch[k] = [n for n in pitch[k] if seg_db(stem_of[k], n[0], max(n[1], n[0] + 0.03)) > -40]
    if 'bass' in poly:
        mono = []
        for n in sorted(poly['bass']):
            if mono and n[0] < mono[-1][1] - 0.02:
                if n[3] > mono[-1][3]:
                    mono[-1][1] = n[0]
                    if mono[-1][1] - mono[-1][0] < 0.05:
                        mono.pop()
                    mono.append(list(n))
                continue
            mono.append(list(n))
        pitch['bass'] = [[a, b, float(p)] for a, b, p, amp in mono if b - a >= 0.05]
    shapes = {}
    for k, nl in pitch.items():
        ivs, runs, reps, leaps = melodic_shape(nl)
        shapes[k] = dict(intervals=ivs, runs=runs, repeatedNoteStarts=reps, leaps=leaps)

    # ---- per beat
    tpl, cnames = chord_templates()
    beats = dict(time=[], loud_db={k: [] for k in ('mix', *STEMS)}, vocal_presence=[], centroid=[], centroid_other=[],
                 brightness=[], flatness=[], flux=[], hf_noise_db=[], chord=[], chord_conf=[], chroma_change=[], onsets={})
    prev_chroma = None; bchroma = []
    for bi in range(nb):
        t0 = G.beats[bi]; t1 = t0 + G.beat_len[bi]
        beats['time'].append(r3(t0))
        for k in ('mix', *STEMS):
            beats['loud_db'][k].append(r2(seg_db(k, t0, t1)))
        fs = frames(t0, t1)
        if voc_voiced is not None:
            vt, vv = voc_voiced
            i0, i1 = np.searchsorted(vt, [t0, t1])
            beats['vocal_presence'].append(r2(vv[i0:i1].mean()) if i1 > i0 else 0.0)
        beats['centroid'].append(r2(np.mean(cen[fs]))); beats['centroid_other'].append(r2(np.mean(cen_other[fs])))
        beats['brightness'].append(r3(np.mean(bright[fs]))); beats['flatness'].append(r3(np.mean(flat[fs])))
        beats['flux'].append(r2(np.mean(flux[fs]))); beats['hf_noise_db'].append(r2(np.mean(hf_noise[fs])))
        c = chroma[:, fs].mean(1); bchroma.append(c)
        cn = c / (np.linalg.norm(c) + 1e-9)
        sc = tpl @ cn
        j = int(np.argmax(sc))
        beats['chord'].append(cnames[j]); beats['chord_conf'].append(r2(sc[j]))
        beats['chroma_change'].append(r3(1 - float(cn @ prev_chroma)) if prev_chroma is not None else None)
        prev_chroma = cn
    for k in kinds:
        a = np.array(steps[k]).reshape(-1, 4)
        beats['onsets'][k] = [r2(x) for x in a.max(1)]
    bchroma = np.array(bchroma)
    # chord changes: beat-level label changes after smoothing (a label must hold 2 beats)
    lab = beats['chord'][:]
    for i in range(1, len(lab) - 1):
        if lab[i] != lab[i - 1] and lab[i] != lab[i + 1] and lab[i - 1] == lab[i + 1]:
            lab[i] = lab[i - 1]
    beats['chord_smoothed'] = lab
    chord_changes = [[r3(G.beats[i]), i, lab[i]] for i in range(len(lab)) if i == 0 or lab[i] != lab[i - 1]]

    # ---- per bar
    nbar = len(G.bars)
    bars = []
    on_steps = {k: np.array([v if v is not None else 0 for v in steps[k]]) for k in kinds}
    for bi, (s, e) in enumerate(G.bars):
        t0 = G.beats[s]; t1 = G.beats[e] if e < nb else min(dur, G.beats[-1] + G.beat_len[-1])
        st0, st1 = s * 4, e * 4
        row = dict(bar=bi, time=r3(t0), end=r3(t1), beats=e - s, firstBeat=int(s))
        row['loud_db'] = {k: r2(seg_db(k, t0, t1)) for k in ('mix', *STEMS)}
        row['loud_dbfs'] = {k: r2(seg_db(k, t0, t1, 1.0)) for k in ('mix', *STEMS)}
        pat = {}
        for k in kinds:
            a = on_steps[k][st0:st1]
            row.setdefault('onset_count', {})[k] = int(np.sum(a >= 0.3))
            row.setdefault('onset_weight', {})[k] = r2(np.sum(a))
            pat[k] = ''.join('X' if v >= 0.6 else 'x' if v >= 0.3 else '.' for v in a)
        row['pattern'] = pat
        # syncopation: share of onset weight off the quarter-note grid, and an LHL-style score
        for k in ('drums_all', 'kick', 'snare', 'bass', 'other', 'vocals'):
            if k not in on_steps:
                continue
            a = on_steps[k][st0:st1]
            if not len(a):
                continue
            pos = np.arange(len(a)) % 4
            tot = a.sum()
            row.setdefault('offbeat_share', {})[k] = r3(a[pos != 0].sum() / tot) if tot > 0 else None
            row.setdefault('sixteenth_share', {})[k] = r3(a[pos % 2 == 1].sum() / tot) if tot > 0 else None
            # syncopation: an onset on a weak step followed by silence on the next stronger step
            w = np.array([0 if p == 0 and i % 8 == 0 else 1 if p == 0 else 2 if p == 2 else 3 for i, p in enumerate(pos)])
            sc = 0.0
            for i in range(len(a) - 1):
                if a[i] >= 0.3:
                    j = next((j for j in range(i + 1, len(a)) if w[j] < w[i]), None)
                    if j is not None and a[j] < 0.3:
                        sc += (w[i] - w[j]) * a[i]
            row.setdefault('syncopation', {})[k] = r2(sc)
        # harmony in the bar
        row['chords'] = []
        for bb in range(s, e):
            if not row['chords'] or row['chords'][-1] != lab[bb]:
                row['chords'].append(lab[bb])
        row['harmonic_change'] = r3(np.nanmean([x for x in beats['chroma_change'][s:e] if x is not None]) if any(x is not None for x in beats['chroma_change'][s:e]) else None)
        fs = frames(t0, t1)
        row['centroid'] = r2(np.mean(cen[fs])); row['brightness'] = r3(np.mean(bright[fs])); row['flux'] = r2(np.mean(flux[fs]))
        row['vocal_presence'] = r2(np.mean(beats['vocal_presence'][s:e])) if beats['vocal_presence'] else None
        # notes in the bar
        for k, nl in pitch.items():
            inb = [x for x in nl if t0 <= x[0] < t1]
            d = dict(count=len(inb))
            if inb:
                m = [x[2] for x in inb]
                d.update(lowest=min(m), highest=max(m), range=r2(max(m) - min(m)), mean=r2(np.mean(m)))
            row.setdefault('notes', {})[k] = d
        bars.append(row)

    # bar-to-bar level changes and simple musical flags (same definitions as the earlier study, now per stem)
    def kicks(row): return row['onset_count'].get('kick', 0)
    def snares(row): return row['onset_count'].get('snare', 0)
    usual = np.median([row['onset_count'].get('drums_all', 0) for row in bars if row['loud_db']['mix'] > -10] or [0])
    for i, row in enumerate(bars):
        prev = bars[i - 1] if i else None
        notes = []
        if prev:
            row['jump_db'] = {k: r2(row['loud_db'][k] - prev['loud_db'][k]) for k in row['loud_db']}
            j = row['jump_db']['mix']
            if j >= 3.5: notes.append('level_jump')
            if j >= 6: notes.append('big_jump')
            if j <= -4: notes.append('drop_out')
            if kicks(prev) >= 3 and kicks(row) <= 1: notes.append('kick_out')
            if kicks(prev) <= 1 and kicks(row) >= 3: notes.append('kick_back')
            if kicks(prev) + snares(prev) >= 3 and kicks(row) + snares(row) == 0: notes.append('drums_stop')
            for s in ('bass', 'vocals', 'other', 'drums'):
                a, b = prev['loud_db'][s], row['loud_db'][s]
                if a < -30 and b > -20: notes.append(f'{s}_enters')
                if a > -20 and b < -30: notes.append(f'{s}_leaves')
        if row['loud_db']['mix'] < -14: notes.append('quiet')
        sn = row['pattern'].get('snare', '')
        if sn and sn[len(sn) // 2:].count('X') + sn[len(sn) // 2:].count('x') >= 3 and (sn[len(sn) // 2:].count('x') + sn[len(sn) // 2:].count('X')) > (sn[:len(sn) // 2].count('x') + sn[:len(sn) // 2].count('X')):
            notes.append('fill')
        # time feel: where the snare backbeat sits, and drum density against the song's usual
        d_all = row['onset_count'].get('drums_all', 0)
        feel = None
        if row['loud_db']['mix'] > -10 and usual > 0:
            if d_all <= usual * 0.5: feel = 'half_time_density'
            elif d_all >= usual * 1.5: feel = 'double_time_density'
        if sn and len(sn) == 16:
            on2_4 = sum(sn[i] != '.' for i in (4, 12)); on3 = sn[8] != '.'; on1 = sn[0] != '.'
            if sum(c != '.' for c in sn[0::4]) == 4: feel = (feel + '+' if feel else '') + 'snare_every_beat'
            elif on3 and not on2_4: feel = (feel + '+' if feel else '') + 'snare_on_3(half_time_backbeat)'
            elif on2_4 == 2: feel = (feel + '+' if feel else '') + 'snare_on_2_4'
        row['feel'] = feel
        row['flags'] = notes

    # ---- events: silences, dead stops, impacts, risers, snare rolls
    events = []
    mix_db = db(R['mix'], loud_ref)
    sm = ndi.uniform_filter1d(mix_db, 3)
    quiet = sm < -35
    i = 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]:
                j += 1
            if (j - i) * LHOP / SR >= 0.25:
                before = float(np.median(mix_db[max(0, i - 20):i])) if i > 0 else -80
                kind = 'dead_stop' if before > -12 and (mix_db[max(0, i - 3)] - mix_db[i]) > 15 else 'silence'
                events.append(dict(kind=kind, start=r3(ft[i]), end=r3(ft[min(j, len(ft) - 1)]), level_before_db=r2(before)))
            i = j
        else:
            i += 1
    # dead stops that are not full silence: a loud bar whose level falls 18 dB within 60 ms and stays down 1 beat
    for bi in range(nb - 1):
        t0 = G.beats[bi]
        for sti in range(4):
            tq = G.steps[bi * 4 + sti]
            a, b = seg_db('mix', tq - 0.25, tq - 0.02), seg_db('mix', tq + 0.03, tq + G.beat_len[bi])
            if a > -8 and b < a - 18:
                events.append(dict(kind='cut', start=r3(tq), end=r3(tq + G.beat_len[bi]), drop_db=r2(a - b)))
    # impacts: crash onsets, and broadband hits that jump 6 dB over the previous beat
    for t, s, dcy in zip(*ons.get('crash', (np.zeros(0), np.zeros(0))), crash_decay):
        events.append(dict(kind='crash', start=r3(t), strength=r2(s), decay_s=r2(dcy)))
    if 'mix' in ons:
        for t, s in zip(*ons['mix']):
            a, b = seg_db('mix', t - 0.5, t - 0.03), seg_db('mix', t, t + 0.25)
            lowb = seg_db('drums', t, t + 0.15)
            if b - a >= 6 and b > -8 and s > 0.4:
                events.append(dict(kind='impact', start=r3(t), strength=r2(s), jump_db=r2(b - a), drums_db=r2(lowb)))
    # risers / builds over 1, 2, 4 and 8 bars ending at each bar line
    def rising(series, s, e):
        x = np.array([v for v in series[s:e] if v is not None], float)
        if len(x) < 4 or np.all(x == x[0]):
            return 0.0, 0.0
        rho = st.spearmanr(np.arange(len(x)), x).statistic
        return float(rho), float(np.mean(x[-max(1, len(x) // 4):]) - np.mean(x[:max(1, len(x) // 4)]))
    for bi in range(1, nbar + 1):
        e = G.bars[bi - 1][1]
        for L in (1, 2, 4, 8):
            if bi - L < 0:
                continue
            s = G.bars[bi - L][0]
            found = {}
            rc, dc = rising(beats['centroid'], s, e)
            if rc > 0.8 and dc > 600: found['centroid'] = (r2(rc), r2(dc))
            rn, dn = rising(beats['hf_noise_db'], s, e)
            if rn > 0.8 and dn > 6: found['noise'] = (r2(rn), r2(dn))
            ro, do = rising(beats['centroid_other'], s, e)
            if ro > 0.8 and do > 800: found['filter_sweep_up'] = (r2(ro), r2(do))
            if ro < -0.8 and do < -800: found['filter_sweep_down'] = (r2(ro), r2(do))
            rl, dl = rising(beats['loud_db']['mix'], s, e)
            if rl > 0.8 and dl > 6: found['loudness'] = (r2(rl), r2(dl))
            if found:
                events.append(dict(kind='riser' if any(k in found for k in ('centroid', 'noise', 'loudness', 'filter_sweep_up')) else 'sweep_down',
                                   start=r3(G.beats[s]), end=r3(G.beats[e] if e < nb else dur), bars=L, ends_before_bar=bi, evidence=found))
        # snare roll: 6+ snare onsets in the 2 bars before this bar line with shrinking gaps
    if 'snare' in ons and len(ons['snare'][0]):
        snt = ons['snare'][0][ons['snare'][1] >= 0.2]
        for bi in range(1, nbar):
            s = G.bars[max(0, bi - 2)][0]; e = G.bars[bi][0]
            x = snt[(snt >= G.beats[s]) & (snt < G.beats[e])]
            if len(x) >= 6:
                gaps = np.diff(x)
                rho = st.spearmanr(np.arange(len(gaps)), gaps).statistic if len(gaps) > 2 and np.ptp(gaps) > 0 else 0
                last = x[x >= G.beats[e] - (G.beats[e] - G.beats[s]) / 2]
                if (rho is not None and rho < -0.5) or (len(last) >= 6 and np.median(np.diff(last)) <= G.beat_len[s] / 4 * 1.2):
                    events.append(dict(kind='snare_roll', start=r3(x[0]), end=r3(G.beats[e]), ends_before_bar=bi, hits=int(len(x)),
                                       gap_trend=r2(rho), last_gap_s=r3(np.median(np.diff(last))) if len(last) > 1 else None))
    events.sort(key=lambda e: e['start'])

    # ---- structure: bar-level self-similarity
    Xc = np.array([bchroma[s:e].mean(0) if e > s else np.zeros(12) for s, e in G.bars])
    Xm = np.array([mfcc[:, frames(G.beats[s], G.beats[e] if e < nb else dur)].mean(1) for s, e in G.bars])
    Xl = np.array([[b['loud_db'][k] for k in ('mix', *STEMS)] for b in bars], float)
    def z(a):
        return (a - a.mean(0)) / (a.std(0) + 1e-9)
    X = np.hstack([z(Xc) * 1.0, z(Xm) * 0.7, z(Xl) * 0.7])
    Xn = X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-9)
    SSM = Xn @ Xn.T
    structure = {}
    try:
        nov = checkerboard_novelty(SSM, 4) if nbar >= 8 else np.zeros(nbar)
        pk = sig.find_peaks(nov, height=0.15, distance=2)[0]
        bounds = [0] + [int(p) for p in pk if 0 < p < nbar] + [nbar]
        bounds = sorted(set(bounds))
        labels = segment_labels(X, bounds)
        structure['segments'] = [dict(startBar=a, endBar=b, start=r3(bars[a]['time']), end=r3(bars[b - 1]['end']), label=l)
                                 for a, b, l in zip(bounds[:-1], bounds[1:], labels)]
        structure['novelty'] = [r3(v) for v in nov]
        # repeats: for each bar, the most similar EARLIER bar over a 4-bar context (diagonal of the SSM)
        rep = []
        for i in range(nbar):
            best = (None, -1)
            for j in range(i):
                L = min(4, nbar - i)
                d = np.mean([SSM[i + k, j + k] for k in range(L) if j + k < i])
                if d > best[1]:
                    best = (j, d)
            rep.append([best[0], r3(best[1])])
        structure['repeat_of'] = rep
        # phrase length: autocorrelation of novelty / bar features at lags of 2..16 bars
        lags = {}
        for L in (2, 4, 8, 16):
            if nbar > 2 * L:
                lags[L] = r3(np.mean([SSM[i, i + L] for i in range(nbar - L)]))
        structure['lag_similarity'] = lags
        bl = np.diff(bounds)
        structure['segment_length_bars'] = dict(median=r2(np.median(bl)) if len(bl) else None,
                                                counts={int(k): int(v) for k, v in zip(*np.unique(bl, return_counts=True))})
        # phrase length from where boundaries fall: the period (4/8/16) that the most boundaries are multiples of
        sc = {L: sum(1 for b in bounds[1:-1] if b % L == 0) / max(1, len(bounds) - 2) for L in (2, 4, 8, 16)}
        structure['boundary_period_share'] = {k: r2(v) for k, v in sc.items()}
    except Exception as e:
        errors['structure'] = repr(e) + traceback.format_exc()[-300:]

    # ---- call and response: per bar, how two stems' step activities alternate
    def act(k, s, e):
        if k in ('bass', 'other', 'vocals', 'drums_all'):
            a = on_steps.get(k)
            if a is None:
                return None
            return a[s * 4:e * 4]
    cr = []
    pairs = [('vocals', 'other'), ('vocals', 'drums_all'), ('bass', 'other'), ('other', 'drums_all'), ('vocals', 'bass')]
    for bi, (s, e) in enumerate(G.bars):
        row = {}
        for a, b in pairs:
            x, y = act(a, s, e), act(b, s, e)
            if x is None or y is None or len(x) < 8:
                continue
            # loudness envelopes by half beat as well
            hx = [seg_db(a.replace('drums_all', 'drums'), G.steps[i], G.steps[i] + G.beat_len[G.step_beat[i]] / 2) for i in range(s * 4, e * 4, 2)]
            hy = [seg_db(b.replace('drums_all', 'drums'), G.steps[i], G.steps[i] + G.beat_len[G.step_beat[i]] / 2) for i in range(s * 4, e * 4, 2)]
            hx, hy = np.array(hx), np.array(hy)
            if np.ptp(hx) > 1 and np.ptp(hy) > 1 and max(hx) > -30 and max(hy) > -30:
                c = float(np.corrcoef(hx, hy)[0, 1])
                row[f'{a}~{b}'] = r2(c)
        cr.append(row)

    # ---- tempo self-check of the drums: periodicity of the drum envelope against the chart beat
    tempo_check = None
    try:
        env = band_flux(np.abs(librosa.stft(stem_y['drums'], n_fft=1024, hop_length=LHOP)), librosa.fft_frequencies(sr=SR, n_fft=1024), 25, 11025)
        tg = librosa.feature.tempogram(onset_envelope=env, sr=SR, hop_length=LHOP, win_length=384)
        bpms = librosa.tempo_frequencies(tg.shape[0], sr=SR, hop_length=LHOP)
        per_bar = []
        for s, e in G.bars:
            fs = frames(G.beats[s], G.beats[e] if e < nb else dur)
            col = tg[:, fs].mean(1)
            ok = (bpms > 40) & (bpms < 400)
            per_bar.append(r2(bpms[ok][np.argmax(col[ok])]))
        tempo_check = per_bar
    except Exception as e:
        errors['tempogram'] = repr(e)

    out = dict(
        name=name, version='1', duration=r3(dur), sampleRate=SR, loudRefRMS=r3(loud_ref),
        grid=dict(beats=[r3(x) for x in G.beats], beatsPerMeasure=[int(x) for x in G.bpm_at], barStarts=G.bar_starts,
                  sections=G.sections, steps=[r3(x) for x in G.steps], stepsPerBeat=4),
        alignment=align, drumDetections=drum_tags,
        key=key_estimate(bchroma.mean(0)) if len(bchroma) else None,
        onsets={k: [[r3(t), r2(s)] for t, s in zip(*ons[k])] for k in kinds},
        steps=steps,
        beats=beats,
        bars=bars,
        chordChanges=chord_changes,
        notes=pitch, melodicShape=shapes, polyNotes=poly,
        events=events,
        structure=structure,
        callResponse=cr,
        drumTempoPerBar=tempo_check,
        errors=errors, seconds=r2(time.time() - t_start))
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(out, separators=(',', ':')))
    return name, out['seconds'], align and align['kick_lands_ms'], list(errors)


def _job(j):
    try:
        return analyse(j['name'], j['stems'], j['mix'], j['grid'], j['out'])
    except Exception as e:
        return j['name'], None, None, [repr(e), traceback.format_exc()[-800:]]


def level_grid(bpm, offset, drift, downbeat, duration):
    """A grid as the level's chart has it: beats from BPM, offset and drift; bars from the downbeat."""
    from bisect import bisect_right
    unit = 60 / bpm

    def time(b):
        shift = 0.0
        if drift:
            bs = [x for x, _ in drift]
            i = bisect_right(bs, b)
            if i == 0:
                shift = drift[0][1]
            elif i == len(drift):
                shift = drift[-1][1]
            else:
                (b0, s0), (b1, s1) = drift[i - 1], drift[i]
                shift = s0 + (s1 - s0) * (b - b0) / (b1 - b0)
        return offset + b * unit + shift
    beats = []
    b = 0
    while time(b) < duration - 1e-6:
        beats.append(round(time(b), 5))
        b += 1
    bar_starts = sorted(set([0] + list(range(int(downbeat) % 4, len(beats), 4))))
    return dict(beats=beats, beatsPerMeasure=[4] * len(beats), barStarts=bar_starts,
                sections=[dict(name='level grid', startTime=round(offset, 4), bpm=bpm, beatsPerMeasure=4,
                               drift=bool(drift), downbeat=downbeat, firstBeat=0)])


def _track_grid(key):
    """BPM, offset, drift and downbeat of a registered level, read from its chart without building the stage."""
    import subprocess
    root = Path(__file__).resolve().parents[1]
    code = ('import json,sys; sys.path.insert(0, %r); from gunkata import scenes; '
            'c = scenes.BUILDERS[%r](600.0, True)[0]; '
            'print(json.dumps([c.bpm, c.offset, list(c.drift), scenes.DOWNBEATS.get(%r, 0)]))' % (str(root), key, key))
    out = subprocess.run(['python3', '-c', code], capture_output=True, text=True, check=True).stdout
    bpm, offset, drift, downbeat = json.loads(out.strip().splitlines()[-1])
    return bpm, offset, [tuple(d) for d in drift], downbeat


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('audio', nargs='?', help='the recording (the same file the level is built from)')
    ap.add_argument('--stems', help="demucs's folder for this recording (drums, bass, other, vocals)")
    ap.add_argument('-o', '--out', help='where to write the features JSON')
    ap.add_argument('--bpm', type=float)
    ap.add_argument('--offset', type=float, default=0.0)
    ap.add_argument('--downbeat', type=int, default=0)
    ap.add_argument('--drift', default='', help='beat:seconds,... as the level has it')
    ap.add_argument('--track', help="take BPM, offset, drift and downbeat from a registered level")
    ap.add_argument('--name')
    ap.add_argument('--grid', help='a grid JSON instead of --bpm/--track (beats, beatsPerMeasure, barStarts, sections)')
    ap.add_argument('--batch', help=argparse.SUPPRESS)
    ap.add_argument('--jobs', type=int, default=6, help=argparse.SUPPRESS)
    ap.add_argument('--skip-existing', action='store_true', help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.batch:
        jobs = json.loads(Path(a.batch).read_text())
        if a.skip_existing:
            jobs = [j for j in jobs if not Path(j['out']).exists()]
        with ProcessPoolExecutor(a.jobs) as pool:
            for r in pool.map(_job, jobs):
                print(*r, flush=True)
        return
    if not (a.audio and a.stems and a.out):
        ap.error('give the audio file, --stems and -o')
    grid_path = a.grid
    if not grid_path:
        if a.track:
            bpm, offset, drift, downbeat = _track_grid(a.track)
        elif a.bpm:
            bpm, offset, downbeat = a.bpm, a.offset, a.downbeat
            drift = [tuple(float(v) for v in item.split(':')) for item in a.drift.split(',') if item]
        else:
            ap.error('give --bpm (and --offset, --downbeat, --drift) or --track')
        import tempfile
        duration = librosa.get_duration(path=str(a.audio))
        grid = level_grid(bpm, offset, drift, downbeat, duration)
        handle = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
        json.dump(grid, handle)
        handle.close()
        grid_path = handle.name
    print(*analyse(a.name or Path(a.out).stem, a.stems, a.audio, grid_path, a.out))


if __name__ == '__main__':
    main()
