"""What moves in the level `rapture`: each set piece is a function that stages animated props on the World
(rapture_places.World.stage), fired by events at the times rapture.plan gives.

A moving part rests far under the ground (AWAY) or shrunk to nothing until its event, and every tweened node has a
name of its own. Things that keep pace with the player are tweened along +z at 3 m/s.

Restarts (docs/worlds.md, "Set pieces must survive a restart"): the headset's recording showed that a step that
comes straight on an event lands on its moment and a step after a wait inside a script does not. So every visible
change here is its own event at its own song time, carried by a node of its own (one tween and one receiver to a
node: a part that changes twice is two nested nodes), with no wait before its visible step; a switch is a constant
value. A one-shot change that must not show on a replay (docs/worlds.md, "Set pieces must survive a replay") is put
back by `restore=` only after its visible step and only once the player is past it or it is out of view (where the
restart check finds nothing, as worlds.md allows). A prop rests in the state that tells the truth if its event never
comes (the guardian's lintel rests down on its bar; lamps, doors and curtains are only scenery). Long continuous
motions with no wait in them (a whale, a train's leg, the giant's ride) are left long; they play far from the start.
"""
from math import cos, radians, sin

from ..modelkit import Node, euler
from . import rapture_guardian as G, rapture_heart as H, rapture_interiors as I, rapture_models as M
from .rapture_palette import AWAY, FULL, SPEED, TINY
from .rapture_places import HALL, TUBE


# ---------------------------------------------------------------- helpers (as the level `halo` has them)
def fly(node, signal, points, times, stay=False):
    """Move a node that rests at AWAY along `points`, one leg per entry of `times`, straight on its event (no wait);
    it returns to AWAY unless `stay`."""
    steps = [('T', AWAY, points[0], .01)]
    steps += [('T', a, b, max(.01, s)) for a, b, s in zip(points, points[1:], times)]
    if not stay:
        steps.append(('T', points[-1], AWAY, .01))
    node.tween(signal, steps)
    return node


def cue(world, at, signal):
    """An event of its own at song time `at` (the receivers that listen for `signal` start their scripts then)."""
    world.events.append((round(at, 4), signal))


def switch(node, world, signal, at, value):
    """Set the node's scale to `value` on its own event at `at`: a constant (a 0.01 s step whose start and end are the
    same), right however late or often it lands."""
    node.tween(signal, [('S', value, value, .01)])
    cue(world, at, signal)
    return node


def wrap(parent, node, name):
    """Insert a node of its own between `parent` and `node`, at `node`'s place (which moves to the new node), so that
    a part that changes twice carries each change on a node of its own; the new node's own changes compose with it."""
    index = parent.children.index(node)
    outer = Node(name, at=node.at)
    node.at = (0, 0, 0)
    outer.add(node)
    parent.children[index] = outer
    return outer


def parent_of(root, node):
    """The node in `root`'s tree that holds `node` as a child."""
    stack = [root]
    while stack:
        here = stack.pop()
        if node in here.children:
            return here
        stack.extend(here.children)
    raise ValueError(node.name)


def pulses(world, root, node, name, moments):
    """A part that changes again and again (a flash on each of many beats): each change a node of its own, nested
    round `node` so their scales compose, on an event of its own. `moments` are (song seconds, steps) with each list
    of steps short (a flash out and back), started straight on its event."""
    parent = parent_of(root, node)
    for k, (at, steps) in enumerate(moments):
        outer = wrap(parent, node, f'{name}P{k}')
        outer.tween(f'{name}P{k}', steps)
        cue(world, at, f'{name}P{k}')
        parent = outer


def after(script, fired, when, least=.05):
    """Seconds `Node.tween(..., restore=)` waits after `script` (fired at `fired` s) so that the put-back to rest
    falls at `when` (or straight after the script, if that is later): behind the player, after the visible step."""
    return max(least, when - fired - sum(step[1] if step[0] == 'W' else step[3] for step in script))


def back(node, world, signal, at, script, when):
    """`node.tween` straight on its own event at `at`, put back to rest at `when` (behind the player)."""
    node.tween(signal, script, restore=after(script, at, when))
    cue(world, at, signal)
    return node


def past(z, margin=6.0):
    """The moment the player is `margin` metres past `z`."""
    return (z + margin) / SPEED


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


