"""Fates scenery modules aligned to the v4 route and its fixed shooting surfaces."""

from copy import copy

from ..modelkit import Node
from . import fates_facility as facility
from . import fates_lava as lava
from . import fates_places as places
from . import fates_reactor as reactor
from . import fates_sea as sea
from .fates_palette import SPEED
from .fates_rework_places import pit_span


def depth(chart, bar, beat=1):
    return chart.time(chart.bar(bar, beat)) * SPEED


def row(world, name, start, end, spacing, *, x=0, y=0, scale=1):
    z = start + spacing / 2
    while z < end:
        world.put(name, x, z, y=y, scale=scale)
        z += spacing


def sides(world, name, start, end, spacing, out, *, y=0):
    z = start + spacing / 2
    while z < end:
        for side in (-1, 1):
            world.side(name, side, out, z, y=y)
        z += spacing


def _kerbs(node, p, rail):
    for side in (-1, 1):
        x = side * 2.18
        node.shape(p.black).box((x, -.08, 0), (.27, .16, 8))
        node.shape(getattr(p, rail)).box((x, .008, 0), (.16, .015, 8))


def _piston(node, p, height):
    """A cream generator cylinder with a lit front slot and stacked steel collars."""
    pale, steel, gold = (node.shape(m) for m in (p.bone, p.steel, p.gold))
    pale.lathe((0, 0, 0), (0, height, 0), ((0, 1.5), (.12, 1.1), (.8, 1.1), (1, .68)), sides=12)
    for y in (.2, .48, .83):
        steel.lathe((0, y * height - .2, 0), (0, y * height + .2, 0), ((0, 1.19), (1, 1.19)), sides=12)
    steel.box((1.08, height * .47, 0), (.22, height * .58, .65))
    node.shape(p.pale).box((1.2, height * .47, 0), (.04, height * .47, .19))
    gold.box((1.18, height * .24, 0), (.08, .16, .56))


def _wide_bay(node, p):
    # Keep the corridor's complete floor-to-ceiling rib profile outside the
    # farthest gate aperture. Stretch only the across-lane axis.
    reactor._corridor_bay(node.child(node.name + 'Wall', scale=(1.24, 1, 1)), p)


def _light_portal(node, p):
    reactor.gate(node, p)
    for side in (-1, 1):
        x = side * (reactor.PYLON + .2)
        node.shape(p.pale).box((x, 3.4, -.42), (.34, 4.9, .04))


def _threshold_gate(node, p, out=3.25, wide=1):
    reactor.gate(node.child(node.name + 'Frame', scale=(wide, 1, 1)), p)
    for side in (-1, 1):
        emitter = node.child(f'{node.name}Emitter{side:+d}', at=(side * out, 0, 0), scale=(1.6, 1.35, 1))
        places._pillar_shell(emitter, p, 'Laser', .75 if p.modkit else .86)
        node.shape(p.steel).box((side * out, 5.83, 0), (.9, .94, .75))


def _roller_hoop(node, p, radius):
    hoop = node.child(node.name + 'Ring', at=(0, 1.1, 0))
    reactor._ring_frame(hoop, p, radius)
    # The original clamps sit at the old catwalk width. At this wider gate
    # their role belongs to the outboard piers, outside the v4 guard approaches.
    for shape in hoop.shapes.values():
        shape.triangles[:] = [tri for tri in shape.triangles
                              if not all(abs(x) < 3.5 and -3.03 < y < .01 for x, y, _ in tri)]
    for side in (-1, 1):
        x = side * (radius + .2)
        node.shape(p.steel).box((x, 1.9, 0), (1.55, 3.8, 1.42))
        node.shape(p.pale).box((x, 1.8, -.73), (.19, 2.9, .03))


def _catwalk(node, p):
    reactor._catwalk(node, p)
    # Slot-in rail stubs cross the v4 approaches. Keep the original deck and
    # below-floor truss geometry, plus its continuous yellow inlay.
    for shape in node.shapes.values():
        shape.triangles[:] = [triangle for triangle in shape.triangles
                              if max(vertex[1] for vertex in triangle) < .04]


