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
"""
from math import cos, pi, sin

from . import modelkit as mk
from .modelkit import BODY, GLOW, INVERT, Node, euler, prop

SPEED = 3.0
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


def _placement(name, z, x=0.0, yaw=0.0):
    return {'name': name, 'point': f'{x:.4g},0,{z:.6g},0,{sin(yaw / 2):.5g},0,{cos(yaw / 2):.5g}', 'scale': '1,1,1'}


def _overtake(root, name, signal, path, speed, behind, seconds):
    """A node that comes up from `behind` metres back at `speed` m/s and goes on ahead.

    `path` is [(x, y)] waypoints spread evenly over the run. The node waits far off to the
    side, out of sight, and returns there afterwards. Returns the node and the lead: the
    seconds between the cue and the moment it is level with the player.
    """
    lead = behind / (speed - SPEED)
    start = -behind * speed / (speed - SPEED)
    x0, y0 = path[0]
    away = (x0 + (80 if x0 >= 0 else -80), y0 + 40, start)
    run = root.child(name + 'Run', at=away, rot=euler(y=180))
    legs = max(1, len(path) - 1)
    steps = [('T', away, (x0, y0, start), .01)]
    for index in range(legs):
        (xa, ya), (xb, yb) = path[index], path[min(index + 1, len(path) - 1)]
        a = (xa, ya, start + speed * seconds * index / legs)
        b = (xb, yb, start + speed * seconds * (index + 1) / legs)
        steps.append(('T', a, b, seconds / legs))
    steps.append(('T', steps[-1][2], away, .01))
    run.tween(signal, steps)
    return run, lead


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


def _sentinel(name, signal, side, p):
    """A tripod eight metres tall. Its head follows the player past and then looks away up the road."""
    root = Node(name)
    legs, line = root.shape(p.hull), root.shape(p.line)
    hub = (0, 6.2, 0)
    for index in range(3):
        angle = pi / 2 + index * 2 * pi / 3
        foot = (2.6 * cos(angle), 0, 2.6 * sin(angle))
        knee = (1.9 * cos(angle), 3.6, 1.9 * sin(angle))
        legs.tube(foot, knee, .16, .12, sides=5)
        legs.tube(knee, hub, .12, .2, sides=5)
        root.shape(p.hot).box((knee[0], knee[1], knee[2]), (.34, .34, .34))
        legs.lathe(foot, (foot[0], .12, foot[2]), ((0, .5), (1, .3)), sides=6)
        line.box((foot[0], .14, foot[2]), (.5, .03, .5))
    root.shape(p.plate).lathe((0, 6.0, 0), (0, 6.5, 0), ((0, .5), (1, .7)), sides=6)
    start = 180 - side * 55            # looking back down the road at whoever is coming
    head = root.child(name + 'Head', at=(0, 6.5, 0), rot=euler(y=start))
    head.shape(p.hull).profile(((-1.3, .1), (-1.5, .6), (-.6, 1.2), (.9, 1.1), (1.2, .5), (.8, .05)), -.75, .75, bevel=.15)
    head.shape(p.line).box((0, .58, -1.46), (1.1, .12, .06))                         # the eye
    for cheek in (-1, 1):
        head.shape(p.plate).tube((cheek * .9, .35, -.4), (cheek * .9, .35, -2.0), .08, sides=5)
        head.shape(p.hot).box((cheek * .9, .35, -2.02), (.12, .12, .05))
    head.shape(p.line).box((0, 1.24, .2), (.06, .5, .06))
    turn = side * 95
    head.tween(signal, [('R', (0, start, 0), (0, start + turn * .55, 0), 2.6),
                        ('R', (0, start + turn * .55, 0), (0, start + turn, 0), 1.4),
                        ('R', (0, start + turn, 0), (0, start + turn * 1.9, 0), 2.2)])
    return prop(name, root)


# --------------------------------------------------------------------------
# Set pieces
# --------------------------------------------------------------------------
def _ribbon(name, signal, p):
    """A skimmer crosses the lane at head height and the ribbon of light it leaves is the thing to duck.

    The game's bar rises inside the ribbon in the last half second (or is invisible, in a
    mod-kit build), so the ribbon and its two pylons are exactly the bar: underside at
    1.375 m, posts from 1.11 to 2.25 m out.
    """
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
    for index, side in enumerate((-1, 1)):
        pylon = root.child(f'{name}Pylon{index}', at=(side * 1.68, -1.5, 0))
        pylon.shape(p.hull).box((0, low / 2, 0), (1.14, low, thick))
        pylon.shape(p.line).box((-side * .56, low / 2, -thick / 2 - .01), (.05, low, .02))
        pylon.shape(p.hot).box((0, low - .02, -thick / 2 - .01), (1.14, .05, .02))
        pylon.tween(signal, [('W', .62 + .05 * index), ('T', (side * 1.68, -1.5, 0), (side * 1.68, 0, 0), .22)])
    return prop(name, root)


def _derez_wall(name, signal, p):
    """A wall of light panels across the road that breaks into blocks and falls through the floor."""
    root = Node(name)
    for side in (-1, 1):
        root.shape(p.hull).box((side * 5.6, 2.6, 0), (.8, 5.2, .8))
        root.shape(p.line).box((side * 5.17, 2.6, -.41), (.06, 5.0, .03))
    root.shape(p.hull).box((0, 5.0, 0), (10.4, .4, .6))
    columns, rows = 6, 3
    for index in range(columns * rows):
        column, level = index % columns, index // columns
        at = (-4.0 + column * 1.6, .78 + level * 1.5, 0)
        fall = root.child(f'{name}Fall{index}', at=at)
        spin = fall.child(f'{name}Spin{index}')
        spin.shape(p.line).box((0, 0, 0), (1.5, 1.4, .06))
        for dx, dy in ((-.4, -.35), (.4, .35)):
            spin.shape(p.hot).box((dx, dy, 0), (.5, .5, .12))
        # From the middle outward and from the bottom up, so the way through opens first.
        wait = .05 * abs(column - 2.5) + .09 * level
        drift = (at[0] * 1.12, at[1] - 1.2, -.4 - .3 * (index % 3))
        down = (at[0] * 1.2, -2.4, -.8 - .3 * (index % 3))
        fall.tween(signal, [('W', wait), ('T', at, drift, .22), ('T', drift, down, .38)])
        turn = (70 - 30 * (index % 4), 40 * (index % 3) - 40, 50 + 25 * (index % 5))
        spin.tween(signal, [('W', wait), ('R', (0, 0, 0), turn, .6)])
    return prop(name, root)


def grid_craft(times, modkit=False):
    """Models, (placement, wake time) pairs and events.

    `times` (seconds): gunships, barges, drones as [(alongside, side)]; sentinels as
    [(passing, side)]; ribbon the duck it is built round; derez the drop it opens on.
    """
    p = GridPalette(modkit)
    models, active, events = [], [], []

    def flyer(kind, index, at, build, path, speed, behind, seconds):
        name, signal = f'Grid{kind}{index}', f'GunkataGrid{kind}{index}'
        root = Node(name)
        run, lead = _overtake(root, name, signal, path, speed, behind, seconds)
        build(run)
        models.append(prop(name, root))
        active.append((_placement(name, at * SPEED), at - lead - 1))
        events.append((at - lead, signal))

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
        flyer('Drones', index, at, drones, [(side * 6.0, 5.2), (side * 3.4, 4.4), (-side * 3.4, 4.6), (-side * 7.0, 6.2)],
              10.0, 15.0, 6.6)
    for index, (at, side) in enumerate(times.get('sentinels', ()), 1):
        name, signal = f'GridSentinel{index}', f'GunkataGridSentinel{index}'
        models.append(_sentinel(name, signal, side, p))
        active.append((_placement(name, at * SPEED, side * 10.6), at - 9))      # its feet clear of the cycles' walls at 7 m
        events.append((at - 3.4, signal))
    if 'ribbon' in times:
        name, signal = 'GridRibbonCutter', 'GunkataGridRibbonCutter'
        models.append(_ribbon(name, signal, p))
        cue = times['ribbon'] - 2.9
        active.append((_placement(name, times['ribbon'] * SPEED + .5), cue - 4))
        events.append((cue, signal))
    if 'derez' in times:
        name, signal = 'GridDerezWall', 'GunkataGridDerezWall'
        models.append(_derez_wall(name, signal, p))
        cue = times['derez'] - .55
        active.append((_placement(name, times['derez'] * SPEED + 7.0), cue - 8))
        events.append((cue, signal))
    return models, active, events
