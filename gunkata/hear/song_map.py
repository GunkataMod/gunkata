"""Make a bar-by-bar map for a designer and listener to review.

python3 -m gunkata hear map --accents local-scenes/song.accents.json -o local-scenes/song.map.csv
"""
import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np
from tools import score_sheet

COLUMNS = ['bar', 'time_s', 'loudness_db', 'loudness_class', 'drums_listen', 'drums_notes',
           'bass', 'lead', 'lead_stem', 'lead_motif', 'tension', 'section_letter', 'voice',
           'events', 'slow_gestures']
STEMS = ('other', 'vocals', 'guitar', 'piano', 'bass', 'mix')


def load_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


GUESS_WARNING = ("Sections are a guess from loudness and drum changes: the music's own section letters "
                 "did not divide the song. Check the boundaries by ear.")


def load_map(path):
    """Read and validate a saved song map."""
    try:
        data = load_json(path)
        if not isinstance(data, dict) or not isinstance(data['bpm'], (int, float)):
            raise ValueError()
        if not isinstance(data['grid'], list) or not isinstance(data['rows'], list):
            raise ValueError()
        if not isinstance(data['sections'], list) or not isinstance(data['loud_ref_db'], (int, float)):
            raise ValueError()
        for row in data['rows']:
            if not isinstance(row['bar'], int) or not isinstance(row['loudness_db'], (int, float)):
                raise ValueError()
        for bar in data['grid']:
            bar['bar'], bar['start'], bar['end']
        for section in data['sections']:
            section['first'], section['last'], section['letter']
        return data
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError('Not a valid song map JSON file.') from exc


def guessed_sections(rows):
    """Split a single section on sustained loudness or drum changes."""
    drums = [any(c in r['drums_listen'] for c in 'KB') for r in rows]
    loud = [r['loudness_class'] for r in rows]
    cuts = [0]
    for i in range(1, len(rows)):
        loud_change = loud[i] != loud[i - 1] and len(loud[i:i + 4]) == 4 and len(set(loud[i:i + 4])) == 1
        drum_change = (i >= 2 and drums[i] != drums[i - 1] and drums[i - 1] == drums[i - 2]
                       and len(drums[i:i + 4]) == 4 and len(set(drums[i:i + 4])) == 1)
        if loud_change or drum_change:
            cuts.append(i)
    cuts.append(len(rows))
    spans = []
    for start, end in zip(cuts, cuts[1:]):
        if end - start < 8 and spans:
            spans[-1][1] = end
        else:
            spans.append([start, end])
    if len(spans) > 1 and spans[0][1] - spans[0][0] < 8:
        spans[1][0] = 0
        spans.pop(0)
    letters = {}
    sections = []
    for start, end in spans:
        level = Counter(loud[start:end]).most_common(1)[0][0]
        drum = Counter(drums[start:end]).most_common(1)[0][0]
        signature = (level, drum)
        if signature not in letters:
            letters[signature] = chr(ord('A') + len(letters))
        letter = letters[signature]
        for row in rows[start:end]:
            row['section_letter'] = letter
        if sections and sections[-1]['letter'] == letter:
            sections[-1]['last'] = rows[end - 1]['bar']
        else:
            sections.append(dict(letter=letter, first=rows[start]['bar'], last=rows[end - 1]['bar'], loudness=level))
    return sections


def bar_grid(accents):
    bars = accents['bars']
    return [{'bar': b['bar'], 'start': b['time'],
             'end': bars[i + 1]['time'] if i + 1 < len(bars) else b['time'] + 240 / accents['bpm'],
             'beat0': b['beat']} for i, b in enumerate(bars)]


def step_of(t, bar):
    width = (bar['end'] - bar['start']) / 16
    if not bar['start'] - width / 2 <= t < bar['end'] - width / 2:
        return None
    return int((t - bar['start']) / width + .5)


def _line(events, mark='x'):
    cells = ['.'] * 16
    for step, *_ in events:
        cells[step] = mark
    return ''.join(cells)


