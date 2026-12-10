"""Ringfall, milestone 2: what makes each empty place read as itself and as the theme (props, strata, the builders'
detail), the obstacle shells in each place's own material, the ring in the sky, the hologram, and the chart from the
design's rows (bars.json revision 3, copied as world coordinates into halo_ringfall_anchors.json).

Everything here is called from halo_ringfall, which is off unless GUNKATA_HALO_RINGFALL is set.
"""
from math import atan2, cos, degrees, hypot, radians, sin

from ..modelkit import Node, euler
from ..obstacle_shells import CENTRES, UNDERSIDE
from . import halo_allies as U, halo_relics as R, halo_stage as S, halo_finale as F, halo_places as L
from .halo_cues import legs
from .halo_palette import AWAY, FULL, SPEED, TINY


# ---------------------------------------------------------------- the ring: wider than Ring Assault's, as high
def ring_line(start=F.RING_FROM, taper=F.RING_TAPER, step=F.RING_STEP):
    """halo_finale.ring_line from a chosen angle along the arc (a lower foot), the same band otherwise."""
    u, v, _ = F.ring_frame()
    out, angle = [], start
    while angle <= 180.0 - F.RING_FROM + 1e-6:
        a = radians(angle)
        d = tuple(cos(a) * p + sin(a) * q for p, q in zip(u, v))
        lift = sin(a)
        k = min(1.0, (angle - start) / taper, (180.0 - F.RING_FROM - angle) / F.RING_TAPER)
        half = radians(F.RING_HALF_LOW + (F.RING_HALF_TOP - F.RING_HALF_LOW) * lift) * F.RING_DISTANCE * max(k, .02)
        out.append((angle, (d[0] * F.RING_DISTANCE, F.EYE + d[1] * F.RING_DISTANCE, d[2] * F.RING_DISTANCE), half))
        angle += step
    return out


def ring(world, name, start, end, breaks=(), wide=2.2, foot=None):
    """halo_finale.ring with the band `wide` times as broad: seen from the lane it reads as the ring, not a thread.
    It keeps the same distance and height rules (nothing of it below RING_LOWEST)."""
    p = world.p
    line = [(a, c, h * wide) for a, c, h in (ring_line(foot, 4.0) if foot else F.ring_line())]
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    F._band(ride, p, line)
    travel = (end - start) * SPEED
    ride.tween(name + 'Rides', [('T', AWAY, (0, 0, -travel), .01), ('T', (0, 0, -travel), (0, 0, 0), end - start - .02),
                                ('T', (0, 0, 0), AWAY, .01)])
    legs(ride)
    for index, at in enumerate(breaks):
        angle, centre, half = min(line, key=lambda item: abs(item[0] - (50 + 8 * index)))
        flash = ride.child(f'{name}Flash{index}', at=centre, scale=.001)
        flash.shape(p.pale).dome((0, 0, 0), (half * 1.6,) * 3, sides=8, bands=2, sweep=180)
        flash.tween(f'{name}Flash{index}Goes', [('S', TINY, FULL, .08), ('S', FULL, (1.2, 1.2, 1.2), .5), ('S', (1.2, 1.2, 1.2), (.2, .2, .2), 1.4)])
        world.events.append((round(at, 4), f'{name}Flash{index}Goes'))
    world.stage(root, name + 'Rides', start, 0, end * SPEED, wake=1.0, until=end + 2)


# ---------------------------------------------------------------- the hologram, without a glare that fills the view
def hologram(world, at, swell, z, leaves):
    """halo_stage.hologram with its flare kept to a ring of light round the band (it never fills the view when the
    player passes through it on the swell)."""
    p = world.p
    root = Node('RFHologram')
    grow = root.child('RFHologramGrow', at=(0, 4.4, 0), scale=.001)
    spin = grow.child('RFHologramSpin')
    R.holo_ring(spin, p, 5.2)
    spin.shape(p.navy).dome((0, 0, 0), (1.3, 1.3, 1.3), sides=10, bands=3, sweep=360)      # the planet inside it
    grow.tween('RFHologramWakes', [('S', TINY, (1, 1, 1), 1.4)])
    spin.tween('RFHologramWakes', [('R', (0, 0, 0), (0, 0, 120), 4.0), ('R', (0, 0, 120), (0, 0, 240), 4.0), ('R', (0, 0, 240), (0, 0, 360), 4.0)] * 2)
    column = root.child('RFHologramBeam', scale=(.001, 1, .001))
    column.shape(p.amber).tube((0, 2.4, 0), (0, 9.5, 0), .16, sides=6)     # take 14: from 2.4 m, over his head (was 0.1)
    column.tween('RFHologramFlares', [('S', (.001, 1, .001), (1, 1, 1), .1), ('W', .5), ('S', (1, 1, 1), (.001, 1, .001), .8)])
    world.stage(root, 'RFHologramWakes', at, 0, z, wake=6.0, until=leaves)
    world.events.append((round(swell - .1, 4), 'RFHologramFlares'))


# ---------------------------------------------------------------- dressing, place by place
def _rnd(i, a=0.0, b=1.0):
    """A repeatable number in [a, b) from an integer."""
    v = (i * 2654435761 % 4294967296) / 4294967296
    return a + (b - a) * v


