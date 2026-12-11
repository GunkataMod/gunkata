"""Grid Pursuit's places: the architecture the route runs through, which its enemies stand on and come out of.

The route, in the order the player meets it (z = 3 m a second):

    0-15 s   the Games tunnel: a corridor of light frames round the opening slalom (every pillar in a frame)
    19-33 s  the disc arena: TRON: Legacy's floating glass game platforms, each raised enemy on one, tied
             by light bridges to the stacks they hang from (the one place where floating is in keeping)
    33-46 s  the light-cycle arena: tiers at 4 m (and 8 m where someone stands there) on both sides, the
             cycles running underneath, jump ramps across the lane for the ones in the middle columns
    46-53 s  the End of Line Club: white walls, a balcony ring at 4 m, the bar and a stair landing to pop up
             behind, a DJ's bridge across the floor, doors for the runners, an exit gate the guards charge from
    54-83 s  the city: black towers edged in light either side of the raceway, ledges where people stand,
             doorways through their bases where runners come out, a sky bridge at 8 m; the escape lane
             through a tunnel of light frames
    85-92 s  the data trench: walls 4 m high either side, someone on the rim
    92-105 s the bridge to the portal: pylons with ledges where the escort pods land, then a Recognizer
             that comes down astride the lane with its prisoner platform lowered (grid_recognizer.py)

How a raised spot gets its structure: every place reads the spots the chart wrote (`chart.perches`) and
builds the deck under each one (ledge, platform, ramp or bridge, its top exactly at the feet, its edge
toward the player 0.4 m from them), then `places()` moves the spots it served to `chart.on_scenery`, so
`song_scene` adds no pad under them. A spot no place serves keeps its hex pad: the build never fails part
way through. Runners that come in from the side (found from the chart's own rows) get a doorway where
their run starts.
"""
from math import cos, floor, pi, sin

from .grid_craft import DEREZ_LINTEL
from .modelkit import BODY, GLOW, Node, prop

SPEED = 3.0
ONE_SCALE = (1, 1, 1)
REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
EDGE = .4             # a deck ends this far in front of the feet it carries (more hides them from below)
TOWER_FACE = 7.9      # towers stand clear of the light cycles' lanes at x 7 and the ships' wings
LEDGE = TOWER_FACE - 5.6


def _place(name, x, z, y=0.0, yaw=0.0, scale=(1, 1, 1)):
    return {'name': name, 'point': f'{x:.4g},{y:.4g},{z:.6g},0,{sin(yaw / 2):.5g},0,{cos(yaw / 2):.5g}',
            'scale': ','.join(f'{v:.4g}' for v in scale)}


def _side(x):
    return 1 if x >= 0 else -1


def _box(shape, x0, x1, y0, y1, z0, z1, **kw):
    shape.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), **kw)


class Kit:
    """The parts of the place kit, each built once and placed many times."""

    def __init__(self, p):
        self.p, self.models, self.static, self.claimed = p, {}, [], []
        self.nodes = {}
        self.solid = p.ally if p.modkit else BODY       # the city's own structures: lit by the scene
        self.dark = p.hull
        self.white = __import__('gunkata.modelkit', fromlist=['PAINT_WHITE']).PAINT_WHITE if p.modkit else BODY

    def part(self, key, build):
        if key not in self.models:
            root = Node(key)
            build(root)
            self.models[key] = prop(key, root)
            self.nodes[key] = root

    def put(self, key, x, z, y=0.0, yaw=0.0, scale=(1, 1, 1)):
        self.static.append(_place(key, x, z, y, yaw, scale))

    def side(self, key, x_face, z, y=0.0, scale=(1, 1, 1)):
        """A part built for the right of the lane (its face toward the lane at local x 0, its body out
        along +x), placed with its face at |x_face| on the side of x_face."""
        self.put(key, x_face, z, y, 0.0 if x_face > 0 else pi, scale)

    def claim(self, spot):
        if spot not in self.claimed:
            self.claimed.append(spot)


# ------------------------------------------------------------------------------------------------------
# Parts. All are built for the right-hand side of the lane where they have a side.
# ------------------------------------------------------------------------------------------------------
def _tunnel_bay(kit, window=False, walls=True):
    def build(root):
        body, lit = root.shape(kit.solid), root.shape(GLOW)
        for s in (-1, 1):
            # The frame at the near end of the bay: a post each side and a lintel (its top 4 m, under the drones).
            _box(body, min(s * 2.9, s * 3.5), max(s * 2.9, s * 3.5), 0, 3.6, -1.5, -1.1)
            lit.box((s * 2.88, 1.8, -1.52), (.06, 3.4, .06))
            if walls:
                x0, x1 = (3.0, 3.4) if s > 0 else (-3.4, -3.0)
                bands = ((0, .9), (2.4, 3.4)) if window else ((0, 3.4),)
                for y0, y1 in bands:
                    _box(body, x0, x1, y0, y1, -1.1, 1.5)
                face = s * 2.98
                lit.box((face, 1.2 if not window else .85, .2), (.04, .07, 2.6))       # the Grid's horizontal light line
                lit.box((face, 3.3, .2), (.04, .05, 2.6))
        _box(body, -3.5, 3.5, 3.6, 4.0, -1.5, -1.1)
        lit.box((0, 3.58, -1.52), (5.8, .05, .06))
    kit.part('GridTunnelBay' + ('Window' if window else '' if walls else 'Open'), build)