def song_map(accents, notes=None, gestures=None, amp=None, vel=.3, min_section_bars=2, salience=None):
    grid = bar_grid(accents)
    levels = [b['level'] for b in accents['bars']]
    ref = float(np.percentile(levels, 95)) if levels else 0.0
    rows, data = [], []
    for b, window in zip(accents['bars'], grid):
        melodic = {}
        if notes is not None:
            for stem, events in notes.get('notes', {}).items():
                threshold = amp if amp is not None else (.35 if stem == 'bass' else .4)
                melodic[stem] = [(s, int(e[2]), e[3]) for e in events if e[3] >= threshold
                                 for s in [step_of(e[0], window)] if s is not None]
        bass = melodic.get('bass', [])
        candidates = [s for s in STEMS[:4] if melodic.get(s)]
        lead = max(candidates, key=lambda s: (len(melodic[s]), sum(e[2] for e in melodic[s]))) if candidates else ''
        drums = ''
        if notes is not None and 'drums' in notes:
            cells = [set() for _ in range(16)]
            for name, mark in [('kick', 'K'), ('snare', 'S'), ('tom', 't'), ('cymbal', 'c'), ('hihat', 'h')]:
                for e in notes['drums'].get(name, []):
                    s = step_of(e[0], window)
                    if s is not None and e[1] >= vel:
                        cells[s].add(mark)
            drums = ''.join('B' if {'K', 'S'} <= c else next((x for x in 'KStch' if x in c), '.') for c in cells)
        voice_events = [(s,) for e in (notes or {}).get('words', []) for s in [step_of(e[0], window)] if s is not None]
        voice = _line(voice_events, 'v') if notes is not None and 'words' in notes else ''
        slow = []
        for stem in STEMS:
            gs = [g for g in (gestures or {}).get('stems', {}).get(stem, {}).get('gestures', []) if g['bar'] + 1 == b['bar']]
            if gs:
                gs.sort(key=lambda g: (g['beat'], g['kind']))
                slow.append(stem + ': ' + ', '.join(f"{g['kind']}@{g['beat'] + 1:g}{'*' if g.get('recurs') else ''} ({g['size']:g})" for g in gs))
        level = b['level']
        rows.append(dict(bar=b['bar'], time_s=round(b['time'], 2), loudness_db=level,
                         loudness_class='quiet' if level < ref - 9 else 'loud' if level >= ref - 4 else 'mid',
                         drums_listen=b.get('pattern', ''), drums_notes=drums,
                         bass=_line(bass) if notes is not None and 'bass' in melodic else '',
                         lead=_line(melodic[lead]) if lead else '', lead_stem=lead, lead_motif='',
                         tension='', section_letter='', voice=voice, events='; '.join(b.get('notes', [])),
                         slow_gestures=' | '.join(slow)))
        data.append((bass, melodic.get(lead, []), sum(len(x) for x in melodic.values())))
    motifs = score_sheet.motif_letters([score_sheet.motif_signature([(e[0], e[1]) for e in lead]) for _, lead, _ in data])
    tensions = score_sheet.tension(levels, [sum(c != '.' for c in r['drums_notes']) for r in rows], [d[2] for d in data])
    vectors = [[max(0, r['loudness_db'] + 30) / 30, r['drums_notes'].count('K') / 4,
                r['drums_notes'].count('S') / 4, min(1, r['drums_notes'].count('h') / 8),
                min(1, len(d[0]) / 8), min(1, len(d[1]) / 8), min(1, r['voice'].count('v') / 6)] for r, d in zip(rows, data)]
    for r, m, t, s in zip(rows, motifs, tensions, score_sheet.sections(vectors)):
        r.update(lead_motif=m.strip(), tension=t, section_letter=s)
    returns = []
    run = 0
    for i, r in enumerate(rows):
        if any(c in r['drums_listen'] for c in 'KB'):
            if run >= 2:
                returns.append((run, i))
            run = 0
        else:
            run += 1
    longest = max((n for n, _ in returns), default=0)
    big = {i for n, i in returns if n == longest} | {i for i in range(1, len(rows)) if levels[i] - levels[i-1] >= 4}
    for i in big:
        rows[i]['events'] = '; '.join(filter(None, [rows[i]['events'], 'big moment']))
    sections = []
    for r in rows:
        if not sections or sections[-1]['letter'] != r['section_letter']:
            sections.append(dict(letter=r['section_letter'], first=r['bar'], last=r['bar'], loudness=''))
        sections[-1]['last'] = r['bar']
    i = 0
    while len(sections) > 1 and i < len(sections):
        section = sections[i]
        if section['last'] - section['first'] + 1 < min_section_bars:
            if i == 0:
                sections[1]['first'] = section['first']
                sections.pop(0)
            else:
                sections[i - 1]['last'] = section['last']
                sections.pop(i)
                i -= 1
        else:
            i += 1
    i = 1
    while i < len(sections):
        if sections[i - 1]['letter'] == sections[i]['letter']:
            sections[i - 1]['last'] = sections[i]['last']
            sections.pop(i)
        else:
            i += 1
    for section in sections:
        section['loudness'] = Counter(r['loudness_class'] for r in rows if section['first'] <= r['bar'] <= section['last']).most_common(1)[0][0]
    # Fewer than one section in 32 bars: the letters did not divide the song (one or two letters for a whole song).
    guessed = len(rows) >= 16 and len(sections) < max(2, len(rows) / 32)
    if guessed:
        letters = [r['section_letter'] for r in rows]
        found = guessed_sections(rows)
        guessed = len(found) > len(sections)
        if guessed:
            sections = found
        else:
            for r, letter in zip(rows, letters):
                r['section_letter'] = letter
    columns = COLUMNS
    if salience is not None:
        columns = COLUMNS + ['salience']
        for r, window in zip(rows, grid):
            r['salience'] = salience_line(salience, window)
    return dict(sections_guessed=guessed, bpm=accents['bpm'], offset=accents['offset'], downbeat=grid[0]['beat0'] if grid else 0,
                loud_ref_db=ref, columns=columns, rows=rows, sections=sections,
                notes_present=notes is not None, gestures_present=gestures is not None, grid=grid)