def shore(G, w):
    p = w.p
    # The furrow his pod ploughed: heaps of turned sand and rock along both lips, not rails.
    for i in range(40):
        z = 2.0 + i * 2.0
        for side in (-1, 1):
            G.shape('bone', (side * (2.7 + _rnd(i * 3 + side, 0, .5)), .15, z), (.9 + _rnd(i + side, 0, .6), .35 + _rnd(i * 2, 0, .3), 1.8),
                    yaw=_rnd(i + 4 * side, -30, 30), taper=(.5, .6))
    # His own lifeboat behind him, torn open toward the shore, and the wrecks (A-E) as the source's pods.
    w.put(w.model('RFLifeboat', U.lifeboat), -2.6, -3.4, yaw=200)
    for x, z, yaw in ((-12.0, 46.0, 15), (11.5, 76.0, 165)):          # two more pods far out, clear of every stand
        w.put('RFLifeboat', x, z, yaw=yaw)
    # Beach rock along the sea and at the foot of the cliff; pines on the cliff top.
    for i in range(26):
        z = -4 + i * 3.4
        G.shape('rock', (-9.0 - _rnd(i, 0, 3.5), .4, z), (1.6 + _rnd(i + 7, 0, 1.4), .9 + _rnd(i + 3, 0, 1.0), 1.4 + _rnd(i + 5, 0, 1.6)),
                yaw=_rnd(i, 0, 90), taper=(.6, .7))
        G.shape('rock', (11.2 + _rnd(i + 11, 0, .8), .6, z + 1.2), (1.4, 1.3 + _rnd(i + 2, 0, 1.4), 1.8), yaw=_rnd(i + 9, 0, 90), taper=(.55, .6))
    pine = w.model('RFPine', R.pine)
    for i in range(14):
        w.put(pine, 13.5 + _rnd(i, 0, 4.0), -6 + i * 6.3, y=9.0 + _rnd(i + 4, 0, 2.5), yaw=i * 47)
    # Smoke and fire at each wreck.
    for x, z in ((-7.6, 31.5), (7.8, 40.0), (-6.8, 56.0), (6.6, 64.5)):
        G.shape('ember', (x, 1.6, z), (.6, 1.2, .6), yaw=30, taper=(.2, .2))


