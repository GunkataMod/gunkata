"""Enemy craft and two set pieces for Grid Pursuit, and the level's two opposed colours.

The player's side is the stock cyan glow. In a mod-kit build the enemy side is black
and gunmetal with unlit red and gold lines; a stock build has no such materials and
uses the inverted glow instead.

Craft, all original designs: a delta gunship that overtakes overhead, a low wide
freight barge that hovers past beside the lane, a tripod sentinel that stands watch and
turns its head as the player goes by, and escort drones in a V. Set pieces: a skimmer
that cuts across the lane leaving a ribbon of light to duck under (built round a duck
bar that rises inside it), and a wall of light panels that breaks up and falls as the
drop arrives.

Restarts (docs/worlds.md, "Set pieces must survive a restart"): every visible change is its own event at its own
song time, carried by its own node, with no wait inside a script before a step; a motion longer than LEG is a
chain of nodes, one leg each (`legs`). Nothing is put back after a wait: each part rests in the state that is true
if its event never comes and ends where its motion leaves it.
"""
from math import ceil, cos, pi, sin

from . import modelkit as mk
from .modelkit import BODY, GLOW, INVERT, Node, euler, prop

SPEED = 3.0
LEG = 1.0               # s: the longest script of a motion that is cut into legs (a restart leaves nothing running)
DEREZ_LINTEL = 5.2      # the top of the derez wall's lintel, which stays when its panels fall: the drop's Tough stands on it
ENEMY_PROPS = ('GridPortInterdictor', 'GridStarboardInterdictor', 'GridRelayCarrier', 'GridFallingPanel',
               'GridStarboardFin', 'GridPortFin')


class GridPalette:
    def __init__(self, modkit=False):
        self.modkit = modkit
        self.hull = mk.PAINT_BLACK if modkit else BODY
        self.plate = mk.PAINT_GUNMETAL if modkit else BODY
        self.line = mk.FLAT_RED if modkit else INVERT
        self.hot = mk.FLAT_GOLD if modkit else INVERT
        self.ally = mk.PAINT_BLUE if modkit else BODY
        self.glow = GLOW


def recolour(models, names=ENEMY_PROPS):
    """Turn the stock materials of the enemy's ships red on gunmetal (mod-kit builds only)."""
    swap = {BODY: mk.PAINT_GUNMETAL, GLOW: mk.FLAT_RED, INVERT: mk.FLAT_GOLD}

    def walk(node):
        for part in node.get('components', ()):
            if part.get('type') == 'MeshRenderer':
                part['materials'] = [swap.get(material, material) for material in part['materials']]
        for child in node.get('children', ()):
            walk(child)

    for model in models:
        if model['key'] in names:
            walk(model['object'])


def legs(node, name, signal, op, segments, cue, longest=LEG):
    """A motion of `node` cut into legs of at most `longest` seconds, each on its own node and fired by its own
    event, so that no script runs on after a restart and none waits. `segments` are [(delta, seconds)]: for 'T' a
    move in `node`'s parent frame (the chain carries no turn), for 'R' a turn about the y axis given as a yaw in
    degrees (turns about one axis add). The first leg's node is a child of `node`; each rests at no offset and moves
    from it to its own leg's delta. The first leg's event is `signal` itself, the others `signal` + 'Leg1',
    'Leg2'... Returns (the innermost node, to carry the moving part; [(seconds, event id)])."""
    pieces = []
    for delta, seconds in segments:
        count = max(1, ceil(seconds / longest - 1e-9))
        for _ in range(count):
            pieces.append((tuple(v / count for v in delta) if op == 'T' else delta / count, seconds / count))
    events, at, carrier = [], cue, node
    for index, (delta, seconds) in enumerate(pieces):
        carrier = carrier.child(f'{name}Leg{index}')
        event = f'{signal}Leg{index}' if index else signal
        if op == 'T':
            carrier.tween(event, [('T', (0, 0, 0), delta, seconds)])
        else:
            carrier.tween(event, [('R', (0, 0, 0), (0, delta, 0), seconds)])
        events.append((round(at, 4), event))
        at += seconds
    return carrier, events


