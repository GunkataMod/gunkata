#!/usr/bin/env python3
"""The slow movement in a song that hit- and note-level hearing cannot see: sweeps, swells and pans.

    python3 tools/song_gestures.py --stems local-scenes/separated/htdemucs/song --bpm 137 --offset 0.151 \
        -o local-scenes/song.gestures.json [--sheet]

`listen.py` hears drum hits and loudness, `song_notes.py` hears notes. A synth whose filter opens once a bar has no
hit and no clean note: both show it as a scatter of unrelated onsets, and a chart written from them leaves the most
audible thing in a drumless intro unanswered (the owner, of one such intro: "there's a synth sound that's like a
sway; it would be nice if there was things to dodge to that"). This reads the pitched stems (`other`, `vocals`,
`bass`) for movement slower than a note:

    sweep   the stem's brightness (spectral centroid) rises to a peak and falls: a filter opening, a "wah", a sway
    swell   its loudness rises to a peak and falls over a beat or more: a pad swell, a riser's top
    pan     it travels across the stereo field

and, per bar, whether any of them RECURS at the same place in consecutive bars (a figure the listener follows).
A gesture is a prompt to listen, not a cue: the person confirms what leads (tools/cue_listen.py). Without stems,
pass --mix "song.wav" and it reads the whole mix (drums will blur the sweeps)."""
import argparse, json, subprocess, sys
from pathlib import Path
import numpy as np
import scipy.signal as sg

SR = 22050
HOP = int(SR * 0.02)


def _read(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2)


def _lanes(x):
    spec = lambda a: np.abs(sg.stft(a, SR, nperseg=2048, noverlap=2048 - HOP)[2]) ** 2
    pl, pr = spec(x[:, 0]), spec(x[:, 1]); p = pl + pr
    f = np.fft.rfftfreq(2048, 1 / SR); band = (f > 120) & (f < 9000)
    e = p[band].sum(0) + 1e-12
    smooth = lambda a: np.convolve(a, np.ones(7) / 7, 'same')
    t = np.arange(p.shape[1]) * HOP / SR
    return t, smooth(10 * np.log10(e)), smooth((p[band] * f[band, None]).sum(0) / e), smooth((pr[band].sum(0) - pl[band].sum(0)) / e)


def gestures(path, bpm, offset, downbeat=0):
    beat = 60.0 / bpm
    t, db, bright, pan = _lanes(_read(path))
    ref = float(np.percentile(db, 95))
    per_beat = int(beat / 0.02)
    out = []

    def where(i):
        b = (t[i] - offset) / beat - downbeat
        return int(b // 4), round((b % 4) * 4) / 4

    pk, pr = sg.find_peaks(np.where(db - ref > -30, bright, 0), prominence=300, distance=per_beat)
    for i, prom in zip(pk, pr['prominences']):
        base = float(bright[max(0, i - 2 * per_beat):i + 1].min())
        if prom / max(base, 1.0) < 0.35:
            continue                       # a ripple, not an opening
        bar, pos = where(i)
        out.append(dict(kind='sweep', t=round(float(t[i]), 3), bar=bar, beat=pos, size=round(float(prom / max(base, 1.0)), 2)))
    pk, pr = sg.find_peaks(db, prominence=6, distance=2 * per_beat)
    for i, prom in zip(pk, pr['prominences']):
        bar, pos = where(i)
        out.append(dict(kind='swell', t=round(float(t[i]), 3), bar=bar, beat=pos, size=round(float(prom), 1)))
    wide = np.convolve(pan, np.ones(per_beat) / per_beat, 'same')
    pk, pr = sg.find_peaks(np.abs(wide), prominence=0.25, distance=2 * per_beat)
    for i, prom in zip(pk, pr['prominences']):
        if db[i] - ref < -25:
            continue
        bar, pos = where(i)
        out.append(dict(kind='pan', t=round(float(t[i]), 3), bar=bar, beat=pos, size=round(float(wide[i]), 2)))
    out.sort(key=lambda g: g['t'])
    # a gesture recurs when the bar before or after has the same kind within half a beat of the same place
    for g in out:
        g['recurs'] = any(h is not g and h['kind'] == g['kind'] and abs(h['bar'] - g['bar']) == 1 and abs(h['beat'] - g['beat']) <= 0.5
                          for h in out)
    level = {}
    for i in range(0, len(t)):
        bar = int(((t[i] - offset) / beat - downbeat) // 4)
        level.setdefault(bar, []).append(db[i] - ref)
    return out, {b: round(float(np.mean(v)), 1) for b, v in level.items() if b >= 0}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--stems'); ap.add_argument('--mix')
    ap.add_argument('--bpm', type=float, required=True); ap.add_argument('--offset', type=float, required=True)
    ap.add_argument('--downbeat', type=int, default=0)
    ap.add_argument('-o', '--out'); ap.add_argument('--sheet', action='store_true', help='print the bars that hold a gesture')
    a = ap.parse_args()
    data = {'bpm': a.bpm, 'offset': a.offset, 'downbeat': a.downbeat, 'stems': {}}
    sources = {}
    if a.stems:
        for name in ('other', 'vocals', 'bass'):
            hit = [p for p in Path(a.stems).glob(name + '.*')]
            if hit:
                sources[name] = hit[0]
    if a.mix:
        sources['mix'] = a.mix
    if not sources:
        sys.exit('give --stems DIR (other/vocals/bass files) or --mix FILE')
    for name, path in sources.items():
        g, level = gestures(path, a.bpm, a.offset, a.downbeat)
        data['stems'][name] = {'gestures': g, 'bar_db': level}
    if a.out:
        Path(a.out).write_text(json.dumps(data, indent=1))
    if a.sheet or not a.out:
        print('bar (from 1)  time    what the pitched stems do slower than a note: kind@beat (size), * = recurs in the next or last bar')
        bars = sorted({g['bar'] for s in data['stems'].values() for g in s['gestures']})
        for b in bars:
            parts = []
            for name, s in data['stems'].items():
                gs = [g for g in s['gestures'] if g['bar'] == b]
                if gs:
                    parts.append(name + ': ' + ', '.join(f"{g['kind']}@{g['beat'] + 1:g}{'*' if g['recurs'] else ''} ({g['size']})" for g in gs))
            print(f"{b + 1:4d} {a.offset + (b * 4 + a.downbeat) * 60 / a.bpm:7.1f}s  " + ' | '.join(parts))
    n = sum(len(s['gestures']) for s in data['stems'].values()); r = sum(g['recurs'] for s in data['stems'].values() for g in s['gestures'])
    print(f"{n} gestures, {r} of them recurring bar to bar" + (f"; written to {a.out}" if a.out else ''))


if __name__ == '__main__':
    main()