def canyon(G, w, z0=None, z1=150.6):
    """The pass and the spans as a natural canyon: broken, layered walls (strata lines, overhangs above head height,
    a jagged skyline of tiers), all outside the lane's 1.2 m below 2.6 m."""
    from .halo_ringfall import Z, enemies
    z0 = Z(21) if z0 is None else z0
    keep = [(e['z'], e['x']) for e in enemies('pass') + enemies('spans') if e['y'] > 0 or e['arrival'] == 'drop']
    # take 10: a raised runner runs along the wall top from his door: the whole run is kept clear
    runs_ = [e for e in enemies('pass') + enemies('spans') if e['y'] > 0 and e.get('lift')]
    keep += [(e['z'] + (e['start'][1] - e['z']) * k / 4, e['x']) for e in runs_ for k in range(1, 5)]
    low = [(e['z'], e['x']) for e in enemies('pass') + enemies('spans') + enemies('shore') if abs(e['x']) > .5 and e['y'] == 0]
    high = [(e['z'], e['x']) for e in enemies('pass') + enemies('spans') if abs(e['x']) > .5 and e['y'] > 0]
    high += [(e['start'][1], e['x']) for e in runs_]
    # take 3: in front of a bay (a man on the ground) the face stays clear over the bay's splay; in front of a man up
    # on the wall only the upper course and the overhangs give way
    clear = lambda zz, sd: not any(-1.0 < z_ - zz < 7.5 and x_ * sd > 0 for z_, x_ in low)     # take 10: 7.5 (was 5)
    clear_high = lambda zz, sd: not any(-1.5 < z_ - zz < 7.0 and x_ * sd > 0 for z_, x_ in high)
    for side in (-1, 1):
        z, i = z0, 0
        while z < (148.0 if side > 0 else 147.0):        # the left wall ends early (the mouth): nothing beyond it
            step = 2.07
            # the face broken into leaning facets of rock, proud of the wall by up to 0.2 m (the lane's half width
            # stays within 0.3 m of 1.2), with short broken strata of paler stone across some of them
            for f in range(2):
                zz = z + step * (.25 + .5 * f)
                if not clear(zz, side):                 # in front of a bay or a stand the face stays clear
                    continue
                flush = False
                y = 0.0
                for layer in range(3):                  # layered: three courses of broken rock, each set differently
                    tall = 1.1 + _rnd(i * 9 + f * 3 + layer + side, 0, .9)
                    if y + tall > 2.4 and not clear_high(zz, side):
                        break
                    inset = (1.24 + _rnd(i * 5 + f + layer * 7, 0, .15)) if flush else (1.22 - _rnd(i * 5 + f + layer * 7, 0, .2) + (.25 if layer == 2 else 0))
                    G.shape('rock', (side * (inset + .25), y + tall / 2, zz), (.55, tall, step * (.45 + _rnd(i + layer, 0, .2))),
                            yaw=side * _rnd(i * 7 + f + layer, -16, 16), taper=(.7, .8),
                            tilt=(_rnd(i * 13 + layer, -10, 10), side * _rnd(i * 17 + f, -9, 4)))
                    y += tall
                    if y > 3.7:
                        break
                if (i + f) % 3 == 0:
                    G.shape('bone', (side * 1.06, .9 + _rnd(i + f * 3, 0, 2.0), zz), (.12, .1, step * .45), yaw=side * _rnd(i * 7 + f, -14, 14))
            # an overhang above head height, some bays of rock leaning over the lane
            if i % 3 != 1 and clear(z + step / 2, side) and clear_high(z + step / 2, side):
                G.shape('rock', (side * (1.05 - .1 * (i % 2)), 3.0 + .3 * (i % 3), z + step / 2), (.5, .5, step * .9), taper=(.6, 1))
            # the skyline: blocks broken off at different heights, well back from the lip (where men stand)
            if not any(abs(zz - (z + step / 2)) < 2.2 and xx * side > 0 for zz, xx in keep):
                G.shape('rock', (side * (2.6 + _rnd(i * 3 + side, 0, 1.5)), 4.4 + _rnd(i + side, 0, 1.4), z + step / 2),
                        (1.6 + _rnd(i, 0, 1.0), 1.4 + _rnd(i + 1, 0, 1.6), step * 1.1), yaw=_rnd(i + 5, -12, 12), taper=(.6, .5))
            G.shape('rock', (side * (5.5 + _rnd(i + 2, 0, 2.0)), 5.8 + _rnd(i + 8, 0, 2.6), z + step / 2),
                    (2.4, 2.0 + _rnd(i + 4, 0, 2.6), step * 1.2), yaw=_rnd(i + 6, -20, 20), taper=(.5, .45))
            z += step
            i += 1
    # The builders' bridges: angular metal, a light strip along each edge, chevron struts under them.
    from .halo_ringfall import enemies as E
    from .halo_ringfall import SPAN_FRONT
    fronts = []
    for z in sorted(round(e['z'], 1) for e in E('spans') if e['kind'].startswith('bridge over')):
        if not fronts or z - fronts[-1] > 1.5:
            fronts.append(z)
    for front in fronts:
        zc = front - SPAN_FRONT + 1.25            # take 6: the deck's middle, now it sits behind its men
        for side in (-1, 1):
            G.panel('blue', (-6.8, 6.8, 7.36, 7.42, zc + side * 1.22, zc + side * 1.25))
            G.shape('steel', (side * 1.9, 6.6, zc), (.35, 1.8, 1.2), yaw=0, taper=(1, 1.8))
        G.panel('pale', (-.6, .6, 7.97, 8.0, zc - 1.0, zc + 1.0))       # flush with the deck: it was 2 cm proud
        G.shape('steel', (0, 7.15, zc), (4.0, .5, 1.6), taper=(.6, .9))
    # The lit doorway of the builders at the far end (the mouth): a trapezoid frame the lane runs through.
    G.panel('steel', (-2.6, 2.6, 8.4, 9.2, z1 + .3, z1 + 1.3))
    G.panel('glow', (-1.6, 1.6, 8.3, 8.4, z1 + .3, z1 + 1.3))


