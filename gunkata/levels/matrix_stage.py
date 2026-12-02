"""The set pieces of System Failure: everything that moves, each fired by a level event.

Every function here adds one or more animated props to a `World` (halo_places): its model, where it is placed, when
its culling range wakes and the event that starts it. A moving part waits far under the ground and jumps to its start
in the first step of its tween (docs/charting.md: a prop is on stage from the moment its range wakes). Each placed
copy has its own model key and event, because one firing reaches one listener.

Times are seconds, places metres; the player is at z = 3 t. A prop staged with `world.stage(root, signal, at, 0,
at * SPEED)` has its origin where the player is at `at`: in its frame, the player at time s is at z = 3 (s - at).
"""
from math import cos, radians, sin
import random
from types import SimpleNamespace

from ..modelkit import Node, euler
from ..obstacle_shells import UNDERSIDE
from . import matrix_crowd as K, matrix_models as M, matrix_vehicles as H
from .halo_cues import moments
from .halo_stage import aim, burst, flame, fly
from .matrix_palette import AWAY, FULL, ROAD, SPEED, TINY

HELI_X, HELI_Y, HELI_AHEAD = 9.2, 3.2, 14.0
HELI_SCALE = 1.25
IMPACT_AHEAD = 22.0        # where the helicopter keeps station beside the roof
TOWER_FACE = 15.0                                    # the glass tower's face, right of the roof, where it crashes
BIKE_LANE = -11.8                                    # the oncoming lanes, where the motorcycle weaves
TWINS_LANE = -6.0                                    # the lane left of the trailer's
CODE_GLYPHS = 7                                      # glyphs in one column of falling code


def fire_of(p):
    """The palette halo_stage.burst is given for fire: flames in flat gold, a white-hot core, steel debris."""
    return SimpleNamespace(hot=p.amber, glow=p.pale, steel=p.steel)


def dust_of(p):
    """... for a puff of marble dust: pale stone throughout."""
    return SimpleNamespace(hot=p.vein, glow=p.vein, steel=p.marble)


def rel(at, seconds, ahead=0.0):
    """z in the frame of a prop staged at `at`: `ahead` metres in front of where the player is at `seconds`."""
    return SPEED * (seconds - at) + ahead


def thrown(node, signal, points, times, wait=0.0, rest=None):
    """halo_stage.fly with stay=True: the part stays where it lands. `rest` is accepted and ignored: the delayed
    put-back it once made was a wait inside a script, which a restart breaks (docs/worlds.md, "Set pieces must
    survive a restart"); `wait` becomes an event of its own (halo_cues, run by World.art)."""
    steps = [('W', wait)] if wait > 0 else []
    steps.append(('T', AWAY, points[0], .01))
    steps += [('T', a, b, max(.01, s)) for a, b, s in zip(points, points[1:], times)]
    node.tween(signal, steps)
    return node


def passed(z, at, script, margin=4.0):
    """Seconds to wait after a script of `script` seconds fired at `at` until the player is `margin` metres past z."""
    return max(.3, (z + margin) / SPEED - at - script)


def lamp(parent, name, signal, p, material, centre, size, flashes, period=.3, wait=0.0):
    """A lamp that rests switched off and flashes `flashes` times, `wait` seconds after the signal."""
    node = parent.child(name, at=centre, scale=TINY)
    node.shape(material).box((0, 0, 0), size)
    steps = [('W', wait)] if wait > 0 else []
    steps += [('S', TINY, FULL, .01), ('W', period / 2), ('S', FULL, TINY, .01), ('W', period / 2)] * flashes
    node.tween(signal, steps)
    return node


def later_flame(parent, name, signal, p, at, size, seconds, wait):
    """A fire (halo_stage.flame) that is lit `wait` seconds after the signal: it grows from nothing then."""
    hold = parent.child(name + 'Lit', at=at, scale=TINY)
    hold.tween(signal, [('W', wait), ('S', TINY, FULL, .25), ('W', max(.1, seconds - .5)), ('S', FULL, TINY, .25)])   # out again: replay-safe
    flame(hold, name, signal, fire_of(p), (0, 0, 0), size, seconds + wait - .7)
    return hold


# ================================================================ 1. the lobby
ALARM_X = (-3.4, 0.0, 3.4)                           # the checkpoint's three detectors abreast (matrix_places.lobby)


def alarm_beacons(z, hall, ahead=(5.0, 33.0), every=4.0):
    """(x, y, z) of the red alarm beacons down the lobby ahead of the checkpoint at `z`: hung under the mezzanine's
    edge on both sides (BALCONY_EDGE in the entrance hall, under the gallery's edge beam past `hall`)."""
    spots = []
    dz = ahead[0]
    while dz <= ahead[1] + 1e-6:
        at = z + dz
        x, y = (M.BALCONY_EDGE - .1, M.BALCONY_Y - .42) if at < hall - .5 else (M.GALLERY_EDGE + .1, M.BALCONY_Y - .92)
        spots.extend(((-x, y, at), (x, y, at)))
        dz += every
    return spots


def beacon_housing(node, p):
    """An alarm beacon's housing: a dark steel box under the mezzanine's edge, its dark red lens toward the lane
    (the model's +x faces the lane: placed with World.side)."""
    node.shape(p.steel).box((0, .2, 0), (.2, .08, .4))
    node.shape(p.black).box((0, 0, 0), (.16, .34, .36))
    node.shape(p.vein).box((.085, 0, 0), (.01, .26, .28))


def detector_alarm(world, beats, z, hall):
    """The metal detector trips as the player comes up to it, and the lobby goes on alert where he is looking: on
    each of `beats` (from two beats before he steps through), the red lamps on the checkpoint's three detectors
    flash, and so does a row of red beacons under the mezzanine's edge down the hall ahead of him. Each flash is its
    own short event (a lamp shown and hidden within a quarter second: halo_cues keeps a flash in one script), so a
    restart cannot leave the alarm lit or running on the old clock."""
    p = world.p
    beacons = alarm_beacons(z, hall)
    housing = world.model('MatrixAlarmBeacon', beacon_housing)
    for x, y, at in beacons:
        world.side(housing, -1 if x < 0 else 1, abs(x), at, y=y)
    for index, at in enumerate(beats):
        name = f'MatrixDetectorAlarm{index}'
        root = Node(name)
        lit = root.child(name + 'Lit', at=(0, 0, 0), scale=TINY)
        red = lit.shape(p.ember)
        for x in ALARM_X:
            red.box((x - .12, 2.27, -.36), (.16, .12, .05))              # the header's red lamp, toward the player
            red.box((x, 1.1, -.33), (1.0, .06, .03))                      # the red band across the frame
            for side in (-1, 1):
                red.box((x + side * .66, 1.1, -.33), (.04, 1.4, .03))     # the side panels' strips go red
        for bx, by, bz in beacons:
            out = -1 if bx < 0 else 1
            red.box((bx - out * .1, by, bz - z), (.05, .4, .42))                 # the lens lit, toward the lane
            red.box((bx - out * .04, by + .3, bz - z), (.02, .05, 1.8))          # its glare along the edge
        lit.tween(name + 'Flash', [('S', TINY, FULL, .01), ('W', .2), ('S', FULL, TINY, .01)])
        world.stage(root, name + 'Flash', at, 0, z, wake=2.0, until=at + 1.0)


