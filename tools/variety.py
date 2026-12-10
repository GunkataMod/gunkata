#!/usr/bin/env python3
"""The figure-type table of a design, part by part: does the level vary, or is it one figure in one geometry?

Each enemy row of bars.csv is given a figure type from its arrival, behaviour, anchor and height: obstacle then
punch (a shield guard due 0.3 to 1.3 s after an obstacle), guard figure, drop from above, advancing walker, lower deck,
raised line (wall, balcony, ledge), pop-in from cover or opening, charge (runs in, ends near), runner out of a door,
raised runner, runner to cover, rider. It prints one row per part (the design's sections, or --parts) with its
counts and dominant type, then the whole level's shares, and flags:
  (a) a figure type over 40 % of the level's enemies;
  (b) neighbouring parts with the same dominant type;
  (c) one distance band (reach <= 2.5 m, near < 7, mid < 12, far) holding over a third of the enemies;
  (d) the arrival kinds used (aim: four or more).
It is descriptive: the exit status is always 0. Nine levels that felt alike were one figure everywhere.

    python3 tools/variety.py KEY
    python3 tools/variety.py gunkata/levels/KEY/design --parts "intro:1-16,drop:17-32" --json local-scenes/KEY.variety.json
"""
import argparse
import json
import math
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

DOMINANT_MAX = .40
BAND_MAX = 1 / 3
ARRIVALS_AIM = 4
BANDS = (('reach', 2.5), ('near', 7.0), ('mid', 12.0), ('far', math.inf))
DOOR_WORDS = ('door', 'gap', 'breach', 'gate', 'hatch')


def is_guard(row):
    return row.get('arrival') == 'guard' or row.get('what') == 'jackal'


def figure_type(row, obstacle_times=()):
    """The figure type of one derived enemy row of a design."""
    arrival = row.get('arrival', '')
    seq = str(row.get('seq', '')).lower()
    note = str(row.get('note', '')).lower()
    anchor = (str(row.get('anchor_kind', '')) + ' ' + str(row.get('anchor', ''))).lower()
    y = float(row.get('y') or 0)
    if is_guard(row):
        if any(.3 <= row['t'] - o <= 1.3 for o in obstacle_times):
            return 'obstacle then punch'
        return 'guard figure'
    if arrival == 'drop':
        return 'drop from above'
    if 'walk' in seq or 'walk' in note:
        return 'advancing walker'
    if 'lower deck' in anchor or 'below' in str(row.get('anchor_kind', '')).lower():
        return 'lower deck'
    if arrival == 'pop':
        return 'raised line (wall, balcony, ledge)' if y >= 1.5 else 'pop-in from cover or opening'
    if arrival == 'run':
        if seq == 'rfs':
            return 'charge (runs in, ends near)'
        if any(w in anchor for w in DOOR_WORDS):
            return 'runner out of a door'
        if y >= 1.5:
            return 'raised runner'
        return 'runner to cover'
    if arrival == 'rider':
        return 'rider'
    return arrival or 'other'


def band(row):
    d = row.get('dist')
    if d is None:
        d = math.hypot(float(row.get('x') or 0), float(row.get('ahead') or 0))
    d = float(d)
    if d <= 2.5:
        return 'reach'
    return 'near' if d < 7 else 'mid' if d < 12 else 'far'


def parse_parts(text):
    parts = []
    for item in text.split(','):
        name, _, span = item.strip().rpartition(':')
        a, _, b = span.partition('-')
        parts.append((name or span, int(a), int(b or a)))
    return parts


