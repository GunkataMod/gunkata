"""Find stabs in the audio: horn hits, a brass "dun dun dun", pitched hits the drum map does not show.

python3 -m gunkata hear stabs --accents local-scenes/song.accents.json --audio local-scenes/song.wav \
    [--stems local-scenes/separated/htdemucs/song] -o local-scenes/song.stabs.csv --markdown local-scenes/song.stabs.md

The note-based finder (motifs.py) reads note onsets, so it misses a sound whose notes are no stronger than
the notes on the same beats of the bars around it. This finder reads the audio:

1. Sources: the mix (with a harmonic mask that quiets the drums) and, given a Demucs folder, its 'other'
   (a six-stem folder's guitar and piano are added back in) and 'bass'. Vocals are the note finder's.
2. Every sixteenth of every bar is a cell. Two scores, each averaged over the sources (and, for onsets, a low,
   a middle and a high band) and given as a robust z against the whole song:
   - onset: new held partials starting there, less the median at the same sixteenth in the bars one to
     three either side. Each onset peak counts for the cell nearest it, which also times the statement;
   - entry: the energy, band by band, that the cell's sound adds over its most similar neighbour at that
     sixteenth in the fifth of a second after it: a new timbre entering, as a horn over a riff that plays
     the same rhythm. Placed only to the sixteenth (a sustained sound adds energy for as long as it rings).
3. A chain is one sixteenth scoring at least the threshold every 4, 8 or 16 bars, at least three times, in at
   least 70% of the bars of its span, with a sound more like its own statements than like its neighbours.
   Chains at one period and phase that share a sixteenth or half their bars form a figure (S1, S2...).
4. Contrast cannot find a figure that is the whole passage, as an intro of brass stabs with no drums. For every
   run of two or more bars where the accent map has no kick or snare, the strongest onsets of the run are
   listed (D1, D2...): nothing in the drum map answers them.

It over-reports and does not know which sound a listener follows; every figure goes to the ear check
(docs/hearing.md). Measured limits are in that guide: a stab on the same sixteenth as a riff note in the bars
around it, differing only in pitch, is not found. Only numpy and scipy are needed; ffmpeg decodes the audio.
"""
import subprocess
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, median_filter

from .motifs import Motif, Statement
from .song_map import bar_grid

SR = 22050
NFFT = 2048
HOP = 256
BANDS = (('low', 40, 300), ('mid', 300, 1200), ('high', 1200, 4000))
NEIGHBOURS = (-3, -2, -1, 1, 2, 3)
THRESHOLD = 2.0
QUIET_DB = 20
ENTRY_DB = 2.0  # a new sound adds at least this much, averaged over 24 bands, over its closest neighbour


def decode(path, sr=SR):
    """Decode any audio file to mono float32 with ffmpeg."""
    result = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'f32le', '-ac', '1',
                             '-ar', str(sr), 'pipe:1'], check=True, stdout=subprocess.PIPE,
                            stdin=subprocess.DEVNULL)
    return np.frombuffer(result.stdout, dtype='<f4').copy()


def _spectrogram(x, sr):
    """Magnitude STFT 40-4000 Hz, frame times at window centres."""
    x = np.asarray(x, np.float32)
    if len(x) < NFFT:
        x = np.pad(x, (0, NFFT - len(x)))
    window = np.hanning(NFFT).astype(np.float32)
    frames = 1 + (len(x) - NFFT) // HOP
    freqs = np.fft.rfftfreq(NFFT, 1 / sr)
    keep = (freqs >= 40) & (freqs <= 4000)
    out = np.empty((frames, int(keep.sum())), np.float32)
    for a in range(0, frames, 4000):
        idx = np.arange(NFFT)[None, :] + HOP * np.arange(a, min(frames, a + 4000))[:, None]
        out[a:a + len(idx)] = np.abs(np.fft.rfft(x[idx] * window, axis=1))[:, keep]
    times = (np.arange(frames) * HOP + NFFT / 2) / sr
    return out, times, freqs[keep]