def chips(world, name, at, x, y, z, size=.5):
    """Bullets hit a marble column: a puff of pale dust off its face and chunks thrown out toward the lane."""
    p = world.p
    root = Node(name)
    side = 1 if x > 0 else -1
    burst(root, name + 'Dust', name + 'Hit', dust_of(p), (0, 0, 0), .01, size=size, glow=False, tongues=2, dirt=p.vein)
    for k in range(3):
        chunk = root.child(f'{name}Chunk{k}', at=AWAY)
        chunk.shape(p.vein if k % 2 else p.marble).box((0, 0, 0), (.16, .12, .14), rot=euler(x=30 * k, z=40))
        a = (0, 0, 0)
        b = (-side * (.6 + .3 * k), .3 + .2 * k, -.4 + .4 * k)
        c = (-side * (1.0 + .4 * k), -y + .06, -.6 + .6 * k)
        thrown(chunk, name + 'Hit', [a, b, c], [.18, .3], rest=passed(z, at, .49))
    world.stage(root, name + 'Hit', at, x, z, wake=2.0, y=y, until=max(at + 3, (z + 4) / SPEED + 1.0))


def column_fire(world, times, columns):
    """Chips off the arcade's columns, one burst on each of `times` (drum beats), on a column 7 to 15 m ahead of the
    player, side to side. `columns`: [(x, z)] of the columns' faces toward the lane."""
    rng = random.Random(11)
    for index, at in enumerate(times):
        ahead = [(x, z) for x, z in columns if 7.0 < z - at * SPEED < 15.0 and (x > 0) == (index % 2 == 0)]
        if not ahead:
            continue
        x, z = ahead[rng.randrange(len(ahead))]
        chips(world, f'MatrixChips{index}', at, x, 1.2 + rng.random() * 2.2, z + rng.uniform(-.4, .4), size=.4 + .2 * rng.random())


def squad_crossing(world, name, at, ahead=17.0):
    """A squad of tactical police runs across the far end of the hall, from a door on the right to the left wall,
    while the player is in the bar between two fights: the police pouring in."""
    p = world.p
    root = Node(name)
    for k in range(5):
        man = root.child(f'{name}Man{k}', at=AWAY)
        K.figure(man.child(f'{name}Body{k}', rot=euler(y=-90)), p, 'trooper', 'both')
        z = rel(at, at, ahead + 1.2 * k)
        a, b = (10.0, 0, z), (-10.5, 0, z + 1.0)
        fly(man, name + 'Runs', [a, b], [2.1], wait=.16 * k)
    world.stage(root, name + 'Runs', at, 0, at * SPEED, wake=1.0, until=at + 4)


def casings(world, name, at, x, z, count=10):
    """Spent brass falling from the mezzanine's edge where somebody up there is firing: a shower of small casings."""
    p = world.p
    root = Node(name)
    rng = random.Random(len(name))
    for k in range(count):
        case = root.child(f'{name}Case{k}', at=AWAY)
        case.shape(p.gold).tube((0, 0, -.03), (0, 0, .03), .012, sides=4, rot=euler(x=40 * k, y=25 * k))
        a = (rng.uniform(-.2, .2), M.BALCONY_Y + .2, rng.uniform(-.6, .6))
        b = (a[0] + rng.uniform(-.4, .4), .02, a[2] + rng.uniform(-.4, .4))
        thrown(case, name + 'Falls', [a, b], [.75], wait=.12 * k, rest=passed(z, at, .12 * k + .76))
    world.stage(root, name + 'Falls', at, x, z, wake=2.0, until=max(at + 6, (z + 4) / SPEED + 1.0))


def elevator_blast(world, at, z):
    """The middle elevator's doors blow out of their frame at the end of the hall, a fireball after them: the bomb in
    the shaft. The two brass leaves fly toward the player, spinning, and land to either side of the lane."""
    p = world.p
    name = 'MatrixElevatorBlast'
    root = Node(name)
    signal = name + 'Goes'
    for side in (-1, 1):
        leaf = root.child(f'{name}Leaf{side}', at=(side * .6, 1.4, -.02))
        spin = leaf.child(f'{name}Spin{side}')               # the leaf itself, so that it spins as it flies
        spin.shape(p.gold).box((0, 0, 0), (1.18, 2.78, .05))
        spin.shape(p.black).box((-side * .58, 0, -.03), (.02, 2.78, .01))
        a = (side * .6, 1.4, -.02)
        b = (side * 2.6, 2.6, -4.5)
        c = (side * 3.8, .1, -7.5)
        leaf.tween(signal, [('T', a, b, .35), ('T', b, c, .4)])          # they lie where they land
        spin.tween(signal, [('R', (0, 0, 0), (-80, side * 40, side * 20), .35), ('R', (-80, side * 40, side * 20), (-90, side * 70, 0), .4)])
    burst(root, name + 'Fire', signal, fire_of(p), (0, 1.4, -1.0), .02, size=2.4, debris=3, tongues=4)
    burst(root, name + 'Fire2', signal, fire_of(p), (0, 1.6, -3.0), .2, size=1.6, glow=False, tongues=3)
    burst(root, name + 'Smoke', signal, p, (0, 2.6, -4.5), .45, size=1.8, glow=False, tongues=0, dirt=p.steel)
    world.stage(root, signal, at, 0, z, wake=4.0, until=max(at + 6, (z + 6) / SPEED + 1.0))


def lift_doors(world, name, cue, side, z):
    """The doors of a lift in the elevator lobby's wall part as the soldier inside it is about to run out (his run
    starts in the car, 1.25 s before his cue, five metres out to his side) and close again behind him: they end
    the run shut, as they began. Placed like matrix_models.lift_bay (face on +x, the right side turned round)."""
    p = world.p
    root = Node(name)
    signal = name + 'Opens'
    spawn = cue - 1.25
    opens = spawn - .45
    for k in (-1, 1):
        leaf = root.child(f'{name}Leaf{k}', at=(-2.9, 1.35, k * .41))
        leaf.shape(p.gold).box((0, 0, 0), (.05, 2.7, .8))
        leaf.shape(p.black).box((.03, 0, -k * .39), (.01, 2.7, .02))
        shut, open_ = (-2.9, 1.35, k * .41), (-2.9, 1.35, k * 1.18)
        leaf.tween(signal, [('T', shut, open_, .35), ('W', 1.6), ('T', open_, shut, .6)])
    world.stage(root, signal, opens, side * M.LIFT_WALL_X, z, wake=3.0, yaw=0 if side < 0 else 180, until=opens + 3.5)


