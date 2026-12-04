"""For The Emperor - Scrap Basilica: the round-5 trial chart, second pass (GUNKATA_EMPEROR_CHART=r5 selects it).

The owner on round 4's opening: "a little overwhelming in terms of enemies + dodges crazy obstructing view". So the
level opens on the gun alone and builds: the riff's toms bring one knight at a time, the verse an ostinato of two that
grows to the full backbeat, and only then is the rampart taught. Round 5's method (docs/patterns.md, "Passages"): one
lead, one cell and one verb per passage; the body worked hard in a few passages on the song's best moments and the
gun alone for long stretches between; pop-ins appear on the beat they are written on (`pop_lead = 0`).

The identity is a siege. Second pass (two reviews: "159 bars at one dynamic with one accent"):
- THE WALL is the level's signature, and it is rare: four or five knights on a shot-only downbeat, arpeggiated onto the
  kick or snare that follows (the chart report allows three on one beat and five inside 1.5 s), with the 1.5 s before
  it clear and an empty bar after it. Seven in the level (16, 26, 33, 66, 101, 127, and the last hit). The three-knight
  downbeat stamp that opened 22 bars is gone.
- The loudest section (the first chorus, 26-35, -0.8 dB) is the gun's peak: wall, breath, five bars at the FULL rate of
  the backbeat (kick, snare, kick, the kick's "and", snare), wall, breath. Elsewhere the half-time is a choice.
- Entries per passage: patient `bsN` in the intro and the hush, `bsE` (fires first) as the default pop-in, `stE` Toughs
  and heavies that stand and fire, `walk`/`rfs` infantry advancing, riders in streams of two and three, Far knights.
- Dodges carry: a Near knight appears inside the lean on the open side (trench chorus, nave, the demon squeeze, the
  Warhound's footfalls, the breakdown, the gallop). No Tough or heavy within a beat of a dodge.
- Strikes trace the drums (K S K K S), centred guards at the cadences, one both-hands moment in the level (the missile).
- The ending: a wall and the heavy on the last hit. No strike.

At 150 BPM a beat is 0.4 s: opposite leans two beats apart or more, compound dodges a bar apart, a body move on every
beat for one bar at most, and the same hand three beats apart or more.

THE PLAN (bars are the score sheet's, 1-based; times at the bar's start)
 bars     time    lead                               verb          cell                                axis          ending
 1-8      0.1     riff, toms on 2 and 4, the stab    shoot         `. n-1:bsN . .` (one on the tom)    count, threat  hand-off: a raised pair on the fill, arpeggiated
 9-16     12.9    voice over the kick                shoot         `n+1 . n-1^ .` -> `n-1 tN-1 n+2^ n+2` half time grows to the backbeat  the first wall (4+1), then air
 17-24    25.7    backbeat under the voice           dodge+shot    `n . |EL . |ER` (sway, shoot)       what the sway carries  truncation into the shells: two ducks
 25       38.5    the band stops dead                strike        `s0` on the stop                    -             -
 26-35    40.1    the chorus: LOUDEST                shoot         wall / air / `K S K K S` full rate  height, kind, dwell  wall, air, the heavy
 36-37    56.1    the guitars without the voice      strike        `s0 s- . s+` on K S K'              width         hand-off: a raised pair
 38-40    59.3    the vocal tag, the walker nears    shoot         singles, infantry walking           -             the heavy on the kick of 3
 41-48    64.1    guitar lead, the slag walker       dodge+strike  walker dodge, cover / fists on 3-4  width         a Tough and a Far knight
 49-54    76.9    the solo, the Thunderhawk passes   shoot         a Far arpeggio, a stair up one side  height       thin: one patient target
 55-62    86.5    chorus two (the nave)              dodge/shoot   `. |EL . |ER&nN` / `nN . n^&n^ .`    kind (squat, compound, carry)  every beat on the fill
 63-72    99.2    the cavalry, the second stop       shoot         rider streams, the pod wall          -             the stop: a guard each hand in turn
 73-78    115.3   the voice, demons diving           dodge/shoot   `|R |FR&nN-2 |ER n-1^` / shoot bar   mirror, carry  the gate on the fill
 79-86    124.9   the charge, the fill               shoot/strike  rider pairs, bombs, Near rushers, drops  -        a punch run on the kicks
 87-96    137.7   half time: the snare and a shell   dodge/shoot   `t:walk . |E .` (on the kit's kicks)  carry        the clamp, the arc, a punch run
 97-102   153.6   the Warhound's footfalls           shoot/dodge   heavy, then a held lean that carries  -            a wall, then the empty build
 103-110  163.2   the breakdown: kick on the one     dodge         `_ . |L .` / `- . |R .`             hold, carry   the squeeze into the snare roll's fists
 111-118  176.0   half time, guitars; the bunkers    shoot         the kit's kicks and snare, infantry  kind          the heavy before the hush
 119-125  188.8   drumless: the Thunderhawk          dodge, shoot  a held lean each way, then `b0 . . .`  count      the column of bombs; patient Far knights
 126      200.0   the snare roll, the missile        strike        `s-&s+` (the level's only one)      -             -
 127-132  201.6   the hawk breaks, the breach        shoot/strike  the wall; air; fists on the bursts  -             a centred guard past the lintel
 133-136  211.2   sanctuary: the voice, backbeat     strike        `. s- s0 s+` on S K S               width         a centred guard
 137-140  217.6   the voice, the Warhound's guns     shoot         infantry, standing Toughs, a rider stream  -      the heavy on the snare
 141-149  224.0   under the gate Warhound            set piece     round 4's boss                      -             an arc on the perches
 150-159  238.5   the gallop                         fused         `shots . |ER&nN .` / `|ER . s- s0`  height        the plate, the yoke, the last wall and the heavy
"""
from ...chartkit import Chart
from ...scenes import EMPEROR_DRIFT


