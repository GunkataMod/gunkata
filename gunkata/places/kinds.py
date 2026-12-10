"""Build reusable places around named stands; distances are in metres."""
from math import hypot


def _side(anchor):
    """Find the side of an anchor."""
    return 1 if anchor.x >= 0 else -1


def _runner(anchor):
    """Identify an anchor with a nonzero approach."""
    return anchor.start is not None and hypot(anchor.x - anchor.start[0], anchor.z - anchor.start[1]) > 0.001


def _record(a):
    """Convert an anchor to the geometry helper format."""
    row = dict(a.raw)
    row.update(x=a.x, y=a.y, z=a.z, start=a.start, appear=a.appear, bar=a.bar, beat=a.beat)
    return row


def tight(geo, z0, z1, anchors, lane_half=1.2, wall_top=5.0, roof=True, bay_out=3.9, door_x=3.0):
    """Build corridor: lane 1.2 m, wall 5 m, roof on, bay 3.9 m out and door x 3 m (Ringfall corridor)."""
    for side in (-1, 1):
        geo.side_solid(side, lane_half, 9, 0, wall_top, z0, z1)
    if roof:
        geo.solid((-9, 9, wall_top, wall_top + .5, z0, z1), 'steel')
    for a in anchors:
        side = _side(a)
        if a.kind == 'door':
            geo.bay(a.label, side, lane_half, bay_out, a.z, front=5.6, top=3.6, door_x=door_x,
                    stand_x=a.x, passage=0, run_start=a.start if _runner(a) else None)
        elif a.kind == 'ledge':
            geo.carve((side * lane_half, side * (abs(a.x) + .7), a.y, a.y + 2.3, a.z - .7, a.z + .7))
            geo.top(a.x, a.y, a.z, size=1.4)
            geo.dark_door(abs(a.x) + .7, a.z, side, y=a.y)
            geo.openings.append((a.label, 'ledge', 1.4, 2.3, a.x, a.z))


def hall(geo, z0, z1, anchors, lane_half=4.5, balcony_y=3.7, roof_y=8.0, end_door=True):
    """Build hall: lane 4.5 m, balcony 3.7 m, roof 8 m and end door on (Ringfall hall)."""
    for side in (-1, 1):
        geo.side_solid(side, lane_half, 10, 0, balcony_y, z0, z1)
        geo.side_solid(side, lane_half + .7, 10, balcony_y, roof_y, z0, z1)
        geo.side_solid(side, lane_half - 1.1, lane_half + .7, balcony_y, balcony_y + .3, z0, z1, 'steel')
    geo.solid((-10, 10, roof_y, roof_y + .6, z0, z1), 'steel')
    for a in anchors:
        side = _side(a)
        if a.kind == 'door':
            geo.bay(a.label, side, lane_half, lane_half + 1.6, a.z, front=1.6, back=.9, top=3,
                    door_x=lane_half + .8, stand_x=a.x, passage=2.5,
                    run_start=a.start if _runner(a) else None)
        elif a.kind == 'balcony':
            geo.top(a.x, a.y, a.z, size=1.4)
            geo.carve((side * (lane_half + .7), side * (lane_half + 1.3), a.y, a.y + 2.3, a.z - .6, a.z + .6))
            geo.dark_door(lane_half + 1.3, a.z, side, y=a.y)
            geo.openings.append((a.label, 'balcony', 1.6, 2.3, a.x, a.z))
    if end_door:
        geo.end_door(0, z1, wide=1.75)
        geo.panel('glow', (-.875, .875, 2.3, 2.4, z1 - .04, z1))
        geo.openings.append(('end door', 'door', 1.75, 2.2, 0, z1))


def street(geo, z0, z1, anchors, lane_half=3.5, pitch=4.138, base=1.5):
    """Build avenue: lane 3.5 m, pitch 4.138 m, depth 1.5 m and height 3 m (Ringfall avenue)."""
    for side in (-1, 1):
        z = z0 + pitch / 2
        length = pitch - 1.75
        while z < z1:
            if all(a.kind != 'gap' or _side(a) != side or abs(a.z - z) >= length / 2 + .875 for a in anchors):
                lo = max(z0, z - length / 2)
                hi = min(z1, z + length / 2)
                if hi - lo >= .5:
                    geo.side_solid(side, lane_half, lane_half + base, 0, 3, lo, hi)
                    geo.carve((side * lane_half, side * (lane_half + 1.1), 0, 3, max(lo, hi - 1.6), hi))
            z += pitch
    for a in anchors:
        if a.kind == 'gap':
            geo.openings.append((a.label, 'gap', 1.75, 3, a.x, a.z))
        elif a.kind == 'top':
            geo.top(a.x, a.y, a.z, size=base)
            geo.openings.append((a.label, 'top', base, 0, a.x, a.z))


def piers(geo, z0, z1, anchors, face=3.6, top=14.0, sides=(-1, 1)):
    """Build piers: face 3.6 m, top 14 m and both sides (Ringfall pier)."""
    groups = {}
    for a in anchors:
        if a.kind == 'balcony' and _side(a) in sides:
            groups.setdefault((a.group, _side(a)), []).append(a)
    for (name, side), members in groups.items():
        lo = min(a.z for a in members) - 1.3
        hi = max(a.z for a in members) + 1.3
        geo.side_solid(side, face, face + 3.5, -40, top, lo, hi, 'steel')
        for a in members:
            geo.carve((side * face, side * (face + 1.4), a.y, a.y + 2.7, a.z - .85, a.z + .85))
            geo.carve((side * face, side * (face + (1.4 if a.y >= 8 else 1.05)),
                       a.y, a.y + 2.7, a.z - (6 if a.y >= 8 else 4.5), a.z))
            geo.dark_door(face + 1.4, a.z, side, y=a.y, wide=1.1)
            geo.openings.append((name + ' ' + a.label, 'balcony', 1.7, 2.7, a.x, a.z))


