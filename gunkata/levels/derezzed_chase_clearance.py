"""Take 24. Keep take 23's steps, entrances and accents on their original clocks.

Give the first and last catches a clear exit. The middle two openings let the player see
past the piston and across the high rail. A descending blade delays the lower left reveal.
"""
from copy import deepcopy
from math import atan2, copysign, cos, degrees, hypot, radians, sin, sqrt

from .derezzed_chase_chart import time


# Contact time -> (original sequence, x, height, forward distance, approach angle).
# Keep the two straight translations at the end on their original approach vectors.
_LANDINGS = {
    41.15: ('shield', 0., 0., 1., None),
    42.16: ('def', 2.4, 0., 8., 70),
    46.16: ('nofire', -3.5, 0., 5.8, 0),
    55.66: ('nofire', -2.6, 4., 9., 10),
    65.92: ('def', 3.5, -2.5, 9., 20),
    66.19: ('def', -3.7, -2.5, 9., 20),
    103.16: ('shield', .5, 0., 1., None),
    103.66: ('rss', -2.5, 0., 9., None),
}


def arrange(enemies, speed):
    """Return new rows for the eight revised approaches. Never mutate a released anchor."""
    pending = set(_LANDINGS)
    result = []
    for source in enemies:
        enemy = deepcopy(source)
        t = enemy['t']
        if t not in _LANDINGS:
            result.append(enemy)
            continue
        if t not in pending:
            raise ValueError(f'Duplicate take 24 contact at {t}')
        pending.remove(t)
        seq, x, y, ahead, angle = _LANDINGS[t]
        identity = ('guard', 'punch', 'jackal') if seq == 'shield' else ('run', 'shoot', 'grunt')
        if (enemy['seq'] != seq or (enemy['arrival'], enemy['role'], enemy['what']) != identity
                or enemy['y'] != y or enemy.get('chart_beat') is not None
                or abs(time(enemy['bar'], enemy['beat']) - t) > .0005):
            raise ValueError(f'Changed take 24 anchor at {t}')
        z = round(t * speed + ahead, 3)
        if t == 41.15:
            # Nearly straight in. Leave the returning right point in view during the swing.
            sx, sz = .2, z + sqrt(25 - .2 ** 2)
        elif angle is not None:
            theta = radians(angle)
            sx, sz = x + copysign(5 * sin(theta), x), z + 5 * cos(theta)
        else:
            sx = enemy['start'][0] + (x - enemy['x'])
            sz = enemy['start'][1] + (z - enemy['z'])
        sx, sz = round(sx, 3), round(sz, 3)
        result.append(dict(enemy, x=x, y=y, ahead=ahead, world_z=z, z=z,
                           start=[sx, sz], start_x=sx, start_ahead=round(sz - enemy['appear'] * speed, 3),
                           dist=round(hypot(x, ahead, y - .6), 3),
                           angle=round(degrees(atan2(abs(x - sx), sz - z)), 2)))
    if pending:
        raise ValueError(f'Missing take 24 contacts {sorted(pending)}')
    return result


def reveal(world):
    """The low deck opens with the duck. One continuous downstroke keeps the lip below the reply."""
    from ..modelkit import Node

    hatch = Node('ViaductLeftReveal')
    face = hatch.child('ViaductLeftBlade')
    face.shape(world.p.ally).box((0, 1.15, 0), (3.68, 2.30, .12))
    face.shape(world.p.glow).box((0, 2.34, -.012), (3.68, .08, .15))
    shut, low, below = (0, 0, 0), (0, -2.53, 0), (0, -2.7, 0)
    face.tween('ViaductLeftDrop', [('T', shut, low, .378),
                                   ('T', low, below, 1.67),
                                   ('T', below, shut, .35)])
    world.stage(hatch, 'ViaductLeftDrop', 65.16, -3.93, 207.36, y=-2.5, wake=4., until=72.)