def chart(duration, modkit=False):
    c = Chart(150, 0.070, duration, drift=EMPEROR_DRIFT, side_entry=False)
    c.pop_lead = 0                      # pop-ins appear on the beat they are written on (the helpers read it live)
    bar = c.bar

    # The obstacle inside a prop the player dodges (round 4's helpers): in the Castle set the stone stands in the
    # lane and the prop comes down on it; in a mod-kit build it is invisible and rises inside the prop.
    c.piers = []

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

    # Arrivals (gunkata/imperium_events.py builds them): a pod or a bunker door on the second its enemy appears.
    c.pods, c.bunkers = [], []

    def pod(beat, col, kind='n', dx=0.0):
        appears = c.time(beat - c.pop_lead)
        c.foe(beat, col, 0, kind, 'M', 'bs', dx=dx)
        side = -1 if col < 0 else 1
        c.pods.append((appears, col * 3.0 + dx + side * .9, appears * 3.0 + 12.0 + 2.3))

    def bunker(beat, side, kind='n'):
        appears = c.time(beat - c.pop_lead)
        c.foe(beat, side, 0, kind, 'M', 'bs', dx=side * .4)
        c.bunkers.append((appears, side, side * 5.3, appears * 3.0 + 12.0))

    # Round 4's crowd placement: shooters off their grid points, a wall's enemies two or four metres apart in depth,
    # a single half a metre to a metre sideways and now up to three metres deeper (pop-ins no longer all stand
    # exactly 12 m out); `@dx,dz` after a token places one by hand.
    WALL_DZ = ((0.0, 2.0, 4.0), (4.0, 2.0, 0.0), (2.0, 4.0, 0.0), (0.0, 4.0, 2.0))
    SOLO_DX = (.7, .5, .9, .6, .8)
    SOLO_DZ = (0.0, 2.0, 1.0, 3.0, .5, 2.5)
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
                        lean = RAISED_DX[(turn[0] + k) % len(RAISED_DX)]
                        if abs(col) >= 2:
                            lean = -abs(lean) if col > 0 else abs(lean)
                        place[i] = (lean, 0.0)
                    else:
                        place[i] = (0.0, 0.0 if col == 0 else pattern[k] * (.5 if dist == 'N' else 1))
                turn[0] += 1
            elif free:
                col, row, _, dist, seq, _ = shooters[free[0]]
                # Depth only for floor knights that appear in place at Middle or Far range: a runner keeps its lane
                # (an offset sends it through the perches), a Near knight its spot beside the cover that frames it, and
                # a raised one its perch (a deeper perch hides the next one up).
                still = (seq or 'def').startswith(('bs', 'stE'))
                deep = SOLO_DZ[turn[0] % len(SOLO_DZ)] if still and dist != 'N' and not row else 0.0
                if col:
                    out = 1 if abs(col) == 1 else -1
                    size = SOLO_DX[turn[0] % len(SOLO_DX)]
                    if out > 0:
                        size = min(size, .55)
                    place[free[0]] = (out * (1 if col > 0 else -1) * size, deep)
                else:
                    place[free[0]] = (0.0, deep)
                turn[0] += 1
            for i, (col, row, kind, dist, seq, fixed) in enumerate(shooters):
                dx, dz = fixed if fixed is not None else place.get(i, (0.0, 0.0))
                c.foe(beat, col, row, kind, dist, seq, dx=dx, dz=dz)

    def P(number, tokens, step=1.0, mirror=False):
        ph(bar(number), tokens, step, mirror)

    def at(number, beat, tokens, step=1.0, mirror=False):
        ph(bar(number, beat), tokens, step, mirror)

    def wall(number, first, second, gap=.5, beat=1.0):
        """THE WALL: three on the downbeat and the rest on the drum hit after it (the report allows three on one
        beat and five inside 1.5 s). Nothing in the 1.5 s before it; leave the bar after it empty."""
        at(number, beat, first)
        at(number, beat + gap, second)

    # ============================================================== TIER ONE: THE ASH FIELD AND THE TRENCH
    # ---- 1-8. LEAD: the riff, its toms on 2 and 4; the kick's eighth-note stab in 4; the fill in 8.
    # CELL: one knight on the tom of beat 2, side to side. AXIS: count and threat (patient targets that never fire,
    # then ones that fire first, a Tough standing far down the trench on the stab). ENDING: a raised pair on the
    # fill's kick and tom. No dodge: the level opens on the gun alone.
    c.section('Ash field', 0)
    P(1, '. n-1:bsN . .')
    P(2, '. n+1:bsN . .')
    P(3, '. n-1:bsE . n+1:bsE')
    P(4, 'tF0:stE . . .')                                       # the stab: a Tough far down the trench, standing
    P(5, '. n+2 . n0')
    P(6, '. n0^^:bsE . n+1^:bsE')
    P(7, '. n-1@.5,2&n-2@0,0 . n+1@-.5,2&n+2@0,0')
    at(8, 3, 'n-2^:bsE')                                        # the fill: K on 3, the tom after it
    at(8, 3.5, 'n+2^:bsE')

    # ---- 9-16. LEAD: the voice over the kick (K . S . K K S .). CELL: a knight on the kick of 1, one up on the works
    # on the kick of 3. AXIS: rate: half time for four bars, then the snares join (a Near Tough on 2, the aim
    # dwelling on one side and climbing). ENDING: the first wall, after a bar that thins to one runner.
    c.section('Trench verse', bar(9))
    bunker(bar(9), -1)                                          # the first knight steps out of a bunker
    P(9, '. . n+1^:bsE .')
    ph(bar(10), 'n+1 . . . . n-1^:bsE . .', .5)                # the second kick of 3, on its 'and'
    ph(bar(11), 'n-1 . . . nF0:bsN . . .', .5)
    ph(bar(12), 'n+1 . . . . t-2^:stE . .', .5)
    P(13, 'n-1 tN-1:bsE n+2^:bsE n+2')
    P(14, 'n+1 tN+1:bsE n-2^:bsE n-2')
    P(15, 'n0:rfs . . .')
    wall(16, 'n-2&n0^^:bsE&n+2', 'n-1^:bsE&n+1^:bsE', gap=1)   # the first wall: kick, then the snare

    # ---- 17-24. LEAD: the backbeat under the voice. The rampart taught. CELL (two bars, once it is taught): a sway on
    # each snare, the second carrying a Near knight on the open side; then a shoot bar on the kicks ("sway, shoot").
    # AXIS: what the sway carries, and its order (left first, then right first).
    # ENDING: truncation into the shells: two ducks.
    c.section('Trench chorus', bar(17))
    P(17, '. . . |EL')
    P(18, 'nN+1:bs . . |ER')
    P(19, '. |EL . |ER&nN-1:bsE')
    P(20, 'nN-1:bs . n-2^:bsE .')
    P(21, '. |ER . |EL&nN+1:bsE')
    P(22, 'nN+1:bs . n-2^:bsE |ER&nN-1:bsE')
    P(23, 'nN-2:bs . - .')
    P(24, '_ . . .')
    c.shield(bar(25) + .5)                                      # the band stops dead: one centred guard on the stop

    # ---- 26-35. LEAD: the chorus over the backbeat, the loudest section: the gun's peak. CELL: the wall, a bar of
    # air, then the backbeat at full rate (K S K K' S: every drum hit a knight), the aim dwelling on a column and
    # climbing it. AXIS: height, kind, then Toughs on the snares. ENDING: the Near wall on the peak, air, the heavy.
    c.section('Curtain wall', bar(26))
    wall(26, 'n-1&t0&n+1', 'n-2:bsE&n+2:bsE')                 # kick, kick
    P(28, 'n-1:stE n-1^:bsE n+1:stE n+1^:bsE')
    ph(bar(29), 'n+2 . n+2^:bsE . n-2:rfs nF0:bsN n-2^:bsE .', .5)
    ph(bar(30), 'n0 . tN-1:bsE . n+1:bsE n+1^:bsE tN+1:bsE .', .5)
    ph(bar(31), 'n-2 . n-2^:bsE . n+2:walk nF0:bsE n+1^:bsE .', .5)
    P(32, 'tF0:bsE . . .')                                      # a Tough far down the trench, then clear for the wall
    c.section('Barrage', bar(33))
    wall(33, 'nN-1&tN0&nN+1', 'n-2^:bsE&n+2^:bsE', gap=1)        # kick, snare
    P(35, 'cN0 . . .')
    # ---- 36-37. LEAD: the guitars without the voice. A punch run on the kit (K . K S / K S . S), centred on the ones.
    P(36, 's0 . s- s+')
    P(37, 's0 s- . s+')
    P(38, '. n0^^:bsE . n+1^:bsE')
    P(39, '. t+2:walk . n-2:walk')
    P(40, 'n+1^:bsE . cN0:bsE@0,0 .')           # near: at Middle range he would stand behind the walker's first yoke

    # ============================================================== TIER TWO: THE WALKER, THE NAVE, THE CHARGE
    # ---- 41-48. LEAD: the guitar lead; the slag walker. Its two sweeps and kicked plate are the dodges (fixed).
    # CELL (two bars): the walker's dodge (a Near knight inside the first lean), then fists on the drums.
    # AXIS: width. ENDING: a Tough and a far knight. (No fist in the two seconds before a sweep or the plate.)
    c.section('Slag walker', bar(41))
    P(41, 'n-1^:bsE&n+1^:bsE . . .')
    prop_duck(65.671)                                           # the first sweep (bar 42, beat 1)
    P(42, '. . |R&nN-1:bsE .')
    P(43, '. . n-1:bsE .')
    prop_pillar(68.863, 'R')                                    # the kicked plate (bar 44, beat 1)
    c.shield(c.beat_at(68.863) + 1, dx=-.8)                     # the lean held into a guard on the open side
    P(44, '. . n-2^:bsE .')
    prop_duck(71.547)                                           # the second sweep (bar 45, beat 3.7)
    P(46, '|L . s-- s++')
    P(47, 'n-1^:bsE . s+ s0')
    P(48, '. tN0:stE . nF+1:bsE')

    # ---- 49-54. LEAD: the solo; the Thunderhawk passes overhead (51). Look up. CELL: a stair up one side on the
    # beats after the kick, mirrored, after a Far arpeggio across the works. AXIS: height. ENDING: thin into chorus two.
    c.section('Winch yard', bar(49))
    P(49, 'nF-2^:bsE . nF0^^:bsE nF+2^:bsE')
    P(50, '. tF+1^:bsE . n-1:walk')
    P(51, '. n+2 n+2^:bsE n+1^^:bsE')
    P(52, '. n-2 n-2^:bsE n-1^^:bsE')
    P(53, 'n-1:walk . n+1:walk nF+1:bsE')
    P(54, '. . n0^^:bsN n+2:bsE')

    # ---- 55-62. LEAD: chorus two, the drum bar K S K-K S. The nave: the rampart at full strength. CELL (two bars):
    # a dodge bar (cover on both snares), then a shoot bar (the volley on the kicks). AXIS: kind of cover (outer
    # pillars carrying a Near knight, a squat with the first, the centre). ENDING: every beat on the fill (61).
    c.section('Nave sweeps', bar(55))
    P(55, '. |EL . |ER&nN-1:bsE')
    ph(bar(56), 'nN-1:bs . . . n+1^:bsE n+2^:bsE . .', .5)      # the kick's two hits on 3
    P(57, '. |EL . _')
    P(58, 'nN-1:bsE . t+1^^:stE&n+2^:bsE .')
    P(59, '. |EL&- . _')
    P(60, 'nN+1:bsE . t0^^:stE&n+2^^:bsE .')
    P(61, '_ |EL . |ER&-')
    P(62, 'nN-1:bsE . n+1^:bsN n-2:walk')

    # ---- 63-72. LEAD: the voice, then the cavalry: riders in streams down one flank, the pod wall. Shooting only.
    # ENDING: the second dead stop: a guard for each hand, one after the other (K, then the kick after the snare).
    c.section('Nave cavalry', bar(63))
    P(63, '. cN0:stE . n-2^:bsE')
    ph(bar(64), '. . n-2^:bsE . . n0^^:bsE . .', .5)
    P(65, 'm-:ride m-:ride . .')
    pod(bar(66), -2)
    pod(bar(66), 2)
    at(66, 2, 'n-1^:bsE&t0^:stE&n+1^:bsE')                     # the pod wall: the pods on the kick, three on the snare
    P(68, 'm+:rideBeat m+:rideBeat . n-1^:bsE')
    at(70, 1.5, 's-')
    at(70, 2.5, 's+')
    P(71, 'nN-1:bsE . nN+1:bsE n0:rfs')
    ph(bar(72), 'n-2^:bsE . . . . n-1^:bsE . .', .5)

    # ---- 73-78. LEAD: the voice over the backbeat; the demons dive. CELL (two bars): a squeeze, three pillars on
    # the beats each further out, a Near knight inside it on the open side, then a shoot bar on the open side.
    # AXIS: mirror. ENDING: the centre and the gate on the fill.
    c.section('Demon gallery', bar(73))
    P(73, '|R |FR&nN-2:bsE |ER n-1^:bsE')
    ph(bar(74), 'nN-1:bs . . . n+2^:bsE n+1:bsE . .', .5)
    P(75, '|L |FL&nN+2:bsE |EL n+1^:bsE')
    ph(bar(76), 'nN+1:bs . . . n-2^:bsE n-1:bsE . .', .5)
    P(77, '|R |FR&nN-2:bsE |ER nN-1:bsE')
    P(78, '. |C . |G')

    # ---- 79-86. LEAD: the voice and the charge. Rider pairs, bombs down the lane, Near rushers, knights dropping in.
    # Shooting only. ENDING: a punch run on the kicks and the fill.
    c.section('The charge', bar(79))
    P(79, 'm-:rideBeat m-:rideBeat b0 .')
    P(80, 'm+:rideBeat m+:rideBeat b0 .')
    P(81, 'nN-2:rss nN-1:rss . n0:rfs')
    P(82, 'n+2:drop n+1:drop . n-1:rfs')
    P(83, 'm+:rideBeat t0:stE m-:rideBeat n+2')
    P(84, 't-2:bsE . t+1:stE .')
    P(85, 's0 . s+ s-')
    at(86, 2, 's0')
    at(86, 3, 's+')

    # ---- 87-96. LEAD: half time; the snare with a shell bursting on the flank. CELL: a Tough marches in on the kick,
    # cover on the snare. AXIS: what the cover carries (nothing, then a Near knight on the open side), and the kick
    # moving to the off-beat in the answering bars. ENDING: the heavy, the crusher clamp, a raised arc, a punch run.
    c.section('Half time', bar(87))
    P(87, 't+1:walk . |EL .')
    at(88, 1.5, 't-1:walk')                                    # the kick moves to the off-beat
    at(88, 3, '|ER&nN-1:bsE')
    P(89, 't+1:walk . |EL&nN+1:bsE .')
    at(90, 1.5, 't-1:walk')
    at(90, 3, '|ER')
    P(91, 'cN0 . . .')                  # near: the clamp is already down on its bar twelve metres on
    prop_duck(147.250, posts=False)     # the clamp (bar 93, beat 1)
    P(93, '. . n-2^:bsE&n0^^:bsE&n+2^:bsE .')
    P(94, '. . t0:bsE .')
    at(95, 1, 's0')
    at(95, 2, 's-')
    at(95, 3, 's+')
    at(96, 1.5, 's0')
    at(96, 4.5, 'n+2^:bsE')

    # ---- 97-102. LEAD: the Warhound's footfalls. Heavies with room, a lean held across two pillars under the feet
    # with a Near knight on the open side. ENDING: a wall on the footfall, then the empty build.
    c.section('Warhound', bar(97))
    P(97, 'cF-2^:stE . . .')
    P(98, '|R . |FR&nN-1:bsE .')
    P(99, 'cN0:bsE@0,0 . . n+2^:bsE')
    P(100, '|L . |FL&nN+1:bsE .')
    wall(101, 'n-1^:bsE&t0^^:stE&n+1^:bsE', 'n+2:bsE')            # snare, kick: four (the knight in the lean before it)

    # ============================================================== TIER THREE: THE BREAKDOWN TO THE GATE
    # ---- 103-108. LEAD: the breakdown, the kick alone on the one. The body is the kit. CELL: down on the kick, a
    # sway on 3, side to side. AXIS: the sway becomes a hold (two pillars a beat apart, the second further out, a
    # Near knight inside the hold). ENDING: the squeeze, three pillars, into the fists of the snare roll.
    c.section('Breakdown', bar(103))
    P(103, '_ . |L .')
    P(104, '- . |R .')
    P(105, '_ . |L |FL')
    P(106, '- . |R |FR')
    P(107, '_ . |L |FL')
    P(108, '. |R |FR |ER&nN-1:bsE')
    # ---- 109-110. LEAD: the snare roll and the toms. Fists on its hits, a centred guard on the last; the toms shot.
    at(109, 1, 's+')
    at(109, 2.25, 's-')
    c.shield(bar(110))
    at(110, 3.25, 'n-1')
    at(110, 4, 'n+1^:bsE')

    # ---- 111-118. LEAD: half time, guitars; the bunkers. The gun alone on the half-time kit (the snare on 3, the
    # kick's pickup on 4.5): infantry walking in, standing Toughs. ENDING: the heavy before the hush.
    c.section('Last stand', bar(111))
    bunker(bar(111), -1)
    bunker(bar(111), 1)
    at(111, 3, 'n0^^:bsE')
    at(111, 4.5, 'n+1^:bsE')
    at(112, 1, 'n-2:walk')
    at(112, 3, 't0^:stE')
    at(112, 4.5, 'n-1:bsE')
    P(113, 'n+1^:bsE . n-1^:bsE tF0:bsE@0,0')
    P(114, '. n0 t+1:bsE .')
    P(115, 'n-1^:bsE t0^^:stE n+1^:bsE .')
    P(116, '. tN+1:rfs . tN-1:rfs')
    P(117, '. n-2^:bsE&n+2^:bsE . .')
    P(118, '. cN-1:bsE . .')

    # ---- 119-125. LEAD: the guitar alone (no drums); the Thunderhawk strafes the flank. Its strafing first: a lean
    # held across two pillars, each way; then its ordnance down the lane, one cue a bar on the one (one bomb, a row
    # across the head, one, a diagonal, a column), patient Far knights between. A bomb flies through any pillar in
    # the lane in the six seconds after its cue, so leans and bombs cannot share these bars. ENDING: the column of
    # bombs, then both hands on the snare roll that launches the missile: the level's only guard for each hand.
    c.section('Thunderhawk', bar(119))
    P(119, '|R |FR . .')
    P(120, '|L |FL . .')
    P(121, 'b0 . nF0:bsN .')
    P(122, 'b-1&b0&b+1 . nF+1:bsN .')
    P(123, 'b0 . nF0:bsN .')
    P(124, 'b-1^&b0&b+1v . nF-1:bsN .')
    P(125, 'b0v&b0&b0^ . . .')
    c.phrase(bar(126), 's-&s+')

    # ---- 127-132. LEAD: the hawk breaks on the biggest hit; the groove returns, shells bursting on the snares.
    # The wall on the hit, a bar of air, fists on the bursts, a Near rush before the lintel; a centred guard past it.
    c.section('Breach', bar(127))
    wall(127, 'n-1&t0&n+1', 'n-2:bsE&n+2:bsE', gap=1)        # kick, snare
    at(129, 2, 's-')
    at(129, 3.5, 's+')
    P(130, 'nN+1:rss@0,0&nN-1:rss@0,0 . tN0:bsE@0,0 .')
    prop_duck(208.910)                                          # the lintel (bar 131, beat 3.3)
    
    # ---- 133-140. LEAD: the voice over the backbeat; the gate Warhound's guns from 139. Sanctuary, the longest
    # punch sequence: CELL (one bar) fists on the kit (S K S, K . . S, K S K'); AXIS: width (a raised answer
    # on the kick between, then wider).
    # ENDING: a centred guard; then infantry, standing Toughs, a rider stream, the heavy on the snare.
    c.section('Sanctuary', bar(133))
    P(133, '. s- s0 s+')
    ph(bar(134), 's- . . n+1^:bsE . . s++ .', .5)
    ph(bar(135), 's0 . s-- . . s+ . .', .5)
    P(137, '. n-2:walk n0 .')
    P(138, 't+1^:stE . t-1^:stE .')
    P(139, 'm+:rideBeat m+:rideBeat m-:rideBeat m-:rideBeat')
    P(140, '. cN0:bsE . .')

    # ---- 141-149. The gate Warhound: round 4's figure (two knights down the trench, its gunners on the ram bar,
    # round the foot, under the bar, a centred guard as it goes up, an arc over the lane beyond, a heavy).
    c.section('Under the Warhound', bar(141))
    from ...imperium_stage import BOSS_DUCK, BOSS_PILLAR, BOSS_RIDERS_Y

    P(141, 'n-1 n-2 n-2 .')
    for beat, kind, x in ((bar(143), 't', 1.35), (bar(143, 3), 'n', 1.9)):
        appears = c.time(beat - c.pop_lead) * 3.0 + 12.0
        c.foe(beat, 0, 0, kind, 'M', 'bs', dx=x, dy=BOSS_RIDERS_Y, dz=BOSS_DUCK * 3.0 + .5 - appears, perch=False)
    prop_pillar(BOSS_PILLAR, 'L')
    prop_duck(BOSS_DUCK, posts=False)
    P(145, '. . s0 .')
    P(146, 'n-1^:bsE t0^^:stE n+1^:bsE .')
    P(147, '. c+1:stE . .')
    P(148, '. tF0:bsE . n+1^:bsE')
    P(149, 'n-2^:bsE&n+2^:bsE . n0^^:bsE .')

    # ---- 150-159. LEAD: the gallop (the snare on every beat, the kicks between). The climax, all three verbs.
    # CELL (two bars): shots on the downbeat and a lean carrying a Near knight; then cover on the one and fists on
    # 3 and 4 (dodge, then strike). AXIS: height. ENDING: the keep's plate, the yoke, and on the final hit the last
    # wall and the heavy. No strike in the last bars.
    c.section('Gallop', bar(150))
    ph(bar(150), 'n-2:rfs n-1^:bsE . . |ER&nN-1:bsE . . .', .5)       # the gallop's kicks on the 'and'
    P(151, '|ER . s- s0')
    ph(bar(152), 'n+2^:bsE n+1^^:bsE . . t+1^:stE . . .', .5)
    P(153, '|EL . s+ s0')
    ph(bar(154), 'n-2^:bsE . . n-1^^:bsE . . . . t0^^:stE . . .', .25)
    P(156, '. . n+1^:bsE .')
    prop_pillar(249.653, 'L')                                   # the keep's plate
    P(157, 'n+1^:bsE&n+2^:bsE . |EL .')
    prop_duck(251.668)                                          # the yoke
    last = round(c.beat_at(252.95) * 2) / 2
    ph(last, 'n-2:bsE&n-1^:bsE&n+2:bsE')                        # the last wall on the final hit ...
    ph(last + .25, 'n+1^:bsE')
    ph(last + .5, 'c0')                                         # ... and the heavy
    return c
