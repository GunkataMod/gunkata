"""The chart of the level `rapture`, and where its places are.

Caravan Palace's "Clash", 127 BPM: electro swing played straight (every off-beat drum and note lands on the half
beat, measured on the separated stems), a four-on-the-floor kick under a horn riff, with drops that come back after
stops. A journey through three places: the descent and arrival (the lighthouse, the dive past the bronze giant,
the city's lights coming on, the bathysphere docking); the halls (the welcome hall, the leaking arcade, the
theatre, the diving-suit guardian, the tunnel that floods); and the heart of the city (the founder's office, the
core chamber, the giant that rises out of the core as the dome breaks).

A shot is written on a kick, a snare or a note and a strike on a drum. The level's identity (after its first headset
run, round 3: "the song feels like it should be the hardest one"): one of the hardest levels, punching and shooting
wherever the drums and brass hit, on the swing's off-beats and the push before beat 3, with three short lulls where
the music stops and ambushes out of them (see `rapture_chart`). Enemies arrive through what the world
stages: citizens come out of shop doors in the arcade and drop through ceiling hatches in the halls. The helpers
below record where and when; the stage reads them.
"""
import os
import re

from ..chartkit import Chart

BPM, OFFSET = 127, 0.225
SPEED = 3.0

# What tools/listen.py heard (separated drums; kick lands +0.2 ms after the grid, middle half within 1.4 ms; by
# quarter +0.3, +0.5, +0.1, +0 ms), in bars (1-based) of four beats, 1.890 s each. Bar lines fall on beat 0:
# every entry and every stop starts a row. No swing: folded on the beat, the off-beat snare, hat and horn peak at
# exactly half a beat in every section (drops, groove, breaks).
#   1       0.2 s   quiet; 2 a hit (+8 dB), then a snare on and off the beat with no kick (3-4, -10 dB)
#   5-14    7.8 s   the kick comes in: kick and snare on 2 and 4, the riff between (-7 rising to -3.5)
#   15-17   26.7 s  the riff thins out (-8.5); 18 a fill
#   19-34   34.2 s  the first drop: kick on every beat, snare on 1 and 3 and the off-beats (-2.5 to -4)
#   35-37   64.5 s  the kick out: the horns alone (-4); 38 a pickup
#   39-41   72.0 s  four on the floor; 42 the kick out for a bar
#   43-50   79.6 s  the groove again;  51 the drums stop (-9);  52 a fill
#   53-60   98.5 s  the second drop
#   61-67   113.6 s the drums stop: the tune alone (-8 rising to -4.5);  68-72 a build, the kick back on 72's last beat
#   73-75   136.3 s four on the floor;  76 the kick out for a bar
#   77-84   143.8 s the third drop;  84 a fill
#   85-89   159.0 s a breakdown, 7 dB down: a snare on the off-beats, a kick on 2 (-11 to -9)
#   90-95   168.4 s the build (-7 to -3)
#   96      179.8 s the drums stop for a bar
#   97-111  181.6 s the last drop (-3 to -2.2);  112 the kick out for a bar
#   113-120 211.9 s the loudest bars of the song (-2);  121 (227.0 s) the last big kick, then the song falls away
BARS = {'hall': 1, 'hit': 2, 'dive': 5, 'giant': 9, 'thin': 15, 'fill': 18, 'reveal': 19, 'whale': 23, 'dock': 35,
        'step': 38, 'welcome': 39, 'out1': 42, 'groove': 43, 'stop1': 51, 'arcade': 53, 'tunnel': 57, 'theatre': 61,
        'build1': 68, 'guardian': 73, 'turns': 76, 'charge': 77, 'cracks': 83, 'office': 85, 'core': 90, 'stop2': 96,
        'giant_rises': 97, 'out2': 112, 'climax': 113, 'dome': 117, 'last': 121}


RUNNER = re.compile(r'^([ntc])([+-]\d)(:\w+)?$')
# Off the grid (docs/patterns.md, "Feel"): most enemies stand a metre or two off their grid point in depth and half a
# metre to a metre sideways, so a line arrives as a ragged volley and a still figure stands at its own distance.
# (dx, dz) picked by each shooter's own beat and spot: deterministic, and one in four stays on its point.
SCATTER = ((.0, -1.6), (.7, 1.2), (-.6, 2.2), (.0, .0), (-.8, -1.0), (.5, 2.6), (.9, -2.0), (.0, .0),
           (-.5, 1.6), (.0, -2.4), (.8, .8), (.0, .0), (-.9, 2.0), (.6, -1.2), (.0, 1.0), (.0, .0))


def settle(tokens, pit=False):
    """A floor shooter due on the beat after a guard, on that guard's side, is behind the guard's hatch in its last
    metres (test_level_halo.bunches, 'guard and shooter'). It crosses to the other side of the lane, unless that side
    is behind the pillar the guard is leaned past (or one in the next two beats) or the next beat brings a guard there, and then it goes up on a pad,
    clear over both. With `pit` (the core chamber, the pit beyond the rail on the left) whoever crosses to the left
    appears in place rather than running in over the drop."""
    out = tokens.split()
    side_of = lambda t: {-1 if '-' in g else 1 if '+' in g else 0 for g in t.split('&') if g.startswith('s')}
    for k in range(1, len(out)):
        guards = side_of(out[k - 1])
        found = RUNNER.match(out[k])
        if not guards or not found:
            continue
        side = -1 if found.group(2).startswith('-') else 1
        if side not in guards and 0 not in guards:
            continue
        after = side_of(out[k + 1]) if k + 1 < len(out) else set()
        near = out[k - 1:k + 3]                       # the pillar the guard is leaned past, or the next ones
        pillar = {-1 if p in ('|L', '|FL', '|EL') else 1 for t in near for p in t.split('&') if p.startswith('|') and p not in ('|C', '|G')}
        if 0 in guards or -side in after or 0 in after or -side in pillar:
            out[k] = found.group(1) + found.group(2) + '^'
        else:
            seq = found.group(3) or (':bs' if pit and side > 0 else '')
            out[k] = found.group(1) + ('+' if side < 0 else '-') + found.group(2)[1:] + seq
    return ' '.join(out)


