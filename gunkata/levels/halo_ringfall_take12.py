"""Halo take 12: take 11 with the one idea of the transplant test (slice T) that the owner liked and that fits.

The owner on the A/B clips (take 11 against slice T): A is "more sensical", B "a lot more confused", but "the
lowered platform", "the area that has the floor gone, that's better" and "some of the enemies ... how they enter are
better". So the hall's floor opens on a pit (z 379-390, crossed in bars 91-92): the player crosses on a lit
walkway, and men come out of doors in the pit's far wall and run along lowered plates below the track at it. Only
the idea is taken: the rows are this level's own, timed to our song's measured onsets (the hi-hat of 91.3, 91.4 and
92.1), and they replace take 11's gallery rows (H3, 91.2-91.3) and the two balcony men of H4 (94.1, 94.2.5: men at
the top of the view) instead of piling on.

The figure, THE PIT: left, right, then a mirrored pair, the pit's two walls answering each other. Each side has
one lowered plate 2 m below the track (the first version gave each man his own deck at his own depth: the lower
pair ran under the upper men's decks, check_paths). Nobody is due within 1 s of a horn answer (88, 93.1, 96) or of the approved punches (90.3.5, 95.1); every man
runs at the player on a diagonal (he faces the player, not along the wall), on a plate, and is seen over the pit's
near edge from his appearance on. The hole stops short of the two punch runners' runs (90.3.5 ends at z 372-378,
95.1 runs at z 390-397): they keep the floor they had. A first version put the pit to z 400 with its men restated on
94.1-94.2; the 95.1 runner's run then needed a catwalk across the pit, and it hid those men (S1, S2, S3).

Off while the slice T test build is on (GUNKATA_HALO_SLICE): that build is take 11 with the transplant, unchanged.
"""
from . import halo_ringfall_slice as SLICE_T

ON = not SLICE_T.ON
PIT = (379.0, 390.0)              # z: the hall's floor is gone between them
VOID = (376.0, 392.0)             # the ground's 8 m halves dropped under it; the rest of them is floored by slabs
FLOOR = -7.0                      # the pit's floor
WALL = 4.5                        # the pit's side walls stand under the hall's walls

# take 11's rows that the pit's men replace (H3: the gallery across the hall; the two balcony men of H4)
REPLACED = {'hall|124.560|-2.50', 'hall|124.560|-1.30', 'hall|124.905|+1.30', 'hall|124.905|+2.50',
            'hall|128.353|-3.00', 'hall|128.870|+3.00'}


RUN = 5.0                         # metres the stock run sequence covers along his facing (gunkata.body.pack)


def _row(bar, beat, t, what, side, x, y, ahead, onset, sx):
    z = round(t * 3.0 + ahead, 2)
    dz = (RUN ** 2 - (sx - x) ** 2) ** .5
    return {'bar': bar, 'beat': beat, 't': t, 'place': 'hall', 'arrival': 'run', 'what': what,
            'tier': 2 if what == 'elite' else 1, 'seq': 'def', 'x': side * x, 'y': y, 'z': z,
            'start': [side * sx, round(z + dz, 2)], 'appear': round(t - 1.25, 3), 'fires': round(t + .5, 3),
            'kind': 'lowered plate in the pit under the hall, out of a door in the pit\'s far wall',
            'anchor': f"the pit, far wall, {'left' if side < 0 else 'right'} door", 'role': 'shoot',
            'figure': 'THE PIT (take 12)', 'lift': 'take 12 pit', 'front': {'type': 'pit'},
            'nkey': f"pit|{t:.3f}|{side * x:+.2f}", 'onset': onset}


# (bar, beat, t, what, side, |x|, y, metres ahead on his beat, measured onset (s, layer))
ROWS = [
    _row(91, 3.0, 124.905, 'grunt', -1, 3.2, -2.0, 9.0, (124.900, 'drum hihat'), 3.8),
    _row(91, 4.0, 125.249, 'grunt', 1, 3.2, -2.0, 8.6, (125.240, 'drum hihat (snare beat)'), 3.8),
    _row(92, 1.0, 125.594, 'grunt', -1, 1.8, -2.0, 7.5, (125.580, 'drum hihat (kick beat)'), 2.4),
    _row(92, 1.0, 125.594, 'grunt', 1, 1.8, -2.0, 7.5, (125.580, 'drum hihat (kick beat)'), 2.4),
]


