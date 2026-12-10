"""Halo Ringfall take 9, the owner's take-8 verdict: "a lot of the grunts don't have far to run to, they're not running
towards cover or anything ... they're kind of just running in from the side and then shooting constantly."

Where each man comes FROM and goes TO, part by part. Nobody's due time or verb changes: only where he starts, where he
stands, how he gets there and what he comes out of.

  restage(enemies)  rewrites the rows in place (called once, from halo_ringfall, after its own fixes):
    * ground fronts: a shot man in an open part (the snow, the pylon field, under the walker, the run) comes out of a
      door in a block of the part's own kind (rock outcrops in the snow, the facility's bunker fronts in the pylon field,
      crashed hull sections under the walker, the invaders' barricaded rock on the run), straight ACROSS the lane's line,
      5 m, to a stand beside a low barricade at |x| 2.8-4.6 (the snow's at 6). He starts inside the block (out of
      sight) and is seen for about the last 2.5 m of his run.
    * across: the runners that already came out of walls (the avenue's gaps, the corridor's doors, the hall's doors under
      the balcony, the shore's hatches) run across instead of on a diagonal.
    * ledges: a raised man on a pier, a tower or the hall's balcony comes out of a door inside the structure and runs
      along his ledge to the parapet (2-3 a floor on the piers), instead of appearing in place.
    * the last punch before the dropship: three shield guards shoulder to shoulder on one instant.
  build(G)          the blocks, barricades, doors, ledge galleries and tunnels those rows need.
  footprints(place) what build() puts on the ground, for the dressing to keep clear of.

Rows it handles itself carry e['front'] (a dict); the place builders of halo_ringfall skip them.
"""
from math import hypot

from .halo_chart import BPM, OFFSET
from .halo_palette import SPEED

BEAT = 60.0 / BPM
RUN = 5.0                       # __DefaultEnemySequence: 5 m in 1.25 s, on his mark on the beat, fires 0.5 s later
GATES = (214.6, 347.4, 413.9, 446.5)

# part -> (style, stand |x| range, where the stand's barricade is)
GROUND = {
    'snow': 'rock',          # hush: rock outcrops in the snow
    'pylons': 'bunker',      # stomp: the facility's bunker fronts between the pylons
    'under': 'hull',         # drop2: crashed hull sections under the walker
    'run': 'barricade',      # escape: the invaders' barricaded rock beside the causeway
}
STYLE = {
    #            block mat, lamp,   barricade mat, block height
    'rock':      ('rock', 'amber', 'rock', 2.8),
    'bunker':    ('steel', 'glow', 'steel', 3.0),
    'hull':      ('navy', 'ember', 'navy', 2.9),
    'barricade': ('rock', 'ember', 'cov', 2.8),
}
FACE_GAP = 2.4          # m from the stand to the block's lane face: he is seen for this much of his run (0.6 s)
DEPTH = 3.8             # the block's depth beyond its face (the start is 2.6 m inside it)
BEFORE, AFTER = 5.0, 1.6       # the block's reach toward the player and beyond his line (hides his start)
DOOR_GAP = 2.6          # m between two doors on one side


# What an obstacle's shell can hide, sideways (m from the lane's middle), by its placement: the shells are wider than the
# game's 0.75 m pillar (the walker's beams, the wreck pillars), so this is generous.
SHELL_X = {'L': (-1.3, .1), 'R': (-.1, 1.3), 'C': (-.7, .7), 'FL': (-1.4, 0.0), 'FR': (0.0, 1.4), 'EL': (-1.5, 0.0),
           'ER': (0.0, 1.5), 'G': (-1.5, 1.5)}
OBSTACLES = []          # (contact time, placement code): set by restage's caller
# raised men the sight-line check found hidden at their first shot when they ran (it comes 0.2 s later than a pop-in's)
POP_STAYS = (106.97,)
# ground men whose door could not be placed where the sight-line check and the eyes both see him in time: as take 8
GROUND_STAYS = (165.94, 166.63)


def obstacle_clear(x, y, z, t, fires=.5):
    """True when no obstacle shell stands between the player and a man at (x, y, z) from 0.4 s before his beat to his
    first shot (the sight-line check's moments)."""
    for tv in (t, t + fires):
        zp = SPEED * tv
        if z - zp < 1.0:
            continue
        for to, code in OBSTACLES:
            zo = SPEED * to
            if not zp + .3 < zo < z - .3:
                continue
            xl = x * (zo - zp) / (z - zp)
            if code not in SHELL_X:
                continue                  # a duck bar is over the lane at head height: it hides no standing man
            lo, hi = SHELL_X[code]
            if lo - .2 <= xl <= hi + .2:
                return False
    return True


