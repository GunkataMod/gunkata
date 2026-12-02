"""The sky of Ring Assault, and its ending: the ring, the invaders' capital ship over the escape, the dropship home.

The ring. Seen from its own surface, a ring world is a thin band that comes up from behind the far horizon, narrows as
it climbs (the far side is thousands of kilometres off) and passes high overhead; nothing near ever stands in front
of the sky behind it. The first builds drew it twenty-four metres off and broad, running into the ground in the lane:
it read as a slab on the road that slid along with the player. Fifty-five metres off it was beyond what the game
draws (its middle vanished from the centre of the view), and at any distance its low end, and a bank of cloud meant
to hide that end, were cut through by every mountain and tower the player passed: a thing that rides with the
player sits at one distance, and the scenery passes through that distance. So here it rides thirty-two metres off
(no parallax, which is what a thing at infinity shows), under two degrees wide, tilted, and HIGH: it begins as a
point about a third of the way up the sky ahead and to the left, widens, crosses to the right of overhead and
narrows to a point again behind the player. Nothing of it is low enough for scenery to reach, and nothing else
rides with it.
Its surface carries a thin broken line of sea and a few flecks of land, each a fraction of a degree across.

The finale, over the escape: the capital ship comes over the left rim of the canyon, hangs low over the route and
drifts with it; on the biggest moments of the section its glassing beam comes down on the far side of the left wall
and sweeps along it, and on the same moments the ring, far beyond, flashes where a piece of it is breaking away.

The ending: the dropship that has kept ahead of the player since the lift comes down onto the road with its ramp
open toward the player, after the last strike of the song, and stops. The player's path runs up the ramp into the
bay; there the ship moves off at the player's own pace, so the player stays inside, the ramp closes behind, the
level's colours fade to black (an act of the lighting family, halo.py) and a black lining closes round the bay.
"""
from math import atan2, cos, degrees, radians, sin, sqrt

from ..modelkit import Node, euler
from . import halo_raiders as C, halo_allies as U
from .halo_cues import legs
from .halo_palette import AWAY, FULL, SPEED, TINY

EYE = 1.65

# ---------------------------------------------------------------- the ring
RING_DISTANCE = 32.0                # metres from the eye to the band's middle line. At 55 m the game did not draw
                                    # the part of the band in the middle of the view (seen in the headset): what is
                                    # drawn ends at a depth of about 47 m along the line of sight, so everything of
                                    # the sky stays well inside that
RING_FOOT_AZIMUTH = -28.0           # degrees right of dead ahead where the band meets the horizon (it is to the left)
RING_TILT = 30.0                    # how far from straight up the top of the arc leans, toward the right
RING_HALF_LOW, RING_HALF_TOP = 2.0, .65     # degrees: half the band's width where it leaves the cloud, and overhead
RING_FROM, RING_STEP = 28.0, 4.0    # degrees along the arc: where the drawn band starts, and its step. It starts HIGH:
                                    # the band rides with the player at RING_DISTANCE, and every piece of scenery the
                                    # player nears passes through that distance. Drawn down to the horizon, with a bank
                                    # of cloud riding in front of its foot, the band and the cloud were cut through by
                                    # every mountain and tower on that side (seen in the headset). So nothing of it is
                                    # lower than RING_LOWEST, above anything the scenery reaches at that distance, and
                                    # its two ends taper to a point over RING_TAPER degrees of arc. No clouds.
RING_TAPER = 16.0
RING_LOWEST = 22.0                  # degrees above the horizon: nothing of the band is lower
CLOUD_DISTANCE = 28.0
CLOUD_TOP = 12.0                    # degrees above the horizon: the bank hides everything of the band below this
CLOUD_LOW = 1.0                     # and its lowest point is at least this far above the eye's horizon
LANE_CLEAR = 6.5                    # nothing of the sky is nearer the middle of the road than this below CLEAR_HEIGHT
                                    # (11 m and 16 m when the sky stood 55 m off: the same angles at 32 m)
CLEAR_HEIGHT = 9.5


