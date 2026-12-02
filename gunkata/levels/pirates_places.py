"""The frame of the level `pirates`: the World that collects models and placements, the ground, the obstacle shells
of each place and the platforms raised enemies stand on.

The route (z = 3 t): the beach under the town at night with the surf on the right; the street through the town;
the harbour front under the fort; the treasure cave under the fort; the deck of a ship at sea, locked alongside
the black ship, where at the end the sea beast takes the ship and the player with it. The places themselves are
in pirates_port, pirates_cave, pirates_ship and pirates_beast.

Conventions (docs/worlds.md): a thing beside the lane has its face on +x and is placed on the left as it is, on the
right with a yaw of 180.
"""
from math import cos, floor, pi, sin

from ..modelkit import Node, euler
from ..obstacle_shells import CENTRES, UNDERSIDE
from . import placement
from .pirates_palette import SPEED, entry

DECK = 6.4                          # half width of the ship's deck between its rails
SEA = -4.6                          # the sea's surface beside the ship


class World:
    """Collects models once each, static placements, and animated props with their wake times and events."""

    def __init__(self, p, chart):
        self.p, self.chart = p, chart
        self.models, self.static, self.active, self.events = {}, [], [], []
        self.dressed = []
        # Raised floors the architecture offers, (x0, x1, z0, z1, y): a gallery, a wall-walk, a gangway, a fighting
        # top. A raised enemy standing inside one needs no pad of its own (pads() skips it); `padded` lists the ones
        # that still got a pad, so a test and the build can name them.
        self.decks, self.padded = [], []
        # Where enemies stand on the floor: tall dressing keeps clear of them.
        self.spots = [(x, z) for x, y, z in floor_spots(chart)]
        self.spots += [(x, z) for x, y, z in getattr(chart, 'raised', ())]

    def model(self, name, fill, *args, **more):
        if name not in self.models:
            node = Node(name)
            fill(node, self.p, *args, **more)
            self.models[name] = node
        return name

    def put(self, name, x, z, y=0.0, yaw=0.0, scale=1.0):
        self.static.append(placement(name, x, y, z, yaw, scale))

    def side(self, name, side, out, z, y=0.0, turn=0.0, scale=1.0):
        """A thing with its face on +x, `out` metres from the lane on one side, facing it."""
        self.put(name, side * out, z, y, turn if side < 0 else 180 - turn, scale)

    def seat(self, x0, x1, z0, z1, y=4.0):
        """Record a raised floor of the architecture (x0..x1 across, z0..z1 along the lane, its top at y)."""
        self.decks.append((min(x0, x1), max(x0, x1), min(z0, z1), max(z0, z1), y))

    def seated(self, x, y, z, margin=.35):
        """Whether the architecture offers a floor at (x, y, z): the figure's feet inside a deck at its height."""
        return any(x0 - margin <= x <= x1 + margin and z0 - margin <= z <= z1 + margin and abs(y - top) < .3
                   for x0, x1, z0, z1, top in self.decks)

    def free(self, x, z, radius=1.6):
        return all(abs(x - a) > radius or abs(z - b) > radius for a, b in self.spots)

    def dress(self, name, x, z, yaw=0.0, radius=1.6, y=0.0, scale=1.0):
        """Place a prop unless somebody stands there."""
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


def runners(chart):
    """(appears, x0, z0, x1, z1, kind) of every floor enemy that runs in (guards too): where it starts when it
    comes into view and where it arrives. The chart is `side_entry=False`, so every run comes straight down the lane:
    five metres, 1.25 s before its cue (docs/charting.md, "Choosing your lane width"). Mouths, doors and gangplanks
    are built where the runs start."""
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    for seconds, row in sorted(chart.rows.items()):
        for target in row['targets']:
            sequence = target['enemySequence']
            if target['enemyType'] in ('FlyingBomb', 'Mounted Enemy') or sequence.startswith(('BeatSpawn', '__RobotLand')):
                continue
            col, level = (int(v) for v in target['placement'].split(','))
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            if level or abs(offset[1]) > .5:
                continue
            x, z = col * 3 + offset[0], seconds * SPEED + reach[target['distance']] + offset[2]
            yield seconds - 1.25, x, z + 5.0, x, z, target['enemyType']