# Take 13 (the owner on take 12: "brutes running clipping through a door that hadn't opened yet which was insane").
# tools/check_doors.py found every man whose body meets a door, gate or bulkhead not yet out of his way (0.5 s margin).
# The three gate brutes (51.2 hold, 83.4, 99.3) come out of the gate: the opening is the figure, so the gate opens
# earlier, its slit two beats before and its leaves fully apart by (cue + slit + 0.9 s) at least 0.5 s before he
# reaches them; the bulkheads rise 1.1 s before any runner crossing them spawns (halo_ringfall.bulkhead_leaves).
# Two raised men on the far gate's balcony and one on the control gate's ran along the gate's frame: they stand
# nearer the player by the metres below (their door moves with them). No due time changes.
BEAT = 60.0 / 174.0
OFFSET = 0.077


def _T(bar, beat=1.0):
    return OFFSET + ((bar - 1) * 4 + beat - 1) * BEAT


GATES = {'great': (_T(49, 3), 2 * BEAT), 'far': (_T(81, 3), 2 * BEAT), 'control': (_T(97, 1), 2 * BEAT)}
NEARER = {'crossing|112.491|+3.00': .8, 'crossing|112.491|+3.40': .8, 'hall|133.180|+3.40': 1.5}


def gate(name, cue, slit):
    """(cue, slit) of a gate: take 13's where it changed, else the given ones."""
    return GATES[name] if ON and name in GATES else (cue, slit)


def apply(data):
    if not ON:
        return
    keep = [e for e in data['enemies']
            if not (e.get('lift') and e.get('nkey') in REPLACED)]
    data['enemies'][:] = keep + [dict(e, start=list(e['start'])) for e in ROWS]
    data['enemies'].sort(key=lambda e: (e['bar'], e['beat']))
    for e in data['enemies']:
        d = NEARER.get(e.get('nkey'))
        if d:
            e['take13'] = {'z': e['z'], 'start': list(e['start']), 'why': "ran along a gate's frame"}
            e['z'] = round(e['z'] - d, 2)
            e['start'] = [e['start'][0], round(e['start'][1] - d, 2)]


def voids():
    return [VOID] if ON else []


def all_voids():
    return list(SLICE_T.voids()) + voids()


def in_pit(z, margin=0.0):
    return ON and PIT[0] - margin < z < PIT[1] + margin


def _deck(G, a, b, y, wide=1.4, mat='steel', edge='glow', past=.7):
    from math import atan2, degrees, hypot
    dx, dz = b[0] - a[0], b[1] - a[1]
    n = hypot(dx, dz)
    ux, uz = dx / n, dz / n
    a = (a[0] - ux * .4, a[1] - uz * .4)
    b = (b[0] + ux * past, b[1] + uz * past)
    length = hypot(b[0] - a[0], b[1] - a[1])
    centre = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    yaw = degrees(atan2(ux, uz))
    G.shape(mat, (centre[0], y - .2, centre[1]), (wide, .4, length), yaw=yaw)
    G.shape(edge, (centre[0], y - .43, centre[1]), (wide + .06, .05, length), yaw=yaw)       # a lit underside