def _harmonic(S):
    """Soft harmonic mask: keep what is steady over 0.2 s more than what is broad in frequency."""
    across_time = median_filter(S, size=(17, 1))
    across_freq = median_filter(S, size=(1, 9))
    return S * across_time ** 2 / (across_time ** 2 + across_freq ** 2 + 1e-12)


def _onset_novelty(L, dt, sr):
    """New held partials at each frame: the mean of the frames wholly after it over the max of those wholly before."""
    n = len(L)
    half = max(1, int(round(NFFT / 2 / sr / dt)))
    after_n, back = 4, 6
    if n <= 2 * half + after_n + back:
        return np.zeros(n)
    ref = maximum_filter1d(L, 3, axis=1)  # a partial that moves by one bin is not new
    cs = np.cumsum(np.vstack([np.zeros((1, L.shape[1]), L.dtype), L]), axis=0)
    after = np.full_like(L, np.nan)
    after[:n - after_n + 1] = (cs[after_n:] - cs[:n - after_n + 1]) / after_n
    centred = maximum_filter1d(ref, back, axis=0)
    before = np.full_like(L, np.nan)
    k = (back - 1) // 2
    before[back - 1:] = centred[back - 1 - k:n - k]
    a = np.full_like(L, np.nan)
    b = np.full_like(L, np.nan)
    a[:n - half] = after[half:]
    b[half:] = before[:n - half]
    return np.nan_to_num(np.maximum(a - b, 0)).sum(axis=1)


def _mel(freqs, n=24, fmin=40, fmax=4000):
    m = lambda f: 2595 * np.log10(1 + f / 700)
    pts = 700 * (10 ** (np.linspace(m(fmin), m(fmax), n + 2) / 2595) - 1)
    fb = np.zeros((n, len(freqs)), np.float32)
    for i in range(n):
        lo, c, hi = pts[i:i + 3]
        fb[i] = np.clip(np.minimum((freqs - lo) / (c - lo), (hi - freqs) / (hi - c)), 0, None)
    return fb


def _robust_z(v):
    v = np.asarray(v, float)
    med = np.median(v)
    # Most cells add nothing, so the median deviation can be zero: the upper decile sets a floor.
    scale = max(np.median(np.abs(v - med)) * 1.4826, (np.percentile(v, 90) - med) / 1.2816, 1e-6)
    return (v - med) / scale


def cell_evidence(x, cell_times, sr=SR, harmonic=False):
    """Onset novelty per band at each cell (with the offset of its peak) and the sound after each cell."""
    S, times, freqs = _spectrogram(x, sr)
    if harmonic:
        S = _harmonic(S)
    dt = HOP / sr
    L = 20 * np.log10(S + 1e-9)
    L = np.maximum(L, L.max() - 70)
    # Each onset peak belongs to the cell nearest it.
    edges = (cell_times[1:] + cell_times[:-1]) / 2
    centre = np.clip(np.searchsorted(times, cell_times), 0, len(times) - 1)
    onset, offset = {}, {}
    for name, lo, hi in BANDS:
        sel = (freqs >= lo) & (freqs < hi)
        nov = _onset_novelty(L[:, sel], dt, sr)
        peaks = np.flatnonzero((nov > 0) & (nov == maximum_filter1d(nov, 5)))
        values = nov[centre].astype(float)
        offs = np.zeros(len(cell_times))
        owner = np.searchsorted(edges, times[peaks])
        for p, c in zip(peaks, owner):
            if nov[p] > values[c]:
                values[c] = nov[p]
                offs[c] = times[p] - cell_times[c]
        onset[name], offset[name] = values, offs
    mel = 10 * np.log10((S.astype(np.float64) ** 2) @ _mel(freqs).T + 1e-10)
    mel = np.maximum(mel, mel.max() - 80)
    cs = np.cumsum(np.vstack([np.zeros((1, mel.shape[1])), mel]), axis=0)
    # From when the analysis window is half past the cell, for about a fifth of a second.
    a = np.clip(np.searchsorted(times, cell_times + NFFT / 4 / sr), 0, len(mel) - 1)
    b = np.maximum(np.clip(np.searchsorted(times, cell_times + .22), 1, len(mel)), a + 1)
    after = (cs[b] - cs[a]) / (b - a)[:, None]
    level = 10 * np.log10((10 ** (after / 10)).sum(axis=1))
    return dict(onset=onset, offset=offset, after=after, level=level)