def reactor_rooms(world, chart):
    gates, shaft, lift, rings, tiers, door, glass = (depth(chart, bar) for bar in (9, 17, 26, 29, 34, 42, 49))
    floor = world.model('FatesCorridorFloor', reactor._corridor_floor)
    wall = world.model('FatesWideCorridorBay', _wide_bay)
    gate = world.model('FatesOverlookPortal', _threshold_gate)
    row(world, floor, -4, shaft + 1, 8)
    sides(world, wall, -4, shaft + 1, 8, 6.45)
    # The empty opening takes the original gates at full scale. Open the
    # frames out in the fight corridor so the v4 side apertures stay visible.
    for z in (10, 19, 30, gates - 3):
        world.put(gate, 0, z)
    wide_light = world.model('FatesWideLightPortal', lambda node, p: _light_portal(
        node.child(node.name + 'Frame', scale=(1.38, 1, 1)), p))
    row(world, wide_light, gates + 2, shaft + 1, 8)
    sides(world, world.model('FatesAccessDoor', reactor._corridor_door), 0, gates - 4, 11, 6.35)
    world.put(world.model('FatesShaftMouth', reactor._mouth), 0, shaft - 1)
    row(world, world.model('FatesShaftCatwalk', _catwalk), shaft - 2, lift + 1, 8)
    sides(world, world.model('FatesShaftWall', reactor._shaft_wall), shaft - 4, tiers + 2, 16, 17)
    row(world, world.model('FatesDeepCrossing', reactor._deep_crossing), shaft + 2, lift, 12)
    row(world, world.model('FatesShaftBridge', reactor._bridge, 32), shaft - 1, lift, 16, y=1.8)
    console = world.model('FatesPowerConsoles', reactor._bay_console)
    piston = world.model('FatesGeneratorPiston', _piston, 13)
    pipes = world.model('FatesGeneratorPipes', reactor._pipes)
    sides(world, console, shaft - 3, door, 8, 6.7)
    sides(world, piston, shaft, door, 10, 9.9)
    sides(world, pipes, shaft + 2, door, 16, 12, y=4.8)

    # The second lift is flanked by two red service portals and tall guide banks.
    cargo_portal = world.model('FatesCargoPortal', _threshold_gate, 4.8, 1.42)
    for z in (lift + 6.5, lift + 11.6):
        world.put(cargo_portal, 0, z)
    row(world, world.model('FatesCargoRoller', _roller_hoop, 8.4), lift + 3, rings + 5, 11)
    sides(world, world.model('FatesCargoPistons', _piston, 10), lift - 1, rings + 2, 9, 8.7)

    coupling = world.model('FatesRollerHoop', _roller_hoop, 8.9)
    row(world, coupling, rings + 2, tiers + 3, 9)
    sides(world, world.model('FatesRollerPylon', reactor._coupling_pylon), rings, tiers, 7, 7.5)
    high_light = world.model('FatesTallLightPortal', lambda node, p: _light_portal(
        node.child(node.name + 'Frame', scale=(1.38, 1.46, 1)), p))
    row(world, high_light, rings + 5, door, 12)
    walk = world.model('FatesUpperTierWalk', reactor._tier_walk)
    sides(world, walk, tiers - 2, door + 4, 4, 9.0, y=5.6)
    row(world, world.model('FatesUpperTierBridge', reactor._bridge, 23), tiers - 2, door + 4, 12)
    row(world, world.model('FatesShaftCatwalk', _catwalk), lift + 1, door + 1, 8, y=.021)


def _colonnade(node, p, length):
    sea._terrace(node, p, length)
    for z in (-length / 4, length / 4):
        bay = node.child(f'{node.name}Bay{z:+.1f}', at=(0, 0, z))
        sea._doorway(bay, p)
        for end in (-1, 1):
            wall = bay.child(f'{bay.name}Wall{end:+d}', at=(0, 0, end * 1.5))
            sea._ground_wall(wall, p, 1.15)
            sea._window(wall, p)


def _dome_blue(node, p, radius):
    paint = copy(p)
    paint.navy = p.blue
    sea._dome(node, paint, radius)


def _blast_arch(node, p):
    # The broad fixed ring frames the opening from the rear. Its crown
    # bridges the fixed jambs without filling in the acquired sight corridor.
    rim = copy(p)
    rim.blue, rim.pale = p.laser, p.ember
    reactor._coupling_arch(node.child(node.name + 'Crown', scale=(1.43, 1, 1)),
                           rim, inner=2.36, outer=3.21, cy=3.33)
    for side in (-1, 1):
        node.shape(p.steel).box((side * 5.14, 3.34, 0), (2.85, .45, .63))
        x = side * 6.45
        node.shape(p.steel).box((x, 1.62, 0), (.64, 3.25, .56))
        node.shape(p.pale).box((x, 1.73, -.29), (.11, 2.60, .026))


