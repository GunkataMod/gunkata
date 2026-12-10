"""Find recurring figures for a designer and listener to review.

python3 -m gunkata hear motifs --accents local-scenes/song.accents.json --notes local-scenes/song.notes.json -o local-scenes/song.motifs.csv

Notes and slow gestures become events on the bar grid.
Tokens collect events at a step and pitch across stems.
Periodic chains allow at most one missing period.
Contrast compares the chain with the other bars in its span.
Adjacent shadow steps are suppressed when exact evidence explains them better.
Chains with matching periods and phases form figures.
Statements include predicted gaps; confidence counts independent sources.
The finder over-reports by design, and timing may be a sixteenth late.
It does not hear timbre: run stabs.py (hear stabs) on the audio for horn and brass hits, and pin
what both miss by ear with tools/ear_clip.py.
"""
import csv
from dataclasses import dataclass
from pathlib import Path

from tools.score_sheet import NOTE_NAMES
from .song_map import bar_grid, step_of


@dataclass
class Statement:
    bar: int
    beat: float
    time: float
    evidence: list


@dataclass
class Motif:
    name: str
    period_bars: int
    steps: list
    pitch_classes: list
    stems: list
    statements: list
    bars: list
    confidence: str
    contrast: float
    description: str


def _events(grid, notes, gestures, amp):
    """Collect note and gesture evidence on the bar grid."""
    events = {}
    for stem, entries in sorted(notes['notes'].items()):
        for e in entries:
            if e[3] < amp:
                continue
            for bar in grid:
                step = step_of(e[0], bar)
                if step is not None:
                    pitch = NOTE_NAMES[int(e[2]) % 12]
                    events.setdefault((bar['bar'], step, pitch), set()).add(f'{stem}:{pitch}')
                    break
    for stem, info in sorted((gestures or {}).get('stems', {}).items()):
        for g in info.get('gestures', []):
            if g['kind'] in ('swell', 'sweep'):
                step = int(round(g['beat'] * 4))
                if 0 <= step < 16:
                    events.setdefault((g['bar'] + 1, step, '*'), set()).add(f"gesture {stem} {g['kind']}")
    return events


def _evidence(events, bar, token):
    """Use adjacent steps only when the exact step has no evidence."""
    step, pitch = token
    exact = events.get((bar, step, pitch), set())
    if exact:
        return exact
    return events.get((bar, step - 1, pitch), set()) | events.get((bar, step + 1, pitch), set())


def _chains(grid, events, periods, min_statements, min_contrast):
    """Find contrasting periodic chains for each token."""
    tokens = sorted({(s, p) for _, s, p in events})
    numbers = [b['bar'] for b in grid]
    chains = []
    for token in tokens:
        possible = []
        for period in sorted(set(periods)):
            if period <= 1:
                continue  # no other bars exist against which to establish contrast
            for phase in range(period):
                hits = [b for b in numbers if b % period == phase and _evidence(events, b, token)]
                groups = []
                for b in hits:
                    if (not groups or b - groups[-1][-1] > 2 * period
                            or (b - groups[-1][-1] == 2 * period
                                and any(y - x == 2 * period for x, y in zip(groups[-1], groups[-1][1:])))):
                        groups.append([b])
                    else:
                        groups[-1].append(b)
                for group in groups:
                    if len(group) < min_statements:
                        continue
                    span = list(range(group[0], group[-1] + 1, period))
                    others = [b for b in numbers if group[0] <= b <= group[-1] and b % period != phase]
                    contrast = len(group) / len(span) - sum(bool(_evidence(events, b, token)) for b in others) / len(others)
                    if contrast >= min_contrast:
                        possible.append(dict(token=token, period=period, phase=phase, hits=set(group), bars=set(span), contrast=contrast))
        # A broader chain wins over a subset; equal hits prefer contrast then period.
        possible.sort(key=lambda c: (-len(c['hits']), -c['contrast'], -c['period'], min(c['hits'])))
        kept = []
        for c in possible:
            if not any(c['hits'] <= k['hits'] for k in kept):
                kept.append(c)
        chains.extend(kept)
    return chains


def _suppress_shadows(chains, events):
    """Remove adjacent chains explained by a better exact step."""
    # Suppress adjacent shadow tokens whose recurrence is explained by a better exact step.
    def exact_count(c):
        step, pitch = c['token']
        return sum(bool(events.get((b, step, pitch))) for b in c['hits'])
    chains = [c for c in chains if not any(
        d is not c and d['period'] == c['period'] and d['phase'] == c['phase']
        and d['token'][1] == c['token'][1] and abs(d['token'][0] - c['token'][0]) == 1
        and c['hits'] <= d['hits'] and exact_count(d) > exact_count(c) for d in chains)]
    return chains


