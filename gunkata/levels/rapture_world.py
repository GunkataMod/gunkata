"""The places of the level `rapture`: architecture and static dressing, one function per place.

Every place lines the route with something every eight metres inside nine metres of the lane (the fog is close) and
keeps tall things off the spots where enemies stand and run in from (World.spots). What moves is in rapture_stage.
"""
from math import cos, pi, radians, sin

from ..modelkit import euler
from . import rapture_crowd as C, rapture_heart as H, rapture_interiors as I, rapture_models as M
from .rapture_places import HALL, TUBE

LIGHTHOUSE_HALF = 7.5
CORES = (52.0, 132.0)               # the core columns, metres into the chamber, right of the lane
CORE_X = 14.5
OPENS = 39.7                        # metres into the chamber: the switch room ends, the bank begins (rapture_corefit)
STAGES = ((1, 30.0), (-1, 58.0))      # the theatre's two stages: side, metres into the theatre
OFFICE_HALF = 6.8


# ---------------------------------------------------------------- small fills
def _marble_floor(node, p, half=9.0):
    """Eight metres of a hall's floor: cream marble in big squares with teal inlay and a brass border."""
    node.shape(p.bone).box((0, -.1, 0), (half * 2, .2, 8.0))
    for x in (-6.0, -3.0, 0.0, 3.0, 6.0):
        node.shape(p.teal).box((x, .005, 0), (.08, .01, 7.9))
    for z in (-3.0, 0.0, 3.0):
        node.shape(p.teal).box((0, .006, z), (half * 2 - .4, .01, .08))
    node.shape(p.brass).lathe((0, 0, 0), (0, .012, 0), ((0, 1.2), (1, 1.2)), sides=8)
    node.shape(p.teal).lathe((0, 0, 0), (0, .016, 0), ((0, .8), (1, .8)), sides=8)


def _wood_floor(node, p, half=7.0):
    node.shape(p.wood).box((0, -.1, 0), (half * 2, .2, 8.0))
    node.shape(p.red).box((0, .005, 0), (5.0, .01, 7.6))                       # a red carpet runner
    node.shape(p.brass).box((-2.55, .008, 0), (.06, .01, 7.6))
    node.shape(p.brass).box((2.55, .008, 0), (.06, .01, 7.6))


def _steel_floor(node, p, half=7.0):
    node.shape(p.steel).box((0, -.1, 0), (half * 2, .2, 8.0))
    for x in (-3.0, 3.0):
        node.shape(p.cyan).box((x, .006, 0), (.07, .01, 7.8))
    for z in (-3.0, -1.0, 1.0, 3.0):
        node.shape(p.black).box((0, .006, z), (half * 2 - .4, .01, .05))


def _arch_wall(node, p, half_open=3.2, top=7.0, out=9.5, high=16.0):
    """A wall across the lane with a tall deco archway in it (facing -z): stepped jambs, a lit keystone fan."""
    stone, brass, glow = node.shape(p.teal), node.shape(p.brass), node.shape(p.amber)
    for sx in (-1, 1):
        stone.box((sx * (half_open + out) / 2, high / 2, 0), (out - half_open, high, .8))
        for k in range(3):
            brass.box((sx * (half_open + .2 + k * .3), top / 2, -.45 - k * .1), (.3, top + k * .4, .2))
    stone.box((0, (top + high) / 2, 0), (half_open * 2, high - top, .8))
    brass.box((0, top + .2, -.45), (half_open * 2 + 1.2, .4, .2))
    for k in range(9):
        a = radians(20 + k * 17.5)
        glow.box((0, 0, 0), (.08, 1.6, .05), rot=euler(z=90 - (20 + k * 17.5)), at=(cos(a) * 1.6, top + .4 + sin(a) * 1.6, -.5))


def _bust_plinth(node, p):
    """The plinth under the founder's bust (facing +z): a stepped block of dark marble, brass bands, and the banner of
    his creed hanging down its face."""
    node.shape(p.black).box((0, 1.3, 0), (3.4, 2.6, 2.6), taper=(.92, .92))
    node.shape(p.brass).box((0, 2.55, 0), (3.3, .12, 2.5))
    node.shape(p.brass).box((0, .15, 0), (3.6, .3, 2.8))
    M.banner(node.child(node.name + 'Banner', at=(0, 2.45, 1.32), rot=euler(y=180)), p, wide=2.6, long=1.7)


