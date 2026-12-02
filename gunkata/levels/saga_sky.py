"""The sky of Rebel Run: the desert's two suns, and the battle station over the forest moon that bursts at the end.

Both are sky objects (docs/worlds.md, "Sky objects"): they ride with the player in a frame tweened along +z at the
player's pace, so they show no parallax; they sit SKY metres from the eye, well inside what the game draws; they are
sized and placed in angles; and they are high, above anything the scenery reaches at that distance, with nothing
low riding with them.
"""
from math import cos, pi, radians, sin, tan

from ..modelkit import Node, euler
from .halo_cues import legs
from .halo_stage import aim
from .saga_palette import AWAY, FULL, SPEED, TINY

EYE = 1.65
SKY = 30.0                       # metres from the eye
SUNS = ((-26.0, 19.0, 2.4), (-17.0, 23.5, 1.7))      # (azimuth right of ahead, elevation, radius), degrees
STATION = (0.0, 25.5, 6.0)       # straight ahead, 12 degrees across (it was 6.4 and read as a speck); its foot 19.5
                                 # degrees up, over the tallest pillar shells (10.9 m) where they cross the riding distance


def point(azimuth, elevation, distance=SKY):
    a, e = radians(azimuth), radians(elevation)
    return (sin(a) * cos(e) * distance, EYE + sin(e) * distance, cos(a) * cos(e) * distance)


def elevation(p):
    """Degrees above the eye's horizon of a point in the riding frame."""
    from math import atan2, degrees, sqrt
    return degrees(atan2(p[1] - EYE, sqrt(p[0] ** 2 + p[2] ** 2)))


def size(degrees_, distance=SKY):
    return tan(radians(degrees_)) * distance


def _disc(shape, azimuth, elevation, radius, distance, sides=16):
    """A flat disc `radius` degrees across, square to the line of sight from the eye, `distance` metres off."""
    a, e = radians(azimuth), radians(elevation)
    centre = point(azimuth, elevation, distance)
    # Two directions square to the line of sight: across (level) and up.
    across = (cos(a), 0.0, -sin(a))
    up = (-sin(a) * sin(e), cos(e), -cos(a) * sin(e))
    r = size(radius, distance)
    corners = [tuple(c + r * (cos(t) * u + sin(t) * v) for c, u, v in zip(centre, across, up))
               for t in (i * 2 * 3.141592653589793 / sides for i in range(sides))]
    shape.plate(corners, .05)


def _rider(world, name, start, end):
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    travel = (end - start) * SPEED
    ride.tween(name + 'Rides', [('T', AWAY, (0, 0, 0), .01), ('T', (0, 0, 0), (0, 0, travel), end - start - .02), ('T', (0, 0, travel), AWAY, .01)])
    legs(ride)              # in legs under a second, each its own event (halo_cues): a restart leaves no ride running
    return root, ride


VAULT = ((36.0, 50.0, 'haze'), (50.0, 70.0, 'sky'), (70.0, 89.5, 'sky'))    # (from, to elevation, paint), degrees


def _vault(ride, p, distance=SKY + 1.5, sides=16):
    """The desert's sky overhead: a vault of flat colour from 36 degrees up, pale and warm-blue in its lower band and
    blue at the top, so the sky goes from the orange-tan haze (the fog) at the horizon to blue overhead. It rides, so
    it is wholly above anything the scenery reaches at its distance (the tallest, the freighter's bay, is under 10
    degrees there); it stands behind the suns."""
    for low, high, paint in VAULT:
        shape = ride.shape(getattr(p, paint))
        for k in range(sides):
            a0, a1 = k * 360.0 / sides, (k + 1) * 360.0 / sides
            shape.plate([point(a0, low, distance), point(a1, low, distance), point(a1, high, distance), point(a0, high, distance)], .05)


def suns(world, start, end):
    """Two suns high ahead and to the left, the larger one gold, the smaller paler, each in a ring of glare."""
    p = world.p
    root, ride = _rider(world, 'SagaSuns', start, end)
    for index, (az, el, r) in enumerate(SUNS):
        _disc(ride.shape(p.amber if index == 0 else p.sun), az, el, r, SKY)
        _disc(ride.shape(p.glow), az, el, r * 1.6, SKY + .6)          # a ring of glare behind it
    if p.modkit:                        # the stock game has no fixed colours: there the glow colour would make it a lid
        _vault(ride, p)
    world.stage(root, 'SagaSunsRides', start, 0, start * SPEED, wake=1.0, until=end + 1)


