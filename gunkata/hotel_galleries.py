"""The upper floors of Hotel After Hours, built from the chart's own raised spots, and the frames round its runs.

The rooms of a grand hotel have upper floors, and the people the chart puts 4 m up stand on them, not on poles:

    a raised spot at |x| 6     a wall gallery (a mezzanine) on that side: deck top at 4.0 m, its brass-lipped edge
                               at |x| 5.5, an upper wall at |x| 7.6 with a dark doorway behind the figure
    a raised spot at |x| 3     an opera box bowed out from the gallery to |x| 2.5, velvet partitions beside it
    a raised spot in the lane, a gallery bridge across the room (the lobby's crossing, the bandstand catwalk, the
    or a row on both sides     minstrels' gallery over the ballroom doors, the bar's glass-rack gantry, the museum's
                               bridge), its near edge 0.45 m in front of each figure, a parapet behind them

`claim(chart, plan)` reads the spots (`chart.perches`), plans those structures, moves every spot it carries to
`chart.on_scenery` so that no pole perch is added under it, and records the plan for `build`, which
`hotel_dressing.dress` calls with its Dresser. The architecture follows the chart: edit the chart and it moves.

`build` also places what the enemies come out of and run past: a doorway in the side wall where each side-door
runner starts (`chart.side_doors`), frames across the lane every few metres down each guard run and heavy's charge
(a colonnade of marble columns and lit brass arches in the ballroom and bar, bulkheads in the guest corridor, an
enfilade of doorways in the art gallery, fire doors in the service corridor, clearance beams in the garage), a
gate round each obstacle, and cover for floor pop-ins. Frames, gates and cover go through the Dresser without
`fixed`, so one that would hide somebody is left out; decks, walls and doorways are fixed and
`tools/check_sightlines.py` is the judge of them.
"""
from math import pi

from .modelkit import BODY, GLOW, Node

TOP = 4.0                  # deck top: the raised row's feet
UNDER = 3.6                # deck underside
EDGE = 5.5                 # a wall gallery's lane edge, 0.5 m in front of a figure at |x| 6
BACK = 7.6                 # the upper wall's face
WALL = 8.5                 # the lining
BOX_EDGE = 2.5             # an opera box's front, 0.5 m in front of a figure at |x| 3
LIP = .45                  # a bridge's near edge in front of the figures on it
BRIDGE_DEEP = 2.4          # a bridge's depth along the lane, its parapet at the far edge
FRAME_STEP = 2.6           # frames down a run: every spawn within 1.3 m of one along the lane
HEIGHTS = {'lobby': 6.4, 'ballroom': 7.0, 'bar': 7.0, 'gallery': 6.0}


# --------------------------------------------------------------------------
# Planning (pure data: no models)
# --------------------------------------------------------------------------
def _rooms(plan):
    """(name, z0, z1) of the rooms that have upper floors, then the others."""
    hall, hall_end = plan['corridor']
    service, service_end = plan['service']
    return [('lobby', 3.2, plan['drop'] - .8), ('ballroom', plan['drop'] + .8, hall - .2),
            ('corridor', hall, hall_end), ('bar', hall_end + 1.0, plan['bar_end']),
            ('gallery', plan['bar_end'], plan['gallery_end']), ('service', service, service_end),
            ('garage', service_end, plan['finish'] + 30)]


def room_at(plan, z):
    for name, z0, z1 in _rooms(plan):
        if z0 - .8 <= z < z1 + .8:
            return name, z0, z1
    return None, None, None


def _rows(spots):
    """Group spots that stand within 1.6 m of each other along the lane."""
    rows = []
    for spot in sorted(spots, key=lambda s: s[2]):
        if rows and spot[2] - rows[-1][0][2] < 1.6:
            rows[-1].append(spot)
        else:
            rows.append([spot])
    return rows