def _rock_spire(node, p, high=26.0):
    """A column of rock from the sea floor up under the bronze giant's base."""
    node.shape(p.stone).lathe((0, 0, 0), (0, high, 0), ((0, 6.0), (.5, 4.5), (1, 4.0)), sides=8)
    node.shape(p.green).dome((2.5, high * .7, 2.0), (1.6, 1.0, 1.6), sides=6, bands=2, sweep=180)


def _kelp(node, p, high=10.0):
    """Long kelp swaying up from a rock: three ribbons."""
    green = node.shape(p.green)
    node.shape(p.stone).box((0, .5, 0), (2.0, 1.0, 1.6), taper=(.6, .7))
    for k, (dx, dz, h) in enumerate(((0, 0, high), (.6, .4, high * .75), (-.5, .5, high * .6))):
        y, x, z = .8, dx, dz
        while y < h:
            nx, nz = dx + .5 * sin(y * .7 + k), dz + .3 * cos(y * .5 + k)
            green.tube((x, y, z), (nx, y + 1.0, nz), .22, .18, sides=4, squash=.25)
            x, z, y = nx, nz, y + 1.0


def _railing(node, p, deep=8.0):
    """A brass rail along a catwalk's edge on posts, a lit strip at its foot."""
    for z in (-deep / 2 + .5, 0, deep / 2 - .5):
        node.shape(p.brass).tube((0, 0, z), (0, 1.1, z), .05, sides=5)
    node.shape(p.brass).tube((0, 1.1, -deep / 2), (0, 1.1, deep / 2), .05, sides=5)
    node.shape(p.brass).tube((0, .6, -deep / 2), (0, .6, deep / 2), .03, sides=4)
    node.shape(p.cyan).box((0, .03, 0), (.12, .05, deep))


def _pipe_run(node, p, deep=8.0):
    """A run of conduit along a wall (face on +x): three pipes on brackets at head height and above, riveted collars,
    a valve wheel, a lit gauge."""
    steel, brass, copper = node.shape(p.steel), node.shape(p.brass), node.shape(p.copper)
    for k, (y, r) in enumerate(((2.6, .22), (3.4, .3), (5.2, .4))):
        (copper if k == 1 else steel).tube((0, y, -deep / 2), (0, y, deep / 2), r, sides=8)
        for z in (-3.0, 0.0, 3.0):
            brass.lathe((0, y, z - .08), (0, y, z + .08), ((0, r + .06), (1, r + .06)), sides=8)
    for z in (-3.5, 3.5):
        steel.box((-.3, 3.5, z), (.6, 6.0, .2))
    brass.tube((.35, 3.4, 1.5), (.6, 3.4, 1.5), .04, sides=4)
    brass.lathe((.6, 3.4, 1.5), (.66, 3.4, 1.5), ((0, .3), (1, .3)), sides=8)
    node.shape(p.amber).dome((.25, 2.6, -1.5), (.05, .16, .16), sides=6, bands=2, sweep=180)


def _machine(node, p):
    """A transformer of the core chamber beside the lane (face on +x): a ribbed steel cabinet, insulators, gauges."""
    steel, black, cyan, brass = node.shape(p.steel), node.shape(p.black), node.shape(p.cyan), node.shape(p.brass)
    steel.box((-.6, 1.6, 0), (1.4, 3.2, 3.0))
    for k in range(6):
        black.box((.12, 1.6, -1.25 + k * .5), (.06, 2.8, .12))
    for z in (-1.0, 0.0, 1.0):
        brass.lathe((-.6, 3.2, z), (-.6, 4.1, z), ((0, .2), (.25, .3), (.5, .2), (.75, .3), (1, .12)), sides=6)
    cyan.box((.16, 2.6, .9), (.03, .4, .4))
    node.shape(p.amber).dome((.16, 2.0, -.9), (.03, .18, .18), sides=6, bands=2, sweep=180)


HATCH_X = 5.2                       # the dock bulkhead's two side hatches, either side of the sphere's opening