def steps_out(world, name, appears, x, z, column, kind='trooper'):
    """A soldier bursts out from behind a column of the hall (`column`: its centre (x, z)) onto his spot and becomes
    the enemy there on the second he appears: hidden behind its far side, two strides out, gone into the enemy."""
    p = world.p
    root = Node(name)
    signal = name + 'Bursts'
    side = 1 if column[0] > 0 else -1
    body = root.child(name + 'Body', at=AWAY, rot=euler(y=180 + side * 35))
    K.figure(body.child(name + 'Figure'), p, kind, 'aim')
    hide = (column[0] - x + side * .15, 0, column[1] - z + .95)          # tucked in behind the column's far face
    start = appears - .75
    out = (0, 0, hide[2])                                               # out past the column's far face, then on
    body.tween(signal, [('T', AWAY, hide, .01), ('W', .12), ('T', hide, out, .3), ('T', out, (0, 0, 0), .3), ('S', FULL, TINY, .02),
                        ('T', (0, 0, 0), AWAY, .01), ('S', TINY, FULL, .01)])
    world.stage(root, signal, start, x, z, wake=2.5, until=appears + 1.5)


def desk_guard(world, appears, x, z):
    """The guard on duty rises from his crouch behind the security desk and steps out round its near end onto his
    spot, and becomes the enemy there on the second he appears (docs/charting.md: a prop figure becomes an enemy on
    the pop-in's own second)."""
    p = world.p
    name = 'MatrixDeskGuard'
    root = Node(name)
    signal = name + 'Rises'
    body = root.child(name + 'Body', at=AWAY, rot=euler(y=180))
    K.figure(body.child(name + 'Figure'), p, 'guard', 'aim')
    down, up = (1.6, -1.0, 1.0), (1.6, 0, 1.0)
    out = (1.6, 0, -1.05)
    start = appears - 1.15
    body.tween(signal, [('T', AWAY, down, .01), ('T', down, up, .35), ('T', up, out, .4), ('T', out, (0, 0, 0), .38),
                        ('S', FULL, TINY, .02), ('T', (0, 0, 0), AWAY, .01), ('S', TINY, FULL, .01)])
    world.stage(root, signal, start, x, z, wake=2.5, until=appears + 1.5)


def shaft(world, start, end, z0, z1):
    """Up the elevator shaft: walls either side; the doors of the floors, the shaft's beams and a counterweight slide
    down past the player again and again as if the player were rising fast; light far above. Ends at a doorway onto
    the roof."""
    p = world.p
    name = 'MatrixShaft'
    root = Node(name)
    long = z1 - z0
    for side in (-1, 1):
        root.shape(p.concrete).box((side * 3.4, 4.0, long / 2), (.4, 22.0, long))
        root.shape(p.steel).box((side * 2.9, 4.0, long / 2), (.08, 22.0, .2))                    # guide rails
    for x in (-1.6, 1.6):
        root.shape(p.black).box((x, 4.0, long * .5), (.04, 22.0, .04))                          # the cables
    root.shape(p.pale).box((0, 14.8, long / 2), (6.4, .1, long))                               # light far above
    end_wall = root.shape(p.concrete)
    for side in (-1, 1):
        end_wall.box((side * 2.2, 4.0, long), (2.6, 22.0, .3))
    end_wall.box((0, 8.6, long), (1.8, 12.8, .3))
    root.shape(p.amber).box((0, 2.5, long - .16), (.4, .1, .02))                               # the lamp over the door
    cycle = 1.1
    loops = int((end - start) / cycle) + 1
    for k in range(4):
        band = root.child(f'{name}Floor{k}', at=(0, 13.0, 0))
        y_top, y_low = 13.0, -6.0
        for side in (-1, 1):
            band.shape(p.steel).box((side * 3.17, 0, long / 2), (.06, .25, long))
            band.shape(p.gold).box((side * 3.16, -1.3, long * (.3 + .2 * k)), (.04, 2.4, 1.4))   # a floor's doors, from behind
            band.shape(p.amber).box((side * 3.14, .4, long * (.3 + .2 * k)), (.02, .2, .5))
        steps = [('W', k * cycle / 4)] + [('T', (0, y_top, 0), (0, y_low, 0), cycle), ('T', (0, y_low, 0), (0, y_top, 0), .01)] * loops
        band.tween(name + 'Rises', steps)
    weight = root.child(name + 'Weight', at=AWAY)
    weight.shape(p.steel).box((0, 0, 0), (.6, 2.4, .9))
    fly(weight, name + 'Rises', [(2.4, 14.0, long * .55), (2.4, -8.0, long * .55)], [.9], wait=1.4)
    world.stage(root, name + 'Rises', start, 0, z0, wake=3.0, until=end + 2)


