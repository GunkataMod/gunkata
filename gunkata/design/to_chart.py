"""Turn a paper design into chart events and compare two charts."""
import json
import math
from collections import Counter
from pathlib import Path

from gunkata.chartkit import Chart, SEQUENCES
from .load import find_design, load_design


def design_chart(design, duration=None):
    """Convert the design, reporting choices and rows that could not be converted."""
    if isinstance(design, (str, Path)):
        design = load_design(find_design(str(design)))
    song = design.song
    c = Chart(song.bpm, song.offset, duration if duration is not None else song.t(song.last_bar + 1),
              drift=song.drift)
    notes = list(design.problems)
    for place in sorted(design.places, key=lambda p: p.first_bar):
        c.section(place.key, c.bar(place.first_bar))
    cues = []
    for r in design.rows:
        beat = c.bar(r['bar'], r['beat'])
        label = f"{r['bar']}.{r['beat']:g} {r['kind']} {r['what']}"
        try:
            if r['kind'] == 'setpiece':
                cues.append((r['t'], r['place'], r['what']))
            elif r['kind'] == 'obstacle':
                what = r['what']
                if what in ('pillar', 'gate'):
                    where = 'G' if what == 'gate' else r.get('where')
                    from ..chartkit import PILLARS
                    if where != 'G' and where not in PILLARS:
                        raise ValueError(f'unsupported pillar position {where}')
                    c.pillar(beat, where)
                elif what in ('duck', 'bow'):
                    c.duck(beat, deep=what == 'duck')
                else:
                    raise ValueError('unknown obstacle')
            elif r['kind'] == 'enemy':
                tier = r.get('tier')
                guard = r.get('arrival') == 'guard' or r.get('role', '').lower() in ('guard', 'shield')
                kind = 's' if guard else 'm' if r.get('arrival') == 'rider' else {1: 'n', 2: 't', 4: 'c'}.get(tier)
                if not kind:
                    raise ValueError(f'unknown tier {tier}')
                seq = 'rideBeat' if r.get('arrival') == 'rider' else r.get('seq')
                if seq not in SEQUENCES:
                    raise ValueError(f'unknown sequence {seq}')
                x, y = r['x'], r['y']
                col = max(-3, min(3, round(x / 3)))
                row = max(-2, min(2, round(y / 4))) if kind in 'ntc' else 0
                shifted = False
                pops = SEQUENCES[seq].startswith(('BeatSpawn', '__RobotLand'))
                if pops and c.time(beat - c.pop_lead) < 0.3:
                    # A pop-in is cued pop_lead beats before its beat; too early in the track has no room.
                    first = beat
                    while c.time(beat - c.pop_lead) < 0.3:
                        beat += 1
                    shifted = True
                    notes.append(f'{label}: due beat moved {beat - first:g} later (cue needs {c.pop_lead} '
                                 f'beat lead; the first playable cue is at 0.3 s).')
                row_beat = beat - c.pop_lead if pops else beat
                if not shifted and all(r.get(k) is not None for k in ('world_z', 'start_x', 'start_ahead')):
                    z = r['world_z']
                    sx = r['start_x']
                    sz = song.t(r['bar'], r['beat']) * song.speed + r['start_ahead']
                    vx, vz = x - sx, z - sz
                    yaw = math.degrees(math.atan2(vx, vz)) % 360 if math.hypot(vx, vz) > .5 else 180
                    dz = z - (c.time(row_beat) * song.speed + 12)
                else:
                    yaw = None
                    dz = r['ahead'] - 12 + (c.time(beat) - c.time(row_beat)) * song.speed
                    notes.append(f'{label}: used position relative to the player.')
                c.foe(beat, col, row, kind, 'M', seq, dx=x - col * 3, dy=y - row * 4,
                      dz=dz, yaw=yaw, perch=False)
                if r.get('arrival') == 'rider' and r.get('seq') != seq:
                    notes.append(f'{label}: rider uses rideBeat.')
            else:
                raise ValueError('unknown row kind')
        except (KeyError, TypeError, ValueError) as exc:
            notes.append(f'{label}: could not convert: {exc}.')
    notes.append(f'Set-piece cues (time, place, what): {cues}')
    return c, notes


