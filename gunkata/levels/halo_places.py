"""The places of Ring Assault: ground, architecture and static dressing, one function per place.

The route (z = 3 t): a beach where the lifeboats came down; a canyon the invaders are landing in; a gate in the
cliff and the builders' vault behind it: leaning corridors, a shaft crossed on a bridge of light, a hall of wall
bays, a control room; then out into a snow canyon. Every place lines the route with something every eight metres
inside nine metres of the lane (the fog is close), and keeps tall things out of the columns enemies use.

Conventions (docs/worlds.md): a thing beside the lane has its face on +x and is placed on the left as it is, on the
right with a yaw of 180. The models of machines and landscape are in halo_allies, halo_raiders and halo_relics.
"""
import math
from math import cos, floor, pi, radians, sin

from ..modelkit import Node, euler
from ..obstacle_shells import CENTRES, UNDERSIDE
from . import placement
from . import halo_raiders as C, halo_relics as R, halo_allies as U
from .halo_palette import SPEED, entry
from . import halo_entrances as E

SEA = -11.0                          # the shore: water to the left of this on the beach
WALL = 11.6                          # where the canyon walls stand, either side
VAULT_HALF, VAULT_TOP, VAULT_LEAN = 5.0, 8.5, 1.6     # corridor: half width at the floor, ceiling, how far the walls lean in
BRIDGE_HALF = 2.3                    # the bridge of light is the lane and nothing more
SHAFT_HALF = 13.5                    # the shaft's walls
HALL_HALF = 8.6
GATE_TOP = 10.6                      # nothing of a gate is higher: the ring passes over it
# GUNKATA_HALO_ENTRANCES (gen2): the bridge of light gets galleries either side, out to WING_OUT, so a line of men can
# stand spread beside the lane; the low bars (and the bridge's pylons) become panes of hard light the eye sees through.
WING_OUT = 6.6
PANE = '(DoNotEdit)LiveMat_Glass_RingPane'           # the level's own pack provides both (halo_enemies, with the switch on)
EDGE = '(DoNotEdit)LiveMat_Additive_RingEdge'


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
                if E.ON and level == 0 and len(offset) > 6 and not target['enemySequence'].startswith(('BeatSpawn', '__RobotLand', 'Stationary')):
                    # GUNKATA_HALO_ENTRANCES (gen3): a runner from ahead keeps its own path clear too (5 m back along its
                    # facing): no gatehouse or dressing stands in a line of men coming down the route
                    yaw = math.degrees(2 * math.atan2(offset[4], offset[6]))
                    if abs((yaw - 180 + 180) % 360 - 180) < 30:
                        self.spots.extend((x - math.sin(math.radians(yaw)) * d, z - math.cos(math.radians(yaw)) * d)
                                          for d in (1.5, 3.0, 4.5, 6.0))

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
            for x, dz in ((out, 4.0), (out, 1.5), (out, 6.5), (out - 1.6, 4.0), (out - 1.6, .5), (out - 1.6, 7.5), (out + .6, 4.0)):
                if self.free(side * x, z + dz, 1.2):    # not where somebody runs in or a foot comes down
                    self.put(name, side * x, z + dz, yaw=37 * z, scale=.9)
                    self.dressed.append((side * x, z + dz))
                    return

    def stage(self, root, signal, at, x, z, wake=3.0, yaw=0.0, until=None, y=0.0):
        """An animated prop: its model, where it is placed, when it wakes, and the event that starts it."""
        self.models[root.name] = root
        self.active.append((placement(root.name, x, y, z, yaw), max(0.0, at - wake), until if until is not None else at + 8.0))
        if signal:
            self.events.append((round(at, 4), signal))

    def art(self):
        # Every wait inside a tween script becomes an event of its own on a node of its own (halo_cues): a step after
        # a wait does not land on its moment in the headset, least of all after a restart. Call art() before reading
        # `events`: it adds theirs.
        from .halo_cues import cue_chains
        cue_chains(self)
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
    if style == 'Pane':                                   # GUNKATA_HALO_ENTRANCES (gen3): a pylon of hard light on the bridge,
        glass, edge = node.shape(PANE), node.shape(EDGE)  # seen through: it walls off nothing behind it
        _octagon(glass, 'y', 0, tall, half, half)
        for side in (-1, 1):                              # gen4: only its two upright edges glow, thin
            edge.box((side * (half - .02), tall / 2, -half - proud), (.035, tall, .02))
        return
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
        # Above it, out of reach: a capstone that floats on a seam of light (not on a strut of the bridge: it hid the
        # men in the span portals beyond it).
        if style != 'Strut':
            node.shape(p.pale).box((0, tall + .12, 0), (wide * .5, .24, wide * .5))
            steel.box((0, tall + .52, 0), (wide * 1.25, .56, wide * 1.25), taper=(.55, .55))
            line.box((0, tall + .26, 0), (wide * 1.27, .04, wide * 1.27))
        if style == 'Strut':                              # below the deck: the support carries on down into the shaft
            steel.box((0, -7.0, 0), (wide * .9, 13.6, wide * .9))
            line.box((0, -5.0, -wide * .42), (.08, 9.0, proud))
            node.shape(p.pale).box((0, -.25, 0), (wide * 1.3, .1, wide * 1.3))      # where it passes through the bridge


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
    if style == 'Pane':                                   # GUNKATA_HALO_ENTRANCES (gen2): a bar of hard light, seen through
        glass, edge = node.shape(PANE), node.shape(EDGE)
        _octagon(glass, 'x', -posts + post_wide / 2, posts - post_wide / 2, half_z, half_y, centre=(0, middle))
        for end in ends:
            _octagon(glass, 'y', 0, top, post_wide / 2, half_z, centre=(end * posts, 0))
            edge.box((end * posts - end * (post_wide / 2 - .02), top / 2, front - proud), (.035, top, .02))   # one inner edge glows
        edge.box((0, low + .03, front - proud), (beam - .1, .05, .02))                         # the edge to get under
        return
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
    if E.ON and where['ledge'] <= z < where['far_door']:
        return 'Strut'                                    # GUNKATA_HALO_ENTRANCES (c4): a support of the bridge, out of the shaft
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
                ps = 'Pane' if E.ON and modkit and (style == 'Strut' or obstacle['placement'] == 'Center') else style
                # gen3: the bridge's pylons, and every centre pylon, are panes of hard light (they wall off nothing)
                world.put(world.model(f'ShellRing{ps}Pillar', _pillar_shell, ps, wide), CENTRES[obstacle['placement']], z)
            else:
                bar = 'Pane' if E.ON and modkit else style          # GUNKATA_HALO_ENTRANCES (gen2): bars of hard light
                world.put(world.model(f'ShellRing{bar}{kind}', _bar_shell, bar, kind, modkit), 0.0, z)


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
    """Something under every raised enemy, and under those who stand off the bridge, that footings() did not carry."""
    seen = set()
    carried = getattr(world, 'footings', ())
    for x, y, z in [*world.chart.raised, *world.chart.pads]:
        key = (round(x, 1), round(y, 1), round(z, 1))
        if any(abs(x - a) < .05 and abs(y - b) < .05 and abs(z - c) < .05 for a, b, c, _ in carried):
            continue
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
                    world.dress(spire, side * 9.0, z + 4, 55 if side < 0 else 125, radius=2.6)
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
                world.dress(bike, x, z + 4, 180 + side * 25, radius=2.4)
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
                world.dress(cases[0], side * 6.2, z + 1, 90 + 20 * index, radius=1.3)
            elif low == 2:
                world.dress(shrub, side * 4.9, z + 6, 45 * index, radius=1.0)
            elif low == 3:
                world.dress(rocks[0], side * 7.2, z + 1.5, 40 * index, radius=1.3, scale=.6)
            world.lined(side, z, rocks[1])
        index += 1
        z += 8.0


