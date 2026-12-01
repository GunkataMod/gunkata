"""The places of System Failure: ground, architecture and static dressing, one function per place; the obstacle
shells and the platforms raised enemies stand on.

The route (z = 3 t): the lobby of a government building (in from the street, through the metal detector past the
security desk, down a long hall of square marble columns under a mezzanine, to the elevators); up the elevator
shaft; out across an office roof at night among the towers (vents, air handlers, water towers, the glass tower on
the right that the helicopter goes into), to the roof's edge and a leap; down onto the deck of a flatbed trailer on
an elevated freeway (stalled cars in the lanes beside it, gantries, an overpass, the city below), to the end where
the world turns to falling code and a phone booth stands in the lane.

Every place lines the route with something every eight metres inside nine metres of the lane and keeps tall things
off the spots enemies stand on (World.spots, from halo_places).
"""
from ..modelkit import euler
from ..obstacle_shells import CENTRES, UNDERSIDE
from . import matrix_models as M
from .halo_places import World, _octagon            # noqa: F401  (World is the level's container too)
from .matrix_palette import ROAD, SPEED


# ---------------------------------------------------------------- ground
def ground(duration, where):
    """The .pw_geo: a floor collider under the lane everywhere (y = 0), and a visible ground just under the floor of
    each place: the lobby's and the roof's are props, so it is far down under the roof (the street below), and at
    the freeway's road level beyond the leap."""
    from ..export import VERSION
    from ..terrain import SLICE, _face, _mesh
    last = int((duration * SPEED + 60) // SLICE) + 1
    slices, chunks = [], []
    roof0, gap1 = where['shaft'][0], where['gap'][1]
    for index in range(-1, last + 1):
        z = index * SLICE
        mesh = _mesh(index)
        for near in (z, z + SLICE / 2):
            far = near + SLICE / 2
            middle = (near + far) / 2
            y = -.12 if middle < roof0 else (-40.0 if middle < gap1 else ROAD - .25)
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


def tiles(world, name, fill, start, end, *args):
    """Sixteen-metre tiles from `start` to `end`, the last one pulled back so that nothing reaches past `end`."""
    key = world.model(name, fill, *args)
    z = start + 8.0
    while z + 8.0 < end:
        world.put(key, 0, z)
        z += 16.0
    world.put(key, 0, end - 8.0)


def reserve(world, x, z, half_x, half_z):
    """Keep the loops' dressing off a set piece's ground: World.dress refuses anything near these points."""
    k = 0.0
    while k <= 1.0:
        for f in (0.0, .5, 1.0):
            world.spots.append((x - half_x + 2 * half_x * f, z - half_z + 2 * half_z * k))
        k += .25


# ---------------------------------------------------------------- obstacle shells
def place_of(where, z):
    if z < where['shaft'][0]:
        return 'Lobby'
    if z < where['gap'][1]:
        return 'Roof'
    return 'Freeway'


def _pillar_shell(node, p, style, wide):
    """What stands round one of the game's pillars: up to the collider's height (4 m) exactly its width; what is
    above is out of reach."""
    tall = 4.003 if wide < .8 else 4.14
    half, proud = wide / 2, .012
    z = -(half + proud / 2)
    if style == 'Lobby':                                   # a square marble column of the hall, floor to ceiling
        marble, vein = node.shape(p.marble), node.shape(p.vein)
        _octagon(marble, 'y', 0, M.CEILING, half, half)
        vein.box((0, .2, z), (wide, .4, proud))                                     # the plinth's pale band
        for x, y0, y1, turn in ((-.18, .6, 2.6, 7), (.14, 1.7, 3.8, -6), (-.04, 2.9, 4.0, 3)):
            vein.box((0, 0, 0), (.03, y1 - y0, proud), rot=euler(z=turn), at=(x, (y0 + y1) / 2, z - .001))
        vein.box((0, M.CEILING - .4, 0), (wide + .2, .5, wide + .2), taper=(1.1, 1.1))   # the capital at the ceiling
        node.shape(p.gold).box((0, 1.0, z - .002), (wide, .04, proud))
    elif style == 'Roof':                                  # a square duct riser with a cowl on top, and its tag
        steel, dark = node.shape(p.steel), node.shape(p.black)
        _octagon(steel, 'y', 0, tall, half, half)
        for y in (.9, 2.1, 3.3):
            dark.box((0, y, z - .001), (wide, .05, proud))                          # its flanges
        node.shape(p.amber).box((.2, 2.7, z - .002), (.12, .18, proud))
        steel.box((0, tall + .25, 0), (wide + .3, .5, wide + .3), taper=(.6, .6))
        steel.box((0, tall + .6, 0), (wide + .1, .2, wide + .1))
    else:                                                  # a loose sign hanging on chains from the gantry overhead
        green, white = node.shape(p.green), node.shape(p.white)
        _octagon(green, 'y', .03, tall, half, half)
        white.box((0, 2.0, z - .001), (wide - .1, 3.6, proud))
        green.box((0, 2.0, z - .002), (wide - .16, 3.5, proud))
        for k in range(4):
            white.box((0, 3.2 - .8 * k, z - .003), (wide * .7 - .1 * (k % 2), .12, proud))
        node.shape(p.white).box((0, .6, z - .004), (.3, .3, proud))                # an exit-number tab
        for side in (-1, 1):                                                     # its edges, seen as the player passes
            sx, flat = side * (half + .002), .004                             # flush with its sides: no wider than the collider
            white.box((sx, 2.0, 0), (flat, 3.9, .06))
            node.shape(p.steel).box((sx, 2.0, -half * .6), (flat, 3.6, .05))
            node.shape(p.steel).box((sx, 2.0, half * .6), (flat, 3.6, .05))
            for y in (.6, 1.6, 2.6, 3.5):
                node.shape(p.black).box((side * (half + .0025), y, 0), (flat, .05, wide * .8))    # the bracket bolts and stiffeners
            node.shape(p.amber).box((side * (half + .0025), 3.8, 0), (flat, .12, .2))
        white.box((0, 2.0, half + .002), (wide - .1, 3.6, .004))                       # its back face, sign-back grey and white
        node.shape(p.steel).box((0, 2.0, half + .003), (wide - .2, 3.4, .004))
        for x in (-half * .7, half * .7):
            node.shape(p.steel).tube((x, tall, 0), (x * 1.6, 5.0, 0), .03, sides=4)   # chains up to the truss
        node.shape(p.steel).box((0, 5.15, 0), (2.2, .2, .3))


def _bar_shell(node, p, style, kind, modkit):
    """What stands round one of the game's bars: a beam whose underside is the bar's, on two posts, exactly the
    collider's in the Gunkata build; what is added is above the beam or beyond the posts."""
    low = UNDERSIDE[kind] - (.003 if modkit else .03)     # 3 mm proud of the collider all round, so none of it shows through
    if modkit:
        beam, deep, top, posts, post_wide = 4.006, .756, low + .756, 1.625, .756
    else:
        beam, deep, top, posts, post_wide = 4.5, 1.0, 2.46, 1.68, 1.14
    proud, front = .012, -deep / 2 - .006
    middle, half_y, half_z = (low + top) / 2, (top - low) / 2, deep / 2
    if style == 'Lobby':                                   # a marble lintel fallen across two broken column stumps
        marble, vein = node.shape(p.marble), node.shape(p.vein)
        _octagon(marble, 'x', -beam / 2, beam / 2, half_z, half_y, centre=(0, middle))
        vein.box((0, low + .06, front), (beam, .05, proud))
        for x in (-1.2, .3, 1.5):
            vein.box((0, 0, 0), (.04, half_y * 1.6, proud), rot=euler(z=20), at=(x, middle, front - .001))
        node.shape(p.gold).box((0, low + .14, front - .002), (1.4, .05, proud))
        for end in (-1, 1):
            _octagon(marble, 'y', 0, low, post_wide / 2, half_z, centre=(end * posts, 0))
            vein.box((end * posts, .2, front), (post_wide, .4, proud))
            marble.box((0, 0, 0), (.7, .5, deep), rot=euler(z=end * 25), at=(end * (beam / 2 + .3), top + .1, 0))   # the broken ends
    elif style == 'Roof':                                  # a big square duct across the roof on two steel stands
        steel, dark = node.shape(p.steel), node.shape(p.black)
        _octagon(steel, 'x', -beam / 2, beam / 2, half_z, half_y, centre=(0, middle))
        for x in (-1.3, 0, 1.3):
            dark.box((x, middle, front), (.05, half_y * 2, proud))
        node.shape(p.amber).box((0, low + .07, front - .001), (1.6, .06, proud))
        for end in (-1, 1):
            _octagon(steel, 'y', 0, low, post_wide / 2, half_z, centre=(end * posts, 0))
            steel.box((end * (beam / 2 + .45), middle, 0), (.9, half_y * 2, deep))      # the duct turns down into the roof
            steel.box((end * (beam / 2 + .7), middle / 2, 0), (.4, middle, deep))
    else:                                                  # the gantry's sign over our lane: duck under its edge
        green, white, steel = node.shape(p.green), node.shape(p.white), node.shape(p.steel)
        _octagon(green, 'x', -beam / 2, beam / 2, half_z, half_y, centre=(0, middle))
        white.box((0, low + .05, front), (beam, .05, proud))
        node.shape(p.amber).box((0, low + .12, front - .001), (beam - .4, .06, proud))
        white.box((0, middle + .05, front - .001), (beam - .3, half_y * 1.4, proud))
        green.box((0, middle + .05, front - .002), (beam - .4, half_y * 1.25, proud))
        for k in range(2):
            white.box((-.5 + .4 * k, middle + .17 - .2 * k, front - .003), (beam * (.55 - .15 * k), .08, proud))
        for end in (-1, 1):
            _octagon(steel, 'y', ROAD, low, post_wide / 2, half_z, centre=(end * posts, 0))
        for x in (-1.6, 1.6):
            steel.tube((x, top, 0), (x, 5.1, 0), .04, sides=4)                      # hangers up to the truss
        steel.box((0, 5.15, 0), (3.6, .2, .3))


def shells(world, where, modkit):
    """A shell round every ordinary pillar and bar of the chart, in the style of the place it stands in; on the
    freeway each also has a gantry over it."""
    wide = .756 if modkit else .86
    truss = world.model('MatrixGantryBare', M.gantry, False)
    for row in world.chart.beat_data():
        z = float(row['time']) * SPEED + .5
        style = place_of(where, z)
        for obstacle in row['obstacles']:
            kind = obstacle['type']
            if kind == 'Sidestep':
                world.put(world.model(f'ShellMatrix{style}Pillar', _pillar_shell, style, wide), CENTRES[obstacle['placement']], z)
            else:
                world.put(world.model(f'ShellMatrix{style}{kind}', _bar_shell, style, kind, modkit), 0.0, z)
        if style == 'Freeway' and row['obstacles']:
            world.put(truss, 0, z)


# ---------------------------------------------------------------- platforms for raised enemies
def _pad(node, p, style, high, x):
    """A bare deck at the enemy's feet (y = 0 of the model) and what holds it up, behind the figure: a post straight
    down out at the side, or, near the middle of the lane, an arm out to a post beyond the lane."""
    deck = {'Lobby': p.marble, 'Roof': p.steel, 'Freeway': p.steel}[style]
    node.shape(deck).box((0, -.08, 0), (1.5, .16, 1.1))
    node.shape(p.gold if style == 'Lobby' else p.amber).box((0, -.17, -.56), (1.5, .04, .02))
    reach = 0.0 if abs(x) > 2.4 else (3.6 - abs(x)) * (1 if x >= 0 else -1)
    post = p.gold if style == 'Lobby' else p.steel
    foot = high - (ROAD if style == 'Freeway' else 0.0)
    if reach:
        node.shape(post).box((reach / 2, -.12, .5), (abs(reach) + .2, .12, .12))
    node.shape(post).box((reach, -foot / 2, .5), (.16, foot, .16))
    if style == 'Roof':
        node.shape(p.steel).box((reach, -foot + .1, .5), (.6, .2, .6))


def pads(world, where):
    """A platform under every raised enemy, except on the lobby's mezzanine, which is its own floor."""
    seen = set()
    for x, y, z in world.chart.raised:
        key = (round(x, 1), round(y, 1), round(z, 1))
        if key in seen:
            continue
        seen.add(key)
        style = place_of(where, z)
        if style == 'Lobby' and abs(x) >= M.BALCONY_EDGE + .3 and abs(y - M.BALCONY_Y) < .05:
            continue
        if style == 'Freeway' and abs(z - where['overpass']) < 4.8 and abs(y - 4.0) < .05:
            continue                                       # on the overpass's deck
        name = world.model(f'MatrixPad{style}{round(y)}{"M" if abs(x) <= 2.4 else "S"}{"L" if x < 0 else "R"}', _pad, style, y, x)
        world.put(name, x, z + .25, y)


# ---------------------------------------------------------------- 1. the lobby
def bays(where):
    """z of the middle of every eight-metre bay of the lobby: its arcade columns stand there."""
    start, _ = where['lobby']
    found, z = [], start + 4.0
    while z < where['doors']:
        found.append(z)
        z += 8.0
    return found


def lobby(world, where):
    """The hall: floor, bays of wall and mezzanine either side every eight metres, the street front behind, the
    metal detector, the x-ray belt and the security desk, benches, planters and directory boards in the strips the
    chart leaves free, and the elevator wall at the end."""
    start, end = where['lobby']
    doors = where['doors']
    tiles(world, 'MatrixLobbyFloor', M.lobby_floor, start, doors)
    bays_by_damage = [world.model(f'MatrixLobbyBay{k}', M.lobby_bay, True, k) for k in range(4)]
    z = start + 4.0
    first_shot = where['shootout']
    while z < doors:
        damage = 0 if z < first_shot else min(3, 1 + int((z - first_shot) / (doors - first_shot) * 3))
        world.side(bays_by_damage[damage], -1, 0.0, z)
        world.side(bays_by_damage[max(0, damage - (int(z) % 2))], 1, 0.0, z)
        z += 8.0
    world.put(world.model('MatrixEntrance', M.entrance), 0, -2.6)
    world.put(world.model('MatrixDetector', M.metal_detector), 0, where['detector'])
    world.put(world.model('MatrixXray', M.xray), -2.2, where['detector'] - 2.4)
    world.side(world.model('MatrixDesk', M.security_desk), 1, 5.6, where['desk'] - .5)
    world.put(world.model('MatrixElevators', M.elevator_wall), 0, doors)
    bench, plant, board = world.model('MatrixBench', M.bench), world.model('MatrixPlanter', M.planter), world.model('MatrixDirectory', M.directory)
    index = 0
    z = start + 18.0
    while z < doors - 6:
        for side in (-1, 1):
            pick = (index + (side > 0)) % 3
            if pick == 0:
                world.dress(bench, side * 6.6, z + 2.0, 0, radius=1.2)
            elif pick == 1:
                world.dress(plant, side * 4.6, z + 4.0, 0, radius=1.0)
            else:
                world.dress(board, side * 6.4, z + 1.0, 0 if side < 0 else 0, radius=1.0)
            world.dressed.append((side * M.ARCADE_X, z))
        index += 1
        z += 8.0


# ---------------------------------------------------------------- 2. the roof
def roof(world, where, clear=(), tower=None):
    """The roof: membrane and parapets, air handlers, vent stacks, skylights, water towers and a mast, a stair house
    by the hatch the player comes up through; the skyline beyond (towers at 16 to 34 m); the glass tower on the
    right. `clear`: (z0, z1) stretches on the right kept open for the helicopter."""
    start, end = where['roof']
    tiles(world, 'MatrixRoof', M.roof_tile, start - 1.0, end)
    if tower:
        face, z = tower
        world.put(world.model('MatrixGlassTower', M.glass_tower), face, z, yaw=180)
    world.put(world.model('MatrixStairHouse', M.stair_house), -5.4, start + 1.0)
    world.put(world.model('MatrixHelipad', M.helipad), 0, start + 12.0)
    ac, vent, sky = world.model('MatrixAC', M.ac_unit), world.model('MatrixVent', M.vent_stack), world.model('MatrixSkylight', M.skylight)
    tank, mast = world.model('MatrixWaterTower', M.water_tower), world.model('MatrixMast', M.antenna)
    towers = [world.model(f'MatrixTower{v}', M.tower, 12.0 + 2 * v, 14.0, 26.0 + 9 * v, v) for v in range(4)]
    index = 0
    z = start + 6.0
    while z < end - 4:
        for side in (-1, 1):
            open_right = side > 0 and any(a <= z <= b for a, b in clear)
            pick = (index * 2 + (side > 0)) % 5
            if open_right:                                 # under the helicopter: only low plant
                if index % 2:
                    world.dress(ac, side * 6.6, z + 2.0, 0, radius=1.8)
                else:
                    world.dress(sky, side * 6.0, z + 3.0, 0, radius=1.4)
            else:
                if pick == 0:
                    world.dress(ac, side * 6.6, z + 2.0, 0, radius=1.8)
                elif pick == 1:
                    world.dress(vent, side * 5.0, z + 3.0, 40 * index, radius=1.0)
                    world.dress(sky, side * 7.0, z + 6.0, 0, radius=1.4)
                elif pick == 2:
                    world.dress(tank, side * 6.6, z + 4.0, 0, radius=2.0)
                elif pick == 3:
                    world.dress(mast, side * 7.4, z + 1.0, 30 * index, radius=1.0)
                    world.dress(vent, side * 5.2, z + 5.0, 20 * index, radius=1.0)
                else:
                    world.dress(sky, side * 5.6, z + 3.0, 0, radius=1.4)
            low = world.model('MatrixVentLow', M.vent_stack)
            world.lined(side, z, low, out=7.6)
            if not (side > 0 and any(a - 20 <= z <= b + 20 for a, b in clear)):
                world.side(towers[(index + (side > 0)) % 4], side, 17.0 + 4 * (index % 3), z + 4.0)
        index += 1
        z += 6.5
    boards = [world.model(f'MatrixBillboard{v}', M.billboard, v) for v in range(2)]
    z, k = start + 26.0, 0
    while z < end - 10:
        side = -1 if k % 2 == 0 else 1
        if not (side > 0 and any(a - 24 <= z <= b + 24 for a, b in clear)):
            world.side(boards[k % 2], side, 12.4, z, y=-6.0)
        z += 38.0
        k += 1


# ---------------------------------------------------------------- 3. the freeway
def freeway(world, where, cars=(), clear=()):
    """The elevated freeway: the road, lamps on the median every 32 m, a gantry every 40 m, the overpass, low city
    blocks beyond and below the barriers, stalled cars in the lanes beside the trailer, and a car under every
    enemy who stands beside it (`cars`: (x, z)). `clear`: (x0, x1, z0, z1) boxes kept free of stalled cars for the
    traffic that moves."""
    start, end = where['freeway']
    dissolve = where['code'] + 10.0                        # beyond here the world is falling code
    tiles(world, 'MatrixRoad', M.road_tile, start, dissolve)
    tiles(world, 'MatrixCodeRoad', M.code_road, dissolve, end)
    lamp = world.model('MatrixLamp', M.lamp_post)
    truss = world.model('MatrixGantry', M.gantry)
    z = start + 10.0
    while z < dissolve:
        world.put(lamp, M.MEDIAN, z)
        z += 32.0
    z = start + 30.0
    while z < dissolve:
        if abs(z - where['overpass']) > 20:
            world.put(truss, 0, z)
        z += 40.0
    world.put(world.model('MatrixOverpass', M.overpass), 0, where['overpass'])
    blocks = [world.model(f'MatrixBlock{v}', M.city_block, 10.0 + 4 * v, v) for v in range(3)]
    far = [world.model(f'MatrixFarTower{v}', M.tower, 14.0, 16.0, 22.0 + 10 * v, v + 1) for v in range(2)]
    index = 0
    z = start + 4.0
    code = [world.model(f'MatrixCodeBlock{v}', M.code_block, 12.0 + 5 * v, 14.0, v) for v in range(3)]
    while z < end:
        if z + 8.0 > dissolve:
            world.side(code[index % 3], -1, 14.0 + 3 * (index % 2), z + 4.0)
            world.side(code[(index + 1) % 3], 1, 12.0 + 3 * (index % 2), z + 4.0)
            index += 1
            z += 14.0
            continue
        world.side(blocks[index % 3], -1, 24.0 + 3 * (index % 2), z + 4.0)
        world.side(blocks[(index + 1) % 3], 1, 16.0 + 3 * (index % 2), z + 4.0)
        if index % 2 == 0:
            world.side(far[index // 2 % 2], 1 if index % 4 else -1, 34.0, z + 8.0)
        index += 1
        z += 14.0
    sedans = [world.model(f'MatrixCar{v}', M.sedan, None, v) for v in range(4)]
    wrecks = [world.model(f'MatrixWreck{v}', M.wrecked_sedan, v) for v in range(3)]
    for k, (x, zz) in enumerate(cars):
        world.put(wrecks[k % 3] if k % 2 else sedans[k % 4], x, zz + .3, ROAD, yaw=(-6, 4, 9, -3)[k % 4])
        world.dressed.append((x, zz))
    # Stalled traffic in the lanes beside the trailer, off every enemy's spot and the moving traffic's ways.
    z = start + 9.0
    index = 0
    while z < dissolve - 10:
        for x in (-3.0, 3.0):                              # the lane left of these is kept for the traffic that moves
            zz = z + (index * 7 + int(x)) % 9
            if any(x0 <= x <= x1 and z0 <= zz <= z1 for x0, x1, z0, z1 in clear):
                continue
            if all(abs(x - a) > 2.0 or abs(zz - b) > 4.5 for a, b in world.dressed + world.spots):
                world.put(sedans[(index + int(x)) % 4], x, zz, ROAD, yaw=(index * 13 % 9) - 4)
                world.dressed.append((x, zz))
        index += 1
        z += 11.0
