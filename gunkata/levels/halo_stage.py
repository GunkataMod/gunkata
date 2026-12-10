"""The set pieces of Ring Assault: everything that moves, each fired by a level event.

Every function here adds one or more animated props to a `World` (halo_places): its model, where it is placed, when
its culling range wakes and the event that starts it. A moving part waits far under the ground and jumps to its
start in the first step of its tween (docs/charting.md: a prop is on stage from the moment its range wakes). Each
placed copy has its own model key and event, because one firing reaches one listener.

Times are seconds, places metres; the player is at z = 3 t. A vehicle is modelled nose toward +z.
"""
from math import asin, atan2, cos, degrees, radians, sin, sqrt

from ..modelkit import Node, euler
from ..obstacle_shells import UNDERSIDE
from . import halo_raiders as C, halo_places as L, halo_relics as R, halo_allies as U
from .halo_cues import legs
from .halo_palette import AWAY, FULL, SPEED, TINY

WALKER_SIDE = 18.5                  # the walker's middle, right of the lane, while it keeps pace
WALKER_AHEAD = 10.0
CARRIER_Y = 6.2                     # a carrier's belly while its passengers drop
BEAM_LEAD = 2.3                     # a beam is on this long before the obstacle inside it reaches the player


# ---------------------------------------------------------------- helpers
def fly(node, signal, points, times, wait=0.0, stay=False, back=None):
    """Move a node that rests at AWAY along `points`, one leg per entry of `times`; it returns to AWAY unless `stay`.
    `wait` delays the start (World.art turns it into an event of its own: halo_cues). `back` is accepted and ignored:
    the delayed put-back it once made was a wait inside a script, which a restart breaks (docs/worlds.md, "Set pieces
    must survive a restart"); a part that stays where it landed is left there."""
    steps = [('W', wait)] if wait > 0 else []
    steps.append(('T', AWAY, points[0], .01))
    steps += [('T', a, b, max(.01, s)) for a, b, s in zip(points, points[1:], times)]
    if not stay:
        steps.append(('T', points[-1], AWAY, .01))
    node.tween(signal, steps)
    return node


def _length(script):
    """How long a tween script runs, in seconds (each step at least 0.01 s, as Node.tween writes it)."""
    return sum(step[1] if step[0] == 'W' else max(step[-1], .01) for step in script)


def _past(z, margin=5.0):
    """The moment the player is `margin` metres past the absolute `z`: a part put back at rest then is behind them."""
    return (z + margin) / SPEED


def _back(script, fired, z, margin=5.0):
    """Node.tween's `restore` for a part at absolute `z` whose `script` is fired at `fired` s: wait until the player
    is `margin` metres past it, so it jumps back to rest out of view (docs/worlds.md, "Set pieces must survive a
    replay"). Stage the prop with `until` past `_past(z, margin)` so it is still awake then."""
    return max(.5, _past(z, margin) - fired - _length(script))


def aim(dx, dy, dz):
    """A rotation that turns +z along (dx, dy, dz)."""
    length = sqrt(dx * dx + dy * dy + dz * dz)
    return euler(x=-degrees(asin(dy / length)), y=degrees(atan2(dx, dz)))


def ray(parent, name, p, start, end, radius=.14, hot=True):
    """A beam of light from `start` to `end` as a node that rests switched off (thin to nothing). -> (node, off, on)"""
    dx, dy, dz = (b - a for a, b in zip(start, end))
    length = sqrt(dx * dx + dy * dy + dz * dz)
    off = (.001, .001, 1)
    node = parent.child(name, at=start, rot=aim(dx, dy, dz), scale=off)
    node.shape(p.glow).tube((0, 0, 0), (0, 0, length), radius, sides=6)
    if hot:
        node.shape(p.hot).tube((0, 0, 0), (0, 0, length), radius * 1.9, radius * 1.5, sides=6)
    return node, off, FULL


def burst(parent, name, signal, p, at, wait, size=2.2, dirt=None, debris=0, glow=True, tongues=3):
    """An explosion at `at`, `wait` seconds after the signal: a ball of fire with tongues thrown out of it, a bright
    core and (with `dirt`) a crown of thrown earth or snow in that material, all one part that swells and collapses;
    optionally `debris` chunks thrown clear."""
    ball = parent.child(name + 'Fire', at=at, scale=.001)
    ball.shape(p.hot).dome((0, 0, 0), (size, size * 1.25, size), sides=7, bands=2, sweep=180)
    if glow:
        ball.shape(p.glow).dome((0, size * .15, 0), (size * .55, size * .7, size * .55), sides=5, bands=2, sweep=180)
    for turn in range(tongues):
        angle = radians(turn * 360 / tongues + 20 + size * 40)
        ball.shape(p.hot).tube((0, size * .3, 0), (cos(angle) * size * 1.5, size * (1.0 + .35 * (turn % 2)), sin(angle) * size * 1.5), size * .45, .05, sides=4)
    if tongues:
        ball.shape(p.hot).tube((0, size * .5, 0), (0, size * 2.1, 0), size * .5, .06, sides=4)
    if dirt:
        for turn in range(4):
            angle = radians(turn * 90 + 55)
            ball.shape(dirt).tube((cos(angle) * size * .5, 0, sin(angle) * size * .5), (cos(angle) * size * 1.5, size * 1.3, sin(angle) * size * 1.5), size * .4, .05, sides=4)
    big = (1.35, 1.5, 1.35)
    ball.tween(signal, [('W', max(.01, wait)), ('S', TINY, FULL, .07), ('S', FULL, big, .26), ('S', big, TINY, .4)])
    for index in range(debris):
        chunk = parent.child(f'{name}Chunk{index}', at=AWAY)
        chunk.shape(p.steel).box((0, 0, 0), (.5 + .2 * index, .35, .7), rot=euler(x=30 * index, z=40))
        angle = radians(70 + index * 115)
        far = (at[0] + cos(angle) * (4 + index), at[1] + .2, at[2] + 2 + sin(angle) * 3)
        top = ((at[0] + far[0]) / 2, at[1] + size * 2.2 + index, (at[2] + far[2]) / 2)
        fly(chunk, signal, [at, top, far], [.3, .34], wait=wait)


def flame(parent, name, signal, p, at, size, seconds):
    """A fire that burns for `seconds`: a tongue of flame that leaps and sinks, once a beat or so."""
    fire = parent.child(name, at=at)
    fire.shape(p.hot).lathe((0, 0, 0), (0, size * 2.0, 0), ((0, size * .5), (.3, size * .6), (.75, size * .3), (1, .04)), sides=6)
    fire.shape(p.glow).lathe((0, 0, 0), (0, size * 1.1, 0), ((0, size * .28), (.5, size * .3), (1, .03)), sides=5)
    low, high = (1, .72, 1), (.9, 1.2, .9)
    fire.tween(signal, [('S', FULL, high, .21), ('S', high, low, .26), ('S', low, FULL, .22)] * max(1, int(seconds / .69)))
    return legs(fire, .69)              # one leap a leg, each its own event (halo_cues): a restart leaves no fire leaping


# The ring in the sky is in halo_finale.


# ---------------------------------------------------------------- 1. the crash site
def cruiser_pass(world, at, crash):
    """The cruiser comes over low from behind, burning, its bow level with the player at `at`, and goes on down the
    coast; at `crash` there is a flash beyond the cliffs ahead."""
    p = world.p
    start, seconds = at - 2.6, 19.0
    root = Node('RingCruiser')
    ship = root.child('RingCruiserFly', at=AWAY)
    U.cruiser(ship, p)
    for index, (x, y, z, size) in enumerate(((2.5, 3.5, -8, 2.4), (-3.5, -1, 6, 1.8), (1, 4.2, -17, 2.8))):
        ship.shape(p.hot).tube((x, y, z), (x - .5, y + size * 2.6, z - size * 3.2), size * .6, .1, sides=6)       # fires streaming back
        ship.shape(p.glow).tube((x, y, z), (x - .3, y + size * 1.3, z - size * 1.6), size * .32, .05, sides=5)
    a = (-15.5, 15.0, 2.6 * SPEED - 23.0 - 2.6 * (SPEED + 6.3))
    b = (-23.0, 12.5, a[2] + (SPEED + 6.3) * seconds)
    legs(fly(ship, 'RingCruiserPasses', [a, b], [seconds]))      # under a second a leg, each its own event (halo_cues)
    world.stage(root, 'RingCruiserPasses', start, 0, start * SPEED, wake=1.5, until=start + seconds + 1)
    glare = Node('RingCruiserCrash')
    for index, (x, size, wait) in enumerate(((-17.0, 6.0, 0.0), (-11.0, 3.4, .35))):
        ball = glare.child(f'RingCruiserCrashBall{index}', at=(x, 2.0, 21.0 + index * 3), scale=.001)
        ball.shape(p.glow).dome((0, 0, 0), (size, size * .9, size), sides=10, bands=3, sweep=180)
        ball.shape(p.hot).dome((0, 0, 0), (size * 1.5, size * .5, size * 1.5), sides=10, bands=2, sweep=180)
        ball.tween('RingCruiserCrashes', [('W', max(.01, wait)), ('S', TINY, FULL, .1), ('S', FULL, (1.5, 1.7, 1.5), 1.1), ('S', (1.5, 1.7, 1.5), TINY, 1.6)])
    world.stage(glare, 'RingCruiserCrashes', crash, 0, crash * SPEED, wake=2.0)