# ---------------------------------------------------------------- 3. the gate and the vault
def gate(p, name, signal, opens=1.2, half=VAULT_HALF, wall=16.0, shut=10.0, slit=None):
    """A gate of the builders set in a wall: a trapezoid opening `half` wide at the floor, closed by two leaves that
    part along a slanted seam and a wedge above them that lifts. Lines of light run down the frame and the seam.
    Animated: `signal` opens it over `opens` seconds. Nothing is higher than GATE_TOP.

    `shut` seconds after it has opened it closes again in an instant, so a level played again does not start with it
    open (docs/worlds.md, "Set pieces must survive a replay"). That must be once the player is through and out of
    sight of it: the gates part 2.4 to 9 s before the player is at them, and a gate staged with World.stage's default
    `until` (its cue + 8 s) is awake until at least its cue + 13 s. Pass None to leave it open.

    `slit` (Ringfall, C4): the leaves first part a hand's breadth on the cue, a slit of light, and hold it for `slit`
    seconds before opening fully over `opens`. None (the default) opens them in one movement, as before."""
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
        if slit is None:
            leaf.tween(signal, [('T', (0, 0, 0), (side * .25, 0, 0), opens * .2), ('T', (side * .25, 0, 0), out, opens * .8)])
        else:
            leaf.tween(signal, [('T', (0, 0, 0), (side * .25, 0, 0), .25), ('W', max(.05, slit - .25)), ('T', (side * .25, 0, 0), out, opens),
                                ('W', 9.0), ('T', out, (0, 0, 0), .01)])      # shut once the player is through (a replay)
    wedge = root.child(name + 'Wedge')
    cut = 5.4
    edge = half - VAULT_LEAN * cut / top
    wedge.shape(p.steel).profile([(-edge, cut), (-1.2, cut), (0, cut - 1.4), (1.2, cut), (edge, cut), (top_half, top), (-top_half, top)],
                                 -.34, .34, axis='z', bevel=.08)
    wedge.shape(p.pale).box((0, cut + 1.3, -.37), (1.0, 1.0, .04), taper=(.2, 1))
    wedge.shape(p.blue).box((0, cut + .35, -.37), (edge * 1.5, .08, .04))
    if slit is None:
        wedge.tween(signal, [('W', opens * .15), ('T', (0, 0, 0), (0, top - cut + .3, 0), opens * .85)])
    else:
        wedge.tween(signal, [('W', slit + opens * .15), ('T', (0, 0, 0), (0, top - cut + .3, 0), opens * .85),
                             ('W', 9.0), ('T', (0, top - cut + .3, 0), (0, 0, 0), .01)])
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


def _wing(node, p, length=8.0, sides=(-1, 1)):
    """GUNKATA_HALO_ENTRANCES (gen2): eight metres of the galleries either side of the bridge of light: a darker deck from
    the bridge's edge out to WING_OUT, a step below it, with seams of light across and a lit kerb at its outer edge.
    Nothing on it stands above the kerb (8 cm): men stand and run on it in plain view."""
    steel, line, pale = node.shape(p.steel), node.shape(p.blue), node.shape(p.pale)
    for side in sides:
        inner, outer = BRIDGE_HALF + .12, WING_OUT
        mid, wide = side * (inner + outer) / 2, outer - inner
        steel.box((mid, -.07, length / 2), (wide, .1, length))                                       # gunmetal: the lane stays the light
        steel.box((mid, -.45, length / 2), (wide * .8, .6, length - .4), taper=(.6, 1))                 # its keel
        steel.box((side * (outer - .1), .0, length / 2), (.2, .16, length))                             # the kerb
        line.box((side * (outer - .22), .085, length / 2), (.04, .02, length))
        for z in (1.0, 5.0):
            line.box((mid, -.015, z), (wide - .4, .02, .06))
        pale.box((side * (inner + .05), -.02, length / 2), (.06, .02, length))
        steel.box((side * (outer - 1.0), -2.6, length / 2), (.6, 4.4, .6), taper=(.4, .4))              # a hanger under it


