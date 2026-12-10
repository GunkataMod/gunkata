"""Paper approximations of support, openings, routes and sight lines."""
from math import hypot


def _intersects(start, end, box):
    """Approximate a segment against an axis-aligned box with a slab test."""
    low, high = 0.0, 1.0
    for i in range(3):
        delta = end[i] - start[i]
        lo, hi = box[2 * i:2 * i + 2]
        if abs(delta) < 1e-10:
            if not lo < start[i] < hi:
                return False
            continue
        a, b = sorted(((lo - start[i]) / delta, (hi - start[i]) / delta))
        low, high = max(low, a), min(high, b)
        if low >= high:
            return False
    return high > 0 and low < 1


# Where the eye is and what of the enemy it looks for: the same as tools/check_sightlines.py (an eye 1.65 m up on the
# lane's centre line, the torso and the head of an enemy). An enemy is unseen only when every one of them is hidden.
EYE = 1.65
BODY_POINTS = (1.04, 1.64)


def measured_opening(boxes, a, reach=4.0):
    """The width of the free gap an anchor stands in, measured from the solids when no builder registered it: along
    the route for a stand beside the lane (a gap in a side wall), across it for one near the centre line (a
    threshold). Solids are looked for at body height (0.5-1.7 m above the feet) within `reach` on both sides; None
    when one side is open (no wall within reach: not an opening)."""
    y0, y1 = a.y + .5, a.y + 1.7
    side = abs(a.x) >= 1.5
    lo = hi = None
    for b in boxes:
        if b[3] <= y0 or b[2] >= y1:
            continue
        if side:
            if not b[0] < a.x < b[1]:
                continue
            if b[5] <= a.z and (lo is None or a.z - b[5] < lo):
                lo = a.z - b[5]
            if b[4] >= a.z and (hi is None or b[4] - a.z < hi):
                hi = b[4] - a.z
        else:
            if not b[4] < a.z < b[5]:
                continue
            if b[1] <= a.x and (lo is None or a.x - b[1] < lo):
                lo = a.x - b[1]
            if b[0] >= a.x and (hi is None or b[0] - a.x < hi):
                hi = b[0] - a.x
    if lo is None or hi is None or lo > reach or hi > reach:
        return None
    return round(lo + hi, 2)


def check_places(geo, anchors, speed=3.0):
    """Approximate support, opening widths, body routes and sight on paper.

    Sight: from where the player is on the anchor's beat (its row time `t`, when the anchor has one; 12 m back from
    it otherwise), the torso or the head must be in view: the rule check_sightlines applies to the built level."""
    surfaces = geo.surfaces()
    boxes = [box for groups in geo.carved().values() for mat, items in groups.items()
             if not isinstance(mat, tuple) for box in items]
    records = []
    for a in anchors:
        supported = any(x0 <= a.x <= x1 and z0 <= a.z <= z1 and abs(y - a.y) <= .15
                        for x0, x1, z0, z1, y in surfaces)
        void = any(z0 <= a.z <= z1 for z0, z1 in getattr(geo, 'voids', []))
        solid_below = any(b[0] < a.x < b[1] and b[4] < a.z < b[5] and b[2] <= 0 < b[3] for b in boxes)
        stands = supported or (abs(a.y) <= .15 and not void and not solid_below)
        opening = None
        if a.kind in ('door', 'gap', 'balcony'):
            # A stand is in its opening, or in front of it: a bay's door is at its back, a colonnade's gap at the
            # wall line. Look 1.5 m along the route and up to 3 m outward on the stand's own side.
            candidates = [o for o in geo.openings if hypot(o[4] - a.x, o[5] - a.z) <= 1.5
                          or (abs(o[5] - a.z) <= 1.5 and o[4] * a.x > 0 and 0 <= abs(o[4]) - abs(a.x) <= 3.0)]
            nearest = min(candidates, key=lambda o: hypot(o[4] - a.x, o[5] - a.z), default=None)
            if nearest is not None:
                opening = {'found': True, 'width': nearest[2], 'ok': .75 <= nearest[2] <= 2.75, 'by': 'registered'}
            else:
                width = measured_opening(boxes, a)
                if width is None and abs(a.x) < 1.5:
                    # on the centre line with no static solid either side: a gate or door that is a staged model
                    # (it opens on a cue), which this static geometry does not hold. Not judged on paper.
                    opening = {'found': None, 'width': None, 'by': 'staged model', 'ok': True}
                else:
                    opening = {'found': width is not None, 'width': width, 'by': 'geometry',
                               'ok': width is not None and .75 <= width <= 2.75}
        clear = True
        if a.start is not None and a.arrival in ('run', 'guard'):
            for box in boxes:
                if box[3] <= .3 or box[2] >= 1.8:
                    continue
                flat = (box[0], box[1], -1, 1, box[4], box[5])
                if _intersects((a.start[0], 0, a.start[1]), (a.x, 0, a.z), flat):
                    clear = False
                    break
        due = (a.raw or {}).get('t')
        eye = (0.0, EYE, due * speed if due is not None else a.z - 12)
        seen = any(not any(_intersects(eye, (a.x, a.y + h, a.z), b) for b in boxes) for h in BODY_POINTS)
        records.append({'anchor': a, 'stands': stands, 'opening': opening, 'runway_clear': clear,
                        'seen_from_12m': seen})        # (key kept for callers: 'seen on its beat, or from 12 m')
    return records


def summary(records):
    """Count paper-check failures for each test."""
    return {'anchors': len(records), 'stands': sum(not r['stands'] for r in records),
            'opening': sum(r['opening'] is not None and not r['opening']['ok'] for r in records),
            'runway_clear': sum(not r['runway_clear'] for r in records),
            'seen_from_12m': sum(not r['seen_from_12m'] for r in records)}


def ringfall_geometry(duration=238.336):
    """Ringfall's static geometry exactly as its build makes it (gunkata/levels/halo_ringfall.world: the places, the
    dress that adds to them, the carved paths), with its ground's voids. Moving models (gates, bulkhead leaves,
    falling plates) are not in it: anchors that stand on them are reported as unsupported on paper."""
    import warnings
    from ..levels import halo_ringfall as ring
    from ..levels import halo_ringfall_dress as dress
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        chart = dress.chart(duration, ring.DATA)
        w = ring.world(chart, True)
    geo = w.geo
    geo.voids = [(248.5, ring.FAR_GATE), (ring.CONTROL_GATE + .8, ring.EXIT_GATE - .8)]
    return geo


if __name__ == '__main__':
    from pathlib import Path
    from .anchors import load_anchors
    from ..levels import halo_ringfall as ring
    _, anchors = load_anchors(Path(ring.__file__).with_name('halo_ringfall_anchors.json'))
    print(summary(check_places(ringfall_geometry(), anchors)))
