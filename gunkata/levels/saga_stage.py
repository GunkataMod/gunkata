"""The set pieces of Rebel Run: everything that moves, each fired by a level event.

Every function adds one or more animated props to the World (saga_world): its model, where it is placed, when its
culling range wakes, and the event that starts it. A moving part waits far under the ground and jumps to its start in
the first step of its tween; each placed copy has its own model key and event (one firing reaches one listener).
Times are seconds, places metres; the player is at z = 3 t. A vehicle is modelled nose toward +z.
"""
from math import atan2, cos, degrees, radians, sin

from ..modelkit import Node, euler
from ..obstacle_shells import UNDERSIDE
from . import saga_models as M
from .halo_stage import aim, burst, fly
from .saga_palette import AWAY, FULL, SPEED, TINY


def _fly(node, signal, points, times, wait=0.0, stay=False, restore=None):
    """halo_stage.fly. `restore` is accepted and ignored: the delayed put-back it once made was a wait inside a script,
    which a restart breaks (docs/worlds.md, "Set pieces must survive a restart"); a part stays where it lands, and
    `wait` becomes an event of its own (halo_cues, run by World.art)."""
    steps = [('W', wait)] if wait > 0 else []
    steps.append(('T', AWAY, points[0], .01))
    steps += [('T', a, b, max(.01, s)) for a, b, s in zip(points, points[1:], times)]
    if not stay:
        steps.append(('T', points[-1], AWAY, .01))
    node.tween(signal, steps)
    return node


def _length(script):
    return sum(step[-1] for step in script)


def _past(z, margin=4.0):
    """The moment the player is `margin` metres past `z`: a part put back then is behind them."""
    return (z + margin) / SPEED


# ================================================================ 1. the desert
def speeder_pass(world, name, at, side, lane=6.8, speed=11.0, behind=16.0, seconds=5.0):
    """A landspeeder overtakes on one side, low over the sand, level with the player at `at`."""
    p = world.p
    root = Node(name)
    lead = behind / (speed - SPEED)
    start = -behind * speed / (speed - SPEED)
    run = root.child(name + 'Run', at=AWAY)
    bob = run.child(name + 'Bob', rot=euler(z=-side * 6))
    M.landspeeder(bob, p)
    dust = bob.child(name + 'Dust', at=(0, 0, -2.8))
    dust.shape(p.sand).lathe((0, 0, 0), (0, .8, -2.4), ((0, .7), (1, .15)), sides=6)
    points = [(side * (lane + 2), .7, start), (side * lane, .8, start + speed * seconds * .5), (side * (lane + 1.5), 1.2, start + speed * seconds)]
    fly(run, name + 'Goes', points, [seconds * .5, seconds * .5])
    bob.tween(name + 'Goes', [('R', (0, 0, -side * 6), (2, 0, -side * 2), .5), ('R', (2, 0, -side * 2), (0, 0, -side * 6), .5)] * int(seconds))
    world.stage(root, name + 'Goes', at - lead, 0, at * SPEED, wake=1.5, until=at + seconds)


