#!/usr/bin/env python3
"""Hear the lines: the note starts of every layer, which layer a passage follows, and where to ask the ear.

    python3 tools/hear_lines.py local-scenes/song.wav --stems local-scenes/separated/htdemucs/song \\
        --bpm 120 --offset 0.17 --downbeat 0 -o local-scenes/song.lines.json \\
        --csv local-scenes/song.lines.csv --markdown local-scenes/song.lines.md --pictures local-scenes/lines/

What it measures (docs/hearing_lines.md has the method, the measured accuracy and the limits):

* Per layer (the mix and each stem): NOTE STARTS, found as energy that appears in pitch bands which were quiet
  just before ("new pitch"), not as loudness. A held note that swells is therefore not a note; a soft note that
  starts on a new pitch is. Each note has a strength inside its passage (0-1), a strength on the song's scale, a
  sharp or soft attack and a confidence (high, medium, low).
* Per passage (two bars with a grid, four seconds without): how much each layer carries, a PROPOSAL of the layer
  a listener follows, and the reasons to ask the person's ear (two layers compete; the notes are unclear; a loud
  held line has no attacks).
* Change points of the song (a layer enters, leaves or changes level) and builds (the top end climbing).
* Reading pictures of the passages that need the ear (or all with --all-pictures): each layer's pitch picture
  over its loudness, rise and new-pitch curves, the candidate notes as numbered lines. An assistant that can read
  images checks the candidates on them; the person gets the click clip.

Everything here is a candidate for the ear check (docs/hearing.md, section 8), never a finding.
Needs numpy, scipy, Pillow (pictures only) and ffmpeg (to read audio).
"""
import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.ndimage import maximum_filter1d, percentile_filter

SR = 22050
HOP = 128                        # 5.8 ms
BPO = 24                         # bands an octave
FMIN, FMAX = 40.0, 8000.0
DT = HOP / SR
LATENCY = 0.008                  # the half-rise point sits about 8 ms before the pinned times (fitted, see the doc)
MELODIC = ('other', 'vocals', 'guitar', 'piano')
RHYTHM = ('drums', 'bass')


# ------------------------------------------------------------------ audio in

def load(path, sr=SR):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'f32le', '-ac', '1', '-ar', str(sr), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


# ------------------------------------------------------------------ the picture of a layer

def band_centres():
    n = int(np.floor(BPO * np.log2(FMAX / FMIN)))
    return FMIN * 2.0 ** (np.arange(n) / BPO)


def logspec(y, sr=SR, hop=HOP):
    """Bands x frames magnitude on a log-frequency axis; frame i is centred on sample i * hop.
    Long windows low (186 ms under 160 Hz), short windows high (23 ms over 2.5 kHz)."""
    y = np.asarray(y, dtype=np.float32)
    fc = band_centres()
    nfr = 1 + len(y) // hop
    S = np.zeros((len(fc), nfr), dtype=np.float32)
    for lo, hi, n in ((0.0, 160.0, 4096), (160.0, 640.0, 2048), (640.0, 2500.0, 1024), (2500.0, 1e9, 512)):
        sel = np.where((fc >= lo) & (fc < hi))[0]
        if not len(sel):
            continue
        win = signal.get_window('hann', n)
        _, _, Z = signal.stft(y, fs=sr, window=win, nperseg=n, noverlap=n - hop, boundary='zeros', padded=True)
        M = np.abs(Z)[:, :nfr] * (n / win.sum())
        w = M.shape[1]
        for b in sel:
            i0 = int(np.floor(fc[b] * 2 ** (-0.5 / BPO) / (sr / n)))
            i1 = int(np.ceil(fc[b] * 2 ** (0.5 / BPO) / (sr / n)))
            if i1 - i0 <= 1:
                x = fc[b] / (sr / n)
                i = int(np.floor(x))
                a = x - i
                S[b, :w] = (1 - a) * M[i] + a * M[min(i + 1, M.shape[0] - 1)]
            else:
                S[b, :w] = np.sqrt((M[i0:i1 + 1] ** 2).mean(axis=0))
    return S