def _viewing_bay(node, p):
    # Keep the deck edge and lights continuous. Leave an open window above
    # the arch's sill for the fish and the monster at the loud return.
    for z in (-3.5, 3.5):
        sea._pilaster(node.child(f'{node.name}Pier{z:+.1f}', at=(0, 0, z)), p)
    node.shape(p.gold).box((-sea.FACE, .10, 0), (.24, .20, 8.4))
    node.shape(p.blue).box((-sea.FACE + .13, .125, 0), (.035, .05, 8.4))


def gallery_rooms(world, chart, design, fish, bite):
    door, glass, domes, hunt, terraces, lava_start = (depth(chart, b) for b in (42, 49, 58, 65, 73, 85))
    # Reuse the whole city backdrop, with the original gap for the two animals.
    # Start at the far lip of the pit so the bridge keeps its existing depth.
    city_start = depth(chart, 48) + 8
    brute = next(r for r in design.rows if r['what'] == 'brute')
    world.put(world.model('FatesBlastArch', _blast_arch), brute['x'], brute['world_z'] + 1.29)
    near, far = pit_span(design.song)
    world.put(world.model('FatesSunkenPitRim', reactor._round_pit, 8.0), 0, (near + far) / 2, y=-2.3)
    # The final lit ribs end on the water side of the seam.
    sea.gallery(world, {'sea': (city_start, lava_start - 8)},
                keep_clear=((fish * SPEED - 18, bite * SPEED + 39, 1),))
    # Widen the terrace ribs to frame the v4 upper balconies.
    wide_rib = world.model('FatesTerraceHighRib', lambda node, p: sea._rib(
        node.child(node.name + 'Arch', scale=(1.27, 1.48, 1)), p))
    for prop in world.static:
        if prop['name'] == 'FatesRib' and float(prop['point'].split(',')[2]) >= terraces - 5:
            prop['name'] = wide_rib
    # Take 6: the sea stretch is four places, not one tunnel. The glass gallery keeps its ribs and arcades; the hush
    # (domes) is open sea floor under the domes; the hunt is an open amphitheatre ringed by two tiers of gallery
    # walls. The terraces keep the tall widened ribs.
    open_from, open_to = domes - 2, terraces - 2
    world.static[:] = [prop for prop in world.static
                       if not (prop['name'] in ('FatesRib', 'FatesGalleryFloor')
                               and open_from <= float(prop['point'].split(',')[2]) < open_to)]
    tier = world.model('FatesHuntTier', _hunt_tier)
    z = hunt + 2
    # Leave the right-hand sightline open while the fish crosses.
    fish_window = (fish * SPEED - 5, bite * SPEED + 38)
    while z < terraces - 3:
        for side in (-1, 1):
            if side > 0 and fish_window[0] < z < fish_window[1]:
                continue
            world.put(tier, side * 7.2, z, yaw=0 if side > 0 else 180)
        z += 6
    floor = world.model('FatesGalleryFloor', sea._gallery_floor)
    row(world, floor, lava_start - 12, lava_start, 8)
    rib = world.model('FatesGalleryDoorRib', sea._rib)
    for z in (door + 12, city_start - 3, lava_start - 12):
        world.put(rib, 0, z, scale=1.18 if z < glass else 1.0)
    colonnade = world.model('FatesGalleryColonnade', _colonnade, 8)
    # Modules use existing world coordinates (built for the left bank). The
    # colonnades stand outboard of the custom v4 apertures and balconies.
    viewing_bay = world.model('FatesHuntViewingBay', _viewing_bay)
    z = door + 13
    while z < lava_start - 8:
        if open_from <= z < open_to:
            z += 8
            continue
        world.put(colonnade, -3.6 if domes - 3 <= z < hunt else -2.4 if z >= terraces else -1.9, z)
        if fish * SPEED - 5 < z < bite * SPEED + 38:
            world.put(viewing_bay, 1.1, z, yaw=180)
        else:
            world.put(colonnade, 2.1 if z < hunt else 2.9, z, yaw=180)
        z += 8
    sea_turret = world.model('FatesGalleryTurret', sea._end_tower)
    for z in (door + 15, glass + 6, domes + 5, hunt + 10, terraces + 5, lava_start - 13):
        world.put(sea_turret, -2.7, z)
        if not fish * SPEED - 5 < z < bite * SPEED + 34:
            world.put(sea_turret, 2.7, z + 2.5, yaw=180)
    neon_dome = world.model('FatesRoyalDome', _dome_blue, 7)
    kelp = world.model('FatesTallKelp', sea._kelp, 10)
    tower = world.model('FatesCityWaterTower', sea._tower, 11)
    for z, side in ((door + 22, 1), (glass + 12, -1), (domes + 11, 1), (domes + 24, -1),
                    (hunt + 18, -1), (terraces + 14, 1), (terraces + 31, -1)):
        right_open = lambda x, zz: x > 0 and fish_window[0] - 10 < zz < fish_window[1] + 10
        if not right_open(16.0 * side, z):
            world.put(neon_dome, 16.0 * side, z)
        if not right_open(16.0 * -side, z + 5):
            world.put(tower, 16.0 * -side, z + 5)
        if not right_open(11.7 * side, z - 5):
            world.put(kelp, 11.7 * side, z - 5)
    dome_skirt = world.model('FatesCrownDomeSkirt', _dome_blue, 4.3)
    crowns = [r for r in design.rows if r['kind'] == 'enemy' and r['place'] == 'domes' and r['role'] == 'shoot']
    for r in crowns:
        side = -1 if r['x'] < 0 else 1
        world.put(dome_skirt, r['x'] + side * 3.8, r['world_z'] + 4.6, y=min(-.18, r['y'] - 3.7))
    row(world, world.model('FatesGalleryGoldEdges', _kerbs, 'gold'), glass, lava_start - 1, 8)
    water_columns(world, design, glass, lava_start - 8, skip=fish_window)


