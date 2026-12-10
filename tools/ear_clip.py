#!/usr/bin/env python3
"""Make clips for the person to confirm analysis by ear and pin what it missed.

Send short layer clips to locate a sound, blind timing variants to identify it,
then one long confirm clip to check every recurrence.

    python3 tools/ear_clip.py all --audio local-scenes/song.wav --motifs local-scenes/song.motifs.csv [--map local-scenes/song.map.csv] -o local-scenes/ear/
    python3 tools/ear_clip.py layers --stems local-scenes/separated/htdemucs_6s/song --at 93.9 [--span 12] -o local-scenes/ear/
    python3 tools/ear_clip.py variants --audio local-scenes/song.wav --motifs local-scenes/song.motifs.csv --motif M1 --motif M3 --from 90 --to 130 -o local-scenes/ear/
    python3 tools/ear_clip.py confirm --audio local-scenes/song.wav --motifs local-scenes/song.motifs.csv --motif M1 -o local-scenes/ear/
    python3 tools/ear_clip.py confirm ... --motif M1 --only 3,7 --window 60 75 --window 120 130   # a short sparse clip

--only keeps the listed statements of the motif (1-based, in the order of the clip's text file); --window START END
(seconds, repeatable) keeps only those stretches of the recording, end to end. With both, the clip holds the
statements inside the windows. The text file says where each stretch starts in the clip and in the recording.

The clips contain the recording and belong in local-scenes, not the repository.
"""
import argparse
import csv
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile

# Also works when invoked as python3 tools/ear_clip.py.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cue_listen

SR = 44100
FREQUENCIES = (1200, 1500, 1800, 2100, 2400, 2700, 3000, 3300)
PEAK = 10 ** (-1 / 20)


def click_times(motifs_csv_rows, motif=None, start=None, end=None):
    """Return sorted (seconds, motif, predicted) entries in [start, end)."""
    found = []
    for row in motifs_csv_rows:
        t = float(row['time_s'])
        if (motif is None or row['motif'] == motif) and (start is None or t >= start) and (end is None or t < end):
            found.append((t, row['motif'], row['status'].strip().lower() == 'predicted'))
    return sorted(found)


def mix_clicks(song, sr, clicks):
    """Add centered cue_listen ticks (frequency 0 means a thump), then limit peak."""
    out = np.array(song, dtype=np.float32, copy=True)
    for t, freq, gain in clicks:
        sound = cue_listen.tick(freq) if freq else cue_listen.thump()
        if sr != cue_listen.SR:
            n = round(len(sound) * sr / cue_listen.SR)
            sound = np.interp(np.arange(n) * cue_listen.SR / sr, np.arange(len(sound)), sound)
        i = round(t * sr)
        src = max(0, -i)
        i = max(0, i)
        n = min(len(sound) - src, len(out) - i)
        if n > 0:
            clip = sound[src:src + n] * gain
            out[i:i + n] += clip[:, None] if out.ndim == 2 else clip
    peak = np.max(np.abs(out), initial=0)
    if peak:
        out *= PEAK / peak
    return out


def slice_audio(x, sr, start, end):
    """Return the part within [start, end), clamped to the recording."""
    a = min(len(x), max(0, round(start * sr)))
    b = min(len(x), max(a, round(end * sr)))
    return x[a:b].copy()


def parse_only(text):
    """'1,3,5' to {1, 3, 5}: the 1-based rows (statements) a sparse clip keeps."""
    try:
        keep = {int(x) for x in str(text).replace(' ', '').split(',') if x}
    except ValueError:
        raise ValueError(f'--only wants row numbers like 2,5, got {text!r}') from None
    if not keep or min(keep) < 1:
        raise ValueError('--only wants row numbers from 1')
    return keep


def check_windows(windows, length=None):
    """Sorted (start, end) windows in seconds, or an error naming the bad one."""
    out = []
    for a, b in windows or ():
        if a < 0 or b <= a or (length is not None and a >= length):
            raise ValueError(f'--window {a:g} {b:g}: choose a nonnegative start and an end after it, inside the recording')
        out.append((float(a), float(b) if length is None else min(float(b), length)))
    return sorted(out)