def _housing(node, p):
    """GUNKATA_HALO_ENTRANCES (gen2): a bulkhead of the builders at the outer edge of a gallery (face on +x): a slab 3 m
    tall with a dark door in its face, the door's seam lit. Men on the gallery step out of it."""
    steel, white, line, black = node.shape(p.steel), node.shape(p.white), node.shape(p.blue), node.shape(p.black)
    steel.box((-.5, 1.6, 0), (1.0, 3.2, 2.6), taper=(.8, .9))
    white.box((-.5, .2, 0), (1.1, .4, 2.7))
    black.box((.02, 1.25, 0), (.06, 2.3, 1.1))
    line.box((.04, 2.6, 0), (.04, .06, .9))
    line.box((.0, 3.0, 0), (.04, .06, 2.4))


def _shaft_rib(node, p):
    """GUNKATA_HALO_ENTRANCES (c4): a rib of light up the shaft's wall (face on +x), from far below to far above, so the
    crossing's speed reads against the wall."""
    node.shape(p.glow).box((.3, 2.0, 0), (.14, 44.0, .22))
    node.shape(p.pale).box((.32, 2.0, 0), (.06, 44.0, .5))


def _shaft_cross(node, p):
    """GUNKATA_HALO_ENTRANCES (c4): two bridges of the builders across the whole shaft, one far above the lane and one far
    below it: the drop under the player, and the height above him."""
    for y in (16.0, -12.0):
        node.shape(p.steel).box((0, y, 0), (SHAFT_HALF * 2, 1.1, 3.0), taper=(1, .7))
        node.shape(p.glow).box((0, y - .58, -1.52), (SHAFT_HALF * 2 - 1.0, .1, .06))
        node.shape(p.blue).box((0, y + .58, 0), (SHAFT_HALF * 2 - 2.0, .06, .3))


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
            world.dress(deck, side * (10.4 + (index % 3) * .5), z + 2.0, 90 * (index % 2), y=(-3.5, 1.5, -1.5, 2.5)[index % 4], radius=3.0)   # clear of the escorts' band
        index += 1
        z += 8.0
    world.put(world.model('RingIsland', _island), -4.6, island)
    world.put(world.model('RingLightPillar', _light_pillar), -4.6, island)
    if E.ON:                                    # GUNKATA_HALO_ENTRANCES (gen2): galleries either side of the bridge, bulkheads on them
        both, right = world.model('RingWing', _wing), world.model('RingWingRight', _wing, sides=(1,))
        sights = _sights(world.chart)
        housing = world.model('RingHousing', _housing)
        z, index = start + .5, 0
        while z < end - 3.0:
            world.put(right if abs(z + 4.0 - island) < 9.0 else both, 0, z)   # the island is the floor on the left there
            for side in (-1, 1):
                zh = z + 4.0 + side * 2.0
                if side < 0 and abs(zh - island) < 10.0:
                    continue
                box = (tuple(sorted((side * (WING_OUT + .05), side * (WING_OUT + 1.1)))), (0.0, 3.3), (zh - 1.4, zh + 1.4))
                if not _blocks(sights, box) and world.free(side * (WING_OUT + .5), zh, 1.0):
                    world.put(housing, side * (WING_OUT + .05), zh, yaw=0 if side < 0 else 180)
            index += 1
            z += 8.0
    if E.ON:                                    # GUNKATA_HALO_ENTRANCES (c4): ribs of light up the walls, bridges far above and below
        rib, cross = world.model('RingShaftRib', _shaft_rib), world.model('RingShaftCross', _shaft_cross)
        z = start + 6.0
        while z < end - 2:
            for side in (-1, 1):
                world.side(rib, side, SHAFT_HALF, z)
            z += 6.0
        z = start + 14.0
        while z < end - 6:
            world.put(cross, 0, z)
            z += 24.0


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
def _ruin(node, p, snow=True):
    """A broken stump of one of the builders' pylons, chest high, sheared at a slant (face on +x): something to stand
    by and step out from beside the lane, and a reminder of the bridges that fell here."""
    steel, white, line = node.shape(p.steel), node.shape(p.white), node.shape(p.blue)
    steel.box((0, .85, 0), (1.3, 1.7, 1.6), taper=(.8, .85), top_shift=(-.1, .15))
    steel.box((-.1, 1.85, .1), (1.0, .5, 1.3), taper=(.4, .6), top_shift=(-.2, .25))
    white.box((0, .2, 0), (1.5, .4, 1.8))
    line.box((.66, 1.0, 0), (.04, 1.1, .08))
    if snow:
        white.box((-.05, 2.12, .2), (.7, .12, .8))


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
    ruin = world.model('RingRuin', _ruin)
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
                world.dress(cases[0], side * 6.2, z + 6.5, 90 + 25 * index, radius=1.3)
                if not world.dress(rocks[0], side * 6.0, z + 2.5, 40 * index, radius=.9, scale=.7):
                    if not world.dress(rocks[0], side * 7.4, z + 2.5, 40 * index, radius=1.2, scale=.7):
                        world.dress(rocks[0], side * 8.6, z + 1.0, 40 * index, radius=1.0, scale=.7)
                for u, dz in ((6.4, 0.0), (6.4, 5.0), (6.4, 3.6), (7.4, 6.4), (5.8, 7.4), (6.0, 1.2), (7.2, 2.2)):
                    if world.dress(ruin, side * u, z + dz, 0 if side < 0 else 180, radius=1.1):
                        break
                world.lined(side, z, rocks[1])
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
                world.dress(cases[0], side * 6.2, z + 6, 30 * index, radius=1.2)
            elif low == 2:
                world.dress(cases[0], side * 6.2, z + 6.5, 90 + 25 * index, radius=1.3)
            elif not opened:
                world.dress(ruin, side * 6.4, z + 3.0, 0 if side < 0 else 180, radius=1.4)
            world.lined(side, z, rocks[1])
        index += 1
        z += 8.0