def _start(x, z, dx, dz):
    n = hypot(dx, dz)
    return [round(x + dx / n * RUN, 3), round(z + dz / n * RUN, 3)]


def _side(e):
    return 1 if e['x'] > 0 else -1


def _ground_rows(enemies):
    rows = []
    for e in enemies:
        if e['place'] not in GROUND or e['role'] != 'shoot' or e['y'] != 0 or e['what'] == 'brute' or e.get('lift'):
            continue
        if any(abs(e['t'] - t) < .02 for t in GROUND_STAYS):
            continue
        if e['place'] == 'snow' and e['arrival'] == 'run':
            rows.append(e)
        elif e['place'] == 'pylons' and e['arrival'] == 'run':
            rows.append(e)
        elif e['place'] == 'under' and e['arrival'] == 'pop' and e['kind'].startswith('cover'):
            rows.append(e)
        elif e['place'] == 'run' and e['arrival'] == 'pop' and e['kind'].startswith(('cover', 'slab edge')):
            rows.append(e)
    return rows


def _clear_of_others(x, z, side, e, enemies):
    """No rider's, runner's or guard's path, and nobody else's stand, inside this man's block or on his run."""
    S = abs(x)
    bx0, bx1 = S + FACE_GAP - .3, S + FACE_GAP + DEPTH + .3
    z0, z1 = z - BEFORE - .3, z + AFTER + .3
    for o in enemies:
        if o is e:
            continue
        pts = [(o['x'], o['z'])]
        if o['arrival'] in ('run', 'guard', 'rider'):
            (sx, sz) = o['start']
            pts = [(sx + (o['x'] - sx) * k / 8, sz + (o['z'] - sz) * k / 8) for k in range(9)]
        for px, pz in pts:
            if px * side > 0 and bx0 - .8 <= abs(px) <= bx1 + .8 and z0 <= pz <= z1 and o['y'] == 0:
                return False
            if o['y'] == 0 and abs(pz - z) < .9 and px * side > 0 and S - .7 <= abs(px) <= S + RUN + .7:
                return False
    return True