# Which chart the level plays: 'r4' (round 4: the push taken by the body, two things at once) or 'r3' (the intensity
# rechart of 2026-12-01, before round 4). One line to go back.
CHART = 'r4'


def rapture_chart(duration):
    """The chart the level plays (CHART selects it)."""
    if os.environ.get('GUNKATA_RAPTURE_CHART', 'r5') == 'r5':     # the chart the level plays; GUNKATA_RAPTURE_CHART=r4 builds the one before
        from .r5.rapture import chart as _r5
        from .r5 import temper_early
        _c = _r5(duration)
        temper_early(_c)
        return _c
    return {'r3': rapture_chart_r3, 'r4': rapture_chart_r4}[CHART](duration)


def _tools(duration, near_pop_dz=None):
    """The chart and the level's own writing helpers: (c, P, at, door, hatch). `near_pop_dz`: a Near pop-in not
    placed on purpose stands at least this far beyond its point (it is placed 4 m from where the player is when it
    appears, two beats early at 127 BPM, so it is only about 1.2 m ahead on its beat without it)."""
    c = Chart(BPM, OFFSET, duration)
    c.doors = []           # (seconds a citizen appears, x, z): steps out of a shop door in the arcade
    c.hatches = []         # (seconds, x, z): drops through a hatch in a hall's ceiling
    c.drill = []           # seconds of the bar that rises under the guardian's drill
    P = lambda bar, tokens, **more: c.phrase(c.bar(bar), settle(tokens, pit=bar >= BARS['giant_rises']), **more)
    plain = c.foe
    placed = []                         # how every shooter so far moves: (appears, due, start x, x, y, z)

    def where(path, t):
        appears, due, x0, x, y, z = path
        if t < appears or t > due + .4:
            return None
        f = 1.0 if due <= appears else min(1.0, (t - appears) / (due - appears))
        return x0 + (x - x0) * f, y, z

    def clear(path):
        """Never in line with another shooter on the player's view while both are up (a runner along its run)."""
        from math import atan2, degrees
        for other in placed:
            if other[0] > path[1] + .4 or path[0] > other[1] + .4:
                continue
            t = max(path[0], other[0])
            while t <= min(path[1], other[1]) + .4:
                a, b = where(path, t), where(other, t)
                eye = t * SPEED
                if a and b and a[2] > eye + 1 and b[2] > eye + 1:
                    up = lambda q: (atan2(q[1] - 1.65, q[2] - eye), atan2(q[1] + 2.2 - 1.65, q[2] - eye))
                    (a0, a1), (b0, b1) = up(a), up(b)
                    if a0 < b1 and b0 < a1 and abs(degrees(atan2(a[0], a[2] - eye) - atan2(b[0], b[2] - eye))) < 7.0:
                        return False
                t += .1
        return True

    def foe(beat, col=0, row=0, kind='n', dist='M', seq=None, **more):
        """Every shooter not placed on purpose (dx/dz given) is moved off its grid point by the SCATTER cycle: less
        in depth at Near range (never nearer), outward only in column 1 (the lane stays clear), inward only in column
        2 (the halls' walls are at 8.6 m), and never into line with another shooter on the player's view (then
        another offset of the cycle, or none)."""
        if kind in 'ntc':
            from ..chartkit import RUN_IN, SEQUENCES
            short = seq or ('bs' if row else 'def')
            name = SEQUENCES.get(short, short)
            pop = name.startswith(('BeatSpawn', '__RobotLand'))
            due = c.time(beat)
            reach = {'N': 4.0, 'M': 12.0, 'F': 24.0}[dist]
            appears = c.time(beat - c.pop_lead) if pop else due - 1.25
            side = (1 if col > 0 else -1) if col and short in RUN_IN and c.side_entry and not pop else 0

            def path(dx, dz):
                x = col * 3 + dx
                return appears, due, x + side * 5.0, x, row * 4, (appears if pop else due) * SPEED + reach + dz

            if 'dx' not in more and 'dz' not in more:
                key = (int(round(beat * 4)) * 40503 + col * 97 + row * 13) % 65521 // 7   # by its own beat and spot: an edit elsewhere moves nobody
                for attempt in range(5):
                    dx, dz = SCATTER[(key + attempt * 5) % len(SCATTER)] if attempt < 4 else (0.0, 0.0)
                    if dist == 'N':
                        dz = abs(dz) * .5
                        if pop and near_pop_dz is not None:
                            dz = max(dz, near_pop_dz)
                    if abs(col) == 1:
                        dx = min(abs(dx), .55 if not row else 9.0) * col
                    elif abs(col) >= 2:
                        dx = -abs(dx) * .6 if col > 0 else abs(dx) * .6
                    if clear(path(dx, dz)):
                        break
                more = dict(more, dx=dx, dz=dz)
            placed.append(path(more.get('dx', 0.0), more.get('dz', 0.0)))
        return plain(beat, col, row, kind, dist, seq, **more)
    c.foe = foe

    def spot(shot, col, dist=12.0):
        appears = c.time(shot - c.pop_lead)
        return appears, col * 3.0, appears * SPEED + dist

    def door(bar, beat, token):
        """A citizen who steps out of a shop door in the arcade: shot on `bar`, `beat` (a pop-in, column 2)."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', 'bs', dx=0.0, dz=0.0)
        c.doors.append(spot(shot, col))

    def hatch(bar, beat, token):
        """A citizen who drops through a hatch in the ceiling: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', 'drop', dx=0.0, dz=0.0)
        c.hatches.append(spot(shot, col))

    def at(bar, figure):
        """Tokens each on a beat of its own, counted from beat 1 of `bar` (and on past 4 into the next bars):
        '1s- 2s+ 2.75s- 4s+' is the swing figure, a guard on the push a sixteenth before beat 3."""
        for item in figure.split():
            beat, token = re.match(r'(\d+(?:\.\d+)?)(.+)$', item).groups()
            c.phrase(c.bar(bar, float(beat)), token)

    return c, P, at, door, hatch