def _bands(row):
    """The bridge's deck strips (x0, x1, near, far) for the figures of a row nearer the lane than |x| 4.5."""
    inner = [s for s in row if abs(s[0]) < 4.5]
    by_column = {round(s[0] / 3): s[2] for s in inner}
    edges = {}
    for column in (-1, 0, 1):
        if column in by_column:
            edges[column] = by_column[column]
        elif column == 0:
            edges[column] = sum(by_column.values()) / len(by_column)
        else:
            edges[column] = by_column.get(0, sum(by_column.values()) / len(by_column))
    span = {-1: (-EDGE, -1.5), 0: (-1.5, 1.5), 1: (1.5, EDGE)}
    bands = [(span[c][0], span[c][1], edges[c] - LIP, edges[c] - LIP + BRIDGE_DEEP) for c in (-1, 0, 1)]
    # A figure in front of another in the same column: the strip steps out to it, LIP in front of its feet, and
    # runs back to the strip of the one behind (no parapet between them: `_bridge` leaves it out).
    for column in (-1, 0, 1):
        zs = sorted(s[2] for s in inner if round(s[0] / 3) == column)
        for near, behind in zip(zs, zs[1:]):
            if behind - near > .05:
                bands.append((span[column][0], span[column][1], near - LIP, behind - LIP))
    return bands


def _merge(intervals, gap):
    out = []
    for a, b in sorted(intervals):
        if out and a - out[-1][1] < gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [tuple(i) for i in out]


def _cut(intervals, holes):
    out = []
    for a, b in intervals:
        pieces = [(a, b)]
        for h0, h1 in holes:
            pieces = [p for q in pieces for p in ((q[0], min(q[1], h0)), (max(q[0], h1), q[1])) if p[1] - p[0] > .3]
        out += pieces
    return out


def _charges(chart):
    """Where guards and the heavies' charges come from: [(z0, z1, room z)] stretches of the lane, merged."""
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    spans = []
    for seconds, row in chart.rows.items():
        for target in row['targets']:
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            col, level = (int(v) for v in target['placement'].split(','))
            x = col * 3 + offset[0]
            base = seconds * 3 + reach[target['distance']] + offset[2]
            if target['enemyType'] == 'Shield':
                spans.append((base + 4.0, base + 6.0))          # it appears 5 m beyond its action point and runs in
            elif (level == 0 and abs(x) <= 1.0 and target['enemyType'] in ('Tough', 'ChuckNorris')
                    and not target['enemySequence'].startswith(('BeatSpawn', '__Robot'))):
                spans.append((base - 4.0, base + 7.0))
    return _merge(spans, 4.0)