def _bulkhead(node, p, radius=3.4, out=12.0, high=14.0):
    """The bathysphere station's bulkhead across the lane (facing -z): a riveted wall with a round opening the docked
    sphere sits in, a brass collar round it, a stepped deco sign board over it with neon bars."""
    teal, brass, steel = node.shape(p.teal), node.shape(p.brass), node.shape(p.steel)
    steps = 20
    for k in range(steps):
        a, b = 2 * pi * k / steps, 2 * pi * (k + 1) / steps
        c = 2.75
        inner = lambda q: (radius * cos(q), c + radius * sin(q), 0)
        corner = lambda q: (out * cos(q) / max(abs(cos(q)), abs(sin(q))) * 1.0, c + out * sin(q) / max(abs(cos(q)), abs(sin(q))), 0)
        pts = [inner(a), inner(b), corner(b), corner(a)]
        pts = [(x, max(0.0, min(high, y)), z) for x, y, z in pts]
        teal.plate(pts, .8)
    M.ring(brass, (0, 2.75, -.45), 'z', radius + .3, .3, .4, sides=20, hollow=True)
    for k in range(16):
        a = 2 * pi * k / 16
        steel.box((cos(a) * (radius + .55), 2.75 + sin(a) * (radius + .55), -.45), (.14, .14, .1))
    node.shape(p.black).box((0, 8.0, -.45), (7.0, 1.6, .1))
    brass.box((0, 8.9, -.45), (4.0, .3, .2))
    for k in range(6):
        node.shape(p.neon_teal).box((-2.5 + k * 1.0, 8.0, -.52), (.6, .9, .04))
    # A round hatch either side of the sphere's opening, its riveted door swung open toward the lane: the station's
    # crew come out of them (rapture_galleryfit places a figure in each).
    for sx in (-1, 1):
        x = sx * HATCH_X
        M.disc(node.shape(p.black), (x, 1.3, -.42), 'z', 1.0, .04, sides=14)
        M.ring(brass, (x, 1.3, -.5), 'z', 1.18, .2, .25, sides=14, hollow=True)
        for k in range(10):
            a = 2 * pi * k / 10
            steel.box((x + cos(a) * 1.06, 1.3 + sin(a) * 1.06, -.62), (.1, .1, .06))
        leaf = node.child(f'{node.name}Hatch{sx + 1}', at=(x + sx * 1.15, 1.3, -.55), rot=euler(y=-sx * 75))
        M.disc(leaf.shape(p.teal), (-sx * 1.0, 0, 0), 'z', .98, .14, sides=14)
        M.ring(leaf.shape(p.brass), (-sx * 1.0, 0, -.08), 'z', .98, .06, .12, sides=14)
        leaf.shape(p.brass).box((-sx * 1.0, 0, -.12), (.9, .1, .06))
        leaf.shape(p.amber).dome((-sx * 1.0, .45, -.1), (.12, .12, .05), sides=6, bands=2, sweep=180)
        brass.box((x, 2.55, -.55), (1.4, .1, .1))


# ---------------------------------------------------------------- 1. the lighthouse
def lighthouse(world, where):
    p = world.p
    start, end = where['lighthouse']
    floor = world.model('RaptureMarbleFloor', _marble_floor)
    bay = world.model('RaptureLighthouseBay', I.hall_bay, high=10.0)
    for z in range(int(start) + 4, int(end) - 3, 8):
        world.put(floor, 0, z)
        for side in (-1, 1):
            world.side(bay, side, LIGHTHOUSE_HALF + .3, z)
    world.put(world.model('RaptureCeilingHigh', I.ceiling, high=10.5), 0, start + 8.0)
    world.put(world.model('RaptureCeilingHigh', I.ceiling, high=10.5), 0, start + 16.0)
    # The arch out of the hall, the founder's bust over it, the banner below the bust.
    arch_z = end - 1.0
    world.put(world.model('RaptureLighthouseArch', _arch_wall), 0, arch_z)
    # The founder's bust on a tall plinth at the left of the lane, turned to the player coming in, the banner of
    # his creed hanging down the plinth's face; a second banner over the arch.
    bust_z = start + 27.0
    world.put(world.model('RaptureBustPlinth', _bust_plinth), -5.4, bust_z, yaw=150)
    world.put(world.model('RaptureBust', M.founder_bust), -5.4, bust_z, y=2.6, yaw=150, scale=.8)
    world.put(world.model('RaptureArchBanner', M.banner, wide=5.0, long=1.6), 0, arch_z - .6, y=9.6)
    # The bathysphere waiting in its moon pool on the left, door open; a stair down along the right wall.
    # The bathysphere waits across the lane in its moon pool, both doors open: the player boards it and walks out of
    # the far door into the glass gallery of the descent.
    world.put(world.model('RaptureMoonPool', lambda node, p_: (node.shape(p_.sea).lathe((0, 0, 0), (0, .02, 0), ((0, 4.2), (1, 4.2)), sides=14),
                                                                  M.ring(node.shape(p_.brass), (0, .05, 0), 'y', 4.4, .1, .3, sides=14, hollow=True))),
              0, where['board'])
    world.put(world.model('RaptureBathyBoard', _bathy_board), 0, where['board'])
    world.side(world.model('RaptureLighthouseStair', I.staircase, high=3.5), 1, 6.2, start + 22.0)