def _smooth(x, n=5):
    w = np.hanning(n + 2)[1:-1]
    return np.convolve(x, w / w.sum(), mode='same')


def _local(x, half, q):
    step = 8
    f = percentile_filter(x[::step], q, size=max(3, 2 * half // step + 1), mode='nearest')
    return np.repeat(f, step)[:len(x)]


def novelty(S, ref=None, gamma=100.0, k_ms=17.0, w_ms=120.0):
    """loud, flux (rise of energy) and newp (energy in bands that were quiet over the previous w_ms)."""
    if ref is None:
        ref = np.percentile(S, 99.9) + 1e-9
    L = np.log1p(gamma * S / ref)
    k = max(1, int(round(k_ms / 1000 / DT)))
    w = max(1, int(round(w_ms / 1000 / DT)))
    Lm = L.copy()                                   # a note that wobbles into the next band is not new
    Lm[1:] = np.maximum(Lm[1:], L[:-1])
    Lm[:-1] = np.maximum(Lm[:-1], L[1:])
    flux = np.concatenate([np.zeros(k), np.maximum(0, L[:, k:] - Lm[:, :-k]).sum(axis=0)])
    m = maximum_filter1d(Lm, size=w + 1, axis=1, mode='nearest')
    shift = k + w // 2
    past = np.empty_like(m)
    past[:, shift:] = m[:, :-shift]
    past[:, :shift] = m[:, :1]
    N = np.maximum(0, L - past)
    return dict(N=N, loud=L.sum(axis=0), flux=flux, newp=N.sum(axis=0), ref=ref,
                power=(S.astype(np.float64) ** 2).sum(axis=0))


def notes(nv, scale=None, min_gap=0.07, floor=0.06, ctx=1.5):
    """Note starts of one layer. `scale` is the song's own top level of the new-pitch curve (from the mix), so
    that `song` strengths compare across layers; without it the layer's own."""
    c = _smooth(nv['newp'], 5)
    fl = _smooth(nv['flux'], 5)
    g = np.percentile(c, 99) + 1e-9
    scale = scale or g
    med = _local(c, int(ctx / DT), 50)
    top = _local(maximum_filter1d(c, size=int(0.5 / DT) | 1, mode='nearest'), int(4.0 / DT), 90)
    gap = max(1, int(min_gap / DT))
    mx = maximum_filter1d(c, size=2 * gap + 1, mode='nearest')
    idx = np.where((c >= mx) & (c > floor * g) & (c > 1.5 * med + 0.02 * g) & (c > 0.03 * scale))[0]
    gf = np.percentile(fl, 99) + 1e-9
    out = []
    mask_t, mask_v = -1e9, 0.0
    for i in idx:
        pk = c[i]
        m = mask_v * np.exp(-(i * DT - mask_t) / 0.15)
        shadow = bool(m > 0 and pk < 1.2 * m)       # in the shadow of a stronger note just before: its echo
        if pk >= m:
            mask_t, mask_v = i * DT, pk
        pw = nv['power']
        before = pw[max(0, i - int(0.15 / DT)):max(1, i - int(0.03 / DT))].mean()
        after = pw[min(len(pw) - 1, i + int(0.03 / DT)):min(len(pw), i + int(0.15 / DT)) + 1].mean()
        if after < 0.4 * before:                    # the layer falls away here: a note's END, not a start
            continue
        thr = med[i] + 0.5 * (pk - med[i])
        j = i
        while j > 0 and c[j - 1] > thr and i - j < int(0.15 / DT):
            j -= 1
        r = i
        while r < len(c) - 1 and c[r + 1] > thr and r - i < int(0.3 / DT):
            r += 1
        col = nv['N'][:, max(0, i - 2):i + 3].sum(axis=1)
        local = float(pk / (top[i] + 0.05 * g))
        strength = local * (0.3 if shadow else 1.0)
        out.append(dict(
            time=round(j * DT + LATENCY, 3), strength=round(min(strength, 1.5), 3), song=round(float(pk / scale), 3),
            attack='sharp' if (r - j) * DT <= 0.06 else 'soft', shadow=shadow,
            flux=round(float(fl[max(0, i - 5):i + 6].max() / gf), 3),
            hz=round(float(band_centres()[int(np.argmax(col))]), 1),
            confidence='high' if strength >= 0.5 else 'medium' if strength >= 0.3 else 'low'))
    return [n for n in out if n['strength'] >= 0.12]


# ------------------------------------------------------------------ passages

def passage_edges(duration, bpm=None, offset=0.0, downbeat=0, bars=2, seconds=4.0):
    """[(start, end, label)] over the song: groups of `bars` bars on the grid, or `seconds` without one."""
    out = []
    if bpm:
        bar = 4 * 60.0 / bpm
        first = offset + downbeat * 60.0 / bpm
        if first > 0.05:
            out.append((0.0, first, 'lead-in'))
        n = 0
        while first + n * bars * bar < duration:
            a = first + n * bars * bar
            out.append((a, min(duration, a + bars * bar),
                        'bars %d-%d' % (n * bars + 1, n * bars + bars) if bars > 1 else 'bar %d' % (n + 1)))
            n += 1
    else:
        a = 0.0
        while a < duration:
            out.append((a, min(duration, a + seconds), '%.0f-%.0f s' % (a, min(duration, a + seconds))))
            a += seconds
    return out


def describe_passage(a, b, layer_notes, layer_power):
    """What each layer carries between a and b, the proposed followed layer and the reasons to ask the ear."""
    i0, i1 = int(a / DT), max(int(a / DT) + 1, int(b / DT))
    stems = [k for k in layer_notes if k != 'mix']
    tot = sum(float(layer_power[k][i0:i1].mean()) for k in stems) + 1e-12
    rows = {}
    for k in stems:
        ns = [n for n in layer_notes[k] if a <= n['time'] < b]
        clear = [n for n in ns if n['strength'] >= 0.3]
        rows[k] = dict(share=round(float(layer_power[k][i0:i1].mean()) / tot, 3),
                       notes=len(clear), high=sum(1 for n in clear if n['confidence'] == 'high'),
                       mass=round(sum(min(n['song'], 1.5) for n in clear), 2), faint=len(ns) - len(clear))
    mel = max((k for k in stems if k in MELODIC), key=lambda k: rows[k]['mass'], default=None)
    rhy = max((k for k in stems if k in RHYTHM), key=lambda k: rows[k]['mass'], default=None)
    mm = rows[mel]['mass'] if mel else 0.0
    rm = rows[rhy]['mass'] if rhy else 0.0
    ask, also = [], None
    if mel and rows[mel]['notes'] >= 2 and mm >= 0.25 * rm:
        follows = mel
        if rhy and rows[rhy]['notes'] >= 2 and rm >= 0.5 * mm:
            also = rhy                              # a second layer carries accents too: the designer's choice
    elif rhy and rows[rhy]['notes'] >= 1:
        follows = rhy
    elif mel and rows[mel]['notes'] >= 1:
        follows = mel
    else:
        follows = 'rest'
    dur = max(b - a, 1e-6)
    if follows in MELODIC:
        f = rows[follows]
        clear = [n for n in layer_notes[follows] if a <= n['time'] < b and n['strength'] >= 0.3]
        if f['notes'] >= 3 and f['high'] == 0:
            ask.append('no note of %s stands out: which are notes?' % follows)
        elif f['notes'] >= 3 and float(np.median([n['song'] for n in clear])) < 0.2:
            ask.append('the notes of %s are faint on the song\'s scale: which are notes?' % follows)
        elif (f['notes'] + f['faint']) / dur > 6.0 and f['high'] < f['notes'] / 2:
            ask.append('%s is dense and even: which of its notes matter?' % follows)
    loudest = max(stems, key=lambda k: rows[k]['share'], default=None)
    if loudest in MELODIC and rows[loudest]['share'] >= 0.4 and rows[loudest]['notes'] <= 1 and dur >= 2.0:
        under = ' (%d hits in %s under it)' % (rows[rhy]['notes'], rhy) if rhy and rows[rhy]['notes'] else ''
        ask.append('%s is loud but held, no clear attacks%s: where does the ear put its notes?' % (loudest, under))
    return dict(start=round(a, 3), end=round(b, 3), follows=follows, also=also, layers=rows, ask=ask)


# ------------------------------------------------------------------ the song's form

def change_points(layer_S, W=4.0, min_gap=3.0, step=0.25):
    """Moments where a layer enters, leaves or changes level: the median level of each layer's three registers
    over the next W seconds against the last W seconds."""
    fc = band_centres()
    n = int(round(step / DT))
    names, E = [], []
    for k, S in layer_S.items():
        T = S.shape[1] // n
        for reg, (lo, hi) in (('low', (0, 200)), ('mid', (200, 2000)), ('high', (2000, 1e9))):
            E.append((S[(fc >= lo) & (fc < hi)].astype(np.float64) ** 2).sum(axis=0)[:T * n].reshape(T, n).mean(axis=1))
            names.append((k, reg))
    T = min(len(e) for e in E)
    E = np.array([e[:T] for e in E])
    F = np.clip(10 * np.log10(E / (E.sum(axis=0).max() + 1e-12) + 1e-12), -45, 0)
    w = int(W / step)
    nov = np.zeros(T)
    for t in range(w, T - w):
        nov[t] = np.abs(np.median(F[:, t:t + w], axis=1) - np.median(F[:, t - w:t], axis=1)).mean()
    g = int(min_gap / step)
    thr = np.median(nov) + (np.percentile(nov, 90) - np.median(nov))
    out = []
    for i in np.where((nov >= maximum_filter1d(nov, size=2 * g + 1)) & (nov > thr))[0]:
        d = np.median(F[:, i:i + w], axis=1) - np.median(F[:, i - w:i], axis=1)
        j = int(np.argmax(np.abs(d)))
        out.append(dict(time=round(i * step, 2), size=round(float(nov[i]), 1),
                        what='%s %s %+.0f dB' % (names[j][0], names[j][1], d[j])))
    hi = 10 * np.log10((10 ** (F[2::3] / 10)).sum(axis=0) + 1e-9)
    builds, m = [], int(3.0 / step)
    x = np.arange(m) * step
    for t in range(0, T - m):
        if np.polyfit(x, hi[t:t + m], 1)[0] > 1.5 and np.corrcoef(x, hi[t:t + m])[0, 1] > 0.85:
            if builds and t * step - builds[-1][1] <= 1.0:
                builds[-1][1] = t * step
            else:
                builds.append([t * step, t * step])
    return out, [dict(start=round(a, 2), end=round(b + 3.0, 2)) for a, b in builds]


# ------------------------------------------------------------------ everything for one song

def analyse(layers, bpm=None, offset=0.0, downbeat=0, bars=2):
    """layers: {'mix': samples, 'other': samples, ...} at SR. Returns the report dict (and keeps the
    pictures' raw material under '_S' and '_nv' for draw())."""
    order = ['mix'] + [k for k in layers if k != 'mix']
    S = {k: logspec(layers[k]) for k in order if k in layers}
    first = S['mix'] if 'mix' in S else next(iter(S.values()))
    ref = np.percentile(first, 99.9) + 1e-9
    nv = {k: novelty(S[k], ref=ref) for k in S}
    base = nv['mix'] if 'mix' in nv else next(iter(nv.values()))
    scale = float(np.percentile(_smooth(base['newp'], 5), 99)) + 1e-9
    ln = {k: notes(nv[k], scale=scale) for k in nv}
    duration = first.shape[1] * DT
    power = {k: nv[k]['power'] for k in nv}
    passages = []
    for a, b, label in passage_edges(duration, bpm, offset, downbeat, bars):
        p = describe_passage(a, b, ln, power) if len(ln) > 1 else dict(start=round(a, 3), end=round(b, 3),
                                                                         follows='mix', also=None, layers={}, ask=[])
        p['label'] = label
        passages.append(p)
    stems = {k: v for k, v in S.items() if k != 'mix'} or S
    cps, builds = change_points(stems)
    questions = []
    for p in passages:
        for q in p['ask']:
            if questions and questions[-1]['ask'] == q and abs(questions[-1]['end'] - p['start']) < 0.01:
                questions[-1]['end'] = p['end']
            else:
                questions.append(dict(start=p['start'], end=p['end'], ask=q))
    return dict(version=1, duration=round(duration, 2), grid=dict(bpm=bpm, offset=offset, downbeat=downbeat),
                notes=ln, passages=passages, change_points=cps, builds=builds, questions=questions,
                _S=S, _nv=nv)


# ------------------------------------------------------------------ reading pictures

def draw(report, layers, t0, t1, out, marks=None, pxs=400, title=''):
    """A reading picture of [t0, t1] for the named layers. marks: times drawn as numbered orange lines
    (default: the first layer's notes of strength 0.12 or more)."""
    from PIL import Image, ImageDraw, ImageFont

    def font(sz):
        for p in ('/System/Library/Fonts/Supplemental/Arial.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
                  'C:/Windows/Fonts/arial.ttf'):
            try:
                return ImageFont.truetype(p, sz)
            except Exception:
                pass
        return ImageFont.load_default()

    S, nv = report['_S'], report['_nv']
    if marks is None:
        marks = [n['time'] for n in report['notes'][layers[0]] if t0 <= n['time'] < t1]
    W = int(round((t1 - t0) * pxs))
    LEFT, TOP, PH, CH = 64, 58, 300, 120
    per = PH + CH + 50
    im = Image.new('RGB', (LEFT + W + 12, TOP + len(layers) * per + 6), (12, 12, 16))
    dr = ImageDraw.Draw(im)
    f12, f14, f18 = font(12), font(14), font(18)
    dr.text((LEFT, 6), title or '%.2f - %.2f s' % (t0, t1), fill=(255, 255, 255), font=f18)
    fc = band_centres()
    names = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
    i0, i1 = int(t0 / DT), int(np.ceil(t1 / DT))
    y0 = TOP
    for name in layers:
        s = S[name]
        cols = np.clip(((t0 + (np.arange(W) + 0.5) / pxs) / DT).round().astype(int), 0, s.shape[1] - 1)
        ref = np.percentile(s[:, max(0, i0 - 400):i1 + 400], 99.7) + 1e-9
        D = np.clip((20 * np.log10(np.maximum(s[:, cols], 1e-9) / ref) + 50) / 50, 0, 1) ** 1.2
        img = D[np.clip(((np.arange(PH)[::-1] + 0.5) / PH * D.shape[0]).astype(int), 0, D.shape[0] - 1)]
        rgb = np.dstack([np.clip(img * 2.2 - 0.6, 0, 1), np.clip(img * 1.8 - 0.5, 0, 1),
                         np.clip(np.where(img < 0.5, img * 1.6, 1.6 - img * 1.6) + np.clip(img * 3 - 2.2, 0, 1), 0, 1)])
        im.paste(Image.fromarray((rgb * 255).astype(np.uint8)), (LEFT, y0))
        dr.text((4, y0 - 16), name, fill=(255, 255, 120), font=f14)
        for midi in range(24, 115):
            fz = 440 * 2 ** ((midi - 69) / 12)
            if fc[0] <= fz <= fc[-1] and midi % 12 in (0, 7):
                yy = y0 + PH - (BPO * np.log2(fz / fc[0]) + 0.5) / len(fc) * PH
                dr.text((28, yy - 7), '%s%d' % (names[midi % 12], midi // 12 - 1), fill=(170, 170, 170), font=f12)
        cy = y0 + PH + 6
        dr.rectangle([LEFT, cy, LEFT + W, cy + CH], fill=(0, 0, 0))
        for key, col in (('loud', (235, 235, 235)), ('flux', (255, 220, 40)), ('newp', (60, 220, 255))):
            c = _smooth(nv[name][key], 5)
            seg = c[max(0, i0):i1]
            if key == 'loud':
                lo, hi = np.percentile(seg, 2), seg.max()
            else:                       # scaled to the third-highest peak, so one big entry does not flatten the rest
                pk = np.sort(seg[1:-1][(seg[1:-1] >= seg[:-2]) & (seg[1:-1] >= seg[2:])])[::-1]
                lo, hi = 0.0, (pk[min(2, len(pk) - 1)] * 1.15 if len(pk) else seg.max())
            v = np.clip((c[cols] - lo) / (hi - lo + 1e-9), 0, 1) ** (1.0 if key == 'loud' else 0.75)
            dr.line([(LEFT + i, cy + CH - 2 - v[i] * (CH - 5)) for i in range(W)], fill=col, width=2)
        for i, (txt, col) in enumerate((('loud', (235, 235, 235)), ('rise', (255, 220, 40)), ('new', (60, 220, 255)),
                                        ('pitch', (60, 220, 255)))):
            dr.text((2, cy + 2 + 15 * i), txt, fill=col, font=f12)
        yb = cy + CH
        t = np.ceil(t0 * 10 - 1e-6) / 10
        while t < t1 + 1e-6:
            x = LEFT + (t - t0) * pxs
            half = abs(t * 2 - round(t * 2)) < 1e-6
            dr.line([(x, y0), (x, yb)], fill=(165, 165, 165) if half else (58, 58, 66), width=1)
            dr.text((x - 12, yb + 3), '%.1f' % t, fill=(235, 235, 235) if half else (150, 150, 150),
                    font=f14 if half else f12)
            t = round(t + 0.1, 6)
        g = report.get('grid') or {}
        if g.get('bpm'):
            bl = 60.0 / g['bpm']
            first = g.get('offset', 0.0) + g.get('downbeat', 0) * bl
            n = int(np.floor((t0 - first) / bl))
            while first + n * bl < t1:
                tb = first + n * bl
                if tb >= t0:
                    x = LEFT + (tb - t0) * pxs
                    dr.line([(x, y0 - 6), (x, y0 + 8)], fill=(255, 60, 255), width=3 if n % 4 == 0 else 1)
                    dr.text((x + 3, y0 - 15), '%d.%d' % (n // 4 + 1, n % 4 + 1), fill=(255, 130, 255), font=f12)
                n += 1
        for i, m in enumerate(marks, 1):
            if t0 <= m < t1:
                x = LEFT + (m - t0) * pxs
                lab = str(i)
                wl = 8 * len(lab) + 6
                dr.line([(x, y0 + 18), (x, yb)], fill=(255, 140, 0), width=1)
                dr.rectangle([x - wl / 2, y0 + 1, x + wl / 2, y0 + 18], fill=(255, 140, 0))
                dr.text((x - wl / 2 + 3, y0 + 2), lab, fill=(0, 0, 0), font=f14)
        y0 += per
    im.save(out)
    return [round(m, 3) for m in marks if t0 <= m < t1]


# ------------------------------------------------------------------ output

def clock(t):
    return '%d:%04.1f' % (int(t // 60), t % 60)


def markdown(rep):
    out = ['# The lines of the song', '',
           'Candidates for the ear check, not findings (docs/hearing_lines.md). Strength is inside the passage '
           '(1 = its strong notes); "high" notes were right about nine times in ten against ear pins, "medium" '
           'about six in ten.', '',
           '## Ask the ear (%d)' % len(rep['questions']), '']
    out += ['- %s-%s: %s' % (clock(q['start']), clock(q['end']), q['ask']) for q in rep['questions']] or ['- nothing flagged']
    out += ['', '## Change points', '']
    out += ['- %s: %s (size %.1f)' % (clock(c['time']), c['what'], c['size']) for c in rep['change_points']]
    out += ['', '## Builds', ''] + ['- %s-%s' % (clock(b['start']), clock(b['end'])) for b in rep['builds']]
    out += ['', '## Passages', '', '| passage | time | follows | notes of that layer (time strength confidence) | ask |',
            '|---|---|---|---|---|']
    for p in rep['passages']:
        ns = [n for n in rep['notes'].get(p['follows'], []) if p['start'] <= n['time'] < p['end'] and n['strength'] >= 0.3]
        cell = ' '.join('%.2f/%.1f%s' % (n['time'], n['strength'], {'high': '!', 'medium': '', 'low': '?'}[n['confidence']])
                        for n in ns)
        out.append('| %s | %s-%s | %s | %s | %s |' % (p['label'], clock(p['start']), clock(p['end']),
                                                      p['follows'] + (' (+%s)' % p['also'] if p.get('also') else ''), cell,
                                                      '; '.join(p['ask'])))
    return '\n'.join(out) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('audio', help='the recording (the mix)')
    ap.add_argument('--stems', help='folder of stems (other.wav, drums.wav, bass.wav, vocals.wav, ...)')
    ap.add_argument('--bpm', type=float)
    ap.add_argument('--offset', type=float, default=0.0)
    ap.add_argument('--downbeat', type=int, default=0)
    ap.add_argument('--bars', type=int, default=2, help='bars a passage (default 2)')
    ap.add_argument('-o', '--out', help='JSON report')
    ap.add_argument('--csv', help='every note: layer,time,strength,song,attack,confidence,hz')
    ap.add_argument('--markdown', help='the passage table to read')
    ap.add_argument('--pictures', help='folder for the reading pictures of the passages to ask about')
    ap.add_argument('--all-pictures', action='store_true', help='a picture of every passage')
    a = ap.parse_args(argv)
    layers = {'mix': load(a.audio)}
    if a.stems:
        for p in sorted(Path(a.stems).glob('*.wav')):
            layers[p.stem] = load(p)
    else:
        print('No stems: the mix alone is read; no followed-layer proposal (docs/hearing_lines.md).', file=sys.stderr)
    rep = analyse(layers, a.bpm, a.offset, a.downbeat, a.bars)
    if a.pictures:
        d = Path(a.pictures)
        d.mkdir(parents=True, exist_ok=True)
        key = []
        for i, p in enumerate(rep['passages']):
            if not (a.all_pictures or p['ask']):
                continue
            show = [k for k in (p['follows'], 'drums', 'other', 'mix') if k in rep['_S']]
            show = list(dict.fromkeys(show))[:3]
            t0 = p['start']
            while t0 < p['end'] - 0.05:                      # at most four seconds a picture
                t1 = min(p['end'], t0 + 4.0)
                name = 'passage_%03d_%05.1f.png' % (i + 1, t0)
                marks = draw(rep, show, t0, t1, d / name,
                             title='%s  %s-%s  lines = notes of %s' % (p['label'], clock(t0), clock(t1), show[0]))
                key.append('%s  layer %s  %s' % (name, show[0], ' '.join('%d=%.3f' % (j + 1, m) for j, m in enumerate(marks))))
                t0 = t1
        (d / 'KEY.txt').write_text('\n'.join(key) + '\n')
    pub = {k: v for k, v in rep.items() if not k.startswith('_')}
    if a.out:
        Path(a.out).write_text(json.dumps(pub, indent=1))
    if a.csv:
        with open(a.csv, 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['layer', 'time', 'strength', 'song', 'attack', 'confidence', 'hz'])
            for k, ns in pub['notes'].items():
                for n in ns:
                    w.writerow([k, n['time'], n['strength'], n['song'], n['attack'], n['confidence'], n['hz']])
    if a.markdown:
        Path(a.markdown).write_text(markdown(pub))
    follow = {}
    for p in pub['passages']:
        follow[p['follows']] = follow.get(p['follows'], 0) + 1
    print('%d passages; followed layer: %s' % (len(pub['passages']), ', '.join('%s %d' % kv for kv in sorted(follow.items()))))
    print('notes: ' + ', '.join('%s %d (%d high)' % (k, len(v), sum(1 for n in v if n['confidence'] == 'high'))
                                for k, v in pub['notes'].items()))
    print('%d change points, %d builds, %d questions for the ear' % (len(pub['change_points']), len(pub['builds']),
                                                                     len(pub['questions'])))
    for q in pub['questions'][:12]:
        print('  ask %s-%s: %s' % (clock(q['start']), clock(q['end']), q['ask']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