def _passes(row, x, z, near=1.2):
    """Whether a running enemy's straight approach (start to stand) passes within `near` m of (x, z)."""
    if row.get('start_x') is None or row.get('start_ahead') is None:
        return False
    sx, sz = row['start_x'], row['t'] * SPEED + row['start_ahead']
    ex, ez = row['x'], row['world_z']
    for k in range(21):
        f = k / 20
        if ((sx + (ex - sx) * f - x) ** 2 + (sz + (ez - sz) * f - z) ** 2) ** .5 < near:
            return True
    return False


def water_columns(world, design, start, end, skip=None):
    """Alternate brass-framed columns of lit water on either side of the lane every 8 m.
    A column is left out wherever an enemy of the chart stands or runs on its side within 12 m beyond it (it could
    hide him) or 2 m before it."""
    from .fates_places import _pillar_shell
    name = world.model('FatesWaterColumn', lambda node, p: _pillar_shell(node.child(node.name + 'Glass', scale=(1.4, 1.1, 1.4)), p, 'Glass', .75))
    rows = [r for r in list(getattr(world, 'extra_rows', ())) if r['kind'] == 'enemy']
    z, side = start + 4, -1
    while z < end:
        x = side * 4.3
        clear = all(not (r['x'] * side > 1.2 and z - 2 < r['world_z'] < z + 12) for r in rows) and \
            all(not _passes(r, x, z) for r in rows) and \
            not (skip and x > 0 and skip[0] - 10 < z < skip[1] + 10)      # take 15: the fish's window on the right
        if clear:
            world.put(name, x, z)
        z += 8
        side = -side


def _hunt_tier(node, p):
    """Two tiers of gallery wall, stepping back from the lane: a low wall with a lit lip and a high one behind."""
    node.shape(p.navy).box((-1.0, 1.1, 0), (2.0, 2.2, 5.6))
    node.shape(p.navy).box((0.6, 2.3, 0), (1.4, 4.6, 5.6))             # take 14: navy (was steel grey)
    node.shape(p.gold).box((-1.0, 2.25, 0), (2.04, .12, 5.64))          # take 14: brass copings
    node.shape(p.gold).box((0.6, 4.65, 0), (1.44, .12, 5.64))
    node.shape(p.blue).box((-2.02, 2.15, 0), (.05, .08, 5.4))
    node.shape(p.blue).box((-.12, 4.55, 0), (.05, .08, 5.4))