# ================================================================ 2. the roof
def helicopter(world, rise, fire, crash, out_of_sight):
    """The helicopter rises from below the parapet on the right, keeps station beside the roof with its nose toward
    the player and the door gun on the lane side, and fires a burst at each of `fire` (seconds) into the parapet and
    the roof beside the lane: one recoil, a flash and a tracer for each, chips where it hits. On `crash` it lurches
    sideways into the glass tower; the glass ripples out from where it goes in, in rings; a fireball."""
    p = world.p
    name = 'MatrixHeli'
    root = Node(name)
    signal = name + 'Rises'
    fly_node = root.child(name + 'Fly', at=AWAY)
    sway = fly_node.child(name + 'Sway')
    yaw = sway.child(name + 'Yaw', rot=euler(y=200), scale=HELI_SCALE)
    craft = yaw.child(name + 'Body', at=(0, 0, 0))
    gun = H.helicopter(craft, p)
    a = (HELI_X + 2.0, -14.0, rel(rise, rise, HELI_AHEAD - 2))
    b = (HELI_X, HELI_Y, rel(rise, rise + 2.6, HELI_AHEAD))
    c = (HELI_X, HELI_Y, rel(rise, crash - .3, HELI_AHEAD))
    impact = (TOWER_FACE - 1.8, HELI_Y + 3.5, rel(rise, crash + .75, IMPACT_AHEAD))
    fly_node.tween(signal, [('T', AWAY, a, .01), ('T', a, b, 2.6), ('T', b, c, crash - .3 - rise - 2.6), ('T', c, impact, 1.05),
                            ('T', impact, AWAY, .01)])
    moments(fly_node, crash - .3 - rise)                 # the lurch into the tower on its own event (halo_cues)
    rock = [('R', (0, 0, 0), (3, 0, -4), 1.2), ('R', (3, 0, -4), (-2, 0, 3), 1.4), ('R', (-2, 0, 3), (0, 0, 0), 1.2)]
    loops = int((crash - .3 - rise) / 3.8)
    sway.tween(signal, rock * loops + [('R', (0, 0, 0), (0, -30, 40), 1.0)])
    moments(sway, loops * 3.8)                           # ... and its roll as it goes in
    spin_steps = [('R', (0, 0, 0), (0, 120, 0), .1), ('R', (0, 120, 0), (0, 240, 0), .1), ('R', (0, 240, 0), (0, 359, 0), .1)]
    name_rotor = craft.name + 'Rotor'
    for child in craft.children:
        if child.name == name_rotor:
            child.tween(signal, spin_steps * int((crash + 1 - rise) / .3))
    # The gun: one recoil and a flash per burst; tracer from the muzzle to the hit; chips where it lands.
    recoil = []
    last = 0.0
    for at in fire:
        wait = at - rise - last
        recoil += [('W', max(.01, wait - .01)), ('T', (0, 0, 0), (0, 0, -.12), .04), ('T', (0, 0, -.12), (0, 0, 0), .25)]
        last = at - rise + .29
    gun.tween(signal, recoil)
    for index, at in enumerate(fire):
        if index % 2:                                    # across the lane, into the far parapet: the tracer crosses the lane's sky
            hit = (-M.PARAPET - .1, 1.15 + .2 * (index % 3), rel(rise, at, 8.0 + 2.0 * (index % 3)))
        else:                                            # into the roof on its own side
            hit = (M.PARAPET - .4, .1, rel(rise, at, 5.5 + 2.0 * (index % 3)))
        muzzle = (HELI_X - 1.4, HELI_Y + 1.9, rel(rise, at, HELI_AHEAD + .8))
        flash = root.child(f'{name}Flash{index}', at=muzzle, scale=TINY)
        flash.shape(p.amber).dome((0, 0, 0), (.45, .3, .3), sides=6, bands=2, sweep=180)
        flash.tween(signal, [('W', at - rise), ('S', TINY, FULL, .02), ('S', FULL, TINY, .14)])
        dx, dy, dz = (h - m for h, m in zip(hit, muzzle))
        tracer = root.child(f'{name}Tracer{index}', at=muzzle, rot=aim(dx, dy, dz), scale=TINY)
        length = (dx * dx + dy * dy + dz * dz) ** .5
        tracer.shape(p.amber).tube((0, 0, 0), (0, 0, length), .05, sides=4)
        tracer.tween(signal, [('W', at - rise + .02), ('S', TINY, FULL, .02), ('W', .08), ('S', FULL, TINY, .06)])
        burst(root, f'{name}Hit{index}', signal, dust_of(p), hit, at - rise + .12, size=.55, glow=False, tongues=2, dirt=p.concrete)
    # The tower takes it: the glass ripples out from where it went in, three rings, and a fireball.
    land = crash + .75 - rise
    for k in range(5):                                   # the glass ripples first, ring after ring across the whole face
        ring = root.child(f'{name}Ripple{k}', at=(TOWER_FACE - .06, impact[1], impact[2]), scale=TINY)
        shape = ring.shape(p.pale if k % 2 == 0 else p.cyan)
        for step in range(20):
            a0, a1 = radians(step * 18), radians(step * 18 + 18)
            shape.tube((0, sin(a0) * 1.0, cos(a0) * 1.0), (0, sin(a1) * 1.0, cos(a1) * 1.0), .03, sides=3)
        big = (1, 12.0, 12.0)
        ring.tween(signal, [('W', land + .16 * k), ('S', TINY, (1, .4, .4), .02), ('S', (1, .4, .4), big, 1.2), ('S', big, TINY, .02)])
    burst(root, name + 'Crash', signal, fire_of(p), (TOWER_FACE - .8, impact[1], impact[2]), land + .55, size=4.2, debris=4, tongues=5)
    burst(root, name + 'Crash2', signal, fire_of(p), (TOWER_FACE - 1.4, impact[1] - 2.0, impact[2] - 2.0), land + .8, size=2.6, glow=False)
    later_flame(root, name + 'Burning', signal, p, (TOWER_FACE - .3, impact[1] - 1.0, impact[2]), 1.6, out_of_sight - crash, land + .8)
    # Spent brass pours from the door while the gun fires, and falls past the parapet.
    first, last_shot = fire[0] - rise, fire[-1] - rise
    for k in range(8):
        case = fly_node.child(f'{name}Case{k}', at=AWAY)
        case.shape(p.gold).tube((0, 0, -.04), (0, 0, .04), .018, sides=4, rot=euler(x=35 * k, y=50 * k))
        top, bottom = (-1.3 - .05 * k, 1.5, .4 + .1 * (k % 3)), (-1.6 - .15 * k, -HELI_Y - 1.0, .6 + .2 * (k % 3))
        cycle = .55 + .05 * (k % 3)
        steps = [('W', first + .07 * k), ('T', AWAY, top, .01)]
        steps += [('T', top, bottom, cycle), ('T', bottom, top, .01)] * int((last_shot - first) / (cycle + .01))
        steps.append(('T', top, AWAY, .01))
        case.tween(signal, steps)
    world.stage(root, signal, rise, 0, rise * SPEED, wake=2.0, until=out_of_sight)
    return rel(rise, crash + .75, IMPACT_AHEAD) + rise * SPEED


def _ellipse(shape, rx, ry, z, thick=.02, hole=0.0, sides=14):
    """A flat ellipse across the lane's axis at z (a solid disc, or a ring when `hole` is the inner fraction)."""
    points = [(cos(radians(k * 360 / sides)), sin(radians(k * 360 / sides))) for k in range(sides)]
    if not hole:
        shape.plate([(rx * c, ry * v, z) for c, v in points], thick)
        return
    for (c0, v0), (c1, v1) in zip(points, points[1:] + points[:1]):
        shape.plate([(rx * c0, ry * v0, z), (rx * c1, ry * v1, z), (rx * hole * c1, ry * hole * v1, z), (rx * hole * c0, ry * hole * v0, z)], thick)