def lifeboat_fall(world, index, at, side):
    """A lifeboat comes down beside the lane, twelve metres ahead of the player on the second `at`, and stays there
    burning."""
    p = world.p
    name = f'RingLifeboatFall{index}'
    root = Node(name)
    fall = root.child(name + 'Drop', at=AWAY)
    turn = fall.child(name + 'Turn', rot=euler(y=0 if side < 0 else 180))
    U.lifeboat(turn, p)
    fall.shape(p.hot).tube((0, 2.0, 0), (side * 5.0, 15.0, 7.0), 1.3, .1, sides=6)                  # its trail, back up the way it came
    fall.shape(p.glow).tube((0, 2.0, 0), (side * 3.0, 9.0, 4.2), .7, .06, sides=5)
    land = (side * 9.2, 0, 0)
    z = at * SPEED + 12.0
    gone = _past(z, 8.0)                    # the wreck lies along the lane: wait until the player is well past its tail
    fly(fall, name + 'Falls', [(side * 20, 38, 19), land], [.62], stay=True, back=gone - (at - .62))
    burst(root, name + 'Hit', name + 'Falls', p, (side * 8.4, .2, -.6), .62, size=2.6, dirt=p.bone, debris=1)
    world.stage(root, name + 'Falls', at - .62, 0, z, wake=2.0, until=max(at + 9, gone + 1.0))


def campfire(world, name, at, x, z, size=1.0, seconds=14.0):
    """A fire beside the lane, burning from `at`."""
    root = Node(name)
    flame(root, name + 'Flame', name + 'Lit', world.p, (0, 0, 0), size, seconds)
    world.stage(root, name + 'Lit', at, x, z, wake=1.0, until=at + seconds)


def dropship_landing(world, touch, leave, x, z):
    """The dropship comes over low from behind, sets down on the sand ahead with its tail to the player and lowers
    its ramp; three of its squad run out and on up the canyon; it lifts away at `leave`."""
    p = world.p
    root = Node('RingDropship')
    craft = root.child('RingDropshipFly', at=AWAY)
    U.dropship(craft, p)
    ramp = craft.child('RingDropshipRamp', at=U.RAMP_HINGE, rot=euler(x=80))
    U.dropship_ramp(ramp, p)
    start = touch - 4.4
    points = [(x + 16, 15, -58), (x + 7, 10.5, -30), (x + 1, 5.0, -8), (x, .0, 0)]
    steps = [('T', AWAY, points[0], .01)] + [('T', a, b, s) for a, b, s in zip(points, points[1:], (1.5, 1.6, 1.28))]
    up = (x - 5, 13, 22)
    steps += [('W', leave - touch), ('T', points[-1], (x, 4.0, 3), 1.0), ('T', (x, 4.0, 3), up, 1.6), ('T', up, (x - 30, 30, 70), 1.8),
              ('T', (x - 30, 30, 70), AWAY, .01)]
    craft.tween('RingDropshipLands', steps)
    ramp.tween('RingDropshipLands', [('W', 4.2), ('R', (80, 0, 0), (-24, 0, 0), .7), ('W', leave - touch - .9), ('R', (-24, 0, 0), (80, 0, 0), .8)])
    dust = root.child('RingDropshipDust', at=(x, .1, 0), scale=.001)
    dust.shape(p.bone).lathe((0, 0, 0), (0, .9, 0), ((0, 5.2), (1, 3.2)), sides=10)
    dust.tween('RingDropshipLands', [('W', 3.6), ('S', TINY, (1, .6, 1), .5), ('S', (1, .6, 1), (1.4, .25, 1.4), .9), ('S', (1.4, .25, 1.4), TINY, .3)])
    world.stage(root, 'RingDropshipLands', start, 0, z, wake=2.0, until=leave + 6)
    for index in range(3):
        name = f'RingSquad{index}'
        man = Node(name)
        run = man.child(name + 'Run', at=AWAY)
        bob = run.child(name + 'Bob')
        U.marine(bob, p, 'run')
        lane = (-6.3, -7.0, -7.7)[index]
        out = touch + 1.3 + .35 * index
        speed = 4.4 - .15 * index
        a, b = (x + .4 - index * .4, .35, -6.2), (lane, 0, -3.0 + index)
        c = (lane, 0, b[2] + speed * 11.0)
        d = (lane - 4.5, 0, c[2] + 5.0)
        fly(run, name + 'Runs', [a, b, c, d], [.8, 11.0, 1.3])
        bob.tween(name + 'Runs', [('T', (0, 0, 0), (0, .09, 0), .16), ('T', (0, .09, 0), (0, 0, 0), .16)] * 40)
        world.stage(man, name + 'Runs', out, 0, z, wake=2.0, until=out + 14)


# ---------------------------------------------------------------- 2. the landing zone
def carrier_drop(world, number, passengers, x=None, z=None, first=None, last=None, hold_until=None):
    """A carrier comes down to hover, opens its bays and lets its passengers drop; then it climbs away ahead.

    `passengers` are (seconds each appears, x, z). It hovers over their middle unless `x`, `z` say where.
    `hold_until` (seconds) overrides the rule that it leaves before the player is under it.
    """
    p = world.p
    name = f'RingCarrier{number}'
    first = min(a for a, _, _ in passengers) if first is None else first
    last = max(a for a, _, _ in passengers) if last is None else last
    x = 0.0 if x is None else x
    z = sum(c for _, _, c in passengers) / len(passengers) if z is None else z
    side = -1 if number % 2 else 1
    root = Node(name)
    craft = root.child(name + 'Fly', at=AWAY)
    C.carrier(craft, p)
    arrive = first - 1.0
    # It leaves when its last passenger is down, and in any case before the player is under it.
    leave = max(last + .9, arrive + 1.6)
    leave = min(leave + 1.2, (z - 7.0) / SPEED) if (z - 7.0) / SPEED > leave else leave
    if hold_until is not None:      # Ringfall (C5): it holds over the lane while the player runs under it
        leave = hold_until
    hover = (x, CARRIER_Y, 0)
    points = [(x + side * 22, 24, 20), (x + side * 5, 9.5, 5), hover]
    steps = [('T', AWAY, points[0], .01), ('T', points[0], points[1], 1.0), ('T', points[1], hover, .8), ('W', max(.05, leave - arrive)),
             ('T', hover, (x - side * 9, 9.5, 8), .9), ('T', (x - side * 9, 9.5, 8), (x - side * 30, 24, 40), 1.4), ('T', (x - side * 30, 24, 40), AWAY, .01)]
    craft.tween(name + 'Comes', steps)
    for door_side in (-1, 1):
        door = craft.child(f'{name}Door{"L" if door_side < 0 else "R"}', at=C.CARRIER_DOOR_HINGE[door_side])
        C.carrier_door(door, p, door_side)
        open_to = (0, 0, -door_side * 105)
        door.tween(name + 'Comes', [('W', 1.5), ('R', (0, 0, 0), open_to, .35), ('W', max(.05, leave - arrive - .5)), ('R', open_to, (0, 0, 0), .4)])
    world.stage(root, name + 'Comes', arrive - 1.8, 0, z, wake=2.5, until=leave + 4)


def barricade(world, index, appears, x, z):
    """An energy barricade that switches on beside whoever steps out from behind it."""
    p = world.p
    name = f'RingBarricade{index}'
    side = 1 if x > 0 else -1
    root = Node(name)
    C.energy_shield(root.child(name + 'Base', rot=euler(y=180 + side * 20)), p)
    flash = root.child(name + 'Flash', at=(0, 1.0, .3), scale=.001)
    flash.shape(p.glow).dome((0, 0, 0), (1.5, 1.4, .5), sides=8, bands=3, sweep=180)
    flash.tween(name + 'Lights', [('S', TINY, FULL, .08), ('S', FULL, (1.3, 1.3, 1.3), .2), ('S', (1.3, 1.3, 1.3), TINY, .25)])
    world.stage(root, name + 'Lights', appears - .3, x + side * 1.7, z + .7, wake=3.0)


def turret_nest(world, index, z, side, shots):
    """A plasma turret dug in beside the lane, firing over it at the far side: one bolt and one recoil per shot."""
    p = world.p
    name = f'RingTurret{index}'
    root = Node(name)
    C.turret_base(root, p)
    for dx, dz in ((-1.9, -1.4), (1.9, -1.2), (0, -2.3)):
        C.supply_case(root.child(f'{name}Case{int(dx * 10)}', at=(dx, 0, dz), rot=euler(y=dx * 30)), p, 0)
    yaw = -side * 62
    gun = root.child(name + 'Gun', at=C.TURRET_PIVOT, rot=euler(y=yaw))
    C.turret_gun(gun, p)
    cue = shots[0] - .1
    kicks, clock = [], 0.0
    for at in shots:
        wait = at - cue - clock
        kicks += [('W', max(.02, wait)), ('R', (0, yaw, 0), (-9, yaw, 0), .06), ('R', (-9, yaw, 0), (0, yaw, 0), .3)]
        clock = at - cue + .36
    gun.tween(name + 'Fires', kicks)
    for number, at in enumerate(shots):
        bolt = root.child(f'{name}Bolt{number}', at=AWAY)
        bolt.shape(p.glow).tube((0, 0, -.9), (0, 0, .9), .16, .1, sides=5, rot=aim(-side * 18, 4.5, 9))
        a = (-side * 1.6, 2.2, .9)
        b = (-side * 19.6, 6.7, 9.9)
        fly(bolt, name + 'Fires', [a, b], [.42], wait=at - cue)
    world.stage(root, name + 'Fires', cue, side * 9.3, z, wake=6.0, yaw=0, until=shots[-1] + 3)