def _clear_of(x, z, used, runs, radius=1.4):
    """Keep a 1.4 m radius clear of stands, runs and sight lines."""
    if any(hypot(x - ux, z - uz) < radius + r for ux, uz, r in used):
        return False
    for (sx, sz), (ex, ez) in runs:
        dx, dz = ex - sx, ez - sz
        length = dx * dx + dz * dz
        if not length:
            continue
        f = max(-.2, min(1.0, ((x - sx) * dx + (z - sz) * dz) / length))
        if hypot(x - sx - dx * f, z - sz - dz * f) < radius + .5:
            return False
    return True


def open_field(geo, z0, z1, anchors, edges=2.4, marks=True, slabs=True):
    """Build field: edges 2.4 m, marks and slabs on (Ringfall run); filler uses Ringfall field dimensions."""
    for side in (-1, 1):
        geo.panel('bone', (side * edges, side * (edges + .2), 0, .08, z0, z1))
    used = [(a.x, a.z, 1.0) for a in anchors]
    runs = []
    for a in anchors:
        if _runner(a):
            runs.append((a.start, (a.x, a.z)))
        runs.append(((0, a.appear * geo.speed), (a.x, a.z - .8)))
        if a.kind == 'cover':
            if _runner(a):
                geo.door_block(_record(a))
                geo.runway(a.start, (a.x, a.z))
            else:
                geo.stander(_record(a))
        elif a.kind == 'top':
            geo.top(a.x, a.y, a.z)
            geo.openings.append((a.label, 'top', 1.4, 0, a.x, a.z))
        if marks:
            geo.panel('glow', (a.x - .25, a.x + .25, -.03, 0, a.z - .25, a.z + .25))
    z = z0 + 4.0
    k = 0
    cycle = (6.0, 9.0, 4.5, 12.0)
    while z < z1:
        side = 1 if k % 2 else -1
        for dx, dz, tall, length in ((5.2, 0.0, 1.8, 1.1), (6.6, 1.6, 2.6, 2.4),
                                     (8.4, -.8, cycle[k % 4], 1.4)):
            x = side * dx
            if _clear_of(x, z + dz, used, runs, radius=1.3):
                geo.column(x, z + dz, tall, wide=1.1, long=length)
                used.append((x, z + dz, .9))
        for side in (-1, 1):
            if _clear_of(side * 11.0, z, used, runs, radius=1.0):
                geo.column(side * 11.0, z, cycle[(k + (side > 0)) % 4] + 2.0, wide=1.3)
        z += 4.14
        k += 1
    if slabs:
        for z in range(int(z0), int(z1), 3):
            for x in (-.7, 0, .7):
                geo.panel('steel', (x - .25, x + .25, -.08, -.03, z, z + 1))


def void(geo, z0, z1, anchors, bridge=1.8):
    """Build a bridge with 1.8 m half-width over a void (Ringfall shaft)."""
    geo.panel('blue', (-bridge, bridge, -.25, 0, z0, z1))
    if not hasattr(geo, 'voids'):
        geo.voids = []
    geo.voids.append((z0, z1))


_BUILDERS = {'open': open_field, 'tight': tight, 'hall': hall, 'street': street, 'side': piers, 'void': void}
_ALLOWED = {'open': {'cover', 'top', 'floor', 'formation'}, 'tight': {'door', 'ledge', 'floor'},
            'hall': {'door', 'balcony', 'floor'}, 'street': {'gap', 'top', 'floor'},
            'side': {'balcony', 'floor'}, 'void': {'bridge', 'floor', 'formation'}}


def build_places(geo, places, anchors):
    """Dispatch place records and report rejected anchors before building."""
    reports = {}
    for p in places:
        key = p['key']
        kind = p['kind'].split()[0].rstrip(',')
        options = dict(p.get('options') or {})
        if kind == 'mixed' or kind not in _BUILDERS:
            kind = options.pop('builder', None)
            kind = {'open_field': 'open', 'piers': 'side'}.get(kind, kind)
            if kind not in _BUILDERS:
                # A place of mixed kind with no builder named: the builder that accepts most of its anchors.
                here = [a.kind for a in anchors if a.place == key and a.kind != 'floor']
                kind = max(_BUILDERS, key=lambda k: (sum(x in _ALLOWED[k] for x in here), -list(_BUILDERS).index(k)))
        builder = _BUILDERS[kind]
        accepted = []
        rejected = []
        for a in (a for a in anchors if a.place == key):
            reason = None
            if not p['z0'] <= a.z <= p['z1']:
                reason = 'outside the place'
            elif a.kind not in _ALLOWED[kind]:
                reason = 'wrong anchor kind for this place'
            elif kind == 'side' and _side(a) not in options.get('sides', (-1, 1)):
                reason = 'outside the built sides'
            elif a.kind in ('door', 'gap', 'top', 'cover', 'ledge') and any(
                b.kind == a.kind and _side(a) == _side(b) and hypot(a.x - b.x, a.z - b.z) < 1.0
                for b in accepted
            ):
                reason = 'two anchors closer than 1 m'
            if reason:
                rejected.append({'anchor': a, 'reason': reason})
            else:
                accepted.append(a)
        if p.get('lane_half') is not None and kind in ('tight', 'hall', 'street'):
            options.setdefault('lane_half', p['lane_half'])
        builder(geo, p['z0'], p['z1'], accepted, **options)
        reports[key] = {'built': accepted, 'unbuilt': rejected, 'builder': kind}
    return reports
