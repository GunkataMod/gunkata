"""The frame of the level `rapture`: the World that collects models and placements, the ground, the obstacle shells
of each place and the platforms raised enemies stand on.

The route (z = 3 t): the lighthouse hall; a glass tube down past the bronze giant and on among the city's towers;
the bathysphere's dock; the welcome hall, the leaking arcade and its glass tunnel, the theatre, the promenade where
the guardian walks, the tunnel that floods; the founder's office; the core chamber under the glass dome. The places
themselves are in rapture_world; what moves in rapture_stage; the big models in rapture_models.

Conventions (docs/worlds.md): a thing beside the lane has its face on +x and is placed on the left as it is, on the
right with a yaw of 180.
"""
from math import cos, floor, pi, radians, sin

from ..modelkit import Node, euler
from ..obstacle_shells import CENTRES, UNDERSIDE
from . import placement
from .rapture_palette import SPEED, entry

TUBE = 8.6                          # the glass galleries: half width of the floor (column 2 stands inside)
TUBE_TOP = 9.4                      # and the height of the arch over the lane
HALL = 8.6                          # the halls' walls, either side of the lane
PROUD = .012                        # relief stands this proud of a collider's face


class World:
    """Collects models once each, static placements, and animated props with their wake times and events.
    (The same container as the level `halo`'s, copied so the two levels change independently.)"""

    def __init__(self, p, chart):
        self.p, self.chart = p, chart
        self.models, self.static, self.active, self.events = {}, [], [], []
        self.dressed = []
        # Architecture a raised enemy can stand on (a gallery, a bridge, a box, a catwalk): (x0, x1, z0, z1, y) of each
        # walkable top. pads() puts no pad under an enemy standing inside one; `padded` lists those that still get one.
        self.decks, self.padded = [], []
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

    def deck(self, x0, x1, z0, z1, y=4.0):
        """Say that the top of something built is walkable here (the model itself is placed by the caller)."""
        self.decks.append((min(x0, x1), max(x0, x1), min(z0, z1), max(z0, z1), y))

    def on_deck(self, x, y, z, margin=.35):
        """The deck under (x, y, z), or None: the figure (0.35 m round) stands wholly on it."""
        for deck in self.decks:
            x0, x1, z0, z1, top = deck
            if abs(y - top) < .2 and x0 + margin <= x <= x1 - margin and z0 + margin <= z <= z1 - margin:
                return deck
        return None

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
    """The .pw_geo: a floor collider under the lane everywhere. The visible ground is level in the halls; outside the
    glass tubes (the dive and the city) it drops away to the sea floor far below, so the towers rise out of the deep."""
    from ..export import VERSION
    from ..terrain import SLICE, _face, _mesh

    deep = (where['dive'][0], where['city'][1])
    last = int((duration * SPEED + 60) // SLICE) + 1
    slices, chunks = [], []
    for index in range(-1, last + 1):
        z = index * SLICE
        mesh = _mesh(index)
        for near in (z, z + SLICE / 2):
            far = near + SLICE / 2
            if (near + far) / 2 > where['core'][0] + 1:            # the core chamber: the pit beyond the rail on the left
                _face(mesh, ((-48, -30.0, near), (-48, -30.0, far), (-7.6, -30.0, far), (-7.6, -30.0, near)), (0, 0, z))
                _face(mesh, ((-7.6, -.06, near), (-7.6, -.06, far), (48, -.06, far), (48, -.06, near)), (0, 0, z))
            elif deep[0] - 2 < (near + far) / 2 < deep[1] + 2:
                for x0, x1 in ((-48, -TUBE - .4), (TUBE + .4, 48)):
                    _face(mesh, ((x0, -42.0, near), (x0, -42.0, far), (x1, -42.0, far), (x1, -42.0, near)), (0, 0, z))
                _face(mesh, ((-TUBE - .4, -.06, near), (-TUBE - .4, -.06, far), (TUBE + .4, -.06, far), (TUBE + .4, -.06, near)), (0, 0, z))
            else:
                _face(mesh, ((-48, -.06, near), (-48, -.06, far), (48, -.06, far), (48, -.06, near)), (0, 0, z))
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
def _pillar_shell(node, p, style, wide):
    """What stands round one of the game's pillars. Up to the collider's height (4 m) it is exactly the collider's
    width; what is added is above it, out of reach, and only the face the player comes to is dressed."""
    tall = 4.0 if wide < .8 else 4.14
    half = wide / 2
    z = -(half + PROUD / 2)
    if style == 'Deco':                                   # a column of the halls: teal enamel, brass, a lit chevron
        teal, brass, glow, black = node.shape(p.teal), node.shape(p.brass), node.shape(p.amber), node.shape(p.black)
        teal.box((0, tall / 2, 0), (wide, tall, wide))
        brass.box((0, .22, z), (wide, .44, PROUD))                                  # the plinth
        brass.box((0, tall - .25, z), (wide, .5, PROUD))                            # the capital's band
        for x in (-half * .55, 0.0, half * .55):
            black.box((x, tall / 2 + .1, z - PROUD * .3), (.035, tall - 1.3, PROUD))   # flutes
        for k in range(3):                                                           # a stack of lit chevrons
            y = tall * .62 + k * .22
            for sign in (-1, 1):
                glow.box((0, 0, 0), (half * 1.05, .05, PROUD), rot=euler(z=sign * 32), at=(sign * half * .42, y, z - PROUD * .6))
        for sx in (-1, 1):                                                           # the sides dressed too: bands and flutes
            xf = sx * (half + .003)
            for y in (.22, tall - .25):
                brass.box((xf, y, 0), (.006, .44 if y < 1 else .5, wide))
            for dz in (-half * .55, 0.0, half * .55):
                black.box((xf + sx * .002, tall / 2 + .1, dz), (.006, tall - 1.3, .035))
            glow.box((xf + sx * .003, tall * .62, 0), (.006, .05, half * .9))
        brass.box((0, tall + .15, 0), (wide * 1.0, .3, wide), taper=(.85, .85))      # above it: a stepped crown
        brass.box((0, tall + .45, 0), (wide * .7, .3, wide * .7), taper=(.8, .8))
        brass.box((0, tall + .8, 0), (wide * .4, .4, wide * .4), taper=(.4, .4))
        glow.dome((0, tall + 1.0, 0), (.09, .09, .09), sides=6, bands=2, sweep=180)
    elif style == 'Glass':                                # a column of the tubes: a brass frame round lit sea water
        navy, brass, cyan, pale = node.shape(p.teal), node.shape(p.brass), node.shape(p.neon_teal), node.shape(p.pale)
        navy.box((0, tall / 2, 0), (wide, tall, wide))
        for y in (.75, 2.0, 3.2):                                                    # brass portholes onto the water inside
            brass.box((0, y, z - PROUD * .2), (.36, .36, PROUD))
        for y in (.2, 1.35, 2.65, 3.8):
            brass.box((0, y, z), (wide, .14, PROUD))
        for x in (-half + .05, half - .05):
            brass.box((x, tall / 2, z), (.1, tall, PROUD))
        for y in (.75, 2.0, 3.2):                                                    # bubbles rising in the water
            for k, dx in enumerate((-.12, .08, .16)):
                pale.box((dx, y + k * .14, z - PROUD * .3), (.05, .05, PROUD))
        cyan.box((0, 2.0, z - PROUD * .4), (.05, 3.4, PROUD))
        brass.lathe((0, tall, 0), (0, tall + .5, 0), ((0, half), (.6, half * .6), (1, .06)), sides=8)
        cyan.dome((0, tall + .55, 0), (.1, .1, .1), sides=6, bands=2, sweep=180)
    elif style == 'Velvet':                               # a column of the theatre: red velvet, gilt flutes and bands, a tassel crown
        red, gold, glow = node.shape(p.red), node.shape(p.brass), node.shape(p.amber)
        red.box((0, tall / 2, 0), (wide, tall, wide))
        for y in (.2, 2.0, tall - .2):
            gold.box((0, y, z), (wide, .22 if y > 1 else .4, PROUD))
        for x in (-half * .6, 0.0, half * .6):
            gold.box((x, 1.1, z - PROUD * .3), (.04, 1.4, PROUD))
            gold.box((x, 3.0, z - PROUD * .3), (.04, 1.6, PROUD))
        glow.box((0, 2.0, z - PROUD * .5), (.2, .2, PROUD))                                # a gilt rosette, lit
        gold.box((0, tall + .15, 0), (wide, .3, wide), taper=(.8, .8))
        gold.lathe((0, tall + .3, 0), (0, tall + 1.0, 0), ((0, .2), (.5, .1), (1, .18)), sides=6)
    else:                                                 # 'Iron': a riveted iron stanchion of the heart with a copper pipe up its face
        steel, copper, black, rivet, amber = (node.shape(m) for m in (p.steel, p.copper, p.black, p.brass, p.amber))
        steel.box((0, tall / 2, 0), (wide, tall, wide))
        for y in (.4, 1.3, 2.2, 3.1, 3.9):
            black.box((0, y, z), (wide, .06, PROUD))
            for x in (-half + .08, half - .08):
                rivet.box((x, y + .12, z - PROUD * .4), (.05, .05, PROUD))
        copper.box((half * .35, tall / 2, z - PROUD * .3), (.12, tall - .2, PROUD))
        for y in (1.0, 2.6):
            rivet.box((half * .35, y, z - PROUD * .6), (.2, .06, PROUD))
        amber.box((-half * .3, 2.4, z - PROUD * .5), (.22, .22, PROUD))                     # a pressure gauge
        black.box((0, .2, z - PROUD * .2), (wide, .4, PROUD))
        for x in (-.18, .02, .22):
            amber.box((0, 0, 0), (.07, .3, PROUD), rot=euler(z=35), at=(x, .2, z - PROUD * .5))   # hazard stripes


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
    if style == 'Deco':                                   # a brass lintel on two teal piers, a lit sunburst over it
        teal, brass, glow, black = node.shape(p.teal), node.shape(p.brass), node.shape(p.amber), node.shape(p.black)
        brass.box((0, middle, 0), (beam, top - low, deep))
        black.box((0, middle, front), (beam - post_wide * 2, .06, PROUD))
        glow.box((0, low + .06, front - PROUD * .3), (beam - post_wide * 2 - .2, .06, PROUD))      # the lit lip to get under
        for end in (-1, 1):
            x = end * posts
            teal.box((x, low / 2, 0), (post_wide, low, deep))
            brass.box((x, .2, front), (post_wide, .4, PROUD))
            glow.box((x, low * .65, front - PROUD * .3), (.08, low * .5, PROUD))
        for k in range(7):                                                                         # above it: a sunburst fan
            a = radians(20 + k * 23.3)
            brass.box((0, 0, 0), (.08, 1.1, .1), rot=euler(z=90 - (20 + k * 23.3)), at=(cos(a) * .6, top + sin(a) * .6, 0))
        glow.dome((0, top, 0), (.32, .32, .1), sides=8, bands=2, sweep=90)
    elif style == 'Glass':                                # a brass pipe of lit water between two pump housings
        navy, brass, cyan = node.shape(p.navy), node.shape(p.brass), node.shape(p.neon_teal)
        navy.box((0, middle, 0), (beam, top - low, deep))
        for x in (-1.0, 0.0, 1.0):
            brass.box((x, middle, -PROUD / 2), (.16, top - low, deep + PROUD))
        cyan.box((0, low + .06, front), (beam - post_wide * 2 - .2, .06, PROUD))
        for end in (-1, 1):
            x = end * posts
            brass.box((x, low / 2, 0), (post_wide, low, deep))
            cyan.box((x, low * .6, front), (post_wide - .2, .05, PROUD))
            brass.dome((x, top, 0), (post_wide / 2, .3, deep / 2), sides=8, bands=2, sweep=90)
    elif style == 'Velvet':                               # a gilt pelmet across, its fringe the lip, on velvet-wrapped posts
        red, gold, glow = node.shape(p.red), node.shape(p.brass), node.shape(p.amber)
        gold.box((0, middle, 0), (beam, top - low, deep))
        red.box((0, middle, front), (beam - post_wide * 2 - .2, (top - low) * .6, PROUD))
        glow.box((0, low + .05, front - PROUD * .3), (beam - post_wide * 2, .06, PROUD))
        for end in (-1, 1):
            x = end * posts
            red.box((x, low / 2, 0), (post_wide, low, deep))
            gold.box((x, low * .5, front), (post_wide, .1, PROUD))
            gold.lathe((x, top, 0), (x, top + .7, 0), ((0, .2), (.5, .1), (1, .18)), sides=6)
    else:                                                 # 'Iron': a riveted girder with a copper pipe under it, on iron posts
        steel, cyan, black = node.shape(p.steel), node.shape(p.copper), node.shape(p.black)
        steel.box((0, middle, 0), (beam, top - low, deep))
        for x in (-1.2, -.4, .4, 1.2):
            black.box((x, middle, front), (.12, top - low, PROUD))
        cyan.box((0, low + .06, front - PROUD * .3), (beam - post_wide * 2, .06, PROUD))
        for end in (-1, 1):
            x = end * posts
            steel.box((x, low / 2, 0), (post_wide, low, deep))
            for y in (.3, .7, 1.1):
                cyan.box((x, y, front), (post_wide - .2, .05, PROUD))
            steel.lathe((x, top, 0), (x, top + .6, 0), ((0, .3), (.3, .18), (.6, .3), (1, .1)), sides=6)


def shell_style(where, z):
    if z < where['lighthouse'][1]:
        return 'Deco'
    if z < where['city'][1]:
        return 'Glass'
    if where['tunnel'][0] <= z < where['tunnel'][1] or where['flood'][0] <= z < where['flood'][1]:
        return 'Glass'
    if z >= where['core'][0]:
        return 'Iron'
    if where['theatre'][0] <= z < where['theatre'][1]:
        return 'Velvet'
    return 'Deco'


def shells(world, where, modkit):
    """A shell round every ordinary pillar and bar of the chart, in the style of the place it stands in."""
    wide = .75 if modkit else .86
    for row in world.chart.beat_data():
        z = float(row['time']) * SPEED + .5
        style = shell_style(where, z)
        for obstacle in row['obstacles']:
            kind = obstacle['type']
            if kind == 'Sidestep':
                world.put(world.model(f'ShellRapture{style}Pillar', _pillar_shell, style, wide), CENTRES[obstacle['placement']], z)
            else:
                world.put(world.model(f'ShellRapture{style}{kind}', _bar_shell, style, kind, modkit), 0.0, z)


# ---------------------------------------------------------------- platforms
def _balcony_pad(node, p):
    """A brass balcony deck on a bracket from the wall behind: nothing above the deck."""
    node.shape(p.brass).box((0, -.1, 0), (1.5, .2, 1.2))
    node.shape(p.teal).box((0, -.25, 0), (1.3, .1, 1.0))
    node.shape(p.amber).box((0, -.32, -.62), (1.0, .04, .04))
    for k in range(3):
        node.shape(p.brass).box((0, -.4 - k * .14, .2 + k * .12), (1.2 - k * .3, .12, .5), taper=(.8, 1))   # stepped bracket
    node.shape(p.brass).tube((0, -.8, .4), (0, -.4, 1.8), .06, sides=5)
    node.shape(p.brass).tube((0, -.85, .4), (0, -6.0, .9), .07, sides=5)


def _tube_pad(node, p):
    """A round brass platform on a stalk in a glass tube, a ring of light under its rim."""
    node.shape(p.brass).lathe((0, -.16, 0), (0, 0, 0), ((0, .66), (1, .76)), sides=10)
    node.shape(p.neon_teal).lathe((0, -.22, 0), (0, -.16, 0), ((0, .78), (1, .78)), sides=10)
    node.shape(p.brass).tube((0, -.2, .3), (0, -4.0, .45), .09, .15, sides=6)
    node.shape(p.brass).lathe((0, -4.0, .45), (0, -3.85, .45), ((0, .4), (1, .3)), sides=8)


def _gantry_pad(node, p):
    """A steel gantry deck of the core chamber on a lattice leg, lit with the core's colour."""
    node.shape(p.steel).box((0, -.1, 0), (1.5, .2, 1.2))
    for x in (-.5, -.17, .17, .5):
        node.shape(p.black).box((x, .003, 0), (.06, .01, 1.0))
    node.shape(p.cyan).box((0, -.22, 0), (1.52, .04, 1.22))
    node.shape(p.steel).box((0, -2.1, .4), (.25, 3.8, .25))
    node.shape(p.steel).box((0, -1.2, .1), (.1, 2.0, .1), rot=euler(x=-30))


def _hanging_pad(node, p, up=5.0):
    """A brass deck hung on two rods from the roof, for a raised enemy over the lane itself: nothing stands in the
    lane under it, and the rods rise behind the figure's back corners."""
    node.shape(p.brass).box((0, -.1, 0), (1.5, .2, 1.2))
    node.shape(p.teal).box((0, -.24, 0), (1.3, .08, 1.0))
    node.shape(p.amber).box((0, -.3, -.6), (1.1, .04, .04))
    for x in (-.68, .68):
        node.shape(p.brass).tube((x, 0, .52), (x, up, .52), .04, sides=4)
    node.shape(p.brass).box((0, up, .52), (1.5, .12, .12))


def pads(world, where):
    """Something under every raised enemy the architecture does not carry (World.decks), in the style of its place.
    Those are listed in `world.padded` (the tests hold how many may remain)."""
    seen = set()
    for x, y, z in world.chart.raised:
        key = (round(x, 1), round(y, 1), round(z, 1))
        if key in seen:
            continue
        seen.add(key)
        if world.on_deck(x, y, z):
            continue
        world.padded.append((x, y, z))
        style = shell_style(where, z)
        if abs(x) < 2.4:                                   # over the lane: hung from the roof, nothing in the lane
            roof = TUBE_TOP if style == 'Glass' else 12.0 if style == 'Iron' else 9.0
            world.put(world.model(f'RaptureHangingPad{int(roof)}', _hanging_pad, up=roof - y), x, z + .25, y)
            continue
        name = {'Deco': ('RaptureBalconyPad', _balcony_pad), 'Velvet': ('RaptureBalconyPad', _balcony_pad),
                'Glass': ('RaptureTubePad', _tube_pad), 'Iron': ('RaptureGantryPad', _gantry_pad)}[style]
        world.put(world.model(*name), x, z + .25, y)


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


def arch_point(a, half=TUBE + .4, top=TUBE_TOP, grow=0.0):
    """A point of a glass tube's inner line at angle `a` (0 at the right foot, pi at the left): a tall round arch."""
    return ((half + grow) * cos(a), (top + grow) * sin(a))