def restage(enemies, obstacles=()):
    """Take 10: rows of the lift design (e['lift']) are already staged: their start, stand and front are the design's,
    and nothing here moves them."""
    notes = []
    OBSTACLES[:] = list(obstacles)
    # -- the ground fronts: one door each, at least DOOR_GAP apart on a side
    doors = []
    for e in sorted(_ground_rows(enemies), key=lambda r: r['t']):
        side = _side(e)
        S = abs(e['x']) if e['place'] == 'snow' else min(4.6, max(2.8, abs(e['x'])))
        ahead0 = e['z'] - SPEED * e['t']
        z = e['z']
        tries = [0.0]
        for k in range(1, 7):
            tries += [k * 1.3, -k * 1.3]
        for dz in tries:
            zz = z + dz
            ahead = zz - SPEED * e['t']
            if not 4.2 <= ahead <= 13.5:
                continue
            if any(s == side and abs(zz - dzz) < DOOR_GAP for s, dzz in doors):
                continue
            if any(g - 6.5 < zz < g + 2.0 for g in GATES):
                continue
            if not _clear_of_others(side * S, zz, side, e, enemies):
                continue
            if not obstacle_clear(side * S, 0, zz, e['t']):
                continue
            z = zz
            break
        else:
            notes.append(f"{e['t']:.2f} {e['place']}: no door place found; left as it was")
            continue
        doors.append((side, z))
        before = {k: e[k] for k in ('x', 'z', 'start', 'arrival', 'seq', 'kind', 'anchor', 'appear', 'fires')}
        e.setdefault('before', {}).update(before)
        style = GROUND[e['place']]
        e.update(x=round(side * S, 3), z=round(z, 3), arrival='run', seq='def',
                 start=[round(side * (S + RUN), 3), round(z, 3)],
                 appear=round(e['t'] - 1.25, 3), fires=round(e['t'] + .5, 3),
                 kind=f'front: door in a {style} block, across to the barricade',
                 anchor=f'front: {style} door', figure=e.get('figure', ''),
                 front={'type': 'ground', 'style': style})
        notes.append(f"{e['t']:.2f} {e['place']}: {before['arrival']} at x {before['x']:+.1f} ahead "
                     f"{ahead0:.1f} -> across from a {style} door to x {side * S:+.1f} ahead {z - SPEED * e['t']:.1f}")
    # two of a side on one instant: the nearer stands further out, so his barricade is never on the line to the other
    placed = [e for e in enemies if e.get('front', {}).get('type') == 'ground' and not e.get('lift')]
    for a in placed:
        for b in placed:
            if a is not b and abs(a['t'] - b['t']) < .05 and _side(a) == _side(b) and a['z'] < b['z'] \
                    and abs(a['x']) < abs(b['x']):
                side = _side(a)
                sa, sb = abs(b['x']), abs(a['x'])
                a.update(x=side * sa, start=[round(side * (sa + RUN), 3), a['z']])
                b.update(x=side * sb, start=[round(side * (sb + RUN), 3), b['z']])
                notes.append(f"{a['t']:.2f}: the nearer of the pair stands out at {side * sa:+.1f}, the farther in at {side * sb:+.1f}")
    # -- across: the runners that already come out of walls run straight across, not on a diagonal
    for e in enemies:
        if e.get('front') or e.get('lift') or e['arrival'] != 'run' or e['role'] != 'shoot' or e['y'] != 0:
            continue
        side = _side(e)
        if e['place'] == 'avenue' and e['kind'].startswith('gap between'):
            e.setdefault('before', {})['start'] = e['start']
            e['start'] = [round(e['x'] + side * RUN, 3), e['z']]
        elif e['place'] == 'corridor' and e['kind'].startswith('doorway (1.75 m) in a face'):
            # 66 degrees: square across, the first of them came out of his door too late to be seen (the eyes)
            e.setdefault('before', {})['start'] = e['start']
            e['start'] = _start(e['x'], e['z'], side * 4.5, 2.0)
        elif e['place'] == 'hall' and e['kind'].startswith('doorway (1.75 m) under the balcony') \
                and abs(e['t'] - 124.56) > .02:     # 124.56: square across, his path clipped the next bay's wall
            e.setdefault('before', {})['start'] = e['start']
            e['start'] = [round(e['x'] + side * RUN, 3), e['z']]
        elif e['place'] == 'shore' and e['kind'].startswith('doorway (hatch'):
            e.setdefault('before', {})['start'] = e['start']
            e['start'] = _start(e['x'], e['z'], side * 4.5, 2.2)          # 64 degrees: across, out of the hatch
    # -- ledges: raised men come out of a door in the structure and run along their ledge to its lip
    for e in enemies:
        if e['y'] not in (4, 8) or e['arrival'] != 'pop' or e['role'] != 'shoot' or e.get('lift'):
            continue
        side = _side(e)
        if e['place'] in ('ribbon', 'crossing') and e['kind'].startswith('balcony with a dark'):
            kind, face, deep = 'pier', 3.6, 3.5
        elif e['place'] == 'under' and e['kind'].startswith('ledge of a standing tower'):
            kind, face, deep = 'pier', 3.6, 3.5
        elif e['place'] == 'hall' and e['y'] == 4 and e['kind'].startswith(('top of structure 4 m', 'balcony 4 m')):
            kind, face, deep = 'balcony', 5.2, 4.8
        else:
            continue
        if any(abs(e['t'] - t) < .02 for t in POP_STAYS):
            notes.append(f"{e['t']:.2f} {e['place']} {e['y']} m: an obstacle's shell hides his later shot; stays a pop-in")
            continue
        out = 2.2 if kind == 'pier' else 2.4
        start = _start(e['x'], e['z'], side * out, 4.5)
        if any(e['z'] < g < start[1] + 2.7 for g in GATES):
            notes.append(f"{e['t']:.2f} {e['place']} {e['y']} m: his ledge would run into a gate's wall; stays a pop-in")
            continue
        e.setdefault('before', {}).update({k: e[k] for k in ('start', 'arrival', 'seq', 'appear', 'fires')})
        e.update(arrival='run', seq='def', start=start, appear=round(e['t'] - 1.25, 3), fires=round(e['t'] + .5, 3),
                 front={'type': 'ledge', 'on': kind, 'face': face, 'deep': deep})
        notes.append(f"{e['t']:.2f} {e['place']} {e['y']} m: pop-in -> out of a door in the {kind}, along the ledge")
    # -- the last punch: three across on one instant, shoulder to shoulder
    guards = sorted((e for e in enemies if e['arrival'] == 'guard'), key=lambda r: r['t'])
    last = guards[-1]
    trio = [g for g in guards if last['t'] - g['t'] < 1.2 and g['place'] == 'run' and g['bar'] >= 163]
    if len(trio) == 3:
        for g, x in zip(sorted(trio, key=lambda r: r['x']), (-.6, 0.0, .6)):
            g.setdefault('before', {}).update({k: g[k] for k in ('t', 'bar', 'beat', 'x', 'z', 'start', 'appear')})
            dt = last['t'] - g['t']
            g.update(t=last['t'], bar=last['bar'], beat=last['beat'], x=x, z=round(last['z'], 3),
                     start=[x, round(last['start'][1], 3)], appear=last['appear'], run_tag='last three across',
                     figure='THREE ACROSS: ONE SWING')
            if dt > .01:
                notes.append(f"guard {g['before']['t']:.2f} -> {g['t']:.2f}, x {x:+.1f} (one instant, three across)")
    return notes


