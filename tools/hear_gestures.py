#!/usr/bin/env python3
"""Hear a song's GESTURES: what the music is doing, not only when its notes start.

    python3 tools/hear_gestures.py local-scenes/song.wav --stems local-scenes/separated/htdemucs/song \
        --bpm 120 --offset 1.17 -o local-scenes/song.gestures2.json --markdown local-scenes/song.gestures2.md

`tools/hear_lines.py` finds note starts. This tool reads the same pitch pictures for the things a listener names
when he describes a passage: a layer cutting out and coming back, a lone hit in the gap, a silence, an impact, a
build, a stutter (a held sound chopped into pulses, a slice repeated, a hard cut and restart), a held note, a short
figure that repeats N times, a riff that changes, the lead passing to another layer, womps, laser chirps, and the top
of the song. `--offset` is the time in seconds of the first downbeat (as for `new-level`). Each detection has a
type, a span, the layer, a strength from 0 to 1 and one plain line. Every one is a CANDIDATE for the person's ear
(docs/hearing_lines.md says how often each type was right against a listener's own description).

Numpy, scipy and ffmpeg. The outputs hold times and words only, nothing of the recording.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, median_filter, uniform_filter1d

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hear_lines as H  # noqa: E402

DT = H.DT                       # 5.8 ms
MELODIC = ('other', 'vocals', 'guitar', 'piano')
TYPES = ('DROPOUT', 'RETURN', 'ENTRY', 'EXIT', 'SINGLE_HIT', 'SILENCE', 'IMPACT', 'RISER', 'STUTTER', 'HELD',
         'OSTINATO', 'BREAK', 'RIFF_CHANGE', 'HANDOVER', 'LEVEL', 'WOMP', 'CHIRP', 'CLIMAX', 'ENDING', 'PHRASES')

# every threshold in one place (chosen on one recording, tested on another: see the doc)
P = dict(
    drop_db=20.0,          # a layer is silent when this far under its own playing level
    drop_beats=1.5,        # ... for at least this many beats
    hit_beats=1.0,         # a stretch shorter than this, alone in a gap, is a single hit
    silence_db=24.0, silence_beats=1.5,
    impact_db=5.0,
    riser_s=(3.0, 6.0, 12.0), riser_r=0.88, riser_hi_db=6.0, riser_cen_oct=0.45, riser_lev_db=5.0,
    stut_ac=0.55, stut_depth_db=8.0, stut_same=0.88, stut_rare=0.08, still_beats=4.0, stut_cycles=4,
    cut_db=18.0, cut_ms=45.0,
    held_s=1.0, held_beats=2.0, held_keep_db=12.0,
    ost_sim=0.55, ost_min=3,
    change_z=2.0,
    womp_rise_db=8.0, womp_ms=(70.0, 500.0),
    chirp_bands=6, chirp_conf=0.12,
)


def _runs(mask):
    d = np.diff(np.concatenate([[0], np.asarray(mask, dtype=np.int8), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def _db(x):
    return 10.0 * np.log10(np.asarray(x, dtype=np.float64) + 1e-12)


def _coarse(x, n):
    T = (x.shape[-1] // n) * n
    return x[..., :T].reshape(x.shape[:-1] + (T // n, n)).mean(axis=-1)


def _clock(t):
    return '%d:%04.1f' % (int(t // 60), t % 60)


class Song:
    """The pitch picture of every layer, with the levels and note lists the detectors share."""

    def __init__(self, layers, bpm=None, offset=0.0):
        self.bpm = bpm
        self.audio = layers
        self.beat = 60.0 / bpm if bpm else 0.5
        self.bar = 4 * self.beat
        self.offset = offset if bpm else 0.0
        order = ['mix'] + [k for k in layers if k != 'mix']
        self.S = {k: H.logspec(layers[k]) for k in order if k in layers}
        T = min(s.shape[1] for s in self.S.values())
        self.S = {k: s[:, :T] for k, s in self.S.items()}
        self.fc = H.band_centres()
        mix = self.S['mix']
        if len(self.S) == 1:                         # no stems: the mix's own registers stand in for layers
            for name, lo, hi in (('low', 0, 150), ('mid', 150, 2500), ('high', 2500, 1e9)):
                s = mix.copy()
                s[(self.fc < lo) | (self.fc >= hi)] = 0
                self.S[name] = s
            self.pseudo = True
        else:
            self.pseudo = False
        self.ref = float(np.percentile(mix, 99.9)) + 1e-9
        self.nv = {k: H.novelty(s, ref=self.ref) for k, s in self.S.items()}
        scale = float(np.percentile(H._smooth(self.nv['mix']['newp'], 5), 99)) + 1e-9
        self.notes = {k: H.notes(self.nv[k], scale=scale) for k in self.S}
        self.T = T
        self.duration = T * DT
        self.lev = {k: _db(uniform_filter1d(self.nv[k]['power'], 5)) for k in self.S}       # fine, about 30 ms
        self.top = float(np.percentile(self.lev['mix'], 95))
        # a layer counts when its playing level is within 22 dB of the mix's
        self.play = {k: float(np.percentile(v[v > v.max() - 50], 85)) for k, v in self.lev.items()}
        self.live = [k for k in self.S if k == 'mix' or self.play[k] > self.play['mix'] - 22]

    def nbars(self):
        return int(np.ceil((self.duration - self.offset) / self.bar))

    def bar_t(self, i):
        return self.offset + i * self.bar

    def where(self, t):
        if not self.bpm:
            return _clock(t)
        b = (t - self.offset) / self.bar
        return '%s (bar %d beat %.1f)' % (_clock(t), int(np.floor(b)) + 1, (b - np.floor(b)) * 4 + 1)


# ------------------------------------------------------------------ layers in and out

def islands(sounding, dt, beat, drop_beats, hit_beats):
    """Stretches of playing and the gaps between them, from a boolean 'sounding' curve.
    Returns (stretches, gaps): stretches are (t0, t1, single_hit), gaps (t0, t1)."""
    isl = _runs(sounding)
    if not isl:
        return [], []
    gaps = [(isl[i][1], isl[i + 1][0]) for i in range(len(isl) - 1)]
    glen = np.array([(b - a) * dt for a, b in gaps]) if gaps else np.zeros(0)
    usual = float(np.median(glen)) if len(glen) else 0.0
    need = max(drop_beats * beat, 3.0 * usual if usual < beat else 0.0)
    st = [list(isl[0])]
    for (a, b), (ga, gb) in zip(isl[1:], gaps):
        if (gb - ga) * dt >= need:
            st.append([a, b])
        else:
            st[-1][1] = b
    out = [(a * dt, b * dt, (b - a) * dt < hit_beats * beat) for a, b in st]
    return out, [(out[i][1], out[i + 1][0]) for i in range(len(out) - 1)]


def layer_events(name, t_stretches, duration, beat, share=1.0):
    """DROPOUT / RETURN / ENTRY / EXIT / SINGLE_HIT from a layer's stretches."""
    ev = []
    real = [s for s in t_stretches if not s[2]]
    if not real:
        return ev
    first, last = real[0], real[-1]
    if first[0] > 2 * beat:
        ev.append(dict(type='ENTRY', start=first[0], end=first[0], layer=name, strength=share,
                       text='%s comes in for the first time' % name))
    if last[1] < duration - 4 * beat:
        ev.append(dict(type='EXIT', start=last[1], end=duration, layer=name, strength=share,
                       text='%s stops and does not come back' % name))
    for i in range(len(real) - 1):
        a, b = real[i][1], real[i + 1][0]
        hits = [s for s in t_stretches if s[2] and a <= s[0] < b]
        n = (b - a) / beat
        ev.append(dict(type='DROPOUT', start=a, end=b, layer=name, strength=min(1.0, share * (0.5 + n / 16)),
                       beats=round(n, 1), hits=[round(h[0], 2) for h in hits],
                       text='%s cuts out for %s%s' % (name, _beats(n), (
                           ', with %d lone hit%s in the gap' % (len(hits), '' if len(hits) == 1 else 's')) if hits else '')))
        for h in hits:
            ev.append(dict(type='SINGLE_HIT', start=h[0], end=h[1], layer=name, strength=share,
                           text='one lone %s hit in the gap' % name))
        ev.append(dict(type='RETURN', start=b, end=b, layer=name, strength=min(1.0, share * (0.5 + n / 16)),
                       after_beats=round(n, 1), text='%s comes back after %s out' % (name, _beats(n))))
    for h in t_stretches:
        if h[2] and (h[0] < first[0] or h[0] > last[1]):
            ev.append(dict(type='SINGLE_HIT', start=h[0], end=h[1], layer=name, strength=share * 0.6,
                           text='one lone %s hit while %s is not playing' % (name, name)))
    return ev