def _neighbours(v, n_bars):
    """The same sixteenth in the bars one to three either side: (len(NEIGHBOURS), bars, 16, ...)."""
    out = np.full((len(NEIGHBOURS),) + v.shape, np.nan)
    for k, o in enumerate(NEIGHBOURS):
        lo, hi = max(0, -o), min(n_bars, n_bars - o)
        out[k, lo:hi] = v[lo + o:hi + o]
    return out


def _scaled(d):
    """Divide by the 90th percentile of the magnitude, so sources and bands weigh alike when averaged."""
    return d / (np.percentile(np.abs(d), 90) + 1e-9)


def standout(evidences, n_bars, quiet_db=QUIET_DB):
    """Two scores per cell, each a robust z against the whole song, averaged over the sources and bands.

    onset: how much more the cell's onset gains than the onsets at the same sixteenth in the bars around it.
    entry: the energy the cell's sound adds over its most similar neighbour at the same sixteenth.
    A cell more than quiet_db below its source's loud level counts as nothing in that source, and a cell that adds
    less than ENTRY_DB over its closest neighbour has no entry."""
    onsets, entries, loudest = [], [], 0
    for ev in evidences:
        audible = (ev['level'] >= np.percentile(ev['level'], 95) - quiet_db).reshape(n_bars, 16)
        for values in ev['onset'].values():
            v = np.log1p(values).reshape(n_bars, 16)
            d = _scaled(v - np.nanmedian(_neighbours(v, n_bars), axis=0))
            onsets.append(np.where(audible, d, np.minimum(d, 0)))
        spec = ev['after'].reshape(n_bars, 16, -1)
        added = np.nan_to_num(np.nanmin(np.maximum(spec[None] - _neighbours(spec, n_bars), 0).mean(axis=3), axis=0))
        entries.append(np.where(audible, _scaled(added), 0))
        loudest = np.maximum(loudest, np.where(audible, added, 0))
    entry = _robust_z(np.mean(entries, axis=0).ravel())
    return {'onset': _robust_z(np.mean(onsets, axis=0).ravel()),
            'entry': np.where(np.ravel(loudest) >= ENTRY_DB, entry, np.minimum(entry, 0))}


def _chains(score, spec, bar_numbers, periods, threshold, min_statements, min_share=.7):
    """Chains of standout cells at one sixteenth every period bars, one gap allowed, the same sound each time."""
    n_bars = len(bar_numbers)
    score = score.reshape(n_bars, 16)
    spec = spec.reshape(n_bars, 16, -1)
    hit = score >= threshold
    found = []
    for period in periods:
        for phase in range(period):
            rows = [i for i in range(n_bars) if bar_numbers[i] % period == phase]
            for step in range(16):
                group = []
                for i in rows:
                    if not hit[i, step]:
                        continue
                    if group and bar_numbers[i] - bar_numbers[group[-1]] > 2 * period:
                        found.append((period, phase, step, group))
                        group = []
                    group.append(i)
                if group:
                    found.append((period, phase, step, group))
    kept = []
    for period, phase, step, group in found:
        if len(group) < min_statements:
            continue
        span = set(range(bar_numbers[group[0]], bar_numbers[group[-1]] + 1, period))
        if len(group) < min_share * len(span):
            continue
        vecs = spec[group, step]
        inner = np.median([np.abs(a - b).mean() for j, a in enumerate(vecs) for b in vecs[j + 1:]])
        outer = [np.abs(spec[i, step] - spec[i + o, step]).mean()
                 for i in group for o in NEIGHBOURS if 0 <= i + o < n_bars]
        if inner > np.median(outer):
            continue
        kept.append(dict(period=period, phase=phase, step=step, bars={bar_numbers[i] for i in group}, span=span,
                         strength=float(np.mean(score[group, step]))))
    return kept


