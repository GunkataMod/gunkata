"""Render a person's one-page view of a paper design."""
from collections import Counter
import re

from gunkata import reference
from .cli import PLACEHOLDERS


def _time(seconds):
    """Format a song time as minutes and seconds."""
    seconds = max(0, round(seconds))
    return f'{seconds // 60}:{seconds % 60:02d}'


def _place_notes(places, prose):
    """Match the first sentence of structured journey prose to place names."""
    entries = re.findall(r'^- \*([^*]+)\*\s*(.+)$', prose, re.M)
    notes = {}
    for place in places:
        if not entries:
            break
        name = place.name.casefold()
        for entry in entries:
            title = re.sub(r'\s*\(.*', '', entry[0]).strip('. ').casefold()
            if len(title) >= 5 and (title in name or name in title):
                notes[place.key] = re.split(r'(?<=[.!?])\s+', entry[1], maxsplit=1)[0]
                entries.remove(entry)
                break
    return notes, entries


def _journey(design, prose):
    """Render the ordered places and any supplied journey prose."""
    groups = []
    for place in sorted(design.places, key=lambda p: p.first_bar):
        if not groups or groups[-1][0] != place.act:
            groups.append((place.act, []))
        groups[-1][1].append(place)
    lines = []
    fallback, unmatched = _place_notes(design.places, prose)
    for index, (act, places) in enumerate(groups, 1):
        if act:
            start = _time(design.song.t(places[0].first_bar))
            end = _time(design.song.t(places[-1].last_bar + 1))
            lines.extend([f'**Act {index}, {act} ({start}-{end}).**', ''])
        for place in places:
            text = place.note or fallback.get(place.key, '')
            note = f' {text}' if text else ''
            lines.append(f'- *{place.name} ({_time(design.song.t(place.first_bar))}).*{note}')
        lines.append('')
    if unmatched and any(not place.note for place in design.places):
        for title, text in unmatched:
            sentence = re.split(r'(?<=[.!?])\s+', text, maxsplit=1)[0]
            lines.append(f'*{title}* {sentence}')
        lines.append('')
    elif prose and not fallback and any(not place.note for place in design.places):
        lines.extend([prose, ''])
    return lines


def _body(design, report):
    """Describe physical actions from the checked rows and statistics."""
    enemies = [row for row in design.rows if row['kind'] == 'enemy']
    punches = [row for row in enemies if row['role'] == 'punch']
    shots = [row for row in enemies if row['role'] == 'shoot']
    obstacles = [row for row in design.rows if row['kind'] == 'obstacle']
    guards = sum(bool(design.behaviours[row['seq']].get('guard')) for row in punches)
    parts = []
    if punches:
        detail = f' ({guards} of them guards)' if guards else ''
        parts.append(f'{len(punches)} punches{detail}.')
    counts = Counter((row['what'], row.get('where')) for row in obstacles)
    moves = [f"{counts['pillar', 'C']} wide leans",
             f"{counts['pillar', 'L'] + counts['pillar', 'R']} small ones",
             f"{sum(row['what'] == 'duck' for row in obstacles)} deep ducks",
             f"{sum(row['what'] == 'bow' for row in obstacles)} bows"]
    if obstacles:
        parts.append(', '.join(moves[:-1]) + ', ' + moves[-1] + '.')
    if shots:
        maximum = max(Counter(row['t'] for row in shots).values())
        near = report.stats.get('near_band_pct_of_shot')
        close = f', {near:g}% of them close beside the lane' if near is not None else ''
        parts.append(f'About {len(shots)} targets to shoot, never more than {maximum} at once{close}.')
    gap = report.stats.get('smallest_shot_to_punch_s')
    if punches and shots and gap is not None:
        parts.append(f'A punch is never less than {gap / design.song.beat_s:.1f} beats from a shot.')
    if 'reload_seams' in report.stats:
        parts.append(f"{report.stats['reload_seams']} places to reload.")
    return ' '.join(parts)


def render_page(design, report):
    """Render a Markdown page using the design's own prose and measurements."""
    sections = {k: v for k, v in design.identity.get('sections', {}).items()
                if v.strip() != PLACEHOLDERS.get(k)}
    lines = [f'# {design.title}: the design on one page (nothing is built; correct anything)', '']
    if sections.get('About'):
        lines.extend([f"**What it is about.** {sections['About']}", ''])
    lines.extend(_journey(design, sections.get('Places', '')))
    lines.extend([f'**On the body.** {_body(design, report)}', ''])
    changed = sections.get('Changed', '').strip()
    if changed:
        lines.extend([f'**What changed since the page you saw.** {changed}', ''])
    person = sections.get('From the person', '').strip()
    if person:
        lines.extend(['**What I took from what you said.**', '', person, ''])
    if sections.get('Chosen'):
        lines.extend([f"**What I decided because nobody said.** {sections['Chosen']}", ''])
    outside = []
    for gate in report.bounded:
        if not gate['ok']:
            lo = '−∞' if gate['lo'] is None else gate['lo']
            hi = '∞' if gate['hi'] is None else gate['hi']
            outside.append(f"{gate['gate']} ({gate['value']} vs {lo}-{hi})")
    suffix = '; outside the built-in range: ' + ', '.join(outside) if outside else ''
    lines.extend([f"**Checks on paper.** {len(report.problems)} problems, {len(report.notes)} notes; "
                  f"bounds from {reference.source('gates')}{suffix}.", '', '**Tell me what is wrong.**'])
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)).strip() + '\n'