def _disc_block(kit, inner=False):
    """A floating glass platform, its top at the height it is placed at, with a light post on its back
    (+z) corner at +x (`inner`: at -x). Platforms in the middle columns take the post on the lane side,
    so that it is not in the line to a platform further out."""
    def build(root):
        glass, lit, dark = root.shape(kit.solid), root.shape(GLOW), root.shape(kit.dark)
        _box(glass, -1.5, 1.5, -.5, 0, -1.5, 1.5)
        # Lit edges under the lip, as the film's game platforms are outlined.
        for s in (-1, 1):
            lit.box((s * 1.49, -.3, 0), (.04, .1, 2.9))
            lit.box((0, -.3, s * 1.49), (2.9, .1, .04))
        lit.box((0, -.52, 0), (1.2, .04, 1.2))
        # A light post on a back corner, behind and beside whoever stands there.
        x0 = -1.5 if inner else .5
        _box(dark, x0, x0 + 1.0, 0, 2.6, .5, 1.5)
        lit.box((x0 + .5, 1.3, .48), (.06, 2.4, .04))
        lit.box((x0 + .5, 2.62, 1.0), (.9, .04, .9))
    kit.part('GridDiscBlock' + ('Inner' if inner else ''), build)


def _disc_stack(kit):
    """A dark column the platforms hang from, with two empty platforms up it, toward the lane."""
    def build(root):
        body, lit, glass = root.shape(kit.dark), root.shape(GLOW), root.shape(kit.solid)
        _box(body, -.6, .6, 0, 14, -.6, .6)
        for y in (3.0, 7.0, 11.0):
            lit.box((-.62, y, 0), (.04, 1.6, .1))
        for y, x0 in ((8.0, -3.6), (12.0, -2.6)):
            _box(glass, x0, .6, y - .5, y, -1.5, 1.5)
            lit.box((x0 + .01, y - .3, 0), (.04, .1, 2.9))
        lit.box((0, 14.02, 0), (1.0, .04, 1.0))
    kit.part('GridDiscStack', build)


def _light_bridge(kit):
    """One metre of a light bridge along x (scaled to length), its top under the platforms' tops."""
    def build(root):
        body, lit = root.shape(kit.solid), root.shape(GLOW)
        _box(body, 0, 1, -.3, -.08, -.4, .4)
        lit.box((.5, -.2, -.41), (1, .05, .03))
        lit.box((.5, -.2, .41), (1, .05, .03))
    kit.part('GridLightBridge', build)


def _tier(kit, door=False):
    """Six metres of an arena tier at 4 m: a deck out over the light cycles' lane, and the arena's wall
    rising behind it (`door`: with a tunnel mouth through it at the floor for a runner)."""
    def build(root):
        body, lit, dark = root.shape(kit.solid), root.shape(GLOW), root.shape(kit.dark)
        _box(body, 0, 2.0, 3.65, 4.0, -3, 3)
        lit.box((.03, 3.55, 0), (.06, .08, 6))                     # under the lip
        if door:
            for z0, z1 in ((-3, -1.5), (1.5, 3)):
                _box(dark, 2.0, 2.6, 0, 3.0, z0, z1)
            _box(dark, 2.0, 2.6, 3.0, 11.0, -3, 3)
            _box(dark, 4.6, 4.8, 0, 3.0, -1.5, 1.5)
            for z in (-1.52, 1.52):
                lit.box((1.98, 1.5, z), (.04, 3.0, .05))
        else:
            _box(dark, 2.0, 2.6, 0, 11.0, -3, 3)                   # the arena wall, behind the cycles' lane
        for y in (1.2, 6.0, 10.6):
            lit.box((1.98, y, 0), (.04, .07, 6))
        lit.box((1.98, 5.5, 2.9), (.04, 10.6, .07))
    kit.part('GridTier' + ('Door' if door else ''), build)