def analyse(rows, parts):
    """The table as a dict: parts, level shares, bands, arrivals and flags. rows are derived design rows."""
    obstacles = [r['t'] for r in rows if r.get('kind') == 'obstacle']
    enemies = [r for r in rows if r.get('kind') == 'enemy']
    for r in enemies:
        r['_type'] = figure_type(r, obstacles)
    out_parts = []
    for name, a, b in parts:
        sel = [r for r in enemies if a <= r['bar'] <= b]
        c = Counter(r['_type'] for r in sel)
        dom, k = (c.most_common(1)[0] if c else ('', 0))
        out_parts.append({'part': name, 'bars': [a, b], 'enemies': len(sel), 'types': dict(c.most_common()),
                          'dominant': dom, 'share': round(k / len(sel), 3) if sel else 0.0})
    n = len(enemies) or 1
    level = Counter(r['_type'] for r in enemies)
    bands = Counter(band(r) for r in enemies)
    arrivals = Counter(r.get('arrival', '') for r in enemies)
    flags = []
    for t, k in level.most_common():
        if k / n > DOMINANT_MAX:
            flags.append(f'(a) {t} is {k / n:.0%} of the level (over {DOMINANT_MAX:.0%})')
    filled = [p for p in out_parts if p['enemies']]
    for p, q in zip(filled, filled[1:]):
        if p['dominant'] == q['dominant']:
            flags.append(f"(b) {p['part']} and {q['part']} share the dominant type {p['dominant']}")
    for name, _ in BANDS:
        if bands.get(name, 0) / n > BAND_MAX:
            flags.append(f'(c) the {name} band holds {bands[name] / n:.0%} of enemies (over a third)')
    if len(arrivals) < ARRIVALS_AIM:
        flags.append(f'(d) {len(arrivals)} arrival kinds used ({", ".join(sorted(arrivals))}); aim: {ARRIVALS_AIM}')
    for r in enemies:
        r.pop('_type', None)
    return {'enemies': len(enemies), 'parts': out_parts,
            'level': {t: round(k / n, 3) for t, k in level.most_common()},
            'bands': {name: round(bands.get(name, 0) / n, 3) for name, _ in BANDS},
            'arrivals': dict(arrivals.most_common()), 'flags': flags}


def markdown(rep, title=''):
    lines = [f'# Figure types{": " + title if title else ""}', '',
             '| part | bars | enemies | figure types (count) | dominant (share) |', '|---|---|---|---|---|']
    for p in rep['parts']:
        types = ', '.join(f'{t} ({k})' for t, k in p['types'].items()) or '-'
        dom = f"{p['dominant']} ({p['share']:.0%})" if p['enemies'] else '-'
        lines.append(f"| {p['part']} | {p['bars'][0]}-{p['bars'][1]} | {p['enemies']} | {types} | {dom} |")
    lines += ['', f"Whole level, {rep['enemies']} enemies: " +
              ', '.join(f'{t} {s:.0%}' for t, s in rep['level'].items()),
              'Distance bands: ' + ', '.join(f'{b} {s:.0%}' for b, s in rep['bands'].items()),
              'Arrivals: ' + ', '.join(f'{a} {k}' for a, k in rep['arrivals'].items()), '',
              'Flags:' if rep['flags'] else 'Flags: none']
    lines += [f'- {f}' for f in rep['flags']]
    return '\n'.join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('design', help='a level key (gunkata/levels/KEY/design) or a design folder')
    ap.add_argument('--parts', help='override the sections: "name:first-last,name:first-last" (bars)')
    ap.add_argument('--json', help='also write the table as JSON')
    a = ap.parse_args(argv)
    from gunkata.design.load import find_design, load_design
    d = load_design(find_design(a.design))
    if d.problems:
        print(f'note: the design loader reports {len(d.problems)} problems; rows it refused are not counted')
    parts = parse_parts(a.parts) if a.parts else [(s.name, s.first, s.last) for s in d.sections]
    if not parts:
        parts = [('all', d.song.first_bar, d.song.last_bar)]
    rep = analyse(d.rows, parts)
    print(markdown(rep, d.title or d.key))
    if a.json:
        with open(a.json, 'w', encoding='utf-8') as f:
            json.dump(rep, f, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
