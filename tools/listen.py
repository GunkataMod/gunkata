"""Listen to a recording and write down what a charter needs to hear.

Prints one line per bar: how loud it is, and a sixteen-step pattern of where the
kick (K), snare (S), both (B) or only the melody (m) lands. Marks the bars where
the kick drops out or comes back, fills, dead stops and the biggest hits. With
``--json`` it also saves the map, which ``python3 -m gunkata cinematic --accents``
uses to check that every strike and shot in a chart answers something audible.

    python3 tools/listen.py song.mp3 --bpm 120 --offset 0.170
    python3 tools/listen.py song.mp3 --bpm 120 --offset 0.170 --stems stems/song --json song.accents.json

``--stems`` is a folder holding drums.wav, bass.wav, other.wav and vocals.wav from
a source separator such as Demucs (``python3 -m demucs song.mp3``). Without it
the drums are estimated from frequency bands of the full mix, which is good
enough for kick and sections and weaker for snares under a loud melody.

Finding the tempo and offset: run once with your best guess and read the
"kick lands" line. A steady non-zero figure is an offset error; a figure that
grows through the track is a tempo error or a played recording that drifts
(give ``--drift beat:seconds,beat:seconds`` corrections, linearly interpolated).

Needs numpy, scipy and ffmpeg.
"""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy import signal

SR = 22050
RATE = 500          # envelope samples per second


def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def band(x, lo, hi):
    if lo is None:
        sos = signal.butter(4, hi, 'low', fs=SR, output='sos')
    elif hi is None:
        sos = signal.butter(4, lo, 'high', fs=SR, output='sos')
    else:
        sos = signal.butter(4, [lo, hi], 'band', fs=SR, output='sos')
    return signal.sosfiltfilt(sos, x)


def envelope(x, smooth=.008):
    width = int(SR * smooth)
    window = np.hanning(2 * width + 1)
    energy = np.convolve(x * x, window / window.sum(), 'same')
    index = (np.arange(int(len(x) / SR * RATE)) * SR / RATE).astype(int)
    return np.sqrt(energy[index])


def onsets(env, rise=5.0, level=-28.0, apart=.06):
    """(seconds, strength 0..1) where the envelope jumps by `rise` dB to within `level` dB of its peak."""
    top = env.max() or 1.0
    db = 20 * np.log10(np.maximum(env, top * 10 ** -2.5) / top)
    lag = int(.012 * RATE)
    jump = np.zeros_like(db)
    jump[lag:] = np.maximum(db[lag:] - db[:-lag], 0)
    found, _ = signal.find_peaks(jump, height=rise, distance=int(apart * RATE))
    out = []
    for i in found:
        peak = db[i:i + int(.08 * RATE)].max()
        if peak >= level:
            out.append((i / RATE - .006, peak))
    if not out:
        return []
    loud = np.percentile([p for _, p in out], 90)
    return [(t, float(np.clip(1 + (p - loud) / 18, .05, 1))) for t, p in out]


def flux_onsets(x, lo, hi):
    f, t, z = signal.stft(x, SR, nperseg=1024, noverlap=1024 - 220, boundary=None, padded=False)
    mag = np.log1p(200 * np.abs(z[(f >= lo) & (f <= hi)]))
    d = np.maximum(mag[:, 1:] - mag[:, :-1], 0).sum(0)
    d /= np.percentile(d, 99.5) or 1
    found, _ = signal.find_peaks(d, height=.18, distance=5)
    return [(float(t[i + 1]), float(min(1, d[i]))) for i in found]


def listen(audio, stems=None):
    mix = load(audio)
    if stems:
        stems = Path(stems)
        drums = load(stems / 'drums.wav')
        tune = load(stems / 'other.wav')
        if (stems / 'vocals.wav').exists():
            voice = load(stems / 'vocals.wav')
            n = min(len(tune), len(voice))
            tune = tune[:n] + voice[:n]
    else:
        drums, tune = mix, band(mix, 400, None)
    kick = onsets(envelope(band(drums, 35, 120)), level=-28 if stems else -22)
    body = onsets(envelope(band(drums, 150, 400)))
    crack = onsets(envelope(band(drums, 2000, 6000)))
    # A snare has both a body and a crack within a few milliseconds; a hat has only the crack.
    snare = []
    for t, s in crack:
        thump = max((b for u, b in body if abs(t - u) < .03), default=0)
        with_kick = any(abs(t - u) < .03 for u, _ in kick)
        # A kick has some click and body of its own: on a kick, only a strong body counts as a snare too.
        if thump and (not with_kick or thump >= .8):
            snare.append((t, min(s, thump) if with_kick else max(s, thump)))
    hop = int(SR * .05)
    count = len(mix) // hop
    loud = np.sqrt(np.mean(mix[:count * hop].reshape(count, hop) ** 2, axis=1))
    return {'duration': len(mix) / SR, 'kick': kick, 'snare': snare, 'tune': flux_onsets(tune, 150, 8000),
            'loud': loud, 'separated': bool(stems)}


def grid_time(bpm, offset, drift):
    drift = sorted(drift)

    def at(beat):
        shift = 0.0
        if drift:
            beats = [b for b, _ in drift]
            shift = float(np.interp(beat, beats, [s for _, s in drift]))
        return offset + beat * 60 / bpm + shift
    return at


