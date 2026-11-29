"""Light cycles that streak past the lane on a wall of light at each change of section."""
from .modelkit import BODY, GLOW, INVERT, Node, euler, prop

SPEED = 3.0
START, TRAVEL, SECONDS = -24.0, 84.0, 9.3      # metres relative to where the player is on the beat


def _cycle(name, signal, lane, rival, modkit=False):
    """A rider and cycle that overtakes the player from behind, trailing a wall of light.

    It gains nine metres a second on the player, so it is alongside for a couple of
    seconds and in view for five. Anything faster is a blink at the edge of the eye.
    """
    from . import modelkit as mk

    root = Node(name)
    # It waits far out to the side, not parked on the road ahead, and goes back there afterwards.
    away = (lane + (90 if lane > 0 else -90), 30, START)
    run = root.child(name + 'Run', at=away, rot=euler(0, 180, 0))
    # Mod-kit builds have two sides: the player's cyan on blue, the rivals' red on black.
    hull = (mk.PAINT_BLACK if rival else mk.PAINT_BLUE) if modkit else BODY
    trail = mk.FLAT_RED if rival and modkit else INVERT if rival else GLOW
    shell, light = run.shape(hull), run.shape(trail)
    # Low wedge body between two hubless wheels, drawn as a side profile (z, y).
    shell.profile(((-1.55, .28), (-1.25, .78), (-.55, .98), (.25, 1.02), (.95, .82), (1.5, .5),
                   (1.45, .26), (.6, .2), (-.7, .2)), -.24, .24, bevel=.06)
    for z in (-1.0, 1.05):
        shell.lathe((-.2, .52, z), (.2, .52, z), ((0, .5), (1, .5)), sides=10)
        light.lathe((-.215, .52, z), (.215, .52, z), ((0, .36), (1, .36)), sides=10)
    # Rider folded over the tank: back, helmet and arms.
    shell.profile(((-.75, .92), (-.55, 1.32), (.15, 1.5), (.45, 1.28), (.2, .98)), -.2, .2, bevel=.05)
    shell.dome((0, 1.42, -.72), (.17, .18, .2), sides=6, bands=3, sweep=180)
    light.box((0, 1.44, -.9), (.26, .05, .04))
    for side in (-1, 1):
        shell.tube((side * .2, 1.3, -.3), (side * .26, .95, -1.0), .07, sides=5)
        light.box((side * .25, .62, 0), (.02, .06, 2.3))
    # The wall of light it lays down behind it.
    light.box((0, .62, 15.5), (.07, 1.15, 28))
    start, end = (lane, 0, START), (lane, 0, START + TRAVEL)
    run.tween(signal, [('T', away, start, .01), ('T', start, end, SECONDS), ('T', end, away, .01)])
    return prop(name, root)


def light_cycles(passes, modkit=False):
    """`passes` are (seconds, lane x, rival). Returns models, (placement, first cue) pairs and events."""
    models, active, events = [], [], []
    for index, (at, lane, rival) in enumerate(passes, 1):
        name, signal = f'GridLightCycle{index}', f'GunkataGridLightCycle{index}'
        models.append(_cycle(name, signal, lane, rival, modkit))
        # Cued so the cycle is level with the player on the beat.
        cue = at + START / (TRAVEL / SECONDS)
        member = {'name': name, 'point': f'0,0,{at * SPEED:.6g},0,0,0,1', 'scale': '1,1,1'}
        active.append((member, cue - 1))
        events.append((cue, signal))
    return models, active, events


def cycle_walls(passes):
    """Where each pass's wall of light is: (first second, last second, lane x, z of the cycle's nose at the first, m/s).

    The wall runs from just ahead of the cycle to thirty metres behind it, a little over a metre
    high, for as long as the cycle is on stage.
    """
    speed = TRAVEL / SECONDS
    return [(at + START / speed, at + START / speed + SECONDS, lane, at * SPEED + START, speed) for at, lane, _ in passes]


WALL_AHEAD, WALL_BEHIND, WALL_TOP = 1.6, 29.6, 1.25      # the cycle's nose and the end of its trail, from its centre