def tank_salvo(world, index, z, side, lands):
    """A hover tank in a bay of the canyon wall lobs mortar shells over the lane; each lands on its second in `lands`,
    beside the lane eleven metres ahead of the player, on the far side from the tank."""
    p = world.p
    name = f'RingTank{index}'
    tank_x = side * 12.6
    yaw = -90 * side
    root = Node(name)
    hull = root.child(name + 'Hull', at=(tank_x, 0, 0), rot=euler(y=yaw))
    C.hover_tank(hull, p)
    hull.tween(name + 'Fires', [('T', (tank_x, 0, 0), (tank_x, .25, 0), .9), ('T', (tank_x, .25, 0), (tank_x, 0, 0), .9)] * 8)
    mouth = (tank_x - side * C.MORTAR_MOUTH[2], C.MORTAR_MOUTH[1], 0)
    cue = lands[0] - 1.2
    for number, at in enumerate(lands):
        target = (-side * (7.3 + .5 * (number % 2)), .3, at * SPEED + 11.0 - z)
        top = ((mouth[0] + target[0]) / 2, 12.5, (mouth[2] + target[2]) / 2)
        ball = root.child(f'{name}Shell{number}', at=AWAY)
        ball.shape(p.glow).dome((0, 0, 0), (.8, .8, .8), sides=6, bands=2, sweep=180)
        ball.shape(p.hot).tube((0, 0, 0), (side * 1.4, .9, -.6), .7, .05, sides=4)             # its tail
        fly(ball, name + 'Fires', [mouth, top, target], [.55, .5], wait=at - cue - 1.05)
        burst(root, f'{name}Hit{number}', name + 'Fires', p, target, at - cue, size=2.0, tongues=2)
    world.stage(root, name + 'Fires', cue, 0, z, wake=7.0, until=lands[-1] + 4)


def scout_car(node, p, gun_yaw=0.0):
    U.scout_car(node, p)
    gun = node.child(node.name + 'Gun', at=U.GUN_MOUNT, rot=euler(y=gun_yaw))
    U.scout_gun(gun, p)
    return gun


def car_pass(world, name, at, side, lane=7.3, speed=10.5, behind=22.0, seconds=6.2, snow=False, crowd=(), hits=()):
    """The scout car overtakes on one side, bouncing, its gunner firing ahead; level with the player at `at`.

    With `crowd` (halo_crowd.crowd_spots: invaders massed beside its path ahead) the gunner swings the gun across
    them in bursts on `hits` (the drums), tracer streaming from the muzzle, and each falls as its burst reaches it;
    whoever the car reaches first is run over. A few of them fire back before they fall."""
    p = world.p
    root = Node(name)
    lead = behind / (speed - SPEED)
    start = -behind * speed / (speed - SPEED)
    cue = at - lead
    away = (side * 90, -40, start)
    run = root.child(name + 'Run', at=away)
    hop = run.child(name + 'Hop')
    gun = scout_car(hop, p, gun_yaw=-side * 12)
    xs = [lane + 2.2, lane, lane + .5, lane - .2, lane + .4, lane + 1.5]
    legs = len(xs) - 1
    steps = [('T', away, (side * xs[0], 0, start), .01)]
    for index in range(legs):
        a = (side * xs[index], 0, start + speed * seconds * index / legs)
        b = (side * xs[index + 1], 0, start + speed * seconds * (index + 1) / legs)
        steps.append(('T', a, b, seconds / legs))
    steps.append(('T', steps[-1][2], away, .01))
    run.tween(name + 'Goes', steps)
    hop.tween(name + 'Goes', [('R', (0, 0, 0), (-5, side * 4, 0), .5), ('R', (-5, side * 4, 0), (3, -side * 5, 0), .6)] * int(seconds / 1.1))
    spray = hop.child(name + 'Spray', at=(0, .1, -3.2))
    spray.shape(p.white if snow else p.bone).lathe((0, 0, 0), (0, 1.3, -1.6), ((0, .9), (1, .2)), sides=6)
    if not crowd:
        for index in range(6):                                                    # tracer from its gun, ahead and up the canyon
            shot = hop.child(f'{name}Tracer{index}', at=AWAY)
            shot.shape(p.amber).tube((0, 0, -1.3), (0, 0, 1.3), .06, sides=4)
            a, b = (-side * .2, 2.6, .5), (-side * 3.5, 3.6, 26.0)
            fly(shot, name + 'Goes', [a, b], [.2], wait=1.6 + index * .52)
        world.stage(root, name + 'Goes', cue, 0, at * SPEED, wake=1.5, until=at + seconds)
        return

    from . import halo_crowd as K
    base = at * SPEED

    def car(seconds_now):
        """(x, z) of the car's middle, in the prop's frame, at an absolute second."""
        tau = min(max(seconds_now - cue, 0.0), seconds - 1e-6)
        f = tau / (seconds / legs)
        i = min(int(f), legs - 1)
        u = f - i
        return side * (xs[i] + (xs[i + 1] - xs[i]) * u), start + speed * tau

    front = lambda z: cue + (z - base - 2.7 - start) / speed
    plan = K.schedule(crowd, hits, front)
    mount = U.GUN_MOUNT
    # The gun: it turns onto each figure as its round leaves, and back when the last is down.
    rounds = sorted((leaves, index) for index, (_, how, out) in enumerate(plan) for leaves in out)
    turns, clock, yaw0 = [], 0.0, -side * 12
    yaw = yaw0
    for leaves, index in rounds:
        cx, cz = car(leaves)
        x, z = crowd[index][0], crowd[index][1] - base
        to = degrees(atan2(x - cx, z - (cz + mount[2])))
        turns.append(('R', (0, yaw, 0), (0, to, 0), max(.02, leaves - cue - clock)))
        clock, yaw = max(clock + .02, leaves - cue), to
    turns.append(('R', (0, yaw, 0), (0, yaw0, 0), .5))
    gun.tween(name + 'Goes', turns)
    # Its muzzle flash: one fast flicker a round.
    flash = gun.child(name + 'Muzzle', at=(0, 1.45, 2.15), scale=.001)
    flash.shape(p.amber).dome((0, 0, 0), (.22, .22, .45), sides=5, bands=2, sweep=180)
    for turn in (0, 60, 120):
        flash.shape(p.hot).plate([(0, 0, 0), (.32 * cos(radians(turn)), .32 * sin(radians(turn)), .5), (0, 0, 1.0),
                                  (-.32 * cos(radians(turn)), -.32 * sin(radians(turn)), .5)], .01)
    blinks, clock = [], 0.0
    for leaves, _ in rounds:
        wait = leaves - cue - clock
        if wait < 0:
            continue
        blinks += [('W', max(.01, wait)), ('S', TINY, FULL, .025), ('S', FULL, TINY, .045)]
        clock = leaves - cue + .07 + (.01 if wait < .01 else 0)
    flash.tween(name + 'Goes', blinks)
    # The tracer: a round from the muzzle to its figure, flying a ninth of a second.
    for number, (leaves, index) in enumerate(rounds):
        cx, cz = car(leaves)
        x, z = crowd[index][0], crowd[index][1] - base
        to = atan2(x - cx, z - (cz + mount[2]))
        muzzle = (cx + 2.1 * sin(to), 2.78, cz + mount[2] + 2.1 * cos(to))
        target = (x + .12 * ((number % 3) - 1), .75 + .2 * (number % 2), z)
        bolt = root.child(f'{name}Round{number}', at=AWAY)
        bolt.shape(p.amber).tube((0, 0, -1.0), (0, 0, 1.0), .07, sides=4, rot=aim(*(b - a for a, b in zip(muzzle, target))))
        fly(bolt, name + 'Goes', [muzzle, target], [.11], wait=leaves - cue)
    # The crowd. Each stands from the moment the prop wakes; it falls back, or is thrown up and apart, and is gone;
    # once the player is past where it stood, it is stood up again unseen, so a replay starts with the crowd there.
    last = at + seconds
    for index, ((x, z, kind, pose), (dies, how, _)) in enumerate(zip(crowd, plan)):
        here = (x, 0, z - base)
        body = root.child(f'{name}Foe{index}', at=here)
        tip = body.child(f'{name}Foe{index}Tip')
        face = 180 + side * (18 + 9 * (index % 3))                          # toward the road and the car coming up it
        turn = tip.child(f'{name}Foe{index}Turn', rot=euler(y=face))
        tank = turn.child(f'{name}Foe{index}Tank') if kind == 'grunt' else None
        K.figure(turn, p, kind, pose, tank=tank)
        wait = max(.01, dies - cue)
        if how == 'shot':
            knocked = (x + side * .35, .3, z - base + .8)
            down = (x + side * .6, 0, z - base + 1.4)
            fall = [('W', wait), ('T', here, knocked, .13), ('T', knocked, down, .15), ('S', FULL, TINY, .14)]
            topple = [('W', wait), ('R', (0, 0, 0), (82, 0, -side * 14), .28)]
        else:
            thrown = (x + side * 1.6, 2.3, z - base + 3.0)
            down = (x + side * 2.8, .4, z - base + 5.2)
            fall = [('W', wait), ('T', here, thrown, .2), ('T', thrown, down, .18), ('S', FULL, TINY, .08)]
            topple = [('W', wait), ('R', (0, 0, 0), (150, 0, -side * 70), .4)]
        far = z + (5.2 if how != 'shot' else 1.4)                           # the furthest it comes to lie
        body.tween(name + 'Goes', fall)        # gone for good (no put-back: a restart breaks waits inside a script)
        tip.tween(name + 'Goes', topple)
        last = max(last, _past(far) + .5)
        if tank is not None:
            fling = [('W', wait), ('T', (0, 0, 0), (side * .4, 1.5, -.9), .2), ('T', (side * .4, 1.5, -.9), (side * .9, .9, -1.8), .15)]
            tank.tween(name + 'Goes', fling)
        hit = root.child(f'{name}Foe{index}Hit', at=(x, 1.0, z - base - .2), scale=.001)
        hit.shape(p.hot).dome((0, 0, 0), (.5, .5, .5), sides=5, bands=2, sweep=180)
        hit.tween(name + 'Goes', [('W', wait), ('S', TINY, FULL, .05), ('S', FULL, TINY, .14)])
    # Three of them fire back at the car before they fall: plasma, on their side of the road.
    shooters = [index for index, (_, _, _, pose) in enumerate(crowd) if pose == 'aim' and plan[index][1] == 'shot'][-3:]
    for number, index in enumerate(shooters):
        x, z = crowd[index][0], crowd[index][1] - base
        leaves = min(plan[index][0] - .35, hits[0] - .3 + .32 * number)
        cx, cz = car(leaves + .25)
        a, b = (x - side * .2, 1.15, z - .4), (cx, 1.6, cz + 1.0)
        bolt = root.child(f'{name}Plasma{number}', at=AWAY)
        bolt.shape(p.glow).dome((0, 0, 0), (.16, .16, .16), sides=5, bands=2, sweep=180)
        bolt.shape(p.hot).tube((0, 0, 0), (0, 0, -.6), .12, .02, sides=4, rot=aim(*(u - v for u, v in zip(b, a))))
        fly(bolt, name + 'Goes', [a, b], [.25], wait=leaves - cue)
    world.stage(root, name + 'Goes', cue, 0, base, wake=4.0, until=last)