def builders(G, w):
    """The builders' detail in the landing zone, avenue, corridor, shaft, hall and control room: recessed strips of
    light, glyph panels, pilasters, plinths with strips."""
    from .halo_ringfall import Z, GREAT_DOOR, FAR_GATE, CONTROL_GATE, EXIT_GATE
    # Landing zone: the builders' plinths out in the valley, a beam spire each side, the invaders' barricades.
    from .halo_ringfall_look import grey_spire
    spire = w.model('RFSpire', grey_spire(R.spire))
    for x, z, yaw in ((-15.5, 158.0, 90), (16.0, 172.0, 270)):
        w.put(spire, x, z, yaw=yaw)
    for i, z in enumerate(range(152, 182, 8)):
        for side in (-1, 1):
            G.shape('steel', (side * (12.5 + i % 2), .9, z), (2.4, 1.8, 3.0), taper=(.7, .8))
            G.panel('blue', (side * (11.28 + i % 2), side * (11.32 + i % 2), .3, 1.5, z - .2, z + .2))
    for z in (166.0, 175.0):
        G.shape('cov', (-13.5, .8, z), (2.6, 1.6, .3), yaw=15, taper=(.7, 1))
        G.shape('glow', (-13.4, 1.0, z - .2), (2.2, 1.0, .05), yaw=15)
    # Avenue: the bases get a white cap and a glyph panel each; a beam spire stands over every other base.
    gaps = [187.93 + 4.138 * k for k in range(-2, 7)]
    for k, (a, b) in enumerate(zip(gaps, gaps[1:])):
        mid = (a + b) / 2
        if not Z(45) < mid < GREAT_DOOR - 1.5:
            continue
        for side in (-1, 1):
            G.panel('white', (side * 3.45, side * 5.05, 3.0, 3.18, mid - 1.25, mid + 1.25))
            G.panel('blue', (side * 3.46, side * 3.5, 1.2, 1.32, mid - .9, mid + .9))
            G.panel('pale', (side * 3.46, side * 3.5, .5, .9, mid - .1, mid + .1))
    # Corridor: a pilaster at each bay's edge and a channel of light in the floor, glyph strips every 4.14 m.
    from .halo_ringfall import enemies, BULKHEADS
    opened = [(e['z'] - 6.5, e['z'] + 1.0, 1 if e['x'] > 0 else -1) for e in enemies('corridor') if abs(e['x']) > 2.5]
    opened += [(plane - 4.0, plane + 6.0, s_) for _, _, plane in BULKHEADS for s_ in (-1, 1)]
    z = GREAT_DOOR + 2.0
    while z < 246.0:
        for side in (-1, 1):
            if any(a <= z <= b and s_ == side for a, b, s_ in opened):
                continue
            G.panel('blue', (side * 1.17, side * 1.2, .3, 3.2, z, z + .1))
            G.panel('steel', (side * 1.15, side * 1.2, 4.0, 5.0, z - .3, z + .4))
        G.panel('blue', (-.05, .05, .0, .015, z, z + 3.0))
        z += 4.14
    # The shaft: each pier gets two vertical strips of light and a white lip on each balcony (done in pier()).
    # Hall: pilasters between the doors, a frieze of glyphs under the roof, coffers in the roof.
    z = FAR_GATE + 3.0
    i = 0
    # take 10: no pilaster where a runner of the lift design comes out across the wall's face
    cross = []
    for e in enemies('hall'):
        (sx, sz), ex, ez = e['start'], e['x'], e['z']
        if e.get('lift') and e['y'] == 0 and abs(sx) > 4.4 > abs(ex):
            f = (abs(sx) - 4.4) / (abs(sx) - abs(ex))
            cross.append((1 if ex > 0 else -1, sz + (ez - sz) * f))
    while z < CONTROL_GATE - 2.0:
        for side in (-1, 1):
            if not any(s_ == side and abs(z - c) < .9 for s_, c in cross):
                G.panel('steel', (side * 4.32, side * 4.5, 0, 3.7, z - .25, z + .25))
            G.panel('glow', (side * 5.16, side * 5.2, 7.2, 7.3, z - 1.5, z + 1.5))
        if i % 2 == 0:
            G.panel('steel', (-3.0, 3.0, 7.7, 8.0, z - .3, z + .3))
        z += 4.14
        i += 1
    # Control room: the dome's ribs come down to the walkway's line; lit panels on the walls far off.
    for i in range(6):
        zc = CONTROL_GATE + 4.0 + i * 5.2
        for side in (-1, 1):
            G.shape('steel', (side * 6.0, -3.0, zc), (.6, 6.0, .6), yaw=0, taper=(1, .5))
            G.panel('amber', (side * 2.45, side * 2.5, -.9, .1, zc - .2, zc + .2))


def field(G, w, used, runs, clear_of):
    """The pylon field and under the walker in rows and clusters: every 8.28 m a cluster on alternating sides (a
    stump, a 2.4 m broken base, a tall pylon behind), and an outer row of pylons at 11 m every 4.14 m with heights
    in a repeating cycle. Nothing in a run or a sight line."""
    from .halo_ringfall import Z, column
    z0, z1 = Z(117) + 4.0, Z(149) - 2.0
    cycle = (6.0, 9.0, 4.5, 12.0)
    z, k = z0, 0
    while z < z1:
        side = 1 if k % 2 else -1
        for dx, dz, tall, long in ((5.2, 0.0, .8, .8), (6.6, 1.6, 1.2, 1.2)):
            x = side * dx
            if clear_of(x, z + dz, used, runs, radius=1.3):
                column(G, x, z + dz, tall, wide=.7, long=long, mat='bone')
                used.append((x, z + dz, .9))
        # take 6: the outer row of tall pylons at 11 m is gone, and the clusters keep only their stump and broken base:
        # they walled the field in (the owner: "can't tell its outside"); the far ridges and the walker carry the view
        z += 4.14
        k += 1


def run_plates(G, w, used, runs, clear_of):
    """The run: the ring's plating breaking up in a readable rhythm: every 4.14 m a plate tilted up beside the
    causeway on alternating sides, every 8.28 m a shard standing beyond it, and fissures of fire across the ground."""
    from .halo_ringfall import Z
    z, k = Z(149) + 2.0, 0
    while z < Z(165) + 4:
        side = 1 if k % 2 else -1
        x = side * 5.0
        if clear_of(x, z, used, runs, radius=1.6):
            G.shape('bone', (x, .18, z), (1.5, .16, 2.4), yaw=side * 12, taper=(1, 1))
            G.shape('ember', (side * 3.7, .02, z), (.5, .04, 3.0), yaw=side * 12)
        if k % 2 == 0 and clear_of(-side * 7.6, z + 2, used, runs, radius=1.2):
            G.shape('bone', (-side * 7.6, .6, z + 2), (.35, 1.2, 1.4), yaw=20 * side, taper=(.3, .8))
        G.panel('ember', (-14.0, -3.2, .0, .02, z + 1.0, z + 1.15))
        G.panel('ember', (3.2, 14.0, .0, .02, z + 3.0, z + 3.15))
        z += 4.14
        k += 1


