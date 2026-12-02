"""The places of Rebel Run: ground, buildings and static dressing, one function per place; the obstacle shells and
the platforms raised enemies stand on.

The route (z = 3 t): a moisture farm in the desert under two suns, a spaceport street (the ore-crawler grinds along
the other side), the docking bay; out into the ice between two trench lines, a far ridge, the shield generator; then
the forest moon: giant trees, the folk's platforms and bridges overhead, the pillboxes, the bunker in its hillside.
Every place lines the route with something every eight metres inside nine metres of the lane, and keeps tall things
off the spots enemies stand on and run in from (World.spots, from halo_places).
"""
from math import floor

from ..modelkit import Node, euler
from ..obstacle_shells import CENTRES, UNDERSIDE
from . import saga_models as M
from .halo_places import World, _octagon            # noqa: F401  (World is the level's container too)
from .saga_palette import SPEED

STREET = 7.6                         # the street's building fronts, left of the lane
TRENCH = 7.2                         # the lip of each trench line's berm
TREES = 9.6                          # the giant trees' middles


class SagaWorld(World):
    """The level's container (halo_places.World) with two lists of its own:

    - `footings`: (x, y, z, name) of each raised spot a structure carries (a roof terrace, an emplacement's top, a
      platform round a tree, a walkway over the lane). `pads` puts no platform under a raised enemy standing there.
    - `bays`: (side, z0, z1) stretches where a place's repeating dressing (a trench line, a row of vaporators, a
      tree) gives way to a structure (saga_works) built first.
    """

    def __init__(self, p, chart):
        super().__init__(p, chart)
        self.footings, self.bays = [], []

    def foot(self, x, y, z, name):
        self.footings.append((x, y, z, name))

    def carried(self, x, y, z):
        """Whether a structure carries the raised spot (x, y, z): the build's own tolerance for a surface at the
        feet is 0.3 m sideways, 0.2 m up and 0.6 m along the lane."""
        return any(abs(x - a) <= .3 and abs(y - b) <= .2 and abs(z - c) <= .6 for a, b, c, _ in self.footings)

    def yields(self, side, z0, z1=None):
        """Whether anything of a place's repeating dressing between z0 and z1 on `side` (-1 left, 1 right, 0 either)
        must give way to a structure."""
        z1 = z0 if z1 is None else z1
        return any((s == side or not s or not side) and a < z1 and z0 < b for s, a, b in self.bays)

    def lined(self, side, z, name, out=9.7):
        """World.lined, but the filler keeps off the spots enemies stand on and run from, as World.dress does: tried
        at three places along the bay before it gives up (a runner starting at x 8 ran through a stump put there)."""
        if any(x * side > 0 and abs(x) < 9.6 and z <= at < z + 8 for x, at in self.dressed):
            return
        for dz in (4.0, 1.5, 6.5):
            if self.dress(name, side * out, z + dz, yaw=37 * z, radius=1.6, scale=.9):
                return