def car_jump(world, name, cue, side=-1):
    """The car comes off the bank on one side, flies across the lane in front of the player and lands going away.
    It takes off 0.25 s after the cue and is over the lane at 0.75 s, well above head height."""
    p = world.p
    root = Node(name)
    away = (side * 90, -40, -30)
    points = [(side * 15, .2, -4.6), (side * 9.0, 1.0, -2.4), (side * 3.0, 4.6, -.4), (-side * 3.5, 4.8, 2.2), (-side * 10.5, .1, 5.2), (-side * 24, 0, 13.0)]
    times = [.25, .28, .26, .34, .9]
    car = root.child(name + 'Fly', at=away)
    yaw = -side * 68
    turn = car.child(name + 'Turn', rot=euler(0, yaw, 0))
    scout_car(turn, p, gun_yaw=side * 60)
    car.tween(name + 'Jumps', [('T', away, points[0], .01)] + [('T', a, b, s) for a, b, s in zip(points, points[1:], times)] + [('T', points[-1], away, .01)])
    turn.tween(name + 'Jumps', [('W', .01), ('R', (0, yaw, 0), (-16, yaw, 0), .25), ('R', (-16, yaw, 0), (-6, yaw, side * 8), .54),
                                ('R', (-6, yaw, side * 8), (10, yaw + side * 6, 0), .34), ('R', (10, yaw + side * 6, 0), (0, yaw + side * 18, 0), .3)])
    dirt = root.child(name + 'Dirt', at=(-side * 10.5, .2, 5.2), scale=.001)
    dirt.shape(p.bone).dome((0, 0, 0), (2.4, 1.8, 2.4), sides=7, bands=3, sweep=90)
    dirt.tween(name + 'Jumps', [('W', 1.38), ('S', TINY, FULL, .1), ('S', FULL, (1.5, .3, 1.5), .4), ('S', (1.5, .3, 1.5), TINY, .2)])
    world.stage(root, name + 'Jumps', cue, 0, (cue + .75) * SPEED + 12.0, wake=3.0)


# ---------------------------------------------------------------- 3 and 4. the vault and the shaft
def guide(world, start, end, z0, z1):
    """A monitor that waits inside the gate and drifts down the corridor ahead of the player, then away over the shaft."""
    p = world.p
    root = Node('RingGuide')
    drift = root.child('RingGuideDrift', at=AWAY)
    bob = drift.child('RingGuideBob', rot=euler(y=180))
    R.monitor(bob, p)
    bob.shape(p.blue).tube((0, 0, .5), (0, 0, 1.0), .2, .02, sides=5)
    seconds = end - start
    a, b = (1.7, 2.3, 7.0), (1.5, 2.6, z1 - z0 + 8.0)
    fly(drift, 'RingGuideLeads', [a, b, (9.0, 9.0, b[2] + 22)], [seconds, 1.6])
    bob.tween('RingGuideLeads', [('T', (0, 0, 0), (0, .3, 0), .7), ('T', (0, .3, 0), (0, 0, 0), .7)] * int(seconds / 1.4 + 1))
    world.stage(root, 'RingGuideLeads', start, 0, z0, wake=6.0, until=end + 4)


def glyph_pulse(world, name, at, half, top, lean):
    """A hoop of light that races down a corridor along its walls and roof, from behind the player to far ahead."""
    p = world.p
    root = Node(name)
    hoop = root.child(name + 'Hoop', at=AWAY)
    for side in (-1, 1):
        hoop.shape(p.glow).box((0, 0, 0), (.08, top - 1.0, .5), rot=euler(z=side * degrees(atan2(lean, top))), at=(side * (half - lean / 2 - .12), top / 2 + .3, 0))
        hoop.shape(p.glow).box((side * (half - .6), .06, 0), (.5, .06, 1.6))
    hoop.shape(p.glow).box((0, top - .1, 0), ((half - lean) * 2 - .4, .08, .5))
    fly(hoop, name + 'Runs', [(0, 0, -8.0), (0, 0, 46.0)], [1.2])
    world.stage(root, name + 'Runs', at, 0, at * SPEED, wake=2.0)


def bridge_lights(world, where, at):
    """The bridge of light: the spans nearest the ledge run out across the shaft in turn from `at`; the rest are
    already there in the dark beyond."""
    p = world.p
    still = world.model('RingBridgeSpan', L._bridge)
    for index, (z, lit) in enumerate(L.bridge_spans(where)):
        if not lit:
            world.put(still, 0, z)
            continue
        name = f'RingBridge{index}'
        root = Node(name)
        deck = root.child(name + 'Deck', scale=(1, 1, .001))
        L._bridge(deck, p)
        script = ([('W', .2 * index)] if index else []) + [('S', (1, 1, .001), (1, 1, 1), .2)]
        deck.tween(name + 'Lights', script)     # lit for good: the deck is the floor (no put-back: a restart breaks waits)
        world.stage(root, name + 'Lights', at, 0, z, wake=9.0, until=max(at + 14, _past(z + 8.0) + 1.0))


def sentinel_escort(world, name, start, end, side, shots, ahead=8.5, out=6.4, high=5.4, edge=None):
    """A sentinel that keeps pace beside the bridge and fires its beam down at the bridge's edge on each of `shots`
    (or at `edge` metres out: GUNKATA_HALO_ENTRANCES gen2 aims it at the galleries' outer kerb)."""
    p = world.p
    root = Node(name)
    seconds = end - start
    hover = root.child(name + 'Hover', at=AWAY)
    turn = hover.child(name + 'Turn', rot=euler(y=-side * 115, x=12))
    R.sentinel(turn, p)
    a = (side * (out + 9), high + 8, ahead + 10)
    b = (side * out, high, ahead)
    c = (side * out, high + .5, ahead + SPEED * seconds)
    fly(hover, name + 'Hunts', [a, b, c, (side * (out + 12), high + 12, c[2] + 14)], [.8, seconds - .8, 1.0])
    # Its beam: from the machine down to the edge of the bridge, a spark where it lands.
    target = (-side * (out - (L.BRIDGE_HALF + .2 if edge is None else edge)), -high, -1.5)
    beam, off, on = ray(hover, name + 'Beam', p, (0, -.4, 0), target, radius=.09, hot=False)
    spark = hover.child(name + 'Spark', at=target, scale=.001)
    spark.shape(p.pale).dome((0, 0, 0), (.6, .8, .6), sides=6, bands=2, sweep=180)
    steps, sparks, clock = [], [], 0.0
    for at in shots:
        wait = at - start - clock
        steps += [('W', max(.02, wait)), ('S', off, on, .05), ('W', .2), ('S', on, off, .08)]
        sparks += [('W', max(.02, wait)), ('S', TINY, FULL, .05), ('W', .2), ('S', FULL, TINY, .08)]
        clock = at - start + .33
    beam.tween(name + 'Hunts', steps)
    spark.tween(name + 'Hunts', sparks)
    world.stage(root, name + 'Hunts', start, 0, start * SPEED, wake=2.0, until=end + 3)