def _guardrail(node, p):
    node.shape(p.steel).box((0, .42, 0), (.27, .22, 3.85))
    node.shape(p.laser).box((-.145, .44, -.25), (.028, .092, 1.6))
    node.shape(p.ember).box((-.146, .33, 0), (.018, .033, 3.45))
    node.shape(p.black).box((0, .071, 0), (.38, .14, 3.85))
    for z in (-1.72, 1.72):
        node.shape(p.black).box((0, .23, z), (.36, .46, .27))


def _barge_skin(node, p, length):
    half = length / 2
    outline = [(0, -.94), (-1.12, -.64), (-1.65, .79), (-1.46, 1.16), (0, 1.15)]
    hull = node.shape(p.steel)
    hull.profile(outline, -half, half, axis='z', bevel=.1)
    for z in range(-int(half), int(half) + 1, 2):
        hull.tube((-1.42, .72, z), (-1.0, -.57, z), .10, sides=4)
    node.shape(p.laser).box((-1.46, .76, 0), (.034, .10, length - .3))
    node.shape(p.ember).box((-1.19, .25, 0), (.045, .08, length - .5))


def _red_beacon(node, p):
    node.shape(p.red).box((0, 3.51, 0), (2.1, 7, 2.1), taper=(.36, .36))
    node.shape(p.gold).box((0, 6.06, 0), (.78, 2, .78), taper=(.77, .77))
    node.shape(p.ember).lathe((0, 7, 0), (0, 8.7, 0),
                            ((0, .12), (.45, 1.22), (.7, .77), (1, .07)), sides=6)
    node.shape(p.laser).box((0, 2.8, -.66), (.15, 4.9, .035))


def _smelter_roof(node, p):
    steel, black, amber, red = (node.shape(m) for m in (p.steel, p.black, p.ember, p.laser))
    steel.box((0, 9.7, 0), (20, .48, 8))
    black.box((0, 9.38, -3.85), (20.5, .7, .32))
    for side in (-1, 1):
        steel.box((side * 9.8, 5.0, -3.85), (.62, 10.0, .51))
        for z in (-2.6, 0, 2.6):
            amber.box((side * 4.5, 9.44, z), (4.5, .10, .72))
        red.tube((side * 7.5, 9.27, -3.4), (side * 2.2, 9.27, -.9), .12, sides=4)


def _claw(node, p):
    # At the end of its hoist, above the crane shots' line of sight.
    node.shape(p.steel).tube((0, 10, 0), (0, 8.4, 0), .11, sides=5)
    node.shape(p.gold).box((0, 8.05, 0), (1.7, .56, 1.1))
    for side in (-1, 1):
        node.shape(p.black).tube((side * .7, 8.05, 0), (side * 1.0, 7.3, 0), .16, sides=4)
        node.shape(p.steel).tube((side * 1.0, 7.3, 0), (side * .39, 6.96, 0), .13, sides=4)
    node.shape(p.laser).box((0, 8.05, -.57), (.75, .15, .04))


def _causeway(node, p):
    lava._causeway(node, p)
    # The registered model rotates its crust plates around the tile
    # origin. Discard the ones that turn in onto the v4 runway.
    black = node.shape(p.black)
    for offset in range(len(black.triangles) - 12, 0, -12):
        block = black.triangles[offset:offset + 12]
        if any(abs(x) < 3.15 and .002 < y < .06 for tri in block for x, y, _ in tri):
            del black.triangles[offset:offset + 12]
    for shape in node.shapes.values():
        shape.triangles[:] = [tuple((x, min(y, .035), z) for x, y, z in triangle)
                              for triangle in shape.triangles]


def _cone(node, p):
    paint = copy(p)
    paint.black, paint.rock = p.red, p.black
    lava._cone(node, paint, 24.0)