# ---------------------------------------------------------------- ground
def ground(duration):
    """The .pw_geo: a level visible ground just under the props' own, and a floor collider under the lane."""
    from ..export import VERSION
    from ..terrain import SLICE, _face, _mesh
    last = int((duration * SPEED + 60) // SLICE) + 1
    slices, chunks = [], []
    for index in range(-1, last + 1):
        z = index * SLICE
        mesh = _mesh(index)
        _face(mesh, ((-48, -.08, z), (-48, -.08, z + SLICE), (48, -.08, z + SLICE), (48, -.08, z)), (0, 0, z))
        slices.append(mesh)
        for cy in range(-3, 3):
            for cx in range(-3, 3):
                chunk = _mesh(f'{cx},{cy},{index}')
                if cy == 0 and cx in (-1, 0):
                    low, high = (-6, 0) if cx == -1 else (0, 6)
                    _face(chunk, ((low, 0, z), (low, 0, z + SLICE), (high, 0, z + SLICE), (high, 0, z)), (cx * SLICE, cy * SLICE, z))
                chunks.append(chunk)
    return {'version': VERSION, 'chunkData': chunks, 'chunkSlices': slices}


def _sand(node, p):
    """Sixteen metres of desert floor: sand, ripples, a track of hard-packed ground down the lane."""
    node.shape(p.sand).box((0, -.07, 0), (40.0, .08, 16.0))
    node.shape(p.packed).box((0, -.035, 0), (14.0, .03, 16.0))                    # the trodden track: darker ochre
    node.shape(p.gold).box((0, -.012, 0), (3.0, .02, 16.0))
    for x in (-1.9, 1.9):
        node.shape(p.steel).box((x, .0, 0), (.3, .03, 16.0))                       # speeder ruts
    for x, z, long in ((-6.5, -5, 4.0), (7.2, -1, 5.0), (-8.0, 4, 3.0), (5.8, 6, 3.5), (-12, 0, 6.0), (13, -4, 5.0)):
        node.shape(p.gold).box((x, .0, z), (.25, .05, long), rot=euler(y=25 if x > 0 else -20))


def _snow(node, p):
    node.shape(p.white).box((0, -.07, 0), (40.0, .08, 16.0))
    node.shape(p.steel).box((0, -.025, 0), (8.0, .03, 16.0))                      # the trampled track: dark against the glare
    for x in (-1.3, 1.3):
        node.shape(p.black).box((x, .0, 0), (.35, .03, 16.0))                       # tracks in it
    for x, z, w, l in ((-3.6, -4, 1.4, 2.6), (3.4, 3, 1.2, 3.0), (-12, 2, 3.0, 4.0), (13, -3, 3.6, 3.0)):
        node.shape(p.white).box((x, .05, z), (w, .12, l), taper=(.6, .7))


def _floor(node, p):
    """Sixteen metres of forest floor: earth, leaf litter, a worn path, roots across it."""
    node.shape(p.land).box((0, -.04, 0), (40.0, .08, 16.0))
    node.shape(p.adobe).box((0, -.01, 0), (4.4, .04, 16.0))
    for x, z, w, l in ((-4.4, -5, 1.6, 2.4), (4.8, 1, 1.4, 3.2), (-5.2, 5.5, 2.0, 2.0), (9, -3, 3.0, 4.0), (-10, 2, 3.4, 3.0)):
        node.shape(p.green).box((x, .0, z), (w, .06, l), taper=(.7, .7))
    for x, z, turn in ((-3.0, -2, 20), (3.2, 4.5, -25)):
        node.shape(p.bark).box((x, .05, z), (.3, .14, 3.0), rot=euler(y=turn + 90))


def tiles(world, name, fill, start, end):
    key = world.model(name, fill)
    z = start + 8.0
    while z - 8.0 < end:
        world.put(key, 0, z)
        z += 16.0


# ---------------------------------------------------------------- obstacle shells
def _pillar_shell(node, p, style, wide):
    """What stands round one of the game's pillars: up to the collider's height (4 m) exactly its width, relief 12 mm
    proud on the face the player comes to; what flares is above it, out of reach."""
    tall = 4.0 if wide < .8 else 4.14
    half, proud = wide / 2, .012
    z = -(half + proud / 2)
    if style == 'Desert':                                  # a moisture tower: a sand-scoured shaft, its condenser crown above
        a, steel, dark = node.shape(p.sandstone), node.shape(p.steel), node.shape(p.black)
        _octagon(steel, 'y', 0, tall, half, half)
        a.box((0, .35, z), (wide, .7, proud))                                     # the sand-scoured foot
        a.box((0, 2.0, z), (wide * .5, 2.4, proud))                               # the pale pipe up its face
        for y in (1.1, 2.4, 3.4):
            dark.box((0, y, z - proud * .1), (wide, .06, proud * 1.02))            # collars
        node.shape(p.amber).box((.22, 3.0, z - .002), (.1, .1, proud))
        a.lathe((0, tall, 0), (0, tall + .5, 0), ((0, half * .9), (1, .55)), sides=10)     # above it: the condenser
        for turn in range(4):
            steel.box((0, 0, 0), (.06, .9, .7), rot=euler(y=turn * 90 + 45), at=(0, tall + 1.0, 0))
        steel.lathe((0, tall + .5, 0), (0, tall + 1.4, 0), ((0, .3), (1, .22)), sides=8)
        steel.tube((0, tall + 1.4, 0), (0, tall + 2.4, 0), .05, .01, sides=4)
    elif style == 'Ice':                                   # a column of ice frozen round a trench support post, a cap of snow above
        ice, frost, dark = node.shape(p.white), node.shape(p.cyan), node.shape(p.steel)
        _octagon(ice, 'y', 0, tall, half, half)
        for x, y, h in ((-.2, 1.2, 2.0), (.18, 2.6, 1.6), (0, .5, .7)):
            frost.box((x, y, z), (.06, h, proud))                                 # cracks of blue light in the ice
        dark.box((0, 2.0, z - .001), (.16, 4.0, proud * 1.02))                      # the post frozen inside it
        ice.dome((0, tall, 0), (half + .2, .6, half + .2), sides=8, bands=2, sweep=90)   # above it: the snow cap
        for k, (x, zz) in enumerate(((-.3, -.2), (.25, .1), (.0, .3))):
            ice.tube((x, tall + .2, zz), (x * 1.6, tall + 1.1 + .3 * k, zz * 1.4), .12, .02, sides=4)   # ice spikes
    else:                                                  # a young tree: bark, moss, and the trunk going on above
        bark, moss = node.shape(p.bark), node.shape(p.green)
        _octagon(bark, 'y', 0, tall, half, half)
        moss.box((-.1, .4, z), (wide * .7, .8, proud))
        node.shape(p.black).box((.12, 2.2, z), (.08, 2.6, proud))
        moss.box((.05, 3.4, z), (wide * .5, .5, proud))
        bark.lathe((0, tall, 0), (0, tall + 6.0, 0), ((0, half * .95), (1, .16)), sides=6)
        bark.tube((0, tall + 3.0, 0), (.9, tall + 4.2, .2), .09, .03, sides=4)
        moss.dome((0, tall + 6.0, 0), (1.2, .9, 1.2), sides=6, bands=2, sweep=180)
        moss.dome((.9, tall + 4.3, .2), (.6, .4, .6), sides=5, bands=2, sweep=180)


def _bar_shell(node, p, style, kind, modkit):
    """What stands round one of the game's bars: a beam whose underside is the bar's, on two posts, exactly the
    collider's in the Gunkata build; what is added is above the beam or beyond the posts."""
    low = UNDERSIDE[kind] - (0 if modkit else .03)
    if modkit:
        beam, deep, top, posts, post_wide = 4.0, .75, low + .75, 1.625, .75
    else:
        beam, deep, top, posts, post_wide = 4.5, 1.0, 2.46, 1.68, 1.14
    proud, front = .012, -deep / 2 - .006
    middle, half_y, half_z = (low + top) / 2, (top - low) / 2, deep / 2
    if style == 'Desert':                                  # a hull plate of a wreck, fallen across two stacks of scrap
        hull, steel, rust, dark = node.shape(p.sandstone), node.shape(p.steel), node.shape(p.rust), node.shape(p.black)
        _octagon(hull, 'x', -beam / 2, beam / 2, half_z, half_y, centre=(0, middle))
        for x, w in ((-1.2, .7), (.6, 1.1)):
            rust.box((x, middle + .05, front), (w, half_y * 1.3, proud))           # scoured to rust in patches
        for x in (-1.7, -.9, -.1, .7, 1.5):
            dark.box((x, top - .08, front - .001), (.05, .05, proud * 1.02))       # rivets along its top edge
        node.shape(p.amber).box((0, low + .07, front), (1.6, .08, proud))
        for end in (-1, 1):
            _octagon(steel, 'y', 0, low, post_wide / 2, half_z, centre=(end * posts, 0))
            rust.box((end * posts, low * .6, front), (post_wide, .3, proud))
        # Above the plate and beyond the posts: its torn edge and a broken rib sticking up.
        for k, x in enumerate((-1.5, -.4, .8, 1.7)):
            hull.box((x, top + .2 + .15 * (k % 2), 0), (.6, .4 + .3 * (k % 2), .2), taper=(.3, 1))
        steel.tube((beam / 2 + .1, .2, 0), (beam / 2 + .8, top + .9, .1), .1, .06, sides=5)
    elif style == 'Ice':                                   # a pipe of the base buried in snow, across the trench crossing
        pipe, snow, steel = node.shape(p.steel), node.shape(p.white), node.shape(p.steel)
        _octagon(pipe, 'x', -beam / 2, beam / 2, half_z, half_y, centre=(0, middle))
        for x in (-1.3, 0, 1.3):
            snow.box((x, middle, front), (.14, half_y * 2, proud))                 # frosted collars
        node.shape(p.cyan).box((0, low + .07, front), (1.6, .08, proud))
        snow.box((0, top + .12, 0), (beam + .2, .24, deep + .1), taper=(.9, .7))   # above it: the snow lying on it
        for end in (-1, 1):
            _octagon(snow, 'y', 0, low, post_wide / 2, half_z, centre=(end * posts, 0))   # snow banked over its supports
            pipe.lathe((end * beam / 2, middle, 0), (end * (beam / 2 + .25), middle, 0), ((0, .42), (1, .42)), sides=8)
    else:                                                  # a log let down across the lane, on two stumps
        bark, moss = node.shape(p.bark), node.shape(p.green)
        _octagon(bark, 'x', -beam / 2, beam / 2, half_z, half_y, centre=(0, middle))
        moss.box((-.4, top + .05, 0), (2.0, .1, deep * .8))
        node.shape(p.black).box((0, low + .1, front), (3.0, .06, proud))
        for end in (-1, 1):
            _octagon(bark, 'y', 0, low, post_wide / 2, half_z, centre=(end * posts, 0))
            bark.lathe((end * beam / 2, middle, 0), (end * (beam / 2 + .7), middle, 0), ((0, .5), (1, .42)), sides=8)
            node.shape(p.adobe).lathe((end * (beam / 2 + .7), middle, 0), (end * (beam / 2 + .72), middle, 0), ((0, .42), (1, .42)), sides=8)


def shell_style(where, z):
    if z < where['bay'][0]:
        return 'Desert'
    if z < where['forest'][0]:
        return 'Ice'
    return 'Forest'


def shells(world, where, modkit):
    """A shell round every ordinary pillar and bar of the chart, in the style of the place it stands in."""
    wide = .75 if modkit else .86
    for row in world.chart.beat_data():
        z = float(row['time']) * SPEED + .5
        style = shell_style(where, z)
        for obstacle in row['obstacles']:
            kind = obstacle['type']
            if kind == 'Sidestep':
                world.put(world.model(f'ShellSaga{style}Pillar', _pillar_shell, style, wide), CENTRES[obstacle['placement']], z)
            else:
                world.put(world.model(f'ShellSaga{style}{kind}', _bar_shell, style, kind, modkit), 0.0, z)


# ---------------------------------------------------------------- platforms for raised enemies
def _pad(node, p, style, high, x):
    """A bare deck at the enemy's feet (y = 0 of the model) and what holds it up, behind the figure: a post straight
    down out at the side, or, near the middle of the lane, an arm out to a post beyond the lane."""
    deck = {'Desert': p.sandstone, 'Ice': p.steel, 'Forest': p.adobe}[style]
    post = {'Desert': p.sandstone, 'Ice': p.steel, 'Forest': p.bark}[style]
    node.shape(deck).box((0, -.08, 0), (1.5, .16, 1.1))
    node.shape(p.amber if style != 'Forest' else p.bark).box((0, -.17, -.56), (1.5, .04, .02))
    reach = 0.0 if abs(x) > 2.4 else (3.6 - abs(x)) * (1 if x >= 0 else -1)
    if reach:
        node.shape(post).box((reach / 2, -.12, .5), (abs(reach) + .2, .12, .12))
    node.shape(post).box((reach, -high / 2, .5), (.16, high, .16))
    if style == 'Forest':
        node.shape(p.green).dome((reach, -high, .5), (.5, .5, .5), sides=5, bands=2, sweep=90)


def pads(world, where):
    seen = set()
    for x, y, z in world.chart.raised:
        key = (round(x, 1), round(y, 1), round(z, 1))
        if key in seen or world.carried(x, y, z):
            continue
        seen.add(key)
        style = shell_style(where, z)
        name = world.model(f'SagaPad{style}{round(y)}{"M" if abs(x) <= 2.4 else "S"}{"L" if x < 0 else "R"}', _pad, style, y, x)
        world.put(name, x, z + .25, y)


# ---------------------------------------------------------------- 1. the desert
def reserve(world, x, z, half_x, half_z):
    """Keep the loop's dressing off a set piece's ground: World.dress refuses anything near these points."""
    k = 0.0
    while k <= 1.0:
        for f in (0.0, .5, 1.0):
            world.spots.append((x - half_x + 2 * half_x * f, z - half_z + 2 * half_z * k))
        k += .25


def desert(world, where, crawler=(0.0, 0.0)):
    """The farm and the street. `crawler` is the stretch of z the ore-crawler drives along on the right: the right
    side is left open there for it, with its scavengers. Set pieces of the place, each within 14 m of the lane: two
    homesteads, rows of vaporators, a giant's bones in a dune, a crashed pod and its furrow, pack beasts and their
    riders on a dune's crest; then the spaceport street (blocks, arches, a cantina spilling light, antennae, parked
    speeders) ending in a freighter landed in its docking bay."""
    p = world.p
    start, end = where['desert']
    street0, street1 = where['street']
    tiles(world, 'SagaSand', _sand, start, where['bay'][0])
    dunes = [world.model(f'SagaDune{v}', M.dune, v) for v in range(3)]
    rocks = [world.model(f'SagaRock{v}', M.rock, v) for v in range(3)]
    hut, vap = world.model('SagaDomeHut', M.dome_hut), world.model('SagaVaporator', M.vaporator)
    blocks = [world.model(f'SagaStreetBlock{v}', M.street_block, v) for v in range(3)]
    stall = world.model('SagaStall', M.market_stall)
    row = world.model('SagaVaporatorRow', M.vaporator_row)
    # The set pieces first, so that the bays' dressing keeps off them: on the left a homestead, the giant's bones, a
    # row of towers, the crashed pod, another homestead; on the right (before the crawler comes up that side) towers,
    # the caravan, a homestead and more towers. Every few seconds from the start two of them are within 14 m.
    specials = [('SagaHomestead', M.homestead, -1, 8.6, 14.0, (6.0, 6.0), 1.0), ('SagaSkeleton', M.skeleton, -1, 8.0, 56.0, (3.0, 14.0), 1.3),
                ('SagaEscapePod', M.escape_pod, -1, 8.4, 98.0, (1.5, 10.0), 1.2), ('SagaHomestead', M.homestead, -1, 8.6, 118.0, (6.0, 6.0), 1.0),
                ('SagaHomestead', M.homestead, 1, 8.6, 40.0, (6.0, 6.0), 1.0)]
    for name, fill, side, out, z, (hx, hz), scale in specials:
        world.put(world.model(name, fill), side * out, z, yaw=0 if side < 0 else 180, scale=scale)
        world.dressed.append((side * out, z))
        reserve(world, side * (out + hx * .6), z, hx, hz)
    for side, z in ((1, 6.0), (-1, 30.0), (1, 58.0), (-1, 80.0), (1, 84.0)):
        if world.yields(side, z - 3.0, z + 3.0):
            continue
        world.side(row, side, 7.4 if z != 84.0 else 6.6, z)
        world.dressed.append((side * 7.4, z))
    beast = world.model('SagaPackBeast', M.pack_beast)
    world.put(dunes[2], 17.5, 24.0, yaw=5)
    for k, (dx, dz) in enumerate(((0, -4.0), (.6, 0), (-.4, 4.0))):
        world.put(beast, 10.5 + dx, 24.0 + dz, yaw=-8 + 4 * k, scale=1.25)                  # a caravan going by, near
    reserve(world, 11.0, 24.0, 2.5, 7.0)
    scav = [world.model(f'SagaScavenger{k}', M.scavenger, k) for k in range(3)]
    waver = world.model('SagaScavengerWave', M.scavenger, 0, wave=True)
    pair = world.model('SagaScavengersDroid', M.carried_droid)
    for k, (x, z) in enumerate(((5.6, 118.0), (6.2, 120.5), (5.5, 123.0), (6.4, 126.0), (5.7, 129.5), (6.3, 132.5), (5.6, 136.0))):
        world.dress(waver if k == 2 else scav[k % 3], x, z, yaw=-40 - 20 * (k % 2), radius=.8)
    world.dress(pair, 6.0, 114.0, yaw=-60, radius=1.0)
    index = 0
    z = start + 4.0
    while z < end:
        for side in (-1, 1):
            if side > 0 and crawler[0] - 12 < z < crawler[1] + 12:
                world.put(dunes[index % 3], side * 29.0, z + 2, yaw=10 * index)     # the crawler lines this side
                continue
            if street0 <= z and side < 0:
                continue                                                           # the street is laid below
            pick = (index + (side > 0) * 2) % 4
            if pick == 0:
                world.dress(hut, side * 11.0, z + 4, 0 if side < 0 else 180, radius=2.5)
            elif pick == 1:
                world.dress(vap, side * 7.0, z + 2, 0)
                world.dress(vap, side * 8.0, z + 6, 0)
            elif pick == 2:
                world.dress(rocks[index % 3], side * 8.4, z + 3, 40 * index)
            else:
                world.dress(hut, side * 10.0, z + 3, 0 if side < 0 else 180, radius=2.5, scale=.8)
            world.put(dunes[(index + (side > 0)) % 3], side * (19.0 + 2 * (index % 3)), z + 4, yaw=15 * index)
            world.dress(rocks[1], side * 5.6, z + 6, 70 * index, radius=1.0, scale=.35)
            world.lined(side, z, rocks[0], out=9.4)
        index += 1
        z += 8.0
    # The street, on the left: a front every few metres, something different in each bay.
    arch, cantina = world.model('SagaArch', M.arch), world.model('SagaCantina', M.cantina)
    mast, car = world.model('SagaAntenna', M.antenna), world.model('SagaParkedSpeeder', M.landspeeder)
    freighter_z = where['bay'][0] - 9.0
    z, k = street0, 0
    while z < freighter_z - 9.0:
        pick = k % 4
        if world.yields(-1, z, z + (7.2 if pick != 1 else 4.4)):
            pass                                                                   # a structure of saga_works stands here
        elif pick == 0:
            world.side(blocks[k % 3], -1, STREET, z + 3.6)
            world.dress(stall, -5.4, z + 2.0, yaw=90, radius=1.2)
        elif pick == 1:
            world.side(arch, -1, STREET, z + 2.0)
            world.dress(car, -5.6, z + 2.5, yaw=10, radius=1.4, y=.4)
        elif pick == 2:
            world.side(cantina, -1, STREET + .4, z + 4.0)
            world.put(mast, -8.4, z + 7.0)
        else:
            world.side(blocks[(k + 1) % 3], -1, STREET, z + 3.6)
            world.put(mast, -7.9, z + 1.0, yaw=40)
        z += 7.2 if pick != 1 else 4.4
        k += 1
    world.put(world.model('SagaFreighter', M.freighter), -12.8, freighter_z + 4.0, yaw=-35)
    world.put(world.model('SagaBay', M.bay), 0, (where['bay'][0] + where['bay'][1]) / 2)


# ---------------------------------------------------------------- 2. the ice
def ice(world, where, generator_z, walker=()):
    """The trench lines either side, masts and dish guns beyond them, the far ridges, drifts; the shield generator."""
    p = world.p
    start, end = where['ice']
    tiles(world, 'SagaSnow', _snow, start - 2, end)
    trench, gun = world.model('SagaTrench', M.trench), world.model('SagaTrenchGun', M.trench, gun=True)
    mast, dish = world.model('SagaMast', M.mast), world.model('SagaIonDish', M.ion_dish)
    ridges = [world.model(f'SagaRidge{v}', M.ridge, v) for v in range(3)]
    drifts = [world.model(f'SagaDrift{v}', M.snow_drift, v) for v in range(3)]
    world.side(world.model('SagaHangar', M.ice_cliff, hangar=True), 1, 13.0, start + 18.0)
    reserve(world, 15.0, start + 18.0, 4.0, 15.0)
    index = 0
    z = start
    while z < end - 4:
        for side in (-1, 1):
            if not world.yields(side, z, z + 8.0):
                world.side(gun if (index + (side > 0)) % 3 == 0 else trench, side, TRENCH, z + 4.0)
            pick = (index * 2 + (side > 0)) % 4
            if side > 0 and abs(z + 4 - generator_z) < 14:
                pass
            elif pick == 0:
                world.dress(mast, side * 12.0, z + 2, 0, radius=1.0)
            elif pick == 1:
                world.dress(dish, side * 13.0, z + 5, 0 if side < 0 else 180, radius=2.5)
            else:
                world.dress(drifts[index % 3], side * 11.5, z + 3, 30 * index, radius=2.0)
            world.put(ridges[(index + (side > 0)) % 3], side * (26.0 + 3 * (index % 2)), z + 4, yaw=25 * index)
            world.dress(drifts[(index + 1) % 3], side * 5.3, z + 6.5, 50 * index, radius=1.0, scale=.4)
        index += 1
        z += 8.0
    world.put(world.model('SagaGenerator', M.generator), 15.0, generator_z)
    # The hangar in the ice cliff on the right where the transport lifts off; snow mounts and their riders by the
    # trenches; and the ridge with its pass at the end of the ice, which hides the forest beyond.
    mount = world.model('SagaSnowMount', M.snow_mount)
    for k, (x, z, yaw) in enumerate(((-9.6, start + 40.0, 160), (-10.4, start + 43.0, 170), (9.8, start + 76.0, 200), (10.6, start + 104.0, 190))):
        world.dress(mount, x, z, yaw, radius=1.2)
    world.put(world.model('SagaPass', M.ice_cliff), 0, end + 1.0)


# ---------------------------------------------------------------- 3. the forest moon
def forest(world, where, bunker_z, pillboxes=(), clear=(), riders=()):
    """Giant trees either side, ferns and logs and stumps beside the lane, the folk's platforms round some of the
    trees and their bridges across the route high overhead; the bunker in its hillside at the end. `clear`: stretches
    of z on the left where the battle stands, kept free of trees near the lane. `riders`: stretches of z where riders
    and bikes pass 4 to 6.6 m out: no ferns beside the lane there."""
    p = world.p
    start, end = where['forest']
    tiles(world, 'SagaFloor', _floor, start - 2, end)
    trees = [world.model(f'SagaTree{v}', M.giant_tree, v) for v in range(3)]
    platform = world.model('SagaHutPlatform', M.hut_platform)
    ferns = [world.model(f'SagaFern{v}', M.fern, v) for v in range(3)]
    log, stump = world.model('SagaLog', M.fallen_log), world.model('SagaStump', M.stump)
    bridge = world.model('SagaBridge', M.rope_bridge)
    folk = world.model('SagaFolkStand', M.folk, 'stand')
    index = 0
    z = start + 2.0
    while z < end - 10:
        near_bunker = abs(z + 4 - bunker_z) < 14
        for side in (-1, 1):
            if side > 0 and near_bunker:
                continue
            open_left = side < 0 and any(a <= z + 4 <= b for a, b in clear)
            if world.yields(side, z, z + 8.0):
                world.lined(side, z, stump, out=8.6)
                continue
            tree_x = side * (TREES + 1.8 * ((index + (side > 0)) % 3 == 1) + (6.0 if open_left else 0))
            if (index + (side > 0)) % 2 == 0:
                if world.free(tree_x, z + 4, 2.0):
                    world.side(trees[(index // 2 + (side > 0)) % 3], side, abs(tree_x), z + 4, turn=50 * index % 60 - 30)
                    world.dressed.append((tree_x, z + 4))
                if (index + (side > 0)) % 6 == 0 and not open_left:
                    world.put(platform, tree_x, z + 4, yaw=60 * index)
            else:
                world.side(trees[(index + 2) % 3], side, TREES + 9.0, z + 2, turn=33 * index % 60 - 30)
                if not open_left:
                    # A log lies along the route 7 m long: kept out of every runner's start (x 8) and run.
                    if index % 3 == 0:
                        world.dress(log, side * 9.3, z + 5, 0, radius=3.8)
                    else:
                        world.dress(stump, side * 8.0, z + 5, 40 * index, radius=1.6)
            if not open_left and not any(a - 6 <= z + 1.5 <= b + 6 for a, b in riders):
                world.dress(ferns[index % 3], side * 5.3, z + 1.5, 40 * index, radius=1.0, scale=.75)
                world.dress(ferns[(index + 1) % 3], side * 7.0, z + 6, 70 * index, radius=1.2)
            world.lined(side, z, stump, out=8.6)
        if index % 5 == 2 and not near_bunker:
            world.put(bridge, 0, z + 4)
            world.put(folk, -2.0, z + 4.5, y=11.0 - 1.2 * (1 - (4 / 16) ** 2) + .05, yaw=180)
        index += 1
        z += 8.0
    for x, z, side in pillboxes:
        world.side(world.model('SagaPillbox', _pillbox), side, abs(x) + 1.6, z)
    world.side(world.model('SagaBunker', M.bunker), 1, 10.0, bunker_z)


def _pillbox(node, p):
    """A small entrance of the empire's dug into the forest floor (face on +x): a low mound, a slab front, a dark
    doorway with a lamp over it."""
    node.shape(p.land).dome((-2.6, 0, 0), (3.2, 2.4, 3.0), sides=8, bands=2, sweep=90)
    node.shape(p.green).dome((-2.8, .8, 0), (2.8, 1.8, 2.6), sides=8, bands=2, sweep=90)
    node.shape(p.steel).box((-.4, 1.2, 0), (.8, 2.4, 3.0))
    node.shape(p.black).box((.02, 1.0, 0), (.06, 2.0, 1.3))
    node.shape(p.amber).box((.04, 2.2, 0), (.04, .12, .6))


# ---------------------------------------------------------------- the approach to the bunker's door
def _revetment(node, p, long=3.6):
    """One length of the empire's low revetment along the approach to the bunker (face on +x, the lane side, at
    x = 0): grey duracrete 1.1 m high with a chamfered top, a black band, a footing of earth banked behind it."""
    steel, dark, land = node.shape(p.steel), node.shape(p.black), node.shape(p.land)
    steel.box((-.3, .55, 0), (.6, 1.1, long), taper=(.7, 1))
    dark.box((.005, .78, 0), (.012, .12, long - .2))
    land.box((-1.1, .3, 0), (1.2, .6, long + .2), taper=(.4, 1))
    steel.box((-.3, .04, 0), (.8, .08, long + .1))


def _approach_lamp(node, p):
    """A lamp post of the approach: a thin grey post outside the revetment, a red lamp on top."""
    node.shape(p.steel).tube((0, 0, 0), (0, 2.0, 0), .05, sides=4)
    node.shape(p.ember).box((0, 2.05, 0), (.14, .1, .14))


def approach(world, z0, z1, half=2.25):
    """The approach to the bunker's door: a straight run between two low revetments at the edge of the lane,
    from z0 to z1. The guards storming the door come down it (the lane between the walls is theirs), so nothing
    stands there but the walls, 1.1 m high (they hide no one's head or body from the player), and lamps outside."""
    wall, lamp = world.model('SagaRevetment', _revetment), world.model('SagaApproachLamp', _approach_lamp)
    z, k = z0 + 1.8, 0
    while z < z1:
        for side in (-1, 1):
            world.side(wall, side, half, z)
            if k % 2 == 0:
                world.put(lamp, side * (half + .75), z + 1.6)
        world.dressed.extend(((-half, z), (half, z)))
        z += 4.0
        k += 1