def _figures(chains):
    """Group chains into figures: shortest period first, best supported first.

    A chain whose statements (to a sixteenth either way) are mostly statements of a figure on a compatible
    lattice of bars adds its evidence there. Otherwise it joins the figure at its own period and phase that
    has the same sixteenth or shares half its bars, or starts a figure.
    """
    chains = sorted(chains, key=lambda c: (c['period'], -len(c['bars']) * c['strength']))
    figures = []
    for c in chains:
        own = [(b, c['step']) for b in c['bars']]
        host, covered = None, []
        for f in figures:
            if c['period'] % f['period'] or c['phase'] % f['period'] != f['phase']:
                continue
            hits = [(b, a['step']) for b, s in own for a in f['anchors'] if abs(a['step'] - s) <= 1 and b in a['bars']]
            need = .5 if f['period'] == c['period'] else .75
            if len({h[0] for h in hits}) >= need * len(own) and len(hits) > len(covered):
                host, covered = f, hits
        if host is not None:
            for cell in covered:
                host['evidence'].setdefault(cell, set()).add((c['source'], c['kind'], c['strength']))
            continue
        f = next((f for f in figures if f['period'] == c['period'] and f['phase'] == c['phase'] and any(
            a['step'] == c['step'] or len(a['bars'] & c['bars']) >= .5 * min(len(a['bars']), len(c['bars']))
            for a in f['anchors'])), None)
        if f is None:
            f = dict(period=c['period'], phase=c['phase'], anchors=[], evidence={})
            figures.append(f)
        f['anchors'].append(c)
        for cell in own:
            f['evidence'].setdefault(cell, set()).add((c['source'], c['kind'], c['strength']))
    return figures


def _collapse(cells):
    """One sound per run of neighbouring sixteenths, which is one onset placed a sixteenth early or late.
    The best supported sixteenth of each run is kept, with the evidence of the rest."""
    support, onset = {}, {}
    for (bar, step), ev in cells.items():
        support[step] = support.get(step, 0) + sum(e[2] * (1.5 if e[1].startswith('onset') else 1) for e in ev)
        onset[step] = onset.get(step, False) or any(e[1].startswith('onset') for e in ev)
    runs, run = [], []
    for s in sorted(support):
        if run and s - run[-1] > 1:
            runs.append(run)
            run = []
        run.append(s)
    if run:
        runs.append(run)
    keep = {s: max(r, key=lambda x: (support[x], onset[x])) for r in runs for s in r}
    out = {}
    for (bar, step), ev in cells.items():
        out.setdefault((bar, keep[step]), set()).update(ev)
    return out


