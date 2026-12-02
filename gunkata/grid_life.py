"""Life in Grid Pursuit's middle distance: things that move fifteen to twenty-five metres off.

Nothing here is in the lane, collides or needs a response. Light-cycle traffic crosses hovering
causeways over the road ahead, flights of darts cross the sky, and searchlights on the arena floor
sweep over the stands. Each is one or two tweened parts, so a pass costs one or two events.
"""
from .modelkit import GLOW, Node, euler, prop

SPEED = 3.0
DECK_TOP = 8.6        # a causeway's road surface: over every pad at 4 m, and kept clear of the pads at 8 m


def _placement(name, x, y, z):
    return {'name': name, 'point': f'{x:.4g},{y:.4g},{z:.6g},0,0,0,1', 'scale': '1,1,1'}


def _causeway(p):
    """A hovering strip of road across the route, lit along the edge the player sees. It has no
    piers: light cycles and barges use the ground either side of the lane."""
    root = Node('GridCauseway')
    root.shape(p.ally).box((0, DECK_TOP - .15, 0), (64, .3, 3.4))
    root.shape(GLOW).box((0, DECK_TOP - .26, -1.72), (64, .07, .04))
    for x in (-24, -12, 12, 24):
        root.shape(p.ally).box((x, DECK_TOP - .55, 0), (1.6, .5, 2.6), taper=(.6, .8))
        root.shape(GLOW).box((x, DECK_TOP - .82, 0), (.9, .04, 1.6))
    return prop('GridCauseway', root)


def _traffic(name, signal, p, direction, rivals):
    """Three cycles in line astern, each a low body and the wall of light it trails.

    They run the whole width of the scene at twenty metres a second, so they are already moving
    when they come out of the fog and still moving when they leave it.
    """
    root = Node(name)
    for lane, (way, wait) in enumerate(((direction, 0.0), (-direction, 1.3))):
        start = (-way * 120, DECK_TOP, -.8 + 1.6 * lane)
        run = root.child(f'{name}Run{lane}', at=start)
        enemy = rivals and lane == 1
        body, trail = run.shape(p.hull if enemy else p.ally), run.shape(p.line if enemy else GLOW)
        for index in range(3):
            x = -way * index * 13.0
            body.box((x, .45, 0), (2.6, .8, .5), taper=(.7, .8))
            trail.box((x - way * 6.3, .5, 0), (10.0, .9, .06))
            trail.box((x + way * 1.0, .5, -.27), (.5, .2, .03))
        end = (way * 120, DECK_TOP, start[2])
        # One crossing, one motion; the far lane's starts 1.3 s later on an event of its own (no wait in a script).
        run.tween(signal + ('Far' if lane else ''), [('T', start, end, 12.0)])
    return prop(name, root)


def causeways(cues, p):
    """`cues` are (seconds the player passes under it, direction of the near lane, rivals on the far lane).

    The first cycle crosses the route when the causeway is eighteen metres ahead.
    """
    models, static, active, events = [_causeway(p)], [], [], []
    for index, (seconds, direction, rivals) in enumerate(cues, 1):
        name, signal = f'GridCrossTraffic{index}', f'GunkataGridCrossTraffic{index}'
        z = seconds * SPEED
        static.append(_placement('GridCauseway', 0, 0, z))
        models.append(_traffic(name, signal, p, direction, rivals))
        cue = seconds - 6.0 - 6.0
        active.append((_placement(name, 0, 0, z), max(.2, cue) - 1))
        events += [(max(.2, cue), signal), (round(max(.2, cue) + 1.3, 4), signal + 'Far')]
    return models, static, active, events


def _dart(shape, light, at, way):
    x, y, z = at
    shape.profile(((0, -2.2), (1.3, 1.0), (.3, .7), (0, 1.3), (-.3, .7), (-1.3, 1.0)), y - .12, y + .12, axis='y',
                  rot=euler(y=-90 * way), at=(x, 0, z))
    light.box((0, y, 1.5), (.5, .1, .5), rot=euler(y=-90 * way), at=(x, 0, z))


def flights(cues, p):
    """Three darts in a V crossing the sky ahead. `cues` are (seconds they cross the route,
    direction, height, metres ahead of the player at that moment)."""
    models, active, events = [], [], []
    for index, (seconds, way, height, ahead) in enumerate(cues, 1):
        name, signal = f'GridFlight{index}', f'GunkataGridFlight{index}'
        root = Node(name)
        start, end = (-way * 110, height + 6, -14), (way * 110, height - 2, 14)
        run = root.child(name + 'Run', at=start)
        shape, light = run.shape(p.plate), run.shape(p.hot)
        for wing in (0, -1, 1):
            _dart(shape, light, (-way * abs(wing) * 3.2, 0, wing * 2.6), way)
        run.tween(signal, [('T', start, end, 8.0)])
        models.append(prop(name, root))
        cue = seconds - 4.0
        active.append((_placement(name, 0, 0, seconds * SPEED + ahead), cue - 1))
        events.append((cue, signal))
    return models, active, events


def searchlights(cues, p):
    """Arena lamps. `cues` are (seconds the player passes it, side). A lamp stands twelve metres
    out and its beam swings in over the stands and back, two seconds each way: it crosses the
    route only above six metres."""
    models, active, events = [], [], []
    for index, (seconds, side) in enumerate(cues, 1):
        name, signal = f'GridSearchlight{index}', f'GunkataGridSearchlight{index}'
        root = Node(name)
        root.shape(p.ally).lathe((0, 0, 0), (0, 1.3, 0), ((0, .9), (.7, .55), (1, .7)), sides=6)
        out, over = (12, 0, -side * 24), (-14, 0, side * 52)
        beam = root.child(name + 'Beam', at=(0, 1.3, 0), rot=euler(*out))
        beam.shape(GLOW).lathe((0, 0, 0), (0, 30, 0), ((0, .1), (1, .5)), sides=5)
        beam.shape(p.ally).lathe((0, -.2, 0), (0, .9, 0), ((0, .5), (1, .35)), sides=6)
        beam.tween(signal, [('R', out, over, 2.0), ('R', over, out, 2.0)] * 4)
        models.append(prop(name, root))
        cue = seconds - 9.0
        active.append((_placement(name, side * 12.2, 0, seconds * SPEED), cue - 1))
        events.append((cue, signal))
    return models, active, events