# ---------------------------------------------------------------- the obstacle shells, in each place's own stuff
def _amber_core(p, build, *args, **kw):
    """take 9: the walker's beam keeps its colour: its white-hot core (p.pale, a bone white that reads grey in the headset) is the
    amber light of the level while the beam is built."""
    # release, item 9 (the owner: "the laser beam from the scarab to your right is grey when it's shooting at
    # first"): the whole beam is in fixed paints from its first frame: core and sheath amber, collars and the feed's
    # halo red, not the act's glow and its inverse (which the storm's white cues turned grey)
    old = (p.pale, p.glow, p.hot)
    p.pale, p.glow, p.hot = p.amber, p.amber, p.ember
    try:
        return build(*args, **kw)
    finally:
        p.pale, p.glow, p.hot = old


def _repaint(p, swaps, build, *args, **kw):
    """take 14: build with some of the palette's materials swapped (the shared builders keep their own colours)."""
    old = {k: getattr(p, k) for k in swaps}
    for k, v in swaps.items():
        setattr(p, k, v)
    try:
        return build(*args, **kw)
    finally:
        for k, v in old.items():
            setattr(p, k, v)


def _steel_bar(node, p, *args):
    """take 14: the builders' bar (halo_places._bar_shell 'Fore') in the facility's gunmetal, not cream (FLAT_BONE went
    white in the headset): the beam steel, the post plates dark blue, its channels of light the saturated blue."""
    _repaint(p, {'pale': p.steel, 'white': p.navy}, L._bar_shell, node, p, *args)


def _lance(world, index, at, x, source, lead=None):
    """halo_stage.beam_lance, its prop named as a shell (it is the shell of its pillar), so the sightline tool treats
    whoever it hides as behind an obstacle the player leans past."""
    real, usual = S.Node, S.BEAM_LEAD
    def named(name, *a, **k):
        return real(name.replace('RingLance', 'ShellRFLance'), *a, **k)
    S.Node = named
    if lead is not None:
        S.BEAM_LEAD = lead
    try:
        S.beam_lance(world, index, at, x, source)
    finally:
        S.Node, S.BEAM_LEAD = real, usual

PLACE_SHELL = {'shore': 'steel', 'pass': 'rock', 'spans': 'steel', 'lz': 'steel', 'avenue': 'steel', 'corridor': 'blue',
               'ribbon': 'blue', 'crossing': 'blue', 'hall': 'steel', 'control': 'pale', 'snow': 'glow', 'pylons': 'steel',
               'under': 'steel', 'run': 'steel'}


# take 6: where the old level had a shell of its own for the kind of place, Ringfall uses it (saturated and readable
# from its outline, as the owner saw them); the pass keeps its ribs of rock and the bridge its panes.
OLD_SHELL = {'shore': 'Wreck', 'spans': 'Wreck', 'lz': 'Cov', 'avenue': 'Cov', 'corridor': 'Fore', 'hall': 'Fore',
             'control': 'Fore', 'snow': 'Ice', 'pylons': 'Ice', 'under': 'Ice', 'run': 'Wreck'}