def claim(chart, plan):
    """Plan the upper floors for the chart's raised spots and take those spots off the perch list."""
    spots = list(chart.perches)
    side_holes = {1: [], -1: []}
    mezz = plan.get('mezzanine_z')
    if mezz is not None:
        side_holes[1].append((mezz - 3.75, mezz + 3.75))
    gallery_room = next(r for r in _rooms(plan) if r[0] == 'gallery')
    glass = [lo for side, lo, hi in plan.get('open', ()) if side == -1 and gallery_room[1] < lo < gallery_room[2]]
    if glass:
        # The helicopter's tracers and the shot-out sashes on the left of the gallery: no deck from there on.
        side_holes[-1].append((min(glass) - .6, gallery_room[2] + 1))

    claimed, figures, boxes, bridges, needs = [], [], [], [], {}
    for row in _rows(spots):
        name, z0, z1 = room_at(plan, row[0][2])
        if name not in HEIGHTS or any(abs(s[1] - TOP) > .05 for s in row):
            continue
        inner = [s for s in row if abs(s[0]) < 4.5]
        bridge = inner and (any(abs(s[0]) < 1.5 for s in inner) or len({s[0] > 0 for s in inner}) > 1)
        if bridge:
            bands = _bands(row)
            near, far = min(b[2] for b in bands), max(b[3] for b in bands)
            if name == 'ballroom':
                far = min(far, z1 + .15)                       # the doors' wall closes the room
                bands = [(a, b, n, min(f, far)) for a, b, n, f in bands]
            bridges.append({'room': name, 'bands': bands, 'z': (near + far) / 2, 'spots': inner})
            for side in (-1, 1):
                needs.setdefault((name, side), []).append((near - .6, far + .6))
            claimed += inner
        for s in row:
            if abs(s[0]) >= 4.5:
                side = 1 if s[0] > 0 else -1
                figures.append({'room': name, 'side': side, 'z': s[2]})
                needs.setdefault((name, side), []).append((s[2] - 2.5, s[2] + 2.0, s[2]))
                claimed.append(s)
            elif not bridge:
                side = 1 if s[0] > 0 else -1
                boxes.append({'room': name, 'side': side, 'z': s[2]})
                needs.setdefault((name, side), []).append((s[2] - 2.0, s[2] + 2.0))
                claimed.append(s)

    galleries = []
    for (name, side), spans in needs.items():
        _, z0, z1 = next(r for r in _rooms(plan) if r[0] == name)
        # A gallery stops 0.1 m short of the room's end, unless a figure stands in the doorway to the next room
        # (the rooms meet 0.8 m past it): then its end runs on to 0.35 m past the figure's feet.
        def end(span):
            if len(span) > 2:
                return min(span[1], max(z1 - .1, min(span[2] + .35, z1 + .7)))
            return min(span[1], z1 - .1)
        spans = [(max(span[0], z0 + .3), end(span)) for span in spans]
        # Three or more on one side of a room: one gallery the length of the room between them; fewer: balconies.
        merged = _merge(spans, 1000.0 if len(spans) >= 3 else 9.0)
        for a, b in _cut(merged, side_holes[side]):
            galleries.append({'room': name, 'side': side, 'z0': a, 'z1': b})

    # Every claimed spot must have a deck under it: check before taking it off the perch list.
    def carried(s):
        side = 1 if s[0] > 0 else -1
        if abs(s[0]) >= 4.5 or any(b['side'] == side and abs(b['z'] - s[2]) < .01 for b in boxes):
            return any(g['side'] == side and g['z0'] <= s[2] <= g['z1'] for g in galleries)
        return any(x0 <= s[0] <= x1 and n <= s[2] <= f for b in bridges for x0, x1, n, f in b['bands'])

    taken = [s for s in claimed if carried(s)]
    chart.perches = [s for s in spots if s not in taken]
    chart.on_scenery = [*chart.on_scenery, *taken]

    doors = [(side, z) for _, side, z in getattr(chart, 'side_doors', ())]
    keep_out = plan.setdefault('keep_out', [])
    for side, z in doors:
        keep_out.append((min(side * 2.9, side * 8.7), max(side * 2.9, side * 8.7), z - 1.4, z + 1.4))
    set_pieces = list(keep_out)
    obstacles, cover = [], []
    gallery = next(r for r in _rooms(plan) if r[0] == 'gallery')
    for seconds, row in chart.rows.items():
        for _ in (*row.get('obstacles', ()), *row.get('dynamicObstacles', ())):
            obstacles.append(seconds * 3 + .5)
        for target in row['targets']:
            if target['enemyType'] == 'Shield' or not target['enemySequence'].startswith('BeatSpawn'):
                continue
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            col, level = (int(v) for v in target['placement'].split(','))
            x = col * 3 + offset[0]
            z = seconds * 3 + {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}[target['distance']] + offset[2]
            if level or offset[1] > .5 or not gallery[1] <= z < gallery[2]:
                continue
            side = 1 if x > 0 else -1
            if z < gallery[1] + 20:
                # Out from behind the wreck of the chandelier that came down at the gallery's door.
                cover.append(('HotelChandelierWreck', side * max(2.7, abs(x) + 1.3), z + .9))
            elif abs(x) >= 2.4:
                cover.append(('HotelVitrine', side * (abs(x) + 1.15), z))
    plan['galleries'] = {'galleries': galleries, 'set_pieces': set_pieces, 'obstacles': sorted(obstacles),
                         'cover': cover, 'figures': figures, 'boxes': boxes, 'bridges': bridges,
                         'doors': doors, 'charges': _charges(chart),
                         'windows': list(plan.get('windows', ())), 'rooms': _rooms(plan)}
    return plan['galleries']


# --------------------------------------------------------------------------
# Models. Wall pieces are built for the right-hand side with the lane at x = 0 (placed at x 0, yaw 0 or pi).
# --------------------------------------------------------------------------
def _deck(p):
    """Four metres of gallery floor: marble slab, red carpet, a brass lip with a lit strip, a corbel at the wall."""
    root = Node('HotelGalleryDeck')
    root.shape(BODY).box(((EDGE + WALL) / 2, (UNDER + TOP - .08) / 2, 0), (WALL - EDGE, TOP - .08 - UNDER, 4.0))
    root.shape(p.red).box(((EDGE + .12 + WALL) / 2, TOP - .04, 0), (WALL - EDGE - .12, .08, 4.0))
    root.shape(p.gold).box((EDGE + .03, (UNDER + TOP) / 2, 0), (.06, TOP - UNDER, 4.0))
    root.shape(GLOW).box((EDGE + .12, UNDER - .04, 0), (.06, .05, 3.9))
    root.shape(p.bone).box((WALL - .3, UNDER - .45, 0), (.6, .9, .5), taper=(1.6, 1.0))
    root.shape(p.gold).box((WALL - .3, UNDER - .95, 0), (.3, .12, .3))
    return root