def _bathy_board(node, p):
    door = M.bathysphere(node, p, open_through=True)
    door.rot = euler(y=105)


def _bathy_open(node, p):
    door = M.bathysphere(node, p)
    door.rot = euler(y=-110)


# ---------------------------------------------------------------- 1. the glass galleries: the dive and the city
def galleries(world, where):
    p = world.p
    rib = world.model('RaptureRib', M.gallery_rib, half=TUBE)
    floor = world.model('RaptureGalleryFloor', M.gallery_floor, half=TUBE)
    start, end = where['dive'][0], where['city'][1]
    z = start + 2.0
    while z < end - 2:
        world.put(floor, 0, z + 4.0)
        world.put(rib, 0, z)
        z += 8.0
    for a, b in (where['tunnel'], where['flood']):
        z = a + 1.0
        while z < b - 1:
            world.put(world.model('RaptureTunnelFloor', M.gallery_floor, half=HALL), 0, z + 4.0)
            world.put(world.model('RaptureTunnelRib', M.gallery_rib, half=HALL), 0, z)
            z += 8.0


def dive(world, where, statue_z):
    """Outside the glass on the way down: the dark sea, the bronze giant standing on its spire of rock to the right,
    kelp on the rocks below the glass, a few lit markers on the sea floor far down."""
    p = world.p
    world.put(world.model('RaptureGiantStatue', M.giant_statue), 15.5, statue_z, y=-17.0, yaw=160, scale=1.3)
    world.put(world.model('RaptureRockSpire', _rock_spire), 15.5, statue_z, y=-42.0)
    kelp = world.model('RaptureKelp', _kelp, high=14.0)
    start, end = where['dive']
    index = 0
    z = start + 6.0
    while z < end:
        side = -1 if index % 2 else 1
        if not (side > 0 and abs(z - statue_z) < 14):
            world.put(kelp, side * (TUBE + 6.0 + (index % 3)), z, y=-9.0, yaw=50 * index)
        world.put(world.model('RaptureReef', _reef), -side * (TUBE + 2.5), z + 4.0, y=-1.2, yaw=37 * index)
        index += 1
        z += 8.0


def _reef(node, p):
    """Rocks and coral at the foot of the glass, below the floor's edge: low enough not to hide anybody."""
    node.shape(p.stone).box((0, .4, 0), (2.4, 1.6, 3.0), taper=(.6, .7))
    for k, (x, z, h) in enumerate(((-.3, -.6, 1.4), (.4, .8, 1.1), (.1, 1.5, .9))):
        node.shape(p.red if k % 2 else p.brass).tube((x, .9, z), (x + .2, 1.1 + h, z + .1), .12, .04, sides=5)
    node.shape(p.green).dome((.6, 1.1, -.6), (.5, .4, .5), sides=6, bands=2, sweep=180)


