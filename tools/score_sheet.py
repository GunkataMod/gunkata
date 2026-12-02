"""A song bar by bar at note level, with a chart beside it: the sheet to write a chart against.

    python3 tools/score_sheet.py local-scenes/song.notes.json --accents local-scenes/song.accents.json
    python3 tools/score_sheet.py local-scenes/song.notes.json --track KEY                 # the level's grid and chart
    python3 tools/score_sheet.py local-scenes/song.notes.json --track KEY --bars 40 56    # a passage
    python3 tools/score_sheet.py local-scenes/song.notes.json --bpm 128 --offset 0.02 --downbeat 0
    python3 tools/score_sheet.py local-scenes/song.notes.json --chart "local-scenes/Song - World.zip" \
        --accents local-scenes/song.accents.json --downbeat 3       # a built level's chart on the map's grid

The notes file is `tools/song_notes.py`'s output. Each bar is sixteen sixteenth-note steps; per bar it prints:

    bar  time   level tension section    the bar's number, start (s), loudness (dB below the song's loud level),
                                         tension 0-9 (loudness, drum hits and notes, ranked within the song) and a
                                         section letter that changes where the music does (same letter: alike)
    drums  K...S...K.K.S...              K kick, S snare, B both, t tom, c cymbal, h hi-hat alone (velocity 0.3+)
    bass   x..x..x.x.......  A  E2 G2    note onsets; the bar's motif letter; its first notes
    lead   ...                           the busiest other instrument (guitar, piano, other, vocals: named)
    voice  v.v...v.vv......              sung syllables (word starts)
    chart  o...K...<...|...              the chart's cues (with --track): o shot, T tough, H heavy, K strike,
                                         < > lean (body left, right), | gate, ^ centre pillar, _ - duck,
                                         a digit for that many enemies at once, * mixed

A motif letter repeats when a bar plays the same rhythm and intervals as an earlier one (a riff coming back);
an apostrophe marks the same rhythm with different notes. docs/patterns.md, "Hearing a song at note level", says
how to use the sheet: put moves on the events that carry the passage, change the figure where the letters change,
and bring a figure back where a motif comes back.
"""
import argparse
import bisect
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chart_patterns as cp  # noqa: E402

MELODIC = ('guitar', 'piano', 'other', 'vocals')
NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']


def note_name(midi):
    return f'{NOTE_NAMES[int(midi) % 12]}{int(midi) // 12 - 1}'


def bar_windows(grid):
    """(start time, end time, first beat, beats) for each bar of the grid."""
    out = []
    starts = grid.bar_starts
    for i, b in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else b + 4
        if end >= len(grid.beats):
            break
        out.append((grid.beats[b], grid.beats[end], b, end - b))
    return out


def step_of(t, window, grid):
    """The sixteenth step of time t inside a bar window, or None."""
    t0, t1, b0, nb = window
    beat = grid.beat_of(t) - b0
    k = int(round(beat * 4))
    return k if 0 <= k < nb * 4 else None


def drum_line(drums, window, grid, vel=.3):
    n = window[3] * 4
    cells = [set() for _ in range(n)]
    for name, mark in (('kick', 'K'), ('snare', 'S'), ('tom', 't'), ('cymbal', 'c'), ('hihat', 'h')):
        for e in drums.get(name, ()):
            if e[1] >= vel and window[0] - .05 <= e[0] < window[1] + .05:
                k = step_of(e[0], window, grid)
                if k is not None:
                    cells[k].add(mark)
    out = []
    for c in cells:
        if 'K' in c and 'S' in c:
            out.append('B')
        else:
            out.append(next((m for m in 'KStch' if m in c), '.'))
    return ''.join(out)


def note_events(notes, window, grid, amp=.25):
    """[(step, midi)] of note onsets in the bar."""
    out = []
    for e in notes:
        if e[3] >= amp and window[0] - .05 <= e[0] < window[1] - .03:
            k = step_of(e[0], window, grid)
            if k is not None:
                out.append((k, int(e[2])))
    return sorted(set(out))


def onset_line(events, n):
    cells = ['.'] * n
    for k, _ in events:
        cells[k] = 'x'
    return ''.join(cells)