def _finish(c):
    """Raised enemies stand on the level's own platforms (rapture_places.pads), placed from this list."""
    c.raised = list(c.perches)
    c.on_scenery.extend(c.perches)
    c.perches = []
    return c


def rapture_chart_r3(duration):
    """The chart of 2026-12-01 (the intensity rechart, before round 4), kept to go back to: CHART = 'r3'."""
    c, P, at, door, hatch = _tools(duration)
    # The identity: one of the hardest levels, on one of the busiest songs. Wherever the drums and the brass hit, the
    # player punches or shoots on a one-beat pulse; the song's swing is the punch: guards on the off-beat stabs and
    # on the push a sixteenth before beat 3, cells of two or three repeated and mirrored, a lean on a pillar carrying
    # its strike (the arcade's tunnel and the first drop's tubes), both hands as a cadence. The horn calls are walls
    # answered across the lane. The dread survives as three short deliberate lulls where the music itself stops or
    # falls away (the lighthouse, the theatre's tune alone, the founder's office), each broken by an ambush out of a
    # silence: Near runners on the first beat of a drop. The four-hit guardians are shot at Middle range, never at
    # arm's length (in the first headset run of this level a punch went through the old, oversized guardian).
    # Shooters stand off their grid points (SCATTER) and come out of the world's doors, hatches and cover
    # (rapture_*fit). Height is used on purpose: the theatre's boxes, the halls' balconies, the guardian's lunge,
    # the gantries facing the giant.

    # ---- 1. The lighthouse. A hit, then the snare alone: the hall's columns, and nobody yet.
    c.section('Lighthouse', 0)
    P(2, '|R . . . . . |L .')

    # ---- The dive. The kick comes in on 2 and 4: figures appear on the backbeat, call and response across the
    # tube; a corridor (leans to one side, a duck on the 'a' of 3), the riff answered left and right, the first heavy
    # alone, and the first taste of the punch on the backbeat.
    c.section('The dive', c.bar(5))
    P(5, '. n-1:bs . nF-2:bs . n-1:bs t0:bs n+1:bs')
    P(7, 'nN+1:bs . n+2:bs n+1:bs n-2:bs nF-1:bs n+1:bs t-1:bs')
    at(9, '2|L 4|L 6|L 7.75_ 10|R 11n-2:bs 12|R 13t-1:bs 14|R 15n-2:bs 16n-1^')
    P(13, 'c0 . . . n+1:bs s- . s+')
    # The riff thins out: two figures in three bars, a duck on the kick; bar 18 holds nobody.
    c.section('Thinning', c.bar(15))
    P(15, '. . . . . . nN-1:bs .')
    c.foe(c.bar(15, 3), 1, 1, 'n', 'M', dx=.9, dz=4.25)    # waiting on the footbridge of the bulkhead into the city (z 96.3)
    at(17, '4_')

    # ---- The first drop: the lights of the city come on, and they are already close (a near rush, a heavy
    # behind it). Then the swing punch in its simple form: alternating hands, two on the beat and a beat's breath,
    # a three-beat cell across the four-beat bar; then through the tubes the lean carries the strike (lean, punch,
    # shot up on that side; mirrored); then shooting on every beat with a heavy alone.
    c.section('The city', c.bar(19))
    P(19, 'tN-1&tN+1 . n+2:bs n-1:bs&n+1:bs c0 . . n+1:bs')
    at(21, '1s- 2s++ 4s0 5t-2^ 7s- 8s+ 10s- 11s+ 13s-- 14s++ 16n0^')    # two cells on the beat, a raised Tough between
    at(25, '2|EL&s++ 4|EL 5s++ 7s0 8n-1:bs 10|ER&s-- 12|ER 13s-- 15s0 16n+1:bs')
    P(29, '. t0:bs t-1:bs n-2:bs nF-1:bs&nF+1:bs . t+1:bs n+2:bs')
    P(31, 'nF-1^&nF+1^ n-1:bs t0:bs n+1:bs c0 . . n-2:bs')
    P(33, 'n-1:bs&n0:bs&n+1:bs . t-2:bs n+1:bs t-1:bs n0:bs n-1:bs t+1:bs')
    # The horns alone: the bathysphere comes down into its dock ahead; figures wait beside the lane, nobody in it,
    # and the horns' last call is answered from both sides.
    c.section('Docking', c.bar(35))
    P(35, 'n-1:bs . . . . . . .')
    # The two in front of the dock's bulkhead (z 206): they come out of the hatches either side of the sphere.
    c.foe(c.bar(35, 5), 1, 0, 'n', 'M', 'bs', dx=.9, dz=-2.35)
    c.foe(c.bar(35, 7), -1, 0, 'n', 'M', 'bs', dx=-.7, dz=-4.8)
    at(35, '2|L 4|L')
    at(37, '4|R')
    at(38, '1|L 2|L')

    # ---- 2. The welcome hall. Four on the floor: they come through the ceiling on the kicks, on every beat, and the
    # heavy. Then the swing punch again, both hands at once and then one each, on a seven-beat cycle across the bars.
    c.section('Welcome hall', c.bar(39))
    hatch(39, 1, 't0')
    # The two up on the left gallery stand side by side on one balcony (rapture_hallfit): the second a little
    # nearer than its point, so the first one's balcony is not between the player and it.
    P(39, '. n-1^ t+1:bs .')
    c.foe(c.bar(39, 4), -2, 1, 'n', 'M', None, dx=0.0, dz=-2.7)
    P(40, 'n-1:bs n+1:bs t0:bs n+2:bs')
    hatch(41, 1, 'n1'); hatch(41, 3, 'n-1')
    at(41, '2n+2:bs 4t0:bs 6t-2:bs 7n0')
    hatch(43, 1, 't1'); hatch(43, 3, 't-1')
    at(43, '2n-2:bs 4n+2:bs 5c0 6n-1:bs')
    # A cell of three on the beat, then two on the push before 3, each handed to a shot on the side of its last
    # strike up on the gallery; the second pair mirrored.
    at(45, '1s-- 2s++ 3s0 4n-1^ 6s+ 6.75s-')
    c.foe(c.bar(45, 8), -2, 1, 'n', 'M', None, dx=.54, dz=4.0)   # on its own balcony, beyond the last one's
    at(45, '9s++ 10s-- 11s0 12n+1^ 14s- 14.75s+ 16n+2^')
    # The far end of the hall: a line up on the balconies, then the floor, and the fill punched on its snares.
    P(49, 'n-1^&t0^&n+1^ . n-2:bs n+2:bs')
    at(50, '1n-1:bs 3s- 3.75s+')
    #   bar 51: the drums stop; 52 a fill: nobody

    # ---- The arcade: the second drop. Two rush in from the dark; then the shop doors open one after another down
    # both sides and the heavy comes out of the last. The glass tunnel is the first drop's lean-punch come back on
    # the push: a pillar and a guard on its open side, a shot up on that side, the same hand again, then a guard
    # down the middle and one on the push; mirrored, and both hands on the fill's push.
    c.section('Arcade', c.bar(53))
    P(53, 'tN-1&nN0&tN+1 . . . n-1:bs . s0 .')            # and a lone accent
    door(53, 3, 'n2'); door(53, 4, 't-2'); door(54, 1, 't2'); door(55, 1, 'n-2'); door(55, 2, 'n2'); door(55, 4, 't-2')
    at(55, '3n+1:bs')
    c.foe(c.bar(56), 0, 0, 'c', 'M', dx=-1.0, dz=0.0)   # the heavy comes out of the dark, left of the lane
    at(56, '2n-2:bs 3n+1:bs')
    at(57, '1|ER&s-- 3|ER 4s-- 6s+ 6.75s- 11|EL&s++ 13|EL 14s++ 15s- 15.75s+')
    # ---- The theatre. The drums stop: the tune alone. One figure at a time up in the boxes, then nothing; a Tough
    # on the stage as the curtains part (66); the horns' call answered from the boxes on the other side. The build
    # is a corridor into the silent bar.
    c.section('Theatre', c.bar(61))
    P(61, '. . n+2^ . . n-2^:aim . |R')
    at(62, '3_')
    P(63, '|R |R . . n+1^:bsN . |L |L')
    P(65, '. . n-1:bs . t0:bs . . n-2^')
    at(67, '3n-2:bs&n-1:bs 7n+2:bs&n+1:bs')
    at(69, '1|L 3|L 5|L 6.5_ 9|R 10.5_ 11|R 12.5_ 13|R 14.5_ 16|R')

    # ---- The guardian: four on the floor. A rush out of the silent bar 72 and a heavy behind it; it turns on the
    # player in the kick-out bar and charges on the drop. During its lunge only the raised and the wide; the drill
    # thrust is ducked, and then the longest punch so far, led off the beat, through the flood.
    c.section('The guardian', c.bar(73))
    P(73, 'tN-1 . tN+1 n-2:bs nN-1 nN+1 . c0')
    at(75, '2n+2:bs 3n-1 4n+1:bs 8n-2:bs')
    c.rising(c.bar(79), 'LimboShort')                   # the drill thrust across the lane: duck it
    c.drill.append(c.time(c.bar(79)))
    P(77, 'n-1^&n+1^ . . n+2:bs n-2:bs . n-1^ .')         # nobody on the floor ahead of the guardian's lunge
    c.foe(c.bar(77, 3), -2, 1, 'n', 'M', None, dx=1.5, dz=0.0)   # on the walkway's balcony: in from the wall, clear over the last one's
    c.foe(c.bar(79, 4), 0, 1, 'n', 'M', None, dx=0.0, dz=2.3)   # on the gallery over the flood tunnel's gate (rapture_hallfit)
    # The punch through the flood: the same hands every bar (left on 1, right on 2 or on the push before 3), a shot
    # up on the right on 4; the left answers in bar 83; the fill's cell, and a shot on its last note.
    at(80, '1s- 2.75s+ 4n+1^ 5s-- 6s++ 7s0 8n+2^ 9s-- 10.75s+ 12n+1^ 13n-1^ 14n-2^ 16s+ 17s- 18.5s++ 19.5s0 20.5n+1^')
    # ---- 3. The founder's office. A breakdown: the snare on the off-beats, quiet; two figures and the heavy.
    c.section('Office', c.bar(85))
    P(85, '. tN-1:bs . |L |L nF+1:bs . .')
    at(86, '4n-1:bs')
    P(87, '. c0:bs . . . . n-1^ .')
    at(89, '1_ 3.5_')
    # ---- The core chamber: the build. Catwalk corridors on the off-beat snare, a duck on the 'and' inside each,
    # someone waiting on the gantry at the end of the first, a guard on the open side of the second's last pillar
    # and its shot, then a slalom into the stop.
    c.section('Core', c.bar(90))
    at(90, '2|L 3.5|L 4.5_ 6|L 8n-1^ 10|R 11.5|R 12.5_ 14|R 16n-1^ 20|R 21n-1^ 22|L 23_ 24|R')
    #   bar 96: the drums stop: nobody

    # ---- The last drop: the giant rises out of the core. Beyond the rail on the left is the pit, so whoever stands
    # on the left of the catwalk appears in place (a pop-in) rather than running in over the drop. A line on the
    # gantries as it rises, rushes on the right, heavies each answered by a punch on the push; then the swing punch,
    # straight into swung, and the loudest bars shot on every beat into a corridor.
    c.section('The giant', c.bar(97))
    P(97, 'n-1^&t0:bs&n+1^ . tN+1 . t-1:bs n+1:bs tN+1 n+2^')
    P(99, 'c0 . n-2:bs . n+1^ s+ . .')
    at(100, '2.75s- 4n+1:bs')
    P(101, 'nF-1:bs&n0:bs&nF+1:bs t+2:bs . tN+1 s- n-1^ n+1^ t-2:bs')
    P(103, 'c0 . n-2:bs . n+1:bs s- . .')
    at(104, '2.75s+ 4n+1^')
    # The level's one long solo: left, right, centre round a three-beat cycle against the bar, the push before 3,
    # then wide on both sides and both hands as its cadence, handed to a shot.
    at(105, '1s-- 2s++ 3s0 4s-- 5s++ 6s0 6.75s-- 9s++ 10s-- 11s0 13s--&s++ 15n-1^')
    at(109, '1s+ 3nF-1^ 4n+1:bs 5t-2:bs 6n+2^ 7n-1:bs 8n-2:bs 9|R 10|R 11|R&n-1^ 11.75_ 13|L 14|L 14.75_')
    #   bar 112: the kick out: nobody
    # ---- The dome breaks: the loudest bars, and the second passage that mixes all three. Both hands as the giant's
    # hand goes up; a rush; the swing punch; a burst; a corridor and a duck; the punch again; the heavy; and both
    # hands on the last kick as the sea comes in.
    c.section('The dome breaks', c.bar(113))
    at(113, '1s-&s+ 3tN+1 4n+2^ 5s-- 6s++ 7s0 8s--')
    at(115, '1n-1^&n+1^ 2t+1:bs 3n-2:bs 4t+2:bs 5n+2:bs 6n+1^ 9s++ 10s-- 11s0 12s++ 13s-- 14s++ 15n-1:bs 16n-2:bs')
    at(119, '1c0 3n+2^ 4tN+1 5n+1:bs 7nF-1^&nF+1^')
    P(121, 's-&s+ . . .')                               # the last big kick: both hands, and the sea comes in
    return _finish(c)