TOWERS = (  # (side, out, z from the city's start, height above the lane, width, sign, variant)
    (-1, 22.0, 4.0, 30.0, 8.0, 'pink', 0), (1, 18.0, 10.0, 26.0, 7.0, 'teal', 1), (-1, 26.0, 18.0, 38.0, 9.0, 'green', 2),
    (1, 24.0, 22.0, 36.0, 9.0, 'pink', 3), (-1, 21.0, 34.0, 24.0, 7.0, 'teal', 4), (1, 19.0, 40.0, 30.0, 8.0, 'green', 5),
    (-1, 25.0, 50.0, 34.0, 8.0, 'pink', 6), (1, 26.0, 56.0, 40.0, 10.0, 'teal', 7), (-1, 20.0, 64.0, 28.0, 7.0, 'green', 8),
    (1, 18.5, 72.0, 24.0, 7.0, 'pink', 9), (-1, 24.0, 80.0, 36.0, 9.0, 'teal', 10), (1, 22.0, 90.0, 32.0, 8.0, 'green', 11),
    (-1, 22.0, 98.0, 30.0, 8.0, 'pink', 12),
)


def city(world, where, lit_now, whale_z=-1e9):
    """The towers of the city round the gallery, rising out of the deep: the ones beyond the point the player can see
    when the lights come on (`lit_now` metres along) stand lit; the nearer ones are staged (rapture_stage.city_lights).
    Glass tubes link them high over the lane. -> [(side, out, z, model)] of the towers to be staged."""
    start, end = where['city']
    staged = []
    for index, (side, out, dz, high, wide, sign, variant) in enumerate(TOWERS):
        z = start + dz
        name = world.model(f'RaptureTower{index}', M.tower, high=high, wide=wide, sign=sign, variant=variant)
        if abs(z - whale_z) < 9.0:
            continue
        if z < start + lit_now:
            staged.append((side, out, z, index, high, wide, sign, variant))
        else:
            world.side(name, side, out, z)
    for k, dz in enumerate((24.0, 60.0, 88.0)):
        world.put(world.model(f'RaptureTubeLink{k}', M.glass_tube_link, length=40.0, high=16.0 + k * 2), 0, start + dz)
    for k, (side, dz) in enumerate(((1, 8.0), (-1, 16.0), (1, 30.0), (-1, 38.0), (1, 54.0), (-1, 66.0), (1, 78.0), (-1, 86.0))):
        world.side(world.model(f'RaptureNeonLogo{k % 5}', M.neon_logo, kind=k), side, TUBE + 3.6, start + dz, y=3.0, turn=25)
    kelp = world.model('RaptureKelpNear', _kelp, high=11.0)
    for dz in range(4, int(end - start), 12):
        world.put(kelp, TUBE + 1.8, start + dz, y=-4.0, yaw=33 * dz)
    return staged


def dock(world, where):
    """The bathysphere station: a bulkhead across the lane round the docked sphere (staged), deco lamps."""
    world.put(world.model('RaptureBulkhead', _bulkhead), 0, where['dock'] - 1.6)


# ---------------------------------------------------------------- 2. the halls
def halls(world, where, keep=()):
    """The welcome hall, the arcade, the theatre and the promenade: walls either side every eight metres, a coffered
    ceiling, floors; each with its own furniture."""
    p = world.p
    floor = world.model('RaptureMarbleFloorHall', _marble_floor, half=HALL)
    ceil = world.model('RaptureCeiling', I.ceiling, half=HALL + .3)
    bay, door_bay = world.model('RaptureHallBay', I.hall_bay), world.model('RaptureHallBayDoor', I.hall_bay, door=True)
    start = where['welcome'][0]
    end = where['flood'][0]
    index = 0
    z = start + 4.0
    while z < end:
        in_tunnel = where['tunnel'][0] + 3 <= z <= where['tunnel'][1] - 4.5
        in_theatre = where['theatre'][0] - 1 <= z <= where['theatre'][1] + 1
        if in_theatre:
            world.put(world.model('RaptureWoodFloorHall', _wood_floor, half=HALL), 0, z)
            world.put(ceil, 0, z)
            for side in (-1, 1):
                if not any(a <= z <= b and s == side for a, b, s in keep):
                    world.side(world.model(f'RaptureTheatreBay{(index + side) % 3 == 0}', I.theatre_bay, box=(index + side) % 3 == 0), side, HALL + .3, z)
        elif not in_tunnel:
            world.put(floor, 0, z)
            world.put(ceil, 0, z)
            # The welcome hall's and the promenade's walls are built by rapture_hallfit, round their doorways.
            if where['welcome'][0] <= z < where['welcome'][1] or where['guardian'][0] <= z < where['flood'][0]:
                index += 1
                z += 8.0
                continue
            for side in (-1, 1):
                if not any(a <= z <= b and s == side for a, b, s in keep):
                    world.side(door_bay if (index + (side > 0)) % 3 == 0 else bay, side, HALL + .3, z)
        index += 1
        z += 8.0
    # The welcome hall: chandeliers, the banner across it high up.
    a, b = where['welcome']
    for k, z in enumerate(range(int(a) + 10, int(b) - 8, 16)):
        world.put(world.model('RaptureChandelier', I.chandelier), 0, z, y=9.0)
    world.put(world.model('RaptureWelcomeBanner', I.big_banner, wide=7.5, long=2.0), 0, a + 30.0, y=8.9)
    world.put(world.model('RaptureWelcomeBanner', I.big_banner, wide=7.5, long=2.0), 0, a + 54.0, y=8.9)