# ---------------------------------------------------------------- entrances: where an enemy comes from
def _entrance(world, name, appears, x, z, path, kind, until=None):
    """A citizen figure that moves along `path` ((x, y, z) offsets from its spot, ending at (0, 0, 0)) in the
    seconds given, arriving on its spot as the enemy appears there, and is gone on that second (the enemy takes its
    place). It rests far under the floor and goes back there, so a replay starts clean."""
    from ..modelkit import yaw_to
    from . import rapture_crowd as C
    root = Node(name)
    walk = root.child(name + 'Walk', at=AWAY)
    dx, dz = -path[-2][0][0], -path[-2][0][2]
    body = walk.child(name + 'Body', rot=euler(y=yaw_to(dx, dz) if abs(dx) + abs(dz) > .01 else 180))
    C.splicer(body, world.p, kind)
    points = [step[0] for step in path]
    seconds = sum(step[1] for step in path[:-1])
    steps = [('T', AWAY, points[0], .01)] + [('T', a, b, s) for (a, s), (b, _) in zip(path, path[1:])]
    steps += [('T', (0, 0, 0), AWAY, .01)]
    walk.tween(name + 'Goes', steps)
    world.stage(root, name + 'Goes', appears - seconds - .02, x, z, wake=3.0, until=until if until is not None else appears + 2)


def steps_out(world, index, appears, x, z, start, kind='thug', seconds=.8):
    """A citizen steps out from behind cover (`start`: (dx, dz) from its spot, where the cover hides it) onto its
    spot, and becomes the enemy there on its second (docs/layout.md, "How enemies enter": A and C)."""
    path = [((start[0], 0.0, start[1]), seconds), ((0.0, 0.0, 0.0), 0.0)]
    _entrance(world, f'RaptureStepOut{index}', appears, x, z, path, kind)


def climbs_over(world, index, appears, x, z, side=-1, kind='thug'):
    """A citizen climbs up out of the pit over the rail on its own side (`side` -1: the left) and steps onto its spot."""
    edge = (side * 1.2, 0.0, .3)
    path = [((side * 1.9, -1.9, .6), .55), ((side * 1.5, .25, .4), .25), (edge, .3), ((0.0, 0.0, 0.0), 0.0)]
    _entrance(world, f'RaptureClimb{index}', appears, x, z, path, kind)


def drops_down(world, index, appears, x, z, y=4.0, kind='thug'):
    """A citizen jumps down from the bridge or gallery overhead (`y` up) and lands on its spot (layout H)."""
    path = [((0.0, y, .6), .1), ((0.0, y - .4, .4), .35), ((0.0, 0.0, 0.0), 0.0)]
    _entrance(world, f'RaptureDrop{index}', appears, x, z, path, kind)