def _unit(v):
    n = sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def ring_frame():
    """(u, v, n): the band's middle line runs along cos(a) u + sin(a) v for a from 0 (the horizon ahead and to the
    left) to 180 degrees (behind and to the right); n is across the band."""
    a, tilt = radians(RING_FOOT_AZIMUTH), radians(RING_TILT)
    u = (sin(a), 0.0, cos(a))
    h = (cos(a), 0.0, -sin(a))                                   # level, square to u: to the right
    v = tuple(cos(tilt) * up + sin(tilt) * side for up, side in zip((0.0, 1.0, 0.0), h))
    return u, v, _unit(_cross(u, v))


def ring_line(step=RING_STEP):
    """[(angle along the arc, middle point (x, y, z) in the riding frame, half width in metres)], foot first."""
    u, v, _ = ring_frame()
    out, angle = [], RING_FROM
    while angle <= 180.0 - RING_FROM + 1e-6:
        a = radians(angle)
        d = tuple(cos(a) * p + sin(a) * q for p, q in zip(u, v))
        lift = sin(a)                                            # 0 at the horizon, 1 overhead: it narrows as it climbs
        taper = min(1.0, (angle - RING_FROM) / RING_TAPER, (180.0 - RING_FROM - angle) / RING_TAPER)     # the two ends: to a point
        half = radians(RING_HALF_LOW + (RING_HALF_TOP - RING_HALF_LOW) * lift) * RING_DISTANCE * max(taper, .02)
        out.append((angle, (d[0] * RING_DISTANCE, EYE + d[1] * RING_DISTANCE, d[2] * RING_DISTANCE), half))
        angle += step
    return out


def elevation(point):
    """Degrees above the horizon of a point in the riding frame, seen from the eye."""
    x, y, z = point
    return degrees(atan2(y - EYE, sqrt(x * x + z * z)))


def _band(ride, p, line):
    """The band itself: a pale strip square to the line of sight, a thin broken line of sea down its middle and a
    few flecks of land beside it, drawn a little nearer the eye so that they lie on it."""
    _, _, n = ring_frame()
    band, sea, land = ride.shape(p.pale), ride.shape(p.navy), ride.shape(p.green)
    for index, ((_, a, w0), (_, b, w1)) in enumerate(zip(line, line[1:])):
        corner = lambda c, w, k=1.0: tuple(cc + nn * w * k for cc, nn in zip(c, n))
        band.plate([corner(a, w0, -1), corner(a, w0), corner(b, w1), corner(b, w1, -1)], .3)
        pull = lambda c: tuple(cc - (cc - e) * .012 for cc, e in zip(c, (0, EYE, 0)))          # toward the eye
        if index % 3 != 2:                                                                     # the sea: broken
            lo, hi = -.22 + .1 * (index % 2), .14 + .08 * (index % 3)
            sea.polygon([pull(corner(a, w0, lo)), pull(corner(a, w0, hi)), pull(corner(b, w1, hi)), pull(corner(b, w1, lo))],
                        outward=tuple(e - c for e, c in zip((0, EYE, 0), a)))
        if index % 4 == 1:                                                                     # and a fleck of land
            k = .45 if index % 8 == 1 else -.62
            land.polygon([pull(corner(a, w0, k)), pull(corner(a, w0, k + .18)), pull(corner(b, w1, k + .18)), pull(corner(b, w1, k))],
                         outward=tuple(e - c for e, c in zip((0, EYE, 0), a)))


def cloud_lumps(azimuth, behind=False):
    """The lumps of a bank of cloud low over the horizon round `azimuth` (degrees), CLOUD_DISTANCE off:
    [(centre (x, y, z) in the riding frame, radii (across, up, deep), yaw in degrees)]. Its lowest point is above the
    eye's horizon, so it touches nothing on the ground."""
    lumps = ((-11.0, 4.6, 3.6, 2.2), (-6.5, 7.6, 4.2, 4.6), (-1.5, 8.2, 5.0, 4.6), (3.0, 7.4, 4.6, 4.8), (7.5, 5.2, 3.8, 2.8),
             (11.5, 4.4, 3.0, 1.6), (-3.5, 4.6, 6.5, 1.8), (5.5, 4.4, 6.0, 1.6))
    out = []
    for spread, rise, wide, tall in lumps:
        a, e = radians(azimuth + spread), radians(rise)
        d = CLOUD_DISTANCE + (2.0 if behind else 0.0)
        k = CLOUD_DISTANCE / 47.0                                # the lumps were sized for a bank 47 m off: the same angles
        out.append(((sin(a) * cos(e) * d, EYE + sin(e) * d, cos(a) * cos(e) * d), (wide * k, tall * k, 1.6 * k), azimuth + spread))
    return out