def salience_line(found, window):
    """16 cells of a salience result (hear salience) in one bar: '#' a pick, '+' the song's top quarter."""
    cells = ['.'] * 16
    for c in found['cells']:
        step = step_of(c['t'], window)
        if step is not None and step < 16:
            mark = '#' if c['pick'] else '+' if c['pct'] >= 75 else '.'
            if mark == '#' or cells[step] == '.':
                cells[step] = mark
    return ''.join(cells)


def write_csv(found, path):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=found['columns'])
        writer.writeheader()
        writer.writerows(found['rows'])


def write_markdown(found, path):
    lines = [f"# Song map\n\nBPM {found['bpm']:g}; offset {found['offset']:g} s; downbeat {found['downbeat']}; loud reference {found['loud_ref_db']:.2f} dB.",
             'Notes: ' + ('present.' if found['notes_present'] else 'absent; the motif table cannot be made from this map alone.'),
             'Gestures: ' + ('present.' if found['gestures_present'] else 'absent; slow gestures are unavailable.'),
             '\n| letter | bars | seconds | loudness |', '| --- | --- | --- | --- |']
    if found.get('sections_guessed'):
        lines.insert(1, GUESS_WARNING)
    by_bar = {b['bar']: b for b in found['grid']}
    for s in found['sections']:
        lines.append(f"| {s['letter']} | {s['first']}-{s['last']} | {by_bar[s['first']]['start']:.2f}-{by_bar[s['last']]['end']:.2f} | {s['loudness']} |")
    lines += ['\n| ' + ' | '.join(found['columns']) + ' |', '| ' + ' | '.join(['---'] * len(found['columns'])) + ' |']
    for r in found['rows']:
        lines.append('| ' + ' | '.join(str(r[c]).replace('|', r'\|') for c in found['columns']) + ' |')
    explanations = [
        'Bar is the 1-based bar number', 'Time is the bar start in seconds',
        'Loudness is the bar level in dB',
        f"Loudness class is quiet below {found['loud_ref_db'] - 9:.2f} dB, loud at or above {found['loud_ref_db'] - 4:.2f} dB, and mid between; the 95th-percentile reference is {found['loud_ref_db']:.2f} dB",
        'Drums listen uses 16 cells: K is kick, S snare, B both, m a tune note without either drum and . no event',
        'Drums notes uses 16 cells: K is kick, S snare, B both, t tom, c cymbal, h hi-hat and . no hit',
        'Bass uses 16 cells with x for a note onset and . for none',
        'Lead uses 16 cells with x for a note onset and . for none',
        'Lead stem is the melodic stem with the most qualifying notes',
        'Lead motif labels the lead rhythm and interval figure', 'Tension is a relative score from 0 to 9',
        'Section letter labels the bar; a repeated letter marks a return',
        'Voice uses 16 cells with v for a syllable start and . for none',
        'Events lists accent-map notes and big moments',
        'Slow gestures are grouped by stem, with 1-based beats and * when the gesture recurs in the next bar',
        'Salience uses 16 cells: # a pick of the proposal map (hear salience, the built-in rate across the whole song), '
        '+ in the song\'s top quarter, . neither; a proposal, read before the identity is chosen',
    ]
    lines.append('\n## Legend\n')
    lines += [f'- **{c}**: {e}.' for c, e in zip(found['columns'], explanations)]
    Path(path).write_text('\n'.join(lines) + '\n', encoding='utf-8')