def arcade(world, where, doors=()):
    """Shops either side with neon over their doors, the clown machines between them, posters, the ceiling leaking
    beside the lane. A shop door stands behind each citizen who steps out of one (`doors`: (x, z))."""
    p = world.p
    a, b = where['arcade'][0], where['tunnel'][0]
    signs = ('pink', 'teal', 'green')
    door_spots = [(x, z) for _, x, z in doors]
    index = 0
    z = a + 4.0
    while z < b - 2:
        for side in (-1, 1):
            # A shop whose door is behind a citizen who steps out there, else alternate shops and machines.
            near = [dz for x, dz in door_spots if x * side > 0 and abs(dz - z) < 4.5]
            zz = (near[0] - 2.5 * (-side)) if near else z         # the shop's door (2.5 m along its face) behind the citizen
            world.side(world.model(f'RaptureShop{(index + side) % 3}', I.shopfront, sign=signs[(index + side) % 3], variant=index % 3), side, HALL - .02, zz)
            if not near and (index + (side > 0)) % 2 == 0:
                world.dress(world.model('RaptureVending', I.vending_clown), side * (HALL - 1.1), z + 3.6, yaw=0 if side < 0 else 180, radius=1.2)
            if (index + (side < 0)) % 2:
                world.side(world.model(f'RapturePoster{index % 3}', I.poster, kind=index), side, HALL - .32, z - 3.8)
        if index % 2 == 0:
            world.dress(world.model('RaptureLeak', I.leak), (-1 if index % 4 else 1) * 5.0, z + 1.0, radius=1.0)
        index += 1
        z += 8.0


def theatre(world, where):
    """The theatre's foyer: the stage on the right behind a footlit apron, the grand staircases on the left, plaster
    figures frozen on plinths, posters, spotlights on the stage."""
    p = world.p
    a, b = where['theatre']
    for side, dz in STAGES:
        world.side(world.model('RaptureStage', I.proscenium, wide=11.0, high=7.5), side, HALL + 1.4, a + dz, turn=28)
    world.side(world.model('RaptureStair', I.staircase, high=4.0), -1, HALL - 1.7, a + 22.9)     # its landing carries the first bridge (rapture_hallfit)
    world.side(world.model('RaptureStair', I.staircase, high=4.0), 1, HALL - 1.7, a + 56.7)      # and the second
    plinth = world.model('RapturePlinth', I.plinth)
    poses = (('thug', 'cower'), ('gunman', 'reach'), ('bird', 'dance'), ('thug', 'pray'), ('gunman', 'cower'), ('bird', 'reach'))
    for k, (dz, side) in enumerate(((4.0, -1), (4.0, 1), (12.0, -1), (14.0, 1), (38.0, -1), (40.0, 1), (64.0, 1), (68.0, -1))):
        x, z = side * 6.9, a + dz
        kind, pose = poses[k % len(poses)]
        if world.free(x, z, radius=1.3):
            world.put(plinth, x, z)
            world.put(world.model(f'RapturePlaster{kind}{pose}', lambda node, p_, kind=kind, pose=pose: C.plaster(node, p_, kind, pose)),
                      x, z, y=.92, yaw=(90 if side < 0 else -90) + (k % 3 - 1) * 25 - side * 30)
            world.dressed.append((x, z))
    for k, dz in enumerate((10.0, 18.0, 40.0, 48.0)):
        world.side(world.model(f'RapturePoster{k % 3}', I.poster, kind=k), -1 if k % 2 else 1, HALL - .32, a + dz)