def _figures(chains):
    """Group chains with matching periods, phases and bars."""
    chains.sort(key=lambda c: (c['period'], c['phase'], min(c['bars']), c['token']))
    figures = []
    for chain in chains:
        match = next((f for f in figures if f[0]['period'] == chain['period'] and f[0]['phase'] == chain['phase']
                      and len(f[0]['hits'] & chain['hits']) / len(f[0]['hits'] | chain['hits']) >= .75
                      and all(x['token'][0] != chain['token'][0] for x in f)), None)
        if match is None:
            figures.append([chain])
        else:
            match.append(chain)
    return figures


def _motif(figure, by_bar, events):
    """Build timed statements and a description for one figure."""
    figure.sort(key=lambda c: c['token'])
    bars = sorted(set().union(*(c['bars'] for c in figure)))
    statements = []
    stems = set()
    for bar in bars:
        for c in figure:
            step, pitch = c['token']
            ev = sorted(_evidence(events, bar, c['token'])) if bar in c['hits'] else []
            stems.update(x.split(':')[0] if ':' in x else x.split()[1] for x in ev)
            window = by_bar[bar]
            statements.append(Statement(bar, 1 + step / 4, round(window['start'] + step * (window['end'] - window['start']) / 16, 3), ev))
    confidence = 'sure' if sum(len(s.evidence) >= 2 for s in statements) * 2 >= len(statements) else 'guess'
    contrast = sum(c['contrast'] for c in figure) / len(figure)
    beats = ', '.join(f'{1 + c["token"][0] / 4:g}' for c in figure)
    pitches = ', '.join(c['token'][1] for c in figure)
    period = figure[0]['period']
    heard = len({s.bar for s in statements if s.evidence})
    desc = (f"{pitches} on beat{'s' if len(figure) > 1 else ''} {beats}, every {period} bars from bar {bars[0]} "
            f"to {bars[-1]}, heard in {heard} of those {len(bars)} bars")
    if len(bars) <= 8:
        desc += f" (bars {', '.join(map(str, bars))})"
    late_beats = sorted({1 + c['token'][0] / 4 for c in figure if c['token'][0] % 2})
    if late_beats:
        beats_text = ', '.join(f'{beat:g}' for beat in late_beats)
        desc += (f" (heard a sixteenth late on beat{'s' if len(late_beats) > 1 else ''} {beats_text}: "
                 "a slow attack may belong a sixteenth earlier)")
    desc += '.'
    return Motif('', period, [c['token'][0] for c in figure], [c['token'][1] for c in figure],
                        sorted(stems), statements, bars, confidence, contrast, desc)


def find_motifs(accents, notes, gestures=None, *, amp=.25, periods=(1, 2, 4, 8, 16),
                min_statements=3, min_contrast=.35, max_motifs=12):
    if not notes or not notes.get('notes'):
        return []
    grid = bar_grid(accents)
    events = _events(grid, notes, gestures, amp)
    chains = _chains(grid, events, periods, min_statements, min_contrast)
    figures = _figures(_suppress_shadows(chains, events))
    by_bar = {b['bar']: b for b in grid}
    result = [_motif(figure, by_bar, events) for figure in figures]
    result.sort(key=lambda m: (-len(m.bars) * m.contrast, m.statements[0].time, m.steps, m.pitch_classes))
    result = result[:max_motifs]
    result.sort(key=lambda m: (m.statements[0].time, m.steps, m.pitch_classes))
    for i, motif in enumerate(result, 1):
        motif.name = f'M{i}'
    return result


def write_csv(motifs, path):
    columns = ['motif', 'bar', 'beat', 'time_s', 'step_of_figure', 'confidence', 'source', 'status', 'answer', 'note']
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        for m in motifs:
            for i, s in enumerate(m.statements):
                w.writerow(dict(motif=m.name, bar=s.bar, beat=f'{s.beat:g}', time_s=round(s.time, 3),
                                step_of_figure=i % len(m.steps) + 1, confidence=m.confidence,
                                source='+'.join(s.evidence), status='heard' if s.evidence else 'predicted',
                                answer='', note=m.description if i == 0 else ''))


def write_markdown(motifs, path):
    lines = ['# Motifs']
    for m in motifs:
        lines += [f'\n## {m.name}\n', m.description, f"Period: {m.period_bars} bars; beats: {', '.join(f'{1 + s / 4:g}' for s in m.steps)}; confidence: {m.confidence}; contrast: {m.contrast:.2f}; stems: {', '.join(m.stems)}.",
                  '\n| bar | beat | seconds | evidence |', '| --- | --- | --- | --- |']
        lines += [f"| {s.bar} | {s.beat:g} | {s.time:.2f} | {', '.join(s.evidence) if s.evidence else 'predicted'} |" for s in m.statements]
    lines += ['\n## How to use this\n', 'This list over-reports. Play the person the clip from tools/ear_clip.py and mark statements confirmed or rejected in motifs.csv. Pin a motif the person names that is missing by ear with layer clips.']
    lines.append('Slow-attack sounds such as horns, swells and pads can be detected late; the ear decides their timing and which apparent recurrences belong together. Figures that notes miss can be in the stab list (hear stabs); what both miss is found by ear.')
    Path(path).write_text('\n'.join(lines) + '\n', encoding='utf-8')
