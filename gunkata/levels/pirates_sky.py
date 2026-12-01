"""The sky of the level `pirates`: the full moon over the sea, torn cloud across it, and over the ship battle the
storm's lightning.

Sky objects (docs/worlds.md, "Sky objects"): they ride with the player in a frame tweened along +z at the player's
pace, so they show no parallax; they sit SKY metres from the eye, inside what the game draws; they are sized and
placed in angles; and they are high, above anything the scenery reaches at that distance (the black ship's trucks
at 26 m over the water, 23 m out: 40 degrees at most from the eye where the ship is, and the moon is beyond it to
the right and higher), with nothing low riding with them.
"""
from math import cos, pi, radians, sin, tan

from ..modelkit import Node
from .pirates_palette import AWAY, FULL, SPEED, TINY

EYE = 1.65
SKY = 30.0                       # metres from the eye
MOON = (34.0, 47.0, 3.6)         # (azimuth right of ahead, elevation, radius), degrees
CLOUDS = ((22.0, 52.0, 9.0, 1.6), (44.0, 44.0, 7.0, 1.2), (-18.0, 50.0, 10.0, 1.8), (-40.0, 46.0, 8.0, 1.4), (5.0, 58.0, 8.0, 1.5))


def point(azimuth, elevation, distance=SKY):
    a, e = radians(azimuth), radians(elevation)
    return (sin(a) * cos(e) * distance, EYE + sin(e) * distance, cos(a) * cos(e) * distance)


def elevation(p):
    from math import atan2, degrees, sqrt
    return degrees(atan2(p[1] - EYE, sqrt(p[0] ** 2 + p[2] ** 2)))


def size(degrees_, distance=SKY):
    return tan(radians(degrees_)) * distance


def _square(azimuth, elevation_):
    a, e = radians(azimuth), radians(elevation_)
    return (cos(a), 0.0, -sin(a)), (-sin(a) * sin(e), cos(e), -cos(a) * sin(e))


def _disc(shape, azimuth, elevation_, radius, distance, sides=16, squash=1.0):
    """A flat disc `radius` degrees across, square to the line of sight from the eye, `distance` metres off."""
    centre = point(azimuth, elevation_, distance)
    across, up = _square(azimuth, elevation_)
    r = size(radius, distance)
    corners = [tuple(c + r * (cos(t) * u + squash * sin(t) * v) for c, u, v in zip(centre, across, up))
               for t in (i * 2 * pi / sides for i in range(sides))]
    shape.plate(corners, .05)


def _rider(name, start, end):
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    travel = (end - start) * SPEED
    ride.tween(name + 'Rides', [('T', AWAY, (0, 0, 0), .01), ('T', (0, 0, 0), (0, 0, travel), end - start - .02), ('T', (0, 0, travel), AWAY, .01)])
    return root, ride


def moon(world, name, start, end):
    """The full moon high on the right, a ring of haze round it, the shadows on its face, torn cloud across the sky
    in long low strips that pass in front of it."""
    p = world.p
    root, ride = _rider(name, start, end)
    az, el, r = MOON
    _disc(ride.shape(p.moon), az, el, r, SKY)
    _disc(ride.shape(p.glow), az, el, r * 1.7, SKY + .8)
    for dx, dy, rr in ((-.3, .4, .9), (.5, -.2, .7), (-.1, -.9, .5)):                  # the seas on its face
        _disc(ride.shape(p.white), az + dx * r, el + dy * r, rr, SKY - .3, sides=8)
    for az_, el_, wide, high in CLOUDS:
        _disc(ride.shape(p.iron), az_, el_, wide, SKY - 1.5, sides=10, squash=high / wide)
    world.stage(root, name + 'Rides', start, 0, start * SPEED, wake=1.0, until=end + 1)


def lightning(world, name, start, end, flashes):
    """Lightning in the storm over the sea: a forked bolt high in the sky, out to one side, on each of `flashes`."""
    p = world.p
    root, ride = _rider(name, start, end)
    for index, at in enumerate(flashes):
        az = (-45.0, 30.0, -20.0, 55.0)[index % 4]
        bolt = ride.child(f'{name}Bolt{index}', at=point(az, 40.0), scale=.001)
        across, up = _square(az, 40.0)
        pts = [(0, 6.0), (-.8, 3.6), (.6, 1.8), (-.4, -1.0), (.5, -4.0)]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            a = tuple(x0 * u + y0 * v for u, v in zip(across, up))
            b = tuple(x1 * u + y1 * v for u, v in zip(across, up))
            bolt.shape(p.moon).tube(a, b, .25, sides=3)
        fork = tuple(.6 * u + 1.8 * v for u, v in zip(across, up))
        bolt.shape(p.moon).tube(fork, tuple(2.2 * u + -.6 * v for u, v in zip(across, up)), .18, sides=3)
        bolt.tween(f'{name}Flash{index}', [('S', TINY, FULL, .03), ('S', FULL, FULL, .12), ('S', FULL, TINY, .03), ('W', .08), ('S', TINY, FULL, .03), ('S', FULL, TINY, .1)])
        world.events.append((round(at, 4), f'{name}Flash{index}'))
    world.stage(root, name + 'Rides', start, 0, start * SPEED, wake=1.0, until=end + 1)