def _tier_upper(kit):
    def build(root):
        body, lit = root.shape(kit.solid), root.shape(GLOW)
        _box(body, 0, 2.0, 7.65, 8.0, -3, 3)
        lit.box((.03, 7.55, 0), (.06, .08, 6))
        for z in (-2.6, 2.6):
            _box(body, 1.4, 2.0, 6.6, 7.65, z - .2, z + .2)
    kit.part('GridTierUpper', build)


def _ramp(kit):
    """One metre (along x, scaled to length) of a cycle jump ramp running in over the lane from a tier at
    4 m, its chevrons flush with its top. It reaches only as far as the one standing on it: a deck across
    the whole lane at 4 m hides anyone at 4 m beyond it."""
    def build(root):
        body, lit = root.shape(kit.solid), root.shape(GLOW)
        _box(body, -1, 0, 3.65, 4.0, -1.25, 1.25)
        lit.box((-.5, 3.55, -1.22), (1, .08, .06))
        lit.box((-.5, 4.003, 0), (.5, .006, .12))
    kit.part('GridJumpSpur', build)


def _yaw_matrix(degrees):
    from .modelkit import euler
    return euler(y=degrees)


def _club_wall(kit, door=False):
    """Six metres of the club: a white wall with lit seams 2 m behind the balcony ring at 4 m. With `door`,
    a doorway through it at the floor, 2 m wide, outlined in light, for a runner to come out of."""
    def build(root):
        wall, lit, deck, dark = root.shape(kit.white), root.shape(GLOW), root.shape(kit.solid), root.shape(kit.dark)
        if door:
            for z0, z1 in ((-3, -1.5), (1.5, 3)):
                _box(wall, 2.0, 2.4, 0, 2.8, z0, z1)
            _box(wall, 2.0, 2.4, 2.8, 7.4, -3, 3)
            _box(dark, 4.6, 4.8, 0, 2.8, -1.5, 1.5)                      # the dark back of the passage
            for z in (-1.52, 1.52):
                lit.box((1.98, 1.4, z), (.04, 2.8, .05))
            lit.box((1.98, 2.82, 0), (.04, .05, 3.1))
        else:
            _box(wall, 2.0, 2.4, 0, 7.4, -3, 3)
            lit.box((1.98, .3, 0), (.04, .05, 6))
        for z in (-2.95, 2.95):
            lit.box((1.98, 3.7, z), (.04, 7.2, .06))
        lit.box((1.98, 7.25, 0), (.04, .07, 6))
        _box(deck, 0, 2.0, 3.65, 4.0, -3, 3)
        lit.box((.03, 3.55, 0), (.06, .08, 6))
    kit.part('GridClubWall' + ('Door' if door else ''), build)


def _club_door(kit):
    """A dark doorway in the club wall, outlined in light: a runner's way in."""
    def build(root):
        dark, lit = root.shape(kit.dark), root.shape(GLOW)
        _box(dark, -.06, 0, 0, 2.7, -.8, .8)
        for s in (-1, 1):
            lit.box((-.08, 1.35, s * .82), (.04, 2.7, .06))
        lit.box((-.08, 2.72, 0), (.04, .06, 1.7))
    kit.part('GridClubDoor', build)


def _club_bar(kit):
    def build(root):
        body, lit = root.shape(kit.dark), root.shape(GLOW)
        _box(body, -.4, .4, 0, 1.1, -5, 5)
        lit.box((-.42, 1.0, 0), (.04, .06, 10))
        lit.box((0, 1.11, 0), (.7, .02, 9.8))
    kit.part('GridClubBar', build)


def _club_landing(kit):
    def build(root):
        body, lit = root.shape(kit.solid), root.shape(GLOW)
        for step, (x0, y1) in enumerate(((-.4, .4), (-.1, .8), (.2, 1.2))):
            _box(body, x0, .4, 0, y1, -2, 2)
            lit.box((x0 - .02, y1 - .05, 0), (.04, .05, 4))
    kit.part('GridClubLanding', build)


def _dj_bridge(kit):
    """The DJs' bridge across the floor at 4 m, its booth on the far half, behind anyone standing on it."""
    def build(root):
        body, lit, dark = root.shape(kit.solid), root.shape(GLOW), root.shape(kit.dark)
        _box(body, -5.7, 5.7, 3.65, 4.0, -1.25, 1.25)
        lit.box((0, 3.55, -1.22), (11.2, .08, .06))
        _box(dark, -1.2, 1.2, 4.0, 5.1, .45, 1.2)
        lit.box((0, 4.9, .43), (2.3, .08, .03))
        lit.box((0, 4.4, .43), (1.6, .05, .03))
    kit.part('GridDJBridge', build)


