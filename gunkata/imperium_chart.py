"""For The Emperor - Scrap Basilica: the round-4 chart (gunkata/scenes.py's EMPEROR_CHART selects it).

The rampart and the volley. A siege is fought from cover: in the vocal passages the body takes cover on the
backbeat (a lean round a rampart, an outer pillar, or the breach, a centre pillar with an outer one) carrying a
defender on the open side, and the gun answers with the volley (a wall of three, or a pair) on the downbeat kick.
Where the world bursts shells on the snare (BURST_BARS) the same cell takes the shell. In the half time it is one
rampart a bar on the half-time snare with a Tough marching in on the kick; in the breakdown the body alone on the
kicks. The song has no quiet bar, so the chart makes its own valleys: whole empty bars after the peaks and at the
fills (bars 37, 53, 92), and air round every heavy. At 150 BPM the body moves every two beats (opposite leans 0.8 s
apart), never in compound moves it has no time for. The walls, the punch sequences and the Near rushes of the
round-3 chart stay; every set piece keeps its moment.
"""
from .chartkit import Chart
from .scenes import EMPEROR_DRIFT


def emperor_chart_r4(duration, modkit=False):
    c = Chart(150, 0.070, duration, drift=EMPEROR_DRIFT, side_entry=False)
    bar = c.bar

    # The obstacle inside a prop the player dodges. In the Castle set it is stone that stands in the
    # lane and the prop comes down on it. In a mod-kit build it is invisible and rises inside the
    # prop, which is then the only thing there to see: no shell is added for it.
    c.piers = []      # mod kit: bars that need their two end posts shown, because the prop is only a beam

    def prop_duck(seconds, posts=True):
        if not modkit:
            return c.duck_at(seconds)
        c.rising(c.beat_at(seconds), 'LimboShort')
        if posts:
            c.piers.append(seconds)

    def prop_pillar(seconds, where):
        if modkit:
            c.rising(c.beat_at(seconds), 'Sidestep', x={'L': -.375, 'R': .375}[where])
        else:
            c.pillar_at(seconds, where)

    def run(start, rows):
        for index, row in enumerate(rows):
            phrase, step, flip = (row, 1, False) if isinstance(row, str) else row
            c.phrase(bar(start + index * 2), phrase, step=step, mirror=flip)

    # Arrivals (gunkata/imperium_events.py builds them). Each is written on the beat its enemy is shot
    # on; the enemy appears in place two beats earlier, as the doors open.
    c.pods, c.bunkers = [], []

    def pod(beat, col, kind='n', dx=0.0):
        """A drop pod slams down behind this spot and its doors blow open on whoever it carried."""
        appears = c.time(beat - c.pop_lead)
        c.foe(beat, col, 0, kind, 'M', 'bs', dx=dx)
        side = -1 if col < 0 else 1
        c.pods.append((appears, col * 3.0 + dx + side * .9, appears * 3.0 + 12.0 + 2.3))

    def bunker(beat, side, kind='n'):
        """A trench bunker's blast door drops and one steps out beside the lane."""
        appears = c.time(beat - c.pop_lead)
        c.foe(beat, side, 0, kind, 'M', 'bs', dx=side * .4)
        c.bunkers.append((appears, side, side * 5.3, appears * 3.0 + 12.0))

    # Identity: a siege barrage, and the hardest-working level for the body. Gunfire comes in walls (three on
    # one cue: lines, arcs, a Tough in the centre), rolling walls (three, then two half a beat later) and
    # volleys (wall, single, wall, single); heavies stand alone with room; Toughs rush in at Near range.
    # Between the volleys the barrage comes in: shell bars to duck with raised enemies to shoot on the way up
    # (duck-shots), rampart pillars to lean round with the enemy on the open side (lean-shots). When the
    # line is charged it is met hand to hand: short syncopated chains of alternating guards on the drums,
    # each with its own hand pattern, and a guard for each hand where the band stops dead, on the missile,
    # at the breach and on the boss. Each passage is one of these, or a deliberate pair: shooting with
    # dodging. The breach and the gallop are the two passages that mix all three.
    def double(beat):
        """A guard for each hand at once: nothing to shoot within 0.7 s either side."""
        c.shield(beat, dx=-.5)
        c.shield(beat, dx=.5)

    def chain(start, steps):
        """A punch sequence: (beats after `start`, hand) pairs, hand -1, 0, 1 or 2 for both at once."""
        for at, hand in steps:
            if hand == 2:
                double(start + at)
            else:
                c.shield(start + at, dx=.5 * hand)

    # Placement like a crowd, not a chessboard (docs/patterns.md, "Feel"). `ph` is c.phrase, except that
    # every shooter is put off its grid point: the enemies of a wall or pair arrive as a ragged volley, two
    # or four metres apart in depth (a runner in column 0 keeps its depth: a bar or pillar ahead of it is
    # in its five-metre run); a single steps half a metre to a metre sideways, out from the bar posts in
    # column ±1 and in from the walls in column ±2. `@dx,dz` after a token (metres; dx mirrored with the
    # phrase) places one by hand.
    WALL_DZ = ((0.0, 2.0, 4.0), (4.0, 2.0, 0.0), (2.0, 4.0, 0.0), (0.0, 4.0, 2.0))
    SOLO_DX = (.7, .5, .9, .6, .8)
    RAISED_DX = (.6, -.8, 1.0, -.5, .9, -1.1)
    turn = [0]

    def ph(start, tokens, step=1.0, mirror=False):
        sign = -1 if mirror else 1
        for index, cell in enumerate(tokens.split()):
            beat = start + index * step
            shooters = []
            for token in cell.split('&'):
                if token == '.':
                    continue
                if token[0] not in 'ntc':
                    c.phrase(beat, token, mirror=mirror)
                    continue
                token, _, at = token.partition('@')
                body, _, seq = token.partition(':')
                rest = body[1:]
                dist = rest[0] if rest[:1] in ('N', 'F') else 'M'
                rest = rest.lstrip('NF')
                row = rest.count('^') - rest.count('v')
                col = sign * int(rest.replace('^', '').replace('v', '') or 0)
                fixed = None
                if at:
                    values = [float(v) for v in at.split(',')] + [0.0]
                    fixed = (sign * values[0], values[1])
                shooters.append((col, row, body[0], dist, seq or None, fixed))
            free = [i for i in sorted(range(len(shooters)), key=lambda i: shooters[i][0]) if shooters[i][5] is None]
            place = {}
            if len(free) > 1:
                pattern = WALL_DZ[turn[0] % len(WALL_DZ)]
                for k, i in enumerate(free):
                    col, row, _, dist, _, _ = shooters[i]
                    if row > 0:
                        # A raised group keeps one depth (a deck in front hides a figure two metres behind
                        # it): it is staggered sideways instead.
                        lean = RAISED_DX[(turn[0] + k) % len(RAISED_DX)]
                        if abs(col) >= 2:
                            lean = -abs(lean) if col > 0 else abs(lean)      # in from the wall-walk's edge
                        place[i] = (lean, 0.0)
                    else:
                        place[i] = (0.0, 0.0 if col == 0 else pattern[k] * (.5 if dist == 'N' else 1))
                turn[0] += 1
            elif free and shooters[free[0]][0]:
                col = shooters[free[0]][0]
                out = 1 if abs(col) == 1 else -1
                size = SOLO_DX[turn[0] % len(SOLO_DX)]
                if out > 0:
                    size = min(size, .55)       # column ±1 stays inside the report's 'out wide' line (x 3.6 m)
                place[free[0]] = (out * (1 if col > 0 else -1) * size, 0.0)
                turn[0] += 1
            for i, (col, row, kind, dist, seq, fixed) in enumerate(shooters):
                dx, dz = fixed if fixed is not None else place.get(i, (0.0, 0.0))
                c.foe(beat, col, row, kind, dist, seq, dx=dx, dz=dz)

    # Bars 1-8. The rampart taught: three of them, a knight on each kick between, a Tough and a pair with no
    # dodge, the heavy alone, two more ramparts, and a raised pair on the fill into the verse.
    c.section('Ash field', 0)
    # Polish 2 (the owner's headset run: "a little overwhelming ... dodges crazy obstructing view"): the level's
    # first impression teaches the rampart plainly. One rampart a bar at most, on the snare, alternating sides,
    # the defender it carries on its open side, where no pillar stands between him and the player; the knight on
    # the next kick on the same side, away from the pillar just passed. Never more than two enemies in view at
    # once: the first wall of three comes in the chorus.
    ph(0, '. . . |EL&nN+1:bs n+2 . . |ER&nN-1:bs n-2 . . |EL&nN+1:bs t0 . . . '
          'n-2&n+2 . . . c0 . . |ER&nN-1:bs . . . |EL&nN+2 . . n-2^&n+2^ .')

    # Bars 9-16. Verse: a rampart, a breach, a rampart, a breach, a knight or a Tough on the kicks; then the first charge
    # reaches the line, punch sequence one, taught: a guard on each kick, a raised answer, both hands, and
    # a centre guard as the cadence, with a raised shot up to the right after it. The verse closes on a duck.
    c.section('Trench verse', bar(9))
    # The Castle set's bars are stone that stands in the lane from far off, and a bar's beam is at eye
    # height: nobody on the floor in the middle columns for the three seconds before one. The verse's first
    # knight steps out of a bunker on the left.
    bunker(bar(9), -1)
    # Polish 2: one rampart or breach a bar, each defender on the open side (a pop-in on the pillar's own side
    # was in view half a second and then behind that pillar until its beat), and each knight on the side the
    # last pillar left open; nobody in the middle before a breach, whose centre pillar stands in front of it.
    ph(bar(9), '. |ER&nN-1:bs . . n+2:bs |C&|EL . . t+2 |EL&nN+1:bs . . . |C&|ER&nN-1:bs@-.5,0 . .')
    turn[0] = 25        # the crowd placement from here on as it was before polish 2 thinned bars 1-12
    ph(bar(13), 's- . s+ s- n-1^ . s-&s+ . s0 . n+1^ . . _ . .')

    # Bars 17-24. Chorus, the barrage: a rolling wall of five (three, then two half a beat later), a knight
    # out wide on each side of a raised pair, then the shells come in: three ducks with nobody to shoot.
    # Then mirrored, the ducks a beat apart. A bar's beam hides the floor of the middle columns for four
    # seconds before it: the knights before the ducks stand out in column ±2, and the centre Tough of the
    # wall appears in place (a runner down column 0 would pass through the first bar's shell).
    c.section('Trench chorus', bar(17))
    for start, flip in ((17, False), (21, True)):
        # The second time its Tough stands at its own end: the duck just before would hide a centre pop-in.
        ph(bar(start), 'n-2&n-1&t-1 n+1&n+2' if flip else 'n-2&n-1&t0:bs n+1&n+2', .5, mirror=flip)
        ph(bar(start + 1), 'n-2 n-2^&n+2^', mirror=flip)
    ph(bar(19), '. . . _ . - . _ . . . . . . . . . . . _ - - . .')
    double(bar(25) + .5)            # the band stops dead: the first snare hit

    # Bars 26-32. The band returns on a heavy at arm's length and a knight on the right hands over to punch
    # sequence two: a centre guard, then alternating hands on the kick, widening, ending on the right (polish:
    # not both, which put the left hand twice in 0.4 s). A Near rush
    # of Toughs closing on a Near wall (its centre Tough appears in place: the shallow bar is in a runner's
    # path), a duck and a raised arc on the way up, and a shallow duck into the barrage.
    c.section('Curtain wall', bar(26))
    ph(bar(26), 'cN0 . . . s0 . s+ . s-- s+ s- s+')
    ph(bar(29, 2), 'tN-1:rfs . tN+1:rfs nN-1&tN0:bs&nN+1 . . |ER . . . n-2^&t0^^&n+2^ . |ER&nN-2 . |EL')

    # Bars 33-40. Barrage: the volley, wall, single, a pickup stepping toward the next wall, wall, single,
    # the second wall raised into an arc; then mirrored. Then under the shells: round a pillar each way with
    # a raised enemy on the open side, two ducks, and the Near heavy before the walker.
    c.section('Barrage', bar(33))
    ph(bar(33), 'n-1&t0:bs&n+1 . n-2 n-1 n-1^&t0^^&n+1^^ . n+2 nN+1 nN-2:bs&n+2^ |EL&n+2^ . |ER&nN-1 . |C&|EL . '
                '|ER&nN-1')      # polish 2: no defender at this breach: an outer pillar on its open side two beats
                                # either side hid him on either side of it, at his appearance or before his beat
    ph(bar(38), '|R . . |L n+1^ _ . -')
    ph(bar(40), 'cN0')      # near: at Middle range it would stand behind the walker's first yoke

    # Bars 41-48. The slag walker: its two sweeps and kicked plate set the body moves (fixed below). Nobody
    # where a sweep or the plate would hide them. Up from the first sweep into a pair of strikes on the kick
    # and snare, handed to knights on the left; the Tough before the plate on the side the lean opens, the
    # set piece's guard on the snare just past the plate, raised knights out of the second sweep, a raised
    # knight on the way up into two strikes on the backbeat, a wall on the right, and the heavy with air.
    c.section('Slag walker', bar(41))
    ph(bar(41), 'n-1^&n+1^ . . . . . . n-1 n-2 . t-1 . . . . n-2^ n+1^')
    prop_duck(65.671)
    prop_pillar(68.863, 'R')
    # Wide on the open side of the kicked plate, a beat after it: on the plate's own beat the plate hid half of
    # him. The lean is still held, so it carries the strike.
    c.shield(c.beat_at(68.863) + 1, dx=-.8)
    prop_duck(71.547)
    ph(bar(46), '. s- . s+ n-1^&n+1&n+2^ . . s- cN0 . . .')

    # Bars 49-56. The winch yard: look up. A far arc and a far Tough, a stair up each side from a pillar (the
    # Thunderhawk passes in bar 51), two ducks; then under the singer a squeeze each way: three pillars a
    # beat apart, each further out, so the lean grows.
    c.section('Winch yard', bar(49))
    ph(bar(49), 'nF-2^&nF0^^&nF+2^ . . . tF+1^ . . . . |L&n+2 n+2^ n+1^^ . |R&n-2 n-2^ n-1^^ . . . . . '
                '|EL&- . _ |L |FL |EL tN-1 |R |FR |ER tN+1')

    # Bars 57-64. The nave, first peak. Polish (round 4 review): bars 57-60 are the chorus's drum bar four times
    # (K S K-K S), so they are the level's cell four times, the Ash field's bar 2: a close wall on the kick, the
    # rampart on each snare (an outer pillar, a knight close on its far side); on the fourth the wall's Tough
    # stands up on the works. Walls farther out stood behind the next rampart, and a raised arc behind the
    # pillars and the works. Then a stack out of a shallow duck, a heavy, a wall.
    c.section('Nave sweeps', bar(57))
    # Polish 2: each rampart's knight stands on its open side (on the pillar's own side he was behind it for the
    # last quarter second before his beat), and four metres deeper: he appears as the last pillar passes the
    # player, and that close the pillar beside the head hid him.
    ph(bar(57), 'nN-2:bs&t0:bs&nN+2 |EL&nN+1:bs@-.3,4 . |ER&nN-1:bs@.3,4 nN-2:bs&t0:bs&nN+2 |EL&nN+1:bs@-.3,4 . |ER&nN-1:bs@.3,4 '
                'nN-2:bs&t0:bs&nN+2 |EL&nN+1:bs@-.3,4 . |ER&nN-1:bs@.3,4 nN-2:bs&t0^^&nN+2 |EL&nN+1:bs@-.3,4 . |ER&nN-1:bs@.3,4 '
                '. . . - . . n-2^&n-1^^&t0^^ . cN0 . . . . . n-1&t0&n+1 .')
    turn[0] += 7        # the crowd placement after the nave as it was before the polish (its ramparts are placed by hand)

    # Bars 65-70. Cavalry: riders either side, the pod wall, a wall of Toughs, riders again, a pillar in the
    # empty bar and the second dead stop.
    c.section('Nave cavalry', bar(65))
    # The wall's two outer knights come out of drop pods that land either side as the riders pass; the
    # first right-hand rider gallops inside the pod.
    ph(bar(65), 'm- . . . t0^ . . . n-2&t-1&t+1 . m+:rideBeat . m-:rideBeat . n-1^ n-2')
    c.rider(bar(65, 3), 1, lane=3.8)
    pod(bar(65, 5), -2)
    pod(bar(65, 5), 2)
    c.phrase(bar(69), '|R')          # nothing in the middle or on the right for four seconds before it
    double(bar(70) + .5)

    # Bars 71-78. The band returns and the charge reaches the line: punch sequence three, a guard for each hand
    # on the kick and two on the kick and snare, then (polish: the left hand alone, not both, a beat after the
    # right) two wider the other way round, handed
    # to a knight on the left. Then the demons dive: a heavy, and a squeeze each way (three pillars, each
    # further out) with a demon rushing in close on the open side; out of the last pillar a lean into a guard,
    # a guard on the left, and two Toughs.
    c.section('Demon gallery', bar(71))
    ph(bar(71), 's-&s+ . s- s+ s- . s++ s-- n-1 . cN+1 . |R&nN-1 |FR |ER nN-2 . . tN-1 . '
                '|L&nN+1 |FL |EL s++ . . tN+1 . s- . t-2&t-1 .')

    # Bars 79-86. The charge: riders and demons with a lean toward each rider, a Near rush, riders and a
    # wall of Toughs; then a pillar and two ducks as the singer leaves.
    c.section('The charge', bar(79))
    ph(bar(79), 'm-:rideBeat&|R . b+1 . m+:rideBeat&|L . b-1 . nN-2:rss nN-1:rss . . nN+2:rss nN+1:rss . . '
                'm+:rideBeat . m-:rideBeat n+2 n-2@0,2&t-1@0,0&t+1@0,0 . . . . |R . . _ . . -')

    # Bars 87-96. Half time: Toughs march in on the downbeats, round a pillar toward each; a Near rush of
    # Toughs into a wall; the heavy, the crusher clamp and a raised arc straight out of it, a Tough, and the
    # Toughs reach the line.
    c.section('Half time', bar(87))
    ph(bar(87), 't+1:walk . |EL&nN+1 . t-1:walk . |ER&nN-1 . tN0 . |EL&tN+1 . n-1&t0&n+2:bs . |ER .')
    ph(bar(91), 'cN0')      # near: the clamp is already down on its bar twelve metres on
    prop_duck(147.250, posts=False)       # the clamp's own jaws stand where the posts are
    ph(bar(93) + 3, 'n-2^&n0^^&n+2^ . . t-1 s+')
    # Punch sequence four on the half-time kit as the kick comes back: kick, kick, snare, widening, then both
    # hands on the kick after the one, handed to a knight out on the right. Both hands come early enough that
    # their guards start their run short of the Warhound's first bar.
    ph(bar(95), 's- . s0 . s+ . . . . s-&s+ . . . . n+2^', .5)

    # Bars 97-102. A Warhound wades across the road ahead: far heavies with all the room in the world, one
    # each side, a duck and a pillar each way under its footfalls, then a wall.
    c.section('Warhound', bar(97))
    ph(bar(97), 'cF-2^ . . _ |R . |L . cF+2^ . . . |L . |R . n-1@0,0&t0:bs&n+1 . n-2^&n+2^ . . . . .')

    # Bars 103-110. The breakdown: the kick only on the one. Heavies in drop pods and footwork, then
    # guards on the fill's kick and snare, both hands on its last snare, and a shot on its last kick.
    c.section('Breakdown', bar(103))
    ph(bar(103), '. . . . . . |L . . . . . |R&- . |R . _ . . . |EL&- . |ER .')      # the body alone, on the kick
    pod(bar(103), -1, 'c', dx=-.6)
    pod(bar(105), 1, 'c', dx=.6)
    chain(bar(109), ((0, -1), (1.25, 1), (4, 2)))
    ph(bar(110, 3.25), 'n-1')        # on the fill's kick, a second clear of the next strike

    # Bars 111-118. Half time again, heavier: the bunkers, and the Toughs reach the line again; a raised
    # arc, then round a pillar each way into a Near Tough on its open side, a duck and a raised arc once its
    # beam has passed, and a Near heavy.
    c.section('Last stand', bar(111))
    bunker(bar(111), -1)
    bunker(bar(111), 1)
    # Punch sequence five on the half-time kit, handed over by the bunkers: the kick, the snare, the next kick
    # in the centre, both hands on the snare, then a knight out on the right.
    ph(bar(111), '. s+ s- . s0 . s-&s+ . n+2 n+1 n-1^&t0^^&n+1^ . . . |R tN+1 . . |L tN-1 . . . _ '
                 '. . n-2^&t0^^&n+2^ . cN-1')

    # Bars 119-126. The drums stop: the breather. A Thunderhawk crosses the left flank: a slalom of its
    # strafing first, then its ordnance comes down the lane at the player, the built-in charts' figures (one,
    # a row across the head, one, a diagonal, a column). A bomb flies four seconds down the lane on its side
    # of the rail, so they come once the last pillar on their side is behind the player. Both hands on the
    # one snare hit that launches the missile.
    c.section('Thunderhawk', bar(119))
    ph(bar(119), '. |R . |L')
    ph(bar(121), 'b0 . . . b-1&b0&b+1 . . . b0 . . . . . b-1^&b0&b+1v . . . . . . b0 . . . . . . . . . . . . '
                 'b0v&b0&b0^', .5)
    c.phrase(bar(126), 's-&s+')      # the snare roll: both hands on its first hit (a punch on every beat asked one hand twice in 0.4 s)

    # Bars 128-132. The breach, the first passage that mixes all three: a wall (its left knight a metre in from
    # the Thunderhawk's flank), a knight out wide either side of both hands, Near Toughs before the lintel (at
    # Middle they would be behind its posts), the centre one appearing short of it, both hands beyond.
    c.section('Breach', bar(128))
    ph(bar(128), 'n-1@1,0&t0&n+1@0,0 n+2 n+1 . s-&s+ . . . nN+1:rss@0,0&nN-1:rss@0,0 . tN0:bs . . . . . . s-&s+')
    prop_duck(208.910)

    # Bars 133-140. Sanctuary, the third peak and the longest punch sequence: centred guards on the
    # backbeat, then a strike and a raised answer on each beat, then every beat, widening, ending on both
    # hands. Then the volley once more, now all Toughs, riders and a heavy alone.
    c.section('Sanctuary', bar(133))
    ph(bar(133), 's- . s+ . . s0 . . s- . . s+ . . s0 . s- . s+ . . s0 . . s+ . . . s-&s+ . . .', step=.5)
    ph(bar(137), 't-1&t0&t+1 . n-2 n-1 t+1^&t0^^&t-1^ . n+2 n+1 m+:rideBeat . m-:rideBeat . cN0 . . .')

    # Bars 141-149. The gate Warhound is the opponent (its guns have been firing once a bar since bar 139:
    # gunkata/imperium_stage.py). Two knights down the trench while it plants a foot in the lane, a clear
    # lane while its hull comes down, two gunners on the ram bar under the hull, on the right, the open
    # side of the foot; round the foot, under the bar, both hands on the way out as it goes up behind
    # you, an arc of three over the lane beyond it, and a heavy on the far side.
    c.section('Under the Warhound', bar(141))
    from .imperium_stage import BOSS_DUCK, BOSS_PILLAR, BOSS_RIDERS_Y

    ph(bar(141), 'n-1 n-2 n-2 .')
    # Both at its right-hand end: the tilt plate hangs in front of the middle of the bar.
    for beat, kind, x in ((bar(143), 't', 1.35), (bar(143, 3), 'n', 1.9)):
        # They stand on the bar, which has been down and still since the middle of bar 142.
        appears = c.time(beat - c.pop_lead) * 3.0 + 12.0
        c.foe(beat, 0, 0, kind, 'M', 'bs', dx=x, dy=BOSS_RIDERS_Y, dz=BOSS_DUCK * 3.0 + .5 - appears, perch=False)
    prop_pillar(BOSS_PILLAR, 'L')       # the stanchion on the inside of the planted foot
    prop_duck(BOSS_DUCK, posts=False)       # the bar's own stabilisers stand where the posts are
    ph(bar(145), '. . s-&s+ . n-1^ n0^^ n+1^ . c+1 . . . . s- . s+')

    ph(bar(149), 'n-1^&n0^&n+1^')        # three on the perches as the band winds up

    # Bars 150-158. The gallop, the second passage that mixes all three: four walls a bar apart (line, line,
    # arc, arc), each handed on beat 4 to a guard on the far side (a wall of three is a second clear of a
    # strike, and its Tough stands at its own end, not in front of the guard); then punch sequence seven on
    # the gallop's backbeat, widening, both hands as the cadence, a raised shot on the open side of the keep's
    # plate, and the lean into the plate carrying the last strike; the yoke, and the volley on the final hit.
    c.section('Gallop', bar(150))
    ph(bar(150), 'n-2&n-1&t-1 . . . n+2&n+1&t+1 . . s- n-2^&n-1^^&t0^^ . . s+ n+2^&n+1^^&t0^^ . . s-&s+ '
                 '. s0 . s- . s+ . . . n+1^ . s++')
    prop_pillar(249.653, 'L')
    prop_duck(251.668)
    # Polish: the level's own last word is the volley, not a lone heavy: the heavy on the final hit with a knight
    # either side, out past the yoke's posts.
    c.phrase(round(c.beat_at(252.95) * 2) / 2, 'n-2:bs&c0&n+2:bs')
    return c