def motif_signature(events):
    """Rhythm (steps) and intervals from the first note: what makes a riff the same riff."""
    if not events:
        return None
    steps = tuple(sorted(set(k for k, _ in events)))
    by_step = {}
    for k, m in events:
        by_step.setdefault(k, m)
    first = by_step[steps[0]]
    return steps, tuple(by_step[k] - first for k in steps)


def _jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if (a or b) else 1.0


def motif_letters(signatures, rhythm_match=.6):
    """A letter per bar: the same letter for the same rhythm and intervals (apostrophe: same rhythm only)."""
    protos, out = [], []
    for sig in signatures:
        if sig is None or len(sig[0]) < 2:
            out.append(' ')
            continue
        best = None
        for i, (steps, ints) in enumerate(protos):
            r = _jaccard(steps, sig[0])
            if r >= rhythm_match:
                same_notes = steps == sig[0] and sum(a == b for a, b in zip(ints, sig[1])) >= .75 * len(ints)
                score = r + (1 if same_notes else 0)
                if best is None or score > best[0]:
                    best = (score, i, same_notes)
        if best is None:
            protos.append(sig)
            out.append(chr(ord('A') + (len(protos) - 1) % 26))
        else:
            letter = chr(ord('A') + best[1] % 26)
            out.append(letter if best[2] else letter + "'")
    return out


def _ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    r = [0.0] * len(values)
    for pos, i in enumerate(order):
        r[i] = pos / max(1, len(values) - 1)
    return r


def tension(levels, drum_counts, note_counts):
    """0-9 per bar: the mean of the bar's rank in loudness, drum hits and note onsets within the song."""
    a, b, c = _ranks(levels), _ranks(drum_counts), _ranks(note_counts)
    return [min(9, int(10 * (x + y + z) / 3)) for x, y, z in zip(a, b, c)]


def sections(features_vectors, threshold=.4):
    """A letter per bar from bar-to-bar change: a new section starts where the bar differs from the mean of the
    last four by more than `threshold` (Euclidean distance of features scaled to about 0-1); a section like an
    earlier one reuses its letter."""
    letters, protos, current = [], [], None

    def dist(u, v):
        return sum((x - y) ** 2 for x, y in zip(u, v)) ** .5
    history = []
    for vec in features_vectors:
        if current is None or (history and dist(vec, [sum(col) / len(history) for col in zip(*history)]) > threshold):
            match = next((i for i, p in enumerate(protos) if dist(vec, p) <= threshold), None)
            if match is None:
                protos.append(vec)
                match = len(protos) - 1
            current = match
            history = []
        history = (history + [vec])[-4:]
        letters.append(chr(ord('A') + current % 26))
    return letters


def level_db(loud, window, ref):
    hop = loud.get('hop', .1)
    vals = loud.get('mix') or []
    i0, i1 = int(window[0] / hop), max(int(window[0] / hop) + 1, int(window[1] / hop))
    part = vals[i0:i1]
    if not part:
        return None
    return sum(part) / len(part) - ref


def chart_line(events, window, grid):
    from collections import defaultdict
    n = window[3] * 4
    cells = defaultdict(list)
    for e in events:
        if e['what'] == 'other':
            continue
        b = e.get('nbeat', e['beat'])
        k = int(round((b - window[2]) * 4))
        if 0 <= k < n:
            cells[k].append(e)

    def sym(e):
        if e['what'] == 'duck':
            return e['code']
        if e['what'] == 'lean':
            return '|' if e['side'] == 'G' else {'L': '<', 'R': '>'}.get(e['side'], '^')
        return {'s': 'K', 'n': 'o', 't': 'T', 'c': 'H', 'b': 'b', 'm': 'm'}.get(e['kind'], '?')
    out = []
    for k in range(n):
        c = cells.get(k)
        if not c:
            out.append('.')
        elif len(c) == 1:
            out.append(sym(c[0]))
        elif all(x['what'] == 'enemy' and x['kind'] != 's' for x in c):
            out.append(str(min(9, len(c))))
        else:
            out.append('*')
    return ''.join(out)