# ---------------------------------------------------------------- footings: the builders' bridges, ledges and towers
# Every raised Covenant stands on the ring's own architecture (docs/layout.md, "Raised enemies stand on
# architecture"): a bridge of the builders across the canyon or the corridor (in the shaft and the hall a bridge of hard
# light between two emitters), a ledge on the canyon wall or the shaft wall with a buttress under it, a balcony of the
# hall, or the roof of one of the builders' towers. The structure is built where the chart puts the figure: footings()
# reads chart.raised and chart.pads, so a chart edit moves its architecture with it. A pad (pads()) is left only where
# nothing can be built: over the lane where a carrier hovers.
SPAN_INNER = 3.8         # a figure nearer the middle than this stands on a bridge across the route
FIN_OUT = (1.1, 2.1)     # a builders' fin rises behind a figure on a ledge, this far further out: the wall it stands against
PYLON = 1.8              # width (x) of the pylon that carries a bridge where there is no wall to rest it on


def _fin(steel, white, line, side, x, y, z0, z1, tall=3.2):
    """A fin of the builders standing on a deck behind a figure (x is its lane face): tapered, a seam of light up
    its lane face, a pale cap. Nothing of it is between the lane and the figure."""
    wide = FIN_OUT[1] - FIN_OUT[0]
    centre = x + side * wide / 2
    steel.box((centre, y + tall / 2, (z0 + z1) / 2), (wide, tall, z1 - z0), taper=(.45, .7), top_shift=(side * .25, 0))
    white.box((centre - side * .05, y + .2, (z0 + z1) / 2), (wide + .12, .4, z1 - z0 + .12))
    line.box((x + side * .04, y + tall * .5, (z0 + z1) / 2), (.04, tall * .7, .08))


def _tower(steel, white, line, pale, x, y, zc, tall=3.0):
    """A tower of the builders on a bridge deck, beside the middle of the route (x its centre)."""
    steel.box((x, y + tall / 2, zc), (1.1, tall, 1.0), taper=(.5, .7))
    white.box((x, y + .15, zc), (1.3, .3, 1.2))
    pale.box((x, y + tall + .06, zc), (.3, .12, .3))
    line.box((x - (.5 if x > 0 else -.5) * .8, y + tall * .45, zc), (.04, tall * .6, .08))


def _pylon(steel, white, line, x0, x1, top, z0, z1):
    """A pylon of the builders from the ground to a deck's underside: tapered, white footing, a seam on its lane face."""
    side = 1 if x0 > 0 else -1
    inner = min(abs(x0), abs(x1)) * side
    steel.box(((x0 + x1) / 2, top / 2, (z0 + z1) / 2), (abs(x1 - x0), top, z1 - z0), taper=(.8, .85), top_shift=(side * .1, 0))
    white.box(((x0 + x1) / 2, .3, (z0 + z1) / 2), (abs(x1 - x0) + .2, .6, z1 - z0 + .2))
    line.box((inner + side * .12, top * .5, (z0 + z1) / 2), (.04, top * .7, .1))


def _span(node, p, x0, x1, y, z0, z1, style, pylons=(), towers=(), anchor=None, posts=(), portals=()):
    """A bridge across the route at height y (its top; the figures' feet), from x0 to x1, its near edge at z0 and its
    back at z1 (the figures' feet are at z = 0). `pylons` are the ends with no wall to rest on: (x0 of the pylon, x1);
    `towers` the x of towers on the deck. Stone: the builders' silver plate with a seam of light along its near face,
    the keel only outside the lane, so the underside over the lane is at y - 0.3. Light: a deck of hard light, dark and
    glassy with bright edges, between two emitters, like the bridge of light itself."""
    steel, white, line, pale = node.shape(p.steel), node.shape(p.white), node.shape(p.blue), node.shape(p.pale)
    mid, wide, zc, deep = (x0 + x1) / 2, x1 - x0, (z0 + z1) / 2, z1 - z0
    if style == 'light':
        node.shape(p.navy).box((mid, y - .07, zc), (wide, .14, deep))
        for z in (z0 + .06, z1 - .06):
            node.shape(p.glow).box((mid, y - .03, z), (wide, .12, .12))
        line.box((mid, y - .002, zc), (wide - .6, .02, .08))
        for x, s in ((x0, 1), (x1, -1)):
            if anchor is None or abs(x - anchor) < .01:                      # the emitter it is projected from
                steel.box((x + s * .5, y - .3, zc), (1.0, 1.4, deep + .6), taper=(.7, .8))
                pale.box((x + s * 1.02, y - .1, zc), (.04, .2, deep))
            else:                                                            # its open end: a bright edge
                node.shape(p.glow).box((x, y - .03, zc), (.12, .12, deep))
    else:
        steel.box((mid, y - .15, zc), (wide, .3, deep))
        white.box((mid, y - .002, zc + .15), (wide - .8, .02, deep - .9))
        line.box((mid, y - .17, z0 - .006), (wide - .6, .06, .02))
        pale.box((mid, y - .005, z0 + .2), (wide - .6, .02, .05))
        for a, b in ((x0, min(x1, -2.8)), (max(x0, 2.8), x1)):               # the keel, outside the lane only
            if b - a > .6:
                steel.box(((a + b) / 2, y - .6, zc + .25), (b - a, .6, deep * .5))
                line.box(((a + b) / 2, y - .62, z0 + deep * .25 + .25 - .01), (b - a - .4, .04, .02))
        if anchor is not None:                                               # the open end: a bright edge, and its brace
            lip = x0 if abs(x1 - anchor) < .01 else x1
            pale.box((lip, y - .15, zc), (.05, .2, deep - .2))
            root, s = anchor, (1 if anchor > 0 else -1)
            steel.profile([(root, y - .3), (root - s * min(4.0, abs(root - lip) * .6), y - .3), (root, max(.5, y - 3.2))],
                          zc + .1, zc + .4, axis='z')
    for a, b in pylons:
        _pylon(steel, white, line, a, b, y - .3, z0 - .3, z1 + .3)
    for x in towers:
        _tower(steel, white, line, pale, x, y, zc + .2)
    for x, z in posts:                       # an emitter post of the builders beside a figure, on the wall side of it
        steel.box((x, y + .9, z), (1.0, 1.8, 1.0), taper=(.55, .55))
        white.box((x, y + .12, z), (1.15, .24, 1.15))
        line.box((x, y + 1.0, z - .38), (.06, 1.1, .04))
        pale.box((x, y + 1.86, z), (.22, .12, .22))
    for x_post, x_fig, z in portals:          # GUNKATA_HALO_ENTRANCES: a lintel from the post over the figure
        if x_post == 'back':
            E.back_portal(steel, white, line, x_fig, y, z)
        else:
            E.portal(steel, line, x_post, x_fig, y, z)