def _upper_wall(p, height):
    root = Node(f'HotelGalleryWall{height * 10:.0f}')
    root.shape(BODY).box((BACK + .15, (TOP + height) / 2, 0), (.3, height - TOP, 4.0))
    root.shape(p.gold).box((BACK - .02, TOP + .95, 0), (.04, .06, 4.0))
    root.shape(p.gold).box((BACK - .06, height - .12, 0), (.12, .16, 4.0))
    root.shape(GLOW).box((BACK - .08, TOP + 1.9, 1.2), (.1, .28, .2), taper=(1.4, 1.3))
    return root


def _doorway(p, height):
    """2.4 m of upper wall with a dark doorway behind a figure on the gallery."""
    root = Node(f'HotelGalleryDoor{height * 10:.0f}')
    wall = root.shape(BODY)
    for end in (-1, 1):
        wall.box((BACK + .15, (TOP + height) / 2, end * .9), (.3, height - TOP, .6))
        wall.box((BACK + .5, TOP + 1.15, end * .62), (.4, 2.3, .04))                     # the passage's sides
        root.shape(p.gold).box((BACK - .03, TOP + 1.17, end * .64), (.06, 2.34, .08))   # architrave
    wall.box((BACK + .15, (TOP + 2.3 + height) / 2, 0), (.3, height - TOP - 2.3, 1.2))
    root.shape(p.gold).box((BACK - .03, TOP + 2.36, 0), (.06, .1, 1.36))
    root.shape(p.black).box((BACK + .68, TOP + 1.15, 0), (.04, 2.3, 1.2))                # the dark beyond
    root.shape(GLOW).box((BACK - .05, TOP + 2.55, 0), (.04, .12, .5))
    root.shape(p.gold).box((BACK - .02, TOP + .95, 0), (.04, .06, 2.4))
    root.shape(p.gold).box((BACK - .06, height - .12, 0), (.12, .16, 2.4))
    return root


def _rail(p):
    """Two metres of brass balustrade on the gallery's edge: rail, foot rail, two balusters."""
    root = Node('HotelGalleryRail')
    brass = root.shape(p.gold)
    brass.box((EDGE + .08, TOP + 1.0, 0), (.07, .07, 2.0))
    brass.box((EDGE + .08, TOP + .1, 0), (.05, .05, 2.0))
    for z in (-.5, .5):
        brass.box((EDGE + .08, TOP + .55, z), (.04, .9, .04))
    return root


def _opera_box(p, ends=(-1, 1)):
    """A bowed box off the gallery for a figure at |x| 3: no rail in front of the feet, velvet partitions beside.

    `ends` are the partitions it has: -1 the near one, 1 the far one. A partition is left out where it would stand
    between the player and somebody on the gallery behind the box.
    """
    root = Node('HotelOperaBox' + {(-1, 1): '', (1,): 'Far', (-1,): 'Near', (): 'Open'}[tuple(ends)])
    front = [(BOX_EDGE + .8 * (z / 1.5) ** 2, z) for z in (-1.5, -1.0, -.5, 0.0, .5, 1.0, 1.5)]
    outline = front + [(EDGE + .1, 1.5), (EDGE + .1, -1.5)]
    root.shape(BODY).profile(outline, UNDER, TOP - .08, axis='y')
    root.shape(p.red).profile(outline, TOP - .08, TOP, axis='y')
    for (xa, za), (xb, zb) in zip(front, front[1:]):
        root.shape(p.gold).box(((xa + xb) / 2, UNDER + .05, (za + zb) / 2), (abs(xb - xa) + .06, .1, abs(zb - za) + .02))
        root.shape(GLOW).box(((xa + xb) / 2 + .1, UNDER - .04, (za + zb) / 2), (abs(xb - xa) + .04, .04, abs(zb - za)))
    for end in ends:
        z = end * 1.55
        root.shape(p.red).box((4.55, TOP + 1.05, z), (1.9, 2.1, .1))                        # velvet partition
        root.shape(p.gold).box((4.55, TOP + 2.14, z), (1.94, .08, .14))
        root.shape(p.gold).box((3.6, TOP + 1.07, z), (.12, 2.14, .14))                      # its brass post, beside
    root.shape(p.bone).box((4.5, UNDER - .35, 0), (2.0, .7, 2.6), taper=(1.0, 1.0))         # the console under it
    root.shape(p.gold).box((3.45, UNDER - .7, 0), (.14, .14, 1.2))
    return root