def bullet_dodge(world, fire, duck, leaves):
    """The agent on the roof: he stands in the lane eight metres beyond the place the player ducks and fires; the
    bullets come at the player and slow almost to a stop, hanging in an open lattice of three staggered rows across
    the lane at head height, each slug in ripples of bent air with a tunnel of rings trailing back to the gun. The
    lattice fills the chart's rising bar (`duck`): its lowest rings touch the bar's underside, and strays hang low at
    the sides where the bar's posts are. On `leaves` he leaps away over the parapet."""
    p = world.p
    name = 'MatrixDodge'
    root = Node(name)
    signal = name + 'Fires'
    start = fire[0] - .9
    band = rel(start, duck, .5)                     # the bar's middle, in the prop's frame
    low, high = UNDERSIDE['LimboShort'], UNDERSIDE['LimboShort'] + .75
    middle, half_y = (low + high) / 2, (high - low) / 2
    agent_z = band + 8.0
    man = root.child(name + 'Agent', at=(0, 0, agent_z), scale=TINY)
    away = (-9.5, 6.0, agent_z + 4.0)
    man.tween(signal, [('S', TINY, FULL, .3), ('W', leaves - start - .3)])
    leap = man.child(name + 'Leap')
    K.figure(leap.child(name + 'AgentBody', rot=euler(y=180)), p, 'agent', 'fire')
    leap.tween(signal, [('W', leaves - start), ('T', (0, 0, 0), (-4.5, 4.0, 2.0), .35), ('T', (-4.5, 4.0, 2.0), (away[0], away[1], 4.0), .3),
                        ('S', FULL, TINY, .01)])
    gun = (.32, 1.45, agent_z - .5)
    gone = duck - start + .7
    # The volley: three staggered rows of bullets hanging across the bar's volume, open between them. The lowest row's
    # outer rings touch the bar's underside; a few strays hang low at the sides, where the bar's posts are.
    ring = .125
    spots = [(-1.7 + k * .68, low + ring, 0) for k in range(6)]
    spots += [(-1.36 + k * .68, middle, 1) for k in range(5)]
    spots += [(-1.7 + k * .68, high - ring, 2) for k in range(6) if k % 2 == 0]
    spots += [(side * x, y, 3) for side in (-1, 1) for x, y in ((1.45, .55), (1.8, 1.0))]
    for index, (x, y, row) in enumerate(spots):
        wait = fire[row % 2] - start + .015 * index                                 # all in place two beats before the duck
        arrive = wait + .45
        stop, near = (x, y, band - .3 - .12 * (row % 2)), (x, y, band + 2.5)
        bullet = root.child(f'{name}Bullet{index}', at=AWAY)
        bullet.shape(p.amber).tube((0, 0, -.2), (0, 0, .06), .032, .016, sides=6)                 # the slug, hot, nose to the player
        bullet.shape(p.amber).dome((0, 0, 0), (.032, .05, .032), sides=6, bands=2, sweep=90, rot=euler(x=-90), at=(0, 0, -.2))
        bullet.shape(p.pale).tube((0, 0, .06), (0, 0, 1.8), .012, .003, sides=4)                          # its wake
        bullet.tween(signal, [('W', wait), ('T', AWAY, gun, .01), ('T', gun, near, .3), ('T', near, stop, .15),
                              ('W', max(.05, gone - arrive)), ('T', stop, AWAY, .01)])
        air = bullet.child(f'{name}Air{index}', scale=TINY)
        for k, f in enumerate((1.0, .78, .56, .34)):                                                      # concentric ripples facing the player
            _ellipse(air.shape(p.pale if k % 2 == 0 else p.cyan), ring * f, ring * f, -.12 - .02 * k, thick=.008, hole=.8, sides=12)
        for k, (dz, grow) in enumerate(((.35, 1.15), (.8, 1.35), (1.35, 1.6), (2.0, 1.9))):                # the tunnel trailing back to the gun
            _ellipse(air.shape(p.cyan if k % 2 == 0 else p.pale), ring * grow, ring * grow, dz, thick=.008, hole=.86, sides=12)
        air.tween(signal, [('W', arrive), ('S', TINY, FULL, .12)])
    for index, at in enumerate(fire):
        lamp(root, f'{name}Flash{index}', signal, p, p.amber, (.32, 1.45, agent_z - .45), (.35, .35, .35), 1, .14, wait=at - start)
    world.stage(root, signal, start, 0, start * SPEED, wake=2.0, until=duck + 2)


def code_column(parent, name, signal, p, x, y, z, high, seconds, phase=0.0, glyphs=CODE_GLYPHS, size=1.0):
    """A column of falling code: glyphs (small upright blocks of three shapes) in a line, the head one white, the
    tail fading darker; the whole column falls `high` metres again and again for `seconds`."""
    col = parent.child(name, at=(x, y, z))
    head = col.shape(p.pale)
    code = col.shape(p.code)
    rng = random.Random(name)
    step = .42 * size
    q = size
    for k in range(glyphs):
        gy = -k * step
        shape = head if k == 0 else code
        w = (.2 if k < 3 else .16) * q
        kind = rng.randrange(4)
        if kind == 0:
            shape.box((0, gy, 0), (w, .3 * q, .02))
        elif kind == 1:
            shape.box((0, gy + .08 * q, 0), (w, .06 * q, .02))
            shape.box((0, gy - .06 * q, 0), (.05 * q, .22 * q, .02))
        elif kind == 2:
            shape.box((-.05 * q, gy, 0), (.05 * q, .3 * q, .02))
            shape.box((.04 * q, gy + .1 * q, 0), (.1 * q, .06 * q, .02))
        else:
            shape.box((0, gy + .1 * q, 0), (w, .05 * q, .02))
            shape.box((0, gy - .1 * q, 0), (w, .05 * q, .02))
            shape.box((.07 * q, gy, 0), (.05 * q, .25 * q, .02))
    cycle = 1.6 + rng.random() * .8
    loops = max(1, int((seconds - phase) / (cycle + .01)))   # every fall done inside `seconds`: nothing runs on
    top, low = (x, y, z), (x, y - high, z)
    steps = [('W', phase)] if phase > 0 else []
    steps += [('T', top, low, cycle), ('T', low, top, .01)] * loops
    col.tween(signal, steps)
    return col


def code_sky(world, name, start, end, z0, z1, high=(16.0, 30.0), half=13.0, every=12.0, inner=4.0):
    """Columns of green code falling in the sky over the route between z0 and z1, world-fixed (no parallax trick): a
    patch every `every` metres, each with columns at the given heights, out to `half` metres either side and never
    nearer the lane than `inner`. Each patch wakes as the player comes near."""
    p = world.p
    rng = random.Random(name)
    z = z0
    index = 0
    while z < z1:
        root = Node(f'{name}{index}')
        signal = f'{name}{index}Falls'
        reach = z - 30.0
        at = max(start, reach / SPEED)
        for k in range(5):
            side = 1 if (k + index) % 2 else -1
            x = side * rng.uniform(inner, half)
            y = rng.uniform(*high)
            code_column(root, f'{name}{index}C{k}', signal, p, x, y, rng.uniform(-every / 2, every / 2), 14.0,
                        min(end, (z + 20) / SPEED) - at + 2, phase=rng.random(), glyphs=9, size=2.2)
        world.stage(root, signal, at, 0, z, wake=.5, until=min(end, (z + 20) / SPEED) + 1)
        z += every
        index += 1


def code_curtain(world, name, at, z, half=12.0, low=-10.0, high=14.0):
    """A wall of falling code across the route at z: the edge of the roof's world, which the player leaps through."""
    p = world.p
    root = Node(name)
    signal = name + 'Falls'
    rng = random.Random(name)
    x = -half
    k = 0
    while x <= half:
        code_column(root, f'{name}C{k}', signal, p, x, rng.uniform(low + 8, high), rng.uniform(-.3, .3), 9.0, 7.0, phase=rng.random())
        x += .75 + rng.random() * .3
        k += 1
    world.stage(root, signal, at - 4.0, 0, z, wake=1.0, until=at + 2)


# ================================================================ 3. the freeway
def flatbed(world, start, end):
    """The trailer under the player: rides with the player from `start` to `end`."""
    p = world.p
    name = 'MatrixFlatbed'
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    fly(ride, name + 'Rolls', [(0, 0, 0), (0, 0, SPEED * (end - start))], [end - start], stay=True)
    bed = ride.child(name + 'Bed')
    M.flatbed(bed, p)
    world.stage(root, name + 'Rolls', start, 0, start * SPEED, wake=1.0, until=end + 1)