# ---------------------------------------------------------------- the geometry
def _ground(G, e):
    style = e['front']['style']
    mat, lamp, bar_mat, tall = STYLE[style]
    side = _side(e)
    S, z = abs(e['x']), e['z']
    face = S + FACE_GAP
    # take 10: his door is a shallow alcove, his start at its back; near the lane, a deep hall behind his door
    back = face + ((2.9 if S >= 3.0 else 5.6) if e.get('lift') else DEPTH)
    if style == 'hull':
        # a crashed hull section: a box broken by the impact, its upper plating torn back toward the lane
        G.side_solid(side, face, back, 0, tall, z - BEFORE, z + AFTER, mat)
        G.shape(mat, (side * (face + 1.6), tall + .35, z - 1.2), (2.6, .7, 5.2), yaw=side * 8, taper=(.7, .9),
                tilt=(0.0, side * 9.0))
        G.shape('ember', (side * (face - .02), 1.0, z - 3.4), (.05, .9, .9))                  # a burning breach
    elif style == 'bunker':
        # a bunker front of the facility: a plinth, a recessed upper course, a lit slot over the door
        G.side_solid(side, face, back, 0, tall, z - BEFORE, z + AFTER, mat)
        G.side_solid(side, face + .5, back, tall, tall + .6, z - BEFORE + .5, z + AFTER - .3, mat)
        G.panel('blue', (side * (face - .03), side * face, .4, tall - .4, z - BEFORE + .3, z - BEFORE + .42))
    else:
        # rock: two shoulders of different heights, the door between them
        G.side_solid(side, face, back, 0, tall, z - BEFORE, z + AFTER, mat)
        G.side_solid(side, face + .6, back - .4, tall, tall + 1.3, z - BEFORE + .8, z - 1.4, mat)
        G.shape(mat, (side * (face + 1.4), tall + .4, z + .9), (1.8, 1.0, 1.4), taper=(.5, .6))
    # the door: dark inside, a lamp over it (the runway carve of halo_ringfall.paths opens it)
    G.panel('black', (side * (face + .9), side * (face + 1.0), 0, 2.2, z - .55, z + .55))
    G.panel(lamp, (side * (face - .04), side * face, 2.42, 2.54, z - .6, z + .6))
    G.openings.append((f"{e['bar']}.{e['beat']} {style} door", 'door', 1.1, 2.3, side * face, z))
    # the barricade he runs to: beside his stand, on the far side from the player (it never hides him)
    if style == 'barricade':
        G.shape(bar_mat, (side * (S + .15), .75, z + 1.05), (.9, 1.5, .5), taper=(.8, .9))
    elif style == 'rock':
        G.shape(bar_mat, (side * (S + .15), .75, z + 1.1), (.9, 1.5, .8), taper=(.6, .8))
    elif e.get('lift'):
        G.solid((side * (S - .1), side * (S + .6), 0, 1.0, z + .8, z + 1.3), bar_mat)     # take 10: low, it hid the next man
    else:
        G.solid((side * (S - .25), side * (S + .6), 0, 1.45, z + .8, z + 1.3), bar_mat)
    G.openings.append((f"{e['bar']}.{e['beat']} barricade", 'cover', 1.4, 1.45, side * S, z + 1.05))