def _bridge(name, bands, p):
    """A gallery bridge across the room in strips stepped to the figures on it, a parapet behind them."""
    root = Node(name)
    for x0, x1, near, far in bands:
        mid, wide, deep = (x0 + x1) / 2, x1 - x0, far - near
        root.shape(BODY).box((mid, (UNDER + TOP - .08) / 2, (near + far) / 2), (wide, TOP - .08 - UNDER, deep))
        root.shape(p.red).box((mid, TOP - .04, (near + far) / 2), (wide, .08, deep))
        root.shape(p.gold).box((mid, (UNDER + TOP) / 2, near + .03), (wide, TOP - UNDER, .06))
        root.shape(GLOW).box((mid, UNDER - .04, near + .12), (wide - .1, .05, .06))
        if any(b[:2] == (x0, x1) and abs(b[2] - far) < .01 for b in bands):
            continue                    # a stepped strip: the deck runs on to the figure behind, no parapet between
        root.shape(p.bone).box((mid, TOP + .55, far - .13), (wide, 1.1, .26))              # parapet behind them
        root.shape(p.gold).box((mid, TOP + 1.14, far - .13), (wide + .02, .08, .32))
        root.shape(p.gold).box((mid, UNDER - .15, far - .3), (wide, .3, .2))               # girder under the far edge
    return root


def _side_doorway(p):
    """A doorway in the side wall a runner comes out of: deep marble jambs, a dark opening, the leaf open."""
    root = Node('HotelSideDoorway')
    stone = root.shape(p.bone)
    for end in (-1, 1):
        stone.box((-.75, 1.3, end * .9), (1.5, 2.6, .5))
    stone.box((-.75, 2.9, 0), (1.5, .6, 2.3))
    root.shape(p.gold).box((-.8, 3.24, 0), (1.6, .1, 2.5))
    root.shape(p.black).box((-.03, 1.3, 0), (.04, 2.6, 1.32))
    root.shape(GLOW).box((-1.52, 2.9, 0), (.03, .2, .6))
    root.shape(p.blue).box((-.07, 1.2, 1.75), (.05, 2.4, 1.0))                               # the leaf, open flat
    root.shape(p.fgold).box((-.11, 1.6, 1.4), (.02, .12, .18))
    return root


def _colonnade(p):
    """A pair of marble columns under a lit brass arch over the lane: the club's rig, the bar's colonnade."""
    root = Node('HotelColonnade')
    for side in (-1, 1):
        x = side * 1.8
        root.shape(p.bone).box((x, 1.33, 0), (.34, 2.46, .34))
        root.shape(p.gold).box((x + side * .02, .08, 0), (.36, .16, .44))
        root.shape(p.gold).box((x + side * .02, 2.6, 0), (.36, .12, .44))
    root.shape(p.gold).box((0, 2.86, 0), (4.1, .4, .3))
    root.shape(GLOW).box((0, 2.645, -.12), (3.1, .03, .05))
    root.shape(GLOW).box((0, 2.86, -.16), (.5, .2, .03))
    return root


def _enfilade(p):
    """A marble doorway between two rooms of the museum: piers and an arched head with a keystone."""
    root = Node('HotelEnfilade')
    stone = root.shape(p.bone)
    for side in (-1, 1):
        stone.box((side * 1.85, 1.4, 0), (.44, 2.8, .6))
        stone.box((side * 1.7, 2.75, 0), (.2, .3, .6), taper=(1.0, 1.0))
    stone.profile(((-2.07, 2.65), (-1.1, 2.75), (0, 2.8), (1.1, 2.75), (2.07, 2.65), (2.07, 3.5), (-2.07, 3.5)),
                  -.3, .3, axis='z')
    root.shape(p.gold).box((0, 3.2, -.31), (.3, .5, .04))
    root.shape(GLOW).box((0, 3.6, -.25), (1.6, .05, .05))
    return root


