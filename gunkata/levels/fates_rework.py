"""Build the optional 15b rehearsal from the movement score."""
import os
import re
from dataclasses import replace
from math import cos, radians, sin
from pathlib import Path

from ..chartkit import Chart
from ..design.to_chart import design_chart
from ..design.load import load_design

DESIGN = Path(__file__).with_name('fates_rework_design')
# The chart uses the current movement score. The world keeps the earlier supporting architecture.
WORLD = Path(__file__).with_name('fates_rework_world')
RUN_ANGLE = 34.5
SEAL_BAR = 122
BLACK_HOLD = 1.9
CRY = 196.64          # take 11: the last cry of the body score
PILLAR_PLACEMENT = {}
ADJUSTMENTS = {}
NEAR_STANDS = {}
STRIKE_APPROACHES = {}
# The four-hit on the roll runs out from behind the blast door jamb: Run_Shoot_Stop keeps him in clear view about 2 s
# (a four-hit to be shot needs 1.3 s). The paper format has no rss behaviour, so the row says def and this sets it.
RUN_SHOOT_STOP = {(47, 1.0)}


def _set_approach(row, song, side, angle):
    # The converter reads the world-space approach, excluding player lead travel.
    row['start_x'] = row['x'] + side * 5 * sin(angle)
    row['start_ahead'] = row['world_z'] - song.t(row['bar'], row['beat']) * song.speed + 5 * cos(angle)


def adjusted_design(design):
    for row in design.rows:
        key = row['bar'], row['beat']
        if row['kind'] == 'obstacle' and key in PILLAR_PLACEMENT:
            row['where'], row['bar'], row['beat'] = PILLAR_PLACEMENT[key]
            row['t'] = design.song.t(row['bar'], row['beat'])
            row['world_z'] = round(row['t'] * design.song.speed, 2)
        if row['kind'] != 'enemy':
            continue
        if '[no fire]' in row['note']:
            # Take 11: a pop-in seen when due but behind an obstacle's shell at his fire moment never fires
            # (nobody fires unseen); the paper format has no bsN behaviour, so the note marks it.
            row['seq'] = {'bs': 'bsN', 'def': 'nofire'}.get(row['seq'], row['seq'])
        dx, dz = ADJUSTMENTS.get(key, (0, 0))
        if row['role'] == 'shoot' and key in NEAR_STANDS:
            x, ahead = NEAR_STANDS[key]
            dx, dz = x - row['x'], ahead - row['ahead']
        row['x'] += dx
        row['ahead'] += dz
        row['world_z'] += dz
        row['start_x'] += dx
        row['start_ahead'] += dz
        if row['role'] == 'punch' and row['arrival'] != 'pop':
            _set_approach(row, design.song, row['from_side'] or 1, radians(row['angle'] or RUN_ANGLE))
        elif row['seq'] == 'def':
            # A stock run is straight, from the side and at the angle the paper gives it.
            _set_approach(row, design.song, row['from_side'] or 1, radians(row['angle']))
            if key in RUN_SHOOT_STOP:
                row['seq'] = 'rss'
        if '[fire early]' in row['note'] and row['seq'] == 'bs':
            row['seq'] = 'bsE'      # take 15: the anchor's second statement: its men fire a quarter second after appearing
        if '[stand shield]' in row['note']:
            # Take 14: a shield guard who pops in and STANDS in the path (the stock BeatSpawn_Stationary_Shield): the
            # pack's four-hit rolling could not be punched (its hit capsules are the robot's, not its visible body).
            row['arrival'], row['seq'] = 'guard', STAND_SHIELD
    return design


STAND_SHIELD = 'BeatSpawn_Stationary_Shield'


class _Rows(list):
    """Take 11 pass 2: the design's rows, noting which row the converter is on (for its pop-in lead)."""
    current = None

    def __iter__(self):
        for row in list.__iter__(self):
            _Rows.current = row
            yield row
        _Rows.current = None