def _beats(n):
    if n >= 7.5:
        return '%.0f bars' % (n / 4) if abs(n / 4 - round(n / 4)) < 0.2 else '%.1f bars' % (n / 4)
    return '%.0f beat%s' % (n, '' if round(n) == 1 else 's') if abs(n - round(n)) < 0.3 else '%.1f beats' % n


def detect_layers(song):
    ev = []
    mixp = 10 ** (song.play['mix'] / 10)
    for k in song.live:
        if k == 'mix' or (song.pseudo and k != 'low'):
            continue
        lev = song.lev[k]
        st, _ = islands(lev > song.play[k] - P['drop_db'], DT, song.beat, P['drop_beats'], P['hit_beats'])
        share = float(np.clip(0.35 + 10 ** (song.play[k] / 10) / mixp, 0.3, 1.0))
        name = 'the low end' if k == 'low' else k
        got = layer_events(name, st, song.duration, song.beat, share)
        if k not in ('drums', 'bass', 'low'):               # a melodic stem rests between phrases: only long absences
            got = [e for e in got if e['type'] in ('ENTRY', 'EXIT') or e.get('beats', e.get('after_beats', 0)) >= 8]
        ev += got
    return ev


def detect_silence(song):
    lev = song.lev['mix']
    quiet = maximum_filter1d(lev, size=int(0.1 / DT) | 1) < song.play['mix'] - P['silence_db']
    ev = []
    for a, b in _runs(quiet):
        if (b - a) * DT >= P['silence_beats'] * song.beat and a * DT > 0.5 and b * DT < song.duration - 0.5:
            depth = song.play['mix'] - float(np.median(lev[a:b]))
            ev.append(dict(type='SILENCE', kind='silent', start=a * DT, end=b * DT, layer='mix', strength=min(1.0, depth / 40),
                           text='near silence for %.1f s (%.0f dB under the song)' % ((b - a) * DT, depth)))
    # stillness: nothing new starts anywhere for four beats or more (a tail ringing out, a held chord)
    ts = sorted(x['time'] for k in song.live for x in song.notes[k] if x['strength'] >= 0.3 and x['song'] >= 0.15)
    ts = [0.0] + ts + [song.duration]
    for a, b in zip(ts[:-1], ts[1:]):
        if b - a >= P['still_beats'] * song.beat and a > 0 and b < song.duration - 0.5:
            if not any(e['start'] < b and e['end'] > a for e in ev):
                i0, i1 = int((a + 0.3) / DT), int(b / DT)
                fall = float(np.median(lev[i0:i0 + 40]) - np.median(lev[i1 - 40:i1]))
                ev.append(dict(type='SILENCE', kind='still', start=a + 0.3, end=b, layer='mix',
                               strength=float(min(1.0, (b - a) / (8 * song.beat))),
                               text='nothing new starts for %.1f s: the last sound %s' % (
                                   b - a, 'rings out and dies away (%.0f dB down)' % fall if fall > 8 else 'is held')))
    return ev


def detect_impacts(song):
    """A step up of the whole mix: the next beat against the two beats before, with a low-end hit on it."""
    n = max(1, int(round(song.beat / DT)))
    p = song.nv['mix']['power']
    c = np.concatenate([[0], np.cumsum(p)])
    idx = np.arange(2 * n, len(p) - n, 4)
    after = _db((c[idx + n] - c[idx]) / n)
    before = _db((c[idx] - c[idx - 2 * n]) / (2 * n))
    d = after - before
    ev = []
    g = max(1, int(2 * song.beat / DT / 4))
    mx = maximum_filter1d(d, size=2 * g + 1)
    for j in np.where((d >= mx) & (d >= P['impact_db']) & (after > song.top - 10))[0]:
        t = idx[j] * DT
        # snap to the strongest note start of the mix nearby
        near = [x for x in song.notes['mix'] if abs(x['time'] - t) < 0.6 * song.beat]
        if near:
            t = max(near, key=lambda x: x['song'])['time']
        ev.append(dict(type='IMPACT', start=t, end=t, layer='mix', strength=float(min(1.0, d[j] / 15)),
                       jump_db=round(float(d[j]), 1), text='the whole mix hits, +%.0f dB on the two beats before' % d[j]))
    return ev