def _gate(kit, low=False):
    """A frame of light across the lane, its posts close enough to the guards that they charge out of a
    mouth, clear of the outer pillars; the lintel at 5 m (`low`: its top at 4 m, under the ship that
    comes in over the club's way out)."""
    top = 4.0 if low else 5.4

    def build(root):
        body, lit = root.shape(kit.solid), root.shape(GLOW)
        for s in (-1, 1):
            _box(body, min(s * 1.9, s * 2.6), max(s * 1.9, s * 2.6), 0, top, -.5, .5)
            lit.box((s * 1.88, top / 2, -.3), (.04, top - .4, .06))
        _box(body, -2.6, 2.6, top - .4, top, -.5, .5)
        lit.box((0, top - .42, -.52), (3.6, .05, .04))
    kit.part('GridGateLow' if low else 'GridGate', build)


def _gatehouse(kit):
    """A deeper frame whose beam is a deck a guard's shooter stands on."""
    def build(root):
        body, lit = root.shape(kit.solid), root.shape(GLOW)
        for s in (-1, 1):
            _box(body, min(s * 2.2, s * 3.2), max(s * 2.2, s * 3.2), 0, 3.65, -.6, .6)
            lit.box((s * 2.18, 1.8, -.3), (.04, 3.5, .06))
        _box(body, -4.6, 4.6, 3.65, 4.0, -1.25, 1.25)
        lit.box((0, 3.55, -1.22), (8.8, .08, .06))
    kit.part('GridGatehouse', build)


def _tower(kit, height, door=False):
    """A city tower: a black slab edged in light, its face toward the lane. With `door`, a passage through
    its base for a runner to come out of."""
    key = f'GridTower{height}' + ('Door' if door else '')

    def build(root):
        body, lit = root.shape(kit.dark), root.shape(GLOW)
        if door:
            for z0, z1 in ((-3, -1.3), (1.3, 3)):
                _box(body, 0, 4.5, 0, 3.4, z0, z1)
            _box(body, 0, 4.5, 3.4, height, -3, 3)
            for s in (-1, 1):
                lit.box((-.03, 1.7, s * 1.32), (.06, 3.4, .06))
            lit.box((-.03, 3.38, 0), (.06, .06, 2.7))
        else:
            _box(body, 0, 4.5, 0, height, -3, 3)
        for s in (-1, 1):
            lit.box((-.03, height / 2, s * 2.97), (.06, height, .06))
        for y in range(6, height, 6):
            lit.box((-.03, y + 1.5, 0), (.06, .06, 5.9))
        lit.box((2.25, height + .03, 0), (4.4, .06, .1))
    kit.part(key, build)
    return key


def _ledge(kit):
    """A balcony on a tower's face at the height it is placed at: 2.3 m out (scale x for less), brackets
    against the wall, a lit strip under its lip and a lit doorway in the wall behind it."""
    def build(root):
        body, lit = root.shape(kit.solid), root.shape(GLOW)
        _box(body, -LEDGE, 0, -.35, 0, -1.6, 1.6)
        lit.box((-LEDGE + .03, -.45, 0), (.06, .08, 3.2))
        for z in (-1.35, 1.35):
            _box(body, -.6, 0, -1.4, -.35, z - .15, z + .15)
        for z in (-.62, .62):
            lit.box((-.04, 1.15, z), (.06, 2.3, .06))
        lit.box((-.04, 2.3, 0), (.06, .06, 1.3))
    kit.part('GridLedge', build)


def _sky_bridge(kit):
    def build(root):
        body, lit = root.shape(kit.solid), root.shape(GLOW)
        _box(body, -TOWER_FACE - .2, TOWER_FACE + .2, 7.6, 8.0, -1.25, 1.25)
        lit.box((0, 7.5, -1.22), (15.6, .08, .06))
        lit.box((0, 7.5, 1.22), (15.6, .08, .06))
    kit.part('GridSkyBridge', build)


def _trench_wall(kit, door=False):
    key = 'GridTrenchWall' + ('Door' if door else '')

    def build(root):
        body, lit, dark = root.shape(kit.dark), root.shape(GLOW), root.shape(kit.solid)
        _box(body, 0, .9, 0, 4.0, -3, 3)
        # Data streaming along the floor edge and under the rim.
        lit.box((-.03, .1, 0), (.06, .06, 6))
        lit.box((-.03, 3.8, 0), (.06, .06, 6))
        lit.box((-.03, 2.0, 2.97), (.06, 3.6, .06))
        if door:
            _box(dark, -.05, 0, 0, 2.8, -1.0, 1.0)
            for s in (-1, 1):
                lit.box((-.07, 1.4, s * 1.02), (.04, 2.8, .05))
            lit.box((-.07, 2.82, 0), (.04, .05, 2.1))
    kit.part(key, build)
    return key


def _pylon(kit):
    def build(root):
        body, lit = root.shape(kit.dark), root.shape(GLOW)
        _box(body, 0, 1.5, 0, 6.0, -1.0, 1.0)
        lit.box((.75, 6.03, 0), (1.3, .06, 1.8))
        lit.box((-.03, 3.0, 0), (.06, 5.6, .06))
    kit.part('GridPortalPylon', build)