def oncoming(world, name, at, lane, kind=0, ahead=40.0, behind=-14.0, speed=13.0):
    """A car in the oncoming lanes coming at the player (left of the median): level with the player at `at`."""
    p = world.p
    root = Node(name)
    car = root.child(name + 'Drive', at=AWAY)
    body = car.child(name + 'Body', rot=euler(y=180))
    if kind == 3:
        M.semi(body, p, paint=[p.blue, p.white, p.red][len(name) % 3])
    elif kind == 2:
        M.suv(body, p, paint=p.black)
    else:
        M.sedan(body, p, None, kind + len(name))
    rate = speed + SPEED
    lead = ahead / rate
    trail = -behind / rate
    a = (lane, ROAD, rel(at - lead, at - lead, ahead) - speed * 0)
    b = (lane, ROAD, a[2] - speed * (lead + trail))
    fly(car, name + 'Comes', [a, b], [lead + trail])
    world.stage(root, name + 'Comes', at - lead, 0, (at - lead) * SPEED, wake=.6, until=at + trail + .5)


def overtaker(world, name, at, lane, ahead=30.0, behind=-12.0, speed=8.0, paint=None):
    """A car in our direction coming up from behind the player and away ahead: level with the player at `at`."""
    p = world.p
    root = Node(name)
    car = root.child(name + 'Drive', at=AWAY)
    M.sedan(car.child(name + 'Body'), p, paint, len(name))
    rate = speed - SPEED
    t0, t1 = at + behind / rate, at + ahead / rate
    a = (lane, ROAD, behind)
    b = (lane, ROAD, behind + speed * (t1 - t0))
    fly(car, name + 'Comes', [a, b], [t1 - t0])
    world.stage(root, name + 'Comes', t0, 0, t0 * SPEED, wake=.6, until=t1 + .5)


def agent_leap(world, name, lands, x, z, side=None, kind='agent'):
    """An agent leaps from a car further out onto the roof of the car at (x, z), landing on `lands` and becoming the
    chart's enemy there (the figure is gone on the second the pop-in appears)."""
    p = world.p
    root = Node(name)
    signal = name + 'Leaps'
    side = side or (1 if x > 0 else -1)
    man = root.child(name + 'Man', at=AWAY)
    K.figure(man.child(name + 'Body', rot=euler(y=180 - side * 50)), p, kind, 'leap')
    a = (x + side * 4.0, 0.0, z + 5.0)
    top = (x + side * 2.0, 3.0, z + 2.6)
    b = (x, 0.0, z)
    fly(man, signal, [a, top, b], [.38, .34], wait=.2)
    burst(root, name + 'Sparks', signal, SimpleNamespace(hot=p.amber, glow=p.pale, steel=p.steel), (x, .15, z), .92,
          size=.45, glow=True, tongues=4)                                                         # the roof dents: sparks
    world.stage(root, signal, lands - .97, 0, 0, wake=1.5, until=lands + .5)


def car_flip(world, name, at, lane, ahead=15.0, side=1):
    """A car ahead in the next lane is hit and goes over: it lifts, rolls one and a half times through the air toward
    the barrier and lands on its roof, a burst of glass and sparks as it lands."""
    p = world.p
    root = Node(name)
    signal = name + 'Flips'
    car = root.child(name + 'Car', at=AWAY)
    roll = car.child(name + 'Roll')
    M.sedan(roll.child(name + 'Body', at=(0, -.7, 0)), p, None, len(name))
    z = rel(at, at, ahead)
    a, b, c = (lane, ROAD + .7, z), (lane + side * 2.5, ROAD + 4.5, z + 3.0), (lane + side * 4.6, ROAD + 1.2, z + 5.5)
    fly(car, signal, [a, b, c], [.55, .5], wait=0.0, stay=True)
    roll.tween(signal, [('R', (0, 0, 0), (0, 0, -side * 120), .35), ('R', (0, 0, -side * 120), (0, 0, -side * 240), .35),
                        ('R', (0, 0, -side * 240), (0, 0, -side * 180), .35)])
    burst(root, name + 'Lands', signal, p, (c[0], ROAD + .5, c[2]), 1.05, size=1.2, glow=False, tongues=2, dirt=p.pale)
    world.stage(root, signal, at, 0, at * SPEED, wake=1.5, until=at + 6)


def motorcycle(world, name, start, end, lane=TWINS_LANE, speed=8.0, behind=-6.0):
    """The black sport bike with its two riders comes up the oncoming lanes from behind the player and weaves away
    ahead between the oncoming cars."""
    p = world.p
    root = Node(name)
    signal = name + 'Weaves'
    run = root.child(name + 'Run', at=AWAY)
    lean = run.child(name + 'Lean')
    H.sport_bike(lean, p)
    seconds = end - start
    legs = 6
    points = [(lane + (.8 if k % 2 else -.7) * (k > 0), ROAD, behind + speed * seconds * k / legs) for k in range(legs + 1)]
    fly(run, signal, points, [seconds / legs] * legs)
    tilt = []
    for k in range(legs):
        side = 1 if k % 2 == 0 else -1
        tilt += [('R', (0, 0, 0), (0, side * 12, -side * 18), seconds / legs / 2), ('R', (0, side * 12, -side * 18), (0, 0, 0), seconds / legs / 2)]
    lean.tween(signal, tilt)
    world.stage(root, signal, start, 0, start * SPEED, wake=1.0, until=end + .5)


def twins(world, name, start, phase, leave, lane=TWINS_LANE, ahead=5.5):
    """The white SUV comes up on the left and keeps pace beside the trailer, a pale twin at each window on our side;
    on `phase` they pass out through the doors as if the car were not there, stand in the air beside it, flicker, and
    pass back in; on `leave` it drops back and is gone."""
    p = world.p
    root = Node(name)
    signal = name + 'Comes'
    car = root.child(name + 'Drive', at=AWAY)
    M.suv(car.child(name + 'Body'), p, paint=p.white)
    a = (lane, ROAD, -18.0)
    b = (lane, ROAD, rel(start, start + 3.0, ahead))
    b1 = (lane, ROAD, rel(start, phase - 1.2, ahead))
    b2 = (lane + .8, ROAD, rel(start, phase, ahead + 4.5))                  # it pulls ahead and in, into the middle of the view
    b3 = (lane + .8, ROAD, rel(start, phase + 2.6, ahead + 4.5))
    b4 = (lane, ROAD, rel(start, phase + 3.8, ahead))
    c = (lane, ROAD, rel(start, leave, ahead))
    d = (lane, ROAD, rel(start, leave + 3.0, -16.0))
    car.tween(signal, [('T', AWAY, a, .01), ('T', a, b, 3.0), ('T', b, b1, phase - 1.2 - start - 3.0), ('T', b1, b2, 1.2), ('T', b2, b3, 2.6),
                       ('T', b3, b4, 1.2), ('T', b4, c, leave - phase - 3.8), ('T', c, d, 3.0), ('T', d, AWAY, .01)])
    for k, dz in enumerate((.9, -.8)):
        seat = car.child(f'{name}Seat{k}', at=(.55, .55, dz))
        body = seat.child(f'{name}Twin{k}', rot=euler(y=90))
        H.twin(body, p)
        out = (2.4 + .5 * k, .9, dz)
        seat.tween(signal, [('W', phase - start + .2 * k), ('T', (.55, .55, dz), out, .45), ('W', 1.4), ('T', out, (.55, .55, dz), .45)])
        flicker = [('S', FULL, (1, 1, .02), .05), ('S', (1, 1, .02), FULL, .05)] * 4
        body.tween(signal, [('W', phase - start + .2 * k)] + flicker + [('W', .9)] + flicker)
    world.stage(root, signal, start, 0, start * SPEED, wake=1.5, until=leave + 4)