# ------------------------------------------------------------------ builds

def _trend(x, t, win, step):
    """(start index, slope per second, r, total change) of a straight-line fit in sliding windows."""
    n = int(win / step)
    out = []
    xs = np.arange(n) * step
    xc = xs - xs.mean()
    den = (xc ** 2).sum()
    for i in range(0, len(x) - n, max(1, int(0.5 / step))):
        y = x[i:i + n]
        yc = y - y.mean()
        sl = (xc * yc).sum() / den
        r = (xc * yc).sum() / (np.sqrt(den * (yc ** 2).sum()) + 1e-12)
        out.append((i, sl, r, sl * win))
    return out


def detect_risers(song, edges=()):
    """Brightness, top end, level or note rate climbing steadily: a build."""
    step = song.beat / 2
    n = max(1, int(round(step / DT)))
    fc = song.fc
    ev = []
    cand = []
    names = ['mix'] + [k for k in song.live if k in MELODIC or k == 'drums']
    for k in names:
        S2 = _coarse(song.S[k].astype(np.float64) ** 2, n)
        tot = S2.sum(axis=0) + 1e-12
        lev = np.maximum(_db(tot), song.play[k] - 30)
        on = lev > song.play[k] - 28
        hi = np.maximum(_db(S2[fc >= 2000].sum(axis=0)), np.percentile(_db(S2[fc >= 2000].sum(axis=0)), 95) - 30)
        cen_ok = on
        cen = (S2 * np.log2(fc)[:, None]).sum(axis=0) / tot
        # smooth over a bar so that the drum pattern does not count
        sm = lambda v: median_filter(v, size=9, mode='nearest')
        rate = np.zeros(len(tot))
        for x in song.notes[k]:
            if x['strength'] >= 0.2:
                j = int(x['time'] / step)
                if j < len(rate):
                    rate[j] += 1
        rate = uniform_filter1d(rate, 8) * 8 / song.bar                       # note starts a second, over a bar
        for what, curve, need, unit in (('top end', sm(hi), P['riser_hi_db'], 'dB'),
                                        ('brightness', sm(cen), P['riser_cen_oct'], 'oct'),
                                        ('level', sm(lev), P['riser_lev_db'], 'dB')):
            for win in P['riser_s']:
                for i, sl, r, tot_ch in _trend(curve, None, win, step):
                    j = i + int(win / step)
                    th = (j - i) // 3
                    mid = curve[i + th:j - th].mean() - curve[i:i + th].mean()
                    full = curve[j - th:j].mean() - curve[i:i + th].mean()
                    gradual = full > 0 and 0.25 <= mid / full <= 0.75       # a ramp, not a step
                    if k == 'mix' and any(i * step - 0.5 < e < j * step + 0.5 for e in edges):
                        continue                            # a layer comes or goes inside: the mix changes for that reason
                    if r >= P['riser_r'] and tot_ch >= need and on[i:j].mean() > 0.9 and gradual:
                        cand.append((i * step, j * step, k, what, tot_ch / need, '%+.1f %s' % (tot_ch, unit)))
        for win in P['riser_s'][:2]:
            for i, sl, r, tot_ch in _trend(rate, None, win, step):
                j = i + int(win / step)
                if k == 'mix' and any(i * step - 0.5 < e < j * step + 0.5 for e in edges):
                    continue
                if r >= P['riser_r'] and rate[j - 1] >= 2.0 * max(rate[i], 1.0) and rate[j - 1] >= 4.0 and on[i:j].mean() > 0.9:
                    cand.append((i * step, j * step, k, 'note rate', rate[j - 1] / max(rate[i], 0.5) / 2,
                                 '%.0f to %.0f a second' % (rate[i], rate[j - 1])))
    # rising pitch glides (slow ones) add to a build
    for g in song.glides_slow:
        if g['dir'] == 'up':
            cand.append((g['start'], g['end'], g['layer'], 'pitch', g['oct'] / 0.5, '+%.1f oct glide' % g['oct']))
    cand.sort()
    groups = []
    for c in cand:
        if groups and c[0] <= groups[-1]['end'] - 0.25 * (groups[-1]['end'] - groups[-1]['start']):
            g = groups[-1]
            g['end'] = max(g['end'], c[1])
            g['parts'].append(c)
        else:
            groups.append(dict(start=c[0], end=c[1], parts=[c]))
    for g in groups:
        best = {}
        for c in g['parts']:
            key = (c[2], c[3])
            if key not in best or c[4] > best[key][4]:
                best[key] = c
        parts = sorted(best.values(), key=lambda c: -c[4])
        kinds = sorted({c[3] for c in parts})
        strength = min(1.0, 0.15 * len(kinds) + 0.2 * parts[0][4])
        ev.append(dict(type='RISER', start=g['start'], end=g['end'], layer=parts[0][2], strength=float(strength),
                       parts=['%s %s %s' % (c[2], c[3], c[5]) for c in parts[:5]],
                       text='a build over %.0f s: %s' % (g['end'] - g['start'], '; '.join(
                           '%s %s climbs (%s)' % (c[2], c[3], c[5]) for c in parts[:3]))))
    return ev


# ------------------------------------------------------------------ glides (laser chirps, slow pitch rises)