# ------------------------------------------------------------------------------------------------------
# The chart's own facts the world is built round.
# ------------------------------------------------------------------------------------------------------
def side_runs(beat_data):
    """Where each runner that comes in from the side starts: [(z, side)]. A side entry is turned to face
    across the road (yaw 90 or 270); its run starts five metres out on its own side."""
    starts = []
    for row in beat_data:
        seconds = float(row['time'])
        for target in row['targets']:
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            if abs(abs(offset[4]) - .7071) > .01 or target['enemySequence'].startswith(('BeatSpawn', '__RobotLand')):
                continue
            col = int(target['placement'].split(',')[0])
            x = col * 3 + offset[0]
            starts.append((seconds * SPEED + REACH[target['distance']] + offset[2], _side(x), x + _side(x) * 5))
    return starts


def _in(spot, z0, z1):
    return z0 <= spot[2] < z1


# ------------------------------------------------------------------------------------------------------
# The places
# ------------------------------------------------------------------------------------------------------
def games_tunnel(kit, z0=3.0, z1=24.0, step=6.0):
    """Take 12 (the owner: "super claustrophobic ... you can't see anything"): no walled corridor. Open gates of
    light (two posts and a lintel, no walls) every `step` metres to z1, ending before the ribbon, so the Grid, the
    disc arena's platforms and the city are in view from the first second."""
    _tunnel_bay(kit, walls=False)
    z = z0 + 1.5
    while z < z1:
        kit.put('GridTunnelBayOpen', 0, z)
        z += step


def disc_arena(kit, spots, runs, z0=24.0, z1=104.0, stacks_from=12.0):
    """A platform under each raised spot, tied to a stack outward of it by a light bridge, and empty stacks
    between them so the arena reads as a field of platforms."""
    _disc_block(kit), _disc_block(kit, inner=True), _disc_stack(kit), _light_bridge(kit)
    busy = [(z, s) for z, s, _ in runs if z0 - 5 < z < z1]
    stacks = []
    for spot in spots:
        x, y, z = spot
        if not _in(spot, z0, z1) or abs(y - 4) > .05 or abs(x) < 1.5:
            continue
        s = _side(x)
        xc, zc = x + s * (1.5 - EDGE), z + 1.5 - EDGE
        # The post goes on the back corner away from the lane, or toward it for the middle columns: the
        # block is never turned, so that its post stays behind the figure.
        post_out = abs(x) >= 4.5
        kit.put('GridDiscBlock' if (s > 0) == post_out else 'GridDiscBlockInner', xc, zc, y=4.0)
        kit.claim(spot)
        if any(abs(zc - rz) < 3.5 and rs == s for rz, rs in busy):
            continue
        outer = abs(xc) + 1.5
        if outer < 8.95:
            kit.put('GridLightBridge', s * outer, zc, y=4.0, yaw=0.0 if s > 0 else pi, scale=(8.98 - outer, 1, 1))
        kit.side('GridDiscStack', s * 9.6, zc)
        stacks.append((zc, s))
    for z in range(int(min(z0, stacks_from)) + 4, int(z1) - 2, 9):     # take 12: empty stacks in view from the start
        for s in (-1, 1):
            zz = z + (4.5 if s > 0 else 0)
            if any(abs(zz - sz) < 4 and ss == s for sz, ss in stacks) or any(abs(zz - rz) < 4 and rs == s for rz, rs in busy):
                continue
            kit.side('GridDiscStack', s * 9.6, zz)


def arena_tiers(kit, spots, runs, z0=108.0, z1=138.0):
    """Tiers at 4 m along both sides, an upper tier at 8 m round anyone written up there, and a jump ramp
    across the lane under anyone in the middle columns."""
    _tier(kit), _tier(kit, door=True), _tier_upper(kit), _ramp(kit)
    for s in (-1, 1):
        doors = [z for z, rs, _ in runs if rs == s and z0 < z < z1]
        for zc in range(int(z0) + 3, int(z1), 6):
            door = next((d for d in doors if abs(d - zc) < 3), None)
            kit.side('GridTierDoor' if door is not None else 'GridTier', s * 5.6, zc if door is None else door)
    uppers = set()
    for spot in spots:
        x, y, z = spot
        if not _in(spot, z0 + .5, z1 - .5):
            continue
        if abs(y - 4) < .05 and abs(abs(x) - 6) < .45:
            kit.claim(spot)
        elif abs(y - 8) < .05 and abs(abs(x) - 6) < .45:
            zc = z + 3 - EDGE - .6
            uppers.add((_side(x), round(zc, 2)))
            kit.claim(spot)
        elif abs(y - 4) < .05 and 1.0 < abs(x) <= 3.6:
            s = _side(x)
            kit.side('GridJumpSpur', s * 5.6, z + 1.25 - EDGE, scale=(5.6 - abs(x) + EDGE, 1, 1))
            kit.claim(spot)
        elif abs(y - DEREZ_LINTEL) < .05 and abs(x) < 1.0:
            kit.claim(spot)           # on the derez wall's lintel (grid_craft), which stays up
    for s, zc in uppers:
        kit.side('GridTierUpper', s * 5.6, zc)