def _bulkhead(p, wide=4.7):
    """A soffit across the guest corridor with a pilaster at each wall and a lamp on each."""
    root = Node('HotelBulkhead')
    root.shape(BODY).box((0, 2.95, 0), (2 * wide, .5, .45))
    root.shape(p.bone).box((0, 2.68, 0), (2 * wide, .04, .5))
    for side in (-1, 1):
        root.shape(p.bone).box((side * (wide - .15), 1.35, 0), (.3, 2.7, .45))
        root.shape(GLOW).box((side * (wide - .33), 2.2, -.1), (.06, .26, .16))
    root.shape(GLOW).box((0, 2.64, 0), (1.2, .03, .1))
    return root


def _fire_door(p, wide=4.7):
    """A fire door across the service corridor, both leaves held open against the walls."""
    root = Node('HotelFireDoor')
    steel = root.shape(p.gunmetal)
    steel.box((0, 2.95, 0), (2 * wide, .5, .3))
    for side in (-1, 1):
        steel.box((side * (wide - .15), 1.35, 0), (.3, 2.7, .3))
        root.shape(p.red).box((side * (wide - .36), 1.25, .75), (.06, 2.4, 1.2))         # a leaf, open flat
        root.shape(p.fbone).box((side * (wide - .4), 1.5, .5), (.02, .3, .3))
    root.shape(GLOW).box((0, 3.05, -.17), (.9, .22, .03))                                  # the exit sign
    root.shape(p.fred).box((0, 2.68, 0), (2 * wide - .7, .04, .32))
    return root


def _clearance(p):
    """A concrete beam across the garage on two columns, a striped clearance bar hanging under it."""
    root = Node('HotelClearanceBeam')
    root.shape(p.bone).box((0, 3.2, 0), (10.4, .6, .5))
    for side in (-1, 1):
        root.shape(p.bone).box((side * 4.2, 1.45, 0), (.5, 2.9, .5))
        root.shape(p.fgold).box((side * 4.2, 1.1, 0), (.52, .4, .52))
        root.shape(p.gunmetal).box((side * 2.0, 2.82, 0), (.03, .16, .03))
    for index in range(10):
        x = -2.25 + index * .5
        root.shape(p.fgold if index % 2 else p.black).box((x, 2.68, 0), (.5, .12, .12))
    root.shape(GLOW).box((0, 2.88, -.26), (2.0, .06, .03))
    return root


def _gate(name, p, material, glow=True):
    """A doorway round an obstacle: jambs just outside the lane and a head over it, above the duck bar's top."""
    def build(_p):
        root = Node(name)
        stone = root.shape(material(_p))
        for side in (-1, 1):
            stone.box((side * 2.65, 1.33, 0), (.4, 2.66, .5))
            root.shape(_p.gold).box((side * 2.65, .08, 0), (.5, .16, .6))
        stone.box((0, 2.95, 0), (5.7, .6, .5))
        root.shape(_p.gold).box((0, 3.3, 0), (5.9, .1, .6))
        if glow:
            root.shape(GLOW).box((0, 2.64, -.1), (3.6, .03, .06))
        return root
    return build


def _wreck(p):
    """The fallen chandelier's wreck: a bent brass ring and a heap of crystal, chest high."""
    root = Node('HotelChandelierWreck')
    root.shape(p.gold).profile(((-.9, 0), (.9, 0), (.7, .9), (-.5, 1.2)), -.5, .5, axis='z')
    root.shape(p.gold).tube((-1.0, .3, -.4), (.9, 1.1, .3), .06, sides=5)
    root.shape(GLOW).box((.1, .5, -.52), (1.1, .5, .04), taper=(.6, 1))
    root.shape(p.white).box((-.4, 1.25, .1), (.3, .3, .3))
    return root


def _vitrine(p):
    """A museum display case: a plinth with a lit glass case on it, waist high."""
    root = Node('HotelVitrine')
    root.shape(p.black).box((0, .45, 0), (.8, .9, 1.0))
    root.shape(p.gold).box((0, .92, 0), (.84, .04, 1.04))
    root.shape(GLOW).box((0, 1.15, 0), (.7, .42, .9), taper=(.96, .96))
    return root


