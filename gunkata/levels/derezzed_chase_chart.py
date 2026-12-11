"""Place the v4.3 paper chart on its measured grid."""
from math import atan2, degrees
from ..chartkit import Chart, SEQUENCES

BPM, OFFSET, SPEED = 120, .200, 3.0
LEAD_IN = 2                   # beats from the chart's first tempo section to the bar-1 downbeat


def time(bar, beat=1):
    return OFFSET + (LEAD_IN + Chart.bar(bar, beat)) * 60 / BPM


def chart_for_design(duration, design):
    # The chart's first tempo section starts at OFFSET (0.2 s, inside the first beat), as every built-in chart does:
    # an earlier build started it 2.4 beats in (1.2 s) and froze on load. Every beat below is counted from there, so the
    # bar-1 downbeat is LEAD_IN beats in and every cue keeps its time in seconds.
    chart = Chart(BPM, OFFSET, duration)
    # Each tagged pair answers the two confirmed riff tones with one swing.
    chart.allowed_guard_pairs = tuple((time(bar, 1.208), time(bar, 1.708)) for bar in range(6, 17)) \
        + tuple(tuple(pair) for pair in design.get('guard_pairs', ()))      # take 20: the last three across, one swing
    # The returning guards deliberately precede a rider in these three figures.
    chart.allowed_crowding = (51.2, 69.7, 93.2) + tuple(design.get('allowed_crowding', ()))     # slice T adds its locked guards
    for place in design['places']:
        chart.section(place['key'], LEAD_IN + Chart.bar(place['first_bar']))
    for enemy in design['enemies']:
        # Slice test T rows carry the beat their chart row is written on, their stock sequence and enemy code.
        beat = enemy.get('chart_beat', LEAD_IN + Chart.bar(enemy['bar'], enemy['beat']))
        x, y, z = (enemy[axis] for axis in ('x', 'y', 'z'))
        seq = 'rideBeat' if enemy['arrival'] == 'rider' else enemy['seq']
        arrival = enemy['arrival']
        kind = enemy.get('kind_code') or {'rider': 'm', 'guard': 's'}.get(arrival) or {1: 'n', 2: 't', 4: 'c'}[enemy['tier']]
        yaw = 180
        if arrival in ('run', 'guard'):
            sx, sz = enemy['start']
            yaw = degrees(atan2(x - sx, z - sz)) % 360
        popped = SEQUENCES.get(seq, seq).startswith(('BeatSpawn', '__RobotLand'))
        cue = beat - chart.pop_lead if popped else beat
        column = max(-3, min(3, round(x / 3)))     # a man beyond column 3 keeps the rest as offset
        chart.foe(beat, column, 0, kind, 'M', seq, dx=x - column * 3, dy=y,
                  dz=z - chart.time(cue) * SPEED - 12, yaw=yaw, perch=False)
    for obstacle in design['obstacles']:
        beat = LEAD_IN + Chart.bar(obstacle['bar'], obstacle['beat'])
        if obstacle['where'] in ('D', 'B'):
            if obstacle.get('flyer') or obstacle.get('rising') or 'flyers' not in design and \
                    (obstacle['bar'], obstacle['beat']) in {(20, 1.0), (33, 1.0), (34, 1.0), (48, 1.0)}:
                chart.rising(beat, 'LimboShort')
            else:
                chart.duck(beat, deep=obstacle['where'] == 'D')
        elif obstacle.get('rising'):
            # take 23: a post whose collider must not stop shots before it is there: it rises inside its static shell
            chart.rising(beat, 'Sidestep', x=-.375 if obstacle['where'] == 'L' else .375)
        else:
            chart.pillar(beat, obstacle['where'])
    return chart
