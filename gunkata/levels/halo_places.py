"""The places of Ring Assault: ground, architecture and static dressing, one function per place.

The route (z = 3 t): a beach where the lifeboats came down; a canyon the invaders are landing in; a gate in the
cliff and the builders' vault behind it: leaning corridors, a shaft crossed on a bridge of light, a hall of wall
bays, a control room; then out into a snow canyon. Every place lines the route with something every eight metres
inside nine metres of the lane (the fog is close), and keeps tall things out of the columns enemies use.

Conventions (docs/worlds.md): a thing beside the lane has its face on +x and is placed on the left as it is, on the
right with a yaw of 180. The models of machines and landscape are in halo_unsc, halo_covenant and halo_relics.
"""
from math import cos, floor, pi, radians, sin

from ..modelkit import Node, euler
from ..obstacle_shells import CENTRES, UNDERSIDE
from . import placement
from . import halo_covenant as C, halo_relics as R, halo_unsc as U
from .halo_palette import SPEED, entry

SEA = -11.0                          # the shore: water to the left of this on the beach
WALL = 11.6                          # where the canyon walls stand, either side
VAULT_HALF, VAULT_TOP, VAULT_LEAN = 5.0, 8.5, 1.6     # corridor: half width at the floor, ceiling, how far the walls lean in
BRIDGE_HALF = 2.3                    # the bridge of light is the lane and nothing more
SHAFT_HALF = 13.5                    # the shaft's walls
HALL_HALF = 8.6
GATE_TOP = 10.6                      # nothing of a gate is higher: the ring passes over it


class World:
    """Collects models once each, static placements, and animated props with their wake times and events."""

    def __init__(self, p, chart):
        self.p, self.chart = p, chart
        self.models, self.static, self.active, self.events = {}, [], [], []
        self.dressed = []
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

    def free(self, x, z, radius=1.6):
        return all(abs(x - a) > radius or abs(z - b) > radius for a, b in self.spots)

    def dress(self, name, x, z, yaw=0.0, radius=1.6, y=0.0, scale=1.0):
        """Place a prop unless somebody stands or runs there."""
        if self.free(x, z, radius):
            self.put(name, x, z, y, yaw, scale)
            self.dressed.append((x, z))
            return True
        return False

    def lined(self, side, z, name, out=9.7):
        """Make sure this side has something inside nine metres between z and z + 8: if the dressing chosen for
        the bay had to give way to somebody, a low rock at the foot of the wall takes its place."""
        if not any(x * side > 0 and abs(x) < 9.6 and z <= at < z + 8 for x, at in self.dressed):
            self.put(name, side * out, z + 4.0, yaw=37 * z, scale=.9)
            self.dressed.append((side * out, z + 4.0))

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
            # Awake from a slice before the player's own at its wake time until the player has left both the prop and
            # its last second behind: a prop that waits under the ground is still drawn, so no range is longer than it must be.
            first = floor(wake * SPEED / 16) - 1
            last = max(floor(float(member['point'].split(',')[2]) / 16) + 1, floor(until * SPEED / 16) + 1, first + 2)
            dynamic.append({'range': f'{max(-1, first)},{last}', 'members': [member]})
        return {'propsDictionary': [entry(node) for node in self.models.values()], 'staticProps': [], 'dynamicProps': [],
                'staticCullingRanges': static, 'dynamicCullingRanges': dynamic}