# ---------------------------------------------------------------- 1. the lighthouse
def lighthouse_lights(world, at, z0, z1, half, name='RaptureLighthouseLamps', y=5.2, early=4.0):
    """The lamps of a hall come on pair by pair along its walls, from the far end, on a hit: each pair on an event of
    its own, a constant switch, put back once the player is past. A hit sooner than `early` seconds into the song (the
    lighthouse's, at 2.1 s, while the picture is still fading in) finds them already lit: a restart's left-over steps
    would land there."""
    p = world.p
    root = Node(name)
    k = 0
    z = z1 - 4.0
    while z > z0:
        for side in (-1, 1):
            lamp = root.child(f'{name}{k}', at=(side * (half - .2), y, z - z0), scale=FULL if at < early else TINY)
            lamp.shape(p.pale).dome((0, 0, 0), (.25, .35, .25), sides=6, bands=2, sweep=180)
            lamp.shape(p.amber).box((0, -.4, 0), (.08, .6, .5))
            if at >= early:
                lamp.tween(f'{name}On{k // 2}', [('S', FULL, FULL, .01)], restore=after([('S', 0, 0, .01)], at + .01 + (k // 2) * .18, past(z1)))
            k += 1
        if at >= early:
            cue(world, at + .01 + (k // 2 - 1) * .18, f'{name}On{k // 2 - 1}')
        z -= 8.0
    world.stage(root, None, at, 0, z0, wake=2.0, until=max(at + 12 + (z1 - z0) / SPEED, past(z1) + 1))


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


def bubbles(world, start, end, every=16.0, first=66.0, count=9, gap=.8):
    """Columns of bubbles rising outside the glass, side to side: each bubble rises once on an event of its own, one
    after another while the player comes up to the column. None nearer the start than `first` metres: a rise cut short
    by a restart then plays on out of view."""
    p = world.p
    z, index = max(start + 9.0, first), 0
    while z < end - 4:
        side = -1 if index % 2 else 1
        name = f'RaptureBubbles{index}'
        root = Node(name)
        at = max(1.5, (z - 22.0) / SPEED)
        for k in range(count):
            b = root.child(f'{name}B{k}', at=(0, -6.0, 0))
            b.shape(p.pale).dome((0, 0, 0), (.16 + .05 * (k % 2), .16 + .05 * (k % 2), .16), sides=6, bands=2, sweep=180)
            top = (.3 * sin(k), 14.0, .2 * cos(k))
            b.tween(f'{name}Rises{k}', [('T', (0, -6.0, 0), top, 3.2), ('T', top, (0, -6.0, 0), .01)])
            cue(world, at + k * gap, f'{name}Rises{k}')
        world.stage(root, None, at, side * (TUBE + 1.6 + (index % 3) * .8), z, wake=1.0, until=at + count * gap + 4.0)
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
    tower from the nearest, on the drop's beats: each tower on an event of its own, a constant switch."""
    p = world.p
    for order, (side, out, z, index, high, wide, sign, variant) in enumerate(sorted(staged, key=lambda s: s[2])):
        name = f'RaptureTowerLit{index}'
        root = Node(name)
        lit = root.child(name + 'Lit', scale=TINY)
        M.tower(root, p, high=high, wide=wide, sign=sign, variant=variant, lit=lit)
        back(lit, world, name + 'On', at + .01 + order * beat * .5, [('S', FULL, FULL, .01)], past(z, 10.0))
        world.models[root.name] = root
        from . import placement
        world.active.append((placement(root.name, side * out, 0, z, 0 if side < 0 else 180), max(0.0, at - 25.0), max(at + 30.0, past(z, 10.0) + 1)))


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


def tube_trains(world, start, end, links, legs=6, seconds=6.0):
    """Little lit cars running along the glass tubes high over the gallery, back and forth: each crossing is a car of
    its own on an event of its own (no loop: a crossing cut short by a restart ends out of view)."""
    p = world.p
    for k, (z, high) in enumerate(links):
        name = f'RaptureTrain{k}'
        root = Node(name)
        at = max(1.5, (z - 40.0) / SPEED)
        a, b = (-24.0, high - .6, 0), (24.0, high - .6, 0)
        for j in range(legs):
            car = root.child(f'{name}Car{j}', at=AWAY)
            M.tube_train(car, p)
            fly(car, f'{name}Runs{j}', [a, b] if j % 2 == 0 else [b, a], [seconds])
            cue(world, at + j * seconds, f'{name}Runs{j}')
        world.stage(root, None, at, 0, z, wake=1.0, until=at + legs * seconds + 1)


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
    """The bathysphere comes down into its cradle in the bulkhead across the lane on `lands`, and its door swings open
    toward the player on `opens` (an event of its own); the player walks through it into the welcome hall. Both end
    in their final pose until the player has walked through, and are put back behind them."""
    p = world.p
    name = 'RaptureBathyDock'
    root = Node(name)
    sink = root.child(name + 'Sink', at=AWAY)
    door = M.bathysphere(sink, p, open_through=True)
    gone = past(z)                                          # the player has walked through it: put back, out of sight
    script = [('T', AWAY, (0, 18.0, 0), .01), ('T', (0, 18.0, 0), (0, .6, 0), 2.6), ('T', (0, .6, 0), (0, 0, 0), .4)]
    sink.tween(name + 'Lands', script, restore=after(script, lands, gone))
    back(door, world, name + 'Opens', opens, [('R', (0, 0, 0), (0, 105, 0), 1.0)], gone)
    world.stage(root, name + 'Lands', lands, 0, z, wake=3.0, until=past(z) + 1)


# ---------------------------------------------------------------- 2. the halls
def welcome_sign(world, z, start, flickers, dies, relights):
    """The neon of welcome over the far end of the hall: it stutters now and then (each stutter, out and back within
    a fifth of a second, on a node and an event of its own) and dies when the drums stop (a constant switch). It
    stays dark: the player is under it then, and past it before the drums come back (`relights`)."""
    p = world.p
    name = 'RaptureWelcomeSign'
    root = Node(name)
    lit = I.welcome_sign(root, p)
    parent = root
    for k, at in enumerate(flickers):
        node = wrap(parent, lit, f'{name}Stutter{k}')
        node.tween(f'{name}Stutters{k}', [('S', FULL, TINY, .02), ('W', .12), ('S', TINY, FULL, .02)])
        cue(world, at, f'{name}Stutters{k}')
        parent = node
    dark = wrap(parent, lit, name + 'Dies')
    back(dark, world, name + 'Dies', dies, [('S', TINY, TINY, .01)], relights)
    world.stage(root, None, start, 0, z, wake=6.0, until=relights + 3, y=7.6)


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
        script = [('T', (side * .55, y + .02, 0), (side * 1.9, y + .02, 0), .3)]
        leaf.tween(name + 'Opens', script, restore=after(script, appears - .5, past(z, 3.0)))
    world.stage(root, name + 'Opens', appears - .5, x, z, wake=6.0, until=max(appears + 7.5, past(z, 3.0) + 1))


def shop_door(world, index, appears, x, z):
    """A shop door behind a citizen who steps out of it: the leaf slides aside and warm light spills out."""
    p = world.p
    side = 1 if x > 0 else -1
    name = f'RaptureShopDoor{index}'
    root = Node(name)
    leaf = root.child(name + 'Leaf', at=(side * (HALL - .08), 1.4, 0))
    leaf.shape(p.navy).box((0, 0, 0), (.06, 2.7, 1.3))
    leaf.shape(p.brass).box((-side * .04, 0, 0), (.02, .08, 1.2))
    gone = past(z, 4.0)
    script = [('T', (side * (HALL - .08), 1.4, 0), (side * (HALL - .08), 1.4, 1.3), .35)]
    leaf.tween(name + 'Opens', script, restore=after(script, appears - .5, gone))
    glow = root.child(name + 'Glow', at=(side * (HALL - .1), 1.4, 0), scale=TINY)
    glow.shape(p.amber).box((0, 0, 0), (.04, 2.6, 1.2))
    script = [('S', TINY, FULL, .2)]
    glow.tween(name + 'Opens', script, restore=after(script, appears - .5, gone))
    world.stage(root, name + 'Opens', appears - .5, 0, z, wake=6.0, until=max(appears + 7.5, gone + 1))


def turret_ticks(world, x, z, ticks, start):
    """The security turret on the arcade's wall swings its guns across the arcade a notch on every other kick,
    ticking back and forth: each notch a node of its own (nested at the swivel, so their turns add up) on an event of
    its own."""
    p = world.p
    name = 'RaptureTurret'
    root = Node(name)
    swivel = I.wall_turret(root, p)
    parent, angle, way = root, 0.0, 1
    for k, at in enumerate(ticks[::2]):
        if abs(angle + way * 14.0) > 42:
            way = -way
        notch = wrap(parent, swivel, f'{name}Notch{k}')
        back(notch, world, f'{name}Ticks{k}', at, [('R', (0, 0, 0), (0, way * 14.0, 0), .08)], max(ticks[-1] + .3, past(z)))
        angle += way * 14.0
        parent = notch
    gone = max(ticks[-1] + .3, past(z))
    world.stage(root, None, start, x, z, wake=8.0, until=gone + 1, yaw=0 if x < 0 else 180)


def water_sheets(world, start, end, until):
    """Water sheeting down the panes of the glass tunnel either side: strips of light that run down again and again,
    each strip from an event of its own (a continuous run, no wait in it)."""
    p = world.p
    index = 0
    z = start + 3.0
    while z < end - 2:
        for side in (-1, 1):
            name = f'RaptureSheet{index}'
            root = Node(name)
            at = max(1.5, (z - 26.0) / SPEED)
            for k in range(3):
                strip = root.child(f'{name}S{k}', at=(side * (HALL + .2), 9.0, (k - 1) * 2.2))
                strip.shape(p.neon_teal).box((0, 0, 0), (.04, 1.6, .25))
                strip.shape(p.pale).box((0, -.7, 0), (.05, .2, .3))
                run = [('T', (side * (HALL + .2), 8.5, (k - 1) * 2.2), (side * (HALL + .2 - .8), .6, (k - 1) * 2.2 + .3), 1.3)]
                back(strip, world, f'{name}Runs{k}', at + .01 + k * .4, run * 8, past(z + 2.2))
            world.stage(root, None, at, 0, z, wake=1.0, until=max(at + 12.5, past(z + 2.2) + 1))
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
    bar's z.

    Each move is on its own event (Walks, Turns, Charge, Hits, Dust) and its own node, with no wait before it. The
    lintel rests DOWN on its bar (the truth if every event were lost): an outer node lifts it on `walk_from` (a
    constant) and an inner one drops it on the hit, so it is down on its bar whatever a restart leaves."""
    from ..obstacle_shells import UNDERSIDE
    p = world.p
    name = 'RaptureGuardian'
    g = G.guardian(name, p)
    root = g.root
    # The walking frame: the guardian's body, head, arm and walking leg move with it.
    walk = Node(name + 'Walk', at=AWAY)
    lunge = walk.child(name + 'Lunge')
    turn = lunge.child(name + 'Turn', rot=euler(y=180))
    for part in (g.body, g.head, g.arm, g.front_leg):
        turn.add(part)
    root.children = [walk]
    start = (6.4, 0, 4.0)
    stop = (5.8, 0, -1.8)
    rammed = (3.7, 0, .9)                   # beside the right pier, facing it (and the lane)
    t0 = walk_from
    hit = charge + .45
    walk.tween(name + 'Walks', [('T', AWAY, start, .01), ('T', start, stop, turns - t0)])
    lunge.tween(name + 'Charges', [('T', (0, 0, 0), tuple(r - s for r, s in zip(rammed, stop)), .5)])
    turn.tween(name + 'Charges', [('R', (0, 180, 0), (0, 250, 0), .45)])
    g.head.tween(name + 'Turns', [('R', (0, 0, 0), (8, 22, 0), .6)])
    g.calm.tween(name + 'Turns', [('S', TINY, TINY, .01)])
    g.angry.tween(name + 'Turns', [('S', FULL, FULL, .01)])
    raise_arm = wrap(turn, g.arm, name + 'ArmUp')                  # the drill comes up on the turn ...
    raise_arm.tween(name + 'Turns', [('R', (0, 0, 0), (-59, 0, 0), .5)])
    g.arm.tween(name + 'Charges', [('R', (24, 0, 0), (69, 0, 0), .2), ('R', (69, 0, 0), (9, 0, 0), .6)])   # ... thrusts and rises on the charge
    g.sparks.tween(name + 'Hits', [('S', TINY, FULL, .05), ('W', .5), ('S', FULL, TINY, .1)])
    spin = [('R', (0, 0, 0), (0, 0, 120), .1), ('R', (0, 0, 120), (0, 0, 240), .1), ('R', (0, 0, 240), (0, 0, 360), .1)]
    g.bit.tween(name + 'Turns', spin * int((leaves - turns) / .3))
    # The lintel: a deco beam across the lane under the ceiling; rammed, it drops onto the piers and bounces once.
    low = UNDERSIDE['LimboShort']
    down = (0, low + .375, 0)
    lift = 8.3 - down[1]
    raised = root.child(name + 'LintelUp')                         # rests at 0 (the beam down); lifted on Walks
    gone = past(z_bar, 6.0)                                         # the player is past the bar: both back to 0, the beam down
    script = [('T', (0, lift, 0), (0, lift, 0), .01)]
    raised.tween(name + 'Walks', script, restore=after(script, walk_from, gone))
    drop = raised.child(name + 'LintelDrop')                       # rests at 0; drops the lift on the hit
    script = [('T', (0, 0, 0), (0, -lift, 0), .32), ('T', (0, -lift, 0), (0, .25 - lift, 0), .08), ('T', (0, .25 - lift, 0), (0, -lift, 0), .1)]
    drop.tween(name + 'Hits', script, restore=after(script, hit, gone))
    beam = drop.child(name + 'Lintel', at=down)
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
    dust = root.child(name + 'Dust', at=(0, .2, 0), scale=TINY)
    for x in (-1.625, 1.625):
        dust.shape(p.bone).dome((x, 0, 0), (.9, .5, .9), sides=6, bands=2, sweep=180)
    dust.tween(name + 'Dust', [('S', TINY, FULL, .1), ('S', FULL, (1.4, .3, 1.4), .6), ('S', (1.4, .3, 1.4), TINY, .1)])
    world.stage(root, None, walk_from, 0, z_bar, wake=4.0, until=max(leaves, past(z_bar, 6.0) + 1))
    for at, signal in ((walk_from, 'Walks'), (turns, 'Turns'), (charge, 'Charges'), (hit, 'Hits'), (hit + .32, 'Dust')):
        cue(world, at, name + signal)
    # The girl: beside it, then she runs back to the doorway and is gone (one continuous walk, no wait).
    girl = Node(name + 'Girl')
    small = girl.child(name + 'GirlWalk', at=AWAY)
    G.girl(small, p)
    small.rot = euler(y=180)
    a, b = (7.2, 0, 2.6), (6.9, 0, -3.4)
    door = (8.6, 0, 1.0)
    script = [('T', AWAY, a, .01), ('T', a, b, turns - t0), ('T', b, door, 1.0), ('S', FULL, TINY, .1)]
    small.tween(name + 'GirlWalks', script, restore=after(script, walk_from, past(z_bar, 6.0)))
    world.stage(girl, name + 'GirlWalks', walk_from, 0, z_bar, wake=4.0, until=max(turns + 3, past(z_bar, 6.0) + 1))


# ---------------------------------------------------------------- 2. the flood
def flood(world, z0, z1, cracks, jets, surge):
    """The glass tunnel gives way: cracks web across its panes on the snares, water jets in through them (each on an
    event of its own), and on `surge` the sea comes in behind the player and fills the tunnel."""
    p = world.p
    for index, at in enumerate(cracks):
        side = -1 if index % 2 else 1
        name = f'RaptureCrack{index}'
        root = Node(name)
        web = root.child(name + 'Web', at=(side * (HALL - .2), 5.0 + (index % 3) * 1.2, 0), rot=euler(y=90 * side), scale=TINY)
        H.crack_web(web, p, seed=index, size=1.4)
        z = min(at * SPEED + 11.0 + (index % 2) * 3.0, z1 - 1.0)
        script = [('S', TINY, (.5, .5, .5), .06), ('S', (.5, .5, .5), FULL, .5)]
        web.tween(name + 'Spreads', script, restore=after(script, at, past(z)))
        world.stage(root, name + 'Spreads', at, 0, z, wake=3.0, until=max(at + 6, past(z) + 1))
        if index < len(jets):
            jet = root.child(name + 'Jet', at=(side * (HALL - .2), 5.0 + (index % 3) * 1.2, 0), rot=euler(z=side * 75), scale=TINY)
            jet.shape(p.neon_teal).tube((0, 0, 0), (0, -4.5, 0), .2, .45, sides=5)
            jet.shape(p.pale).tube((0, 0, 0), (0, -3.0, 0), .08, .2, sides=4)
            back(jet, world, name + 'Jets', max(at + .01, jets[index]), [('S', TINY, FULL, .12)], past(z))
    name = 'RaptureSurge'
    root = Node(name)
    water = root.child(name + 'Water', at=(0, -6.5, 0))
    water.shape(p.neon_teal).box((0, 3.0, 0), (HALL * 2, 6.0, 6.0))
    water.shape(p.pale).box((0, 6.02, 0), (HALL * 2, .06, 6.0))
    script = [('T', (0, -6.5, 0), (0, -.5, 0), 1.4)]
    water.tween(name + 'Rises', script, restore=after(script, surge, surge + 2.4))
    world.stage(root, name + 'Rises', surge, 0, surge * SPEED - 8.0, wake=2.0, until=surge + 3)


# ---------------------------------------------------------------- 3. the core and the giant
def core_arcs(world, x, z, beats, index):
    """Lightning flickering round the core on the kicks while the player is near it."""
    p = world.p
    name = f'RaptureArcs{index}'
    root = Node(name)
    for k in range(2):
        holder = root.child(f'{name}A{k}Hold', scale=TINY)          # out at rest; each flash brings it in and out
        arc = holder.child(f'{name}A{k}')
        H.arcs(arc, p, seed=k + index * 2)
        pulses(world, root, holder, f'{name}A{k}', [(at, [('S', FULL, FULL, .12), ('S', TINY, TINY, .01)]) for at in beats[k::2]])
    world.stage(root, None, beats[0], x, z, wake=3.0, until=beats[-1] + 1)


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


def dome_breaks(world, cracks, torrents, burst, end, z_window, black):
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
        script = [('S', TINY, (.4, .4, .4), .05), ('S', (.4, .4, .4), FULL, .6)]
        web.tween(name + 'Spreads', script, restore=after(script, at, black + .3))     # put back in the dark
        world.stage(root, name + 'Spreads', at, 0, z_window, wake=3.0, until=end + 1)
    for index, (at, x, ahead) in enumerate(torrents):
        name = f'RaptureTorrent{index}'
        root = Node(name)
        fall = root.child(name + 'Fall', at=(x, 22.0, 0), scale=(1, .001, 1))
        H.torrent(fall.child(name + 'Water', at=(0, -22.0, 0)), p, high=22.0)
        script = [('S', (1, .001, 1), (1, 1, 1), .9)]
        fall.tween(name + 'Pours', script, restore=after(script, at, black + .3))
        world.stage(root, name + 'Pours', at, 0, z_window - ahead, wake=3.0, until=end + 1)
    # The sea comes down: a wall of water falls across the lane just ahead, and the light goes.
    name = 'RaptureSeaFalls'
    root = Node(name)
    wall = root.child(name + 'Wall', at=AWAY)
    wall.shape(p.neon_teal).box((0, 0, 0), (40.0, 26.0, 1.0))
    wall.shape(p.pale).box((0, -12.0, -.6), (40.0, 2.0, .2))
    script = [('T', AWAY, (0, 26.0, 7.0), .01), ('T', (0, 26.0, 7.0), (0, 11.0, 6.0 + SPEED * .5), .5)]
    wall.tween(name + 'Falls', script, restore=after(script, burst, black + .3))
    world.stage(root, name + 'Falls', burst, 0, burst * SPEED, wake=2.0, until=end + 1)


def blackout(world, at, end, start=None):
    """Black closes round the eye on `at` and stays to the end: a box faced both ways round the player, riding with
    the player (the level's colours go to black at the same moment; the paints would still show without it). The box
    closes on an event of its own, a little after `at`."""
    p = world.p
    name = 'RaptureBlackout'
    start = at - 1.0 if start is None else start
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    fly(ride, name + 'Rides', [(0, 0, 0), (0, 0, SPEED * (end - .25 - start))], [end - .25 - start], stay=True)
    box = ride.child(name + 'Box', at=(0, 1.6, 0), scale=TINY)
    w, lo, hi, z0, z1 = 2.0, -1.7, 1.6, -1.6, 1.6
    dark = box.shape(p.black)
    for corners in (((-w, lo, z0), (w, lo, z0), (w, lo, z1), (-w, lo, z1)), ((-w, hi, z0), (w, hi, z0), (w, hi, z1), (-w, hi, z1)),
                    ((-w, lo, z0), (-w, hi, z0), (-w, hi, z1), (-w, lo, z1)), ((w, lo, z0), (w, hi, z0), (w, hi, z1), (w, lo, z1)),
                    ((-w, lo, z0), (w, lo, z0), (w, hi, z0), (-w, hi, z0)), ((-w, lo, z1), (w, lo, z1), (w, hi, z1), (-w, hi, z1))):
        dark.plate(corners, .05)
    box.tween(name + 'Closes', [('S', TINY, FULL, .4)])
    cue(world, at + .15, name + 'Closes')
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
    gone = past(z, 8.0)
    back(pool, world, name + 'Lights', opens + .4, [('S', TINY, FULL, .15)], gone)   # the spotlight, a moment after the curtains start
    for k in (-1, 1):
        leaf = root.child(f'{name}Curtain{k + 1}', at=(-.3, 0, k * wide / 4))
        leaf.shape(p.red).box((0, (high + 1.2) / 2 + .1, 0), (.12, high - 1.0, wide / 2))
        for j in range(5):
            leaf.shape(p.black).box((.07, (high + 1.2) / 2 + .1, -wide / 4 + .5 + j * (wide / 2 - 1) / 4), (.02, high - 1.2, .06))
        leaf.shape(p.brass).box((.07, 1.3, 0), (.03, .12, wide / 2))
        script = [('T', (-.3, 0, k * wide / 4), (-.3, 0, k * wide * .62), 1.6)]
        leaf.tween(name + 'Opens', script, restore=after(script, opens, gone))
    world.models[root.name] = root
    from . import placement
    yaw = turn if side < 0 else 180 - turn
    world.active.append((placement(root.name, side * out, 0, z, yaw), max(0.0, opens - 8.0), max(opens + 20.0, gone + 1)))
    world.events.append((round(opens, 4), name + 'Opens'))


def boss_ahead(world, start, rises, stop_z, end, flares, bolts, hand_up, ahead=None, black=None):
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
    lead = SPEED * (rises - start)                        # the ride starts on `rises`, the player that much further on
    low, up = (low[0], low[1], low[2] + lead), (up[0], up[1], up[2] + lead)
    ride.tween(name + 'Climbs', [('T', AWAY, low, .01), ('T', low, up, 3.2), ('T', up, there, stop - rises - 3.2)])
    world.events.append((round(rises, 4), name + 'Climbs'))
    cyan, gold = g.veins
    # Each flare swaps the blue for the gold for a moment: an event and a node of its own for each, round each vein.
    pulses(world, root, cyan, name + 'Cyan', [(at, [('S', TINY, TINY, .3), ('S', FULL, FULL, .01)]) for at in flares])
    gold_hold = wrap(parent_of(root, gold), gold, name + 'GoldHold')     # the gold rests out; a flare brings it in
    gold_hold.scale = TINY
    gold.scale = FULL
    pulses(world, root, gold_hold, name + 'Gold', [(at, [('S', FULL, FULL, .3), ('S', TINY, TINY, .01)]) for at in flares])
    g.eyes.tween(name + 'Eyes', flicker([rises + 3.1, rises + 3.4], rises + 3.1))       # straight on its event
    world.events.append((round(rises + 3.1, 4), name + 'Eyes'))
    for k, bolt in enumerate(g.bolts):
        hold = wrap(parent_of(root, bolt), bolt, f'{name}Bolt{k}Hold')       # out at rest; each bolt flashes it twice
        hold.scale = TINY
        bolt.scale = FULL
        flash = [('S', FULL, FULL, .15), ('S', TINY, TINY, .06), ('S', FULL, FULL, .13), ('S', TINY, TINY, .01)]
        pulses(world, root, hold, f'{name}Bolt{k}', [(at, flash) for j, at in enumerate(bolts) if at >= hand_up or j % 3 == k])
    world.stage(root, name + 'Rises', start, 0, start * SPEED, wake=1.0, until=end + 1)


def coil_flares(world, times):
    """Each time the giant's lightning leaps out, the crown of the tesla machine it reaches flares white: the machine
    on the right between eight and twenty-four metres ahead of the player."""
    p = world.p
    for k, at in enumerate(times):
        near = [c for c in world.coils if 8.0 < c[1] - at * SPEED < 24.0]
        if not near:
            continue
        x, z = near[0][:2]
        y = near[0][2] if len(near[0]) > 2 else 0.0          # a machine on the transformer bank's roof
        name = f'RaptureFlare{k}'
        root = Node(name)
        flash = root.child(name + 'Flash', at=(0, 7.0 + y, 0), scale=TINY)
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
        swivel.rot = euler(y=-35, z=10)              # it rests where its sweep starts
        at = max(1.0, (z - 30.0) / SPEED)
        sweep = [('R', (0, -35, 10), (0, 35, 10), 2.0), ('R', (0, 35, 10), (0, -35, 10), 2.0)] * 4
        swivel.tween(name + 'Sweeps', sweep)
        world.stage(root, name + 'Sweeps', at, side * (HALL - .35), z, wake=1.0, until=at + 17, yaw=0 if side < 0 else 180)