def _turned(offset, point):
    """A local point turned by the yaw of an enemy offset (x, y, z, qx, qy, qz, qw)."""
    qy, qw = offset[4], offset[6]
    sin_yaw, cos_yaw = 2 * qy * qw, 1 - 2 * qy * qy
    x, y, z = point
    return x * cos_yaw + z * sin_yaw, y, -x * sin_yaw + z * cos_yaw


def _moves(sequence):
    moves = []
    for action in sequence['enemySequence']:
        if action['enemyAction'] == 'EnemyActionMove':
            props = action['properties']
            first, last = ([float(v) for v in props[key].split(',')] for key in ('LocalStartingPoint', 'LocalEndingPoint'))
            moves.append((float(props['SequenceStartTime']), float(props['Duration']), first, last))
    ends = [float(a['properties'].get('SequenceStartTime', 0)) + float(a['properties'].get('Duration', 0))
            for a in sequence['enemySequence']]
    return moves, float(sequence.get('playerActionLerp', 0)) * max(ends, default=0), max(ends, default=0)


def _pose(moves, seconds):
    at = (0.0, 0.0, 0.0)
    for start, duration, first, last in moves:
        if start > seconds:
            break
        part = min(1.0, (seconds - start) / duration) if duration > 0 else 1.0
        at = tuple(a + (b - a) * part for a, b in zip(first, last))
        if part < 1:
            break
    return at


def _crossings(beat_data, sequences, passes, clearance, stands):
    walls = cycle_walls(passes)
    known = {sequence['name']: _moves(sequence) for sequence in sequences}
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    for row in beat_data:
        cue = float(row['time'])
        for target in row['targets']:
            moves, lead, length = known.get(target['enemySequence'], ((), 0.0, 0.0))
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            col, level = (int(v) for v in target['placement'].split(','))
            foot = (col * 3.0 + offset[0], level * 4.0 + offset[1], cue * SPEED + reach[target['distance']] + offset[2])
            rides = target['enemyType'] in ('Mounted Enemy', 'FlyingBomb')
            last = cue - lead + length if rides else cue + (.2 if target['enemyType'] == 'Shield' else stands)
            home = _pose(moves, lead)
            steps = max(1, int((last - (cue - lead)) / .05))
            for index in range(steps + 1):
                at = cue - lead + (last - (cue - lead)) * index / steps
                here = _pose(moves, at - (cue - lead))
                dx, dy, dz = _turned(offset, tuple(a - b for a, b in zip(here, home)))
                x, y, z = foot[0] + dx, foot[1] + dy, foot[2] + dz
                hit = [lane for first, until, lane, nose, speed in walls
                       if first <= at <= until and abs(x - lane) < clearance and y < WALL_TOP
                       and nose + speed * (at - first) - WALL_BEHIND <= z <= nose + speed * (at - first) + WALL_AHEAD]
                if hit:
                    what = 'stands in' if at >= cue else 'runs into'
                    yield target, (f'{cue:.2f}s: {target["enemyType"]} in column {col} {what} the light wall at x {hit[0]:g} '
                                   f'({at:.2f}s, x {x:.1f})')
                    break


def wall_crossings(beat_data, sequences, passes, *, clearance=.45, stands=1.5):
    """Enemies that run through, ride through or stand in a light cycle's wall while it is there.

    Each enemy is followed from the moment the game spawns it (a runner comes in from five metres
    out to its own side) until `stands` seconds after its row, or to the end of its ride, and
    compared with every wall at that moment. A wall should feel solid: move the cycle's lane
    out, change its pass, or bring the enemy in another way. Returns report lines.
    """
    return [line for _, line in _crossings(beat_data, sequences, passes, clearance, stands)]


def straighten(beat_data, sequences, passes, *, clearance=.45):
    """Turn every runner whose way in from the side crosses a wall of light to run straight down its
    own column instead (it starts five metres further up the road). Returns how many were turned."""
    turned = 0
    for target, _ in list(_crossings(beat_data, sequences, passes, clearance, 0.0)):
        offset = target['enemyOffset'].split(',')
        if abs(abs(float(offset[4])) - .7071) < .001:           # facing across the road: a side entry
            target['enemyOffset'] = ','.join(offset[:3] + ['0', '1', '0', '0'])
            turned += 1
    return turned