def cloud_banks():
    """Both banks: the one the band rises out of, ahead and to the left, and the one it goes down into behind."""
    return cloud_lumps(RING_FOOT_AZIMUTH + 2.0) + cloud_lumps(RING_FOOT_AZIMUTH + 180.0 - 2.0, behind=True)


def _clouds(ride, p):
    shape = ride.shape(p.white)
    for centre, radii, yaw in cloud_banks():
        shape.dome(centre, radii, sides=7, bands=2, sweep=180, rot=euler(y=yaw))


def ring(world, name, start, end, breaks=()):
    """The ring, from `start` to `end`, keeping pace with the player. `breaks`: seconds on which a piece of it flares
    and breaks away (the finale), each further along the band than the last."""
    p = world.p
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    line = ring_line()
    _band(ride, p, line)
    travel = (end - start) * SPEED
    ride.tween(name + 'Rides', [('T', AWAY, (0, 0, -travel), .01), ('T', (0, 0, -travel), (0, 0, 0), end - start - .02),
                                ('T', (0, 0, 0), AWAY, .01)])
    legs(ride)                          # a sky ride in legs under a second, each its own event (halo_cues): restart-safe
    _, _, n = ring_frame()
    for index, at in enumerate(breaks):
        angle, centre, half = min(line, key=lambda item: abs(item[0] - (50 + 8 * index)))
        here = tuple(c - (c - e) * .03 for c, e in zip(centre, (0, EYE, 0)))
        flash = ride.child(f'{name}Flash{index}', at=here, scale=.001)
        flash.shape(p.pale).dome((0, 0, 0), (half * 1.8, half * 1.8, half * 1.8), sides=8, bands=2, sweep=180)
        flash.shape(p.amber).dome((0, 0, 0), (half * 1.4, half * 1.4, half * 1.4), sides=7, bands=2, sweep=180)
        scar = (.22, .22, .22)
        flash.tween(f'{name}Flash{index}Goes', [('S', TINY, FULL, .08), ('S', FULL, (1.25, 1.25, 1.25), .5), ('S', (1.25, 1.25, 1.25), scar, 1.4)])
        world.events.append((round(at, 4), f'{name}Flash{index}Goes'))
        # A piece of the band, a few kilometres of it, comes away and drifts down and outward from the scar.
        piece = ride.child(f'{name}Piece{index}', at=AWAY)
        piece.shape(p.pale).box((0, 0, 0), (half * .8, .2, half * 1.3), rot=euler(x=30 * index, y=20 + 25 * index, z=15))
        out = tuple(nn * half * (4.0 + index) for nn in n)
        drift = (here[0] + out[0], here[1] - 4.5 - index, here[2] + out[2])
        piece.tween(f'{name}Flash{index}Goes', [('W', .15), ('T', AWAY, here, .01), ('T', here, drift, 9.0)])
    world.stage(root, name + 'Rides', start, 0, end * SPEED, wake=1.0, until=end + 2)


def ring_points(name, world):
    """Every point of the ring's band and its clouds, in the riding frame (for the tests)."""
    ride = world.models[name].children[0]
    return [point for shape in ride.shapes.values() for tri in shape.triangles for point in tri]


# ---------------------------------------------------------------- the capital ship
SHIP_LENGTH = 46.0
SHIP_BELLY = -4.4                  # the underside of the keel, below the ship's origin
SHIP_EMITTER = (0.0, -4.6, 2.0)    # where the glassing beam comes out