def _placement(name, z, x=0.0, yaw=0.0):
    return {'name': name, 'point': f'{x:.4g},0,{z:.6g},0,{sin(yaw / 2):.5g},0,{cos(yaw / 2):.5g}', 'scale': '1,1,1'}


def _overtake(root, name, signal, path, speed, behind, seconds, cut=False):
    """A node that comes up from `behind` metres back at `speed` m/s and goes on ahead.

    `path` is [(x, y)] waypoints spread evenly over the run. The node waits far off to the
    side, out of sight, and returns there afterwards. Returns the node, the lead (the seconds
    between the cue and the moment it is level with the player) and the events after the cue's.

    `cut`: the run is a chain of legs of at most LEG seconds, each its own event (`legs`), for a
    flight that is in view of the start of the level, where a restart must not leave it flying on.
    """
    lead = behind / (speed - SPEED)
    start = -behind * speed / (speed - SPEED)
    x0, y0 = path[0]
    away = (x0 + (80 if x0 >= 0 else -80), y0 + 40, start)
    count = max(1, len(path) - 1)
    points = [(xa, ya, start + speed * seconds * index / count) for index, (xa, ya) in enumerate(path[:count + 1])]
    if len(points) == 1:
        points.append((x0, y0, start + speed * seconds))
    if not cut:
        run = root.child(name + 'Run', at=away, rot=euler(y=180))
        steps = [('T', away, points[0], .01)]
        steps += [('T', a, b, seconds / count) for a, b in zip(points, points[1:])]
        steps.append(('T', points[-1], away, .01))
        run.tween(signal, steps)
        return run, lead, []
    # In legs: the run node jumps from where it waits to the start of the path on the cue; the legs carry it along
    # the path; at its end a last switch puts it back out of sight where it waited (a constant jump on its own event).
    run = root.child(name + 'Run', at=away)
    run.tween(signal, [('T', away, points[0], .01)])
    segments = [(tuple(b[k] - a[k] for k in range(3)), seconds / count) for a, b in zip(points, points[1:])]
    carrier, events = legs(run, name, signal, 'T', segments, 0.0)
    events = events[1:]                     # the first leg goes on the cue, with the run node's jump
    gone = carrier.child(name + 'Gone')
    off = tuple(away[k] - points[-1][k] for k in range(3))
    gone.tween(signal + 'Gone', [('T', off, off, .01)])
    events.append((round(seconds, 4), signal + 'Gone'))
    turned = gone.child(name + 'Craft', rot=euler(y=180))
    return turned, lead, events


# --------------------------------------------------------------------------
# Craft. Each is drawn nose toward -z and turned round by its run node.
# --------------------------------------------------------------------------
def _gunship(node, p):
    """A flat delta with two outrigger pods, each carrying a long gun."""
    hull, line = node.shape(p.hull), node.shape(p.line)
    half = ((0, -3.4), (.9, -1.2), (3.6, 1.3), (3.2, 2.1), (1.1, 1.3), (0, 1.8))
    outline = half + tuple((-x, z) for x, z in reversed(half[1:-1]))
    hull.profile(outline, -.22, .22, axis='y', bevel=.08)
    hull.box((0, .38, .2), (.7, .4, 2.2), taper=(.5, .6))
    node.shape(p.hot).box((0, .42, -.75), (.42, .2, .5), taper=(.6, .5))            # canopy slit
    for side in (-1, 1):
        node.shape(p.plate).box((side * 2.2, -.42, .5), (.6, .5, 2.4))
        node.shape(p.plate).tube((side * 2.2, -.5, -.7), (side * 2.2, -.5, -3.0), .09, sides=5)
        line.box((side * 2.2, -.5, -3.02), (.14, .14, .06))
        line.box((side * 2.25, .24, .05), (.06, .03, 3.5), rot=euler(y=side * 47), at=(0, 0, 0))
        node.shape(p.hot).box((side * 2.2, -.42, 1.72), (.4, .3, .06))               # engines
        hull.plate(((side * 3.2, .2, 1.2), (side * 3.4, .2, 2.0), (side * 3.7, 1.2, 2.3), (side * 3.6, 1.2, 1.7)), .08)
    line.box((0, -.24, .3), (.5, .03, 2.6))