def find_stabs(accents, sources, *, periods=(4, 8, 16), threshold=THRESHOLD, min_statements=3, max_figures=16,
               drumless=True):
    """sources maps a source name ('mix', 'other', 'bass') to mono audio at SR.

    Returns Motif objects: recurring stabs named S1, S2... and, with drumless=True, the strongest onsets of each
    passage the accent map shows no kick or snare in, named D1, D2..."""
    grid = bar_grid(accents)
    if not grid or not sources:
        return []
    bar_numbers = [b['bar'] for b in grid]
    n_bars = len(grid)
    cell_times = np.array([b['start'] + s * (b['end'] - b['start']) / 16 for b in grid for s in range(16)])
    names = sorted(sources)
    evidences = [cell_evidence(sources[n], cell_times, harmonic=n == 'mix') for n in names]
    scores = standout(evidences, n_bars)
    spec = np.concatenate([ev['after'] for ev in evidences], axis=1)
    # Time each cell by the onset peak of the source and band that gained most there.
    stacked = np.array([_scaled(np.log1p(ev['onset'][b])) for ev in evidences for b, *_ in BANDS])
    offsets = np.array([ev['offset'][b] for ev in evidences for b, *_ in BANDS])
    timing = offsets[np.argmax(stacked, axis=0), np.arange(len(cell_times))]
    chains = []
    for kind, score in scores.items():
        for c in _chains(score, spec, bar_numbers, periods, threshold, min_statements):
            c.update(source='+'.join(names), kind=kind)
            chains.append(c)
    by_bar = {b['bar']: b for b in grid}
    index = {b: i for i, b in enumerate(bar_numbers)}
    motifs = [_motif(f, by_bar, index, timing) for f in _figures(chains)]
    motifs.sort(key=lambda m: -m.contrast)
    motifs = motifs[:max_figures]
    motifs.sort(key=lambda m: (m.statements[0].time, m.steps))
    for i, m in enumerate(motifs, 1):
        m.name = f'S{i}'
    if drumless:
        found = drumless_hits(accents, grid, stacked.mean(axis=0), timing, cell_times)
        for i, m in enumerate(found, 1):
            m.name = f'D{i}'
        motifs += found
    return motifs


def drumless_hits(accents, grid, onset, timing, cell_times, threshold=THRESHOLD, min_bars=2, per_bar=2):
    """The strongest onsets of each run of bars with no kick or snare in the accent map.

    Contrast with the bars around a stab cannot find a figure that is the whole passage (an intro of brass stabs
    every two bars), yet a listener follows it and the drum map shows nothing there. Each cell is scored against
    the other cells of its run (robust z); at most per_bar a bar are listed, strongest first."""
    n_bars = len(grid)
    onset = np.asarray(onset).reshape(n_bars, 16)
    quiet = [not any(c in (b.get('pattern') or '') for c in 'KSB') for b in accents['bars']]
    motifs, i = [], 0
    while i < n_bars:
        if not quiet[i]:
            i += 1
            continue
        j = i
        while j < n_bars and quiet[j]:
            j += 1
        if j - i >= min_bars:
            z = _robust_z(onset[i:j].ravel()).reshape(j - i, 16)
            statements = []
            for r in range(j - i):
                cells = [s for s in range(16) if z[r, s] >= threshold
                         and not any(0 <= s + d < 16 and z[r, s + d] > z[r, s] for d in (-1, 1))]
                for s in sorted(sorted(cells, key=lambda s: -z[r, s])[:per_bar]):
                    k = (i + r) * 16 + s
                    width = (grid[i + r]['end'] - grid[i + r]['start']) / 16
                    t = cell_times[k] + float(np.clip(timing[k], -width / 2, width / 2))
                    statements.append(Statement(grid[i + r]['bar'], 1 + s / 4, round(t, 3), [f'onset z {z[r, s]:.1f}']))
            if statements:
                first, last = grid[i]['bar'], grid[j - 1]['bar']
                desc = (f"the strongest onsets in bars {first}-{last} ({grid[i]['start']:.1f}-{grid[j - 1]['end']:.1f} s), "
                        f"where the accent map shows no kick or snare: {len(statements)} hits. Nothing in the drum map "
                        "answers them; confirm by ear which ones a listener follows.")
                motifs.append(Motif('', 0, sorted({int((s.beat - 1) * 4) for s in statements}), ['*'],
                                    ['onset'], statements, sorted({s.bar for s in statements}), 'guess',
                                    float(len(statements)), desc))
        i = j
    return motifs