def rapture_chart_r4(duration):
    """Round 4 (docs/patterns.md, "What the tens do"): the r3 chart's intensity and punching, and the body on the push.

    The level's special thing: TAKE THE PUSH. Clash's drummer plays a snare a sixteenth before beat 3 (the push) in
    every other bar of the drops, and every push is taken by the body: a guard on it in the punch passages, and in
    the body passages a dip under a shallow bar on it, after a two-beat SWIVEL on the kick-and-snare of beats 1 and 3
    of the bar before (lean one way carrying a shot, lean the other carrying one, the second one across the body,
    beyond the pillar), a shot on the next beat 1, the dip on the push, and the rise: up into a shot on the kick of
    4 (a punch once the dip has grown into a lean and a dip): swivel, swivel, step, dip, rise, the Charleston of the
    song's own style (polished after the outside review, which read the punch there as one more punchy level's). It
    grows one thing at a time: the dip becomes a lean and a dip at once, the centre target one across the body. The swing punch keeps its cells and its long solo;
    the two take turns in four-bar units, so the push is felt in the fist in one phrase and in the knees in the next.
    The quiet stays quiet (the thinning, the theatre's tune alone, the office); the work is in the loud bars.

    Second identity (after --compare read rapture 92% alike in figure mix to genesis and fates, "the punchy one";
    the owner: do not make the others worse, make this one better): THE SECURITY BOTS. The city's little flying
    security bots (the pack's FlyingBomb) come down the lane at the player's head on the kicks and snares, one a
    beat, sweeping across the head (b-1 b0 b+1) or stacked in one lane by height where a pillar ahead closes the
    other lanes; shot one after another, the aim holding the centre. Nothing else of ours has them (pirates has one
    bomb a minute). Introduced alone in the dive (5, 7), stated as a cell three times in the city's tubes (29-34:
    a Near rush on the B, the bots on K-B-K, a wide Tough and a riser on the push bar), the welcome hall's
    four-on-the-floor between the ceiling hatches (41-44, a shot on every beat for three bars), the arcade where
    the security turret ticks (55-56), one on the kick of 2 as the giant rises (97-99), and under the dome's
    volleys (115, 117, 119, 120). Bots are in the lane only (b-1, b0, b+1: charting.md, "Flying bombs"), never three
    alive with a citizen in the same 15 degrees, never two in one lane within 1.7 beats (the bunching test), and
    never in a lane a pillar ahead of them stands in (tools/check_paths.py).
    """
    c, P, at, door, hatch = _tools(duration, near_pop_dz=1.5)
    # Every lean and dip is on a hit of the drum line of the note-level score sheet (the kick-and-snare on 1 and 3
    # of the drops, the kicks on 2 and 4 of the dive and the builds, the push at step 7); a strike on a drum, a
    # shot on a drum or a note. At 127 BPM a pop-in is shown two beats early: a target across the body on a lean's
    # beat is a Near pop-in on the pillar's side (it stands beyond the pillar), dead ahead a Near Tough beside an
    # outer pillar. No guard in the four beats before a pillar on its side or before any bar (it would run through
    # it), so the punch passages end centred or on the far side before a swivel.

    # ---- 1. The lighthouse. A hit, and the hall's columns; nobody yet.
    c.section('Lighthouse', 0)
    P(2, '|R . . .')

    # ---- The dive. The kick comes in on 2 and 4: runners down the tube and pop-ins on the backbeat, a lean on the
    # kick carrying its shot (call and response across the tube); then the cell taught: the swivel on the snares
    # of 1 and 3, three times, the last one across the body, and the song's first push dipped.
    c.section('The dive', c.bar(5))
    P(5, '. n-1 . nF-2:bs . |ER&n-1:bs t0:bs n+1')
    P(7, 'nN+1:bs . n+2:bs n+1:bs n-2:bs |EL&nN+1 n+1:bs tN0:bs')
    at(5, '3b0v 10b0v')
    # The swivel: lean left with a runner on the left, lean right with one up on the footbridge on the right; held,
    # then back; the third time the runner on the right comes in across the body, beyond the pillar. Then the dip
    # on the push and up into a shot on the kick of 4, a runner (a pop-in would show while the bar hides it).
    # (Nothing to shoot in the second and a half before a bar:
    # the bar hides it.)
    at(9, '1|ER&tN-1 3|EL 5|EL 6.5- 7.5tN-1 9|ER 11- 14.75- 16n+1')   # the dip on the push, and up into a shot
    c.foe(c.bar(9, 3), 1, 1, 'n', 'M', None, dx=.5, dz=.5)       # on the footbridge (z 58.5)
    P(13, 'c0 . . . n+1:bs s- . s+')
    # The riff thins out: two figures in three bars and a duck on its last kick; bar 18 holds nobody.
    c.section('Thinning', c.bar(15))
    P(15, '. . . . . . nN-1:bs .')
    c.foe(c.bar(15, 3), 1, 1, 'n', 'M', dx=.9, dz=4.25)    # waiting on the footbridge of the bulkhead into the city (z 96.3)

    # ---- The first drop: the lights of the city come on, and they are already close (a near rush, a heavy
    # behind it). The swing punch as a cell: three on the beat, a shot up, the same again, then a one-two onto
    # bar 24's push handed to a shot; then through the tubes the push in the knees (the cell, twice, mirrored, the
    # second target across the body); then shooting on every beat with a heavy alone.
    c.section('The city', c.bar(19))
    P(19, 'tN-1&tN+1 . n+2:bs n-1:bs&n+1:bs c0 b+1 n-2:bs n+1:bs')
    at(21, '1s- 2s++ 4s0 5t-2^ 7s- 8s+ 10s- 11s+ 13s-- 14.75s++ 16n0^')
    at(25, '2|EL&tN+1 4|ER 6.75- 8n-1 10|ER&tN-1 12|EL 14.75|EL&- 16s0')   # the dip rises into a shot; the lean-dip into a punch
    c.foe(c.bar(25, 4), 0, 0, 't', 'N', 'bs', dx=-.6, dz=1.5)   # dead ahead, on the open side of the pillar
    c.foe(c.bar(27, 4), 0, 0, 't', 'N', 'bs', dx=.6, dz=1.5)
    # The security bots, a two-bar cell three times: a Near rush on the B, three bots across the head on K-B-K and
    # one on the push bar's downbeat (the last statement a Tough instead: a bot there would fly through the dock),
    # a riser on its kick of 4. From 31 the docking's left pillars (35) close the left and centre lanes: the bots
    # stack by height in the right lane, rising, then falling. (No dip here: the tube's glass bar hid every bot.)
    at(29, '1tN-1&tN+1 2b-1 3b0 4b+1 5b-1 8n+1:bs')
    at(31, '1tN-1&tN+1 2b+1v 3b+1 4b+1^ 5b+1v 8n-1:bs')
    at(33, '1tN-1&tN+1 2b+1^ 3b+1 4b+1v 5t-1:bs 8tN+1')
    # The horns alone: the bathysphere comes down into its dock ahead; figures wait beside the lane, nobody in it,
    # and the horns' last call is answered from both sides.
    c.section('Docking', c.bar(35))
    P(35, 'n-1:bs . . . . . . .')
    c.foe(c.bar(35, 5), 1, 0, 'n', 'M', 'bs', dx=.9, dz=-2.35)
    c.foe(c.bar(35, 7), -1, 0, 'n', 'M', 'bs', dx=-.7, dz=-4.8)
    at(35, '2|L 4|L')
    at(37, '4|R')
    at(38, '1|R 2|R')                                  # held: no change of side a beat after 37's lean in the rest

    # ---- 2. The welcome hall. Four on the floor: they come through the ceiling on the kicks, the swivel once with
    # a shot on each lean, and the heavy. Then the swing punch, narrow and then wide and mirrored.
    c.section('Welcome hall', c.bar(39))
    hatch(39, 1, 't0')
    P(39, '. n-1^ t+1:bs .')
    c.foe(c.bar(39, 4), -2, 1, 'n', 'M', None, dx=0.0, dz=-2.7)
    at(40, '1|ER&n-1:bs 3|EL&tN-1:bs 4n+2:bs')
    hatch(41, 1, 'n1'); hatch(41, 3, 'n-1')
    at(41, '2b+1 4b-1 5b0 6b+1 7b-1 8b0')     # the hall's bots between the hatches: a shot on every beat, 41-43
    hatch(43, 1, 't1'); hatch(43, 3, 't-1')
    at(43, '2b0 4b-1 5c0 6n-1:bs 7b+1')
    at(45, '1s-- 2s++ 3s0 4n-1^ 6s+ 6.75s-')
    c.foe(c.bar(45, 8), -2, 1, 'n', 'M', None, dx=.54, dz=4.0)   # on its own balcony, beyond the last one's
    at(45, '9s++ 10s-- 11s0 12n+1^ 14s- 14.75s+ 16n+2^')
    P(49, 'n-1^&t0^&n+1^ . n-2:bs n+2:bs')
    at(50, '1n-1:bs 3s- 3.75s+')
    #   bar 51: the drums stop; 52 a fill: nobody

    # ---- The arcade: the second drop, as it was. The rush, the shop doors down both sides and the heavy out of
    # the last; the glass tunnel's lean-punch, the push punched in 58 and 60.
    c.section('Arcade', c.bar(53))
    P(53, 'tN-1&nN0&tN+1 . . . n-1:bs . s0 .')
    door(53, 3, 'n2'); door(53, 4, 't-2'); door(54, 1, 't2'); door(55, 1, 'n-2'); door(55, 2, 'n2'); door(55, 4, 't-2')
    at(55, '3b-1')                                     # the turret's bots: lane b0 only after it (pillars at 57 and 59)
    c.foe(c.bar(56), 0, 0, 'c', 'M', dx=-1.0, dz=0.0)
    at(56, '2b0 3b0v 4b0')
    at(57, '1|ER&s-- 3|ER 4s-- 6s+ 6.75s- 11|EL&s++ 13|EL 15s- 15.75s+')   # no guard on 60.2: the right hand
                                                       # waits four beats and more (59.3 to 60.3.75)
    # ---- The theatre. The drums stop: the tune alone, one figure at a time up in the boxes and nothing to dodge.
    # The half-time groove with the singer: a lean on each bar's kick; then the build takes the pushes: a lean held
    # over the kicks into a lean and a dip on the push, mirrored.
    c.section('Theatre', c.bar(61))
    P(61, '. . n+2^ . . n-2^:aim . . . . . . n+1^:bsN . . .')
    P(65, '. |R n-1:bs . t0:bs |R n-1:bs n-2^')
    at(67, '3n-2:bs&n-1:bs 7n+2:bs&n+1:bs')
    at(69, '2|L 3.5- 5.5- 6.75|L&- 7.5tN+1 10|R 11.5- 13.5- 14.75|R&-')

    # ---- The guardian: four on the floor. A rush out of the build's last dip and a heavy behind it; it turns on
    # the player in the kick-out bar and charges on the drop: the swivel as it comes (raised targets only, nobody
    # on the floor ahead of its lunge), the dip on 78's push, the drill thrust ducked, then the punch through the
    # flood, led off the beat.
    c.section('The guardian', c.bar(73))
    P(73, 'tN-1 b0 tN+1 n-2:bs nN-1 nN+1 . .')
    c.foe(c.bar(74, 4), 0, 0, 'c', 'M', dx=0.0, dz=1.6)  # between 77b1's and 77b3's pillars, where the player reaches it
    at(75, '2n+2:bs 3n-1 4n+1:bs 8n-2:bs')
    at(77, '1|EL&n+1^ 3|ER 5n-2:bs 7n-1^')
    c.foe(c.bar(77, 3), -2, 1, 'n', 'M', None, dx=1.5, dz=0.0)   # on the walkway's balcony: on the body's side of 77b3's lean
    c.rising(c.bar(79), 'LimboShort')                   # the drill thrust across the lane: duck it
    c.drill.append(c.time(c.bar(79)))
    c.foe(c.bar(79, 4), 0, 1, 'n', 'M', None, dx=0.0, dz=2.3)   # on the gallery over the flood tunnel's gate
    at(80, '1s- 2.75s+ 4n+1^ 5s-- 6s++ 7s0 8n+2^ 9s-- 10.75s+ 12n+1^ 13n-1^ 14s-- 16s+ 17s- 18.5s++ 19.5s0 20.5n+1^')
    # ---- 3. The founder's office. A breakdown, quiet: two figures, the heavy, one duck on the snare.
    c.section('Office', c.bar(85))
    P(85, '. tN-1:bs . . . nF+1:bs&n-1:bs . .')      # one figure on each kick of 2, 85-87 (86's two side by side)
    P(87, '. c0:bs . . . . n-1^ .')
    at(89, '1_ 3.5-')
    # ---- The core chamber: the build. One lean a bar on the kick (a shot up after the first two), then two,
    # then a lean with a dip on the snare, on the push, on the snare: dodge-only at the end; 96 empty.
    c.section('Core', c.bar(90))
    at(90, '2|L 3.5|L&- 6|R 8.5|R&- 9.5|R 11|R 12n-1^ 15|R&- 18|L 18.75|L&- 22|R 23|R&- 24n-2')   # the dips rise to a shot
    #   bar 96: the drums stop: nobody

    # ---- The last drop: the giant rises out of the core. Beyond the rail on the left is the pit, so whoever stands
    # on the left of the catwalk appears in place. A line on the gantries as it rises, rushes; heavies each
    # answered by a punch on the push, with a lean carrying a shot across; the cell grown (lean and dip at once);
    # the long solo; the cell's last statement, held over the kick-out bar into its push.
    c.section('The giant', c.bar(97))
    P(97, 'n-1^&t0:bs&n+1^ b0v tN+1 . t-1:bs b0v tN+1 n+2^')
    P(99, '. b0v n-2:bs t-1:bs n+1^ n-1:bs . .')
    c.foe(c.bar(99), 0, 0, 'c', 'M', dx=0.0, dz=0.0)   # between 101b1's and 101b3's pillars, where the player reaches it
    at(100, '2.75s0 4n+1:bs')
    at(101, '1|EL&tN+1 3|ER 6.75|ER&- 8n-1')
    c.foe(c.bar(101, 3), 0, 0, 't', 'N', 'bs', dx=-.6, dz=1.5)
    P(103, '. b-1 |ER nN+1 n+1:bs s- . .')
    c.foe(c.bar(103), 0, 0, 'c', 'M', dx=-.5, dz=1.6)
    at(104, '2.75s+ 4n+1^')
    at(105, '1s-- 2s++ 3s0 4s-- 5s++ 6s0 6.75s-- 9s++ 10s-- 11s0 13s--&s++ 15n-1^')
    at(109, '1s- 3tN-1:bs 5|ER&n-2:bs 6.75|ER&- 8s0 9|ER 10tN+1 11|EL 13.5|EL&- 14.75|EL&-')
    #   bar 112: the kick out: nobody
    # ---- The dome breaks: the loudest bars. Both hands as the giant's hand goes up, a rush, the swing punch; the
    # burst with leans under it, held and then the other way; the punch again onto the push; the heavy; both
    # hands on the last kick as the sea comes in.
    c.section('The dome breaks', c.bar(113))
    at(113, '1s-&s+ 3tN+1 4n+2^ 5s-- 6s++ 7s0 8s--')
    # The five same drum bars (113-117): after both hands, one two-bar cell twice: the punch bar (114's guard on
    # every kick, left, right, centre, left) and the volley bar (up high, a Tough, a lean left carrying a shot);
    # then the push punched (118). Two punch bars in a row would put one hand twice in two beats, and a third
    # statement would land on 118's push.
    at(115, '1n-1^&n+1^ 2t-1:bs 3|ER&n-2:bs 3.5b0 5s-- 6s++ 7s0 8s-- 9n+1^ 10t-1:bs 11|ER&n-2:bs 11.5b0 '
            '13s-- 14.75s++ 16n-1:bs')
    at(119, '1c0 2b0 3n+2^ 3.5b-1 4tN+1 5n+1:bs 6b0 7nF-1^&nF+1^')
    P(121, 's-&s+ . . .')
    # The dive's gates: the two footbridges the swivel's raised ones stand on, the bulkhead into the city with the
    # figure on it, the station's footbridge and frame where they hide nobody, the city's last bridge (the Far pair
    # of 31b1 on it); plain frames round the dive's pillars wherever they hide nobody (rapture_galleryfit).
    from .rapture_galleryfit import POST, WIDE
    c.gallery_gates = ((58.5, True, (), 2.0, WIDE), (96.1, True, (1,), 2.0, POST),
                       (146.4, True, (), 3.0, POST, True), (158.1, False, (), 0, POST, True), (193.3, True, (-1, 1), 2.0, WIDE))
    c.gallery_frames = True
    c.gallery_runs_clear = True        # nothing dressed across a runner's run in (rapture_galleryfit)
    return _finish(c)


