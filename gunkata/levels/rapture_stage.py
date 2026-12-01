"""What moves in the level `rapture`: each set piece is a function that stages animated props on the World
(rapture_places.World.stage), fired by events at the times rapture.plan gives.

A moving part rests far under the ground (AWAY) or shrunk to nothing until its event, and every tweened node has a
name of its own. Things that keep pace with the player are tweened along +z at 3 m/s.
"""
from math import cos, radians, sin

from ..modelkit import Node, euler
from . import rapture_guardian as G, rapture_heart as H, rapture_interiors as I, rapture_models as M
from .rapture_palette import AWAY, FULL, SPEED, TINY
from .rapture_places import HALL, TUBE


# ---------------------------------------------------------------- helpers (as the level `halo` has them)
def fly(node, signal, points, times, wait=0.0, stay=False):
    """Move a node that rests at AWAY along `points`, one leg per entry of `times`; it returns to AWAY unless `stay`."""
    steps = [('W', wait)] if wait > 0 else []
    steps.append(('T', AWAY, points[0], .01))
    steps += [('T', a, b, max(.01, s)) for a, b, s in zip(points, points[1:], times)]
    if not stay:
        steps.append(('T', points[-1], AWAY, .01))
    node.tween(signal, steps)
    return node


def flicker(times, start, on=FULL, off=TINY, length=.12):
    """Scale steps that switch a part off and on again at each of `times` (seconds after `start`)."""
    steps, clock = [], 0.0
    for at in times:
        wait = at - start - clock
        if wait > .01:
            steps.append(('W', wait))
        steps += [('S', on, off, .02), ('W', length), ('S', off, on, .02)]
        clock = at - start + length + .04
    return steps


# ---------------------------------------------------------------- 1. the lighthouse
def lighthouse_lights(world, at, z0, z1, half, name='RaptureLighthouseLamps', y=5.2):
    """The lamps of a hall come on one after another along its walls, from the far end, on a hit."""
    p = world.p
    root = Node(name)
    k = 0
    z = z1 - 4.0
    while z > z0:
        for side in (-1, 1):
            lamp = root.child(f'{name}{k}', at=(side * (half - .2), y, z - z0), scale=TINY)
            lamp.shape(p.pale).dome((0, 0, 0), (.25, .35, .25), sides=6, bands=2, sweep=180)
            lamp.shape(p.amber).box((0, -.4, 0), (.08, .6, .5))
            lamp.tween(name + 'On', [('W', .01 + k * .09), ('S', TINY, FULL, .08)])
            k += 1
        z -= 8.0
    world.stage(root, name + 'On', at, 0, z0, wake=2.0, until=at + 12 + (z1 - z0) / SPEED)


# ---------------------------------------------------------------- 1. the dive
def bathysphere_sinks(world, at, seconds=9.0, x=-12.0, ahead=15.0):
    """A bathysphere going down on its cable outside the glass on the left, its lamp lit, keeping pace with the
    player as it sinks from high above the gallery to the dark below."""
    p = world.p
    name = 'RaptureBathySinks'
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    M.bathysphere(ride, p)
    ride.shape(p.steel).tube((0, M.BATHY_Y + M.BATHY_R + 1.7, 0), (0, M.BATHY_Y + 34.0, 0), .05, sides=4)     # its cable
    a = (x, 13.0, ahead)
    b = (x, -24.0, ahead + SPEED * seconds)
    fly(ride, name + 'Goes', [a, b], [seconds])
    world.stage(root, name + 'Goes', at, 0, at * SPEED, wake=1.0, until=at + seconds + 1)


def bubbles(world, start, end, every=16.0):
    """Columns of bubbles rising outside the glass, side to side."""
    p = world.p
    z, index = start + 9.0, 0
    while z < end - 4:
        side = -1 if index % 2 else 1
        name = f'RaptureBubbles{index}'
        root = Node(name)
        for k in range(5):
            b = root.child(f'{name}B{k}', at=(0, -6.0, 0))
            b.shape(p.pale).dome((0, 0, 0), (.16 + .05 * (k % 2), .16 + .05 * (k % 2), .16), sides=6, bands=2, sweep=180)
            b.tween(name + 'Rises', [('W', .01 + k * .55)] + [('T', (0, -6.0, 0), (.3 * sin(k), 14.0, .2 * cos(k)), 3.2)] * 6)
        at = max(0.1, (z - 22.0) / SPEED)
        world.stage(root, name + 'Rises', at, side * (TUBE + 1.6 + (index % 3) * .8), z, wake=1.0, until=z / SPEED + 2)
        index += 1
        z += every