def _ledge(G, e):
    f = e['front']
    side = _side(e)
    y, z = e['y'], e['z']
    sx, sz = e['start']
    face, deep = f['face'], f['deep']
    zmax = sz + 1.2
    if f['on'] == 'pier':
        # the pier (or tower) reaches past his door: build it on where it stops short
        G.side_solid(side, face, face + deep, -40.0 if e['place'] != 'under' else 0.0, 14.0, z + 1.0, zmax, 'steel')
        # the gallery along the ledge, open to the lane, from his stand to 1.5 m short of his door
        G.carve((side * face, side * (face + 1.4), y, y + 2.7, z - .85, sz - 1.5))
    # the passage from his door to the gallery, along his run, at his floor's height
    n = hypot(e['x'] - sx, z - sz)
    ux, uz = (e['x'] - sx) / n, (z - sz) / n
    steps = 14
    for k in range(-1, steps + 1):
        d = RUN * k / steps
        cx, cz = sx + ux * d, sz + uz * d
        G.carve((cx - .6, cx + .6, y, y + 2.5, cz - .6, cz + .6))
    # a lit lintel where the passage meets the open ledge
    G.panel('glow', (side * (face - .04), side * face, y + 2.55, y + 2.65, sz - 2.4, sz - 1.4))
    G.openings.append((f"{e['bar']}.{e['beat']} ledge door", 'door', 1.2, 2.5, side * face, sz - 1.5))


def _passage(G, e):
    """Take 10 (the lift design): a man who runs across a pier's or a wall's face out of a door inside it. The passage
    along his run is carved at his floor and opened toward the player (the pier's near end at that floor is cut back to
    his passage), so he is seen crossing the structure, not only for his last step."""
    f = e['front']
    side = _side(e)
    y, z = e['y'], e['z']
    sx, sz = e['start']
    face = f['face']
    near = min(z, sz) - .65
    inner = abs(e['x']) - .4 if f.get('gallery') else face - .02     # the gallery's man crosses the hall's arch legs
    G.carve((side * inner, side * (abs(sx) + .6), y, y + 2.5, near - (6.0 if not f.get('gallery') else 0.0),
             max(z, sz) + .6))
    if y > 0 and not f.get('gallery'):
        # his floor starts a metre in front of his stand: in front of that the pier is open below him to the floor
        # beneath, so the slab does not hide his feet
        G.carve((side * (face - .02), side * (abs(sx) + .6), y - 1.5, y + .01, near - 6.0, z - 1.0))
    G.panel('glow', (side * (face - .04), side * face, y + 2.55, y + 2.65, near - .2, max(z, sz) + .6))
    G.panel('black', (side * (abs(sx) + .55), side * (abs(sx) + .6), y, y + 2.3, sz - .6, sz + .6))
    G.openings.append((f"{e['bar']}.{e['beat']} passage", 'door', 1.2, 2.5, side * face, z))


def _hut(G, e):
    """Take 10: a raised runner (a wall top, an up-tilted plate) comes out of a doorway in a block on his ledge."""
    side = _side(e)
    y = e['y']
    sx, sz = e['start']
    x, z = e['x'], e['z']
    if e['front'].get('plate'):
        # the up-tilted plate he runs across, from the lane's edge out past his door
        G.solid((side * 3.3, side * (abs(sx) + 1.4), y - .4, y, z - .75, z + .75), 'steel')
        G.panel('glow', (side * 3.3, side * (abs(sx) + 1.4), y - .45, y - .4, z - .1, z + .1))
        G.shape('steel', (side * (abs(sx) - .6), (y - .4) / 2, z + .2), (.6, y - .4, 1.0), taper=(1, .7))
        x0, x1, z0, z1 = abs(sx) - .5, abs(sx) + 1.5, z - 1.0, z + 1.0
        G.solid((side * x0, side * x1, y, y + 2.9, z0, z1), 'steel')
        G.carve((side * (x0 - .05), side * (abs(sx) + .6), y, y + 2.3, z - .6, z + .6))
        G.panel('black', (side * (abs(sx) + .55), side * (abs(sx) + .6), y, y + 2.3, z - .6, z + .6))
        G.panel('ember', (side * (x0 - .04), side * x0, y + 2.4, y + 2.52, z - .6, z + .6))
    else:
        # a door block on the wall top, the wall's own rock, its doorway toward the player; where another man stands on
        # the same wall top just beyond it, only its outer half (he must be seen past it)
        from .halo_ringfall import DATA
        crowded = any(o is not e and o['y'] == y and _side(o) == side
                      and min(o['z'], o['start'][1]) - 1.0 < sz + 1.1 and max(o['z'], o['start'][1]) + 6.0 > sz - .3
                      for o in DATA['enemies'])
        inner = 2.3 if crowded else 1.2
        G.solid((side * inner, side * 3.4, y, y + 2.9, sz - .3, sz + 1.1), 'rock')
        G.carve((side * inner, side * 2.3, y, y + 2.3, sz - .35, sz + .55))
        G.panel('black', (side * max(inner, 1.2), side * 2.4, y, y + 2.3, sz + .5, sz + .55))
        G.panel('amber', (side * inner, side * 2.4, y + 2.4, y + 2.52, sz - .35, sz - .31))
    G.openings.append((f"{e['bar']}.{e['beat']} raised door", 'door', 1.1, 2.3, sx, sz))