def end_of_line(kit, spots, runs, z0=138.0, z1=158.0):
    """The club: walls and balconies both sides, the bar on the left, a stair landing on the right, a door
    wherever a runner starts, and the DJs' bridge under anyone written over the floor."""
    _club_wall(kit), _club_wall(kit, door=True), _club_bar(kit), _club_landing(kit), _dj_bridge(kit)
    for s in (-1, 1):
        doors = sorted(z for z, rs, _ in runs if rs == s and z0 - 2 < z < z1 + 2)
        z, centres = z0 + 3, []
        for d in doors:
            while z + 3 <= d - 3 + 1e-6:
                centres.append((z, False))
                z += 6
            centres.append((d, True))
            z = d + 6
        while z - 3 <= z1 + 2.5:
            centres.append((z, False))
            z += 6
        for zc, door in centres:
            kit.side('GridClubWall' + ('Door' if door else ''), s * 5.6, zc)
    kit.put('GridClubBar', -5.0, z0 + 6.0)
    kit.put('GridClubLanding', 5.0, z0 + 14.0)
    for spot in spots:
        x, y, z = spot
        if not _in(spot, z0 - 2, z1 + 3):
            continue
        if abs(y - 4) < .05 and abs(abs(x) - 6) < .45:
            kit.claim(spot)
        elif abs(y - 4) < .05 and abs(x) < 3.6 and _in(spot, z0, z1):
            kit.put('GridDJBridge', 0, z + 1.25 - EDGE)
            kit.claim(spot)


def club_gate(kit, spots, guards, z0=158.0, z1=167.0):
    """The way out of the club: frames over where the guards start their charge, and a gatehouse under the
    shooter between the strikes."""
    _gate(kit, low=True), _gatehouse(kit)
    decks = []
    for spot in spots:
        x, y, z = spot
        if _in(spot, z0, z1) and abs(y - 4) < .05 and abs(x) < 4.2:
            zc = z + 1.25 - EDGE
            kit.put('GridGatehouse', 0, zc)
            kit.claim(spot)
            decks.append(zc)
    for z in guards:
        if z0 <= z < z1 and not any(abs(z - d) < 2.2 for d in decks):
            kit.put('GridGateLow', 0, z)


def city(kit, spots, runs, stretches, bridges=True, low=6):
    """Towers either side, their faces at TOWER_FACE, 6 m blocks with 1 m slots between; a block whose
    middle is where a runner starts is built with a doorway through its base, and a ledge on the block
    under every raised spot on that side. `stretches` are (z0, z1, sides) to build in."""
    _ledge(kit), _sky_bridge(kit)
    heights = (16, 22, 13, 19, 25, 14)
    for h in (*heights, low):
        _tower(kit, h), _tower(kit, h, door=True)
    for z0, z1, sides, *rest in stretches:
        tall = not rest
        for s in sides:
            doors = [z for z, rs, _ in runs if rs == s and z0 - 1 < z < z1 + 1]
            ledges = [sp for sp in spots if _side(sp[0]) == s and _in(sp, z0, z1) and abs(abs(sp[0]) - 6) < .45
                      and min(abs(sp[1] - 4), abs(sp[1] - 8)) < .05]
            # Blocks of 6 m with a metre between, shifted so that each door is in a block's middle.
            centres, z = [], z0 + 3
            # A ledge's block is centred on it unless a door's block already carries it.
            fixed = sorted([(d, True) for d in doors] +
                           [(sp[2] + .6 - EDGE, False) for sp in ledges
                            if not any(abs(sp[2] - d) < 2.0 for d in doors)])
            merged = []
            for zc, door in fixed:
                if merged and zc - merged[-1][0] < 3.5:
                    # One block for both: centred on the door if there is one (a ledge fits anywhere on it).
                    merged[-1] = (zc if door else merged[-1][0], merged[-1][1] or door)
                    continue
                merged.append((zc, door))
            for door_z, door in merged:
                while z + 3.5 < door_z - 3.5 + 1e-6 and z + 3 <= z1:
                    centres.append((z, False))
                    z += 7
                if z1 >= door_z - 3:
                    centres.append((door_z, door))
                    z = door_z + 7
            while z + 3 <= z1 + 1e-6:
                centres.append((z, False))
                z += 7
            for index, (zc, door) in enumerate(centres):
                h = heights[(index + (3 if s > 0 else 0) + int(zc)) % len(heights)] if tall else low
                kit.side(f'GridTower{h}' + ('Door' if door else ''), s * TOWER_FACE, zc)
            for spot in ledges:
                x, y, z = spot
                zc = z + 1.6 - EDGE - .6
                if (tall or y < 5) and any(c - 3.01 <= z <= c + 3.01 for c, _ in centres):
                    kit.side('GridLedge', s * TOWER_FACE, zc, y=y)
                    kit.claim(spot)
    if bridges:
        # Between the towers, past the second ship's landing. Take 11: 203 (at 193 and 197 its slab hid the towers'
        # 8 m tier where the WALL's ledges are watched from; now it is behind them).
        kit.put('GridSkyBridge', 0, 203.0)
        for spot in spots:
            x, y, z = spot
            if abs(y - 8) < .05 and abs(x) < 3.6 and any(st[0] <= z < st[1] for st in stretches):
                kit.put('GridSkyBridge', 0, z + 1.25 - EDGE)
                kit.claim(spot)