def sparse_clip(song, sr, windows, clicks, gap=0.6):
    """The recording's chosen windows end to end (with a short silence between), the clicks that fall in them placed
    on the sound. Returns (audio, [(window start, its start in the clip)])."""
    merged = []
    for a, b in sorted(windows):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    windows = merged
    pieces, where, pos = [], [], 0.0
    silence = np.zeros((round(gap * sr),) + song.shape[1:], np.float32)
    shifted = []
    for a, b in windows:
        part = slice_audio(song, sr, a, b)
        where.append((a, pos))
        shifted += [(t - a + pos, f, g) for t, f, g in clicks if a <= t < b]
        pieces += [part, silence]
        pos += len(part) / sr + gap
    return mix_clicks(np.concatenate(pieces[:-1]), sr, shifted), where


def window_lines(where):
    return [f'clip {_clock(c)} = recording {_clock(a)}' for a, c in where]


def _decode(path):
    result = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'f32le',
                             '-acodec', 'pcm_f32le', '-ar', str(SR), '-ac', '2', 'pipe:1'],
                            check=True, stdout=subprocess.PIPE)
    return np.frombuffer(result.stdout, dtype='<f4').reshape(-1, 2).copy()


def _write(out, x, wav):
    if wav:
        wavfile.write(str(out), SR, x.astype(np.float32))
    else:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2',
                        '-i', 'pipe:0', '-c:a', 'aac', '-b:a', '160k', str(out)],
                       input=x.astype('<f4').tobytes(), check=True)