def places(chart):
    """Where each place begins and ends along the route (z in metres), from the chart's own times."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    z = lambda bar, beat=1.0: t(bar, beat) * SPEED
    return {
        'lighthouse': (-20.0, z(5) + 4.0),           # the round hall, the bust over the lane, the moon pool
        'board': 15.0,                               # the bathysphere the player walks through, about 5 s in
        'dive': (z(5) + 4.0, z(19)),                 # the glass tube down past the bronze giant
        'city': (z(19), z(37) + 2.0),                # the tube among the towers, the lights on
        'dock': z(38),                               # the bathysphere docked across the lane: walked through
        'welcome': (z(38) + 3.0, z(51) + 4.0),       # the welcome hall
        'arcade': (z(51) + 4.0, z(61)),              # the leaking arcade, then a glass tunnel with water on its panes
        'tunnel': (z(57), z(61)),
        'theatre': (z(61), z(73) - 2.0),             # the theatre: the grand staircase, the stage
        'guardian': (z(73) - 2.0, z(85)),            # the promenade where the guardian walks
        'flood': (z(83), z(85)),                     # the glass tunnel that cracks and floods
        'office': (z(85), z(90)),                    # the founder's office
        'core': (z(90), chart.duration * SPEED + 40.0),   # the core chamber under the glass dome
        'last': z(121),
        'boss': z(121) + 13.0,                      # where the giant comes to rest: beyond where the level ends (z(121) + 6.6)
        'window': z(121) + 21.0,                    # the chamber's end window, behind the giant
    }