def escape_lane(kit, z0=205.5, z1=228.0):
    """A tunnel of light frames every 3 m: the guards charge out of it and its outer pillars stand in its
    frames. Their lintels are at 5 m, over anyone standing at 4 m on the towers beyond."""
    _gate(kit)
    z = z0
    while z < z1:
        kit.put('GridGate', 0, z)
        z += 3.0


def data_trench(kit, spots, z0=256.0, z1=275.0):
    for door in (False, True):
        _trench_wall(kit, door)
    for s in (-1, 1):
        for index, zc in enumerate(range(int(z0) + 3, int(z1) + 1, 6)):
            kit.side('GridTrenchWall' + ('Door' if index % 3 == 1 else ''), s * 5.6, zc)
    for spot in spots:
        x, y, z = spot
        if _in(spot, z0 + .5, z1 - .5) and abs(y - 4) < .05 and abs(abs(x) - 6) < .3:
            kit.claim(spot)


def portal_bridge(kit, spots, z0=279.0, z1=307.0):
    """Pylons every 11 m along the bridge; under each raised spot a pylon carries a ledge at 4 m."""
    _pylon(kit), _ledge(kit)
    carried = []
    for spot in spots:
        x, y, z = spot
        if _in(spot, z0, z1) and abs(y - 4) < .05 and abs(abs(x) - 6) < .45:
            zc = z + 1.6 - EDGE - .6
            kit.side('GridPortalPylon', _side(x) * PYLON_X, zc)
            kit.side('GridLedge', _side(x) * PYLON_X, zc, y=4.0, scale=((PYLON_X - 5.6) / LEDGE, 1, 1))
            kit.claim(spot)
            carried.append((zc, _side(x)))
    for z in range(int(z0), int(z1), 11):
        for s in (-1, 1):
            zz = z + (5.5 if s > 0 else 0)
            if not any(abs(zz - c) < 4 and cs == s for c, cs in carried):
                kit.side('GridPortalPylon', s * PYLON_X, zz)


# Take 12: the pylons stand a metre further out, clear of the riders' lanes (x 3.5-5.5).
PYLON_X = 8.0
RECOGNIZER_FRONT = 311.5      # the z of the Recognizer's platform edge


def recognizer(kit, spots, p, front=RECOGNIZER_FRONT, wake=80.0, lands=96.4, breaks=None):
    """The Recognizer, its platform's front edge at `front`. It rests landed, the state that is true if its events
    never come, so the enemies on it always have it under them. On `wake` it jumps up out of the draw depth (a
    constant switch on the outer node); from `lands` a node inside it brings it down and is still two seconds later
    (one motion on its own event: no wait in a script, docs/worlds.md, "Set pieces must survive a restart").

    `breaks` = (seconds, back): its hull is scaled out as it breaks into blocks of light (grid_portal.shatter) on its
    own event, and stays gone (`back` is no longer used: nothing is put back after a wait)."""
    from .grid_recognizer import recognizer as build

    name, signal = 'GridRecognizer', 'GunkataGridRecognizer'
    root = Node(name)
    craft = root.child(name + 'Craft')
    land = craft.child(name + 'Land')
    model = build(p, name + 'Hull')
    if breaks:
        gone, _ = breaks
        derez = land.child(name + 'Derez')
        derez.add(model)
        derez.tween('Gunkata' + name + 'Derez', [('S', ONE_SCALE, (.003, .003, .003), .06)])
    else:
        land.add(model)
    sky = (0, 34.0, 30.0)
    craft.tween(signal, [('T', sky, sky, .01)])
    low = tuple(-v for v in sky)
    land.tween(signal + 'Land', [('T', (0, 0, 0), (0, 1.2 - sky[1], -sky[2]), 1.6),
                                 ('T', (0, 1.2 - sky[1], -sky[2]), low, .5)])
    for spot in spots:
        x, y, z = spot
        if (abs(y - 4) < .05 and abs(abs(x) - 3) < .3 and front - .1 <= z <= front + 3.2) or \
                (abs(y - 8) < .05 and abs(x) < 1.0 and front + 3.6 <= z <= front + 5.5):
            kit.claim(spot)
    events = [(wake, signal), (lands, signal + 'Land')]
    if breaks:
        events.append((breaks[0], 'Gunkata' + name + 'Derez'))
    return [prop(name, root)], [(_place(name, 0, front), wake - 1)], events


