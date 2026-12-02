"""The helicopter as the gallery's opponent: thirty-two beats before it comes through the glass.

It overtakes outside the left windows and holds the player's pace with its searchlight on the
floor. A door gun walks a burst along the windows toward the player (each shot has a muzzle
flash and a tracer on one clock, and the window it hits bursts inward on the same shot); the
chart's pillar on the left half of the lane follows, so the lean is away from the fire. It
climbs over the roof, a roof light goes and two come down its ropes (the chart's `skylight`),
it drops back for a second burst while the heavy is finished, and peels away to come round for
the crash (gunkata.hotel_stunts._heli_crash), which is unchanged.

Nothing here enters the lane: every tracer ends at x = -6.6 or further out, and the searchlight
shines forward along the windows into the wall strip (a beam is solid to look at, and one across the
floor would hide whoever stands in the left columns for as long as the helicopter holds station), and the sashes land
against the wall.
"""
from math import atan2, cos, degrees, hypot, radians

from .hotel_dressing import WALL
from .modelkit import BODY, GLOW, Node, euler, prop

SPEED = 3.0
SIDE_X, HEIGHT, AHEAD = -11.0, 3.3, 9.0      # where it flies: outside the left wall, nine metres ahead of the player
GUN = (.95, .62, 0.0)                         # the door gun, from the helicopter's own origin, toward the room
PITCH = 12.0                                  # degrees the gun points down
REACH_X = -6.6                                # where every tracer ends: in the wall strip, short of column 2
SHOTS = 8                                     # a burst: one shot every quarter beat for two beats
TINY = (.01, .01, .01)


def burst(start, unit, ahead=AHEAD, far=14.0, near=.5):
    """The shots of one burst: (seconds, metres ahead of the gun that it lands, world z it lands at).

    The landing point walks from `far` metres ahead of the gun back to `near`, so in the world it
    comes toward the player while the helicopter keeps pace with them.
    """
    shots = []
    for index in range(SHOTS):
        at = start + index * unit / 4
        reach = far + (near - far) * index / (SHOTS - 1)
        shots.append((at, reach, at * SPEED + ahead + reach))
    return shots


def heli_strafe(signal, cue, origin, keys, bursts, p):
    """The helicopter for the whole passage.

    `cue` is when the event fires; `origin` the second whose player position the prop is placed
    at; `keys` are (seconds, x, y, metres ahead of the player) the flight passes through; `bursts`
    are lists from burst().
    """
    from .hotel_stunts import _helicopter

    name = 'HotelHeliStrafe'
    root = Node(name)

    def spot(at, x, y, ahead):
        return (x, y, (at - origin) * SPEED + ahead)

    away = (-60, HEIGHT + 30, spot(*keys[0])[2])
    run = root.child(name + 'Run', at=away)
    hull = run.child(name + 'Hull', rot=euler(y=180))
    total = keys[-1][0] - cue
    _helicopter(hull, p, name, signal, total)
    # The searchlight shines forward and down along the windows and lands in the wall strip, never across
    # the room: a beam is solid to look at, and one across the floor would hide the left columns.
    aims = ((-63, 23), (-60, 18), (-66, 25), (-61, 20))
    lamp = run.child(name + 'Lamp', at=(0, .5, 1.6), rot=euler(x=aims[0][0], z=aims[0][1]))
    lamp.shape(GLOW).lathe((0, 0, 0), (0, -9.1, 0), ((0, .1), (1, .45)), sides=6)
    swing, spent, index = [], 0.0, 0
    while spent < total:
        seconds = (2.2, 1.6, 1.8, 2.4)[index % 4]
        (ax, az), (bx, bz) = aims[index % 4], aims[(index + 1) % 4]
        swing.append(('R', (ax, 0, az), (bx, 0, bz), seconds))
        spent += seconds
        index += 1
    lamp.tween(signal, swing)
    path, last, clock = [('T', away, spot(*keys[0]), .01)], spot(*keys[0]), keys[0][0]
    if keys[0][0] - cue > .02:
        path.insert(0, ('W', keys[0][0] - cue - .01))
    for key in keys[1:]:
        here = spot(*key)
        path.append(('T', last, here, key[0] - clock))
        last, clock = here, key[0]
    path.append(('T', last, away, .01))
    run.tween(signal, path)

    # The gun. Each shot is its own event (shot_events): a tracer already aimed at where that shot lands, a unit bolt
    # along its +z scaled to the length of the shot, so it ends where the glass goes, and a muzzle flash. Each is its
    # own node with one short script and no wait (docs/worlds.md, "Set pieces must survive a restart").
    hull.shape(p.gunmetal).tube((-GUN[0] + .3, GUN[1], 0), (-GUN[0] - .5, GUN[1] - .1, 0), .07, sides=5)
    for index, (_, (at, reach, _)) in enumerate(shot_events(signal, bursts)):
        event = f'{signal}Shot{index}'
        dx = REACH_X - (SIDE_X + GUN[0])
        aim = degrees(atan2(dx, reach))
        length = hypot(dx, reach) / cos(radians(PITCH))
        bolt = run.child(f'{name}Tracer{index}', at=GUN, rot=euler(x=PITCH, y=aim), scale=.01)
        bolt.shape(p.fgold).box((0, 0, .5), (.12, .12, 1.0))
        bolt.tween(event, [('S', TINY, (1, 1, length), .02), ('S', (1, 1, length), (1, 1, length), .04),
                           ('S', (1, 1, length), TINY, .02)])
        flash = run.child(f'{name}Muzzle{index}', at=(GUN[0] + .35, GUN[1] - .05, 0), scale=.01)
        flash.shape(GLOW).dome((0, 0, 0), (.42, .42, .42), sides=6, bands=3, sweep=180)
        flash.tween(event, [('S', TINY, (1, 1, 1), .02), ('S', (1, 1, 1), (1, 1, 1), .02), ('S', (1, 1, 1), TINY, .04)])
    return prop(name, root)