def sentinel_patrol(world, name, at, side, high=6.0, out=9.0, seconds=9.0):
    """A sentinel drifting through the shaft the other way: it comes out of the dark ahead and passes beside."""
    p = world.p
    root = Node(name)
    hover = root.child(name + 'Hover', at=AWAY)
    turn = hover.child(name + 'Turn', rot=euler(y=180))
    sentinel_lite(turn, p)
    a, b = (side * out, high, 44.0), (side * (out - 2.5), high - 2.0, 44.0 - 1.6 * seconds + SPEED * 0)
    fly(hover, name + 'Drifts', [a, b], [seconds])
    turn.tween(name + 'Drifts', [('T', (0, 0, 0), (0, .35, 0), .9), ('T', (0, .35, 0), (0, 0, 0), .9)] * int(seconds / 1.8 + 1))
    world.stage(root, name + 'Drifts', at, 0, at * SPEED, wake=2.0, until=at + seconds)


def shaft_wake(world, name, at, wait=0.0):
    """On the drop the shaft wakes: a ring of light climbs its walls from far below, past the bridge and up."""
    p = world.p
    root = Node(name)
    hoop = root.child(name + 'Hoop', at=AWAY)
    for side in (-1, 1):
        hoop.shape(p.glow).box((side * (L.SHAFT_HALF - .9), 0, 0), (.12, .5, 30.0))
        hoop.shape(p.pale).box((side * (L.SHAFT_HALF - .8), 0, 0), (.1, 1.6, 4.0))
    fly(hoop, name + 'Climbs', [(0, -26, 12), (0, 22, 16)], [1.5], wait=wait)
    world.stage(root, name + 'Climbs', at, 0, at * SPEED, wake=3.0)


def pillar_flare(world, at, x, z):
    """The pillar of light swells on the drop."""
    p = world.p
    root = Node('RingPillarFlare')
    glare = root.child('RingPillarFlareGlow', scale=(.001, 1, .001))
    glare.shape(p.pale).tube((0, -40, 0), (0, 40, 0), 2.3, sides=10)
    wide = (1.5, 1, 1.5)
    glare.tween('RingPillarFlares', [('S', (.001, 1, .001), wide, .12), ('S', wide, (1, 1, 1), .5), ('S', (1, 1, 1), (.001, 1, .001), 1.6)])
    world.stage(root, 'RingPillarFlares', at, x, z, wake=8.0)


def alcove(world, index, appears, side, z):
    """A bay in the hall's wall: its door lifts and somebody is standing in front of the light."""
    p = world.p
    name = f'RingAlcove{index}'
    root = Node(name)
    # Face on +x: the opening is 2.6 m wide and 3.4 m high, proud of the wall.
    root.shape(p.steel).profile([(-1.9, 0), (-1.3, 0), (-1.3, 3.4), (1.3, 3.4), (1.3, 0), (1.9, 0), (1.6, 4.3), (-1.6, 4.3)], -.2, .5, axis='x', bevel=.08)
    root.shape(p.pale).box((.0, 1.7, 0), (.06, 3.4, 2.6))
    root.shape(p.blue).box((.52, 3.85, 0), (.04, .12, 2.4))
    door = root.child(name + 'Door', at=(0, 0, 0))
    door.shape(p.steel).box((.3, 1.7, 0), (.14, 3.4, 2.6))
    door.shape(p.blue).box((.38, 1.7, 0), (.03, 2.6, .1))
    door.shape(p.white).box((.38, 2.6, 0), (.03, .5, 1.8), taper=(1, .5))
    lift = [('T', (0, 0, 0), (0, 3.3, 0), .3)]
    door.tween(name + 'Opens', lift)        # open for good: its figure stands in the bay (no put-back: a restart breaks waits)
    world.stage(root, name + 'Opens', appears - .45, side * (L.HALL_HALF - .55), z, wake=6.0, yaw=0 if side < 0 else 180,
                until=max(appears + 7.55, _past(z) + 1.0))


def roof_hatch(world, name, at, z, y=8.8):
    """A hatch in the hall's roof slides open over whoever drops through it."""
    p = world.p
    root = Node(name)
    root.shape(p.steel).box((0, y + .5, 0), (9.6, .5, 3.4))
    root.shape(p.pale).box((0, y + .2, 0), (8.4, .08, 2.2))
    for side in (-1, 1):
        leaf = root.child(f'{name}Leaf{side + 1}', at=(side * 2.2, y, 0))
        leaf.shape(p.steel).box((0, 0, 0), (4.4, .22, 2.6))
        leaf.shape(p.blue).box((0, -.12, 0), (3.6, .03, .1))
        slide = [('T', (side * 2.2, y, 0), (side * 6.6, y, 0), .3)]
        leaf.tween(name + 'Opens', slide)   # open for good (no put-back: a restart breaks waits)
    world.stage(root, name + 'Opens', at - .4, 0, z, wake=7.0, until=max(at + 7.6, _past(z, 6.0) + 1.0))


def hologram(world, at, swell, z, leaves):
    """The hologram of the ring over the dais: it builds from nothing as the player comes in, turns slowly, and
    flares as the player passes through it on the swell. A monitor hangs beside it."""
    p = world.p
    root = Node('RingHologram')
    grow = root.child('RingHologramGrow', at=(0, 4.4, 0), scale=.001)
    spin = grow.child('RingHologramSpin')
    R.holo_ring(spin, p, 5.2)
    grow.tween('RingHologramWakes', [('S', TINY, (1, 1, 1), 1.4)])
    spin.tween('RingHologramWakes', [('R', (0, 0, 0), (0, 0, 120), 4.0), ('R', (0, 0, 120), (0, 0, 240), 4.0), ('R', (0, 0, 240), (0, 0, 360), 4.0)] * 2)
    column = root.child('RingHologramBeam', at=(0, 0, 0), scale=(.001, 1, .001))
    column.shape(p.amber).tube((0, .1, 0), (0, 9.5, 0), .16, sides=6)
    column.tween('RingHologramFlares', [('S', (.001, 1, .001), (1, 1, 1), .1), ('W', .5), ('S', (1, 1, 1), (.001, 1, .001), .8)])
    glare = root.child('RingHologramFlare', at=(0, 4.4, 0), scale=.001)
    glare.shape(p.amber).lathe((0, 0, -.2), (0, 0, .2), ((0, 6.4), (1, 6.4)), sides=24)
    glare.tween('RingHologramFlares', [('S', TINY, (.85, .85, 1), .08), ('S', (.85, .85, 1), (1.5, 1.5, 1), .7), ('S', (1.5, 1.5, 1), TINY, .1)])
    world.stage(root, 'RingHologramWakes', at, 0, z, wake=6.0, until=leaves)
    world.events.append((round(swell - .1, 4), 'RingHologramFlares'))
    keeper = Node('RingKeeper')
    bob = keeper.child('RingKeeperBob', at=(5.6, 2.2, -3.0), rot=euler(y=-140))
    R.monitor(bob, p)
    bob.tween('RingKeeperWatches', [('T', (5.6, 2.2, -3.0), (5.6, 2.6, -3.0), .9), ('T', (5.6, 2.6, -3.0), (5.6, 2.2, -3.0), .9)] * 8)
    world.stage(keeper, 'RingKeeperWatches', at, 0, z, wake=6.0, until=leaves)


# ---------------------------------------------------------------- 6. the walker
def walker_path(chart, bars):
    """Where the walker is: [(seconds, (x, z), yaw)]. It comes in from the right on the roll, keeps pace beside the
    player through the break, strides ahead into the haze and across the lane, and stands astride it; the player
    passes under it from tail to head through the first bars of the last drop, and leaves it behind."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    z = lambda seconds, ahead: seconds * SPEED + ahead
    under = t(bars['last'])
    astride = z(under, 8.0)                          # its middle is eight metres ahead as the drop lands: the player is under its tail
    out = t(bars['out'])
    ahead, cross0, cross1 = t(121), under - 9.0, under - 6.0
    return [
        (t(bars['roll']), (34.0, z(t(bars['roll']), 21.0)), -28),
        (t(bars['hit']) - 1.4, (WALKER_SIDE, z(t(bars['hit']) - 1.4, WALKER_AHEAD + 2)), 0),
        (t(bars['return']), (WALKER_SIDE, z(t(bars['return']), WALKER_AHEAD)), 0),
        (ahead, (WALKER_SIDE, z(ahead, WALKER_AHEAD)), 0),
        (cross0, (WALKER_SIDE, astride - 5.0), 0),   # it lengthens its stride and goes on into the haze,
        (cross1, (0.0, astride - 3.0), 0),           # steps across the lane thirty metres off,
        (cross1 + 1.2, (0.0, astride), 0),           # and waits
        (under, (0.0, astride), 0),
        (out, (0.0, z(out, -8.5)), 0),               # the player comes out under its head
        (out + 14.0, (0.0, z(out, -8.5) + 6.0), 0),
    ]


def walker_at(path, seconds):
    """(x, z, yaw) of the walker's middle at `seconds`, or None while it is off stage."""
    if not path[0][0] <= seconds <= path[-1][0]:
        return None
    for (t0, (x0, z0), yaw0), (t1, (x1, z1), yaw1) in zip(path, path[1:]):
        if t0 <= seconds <= t1:
            f = (seconds - t0) / (t1 - t0)
            return x0 + (x1 - x0) * f, z0 + (z1 - z0) * f, yaw0 + (yaw1 - yaw0) * f
    return None