def accent_map(heard, bpm, offset, drift=(), first_downbeat=0):
    """Strengths on a sixteenth-note grid, and a description of every bar."""
    at = grid_time(bpm, offset, drift)
    steps = int((heard['duration'] - offset) * bpm / 60 * 4) - 1
    window = min(.045, 60 / bpm / 4 * .45)

    def near(events, t):
        return max((s for u, s in events if abs(u - t) <= window), default=0.0)

    grid = []
    for step in range(steps):
        t = at(step / 4)
        grid.append({'beat': step / 4, 'time': round(t, 4), 'kick': round(near(heard['kick'], t), 2),
                     'snare': round(near(heard['snare'], t), 2), 'tune': round(near(heard['tune'], t), 2)})
    loud = heard['loud']
    ceiling = np.percentile(loud, 95) or 1.0

    def level(t0, t1):
        part = loud[int(t0 / .05):max(int(t0 / .05) + 1, int(t1 / .05))]
        return float(20 * np.log10(max(np.sqrt(np.mean(part ** 2)), ceiling * 1e-3) / ceiling)) if len(part) else -60.0

    bars = []
    beat = first_downbeat % 4
    while beat + 4 <= steps / 4:
        cells = [c for c in grid if beat <= c['beat'] < beat + 4]
        pattern = ''.join('B' if c['kick'] >= .4 and c['snare'] >= .4 else 'K' if c['kick'] >= .4 else
                          'S' if c['snare'] >= .4 else 'm' if c['tune'] >= .7 else '.' for c in cells)
        bars.append({'bar': len(bars) + 1, 'beat': beat, 'time': round(at(beat), 3), 'pattern': pattern,
                     'kicks': sum(ch in 'KB' for ch in pattern), 'snares': sum(ch in 'SB' for ch in pattern),
                     'level': round(level(at(beat), at(beat + 4)), 1), 'notes': []})
        beat += 4
    for prev, bar in zip([None, *bars], bars):
        late = bar['pattern'][8:]
        if sum(ch in 'SB' for ch in late) >= 3 and sum(ch in 'SB' for ch in late) > sum(
                ch in 'SB' for ch in bar['pattern'][:8]):
            bar['notes'].append('fill')
        if bar['level'] < -14:
            bar['notes'].append('quiet')
        if prev:
            if prev['kicks'] >= 3 and bar['kicks'] <= 1:
                bar['notes'].append('kick out')
            if prev['kicks'] <= 1 and bar['kicks'] >= 3:
                bar['notes'].append('KICK BACK')
            if prev['kicks'] + prev['snares'] >= 3 and bar['kicks'] + bar['snares'] == 0:
                bar['notes'].append('drums stop')
            if bar['level'] - prev['level'] >= 3.5:
                bar['notes'].append(f'HIT (+{bar["level"] - prev["level"]:.0f} dB)')
            if prev['level'] - bar['level'] >= 4:
                bar['notes'].append(f'drop out (-{prev["level"] - bar["level"]:.0f} dB)')
    strong = [k for k in heard['kick'] if k[1] >= .5]
    late = [((t - offset) * bpm / 60 * 2 % 1) for t, _ in strong]
    late = [(v - 1 if v > .5 else v) * 30 / bpm * 1000 for v in late]
    return {'bpm': bpm, 'offset': offset, 'drift': [list(d) for d in drift], 'duration': round(heard['duration'], 3),
            'separated': heard['separated'], 'kick_lands_ms': round(float(np.median(late)), 1) if late else None,
            'kick_spread_ms': round(float(np.percentile(late, 75) - np.percentile(late, 25)), 1) if late else None,
            'bars': bars, 'grid': grid}


def describe(found):
    lines = [f'{found["duration"]:.1f} s at {found["bpm"]:g} BPM, offset {found["offset"]:.3f} s, '
             f'{"separated drums" if found["separated"] else "full mix (no stems)"}',
             f'kick lands {found["kick_lands_ms"]} ms after the grid (middle half within {found["kick_spread_ms"]} ms)',
             'bar   time   level  1...2...3...4...  notes']
    for bar in found['bars']:
        meter = '#' * max(0, int((bar['level'] + 24) / 3))
        lines.append(f'{bar["bar"]:3d} {bar["time"]:6.1f} {bar["level"]:6.1f}  {bar["pattern"]}  {meter:<8} '
                     + ', '.join(bar['notes']))
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('audio', type=Path)
    parser.add_argument('--bpm', type=float, required=True)
    parser.add_argument('--offset', type=float, default=0.0, help='Seconds of the first beat.')
    parser.add_argument('--drift', default='', help='beat:seconds corrections, comma separated.')
    parser.add_argument('--downbeat', type=float, default=0, help='A beat number that starts a bar.')
    parser.add_argument('--stems', type=Path)
    parser.add_argument('--json', type=Path)
    args = parser.parse_args()
    drift = [tuple(float(v) for v in pair.split(':')) for pair in args.drift.split(',') if pair]
    found = accent_map(listen(args.audio, args.stems), args.bpm, args.offset, drift, args.downbeat)
    print(describe(found))
    if args.json:
        args.json.write_text(json.dumps(found))


if __name__ == '__main__':
    main()