def shells(world, chart, walker_path):
    """Every obstacle of the chart: the walker's and the sentinels' beams are the shells of theirs (halo_stage
    beam_lance and beam_bar); the rest are props of the place's own material, exactly on the collider."""
    from .halo_ringfall import place_at, DATA
    p = world.p
    mats = {'rock': p.rock, 'steel': p.steel, 'blue': p.blue, 'cov': p.cov, 'pale': p.pale, 'glow': p.glow}
    props = {round(chart.time(chart.bar(*MOVED.get((o['bar'], o['beat']), (o['bar'], o['beat'])))), 3): o['prop'] for o in obstacles(DATA)}
    lance = bar = 0
    for row in chart.beat_data():
        at = float(row['time'])
        z = at * SPEED + .5
        key = place_at(z)
        for ob in row['obstacles']:
            kind, where = ob['type'], ob.get('placement', 'Center')
            prop = props.get(round(at, 3), '')
            if "walker's beam" in prop or 'sentinel beam' in prop:
                x = CENTRES.get(where, 0.0)
                if kind == 'Sidestep' and (where == 'Center' or 'half' in prop or 'sentinel' in prop or where in ('Left', 'Right')):
                    # take 2: the beam comes down from high overhead (its feed no longer crosses the view to the men on
                    # the pylons beside the lane, which it hid on the walker's bearing)
                    source = (x, 40.0, z + 6.0)
                    if 'sentinel beam' in prop:
                        # take 14: the crossing's two leans (108.0, 108.7 s) drew in the act's glow (B8F6FF): pure white
                        # pillars. Gunmetal, the core and the collars the saturated blue
                        _repaint(p, {'glow': p.steel, 'pale': p.blue, 'hot': p.blue}, _lance, world, lance, at, x, source)
                    else:
                        _amber_core(p, _lance, world, lance, at, x, source)
                    lance += 1
                    continue
                if kind != 'Sidestep':
                    here = S.walker_at(walker_path, at) or (0.0, z + 20.0, 0)
                    _amber_core(p, S.beam_bar, world, bar, at, (here[0], S.C.WALKER_DECK_GUN[1], here[1] + S.C.WALKER_DECK_GUN[2]), kind=kind,
                                name=f'RFBeam{bar}')
                    bar += 1
                    continue
            mat = PLACE_SHELL[key]
            if kind == 'Sidestep':
                name = f'ShellRF{key}{where}'

                def fill(node, p, key=key, where=where, mat=mat):
                    m = node.shape(mats[mat])
                    x = 0.0
                    # Round the collider exactly: 0.75 m square, 4 m tall, centred on the row's point (z = 3 t + 0.5).
                    if key == 'pass' or (key == 'spans' and where in ('Left', 'Right')):
                        # a rib of the wall: from the wall face over the collider
                        s = -1 if 'Left' in where else 1
                        m.box((s * .225, 2.0, 0), (1.22, 4.0, .77))
                        for k, (y0, tall, tx, tz) in enumerate(((0.0, 1.5, 8, -6), (1.4, 1.4, -7, 9), (2.7, 1.3, 10, -4))):
                            m.box((0, 0, 0), (1.1, tall, .7), rot=euler(x=tx, y=s * 12 * (k - 1), z=tz),
                                  at=(s * .3, y0 + tall / 2, -.08), taper=(.8, .85))      # broken rock over the rib's face
                        node.shape(p.bone).box((s * .225, 2.1, -.39), (1.15, .08, .02))
                        return
                    m.box((x, 2.0, 0), (.77, 4.0, .77))
                    node.shape(p.glow if mat != 'glow' else p.pale).box((x, 2.45, -.39), (.6, .08, .02))
                    node.shape(p.glow if mat != 'glow' else p.pale).box((x, .9, -.39), (.08, 1.2, .02))
                style = OLD_SHELL.get(key)
                if style and not (key == 'spans' and where in ('Left', 'Right')):
                    # take 6: the old level's shell of this kind of place (a wreck, a barricade, the builders' pylon, ice)
                    name = f'ShellRF{style}Pillar'
                    world.put(world.model(name, L._pillar_shell, style, .75), CENTRES[where], z)
                    continue
                world.put(world.model(name, fill), CENTRES[where], z)
            elif key in ('hall', 'control'):
                # take 6: the builders' bar of the old level here, not a pink pane
                name = f'ShellRFFore{kind}'
                world.put(world.model(name, _steel_bar, 'Fore', kind, True), 0.0, z)
            elif 'beam' not in prop or 'sentinel' in prop:
                # take 9: no glass bars (the owner could barely see the pane and a dip under glass is weird): the builders' solid bar
                name = f'ShellRFFore{kind}'
                world.put(world.model(name, _steel_bar, 'Fore', kind, True), 0.0, z)
            elif OLD_SHELL.get(key):
                style = OLD_SHELL[key]
                name = f'ShellRF{style}{kind}'
                world.put(world.model(name, L._bar_shell, style, kind, True), 0.0, z)
            else:
                low = UNDERSIDE[kind]
                name = f'ShellRF{key}{kind}'

                def fill(node, p, low=low, mat=mat, key=key):
                    m = node.shape(mats[mat])
                    if key == 'control':                  # the hologram ring's lower arc, in its gold
                        m = node.shape(p.amber)
                    m.box((0, low + .375, 0), (4.02, .77, .77))                 # the bar, round its collider exactly
                    node.shape(p.pale).box((0, low + .02, -.39), (3.8, .05, .02))
                    for s in (-1, 1):                                            # and the posts it stands on
                        m.box((s * 1.625, 1.0, 0), (.77, 2.0, .77))
                world.put(world.model(name, fill), 0.0, z)


# ---------------------------------------------------------------- the chart (revision 3)
# Obstacles moved within their bar where their prop stood between the eye and a stand (the eyes check): (bar, beat)
# -> (bar, beat). The report lists each.
MOVED = {(75, 3): (75, 4), (60, 3): (60, 4)}   # 60.3 -> 60.4: 1.2 m beyond the start of the guard 59.1 (take 2)
# Revision 3's wide leans just before the peak runs give way to the peak runs' own leans (revision 2's form).
DROPPED = {(138, 4), (146, 4),
           # take-1 fix lap (the coordinator): the lane at the landing zone and avenue varied by the figure; the bridge's two
           # bow panes become lean panes on the side away from the pier whose men are due; the hall's pane is dropped
           (40, 2), (42, 2), (47, 1), (62, 3), (64, 3), (92, 3),
           # take 2 (the review): no centre monolith with a man due behind it within two beats
           (45, 1), (49, 1), (86, 4), (150, 3), (154, 3),
           # and the walker's centre beams in the pylon field whose men on the pylons are due two beats later
           (121, 1), (123, 1), (125, 1), (127, 1),
           # take 14: the gate of two shards (EvenMoreLeft + EvenMoreRight, a gap in the middle) at 222.84: the owner has
           # rejected pillar pairs twice. One shard in the right half instead (EXTRA)
           (162, 3)}
