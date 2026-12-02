"""The frame of the level `fates`: the World that collects models and placements, the ground, the obstacle shells
of each place and the platforms raised enemies stand on.

The route (z = 3 t): a corridor of laser gates and a catwalk over the reactor's generator shaft; a glass gallery
on the floor of the sea between the city's domes; a causeway through the lava works. The places themselves are in
fates_reactor, fates_sea and fates_lava; the ending in fates_finale.

Conventions (docs/worlds.md): a thing beside the lane has its face on +x and is placed on the left as it is, on the
right with a yaw of 180.
"""
from math import floor

from ..modelkit import Node, euler
from ..obstacle_shells import CENTRES, UNDERSIDE
from . import placement
from .fates_palette import SPEED, awake, entry

CATWALK = 2.4                       # half width of the catwalk over the shaft: whoever stands off it, on a platform


class World:
    """Collects models once each, static placements, and animated props with their wake times and events."""

    def __init__(self, p, chart):
        self.p, self.chart = p, chart
        self.models, self.static, self.active, self.events = {}, [], [], []
        self.dressed = []
        # (x, y, z, structure name) of every raised spot that a structure of the place carries: a balcony, a catwalk,
        # a terrace. pads() puts a bare pad only under the raised spots no structure took (the fallback).
        self.footings = []
        # Where enemies stand on the floor, and where the ones who run in start: tall dressing keeps clear of both.
        self.spots = []
        reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
        for seconds, row in chart.rows.items():
            for target in row['targets']:
                if target['enemyType'] in ('Shield', 'FlyingBomb', 'Mounted Enemy'):
                    continue
                col, level = (int(v) for v in target['placement'].split(','))
                offset = [float(v) for v in target['enemyOffset'].split(',')]
                x, z = col * 3 + offset[0], seconds * SPEED + reach[target['distance']] + offset[2]
                self.spots.append((x, z))
                if level == 0 and col and not target['enemySequence'].startswith(('BeatSpawn', '__RobotLand')):
                    self.spots.extend((x + (1 if col > 0 else -1) * step, z) for step in (1.5, 3.0, 5.0))

    def model(self, name, fill, *args, **more):
        if name not in self.models:
            node = Node(name)
            fill(node, self.p, *args, **more)
            self.models[name] = node
        return name

    def put(self, name, x, z, y=0.0, yaw=0.0, scale=1.0):
        self.static.append(placement(name, x, y, z, yaw, scale))

    def side(self, name, side, out, z, y=0.0, turn=0.0):
        """A thing with its face on +x, `out` metres from the lane on one side, facing it."""
        self.put(name, side * out, z, y, turn if side < 0 else 180 - turn)

    def footing(self, x, y, z, name):
        """Record that the structure `name` carries the raised spot (x, y, z): no pad goes there."""
        self.footings.append((x, y, z, name))

    def carried(self, x, y, z):
        """The structure carrying the raised spot (x, y, z), or None (matched as the build matches a perch)."""
        for a, b, c, name in self.footings:
            if abs(x - a) < .3 and abs(y - b) < .2 and abs(z - c) < .6:
                return name
        return None

    def free(self, x, z, radius=1.6):
        return all(abs(x - a) > radius or abs(z - b) > radius for a, b in self.spots)

    def dress(self, name, x, z, yaw=0.0, radius=1.6, y=0.0, scale=1.0):
        """Place a prop unless somebody stands or runs there."""
        if self.free(x, z, radius):
            self.put(name, x, z, y, yaw, scale)
            self.dressed.append((x, z))
            return True
        return False

    def stage(self, root, signal, at, x, z, wake=3.0, yaw=0.0, until=None, y=0.0):
        """An animated prop: its model, where it is placed, when it wakes, and the event that starts it."""
        self.models[root.name] = root
        self.active.append((placement(root.name, x, y, z, yaw), max(0.0, at - wake), until if until is not None else at + 8.0))
        if signal:
            self.events.append((round(at, 4), signal))

    def art(self):
        cells = {}
        for member in self.static:
            cells.setdefault(floor(float(member['point'].split(',')[2]) / 16), []).append(member)
        static = [{'range': f'{max(-1, cell - 4)},{cell + 2}', 'members': members} for cell, members in sorted(cells.items())]
        dynamic = []
        for member, wake, until in self.active:
            first = floor(wake * SPEED / 16) - 1
            last = max(floor(float(member['point'].split(',')[2]) / 16) + 1, floor(until * SPEED / 16) + 1, first + 2)
            dynamic.append({'range': f'{max(-1, first)},{last}', 'members': [member]})
        return {'propsDictionary': [entry(node) for node in self.models.values()], 'staticProps': [], 'dynamicProps': [],
                'staticCullingRanges': static, 'dynamicCullingRanges': dynamic}