def walker_feet(path, seconds):
    """Where its four feet are at `seconds`: [(x, z)], from the same numbers the prop is built with. The swing of a
    stride moves a foot about a metre."""
    here = walker_at(path, seconds)
    if here is None:
        return []
    x, z, yaw = here[0], here[1], radians(here[2])
    feet = []
    for (side, fore), hip in C.WALKER_HIPS.items():
        fx, fz = hip[0] + side * C.WALKER_FOOT_OUT, hip[2] + fore * C.WALKER_FOOT_FORE
        feet.append((x + fx * cos(yaw) + fz * sin(yaw), z - fx * sin(yaw) + fz * cos(yaw)))
    return feet


def walker_armour(node, p):
    """More of the walker: a second tier of carapace along its back, armoured skirts down its flanks so the hull is
    as deep as it is broad, and a housing under its nose for the main cannon. Nothing is lower than its belly."""
    hull, plate, glow = node.shape(p.cov), node.shape(p.navy), node.shape(p.glow)
    belly = C.WALKER_BELLY_Y
    hull.hull([[(-w, y0, z), (w, y0, z), (w * .55, y1, z), (-w * .55, y1, z)]                # the upper carapace
               for z, w, y0, y1 in ((-7.0, 2.2, 10.2, 10.9), (-4.0, 3.5, 10.3, 12.2), (1.0, 3.7, 10.3, 12.6), (5.0, 2.8, 10.2, 11.8), (7.4, 1.6, 10.0, 10.8))])
    for z in (-4.0, -1.0, 2.0):
        plate.box((0, 12.5 - abs(z + 1) * .09, z), (2.6, .22, 1.6), taper=(.8, .8))
    for side in (-1, 1):
        # A skirt of three overlapping plates down each flank, canted out.
        for index, z in enumerate((-4.6, 0.0, 4.4)):
            hull.box((0, 0, 0), (.45, 3.2, 4.4), rot=euler(z=side * 12), at=(side * 4.75, belly + 1.75, z), taper=(.6, .9))
            plate.box((0, 0, 0), (.12, 2.2, 3.2), rot=euler(z=side * 12), at=(side * 5.02, belly + 1.9, z), taper=(.7, .8))
        glow.box((0, 0, 0), (.06, .16, 12.6), rot=euler(z=side * 12), at=(side * 4.78, belly + 3.25, 0))
    # The cannon's housing: a jaw under the nose, the barrel's throat lit inside it.
    hull.hull([[(-w, y0, z), (w, y0, z), (w * .7, y1, z), (-w * .7, y1, z)]
               for z, w, y0, y1 in ((5.2, 1.6, belly - .2, 8.2), (7.6, 1.9, belly - .25, 8.0), (9.6, 1.5, belly, 7.6), (10.6, .9, belly + .3, 7.2))])
    for side in (-1, 1):
        plate.box((side * 1.75, belly + .75, 8.2), (.3, 1.3, 3.4), taper=(.7, .7))
    glow.tube((0, belly + .75, 10.3), (0, belly + .7, 10.95), .62, .5, sides=7)
    node.shape(p.black).tube((0, belly + .75, 10.5), (0, belly + .7, 11.0), .4, .36, sides=6)


def walker(world, chart, path, fire=(), hatch=None, charge=None):
    """The walker. Its legs swing on their own event, a full stride every four beats, a foot coming down on each beat.
    `fire` are (seconds, seconds it lasts, (dx, dy, dz) where the beam goes from the cannon)."""
    p = world.p
    name, beat = 'RingWalker', chart.unit
    cue = path[0][0]
    last_z = max(z for _, (_, z), _ in path)
    root = Node(name)
    walk = root.child(name + 'Walk', at=AWAY)
    steps, clock, here = [], 0.0, None
    for index, (at, (x, z), _) in enumerate(path):
        spot = (x, 0, z - last_z)
        if index == 0:
            steps.append(('T', AWAY, spot, .01))
            clock = .01
        else:
            steps.append(('T', here, spot, max(.01, at - cue - clock)))
            clock = at - cue
        here = spot
    walk.tween(name + 'Comes', steps)
    turn = walk.child(name + 'Turn', rot=euler(y=path[0][2]))
    spins, clock, yaw = [('W', .01)], .01, path[0][2]
    for at, _, to in path[1:]:
        spins.append(('R', (0, yaw, 0), (0, to, 0), at - cue - clock) if to != yaw else ('W', at - cue - clock))
        clock, yaw = at - cue, to
    turn.tween(name + 'Comes', spins)
    bob = turn.child(name + 'Bob')
    C.walker_body(bob, p)
    walker_armour(bob, p)
    stride = beat * 4
    total = path[-2][0] - cue
    cycles = int(total / stride) + 1
    bob.tween(name + 'Strides', [('T', (0, 0, 0), (0, -.28, 0), stride / 4), ('T', (0, -.28, 0), (0, 0, 0), stride / 4)] * (cycles * 2))
    for index, (side, fore) in enumerate(((-1, 1), (1, -1), (1, 1), (-1, -1))):
        leg = turn.child(f'{name}Leg{index}', at=C.WALKER_HIPS[(side, fore)], rot=euler(x=-8))
        C.walker_leg(leg, p, side, fore)
        wait = index * beat
        # Planted and pushing back for three beats, then lifted and thrown forward in one.
        cycle = [('R', (-8, 0, 0), (8, 0, 0), stride * .72), ('R', (8, 0, 0), (0, 0, side * 6), stride * .14), ('R', (0, 0, side * 6), (-8, 0, 0), stride * .14)]
        leg.tween(name + 'Strides', ([('W', wait)] if wait else []) + cycle * cycles)
    for index, (at, hold, (dx, dy, dz)) in enumerate(fire):
        beam, off, on = ray(bob, f'{name}Fire{index}', p, C.WALKER_CANNON, tuple(a + b for a, b in zip(C.WALKER_CANNON, (dx, dy, dz))), radius=.5)
        beam.tween(name + 'Comes', [('W', at - cue), ('S', off, on, .08), ('W', hold), ('S', on, off, .2)])
    if hatch is not None:
        # Its belly opens over the lane for its crew: a well of light under its middle.
        well = bob.child(name + 'Hatch', at=(0, C.WALKER_BELLY_Y - .06, 1.0), scale=(.001, 1, .001))
        well.shape(p.glow).box((0, 0, 0), (3.4, .1, 5.0))
        well.shape(p.navy).box((0, .0, 0), (4.0, .08, 5.6))
        well.tween(name + 'Hatch', [('S', (.001, 1, .001), FULL, .3), ('W', 4.0), ('S', FULL, (.001, 1, .001), .4)])
        world.events.append((round(hatch, 4), name + 'Hatch'))
    if charge is not None:
        # Its cannon gathers light before it fires.
        orb = bob.child(name + 'Charge', at=(C.WALKER_CANNON[0], C.WALKER_CANNON[1] - .3, C.WALKER_CANNON[2] + 2.9), scale=.001)
        orb.shape(p.glow).dome((0, 0, 0), (1.0, 1.0, 1.0), sides=7, bands=2, sweep=180)
        orb.shape(p.hot).dome((0, 0, 0), (1.5, 1.5, 1.5), sides=6, bands=2, sweep=180)
        orb.tween(name + 'Charges', [('S', TINY, (.4, .4, .4), .4), ('S', (.4, .4, .4), FULL, 1.0), ('S', FULL, TINY, .25)])
        world.events.append((round(charge, 4), name + 'Charges'))
    world.stage(root, name + 'Comes', cue, 0, last_z, wake=2.5, until=path[-1][0])
    world.events.append((round(cue + .02, 4), name + 'Strides'))


def footfalls(world, path, start, end, beat, snow, every=2, batch=4):
    """Snow thrown up where a foot comes down beside the lane, every `every` bars while it walks within sight. The
    puffs are parts of a few props, `batch` to each, so they cost little."""
    p = world.p
    found, at = [], start
    while at < end:
        feet = walker_feet(path, at)
        if feet:
            x, z = min(feet, key=lambda foot: abs(foot[0]) + abs(foot[1] - (at * SPEED + 8)) * .3)
            if abs(z - at * SPEED - 8) < 14 and abs(x) < 16:
                found.append((at, x, z))
        at += beat * 4 * every
    for index in range(0, len(found), batch):
        group = found[index:index + batch]
        name = f'RingFootfall{index // batch}'
        first, _, z0 = group[0]
        root = Node(name)
        for number, (at, x, z) in enumerate(group):
            puff = root.child(f'{name}Puff{number}', at=(x, 0, z - z0), scale=.001)
            puff.shape(snow).lathe((0, 0, 0), (0, 1.8, 0), ((0, 2.6), (.6, 3.4), (1, 2.2)), sides=7)
            puff.tween(name + 'Lands', [('W', max(.01, at - first)), ('S', TINY, (1, .7, 1), .1), ('S', (1, .7, 1), (1.5, .2, 1.5), .5), ('S', (1.5, .2, 1.5), TINY, .12)])
        world.stage(root, name + 'Lands', first, 0, z0, wake=2.0, until=group[-1][0] + 2)