def head_on(world, name, at, ahead=22.0, end=None):
    """Two big rigs meet head-on well ahead of the player, cab to cab over the median. For more than a bar before,
    both are in view ahead-left closing on each other: one comes down the oncoming lanes; the other runs ahead of
    the player in the next lane and swerves across the median into it. The cabs rear up and both trailers
    jack-knife; the fireball is built in layers (a white core, tongues, black smoke rolling up, trailer panels
    flying, a wheel bouncing across the lane's sky) and keeps growing as the player rides past; then it burns. The
    second rig is a tractor running without a trailer, so nothing of it passes close beside the player."""
    p = world.p
    root = Node(name)
    signal = name + 'Meet'
    lead = 3.2
    meet = (-8.6, ROAD, rel(at - lead, at, ahead))
    back = passed(meet[2], 0.0, lead + 1.5, margin=6.0)      # in the prop's frame: once the player is past the wreck
    burn = 12.0 if end is None else min(12.0, end - (at - lead) - 1.2)   # every fire out before the level ends
    # A, coming down the oncoming lanes (13 m/s), swerving right across the median in its last second.
    a = root.child(name + 'A', at=AWAY)
    a_turn = a.child(name + 'ATurn', rot=euler(y=180))
    M.semi(a_turn.child(name + 'ABody'), p, paint=p.blue)
    a0 = (-14.0, ROAD, meet[2] + 13.0 * lead + 7.4)
    a1 = (-13.2, ROAD, meet[2] + 20.0)
    a2 = (meet[0] - 1.0, ROAD, meet[2] + 7.4)
    fly(a, signal, [a0, a1, a2], [lead - 1.0, 1.0], stay=True)
    a_turn.tween(signal, [('W', lead - 1.0), ('R', (0, 180, 0), (0, 160, 0), 1.0), ('R', (0, 160, 0), (-14, 150, -6), .35),
                          ('R', (-14, 150, -6), (0, 125, 0), .8)])
    # B, already ahead in the next lane and braking, then turning across into A.
    b = root.child(name + 'B', at=AWAY)
    b_turn = b.child(name + 'BTurn')
    M.semi(b_turn.child(name + 'BBody'), p, paint=p.red, trailer=False)      # a tractor running without its trailer
    b0 = (TWINS_LANE, ROAD, meet[2] - 6.6)                    # braking hard, 25 m ahead: the player closes on it
    b1 = (TWINS_LANE, ROAD, meet[2] - 7.0)
    b2 = (meet[0] + .6, ROAD, meet[2] - 7.4)
    fly(b, signal, [b0, b1, b2], [lead - 1.0, 1.0], stay=True)
    b_turn.tween(signal, [('W', lead - 1.0), ('R', (0, 0, 0), (0, -16, 0), 1.0), ('R', (0, -16, 0), (-16, -14, 6), .35),
                          ('R', (-16, -14, 6), (-4, -8, 3), .8)])                 # it rears up; its trailer stays in its lane
    hot = fire_of(p)
    smoke = SimpleNamespace(hot=p.black, glow=p.steel, steel=p.black)
    burst(root, name + 'Core', signal, SimpleNamespace(hot=p.pale, glow=p.pale, steel=p.steel), (meet[0], ROAD + 3.0, meet[2]), lead, size=3.0, tongues=0)
    burst(root, name + 'Fireball', signal, hot, (meet[0], ROAD + 3.5, meet[2]), lead + .08, size=6.0, debris=4, tongues=6)
    burst(root, name + 'Fireball2', signal, hot, (meet[0] + 2.0, ROAD + 2.5, meet[2] - 3.0), lead + .3, size=4.4, tongues=4)
    burst(root, name + 'Fireball3', signal, hot, (meet[0] - 1.5, ROAD + 6.0, meet[2] + 2.0), lead + .6, size=4.0, glow=False, tongues=5)
    burst(root, name + 'Smoke', signal, smoke, (meet[0] - .5, ROAD + 9.0, meet[2] + 1.0), lead + .9, size=5.0, glow=False, tongues=3)
    burst(root, name + 'Smoke2', signal, smoke, (meet[0] + 1.5, ROAD + 11.0, meet[2] - 2.0), lead + 1.6, size=5.5, glow=False, tongues=3)
    burst(root, name + 'Late', signal, hot, (meet[0] - .5, ROAD + 3.5, meet[2] - 4.0), lead + 1.8, size=4.0, tongues=5)
    burst(root, name + 'Late2', signal, hot, (meet[0] - 2.0, ROAD + 5.0, meet[2] + 1.0), lead + 2.8, size=3.6, tongues=4)
    for k, (dx, dy, dz) in enumerate(((5.0, 9.0, -5.0), (-6.0, 11.0, 2.0), (3.0, 12.0, 6.0))):          # trailer panels flying
        panel = root.child(f'{name}Panel{k}', at=AWAY)
        panel.shape(p.white).box((0, 0, 0), (2.2, 1.6, .08), rot=euler(x=30 * k, y=40 * k))
        top = (meet[0] + dx * .6, ROAD + dy, meet[2] + dz * .6)
        end = (meet[0] + dx * 1.3, ROAD + .2, meet[2] + dz * 1.3)
        thrown(panel, signal, [(meet[0], ROAD + 3, meet[2]), top, end], [.6, .8], wait=lead + .05, rest=back)
    wheel = root.child(name + 'Wheel', at=AWAY)                                                         # a wheel bounds across the lane's sky
    spin = wheel.child(name + 'WheelSpin')
    spin.shape(p.black).lathe((-.16, 0, 0), (.16, 0, 0), ((0, .5), (1, .5)), sides=10)
    spin.shape(p.steel).lathe((-.17, 0, 0), (.17, 0, 0), ((0, .22), (1, .22)), sides=8)
    w0, w1, w2, w3 = (meet[0] + 1, ROAD + 2.0, meet[2] - 2), (-2.0, 6.5, meet[2] - 7.0), (4.6, .5, meet[2] - 10.0), (9.0, 2.5, meet[2] - 13.0)
    thrown(wheel, signal, [w0, w1, w2, w3], [.7, .6, .5], wait=lead + .1, rest=back - .4)
    spin.tween(signal, [('W', lead + .1)] + [('R', (0, 0, 0), (170, 0, 0), .2), ('R', (170, 0, 0), (340, 0, 0), .2)] * 5)
    roll = root.child(name + 'Roll', at=AWAY)                                                           # the fireball rolls toward the player
    roll.shape(p.amber).dome((0, 0, 0), (2.6, 2.0, 2.6), sides=8, bands=3, sweep=180)
    roll.shape(p.pale).dome((0, .2, .6), (1.3, 1.1, 1.3), sides=6, bands=2, sweep=180)
    r0, r1 = (meet[0] + 1.0, ROAD + 2.0, meet[2] - 2.0), (-5.2, ROAD + 2.2, meet[2] - 11.0)
    roll.tween(signal, [('W', lead + .15), ('T', AWAY, r0, .01), ('T', r0, r1, 1.3), ('T', r1, AWAY, .01)])
    later_flame(root, name + 'Burning', signal, p, (meet[0], ROAD + 2.8, meet[2]), 2.8, burn - lead - .3 - .4, lead + .3)
    later_flame(root, name + 'Burning2', signal, p, (meet[0] - 2.0, ROAD + 1.5, meet[2] + 3.0), 2.0, burn - lead - .6 - .4, lead + .6)
    later_flame(root, name + 'Burning3', signal, p, (meet[0] + 2.4, ROAD + 1.2, meet[2] - 4.0), 1.6, burn - lead - 1.0 - .4, lead + 1.0)
    world.stage(root, signal, at - lead, 0, (at - lead) * SPEED, wake=1.5, until=at + 10)