def shot_events(signal, bursts):
    """[(event, (seconds, reach, z))] of every shot of the bursts, in order: the door gun fires each on its own event."""
    shots = [shot for shots in bursts for shot in shots]
    return [(f'{signal}Shot{index}', shot) for index, shot in enumerate(shots)]


def strafe_glass(name, signal, span, hits, p):
    """A stretch of the left wall's windows whose sashes are shot out one after another.

    `span` is the (z0, z1) of the stretch from the prop; `hits` are (z, seconds after the event).
    A sash that takes a hit bursts inward and lands against the wall; the others stay.
    """
    from .hotel_stunts import _tumble

    root = Node(name)
    lo, hi = span
    x = -WALL - .15
    frame = root.shape(BODY)
    frame.box((x, .45, (lo + hi) / 2), (.3, .9, hi - lo))
    frame.box((x, 6.4, (lo + hi) / 2), (.3, 1.2, hi - lo))
    count = max(2, round((hi - lo) / 2.0))
    width = (hi - lo) / count
    for index in range(count + 1):
        root.shape(p.gold).box((x, 3.35, lo + index * width), (.14, 4.9, .14))

    def sash(piece):
        brass, glint = piece.shape(p.gold), piece.shape(p.fblue)
        for y in (-1.2, 1.2):
            brass.box((0, y, 0), (.07, .07, width - .16))
        for z, tilt in ((-width * .2, 32), (width * .18, 32)):
            glint.box((0, 0, 0), (.03, 1.5, .07), rot=euler(x=tilt), at=(0, .3 if z > 0 else -.5, z))

    for index in range(count):
        z0 = lo + index * width
        z = z0 + width / 2
        struck = sorted(wait for at, wait in hits if z0 <= at < z0 + width)
        if not struck:
            sash(root.child(f'{name}Sash{index}', at=(x, 3.35, z)))
            continue
        wait = max(struck[0], .01)
        land = (-7.75 + .35 * (index % 3), .12, z - .9 - .4 * (index % 2))
        _tumble(root, f'{name}Sash{index}', signal, (x, 3.35, z), land, (90, 50 * (index % 3) - 50, 0),
                wait, .55 + .05 * (index % 3), sash)
        # The hit itself: a small burst of light on the glass, on the same shot.
        hit = root.child(f'{name}Hit{index}', at=(x + .3, 2.7, z), scale=.01)
        hit.shape(GLOW).dome((0, 0, 0), (.7, .7, .7), sides=5, bands=2, sweep=180)
        hit.tween(signal, [('W', wait), ('S', TINY, (1, 1, 1), .04), ('S', (1, 1, 1), (1.3, 1.3, 1.3), .1),
                           ('S', (1.3, 1.3, 1.3), TINY, .2)])
    return prop(name, root)
