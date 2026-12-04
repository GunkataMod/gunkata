#!/usr/bin/env python3
"""The song with a sound on every cue, for a five-minute check by ear at the desk.

    python3 tools/cue_listen.py --track KEY --audio "song.wav" -o local-scenes/KEY.cues.m4a [--start 0 --stop 60] [--solo]

You cannot hear; the person can. A headset round costs an hour, this costs the length of the song. Each kind of cue
has its own sound, panned to the side it is on:

    shot     a short high tick (a Tough two ticks, a heavy four), at the side the enemy stands
    strike   a low thump, at the side of the guard
    lean     a breathy whoosh that travels to the side the body goes
    duck     a falling tone (deep: lower and longer)

A pop-in sounds on the beat it is to be shot on; a guard on contact. The output contains the song: it stays in
local-scenes/ and goes to the person who supplied the song, nobody else. --solo writes the cue sounds alone.
Ask the person: do the sounds play WITH the music (its hits, its sweeps, its phrases), and is anything in the music
left unanswered?"""
import argparse, subprocess, sys, tempfile, wave
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import chart_patterns as cp  # noqa: E402

SR = 44100


def _env(n, attack=0.004, power=3.0):
    t = np.linspace(0, 1, n); a = max(1, int(attack * SR))
    e = (1 - t) ** power; e[:a] *= np.linspace(0, 1, a)
    return e


def tick(freq=2400, dur=0.045):
    n = int(dur * SR); t = np.arange(n) / SR
    return np.sin(2 * np.pi * freq * t) * _env(n)


def thump(dur=0.16):
    n = int(dur * SR); t = np.arange(n) / SR
    f = 150 * np.exp(-t * 18) + 55
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, power=2.0) * 1.6


def whoosh(dur=0.34, seed=1):
    n = int(dur * SR); rng = np.random.default_rng(seed); x = rng.standard_normal(n)
    X = np.fft.rfft(x); f = np.fft.rfftfreq(n, 1 / SR); X *= np.exp(-((f - 1400) / 900) ** 2)
    y = np.fft.irfft(X, n); y /= np.abs(y).max() + 1e-9
    return y * np.sin(np.pi * np.linspace(0, 1, n)) ** 1.5


def fall(deep, dur=None):
    dur = dur or (0.30 if deep else 0.18); n = int(dur * SR); t = np.arange(n) / SR
    f0, f1 = (520, 170) if deep else (700, 380)
    f = f0 * (f1 / f0) ** (t / dur)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, power=1.5)


def _pan(mono, pan):
    """pan -1 left .. +1 right, equal power."""
    a = (pan + 1) * np.pi / 4
    return np.stack([mono * np.cos(a), mono * np.sin(a)], 1)


def _sweep_pan(mono, to):
    p = np.linspace(-to * 0.2, to, len(mono)); a = (p + 1) * np.pi / 4
    return np.stack([mono * np.cos(a), mono * np.sin(a)], 1)


def render(events, length):
    out = np.zeros((int(length * SR) + SR, 2), np.float32)

    def put(t, st, gain=1.0):
        i = int(max(0.0, t) * SR); st = st[:max(0, len(out) - i)]
        out[i:i + len(st)] += (st * gain).astype(np.float32)
    for e in events:
        t = e.get('contact', e['t']) if e['what'] == 'enemy' else e['t']
        if e['what'] == 'enemy':
            pan = float(np.clip(e.get('x', 0) / 6.0, -1, 1))
            if e['kind'] == 's':
                put(t, _pan(thump(), pan), 0.9)
            else:
                hits = int(e.get('hits', 1)) if e['kind'] in 'tc' else 1
                for k in range(hits):
                    put(t + k * 0.07, _pan(tick(2400 if e['kind'] == 'n' else 1800), pan), 0.55)
        elif e['what'] == 'lean':
            side = {'L': -1, 'R': 1}.get(e.get('side'), 0)
            w = whoosh()
            put(t - 0.17, _sweep_pan(w, side) if side else _pan(w, 0), 0.8)
        elif e['what'] == 'duck':
            put(t - 0.05, _pan(fall(bool(e.get('deep'))), 0), 0.6)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--track', required=True); ap.add_argument('--audio', required=True)
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('--start', type=float, default=0.0); ap.add_argument('--stop', type=float)
    ap.add_argument('--solo', action='store_true', help='the cue sounds alone, without the song')
    ap.add_argument('--song-gain', type=float, default=0.7)
    a = ap.parse_args()
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', a.audio],
                               capture_output=True, text=True, check=True).stdout)
    events, info, grid = cp.read_track(a.track, duration=dur)
    stop = a.stop or dur
    cues = render([e for e in events if e['what'] in ('enemy', 'lean', 'duck')], dur)
    with tempfile.TemporaryDirectory() as tmp:
        w = Path(tmp) / 'cues.wav'
        with wave.open(str(w), 'wb') as f:
            f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR)
            f.writeframes((np.clip(cues, -1, 1) * 32767).astype('<i2').tobytes())
        if a.solo:
            cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', str(a.start), '-to', str(stop), '-i', str(w), a.out]
        else:
            cmd = ['ffmpeg', '-v', 'error', '-y', '-i', a.audio, '-i', str(w), '-filter_complex',
                   f'[0:a]aresample={SR},volume={a.song_gain}[s];[s][1:a]amix=inputs=2:normalize=0,alimiter=limit=0.95[m]',
                   '-map', '[m]', '-ss', str(a.start), '-to', str(stop), a.out]
        subprocess.run(cmd, check=True)
    n = {k: sum(1 for e in events if e['what'] == k) for k in ('enemy', 'lean', 'duck')}
    print(f"{a.out}: {stop - a.start:.0f} s; {n['enemy']} enemy cues, {n['lean']} leans, {n['duck']} ducks. Contains the song: keep it in local-scenes/.")


if __name__ == '__main__':
    main()