def _motif(f, by_bar, index, timing):
    cells = {}
    for a in f['anchors']:
        for bar in sorted(a['span']):
            cells.setdefault((bar, a['step']), f['evidence'].get((bar, a['step']), set()))
    cells = _collapse(cells)
    steps = sorted({s for _, s in cells})
    bars = sorted({b for b, _ in cells})
    statements, sources, kinds = [], set(), set()
    for (bar, step), ev in sorted(cells.items()):
        window = by_bar[bar]
        width = (window['end'] - window['start']) / 16
        t = window['start'] + step * width
        if any(e[1] == 'onset' for e in ev):
            t += float(np.clip(timing[index[bar] * 16 + step], -width / 2, width / 2))
        for e in ev:
            sources.update(e[0].split('+'))
        kinds.update(e[1] for e in ev)
        statements.append(Statement(bar, 1 + step / 4, round(t, 3), sorted({e[1] for e in ev})))
    heard = [s for s in statements if s.evidence]
    confidence = 'sure' if len(heard) >= .75 * len(statements) and 'onset' in kinds else 'guess'
    # Rank: statements heard, how strongly, and whether onset and entry agree.
    strength = float(np.mean([e[2] for ev in cells.values() for e in ev]))
    rank = len(heard) * min(strength, 10) * (1.5 if kinds == {'onset', 'entry'} else 1)
    beats = ', '.join(f'{1 + s / 4:g}' for s in steps)
    desc = (f"stab on beat{'s' if len(steps) > 1 else ''} {beats}, every {f['period']} bars from bar {bars[0]} "
            f"to {bars[-1]}, heard in {len(heard)} of {len(statements)} statements ({', '.join(sorted(kinds))})")
    if len(bars) <= 8:
        desc += f" (bars {', '.join(map(str, bars))})"
    if kinds == {'entry'}:
        desc += '; a new sound over the bars around it, placed only to the sixteenth'
    desc += '.'
    return Motif('', f['period'], steps, ['*'] * len(steps), sorted(sources), statements, bars,
                 confidence, rank, desc)


def load_sources(audio=None, stems=None):
    """The mix and, from a Demucs folder, 'other' and 'bass'. A six-stem folder's guitar and piano are added back
    into 'other', which is what a four-stem 'other' holds. Vocals are left to the note finder."""
    sources = {}
    if stems:
        folder = Path(stems)
        parts = [decode(folder / f'{n}.wav') for n in ('other', 'guitar', 'piano') if (folder / f'{n}.wav').exists()]
        if parts:
            n = max(len(p) for p in parts)
            sources['other'] = sum(np.pad(p, (0, n - len(p))) for p in parts)
        if (folder / 'bass.wav').exists():
            sources['bass'] = decode(folder / 'bass.wav')
        if not sources:
            raise ValueError(f'no other.wav or bass.wav in {stems}')
    if audio:
        sources['mix'] = decode(audio)
    if not sources:
        raise ValueError('no audio: give --audio, --stems or both')
    return sources


def write_markdown(found, path):
    lines = ['# Stabs', '', 'Read from the audio (gunkata/hear/stabs.py). Every statement is a candidate for the ear check: '
             'play the clip from tools/ear_clip.py and mark each one confirmed or rejected in the CSV.']
    for m in found:
        lines += [f'\n## {m.name}\n', m.description,
                  f"Confidence: {m.confidence}; rank: {m.contrast:.1f}; sources: {', '.join(m.stems)}.",
                  '\n| bar | beat | seconds | evidence |', '| --- | --- | --- | --- |']
        lines += [f"| {s.bar} | {s.beat:g} | {s.time:.2f} | {', '.join(s.evidence) if s.evidence else 'predicted'} |"
                  for s in m.statements]
    lines += ['\n## How to read this\n',
              'S figures recur: one or more sixteenths that stand out from the bars around them every 4, 8 or 16 bars. '
              '`onset` means a new held note starts there; `entry` means a new sound is louder there than in the '
              'bars around it, placed only to the sixteenth. D lists are the strongest onsets of passages with no '
              'kick or snare in the accent map. A sound the person names that is not listed is pinned by ear with '
              'layer clips; it is not guessed.']
    Path(path).write_text('\n'.join(lines) + '\n', encoding='utf-8')