def build(G, enemies):
    """The pit: its walls, floor and lit rims; the walkway across it on piers; a door and a lowered plate for each of
    its men; a catwalk at floor level for any other runner whose run crosses it; the hall's arches stand on legs
    that go down to the pit's floor."""
    if not ON:
        return
    a, b = PIT
    for side in (-1, 1):
        G.side_solid(side, WALL, WALL + 1.0, FLOOR, 0.0, a, b, 'steel')                      # the pit's side walls
        G.panel('glow', (side * (WALL - .02), side * WALL, -.5, -.38, a, b))                # a light strip under the lip
        G.panel('glow', (side * (WALL - .02), side * WALL, FLOOR + .6, FLOOR + .7, a, b))    # and one along the floor
        G.side_solid(side, .9, WALL, FLOOR, 0.0, a - .4, a, 'steel')                         # near wall
        G.side_solid(side, .9, WALL, FLOOR, 0.0, b, b + .4, 'steel')                         # far wall
        for zz in (a, b):
            G.panel('amber', (side * .9, side * WALL, -.1, 0.0, zz - .08, zz + .08))           # its edges lit amber
    G.solid((-WALL, WALL, FLOOR - .4, FLOOR, a, b), 'steel')                                  # the floor
    for z0, z1 in ((VOID[0] - 4.0, a - .4), (b + .4, VOID[1] + 4.5)):                         # the hall's floor round it
        G.solid((-WALL, WALL, -.4, 0.0, z0, z1), 'steel')
        for x in (-2.6, 2.6):
            G.panel('glow', (x - .06, x + .06, 0.0, .01, z0, z1))
    G.panel('glow', (-.15, .15, FLOOR, FLOOR + .02, a, b))                                     # a channel of light
    # the walkway: a slab with lit edges on piers every 8 m
    G.solid((-.9, .9, -.35, 0.0, a - .5, b + .5), 'steel')
    for side in (-1, 1):
        G.panel('glow', (side * .86, side * .92, -.06, .0, a - .5, b + .5))
    z = a + 4.0
    while z < b:
        G.solid((-.35, .35, FLOOR, -.35, z - .35, z + .35), 'steel')
        z += 8.0
    # the lowered plates (one a side, from the wall to 1.3 m from the walkway) and the men's doors
    men = [e for e in enemies if (e.get('front') or {}).get('type') == 'pit']
    for side in (-1, 1):
        mine = [e for e in men if (e['x'] > 0) == (side > 0)]
        if not mine:
            continue
        y = mine[0]['y']
        z0 = min(e['z'] for e in mine) - 1.2
        z1 = b
        G.side_solid(side, 1.3, WALL, y - .4, y, z0, z1, 'steel')
        G.panel('glow', (side * 1.3, side * 1.36, y - .06, y + .01, z0, z1))               # its lit edge
        G.panel('amber', (side * 1.3, side * WALL, y - .06, y + .01, z0 - .06, z0))
    for e in men:
        side = 1 if e['x'] > 0 else -1
        sx, sz = e['start']
        y = e['y']
        G.carve((sx - .6, sx + .6, y, y + 2.2, b - .1, b + .5))                  # his door in the far wall
        G.end_door(sx, b + .4, y=y, wide=1.2, tall=2.2)
        G.panel('glow', (sx - .6, sx + .6, y + 2.3, y + 2.42, b - .03, b))
    # a catwalk at floor level for any other runner whose run crosses the pit (the punch runners of 90.3.5 and 95.1)
    for e in enemies:
        if (e.get('front') or {}).get('type') == 'pit' or e['y'] != 0 or e['arrival'] != 'run' or e['place'] != 'hall':
            continue
        sx, sz = e['start']
        if (sx, sz) == (e['x'], e['z']):
            continue
        from math import hypot
        n = hypot(e['x'] - sx, e['z'] - sz)
        back = (sx - (e['x'] - sx) / n * 3.2, sz - (e['z'] - sz) / n * 3.2)       # his door (halo_ringfall.hall)
        if max(back[1], e['z']) > a and min(back[1], e['z']) < b:
            _deck(G, back, (e['x'], e['z']), 0.0, wide=1.6, past=.4)
    # the horn arches over the pit: their legs go down to its floor
    for e in enemies:
        if e['place'] == 'hall' and e['arrival'] == 'guard' and e['beat'] == 1 and in_pit(e['start'][1]):
            zc = e['start'][1]
            for side in (-1, 1):
                G.side_solid(side, 4.25, 4.5, FLOOR, 0.0, zc - .5, zc + .5, 'steel')