def crawler_path(chart, bars):
    """Where the ore-crawler's middle is: [(seconds, z)], x fixed. It comes up from behind on the right through the
    intro's last bars, keeps pace with its ramp twelve metres ahead of the player through the drop's first bars
    (troopers come down the ramp there), then slows to a crawl and the player draws past it."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    z = lambda s, ahead: s * SPEED + ahead
    pace0, pace1 = t(bars['drop1']) - .6, t(25)
    return [(t(bars['crawler']), z(t(bars['crawler']), -30.0)), (pace0, z(pace0, 12.0)), (pace1, z(pace1, 12.0)),
            (t(bars['bay']), z(pace1, 12.0) + .2 * (t(bars['bay']) - pace1))]


CRAWLER_X = 13.8
CRAWLER_SCALE = 1.25


def crawler(world, path, opens, shuts=None):
    """The ore-crawler on its path, rumbling; its ramp drops on `opens` (the drop's downbeat) and, with `shuts`, is
    wound up again then (before the near rush runs in beside it)."""
    p = world.p
    name = 'SagaCrawler'
    root = Node(name)
    first, last = path[0][0], path[-1][0]
    z_end = path[-1][1]
    drive = root.child(name + 'Drive', at=AWAY)
    steps, clock = [('T', AWAY, (CRAWLER_X, 0, path[0][1] - z_end), .01)], first + .01
    for (t0, z0), (t1, z1) in zip(path, path[1:]):
        steps.append(('T', (CRAWLER_X, 0, z0 - z_end), (CRAWLER_X, 0, z1 - z_end), t1 - t0 - (.01 if t0 == first else 0)))
    drive.tween(name + 'Comes', steps)                            # the player is long past it

    hull = drive.child(name + 'Hull', scale=CRAWLER_SCALE)
    M.ore_crawler(hull, p)
    hull.tween(name + 'Comes', [('T', (0, 0, 0), (0, .08, 0), .23), ('T', (0, .08, 0), (0, 0, 0), .24)] * int((last - first) / .47))
    ramp = hull.child(name + 'Ramp', at=M.CRAWLER_RAMP)
    M.crawler_ramp(ramp, p)
    script = [('W', opens - first - .4), ('R', (0, 0, 0), (0, 0, 70), .25), ('R', (0, 0, 70), (0, 0, 136), .35)]
    if shuts is not None:
        script += [('W', shuts - opens - .2), ('R', (0, 0, 136), (0, 0, 70), .4), ('R', (0, 0, 70), (0, 0, 0), .4)]
        ramp.tween(name + 'Comes', script)
    else:
        ramp.tween(name + 'Comes', script)
    for side in (-1, 1):                                                      # dust off its tracks
        dust = drive.child(f'{name}Dust{"L" if side < 0 else "R"}', at=(side * 3.2, 0, -10.5))
        dust.shape(p.sand).lathe((0, 0, 0), (0, 2.6, -4.0), ((0, 1.6), (.5, 1.8), (1, .6)), sides=7)
    world.stage(root, name + 'Comes', first, 0, z_end, wake=1.0, until=last + 2)


def crawler_at(path, seconds):
    """z of the crawler's middle at `seconds`, or None off stage."""
    for (t0, z0), (t1, z1) in zip(path, path[1:]):
        if t0 <= seconds <= t1:
            return z0 + (z1 - z0) * (seconds - t0) / (t1 - t0)
    return None


# ================================================================ 2. the ice
def snow_speeder_pass(world, name, at, side, target=None, high=6.5, speed=11.0, behind=18.0, seconds=6.0):
    """A snow speeder overtakes overhead from behind, banked, crossing the route; level with the player at `at`. It
    fires two bolts ahead: into the snow beyond the trench, or at `target` (x, y, metres ahead of the player at
    `at`), where they burst."""
    p = world.p
    root = Node(name)
    lead = behind / (speed - SPEED)
    start = -behind * speed / (speed - SPEED)
    run = root.child(name + 'Run', at=AWAY)
    track = [(side * 8.0, high + 2.5), (side * 3.0, high), (-side * 2.0, high + .5), (-side * 9.0, high + 3.5)]
    legs = len(track) - 1
    points = [(x, y, start + speed * seconds * i / legs) for i, (x, y) in enumerate(track)]
    fly(run, name + 'Passes', points, [seconds / legs] * legs)
    bank = run.child(name + 'Bank', rot=euler(z=side * 25, y=-side * 12))
    M.snow_speeder(bank, p)
    for index in range(2):
        bolt = root.child(f'{name}Bolt{index}', at=AWAY)
        wait = lead - 1.0 + index * .35
        z = start + speed * wait
        a = (side * 2.0, high - .2, z + 2.5)
        b = target if target is not None else (-side * (11.0 + index), .3, z + 16.0)
        b = (b[0] + index * .8, b[1], b[2] + index * 1.2) if target is not None else b
        bolt.shape(p.amber).tube((0, 0, -.9), (0, 0, .9), .08, sides=4, rot=aim(*(v - u for u, v in zip(a, b))))
        fly(bolt, name + 'Passes', [a, b], [.32], wait=wait)
        burst(root, f'{name}Hit{index}', name + 'Passes', p, b, wait + .32, size=1.0 if target is None else 1.4, dirt=p.white, glow=False, tongues=0)
    world.stage(root, name + 'Passes', at - lead, 0, at * SPEED, wake=1.5, until=at + 8)


def walker_path(chart, bars):
    """Where the big walker's middle is: [(seconds, x, z)], body turned across the lane (walking toward -x). It comes
    in from the right through the build and steps over the lane while it is still well ahead (bar 37-38); it stands
    astride the lane while the player runs up to it and under its belly (the drop's first bars); when the player is
    past its far feet it walks on to the left."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    zw = t(42, 1.5) * SPEED                  # the player is under its middle on bar 42, among its crew
    return [(t(33), 34.0, zw), (t(37, 3), 0.0, zw), (t(43), 0.0, zw), (t(50), -26.0, zw)]


def walker_at(path, seconds):
    if not path[0][0] <= seconds <= path[-1][0]:
        return None
    for (t0, x0, z0), (t1, x1, z1) in zip(path, path[1:]):
        if t0 <= seconds <= t1:
            f = (seconds - t0) / (t1 - t0)
            return x0 + (x1 - x0) * f, z0 + (z1 - z0) * f
    return None


def walker_feet(path, seconds):
    """[(x, z)] of its four feet: the body is turned 90 degrees (its head toward -x), so a hip's `fore` is along -x
    and its `side` along the route."""
    here = walker_at(path, seconds)
    if here is None:
        return []
    x, z = here
    return [(x - fore * (abs(hip[2]) + M.WALKER_SPLAY), z - side * (abs(hip[0]) + M.WALKER_FOOT)) for (side, fore), hip in M.WALKER_HIPS.items()]


def big_walker(world, chart, path, hatch, guns=()):
    """The big walker: it strides across the route on `path`, a leg swinging on every beat while it moves; its
    belly opens over the lane at `hatch` for its crew; its chin guns fire on `guns` (seconds) into the trenches."""
    p = world.p
    name, beat = 'SagaWalker', chart.unit
    first, last = path[0][0], path[-1][0]
    z = path[0][2]
    root = Node(name)
    walk = root.child(name + 'Walk', at=AWAY)
    steps = [('T', AWAY, (path[0][1], 0, 0), .01)]
    for (t0, x0, _), (t1, x1, _) in zip(path, path[1:]):
        steps.append(('T', (x0, 0, 0), (x1, 0, 0), t1 - t0 - (.01 if t0 == first else 0)))
    walk.tween(name + 'Comes', steps)
    turn = walk.child(name + 'Turn', rot=euler(y=-90))
    bob = turn.child(name + 'Bob')
    M.walker_body(bob, p)
    stride = beat * 4
    bob.tween(name + 'Strides', [('T', (0, 0, 0), (0, -.25, 0), stride / 4), ('T', (0, -.25, 0), (0, 0, 0), stride / 4)] * int((last - first) / stride * 2 + 2))
    moving = [(t0, t1) for (t0, x0, _), (t1, x1, _) in zip(path, path[1:]) if x0 != x1]
    for index, ((side, fore), hip) in enumerate(sorted(M.WALKER_HIPS.items())):
        leg = turn.child(f'{name}Leg{index}', at=hip)
        M.walker_leg(leg, p, side, fore)
        script, clock = [], 0.0
        for t0, t1 in moving:
            wait = t0 - first - clock + index * beat
            if wait > .01:
                script.append(('W', wait))
            cycles = int((t1 - t0 - index * beat) / stride)
            script += [('R', (-7, 0, 0), (7, 0, 0), stride * .75), ('R', (7, 0, 0), (-7, 0, 0), stride * .25)] * max(0, cycles)
            clock = t0 - first + index * beat + max(0, cycles) * stride
        leg.tween(name + 'Comes', script or [('W', .01)])
    # Its belly opens over the lane: a well of light under its middle.
    well = bob.child(name + 'Hatch', at=(0, M.WALKER_BELLY - .08, 0), scale=(.001, 1, .001))
    well.shape(p.glow).box((0, 0, 0), (2.6, .1, 3.6))
    well.shape(p.black).box((0, .02, 0), (3.0, .08, 4.0))
    well.tween(name + 'Hatch', [('S', (.001, 1, .001), FULL, .3), ('W', 4.5), ('S', FULL, (.001, 1, .001), .4)])
    world.events.append((round(hatch, 4), name + 'Hatch'))
    # The chin guns: one bolt and one flash per shot, into the snow beyond the trench either side.
    for index, at in enumerate(guns):
        here = walker_at(path, at)
        side = -1 if index % 2 == 0 else 1
        source = (here[0] - M.WALKER_CHIN[2] - .6, M.WALKER_CHIN[1], 0.0)      # the head points at -x
        target = (side * 14.0 - (here[0] - source[0]) * 0, .2, 6.0 + 2.0 * index)
        bolt = root.child(f'{name}Shot{index}', at=AWAY)
        bolt.shape(p.ember).tube((0, 0, -1.2), (0, 0, 1.2), .14, sides=5, rot=aim(*(b - a for a, b in zip(source, target))))
        fly(bolt, name + 'Comes', [source, target], [.3], wait=at - first)
        burst(root, f'{name}ShotHit{index}', name + 'Comes', p, target, at - first + .3, size=1.6, dirt=p.white, tongues=2)
    world.stage(root, name + 'Comes', first, 0, z, wake=2.5, until=last + 1)
    world.events.append((round(first + .02, 4), name + 'Strides'))


def far_walker(world, name, start, end, x, z0, z1, scale=.7):
    """A walker far off on the ridge, striding slowly along the route: a smudge in the haze that tells you there are more."""
    p = world.p
    root = Node(name)
    walk = root.child(name + 'Walk', at=AWAY, scale=scale)
    fly(walk, name + 'Comes', [(x, 0, 0), (x, 0, z1 - z0)], [end - start], stay=True)
    M.walker_body(walk, p)
    for index, ((side, fore), hip) in enumerate(sorted(M.WALKER_HIPS.items())):
        leg = walk.child(f'{name}Leg{index}', at=hip)
        M.walker_leg(leg, p, side, fore)
        leg.tween(name + 'Comes', [('W', .01 + index * .5), *[('R', (-7, 0, 0), (7, 0, 0), 1.5), ('R', (7, 0, 0), (-7, 0, 0), .5)] * int((end - start) / 2)])
    world.stage(root, name + 'Comes', start, 0, z0, wake=1.0, until=end)


def generator_blast(world, at, z, x=15.0):
    """The shield generator goes up on `at`: its globe bursts in fire, the pieces of its shell fly, and a wall of
    white light rolls out from it across the route (the lighting's white bar is on the same moment)."""
    p = world.p
    name = 'SagaGeneratorBlast'
    root = Node(name)
    top = (x, M.GENERATOR_TOP, 0.0)
    burst(root, name + 'Core', name + 'Goes', p, top, .01, size=6.0, debris=0, tongues=5)
    burst(root, name + 'Second', name + 'Goes', p, (x - 1.5, M.GENERATOR_TOP - 4.0, -1.0), .35, size=4.0, tongues=3)
    for index in range(5):
        piece = root.child(f'{name}Shard{index}', at=AWAY)
        # Gone on its own event, by a switch on a node of its own (one script per node: the flight is the outer's).
        gone = piece.child(f'{name}Shard{index}Gone')
        gone.tween(name + f'Shard{index}Gone', [('S', TINY, TINY, .01)])
        gone.shape(p.white).dome((0, 0, 0), (2.2, 1.0, 1.6), sides=6, bands=2, sweep=60, rot=euler(x=40 * index, z=70 * index))
        a = radians(index * 72 + 20)
        out = (x + 9 * sin(a), M.GENERATOR_TOP + 6 + 2 * (index % 2), 9 * cos(a))
        land = (x + 14 * sin(a), 0.4, 14 * cos(a))
        fly(piece, name + 'Goes', [top, out, land], [.6, .8], wait=.05, stay=True)
        world.events.append((round(at + 2.4, 4), name + f'Shard{index}Gone'))
    # The globe stands on its tower until the blast and is gone under the fire.
    globe = root.child(name + 'Globe', at=top)
    M.generator_globe(globe, p)
    script = [('W', .1), ('S', FULL, TINY, .15)]
    globe.tween(name + 'Goes', script)
    # A white ball swells out of it and is gone.
    flare = root.child(name + 'Flare', at=top, scale=.001)
    flare.shape(p.pale).dome((0, 0, 0), (5.0, 5.0, 5.0), sides=10, bands=4, sweep=180)
    flare.tween(name + 'Goes', [('S', TINY, (1.1, 1.1, 1.1), .12), ('S', (1.1, 1.1, 1.1), (1.6, 1.6, 1.6), .6), ('S', (1.6, 1.6, 1.6), TINY, .3)])
    # The wave: a wall of white light that comes across the route toward the player and passes over.
    wave = root.child(name + 'Wave', at=AWAY)
    for k in (-1, 1):
        wave.shape(p.pale).plate([(-30, -1, 0), (30, -1, 0), (30, 30, 0), (-30, 30, 0)], .2 * k + .0001)
    fly(wave, name + 'Goes', [(0, 0, 22.0), (0, 0, 4.0), (0, 0, -1.0)], [1.4, .5], wait=1.8)
    world.stage(root, name + 'Goes', at, 0, z, wake=3.0, until=max(at + 4, _past(z, 6.0) + .5))


# ================================================================ 3. the forest
def bike_pass(world, name, at, side, crash=None, lane=5.0, speed=13.0, behind=14.0, seconds=4.0, weave=1.0):
    """A scout on a speeder bike overtakes between the trees, weaving, level with the player at `at`. With `crash`
    (seconds after the cue) it clips a trunk ahead and goes up in a ball of fire."""
    p = world.p
    root = Node(name)
    lead = behind / (speed - SPEED)
    start = -behind * speed / (speed - SPEED)
    run = root.child(name + 'Run', at=AWAY)
    # Gone under its fireball on its own event, by a switch on a node of its own (one script per node).
    vanish = run.child(name + 'RunGone')
    lean = vanish.child(name + 'Lean')
    M.bike(lean, p)
    xs = [lane + 1.0 * weave, lane - .8 * weave, lane + .6 * weave, lane - .6 * weave, lane + 1.2 * weave]
    legs = len(xs) - 1
    points = [(side * x, 1.0, start + speed * seconds * i / legs) for i, x in enumerate(xs)]
    if crash is not None:
        k = max(1, min(legs, round(crash / (seconds / legs))))
        points = points[:k + 1]
        points[-1] = (side * (lane + 3.2), 1.6, points[-1][2])
        fly(run, name + 'Goes', points, [seconds / legs] * k, stay=True)
        burst(root, name + 'Crash', name + 'Goes', p, points[-1], seconds / legs * k, size=2.4, debris=2)
        vanish.tween(name + 'Gone', [('S', TINY, TINY, .01)])
        world.events.append((round(at - lead + seconds / legs * k + .25, 4), name + 'Gone'))
    else:
        fly(run, name + 'Goes', points, [seconds / legs] * legs)
    lean.tween(name + 'Goes', [('R', (0, 0, side * 18), (0, 0, -side * 14), .45), ('R', (0, 0, -side * 14), (0, 0, side * 18), .45)] * int(seconds / .9 + 1))
    world.stage(root, name + 'Goes', at - lead, 0, at * SPEED, wake=1.5, until=at + seconds)


def gliders(world, name, drops, side=-1, high=6.2, squad_x=-8.4):
    """The folk's gliders come down from the trees behind the player and over a squad of troopers (scenery) on the
    left, each dropping a rock on `drops` (seconds); each rock flattens a trooper. -> nothing"""
    from . import saga_crowd as K
    p = world.p
    root = Node(name)
    first = drops[0] - 3.0
    base = first * SPEED
    for index, at in enumerate(drops):
        ahead = (at - first) * SPEED + 9.0 + index * 1.4
        target = (squad_x - .9 * (index % 2), 0.0, ahead)
        # The trooper, standing guard until the rock comes down.
        man = root.child(f'{name}Man{index}', at=target)
        turn = man.child(f'{name}Man{index}Turn', rot=euler(y=90 + 30 * (index % 3)))
        K.trooper_figure(turn, p, 'aim' if index % 2 else 'look')
        script = [('W', at - first + .3), ('S', FULL, (1.3, .2, 1.3), .12), ('W', .4), ('S', (1.3, .2, 1.3), TINY, .2)]
        man.tween(name + 'Comes', script)
        # The glider: in from behind and above, over the trooper as the rock leaves, and on up the route.
        g = root.child(f'{name}Glider{index}', at=AWAY)
        M.glider(g, p)
        over = (target[0] + .5, high, target[2] - 1.0)
        fly(g, name + 'Comes', [(side * 2.0, high + 5, over[2] - 16.0), over, (side * 14.0, high + 2.0, over[2] + 14.0)],
            [at - first - .25, 2.6])
        rock = root.child(f'{name}Rock{index}', at=AWAY)
        rock.shape(p.steel).dome((0, 0, 0), (.45, .38, .45), sides=6, bands=2, sweep=180)
        fly(rock, name + 'Comes', [(over[0], high - .2, over[2]), (target[0], 1.6, target[2])], [.55], wait=at - first - .25)
        burst(root, f'{name}Dust{index}', name + 'Comes', p, (target[0], .4, target[2]), at - first + .3, size=1.0, glow=False, tongues=0, dirt=p.land)
    world.stage(root, name + 'Comes', first, 0, base, wake=4.0, until=max(drops[-1] + 4, _past(base + target[2], 5.0) + .5))


def glider_flyover(world, name, at, side, high=8.5):
    """One of the folk's gliders comes down out of the trees behind the player and sails on up the route overhead,
    crossing from one side to the other; it is over the player at `at`."""
    p = world.p
    root = Node(name)
    run = root.child(name + 'Run', at=AWAY)
    bank = run.child(name + 'Bank', rot=euler(z=-side * 15))
    M.glider(bank, p)
    fly(run, name + 'Sails', [(side * 7.0, high + 4.0, -10.0), (side * 1.5, high, 0.0), (-side * 6.0, high - 1.0, 16.0)], [2.2, 3.4])
    world.stage(root, name + 'Sails', at - 2.2, 0, at * SPEED, wake=1.5, until=at + 4)


def scout_walker_crush(world, start, crush, side=-1, x=-8.0, ahead=24.0):
    """The scout walker strides up the left of the route a little slower than the player; on `crush` two logs swing
    down out of the trees from either side of it and smash its head, which crumples and falls; it topples."""
    p = world.p
    name = 'SagaScout'
    root = Node(name)
    seconds = crush - start
    z0 = ahead
    pace = SPEED - (ahead - 11.0) / seconds              # it is eleven metres ahead of the player on the crush
    z_crush = ahead + pace * seconds
    walk = root.child(name + 'Walk', at=AWAY)
    _fly(walk, name + 'Comes', [(x, 0, z0), (x, 0, z_crush)], [seconds], stay=True)
    body = walk.child(name + 'Body', at=(0, M.SCOUT_HIP_Y, 0))
    sway = body.child(name + 'Sway')
    # The topple is its own node and its own event on the crush (a wait inside the sway's script would not land).
    topple = sway.child(name + 'Topple')
    M.scout_walker(topple, p)
    stride = .94
    strides = int(seconds / stride)
    sway.tween(name + 'Comes', [('R', (0, 0, 4), (0, 0, -4), stride / 2), ('R', (0, 0, -4), (0, 0, 4), stride / 2)] * strides +
               [('R', (0, 0, 4), (0, 0, 0), .1)])
    topple.tween(name + 'Topples', [('R', (0, 0, 0), (25, 0, -10), .5), ('R', (25, 0, -10), (80, 0, -30), .9)])
    world.events.append((round(start + strides * stride + .35, 4), name + 'Topples'))
    for k in (-1, 1):
        leg = body.child(f'{name}Leg{"L" if k < 0 else "R"}')
        M.scout_leg(leg, p, k)
        leg.tween(name + 'Comes', ([('W', stride / 2)] if k > 0 else []) +
                  [('R', (-14, 0, 0), (14, 0, 0), stride * .6), ('R', (14, 0, 0), (-14, 0, 0), stride * .4)] * int(seconds / stride))
    # The logs: each hangs from a branch high up on ropes, pulled back out of sight, and swings in on the crush.
    for k in (-1, 1):
        pivot = root.child(f'{name}Swing{"L" if k < 0 else "R"}', at=(x + k * .2, 15.0, z_crush + k * 3.2), rot=euler(x=k * 80))
        log = pivot.child(f'{name}Swing{"L" if k < 0 else "R"}Log', at=(0, -8.6, 0))
        log.shape(p.bark).tube((-3.4, 0, 0), (3.4, 0, 0), .95, .9, sides=8)
        log.shape(p.adobe).lathe((3.4, 0, 0), (3.44, 0, 0), ((0, .9), (1, .9)), sides=8)
        log.shape(p.adobe).lathe((-3.44, 0, 0), (-3.4, 0, 0), ((0, .95), (1, .95)), sides=8)
        for xr in (-1.6, 1.6):
            pivot.shape(p.bark).tube((xr, 0, 0), (xr, -8.6, 0), .04, sides=3)
        script = [('W', seconds - .45), ('R', (k * 80, 0, 0), (0, 0, 0), .45), ('R', (0, 0, 0), (-k * 20, 0, 0), .4), ('R', (-k * 20, 0, 0), (0, 0, 0), .8)]
        pivot.tween(name + 'Comes', script)
    burst(root, name + 'Smash', name + 'Comes', p, (x, M.SCOUT_HEAD[1] + .4, z_crush), seconds, size=1.8, debris=2, tongues=2)
    burst(root, name + 'Down', name + 'Comes', p, (x - 2.5, .6, z_crush + 1.5), seconds + 1.4, size=2.6, dirt=p.land, tongues=3)
    world.stage(root, name + 'Comes', start, 0, start * SPEED, wake=2.0, until=max(crush + 5, _past(start * SPEED + z_crush, 6.0) + .5))
    return z_crush + start * SPEED


def folk_log(world, name, at, kind='LimboShort'):
    """A log the folk let down on ropes across the lane: it comes down out of the trees and hangs level at the bar's
    height two seconds before the player is there; the bar rises inside it. Exactly the collider's size below 2.2 m."""
    p = world.p
    z = at * SPEED + .5
    low = UNDERSIDE[kind]
    root = Node(name)
    drop = root.child(name + 'Drop', at=AWAY)
    from .halo_places import _octagon
    _octagon(drop.shape(p.bark), 'x', -2.0, 2.0, .375, .375, centre=(0, low + .375))
    drop.shape(p.green).box((-.3, low + .78, 0), (1.8, .06, .5))
    drop.shape(p.black).box((0, low + .08, -.381), (3.0, .05, .012))
    for end in (-1, 1):
        drop.shape(p.bark).lathe((end * 2.0, low + .375, 0), (end * 2.6, low + .375, 0), ((0, .48), (1, .42)), sides=8)
    _fly(drop, name + 'Drops', [(0, 9.0, 0), (0, 0, 0), (0, 0, 0)], [.6, 4.0], stay=True)
    world.stage(root, name + 'Drops', at - 4.6, 0, z, wake=3.0, until=_past(z) + .6)
    # Its two end posts are stumps standing there from the start (where the bar's posts collide).
    def fill(node, p_):
        for x in (-1.625, 1.625):
            node.shape(p_.bark).box((x, low / 2, 0), (.75, low, .75))
            node.shape(p_.green).box((x, .2, -.381), (.75, .4, .012))
    world.put(world.model('SagaLogStumps', fill), 0, z)


def door_opens(world, index, appears, x, z, side):
    """A pillbox's door slides up as its trooper comes out."""
    p = world.p
    name = f'SagaDoor{index}'
    root = Node(name)
    face = side * (abs(x) + 1.6)
    door = root.child(name + 'Slab', at=(face + side * .05 * -1, 0, 0))
    door.shape(p.steel).box((0, 1.0, 0), (.1, 2.0, 1.4))
    door.shape(p.ember).box((-side * .06, 1.8, 0), (.02, .1, .8))
    script = [('T', (face - side * .05, 0, 0), (face - side * .05, 1.9, 0), .35)]
    door.tween(name + 'Opens', script)       # shut again behind the player
    world.stage(root, name + 'Opens', appears - .5, 0, z, wake=3.0, until=max(appears + 4, _past(z) + .5))


def bunker_blast(world, at, z, x=9.0, dark=None):
    """The bunker blows on `at`: its door is thrown out across the route, fire out of the doorway, then the mound
    lifts in three bursts and the dish on its mast falls."""
    p = world.p
    name = 'SagaBunkerBlast'
    root = Node(name)
    door = root.child(name + 'Door', at=(x - .1, 0, 0))
    M.bunker_door(door.child(name + 'DoorTurn', rot=euler(y=180)), p)
    # Back in its doorway once the level has gone black (`dark`): it ends the flight beside the lane (it landed in
    # the lane while the level went black on the last hit; with the station's end after it the player ran into it).
    _fly(door, name + 'Goes', [(x - .1, 0, 0), (x - 3.0, 5.0, 1.5), (x - 3.4, .2, 4.0)], [.35, .45], stay=True)
    for index, (dx, y, dz, size, wait) in enumerate(((-.5, 1.6, 0, 3.4, .02), (4.0, 5.5, -2.0, 4.6, .35), (6.0, 6.0, 3.0, 4.0, .6), (8.0, 9.0, 0, 5.2, .9))):
        burst(root, f'{name}B{index}', name + 'Goes', p, (x + dx, y, dz), wait, size=size, debris=1 if index else 2, tongues=4)
    world.stage(root, name + 'Goes', at, 0, z, wake=3.0, until=max(at + 5, (dark or 0) + .5))


def blackout(world, at, end, start=None):
    """Black closes round the eye on `at` and stays to the end: a box faced both ways round the player, riding with
    the player (the level's colours go to black at the same moment; the paints would still show without it)."""
    p = world.p
    name = 'SagaBlackout'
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


# ================================================================ the ice, more of it
def dish_volley(world, name, shots, side, ahead=14.0, out=11.5):
    """A rebel dish turret beside the trench fires bolts up the route on the drum hits `shots` (seconds): one bolt and
    one flash a shot, from its barrel to a point high up the route. The turret stands `ahead` metres ahead of the
    player at the first shot, `out` metres to the side."""
    p = world.p
    first = shots[0]
    root = Node(name)
    gun = root.child(name + 'Gun', at=(side * out, 0, ahead))
    M.ion_dish(gun.child(name + 'GunTurn', rot=euler(y=-90 if side > 0 else 90)), p)
    muzzle = (side * (out - 1.6), 3.0, ahead + 1.0)
    for index, at in enumerate(shots):
        target = (side * (out - 5.0), 11.0 + index % 2, ahead + 34.0)
        bolt = root.child(f'{name}Bolt{index}', at=AWAY)
        bolt.shape(p.amber).tube((0, 0, -2.0), (0, 0, 2.0), .2, sides=5, rot=aim(*(b - a for a, b in zip(muzzle, target))))
        fly(bolt, name + 'Fires', [muzzle, target], [.45], wait=at - first)
        flash = root.child(f'{name}Flash{index}', at=muzzle, scale=.001)
        flash.shape(p.amber).dome((0, 0, 0), (.5, .5, .5), sides=6, bands=2, sweep=180)
        flash.tween(name + 'Fires', [('W', max(.01, at - first)), ('S', TINY, FULL, .04), ('S', FULL, TINY, .12)])
    world.stage(root, name + 'Fires', first, 0, first * SPEED, wake=3.0, until=shots[-1] + 1)


def ion_shot(world, name, at, x=-13.5, ahead=15.0):
    """The ion cannon fires once: a flash at its mouth and a bolt of light up into the sky over the route."""
    p = world.p
    root = Node(name)
    cannon = root.child(name + 'Cannon', at=(x, 0, ahead))
    M.ion_cannon(cannon, p)
    mouth = (x, 7.1, ahead + 3.9)
    from .halo_stage import ray
    beam, off, on = ray(root, name + 'Beam', p, mouth, (x * .2, 34.0, ahead + 32.0), radius=.7)
    beam.tween(name + 'Fires', [('W', .3), ('S', off, on, .08), ('W', .5), ('S', on, off, .4)])
    burst(root, name + 'Flash', name + 'Fires', p, mouth, .28, size=2.0, tongues=0)
    world.stage(root, name + 'Fires', at - .3, 0, (at - .3) * SPEED, wake=4.0, until=at + 3)


def transport_lift(world, name, at, z, x=13.0):
    """A transport rises out of the hangar in the ice cliff on the right and climbs away up the route."""
    p = world.p
    root = Node(name)
    ship = root.child(name + 'Ship', at=AWAY)
    M.transport(ship.child(name + 'Turn', rot=euler(y=-30)), p)
    fly(ship, name + 'Lifts', [(x + 1.0, 3.0, 0.0), (x - 1.0, 7.0, 4.0), (x - 6.0, 15.0, 30.0)], [1.6, 4.0], wait=0.0)
    world.stage(root, name + 'Lifts', at, 0, z, wake=4.0, until=at + 7)


def snowfall(world, start, end):
    """Snow falling round the player through the ice: two layers of flakes in a frame that keeps pace with the player,
    each layer drifting down and starting again."""
    p = world.p
    name = 'SagaSnowfall'
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    fly(ride, name + 'Rides', [(0, 0, 0), (0, 0, SPEED * (end - start))], [end - start])
    import random
    rng = random.Random(7)
    for layer in range(2):
        fall = ride.child(f'{name}Layer{layer}', at=(0, 8.0, 0))
        flakes = fall.shape(p.white)
        for _ in range(70):
            x, y, z = rng.uniform(-9, 9), rng.uniform(0, 8), rng.uniform(-2, 16)
            if abs(x) < 1.2 and y < 2.6 and z < 3:
                continue
            flakes.box((x, y, z), (.05, .05, .05))
        cycle = 2.6
        steps = [('W', layer * cycle / 2)] if layer else []
        steps += [('T', (0, 8.0, 0), (0, -.5, 0), cycle), ('T', (0, -.5, 0), (0, 8.0, 0), .01)] * int((end - start) / cycle)
        fall.tween(name + 'Rides', steps)
    world.stage(root, name + 'Rides', start, 0, start * SPEED, wake=1.0, until=end + 1)


def walker_topple(world, chart, start, circle, falls, x=12.5, ahead=16.0):
    """The second walker strides up the right of the route keeping pace; from `circle` a snow speeder flies circles
    round its legs trailing a cable, the cable winds on, the legs are drawn together and stop; on `falls` it topples
    forward onto its face beside the route, in a burst of snow and fire, and the ground shakes (the trench's guns
    jump, snow jumps off the berms)."""
    p = world.p
    name, beat = 'SagaToppler', chart.unit
    root = Node(name)
    walk = root.child(name + 'Walk', at=AWAY)
    travel = SPEED * (falls - start)
    fly(walk, name + 'Comes', [(x, 0, ahead), (x, 0, ahead + travel)], [falls - start], stay=True)
    body = walk.child(name + 'Body')
    M.walker_body(body, p)
    stride = beat * 4
    walking = circle + 2.0 - start
    for index, ((side, fore), hip) in enumerate(sorted(M.WALKER_HIPS.items())):
        leg = body.child(f'{name}Leg{index}', at=hip)
        M.walker_leg(leg, p, side, fore)
        cycles = int((walking - index * beat) / stride)
        script = ([('W', index * beat)] if index else []) + [('R', (-7, 0, 0), (7, 0, 0), stride * .75), ('R', (7, 0, 0), (-7, 0, 0), stride * .25)] * cycles
        done = (index * beat) + cycles * stride
        script += [('W', max(.01, falls - 1.2 - start - done)), ('R', (-7, 0, 0), (0, 0, side * -9), .8)]      # drawn together by the cable
        leg.tween(name + 'Comes', script)
    # It topples: the body turns forward about the ground under its middle, and lands.
    body.tween(name + 'Comes', [('W', falls - .9 - start), ('R', (0, 0, 0), (25, 0, 0), .5), ('R', (25, 0, 0), (84, 0, 0), .4), ('R', (84, 0, 0), (80, 0, 0), .2)])
    # The snow speeder circles its legs twice, trailing the cable that appears behind it, then breaks away.
    laps, r, h = 2, 5.6, 3.2
    seconds = falls - 1.4 - circle
    speeder = root.child(name + 'Speeder', at=AWAY)
    bank = speeder.child(name + 'SpeederBank', rot=euler(z=-35))
    M.snow_speeder(bank, p)
    points, n = [], 16 * laps
    for k in range(n + 1):
        a = radians(-90 + 360 * laps * k / n)
        zc = ahead + SPEED * (circle - start) + (SPEED * (falls - circle)) * k / n * .9
        points.append((x + r * cos(a) * 1.25, h - .8 * k / n, zc + r * sin(a)))
    steps = [('W', circle - start), ('T', AWAY, points[0], .01)]
    steps += [('T', a, b, seconds / n) for a, b in zip(points, points[1:])]
    steps += [('T', points[-1], (x - 12.0, 9.0, points[-1][2] + 30.0), 1.4), ('T', (x - 12.0, 9.0, points[-1][2] + 30.0), AWAY, .01)]
    speeder.tween(name + 'Comes', steps)
    def laid(q, k):
        """A point of the speeder's path in the walker's own frame, drawn in a little: the cable is wound round it."""
        tk = circle + seconds * k / n
        wz = ahead + SPEED * (tk - start)
        return ((q[0] - x) * .8, q[1], (q[2] - wz) * .8)
    for k, (a, b) in enumerate(zip(points, points[1:])):
        seg = walk.child(f'{name}Cable{k}', scale=.001)
        seg.shape(p.black).tube(laid(a, k), laid(b, k + 1), .05, sides=3)
        seg.tween(name + 'Comes', [('W', circle - start + seconds * (k + 1) / n), ('S', TINY, FULL, .05),
                                   ('W', max(.01, falls - .9 - circle - seconds * (k + 1) / n)), ('S', FULL, TINY, .3)])
    burst(root, name + 'Lands', name + 'Comes', p, (x, 1.0, ahead + travel + 9.0), falls - start, size=4.5, dirt=p.white, debris=2, tongues=4)
    burst(root, name + 'Lands2', name + 'Comes', p, (x - 2.0, .8, ahead + travel + 4.0), falls - start + .15, size=3.2, dirt=p.white, tongues=2)
    world.stage(root, name + 'Comes', start, 0, start * SPEED, wake=2.0, until=falls + 4)
    return ahead + travel + start * SPEED


def ground_shake(world, name, at, ahead=(8.0, 14.0, 20.0)):
    """The ground shakes: snow jumps off the berms either side of the route, in puffs that rise and settle."""
    p = world.p
    root = Node(name)
    for k, z in enumerate(ahead):
        for side in (-1, 1):
            puff = root.child(f'{name}Puff{k}{"L" if side < 0 else "R"}', at=(side * 7.6, .5, z), scale=.001)
            puff.shape(p.white).lathe((0, 0, 0), (0, 1.6, 0), ((0, 1.6), (.6, 2.0), (1, 1.0)), sides=6)
            puff.tween(name + 'Shakes', [('W', .02 + .08 * k), ('S', TINY, (1, .6, 1), .1), ('S', (1, .6, 1), (1.4, .2, 1.4), .6), ('S', (1.4, .2, 1.4), TINY, .1)])
    world.stage(root, name + 'Shakes', at, 0, at * SPEED, wake=2.0, until=at + 2)


# ================================================================ the forest's battle, more of it
def folk_drummers(world, name, at, until, spots):
    """Forest folk beating drums on their platforms and on the ground: each a figure with a drum before it, nodding
    on the beat. `spots` are (x, y, z) in the world; they beat from `at` to `until`."""
    p = world.p
    root = Node(name)
    z0 = spots[0][2]
    beat = .469
    for k, (x, y, z) in enumerate(spots):
        man = root.child(f'{name}Man{k}', at=(x, y, z - z0))
        turn = man.child(f'{name}Man{k}Turn', rot=euler(y=90 if x < 0 else -90))
        M.folk(turn, p, 'up' if k % 2 else 'swing', spear=False)
        turn.shape(p.bark).lathe((0, 0, .45), (0, .5, .45), ((0, .3), (1, .26)), sides=8)
        turn.shape(p.adobe).lathe((0, .5, .45), (0, .53, .45), ((0, .26), (1, .26)), sides=8)
        bob = [('T', (x, y, z - z0), (x, y + .12, z - z0), beat * .3), ('T', (x, y + .12, z - z0), (x, y, z - z0), beat * .7)]
        man.tween(name + 'Beat', [('W', .01 + .05 * k)] + bob * int((until - at) / beat))
    world.stage(root, name + 'Beat', at, 0, z0, wake=3.0, until=until)


def trip_walker(world, name, start, trips, x=-11.5, ahead=24.0):
    """A second scout walker strides up the left; two logs come rolling out of the trees across its path; it trips
    on them and falls on its face, on `trips`."""
    p = world.p
    root = Node(name)
    seconds = trips - start
    pace = SPEED - (ahead - 12.0) / seconds
    walk = root.child(name + 'Walk', at=AWAY)
    z_trip = ahead + pace * seconds
    _fly(walk, name + 'Comes', [(x, 0, ahead), (x, 0, z_trip)], [seconds], stay=True)
    body = walk.child(name + 'Body', at=(0, M.SCOUT_HIP_Y, 0))
    pitch = body.child(name + 'Pitch')
    M.scout_walker(pitch, p)
    stride = .94
    for k in (-1, 1):
        leg = pitch.child(f'{name}Leg{"L" if k < 0 else "R"}')
        M.scout_leg(leg, p, k)
        leg.tween(name + 'Comes', ([('W', stride / 2)] if k > 0 else []) +
                  [('R', (-14, 0, 0), (14, 0, 0), stride * .6), ('R', (14, 0, 0), (-14, 0, 0), stride * .4)] * int(seconds / stride))
    script = [('W', seconds - .1), ('R', (0, 0, 0), (35, 0, 0), .35), ('R', (35, 0, 0), (88, 0, 0), .45), ('R', (88, 0, 0), (82, 0, 0), .2)]
    pitch.tween(name + 'Comes', script)
    script = [('W', seconds + .3), ('T', (0, M.SCOUT_HIP_Y, 0), (0, 1.2, 1.0), .5)]
    body.tween(name + 'Comes', script)
    for k in range(2):
        log = root.child(f'{name}Log{k}', at=AWAY)
        log.shape(p.bark).tube((0, 0, -2.4), (0, 0, 2.4), .55, .5, sides=8, rot=euler(y=90))
        log.shape(p.adobe).lathe((2.4, 0, 0), (2.44, 0, 0), ((0, .5), (1, .5)), sides=8)
        a, b = (x - 9.0, .55, z_trip + .6 + 1.3 * k), (x + .5, .55, z_trip + .6 + 1.3 * k)
        _fly(log, name + 'Comes', [a, b], [1.3], wait=seconds - 1.2 + .15 * k, stay=True)
    burst(root, name + 'Down', name + 'Comes', p, (x, .6, z_trip + 5.0), seconds + .8, size=2.4, dirt=p.land, tongues=2, glow=False)
    world.stage(root, name + 'Comes', start, 0, start * SPEED, wake=2.0, until=max(trips + 5, _past(start * SPEED + z_trip, 6.0) + .5))


def catapult(world, name, at, x=-12.5, ahead=16.0, target=(-7.6, 0.0, 26.0)):
    """The folk's catapult on the left: its arm whips over on `at` and a boulder arcs out onto the troopers' line."""
    p = world.p
    root = Node(name)
    base = root.child(name + 'Base', at=(x, 0, ahead))
    wood = base.shape(p.adobe)
    for side in (-1, 1):
        wood.box((side * .6, .4, 0), (.2, .4, 3.0))
        wood.tube((side * .6, .4, -.4), (side * .3, 2.2, 0), .1, sides=4)
        wood.tube((side * .6, .4, .4), (side * .3, 2.2, 0), .1, sides=4)
    wood.tube((-.6, 2.2, 0), (.6, 2.2, 0), .12, sides=5)
    arm = base.child(name + 'Arm', at=(0, 2.2, 0), rot=euler(x=55))
    arm.shape(p.bark).tube((0, 0, 1.2), (0, 0, -3.2), .13, .1, sides=5)
    arm.shape(p.bark).lathe((0, 0, -3.4), (0, .4, -3.4), ((0, .45), (1, .5)), sides=6)
    arm.tween(name + 'Throws', [('R', (55, 0, 0), (-60, 0, 0), .35), ('W', 1.0), ('R', (-60, 0, 0), (55, 0, 0), 1.5)])
    for k, (fx, fz) in enumerate(((1.4, -.8), (-1.3, .9))):
        crew = base.child(f'{name}Crew{k}', at=(fx, 0, fz))
        M.folk(crew.child(f'{name}Crew{k}Turn', rot=euler(y=90)), p, 'swing' if k else 'up', spear=False)
    rock = root.child(name + 'Rock', at=AWAY)
    rock.shape(p.steel).dome((0, 0, 0), (.6, .5, .6), sides=7, bands=2, sweep=180)
    launch = (x, 2.2 + 3.0, ahead - 1.8)
    top = ((launch[0] + target[0]) / 2, 10.0, (launch[2] + target[2]) / 2)
    fly(rock, name + 'Throws', [launch, top, target], [.6, .6], wait=.2)
    burst(root, name + 'Hits', name + 'Throws', p, target, 1.4, size=2.2, dirt=p.land, debris=2, tongues=3)
    world.stage(root, name + 'Throws', at, 0, at * SPEED, wake=4.0, until=at + 4)


def tumbling_troopers(world, name, at, spots):
    """Troopers (scenery) thrown up and over by a blow at `at`: each stands, then flies and is gone."""
    from . import saga_crowd as K
    p = world.p
    root = Node(name)
    z0 = spots[0][2]
    for k, (x, y, z) in enumerate(spots):
        man = root.child(f'{name}Man{k}', at=(x, y, z - z0))
        spin = man.child(f'{name}Man{k}Spin', rot=euler(y=70 + 40 * k))
        K.trooper_figure(spin, p, 'aim' if k % 2 else 'look')
        out = (x - 1.5 - k * .5, 2.4 + k * .4, z - z0 + 1.5)
        down = (x - 3.0 - k * .6, .2, z - z0 + 2.8)
        script = [('W', .02 + .05 * k), ('T', (x, y, z - z0), out, .3), ('T', out, down, .3), ('S', FULL, TINY, .2)]
        man.tween(name + 'Thrown', script)
        script = [('W', .02 + .05 * k), ('R', (0, 70 + 40 * k, 0), (160, 70 + 40 * k, 60), .6)]
        spin.tween(name + 'Thrown', script)
    world.stage(root, name + 'Thrown', at, 0, z0, wake=4.0, until=max(at + 2, _past(max(z for _, _, z in spots), 5.0) + .5))


# ================================================================ the finale
def fireworks(world, name, times, ahead=20.0):
    """Bursts of light high over the forest ahead, one on each of `times`."""
    p = world.p
    root = Node(name)
    first = times[0]
    for k, at in enumerate(times):
        x = (-6.0, 5.0, -2.0, 7.0, -8.0, 2.0)[k % 6]
        spot = (x, 9.5 + 1.5 * (k % 3), ahead + 3.0 * k)
        star = root.child(f'{name}Star{k}', at=spot, scale=.001)
        mat = (p.amber, p.pale, p.cyan, p.ember)[k % 4]
        for turn in range(8):
            a = radians(turn * 45)
            star.shape(mat).tube((0, 0, 0), (3.2 * cos(a), 3.2 * sin(a), 0), .16, .02, sides=4)
        star.shape(mat).dome((0, 0, 0), (.5, .5, .5), sides=6, bands=2, sweep=180)
        signal = name + 'Goes' if k == 0 else f'{name}Goes{k}'           # one event a star: no script waits
        star.tween(signal, [('S', TINY, FULL, .15), ('S', FULL, (1.5, 1.5, 1.5), .6), ('S', (1.5, 1.5, 1.5), TINY, .3)])
        if k:
            world.events.append((round(at, 4), signal))
    world.stage(root, name + 'Goes', first, 0, first * SPEED, wake=2.0, until=times[-1] + 2)


def formation(world, name, at, high=9.0, speed=14.0, behind=10.0):
    """Three rebel fighters in a V overtake overhead from behind and climb away ahead, level with the player at
    `at`: one script of two legs, 2.4 s, no waits, ending at rest."""
    p = world.p
    root = Node(name)
    lead = behind / (speed - SPEED)
    leg = 1.2
    z0 = -behind * speed / (speed - SPEED)
    z1, z2 = z0 + speed * leg, z0 + speed * 2 * leg
    for k, (dx, dz) in enumerate(((0.0, 0.0), (-2.6, -2.2), (2.6, -2.2))):
        run = root.child(f'{name}Run{k}', at=AWAY)
        M.snow_speeder(run.child(f'{name}Bank{k}', rot=euler(x=-6)), p)
        a, b, c = (dx, high, z0 + dz), (dx * 1.2, high + .5, z1 + dz), (dx * 1.5, high + 4.0, z2 + dz)
        run.tween(name + 'Comes', [('T', AWAY, a, .01), ('T', a, b, leg), ('T', b, c, leg), ('T', c, AWAY, .01)])
    world.stage(root, name + 'Comes', at - lead, 0, at * SPEED, wake=2.5, until=at + 4)


def cheering_folk(world, name, at, spots):
    """The folk on the platforms throw up their arms and jump as the bunker goes and the station bursts."""
    p = world.p
    root = Node(name)
    z0 = spots[0][2]
    for k, (x, y, z) in enumerate(spots):
        man = root.child(f'{name}Man{k}', at=(x, y, z - z0))
        M.folk(man.child(f'{name}Man{k}Turn', rot=euler(y=90 if x < 0 else -90)), p, 'up', spear=k % 2 == 0)
        hop = [('T', (x, y, z - z0), (x, y + .5, z - z0), .18), ('T', (x, y + .5, z - z0), (x, y, z - z0), .22)]
        man.tween(name + 'Cheers', [('W', .01 + .07 * k)] + hop * 4)
    world.stage(root, name + 'Cheers', at, 0, z0, wake=6.0, until=at + 4)


def dish_falls(world, name, at, x, z, high=11.0, dark=None):
    """The bunker's dish on its mast topples off the ridge as the bunker goes."""
    p = world.p
    root = Node(name)
    mast = root.child(name + 'Mast', at=(x, 0, 0))
    mast.shape(p.steel).tube((0, 0, 0), (0, high, 0), .18, .12, sides=6)
    mast.shape(p.steel).lathe((0, high, 0), (-.8, high + 1.0, 0), ((0, .2), (1, 1.8)), sides=8)
    mast.shape(p.ember).box((0, high + .2, 0), (.2, .2, .2))
    script = [('W', .5), ('R', (0, 0, 0), (0, 0, 20), .5), ('R', (0, 0, 20), (0, 0, 88), .8)]
    mast.tween(name + 'Falls', script)     # up again in the dark
    world.stage(root, name + 'Falls', at, 0, z, wake=4.0, until=max(at + 4, (dark or 0) + .5))


# ================================================================ the ice's set piece: the walker brought down
FALL_BELLY = 1.83          # the belly's middle above the snow once it has fallen
FALL_PITCH = 8.0           # degrees nose-down it lies at, its rear held up on its bent rear legs
KEEL_LOW = 1.555           # the underside of the keel over the lane: just over the shallow bar's underside (1.525)


def walker_fall(world, chart, start, circle, falls, under):
    """The second walker, brought down across the lane. It strides in from the right, turned across the route; from
    `circle` a pair of snow speeders fly circles round its legs trailing a bright cable that winds round them; the legs
    are drawn together and stop; then the front knees buckle, the body pitches forward and down, the head and neck hit
    the snow on the left of the lane first (on `falls`, the loudest bar), the body follows and settles with its rear
    held up on its bent rear legs: lying across the lane, its belly over it, the player runs under it on `under`
    (a shallow bar rises under the keel there). Its middle comes to rest over the lane at z = 3 * under + 0.5."""
    p = world.p
    name, beat = 'SagaFaller', chart.unit
    zc = under * SPEED + .5
    root = Node(name)
    stop = circle - .4
    walk = root.child(name + 'Walk', at=AWAY)
    walk.tween(name + 'Comes', [('T', AWAY, (34.0, 0, zc), .01), ('T', (34.0, 0, zc), (2.0, 0, zc), stop - start - .01),
                                ('W', falls - 1.6 - stop), ('T', (2.0, 0, zc), (0.0, 0, zc), 1.6)])
    turn = walk.child(name + 'Turn', rot=euler(y=-90))
    pivot = turn.child(name + 'Pivot', at=(0, M.WALKER_BELLY, 0))
    b0 = M.WALKER_BELLY
    t0 = falls - 2.2 - start
    pivot.tween(name + 'Comes', [('W', t0), ('T', (0, b0, 0), (0, 6.6, 0), .9), ('T', (0, 6.6, 0), (0, 3.2, 0), 1.3),
                                 ('T', (0, 3.2, 0), (0, FALL_BELLY, 0), .6)])
    pitch = pivot.child(name + 'Pitch')
    pitch.tween(name + 'Comes', [('W', t0), ('R', (0, 0, 0), (14, 0, 0), .9), ('R', (14, 0, 0), (26, 0, 0), 1.3),
                                 ('R', (26, 0, 0), (FALL_PITCH, 0, 0), .6)])
    body = pitch.child(name + 'Body', at=(0, -b0, 0))
    M.walker_body(body, p)
    stride = beat * 4
    walking = stop - start
    for index, ((side, fore), hip) in enumerate(sorted(M.WALKER_HIPS.items())):
        leg = body.child(f'{name}Leg{index}', at=hip)
        shin = M.walker_jointed_leg(leg, p, side, fore)
        cycles = max(0, int((walking - index * beat) / stride))
        script = ([('W', index * beat)] if index else []) + [('R', (-7, 0, 0), (7, 0, 0), stride * .75), ('R', (7, 0, 0), (-7, 0, 0), stride * .25)] * cycles
        clock = index * beat + cycles * stride
        script.append(('W', max(.01, t0 - clock)))
        if fore > 0:     # the front legs: the knees buckle, the thighs fold forward, the shins back under
            script += [('R', (-7, 0, 0), (-35, 0, 0), .9), ('R', (-35, 0, 0), (-72, 0, 0), 1.3), ('R', (-72, 0, 0), (-74, 0, 0), .6)]
            knee = [('W', t0), ('R', (0, 0, 0), (70, 0, 0), .9), ('R', (70, 0, 0), (150, 0, 0), 1.3), ('R', (150, 0, 0), (160, 0, 0), .6)]
        else:            # the rear legs: bent under the hunched rear
            script += [('R', (-7, 0, 0), (10, 0, 0), .9), ('R', (10, 0, 0), (45, 0, 0), 1.3), ('R', (45, 0, 0), (55, 0, 0), .6)]
            knee = [('W', t0), ('R', (0, 0, 0), (-30, 0, 0), .9), ('R', (-30, 0, 0), (-110, 0, 0), 1.3), ('R', (-110, 0, 0), (-128, 0, 0), .6)]
        leg.tween(name + 'Comes', script)
        shin.tween(name + 'Comes', knee)
    # The keel over the lane, level, where the shallow bar rises: it comes with the body as it settles.
    keel = walk.child(name + 'Keel', at=(0, 0, 0), scale=.001)
    keel.shape(p.steel).box((0, (KEEL_LOW + 2.25) / 2, 0), (4.4, 2.25 - KEEL_LOW, .75))
    keel.shape(p.amber).box((0, KEEL_LOW + .05, -.381), (3.6, .06, .012))
    for x in (-1.625, 1.625):                                   # stanchions torn from its belly where the bar's posts collide
        keel.shape(p.steel).box((x, KEEL_LOW / 2, 0), (.75, KEEL_LOW, .75))
        keel.shape(p.amber).box((x, .3, -.381), (.75, .1, .012))
    keel.tween(name + 'Comes', [('W', falls + .55 - start), ('S', TINY, FULL, .05)])
    # Two speeders circle its legs, one after the other, and the cable winds on behind them, bright.
    r, laps = 7.6, 1.5
    seconds = falls - 2.4 - circle
    n = 24
    for k in range(2):
        ship = root.child(f'{name}Speeder{k}', at=AWAY)
        bank = ship.child(f'{name}Speeder{k}Bank', rot=euler(z=-40))
        M.snow_speeder(bank, p)
        lag = .5 * k
        points = []
        for i in range(n + 1):
            a = radians(-150 + 360 * laps * i / n)
            points.append((2.0 + r * sin(a), 4.2 - 1.2 * i / n + .6 * k, zc + r * cos(a)))
        steps = [('W', circle - start + lag), ('T', AWAY, points[0], .01)]
        steps += [('T', a, b, seconds / n) for a, b in zip(points, points[1:])]
        out = (-20.0, 10.0, zc + 30.0)
        steps += [('T', points[-1], out, 1.4), ('T', out, AWAY, .01)]
        ship.tween(name + 'Comes', steps)
    for i in range(n):
        a0, a1 = radians(-150 + 360 * laps * i / n), radians(-150 + 360 * laps * (i + 1) / n)
        rr = 6.4
        seg = walk.child(f'{name}Cable{i}', scale=.001)
        seg.shape(p.pale).tube(((rr * sin(a0)), 3.4 - .8 * i / n, rr * cos(a0)), ((rr * sin(a1)), 3.4 - .8 * (i + 1) / n, rr * cos(a1)), .12, sides=4)
        appear = circle - start + seconds * (i + 1) / n
        seg.tween(name + 'Comes', [('W', appear), ('S', TINY, FULL, .05), ('W', max(.01, falls - 2.2 - start - appear)), ('S', FULL, TINY, .2)])
    # The head hits the snow, then the body.
    burst(root, name + 'Head', name + 'Comes', p, (-9.5, .6, zc), falls - start, size=3.6, dirt=p.white, debris=2, tongues=3)
    burst(root, name + 'Body', name + 'Comes', p, (3.0, .6, zc - 3.0), falls + .5 - start, size=3.0, dirt=p.white, tongues=2, glow=False)
    burst(root, name + 'Rear', name + 'Comes', p, (6.0, .6, zc + 3.5), falls + .6 - start, size=2.6, dirt=p.white, tongues=0, glow=False)
    world.stage(root, name + 'Comes', start, 0, 0.0, wake=2.0, until=under + 3)