def _barge(node, p):
    """A low, wide freight barge that rides half a metre off the road under a strip of light."""
    hull, line = node.shape(p.hull), node.shape(p.line)
    hull.profile(((-4.6, .5), (-4.6, 1.1), (-3.7, 1.5), (3.8, 1.5), (4.6, 1.0), (4.3, .5)), -2.2, 2.2, bevel=.25)
    node.shape(p.plate).box((0, 2.1, -3.5), (2.6, 1.2, 1.5), taper=(.8, .6))        # the cab, forward
    node.shape(p.hot).box((0, 2.2, -4.28), (1.8, .3, .05))
    for index, z in enumerate((-1.4, .9, 3.1)):
        node.shape(p.plate).box((0, 2.05, z), (3.4, 1.1, 1.9))
        line.box((0, 2.05, z - .96), (3.0, .08, .03))
        for side in (-1, 1):
            line.box((side * 1.71, 2.05, z), (.03, .7, .1 + .3 * (index % 2)))
    for side in (-1, 1):
        line.box((side * 2.21, 1.0, 0), (.03, .1, 8.4))
        node.shape(p.hot).box((side * 1.2, .44, 0), (.5, .06, 8.2))                  # lift strips underneath
        hull.box((side * 2.5, 1.2, 3.6), (.5, .9, 1.6), taper=(.6, .8))
        node.shape(p.hot).box((side * 2.5, 1.2, 4.42), (.3, .5, .05))


def _drone(shape, light, at):
    x, y, z = at
    shape.lathe((x, y - .28, z), (x, y + .28, z), ((0, .05), (.5, .42), (1, .05)), sides=4)
    light.box((x, y, z - .44), (.5, .05, .05))
    light.box((x, y - .3, z), (.1, .08, .1))


def _sentinel(name, signal, side, p, cue=0.0):
    """A tripod eight metres tall. Its head follows the player past and then looks away up the road.

    The turn is a chain of legs under the head (`legs`), each its own event from `cue`; it is not turned back
    afterwards (no wait in a script): the head rests looking down the road at whoever is coming, the state that is
    true if its events never come. -> (model, [(seconds, event id)])."""
    root = Node(name)
    legs_, line = root.shape(p.hull), root.shape(p.line)
    hub = (0, 6.2, 0)
    for index in range(3):
        angle = pi / 2 + index * 2 * pi / 3
        foot = (2.6 * cos(angle), 0, 2.6 * sin(angle))
        knee = (1.9 * cos(angle), 3.6, 1.9 * sin(angle))
        legs_.tube(foot, knee, .16, .12, sides=5)
        legs_.tube(knee, hub, .12, .2, sides=5)
        root.shape(p.hot).box((knee[0], knee[1], knee[2]), (.34, .34, .34))
        legs_.lathe(foot, (foot[0], .12, foot[2]), ((0, .5), (1, .3)), sides=6)
        line.box((foot[0], .14, foot[2]), (.5, .03, .5))
    root.shape(p.plate).lathe((0, 6.0, 0), (0, 6.5, 0), ((0, .5), (1, .7)), sides=6)
    start = 180 - side * 55            # looking back down the road at whoever is coming
    turn = side * 95
    neck = root.child(name + 'Neck', at=(0, 6.5, 0), rot=euler(y=start))
    head, events = legs(neck, name + 'Head', signal, 'R', [(turn * .55, 2.6), (turn * .45, 1.4), (turn * .9, 2.2)], cue)
    head.shape(p.hull).profile(((-1.3, .1), (-1.5, .6), (-.6, 1.2), (.9, 1.1), (1.2, .5), (.8, .05)), -.75, .75, bevel=.15)
    head.shape(p.line).box((0, .58, -1.46), (1.1, .12, .06))                         # the eye
    for cheek in (-1, 1):
        head.shape(p.plate).tube((cheek * .9, .35, -.4), (cheek * .9, .35, -2.0), .08, sides=5)
        head.shape(p.hot).box((cheek * .9, .35, -2.02), (.12, .12, .05))
    head.shape(p.line).box((0, 1.24, .2), (.06, .5, .06))
    return prop(name, root), events