def _shelf(node, p, side, x_in, x_out, y, z0, z1, under='buttress', fin=True, style='stone'):
    """A ledge on the `side` of the route (x_in its lip, x_out where it meets the wall or the end of its tower), top at
    y, near edge z0, back z1. `under`: 'buttress' (a sloped brace back to the wall, its foot high enough for a runner
    to pass under it near the lane), 'tower' (the ledge is the roof of a tower of the builders standing on the ground,
    with a doorway in its lane face), or None (cantilevered from the wall). `fin`: a fin rises behind the figure."""
    steel, white, line, pale = node.shape(p.steel), node.shape(p.white), node.shape(p.blue), node.shape(p.pale)
    a, b = side * x_in, side * x_out
    zc, deep = (z0 + z1) / 2, z1 - z0
    deck = node.shape(p.navy) if style == 'light' else steel
    deck.box(((a + b) / 2, y - .15, zc), (abs(b - a), .3, deep))
    line.box((a - side * .006, y - .15, zc), (.02, .06, deep - .3))
    pale.box((a + side * .2, y - .005, zc), (.05, .02, deep - .3))
    if style != 'light':
        white.box(((a + b) / 2 + side * .3, y - .002, zc), (abs(b - a) - .8, .02, deep - .6))
    if under == 'buttress':
        foot = max(0.0, y - 3.4)
        steel.profile([(b, y - .3), (a + side * .7, y - .3), (b, foot)], -.25 + zc + .3, .25 + zc + .3, axis='z')
        line.profile([(b - side * .3, y - .55), (a + side * 1.6, y - .45), (b - side * .3, foot + .9)], zc + .54, zc + .58, axis='z')
    elif under and under[0] == 'tower':
        inset, top = .15, y - .3
        a2 = a + side * under[1]                                         # the tower's lane face; the ledge may overhang it
        steel.box(((a2 + b) / 2, top / 2, zc), (abs(b - a2) - inset, top, deep - inset), taper=(.92, .92))
        white.box(((a2 + b) / 2, .3, zc), (abs(b - a2) + .1, .6, deep + .1))
        door = min(2.4, top - .6)
        node.shape(p.black).box((a2 + side * (inset / 2 - .03), door / 2, zc), (.06, door, 1.1), taper=(1, .25))
        line.box((a2 + side * (inset / 2 - .05), door + .25, zc), (.04, .06, .7))
        for y0 in range(4, int(top) - 1, 4):                             # a band of light at every storey
            line.box((a2 + side * (inset / 2 - .05), y0 - .5, zc), (.04, .06, deep - .5))
    if fin:
        _fin(steel, white, line, side, a + side * FIN_OUT[0], y, z0 + .3, z1 - .1)
        if fin == 'door':                    # GUNKATA_HALO_ENTRANCES: the figure steps out of a door in the fin
            E.fin_door(steel, white, line, node.shape(p.black), side, x_in, y, -.75, .75, FIN_OUT)


def _free_box(world, x0, x1, z0, z1, step=.7, radius=.9):
    """Nobody stands, runs in or walks within this rectangle of ground."""
    x, ok = min(x0, x1), True
    while ok and x <= max(x0, x1) + 1e-6:
        z = z0
        while ok and z <= z1 + 1e-6:
            ok = world.free(x, z, radius)
            z += step
        x += step
    return ok


def _place_of(where, z):
    for name in ('vault', 'hall', 'control'):
        a, b = where[name]
        if a <= z < b:
            return name
    if where['ledge'] <= z < where['far_door']:
        return 'shaft'
    if where['landing'][0] <= z < where['landing'][1]:
        return 'landing'
    if z >= where['canyon'][0]:
        return 'canyon'
    return 'beach'


def _sights(chart):
    """(eye z, (x, y, z)) for every enemy the player has to see: where the eye is as it appears and half a second
    later, and where it stands (the head, chest and knees are tested above its feet)."""
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    found = []
    for seconds, row in chart.rows.items():
        for target in row['targets']:
            if target['enemyType'] in ('Shield', 'FlyingBomb', 'Mounted Enemy'):
                continue
            col, level = (int(v) for v in target['placement'].split(','))
            off = [float(v) for v in target['enemyOffset'].split(',')]
            spot = (col * 3 + off[0], level * 4 + off[1], seconds * SPEED + reach[target['distance']] + off[2])
            found += [(seconds * SPEED, spot), (seconds * SPEED + 1.5, spot)]
    return found