def sky_flip(world, name, at, ahead=17.0):
    """A car thrown off the raised lane on the right flies over the lane ahead, turning over high in the air, and
    lands on its roof among the oncoming traffic on the left."""
    p = world.p
    root = Node(name)
    signal = name + 'Flies'
    car = root.child(name + 'Car', at=AWAY)
    roll = car.child(name + 'Roll')
    M.sedan(roll.child(name + 'Body', at=(0, -.7, 0)), p, p.steel, 0)
    z = rel(at, at, ahead)
    pts = [(7.0, .7, z), (3.0, 6.0, z + 1.0), (-3.5, 7.2, z + 2.0), (-9.0, 3.5, z + 3.0), (-13.0, ROAD + .8, z + 4.0)]
    fly(car, signal, pts, [.35, .35, .35, .35], stay=True)
    roll.tween(signal, [('R', (0, 0, 0), (0, 0, 120), .35), ('R', (0, 0, 120), (0, 0, 240), .35), ('R', (0, 0, 240), (0, 0, 359), .35),
                        ('R', (0, 0, 0), (0, 0, 175), .35)])
    burst(root, name + 'Off', signal, SimpleNamespace(hot=p.amber, glow=p.pale, steel=p.steel), (7.0, .3, z), .02, size=.8, tongues=4)
    burst(root, name + 'Lands', signal, fire_of(p), (-13.0, ROAD + .5, z + 4.0), 1.42, size=1.4, glow=False, tongues=3)
    world.stage(root, signal, at, 0, at * SPEED, wake=1.5, until=at + 6)


def code_rain(world, name, start, end, inner=3.2, outer=11.0, count=36):
    """The world dissolving: dense falling code all round the player, in a frame that keeps pace with the player."""
    p = world.p
    root = Node(name)
    signal = name + 'Falls'
    ride = root.child(name + 'Ride', at=AWAY)
    last = end - start - .3                      # back at rest just before the level ends (replay-safe)
    fly(ride, signal, [(0, 0, 0), (0, 0, SPEED * last)], [last])
    rng = random.Random(name)
    for k in range(count):
        a = rng.uniform(0, 360)
        r = rng.uniform(inner, outer)
        x, z = sin(radians(a)) * r, cos(radians(a)) * r + 4.0
        if abs(x) < inner and z > -1:
            x = inner * (1 if x >= 0 else -1) + x * .3
        code_column(ride, f'{name}C{k}', signal, p, x, rng.uniform(4.0, 9.0), z, 8.0, last - .1, phase=rng.random() * 1.5)
    grow = ride.child(name + 'Floor', scale=TINY)
    grow.shape(p.code).box((0, -.02, 4.0), (8.0, .01, 18.0))
    world.stage(root, signal, start, 0, start * SPEED, wake=1.0, until=end + 1)


def phone_rings(world, ring, z):
    """The phone booth in the lane: its sign is lit; the phone rings as the player steps in (its lamp flashes and the
    handset shakes on the hook)."""
    p = world.p
    name = 'MatrixPhone'
    root = Node(name)
    signal = name + 'Rings'
    M.phone_booth(root, p)
    start = ring - 2.6
    lamp(root, name + 'Lamp', signal, p, p.code, (0, 1.6, .38), (.2, .1, .02), 7, .38)
    lamp(root, name + 'Glow', signal, p, p.code, (0, 2.6, 0), (1.2, .05, 1.2), 7, .38)
    lamp(root, name + 'Handset', signal, p, p.pale, (.12, 1.32, .355), (.1, .32, .08), 7, .38)            # the handset lit, ringing
    for k in range(3):                                                                                   # rings of light pulse out of the booth
        pulse = root.child(f'{name}Ring{k}', at=(0, 1.4, .2), scale=TINY)
        shape = pulse.shape(p.code)
        for step in range(16):
            a0, a1 = radians(step * 22.5), radians(step * 22.5 + 22.5)
            shape.tube((cos(a0) * .5, 0, sin(a0) * .5), (cos(a1) * .5, 0, sin(a1) * .5), .02, sides=3)
        pulse.tween(signal, [('W', .25 + k * .38)] + [('S', TINY, FULL, .02), ('S', FULL, (4, 1, 4), 1.1), ('S', (4, 1, 4), TINY, .02)] * 2)
    world.stage(root, signal, start, 0, z, wake=6.0, until=ring + 4)


def blackout(world, at, end, start=None):
    """Black closes round the eye on `at` and stays to the end: a box faced both ways round the player, riding with
    the player (saga_stage.blackout)."""
    p = world.p
    name = 'MatrixBlackout'
    start = at - 1.0 if start is None else start
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    last = end - .05 - start                     # back at rest a breath before the level ends (replay-safe)
    fly(ride, name + 'Rides', [(0, 0, 0), (0, 0, SPEED * last)], [last])
    box = ride.child(name + 'Box', at=(0, 1.6, 0), scale=TINY)
    w, lo, hi, z0, z1 = .45, -1.7, 1.2, -.45, .45
    dark = box.shape(p.black)
    for corners in (((-w, lo, z0), (w, lo, z0), (w, lo, z1), (-w, lo, z1)), ((-w, hi, z0), (w, hi, z0), (w, hi, z1), (-w, hi, z1)),
                    ((-w, lo, z0), (-w, hi, z0), (-w, hi, z1), (-w, lo, z1)), ((w, lo, z0), (w, hi, z0), (w, hi, z1), (w, lo, z1)),
                    ((-w, lo, z0), (w, lo, z0), (w, hi, z0), (-w, hi, z0)), ((-w, lo, z1), (w, lo, z1), (w, hi, z1), (-w, hi, z1))):
        dark.plate(corners, .03)
    box.tween(name + 'Rides', [('W', at - start), ('S', TINY, FULL, .25), ('W', max(.05, last - (at - start) - .25)), ('S', FULL, TINY, .01)])
    world.stage(root, name + 'Rides', start, 0, start * SPEED, wake=1.0, until=end + 1)