def glides(song, layer, d_frames, min_shift, min_run_s, min_bands, hop=2, fmin=300.0):
    """Runs of frames in which the spectrum's peaks move along the pitch axis: (start, end, dir, octaves)."""
    S = song.S[layer][song.fc >= fmin][:, ::hop]
    L = np.log1p(100.0 * S / song.ref)
    L = np.maximum(0, L - median_filter(L, size=(13, 1), mode='nearest'))
    A, B = L[:, :-d_frames], L[:, d_frames:]
    na = np.sqrt((A ** 2).sum(axis=0)) + 1e-9
    nb = np.sqrt((B ** 2).sum(axis=0)) + 1e-9
    shifts = np.arange(-12, 13)
    C = np.zeros((len(shifts), A.shape[1]), dtype=np.float32)
    for i, s in enumerate(shifts):
        if s >= 0:
            C[i] = (A[:A.shape[0] - s] * B[s:]).sum(axis=0)
        else:
            C[i] = (A[-s:] * B[:B.shape[0] + s]).sum(axis=0)
    C /= (na * nb)
    best = shifts[np.argmax(C, axis=0)]
    conf = C.max(axis=0) - C[12]
    loud = _db((S[:, :-d_frames] ** 2).sum(axis=0)) > song.play[layer] - 25
    dt = hop * DT
    out = []
    for sign, name in ((1, 'up'), (-1, 'down')):
        m = (best * sign >= min_shift) & (conf >= P['chirp_conf']) & (C.max(axis=0) >= 0.45) & loud
        m = maximum_filter1d(m.astype(np.int8), size=3) > 0 if min_run_s > 0.2 else m
        for a, b in _runs(m):
            travel = float(np.abs(best[a:b]).sum()) / d_frames            # bands moved over the run
            if (b - a) * dt >= min_run_s and travel >= min_bands:
                out.append(dict(start=a * dt, end=b * dt + d_frames * dt, dir=name, oct=round(travel / H.BPO, 2),
                                layer=layer))
    return out


def detect_chirps(song):
    """Fast pitch sweeps ('laser' sounds), grouped into the stretches where they come thick."""
    ev = []
    allc = []
    allc += glides(song, 'mix', 2, 2, 0.03, P['chirp_bands'], fmin=1000.0)
    allc.sort(key=lambda c: c['start'])
    song.chirps = allc
    if not allc:
        return ev
    nb = max(1, song.nbars())
    count = np.zeros(nb)
    down = np.zeros(nb)
    for c in allc:
        b = int((c['start'] - song.offset) / song.bar)
        if 0 <= b < nb:
            count[b] += 1
            down[b] += c['dir'] == 'down'
    usual = float(np.median(count))
    thr = max(3.0, 5 * usual + 1)
    two = count + np.concatenate([count[1:], [0]])           # this bar and the next
    m = two >= thr
    m = m | np.concatenate([[False], m[:-1]])
    m &= (count > 0) | np.concatenate([[False], count[:-1] > 0])
    for a, b in _runs(m):
        while b > a and count[b - 1] == 0:
            b -= 1
        n = int(count[a:b].sum())
        ev.append(dict(type='CHIRP', start=song.bar_t(a), end=song.bar_t(b), layer='lead',
                       strength=float(min(1.0, count[a:b].mean() / (2 * thr))), count=n,
                       text='fast pitch sweeps (laser-like), %d in %d bar%s, mostly %s (the song\'s usual is %.0f a bar)' % (
                           n, b - a, '' if b - a == 1 else 's',
                           'downward' if down[a:b].sum() > n / 2 else 'upward', usual)))
    return ev


# ------------------------------------------------------------------ stutters

def detect_stutters(song):
    """Two kinds: one sound repeated in even pulses where the song does not usually do that (gate), and a hard
    cut with a restart (cut)."""
    ev = []
    hop = 2
    dt = hop * DT
    W = int(round(2 * song.beat / dt))
    stepw = max(1, int(round(song.beat / 4 / dt)))
    lag_lo, lag_hi = max(2, int(0.045 / dt)), int(0.8 * song.beat / dt)
    for k in [x for x in song.live if x != 'drums' and not (song.pseudo and x != 'mix')]:
        lev = song.lev[k][::hop]
        S = song.S[k][:, ::hop]
        L = np.log1p(100.0 * S / song.ref)
        L = L - L.mean(axis=0, keepdims=True)
        fl = uniform_filter1d(song.nv[k]['flux'], 3)[::hop]
        rows = []
        for i in range(0, len(lev) - W, stepw):
            if np.median(lev[i:i + W]) < song.play[k] - 12:
                continue
            x = fl[i:i + W]
            xc = x - x.mean()
            den = (xc ** 2).sum() + 1e-9
            ac = np.array([(xc[l:] * xc[:-l]).sum() / den * (W / (W - l)) for l in range(lag_lo, lag_hi)])
            cand = [j for j in range(1, len(ac) - 1) if ac[j] >= ac[j - 1] and ac[j] >= ac[j + 1] and ac[j] >= P['stut_ac']]
            if not cand:
                continue
            j = cand[0]                                     # the shortest period that repeats
            lag = j + lag_lo
            if W / lag < P['stut_cycles']:
                continue
            # the same sound on every pulse: the picture of each period against the next
            n = W // lag
            seg = L[:, i:i + n * lag].reshape(L.shape[0], n, lag).mean(axis=2)
            same = float(np.mean([_cos(seg[:, q], seg[:, q + 1]) for q in range(n - 1)]))
            if same < P['stut_same']:
                continue
            depth = float(np.percentile(lev[i:i + W], 90) - np.percentile(lev[i:i + W], 10))
            rows.append((i, lag, float(ac[j]), depth, same))
        if not rows:
            continue
        grp, cur = [], None
        for i, lag, ac, depth, same in rows:
            if cur and i * dt <= cur['end'] + 0.01 and abs(lag - cur['lag']) <= 0.15 * cur['lag'] + 1:
                cur['end'] = (i + W) * dt
                cur['ac'] = max(cur['ac'], ac)
                cur['n'] += 1
            else:
                cur = dict(type='STUTTER', kind='gate', start=i * dt, end=(i + W) * dt, layer=k, lag=lag, ac=ac,
                           n=1, depth=depth)
                grp.append(cur)
        grp = [g for g in grp if g['n'] >= 2]               # one window only: too thin to call
        if not grp:
            continue
        frac = sum(g['end'] - g['start'] for g in grp) / song.duration
        if frac > 0.2 or len(grp) > 6 or (frac > P['stut_rare'] and song.duration > 60 and len(grp) > 3):
            ev.append(dict(type='TEXTURE', start=0.0, end=song.duration, layer=k, strength=0.2,
                           text='%s repeats one sound in even pulses in %d places (%.0f %% of the song): part of its '
                                'figure, not a stutter' % (k, len(grp), 100 * frac)))
            continue
        ev += grp
    out = []
    for e in ev:
        if e['type'] == 'STUTTER':
            per = e.pop('lag') * dt
            e['period'] = round(per, 3)
            e['strength'] = float(min(1.0, e.pop('ac') * (0.6 + 0.1 * e.pop('n'))))
            gated = e.pop('depth') >= P['stut_depth_db']
            e['text'] = '%s repeats one sound in even pulses %.0f ms apart (%s) for %.1f s%s: a stutter' % (
                e['layer'], per * 1000, _note_value(per, song.beat), e['end'] - e['start'],
                ', chopped with gaps' if gated else ', re-struck without changing')
        out.append(e)
    # hard cuts: a layer that drops faster than any decay and is back within two beats, or cut with others going on
    n = max(1, int(P['cut_ms'] / 1000 / DT))
    for k in song.live:
        if song.pseudo and k != 'mix':
            continue
        lev = song.lev[k]
        d = lev[n:] - lev[:-n]
        sustained = uniform_filter1d(lev, int(0.15 / DT))
        for i in np.where((d < -P['cut_db']) & (d <= -maximum_filter1d(-d, size=2 * n + 1)))[0]:
            # was sounding steadily before (not the tail of a drum hit), and silent just after
            if i < int(0.2 / DT) or i + 3 * n >= len(lev):
                continue
            before = lev[i - int(0.15 / DT):i]
            if before.min() < song.play[k] - 10 or sustained[i - int(0.08 / DT)] < song.play[k] - 8:
                continue
            after = lev[i + n:i + n + int(0.12 / DT)]
            if len(after) == 0 or after.max() > song.play[k] - P['cut_db']:
                continue
            back = np.where(lev[i + n:i + n + int(2 * song.beat / DT)] > song.play[k] - 8)[0]
            t = (i + n) * DT
            out.append(dict(type='STUTTER', kind='cut', start=t, end=t + (back[0] * DT if len(back) else 2 * song.beat),
                            layer=k, strength=0.6 if len(back) else 0.45,
                            text='%s is cut off dead (not a decay)%s' % (
                                k, ' and restarts %.2f s later' % (back[0] * DT) if len(back) else '')))
    return out