# Milestone 2, the coordinator's correction (a dodge may follow a punch from two beats on): the bow and the shard the
# design had cut for the old "dodge, then punch" rule come back, and the run alternates dodge and punch on its kicks
# and snares, building to the last kick. (bar, beat, what, where, prop)
EXTRA = [(40, 2, 'pillar', 'R', 'plasma battery on the right half: lean left, toward the next row'),
         (42, 2, 'pillar', 'L', 'plasma battery on the left half: lean right, toward the near man'),
         (47, 1, 'pillar', 'R', 'fallen spire prong on the right half: lean left, toward the left file'),
         (62, 3, 'pillar', 'L', 'pane of hard light, a lean'),
         (158, 3, 'pillar', 'L', 'a shard in the left half'),
         (45, 1, 'pillar', 'L', 'fallen spire prong on the left half: lean right, toward the right file'),
         (49, 1, 'pillar', 'L', 'fallen spire prong on the left half: lean right, toward the right file'),
         (86, 4, 'pillar', 'L', 'column standing in the aisle, left half: lean right, toward the right file'),
         (150, 3, 'pillar', 'L', 'a slab of plating in the left half: the man behind it comes from the right'),
         (154, 3, 'pillar', 'L', 'a slab of plating in the left half: the man behind it comes from the right'),
         # (take 3: body work back into the weak windows and the last drop: half-lane, on the side away from the
         # men due next, a beat or more after a punch and off the punched man's path)
         (57, 4, 'pillar', 'L', 'a bar of hard light in the left half: the door men are on the right'),
         (58, 3, 'pillar', 'L', 'a bar of hard light in the left half: the door men are on the right'),
         (61, 4, 'pillar', 'R', 'pane of hard light, a lean'),
         (129, 3, 'pillar', 'R', "the walker's beam in one half"),
         (130, 4, 'pillar', 'L', "the walker's beam in one half"), (132, 3, 'pillar', 'R', "the walker's beam in one half"),
         (138, 4, 'pillar', 'R', "the walker's beam in one half"),
         (146, 4, 'pillar', 'R', "the walker's beam in one half"),
         (121, 1, 'pillar', 'L', "the walker's beam in the left half: the men on the right pylons"),
         (123, 1, 'pillar', 'R', "the walker's beam in the right half: the men on the left pylons"),
         (125, 1, 'pillar', 'L', "the walker's beam in the left half: the men on the right pylons"),
         (127, 1, 'pillar', 'R', "the walker's beam in the right half: the men on the left pylons"),
         # take 14 (was the gate at 222.84): the next man (223.53) runs straight down the centre line to be punched, and
         # the last shot man stood out on the right (221.97, x +6): the shard blocks the centre from the right, so lean
         # left, past it, to the man behind it
         (162, 3, 'pillar', 'R', 'a shard of plating in the right half: lean left, to the man behind it'),
         ]


def obstacles(data):
    return [o for o in data['obstacles'] if (o['bar'], o['beat']) not in DROPPED] + [{'bar': b, 'beat': bt, 'what': w, 'where': wh, 'prop': pr} for b, bt, w, wh, pr in EXTRA]
KIND = {'grunt': 'n', 'elite': 't', 'brute': 'c', 'jackal': 's', 'ghost': 'm'}


# take 14: arm's-reach punches that stay four-hit runners which never fire (see chart())
PUNCH_BRUTES = (161.801, 164.56, 175.594, 190.767, 201.801)


def arm_reach_punch(e):
    """take 14: a man the design punches (role punch) who is not a shield man and is due in arm's reach: inside 2.6 m
    ahead and 1.6 m of the lane's middle, on the ground. Release (2026-12-09 headset: A "very good", B "felt the
    same"): the default keeps these men as take 13 had them (variant A, "as approved"); GUNKATA_HALO_ARM_REACH=punch
    turns them into punch targets (variant B), kept only for comparison."""
    import os
    if os.environ.get('GUNKATA_HALO_ARM_REACH') != 'punch':
        return False
    return (e.get('role') == 'punch' and e['what'] != 'jackal' and e['y'] == 0 and abs(e['x']) <= 1.6
            and e['z'] - SPEED * e['t'] <= 2.6)


