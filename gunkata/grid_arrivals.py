"""How Grid Pursuit's enemies arrive, and the carrier's side of the finale.

Nobody simply appears. A raised enemy is written in by a column of light that strikes its pad
half a second before and collapses as the figure stands there (`rez_beams`). The first enemy of
the level, the escorts of the finale and every heavy that drops in come down in a pod of light
that lands (or hovers), splits and is gone (`pods`). The wall that closes the escape lane stands on
a deck that rises out of the grid under its three pads before they appear (`lift_deck`).

The carrier fights back in the finale: its guns put bolts into the road either side of the lane on
the rests (`bolts`) and on the last hit its core goes, throwing a ring of light and shards over the
player's head (`core_blast`). None of it is in the lane and none of it collides: the things to dodge
are still the chart's own obstacles.

Every moving part rests far off to the side before its cue and returns there or shrinks to nothing
afterwards, so nothing is parked on the road and nothing is left lying in it.
"""
from math import asin, atan2, cos, degrees, pi, sin, sqrt

from .modelkit import Node, euler, prop

SPEED = 3.0
TINY = (.003, .003, .003)
ONE = (1, 1, 1)
BEAM_LEAD = .5        # a beam strikes this long before its enemy appears
POD_LEAD = .8         # a pod starts to fall this long before its enemy appears


def _placement(name, x, y, z):
    return {'name': name, 'point': f'{x:.4g},{y:.4g},{z:.6g},0,0,0,1', 'scale': '1,1,1'}


def spots(beat_data, raised=True):
    """Where each pop-in of a chart stands: [(seconds it appears, x, y, z)].

    `raised` keeps only those above the floor, which are the ones on pads.
    """
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    found = []
    for row in beat_data:
        seconds = float(row['time'])
        for target in row['targets']:
            if not target['enemySequence'].startswith('BeatSpawn'):
                continue
            col, level = (int(v) for v in target['placement'].split(','))
            offset = [float(v) for v in target['enemyOffset'].split(',')[:3]]
            spot = (seconds, col * 3 + offset[0], level * 4 + offset[1],
                    seconds * SPEED + reach[target['distance']] + offset[2])
            if spot[2] > .5 or not raised:
                found.append(spot)
    return found


def rez_beams(found, p, skip=()):
    """A column of light for each raised pop-in: one prop per moment, however many stand in it.

    `found` is from spots(); `skip` are (seconds, x) pairs that arrive some other way.
    """
    models, active, events = [], [], []
    groups = {}
    for seconds, x, y, z in found:
        if any(abs(seconds - t) < .02 and abs(x - sx) < .1 for t, sx in skip):
            continue
        groups.setdefault(round(seconds, 3), []).append((x, y, z))
    for index, (seconds, members) in enumerate(sorted(groups.items()), 1):
        name, signal = f'GridRezBeam{index}', f'GunkataGridRezBeam{index}'
        x0, y0, z0 = members[0]
        root = Node(name)
        beam = root.child(name + 'Column', scale=TINY[0])
        for x, y, z in members:
            # Half a metre behind the figure, so it stands in front of the light and is never hidden by it.
            at = (x - x0, y - y0, z - z0 + .55)
            beam.shape(p.line).lathe((at[0], at[1] + .04, at[2]), (at[0], at[1] + 15, at[2]), ((0, .3), (1, .18)), sides=6)
            beam.shape(p.hot).lathe((at[0], at[1] + .02, at[2]), (at[0], at[1] + .1, at[2]), ((0, .6), (1, .5)), sides=6)
        # Up in a tenth of a second, standing while the eye finds it, thin as a wire as the figure appears.
        beam.tween(signal, [('S', TINY, ONE, .1), ('W', BEAM_LEAD - .1 - .14),
                            ('S', ONE, (.08, 1, .08), .14), ('S', (.08, 1, .08), TINY, .12)])
        models.append(prop(name, root))
        cue = seconds - BEAM_LEAD
        active.append((_placement(name, x0, y0, z0), cue - 1))
        events.append((cue, signal))
    return models, active, events