def _note_value(per, beat):
    r = per / beat
    for name, v in (('32nds', 0.125), ('16th triplets', 1 / 6), ('16ths', 0.25), ('dotted 16ths', 0.375),
                    ('8th triplets', 1 / 3), ('8ths', 0.5), ('dotted 8ths', 0.75)):
        if abs(r - v) < 0.06 * max(v, 0.2):
            return name
    return '%.2f of a beat' % r


# ------------------------------------------------------------------ held notes and phrases

def detect_held(song):
    ev = []
    for k in [x for x in song.live if x in MELODIC] or ['mix']:
        ns = [x for x in song.notes[k] if x['strength'] >= 0.2]
        lev = song.lev[k]
        need = max(P['held_s'], P['held_beats'] * song.beat)
        for i, x in enumerate(ns):
            if x['strength'] < 0.3:
                continue
            nxt = ns[i + 1]['time'] if i + 1 < len(ns) else song.duration
            a = int((x['time'] + 0.1) / DT)
            b = int(min(nxt, x['time'] + 16 * song.beat) / DT)
            if b - a < int(need / DT) or a >= len(lev):
                continue
            start = float(np.median(lev[a:a + int(0.1 / DT)]))
            if start < song.play[k] - 10:
                continue
            low = np.where(uniform_filter1d(lev[a:b], int(0.1 / DT)) < start - P['held_keep_db'])[0]
            end = (a + low[0]) * DT if len(low) else b * DT
            if end - x['time'] >= need:
                # is something else hitting under it?
                under = {}
                for o in song.live:
                    if o not in (k, 'mix'):
                        c = sum(1 for y in song.notes[o] if x['time'] + 0.15 < y['time'] < end and y['strength'] >= 0.3)
                        if c:
                            under[o] = c
                ev.append(dict(type='HELD', start=x['time'], end=end, layer=k,
                               strength=float(min(1.0, x['song'] * 0.6 + (end - x['time']) / (8 * song.beat))),
                               under=under,
                               text='%s holds one note for %s with no new attack%s' % (
                                   k, _beats((end - x['time']) / song.beat),
                                   '; under it %s' % ', '.join('%d %s hits' % (c, o) for o, c in under.items()) if under else '')))
    return ev


def detect_phrases(song):
    """Each melodic layer's notes grouped into phrases (a gap of two beats ends one); alternation of two layers."""
    ev = []
    ph = {}
    for k in [x for x in song.live if x in MELODIC] or ['mix']:
        ns = [x for x in song.notes[k] if x['strength'] >= 0.3]
        cur = []
        out = []
        for x in ns:
            if cur and x['time'] - cur[-1]['time'] > 2 * song.beat:
                out.append(cur)
                cur = []
            cur.append(x)
        if cur:
            out.append(cur)
        ph[k] = [(p[0]['time'], p[-1]['time'], len(p)) for p in out if len(p) >= 2]
    song.phrases = ph
    return ev


# ------------------------------------------------------------------ figures that repeat, riffs that change

def _bar_features(song, layer, steps=16):
    """Per bar: the new-pitch picture on sixteenths (rhythm with pitch), the mean spectrum (timbre), the level."""
    N = song.nv[layer]['N']
    S = song.S[layer]
    nb = song.nbars()
    g = 6                                               # bands pooled: 4 groups an octave
    G = N.shape[0] // g
    F = np.zeros((nb, steps, G), dtype=np.float32)
    Tm = np.zeros((nb, G), dtype=np.float32)
    lev = np.full(nb, -120.0)
    for b in range(nb):
        t0 = song.bar_t(b)
        for s in range(steps):
            a = int((t0 + (s - 0.5) * song.bar / steps) / DT)
            e = int((t0 + (s + 0.5) * song.bar / steps) / DT)
            if a < 0 or e > N.shape[1] or e <= a:
                continue
            F[b, s] = N[:G * g, a:e].sum(axis=1).reshape(G, g).sum(axis=1)
        a, e = max(0, int(t0 / DT)), min(S.shape[1], int((t0 + song.bar) / DT))
        if e > a:
            Tm[b] = np.log1p(100.0 * S[:G * g, a:e].mean(axis=1) / song.ref).reshape(G, g).mean(axis=1)
            lev[b] = _db(song.nv[layer]['power'][a:e].mean())
    return F, Tm, lev