def station(world, start, end, finale):
    """The battle station, half built: a grey ball with a dish set in its face and a trench round it, the top of it
    still a cage of girders, hung big and high straight ahead for the whole last drop; and its end, staged in short
    pieces (`finale`: event suffix -> seconds), each a tween of its own node fired by its own event:

        Escape   three fighters streak out of it toward the player and over
        Ignites  a beat after the last hit: a pin-prick of white on its face, then the white-hot core swells over it
        Ring     the station is gone under the core; a fireball blooms; a flat ring of fire spreads from its middle
        Wave     the ring sweeps out over the player and past; fragments and sparks fly outward and rain past
        Fades    the fireball sinks to a dull glow and goes

    Replays (docs/worlds.md, "Set pieces must survive a replay"): every node carries one script, no script waits
    longer than a fraction of a second, and every script ends with its node back at rest (shrunk to nothing at the
    ball's middle). The station itself is never shrunk: it rides in a frame of its own whose ride ends as the core
    covers it (`Ring`), so it goes the way every sky object goes, back to its rest under the ground. The effects ride
    in a second frame from just before `Escape` to `end`."""
    p = world.p
    az, el, r = STATION
    cx, cy, cz = centre = point(az, el)
    rad = size(r)
    ev = {key: f'SagaStation{key}' for key in finale if key != 'Escape'}
    ev['Escape'] = 'SagaStationEndRides'
    for key, at in finale.items():
        if key != 'Escape':
            world.events.append((round(at, 4), ev[key]))
    root, ride = _rider(world, 'SagaStation', start, finale['Ring'] + .06)
    ball = ride.child('SagaStationBall', at=centre)
    # The dome() cap is about +y: turned over, it is the lower part of the ball, its top open.
    ball.shape(p.steel).dome((0, 0, 0), (rad, rad, rad), sides=14, bands=6, sweep=125, rot=euler(x=180))
    ball.shape(p.black).lathe((0, -.04 * rad, 0), (0, .04 * rad, 0), ((0, rad * 1.01), (1, rad * 1.01)), sides=14)
    toward = (-cx, EYE - cy, -cz)
    n = sum(v * v for v in toward) ** .5
    toward = tuple(v / n for v in toward)
    dish = tuple(v * rad * .92 for v in toward)
    ball.shape(p.black).dome((dish[0] + .25 * rad, dish[1] + .3 * rad, dish[2]), (rad * .28, rad * .28, rad * .28), sides=8, bands=2, sweep=180)
    for turn in range(7):                                                   # the girders of the unfinished top
        a = radians(turn * 360 / 7)
        ball.shape(p.steel).tube((rad * .8 * cos(a), rad * .55, rad * .8 * sin(a)), (rad * .25 * cos(a), rad * .97, rad * .25 * sin(a)), rad * .025, sides=3)
    ball.shape(p.steel).lathe((0, rad * .78, 0), (0, rad * .82, 0), ((0, rad * .62), (1, rad * .6)), sides=10)
    world.stage(root, 'SagaStationRides', start, 0, start * SPEED, wake=1.0, until=finale['Ring'] + 1)

    first = finale['Escape']
    root, ride = _rider(world, 'SagaStationEnd', first, end)
    face = aim(*toward)
    big = lambda k: (k, k, k)

    # The last fighters out: three darts with lit engines, out of the station and over the player.
    for k, (dx, dy) in enumerate(((-5.0, 10.5), (1.5, 12.0), (6.5, 9.5))):
        to = (dx, dy, -3.0)
        dart = ride.child(f'SagaStationDart{k}', at=centre, scale=TINY)
        heading = aim(*(t - c for c, t in zip(centre, to)))
        dart.shape(p.steel).box((0, 0, 0), (.6, .18, 1.5), taper=(.2, .6), rot=heading)
        dart.shape(p.amber).dome((0, 0, 0), (.25, .25, .25), sides=6, bands=2, sweep=180, rot=heading)
        dart.tween(ev['Escape'], [('W', .05 + .2 * k), ('S', TINY, FULL, .01), ('T', centre, to, 1.4), ('S', FULL, TINY, .01), ('T', to, centre, .01)])

    # A pin-prick of white on the face toward the player: where the shot went in.
    spot = tuple(c + v * rad * 1.03 for c, v in zip(centre, toward))
    prick = ride.child('SagaStationPrick', at=spot, scale=TINY)
    white = p.core if p.core else p.pale
    prick.shape(white).dome((0, 0, 0), big(rad * .16), sides=8, bands=2, sweep=180, rot=face)
    prick.tween(ev['Ignites'], [('S', TINY, FULL, .15), ('S', FULL, big(1.8), .2), ('S', big(1.8), TINY, .01)])

    # The white-hot core: a white ball that swells out of the station until it covers it, and shrinks inside the
    # fireball.
    core = ride.child('SagaStationCore', at=centre, scale=TINY)
    for way in (face, aim(*(-v for v in toward))):
        core.shape(white).dome((0, 0, 0), big(rad), sides=12, bands=5, sweep=180, rot=way)
    core.tween(ev['Ignites'], [('W', .3), ('S', TINY, big(.6), .08), ('S', big(.6), big(1.3), .2), ('S', big(1.3), big(1.6), .4),
                               ('S', big(1.6), big(.5), .7), ('S', big(.5), TINY, .01)])

    # The fireball: orange light round the core, blooming (Ring), then sinking to a dull glow (Fades): two copies,
    # one a script each, the second taking over where the first ends.
    halo = p.blast if p.blast else p.amber
    for index, (signal, script) in enumerate(((ev['Ring'], [('S', TINY, FULL, .25), ('S', FULL, big(1.7), 1.3), ('S', big(1.7), TINY, .01)]),
                                              (ev['Fades'], [('S', TINY, big(1.7), .01), ('S', big(1.7), big(.9), .6), ('S', big(.9), big(.25), .7),
                                                             ('S', big(.25), TINY, .01)]))):
        fire = ride.child(f'SagaStationFireball{index}', at=centre, scale=TINY)
        fire.shape(halo).dome((0, 0, 0), big(rad * 1.15), sides=10, bands=4, sweep=180, rot=face)
        for turn in range(8):                                               # tongues of fire thrown out round it
            a = radians(turn * 45 + 20)
            fire.shape(halo).tube((0, 0, 0), (rad * 2.0 * cos(a), rad * 2.0 * sin(a), 0), rad * .24, rad * .03, sides=4, rot=face)
        fire.tween(signal, script)

    # The ring of fire: flat, in the station's middle, tipped a little toward the player. It spreads (Ring); then a
    # second ring takes over, and its middle comes on toward the player as it widens, so it sweeps out overhead and
    # past (Wave). Every point of it stays within about 34 m of the eye, inside what the game draws.
    def annulus(node):
        shape = node.shape(p.ring if p.ring else p.amber)
        sides = 32
        for k in range(sides):
            a0, a1 = (2 * pi * j / sides for j in (k, k + 1))
            shape.plate([(.82 * cos(a0), 0, .82 * sin(a0)), (cos(a0), 0, sin(a0)), (cos(a1), 0, sin(a1)), (.82 * cos(a1), 0, .82 * sin(a1))], .03)
    spread = ride.child('SagaStationRingSpread', at=centre, rot=euler(x=15), scale=TINY)
    annulus(spread)
    spread.tween(ev['Ring'], [('S', TINY, (1.5, 1, 1.5), .05), ('S', (1.5, 1, 1.5), (6.5, 1, 6.5), .5), ('S', (6.5, 1, 6.5), TINY, .01)])
    near = (0.0, cy - 3.0, 6.0)
    move = ride.child('SagaStationRingMove', at=centre)
    sweep = move.child('SagaStationRing', rot=euler(x=15), scale=TINY)
    annulus(sweep)
    move.tween(ev['Wave'], [('T', centre, near, 1.3), ('T', near, centre, .01)])
    sweep.tween(ev['Wave'], [('S', TINY, (6.5, 1, 6.5), .01), ('S', (6.5, 1, 6.5), (27.0, 1, 27.0), 1.3), ('S', (27.0, 1, 27.0), TINY, .01)])

    # Fragments and sparks thrown out of the blast: plates of hull tumbling outward and streaks of fire, some of them
    # coming on overhead and raining past the player.
    for k in range(16):
        a = radians(k * 360 / 16 + 11)
        reach = 9.0 + 5.0 * (k % 3)
        down = 8.0 + 8.0 * (k % 4)                                       # how far it comes toward the player
        to = (cx + reach * 1.5 * cos(a), max(6.5, cy + reach * sin(a)), cz - down)
        piece = ride.child(f'SagaStationShard{k}', at=centre, scale=TINY)
        if k % 2:
            piece.shape(p.hot).tube((0, 0, 0), (0, 0, 3.4), .3, .04, sides=4, rot=aim(*(c - t for c, t in zip(centre, to))))
        else:
            piece.shape(p.steel).box((0, 0, 0), (1.7, .3, 1.2), rot=euler(x=31 * k, y=47 * k, z=13 * k))
            piece.shape(p.amber).box((0, 0, 0), (1.0, .36, .7), rot=euler(x=31 * k, y=47 * k, z=13 * k))
        piece.tween(ev['Wave'], [('W', .04 * (k % 5)), ('S', TINY, FULL, .01), ('T', centre, to, 1.1 + .1 * (k % 3)),
                                 ('S', FULL, TINY, .01), ('T', to, centre, .01)])
    world.stage(root, 'SagaStationEndRides', first, 0, first * SPEED, wake=1.0, until=end + 1)