# ---------------------------------------------------------------- ground
def ground(duration, where):
    """The .pw_geo: a flat floor collider under the lane everywhere, and a visible ground that is level outdoors and
    drops away under the vault, where every floor is a prop and the shaft has none."""
    from ..export import VERSION
    from ..terrain import SLICE, _face, _mesh

    inside = (where['door'] - 2.0, where['exit'] + 2.0)
    last = int((duration * SPEED + 60) // SLICE) + 1
    slices, chunks = [], []
    for index in range(-1, last + 1):
        z = index * SLICE
        mesh = _mesh(index)
        for near in (z, z + SLICE / 2):
            far = near + SLICE / 2
            y = -46.0 if inside[0] < (near + far) / 2 < inside[1] else -.06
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


def _beach_ground(node, p):
    """Sixteen metres of shore: sand, the wet line, the sea with its swell."""
    node.shape(p.bone).box((1.0, -.03, 0), (24.5, .1, 16.0))
    node.shape(p.steel).box((SEA + 1.2, .0, 0), (1.8, .06, 16.0))                  # wet sand
    node.shape(p.navy).box((SEA - 19, -.05, 0), (38.0, .1, 16.0))
    for index, (x, z, long) in enumerate(((-12.2, -5, 5.5), (-14.5, 2, 7.0), (-17.5, -3, 6.0), (-21, 5, 8.0), (-12.8, 6.5, 3.0))):
        node.shape(p.white if index % 2 == 0 else p.blue).box((x, .03, z), (.22, .03, long))          # foam and light on the swell
    for x, z in ((-2.9, -6), (2.6, -1), (-2.7, 4.5), (3.0, 7)):                    # the path: flat stones in the sand
        node.shape(p.steel).box((x, .03, z), (.8, .05, 1.3), taper=(.8, .8))


def _meadow_ground(node, p):
    """Sixteen metres of canyon floor: grass, a worn path, scorch marks."""
    node.shape(p.green).box((0, -.03, 0), (25.0, .1, 16.0))
    node.shape(p.bone).box((0, .0, 0), (5.2, .06, 16.0))
    for x, z, w, l in ((-3.4, -5, 1.1, 2.6), (3.6, 1, .9, 3.2), (-3.2, 5.5, 1.3, 2.2), (6.8, -3, 1.6, 1.6), (-7.4, 2.5, 1.4, 2.0)):
        node.shape(p.bone if abs(x) < 5 else p.black).box((x, .0, z), (w, .07, l), taper=(.7, .7))
    for side in (-1, 1):
        node.shape(p.steel).box((side * 10.6, .1, 0), (2.4, .3, 16.0), taper=(.6, 1))  # scree at the foot of the walls


def _snow_ground(node, p):
    node.shape(p.white).box((0, -.03, 0), (27.0, .1, 16.0))
    node.shape(p.steel).box((0, .0, 0), (4.8, .06, 16.0))                           # the track: bare frozen rock
    for x, z, w, l in ((-2.8, -5, 1.0, 3.0), (2.9, 0, 1.2, 2.4), (-3.0, 5, .9, 2.8), (0, -2, 1.6, .5), (.4, 6, 1.9, .5)):
        node.shape(p.white).box((x, .0, z), (w, .08, l), taper=(.7, .8))            # drift across its edges
    for x in (-1.3, 1.3):
        node.shape(p.black).box((x, .02, 0), (.5, .05, 16.0))                       # wheel ruts


def _snow_ground_wide(node, p):
    """The same, running on to the right where the walker has room to walk."""
    _snow_ground(node, p)
    node.shape(p.white).box((24.0, -.03, 0), (22.0, .1, 16.0))


# ---------------------------------------------------------------- obstacle shells and pads
def _octagon(shape, axis, low, high, half_u, half_v, centre=(0.0, 0.0), cut=0.0):
    """A square-cornered bar along `axis`, 2 x half_u by 2 x half_v across. For 'y' the cross-section is (x, z), for
    'x' it is (z, y). Its corners are not cut, whatever `cut` says: a collider's corners are square, and a shell
    that is narrower than its collider anywhere leaves a corner of it to be hit unseen (the simulator shows it red)."""
    u, v = centre
    if axis == 'y':
        shape.box((u, (low + high) / 2, v), (half_u * 2, high - low, half_v * 2))
    else:
        shape.box(((low + high) / 2, v, u), (high - low, half_v * 2, half_u * 2))


def _pillar_shell(node, p, style, wide):
    """What stands round one of the game's pillars. Up to the collider's height (4 m) it is exactly the collider's
    width, 0.75 m in the Gunkata build; what flares is above it, out of reach."""
    tall = 4.0 if wide < .8 else 4.14
    proud = .012                                         # relief stands this proud of the collider's front, as the basilica's bands do;
                                                          # the flanks are bare: a hair of relief there would hide the centre column
    half = wide / 2
    faces = (-1,)                                         # only the face the player comes to is dressed; nobody sees the other
    if style == 'Wreck':                                  # a section of the cruiser's bulkhead, stood on end in the sand
        steel, hull, dark = node.shape(p.steel), node.shape(p.unsc), node.shape(p.black)
        _octagon(steel, 'y', 0, tall, half, half)
        for face in faces:
            z = face * (half + proud / 2)
            hull.box((0, 1.05, z), (wide - .16, 1.5, proud))                       # two hull plates and the seam between
            hull.box((0, 2.85, z), (wide - .16, 1.7, proud))
            node.shape(p.white).box((0, 3.2, z), (wide - .3, .12, proud * 1.02))  # a stencilled band
            dark.box((0, .16, z), (wide - .1, .3, proud), taper=(.6, 1))           # scorched at the foot
            for y in (1.72, 1.9, 2.08):
                node.shape(p.amber).box((-.2, y, z), (.12, .05, proud * 1.02))    # three status lamps, still lit
        # Above it, out of reach: the plate is torn where it came away.
        for dx, top, lean in ((-.2, .95, -.3), (.14, .6, .22), (.3, 1.2, .5)):
            hull.box((dx, tall + top / 2 + .02, 0), (.3, top, .09), taper=(.2, 1), top_shift=(lean, 0))
        steel.tube((-.2, tall + .06, .2), (-.75, tall + .7, .3), .05, .03, sides=4)
    elif style == 'Cov':                                  # an energy barricade: a hooked frame and its pane of light
        frame, plate, glow = node.shape(p.cov), node.shape(p.navy), node.shape(p.glow)
        full = wide / 2
        for side in (-1, 1):
            _octagon(frame, 'y', 0, tall, .08, full, centre=(side * (full - .08), 0), cut=.04)
        _octagon(plate, 'y', 0, .42, full, full)                                   # the emitter it stands on
        _octagon(frame, 'y', tall - .3, tall, full, full)
        glow.box((0, (tall - .3 + .42) / 2, 0), (wide - .32, tall - .72, wide))     # the pane, flush with its frame
        for y in (1.25, 2.1, 2.95):
            frame.box((0, y, 0), (wide - .32, .05, wide + 2 * proud))
        for face in faces:
            node.shape(p.hot).box((0, .3, face * (wide / 2 + proud / 2)), (.3, .08, proud))
        # Above it, out of reach: two horns that curl over the pane, a bead of plasma between them.
        for side in (-1, 1):
            frame.tube((side * (half - .1), tall + .08, 0), (side * .62, tall + .5, 0), .08, .07, sides=5)
            frame.tube((side * .62, tall + .5, 0), (side * .3, tall + .95, 0), .07, .03, sides=5)
        glow.dome((0, tall + .45, 0), (.16, .2, .16), sides=6, bands=2, sweep=180)
    elif style == 'Ice':                                  # a spur of the canyon's rock, rimed and capped with snow
        rock, snow, dark = node.shape(p.steel), node.shape(p.white), node.shape(p.black)
        _octagon(rock, 'y', 0, tall, half, half, cut=.1)
        for face in faces:
            z = face * (half + proud / 2)
            snow.box((-.1 * face, 2.9, z), (wide * .5, 1.9, proud), taper=(.4, 1), top_shift=(.08, 0))    # sheets of ice down its faces
            snow.box((.16 * face, 1.0, z), (wide * .34, 1.3, proud), taper=(.5, 1), top_shift=(-.06, 0))
            dark.box((0, 0, 0), (.04, 1.5, proud * .6), rot=euler(z=10), at=(.05, 1.9, z + face * .004))   # a crack
            snow.box((0, .1, z), (wide - .1, .2, proud))                           # drift at its foot
        snow.dome((0, tall + .01, 0), (half + .16, .5, half + .16), sides=7, bands=2, sweep=90)    # above it: the cap
        rock.box((.12, tall + .5, -.05), (.3, .5, .28), taper=(.3, .4), top_shift=(.1, 0))
    else:                                                 # a pylon of the builders: plated, a channel of light up its face
        steel, white, line = node.shape(p.steel), node.shape(p.white), node.shape(p.blue)
        _octagon(steel, 'y', .34, tall, half, half)
        _octagon(white, 'y', 0, .34, wide / 2, wide / 2, cut=.05)
        for face in faces:
            z = face * (half + proud / 2)
            for side in (-1, 1):
                white.box((side * (half - .17), 2.15, z), (.22, 3.3, proud), taper=(.7, 1), top_shift=(side * .03, 0))   # armour either side of the channel
                line.box((side * .1, .62, z), (.1, .05, proud))
            line.box((0, 2.2, z), (.09, 3.2, proud))                               # the channel
            line.box((0, 3.3, z), (.3, .05, proud * 1.02))
        # Above it, out of reach: a capstone that floats on a seam of light.
        node.shape(p.pale).box((0, tall + .12, 0), (wide * .5, .24, wide * .5))
        steel.box((0, tall + .52, 0), (wide * 1.25, .56, wide * 1.25), taper=(.55, .55))
        line.box((0, tall + .26, 0), (wide * 1.27, .04, wide * 1.27))


def _bar_shell(node, p, style, kind, modkit):
    """What stands round one of the game's bars: a beam whose underside is the bar's, on two posts. The beam and the
    posts are exactly the collider's in the Gunkata build; what is added is above the beam or beyond the posts."""
    low = UNDERSIDE[kind] - (0 if modkit else .03)
    if modkit:
        beam, deep, top, posts, post_wide = 4.0, .75, low + .75, 1.625, .75
    else:
        beam, deep, top, posts, post_wide = 4.5, 1.0, 2.46, 1.68, 1.14
    proud = .012
    front = -deep / 2                                      # relief stands 12 mm proud of the collider's face, as on the pillars
    middle, half_y, half_z = (low + top) / 2, (top - low) / 2, deep / 2
    ends = (-1, 1)
    if style == 'Wreck':                                  # the cruiser's antenna mast, fallen across two cargo pods
        steel, hull, amber = node.shape(p.steel), node.shape(p.unsc), node.shape(p.amber)
        _octagon(hull, 'x', -beam / 2, beam / 2, half_z, half_y, centre=(0, middle), cut=.12)
        for x in (-1.2, 0, 1.2):
            _octagon(steel, 'x', x - .09, x + .09, half_z + proud / 2, half_y + proud / 2, centre=(-proud / 2, middle + proud / 2))   # its joints
        for x in (-.6, .6):
            amber.box((x, low + .07, front - proud / 2), (.7, .1, proud))          # the lip to get under
        for end in ends:
            x = end * posts
            hull.box((x, low / 2, 0), (post_wide, low, deep))                      # a cargo pod under each end
            node.shape(p.gold).box((x, low * .55, front - proud / 2), (post_wide, .14, proud))
            steel.box((x, low * .8, front - proud / 2), (post_wide - .2, .05, proud))
            steel.box((x - .18, low * .3, front - proud / 2), (.1, .22, proud))
            steel.box((x + .18, low * .3, front - proud / 2), (.1, .22, proud))
        # Above the beam and beyond the posts: its dish, a stay, and the thin end of the mast on the ground.
        # The stay is rooted INSIDE the beam's end and the dish sits on its tip, leaning out beyond the post (nobody
        # stands behind it). It once started 0.35 m out in the air: in the headset the dish floated beside the wreck.
        # Kept low and small: taller, it hid an enemy standing 4 m up beyond the bar from the upright player.
        steel.tube((-beam / 2 + .3, top - .1, 0), (-beam / 2 - .2, top + .52, .1), .07, .05, sides=4)
        steel.box((-beam / 2 + .3, top + .04, 0), (.34, .08, .34))                                       # its foot plate on the beam
        hull.lathe((-beam / 2 - .18, top + .49, .1), (-beam / 2 - .32, top + .72, -.1), ((0, .05), (1, .36)), sides=7)
        steel.tube((beam / 2 - .05, middle, 0), (beam / 2 + 2.3, .15, .3), .22, .06, sides=5)
        steel.tube((.5, top - .02, 0), (1.3, top + .55, -.05), .03, sides=3)
    elif style == 'Cov':                                  # a conduit of plasma between two stacks of the invaders' cases
        frame, plate, glow = node.shape(p.cov), node.shape(p.navy), node.shape(p.glow)
        _octagon(glow, 'x', -beam / 2 + .02, beam / 2 - .02, half_z, half_y, centre=(0, middle))
        for x in (-1.25, -.42, .42, 1.25):
            _octagon(frame, 'x', x - .1, x + .1, half_z + proud / 2, half_y + proud / 2, centre=(-proud / 2, middle + proud / 2))   # the rings that hold it
        node.shape(p.hot).box((0, low + .06, front - proud / 2 + .03), (1.5, .08, proud))               # the lip to get under
        for end in ends:
            x = end * posts
            _octagon(frame, 'y', 0, low, post_wide / 2, half_z, centre=(x, 0), cut=.14)
            _octagon(plate, 'x', x - post_wide / 2, x + post_wide / 2, half_z + proud / 2, half_y + proud / 2, centre=(-proud / 2, middle + proud / 2))
            glow.box((x, low * .5, front - proud / 2), (post_wide - .34, .08, proud))
            glow.box((x, low * .82, front - proud / 2), (.1, .3, proud))
            # Above the beam: a fin that hooks back over each end.
            frame.box((x, top + .32, 0), (.5, .66, .2), taper=(.25, .8), top_shift=(-end * .5, 0))
            glow.dome((x - end * .52, top + .7, 0), (.11, .13, .11), sides=5, bands=2, sweep=180)
    elif style == 'Ice':                                  # a slab of the canyon's rock fallen across two stumps of it, under snow
        rock, snow = node.shape(p.steel), node.shape(p.white)
        _octagon(rock, 'x', -beam / 2, beam / 2, half_z, half_y, centre=(0, middle), cut=.16)
        snow.box((0, low + .06, front - proud / 2), (2.0, .1, proud))              # rime along the edge to get under
        for x, wide_ in ((-1.0, 1.3), (.75, 1.6)):
            snow.box((x, middle + .1, front - proud / 2), (wide_, .34, proud), taper=(.6, 1))
        for end in ends:
            x = end * posts
            _octagon(rock, 'y', 0, low, post_wide / 2, half_z, centre=(x, 0), cut=.12)
            snow.box((x, .12, front - proud / 2), (post_wide - .08, .24, proud))
            snow.box((x + end * .1, low * .65, front - proud / 2), (.26, .6, proud), taper=(.4, 1))
        # Above the beam and beyond the posts: the snow lying on it, a boulder at each end.
        snow.box((0, top + .13, 0), (beam + .3, .3, deep + .2), taper=(.86, .6))
        snow.dome((-.9, top + .2, 0), (.8, .34, .5), sides=6, bands=2, sweep=90)
        for end in ends:
            rock.box((end * (beam / 2 + .75), .45, .1), (1.1, .9, 1.0), taper=(.6, .6), top_shift=(end * .1, 0))
            snow.box((end * (beam / 2 + .78), .93, .1), (.7, .12, .6))
    else:                                                 # a beam of light held between two of the builders' emitters
        steel, white, line, pale = node.shape(p.steel), node.shape(p.white), node.shape(p.blue), node.shape(p.pale)
        _octagon(pale, 'x', -posts + post_wide / 2, posts - post_wide / 2, half_z, half_y, centre=(0, middle))
        _octagon(steel, 'x', -.16, .16, half_z + proud / 2, half_y + proud / 2, centre=(-proud / 2, middle + proud / 2))   # a clamp at its middle
        line.box((0, middle, front - proud * 1.5), (.1, half_y * 1.3, proud))
        line.box((0, low + .05, front - proud / 2 + .04), (1.6, .07, proud))                            # the lip to get under
        for end in ends:
            x = end * posts
            _octagon(steel, 'y', 0, top, post_wide / 2, half_z, centre=(x, 0), cut=.06)
            white.box((x, .2, front - proud / 2), (post_wide, .4, proud))
            white.box((x + end * .14, low * .62, front - proud / 2), (.22, low * .7, proud), taper=(.7, 1))
            line.box((x - end * .12, low * .62, front - proud / 2), (.08, low * .7, proud))
            # Above the beam: the emitter's arm, raked back and out.
            steel.box((x + end * .15, top + .45, 0), (.4, .9, .34), taper=(.5, .7), top_shift=(end * .45, 0))
            line.box((x + end * .15, top + .2, front * .46 - proud), (.08, .3, proud))


def shell_style(where, z):
    if z < where['landing'][0] - 6:
        return 'Wreck'
    if where['door'] < z < where['exit']:
        return 'Fore'
    if z > where['escape']:
        return 'Wreck'
    if z > where['exit']:
        return 'Ice'
    return 'Cov'


def shells(world, where, modkit):
    """A shell round every ordinary pillar and bar of the chart, in the style of the place it stands in."""
    wide = .75 if modkit else .86
    for row in world.chart.beat_data():
        z = float(row['time']) * SPEED + .5
        style = shell_style(where, z)
        for obstacle in row['obstacles']:
            kind = obstacle['type']
            if kind == 'Sidestep':
                world.put(world.model(f'ShellRing{style}Pillar', _pillar_shell, style, wide), CENTRES[obstacle['placement']], z)
            else:
                world.put(world.model(f'ShellRing{style}{kind}', _bar_shell, style, kind, modkit), 0.0, z)


def _grav_pad(node, p):
    """The invaders' hovering pad: a dark disc with a ring of light under it. Nothing above the deck."""
    node.shape(p.navy).lathe((0, -.12, 0), (0, 0, 0), ((0, .62), (1, .8)), sides=8)
    node.shape(p.cov).lathe((0, -.42, 0), (0, -.12, 0), ((0, .2), (1, .62)), sides=8)
    node.shape(p.glow).lathe((0, -.16, 0), (0, -.12, 0), ((0, .84), (1, .84)), sides=8)


def _float_pad(node, p):
    """The builders' hovering pad: a bevelled deck, a keel, a blue light under it. Nothing above the deck."""
    node.shape(p.steel).box((0, -.09, 0), (1.6, .18, 1.1), taper=(1, 1))
    node.shape(p.white).box((0, -.005, 0), (1.3, .012, .8))
    node.shape(p.steel).box((0, -.44, 0), (1.0, .5, .7), taper=(.35, .4), rot=euler(z=180), at=(0, -.88, 0))
    node.shape(p.blue).box((0, -.2, 0), (1.64, .05, 1.14))


def pads(world, where):
    """Something under every raised enemy, and under those who stand off the bridge."""
    seen = set()
    for x, y, z in [*world.chart.raised, *world.chart.pads]:
        key = (round(x, 1), round(y, 1), round(z, 1))
        if key in seen:
            continue
        seen.add(key)
        inside = where['door'] < z < where['exit']
        name = world.model('RingFloatPad', _float_pad) if inside else world.model('RingGravPad', _grav_pad)
        world.put(name, x, z + .25, y)


def _wall_lite(node, p, snow=False):
    """Eight metres of canyon wall for the bays between the detailed ones (face on +x, as halo_relics.cliff): the same
    height and strata in a few dozen triangles, with no back and no underside. It stands at the fog's edge."""
    rock, band = node.shape(p.steel if snow else p.bone), node.shape(p.white if snow else p.steel)
    for z0, z1, out, top, lean in ((-4.0, -1.2, .5, 9.6, .5), (-1.4, 1.6, .75, 10.2, .7), (1.4, 4.0, .35, 9.3, .4)):
        rock.hull([[(-4.0, 0, z0), (out, 0, z0), (out, 0, z1), (-4.0, 0, z1)],
                   [(-4.0, 4.4, z0), (out - lean * .4, 4.4, z0 + .15), (out - lean * .4, 4.4, z1 - .15), (-4.0, 4.4, z1)],
                   [(-4.0, top, z0), (out - lean - .9, top, z0 + .3), (out - lean - .9, top, z1 - .3), (-4.0, top, z1)]], caps=False)
        rock.polygon([(-4.0, top, z0), (out - lean - .9, top, z0 + .3), (out - lean - .9, top, z1 - .3), (-4.0, top, z1)], (0, 1, 0))
        band.box((out - lean * .4 - .05, 4.4, (z0 + z1) / 2), (.5, .5 if snow else .32, z1 - z0 - .2), taper=(.6, 1))
    if snow:
        band.box((-1.6, 9.9, 0), (3.2, .5, 7.6), taper=(.8, .9))


# ---------------------------------------------------------------- 1. the crash site
def beach(world, where):
    p, (start, end) = world.p, where['beach']
    ground_key = world.model('RingBeachGround', _beach_ground)
    for z in range(-8, int(end) + 8, 16):
        if z + 8 <= end + 4:
            world.put(ground_key, 0, z)
    cliffs = [world.model(f'RingCliff{v}', R.cliff, v) for v in range(3)]
    wrecks = [world.model(f'RingWreck{v}', U.wreck, v) for v in range(3)]
    rocks = [world.model(f'RingBoulder{v}', R.boulder, v) for v in range(3)]
    pine, shrub, sea_rock = world.model('RingPine8', R.pine, 8.0), world.model('RingShrub', R.shrub), world.model('RingSeaRock', R.sea_rock)
    pod, barrier = world.model('RingSupplyPod', U.supply_pod), world.model('RingBarrier', U.barrier)
    lifeboat, spire = world.model('RingLifeboat', U.lifeboat), world.model('RingSpire', R.spire)
    lite = world.model('RingWallLite', _wall_lite)
    for index, z in enumerate(range(-12, int(end) - 2, 8)):
        world.side(cliffs[index % 3] if index % 3 == 0 else lite, 1, WALL, z)      # the cliff, all along the right
        if index % 2 == 0:
            world.dress(pine, 9.2 + (index % 3) * .4, z + 4, 40 * index)
        else:
            world.dress(rocks[index % 3], 8.8, z + 3.5, 70 * index)
        world.dress(shrub, 5.2 + (index % 2) * 1.3, z + 1.5, 50 * index, radius=1.0)
        # The shore: wreckage on the sand, stacks in the water.
        pick = index % 4
        if pick == 0:
            world.dress(wrecks[index % 3], -7.6, z + 2, 30 + 40 * index)
        elif pick == 1:
            world.dress(rocks[(index + 1) % 3], -8.4, z + 1, 90 * index)
            world.dress(barrier, -5.4, z + 3.5, 20 * index, radius=1.0)
        elif pick == 2:
            world.dress(wrecks[(index + 1) % 3], -8.8, z + 3, 200 + 30 * index)
            world.dress(shrub, -5.0, z, 77 * index, radius=1.0)
        else:
            world.dress(barrier, -5.6, z + 2, 80, radius=1.0)
            world.dress(pod, -7.2, z + 4.5, 60 * index, radius=1.0)
        world.put(sea_rock, -14.5 - (index % 3) * 2.2, z + 5, yaw=45 * index, scale=1.0 + .25 * (index % 2))
        world.put(shrub if index % 2 else rocks[0], -4.7, z + 6.5, yaw=63 * index, scale=1.0 if index % 2 else .7)   # the lane's edge, every bay
    world.put(lifeboat, -9.0, 3.0)                                                  # a lifeboat already down
    for z in (36.0,):                                                               # one of the builders' spires on a stack off shore
        world.put(sea_rock, -15.5, z, scale=1.6)
        world.put(spire, -15.5, z, y=1.2, yaw=55)
    # The canyon mouth: the cliff comes round on the left too.
    for z in range(int(end) - 1, int(end) + 2, 8):
        world.side(cliffs[z % 3], -1, WALL, z)


# ---------------------------------------------------------------- 2. the landing zone
def landing(world, where, tanks=(), turrets=()):
    """`tanks` and `turrets` are (z, side): the wall leaves a bay for each."""
    p, (start, end) = world.p, where['landing']
    ground_key = world.model('RingMeadowGround', _meadow_ground)
    z = end - 8.0                                                                   # laid back from the gate, so none runs on inside
    while z + 8 > start - 4:
        world.put(ground_key, 0, z, y=.05)
        z -= 16
    cliffs = [world.model(f'RingCliff{v}', R.cliff, v) for v in range(3)]
    rocks = [world.model(f'RingBoulder{v}', R.boulder, v) for v in range(3)]
    cases = [world.model(f'RingSupplyCase{v}', C.supply_case, v) for v in range(2)]
    pine, shrub = world.model('RingPine8', R.pine, 8.0), world.model('RingShrub', R.shrub)
    comm, bike, shield = world.model('RingCommSpire', C.comm_spire), world.model('RingHoverBike', C.hover_bike), world.model('RingEnergyShield', C.energy_shield)
    emitter, spire = world.model('RingBeamEmitter', R.beam_emitter), world.model('RingSpire', R.spire)
    gaps = [(tz, side, 5.0) for tz, side in tanks] + [(tz, side, 3.0) for tz, side in turrets]
    index = 0
    z = start + 2.0
    while z < end - 3:
        approach = z > end - 34                                                     # the avenue before the gate
        for side in (-1, 1):
            if any(abs(z + 4 - tz) < room and side == ts for tz, ts, room in gaps):
                continue
            detailed = (index + (side > 0)) % 3 == 0
            world.side(cliffs[(index // 3 + (side > 0)) % 3] if detailed else world.model('RingWallLite', _wall_lite), side, WALL, z)
            pick = (index * 3 + (side > 0) * 2) % 7
            x = side * (8.6 + (pick % 3) * .4)
            if approach:
                if index % 2 == (side > 0):
                    world.side(spire, side, 9.0, z + 4, turn=55)
                else:
                    world.dress(emitter if index % 4 < 2 else rocks[1], side * 8.4, z + 4, 0 if side < 0 else 180)
            elif pick == 0:
                world.dress(comm, side * 9.3, z + 4, 90 * side)
            elif pick == 1:
                world.dress(pine, x + side * .6, z + 4, 31 * index)
            elif pick == 2:
                world.dress(cases[1], x, z + 3, 20 * index)
                world.dress(cases[0], x - side * 1.5, z + 4.6, 70 + 15 * index, radius=1.2)
            elif pick == 3:
                world.dress(bike, x, z + 4, 180 + side * 25)
            elif pick == 4:
                world.dress(rocks[index % 3], x + side * .5, z + 4, 55 * index)
            elif pick == 5:
                world.dress(emitter if index % 4 == 1 else rocks[2], x, z + 4, 0 if side < 0 else 180)
            else:
                world.dress(shield, x - side * 1.0, z + 4, 90 * side + 180)
                world.dress(cases[0], x + side * .3, z + 5.6, 35 * index, radius=1.2)
            # The strips beside the lane: nothing over a metre.
            low = (index + (side > 0) * 3) % 5
            if low == 0:
                world.dress(cases[0], side * 4.6, z + 1, 90 + 20 * index, radius=1.3)
            elif low == 2:
                world.dress(shrub, side * 4.9, z + 6, 45 * index, radius=1.0)
            elif low == 3:
                world.dress(rocks[0], side * 7.2, z + 1.5, 40 * index, radius=1.3, scale=.6)
            world.lined(side, z, rocks[1])
        index += 1
        z += 8.0


# ---------------------------------------------------------------- 3. the gate and the vault
def gate(p, name, signal, opens=1.2, half=VAULT_HALF, wall=16.0):
    """A gate of the builders set in a wall: a trapezoid opening `half` wide at the floor, closed by two leaves that
    part along a slanted seam and a wedge above them that lifts. Lines of light run down the frame and the seam.
    Animated: `signal` opens it over `opens` seconds. Nothing is higher than GATE_TOP."""
    root = Node(name)
    steel, white, line, pale = root.shape(p.steel), root.shape(p.white), root.shape(p.blue), root.shape(p.pale)
    top_half, top = half - VAULT_LEAN, VAULT_TOP
    for side in (-1, 1):
        # The frame: a bevelled pier that leans with the opening, a white shoulder, the wall running off.
        steel.profile([(side * half, 0), (side * (half + 3.6), 0), (side * (half + 3.0), GATE_TOP), (side * top_half, GATE_TOP),
                       (side * top_half, top)], -1.4, 1.4, axis='z', bevel=.35)
        white.profile([(side * (half + .9), .0), (side * (half + 2.3), .0), (side * (half + 1.6), 6.2), (side * (half + .2), 6.2)],
                      -1.62, -1.2, axis='z', bevel=.1)
        for y0, y1 in ((.6, 2.6), (3.0, 5.8)):
            x0, x1 = half + 1.55 - y0 * .1, half + 1.55 - y1 * .1
            line.box((side * (x0 + x1) / 2, (y0 + y1) / 2, -1.66), (.12, y1 - y0, .04))
        steel.box((side * (half + 3.0 + (wall - half - 3.0) / 2), GATE_TOP / 2 - .3, .4), (wall - half - 3.0 + .6, GATE_TOP - .6, 2.0))
        line.box((side * (half + 5.2), 7.4, -.62), (2.2, .1, .04))
        line.box((side * (half + 5.2), 3.1, -.62), (.1, 2.4, .04))
    steel.profile([(-top_half - .1, top), (top_half + .1, top), (top_half + .9, GATE_TOP), (-top_half - .9, GATE_TOP)], -1.4, 1.4, axis='z', bevel=.3)
    pale.box((0, top + .9, -1.42), (2.6, .28, .04), taper=(.5, 1))
    line.box((0, top + .35, -1.42), (top_half * 1.6, .08, .04))
    for side in (-1, 1):
        # A leaf: the lower two thirds of its half of the opening, its inner edge slanting to meet its twin.
        leaf = root.child(f'{name}Leaf{"L" if side < 0 else "R"}')
        cut = 5.4
        edge = half - VAULT_LEAN * cut / top
        outline = [(0, 0), (side * half, 0), (side * edge, cut), (side * 1.2, cut), (0, cut - 1.4)]
        leaf.shape(p.steel).profile(outline, -.3, .3, axis='z', bevel=.08)
        leaf.shape(p.white).profile([(side * 1.0, .5), (side * (half - .9), .5), (side * (edge - .7), cut - .5), (side * 1.6, cut - .5)],
                                    -.36, -.3, axis='z')
        leaf.shape(p.blue).box((side * .09, (cut - 1.4) / 2, -.34), (.1, cut - 1.5, .06))
        leaf.shape(p.blue).box((side * (half * .55), 2.6, -.38), (half * .5, .09, .04))
        leaf.shape(p.blue).box((side * (half * .55), 1.4, -.38), (.09, 1.3, .04))
        out = (side * (half + .2), 0, 0)
        leaf.tween(signal, [('T', (0, 0, 0), (side * .25, 0, 0), opens * .2), ('T', (side * .25, 0, 0), out, opens * .8)])
    wedge = root.child(name + 'Wedge')
    cut = 5.4
    edge = half - VAULT_LEAN * cut / top
    wedge.shape(p.steel).profile([(-edge, cut), (-1.2, cut), (0, cut - 1.4), (1.2, cut), (edge, cut), (top_half, top), (-top_half, top)],
                                 -.34, .34, axis='z', bevel=.08)
    wedge.shape(p.pale).box((0, cut + 1.3, -.37), (1.0, 1.0, .04), taper=(.2, 1))
    wedge.shape(p.blue).box((0, cut + .35, -.37), (edge * 1.5, .08, .04))
    wedge.tween(signal, [('W', opens * .15), ('T', (0, 0, 0), (0, top - cut + .3, 0), opens * .85)])
    return root


def _vault_bay(node, p):
    """Eight metres of one wall of a corridor (face on +x, the floor's edge at x = 0): it leans in toward the top.
    A white plinth, dark panels with a strip of glyphs at eye height, a bevelled rib at each end, a lit cornice,
    and its half of the ceiling with a slot of light down the middle."""
    steel, white, line, pale, dark = node.shape(p.steel), node.shape(p.white), node.shape(p.blue), node.shape(p.pale), node.shape(p.black)
    lean = VAULT_LEAN / VAULT_TOP
    steel.profile([(-1.6, 0), (0, 0), (VAULT_LEAN, VAULT_TOP), (-1.6, VAULT_TOP)], -4.0, 4.0, axis='z')               # the wall
    white.profile([(-.2, 0), (.42, 0), (.42 + .9 * lean, .9), (.9 * lean - .05, .9)], -4.0, 4.0, axis='z')             # plinth
    line.box((.44 + .5 * lean, .5, 0), (.04, .08, 7.0))
    dark.profile([(1.2 * lean + .06, 1.2), (5.6 * lean + .06, 5.6), (5.6 * lean - .2, 5.6), (1.2 * lean - .2, 1.2)], -3.1, 3.1, axis='z')   # the panel
    for z, wide in ((-2.5, .5), (-1.7, .25), (-1.1, .7), (-.2, .3), (.5, .5), (1.3, .25), (1.9, .6), (2.7, .3)):       # glyphs
        for y, tall in ((2.1, .32), (2.55, .16)):
            if (int(z * 10) + int(y * 10)) % 3:
                line.box((y * lean + .09, y, z), (.04, tall, wide))
    for z in (-3.6, 3.6):                                                                                               # ribs
        white.profile([(.0, .9), (.75, .9), (.55 + 6.4 * lean, 6.4), (VAULT_LEAN + .1, VAULT_TOP), (VAULT_LEAN - .5, VAULT_TOP)],
                      z - .45, z + .45, axis='z', bevel=.12)
        line.box((.5 + 3.5 * lean, 3.6, z), (.05, 3.8, .14), rot=None)
    white.profile([(6.3 * lean - .05, 6.3), (6.3 * lean + .5, 6.5), (7.2 * lean + .5, 7.2), (7.2 * lean - .05, 7.4)], -3.2, 3.2, axis='z')  # cornice
    pale.box((6.85 * lean + .52, 6.85, 0), (.04, .22, 5.6))
    steel.box(((VAULT_LEAN + VAULT_HALF) / 2 - .1, VAULT_TOP + .3, 0), (VAULT_HALF - VAULT_LEAN + .2, .6, 8.0))         # ceiling
    pale.box((VAULT_HALF - .25, VAULT_TOP - .02, 0), (.5, .05, 6.4))
    white.box((VAULT_HALF - 1.6, VAULT_TOP - .1, 0), (1.2, .2, 8.0), taper=(.8, 1))


def _vault_floor(node, p):
    """Eight metres of corridor floor: plates with two channels of light and seams across."""
    node.shape(p.steel).box((0, -.2, 0), (VAULT_HALF * 2 + .2, .4, 8.0))
    for x in (-2.7, 2.7):
        node.shape(p.blue).box((x, .01, 0), (.16, .03, 8.0))
        node.shape(p.white).box((x * 1.45, .01, 0), (.9, .03, 7.4))
    node.shape(p.black).box((0, .01, 0), (3.6, .03, 7.6))
    for z in (-3.9, 0.0, 3.9):
        node.shape(p.white).box((0, .015, z), (5.2, .03, .12))
    node.shape(p.blue).box((0, .02, 2.0), (.9, .03, .9), taper=(.5, .5))


def _ledge(node, p):
    """The mouth of the corridor on the shaft: a frame round the opening, and the floor ending in a lit lip."""
    for side in (-1, 1):
        node.shape(p.steel).profile([(side * VAULT_HALF, -6), (side * (VAULT_HALF + 4.0), -6), (side * (VAULT_HALF + 3.2), 12.5),
                                     (side * (VAULT_HALF - VAULT_LEAN), 12.5), (side * (VAULT_HALF - VAULT_LEAN), VAULT_TOP), (side * VAULT_HALF, 0)],
                                    -.2, 1.6, axis='z', bevel=.3)
        node.shape(p.blue).box((side * (VAULT_HALF + 1.6), 4.0, 1.64), (.14, 7.0, .04))
        node.shape(p.white).box((side * (VAULT_HALF + 1.0), -.6, 1.2), (2.4, 1.2, 1.0), taper=(.8, 1))
    node.shape(p.steel).box((0, VAULT_TOP + 2.0, .7), ((VAULT_HALF - VAULT_LEAN) * 2 + .4, 4.0, 1.8))
    node.shape(p.pale).box((0, VAULT_TOP + .9, 1.64), (2.4, .2, .04))
    node.shape(p.steel).box((0, -3.2, .2), (VAULT_HALF * 2, 6.0, 1.4), taper=(.9, 1))                                  # the floor's end
    node.shape(p.pale).box((0, -.06, .92), (VAULT_HALF * 2 - 1.0, .1, .06))
    node.shape(p.white).box((0, -.9, .92), (BRIDGE_HALF * 2 + 1.2, 1.2, .06), taper=(.7, 1))                           # the bridge's emitter


def _shaft_wall(node, p):
    """Sixteen metres of the shaft's wall (face on +x): dark, tall, with lit tiers above and below the bridge."""
    steel, white, line, pale = node.shape(p.steel), node.shape(p.white), node.shape(p.blue), node.shape(p.pale)
    steel.box((-1.5, -6.0, 0), (3.0, 60.0, 16.0))
    for y in (-14, -9, -4.5, 0.5, 5, 9.5, 14, 19):
        white.box((.25, y, 0), (.9, .7, 16.0), taper=(.5, 1))                       # a gallery at each tier
        (pale if y in (.5, 9.5) else line).box((.74, y - .1, 0), (.04, .16, 13.0))
    for z in (-8, 0):
        steel.profile([(.0, -30), (2.2, -30), (1.2, 2), (2.0, 24), (0, 24)], z - .9 + 4, z + .9 + 4, axis='z', bevel=.2)   # buttresses (x, y)
        line.box((1.4, 3.0, z + 4), (.05, 9.0, .2))
    for z, y in ((-5.5, 2.6), (2.5, 7.2), (6.0, -2.2), (-1.5, -7.0), (5.0, 11.8)):   # lit windows in the galleries
        pale.box((.06, y, z), (.04, 1.0, 1.6))


def _bridge(node, p, length=8.0):
    """Eight metres of the bridge of light: a dark glassy deck, bright edges, rungs of light. It is the lane."""
    node.shape(p.navy).box((0, -.06, length / 2), (BRIDGE_HALF * 2, .08, length))
    for side in (-1, 1):
        node.shape(p.glow).box((side * BRIDGE_HALF, .02, length / 2), (.16, .16, length))
        node.shape(p.blue).box((side * (BRIDGE_HALF - .5), -.01, length / 2), (.06, .02, length))
    for z in (1.0, 3.0, 5.0, 7.0):
        node.shape(p.blue).box((0, -.01, z), (BRIDGE_HALF * 2 - 1.0, .02, .07))
    node.shape(p.glow).box((0, -.3, length / 2), (.5, .06, length))                 # its light, seen from pads below


def _bridge_emitter(node, p):
    """A pair of the bridge's emitters, hanging in the shaft either side of it."""
    for side in (-1, 1):
        x = side * (BRIDGE_HALF + .55)
        node.shape(p.steel).box((x, -.5, 0), (.5, 1.4, .9), taper=(.6, .8))
        node.shape(p.white).box((x, .1, 0), (.34, .2, .6))
        node.shape(p.blue).box((x - side * .27, -.3, 0), (.04, .7, .3))
        node.shape(p.steel).tube((x, -1.2, 0), (x + side * .5, -4.0, 0), .16, .05, sides=5)


def _island(node, p, radius=7.6):
    """The platform half way over, round the pillar of light: an octagon with rings of light, a well for the pillar
    (centre at x = 0 of this model), white piers at its corners below the deck."""
    steel, white, line, pale = node.shape(p.steel), node.shape(p.white), node.shape(p.blue), node.shape(p.pale)
    steel.lathe((0, -1.6, 0), (0, -.02, 0), ((0, radius * .7), (.75, radius), (1, radius)), sides=8)
    steel.lathe((0, -9.0, 0), (0, -1.6, 0), ((0, .8), (1, radius * .7)), sides=8)
    for r, mat in ((radius - .5, pale), (radius - 2.2, line), (3.4, line)):
        for index in range(16):
            a0, a1 = radians(index * 22.5 + 3), radians(index * 22.5 + 19.5)
            mat.plate([(r * cos(a0), .0, r * sin(a0)), (r * cos(a1), .0, r * sin(a1)),
                       ((r - .12) * cos(a1), .0, (r - .12) * sin(a1)), ((r - .12) * cos(a0), .0, (r - .12) * sin(a0))], .04)
    white.lathe((0, -.3, 0), (0, .5, 0), ((0, 2.9), (1, 2.5)), sides=8)             # the well's rim
    for index in range(8):
        angle = radians(index * 45 + 22.5)
        white.box((radius * .93 * cos(angle), -1.0, radius * .93 * sin(angle)), (1.1, 2.0, 1.1), rot=euler(y=-index * 45 - 22.5), taper=(.6, .6))


def _light_pillar(node, p):
    """The pillar of light at the middle of the shaft, with three of the builders' collars round it."""
    node.shape(p.pale).tube((0, -44, 0), (0, 44, 0), 1.5, sides=10)
    for turn in range(5):
        node.shape(p.blue).box((0, 0, 0), (.1, 88.0, .1), rot=euler(y=turn * 72), at=(1.52 * cos(radians(turn * 72)), 0, 1.52 * sin(radians(turn * 72))))
    for y, r in ((-12.0, 2.6), (6.5, 2.4), (15.0, 2.8)):
        node.shape(p.steel).lathe((0, y - .7, 0), (0, y + .7, 0), ((0, r - .3), (.3, r), (.7, r), (1, r - .3)), sides=8)
        node.shape(p.blue).lathe((0, y - .08, 0), (0, y + .08, 0), ((0, r + .03), (1, r + .03)), sides=8)


def _tier_deck(node, p):
    """A deck of the builders hanging in the shaft, to be seen beside the bridge: a slab on a tapering keel."""
    node.shape(p.steel).box((0, -.3, 0), (3.6, .6, 5.0), taper=(1, 1))
    node.shape(p.steel).box((0, -2.2, 0), (2.2, 3.2, 3.0), taper=(.3, .3), rot=euler(z=180), at=(0, -3.8, 0))
    node.shape(p.white).box((0, .03, 0), (2.6, .06, 4.0))
    node.shape(p.blue).box((0, .07, 0), (.14, .04, 3.6))
    for z in (-2.3, 2.3):
        node.shape(p.blue).box((0, -.3, z + (.22 if z > 0 else -.22)), (3.0, .1, .04))
    node.shape(p.white).box((1.5, .9, -1.9), (.3, 1.8, .3), taper=(.6, .6))
    node.shape(p.pale).box((1.5, 1.9, -1.9), (.16, .3, .16))


def vault(world, where):
    """The corridors from the gate to the ledge."""
    start, end = where['vault']
    bays = max(1, round((end - start) / 8.0))
    step = (end - start) / bays
    bay, floor_key = world.model('RingVaultBay', _vault_bay), world.model('RingVaultFloor', _vault_floor)
    for index in range(bays):
        z = start + (index + .5) * step
        for side in (-1, 1):
            world.side(bay, side, VAULT_HALF, z)
        world.put(floor_key, 0, z)
    world.put(world.model('RingLedge', _ledge), 0, end)


def shaft(world, where):
    """The shaft: walls with lit tiers, the bridge (its far part: the near part lights on its cue), the island and
    its pillar of light, decks hanging either side."""
    start, end, island = where['ledge'], where['far_door'], where['island']
    wall = world.model('RingShaftWall', _shaft_wall)
    z = start + 8.0
    while z < end + 8:
        for side in (-1, 1):
            world.side(wall, side, SHAFT_HALF, z)
        z += 16.0
    emitter, deck = world.model('RingBridgeEmitter', _bridge_emitter), world.model('RingTierDeck', _tier_deck)
    index = 0
    z = start + 4.0
    while z < end - 2:
        world.put(emitter, 0, z)
        if abs(z - island) > 11:
            side = -1 if index % 2 == 0 else 1
            world.dress(deck, side * (8.6 + (index % 3) * .5), z + 2.0, 90 * (index % 2), y=(-3.5, 2.5, -1.5, 5.0)[index % 4], radius=3.0)
        index += 1
        z += 8.0
    world.put(world.model('RingIsland', _island), -4.6, island)
    world.put(world.model('RingLightPillar', _light_pillar), -4.6, island)


def bridge_spans(where, lit=4):
    """The bridge in eight-metre spans from the ledge to the far door: [(z, lights on its cue?)]. The first `lit`
    switch on in turn; the rest are there from the start, beyond the fog."""
    start, end = where['ledge'], where['far_door']
    count = int((end - start) // 8) + 1
    return [(start + index * 8.0, index < lit) for index in range(count)]


# ---------------------------------------------------------------- the hall of sentinels and the control room
def _hall_bay(node, p):
    """Eight metres of the hall's wall (face on +x): a leaning column, a recess with a sentinel's cradle lit from
    behind, a gallery above it, and its half of a roof beam."""
    steel, white, line, pale, dark = node.shape(p.steel), node.shape(p.white), node.shape(p.blue), node.shape(p.pale), node.shape(p.black)
    steel.box((-1.2, 5.5, 0), (2.4, 11.0, 8.0))
    steel.profile([(0, 0), (1.5, 0), (1.5, .9), (.6, 6.0), (1.7, 9.6), (1.7, 11.0), (0, 11.0)], -4.0, -2.4, axis='z', bevel=.2)   # column (x, y)
    line.box((0, 0, 0), (.06, 4.4, .2), rot=euler(z=10), at=(1.1, 3.4, -4.02))
    line.box((0, 0, 0), (.06, 4.4, .2), rot=euler(z=10), at=(1.1, 3.4, -2.38))
    white.box((.3, .45, .8), (.6, .9, 6.4))
    line.box((.62, .6, .8), (.04, .08, 5.6))
    dark.box((.06, 3.4, .8), (.06, 4.6, 4.8))                                        # the recess
    pale.box((.1, 3.4, .8), (.04, 3.6, .5))
    for z in (-.9, 2.5):
        white.box((.3, 3.4, z), (.5, 4.8, .3), taper=(.5, 1))
    white.profile([(0, 6.4), (1.1, 6.6), (1.1, 7.3), (0, 7.5)], -2.4, 4.0, axis='z')                                    # gallery
    pale.box((1.12, 6.95, .8), (.04, .2, 5.2))
    steel.box((HALL_HALF / 2 + .4, 10.4, -3.2), (HALL_HALF + .8, 1.0, 1.4), taper=(1, .6))                               # half a roof beam
    pale.box((HALL_HALF / 2 + .4, 9.88, -3.2), (HALL_HALF - 1.6, .05, .22))


def _hall_floor(node, p):
    node.shape(p.steel).box((0, -.2, 0), (HALL_HALF * 2 + .4, .4, 8.0))
    node.shape(p.black).box((0, .01, 0), (4.6, .03, 7.7))
    for x in (-2.9, 2.9):
        node.shape(p.blue).box((x, .012, 0), (.14, .03, 8.0))
    for x in (-5.6, 5.6):
        node.shape(p.white).box((x, .01, 0), (4.6, .03, 7.5))
        node.shape(p.blue).box((x, .02, 0), (1.0, .03, 1.0), taper=(.5, .5), rot=euler(y=45), at=(0, 0, 0))
    for z in (-3.95, 3.95):
        node.shape(p.pale).box((0, .015, z), (HALL_HALF * 2 - 2, .03, .08))


def _conduit(node, p):
    """A conduit of light along the hall's roof, eight metres of it."""
    node.shape(p.steel).tube((0, 0, -4), (0, 0, 4), .5, sides=6)
    node.shape(p.pale).tube((0, -.1, -3.4), (0, -.1, 3.4), .42, sides=6)
    for z in (-4, 0):
        node.shape(p.white).lathe((0, 0, z - .3), (0, 0, z + .3), ((0, .62), (1, .62)), sides=6)


def hall(world, where):
    start, end = where['hall']
    bays = max(1, round((end - start) / 8.0))
    step = (end - start) / bays
    bay, floor_key, conduit = world.model('RingHallBay', _hall_bay), world.model('RingHallFloor', _hall_floor), world.model('RingConduit', _conduit)
    terminal, wreck = world.model('RingTerminal', R.terminal), world.model('RingSentinelWreck', R.sentinel_wreck)
    from .halo_stage import sentinel_lite
    sentinel = world.model('RingSentinelDocked', sentinel_lite)
    for index in range(bays):
        z = start + (index + .5) * step
        for side in (-1, 1):
            world.side(bay, side, HALL_HALF, z)
            if index % 2 == (side > 0):
                world.put(sentinel, side * (HALL_HALF - 1.0), z + .8, y=8.4, yaw=-90 * side)  # one docked here and there above a recess
            world.put(conduit, side * 3.2, z, y=9.3)
        world.put(floor_key, 0, z)
        side = -1 if index % 2 == 0 else 1
        if index % 3 == 0:
            world.dress(terminal, side * 7.2, z - 2.4, 90 * side + 180, radius=1.3)
        if index % 3 == 1:
            world.dress(wreck, -side * 6.9, z + 2.5, 40 * index, radius=1.3)


def _control_wall(node, p):
    """One panel of the control room's round wall (face on +x), 6.4 m wide: tall, leaning out, a lit screen."""
    steel, white, line, amber = node.shape(p.steel), node.shape(p.white), node.shape(p.blue), node.shape(p.amber)
    steel.profile([(-1.6, 0), (0, 0), (-.9, 11.5), (-1.6, 11.5)], -3.3, 3.3, axis='z')
    white.profile([(-.1, 0), (.5, 0), (.4, 1.1), (-.2, 1.1)], -3.3, 3.3, axis='z')
    for z in (-3.0, 3.0):
        white.profile([(0, 1.1), (.6, 1.1), (-.1, 10.5), (-.8, 10.5)], z - .3, z + .3, axis='z', bevel=.08)
        line.box((.1, 5.0, z), (.05, 6.0, .1), rot=euler(z=4.5))
    amber.box((-.3, 4.6, 0), (.05, 2.6, 3.4), rot=euler(z=4.5))
    for y in (3.7, 4.3, 4.9, 5.5):
        steel.box((-.26, y, 0), (.05, .08, 3.4), rot=euler(z=4.5))
    line.box((-.55, 8.2, 0), (.05, .14, 4.8), rot=euler(z=4.5))


def _control_floor(node, p):
    """The control room's floor: a wide dark plate with spokes of light, sixteen metres square."""
    node.shape(p.steel).box((0, -.2, 0), (27.0, .4, 16.0))
    for x in (-8.5, -5.0, 5.0, 8.5):
        node.shape(p.amber if abs(x) < 6 else p.blue).box((x, .01, 0), (.1, .03, 16.0))
    node.shape(p.black).box((0, .01, 0), (4.6, .03, 16.0))


def _control_roof(node, p, radius=12.5):
    """A shallow dome over the control room with a ring of light at its crown."""
    node.shape(p.steel).lathe((0, 11.3, 0), (0, 14.5, 0), ((0, radius + 1.0), (.5, radius * .7), (1, 3.0)), sides=12)
    node.shape(p.amber).lathe((0, 12.9, 0), (0, 13.1, 0), ((0, radius * .68), (1, radius * .68)), sides=12)
    node.shape(p.pale).lathe((0, 14.3, 0), (0, 14.5, 0), ((0, 3.05), (1, 3.05)), sides=12)


def control(world, where, radius=12.5):
    start, end = where['control']
    centre = where['hologram']
    floor_key, wall = world.model('RingControlFloor', _control_floor), world.model('RingControlWall', _control_wall)
    z = start + 8.0
    while z - 8 < end:
        world.put(floor_key, 0, z)
        z += 16.0
    for index in range(12):
        angle = radians(index * 30 + 15)
        x, z = radius * sin(angle), centre - radius * cos(angle)
        if abs(x) < 6.0:                                                             # the way in and the way out
            continue
        world.put(wall, x, z, yaw=index * 30 + 15 + 90 + 180)
    world.put(world.model('RingControlRoof', _control_roof), 0, centre)
    world.put(world.model('RingHoloDais', R.holo_dais), 0, centre, y=.04)
    terminal = world.model('RingTerminal', R.terminal)
    for index in range(8):
        angle = radians(index * 45 + 22.5)
        x, z = 8.6 * sin(angle), centre - 8.6 * cos(angle)
        if abs(x) > 4.0 and index % 2 == 0:
            world.put(terminal, x, z, yaw=index * 45 + 22.5 + 180)


# ---------------------------------------------------------------- 6. the snow canyon
def canyon(world, where, open_right=(0.0, 0.0), stomp=(0.0, 0.0)):
    """`open_right` is the stretch (z from, z to) where the right wall stands back for the walker to walk beside
    the lane; `stomp` the stretch where it stands astride the lane, and both walls give it room."""
    start, end = where['canyon']
    narrow, wide = world.model('RingSnowGround', _snow_ground), world.model('RingSnowGroundWide', _snow_ground_wide)
    crags = [world.model(f'RingIceCrag{v}', R.ice_crag, v) for v in range(2)]
    drifts = [world.model(f'RingSnowDrift{v}', R.snow_drift, v) for v in range(2)]
    rocks = [world.model(f'RingBoulder{v}', R.boulder, v) for v in range(3)]
    wrecks = [world.model(f'RingWreck{v}', U.wreck, v) for v in range(3)]
    cases = [world.model(f'RingSupplyCase{v}', C.supply_case, v) for v in range(2)]
    pine, spire, emitter = world.model('RingPine8', R.pine, 8.0), world.model('RingSpire', R.spire), world.model('RingBeamEmitter', R.beam_emitter)
    comm, shield, pod = world.model('RingCommSpire', C.comm_spire), world.model('RingEnergyShield', C.energy_shield), world.model('RingSupplyPod', U.supply_pod)
    z = start + 8.0
    while z - 8 < end:
        world.put(wide if open_right[0] - 8 < z < open_right[1] + 8 else narrow, 0, z)
        z += 16.0
    index = 0
    z = start + 4.0
    while z < end - 3:
        escape = z > where['escape'] - 10
        for side in (-1, 1):
            opened = side > 0 and open_right[0] < z < open_right[1]
            stomped = stomp[0] < z < stomp[1]
            out = 15.0 if stomped else WALL + .4
            if not opened:                                                           # where the walker walks there is no wall in sight
                detailed = (index + (side > 0)) % 3 == 0
                world.side(crags[(index // 3) % 2] if detailed else world.model('RingWallLiteSnow', _wall_lite, True), side, out, z)
            if stomped and not opened:
                world.dress(drifts[index % 2], side * 13.4, z + 4, 90 + 20 * index, radius=1.2)
                world.dress(drifts[(index + 1) % 2], side * 5.4, z + 2.5, 85 + 10 * index, radius=1.2, scale=.6)   # low, between its feet and the lane
                world.dress(cases[0], side * 4.9, z + 6.5, 90 + 25 * index, radius=1.3)
                if not world.dress(rocks[0], side * 5.0, z + 2.5, 40 * index, radius=.9, scale=.7):
                    world.put(rocks[0], side * 7.4, z + 2.5, yaw=40 * index, scale=.7)
                continue
            pick = (index * 5 + (side > 0) * 3) % 8
            x = side * (8.8 + (pick % 3) * .4)
            if opened:                                                               # low things only: the walker is beyond them
                world.dress(drifts[index % 2], side * 6.9, z + 3, 90 + 20 * index, radius=1.2)
                if pick % 2:
                    world.dress(rocks[index % 3], side * 7.6, z + 6.5, 50 * index, scale=.5, radius=1.2)
            elif pick == 0:
                world.dress(spire if index % 4 == 0 else rocks[2], x + side * .3, z + 4, 55 if side < 0 else 125)
            elif pick == 1:
                world.dress(pine, x + side * .5, z + 4, 31 * index)
            elif pick == 2:
                world.dress(wrecks[index % 3], x - side * .6, z + 4, 60 * index + (180 if side > 0 else 0))
            elif pick == 3:
                world.dress(comm, side * 9.3, z + 4, 90 * side)
            elif pick == 4:
                world.dress(rocks[index % 3], x, z + 4, 55 * index)
                world.dress(drifts[0], x - side * 1.6, z + 5.5, 80, radius=1.2)
            elif pick == 5:
                world.dress(emitter if index % 4 == 1 else rocks[1], x, z + 4, 0 if side < 0 else 180)
            elif pick == 6:
                world.dress(cases[1], x, z + 3.2, 20 * index)
                world.dress(shield, x - side * 1.2, z + 4.6, 90 * side + 180)
            else:
                world.dress(drifts[1], x - side * .8, z + 4, 90 + 15 * index, radius=1.2)
                world.dress(pine, x + side * .9, z + 5.5, 77 * index)
            low = (index + (side > 0) * 2) % 4
            if low == 0:
                world.dress(drifts[index % 2], side * 5.0, z + 1, 90, radius=1.3, scale=.6)
            elif low == 1 and escape:
                world.dress(cases[0], side * 4.7, z + 6, 30 * index, radius=1.2)
            elif low == 2:
                world.dress(cases[0], side * 4.8, z + 6.5, 90 + 25 * index, radius=1.3)
            world.lined(side, z, rocks[1])
        index += 1
        z += 8.0