def _pod(name, signal, p, hover, slant, opens, fall=.45):
    """A capsule of light that comes down a slanted path, splits down the middle and is gone.

    `hover` is the height it stops at (0 lands it), `slant` the (x, z) it comes from per metre of
    height, `opens` the seconds after the cue at which the two halves part.
    """
    root = Node(name)
    side = 1 if slant[0] >= 0 else -1
    away = (side * 90, 40, 0)
    top = (slant[0] * 15, hover + 15, slant[1] * 15)
    drop = root.child(name + 'Drop', at=away)
    drop.tween(signal, [('T', away, top, .01), ('T', top, (0, hover, 0), fall),
                        ('W', max(.05, opens - fall) + .5), ('T', (0, hover, 0), away, .01)])
    for index, half in enumerate((-1, 1)):
        shell = drop.child(f'{name}Half{index}')
        hull, line, hot = shell.shape(p.hull), shell.shape(p.line), shell.shape(p.hot)
        # Half a six-sided capsule, 2.4 m tall, open toward the other half.
        ring = [(.82 * cos(a), .82 * sin(a)) for a in (-pi / 2, -pi / 6, pi / 6, pi / 2)]
        for (xa, za), (xb, zb) in zip(ring, ring[1:]):
            # Panels of light in a dark frame: it has to read as a lit thing against a dark sky.
            line.plate(((half * xa, .3, za), (half * xb, .3, zb), (half * xb, 2.1, zb), (half * xa, 2.1, za)), .05)
            for y in (.2, 2.2):
                hull.plate(((half * xa, y - .1, za), (half * xb, y - .1, zb), (half * xb, y + .1, zb), (half * xa, y + .1, za)), .09)
        hull.plate(((0, 2.3, -.82), (half * .71, 2.3, -.41), (half * .71, 2.3, .41), (0, 2.3, .82)), .08)
        hull.plate(((0, .1, -.82), (half * .71, .1, -.41), (half * .71, .1, .41), (0, .1, .82)), .08)
        hot.box((half * .76, 2.36, 0), (.1, .06, .8))
        out = (half * 1.5, .25, 0)
        shell.tween(signal, [('W', opens), ('T', (0, 0, 0), out, .16), ('S', ONE, TINY, .14)])
    # The light it rides down: on as the pod starts, out as it opens.
    ray = root.child(name + 'Ray', scale=TINY[0])
    span = sqrt(top[0] ** 2 + 15 ** 2 + top[2] ** 2)
    ray.shape(p.line).box((0, 0, 0), (.1, .1, span * .8), rot=_aim((top[0], 15, top[2])),
                          at=(top[0] * .58, hover + 15 * .58, top[2] * .58))
    ray.tween(signal, [('S', TINY, ONE, .08), ('W', max(.05, opens - .16)), ('S', ONE, TINY, .12)])
    return prop(name, root)


def pods(cues, p):
    """`cues` are (seconds the enemy appears, x, y, z, hover, slant): a pod for each.

    With hover 0 it lands on (x, y, z) and opens as the figure appears in it (for a runner, give the
    place and moment its run starts: it steps out). With a hover it stops that far above and opens a
    third of a second early, for an enemy on the `:drop` sequence, which falls out of it.
    """
    models, active, events = [], [], []
    for index, (seconds, x, y, z, hover, slant) in enumerate(cues, 1):
        name, signal = f'GridLightPod{index}', f'GunkataGridLightPod{index}'
        opens = POD_LEAD - (.36 if hover else .1)
        models.append(_pod(name, signal, p, hover, slant, opens))
        cue = seconds - POD_LEAD
        active.append((_placement(name, x, y, z), cue - 1))
        events.append((cue, signal))
    return models, active, events


def lift_deck(seconds, z, p, name='GridLiftDeck'):
    """A deck on two legs that rises out of the grid and locks under three pads 4 m up.

    `seconds` is when the squad appears: the deck is up and still six tenths of a second before,
    because nobody may stand on scenery that is still moving.
    """
    signal = 'Gunkata' + name
    root = Node(name)
    down = (0, -4.7, 0)
    deck = root.child(name + 'Rise', at=down)
    hull, line, hot = deck.shape(p.hull), deck.shape(p.line), deck.shape(p.hot)
    hull.box((0, 3.71, .25), (8.7, .3, 1.9), taper=(.97, .8))
    line.box((0, 3.6, -.72), (8.3, .06, .04))
    for side in (-1, 1):
        hull.box((side * 4.1, 1.6, .25), (.3, 4.0, .5))
        line.box((side * 4.1, 1.9, -.01), (.06, 3.0, .03))
        hot.box((side * 2.2, 3.72, -.71), (.5, .14, .04))
    hot.box((0, 3.72, -.71), (.5, .14, .04))
    deck.tween(signal, [('T', down, (0, .14, 0), .75), ('T', (0, .14, 0), (0, 0, 0), .15)])
    cue = seconds - 1.5
    return [prop(name, root)], [(_placement(name, 0, 0, z), cue - 1)], [(cue, signal)]