def capital_ship(node, p):
    """The invaders' capital ship: a long, bulbous hull, swollen at the stern and again forward, a drawn-in waist, a
    long tapering prow; swept blades at the stern, a keel under the middle with the beam's emitter in it, lit seams.
    46 m long, bow toward +z, origin at its middle."""
    cov, navy, glow, hot, black = (node.shape(m) for m in (p.cov, p.navy, p.glow, p.hot, p.black))
    C._loft(cov, [(-23.0, 1.4, 1.2, 1.2, .9), (-20.5, 4.4, 3.4, 3.0, .5), (-15.5, 6.4, 4.6, 3.9, 0.0), (-10.0, 6.0, 4.3, 3.6, 0.0),
                  (-5.5, 4.2, 3.0, 2.8, -.2), (-.5, 4.4, 3.1, 2.9, -.2), (5.5, 5.2, 3.4, 3.1, -.3), (11.0, 4.6, 2.9, 2.8, -.4),
                  (16.5, 3.0, 2.0, 2.0, -.5), (21.0, 1.4, 1.0, 1.2, -.4), (23.0, .4, .3, .4, -.3)], n=14, power=2.3)
    # A spine of dark plates and the bridge blister on the forward swell.
    C._loft(navy, [(-18.0, 1.0, .4, .1, 4.4), (-10.0, 1.6, .7, .1, 4.6), (-2.0, 1.2, .5, .1, 3.1), (6.0, 1.5, .8, .1, 3.5),
                   (14.0, .8, .4, .1, 2.6)], n=8)
    navy.dome((0, 3.4, 7.5), (1.8, 1.1, 3.0), sides=8, bands=2, sweep=90)
    glow.box((0, 3.9, 9.0), (1.4, .2, .3))
    # The keel, with the emitter: a ring of light round a dark mouth.
    C._loft(navy, [(-6.0, 1.2, .2, .6, -3.3), (-1.0, 2.0, .2, 1.3, -3.5), (5.0, 2.0, .2, 1.3, -3.5), (9.0, 1.0, .2, .6, -3.2)], n=10)
    x, y, z = SHIP_EMITTER
    glow.lathe((x, y + .3, z), (x, y - .05, z), ((0, 1.25), (1, 1.05)), sides=10)
    black.lathe((x, y + .2, z), (x, y - .1, z), ((0, .8), (1, .8)), sides=8)
    # Blades swept back from the stern swell, and lit seams down both flanks.
    for side in (-1, 1):
        navy.plate([(side * 5.6, .4, -11.0), (side * 6.2, .6, -17.0), (side * 11.5, -1.2, -25.0), (side * 9.0, -.2, -15.0)], .4)
        navy.plate([(side * 5.0, -1.6, -12.0), (side * 5.4, -1.8, -18.0), (side * 8.0, -4.8, -23.0), (side * 7.2, -3.0, -15.0)], .3)
        for z0, z1, y0, reach in ((-19.0, -9.0, .6, 6.3), (-4.0, 2.0, .3, 4.45), (3.0, 13.0, .2, 5.0)):
            glow.box((side * reach, y0, (z0 + z1) / 2), (.08, .16, z1 - z0))
        for z0 in (-14.0, 6.0):
            hot.box((side * (5.2 if z0 > 0 else 6.25), -1.6, z0), (.08, .5, .5))
    glow.lathe((0, .9, -23.0), (0, .9, -23.6), ((0, 1.1), (1, .5)), sides=8)        # the drive


def view_capital_ship(modkit=True):
    from .halo_palette import Palette
    node = Node('CapitalShip')
    capital_ship(node, Palette(modkit))
    return node


RIM = 9.4                          # the top of the canyon's left wall, where the beam lands
SHIP_X, SHIP_HIGH = -14.5, 21.0
SHIP_AHEAD, SHIP_DRIFT = 50.0, 2.0     # ahead of the player once it is over the rim; its speed up the canyon (the player gains on it)
BEAM_LEAN, BEAM_FROM, BEAM_TO = -9.0, -28.0, 26.0     # degrees: out from the lane; the sweep's pitch, start and end