def _blocks(sights, box, skip=()):
    """How many sight lines (eye at 1.6 m on the lane's middle, to a figure's knees, chest and head) pass through
    `box` ((x0, x1), (y0, y1), (z0, z1)), leaving out the figures in `skip`."""
    (x0, x1), (y0, y1), (z0, z1) = box
    x0, x1, y0, y1, z0, z1 = x0 - .1, x1 + .1, y0 - .1, y1 + .1, z0 - .1, z1 + .1      # a margin: the checks see more
    count = 0
    for eye, (x, y, z) in sights:
        if not eye < z0 < z or any(abs(x - a) < .05 and abs(z - c) < .05 for a, _, c in skip):
            continue
        for h, lean in ((.1, 0.0), (.6, 0.0), (1.2, 0.0), (1.7, 0.0), (1.2, -.3), (1.2, .3)):
            lo, hi = 0.0, 1.0
            for a, b, e, t in ((lean, x, x0, x1), (1.5, y + h, y0, y1), (eye, z, z0, z1)):
                d = b - a
                if abs(d) < 1e-9:
                    if not e <= a <= t:
                        lo, hi = 1.0, 0.0
                    continue
                u, v = sorted(((e - a) / d, (t - a) / d))
                lo, hi = max(lo, u), min(hi, v)
            count += lo < hi
    return count


def _gatehouse(node, p, side):
    """A gatehouse of the builders beside the route (centred on x = 0 of the model), with a doorway right through it
    across the route: whoever runs in from this side starts in its passage, out of sight, and comes out of the door.
    Sloped walls, a white plinth, a seam of light over the door; 2.4 m across (x), 2.8 m along the route, 3.4 m tall."""
    steel, white, line, pale, dark = node.shape(p.steel), node.shape(p.white), node.shape(p.blue), node.shape(p.pale), node.shape(p.black)
    for z0, z1 in ((-1.4, -.65), (.65, 1.4)):                                # the two halves either side of the passage
        steel.box((0, 1.6, (z0 + z1) / 2), (2.4, 3.2, z1 - z0), taper=(.8, .85))
        white.box((0, .2, (z0 + z1) / 2), (2.6, .4, z1 - z0 + .1))
    steel.box((0, 3.0, 0), (2.2, .8, 2.8), taper=(.7, .8))                     # the lintel and roof over the passage
    pale.box((0, 3.45, 0), (.5, .1, .5))
    for face in (-1, 1):                                                       # a seam of light over each mouth
        line.box((face * 1.21, 2.5, 0), (.04, .06, 1.2))
    for z in (-.67, .67):                                                      # the passage's walls in shadow
        dark.box((0, 1.2, z), (2.3, 2.4, .02))
    dark.box((0, 2.59, 0), (2.3, .02, 1.3))
    line.box((-side * 1.0, 1.7, -1.42), (.06, 2.2, .04))


def gatehouses(world, where, walls):
    """A gatehouse wherever somebody runs in from the side in the landing zone or the canyon and the ground is free:
    the runner comes out of its door (docs/layout.md, "How enemies enter": A, run out from behind cover)."""
    chart, p = world.chart, world.p
    sights = _sights(chart)
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    placed = []
    for seconds, row in sorted(chart.rows.items()):
        for target in row['targets']:
            col, level = (int(v) for v in target['placement'].split(','))
            if target['enemyType'] in ('Shield', 'FlyingBomb', 'Mounted Enemy') or level or not col or \
                    target['enemySequence'].startswith(('BeatSpawn', '__RobotLand')):
                continue
            off = [float(v) for v in target['enemyOffset'].split(',')]
            side = 1 if col > 0 else -1
            x, z = col * 3 + off[0] + side * 5.0, seconds * SPEED + reach[target['distance']] + off[2]
            yaw = math.degrees(2 * math.atan2(off[4], off[6]))
            turn = 0.0
            if E.ON and min(abs((yaw - a + 180) % 360 - 180) for a in (90, 270)) > 10:
                # GUNKATA_HALO_ENTRANCES: a diagonal runner (docs: it comes at the player from ahead and to the side)
                # starts 5 m back along its facing: the doorway stands there, turned to the run, outside the lane
                x0, z0 = col * 3 + off[0], seconds * SPEED + reach[target['distance']] + off[2]
                x, z = x0 - 5.0 * math.sin(math.radians(yaw)), z0 - 5.0 * math.cos(math.radians(yaw))
                turn = yaw - 90.0
                if abs(x) - 1.4 < 2.3:
                    continue                                                   # it would stand in the lane: it runs in the open
            if _place_of(where, z) not in ('landing', 'canyon') or any(abs(z - c) < 4.0 and a * side > 0 for a, c in placed):
                continue
            wall = walls(side, z)
            if wall is not None and abs(x) + 1.2 > wall + .6:
                x = side * (wall - .6)                                         # set into the foot of the wall
            mine = {(round(x - side * d, 2), round(z, 2)) for d in (0.0, 2.0, 3.5, 5.0)}
            others = [s for s in world.spots if (round(s[0], 2), round(s[1], 2)) not in mine]
            spots, world.spots = world.spots, others
            free = _free_box(world, x - 1.2, x + 1.2, z - 1.4, z + 1.4, step=.6, radius=.7)
            world.spots = spots
            if not free or _blocks(sights, ((x - 1.2, x + 1.2), (0.0, 3.4), (z - 1.4, z + 1.4)), [(col * 3 + off[0], 0, z)]):
                continue
            name = world.model(f'RingGatehouse{"L" if side < 0 else "R"}', _gatehouse, side)
            world.put(name, x, z, yaw=turn)
            placed.append((x, z))
            world.spots += [(x + dx, z + dz) for dx in (-1.0, 0.0, 1.0) for dz in (-1.2, 1.2)]
    return placed