def _lead_chart():
    """A Chart whose pop-in lead (beats) is the current row's own when its note says '[lead N]': a standing
    four-hit in the path and a two-hit pop-in are in view longer than the default 2 beats (0.82 s)."""
    from .. import chartkit

    class LeadChart(chartkit.Chart):
        record_leads = False

        @property
        def pop_lead(self):
            row = _Rows.current
            m = re.search(r'\[lead ([\d.]+)\]', row['note']) if row else None
            return float(m.group(1)) if m else self._lead

        @pop_lead.setter
        def pop_lead(self, value):
            self._lead = value
    return LeadChart


def lead_chart(design, duration, record=False, static=False):
    """The chart with per-row pop-in leads; `record` collects the designer's due times (chart.lead_marks) for the
    desk tools' sidecar, kept out of the ZIP (fates_due_sidecar)."""
    from unittest.mock import patch
    cls = _lead_chart()
    cls.record_leads = record
    rising = [r for r in design.rows if is_rising(r)]
    rows, design.rows = design.rows, _Rows([r for r in design.rows if not is_rising(r)])
    try:
        with patch('gunkata.design.to_chart.Chart', cls), \
                patch.dict('gunkata.design.to_chart.SEQUENCES', {STAND_SHIELD: STAND_SHIELD}):
            chart, notes = design_chart(design, duration)
    finally:
        design.rows = rows
    add_vehicle_moves(chart, design, rising, static=static)
    return chart, notes


# Take 12 (playtest): a lean may be carried by a prop that arrives (slides, drops, swings, rises) with the game's
# post rising inside it in its last 0.4 s (Rocks / Hidden sets: docs/format.md "Rising obstacles"). Such a row is an
# ordinary pillar row of bars.csv whose prop column reads 'rise:<vehicle>'. The timed turrets are listed in
# DESIGN/vehicles.json, since the paper format has no turret.
PILLAR_X = {'L': -.375, 'R': .375, 'FL': -.6, 'FR': .6, 'EL': -.7, 'ER': .7, 'C': 0.0}


def is_rising(row):
    return row.get('kind') == 'obstacle' and str(row.get('prop') or '').startswith('rise:')


def vehicles_file():
    import json
    path = DESIGN / 'vehicles.json'
    return json.loads(path.read_text()) if path.exists() else {'turrets': []}


def add_vehicle_moves(chart, design, rising, static=False):
    song = design.song
    for r in rising:
        if static:
            # Take 14: in the Gunkata (Hidden) build a prop-carried lean is an ORDINARY post: invisible, so the arriving
            # prop is still all that is seen, and it never rises, so the game's rising-rock sound (heard in take 13 as
            # a gunshot from nowhere) never plays. Marked as a prop row: no shell is put round it.
            chart.pillar(chart.bar(r['bar'], r['beat']), r['where'])
            chart.prop_rows.add(round(chart.time(chart.bar(r['bar'], r['beat'])), 5))
            continue
        chart.rising(chart.bar(r['bar'], r['beat']), 'Sidestep', x=PILLAR_X[r['where']])
    for tur in vehicles_file().get('turrets', []):
        t, x, y, ahead = tur['t'], tur['x'], tur['y'], tur['ahead']
        beat = chart.beat_at(t)
        col = max(-3, min(3, round(x / 3)))
        yaw = (180 + __import__('math').degrees(__import__('math').atan2(x, ahead))) % 360
        chart.foe(beat, col, 0, 'u', 'M', 'once', dx=x - col * 3, dy=y, dz=ahead - 12, yaw=yaw, perch=False)


def fates_due_sidecar(zip_path, duration):
    """Write '<zip without .zip>.due.json' beside the ZIP: the due times of pop-ins with leads of their own."""
    import json
    chart, _ = lead_chart(adjusted_design(load_design(DESIGN)), duration, record=True)
    marks = chart.__dict__.get('lead_marks', [])
    Path(str(zip_path)[:-4] + '.due.json').write_text(json.dumps({'format': 1, 'due': marks}, indent=1))
    return len(marks)


def rework_chart(design, duration, static=False):
    chart, notes = lead_chart(design, duration, static=static)
    peak_allowances(chart, design)
    failures = [note for note in notes if 'could not convert' in note or 'due beat moved' in note]
    if failures:
        raise ValueError('Fates take 5 chart differs from its due grid: ' + '\n'.join(failures))
    return chart