MODELS = {
    'HotelGalleryDeck': _deck, 'HotelGalleryRail': _rail, 'HotelOperaBox': _opera_box,
    'HotelOperaBoxFar': lambda p: _opera_box(p, (1,)), 'HotelOperaBoxNear': lambda p: _opera_box(p, (-1,)),
    'HotelOperaBoxOpen': lambda p: _opera_box(p, ()), 'HotelSideDoorway': _side_doorway, 'HotelColonnade': _colonnade, 'HotelEnfilade': _enfilade,
    'HotelBulkhead': _bulkhead, 'HotelFireDoor': _fire_door, 'HotelClearanceBeam': _clearance,
    'HotelChandelierWreck': _wreck, 'HotelVitrine': _vitrine,
    'HotelGateLobby': _gate('HotelGateLobby', None, lambda p: p.bone),
    'HotelGateCorridor': _gate('HotelGateCorridor', None, lambda p: p.bone),
    'HotelGateBar': _gate('HotelGateBar', None, lambda p: p.bone),
    'HotelGateGallery': _gate('HotelGateGallery', None, lambda p: p.bone),
    'HotelGateService': _gate('HotelGateService', None, lambda p: p.gunmetal),
    'HotelGateGarage': _gate('HotelGateGarage', None, lambda p: p.bone, glow=False),
}
for _h in sorted(set(HEIGHTS.values())):
    MODELS[f'HotelGalleryWall{_h * 10:.0f}'] = (lambda h: lambda p: _upper_wall(p, h))(_h)
    MODELS[f'HotelGalleryDoor{_h * 10:.0f}'] = (lambda h: lambda p: _doorway(p, h))(_h)

FRAMES = {'lobby': 'HotelColonnade', 'ballroom': 'HotelColonnade', 'bar': 'HotelColonnade',
          'corridor': 'HotelBulkhead', 'gallery': 'HotelEnfilade', 'service': 'HotelFireDoor',
          'garage': 'HotelClearanceBeam'}
GATES = {'lobby': 'HotelGateLobby', 'ballroom': 'HotelGateLobby', 'corridor': 'HotelGateCorridor',
         'bar': 'HotelGateBar', 'gallery': 'HotelGateGallery', 'service': 'HotelGateService',
         'garage': 'HotelGateGarage'}


# --------------------------------------------------------------------------
# Placement
# --------------------------------------------------------------------------
def _fill(start, end, module):
    count = max(1, round((end - start) / module))
    length = (end - start) / count
    return [(start + (i + .5) * length, length / module) for i in range(count)]


def _free(start, end, holes):
    """start..end without the holes, as intervals."""
    return [(a, b) for a, b in _cut([(start, end)], holes)]