def promenade(world, where, stump_z):
    """Where the guardian walks: the hall continues; two broken piers stand in the lane where the lintel will fall."""
    world.put(world.model('RaptureStump', _stump), -1.625, stump_z)
    world.put(world.model('RaptureStump', _stump), 1.625, stump_z, yaw=180)


def _stump(node, p):
    """A broken deco pier standing where a bar's left post collides (0.75 m square, to just under the beam), its top
    shattered, the lit chevrons of its face cracked."""
    from ..obstacle_shells import UNDERSIDE
    low = UNDERSIDE['LimboShort']
    node.shape(p.teal).box((0, low / 2, 0), (.75, low, .75))
    node.shape(p.brass).box((0, .2, -.381), (.75, .4, .012))
    for k in range(3):
        node.shape(p.amber).box((0, 0, 0), (.32, .05, .012), rot=euler(z=30 * (-1) ** k), at=(0, .7 + k * .2, -.382))
    node.shape(p.teal).box((0, 0, 0), (.4, .3, .4), rot=euler(z=20, x=10), at=(.12, low + .05, .1))      # the shattered top
    node.shape(p.stone).box((0, 0, 0), (.4, .25, .3), rot=euler(y=30), at=(-.5, .12, -.3))               # rubble at its foot


# ---------------------------------------------------------------- 3. the office and the core chamber
def office(world, where):
    p = world.p
    a, b = where['office']
    wall = world.model('RapturePanelling', I.panelling, high=7.0)
    floor = world.model('RaptureWoodFloor', _wood_floor, half=OFFICE_HALF)
    z = a + 2.0
    while z < b:
        world.put(floor, 0, z + 2.0)
        world.side(wall, -1, OFFICE_HALF + .3, z + 2.0)
        z += 8.0
    for dz in (2.0, 10.0, 18.0, 26.0):
        world.put(world.model('RaptureCeilingOffice', I.ceiling, half=OFFICE_HALF + .3, high=7.0), 0, a + dz)
    world.side(wall, 1, OFFICE_HALF + .3, a + 2.0)
    world.side(wall, 1, OFFICE_HALF + .3, a + 26.0)
    world.put(world.model('RaptureOfficeDoor', _arch_wall, half_open=4.4, top=6.6, out=OFFICE_HALF + .6, high=7.2), 0, b + .5)
    world.put(world.model('RaptureRug', I.rug), -3.2, a + 12.0)
    world.side(world.model('RaptureCabinet', I.cabinet), -1, OFFICE_HALF - .1, a + 7.0)
    world.side(world.model('RaptureArmchair', I.armchair), 1, 4.8, a + 7.0, turn=40)
    world.side(world.model('RaptureCabinet', I.cabinet), 1, OFFICE_HALF - .1, a + 23.5)
    world.side(world.model('RaptureSeaWindow', I.sea_window, high=6.5, wide=16.0), 1, OFFICE_HALF + .2, a + 11.8)
    world.side(world.model('RaptureDesk', I.desk), -1, 4.6, a + 12.0)
    world.side(world.model('RapturePhotoWall', I.photo_wall), -1, OFFICE_HALF, a + 14.0)
    world.side(world.model('RaptureGolfBag', I.golf_bag), -1, 4.4, a + 16.5)
    world.put(world.model('RaptureBustOffice', M.founder_bust), -5.0, a + 5.0, yaw=110, scale=.55)