def glassing(world, name, arrive, end, sweeps, x=SHIP_X, high=SHIP_HIGH):
    """The capital ship over the escape. It comes in from behind over the left rim at `arrive`, hangs `high` metres
    up and `x` to the side, and drifts on up the canyon a little slower than the player until `end`. On each second
    in `sweeps` its beam comes down beside the route, on the far side of the left wall, and sweeps along it."""
    p = world.p
    root = Node(name)
    fly = root.child(name + 'Fly', at=AWAY)
    capital_ship(fly, p)
    seconds = end - arrive
    over = (x, high, SPEED * 5.0 + SHIP_AHEAD)                           # over the rim, five seconds after it arrives
    last = (x, high - .8, over[2] + SHIP_DRIFT * (seconds - 5.0))        # drifting on: the player comes in under it
    points = [(x - 28.0, high + 18.0, -40.0), (x - 8.0, high + 6.0, 20.0), over, last]
    steps = [('T', AWAY, points[0], .01), ('T', points[0], points[1], 3.0), ('T', points[1], points[2], 2.0),
             ('T', points[2], points[3], seconds - 5.0)]
    fly.tween(name + 'Comes', steps)
    # The beam: a pivot at the emitter (the sweep) holding a column (on and off). It leans out, away from the lane.
    ex, ey, ez = (SHIP_EMITTER[0], SHIP_EMITTER[1], SHIP_EMITTER[2])
    pivot = fly.child(name + 'Aim', at=(ex, ey, ez), rot=euler(x=BEAM_FROM, z=BEAM_LEAN))
    off = (.001, 1, .001)
    column = pivot.child(name + 'Beam', scale=off)
    length = (high + ey - RIM) / cos(radians(BEAM_LEAN))
    column.shape(p.pale).tube((0, 0, 0), (0, -length, 0), 1.0, 1.3, sides=6)
    column.shape(p.hot).tube((0, .1, 0), (0, -length, 0), 2.0, 2.8, sides=6)
    column.shape(p.hot).dome((0, -length, 0), (6.5, 4.0, 6.5), sides=8, bands=2, sweep=180)          # the rim boiling where it lands
    column.shape(p.pale).dome((0, -length, 0), (3.6, 5.5, 3.6), sides=7, bands=2, sweep=180)
    aims, ons, clock = [], [], 0.0
    for at in sweeps:
        wait = at - arrive - clock
        a, b = (BEAM_FROM, 0, BEAM_LEAN), (BEAM_TO, 0, BEAM_LEAN)
        aims += [('W', max(.01, wait - .3)), ('R', a, a, .3), ('R', a, b, 2.2), ('R', b, a, .6)]
        ons += [('W', max(.01, wait)), ('S', off, (.4, 1, .4), .08), ('S', (.4, 1, .4), FULL, .25), ('W', 1.75), ('S', FULL, off, .25)]
        clock = at - arrive + 2.33
    pivot.tween(name + 'Comes', aims)
    column.tween(name + 'Comes', ons)
    world.stage(root, name + 'Comes', arrive, 0, arrive * SPEED, wake=1.0, until=end + 2)


def beam_end(pitch, x=SHIP_X, high=SHIP_HIGH):
    """Where the beam ends, relative to the ship's place over the route (x, y, z ahead of the emitter's z), for a
    pitch of the sweep (for the tests). The rotation is Unity's order: z, then x."""
    length = (high + SHIP_EMITTER[1] - RIM) / cos(radians(BEAM_LEAN))
    lean, tip = radians(BEAM_LEAN), radians(pitch)
    d = (sin(lean), -cos(lean), 0.0)                                     # -y turned about z
    d = (d[0], d[1] * cos(tip) - d[2] * sin(tip), d[1] * sin(tip) + d[2] * cos(tip))
    return x + SHIP_EMITTER[0] + d[0] * length, high + SHIP_EMITTER[1] + d[1] * length, d[2] * length