def chart(duration, data):
    """Every enemy of the design on its anchor (world metres), with its arrival, tier and sequence; every obstacle
    on its beat."""
    from ..chartkit import Chart, SEQUENCES
    from .halo_chart import BPM, OFFSET
    from .halo_ringfall import PLACES
    c = Chart(BPM, OFFSET, duration)
    # The next pylon target is deliberately retained 0.345 s after the guard.
    c.allowed_crowding = (160.42183,)
    # release, item 4: each horn triple's second and third guards are 0.2 s apart on the measured horn, side by side
    # 1.0 m out: one swing through both (as the last three-across)
    from .halo_release import one_swing_pairs
    c.allowed_guard_pairs = tuple(one_swing_pairs())
    # option 4 of the triple (GUNKATA_HALO_HORN=4): bar 136's third guard at 187.78 s comes 0.6 s after the
    # wide shooter staged with the triple; the time is the owner's ear, the men are unchanged
    from .halo_release import triple_times
    c.allowed_crowding += tuple(t for t in triple_times().values() if abs(t - 187.78) < .01)
    for key, first, last, kind, half in PLACES:
        c.section(key, c.bar(first))
    for e in data['enemies']:
        if e.get('slice_ghost'):
            continue                          # Halo slice T: a row kept only for the place builders
        beat = c.bar(e['bar'], e['beat'])
        kind = KIND[e['what']]
        seq = 'rideBeat' if e['arrival'] == 'rider' else e['seq']     # take 2: riders fire on their beat, not 0.28 s before
        if arm_reach_punch(e):
            # take 14 (the owner: "Are they meant to be punched? That's fine"): a punch the design means ends in his
            # path as a shield guard, not as a one-, two- or four-hit runner the cue track calls a shot. His run, his
            # stand and his beat are as they were (the guard faces along the same run)
            kind, seq = 's', 'shield'
            if any(abs(e['t'] - t) < .01 for t in PUNCH_BRUTES):
                # where a guard breaks chartkit's guard rules (shooters landing in the second before him, the next lean's
                # pillar on his stand) he is the owner's other punch: a four-hit who comes close and never fires
                kind, seq = 'c', 'nofire'
        name = SEQUENCES.get(seq, seq)
        if e.get('hold'):
            beat = c.bar(e['bar'], e['beat']) - e['hold']                # take 10: a brute stands a beat before he is due
        if e.get('lift') and seq == 'drop':
            beat = c.bar(e['bar'], e['beat']) + c.pop_lead - 1 + e.get('late', 0)   # take 10: up there a beat before his beat
        if e['place'] == 'lz' and seq == 'drop' and not e.get('lift'):
            # take 4: the dropship's men land ON the beats of their bar (37.1-37.4, 39.1-39.4, 41.1-41.4), not 2.5
            # beats early: chartkit writes a __RobotLand row pop_lead beats before its beat, and he lands on his row
            beat = c.bar(e['bar'], e['beat'] - .5) + c.pop_lead
        row_beat = beat - c.pop_lead if name.startswith(('BeatSpawn', '__RobotLand')) else beat
        moved_from = None
        col = max(-3, min(3, round(e['x'] / 3)))
        row = max(-2, min(2, round(e['y'] / 4))) if kind in 'ntc' else 0
        sx, sz = e['start']
        dx, dz = e['x'] - sx, e['z'] - sz
        yaw = degrees(atan2(dx, dz)) % 360 if hypot(dx, dz) > .5 else 180
        c.foe(beat, col, row, kind, 'M', seq, dx=e['x'] - col * 3, dy=e['y'] - row * 4,
              dz=e['z'] - (c.time(row_beat) * SPEED + 12.0), yaw=yaw, perch=False)
        if moved_from is not None:
            target = c._row(moved_from)['targets'].pop()
            c._row(row_beat)['targets'].append(target)
    for o in obstacles(data):
        bar, bt = MOVED.get((o['bar'], o['beat']), (o['bar'], o['beat']))
        beat = c.bar(bar, bt)
        if o['what'] == 'pillar':
            c.pillar(beat, o['where'])
        elif o['what'] == 'gate':
            c.pillar(beat, 'G')
        elif o['what'] == 'duck':
            c.duck(beat, deep=True)
        elif o['what'] == 'bow':
            c.duck(beat, deep=False)
    c.lances, c.beams, c.belly = [], [], []
    from . import halo_ringfall_slice as SLICE_T
    if SLICE_T.ON:
        SLICE_T.report_only(c)
    return c


def curved_ring(world, name, start, end, radius=30.0):
    """The ring seen from inside it (take 2): a band that leaves the horizon ahead and to the left as a narrow strip,
    widens as it climbs, bends over the top of the view and goes on overhead and behind. Its inner face is lit and
    patterned (cloud, land, sea, land, cloud across it) and its two edges are bright. It rides with the player at
    `radius` metres (inside the draw depth), so it shows no parallax, as a thing at that scale would not."""
    p = world.p
    u, v, n = F.ring_frame()
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    strips = ((-1.0, -.88, p.glow), (-.88, -.6, p.white), (-.6, -.22, p.green), (-.22, .22, p.blue), (.22, .6, p.green),
              (.6, .88, p.white), (.88, 1.0, p.glow))
    centre = (-4.0, -9.0, 6.0)        # the arc's centre below and ahead of the eye: from the lane it is seen to bend
    shapes = {id(m): ride.shape(m) for _, _, m in strips}
    steps = list(range(14, 177, 4))
    def point(angle):
        a = radians(angle)
        d = tuple(cos(a) * pu + sin(a) * pv for pu, pv in zip(u, v))
        lift = sin(a)
        half = .6 + 7.5 * lift ** 1.5                          # narrow at the horizon, broad overhead
        return tuple(c * radius + o for c, o in zip(d, centre)), half
    for a0, a1 in zip(steps, steps[1:]):
        (c0, h0), (c1, h1) = point(a0), point(a1)
        for k0, k1, m in strips:
            q = lambda c, h, k: (c[0] + n[0] * h * k, c[1] + F.EYE + n[1] * h * k, c[2] + n[2] * h * k)
            shapes[id(m)].plate([q(c0, h0, k0), q(c0, h0, k1), q(c1, h1, k1), q(c1, h1, k0)], .25)
    travel = (end - start) * SPEED
    ride.tween(name + 'Rides', [('T', AWAY, (0, 0, -travel), .01), ('T', (0, 0, -travel), (0, 0, 0), end - start - .02),
                                ('T', (0, 0, 0), AWAY, .01)])
    legs(ride)
    world.stage(root, name + 'Rides', start, 0, end * SPEED, wake=1.0, until=end + 2)