def foundry_rooms(world, chart, design):
    causeway, works, barge, tower, exit_ = (depth(chart, b) for b in (85, 93, 101, 109, 117))
    # Take 13: no causeway tile over a trench row's void (the men below must be seen; fates_rework_places.trench_voids).
    from .fates_rework_places import trench_voids
    voids = trench_voids(list(getattr(world, 'extra_rows', ())))
    tile = world.model('FatesFitCauseway', _causeway)
    z = causeway + 8
    while z < world.ends * SPEED + 10:
        if not any(z - 8 < b and a < z + 8 for a, b in voids):     # take 15: only tiles that overlap a void
            world.put(tile, 0, z)
        z += 16
    rail = world.model('FatesFoundryGuardrail', _guardrail)
    # Leave gaps wherever a floor approach spans the kerb, and around floor
    # targets on the edge. Here the standards belong to scenery, not dodges.
    extra = list(getattr(world, 'extra_rows', ()))
    busy = [r for r in [*design.rows, *extra] if r['kind'] == 'enemy' and r['y'] < .5]
    # Take 11: also leave a gap where the chart's own runs and guards cross the kerb (x 4.2) on their approach.
    crossings = []
    for r in extra:
        if r['arrival'] not in ('run', 'guard'):
            continue
        sx, sz, ex, ez = r['start_x'], r['t'] * SPEED + r['start_ahead'], r['x'], r['world_z']
        for side in (-1, 1):
            if side * sx > 3.4 and abs(sx - ex) > 1e-6:
                f = min(1.0, max(0.0, (side * 4.2 - ex) / (sx - ex)))
                crossings.append((side, ez + (sz - ez) * f))
    for z in range(round(causeway) + 2, round(world.ends * SPEED), 4):
        for side in (-1, 1):
            if all(abs(z - r['world_z']) > 2.5 or not 2.8 < side * r['x'] < 5 for r in busy) and \
                    all(cs != side or abs(z - cz) > 2.5 for cs, cz in crossings) and \
                    not any(a - 2 < z < b + 2 for a, b in voids):          # take 13: no kerb rail over the trench
                world.side(rail, side, 4.2, z)
    gantry = world.model('FatesCausewayGantry', lava._gantry, 14)
    stack = world.model('FatesCausewayStack', lava._stack, 10)
    for z, side in ((causeway + 11, -1), (causeway + 24, 1), (causeway + 34, -1),
                    (barge + 25, 1), (tower + 10, 1), (exit_ + 16, -1)):
        world.put(gantry, side * 10.6, z, yaw=side * 18)
        world.side(stack, -side, 9.8, z + 6)
    cone = world.model('FatesCausewayCone', _cone)
    world.put(cone, -27.0, causeway + 35, y=-2.0)
    world.put(cone, 29.0, tower + 33, y=-2.0)
    beacon = world.model('FatesRedFoundryBeacon', _red_beacon)
    for z, side, out in ((causeway + 12, -1, 7.7), (causeway + 27, 1, 8.7),
                         (tower + 12, 1, 8.6), (tower + 26, -1, 8.5), (exit_ + 15, 1, 9.8)):
        world.put(beacon, side * out, z)
    roof = world.model('FatesSmelterRoof', lambda node, p: _smelter_roof(
        node.child(node.name + 'Frame', scale=(1, 1.22, 1)), p))
    row(world, roof, works + 2, barge - 4, 8)
    world.put(world.model('FatesSmelterClaw', _claw), -.25, works + 15)
    block = world.model('FatesSmelterBlock', facility._building, 11, 10, windows='band')
    sides(world, block, works + 2, barge + 2, 11, 10.25)
    pipe = world.model('FatesSmelterPipeRun', facility._pipe_run, 9)
    sides(world, pipe, works + 4, barge - 4, 9, 8.8, y=2.1)

    deck = [r['world_z'] for r in design.rows
            if r['kind'] == 'enemy' and r['anchor'].startswith('barge deck')]
    first, last = min(deck) - .06, max(deck) + 5.1
    world.put(world.model('FatesBargeHullSkin', _barge_skin, last - first), -6.11, (first + last) / 2)
    monolith = world.model('FatesFoundryMonolith', facility._collector_tower, high=12)
    for z, side, out in ((barge + 13, 1, 9), (barge + 26, -1, 11), (tower + 14, 1, 10),
                         (tower + 24, -1, 13), (exit_ + 8, 1, 8), (exit_ + 18, -1, 9),
                         (exit_ + 27, 1, 12)):
        world.side(monolith, side, out, z)
    refinery = world.model('FatesRefineryBlock', facility._building, 13, 8, windows='band', spires=2)
    sides(world, refinery, barge, exit_ + 31, 14.5, 15.0)
    bank = world.model('FatesSealBank', facility._bank, 15)
    sides(world, bank, exit_ + 15, exit_ + 36, 15, 18)
    world.side(world.model('FatesSealCollector', facility._collection_arm, span=25, high=11), -1, 25, exit_ + 14)