def chamber(world, where, keep_left=()):
    """The core chamber: a steel catwalk, a rail on the left over the pit the giant rises from, transformers on the
    right, the core itself beyond them, the glass dome's ribs every eight metres overhead."""
    p = world.p
    a, b = where['core']
    floor = world.model('RaptureSteelFloor', _steel_floor)
    rail, rib = world.model('RaptureRail', _railing), world.model('RaptureDomeRib', H.dome_rib)
    machine = world.model('RaptureMachine', _machine)
    z = a + 2.0
    index = 0
    while z < b:
        world.put(floor, 0, z + 2.0)
        world.put(rail, -7.0, z + 2.0)
        world.put(rib, 0, z)
        if all(abs(z + 4.0 - (a + dz)) > 9.0 for dz in CORES) and z + 4.0 < a + OPENS:     # beyond: the bank
            world.side(machine, 1, 8.6, z + 4.0)
        index += 1
        z += 8.0
    for k, dz in enumerate(CORES):
        world.put(world.model('RaptureCore', H.core), CORE_X, a + dz, y=0.0)
    world.put(world.model('RaptureEndWindow', H.end_window), 0, where['window'])
    # The pit side: deco pylons rising out of the dark every eight metres, a conduit run along the rail.
    world.coils = []
    pylon, coil, pipes = world.model('RapturePylon', H.deco_pylon), world.model('RaptureTesla', H.tesla_machine), world.model('RapturePipes', _pipe_run)
    z = a + 6.0
    index = 0
    while z < where['boss'] - 8:
        world.side(pylon, -1, 9.2 + (index % 2) * 1.2, z, y=0.0)
        world.side(pipes, -1, 7.9, z)
        if all(abs(z - (a + dz)) > 10.0 for dz in CORES):
            if z < a + OPENS:
                world.side(pipes, 1, 8.0, z + 4.0)
            if index % 2:
                if z < a + OPENS:
                    world.side(coil, 1, 10.6, z)
                    world.coils.append((10.6, z))
                else:                                   # on the transformer bank's roof (rapture_corefit)
                    world.side(coil, 1, 8.6, z, y=6.5)
                    world.coils.append((8.6, z, 6.5))
        index += 1
        z += 8.0
    # The ring of four machines where the giant comes to rest.
    for x, dz in ((-9.0, -5.0), (9.0, -5.0), (-9.5, 6.0), (9.5, 6.0)):
        world.side(coil, 1 if x > 0 else -1, abs(x), where['boss'] + dz)


def view_bulkhead(modkit=True):
    from ..modelkit import Node
    from .rapture_palette import Palette
    root = Node('RaptureViewBulkhead')
    _bulkhead(root, Palette(True))
    return root


def fittings(world, where):
    """What says at a glance that this is the sunken city, through the halls and the office: the clown machine near
    the lane with its lit face, health stations with their red cross, the tonic kiosk with its two little statues,
    propaganda posters on the walls; in the office the revival chamber, the putting green and a great bust."""
    from . import rapture_guardian as G
    a, b = where['welcome']
    world.dress(world.model('RaptureVendingHero', I.vending_clown), -4.9, a + 21.0, yaw=35, radius=1.3)
    world.dress(world.model('RaptureVendingHero', I.vending_clown), 4.9, where['arcade'][0] + 14.0, yaw=145, radius=1.3)
    health = world.model('RaptureHealth', I.health_station)
    kiosk = world.model('RaptureKiosk', I.garden_kiosk, girl=G.girl)
    on_wall = lambda name, side, out, z: world.free(side * 8.0, z, radius=2.2) and (world.side(name, side, out, z) or True)
    for side, z in ((1, a + 12.0), (-1, a + 44.0), (1, where['arcade'][0] + 28.0), (-1, where['guardian'][0] + 22.0), (-1, where['guardian'][0] + 40.0)):
        on_wall(health, side, HALL - .55, z)
    for side, z in ((-1, where['arcade'][0] + 10.0), (1, where['guardian'][0] + 12.0)):
        on_wall(kiosk, side, HALL - .45, z)
    for k, z in enumerate(range(int(a) + 6, int(where['flood'][0]) - 4, 16)):
        if where['theatre'][0] - 2 < z < where['theatre'][1] + 2 or where['tunnel'][0] - 2 < z < where['tunnel'][1] + 2:
            continue
        if z < b or where['guardian'][0] <= z:              # the galleries' walls carry their own (rapture_hallfit)
            continue
        world.side(world.model(f'RapturePropaganda{k % 3}', I.propaganda, kind=k), -1 if k % 2 else 1, HALL - .3, z)
    o = where['office'][0]
    world.side(world.model('RaptureVita', I.vita_chamber), -1, OFFICE_HALF - 1.0, o + 24.5)
    world.put(world.model('RapturePutting', I.putting_strip), 3.6, o + 16.0)
    world.put(world.model('RaptureBustOfficePlinth', _bust_plinth), 4.6, o + 25.4, yaw=215, scale=.7)
    world.put(world.model('RaptureBustOfficeBig', M.founder_bust), 4.6, o + 25.4, y=1.8, yaw=215, scale=.7)