def beam_piers(world, z, kind='LimboShort'):
    """Two burnt stumps, one each side of the lane, where a bar's end posts collide: the walker's beam comes to rest
    across them. They stand there from the start."""
    def fill(node, p):
        low = UNDERSIDE[kind]
        for x in (-1.625, 1.625):
            node.shape(p.steel).box((x, low / 2, 0), (.75, low, .75))                 # exactly the post's collider under the beam
            node.shape(p.white).box((x, .2, -.381), (.75, .4, .012))
            node.shape(p.blue).box((x, low * .6, -.381), (.1, low * .5, .012))
            node.shape(p.hot).box((x, low - .08, -.381), (.6, .08, .012))
    world.put(world.model('ShellPiersRing', fill), 0, z)


def beam_bar(world, index, at, source, kind='LimboShort', name=None, piers=True):
    """A beam across the lane at head height: duck it. A bright core in a sheath of plasma with a collar every metre,
    exactly the bar that rises inside it (4 m wide, 0.75 m deep and tall from the bar's underside); the ray that
    feeds it comes from `source` (x, y, z in the world) and meets it in a flare. On BEAM_LEAD seconds before the
    bar reaches the player."""
    p = world.p
    name = name or f'RingBeam{index}'
    z = at * SPEED + .5
    low = UNDERSIDE[kind]
    root = Node(name)
    bar = root.child(name + 'Bar', at=(0, low + .375, 0), scale=(1, .001, .001))
    L._octagon(bar.shape(p.glow), 'x', -2.0, 2.0, .375, .375)
    bar.shape(p.pale).box((0, 0, -.381), (3.8, .26, .012))                                        # the core, on the face the player sees
    for x in (-1.5, -.5, .5, 1.5):
        bar.shape(p.hot).box((x, .006, -.006), (.14, .762, .762))                                 # collars, proud in front and on top only
    bar.shape(p.hot).box((0, -.33, -.381), (3.2, .09, .012))                                      # the lip to get under
    # On for good once struck: a beam round an obstacle never goes out (it is behind the player by then), so no wait
    # inside its script and no state where the bar is there and its beam is not (docs/worlds.md, "Set pieces must
    # survive a restart").
    on = [('S', (1, .001, .001), (1, .2, .2), .12), ('S', (1, .2, .2), (1, 1, 1), .5)]
    bar.tween(name + 'Cuts', on)
    side = 0 if abs(source[0]) < 1 else 1 if source[0] > 0 else -1
    start = (side * 2.0, low + (.375 if side else .75), 0)
    feed, off, full = ray(root, name + 'Feed', p, start, (source[0], source[1], source[2] - z), radius=.11)
    feed.shape(p.glow).dome((0, 0, 0), (.3, .3, .3), sides=6, bands=2, sweep=180)
    feed.tween(name + 'Cuts', [('S', off, full, .12)])
    if piers:
        beam_piers(world, z, kind)
    world.stage(root, name + 'Cuts', at - BEAM_LEAD, 0, z, wake=3.0)


def beam_lance(world, index, at, x, source):
    """The walker's beam planted in one half of the lane: lean away from it. The column where it strikes is exactly
    the pillar that rises inside it (0.75 m square, 4 m tall): a white core in a sheath of plasma, collars of fire
    climbing it, the ground scorched and burning at its foot; a thin ray from `source` meets its top."""
    p = world.p
    name = f'RingLance{index}'
    z = at * SPEED + .5
    root = Node(name)
    thin = (.001, 1, .001)
    post = root.child(name + 'Post', at=(x, 0, 0), scale=thin)
    L._octagon(post.shape(p.glow), 'y', 0, 4.0, .375, .375)
    post.shape(p.pale).box((0, 2.2, -.381), (.26, 3.4, .012))                                     # the core, on the face the player sees
    for y in (.0, 1.1, 2.2, 3.3):
        post.shape(p.hot).box((0, y + (.25 if y == 0 else .06), 0), (.774, .5 if y == 0 else .12, .774))   # collars of fire, 12 mm proud
    post.tween(name + 'Strikes', [('S', thin, (.3, 1, .3), .12), ('S', (.3, 1, .3), FULL, .4)])     # on for good, as beam_bar
    scorch = root.child(name + 'Scorch', at=(x, .03, 0), scale=.001)
    scorch.shape(p.black).lathe((0, 0, 0), (0, .03, 0), ((0, 1.3), (1, 1.1)), sides=8)
    scorch.shape(p.hot).lathe((0, .03, 0), (0, .05, 0), ((0, .7), (1, .6)), sides=8)
    burn = [('S', TINY, FULL, .3)]
    scorch.tween(name + 'Strikes', burn)
    feed, off, full = ray(root, name + 'Feed', p, (x, 4.0, 0), (source[0], source[1], source[2] - z), radius=.11)
    feed.shape(p.glow).dome((0, 0, 0), (.32, .32, .32), sides=6, bands=2, sweep=180)
    feed.tween(name + 'Strikes', [('S', off, full, .12)])
    world.stage(root, name + 'Strikes', at - BEAM_LEAD, 0, z, wake=3.0, until=max(at - BEAM_LEAD + 8, _past(z, 4.0) + 1.0))


# ---------------------------------------------------------------- the hall's moment
def sentinel_lite(node, p):
    """A sentinel for the middle distance: the same outline in a few dozen triangles (hood, eye, two claws, a fin)."""
    node.shape(p.white).box((0, .25, -.1), (1.3, .5, 1.9), taper=(.5, .6), top_shift=(0, -.3))
    node.shape(p.steel).box((0, -.2, .1), (.9, .5, 1.5), taper=(1.3, 1.1))
    node.shape(p.blue).dome((0, -.5, .75), (.24, .24, .24), sides=6, bands=2, sweep=180)
    for side in (-1, 1):
        node.shape(p.steel).box((side * .95, -.25, .6), (.34, .4, 1.5), taper=(.5, .4), top_shift=(-side * .2, .5))
        node.shape(p.white).box((side * .95, .0, .1), (.5, .2, .8))
    node.shape(p.steel).box((0, .55, -1.1), (.12, .6, .9), taper=(1, .3), top_shift=(0, -.4))


def hall_volley(world, at, z, bays, half):
    """The hall's moment, on the return of the break. Down both walls the bays light in turn, from the gate on; out
    of the first pair two sentinels drop to either side of the lane and throw a beam between them at head height,
    which the player ducks (`at`; the bar rises inside the beam, on its two emitter stubs); four more come out of
    the bays beyond and cross over the lane, left to right and right to left, as the player comes up from under it.

    `z` is where the bar is; `bays` the z of the wall bays; `half` the hall's half width.
    """
    p = world.p
    cue = at - 1.9
    # The wave of light down the walls: a panel in front of each recess, lit one after another.
    wave = Node('RingHallWave')
    for index, bay in enumerate(bays[:6]):
        for side in (-1, 1):
            lamp = wave.child(f'RingHallWaveLamp{index}{"L" if side < 0 else "R"}', at=(side * (half - .32), 3.4, bay + .8 - z), scale=(.001, .001, 1))
            lamp.shape(p.pale).box((0, 0, 0), (.1, 4.4, 4.6))
            lamp.shape(p.blue).box((-side * .08, 2.6, 0), (.06, .2, 5.4))
            lamp.tween('RingHallWaveWakes', [('W', .01 + .16 * index), ('S', (.001, .001, 1), (1, 1, 1), .1), ('W', 3.2), ('S', (1, 1, 1), (.001, .001, 1), .5)])
    world.stage(wave, 'RingHallWaveWakes', cue, 0, z, wake=5.0, until=at + 6)
    # The pair that hold the beam.
    for side in (-1, 1):
        name = f'RingVolleyPost{"L" if side < 0 else "R"}'
        root = Node(name)
        hover = root.child(name + 'Hover', at=AWAY)
        R.sentinel(hover.child(name + 'Turn', rot=euler(y=-side * 90, x=8)), p)
        a, b = (side * (half - 1.2), 7.6, bays[0] + .8 - z), (side * 3.1, 2.3, 0)
        fly(hover, name + 'Drops', [a, b, b, (side * 6.5, 9.0, 16.0)], [.7, at - cue - .7 + .45, 1.1])
        world.stage(root, name + 'Drops', cue, 0, z, wake=5.0, until=at + 4)
    beam_bar(world, 0, at, (3.0, 2.3 - .2, z), name='RingVolleyBeam')
    # And the four that cross over the lane beyond it.
    for index in range(4):
        name = f'RingVolley{index}'
        side = -1 if index % 2 == 0 else 1
        root = Node(name)
        hover = root.child(name + 'Hover', at=AWAY)
        sentinel_lite(hover.child(name + 'Turn', rot=euler(y=-side * 70, z=side * 18)), p)
        ahead = 8.0 + index * 3.0
        a, b = (side * (half - 1.0), 7.8, ahead), (-side * (half - 1.4), 5.0 + .5 * (index % 2), ahead + 7.0)
        fly(hover, name + 'Crosses', [a, b, (-side * (half + 4), 9.0, ahead + 20.0)], [1.2, .5], wait=.5 + .3 * index)
        world.stage(root, name + 'Crosses', at - .2, 0, z, wake=5.0, until=at + 5)