def school(world, name, at, y, side, ahead=12.0, seconds=6.0, count=9):
    """A school of small fish crossing high over the gallery from one side to the other, ahead of the player."""
    p = world.p
    root = Node(name)
    swim = root.child(name + 'Swim', at=AWAY)
    for k in range(count):
        fish = swim.child(f'{name}F{k}', at=((k % 3) * .9, (k % 2) * .7 + (k // 3) * .4, (k * 1.3) % 3.0), rot=euler(y=90 * side))
        fish.shape(p.brass if k % 2 else p.white).lathe((0, 0, -.35), (0, 0, .35), ((0, .02), (.4, .16), (1, .03)), sides=5, squash=.5)
        fish.shape(p.brass).plate([(0, 0, -.33), (0, .16, -.55), (0, -.16, -.55)], .02)
    a = (-side * 22.0, y, SPEED * seconds * .5 + ahead)
    b = (side * 22.0, y + 1.0, SPEED * seconds * .5 + ahead + 4.0)
    fly(swim, name + 'Swims', [a, b], [seconds])
    world.stage(root, name + 'Swims', at, 0, at * SPEED, wake=1.0, until=at + seconds + 1)


# ---------------------------------------------------------------- 1. the city
def city_lights(world, staged, at, beat):
    """The towers nearest the gallery stand dark until the drop; then their windows and signs come on, tower by
    tower from the nearest, on the drop's beats."""
    p = world.p
    for order, (side, out, z, index, high, wide, sign, variant) in enumerate(sorted(staged, key=lambda s: s[2])):
        name = f'RaptureTowerLit{index}'
        root = Node(name)
        lit = root.child(name + 'Lit', scale=TINY)
        M.tower(root, p, high=high, wide=wide, sign=sign, variant=variant, lit=lit)
        lit.tween(name + 'On', [('W', .01 + order * beat * .5), ('S', TINY, FULL, .05)])
        world.models[root.name] = root
        from . import placement
        world.active.append((placement(root.name, side * out, 0, z, 0 if side < 0 else 180), max(0.0, at - 25.0), at + 30.0))
        world.events.append((round(at, 4), name + 'On'))


def whale_crossing(world, at, z, seconds=10.0, y=12.5, scale=1.2):
    """A whale, large, swims across the view in front of the player from left to right over the gallery's roof,
    between the towers, its tail beating; the player passes under it."""
    p = world.p
    name = 'RaptureWhaleCross'
    root = Node(name)
    swim = root.child(name + 'Swim', at=AWAY, scale=scale)
    body = swim.child(name + 'Body', rot=euler(y=90))
    M.whale(body, p)
    fly(swim, name + 'Swims', [(-34.0, y, 0), (-2.0, y + .8, 1.5), (34.0, y + 2.5, 3.0)], [seconds * .5, seconds * .5])
    body.tween(name + 'Swims', [('R', (0, 90, 0), (-3, 86, 4), 2.2), ('R', (-3, 86, 4), (3, 94, -4), 2.3), ('R', (3, 94, -4), (-6, 88, 2), 2.3),
                                ('R', (-6, 88, 2), (-10, 92, 0), 2.2)])
    world.stage(root, name + 'Swims', at, 0, z, wake=2.0, until=at + seconds + 1)


def tube_trains(world, start, end, links):
    """Little lit cars running along the glass tubes high over the gallery, back and forth."""
    p = world.p
    for k, (z, high) in enumerate(links):
        name = f'RaptureTrain{k}'
        root = Node(name)
        car = root.child(name + 'Car', at=(-24.0, high - .6, 0))
        M.tube_train(car, p)
        run = [('T', (-24.0, high - .6, 0), (24.0, high - .6, 0), 6.0), ('T', (24.0, high - .6, 0), (-24.0, high - .6, 0), 6.0)]
        car.tween(name + 'Runs', run * 3)
        at = max(.1, (z - 40.0) / SPEED)
        world.stage(root, name + 'Runs', at, 0, z, wake=1.0, until=at + 36)


def whale_pass(world, at, seconds=11.0, x=-14.5, y=4.5):
    """A whale overtakes the player on the left, high outside the glass between the gallery and the towers, its
    flippers spread, its tail beating slowly; it climbs away ahead."""
    p = world.p
    name = 'RaptureWhale'
    root = Node(name)
    swim = root.child(name + 'Swim', at=AWAY)
    body = swim.child(name + 'Body')
    M.whale(body, p)
    a, b, c = (x, y, -2.0), (x - .5, y + .6, SPEED * seconds * .75 + 24.0), (x - 4.0, y + 4.0, SPEED * seconds + 46.0)
    fly(swim, name + 'Swims', [a, b, c], [seconds * .75, seconds * .25])
    body.tween(name + 'Swims', [('R', (0, 0, 0), (-4, -4, 3), 2.0), ('R', (-4, -4, 3), (3, 3, -3), 2.2), ('R', (3, 3, -3), (-8, -6, 2), 2.4),
                                ('R', (-8, -6, 2), (-14, -4, 0), 2.4)])
    world.stage(root, name + 'Swims', at, 0, at * SPEED, wake=1.0, until=at + seconds + 1)


# ---------------------------------------------------------------- 1. the dock
def bathysphere_docks(world, z, lands, opens):
    """The bathysphere comes down into its cradle in the bulkhead across the lane, and its door swings open toward
    the player; the player walks through it into the welcome hall."""
    p = world.p
    name = 'RaptureBathyDock'
    root = Node(name)
    sink = root.child(name + 'Sink', at=AWAY)
    door = M.bathysphere(sink, p, open_through=True)
    sink.tween(name + 'Lands', [('T', AWAY, (0, 18.0, 0), .01), ('T', (0, 18.0, 0), (0, .6, 0), 2.6), ('T', (0, .6, 0), (0, 0, 0), .4)])
    door.tween(name + 'Lands', [('W', opens - lands), ('R', (0, 0, 0), (0, 105, 0), 1.0)])
    world.stage(root, name + 'Lands', lands, 0, z, wake=3.0, until=z / SPEED + 3)


# ---------------------------------------------------------------- 2. the halls
def welcome_sign(world, z, start, flickers, dies, relights):
    """The neon of welcome over the far end of the hall: it stutters now and then, dies when the drums stop and
    comes back on with them."""
    p = world.p
    name = 'RaptureWelcomeSign'
    root = Node(name)
    lit = I.welcome_sign(root, p)
    steps = flicker(flickers, start)
    clock = start + sum(s[-1] for s in steps if s[0] in ('W', 'S'))
    steps += [('W', max(.01, dies - clock)), ('S', FULL, TINY, .05), ('W', max(.01, relights - dies - .05)), ('S', TINY, FULL, .05)]
    steps += flicker([relights + .3, relights + .6], relights + .05)
    lit.tween(name + 'Stutters', steps)
    world.stage(root, name + 'Stutters', start, 0, z, wake=6.0, until=relights + 3, y=7.6)


def ceiling_hatch(world, index, appears, x, z, y=9.0):
    """A round hatch in the ceiling over a citizen who drops through it: its two leaves slide apart."""
    p = world.p
    world.put(world.model('RaptureHatchRing', I.hatch_ring, y=y), x, z)
    name = f'RaptureHatch{index}'
    root = Node(name)
    for side in (-1, 1):
        leaf = root.child(f'{name}Leaf{side + 1}', at=(side * .55, y + .02, 0))
        leaf.shape(p.brass).box((0, 0, 0), (1.1, .1, 2.2))
        leaf.shape(p.amber).box((side * .3, -.06, 0), (.08, .02, 1.6))
        leaf.tween(name + 'Opens', [('T', (side * .55, y + .02, 0), (side * 1.9, y + .02, 0), .3)])
    world.stage(root, name + 'Opens', appears - .5, x, z, wake=6.0)


def shop_door(world, index, appears, x, z):
    """A shop door behind a citizen who steps out of it: the leaf slides aside and warm light spills out."""
    p = world.p
    side = 1 if x > 0 else -1
    name = f'RaptureShopDoor{index}'
    root = Node(name)
    leaf = root.child(name + 'Leaf', at=(side * (HALL - .08), 1.4, 0))
    leaf.shape(p.navy).box((0, 0, 0), (.06, 2.7, 1.3))
    leaf.shape(p.brass).box((-side * .04, 0, 0), (.02, .08, 1.2))
    leaf.tween(name + 'Opens', [('T', (side * (HALL - .08), 1.4, 0), (side * (HALL - .08), 1.4, 1.3), .35)])
    glow = root.child(name + 'Glow', at=(side * (HALL - .1), 1.4, 0), scale=TINY)
    glow.shape(p.amber).box((0, 0, 0), (.04, 2.6, 1.2))
    glow.tween(name + 'Opens', [('S', TINY, FULL, .2)])
    world.stage(root, name + 'Opens', appears - .5, 0, z, wake=6.0)


def turret_ticks(world, x, z, ticks, start):
    """The security turret on the arcade's wall swings its guns across the arcade a notch on each kick, its warning
    lamp flashing, ticking back and forth."""
    p = world.p
    name = 'RaptureTurret'
    root = Node(name)
    swivel = I.wall_turret(root, p)
    steps, angle, way = [], 0.0, 1
    clock = 0.0
    for at in ticks:
        new = angle + way * 14.0
        if abs(new) > 42:
            way = -way
            new = angle + way * 14.0
        if at - start - clock > .01:
            steps.append(('W', at - start - clock))
        steps.append(('R', (0, angle, 0), (0, new, 0), .08))
        clock = at - start + .08
        angle = new
    swivel.tween(name + 'Ticks', steps)
    world.stage(root, name + 'Ticks', start, x, z, wake=8.0, until=ticks[-1] + 2, yaw=0 if x < 0 else 180)


def water_sheets(world, start, end, until):
    """Water sheeting down the panes of the glass tunnel either side: strips of light that run down again and again."""
    p = world.p
    index = 0
    z = start + 3.0
    while z < end - 2:
        for side in (-1, 1):
            name = f'RaptureSheet{index}'
            root = Node(name)
            for k in range(3):
                strip = root.child(f'{name}S{k}', at=(side * (HALL + .2), 9.0, (k - 1) * 2.2))
                strip.shape(p.neon_teal).box((0, 0, 0), (.04, 1.6, .25))
                strip.shape(p.pale).box((0, -.7, 0), (.05, .2, .3))
                run = [('T', (side * (HALL + .2), 8.5, (k - 1) * 2.2), (side * (HALL + .2 - .8 * (1 - 0)), .6, (k - 1) * 2.2 + .3), 1.3)]
                strip.tween(name + 'Runs', [('W', .01 + k * .4)] + run * 8)
            at = max(.1, (z - 26.0) / SPEED)
            world.stage(root, name + 'Runs', at, 0, z, wake=1.0, until=min(until, at + 12))
            index += 1
        z += 6.0


# ---------------------------------------------------------------- 2. the guardian
def guardian_charge(world, z_bar, walk_from, turns, charge, leaves):
    """The guardian walks toward the player along the right of the promenade with the girl beside it; on `turns` it
    turns its helmet to the player, its portholes go from amber to red and it raises its drill; the girl runs back
    to the doorway and is gone; on `charge` it rushes at the broken pier on the right of the lane and rams it, and the
    heavy deco lintel overhead comes down across the lane onto the two broken piers: that beam is exactly the bar the
    player ducks under (4 m wide, 0.75 m deep, from the bar's underside up), down three seconds before the player
    reaches it, and the two piers are exactly its end posts. The guardian stays beside it, drill up. Placed at the
    bar's z."""
    from ..obstacle_shells import UNDERSIDE
    p = world.p
    name = 'RaptureGuardian'
    g = G.guardian(name, p)
    root = g.root
    # The walking frame: the guardian's body, head, arm and walking leg move with it.
    walk = Node(name + 'Walk', at=AWAY)
    turn = walk.child(name + 'Turn', rot=euler(y=180))
    for part in (g.body, g.head, g.arm, g.front_leg):
        turn.add(part)
    root.children = [walk]
    start = (6.4, 0, 4.0)
    stop = (5.8, 0, -1.8)
    rammed = (3.7, 0, .9)                   # beside the right pier, facing it (and the lane)
    t0 = walk_from
    walk.tween(name + 'Walks', [('T', AWAY, start, .01), ('T', start, stop, turns - t0), ('W', charge - turns),
                                ('T', stop, rammed, .5)])
    turn.tween(name + 'Turns', [('W', charge - turns), ('R', (0, 180, 0), (0, 250, 0), .45)])
    g.head.tween(name + 'Turns', [('R', (0, 0, 0), (8, 22, 0), .6), ('W', charge - turns - .6), ('R', (8, 22, 0), (0, -10, 0), .3)])
    g.calm.tween(name + 'Turns', [('W', .25), ('S', FULL, TINY, .05)])
    g.angry.tween(name + 'Turns', [('W', .25), ('S', TINY, FULL, .05)])
    g.arm.tween(name + 'Turns', [('R', (24, 0, 0), (-35, 0, 0), .5), ('W', charge - turns - .2), ('R', (-35, 0, 0), (10, 0, 0), .2),
                                 ('R', (10, 0, 0), (-50, 0, 0), .6)])
    g.sparks.tween(name + 'Turns', [('W', charge - turns + .45), ('S', TINY, FULL, .05), ('W', .5), ('S', FULL, TINY, .1)])
    spin = [('R', (0, 0, 0), (0, 0, 120), .1), ('R', (0, 0, 120), (0, 0, 240), .1), ('R', (0, 0, 240), (0, 0, 360), .1)]
    g.bit.tween(name + 'Turns', spin * int((leaves - turns) / .3))
    # The lintel: a deco beam across the lane under the ceiling; rammed, it drops onto the piers and bounces once.
    low = UNDERSIDE['LimboShort']
    high, down = (0, 8.3, 0), (0, low + .375, 0)
    beam = root.child(name + 'Lintel', at=high)
    beam.shape(p.brass).box((0, 0, 0), (4.0, .75, .75))
    beam.shape(p.teal).box((0, 0, -.381), (3.2, .45, .012))
    for x in (-1.6, -.8, 0.0, .8, 1.6):
        beam.shape(p.black).box((x, 0, -.388), (.06, .55, .012))
        if x < 1.6:
            beam.shape(p.steel).box((x + .4, .3, -.388), (.07, .07, .012))
    beam.shape(p.amber).box((0, -.33, -.388), (3.6, .07, .012))                 # the lit lip to get under
    for x in (-2.0, 2.0):
        beam.shape(p.steel).box((0, 0, 0), (.12, .35, .5), rot=euler(z=30 if x > 0 else -30), at=(x * .9, .62, 0))   # torn brackets, above it
    beam.shape(p.steel).tube((-.6, .375, 0), (-1.2, 2.2, .2), .025, sides=3)        # snapped cables, above it
    beam.shape(p.steel).tube((.9, .375, 0), (1.5, 2.6, -.2), .025, sides=3)
    hit = charge + .45
    bounce = (0, low + .375 + .25, 0)
    beam.tween(name + 'Turns', [('W', hit - turns), ('T', high, down, .32), ('T', down, bounce, .08), ('T', bounce, down, .1)])
    dust = root.child(name + 'Dust', at=(0, .2, 0), scale=TINY)
    for x in (-1.625, 1.625):
        dust.shape(p.bone).dome((x, 0, 0), (.9, .5, .9), sides=6, bands=2, sweep=180)
    dust.tween(name + 'Turns', [('W', hit + .32 - turns), ('S', TINY, FULL, .1), ('S', FULL, (1.4, .3, 1.4), .6), ('S', (1.4, .3, 1.4), TINY, .1)])
    world.stage(root, None, walk_from, 0, z_bar, wake=4.0, until=leaves)
    world.events += [(round(walk_from, 4), name + 'Walks'), (round(turns, 4), name + 'Turns')]
    # The girl: beside it, then she runs back to the doorway and is gone.
    girl = Node(name + 'Girl')
    small = girl.child(name + 'GirlWalk', at=AWAY)
    G.girl(small, p)
    small.rot = euler(y=180)
    a, b = (7.2, 0, 2.6), (6.9, 0, -3.4)
    door = (8.6, 0, 1.0)
    small.tween(name + 'GirlWalks', [('T', AWAY, a, .01), ('T', a, b, turns - t0), ('T', b, door, 1.0), ('S', FULL, TINY, .1)])
    world.stage(girl, name + 'GirlWalks', walk_from, 0, z_bar, wake=4.0, until=turns + 3)


# ---------------------------------------------------------------- 2. the flood
def flood(world, z0, z1, cracks, jets, surge):
    """The glass tunnel gives way: cracks web across its panes on the snares, water jets in through them, and on
    `surge` the sea comes in behind the player and fills the tunnel."""
    p = world.p
    for index, at in enumerate(cracks):
        side = -1 if index % 2 else 1
        name = f'RaptureCrack{index}'
        root = Node(name)
        web = root.child(name + 'Web', at=(side * (HALL - .2), 5.0 + (index % 3) * 1.2, 0), rot=euler(y=90 * side), scale=TINY)
        H.crack_web(web, p, seed=index, size=1.4)
        web.tween(name + 'Spreads', [('S', TINY, (.5, .5, .5), .06), ('S', (.5, .5, .5), FULL, .5)])
        z = at * SPEED + 11.0 + (index % 2) * 3.0
        world.stage(root, name + 'Spreads', at, 0, min(z, z1 - 1.0), wake=3.0, until=at + 6)
        if index < len(jets):
            jet_at = jets[index]
            jet = root.child(name + 'Jet', at=(side * (HALL - .2), 5.0 + (index % 3) * 1.2, 0), rot=euler(z=side * 75), scale=TINY)
            jet.shape(p.neon_teal).tube((0, 0, 0), (0, -4.5, 0), .2, .45, sides=5)
            jet.shape(p.pale).tube((0, 0, 0), (0, -3.0, 0), .08, .2, sides=4)
            jet.tween(name + 'Spreads', [('W', max(.01, jet_at - at)), ('S', TINY, FULL, .12)])
    name = 'RaptureSurge'
    root = Node(name)
    water = root.child(name + 'Water', at=(0, -6.5, 0))
    water.shape(p.neon_teal).box((0, 3.0, 0), (HALL * 2, 6.0, 6.0))
    water.shape(p.pale).box((0, 6.02, 0), (HALL * 2, .06, 6.0))
    water.tween(name + 'Rises', [('T', (0, -6.5, 0), (0, -.5, 0), 1.4)])
    world.stage(root, name + 'Rises', surge, 0, surge * SPEED - 8.0, wake=2.0, until=surge + 3)


# ---------------------------------------------------------------- 3. the core and the giant
def core_arcs(world, x, z, beats, index):
    """Lightning flickering round the core on the kicks while the player is near it."""
    p = world.p
    name = f'RaptureArcs{index}'
    root = Node(name)
    for k in range(2):
        arc = root.child(f'{name}A{k}', scale=TINY)
        H.arcs(arc, p, seed=k + index * 2)
        start = beats[0]
        steps, clock = [], 0.0
        for at in beats[k::2]:
            if at - start - clock > .01:
                steps.append(('W', at - start - clock))
            steps += [('S', TINY, FULL, .03), ('W', .12), ('S', FULL, TINY, .05)]
            clock = at - start + .2
        arc.tween(name + 'Crackles', steps)
    world.stage(root, name + 'Crackles', beats[0], x, z, wake=3.0, until=beats[-1] + 1)


def giant_rises(world, start, rises, end, raises, bolts, hand_up, x=-12.0, ahead=16.5):
    """The giant rises out of the pit beside the lane on the left, keeping pace with the player from `rises`: up out
    of the dark to the waist, eyes burning; it raises an arm on each of `raises`; on `hand_up` both arms go up and
    lightning plays between its fists on each of `bolts`."""
    p = world.p
    name = 'RaptureGiant'
    g = H.giant(name, p)
    root = g.root
    ride = Node(name + 'Ride', at=AWAY)
    ride.add(g.rise)
    root.children = [ride]
    ride.rot = euler(y=15)
    seconds = end - start
    a, b = (x, 0, ahead), (x, 0, ahead + SPEED * seconds)
    fly(ride, name + 'Rides', [a, b], [seconds], stay=True)
    g.rise.at = (0, -16.0, 0)
    g.rise.tween(name + 'Rides', [('W', rises - start), ('T', (0, -16.0, 0), (0, -1.0, 0), 3.2), ('T', (0, -1.0, 0), (0, 0, 0), .6)])
    g.eyes.tween(name + 'Rides', [('W', rises - start + 2.6)] + flicker([rises + 3.2, rises + 3.5], rises + 2.6))
    # Arms: one up on each of `raises` and down again a bar later; both up from `hand_up` to the end.
    for arm, sign in ((g.left, -1), (g.right, 1)):
        rest = (0, 0, sign * 12)
        up = (0, 0, sign * (12 + H.ARMS_UP))
        half = (0, 0, sign * 70)
        steps, clock = [], 0.0
        for k, at in enumerate(raises):
            if (k % 2 == 0) != (sign < 0):
                continue
            if at - start - clock > .01:
                steps.append(('W', at - start - clock))
            steps += [('R', rest, half, .35), ('W', .5), ('R', half, rest, .6)]
            clock = at - start + 1.45
        steps += [('W', max(.01, hand_up - start - clock)), ('R', rest, up, .6)]
        arm.tween(name + 'Rides', steps)
    g.bolt.tween(name + 'Rides', [('W', bolts[0] - start - .01)] + _bolt_steps(bolts))
    world.stage(root, name + 'Rides', start, 0, start * SPEED, wake=1.0, until=end + 1)
    # Each raised arm brings lightning down out of its fist into the pit beside the rail, where it stands.
    for k, at in enumerate(raises):
        strike = Node(f'{name}Strike{k}')
        bolt = strike.child(f'{name}Strike{k}Bolt', scale=TINY)
        sign = -1 if k % 2 == 0 else 1
        top = (x + sign * 6.0, 11.0, ahead + SPEED * .35)
        foot = (x + sign * 2.5 + 3.0, -1.0, ahead + SPEED * .35 - 1.0)
        pts = [top]
        for j in range(1, 5):
            f = j / 5
            pts.append((top[0] + (foot[0] - top[0]) * f + (.8 if j % 2 else -.8), top[1] + (foot[1] - top[1]) * f, top[2] + (foot[2] - top[2]) * f))
        pts.append(foot)
        for q0, q1 in zip(pts, pts[1:]):
            bolt.shape(p.pale).tube(q0, q1, .1, sides=3)
            bolt.shape(p.cyan).tube(q0, q1, .3, sides=3)
        bolt.tween(f'{name}Strike{k}Hits', [('W', .3), ('S', TINY, FULL, .03), ('W', .1), ('S', FULL, TINY, .03), ('W', .08),
                                            ('S', TINY, FULL, .03), ('W', .14), ('S', FULL, TINY, .08)])
        world.stage(strike, f'{name}Strike{k}Hits', at, 0, at * SPEED, wake=2.0, until=at + 2)


def _bolt_steps(bolts):
    steps, clock = [], bolts[0]
    off, on = (1, .001, .001), (1, 1, 1)
    for at in bolts:
        if at - clock > .01:
            steps.append(('W', at - clock))
        steps += [('S', off, on, .03), ('W', .14), ('S', on, off, .06)]
        clock = at + .23
    return steps


def dome_breaks(world, cracks, torrents, burst, end, z_window):
    """The chamber's great end window gives way: webs of cracks spread across its glass ahead of the player on the
    drums, torrents pour in through breaks either side of it, and on `burst` the sea comes down over the lane."""
    p = world.p
    spots = ((-6.0, 9.0), (7.0, 12.0), (0.5, 15.5), (-10.0, 5.0), (11.0, 6.5), (-3.0, 4.0), (4.0, 3.5), (-8.0, 14.0))
    for index, at in enumerate(cracks):
        name = f'RaptureDomeCrack{index}'
        root = Node(name)
        x, y = spots[index % len(spots)]
        web = root.child(name + 'Web', at=(x, y, -.1), rot=euler(z=index * 37), scale=TINY)
        H.crack_web(web, p, seed=index, size=3.2 + (index % 3) * .8)
        web.tween(name + 'Spreads', [('S', TINY, (.4, .4, .4), .05), ('S', (.4, .4, .4), FULL, .6)])
        world.stage(root, name + 'Spreads', at, 0, z_window, wake=3.0, until=end + 1)
    for index, (at, x, ahead) in enumerate(torrents):
        name = f'RaptureTorrent{index}'
        root = Node(name)
        fall = root.child(name + 'Fall', at=(x, 22.0, 0), scale=(1, .001, 1))
        H.torrent(fall.child(name + 'Water', at=(0, -22.0, 0)), p, high=22.0)
        fall.tween(name + 'Pours', [('S', (1, .001, 1), (1, 1, 1), .9)])
        world.stage(root, name + 'Pours', at, 0, z_window - ahead, wake=3.0, until=end + 1)
    # The sea comes down: a wall of water falls across the lane just ahead, and the light goes.
    name = 'RaptureSeaFalls'
    root = Node(name)
    wall = root.child(name + 'Wall', at=AWAY)
    wall.shape(p.neon_teal).box((0, 0, 0), (40.0, 26.0, 1.0))
    wall.shape(p.pale).box((0, -12.0, -.6), (40.0, 2.0, .2))
    fly(wall, name + 'Falls', [(0, 26.0, 7.0), (0, 11.0, 6.0 + SPEED * .5)], [.5], stay=True)
    world.stage(root, name + 'Falls', burst, 0, burst * SPEED, wake=2.0, until=end + 1)


def blackout(world, at, end, start=None):
    """Black closes round the eye on `at` and stays to the end: a box faced both ways round the player, riding with
    the player (the level's colours go to black at the same moment; the paints would still show without it)."""
    p = world.p
    name = 'RaptureBlackout'
    start = at - 1.0 if start is None else start
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    fly(ride, name + 'Rides', [(0, 0, 0), (0, 0, SPEED * (end + 1 - start))], [end + 1 - start], stay=True)
    box = ride.child(name + 'Box', at=(0, 1.6, 0), scale=TINY)
    w, lo, hi, z0, z1 = 2.0, -1.7, 1.6, -1.6, 1.6
    dark = box.shape(p.black)
    for corners in (((-w, lo, z0), (w, lo, z0), (w, lo, z1), (-w, lo, z1)), ((-w, hi, z0), (w, hi, z0), (w, hi, z1), (-w, hi, z1)),
                    ((-w, lo, z0), (-w, hi, z0), (-w, hi, z1), (-w, lo, z1)), ((w, lo, z0), (w, hi, z0), (w, hi, z1), (w, lo, z1)),
                    ((-w, lo, z0), (w, lo, z0), (w, hi, z0), (-w, hi, z0)), ((-w, lo, z1), (w, lo, z1), (w, hi, z1), (-w, hi, z1))):
        dark.plate(corners, .05)
    box.tween(name + 'Rides', [('W', at - start + .15), ('S', TINY, FULL, .4)])
    world.stage(root, name + 'Rides', start, 0, start * SPEED, wake=1.0, until=end + 1)


# ---------------------------------------------------------------- 2. the theatre
def stage_show(world, name, side, out, z, turn, opens, wide=11.0, high=7.5):
    """The curtains of a stage part as the drums stop: two red leaves slide apart across the proscenium, a
    spotlight's pool comes up on the boards and a plaster dancer stands frozen in it. Placed as the stage is
    (world.side with the same turn), so the parts are in the stage's own frame (face on +x)."""
    from . import rapture_crowd as C
    p = world.p
    root = Node(name)
    dancer = root.child(name + 'Dancer', at=(-2.6, 1.2, 0), rot=euler(y=90))
    C.plaster(dancer, p, 'thug', 'dance')
    pool = root.child(name + 'Pool', at=(-2.6, 1.22, 0), scale=TINY)
    pool.shape(p.pale).lathe((0, 0, 0), (0, .02, 0), ((0, 1.6), (1, 1.6)), sides=12)
    pool.shape(p.gold).lathe((0, 5.8, 0), (0, 6.2, 0), ((0, .3), (1, .45)), sides=8)
    pool.tween(name + 'Opens', [('W', .4), ('S', TINY, FULL, .15)])
    for k in (-1, 1):
        leaf = root.child(f'{name}Curtain{k + 1}', at=(-.3, 0, k * wide / 4))
        leaf.shape(p.red).box((0, (high + 1.2) / 2 + .1, 0), (.12, high - 1.0, wide / 2))
        for j in range(5):
            leaf.shape(p.black).box((.07, (high + 1.2) / 2 + .1, -wide / 4 + .5 + j * (wide / 2 - 1) / 4), (.02, high - 1.2, .06))
        leaf.shape(p.brass).box((.07, 1.3, 0), (.03, .12, wide / 2))
        leaf.tween(name + 'Opens', [('T', (-.3, 0, k * wide / 4), (-.3, 0, k * wide * .62), 1.6)])
    world.models[root.name] = root
    from . import placement
    yaw = turn if side < 0 else 180 - turn
    world.active.append((placement(root.name, side * out, 0, z, yaw), max(0.0, opens - 8.0), opens + 20.0))
    world.events.append((round(opens, 4), name + 'Opens'))


def boss_ahead(world, start, rises, stop_z, end, flares, bolts, hand_up, ahead=None):
    """The giant out of the core, whole, ahead of the player in the middle of the view: it rises out of the floor
    `ahead` metres in front on `rises`, hovers there as the player comes on (its soles over everything in the lane,
    lightning trailing from its feet), its veins flaring blue and gold in turn on `flares`, lightning leaping between
    its fists and out to the chamber's machines on `bolts` (from `hand_up` on, every bolt), until it reaches its place
    in the ring of machines before the end window (`stop_z`) and stays there as the player comes up to it."""
    p = world.p
    ahead = H.BOSS_AHEAD if ahead is None else ahead
    name = 'RaptureBoss'
    g = H.boss(name, p)
    root = g.root
    ride = Node(name + 'Ride', at=AWAY)
    ride.add(g.body)
    root.children = [ride]
    stop = (stop_z - ahead) / SPEED                     # the second it reaches its place
    low, up = (0, -22.0, ahead), (0, H.BOSS_FEET, ahead + SPEED * 3.2)
    there = (0, H.BOSS_FEET, stop_z - start * SPEED)
    ride.tween(name + 'Rises', [('W', rises - start), ('T', AWAY, low, .01), ('T', low, up, 3.2), ('T', up, there, stop - rises - 3.2)])
    cyan, gold = g.veins
    steps_a, steps_b, clock = [], [], 0.0
    for k, at in enumerate(flares):
        wait = at - start - clock
        if wait > .01:
            steps_a.append(('W', wait))
            steps_b.append(('W', wait))
        steps_a += [('S', FULL, TINY, .05), ('W', .3), ('S', TINY, FULL, .05)]
        steps_b += [('S', TINY, FULL, .05), ('W', .3), ('S', FULL, TINY, .05)]
        clock = at - start + .4
    cyan.tween(name + 'Rises', steps_a)
    gold.tween(name + 'Rises', steps_b)
    g.eyes.tween(name + 'Rises', [('W', rises - start + 2.8)] + flicker([rises + 3.1, rises + 3.4], rises + 2.8))
    for k, bolt in enumerate(g.bolts):
        steps, clock = [], 0.0
        for j, at in enumerate(bolts):
            if at < hand_up and j % 3 != k:
                continue
            wait = at - start - clock
            if wait > .01:
                steps.append(('W', wait))
            steps += [('S', TINY, FULL, .03), ('W', .12), ('S', FULL, TINY, .04), ('W', .06), ('S', TINY, FULL, .03), ('W', .1),
                      ('S', FULL, TINY, .05)]
            clock = at - start + .43
        bolt.tween(name + 'Rises', steps)
    world.stage(root, name + 'Rises', start, 0, start * SPEED, wake=1.0, until=end + 1)


def coil_flares(world, times):
    """Each time the giant's lightning leaps out, the crown of the tesla machine it reaches flares white: the machine
    on the right between eight and twenty-four metres ahead of the player."""
    p = world.p
    for k, at in enumerate(times):
        near = [(x, z) for x, z in world.coils if 8.0 < z - at * SPEED < 24.0]
        if not near:
            continue
        x, z = near[0]
        name = f'RaptureFlare{k}'
        root = Node(name)
        flash = root.child(name + 'Flash', at=(0, 7.0, 0), scale=TINY)
        flash.shape(p.pale).dome((0, 0, 0), (1.4, 1.2, 1.4), sides=8, bands=2, sweep=180)
        flash.shape(p.cyan).dome((0, 0, 0), (2.2, .4, 2.2), sides=8, bands=2, sweep=180)
        flash.tween(name + 'Flares', [('S', TINY, FULL, .05), ('W', .15), ('S', FULL, (.6, .6, .6), .1), ('S', (.6, .6, .6), TINY, .2)])
        world.stage(root, name + 'Flares', at, x, z, wake=3.0, until=at + 2)


def security_cameras(world, spots, beats):
    """Security cameras on the halls' walls, sweeping slowly back and forth while the player passes."""
    p = world.p
    for k, (side, z) in enumerate(spots):
        name = f'RaptureCamera{k}'
        root = Node(name)
        swivel = I.security_camera(root, p)
        at = max(.1, (z - 30.0) / SPEED)
        sweep = [('R', (0, -35, 10), (0, 35, 10), 2.0), ('R', (0, 35, 10), (0, -35, 10), 2.0)] * 4
        swivel.tween(name + 'Sweeps', sweep)
        world.stage(root, name + 'Sweeps', at, side * (HALL - .35), z, wake=1.0, until=at + 17, yaw=0 if side < 0 else 180)