# ---------------------------------------------------------------- the dropship home
EVAC_AHEAD = 14.9                  # the dropship's middle ahead of the player while it keeps pace
EVAC_STOP = 9.0                    # and where it stops on the road, ahead of where the player is as it touches down
BAY_MIDDLE = -1.4                  # the eye is here in the bay, behind the ship's middle, when the ship moves off


def evac_times(hold_until, descend=1.4):
    """(touches down, the player is inside) from the second the hold ends."""
    down = hold_until + descend
    return down, down + (EVAC_STOP + BAY_MIDDLE) / SPEED


def evacuation(world, start, hold_until, end, high=3.1):
    """The dropship comes over from the right at `start` and holds ahead of the player with its ramp half down, until
    `hold_until`; comes down onto the road EVAC_STOP metres ahead and stops, ramp on the ground; the player runs up
    the ramp, and when the player's eye is in the middle of the bay it moves off at the player's own pace to `end`,
    closes its ramp, and a black lining closes round the bay. -> (touches down, the player is inside)"""
    p = world.p
    root = Node('RingEvac')
    craft = root.child('RingEvacFly', at=AWAY)
    rock = craft.child('RingEvacRock')
    U.dropship(rock, p)
    ramp = rock.child('RingEvacRamp', at=U.RAMP_HINGE, rot=euler(x=-24))
    U.dropship_ramp(ramp, p)
    rock.shape(p.glow).box((0, 2.0, -.7), (1.9, 1.4, .1))                           # the lit bay
    down, inside = evac_times(hold_until)
    # In the prop's frame (placed where the player is at `start`): ahead of the player is z = 3 (t - start).
    rel = lambda seconds, ahead: SPEED * (seconds - start) + ahead
    a = (24.0, 15.0, rel(start, EVAC_AHEAD + 6.6))
    b = (0.0, high, rel(start + 1.6, EVAC_AHEAD))
    c = (0.0, high, rel(hold_until, EVAC_AHEAD))
    d = (0.0, 0.0, rel(down, EVAC_STOP))
    e = (0.0, 0.0, d[2] + SPEED * (end - inside))
    steps = [('T', AWAY, a, .01), ('T', a, b, 1.6), ('T', b, c, hold_until - start - 1.6), ('T', c, d, down - hold_until),
             ('T', d, d, inside - down), ('T', d, e, end - inside)]
    craft.tween('RingEvacComes', steps)
    sway = [('R', (0, 0, 0), (2, 0, 3), .8), ('R', (2, 0, 3), (-1, 0, -3), 1.0), ('R', (-1, 0, -3), (0, 0, 0), .8)]
    rock.tween('RingEvacComes', sway * int((hold_until - start) / 2.6))
    ramp.tween('RingEvacComes', [('W', hold_until - start), ('R', (-24, 0, 0), (-10, 0, 0), down - hold_until),
                                 ('W', inside - down + .25), ('R', (-10, 0, 0), (80, 0, 0), .9)])
    # The black lining: the bay's walls, floor, roof, back and ramp opening, faced both ways, closing round the eye.
    lining = rock.child('RingEvacDark', at=(0, 1.6, -1.6), scale=TINY)
    dark = lining.shape(p.black)
    w, lo, hi, z0, z1 = 1.2, -1.05, 1.08, -.98, .9
    for corners in (((-w, lo, z0), (w, lo, z0), (w, lo, z1), (-w, lo, z1)), ((-w, hi, z0), (w, hi, z0), (w, hi, z1), (-w, hi, z1)),
                    ((-w, lo, z0), (-w, hi, z0), (-w, hi, z1), (-w, lo, z1)), ((w, lo, z0), (w, hi, z0), (w, hi, z1), (w, lo, z1)),
                    ((-w, lo, z0), (w, lo, z0), (w, hi, z0), (-w, hi, z0)), ((-w, lo, z1), (w, lo, z1), (w, hi, z1), (-w, hi, z1))):
        dark.plate(corners, .04)
    lining.tween('RingEvacComes', [('W', inside - start + 1.2), ('S', TINY, FULL, .25)])
    world.stage(root, 'RingEvacComes', start, 0, start * SPEED, wake=2.0, until=end + 1)
    return down, inside