def _aim(direction):
    """Rotation that turns +z along `direction`."""
    dx, dy, dz = direction
    length = sqrt(dx * dx + dy * dy + dz * dz)
    return euler(x=-degrees(asin(dy / length)), y=degrees(atan2(dx, dz)))


def bolts(cues, p):
    """The carrier's guns. `cues` are (seconds of impact, (x, z) of the impact, (x, y, z) of the gun).

    A bolt of light ten metres long comes down the line from the gun in a quarter of a second and a
    burst stands where it hits, beside the lane. One shot, one flash, then stillness.
    """
    models, active, events = [], [], []
    for index, (seconds, (x, z), gun) in enumerate(cues, 1):
        name, signal = f'GridCarrierBolt{index}', f'GunkataGridCarrierBolt{index}'
        root = Node(name)
        direction = (gun[0] - x, gun[1], gun[2] - z)
        length = sqrt(sum(v * v for v in direction))
        unit = tuple(v / length for v in direction)
        away = ((90 if x >= 0 else -90), 45, 0)
        start = tuple(v * 60 for v in unit)
        bolt = root.child(name + 'Shot', at=away, rot=_aim(unit))
        bolt.shape(p.hot).box((0, 0, 5), (.3, .3, 10))
        bolt.shape(p.line).box((0, 0, 1.2), (.5, .5, 2.4))
        flight = .28
        bolt.tween(signal, [('T', away, start, .01), ('T', start, (0, .1, 0), flight), ('T', (0, .1, 0), away, .01)])
        burst = root.child(name + 'Burst', scale=TINY[0])
        for turn in range(3):
            burst.shape(p.hot).box((0, .1, 0), (3.0, .1, .3), rot=euler(y=turn * 60))
        burst.shape(p.line).box((0, 1.3, 0), (.3, 2.6, .3), taper=(.2, .2))
        burst.tween(signal, [('W', flight), ('S', TINY, ONE, .06), ('S', ONE, (1.5, .5, 1.5), .14),
                             ('S', (1.5, .5, 1.5), TINY, .2)])
        models.append(prop(name, root))
        cue = seconds - flight
        active.append((_placement(name, x, 0, z), cue - 1))
        events.append((cue, signal))
    return models, active, events


def core_blast(seconds, centre, p, name='GridCarrierCore'):
    """The last hit: a ring of light opens at `centre` and shards go over the player's head.

    Put `centre` on the line to the carrier but inside the fog, and further ahead than the player
    will travel before the music ends: the ring grows to seventeen metres across the sky and is not an obstacle.
    The shards pass at least five metres up and leave for good.
    """
    signal = 'Gunkata' + name
    root = Node(name)
    ring = root.child(name + 'Ring', scale=TINY[0])
    for index in range(12):
        angle = index * pi / 6
        ring.shape(p.hot).box((0, 0, 0), (3.4, .35, .3), rot=euler(z=degrees(angle) + 90),
                              at=(7 * cos(angle), 7 * sin(angle), 0))
    for index in range(6):
        angle = index * pi / 3 + .3
        ring.shape(p.line).box((0, 0, 0), (.22, 4.6, .15), rot=euler(z=degrees(angle) - 90),
                               at=(3.2 * cos(angle), 3.2 * sin(angle), 0))
    ring.tween(signal, [('S', TINY, ONE, .12), ('S', ONE, (2.4, 2.4, 1), .9), ('S', (2.4, 2.4, 1), TINY, .5)])
    cx, cy, cz = centre
    for index, (x, y) in enumerate(((-6.5, 6.0), (5.0, 7.5), (-4.2, 9.5), (8.5, 5.2), (-10.0, 8.0), (1.5, 11.0))):
        # From the hull to a point over and behind the player, each a little later than the last.
        end = (x - cx, y - cy, -cz + (seconds + 1.2) * SPEED - 14)
        away = (end[0] + (90 if x >= 0 else -90), end[1] + 40, end[2])
        shard = root.child(f'{name}Shard{index}', at=away, rot=_aim(tuple(-v for v in end)))
        shard.shape(p.hull).box((0, 0, 2.2), (.9, .25, 4.4), taper=(.3, .5))
        shard.shape(p.hot).box((0, .14, 2.2), (.5, .04, 3.6))
        shard.shape(p.line).box((0, 0, 6.5), (.12, .12, 4.0))
        wait = .06 * index
        shard.tween(signal, [('W', wait), ('T', away, (0, 0, 0), .01), ('T', (0, 0, 0), end, 1.05 + .05 * index),
                             ('T', end, away, .01)])
    return [prop(name, root)], [(_placement(name, cx, cy, cz), seconds - 2)], [(seconds, signal)]