# ---------------------------------------------------------------- ground
def ground(duration, where):
    """The .pw_geo: a flat floor collider under the lane everywhere, and a visible ground that is level except under
    the generator shaft, where it drops away out of sight: there the only floor is the catwalk, a prop."""
    from ..export import VERSION
    from ..terrain import SLICE, _face, _mesh

    pit = where['shaft']
    last = int((duration * SPEED + 60) // SLICE) + 1
    slices, chunks = [], []
    for index in range(-1, last + 1):
        z = index * SLICE
        mesh = _mesh(index)
        for near in (z, z + SLICE / 2):
            far = near + SLICE / 2
            y = -46.0 if pit[0] - 4 < (near + far) / 2 < pit[1] + 4 else -.06
            _face(mesh, ((-48, y, near), (-48, y, far), (48, y, far), (48, y, near)), (0, 0, z))
        slices.append(mesh)
        for cy in range(-3, 3):
            for cx in range(-3, 3):
                chunk = _mesh(f'{cx},{cy},{index}')
                if cy == 0 and cx in (-1, 0):
                    low, high = (-6, 0) if cx == -1 else (0, 6)
                    _face(chunk, ((low, 0, z), (low, 0, z + SLICE), (high, 0, z + SLICE), (high, 0, z)), (cx * SLICE, cy * SLICE, z))
                chunks.append(chunk)
    return {'version': VERSION, 'chunkData': chunks, 'chunkSlices': slices}


# ---------------------------------------------------------------- obstacle shells
PROUD = .012                        # relief stands this proud of the collider's front face


def _pillar_shell(node, p, style, wide):
    """What stands round one of the game's pillars. Up to the collider's height (4 m) it is exactly the collider's
    width; what is added is above it, out of reach, and only the face the player comes to is dressed."""
    tall = 4.0 if wide < .8 else 4.14
    half = wide / 2
    z = -(half + PROUD / 2)
    if style == 'Laser':                                  # the frame of a laser wall: two emitters and two rails
        # The wall itself, a flat pane of red light, is laser_pane(): staged on its own, so that it can switch.
        steel, laser = node.shape(p.steel), node.shape(p.laser)
        steel.box((0, .2, 0), (wide, .4, wide))                                       # the floor emitter
        steel.box((0, tall - .2, 0), (wide, .4, wide))                                # and the one above
        for x in (-half + .03, half - .03):
            steel.box((x, tall / 2, 0), (.06, tall - .8, wide * .5))                  # its two rails: the wall's edges
        for y in (.41, tall - .41):
            laser.box((0, y, 0), (wide - .12, .02, .12))                              # the emitters' lit slots
    elif style == 'Glass':                                # a column of the sea city: glass full of lit water, in brass
        navy, gold, blue, white = node.shape(p.navy), node.shape(p.gold), node.shape(p.blue), node.shape(p.white)
        navy.box((0, tall / 2, 0), (wide, tall, wide))
        for y in (.25, 1.4, 2.6, 3.75):
            gold.box((0, y, z), (wide, .16, PROUD))                                    # brass bands
        for x in (-half + .14, half - .14):
            blue.box((x, 2.0, z), (.05, 3.2, PROUD * 1.02))                            # light running up the water
        white.box((0, 2.0, z), (.12, .06, PROUD * 1.04))
        for y in (.25, 1.4, 2.6, 3.75):                                                # rivets on each band
            for x in (-half + .1, 0.0, half - .1):
                gold.box((x, y, z - PROUD * .5), (.05, .05, PROUD))
        for y in (.85, 2.0, 3.15):                                                     # portholes of lit water between them
            gold.box((0, y, z - PROUD * .25), (.3, .3, PROUD * 1.5))
            blue.box((0, y, z - PROUD * .5), (.2, .2, PROUD * 1.02))
        gold.lathe((0, tall, 0), (0, tall + .5, 0), ((0, half), (.5, half * .7), (1, .08)), sides=8)   # above it: a brass cap
        for sx in (-1, 1):                                                              # with a valve wheel either side
            gold.tube((sx * half * .6, tall + .2, 0), (sx * (half + .2), tall + .2, 0), .04, sides=4)
            gold.lathe((sx * (half + .2), tall + .2, 0), (sx * (half + .26), tall + .2, 0), ((0, .16), (1, .16)), sides=6)
        blue.dome((0, tall + .55, 0), (.12, .12, .12), sides=6, bands=2, sweep=180)
    else:                                                 # 'Slag': a column of black basalt split by veins of lava
        rock, lava, black = node.shape(p.rock), node.shape(p.lava), node.shape(p.black)
        black.box((0, tall / 2, 0), (wide, tall, wide))
        for x0, y0, x1, y1 in ((-.2, .2, .05, 1.4), (.05, 1.4, -.12, 2.5), (-.12, 2.5, .15, 3.6), (.15, 3.6, .05, 3.95)):
            lava.plate([(x0 - .03, y0, z), (x0 + .03, y0, z), (x1 + .03, y1, z), (x1 - .03, y1, z)], PROUD)
        lava.box((0, .12, z), (wide - .1, .1, PROUD))
        rock.box((.05, tall + .35, 0), (wide * .9, .7, wide * .9), taper=(.4, .5), top_shift=(.1, 0))   # above it: a broken top
        rock.box((-.2, tall + .2, .1), (wide * .45, .5, wide * .5), taper=(.3, .4), top_shift=(-.08, .05))
        lava.box((0, tall + .02, 0), (wide * .7, .04, wide * .7))                                   # lava welling in the break
        for y in (.9, 2.0, 3.1):                                                                    # basalt joints across the face
            rock.box((0, y, z - PROUD * .5), (wide, .04, PROUD))


def _bar_shell(node, p, style, kind, modkit):
    """What stands round one of the game's bars: a beam whose underside is the bar's, on two posts. The beam and the
    posts are exactly the collider's in the Gunkata build; what is added is above the beam or beyond the posts."""
    low = UNDERSIDE[kind] - (0 if modkit else .03)
    if modkit:
        beam, deep, top, posts, post_wide = 4.0, .75, low + .75, 1.625, .75
    else:
        beam, deep, top, posts, post_wide = 4.5, 1.0, 2.46, 1.68, 1.14
    front = -deep / 2 - PROUD / 2
    middle = (low + top) / 2
    if style == 'Laser':                                  # the frame of a low laser wall: two emitter posts and a top rail
        # The wall between the posts, a flat pane of red light whose lower edge is the bar's underside, is laser_pane().
        steel, laser = node.shape(p.steel), node.shape(p.laser)
        steel.box((0, top - .02, 0), (beam - post_wide * 2, .04, deep * .5))          # the rail along its top
        for end in (-1, 1):
            x = end * posts
            steel.box((x, (top + .3) / 2, 0), (post_wide, top + .3, deep))
            laser.box((x - end * (post_wide / 2 + .002), (low + top) / 2, 0), (.004, top - low, .12))    # the emitters' lit slots
            laser.box((x, low * .5, front), (post_wide - .2, .06, PROUD))
            laser.box((x, low * .8, front), (.06, low * .4, PROUD))
    elif style == 'Glass':                                # a brass pipe of lit water between two pump housings
        navy, gold, blue = node.shape(p.navy), node.shape(p.gold), node.shape(p.blue)
        navy.box((0, middle, 0), (beam, top - low, deep))
        for x in (-1.0, 0.0, 1.0):
            gold.box((x, middle, -PROUD / 2), (.16, top - low + PROUD, deep + PROUD))
        blue.box((0, low + .06, front), (beam - post_wide * 2 - .2, .06, PROUD))         # the lip to get under
        blue.box((0, middle + .1, front), (beam - post_wide * 2 - .2, .03, PROUD))
        for end in (-1, 1):
            x = end * posts
            gold.box((x, low / 2, 0), (post_wide, low, deep))
            blue.box((x, low * .6, front), (post_wide - .2, .05, PROUD))
            gold.dome((x, top, 0), (post_wide / 2, .3, deep / 2), sides=8, bands=2, sweep=90)   # above it: a dome on each housing
            blue.dome((x, top + .3, 0), (.08, .08, .08), sides=6, bands=2, sweep=180)          # a lamp on its crown
            for y in (low * .3, low * .85):                                                    # rivet rows on the housing's face
                for dx in (-.25, 0.0, .25):
                    gold.box((x + dx, y, front - PROUD), (.05, .05, PROUD))
            gold.box((x, low * .45, front - PROUD * .5), (.3, .3, PROUD * 1.5))                # a gauge plate
            blue.box((x, low * .45, front - PROUD * 1.5), (.2, .2, PROUD))
        for x in (-.5, .5):                                                                    # above the pipe: a valve wheel on a stem
            gold.tube((x, top, 0), (x, top + .35, 0), .04, sides=4)
            gold.lathe((x, top + .35, 0), (x, top + .4, 0), ((0, .2), (1, .2)), sides=6)
        gold.tube((-posts, top + .15, 0), (posts, top + .15, 0), .06, sides=5)                  # and a feed line between the domes
    else:                                                 # 'Slag': an ore conveyor's girder between two rock stacks
        steel, lava, rock, black = node.shape(p.steel), node.shape(p.lava), node.shape(p.rock), node.shape(p.black)
        steel.box((0, middle, 0), (beam, top - low, deep))
        for x in (-1.3, -.45, .45, 1.3):
            lava.box((x, middle, front), (.3, .08, PROUD))                               # hot rivets
        lava.box((0, low + .05, front), (beam - post_wide * 2, .05, PROUD))               # the lip to get under
        for end in (-1, 1):
            x = end * posts
            black.box((x, low / 2, 0), (post_wide, low, deep))
            lava.plate([(x - .1, .1, front), (x + .05, .1, front), (x + .15, low - .1, front), (x, low - .1, front)], PROUD)
        for x in (-1.6, -.5, .6, 1.5):                                                   # above it: ore on the belt
            rock.box((0, 0, 0), (.5, .28, .5), taper=(.6, .6), rot=euler(y=37 * x), at=(x, top + .1, 0))


def shell_style(where, z):
    if z < where['door']:
        return 'Laser'
    if z < where['hatch']:
        return 'Glass'
    return 'Slag'


RELIGHT = 1.0                       # s after a laser pane goes out (the player 2 beats past it) that it is lit again
# The earliest any of the level's events fires. The first build fired the corridor's events 0.06-0.11 s into the song;
# on a replay those walls misbehaved (round 3, 2026-12-01), and no other level fires one before 0.38 s.
FIRST_SIGNAL = 1.0


# A restart (round 3, 2026-12-01, the headset recording): on a fresh load the panes and curtains of the corridor were
# right; on every restart a step that came after a wait inside a script landed late or not at all (a gate's curtain,
# shut on its event, stayed shut while the player went under the bar behind it), and a long wait landed early even on a
# fresh load (a gate's flash, 1.3-6.5 s into its script, showed about 2 s early, in front of the player). So no switch of
# a pane or a curtain waits for anything longer than a beat or a second: every change is its own event at its own
# song time, carried by its own node, whose script is a constant (absolute) value held for 0.01 s, or a flicker that
# comes back within a beat. docs/worlds.md, "Set pieces must survive a restart".
SWITCH = .01                        # s: every switch is a 0.01 s step to a constant value (start = end)
FLICKER_LONGEST = 1.2               # s: the longest any pane or curtain script runs, waits included


def _switch(value, then=None, after=0.0):
    """A script that puts a node at `value` (start = end: right even if the game applies only the step's start), and,
    given `then`, puts it at `then` `after` seconds later."""
    steps = [('S', value, value, SWITCH)]
    if then is not None:
        steps += [('W', max(SWITCH, after - SWITCH)), ('S', then, then, SWITCH)]
    return steps


def laser_pane(p, name, cue, kind, modkit, beat, lead=8):
    """The wall of a laser gate as in the film: a flat pane of red light filling its frame (_pillar_shell or
    _bar_shell, 'Laser'), not a lattice of beams. A deep red field, a brighter heart, and a bright edge where it meets
    the frame; a bar's pane has its bright edge on the lip the player ducks under. It stands lit; eight beats before
    the obstacle's cue it cuts out and comes back on the beat, twice, holds from four beats before the cue (1.6 s: the
    player reads it), and goes out two beats after the player is through, lit again RELIGHT seconds later.

    -> (root, [(seconds, event id)]). Each change is its own event on its own node (a chain of switches above the
    field, each at scale 1 at rest): a flicker is one node that goes out and comes back within a beat; the going out
    behind the player is one node that comes back RELIGHT seconds later. A pane is lit unless one of its switches is
    out at that moment, so a lost, late or repeated event, or a restart part-way, can at worst leave a pane lit or
    dark for a beat; it rests lit, the state that tells the truth about the obstacle.

    In a mod-kit build the pane is see-through (fates_palette.GATES = 'glass'): red glass with added red light for its
    heart, so what is beyond shows through it; with GATES = 'solid', and in a stock build, it is opaque. Either way it
    is exactly the collider's face."""
    root = Node(name)
    if kind == 'Sidestep':
        wide, low, high = (.75 if modkit else .86) - .12, .4, 3.6
        edges = [((x, 0, 0), (.02, high - low, .036)) for x in (-wide / 2 + .01, wide / 2 - .01)]
    else:
        low = UNDERSIDE[kind] - (0 if modkit else .03)
        wide, high = (4.0 - .75 * 2) if modkit else (4.5 - 1.14 * 2), low + (.75 if modkit else 2.46 - low) - .04
        edges = [((0, .012, 0), (wide, .024, .036))]                                    # the lip, bright
    tall = high - low
    off, on = (1, .001, 1), (1, 1, 1)               # a switch collapses what is under it onto the lower emitter
    # Beats from the cue: out and back twice, then held, and out two beats after the cue; a gate near the start of
    # the song skips the flickers that would come before FIRST_SIGNAL (`lead` is how many beats before the cue the
    # first may come).
    switches = [(f'{name}Flick{index}', cue + at * beat, _switch(off, on, beat))
                for index, at in enumerate((-8, -5)) if at >= -lead]
    switches.append((f'{name}Out', cue + 2 * beat, _switch(off, on, RELIGHT)))
    holder, events = root.child(name + 'Emitter', at=(0, low, 0)), []
    for signal, at, steps in switches:
        holder = holder.child(signal)
        holder.tween(signal, steps)
        events.append((round(at, 4), signal))
    field = holder.child(name + 'Field')
    field.shape(p.veil).box((0, tall / 2, 0), (wide, tall, .03))
    for at, size in edges:
        field.shape(p.laser).box((at[0], at[1] if kind != 'Sidestep' else tall / 2, -.006), size)
    heart = field.child(name + 'Heart', at=(0, tall / 2, -.022))
    heart.shape(p.haze).box((0, 0, 0), (wide * .72, tall * (.82 if kind == 'Sidestep' else .6), .012))
    return root, events


def shells(world, where, modkit, beat=None):
    """A shell round every ordinary pillar and bar of the chart, in the style of the place it stands in. A laser
    gate's frame is placed like any shell; its pane is staged on its own (laser_pane), when `beat` is given."""
    wide = .75 if modkit else .86
    index = 0
    for row in world.chart.beat_data():
        z = float(row['time']) * SPEED + .5
        style = shell_style(where, z)
        for obstacle in row['obstacles']:
            kind = obstacle['type']
            x = CENTRES[obstacle['placement']] if kind == 'Sidestep' else 0.0
            if kind == 'Sidestep':
                world.put(world.model(f'ShellFates{style}Pillar', _pillar_shell, style, wide), x, z)
            else:
                world.put(world.model(f'ShellFates{style}{kind}', _bar_shell, style, kind, modkit), x, z)
            if style == 'Laser' and beat:
                cue = float(row['time'])
                name = f'ShellFatesLaserPane{index}'        # a shell's part: the sightline check knows it as the obstacle's
                index += 1
                # No event before FIRST_SIGNAL: a pane near the start skips its first flickers instead.
                lead = max(0, min(8, int((cue - FIRST_SIGNAL) / beat)))
                root, events = laser_pane(world.p, name, cue, kind, modkit, beat, lead)
                world.stage(root, None, events[0][0], x, z, wake=6.0, until=awake(cue + 2 * beat + RELIGHT + 1.0))
                world.events.extend(events)


# ---------------------------------------------------------------- platforms
def _reactor_pad(node, p):
    """A steel platform hanging in the shaft: a deck, a keel, a blue light under it, a strut down into the dark."""
    node.shape(p.steel).box((0, -.1, 0), (1.5, .2, 1.1))
    node.shape(p.white).box((0, -.004, 0), (1.2, .01, .8))
    node.shape(p.blue).box((0, -.22, 0), (1.54, .05, 1.14))
    node.shape(p.steel).box((0, -.6, 0), (.9, .6, .6), taper=(.3, .4), rot=euler(z=180), at=(0, -1.2, 0))
    node.shape(p.steel).tube((0, -.9, .25), (0, -12.0, .6), .07, sides=5)


def _sea_pad(node, p):
    """A brass platform on a stalk, crusted with coral: nothing above the deck."""
    node.shape(p.gold).lathe((0, -.16, 0), (0, 0, 0), ((0, .66), (1, .78)), sides=8)
    node.shape(p.blue).lathe((0, -.22, 0), (0, -.16, 0), ((0, .8), (1, .8)), sides=8)
    node.shape(p.gold).tube((0, -.2, .3), (0, -4.0, .45), .1, .16, sides=6)
    node.shape(p.green).dome((.4, -.3, .1), (.3, .2, .3), sides=6, bands=2, sweep=180)
    node.shape(p.red).dome((-.35, -.32, .2), (.22, .16, .22), sides=6, bands=2, sweep=180)


def _lava_pad(node, p):
    """A grated platform of the lava works on a girder leg; hot light under it."""
    node.shape(p.steel).box((0, -.1, 0), (1.5, .2, 1.2))
    for x in (-.5, -.17, .17, .5):
        node.shape(p.black).box((x, .003, 0), (.06, .01, 1.0))
    node.shape(p.lava).box((0, -.22, 0), (1.52, .04, 1.22))
    node.shape(p.steel).box((0, -2.1, .4), (.3, 3.8, .3))
    node.shape(p.steel).box((0, -1.2, .1), (.12, 2.0, .12), rot=euler(x=-30))


def _ledge_pad(node, p):
    """A small platform hanging over the pit level with the catwalk, for a droid that stands off it: a deck on a
    bracket from below, a blue light round its rim."""
    node.shape(p.steel).box((0, -.1, 0), (1.4, .2, 1.2))
    node.shape(p.blue).box((0, -.21, 0), (1.44, .04, 1.24))
    node.shape(p.steel).box((0, -.7, 0), (.7, 1.0, .5), taper=(.3, .5), rot=euler(z=180), at=(0, -1.2, 0))
    node.shape(p.steel).tube((0, -1.2, .2), (0, -10.0, .5), .08, sides=5)


def ledges(world, where):
    """A platform under every droid who stands on the floor in the shaft beyond the catwalk's edge."""
    start, end = where['shaft']
    seen = set()
    for x, y, z in floor_spots(world.chart):
        if start < z < end and abs(x) > CATWALK - .3 and (round(x, 1), round(z, 1)) not in seen:
            seen.add((round(x, 1), round(z, 1)))
            world.put(world.model('FatesLedgePad', _ledge_pad), x, z + .25)


def floor_spots(chart):
    """(x, y, z) where every floor enemy (not a guard, flyer or rider) stands when it appears."""
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    for seconds, row in chart.rows.items():
        for target in row['targets']:
            if target['enemyType'] in ('Shield', 'FlyingBomb', 'Mounted Enemy'):
                continue
            col, level = (int(v) for v in target['placement'].split(','))
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            if level == 0 and abs(offset[1]) < .5:
                yield col * 3 + offset[0], 0.0, seconds * SPEED + reach[target['distance']] + offset[2]


def pads(world, where):
    """Something under every raised enemy that no structure of the place carries (world.footings), in the style of
    its place: the fallback, so that nobody ever floats. Call it after every structure builder."""
    seen = set()
    for x, y, z in world.chart.raised:
        key = (round(x, 1), round(y, 1), round(z, 1))
        if key in seen or world.carried(x, y, z):
            continue
        seen.add(key)
        if z < where['door']:
            name = world.model('FatesReactorPad', _reactor_pad)
        elif z < where['hatch']:
            name = world.model('FatesSeaPad', _sea_pad)
        else:
            name = world.model('FatesLavaPad', _lava_pad)
        world.put(name, x, z + .25, y)
