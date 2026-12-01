"""The sky of Rebel Run: the desert's two suns, and the battle station over the forest moon that bursts at the end.

Both are sky objects (docs/worlds.md, "Sky objects"): they ride with the player in a frame tweened along +z at the
player's pace, so they show no parallax; they sit SKY metres from the eye, well inside what the game draws; they are
sized and placed in angles; and they are high, above anything the scenery reaches at that distance, with nothing
low riding with them.
"""
from math import cos, radians, sin, tan

from ..modelkit import Node, euler
from .saga_palette import AWAY, FULL, SPEED, TINY

EYE = 1.65
SKY = 30.0                       # metres from the eye
SUNS = ((-26.0, 19.0, 2.4), (-17.0, 23.5, 1.7))      # (azimuth right of ahead, elevation, radius), degrees
STATION = (0.0, 23.0, 3.2)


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


def station(world, start, end, bursts):
    """The battle station, half built: a grey ball with a dish set in its face and a trench round it, the top of it
    still a cage of girders. On `bursts` it goes: a white flash, a flat ring of fire that spreads from it, pieces."""
    p = world.p
    root, ride = _rider(world, 'SagaStation', start, end)
    az, el, r = STATION
    cx, cy, cz = point(az, el)
    rad = size(r)
    ball = ride.child('SagaStationBall', at=(cx, cy, cz))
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
    for index, at in enumerate(bursts):
        flash = ride.child(f'SagaStationFlash{index}', at=(cx, cy, cz), scale=.001)
        flash.shape(p.pale).dome((0, 0, 0), (rad * 1.5,) * 3, sides=10, bands=3, sweep=180)
        flash.shape(p.amber).dome((0, 0, 0), (rad * 1.2,) * 3, sides=8, bands=3, sweep=180)
        flash.tween(f'SagaStationGoes{index}', [('S', TINY, FULL, .1), ('S', FULL, (1.8, 1.8, 1.8), .5), ('S', (1.8, 1.8, 1.8), TINY, .9)])
        ring = ride.child(f'SagaStationRing{index}', at=(cx, cy, cz), scale=.001)
        ring.shape(p.amber).lathe((0, -.02, 0), (0, .02, 0), ((0, rad * 2.0), (1, rad * 2.0)), sides=16)
        ring.tween(f'SagaStationGoes{index}', [('W', .15), ('S', TINY, (.6, 1, .6), .2), ('S', (.6, 1, .6), (2.2, 1, 2.2), 1.4), ('S', (2.2, 1, 2.2), TINY, .3)])
        ball.tween(f'SagaStationGoes{index}', [('W', .12), ('S', FULL, TINY, .2)])
        world.events.append((round(at, 4), f'SagaStationGoes{index}'))
    world.stage(root, 'SagaStationRides', start, 0, start * SPEED, wake=1.0, until=end + 1)