# ---------------------------------------------------------------- flyers, explosions, the escape
def strafe(world, name, at, side, crash=False):
    """A flyer overtakes low overhead, banked, crossing from one side of the route to the other and firing: bolts of
    plasma go down ahead of it into the ground beside the lane. It is over the player at `at`. With `crash` it is
    hit as it passes and goes into the canyon floor ahead."""
    p = world.p
    root = Node(name)
    speed, behind, seconds = 9.5, 20.0, 6.6
    lead = behind / (speed - SPEED)
    start = -behind * speed / (speed - SPEED)
    track = [(side * 7.5, 9.0), (side * 3.6, 6.4), (-side * 1.6, 6.2), (-side * 7.0, 9.5)]
    run = root.child(name + 'Run', at=AWAY)
    legs = len(track) - 1
    points = [(x, y, start + speed * seconds * index / legs) for index, (x, y) in enumerate(track)]
    if crash:
        points[-1] = (-side * 8.2, .6, points[2][2] + 13.0)
    # A wreck is cleared once the player is past it (out of view), so a replay does not start with it lying there.
    gone = _past(at * SPEED + points[-1][2]) if crash else None
    fly(run, name + 'Passes', points, [seconds / legs] * legs, stay=crash, back=None if gone is None else gone - (at - lead))
    bank = run.child(name + 'Bank', rot=euler(z=side * 22, y=-side * 14))
    C.flyer(bank, p)
    for index in range(2):                                                        # its guns: two bolts into the far strip
        bolt = root.child(f'{name}Bolt{index}', at=AWAY)
        bolt.shape(p.glow).tube((0, 0, -.8), (0, 0, .8), .14, .08, sides=5, rot=aim(-side * 2.0, -6.0, 9.0))
        wait = lead - .9 + index * .3
        z = start + speed * wait
        a, b = (side * 2.5, 6.2, z + 2), (-side * (7.2 + index * .5), .3, z + 13.0)
        fly(bolt, name + 'Passes', [a, b], [.3], wait=wait)
        burst(root, f'{name}Hit{index}', name + 'Passes', p, b, wait + .3, size=1.1, glow=False, tongues=0)
    if crash:
        burst(root, name + 'Struck', name + 'Passes', p, points[2], seconds * 2 / 3, size=1.6)
        burst(root, name + 'Down', name + 'Passes', p, points[-1], seconds, size=3.0, dirt=p.white, debris=1)
    world.stage(root, name + 'Passes', at - lead, 0, at * SPEED, wake=1.5, until=max(at + 8, (gone or 0) + 1.0))


def blasts(world, name, at, spots, dirt, debris=0):
    """Explosions beside the lane. `spots` are (seconds after `at`, x, metres ahead of where the player is at `at`, size)."""
    p = world.p
    root = Node(name)
    for index, (wait, x, ahead, size) in enumerate(spots):
        burst(root, f'{name}B{index}', name + 'Goes', p, (x, .2, ahead), wait, size=size, dirt=dirt if index % 2 == 0 else None, debris=debris, tongues=2)
    world.stage(root, name + 'Goes', at, 0, at * SPEED, wake=2.0)


def shaft_dive(world, name, at, side):
    """GUNKATA_HALO_ENTRANCES (c4 trial): a flyer banks UNDER the bridge of light, from behind the player to ahead, and
    climbs out of the shaft on the other side: the void beneath the crossing, before the flyers he shoots arrive."""
    p = world.p
    root = Node(name)
    run = root.child(name + 'Run', at=AWAY)
    bank = run.child(name + 'Bank', rot=euler(z=-side * 28))
    C.flyer(bank, p)
    points = [(side * 8.0, -7.0, -12.0), (side * 3.0, -5.0, 4.0), (-side * 4.0, -3.5, 16.0), (-side * 10.0, 3.0, 30.0)]
    fly(run, name + 'Dives', points, [.9, .9, 1.1])
    world.stage(root, name + 'Dives', at, 0, at * SPEED, wake=2.0, until=at + 5)


def span_shear(world, name, at, ahead=13.0, hold=2.6, y=7.6):
    """GUNKATA_HALO_ENTRANCES (c4 trial): a span of the builders across the shaft ahead, high over the bridge, shears away
    on the drop and falls into the dark. It comes in out of the fog `hold` seconds before `at` (from AWAY, beyond the
    fog), hangs there, tips and drops; it stays at the bottom of the shaft, out of view."""
    p = world.p
    root = Node(name)
    span = root.child(name + 'Span', at=AWAY)
    span.shape(p.steel).box((0, 0, 0), (17.0, .7, 2.2), taper=(1, .8))
    span.shape(p.glow).box((0, -.36, -1.12), (16.2, .08, .06))
    span.shape(p.white).box((0, .38, 0), (15.0, .06, 1.6))
    for side in (-1, 1):
        span.shape(p.steel).box((side * 7.4, 1.1, 0), (1.4, 1.6, 2.0), taper=(.7, .8))
        span.shape(p.blue).box((side * 7.4, 1.1, -1.02), (.12, 1.0, .04))
    where, hang = (0.0, y, ahead + SPEED * hold), (0.0, y, ahead + SPEED * hold)
    tipped, gone = (1.6, y - 9.0, ahead + SPEED * hold + 1.0), (3.0, -60.0, ahead + SPEED * hold + 2.0)
    fly(span, name + 'Shears', [where, hang, tipped, gone], [hold, .9, 1.6], stay=True)
    burst(root, name + 'Break', name + 'Shears', p, (6.6, y, ahead + SPEED * hold), hold, size=2.4, debris=1)
    world.stage(root, name + 'Shears', at - hold, 0, (at - hold) * SPEED, wake=2.0, until=at + 6)


def rockfall(world, name, at, side, ahead=13.0):
    """The canyon wall comes down: blocks tumble from its top to the foot of it, beside the lane."""
    p = world.p
    root = Node(name)
    for index in range(4):
        block = root.child(f'{name}Block{index}', at=AWAY)
        block.shape(p.steel).box((0, 0, 0), (1.6 + .4 * (index % 2), 1.3, 1.5), taper=(.7, .8), rot=euler(x=25 * index, z=30))
        block.shape(p.white).box((0, .7, 0), (1.2, .2, 1.1), rot=euler(x=25 * index, z=30))
        a = (side * 11.6, 9.5, ahead + index * 2.2)
        b = (side * (9.6 - .5 * index), 4.5, ahead + index * 2.2 + .6)
        c = (side * (8.2 - .4 * index), .6, ahead + index * 2.2 + 1.2)
        gone = _past(at * SPEED + c[2])            # cleared once the player is past it, so a replay starts with the wall up
        fly(block, name + 'Falls', [a, b, c], [.35, .3], wait=.1 + .12 * index, stay=True, back=gone - at)
    burst(root, name + 'Blast', name + 'Falls', p, (side * 10.8, 7.5, ahead + 3), .02, size=3.2, debris=1)
    world.stage(root, name + 'Falls', at, 0, at * SPEED, wake=3.0, until=max(at + 9, gone + 1.0))


def far_beacon(world, name, start, gate_z, ahead=21.0, half=5.4, top=10.0):
    """GUNKATA_HALO_ENTRANCES (gen3): the far gate as the bridge's destination. A frame of flat light (the kit's flat
    paints read through the fog at 24-32 m) that stands ahead of the player from `start`, `ahead` metres off, until the
    real gate is that far away; then it stays round the gate. Static once it arrives; nothing see-through in it."""
    p = world.p
    root = Node(name)
    frame = root.child(name + 'Frame', at=AWAY)
    for side in (-1, 1):
        frame.shape(p.pale).box((side * half, top / 2, 0), (.6, top, .5))
        frame.shape(p.blue).box((side * (half - .45), top / 2, -.28), (.16, top - 1.0, .06))
    frame.shape(p.pale).box((0, top, 0), (half * 2 + .6, .7, .5))
    frame.shape(p.blue).box((0, top - .55, -.28), (half * 2 - 1.0, .16, .06))
    frame.shape(p.amber).box((0, top + .55, 0), (2.4, .4, .4))                   # the gate's keystone, lit
    arrive = (gate_z - .6 - ahead) / SPEED
    seconds = max(.5, arrive - start)
    fly(frame, name + 'Leads', [(0, 0, ahead), (0, 0, ahead + SPEED * seconds)], [seconds], stay=True)
    world.stage(root, name + 'Leads', start, 0, start * SPEED, wake=1.0, until=arrive + 20)