def build(d, plan):
    spec = plan['galleries']
    for key, builder in MODELS.items():
        d.register(key, builder)
    placed = {'galleries': 0, 'boxes': 0, 'bridges': 0, 'doors': 0, 'frames': 0, 'gates': 0, 'cover': 0}

    def put(key, x, z, side=1, **options):
        return d.put(key, x, z, yaw=0 if side > 0 else pi, **options)

    # Galleries: deck, upper wall with doorways behind the figures, balustrade except where somebody stands.
    for g in spec['galleries']:
        side, z0, z1, room = g['side'], g['z0'], g['z1'], g['room']
        height = HEIGHTS[room]
        for z, stretch in _fill(z0, z1, 4.0):
            put('HotelGalleryDeck', 0, z, side, stretch=stretch, fixed=True)
        mine = [f['z'] for f in spec['figures'] if f['side'] == side and z0 <= f['z'] <= z1]
        boxes = [b['z'] for b in spec['boxes'] if b['side'] == side and z0 <= b['z'] <= z1]
        doors = sorted(mine + boxes)
        glazed = any(s == side and a < z1 and b > z0 for s, a, b in spec['windows'])
        door_holes = [(z - 1.2, z + 1.2) for z in doors]
        for z in doors:
            put(f'HotelGalleryDoor{height * 10:.0f}', 0, z, side, fixed=True)
        if not glazed:
            for a, b in _free(z0, z1, door_holes):
                for z, stretch in _fill(a, b, 4.0):
                    put(f'HotelGalleryWall{height * 10:.0f}', 0, z, side, stretch=stretch, fixed=True)
        rail_holes = [(z - 4.0, z + 1.5) for z in mine] + [(z - 1.7, z + 1.7) for z in boxes]
        rail_holes += [(min(b[2] for b in br['bands']) - .2, max(b[3] for b in br['bands']) + .2)
                       for br in spec['bridges'] if z0 - 3 < br['z'] < z1 + 3]
        for a, b in _free(z0 + .1, z1 - .1, rail_holes):
            if b - a > 1.0:
                for z, stretch in _fill(a, b, 2.0):
                    put('HotelGalleryRail', 0, z, side, stretch=stretch)
        placed['galleries'] += 1
    for b in spec['boxes']:
        # Model z runs the other way on the left (yaw pi): its "near" partition is then at +z in local terms.
        behind = [f['z'] - b['z'] for f in spec['figures'] if f['side'] == b['side']]
        ends = [end for end, lo, hi in ((-1, -1.0, 4.0), (1, 2.0, 7.0)) if not any(lo <= dz <= hi for dz in behind)]
        if b['side'] < 0:
            ends = sorted(-end for end in ends)
        key = 'HotelOperaBox' + {(-1, 1): '', (1,): 'Far', (-1,): 'Near', (): 'Open'}[tuple(ends)]
        put(key, 0, b['z'], b['side'], fixed=True)
        placed['boxes'] += 1
    for index, br in enumerate(spec['bridges']):
        name = f'HotelBridge{index}'
        zc = br['z']
        bands = [(x0, x1, n - zc, f - zc) for x0, x1, n, f in br['bands']]
        d.register(name, lambda p, name=name, bands=bands: _bridge(name, bands, p))
        d.put(name, 0, zc, fixed=True)
        placed['bridges'] += 1

    # Side doorways where the runners start (docs/layout.md, "How enemies enter", A).
    for side, z in spec['doors']:
        put('HotelSideDoorway', side * WALL, z, side, fixed=True)
        placed['doors'] += 1

    # Frames down each guard run and charge: every spawn within about a metre of one along the lane.
    for a, b in spec['charges']:
        z = a
        while z <= b + .01:
            room = room_at(plan, z)[0]
            key = FRAMES.get(room)
            if key:
                for shift in (0, .6, -.6, 1.2, -1.2):
                    if put(key, 0, z + shift, fine=True):
                        placed['frames'] += 1
                        break
            z += FRAME_STEP

    # Gates round the obstacles: jambs within 3 m either side, a head above the duck bar.
    pieces = spec['set_pieces']
    for z in spec['obstacles']:
        room = room_at(plan, z)[0]
        key = GATES.get(room)
        if any(x0 < 2.9 and x1 > -2.9 and z0 < z + .35 and z1 > z - .35 for x0, x1, z0, z1 in pieces):
            continue
        if key and put(key, 0, z, keep=False, fine=True):
            placed['gates'] += 1

    # Cover for the floor pop-ins the plan names: [(key, x, z)].
    for key, x, z in spec['cover']:
        if put(key, x, z, 1 if x > 0 else -1):
            placed['cover'] += 1
    spec['placed'] = placed
    return placed


if __name__ == '__main__':
    from .hotel_stunts import hotel_plan
    from .scenes import GENESIS_BLAST, GENESIS_DROP, genesis_chart
    from .hotel_dressing import dress

    chart = genesis_chart(235.0)
    plan, _ = hotel_plan(chart, GENESIS_DROP, GENESIS_BLAST, 235.0)
    spec = claim(chart, plan)
    dressing = dress(chart.beat_data(), True, plan)
    print(spec['placed'], 'left on perches:', chart.perches)
    for g in spec['galleries']:
        print(f"  gallery {g['room']:9s} side {g['side']:+d} z {g['z0']:.1f}-{g['z1']:.1f}")
    for b in spec['bridges']:
        print(f"  bridge {b['room']:9s} z {b['z']:.1f}", [(round(x0, 1), round(n, 1), round(f, 1)) for x0, _, n, f in b['bands']])
    print('  charges', [(round(a), round(b)) for a, b in spec['charges']])