def peak_allowances(chart, design):
    """Take 15: at the peaks (the braided passages, '[peak braid]' rows) two of the chart's own built-in-calibrated
    checks give way to the marked passages: shooters out wide while a
    guard comes, and two shield rows closer than 0.28 s where one is a STANDING guard (its row is its appearance, not
    its punch, which is a second or more later)."""
    braid = [r['t'] for r in design.rows if r['kind'] == 'enemy' and '[peak braid]' in r['note']]
    chart.allowed_guard_pairs, chart.allowed_crowding = list(chart.allowed_guard_pairs), list(chart.allowed_crowding)
    near = lambda t: any(-.2 < b - t < 1.8 for b in braid)     # a standing guard's row is up to 1.6 s before his punch
    times = sorted(chart.rows)
    shields = [(t, any(x['enemySequence'] == STAND_SHIELD for x in chart.rows[t]['targets']))
               for t in times if any(x['enemyType'] == 'Shield' for x in chart.rows[t]['targets'])]
    for (a, sa), (b, sb) in zip(shields, shields[1:]):
        if b - a < .28 and (sa or sb):
            chart.allowed_guard_pairs.append((a, b))
    for t, _ in shields:
        if near(t):
            chart.allowed_crowding.append(t)
    peaks = ((45.4, 58.6), (58.6, 65.6), (76.6, 95.4), (137.1, 175.0), (174.5, 189.6))
    for r in design.rows:           # the check reads a guard at his punch (a standing guard's comes after his row)
        if r['kind'] == 'enemy' and r['role'] == 'punch' and (any(abs(r['t'] - b) < 1.0 for b in braid)
                                                              or any(a <= r['t'] <= b for a, b in peaks)):
            chart.allowed_crowding.append(round(chart.time(chart.bar(r['bar'], r['beat'])), 5))


def rework_family(song):
    from .fates import FAMILY

    seal = song.t(SEAL_BAR)
    return replace(FAMILY, acts=(*FAMILY.acts[:-1], (seal, FAMILY.acts[-1][1])),
                   peak=song.t(85))


def build(duration, modkit=False):
    from ..cinematic import Stage
    from ..lighting import family_phases, stage_colours
    from ..places import places_only as empty_places
    from .fates import BARS
    from .fates_rework_places import geometry, trench_voids, world
    from .fates_places import shells
    from .fates_chart import places

    places_only = empty_places() or os.environ.get('GUNKATA_FATES_REWORK') == 'places'
    design = adjusted_design(load_design(DESIGN))
    stands = adjusted_design(load_design(WORLD))
    song = design.song
    chart = Chart(song.bpm, song.offset, duration, drift=song.drift) if places_only else \
        rework_chart(design, duration, static=modkit)
    # take 15b: at the anchor's statements a duck's shell is the collider alone (no housings beside its posts)
    chart.thin_ducks = {round(chart.time(chart.bar(r['bar'], r['beat'])), 5) for r in design.rows
                        if r['kind'] == 'obstacle' and str(r.get('prop')) in ('duck bar thin', 'steel lean pillar thin')}
    for r in design.rows:
        if not places_only and r['kind'] == 'obstacle' and '[jaw]' in r['note']:
            chart.prop_rows.add(round(chart.time(chart.bar(r['bar'], r['beat'])), 5))
    seal = song.t(SEAL_BAR)
    family = rework_family(song)
    phases = family_phases(family, duration)
    colors, lighting = stage_colours(family, phases)
    dressed = os.environ.get('GUNKATA_FATES_DRESS') == '1'
    extra = [r for r in design.rows if r['kind'] == 'enemy' and
             (not places_only or r['anchor'].startswith(('return balcony (take 15b)', 'recess (take 15b)')))]
    w = world(chart, modkit, stands, moving=not places_only, extra=extra)
    w.ends = round(seal + BLACK_HOLD, 2)
    w.extra_rows = extra
    if not places_only:
        from .fates_rework_setpieces import add_setpieces
        if dressed:
            from .fates_rework_dress import add_dressing, lighting as dress_lighting
            from .fates_rework_setpieces import gallery_echoes
            add_dressing(w, chart, stands)
            gallery_echoes(w)
            phases, colors, lighting = dress_lighting(family, song, duration)
        else:
            shells(w, places(chart), modkit)
            add_setpieces(w, chart, stands)
        # Take 12: the props that carry the leans other than plain pillars, and the raised turrets' plinths.
        from .fates_rework_vehicles import add_vehicles, turret_pedestals
        add_vehicles(w, design, [r for r in design.rows if is_rising(r)], lambda r: PILLAR_X[r['where']])
        turret_pedestals(w, vehicles_file().get('turrets', []))
        # Take 13: the helmet's mask shuts ON the player at the score's last cry (196.64 s): he runs in under its brow
        # and the jaws meet a metre in front of his eyes.
        from .fates_rework_setpieces import helmet_on_player
        helmet_on_player(w, CRY, chart.time(chart.bar(BARS['helmet'])), CRY * song.speed)
        # Take 14 pass 2: the score's last duck is the mask's upper jaw (its prop is its shell: no bar shell round it)
        from .fates_rework_setpieces import upper_jaw
        for r in design.rows:
            if r['kind'] == 'obstacle' and '[jaw]' in r['note']:
                upper_jaw(w, r['t'], CRY * song.speed + 1.04)     # the mask's face (helmet_on_player)
    return chart, phases, Stage(colors=colors, art=w.art(), events=tuple(sorted(w.events)), lighting=lighting,
                                enemy_color=family.enemy, geometry=geometry(duration, song, trench_voids(design.rows)),
                                obstacle_set='Hidden' if modkit else 'Rocks')