def _targets(chart):
    """Pair targets with their action beat and offsets."""
    result = []
    for row in chart.rows.values():
        for target, act in zip(row['targets'], row.get('acts', [])):
            result.append((chart.beat_at(act[0]), target, act))
    return result


def compare(a, b):
    """List unmatched events and differences between beat-and-column matched enemies."""
    left, right = _targets(a), _targets(b)
    lines = []
    matched = 0
    for beat, target, act in left:
        col = target['placement'].split(',')[0]
        candidates = [(abs(beat - x[0]), i) for i, x in enumerate(right)
                      if abs(beat - x[0]) <= .05 and x[1]['placement'].split(',')[0] == col]
        if not candidates:
            lines.append(f'enemy missing from level: beat {beat:.2f} column {col}')
            continue
        _, i = min(candidates)
        other = right.pop(i)[1]
        matched += 1
        for key, category in (('enemyType', 'kind'), ('enemySequence', 'sequence'), ('placement', 'column/row')):
            if target[key] != other[key]:
                lines.append(f'enemy {beat:.2f} column {col}: {category}: {target[key]} / {other[key]}')
        x = [float(v) for v in target['enemyOffset'].split(',')[:3]]
        y = [float(v) for v in other['enemyOffset'].split(',')[:3]]
        if any(abs(v - w) > .25 for v, w in zip(x, y)):
            lines.append(f'enemy {beat:.2f} column {col}: offsets: {x} / {y}')
    lines.extend(f'enemy missing from design: beat {beat:.2f} column {t["placement"].split(",")[0]}'
                 for beat, t, _ in right)
    def obstacles(chart):
        return Counter((round(row['beat'], 2), o['type'], o['placement'])
                       for row in chart.rows.values() for o in row['obstacles'])
    aa, bb = obstacles(a), obstacles(b)
    for item, count in (aa - bb).items():
        lines.append(f'obstacle missing from level: {item} x{count}')
    for item, count in (bb - aa).items():
        lines.append(f'obstacle missing from design: {item} x{count}')
    return [f'Matched {matched} of {len(left)} design enemies and {len(_targets(b))} level enemies.'] + lines


def chart_command(path, source=None, output=None):
    """Print and optionally save the converted chart."""
    c, notes = design_chart(path)
    kinds = Counter(t['enemyType'] for _, t, _ in _targets(c))
    print('Enemies:', dict(kinds))
    print('Obstacles:', sum(len(r['obstacles']) for r in c.rows.values()))
    print('\n'.join(notes))
    if output:
        Path(output).write_text(json.dumps(list(c.rows.values()), indent=2) + '\n', encoding='utf-8')
    if source:
        Path(source).write_text(to_source(c), encoding='utf-8')
    return 0


def to_source(chart):
    """Write reproducible calls for the converted chart."""
    lines = ['# c is a Chart with the design grid']
    for name, beat in chart.sections:
        lines.append(f'c.section({name!r}, {beat!r})')
    for beat, target, act in _targets(chart):
        col, row = map(int, target['placement'].split(','))
        offset = [float(x) for x in target['enemyOffset'].split(',')]
        yaw = math.degrees(2 * math.atan2(offset[4], offset[6])) % 360
        lines.append(f'c.foe({beat!r}, {col}, {row}, {act[1]!r}, "M", {act[4]!r}, '
                     f'dx={offset[0]!r}, dy={offset[1]!r}, dz={offset[2]!r}, yaw={yaw!r}, perch=False)')
    from gunkata.chartkit import PILLARS
    inverse = {v: k for k, v in PILLARS.items()}
    for row in chart.rows.values():
        for o in row['obstacles']:
            if o['type'] == 'Sidestep':
                lines.append(f'c.pillar({row["beat"]!r}, {inverse[o["placement"]]!r})')
            else:
                lines.append(f'c.duck({row["beat"]!r}, deep={o["type"] == "LimboShort"!r})')
    return '\n'.join(lines) + '\n'