# --------------------------------------------------------------------------
# Set pieces
# --------------------------------------------------------------------------
def _ribbon(name, signal, p, cue=0.0):
    """A skimmer crosses the lane at head height and the ribbon of light it leaves is the thing to duck.

    The game's bar rises inside the ribbon in the last half second (or is invisible, in a
    mod-kit build), so the ribbon and its two pylons are exactly the bar: underside at
    1.375 m, posts from 1.11 to 2.25 m out.

    The sweep is one motion on the cue; each pylon comes up on its own event as the ribbon reaches it (no wait
    in a script). Nothing is put back: the ribbon stays across the road behind the player. -> (model, events)."""
    root = Node(name)
    thick, top = (.75, 2.14) if p.modkit else (1.0, 2.46)
    low = 1.345
    cut = root.child(name + 'Cut', at=(-34, 0, 0))
    cut.shape(p.line).box((-30, (low + top) / 2, 0), (60, top - low, thick))
    cut.shape(p.hot).box((-30, low + .03, -thick / 2 - .01), (60, .06, .02))        # the edge to get under
    body = cut.shape(p.hull)
    body.profile(((-.4, 1.5), (-.9, 1.9), (.2, 2.3), (1.9, 2.0), (2.6, 1.75), (1.6, 1.45)), -.45, .45, axis='z', bevel=.1)
    cut.shape(p.hot).box((2.2, 1.8, 0), (.5, .08, .96))
    for side in (-1, 1):
        body.box((.6, 1.55, side * .7), (1.8, .12, .5), taper=(.5, .6))
    cut.tween(signal, [('T', (-34, 0, 0), (34, 0, 0), 1.25)])
    events = [(round(cue, 4), signal)]
    for index, side in enumerate((-1, 1)):
        pylon = root.child(f'{name}Pylon{index}', at=(side * 1.68, -1.5, 0))
        pylon.shape(p.hull).box((0, low / 2, 0), (1.14, low, thick))
        pylon.shape(p.line).box((-side * .56, low / 2, -thick / 2 - .01), (.05, low, .02))
        pylon.shape(p.hot).box((0, low - .02, -thick / 2 - .01), (1.14, .05, .02))
        rise = f'{signal}Pylon{index}'
        pylon.tween(rise, [('T', (side * 1.68, -1.5, 0), (side * 1.68, 0, 0), .22)])
        events.append((round(cue + .62 + .05 * index, 4), rise))
    return prop(name, root), events