def sheet(notes, grid, events=None, first_bar=None, last_bar=None):
    """The lines of the sheet (list of str)."""
    windows = bar_windows(grid)
    drums = notes.get('drums', {})
    mel = notes.get('notes', {})
    words = notes.get('words', [])
    loud = notes.get('loudness', {})
    mix = sorted(loud.get('mix') or [0])
    ref = mix[int(.95 * (len(mix) - 1))] if mix else 0
    rows = []
    for w in windows:
        n = w[3] * 4
        dl = drum_line(drums, w, grid)
        bass = note_events(mel.get('bass', ()), w, grid, amp=.35)
        per = {s: note_events(mel.get(s, ()), w, grid, amp=.4) for s in MELODIC if s in mel}
        lead_name = max(per, key=lambda s: len(per[s]), default=None) if per else None
        voice = ['.'] * n
        for wd in words:
            if w[0] - .05 <= wd[0] < w[1] - .03:
                k = step_of(wd[0], w, grid)
                if k is not None:
                    voice[k] = 'v'
        lvl = level_db(loud, w, ref)
        rows.append({'w': w, 'drums': dl, 'bass': bass, 'lead': (lead_name, per.get(lead_name, [])),
                     'voice': ''.join(voice), 'level': lvl if lvl is not None else -60.0,
                     'hits': sum(ch != '.' for ch in dl), 'notes': len(bass) + sum(len(v) for v in per.values())})
    if not rows:
        return []
    ten = tension([r['level'] for r in rows], [r['hits'] for r in rows], [r['notes'] for r in rows])
    bass_m = motif_letters([motif_signature(r['bass']) for r in rows])
    lead_m = motif_letters([motif_signature(r['lead'][1]) for r in rows])
    vec = [[max(0, r['level'] + 30) / 30, r['drums'].count('K') / 4, r['drums'].count('S') / 4,
            min(1, r['drums'].count('h') / 8), min(1, len(r['bass']) / 8), min(1, len(r['lead'][1]) / 8),
            min(1, r['voice'].count('v') / 6)] for r in rows]
    sec = sections(vec)
    out = []
    for i, r in enumerate(rows):
        number = grid.number(i)
        if first_bar is not None and number < first_bar:
            continue
        if last_bar is not None and number > last_bar:
            continue
        w = r['w']
        n = w[3] * 4
        mark = '*' if i == 0 or sec[i] != sec[i - 1] else ' '
        out.append(f"{number:4d} {w[0]:7.2f}s {r['level']:6.1f}dB t{ten[i]} {mark}{sec[i]}")
        out.append(f"       drums  {r['drums']}")
        if r['bass']:
            first_notes = ' '.join(note_name(m) for _, m in r['bass'][:4])
            out.append(f"       bass   {onset_line(r['bass'], n)}  {bass_m[i]:2s} {first_notes}")
        if r['lead'][1]:
            out.append(f"       lead   {onset_line(r['lead'][1], n)}  {lead_m[i]:2s} {r['lead'][0]}")
        if 'v' in r['voice']:
            out.append(f"       voice  {r['voice']}")
        if events is not None:
            out.append(f"       chart  {chart_line(events, w, grid)}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('notes', help="tools/song_notes.py's output for the song")
    ap.add_argument('--track', help='a registered level: its grid and its chart')
    ap.add_argument('--accents', help='an accent map (tools/listen.py --json): its grid')
    ap.add_argument('--chart', help='a level ZIP whose chart to print beside the music (with --accents)')
    ap.add_argument('--bpm', type=float)
    ap.add_argument('--offset', type=float, default=0.0)
    ap.add_argument('--downbeat', type=int, default=0)
    ap.add_argument('--bars', nargs=2, type=int, metavar=('FIRST', 'LAST'))
    args = ap.parse_args(argv)
    notes = json.loads(Path(args.notes).read_text())
    events = None
    if args.track:
        events, info, grid = cp.read_track(args.track)
        cp.actions(events, grid)            # sets each event's beat on the grid
    elif args.accents:
        acc = json.loads(Path(args.accents).read_text())
        grid = cp.Grid.regular(acc['bpm'], acc['offset'], acc['duration'], args.downbeat, acc.get('drift') or ())
        if args.chart:
            events, _ = cp.read_zip(args.chart)
            cp.actions(events, grid)
    elif args.bpm:
        duration = max([e[0] for v in notes.get('drums', {}).values() for e in v] or [300]) + 4
        grid = cp.Grid.regular(args.bpm, args.offset, duration, args.downbeat)
    else:
        ap.error('give --track, --accents or --bpm')
    first, last = (args.bars or (None, None))
    print('\n'.join(sheet(notes, grid, events, first, last)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