PERCH_MAT = {'tail': 'bone', 'base': 'rock', 'pylon': 'steel'}


def _perch(G, e):
    """Take 10: what a dropping man (__RobotLand, from 4 m) steps off: a 4 m top just beyond his landing spot, a ledge
    beside it, or a beam over the lane. Open above his landing spot, so he falls clear of it."""
    f = e['front']
    side = _side(e)
    x, z = e['x'], e['z']
    mode = f['mode']
    if mode == 'behind':
        mat = PERCH_MAT[f['style']]
        G.solid((x - .7, x + .7, 0, 4.0, z + .3, z + 1.7), mat)
        G.panel('glow' if f['style'] == 'pylon' else 'ember', (x - .72, x + .72, 3.65, 3.75, z + .28, z + .3))
    elif mode == 'side':
        G.solid((side * (abs(x) + .3), side * f['face'], 3.6, 4.0, z - .8, z + .8), 'steel')
        G.panel('glow', (side * (abs(x) + .28), side * (abs(x) + .3), 3.6, 3.7, z - .8, z + .8))
    elif mode == 'beam':
        # a short beam hung over the bridge on two rods from the arch above, clear of the piers' sight lines
        G.solid((-1.2, 1.2, 3.6, 4.0, z + .3, z + 1.3), 'steel')
        G.panel('glow', (-1.1, 1.1, 3.56, 3.6, z + .6, z + 1.0))
        for s_ in (-1, 1):
            G.solid((s_ * .6 - .05, s_ * .6 + .05, 4.0, 11.0, z + .75, z + .85), 'steel')
    elif mode == 'bay':
        # the wall over his bay is cut away above him and toward the player (a notch: he is seen up there from the
        # lane); the wall top beyond is his lintel
        from .halo_ringfall import DATA
        near = max([z - 5.0] + [o['z'] + 1.0 for o in DATA['enemies'] if o['y'] > 0 and _side(o) == side
                                and z - 6.0 < o['z'] < z])
        G.carve((side * 1.19, side * (abs(x) + .7), 2.5, 4.05, near, z + .3))
        G.panel('amber', (side * 1.2, side * (abs(x) + .7), 3.9, 4.0, z + .3, z + .34))
    G.openings.append((f"{e['bar']}.{e['beat']} perch", 'top', 1.4, 0, x, z))


def build(G, enemies):
    for e in enemies:
        f = e.get('front')
        if not f:
            continue
        if f['type'] == 'ground':
            _ground(G, e)
        elif f['type'] == 'ledge':
            _ledge(G, e)
        elif f['type'] == 'passage':
            _passage(G, e)
        elif f['type'] == 'hut':
            _hut(G, e)
        elif f['type'] == 'perch' and f['mode'] != 'span':
            _perch(G, e)


def footprints(enemies, place):
    """(x, z, radius) of what build() puts on the ground in a place, for the dressing to keep clear of."""
    out = []
    for e in enemies:
        f = e.get('front')
        if f and f['type'] == 'perch' and f['mode'] == 'behind' and e['place'] == place:
            out.append((e['x'], e['z'] + 1.0, 1.2))
            continue
        if not f or f['type'] != 'ground' or e['place'] != place:
            continue
        side = _side(e)
        S = abs(e['x'])
        cx = side * (S + FACE_GAP + DEPTH / 2)
        for dz in (-4.0, -2.0, 0.0, 1.2):
            out.append((cx, e['z'] + dz, 2.6))
        out.append((e['x'], e['z'] + 1.05, 1.0))
    return out