def surfaces(kit, spot, tolerance=.03):
    """The placed parts with a horizontal face at the spot's height under its feet (for the tests)."""
    x, y, z = spot
    found = []
    for member in kit.static:
        key = member['name']
        if key not in kit.nodes:
            continue
        px, py, pz, _, qy, _, qw = (float(v) for v in member['point'].split(','))
        if abs(px - x) > 12 or abs(pz - z) > 12:
            continue
        sx, sy, sz = (float(v) for v in member['scale'].split(','))
        turned = abs(qy) > .7          # a half turn about y
        for _, tri in kit.nodes[key].world_triangles():
            pts = [((-1 if turned else 1) * a * sx + px, b * sy + py, (-1 if turned else 1) * c * sz + pz) for a, b, c in tri]
            if any(abs(q[1] - y) > tolerance for q in pts):
                continue
            (ax, _, az), (bx, _, bz), (cx, _, cz) = pts
            d1 = (x - bx) * (az - bz) - (ax - bx) * (z - bz)
            d2 = (x - cx) * (bz - cz) - (bx - cx) * (z - cz)
            d3 = (x - ax) * (cz - az) - (cx - ax) * (z - az)
            if not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0)):
                found.append(key)
                break
    return found


def places(chart, p, duration, kit=None):
    """Build every place round `chart`. Returns (models, static placements, (placement, wake) pairs for the
    moving parts, events). The raised spots the places carry move from chart.perches to chart.on_scenery."""
    kit = kit or Kit(p)
    spots = list(chart.perches)
    data = chart.beat_data()
    runs = side_runs(data)
    guards = [float(row['time']) * SPEED - 1.25 * SPEED + 10.0 for row in data for t in row['targets']
              if t['enemyType'] == 'Shield']
    games_tunnel(kit)
    disc_arena(kit, spots, runs)
    arena_tiers(kit, spots, runs)
    end_of_line(kit, spots, runs)
    club_gate(kit, spots, guards)
    # The city: towers from the club's gate to the escape lane, and again after it to the relay switch.
    # Ship 2 comes in from behind over the right-hand side, so the right-hand towers start after it.
    # Ship 2 comes in from behind over the right-hand side: low podium blocks there until it is down.
    city(kit, spots, runs, ((169.0, 205.0, (-1,)), (167.0, 181.0, (1,), 'low'), (181.0, 205.0, (1,)),
                            (205.0, 246.0, (-1, 1))))
    escape_lane(kit)
    # The carrier's first pair of guards charge out of a frame at the start of the bridge.
    for z in sorted(set(round(g, 1) for g in guards if 280 < g < 286)):
        kit.put('GridGate', 0, z)
    data_trench(kit, spots)
    portal_bridge(kit, spots)
    # It breaks up as the carrier's core goes on the last strike, and is whole again inside the white (grid_portal).
    finale = getattr(chart, 'finale', None)
    if finale:
        from .grid_portal import SHATTER_DELAY, recognizer_back
        breaks = (finale['strike'] + SHATTER_DELAY, recognizer_back(finale))
    else:
        breaks = None
    moving, active, events = recognizer(kit, spots, p, breaks=breaks)
    lift = chart.arrivals['lift'] * SPEED + REACH['Middle']
    for spot in spots:
        x, y, z = spot
        if abs(y - DEREZ_LINTEL) < .05 and abs(x) < 1.0:
            kit.claim(spot)           # on the derez wall's lintel (grid_craft), which stays up when its panels fall
        if abs(y - 4) < .05 and abs(z - lift) < .05 and abs(x) < 3.5:
            kit.claim(spot)           # on the lift deck (grid_arrivals), up and still before they appear
    claimed = kit.claimed
    chart.perches = [s for s in chart.perches if s not in claimed]
    chart.on_scenery = [*chart.on_scenery, *claimed]
    return [*kit.models.values(), *moving], kit.static, active, events