def _complementary_enemies():
    """Take 7: the enemy colour of each lighting cue is the complement of the room's main colour (hue + 180 degrees,
    saturated, bright), so it stands at least 60 degrees from every room's hue. Rework process only."""
    import colorsys
    from .. import lighting

    original = lighting._enemy

    def enemy(family, look, mode):
        r, g, b = (int(look.main[i:i + 2], 16) / 255 for i in (0, 2, 4))
        h, _, _ = colorsys.rgb_to_hsv(r, g, b)
        r, g, b = colorsys.hsv_to_rgb((h + .5) % 1, .85, 1.0)
        colour = '%02X%02X%02X' % (round(r * 255), round(g * 255), round(b * 255))
        return colour if lighting.readable(colour, look) else original(family, look, mode)
    lighting._enemy = enemy


def main():
    """Use the regular cinematic CLI with the rework's finale and accent in this process."""
    import sys
    from .. import productions, scenes
    from ..__main__ import main as gunkata_main

    song = load_design(DESIGN).song
    family = rework_family(song)
    if os.environ.get('GUNKATA_FATES_DRESS') == '1':
        from .fates_rework_dress import fit_family
        family = fit_family(family, song, accent_grid=True)
    os.environ['GUNKATA_FATES_REWORK'] = '1'
    _complementary_enemies()
    scenes.ENDS['fates'] = round(song.t(SEAL_BAR) + BLACK_HOLD, 2)
    productions.FAMILIES['fates'] = family
    accent = family.accent
    productions.PALETTE_CUES['fates'] = tuple(sorted((
        (song.t(85), song.t(86), accent.main, accent.fog, accent.glow, 0.0),
        # Take 11 pass 2: the score's rests are empty of enemies, not of things to look at: light events on the music.
        (95.25, 97.9, '1E5A6E', '183861', '32A0C7', .4),      # the strings return (drums gone)
        (98.03, 100.6, '4A2A6E', '2B1A52', '8C32C7', .3),     # the cry
        (101.68, 103.6, '1E4A6E', '183861', '3282C7', .4),    # the solo line
        (164.10, 167.30, 'A04A26', '6E2A14', 'C77A32', .3),   # the build's weave: furnace orange (take 14; was ash blue)
        (167.37, 170.30, '94403A', '5E2A2C', 'E05A3C', .3),   # to red as the run nears (take 12: lighter)
    )))
    return gunkata_main(['cinematic', *sys.argv[1:], '--track', 'fates'])


if __name__ == '__main__':
    raise SystemExit(main())