def _derez_wall(name, signal, p, cue=0.0):
    """A wall of light panels across the road that breaks into blocks and falls through the floor.

    From the middle outward and from the bottom up, so the way through opens first: the blocks that go together
    share an event at their own moment after `cue` (no wait in a script). They are not put back: they lie
    under the floor once fallen. -> (model, [(seconds, event id)])."""
    root = Node(name)
    for side in (-1, 1):
        root.shape(p.hull).box((side * 5.6, 2.6, 0), (.8, 5.2, .8))
        root.shape(p.line).box((side * 5.17, 2.6, -.41), (.06, 5.0, .03))
    root.shape(p.hull).box((0, 5.0, 0), (10.4, .4, .6))
    columns, rows = 6, 3
    waits = sorted({round(.05 * abs(index % columns - 2.5) + .09 * (index // columns), 4) for index in range(columns * rows)})
    moments = {wait: f'{signal}{order}' if order else signal for order, wait in enumerate(waits)}
    for index in range(columns * rows):
        column, level = index % columns, index // columns
        at = (-4.0 + column * 1.6, .78 + level * 1.5, 0)
        fall = root.child(f'{name}Fall{index}', at=at)
        spin = fall.child(f'{name}Spin{index}')
        spin.shape(p.line).box((0, 0, 0), (1.5, 1.4, .06))
        for dx, dy in ((-.4, -.35), (.4, .35)):
            spin.shape(p.hot).box((dx, dy, 0), (.5, .5, .12))
        wait = round(.05 * abs(column - 2.5) + .09 * level, 4)
        event = moments[wait]
        drift = (at[0] * 1.12, at[1] - 1.2, -.4 - .3 * (index % 3))
        down = (at[0] * 1.2, -2.4, -.8 - .3 * (index % 3))
        fall.tween(event, [('T', at, drift, .22), ('T', drift, down, .38)])
        turn = (70 - 30 * (index % 4), 40 * (index % 3) - 40, 50 + 25 * (index % 5))
        spin.tween(event, [('R', (0, 0, 0), turn, .6)])
    return prop(name, root), [(round(cue + wait, 4), event) for wait, event in sorted(moments.items())]


def grid_craft(times, modkit=False):
    """Models, (placement, wake time) pairs and events.

    `times` (seconds): gunships, barges, drones as [(alongside, side)]; sentinels as
    [(passing, side)]; ribbon the duck it is built round; derez the drop it opens on.
    """
    p = GridPalette(modkit)
    models, active, events = [], [], []

    def flyer(kind, index, at, build, path, speed, behind, seconds, cut=False):
        name, signal = f'Grid{kind}{index}', f'GunkataGrid{kind}{index}'
        root = Node(name)
        run, lead, after = _overtake(root, name, signal, path, speed, behind, seconds, cut)
        build(run)
        models.append(prop(name, root))
        active.append((_placement(name, at * SPEED), at - lead - 1))
        events.append((at - lead, signal))
        events.extend((round(at - lead + t, 4), event) for t, event in after)

    for index, (at, side) in enumerate(times.get('gunships', ()), 1):
        def gunship(run, side=side):
            bank = run.child(f'GridGunship{index}Bank', rot=euler(z=side * 14))
            _gunship(bank, p)
        flyer('Gunship', index, at, gunship, [(side * 5.0, 7.0), (side * 4.2, 5.4), (side * 4.6, 5.8), (side * 7.5, 8.5)],
              11.0, 18.0, 7.0)
    for index, (at, side) in enumerate(times.get('barges', ()), 1):
        flyer('Barge', index, at, lambda run: _barge(run, p), [(side * 10.2, 0), (side * 10.2, 0)], 6.2, 12.0, 11.0)
    for index, (at, side) in enumerate(times.get('drones', ()), 1):
        def drones(run):
            shape, light = run.shape(p.plate), run.shape(p.line)
            for rank in range(5):
                wing = (rank + 1) // 2 * (1 if rank % 2 else -1)
                _drone(shape, light, (wing * 1.5, .25 * abs(wing), abs(wing) * 1.4))
        # The first flight crosses over the opening slalom, in view from the start: in legs.
        flyer('Drones', index, at, drones, [(side * 6.0, 5.2), (side * 3.4, 4.4), (-side * 3.4, 4.6), (-side * 7.0, 6.2)],
              10.0, 15.0, 6.6, cut=True)
    for index, (at, side) in enumerate(times.get('sentinels', ()), 1):
        name, signal = f'GridSentinel{index}', f'GunkataGridSentinel{index}'
        # The head turns for 6.2 s from 3.4 s before the player passes, in legs, each its own event.
        model, turns = _sentinel(name, signal, side, p, cue=at - 3.4)
        models.append(model)
        active.append((_placement(name, at * SPEED, side * 10.6), at - 9))      # its feet clear of the cycles' walls at 7 m
        events.extend(turns)
    if 'ribbon' in times:
        name, signal = 'GridRibbonCutter', 'GunkataGridRibbonCutter'
        cue = times['ribbon'] - 2.9
        # Back to rest when the player is four metres past the ribbon.
        model, cues = _ribbon(name, signal, p, cue)
        models.append(model)
        active.append((_placement(name, times['ribbon'] * SPEED + .5), cue - 4))
        events.extend(cues)
    if 'derez' in times:
        name, signal = 'GridDerezWall', 'GunkataGridDerezWall'
        cue = times['derez'] - .55
        model, cues = _derez_wall(name, signal, p, cue)
        models.append(model)
        active.append((_placement(name, times['derez'] * SPEED + 7.0), cue - 8))
        events.extend(cues)
    return models, active, events