def _cos(a, b):
    return float((a * b).sum() / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


def detect_ostinato(song):
    """A figure of half a bar, one bar or two bars that repeats: its layer, period and count."""
    if not song.bpm:
        return []
    ev = []
    song.barfeat = {}
    for k in [x for x in song.live if x != 'drums' and not (song.pseudo and x != 'mix')]:
        F, Tm, lev = _bar_features(song, k)
        song.barfeat[k] = (F, Tm, lev)
        nb = len(F)
        on = lev > song.play[k] - 18
        for per in (1, 2):
            sim = np.zeros(nb)
            for b in range(per, nb):
                if on[b] and on[b - per] and F[b].sum() > 0 and F[b - per].sum() > 0:
                    sim[b] = _cos(F[b], F[b - per])
            for a, e in _runs(sim >= P['ost_sim']):
                count = (e - a) // per + 1
                if count >= P['ost_min']:
                    first = a - per
                    # how much of each bar is the figure: its notes a bar
                    nn = [x for x in song.notes[k] if song.bar_t(first) <= x['time'] < song.bar_t(first + per)
                          and x['strength'] >= 0.3]
                    ev.append(dict(type='OSTINATO', start=song.bar_t(first), end=song.bar_t(e), layer=k,
                                   period_bars=per, count=int(count), sim=round(float(sim[a:e].mean()), 2),
                                   strength=float(min(1.0, sim[a:e].mean() * (0.5 + count / 16))),
                                   text='%s repeats a %d-bar figure %d times (about %d notes each time)' % (
                                       k, per, count, len(nn))))
    # keep the 1-bar reading where a 2-bar run covers the same bars
    keep = []
    for e in sorted(ev, key=lambda x: (x['layer'], x['period_bars'])):
        if e['period_bars'] == 2 and any(o['layer'] == e['layer'] and o['period_bars'] == 1
                                         and o['start'] <= e['start'] + 0.1 and o['end'] >= e['end'] - 0.1 for o in keep):
            continue
        keep.append(e)
    return keep


def detect_changes(song):
    """Bars where a layer's figure or its sound changes while its level stays: a riff change; where the
    melodic layer that carries the notes changes: a hand-over; a lasting step in a layer's level."""
    if not song.bpm:
        return []
    ev = []
    nb = song.nbars()
    for k, (F, Tm, lev) in song.barfeat.items():
        if k == 'mix' and not song.pseudo:
            continue
        on = lev > song.play[k] - 18
        # the figure breaks off for half a bar and the old one is back after: a break (a fill, a glitch)
        for b in range(2, nb - 1):
            for h, name in ((slice(0, 8), 'first'), (slice(8, 16), 'second')):
                if not on[b - 2:b + 1].all() or F[b - 1, h].sum() <= 0 or F[b, h].sum() <= 0:
                    continue
                if _cos(F[b - 1, h], F[b - 2, h]) >= P['ost_sim'] and _cos(F[b, h], F[b - 1, h]) < 0.5 * P['ost_sim']:
                    o = slice(8, 16) if name == 'first' else slice(0, 8)
                    whole = _cos(F[b, o], F[b - 1, o]) < 0.5 * P['ost_sim']
                    if whole and name == 'second':
                        continue                            # the whole bar is new: a riff change, reported below
                    t0 = song.bar_t(b) + (0 if name == 'first' else song.bar / 2)
                    ev.append(dict(type='BREAK', start=t0, end=t0 + song.bar / 2, layer=k, strength=0.6,
                                   text='%s breaks its repeating figure for the %s half of the bar (a fill or a glitch)' % (k, name)))
        dfig = np.zeros(nb)
        dtim = np.zeros(nb)
        for b in range(2, nb - 1):
            if not (on[b - 2:b + 2].all()):
                continue
            A, B = F[b - 2:b].reshape(-1), F[b:b + 2].reshape(-1)
            dfig[b] = 1 - _cos(A, B)
            dtim[b] = 1 - _cos(Tm[b - 2:b].mean(axis=0) - Tm[b - 2:b].mean(), Tm[b:b + 2].mean(axis=0) - Tm[b:b + 2].mean())
        for d, what in ((dfig, 'figure'), (dtim, 'sound')):
            v = d[d > 0]
            if len(v) < 8:
                continue
            med = np.median(v)
            mad = np.median(np.abs(v - med)) * 1.4826 + 1e-6
            z = (d - med) / mad
            for b in np.where((z >= P['change_z']) & (d >= maximum_filter1d(d, size=5)) & (d > 0))[0]:
                step = abs(float(np.mean(lev[b:b + 2]) - np.mean(lev[b - 2:b])))
                if step >= 6:
                    continue                                # a layer coming in or going out: reported as that
                ev.append(dict(type='RIFF_CHANGE', start=song.bar_t(b), end=song.bar_t(b), layer=k, what=what,
                               strength=float(min(1.0, z[b] / 6)), level_step_db=round(step, 1),
                               text='%s changes its %s here (%s); its level moves %.0f dB' % (
                                   k, what, 'new notes or rhythm' if what == 'figure' else 'a different timbre or register', step)))
        # lasting level steps
        sm = median_filter(lev, size=3, mode='nearest')
        for b in range(2, nb - 2):
            st = float(np.median(sm[b:b + 2]) - np.median(sm[b - 2:b]))
            if abs(st) >= 4.0 and abs(st) >= np.abs([np.median(sm[c:c + 2]) - np.median(sm[c - 2:c])
                                                     for c in range(max(2, b - 2), min(nb - 2, b + 3))]).max():
                if max(np.median(sm[b:b + 2]), np.median(sm[b - 2:b])) > song.play[k] - 14:
                    ev.append(dict(type='LEVEL', start=song.bar_t(b), end=song.bar_t(b), layer=k,
                                   strength=float(min(1.0, abs(st) / 12)), step_db=round(st, 1),
                                   text='%s gets %s by %.0f dB and stays there' % (k, 'louder' if st > 0 else 'quieter', abs(st))))
    # hand-over: which melodic layer has the note mass, two bars each side
    mel = [x for x in song.live if x in MELODIC]
    if len(mel) >= 2:
        mass = np.zeros((len(mel), nb))
        for i, k in enumerate(mel):
            for x in song.notes[k]:
                b = int((x['time'] - song.offset) / song.bar)
                if 0 <= b < nb and x['strength'] >= 0.3:
                    mass[i, b] += min(x['song'], 1.5)
        lead = [None] * nb
        for b in range(nb):
            w = mass[:, max(0, b - 1):b + 2].sum(axis=1)
            o = np.argsort(-w)
            if w[o[0]] > 0.5 and w[o[0]] > 1.5 * w[o[1]]:
                lead[b] = mel[o[0]]
        last = None
        for b in range(nb):
            if lead[b] and lead[b] != last:
                if last is not None and all(lead[c] in (lead[b], None) for c in range(b, min(nb, b + 3))):
                    ev.append(dict(type='HANDOVER', start=song.bar_t(b), end=song.bar_t(b), layer=lead[b],
                                   strength=0.6, text='the notes pass from %s to %s' % (last, lead[b])))
                last = lead[b]
    return ev


# ------------------------------------------------------------------ womps and swells

def detect_womps(song):
    """Bass notes that swell in (a slow attack) or whose brightness sweeps open and shut: 'womps'."""
    ev = []
    k = 'bass' if 'bass' in song.live else ('low' if song.pseudo else None)
    src = song.S['bass'] if k == 'bass' else (song.S['mix'][song.fc < 400] if k else None)
    if src is None:
        return ev
    fc = song.fc[:src.shape[0]]
    hop = 2
    S2 = src[:, ::hop].astype(np.float64) ** 2
    dt = hop * DT
    lev = _db(uniform_filter1d(S2.sum(axis=0), 3))
    cen = (S2 * np.log2(fc)[:, None]).sum(axis=0) / (S2.sum(axis=0) + 1e-12)
    cen = uniform_filter1d(cen, 5)
    play = np.percentile(lev[lev > lev.max() - 50], 85)
    ws = []
    lo, hi = int(P['womp_ms'][0] / 1000 / dt), int(P['womp_ms'][1] / 1000 / dt)
    # slow attacks: a rise of womp_rise_db that takes 70-500 ms
    pk = np.where((lev >= maximum_filter1d(lev, size=2 * lo + 1)) & (lev > play - 8))[0]
    for i in pk:
        seg = lev[max(0, i - hi):i + 1]
        below = np.where(seg < lev[i] - P['womp_rise_db'])[0]
        if not len(below):
            continue
        rise = (len(seg) - 1 - below[-1])
        half = np.where(seg < lev[i] - 3)[0]
        if lo <= rise <= hi and len(half) and (len(seg) - 1 - half[-1]) >= lo // 2:
            ws.append((i * dt, 'swell'))
    # filter sweeps: the brightness of the bass moves half an octave and back within a beat
    w = int(song.beat / dt)
    sw = maximum_filter1d(cen, size=w) - (-maximum_filter1d(-cen, size=w))
    loud = lev > play - 12
    for a, b in _runs((sw > 0.8) & loud):
        if (b - a) * dt >= song.beat:
            for t in np.arange(a * dt, b * dt, song.beat):
                ws.append((float(t), 'sweep'))
    ws.sort()
    song.womps = ws
    if not ws:
        return ev
    nb = max(1, song.nbars())
    count = np.zeros(nb)
    for t, _ in ws:
        b = int((t - song.offset) / song.bar)
        if 0 <= b < nb:
            count[b] += 1
    usual = float(np.median(count))
    thr = max(2.0, 2.0 * usual + 1)
    for a, b in _runs(count >= thr):
        ev.append(dict(type='WOMP', start=song.bar_t(a), end=song.bar_t(b), layer=k,
                       strength=float(min(1.0, count[a:b].mean() / (2 * thr))), count=int(count[a:b].sum()),
                       text='%s swells or sweeps its filter (womps): %d in %d bar%s (usual %.0f a bar)' % (
                           'the bass' if k == 'bass' else 'the low end', count[a:b].sum(), b - a, '' if b - a == 1 else 's', usual)))
    return ev


# ------------------------------------------------------------------ the top of the song, and how it ends

def detect_climax(song):
    ev = []
    nb = song.nbars()
    if nb < 8:
        return ev
    lev = np.zeros(nb)
    hi = np.zeros(nb)
    den = np.zeros(nb)
    p = song.nv['mix']['power']
    S = song.S['mix']
    for b in range(nb):
        a, e = max(0, int(song.bar_t(b) / DT)), min(len(p), int(song.bar_t(b + 1) / DT))
        if e > a:
            lev[b] = _db(p[a:e].mean())
            hi[b] = _db((S[song.fc >= 2000, a:e].astype(np.float64) ** 2).mean())
    for x in song.notes['mix']:
        b = int((x['time'] - song.offset) / song.bar)
        if 0 <= b < nb and x['strength'] >= 0.3:
            den[b] += 1
    z = lambda v: (v - np.median(v)) / (np.percentile(v, 90) - np.percentile(v, 10) + 1e-9)
    score = uniform_filter1d(z(lev) + 0.7 * z(hi) + 0.5 * z(den), 4, mode='nearest')
    song.intensity = score
    thr = np.percentile(score, 88)
    runs = [(a, b) for a, b in _runs(score >= thr) if b - a >= 2]
    runs.sort(key=lambda r: -score[r[0]:r[1]].mean())
    for a, b in runs[:2]:
        ev.append(dict(type='CLIMAX', start=song.bar_t(a), end=song.bar_t(b), layer='mix',
                       strength=float(min(1.0, 0.5 + score[a:b].mean() / 4)),
                       text='a top stretch of the song (level, top end and note rate together), %d bars' % (b - a)))
    # the ending
    lv = song.lev['mix']
    endi = len(lv) - 1
    while endi > 0 and lv[endi] < song.play['mix'] - 35:
        endi -= 1
    t_end = endi * DT
    last = lv[max(0, endi - int(8.0 / DT)):endi]
    if len(last) > 100:
        n = len(last)
        first_half, second_half = np.median(last[:n // 2]), np.median(last[n // 2:])
        b_end = min(nb - 1, int((t_end - song.offset) / song.bar))
        rank = float((score[:max(1, b_end - 3)] < score[max(0, b_end - 3):b_end + 1].mean()).mean())
        if first_half - second_half > 8:
            kind, txt = 'fade', 'the song fades out'
        elif rank >= 0.8:
            kind, txt = 'climax', 'the song ends at its top: the last four bars are among its most intense (above %.0f %% of the song), then it stops' % (100 * rank)
        elif second_half > song.play['mix'] - 8:
            kind, txt = 'cold', 'the song stops at full level without a fade'
        else:
            kind, txt = 'thin', 'the song ends thinned out'
        ev.append(dict(type='ENDING', kind=kind, start=max(0.0, t_end - 8.0), end=t_end, layer='mix',
                       strength=0.8 if kind == 'climax' else 0.5, text=txt))
    return ev


# ------------------------------------------------------------------ everything

def analyse(layers, bpm=None, offset=0.0):
    """layers: {'mix': samples at hear_lines.SR, 'drums': ..., ...}. Returns the report dict."""
    song = Song(layers, bpm, offset)
    song.glides_slow = []
    for k in [x for x in song.live if x in MELODIC] or ['mix']:
        song.glides_slow += glides(song, k, 20, 1, 0.8, 6)
    ev = []
    ev += detect_layers(song)
    ev += detect_silence(song)
    ev += detect_impacts(song)
    edges = [e['start'] for e in ev if e['type'] in ('ENTRY', 'RETURN', 'EXIT')] + \
            [e['start'] for e in ev if e['type'] == 'DROPOUT']
    ev += detect_risers(song, edges)
    ev += detect_chirps(song)
    ev += detect_stutters(song)
    ev += detect_held(song)
    detect_phrases(song)
    ev += detect_ostinato(song)
    ev += detect_changes(song)
    ev += detect_womps(song)
    ev += detect_climax(song)
    for e in ev:
        for f in ('start', 'end', 'strength'):
            e[f] = round(float(e[f]), 3)
    ev.sort(key=lambda e: (e['start'], e['type']))
    return dict(version=1, duration=round(song.duration, 2), grid=dict(bpm=bpm, offset=offset),
                layers=song.live, stems=not song.pseudo, gestures=ev,
                passages=passages(song, ev), _song=song)


def passages(song, ev, bars=2):
    """Two bars at a time: which layers play, how busy the lead is, and the gestures that touch the passage."""
    out = []
    for a, b, label in H.passage_edges(song.duration, song.bpm, song.offset, 0, bars):
        row = dict(start=round(a, 2), end=round(b, 2), label=label, layers={}, gestures=[])
        i0, i1 = int(a / DT), max(int(a / DT) + 1, int(b / DT))
        for k in song.live:
            if k == 'mix':
                continue
            lv = song.lev[k][i0:i1]
            frac = float((maximum_filter1d(lv, size=int(song.beat / DT) | 1) > song.play[k] - P['drop_db']).mean()) if len(lv) else 0
            n = sum(1 for x in song.notes[k] if a <= x['time'] < b and x['strength'] >= 0.3)
            row['layers'][k] = dict(playing=round(frac, 2), notes=n,
                                    level=round(float(_db(song.nv[k]['power'][i0:i1].mean()) - song.play[k]), 1))
        row['level'] = round(float(_db(song.nv['mix']['power'][i0:i1].mean()) - song.play['mix']), 1)
        for e in ev:
            if e['type'] in ('TEXTURE',):
                continue
            point = e['end'] - e['start'] < 0.05
            if (point and a <= e['start'] < b) or (not point and e['start'] < b - 0.05 and e['end'] > a + 0.05):
                row['gestures'].append(e)
        out.append(row)
    return out


def markdown(rep):
    L = ['# Gestures', '', 'Every line is a candidate for the ear, not a finding. Times are seconds of the recording.', '']
    for p in rep['passages']:
        lay = []
        for k, v in p['layers'].items():
            state = 'out' if v['playing'] < 0.15 else ('part' if v['playing'] < 0.7 else 'in')
            lay.append('%s %s%s' % (k, state, ' (%d notes)' % v['notes'] if state != 'out' else ''))
        L.append('**%s, %s-%s** (%+.0f dB): %s' % (p['label'], _clock(p['start']), _clock(p['end']), p['level'], '; '.join(lay)))
        for e in p['gestures']:
            span = _clock(e['start']) if e['end'] - e['start'] < 0.05 else '%s-%s' % (_clock(e['start']), _clock(e['end']))
            L.append('- %s %s [%.2f] %s' % (e['type'], span, e['strength'], e['text']))
        L.append('')
    return '\n'.join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('audio')
    ap.add_argument('--stems', help='folder of separated stems (drums.wav, bass.wav, other.wav, ...)')
    ap.add_argument('--bpm', type=float)
    ap.add_argument('--offset', type=float, default=0.0, help='seconds of the first downbeat')
    ap.add_argument('-o', '--out', help='JSON report')
    ap.add_argument('--markdown', help='passage-by-passage listing')
    a = ap.parse_args(argv)
    layers = {'mix': H.load(a.audio)}
    if a.stems:
        for f in sorted(Path(a.stems).glob('*.wav')):
            layers[f.stem] = H.load(f)
    rep = analyse(layers, a.bpm, a.offset)
    rep.pop('_song')
    if a.out:
        Path(a.out).write_text(json.dumps(rep, indent=1))
    md = markdown(rep)
    if a.markdown:
        Path(a.markdown).write_text(md)
    if not a.out and not a.markdown:
        print(md)
    else:
        n = {}
        for e in rep['gestures']:
            n[e['type']] = n.get(e['type'], 0) + 1
        print('%d gestures: %s' % (len(rep['gestures']), ', '.join('%s %d' % kv for kv in sorted(n.items()))))


if __name__ == '__main__':
    main()