def _read_rows(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def _clock(t):
    # Round before splitting so seconds never display as 60.0.
    tenths = round(t * 10)
    return f'{tenths // 600}:{(tenths % 600) / 10:04.1f}'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('all', 'layers', 'variants', 'confirm'):
        p = sub.add_parser(name)
        p.add_argument('-o', required=True, help='output directory')
        p.add_argument('--wav', action='store_true')
        if name == 'layers':
            p.add_argument('--stems', required=True)
            p.add_argument('--at', type=float, required=True)
            p.add_argument('--span', type=float, default=12)
        else:
            p.add_argument('--audio', required=True)
            p.add_argument('--motifs', required=True)
            if name == 'all':
                p.add_argument('--map')
            if name == 'confirm':
                p.add_argument('--only', help='statement numbers to click, 1-based (2,5); the others stay silent')
                p.add_argument('--window', nargs=2, type=float, action='append', metavar=('START', 'END'),
                               help='a stretch of the recording to keep (seconds); repeatable')
            if name in ('variants', 'confirm'):
                p.add_argument('--motif', required=True, action='append' if name == 'variants' else 'store')
            if name == 'variants':
                p.add_argument('--from', dest='start', type=float, required=True)
                p.add_argument('--to', dest='end', type=float, required=True)
    a = parser.parse_args(argv)
    try:
        out = Path(a.o)
        out.mkdir(parents=True, exist_ok=True)
        ext = '.wav' if a.wav else '.m4a'
        if a.command == 'layers':
            if a.span <= 0:
                raise ValueError('span must be positive')
            stems = sorted(Path(a.stems).glob('*.wav'))
            if not stems:
                raise ValueError('no WAV stems found')
            lines = []
            for stem in stems:
                song = _decode(stem)
                start = max(0, min(len(song) / SR, a.at - a.span / 2))
                end = min(len(song) / SR, a.at + a.span / 2)
                name = f'layer_{stem.stem}_{start:g}s{ext}'
                _write(out / name, slice_audio(song, SR, start, end), a.wav)
                lines.append(f'{name}: Does this layer hold the sound, and how many seconds into the clip?')
            (out / 'layers.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
            return 0
        rows = _read_rows(a.motifs)
        names = list(dict.fromkeys(row['motif'] for row in rows))
        selected = [a.motif] if a.command == 'confirm' else a.motif if a.command == 'variants' else names
        if any(name not in names for name in selected):
            raise ValueError('motif not found in CSV')
        if a.command == 'variants' and (a.start < 0 or a.end <= a.start):
            raise ValueError('choose a nonnegative start and an end after it')
        song = _decode(a.audio)
        # Cue peaks sit at 0 to -3 dB relative to the song peak; silence gets an audible default.
        song_peak = float(np.max(np.abs(song), initial=0))
        gain = max(song_peak, 0.1) * 0.85
        descriptions = {name: next((r['note'] for r in rows if r['motif'] == name and r.get('note')), '') for name in names}
        def render(name, start=0, end=None, frequency=2400):
            end = len(song) / SR if end is None else min(end, len(song) / SR)
            clicks = [(t - start, frequency, gain * (0.5 if predicted else 1))
                      for t, _, predicted in click_times(rows, name, start, end)]
            return mix_clicks(slice_audio(song, SR, start, end), SR, clicks)
        if a.command == 'all':
            clicks = [(t, FREQUENCIES[names.index(name) % len(FREQUENCIES)], gain * (0.5 if pred else 1))
                      for t, name, pred in click_times(rows)]
            if a.map:
                clicks += [(float(r['time_s']), 0, gain * 0.5) for r in _read_rows(a.map)
                           if 'big moment' in r.get('events', '').lower()]
            _write(out / ('all_motifs' + ext), mix_clicks(song, SR, clicks), a.wav)
            lines = [f'{name}: {FREQUENCIES[i % len(FREQUENCIES)]} Hz click — {descriptions[name]}' for i, name in enumerate(names)]
            if a.map:
                lines.append('Low thump: big moment. Predicted statements have softer clicks.')
            else:
                lines.append('Predicted statements have softer clicks.')
            (out / 'all_motifs.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
        elif a.command == 'confirm':
            every = click_times(rows, a.motif, 0, len(song) / SR)
            numbered = list(enumerate(every, 1))
            if a.only:
                keep = parse_only(a.only)
                if max(keep) > len(every):
                    raise ValueError(f'--only {max(keep)}: {a.motif} has {len(every)} statements')
                numbered = [(i, c) for i, c in numbered if i in keep]
            windows = check_windows(a.window, len(song) / SR)
            if windows:
                numbered = [(i, c) for i, c in numbered if any(x <= c[0] < y for x, y in windows)]
            if a.only or windows:
                clicks = [(t, 2400, gain * (0.5 if pred else 1)) for _, (t, _, pred) in numbered]
                if windows:
                    audio, where = sparse_clip(song, SR, windows, clicks)
                else:
                    keepers = [c[0] for _, c in numbered]
                    windows = [(max(0.0, t - 3), t + 3) for t in keepers]
                    audio, where = sparse_clip(song, SR, windows, clicks)
                _write(out / ('confirm_' + a.motif + ext), audio, a.wav)
                lines = [f'{i}: {_clock(t)}' + (' predicted' if pred else '') for i, (t, _, pred) in numbered]
                lines += window_lines(where)
                (out / ('confirm_' + a.motif + '.txt')).write_text('\n'.join(lines) + '\n', encoding='utf-8')
                return 0
            _write(out / ('confirm_' + a.motif + ext), render(a.motif), a.wav)
            lines = [f'{_clock(t)}' + (' predicted' if pred else '') for t, _, pred in every]
            (out / ('confirm_' + a.motif + '.txt')).write_text('\n'.join(lines) + '\n', encoding='utf-8')
        else:
            lines = []
            for i, name in enumerate(selected):
                # Spreadsheet-style labels support any number of variants.
                n, label = i, ''
                while True:
                    label = chr(65 + n % 26) + label
                    n = n // 26 - 1
                    if n < 0:
                        break
                _write(out / ('variant_' + label + ext), render(name, a.start, a.end), a.wav)
                lines.append(f'{label}: {name} — {descriptions[name]}')
            (out / 'variants.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
        return 0
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