def pop_ins(chart):
    """(appears, x, z, kind) of every pop-in on the floor: where and when each one appears."""
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    for seconds, row in sorted(chart.rows.items()):
        for target in row['targets']:
            col, level = (int(v) for v in target['placement'].split(','))
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            if target['enemySequence'].startswith('BeatSpawn') and level == 0 and abs(offset[1]) < .5 \
                    and target['enemyType'] in ('Normal', 'Tough', 'ChuckNorris'):
                yield seconds, col * 3 + offset[0], seconds * SPEED + reach[target['distance']] + offset[2], target['enemyType']


# ---------------------------------------------------------------- ground
def ground(duration, where):
    """The .pw_geo: a flat floor collider under the lane everywhere, and a visible ground that is level ashore and
    in the cave, and on the ship only the deck's width: beside the ship it drops away under the sea."""
    from ..export import VERSION
    from ..terrain import SLICE, _face, _mesh

    deck = where['deck'][0]
    last = int((duration * SPEED + 60) // SLICE) + 1
    slices, chunks = [], []
    for index in range(-1, last + 1):
        z = index * SLICE
        mesh = _mesh(index)
        for near in (z, z + SLICE / 2):
            far = near + SLICE / 2
            if (near + far) / 2 < deck - 2:
                _face(mesh, ((-48, -.06, near), (-48, -.06, far), (48, -.06, far), (48, -.06, near)), (0, 0, z))
            else:
                for x0, x1, y in ((-48, -DECK - .4, SEA - 2), (-DECK - .4, DECK + .4, -.06), (DECK + .4, 48, SEA - 2)):
                    _face(mesh, ((x0, y, near), (x0, y, far), (x1, y, far), (x1, y, near)), (0, 0, z))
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
    if style == 'Port':                                   # a mooring post of tarred timber, roped, a lantern on top
        wood, bone, iron, flame = node.shape(p.wood), node.shape(p.bone), node.shape(p.iron), node.shape(p.flame)
        wood.box((0, tall / 2, 0), (wide, tall, wide))
        for y in (.6, 1.9, 3.3):                                                          # iron bands
            iron.box((0, y, z), (wide, .1, PROUD))
        for y in (1.05, 1.17, 1.29):                                                      # turns of rope
            bone.box((0, y, z - PROUD * .3), (wide, .06, PROUD))
        for x in (-half + .12, half - .12):                                               # the grain of the timber
            wood.box((x, 2.4, z - PROUD * .2), (.03, 3.0, PROUD))
        iron.tube((0, tall, 0), (0, tall + 1.6, 0), .06, sides=5)                         # above it: a lantern on an iron stem
        iron.tube((0, tall + 1.6, 0), (.5, tall + 1.6, 0), .04, sides=4)
        iron.box((.5, tall + 1.25, 0), (.3, .06, .3))
        iron.tube((.5, tall + 1.25, 0), (.5, tall + 1.6, 0), .025, sides=3)
        flame.box((.5, tall + 1.02, 0), (.2, .4, .2))
        iron.box((.5, tall + .78, 0), (.3, .06, .3))
        wood.box((0, tall + .05, 0), (wide * 1.1, .1, wide * 1.1))
    elif style == 'Cave':                                 # a column of rock, a seam of gold in it, a skull in a niche
        rock, gold, bone, flame = node.shape(p.rock), node.shape(p.gold), node.shape(p.bone), node.shape(p.flame)
        rock.box((0, tall / 2, 0), (wide, tall, wide))
        for x0, y0, x1, y1 in ((-.25, .1, -.05, 1.2), (-.05, 1.2, .2, 2.2), (.2, 2.2, -.1, 3.4), (-.1, 3.4, .05, 3.95)):
            gold.plate([(x0 - .04, y0, z), (x0 + .04, y0, z), (x1 + .04, y1, z), (x1 - .04, y1, z)], PROUD)
        bone.box((.12, 2.7, z - PROUD * .4), (.18, .2, PROUD))                            # a skull set in the rock
        flame.box((-.1, 1.55, z - PROUD * .6), (.08, .12, PROUD))                         # a candle stub on a ledge
        gold.box((0, .12, z), (wide, .24, PROUD))                                         # coins heaped at its foot
        rock.box((0, tall + 1.2, 0), (wide * .95, 2.4, wide * .95), taper=(.2, .25))      # above it: the stalactite it meets
    else:                                                 # 'Deck': a mast, a top, a yard
        wood, iron, white, black, flame = node.shape(p.wood), node.shape(p.iron), node.shape(p.white), node.shape(p.black), node.shape(p.flame)
        wood.box((0, tall / 2, 0), (wide, tall, wide))
        for y in (.9, 2.1, 3.3):                                                          # iron hoops
            iron.box((0, y, z), (wide, .09, PROUD))
        white.box((0, .45, z - PROUD * .3), (wide - .1, .5, PROUD))                       # belaying pins and coiled line
        for x in (-.2, 0, .2):
            wood.box((x, .76, z - PROUD * .5), (.05, .14, PROUD))
        wood.tube((0, tall, 0), (0, tall + 6.0, 0), half * .9, half * .7, sides=8)       # above it: the mast goes on up
        wood.box((0, tall + 2.0, 0), (1.7, .12, 1.7))                                    # the top
        wood.tube((-3.4, tall + 4.6, 0), (3.4, tall + 4.6, 0), .1, .08, sides=5)          # a yard with its sail furled
        black.tube((-3.0, tall + 4.38, .05), (3.0, tall + 4.38, .05), .22, .18, sides=6)
        flame.box((0, tall + 2.25, -.85), (.16, .25, .16))


def _bar_shell(node, p, style, kind, modkit):
    """What stands round one of the game's bars: a beam whose underside is the bar's, on two posts. The beam and the
    posts are exactly the collider's in the Gunkata build; what is added is above the beam or beyond the posts."""
    low = UNDERSIDE[kind] - (.006 if modkit else .03)                  # a hair under the collider's: none of it shows from below
    if modkit:
        beam, deep, top, posts, post_wide = 4.0, .75, UNDERSIDE[kind] + .76, 1.625, .75
    else:
        beam, deep, top, posts, post_wide = 4.5, 1.0, 2.46, 1.68, 1.14
    front = -deep / 2 - PROUD / 2
    middle = (low + top) / 2
    if style == 'Port':                                   # the gallows: a cross beam on two posts, the nooses outside
        wood, bone, iron, flame = node.shape(p.wood), node.shape(p.bone), node.shape(p.iron), node.shape(p.flame)
        wood.box((0, middle, 0), (beam, top - low, deep))
        bone.box((0, low + .05, front), (beam - post_wide * 2, .05, PROUD))                # the lip to get under, pale rope
        for end in (-1, 1):
            x = end * posts
            wood.box((x, low / 2, 0), (post_wide, low + .01, deep))                       # the post, the collider's size
            wood.box((x, (top + 2.6) / 2, 0), (post_wide * .6, top + 2.6, deep * .6))     # the upright goes on up past the beam
            iron.box((x, low * .5, front), (post_wide, .08, PROUD))
            arm = end * (posts + post_wide / 2 + .3)
            wood.box(((x + arm) / 2 + end * .1, top + .35, 0), (abs(arm - x) + .2, .2, .25))   # the cross beam runs out past each post
            bone.tube((arm, top + .3, 0), (arm, top - .55, 0), .03, sides=3)             # and a noose hangs from each end, outside
            bone.lathe((arm, top - 1.0, 0), (arm, top - .55, 0), ((0, .14), (1, .14)), sides=6)
            wood.box((0, 0, 0), (.08, top, .08), rot=euler(z=-end * 8), at=(x + end * .62, top / 2, -.3))   # a brace
        wood.box((0, top + 2.5, 0), (posts * 2 + post_wide, .28, .34))                     # the gallows' cross beam, high
        for x in (-.75, .75):                                                              # two nooses hanging from it, over the beam
            bone.tube((x, top + 2.36, 0), (x, top + 1.25, 0), .025, sides=3)
            bone.lathe((x, top + .85, 0), (x, top + 1.25, 0), ((0, .11), (.5, .14), (1, .06)), sides=6)
        flame.box((0, top + 2.8, -.1), (.16, .22, .16))                                    # a lantern on top
    elif style == 'Cave':                                 # a ship's timber fallen across two heaps of rock and gold
        wood, rock, gold, flame = node.shape(p.wood), node.shape(p.rock), node.shape(p.gold), node.shape(p.flame)
        wood.box((0, middle, 0), (beam, top - low, deep))
        gold.box((0, low + .05, front), (beam - post_wide * 2, .05, PROUD))                # the lip: a gilded edge
        for end in (-1, 1):
            x = end * posts
            rock.box((x, low / 2, 0), (post_wide, low, deep))
            gold.box((x, low * .3, front), (post_wide, low * .25, PROUD))                   # coins spilling down its face
        for x in (-1.2, .1, 1.3):                                                          # above it: treasure piled on the timber
            gold.dome((x, top, 0), (.4, .22, .3), sides=6, bands=2, sweep=90)
        gold.box((-.5, top + .2, 0), (.3, .4, .3))                                         # a goblet's stem and a casket
        gold.box((.7, top + .14, 0), (.5, .28, .32))
        flame.box((.05, top + .25, -.1), (.08, .14, .08))
    else:                                                 # 'Deck': a spar fallen across two casks, round
        from .pirates_beast import round_limb
        wood, iron, black, white = node.shape(p.wood), node.shape(p.iron), node.shape(p.black), node.shape(p.white)
        h = deep / 2
        R = h * 2 ** .25 + .005                           # the round spar holds the beam (7 cm proud at most)
        cy = UNDERSIDE[kind] + .375 - (0 if modkit else .03) + (h - .375)
        round_limb(wood, [(-beam / 2 - .4, R, (cy, 0)), (beam / 2 + .4, R, (cy, 0))], 'x')
        for x in (-1.0, 0.0, 1.0):
            round_limb(iron, [(x - .06, R + .02, (cy, 0)), (x + .06, R + .02, (cy, 0))], 'x')
        white.box((0, cy - R * .6, -R * .75), (beam - post_wide * 2, .05, .05))           # a pale lashing along the lip
        black.tube((-beam / 2 - .6, cy + R + .15, .05), (beam / 2 + .6, cy + R + .15, .05), .26, .2, sides=8)   # the black sail, furled on it
        Rp = post_wide / 2 * 2 ** .25 + .005
        for end in (-1, 1):
            x = end * posts
            round_limb(wood, [(0.0, Rp, (x, 0)), (low * .5, Rp + .04, (x, 0)), (low, Rp, (x, 0))], 'y')   # a cask, holding the post
            for y in (low * .2, low * .8):
                round_limb(iron, [(y - .03, Rp + .025, (x, 0)), (y + .03, Rp + .025, (x, 0))], 'y')


def shell_style(where, z):
    if z < where['mouth']:
        return 'Port'
    if z < where['gangway']:
        return 'Cave'
    return 'Deck'


def shells(world, where, modkit):
    """A shell round every ordinary pillar and bar of the chart, in the style of the place it stands in."""
    wide = .75 if modkit else .86
    for row in world.chart.beat_data():
        z = float(row['time']) * SPEED + .5
        style = shell_style(where, z)
        for obstacle in row['obstacles']:
            kind = obstacle['type']
            if kind == 'Sidestep':
                world.put(world.model(f'ShellPirates{style}Pillar', _pillar_shell, style, wide), CENTRES[obstacle['placement']], z)
            else:
                world.put(world.model(f'ShellPirates{style}{kind}', _bar_shell, style, kind, modkit), 0.0, z)


# ---------------------------------------------------------------- platforms
def _port_pad(node, p):
    """A wooden balcony on a post: a plank deck, the post behind the figure, a lantern under the deck."""
    node.shape(p.wood).box((0, -.08, 0), (1.5, .16, 1.2))
    for x in (-.5, -.17, .17, .5):
        node.shape(p.bone).box((x, .003, 0), (.04, .01, 1.1))
    node.shape(p.wood).box((0, -2.1, .5), (.22, 4.0, .22))
    node.shape(p.wood).box((0, 0, 0), (.12, 1.0, .12), rot=euler(x=-35), at=(0, -.6, .25))
    node.shape(p.flame).box((0, -.3, -.5), (.14, .2, .14))


def _cave_pad(node, p):
    """A shelf of rock with coins spilt on it: nothing above the deck."""
    node.shape(p.rock).box((0, -.25, 0), (1.6, .5, 1.3), taper=(1, 1))
    node.shape(p.rock).box((0, -2.4, .3), (1.0, 3.9, .9), taper=(1.2, .8))
    node.shape(p.gold).box((.4, .01, -.2), (.5, .02, .4))
    node.shape(p.gold).box((-.45, .01, .3), (.3, .02, .3))


def _deck_pad(node, p):
    """A round fighting top on a mast: a plank disc, the mast behind the figure going down to the deck, a lantern."""
    node.shape(p.wood).lathe((0, -.16, 0), (0, 0, 0), ((0, .85), (1, .85)), sides=10)
    node.shape(p.iron).lathe((0, -.2, 0), (0, -.16, 0), ((0, .87), (1, .87)), sides=10)
    node.shape(p.wood).tube((0, -4.2, .75), (0, 3.0, .75), .2, .16, sides=6)
    node.shape(p.wood).tube((0, -.1, .7), (0, -1.0, .2), .05, sides=4)
    node.shape(p.flame).box((0, -.45, .55), (.16, .22, .16))


def pads(world, where):
    """Something under every raised enemy the architecture does not carry (World.seat), in the style of its place.
    The architecture is meant to carry nearly all of them (docs/layout.md: a pad on a pole is in no built-in level's
    vocabulary); `world.padded` names the rest."""
    seen = set()
    for x, y, z in world.chart.raised:
        key = (round(x, 1), round(y, 1), round(z, 1))
        if key in seen:
            continue
        seen.add(key)
        if world.seated(x, y, z):
            continue
        world.padded.append((x, y, z))
        style = shell_style(where, z)
        name = world.model(f'Pirates{style}Pad', {'Port': _port_pad, 'Cave': _cave_pad, 'Deck': _deck_pad}[style])
        world.put(name, x, z + .25, y)


# ---------------------------------------------------------------- events, not waits
WAIT = .15                          # a wait this long or longer before a step is cut out: that step gets its own event


def _parse(script):
    """Steps of a serialized tween script: ('W', s) or (kind, start, end, s)."""
    fields, steps, index = script.rstrip(';').split(';'), [], 0
    while index < len(fields):
        head = fields[index]
        if head[:1] == 'W':
            steps.append(('W', float(head[1:])))
            index += 1
        else:
            vector = lambda text: tuple(float(v) for v in text.split(','))
            steps.append((head[0], vector(fields[index + 1]), vector(fields[index + 2]), float(fields[index + 3])))
            index += 4
    return steps


def _legs(step):
    """A long continuous move (a ride keeping pace with the player) cut into legs that double in length (1, 1, 2, 4,
    8 ... s): a restart soon after the ride starts leaves at most a short leg running, and the ride nests only a
    handful of levels deep."""
    kind, a, b, seconds = step
    lengths, total, size = [], 0.0, 1.0
    while total + size < seconds - 1e-6:
        lengths.append(size)
        total += size
        if len(lengths) > 1:
            size *= 2
    lengths.append(seconds - total)
    out, done = [], 0.0
    for length in lengths:
        f0, f1 = done / seconds, (done + length) / seconds
        out.append((kind, tuple(x + (y - x) * f0 for x, y in zip(a, b)), tuple(x + (y - x) * f1 for x, y in zip(a, b)), length))
        done += length
    return out


def _runs(steps, fired):
    """The script cut only where it waits WAIT or longer before a step: [(song seconds, cls, [steps])], cls 'T' for
    moves and 'RS' for turns and scalings (they live on different nodes, moves outside). Steps with no such wait
    between them stay together in one script, long continuous moves included."""
    runs, current, clock = [], {}, fired
    for step in steps:
        if step[0] == 'W':
            clock += step[1]
            continue
        cls = 'T' if step[0] == 'T' else 'RS'
        run = current.get(cls)
        if run is not None and clock - run[3] < WAIT:
            if clock - run[3] > 1e-6:
                run[2].append(('W', round(clock - run[3], 4)))
            run[2].append(step)
            run[3] = clock + step[3]
        else:
            run = current[cls] = [clock, cls, [step], clock + step[3]]
            runs.append(run)
        clock += step[3]
    return [(start, cls, parts) for start, cls, parts, _ in runs]


def events_not_waits(world):
    """Make the waits of the level's tweens events (docs/worlds.md, "Set pieces must survive a restart": a step that
    comes after a wait inside a script lands early or not at all). Only where a script waits WAIT or longer before a
    step is it cut there; that part becomes a wrapper node with its own short script fired by its own event at its
    own song time. Moves go on wrappers outside the node (each shifts it by its own change), turns and scalings on
    wrappers inside it (each turns or scales it by its own change), the geometry innermost, once. A script with no
    such wait is left as it was, long continuous rides included (docs/worlds.md allows them). The loading of a
    custom level slows sharply with deeply nested props (round 3: a version that cut at every change of property and
    into one-second legs nested a prop 210 deep and stalled the game's prop loading), so a node whose script would
    need more than MAX_RUNS wrappers is left as it was and listed in world.unsplit."""
    fired = {}
    for seconds, signal in world.events:
        fired.setdefault(signal, seconds)
    world.unsplit = []

    def walk(node, parent):                              # children first: a node's restructuring moves its children
        for child in list(node.children):
            yield from walk(child, node)
        yield node, parent

    latest = {}
    for root in list(world.models.values()):
        for node, parent in list(walk(root, None)):
            tweens = [c for c in node.components if c.get('type') == 'ScriptedTween']
            if len(tweens) != 1:
                continue
            signal = next(c['EventId'] for c in node.components if c.get('type') == 'LevelEventReceiver')
            if signal not in fired:
                continue
            steps = _parse(tweens[0]['Script'])
            ride = [s for s in steps if s[0] == 'T' and s[3] > LONG]
            if not any(s[0] == 'W' and s[1] >= WAIT for s in steps) and not ride:
                continue
            if ride:                                     # its legs, each its own run
                runs, clock = [], fired[signal]
                for step in steps:
                    if step[0] == 'W':
                        clock += step[1]
                        continue
                    for leg in (_legs(step) if step in ride else [step]):
                        runs.append((clock, 'T' if leg[0] == 'T' else 'RS', [leg]))
                        clock += leg[3]
            else:
                runs = _runs(steps, fired[signal])
            if len(runs) > MAX_RUNS:
                world.unsplit.append(node.name)
                continue
            node.components = [c for c in node.components if c.get('type') not in ('ScriptedTween', 'LevelEventReceiver')]
            outer, inner, first = [], [], set()
            rest = {'T': tuple(node.at), 'S': tuple(node.scale) if isinstance(node.scale, (tuple, list)) else (node.scale,) * 3}
            for index, (start, cls, parts) in enumerate(runs):
                base = {}
                for step in parts:
                    if step[0] != 'W' and step[0] not in base:
                        base[step[0]] = rest[step[0]] if step[0] in rest and step[0] not in first else step[1]
                        first.add(step[0])

                def rel(kind, v):
                    if kind == 'S':
                        return tuple(x / (y if abs(y) > 1e-4 else 1e-4) for x, y in zip(v, base[kind]))
                    return tuple(x - y for x, y in zip(v, base[kind]))
                wrapper = Node(f'{node.name}Run{index}')
                name = f'{node.name}Run{index}At'
                wrapper.tween(name, [step if step[0] == 'W' else (step[0], rel(step[0], step[1]), rel(step[0], step[2]), step[3])
                                     for step in parts])
                world.events.append((round(start, 4), name))
                latest[root.name] = max(latest.get(root.name, 0.0), start + sum(step[-1] for step in parts))
                (outer if cls == 'T' else inner).append(wrapper)
            if outer:
                chain = outer[0]
                for wrapper in outer[1:]:
                    chain.children.append(wrapper)
                    chain = wrapper
                if parent is not None:
                    parent.children[parent.children.index(node)] = outer[0]
                    chain.children.append(node)
                else:                                     # a root: its moves inside it, which has no turn or scale
                    outer[-1].children.extend(node.children)
                    outer[-1].shapes, node.shapes = node.shapes, {}
                    node.children = [outer[0]]
            if inner:
                chain = inner[0]
                for wrapper in inner[1:]:
                    chain.children.append(wrapper)
                    chain = wrapper
                holder = node if parent is not None or not outer else outer[-1]
                chain.children.extend(holder.children)
                chain.shapes, holder.shapes = holder.shapes, {}
                holder.children = [inner[0]]
    # Each prop stays awake until its last run has played.
    world.active = [(member, wake, max(until, latest.get(member['name'], 0.0) + .5)) for member, wake, until in world.active]
    return world


MAX_RUNS = 12
LONG = 2.5