def footings(world, where, walls, keep_clear=()):
    """Build what every raised enemy stands on (see the head of this section). `walls(side, z)` is the x of the wall
    on that side at z in the landing zone and the canyon, or None where it stands back; `keep_clear` are (z0, z1)
    stretches where nothing may cross the route (a carrier hovers there). Records each figure it carries in
    world.footings as (x, y, z, model); call it before the places are dressed, so the dressing keeps clear of it."""
    chart, p = world.chart, world.p
    figures = sorted({(round(x, 2), round(y, 2), round(z, 2)) for x, y, z in [*chart.raised, *chart.pads]}, key=lambda f: f[2])
    world.footings = []
    sights = _sights(chart)
    # The raised stand on nothing at ground level: their own spots do not keep a tower off the ground under them.
    aloft = [(x, z) for x, _, z in figures]
    ground = [(a, b) for a, b in world.spots if not any(abs(a - x) < .06 and abs(b - z) < .06 for x, z in aloft)]
    everyone, world.spots = world.spots, ground
    taken = []                                                           # (z0, z1) of ground a structure stands on
    # Bridges: the figures nearer the middle, grouped by height and depth.
    groups = []
    for x, y, z in figures:
        place = _place_of(where, z)
        if place in ('beach', 'control') or (abs(x) >= SPAN_INNER and place != 'vault'):
            continue
        if place in ('landing', 'canyon') and any(a <= z <= b for a, b in keep_clear):
            continue
        for group in groups:
            if group['place'] == place and abs(group['y'] - y) < .3 and z - group['z'][0] < 2.0 and z - group['z'][-1] < 1.3:
                group['z'].append(z)
                group['x'].append(x)
                break
        else:
            groups.append({'place': place, 'y': y, 'z': [z], 'x': [x]})
    decks = []                                                           # (place, y, z0, z1) of every bridge, in the world
    def bridge(index, group):
        """A jetty of the builders from one side of the route out to its figures, one for each side they stand on:
        never a deck across the whole view, which would hide everyone standing at its height beyond it (a span's
        two halves stand drawn back, the gap between them over the lane)."""
        place, y = group['place'], group['y']
        base = min(group['z'])
        z0, z1 = -.5, max(group['z']) - base + .7
        style = 'light' if place in ('shaft', 'hall') else 'stone'
        halves = {}
        for x, z in zip(group['x'], group['z']):
            halves.setdefault(1 if x > 0 else -1, []).append((x, z))
        for near, members in sorted(halves.items()):
            # It reaches out from the wall on the figures' own side, or across from the far wall to just past them:
            # whichever hides fewer of the enemies beyond it.
            choices = []
            for side in (near, -near):
                lip = near * (min(near * x for x, _ in members) - .6) if side == near else near * (max(near * x for x, _ in members) + .6)
                box = (tuple(sorted((lip, side * 14.0))), (y - .9, y), (base + z0, base + z1))
                choices.append((_blocks(sights, box, [(x, 0, z) for x, z in members]), side != near, side, lip))
            _, _, side, lip = min(choices)
            pylons, towers = [], []
            if place == 'vault':
                end = side * (VAULT_HALF - VAULT_LEAN * y / VAULT_TOP + .3)
            elif place == 'shaft':
                end = side * SHAFT_HALF
            elif place == 'hall':
                end = side * HALL_HALF
            else:
                wall = walls(side, base)
                if wall is not None:
                    end = side * (wall + .4)
                else:
                    for inner in (8.8, 10.2, 11.4):
                        if _free_box(world, side * inner, side * (inner + PYLON), base - 1.0, base + z1 + .4):
                            break
                    pylons.append((side * inner, side * (inner + PYLON)))
                    end = side * (inner + PYLON / 2)
                tower = ((side * 4.4, side * 5.6) if side > 0 else (side * 5.6, side * 4.4), (y, y + 3.0), (base - .3, base + .7))
                if side == near and max(side * x for x, _ in members) < 3.2 and not _blocks(sights, tower):
                    towers.append(side * 5.0)                            # a tower of the builders on its root
            x0, x1 = sorted((lip, end))
            posts, portals = [], []                                      # a post beside each figure, unless it hides somebody
            for x, z in members:
                xc = x + (1.6 if end > x else -1.6)
                if x0 + .5 < xc < x1 - .5 and abs(xc) < 4.6 and not any(abs(xc - a) < 1.2 for a in towers) and \
                        not _blocks(sights, ((xc - .5, xc + .5), (y, y + 1.8), (z - .3, z + .7)), [(m, 0, n) for m, n in members]):
                    posts.append((xc, z - base + .2))
                    lo, hi = sorted((x - (.35 if xc > x else -.35), xc))
                    if E.ON and not _blocks(sights, ((lo, hi), (y + E.HOOD[0], y + E.HOOD[1]), (z - .45, z + .45)),
                                            [(m, 0, n) for m, n in members]) and \
                            not _blocks(sights, ((xc - .25, xc + .25), (y + 1.8, y + E.HOOD[1]), (z - .05, z + .45)),
                                        [(m, 0, n) for m, n in members]):
                        portals.append((xc, x, z - base + .2))
                elif E.ON and z - base + 1.2 <= z1 - .2:                 # no room beside it: a post behind it, a hood over it
                    them = [(m, 0, n) for m, n in members]
                    if not _blocks(sights, ((x - .3, x + .3), (y, y + E.HOOD[1]), (z + .65, z + 1.15)), them) and \
                            not _blocks(sights, ((x - .45, x + .45), (y + E.HOOD[0], y + E.HOOD[1]), (z - .45, z + 1.15)), them):
                        portals.append(('back', x, z - base + .2))
            name = f'RingSpan{index}{"L" if near < 0 else "R"}'
            world.models[name] = Node(name)
            _span(world.models[name], p, x0, x1, y, z0, z1, style, pylons, towers, anchor=end, posts=posts, portals=portals)
            world.put(name, 0, base)
            decks.append((place, y, base + z0, base + z1, x0, x1))
            for x, z in members:
                world.footings.append((x, y, z, name))
            if style == 'stone':
                for x in range(int(x0), int(x1) + 1):
                    world.spots.append((float(x), base + .3))            # tall dressing keeps out from under the deck
            taken.append((base + z0, base + z1))

    for index, group in enumerate(groups):
        bridge(index, group)
    # Ledges, balconies and towers for the figures out wide.
    index, more = 0, len(groups)
    for x, y, z in figures:
        if any(abs(x - fx) < .05 and abs(y - fy) < .05 and abs(z - fz) < .05 for fx, fy, fz, _ in world.footings):
            continue
        place = _place_of(where, z)
        if place in ('beach', 'control', 'vault') or abs(x) < SPAN_INNER:
            continue
        if any(pl == place and abs(dy - y) < .3 and z0 + .2 <= z <= z1 - .3 and xa + .3 <= x <= xb - .3 for pl, dy, z0, z1, xa, xb in decks):
            name = next(n for fx, fy, fz, n in world.footings if abs(fy - y) < .3 and abs(fz - z) < 2.5)
            world.footings.append((x, y, z, name))                       # it stands on the end of a bridge already there
            continue
        side = 1 if x > 0 else -1
        x_in = abs(x) - .5
        z0, z1 = -.8, 1.4
        style, under, fin = 'stone', 'buttress', True
        if place == 'shaft':
            # no fin up in the escorts' band; gen6 (E.ON): a fin and its door beside a high figure too, so it does not
            # appear out of nothing on a bare ledge
            x_out, fin, style = SHAFT_HALF + .3, y < 2.0 or E.ON, 'stone'
        elif place == 'hall':
            x_out, under = HALL_HALF + .3, None
        else:
            wall = walls(side, z)
            # A tower of the builders under the ledge where the ground is free (set back up to 1.6 m, the ledge
            # cantilevered out to the figure), else a ledge on the wall, else nothing: pads() gives it a pad.
            back = next((d for d in (0.0, .8, 1.6) if _free_box(world, side * (x_in + d - .2), side * (x_in + d + 3.0),
                                                                  z + z0 - .3, z + z1 + .3)), None)
            if back is not None and (wall is None or y < 5.0):
                x_out, under = x_in + back + 2.8, ('tower', back)
            elif wall is not None:
                x_out = wall + .4
                if not _free_box(world, side * (x_in + 1.0), side * wall, z + z0, z + z1):
                    under = None
            elif not any(a <= z <= b for a, b in keep_clear):
                bridge(more, {'place': place, 'y': y, 'z': [z], 'x': [x]})   # nothing beside the route: a bridge to it
                more += 1
                continue
            else:
                continue
        if fin:                                                          # no fin where it would hide somebody beyond it
            u0, u1 = sorted((side * (x_in + FIN_OUT[0]), side * (x_in + FIN_OUT[1])))
            fin = not _blocks(sights, ((u0, u1), (y, y + 3.2), (z + z0 + .3, z + z1 - .1)), [(x, 0, z)])
            if fin and E.ON:                                             # and its door's hood, unless that hides somebody
                h0, h1 = sorted((side * (x_in + .1), side * (x_in + FIN_OUT[0])))
                j0, j1 = sorted((side * (x_in + .85), side * (x_in + FIN_OUT[0])))
                if not _blocks(sights, ((h0, h1), (y + E.HOOD[0], y + E.HOOD[1]), (z - .75, z + .75)), [(x, 0, z)]) and \
                        not _blocks(sights, ((j0, j1), (y, y + E.HOOD[1]), (z - .95, z + .95)), [(x, 0, z)]):
                    fin = 'door'
        name = f'RingLedge{index}'
        index += 1
        world.models[name] = Node(name)
        _shelf(world.models[name], p, side, x_in, x_out, y, z0, z1, under, fin, style)
        world.put(name, 0, z)
        world.footings.append((x, y, z, name))
        if place in ('landing', 'canyon'):
            world.spots += [(side * u, z + dz) for u in (x_in + .5, x_in + 1.5, x_in + 2.5) for dz in (-.6, .8)]
    world.spots += [spot for spot in everyone if spot not in ground]


# ---------------------------------------------------------------- views for tools/model_view.py
def _view(name, build, *args, **more):
    from .halo_palette import Palette
    node = Node(name)
    build(node, Palette(True), *args, **more)
    return node


def view_jetty():
    return _view('ViewJetty', _span, 1.3, 12.0, 4.0, -.5, 1.4, 'stone', (), (5.0,), anchor=12.0, posts=((3.5, .2),))


def view_light_jetty():
    return _view('ViewLightJetty', _span, -13.5, 2.8, 4.0, -.5, 1.4, 'light', anchor=-13.5)


def view_tower_ledge():
    return _view('ViewTowerLedge', _shelf, -1, 5.5, 8.3, 4.0, -.8, 1.4, ('tower', 0.0), True)


def view_wall_ledge():
    return _view('ViewWallLedge', _shelf, -1, 5.5, 12.0, 4.0, -.8, 1.4, 'buttress', True)


def view_ruin():
    return _view('ViewRuin', _ruin)
