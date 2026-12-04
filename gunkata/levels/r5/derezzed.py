"""Derezzed - Grid Pursuit, rounds 5 and 6: passages, one cell each, the body concentrated (docs/patterns.md, "Passages").

Selected by GUNKATA_DEREZZED_CHART=r5 (the hook at the top of gunkata.scenes.derezzed_chart); the level's default
chart is untouched. The world (gunkata/grid_*.py) is the default's: every set piece, arrival and timing it reads
from the chart is provided here under the same names (pods, stunts, arrivals, finale, cycle_passes, straightened,
life). Pop-ins APPEAR on the beat they are written on (c.pop_lead = 0): the music's accent is the arrival, the
shot follows.

The identity (kept): the light-cycle duel at speed, given a body. Its signature is the TURN: the body cuts one way
on the snare and the gun draws the light wall back across the lane on the arpeggio. New in this round: the WALL
(a centre pillar with an outer one, a wall of light with one gap) closes the two big body passages, each way:
in 32 with a duck between, in 45 with a duck after each (grown by one thing).

What the music is (tools/score_sheet.py, bars as it counts them: bar m starts on beat 4m - 2, 2.0 s a bar):
  1-5     the riff over a kick on every beat, the snare on 2 or 4            loud (-3.8 dB)
  6-16    the drums stop: the arpeggio alone, filtered, the bass's stabs; a slow riser (-9 to -7.4 dB)
  17-20   the drop: riff, kick, snare on 2 and 4; 20 the kick on 1 only
  21-24   four on the floor, the snare on 4
  25      no drums (the gunship)
  26-29   the backbeat; 29 stops after beat 2 (the first ship's duck)
  30-32   the loudest: a kick on every beat, eighth hats (the second ship)
  33-34   the kick on 1 only: the half-valley
  35-38   loud again, a fuller figure in 37-38 (the escape lane)
  39-40   kick on 1 and 3 (the lift)
  41-45   no drums: the relay break, the arpeggio filtered again
  46      the kick comes back on 3 (the carrier)
  47-51   the finale: the carrier's fire, its fins, its core
  52      the last hit

THE PLAN, round 6 (the second pass: ~/.gunkata/rework/pass2): the passages of round 5 kept, the gun fed.
  bars   time       lead                          verb    cell                               axis           ending
  1-5    1-11 s     the riff, kick every beat      dodge   `. |R . |L` (leans on 2 and 4)     width, then    the ribbon duck on 5's
                                                                                              rate (down on  downbeat; the gun's first
                                                                                              the kicks)     word: a Far one that never
                                                                                                             fires, one that fires first
  6      11-13 s    the drums leave                rest    (the patient one is still there)   -              -
  7-13   13-27 s    the arpeggio, the bass's stab  shoot   `1.75:n-1:bsE 3.25:nF-2:bsN` out   count, height, payoff: a Near Tough out
                    on 1.75: a slow riser                  of pods; one side a bar, the aim   kind           of a pod overhead, two
                                                           dwells and crosses at the bar line                patient ones high and far
  14-16  27-33 s    the riser's top                shoot   one side a bar: a disc, a pop-in   side           16 empty before the drop
                                                           that runs, one in the middle
  17-20  33-41 s    the drop: riff over the kit    shoot   FIVE over beats 1-2 (three, then   kind (Toughs   one on 20's kick, air
                                                           a pair on the tiers firing first)  walking out,
                                                           / the gun swung wide               standing high)
  21-24  41-49 s    four on the floor, snare on 4  turn    `|L&n+2^ n+1 n-1 .` (step 1/2) on  kind           truncation: the last turn
                                                           the snare; a Tough on the bass's                  is cut short by 25
                                                           2.5 between, clear of the lean
  25     49-51 s    no drums                       rest    (empty: the gunship)               -              -
  26-27  51-55 s    the backbeat                   shoot   kick, snare, the bass's 2.5:       -              hand-off to the ships
                                                           a Near one, a centred Tough, up
                                                           on the balcony
  28-32  55-65 s    the loudest: kick every beat   dodge   two bars: the crew on the wings,   a Near one in  the WALL each way, a duck
                    and the ships                          then `. |R ~ |L` under the ship    the lean       between, one on its open side
  33-34  65-69 s    the kick on 1 only             rest    a Near heavy out of a pod, one far -              -
                                                           down the lane that never fires
  35-37  69-75 s    the riff, kick and snare       strike  `|EL s0 s- s0` (lean, then three   none           the last guard on 37's
                                                           guards on the drums), mirrored                    snare, air
  38-40  75-81 s    the riff, then kick on 1, 3    shoot   a half-beat stream walking in      side           a wall of three on the lift,
                                                           from the edge to the centre                       a Near pair on its last beat
  41     81-83 s    the drums stop                 shoot   two on the trench's rim, one       -              hand-off
                                                           standing there already
  42-45  83-91 s    the arpeggio, no drums         dodge   `|R . |L .`: the body keeps the    one in the     the WALL each way, a duck
                                                           pulse                              lean, a bob,   after each (45)
                                                                                              a hold
  46-51  91-103 s   the carrier: kick back on 3    all     the opponent's script (the fins,   -              the fill cell of 38-39
                                                           the plate, the core) and the turn                 widened: a Near stream
                                                                                             walking in from the plate's lean into a
                                                                                             Tough each side as the core goes (202).
                                                                                             No strike at the end.

What the build allows: three shooters on one beat and five inside 1.5 s (chartkit._crowding), so the drop's stack
of five and the lift's are written over two beats.
"""
from ...chartkit import Chart, stock_sequences

BPM, OFFSET = 120, 0.170


def B(bar, beat=1.0):
    """The beat index of a bar as tools/score_sheet.py counts it (bar 1 starts on beat 2) and a 1-based beat."""
    return 4 * bar - 2 + (beat - 1)


def chart(duration):
    c = Chart(BPM, OFFSET, duration)
    c.pop_lead = 0                       # pop-ins appear on the beat they are written on (the helpers read it live)
    c.pods = []       # (seconds the enemy appears, x, y, z, hover, slant): a pod of light brings each (grid_arrivals)

    def pod(beat, col, row=0, dist='M', hover=0.0, slant=(-.4, .5), runner=False):
        """As the default chart's: the enemy written at `beat` comes down in a pod (a `runner` steps out of a pod
        that lands where its run starts, five metres out to its own side, 1.25 s before the beat)."""
        reach = {'N': 4.0, 'M': 12.0, 'F': 24.0}[dist]
        if runner:
            side = -1 if col < 0 else 1
            c.pods.append((c.time(beat) - 1.25, col * 3.0 + side * 5.0, 0.0, c.time(beat) * 3 + reach, hover, slant))
            return
        pop = c.time(beat - c.pop_lead)
        c.pods.append((pop, col * 3.0, row * 4.0, pop * 3 + reach, hover, slant))

    def crew(beat, ship):
        """One of a landed ship's crew on each wing, for each hand, appearing on `beat`."""
        from ...grid_chase import FLYOVERS, LIMBO_CENTER_AHEAD

        wing_z = FLYOVERS[ship][1] * 3 + LIMBO_CENTER_AHEAD - .3
        for side in (-1, 1):
            c.foe(beat, side, 0, 'n', 'M', 'bsE' if ship == 0 else 'bs', dx=side * .6, dy=2.32,
                  dz=wing_z - (c.time(beat - c.pop_lead) * 3 + 12), perch=False)

    def placed(start, tokens, nudges=(), step=1.0):
        """A phrase whose shot enemies stand off their grid points like a crowd: `nudges` are (dx, dz) metres for
        them in the order written (guards and riders are left as they are); None leaves one where it is."""
        queue, plain = list(nudges), c.foe

        def foe(beat, col=0, row=0, kind='n', dist='M', seq=None, **kw):
            if kind not in 'sbm' and queue:
                nudge = queue.pop(0)
                if nudge:
                    kw['dx'], kw['dz'] = kw.get('dx', 0.0) + nudge[0], kw.get('dz', 0.0) + nudge[1]
            return plain(beat, col, row, kind, dist, seq, **kw)

        c.foe = foe
        try:
            c.phrase(start, tokens, step)
        finally:
            del c.foe
        if queue:
            raise ValueError(f'{len(queue)} nudges left over at beat {start}')

    P = lambda bar, tokens, step=1.0, nudges=(): placed(B(bar), tokens, nudges, step)

    def Q(bar, spec, nudges=()):
        """Cues at beat positions in a bar, as the score sheet hears them: 'BEAT:TOKEN ...' (BEAT 1-based, in
        sixteenths, past 4 into the next bar; tokens joined by & share a moment). `nudges` as in `placed`."""
        slots = {}
        for item in spec.split():
            where, token = item.split(':', 1)
            k = round((float(where) - 1) / .25)
            slots[k] = slots[k] + '&' + token if k in slots else token
        placed(B(bar), ' '.join(slots.get(k, '.') for k in range(max(slots) + 1)), nudges, step=.25)

    # ================================================================ THE GAMES TUNNEL
    # ---- 1-5. LEAD: the riff over a kick on every beat; the snare falls on 2 or 4. VERB: dodge. CELL (one bar): a
    # lean on 2 and on 4, `. |R . |L`. AXIS: width, then rate (down on the kicks between the leans), then a shallow
    # bar with each lean. ENDING: the ribbon of light the skimmer lays across the lane (its duck, on 5's downbeat),
    # then the gun's first word as the drums drop out, far down past the tunnel's open end (round 5's first shot was
    # in bar 7): one that never fires (it waits through the empty bar 6) and one that fires first. The tunnel's walls
    # stand in columns 1 and its pillars and bars hid a target written inside the slalom: only the far centre is open.
    c.section('Launch slalom', 0)
    P(1, '. |ER . |EL')
    P(2, '_ |FR - |FL')
    P(3, '_ |R _ |L')                    # down on the kicks, the lean on the snares
    P(4, '_ |R&- . |L&-')
    P(5, '~ . nF0:bsN nF+1:bsE')         # beat 18: the ribbon (grid_craft builds it round this duck)

    # ================================================================ THE DISC ARENA
    # ---- 6. The drums leave: the bar is the patient target's (4) to take. 7-15. LEAD: the arpeggio alone, its
    # filter opening, and the bass's stab on the last sixteenth of beat 1 (1.75, bars 7-11). VERB: shoot. CELL (one
    # bar): one arrives ON the stab out of a pod of light and fires first (bsE), a second on the same side further in
    # (the aim dwells, then crosses at the bar line). AXIS: count and height (a third on a disc, then Far ones that
    # never fire: patient targets on the high platforms), then kind. Reviewer C: 12 breaks the ladder (it does not
    # complete the mirror) and 13 answers it. ENDING: a Near Tough out of a pod that stops overhead (13), then the
    # riser's top: one bar each side (14, 15), and 16 empty before the drop.
    c.section('Filter', B(6))
    Q(7, '1.75:n-1:bsE 3.25:nF-2:bsN')
    pod(B(7, 1.75), -1)
    Q(8, '1.75:n+1:bsE 3.25:nF+2:bsN')
    pod(B(8, 1.75), 1, slant=(.4, .5))
    Q(9, '1.75:n-1:brss 2.5:n-2^:bsE 3.25:nF-1^:bsN', nudges=(None, (0, 1.0), (-.4, 0)))
    pod(B(9, 1.75), -1)
    Q(10, '1.75:n+1:brss 2.5:n+2^:bsE 3.25:nF+1^:bsN', nudges=(None, (0, -1.0), (.4, 0)))
    pod(B(10, 1.75), 1, slant=(.4, .5))
    Q(11, '1:n-1:brss 1.75:n-2:bsE 2.5:n-2^:bs 3.25:t-1^:bs', nudges=(None, None, (0, 1.5), (0, -1.0)))
    pod(B(11), -1)
    pod(B(11, 1.75), -2)
    Q(12, '2:n+1:bsE 3:n+2:brss 4:n+2^:bsE', nudges=(None, None, (0, 1.0)))
    pod(B(12, 2), 1, slant=(.4, .5))
    pod(B(12, 3), 2, slant=(.4, .5))
    Q(13, '1:tN0:drop 3:nF-1^:bsN&nF+2^:bsN')
    pod(B(13), 0, dist='N', hover=4.4, slant=(0, 2.0))
    c.section('Build', B(14))
    Q(14, '1.75:n-1^:bsE 3:n-2:brss 4:n0:bs', nudges=((0, 1.0), None, (-.5, 0)))
    pod(B(14, 3), -2)
    Q(15, '1.75:n+1^:bsE 3:n+2:brss 3.5:n+1:bs', nudges=((0, -1.0), None, (.5, 0)))
    pod(B(15, 3), 2, slant=(.4, .5))

    # ================================================================ THE LIGHT-CYCLE ARENA
    # ---- 17-20. LEAD: the drop, the riff over the whole kit. VERB: shoot (the body rests through the loudest
    # arrival). CELL (two bars): a stack on the 1, then the gun swung across the lane on the kick and snare. AXIS:
    # kind (the second stack is Toughs walking out of the tiers' doors, the swing goes a row higher and stands there
    # already, firing first). ENDING: one on 20's kick, then the riff alone: air. The drop's stack is FIVE over the
    # first two beats (the build allows three on one beat): the Tough on the derez wall's lintel as its panels fall
    # with a Near pair in front of it, then a pair on the tiers on the snare that fire first. The riders that passed
    # with the light cycles on 3 and 4 made it six inside 1.5 s: the cycles pass alone.
    c.section('Arena riff', B(17))
    from ...grid_craft import DEREZ_LINTEL
    c.foe(B(17), 0, 1, 't', 'M', 'bs', dy=DEREZ_LINTEL - 4.0,
          dz=c.time(B(17)) * 3 + 7.0 - (c.time(B(17) - c.pop_lead) * 3 + 12))
    P(17, 'nN-1:bs&nN+1:bs n-2^:bsE&n+2^:bsE . .', nudges=((-.3, -1.0), (.3, -1.5), (0, 1.0), (0, -.5)))
    P(18, 'n-2^:bsE t-1:bs n+2^:stE t+1', nudges=((0, 1.0), (-.5, 0), (0, -1.0), (.5, 0)))
    P(19, 't-1:walk&t+1:walk . n+2^^:stE n-2^^:stE', nudges=(None, (0, -1.5), (0, 1.0), (0, -1.0)))
    P(20, 'nN0:bsE . . .', nudges=((.4, 0),))

    # ================================================================ THE END OF LINE CLUB
    # ---- 21-24. LEAD: four on the floor, the snare on 4, the bass on 2.5. VERB: the TURN, the level's signature.
    # CELL (one bar, on the half beat from beat 4): the lean on the snare with one appearing on its open side up on
    # the balcony, the next half a beat on, the last on the pillar's side a beat after the lean (the pillar has
    # passed). Mirrored each bar. Between the turns a Tough on the bass's 2.5, a beat and a half clear of the lean.
    # ENDING: the fourth is cut short by the gunship's bar.
    c.section('Kata', B(21))
    P(21, 'n-1:rss&n+1:rss . . .', nudges=((-.5, 0), (.5, 0)))
    # Who stands on the floor behind the club's bar (left) and its stair landing (right) appears there: a run in from
    # the side went through them.
    placed(B(21, 4), '|L&n+2^:bsE n+1:rss n-1:bs .', ((0, 1.0), (.5, 0), (-.5, 0)), step=.5)
    Q(22, '2.5:t-1:bsE', nudges=((-.3, -1.0),))
    placed(B(22, 4), '|R&n-2^ n-1:bsE n+1:bs nN+1', ((0, 1.0), (-.5, 0), (.3, 3.0), (.4, 0)), step=.5)
    Q(23, '2.5:t+1:bsE', nudges=((.3, 1.0),))
    placed(B(23, 4), '|L&n+2^:bsE n+1:rss n-1:bsE', ((0, 1.5), (.3, 3.0), (-.5, 3.0)), step=.5)
    Q(24, '2.5:tN-1:bs', nudges=((-.4, 0),))
    placed(B(24, 4), '|R&n-2^ n-1:bs n+1', ((0, 1.0), (-.5, 3.0), (.6, 0)), step=.5)

    # ---- 25. No drums: the gunship passes. Nothing after the turn's last on its downbeat.

    # ================================================================ THE CLUB GATE AND THE CITY
    # ---- 26-27. LEAD: the backbeat comes back, the bass on 2.5. VERB: shoot (round 5's guards here went into the
    # escape lane, where the strikes are now one passage). CELL: kick, snare, kick, a Near one either side round a
    # centred Tough, one up on the end of the club's balcony; then the right side on 27's snare and the bass's 2.5.
    # ENDING: hand-off to the ships. (A shot on 27's last beat was hidden by the first ship coming in low.)
    c.section('Stutter', B(26))
    Q(26, '1:nN+1:bsE 2:t0:bs 3:n-2^:bsE 4:nN-1:bsE', nudges=((-.7, 0), (0, 1.0), (0, -8.0), (.4, 0)))
    Q(27, '1:t-1:bs 2:n+2^:bsE 2.5:n0:bsE', nudges=((-.4, 0), (0, 1.0), (.3, -2.0)))

    # ---- 28-32. LEAD: the kick on every beat, the hats on the eighths: the loudest bars, and the interdictors
    # coming in low. VERB: dodge. CELL (two bars): the crew appear on the landed ship's wings (shoot), then under it:
    # a lean, the duck under the ship, a lean the other way; as the ship lifts, a lean with a Near one on its open
    # side. ENDING: the WALL (a centre pillar and an outer one) on 32's kicks, each way, a duck between, and one on
    # the open side after it. Nobody can be seen under the ships or inside the WALL's leans (the interdictors, the
    # centre pillar and the duck bars hid every one tried there).
    c.section('Viaduct', B(28, 3))
    crew(B(28, 3), 0)                    # on the wings of the first ship as it sets down
    P(29, '. |R ~ |L')                   # beat 116: the first ship's duck
    P(30, '_ |R&nN-1:bsE . .')           # and down again as it lifts behind
    crew(B(30, 3), 1)
    P(31, '. |L ~ |R')                   # beat 124: the second ship's duck
    P(32, '|C&|ER _ |C&|EL n+1:bsE')

    # ---- 33-34. LEAD: the kick on 1 only, the riff thinned. Rest: a Near heavy out of a pod that stops overhead,
    # then a patient one far down the escape lane.
    c.section('Half valley', B(33))
    P(33, 'cN0:drop . . .')
    pod(B(33), 0, dist='N', hover=4.4, slant=(0, 2.0))
    P(34, '. . nF0:bsN .')

    # ================================================================ THE ESCAPE LANE
    # ---- 35-37. LEAD: the riff with kick and snare. VERB: strike. CELL (one bar): an outer pillar on the kick, a
    # run of three guards on the drums after it, centred but for the middle one (lean, punch, punch, punch).
    # Mirrored. ENDING: the last guard on 37's snare, and air.
    c.section('Escape lane', B(35))
    P(35, '|EL s0 s- s0')                # (anyone between the guards stood behind the lane's frames)
    P(36, '|ER s0 s+ s0')
    P(37, '|EL s0 s0 s+')

    # ---- 38-40. LEAD: the riff, then the kick on 1 and 3. VERB: shoot. CELL: a half-beat stream walking in from
    # the edge to the centre on 38's 3, then the mirror on 39's 2. ENDING: a wall of three on the lift as it stops
    # (on 40's snare), then a Near pair on its last beat: five in a beat and a half, shooting only.
    placed(B(38, 3), 'n+2^:bsE n+1:bs n0:bsE t-2^', ((0, 1.0), (.6, 0), (-.6, 0), (0, -.5)), step=.5)
    placed(B(39, 2), 'n-2^:bsE n-1 n0:bs t+2^', ((0, -3.0), (-.6, -3.0), (-.5, -3.0), (0, -4.0)), step=.5)
    P(40, '. n-1^:bsE&t0^&n+1^:bsE . nN-1:bsE&nN+1:bsE')     # beat 159: they appear on the lift deck (arrivals['lift'])

    # ================================================================ THE DATA TRENCH
    # ---- 41. The drums stop: two up on the trench's rim, the gun's last word. 42-45. LEAD: the arpeggio, no drums.
    # VERB: dodge: the body keeps the pulse the drums dropped. CELL (one bar): `|R . |L .`, a Near one inside the
    # first lean, one up on the rim inside the next bar's. AXIS: a shallow bar (bob and weave), then a hold (three
    # pillars on one side, each further in, one up on the rim on the open side). ENDING: the WALL, each way, a duck
    # after each. (A bar or a duck on the beat after a carried one hid it: they are kept a beat clear.)
    c.section('Relay break', B(41))
    P(41, '. t+2^:stE n-2^:bsE .', nudges=((0, 3.5), (0, 2.0)))     # (on the pillar's side they stand behind 42's |R)
    P(42, '|R&nN-1:bsE . |L -')
    P(43, '|R&- - |L&n+2^:bsE .')
    P(44, '|EL&n+2^:bsE |FL |L _', nudges=((0, -3.0),))
    P(45, '|C&|ER _ |C&|EL _')

    # ================================================================ THE PORTAL BRIDGE: THE CARRIER
    # ---- 46-51. The carrier is the opponent, and each thing it does has its answer (grid_arrivals):
    #   184 it arrives on the kick's return: both hands (the level's one).   185 its guns range in either side.
    #   186-187 its cycles and riders.     187-188 two escort pods land on the pylons: a shot each, firing first.
    #   190 it fires again: one up on a pylon.
    #   191-195 the fins come down: the TURN with fists (lean past the fin with a Near one inside the lean, punch on
    #   its open side), twice.
    #   196 it drops a Tough on the lane.   198 one on the Recognizer's platform, one on its roof.
    #   200 lean round the falling deck plate; then the level's fill cell (38-39) widened, walking in on the half
    #   beats from the lean into a Tough each side as the core goes (202): no strike at the end. They stand Near,
    #   in front of the Recognizer, which breaks up a quarter second after 202 (on its platform they were left
    #   floating), and the white closes on 205: nothing is written after 202.
    c.section('Carrier', B(46, 3))
    Q(46, '3:s-&s+')
    Q(47, '1:m+:rideBeat 2:m-:rideBeat&n-2^:bsE 3:n+2^:bsE')
    pod(B(47, 2), -2, 1, slant=(-.9, 1.2))
    pod(B(47, 3), 2, 1, slant=(-1.1, 1.2))
    Q(48, '1:n-2^:bsE 2:|R&nN-1:bsE 3:s+ 4:n+1:bsE')
    Q(49, '1:|L&nN+1:bsE 2:s- 3:tN0:drop')
    pod(B(49, 3), 0, dist='N', hover=4.4, slant=(-.5, 2.0))
    Q(50, '1:n+1^&n0^^ 3:|L&nN+1:bsE 4:nN+1:bsE 4.5:nN0:bsE', nudges=((0, 2.2), (0, 7.0), (.8, 0), (-.5, 1.0)))
    Q(51, '1:tN-1:bs&tN+1:bs', nudges=((-.5, 0), (.5, 0)))
    return _finish(c)


def _finish(c):
    """The set pieces, arrivals and the world's timings, as the default chart gives them (gunkata/scenes.py)."""
    at = c.time
    c.stunts = {
        'drones': ((at(8), 1), (at(170), -1)),
        'ribbon': at(18),
        'sentinels': ((at(30), 1), (at(150), -1)),
        'barges': ((at(56), -1), (at(174), 1)),
        'derez': at(66),
        'gunships': ((at(98), 1), (at(164), -1)),
    }
    c.arrivals = {
        'pods': c.pods,
        'lift': at(159),
        'bolts': ((at(185), -1, 10), (at(185.5), 1, 11), (at(190), 1, 9), (at(190.5), -1, 10),
                  (at(197), -1, 9), (at(197.5), 1, 10)),
        'core': at(202),
    }
    from ...grid_portal import finale_times
    c.finale = finale_times(at)
    c.cycle_passes = [(at(68), -7.0, False), (at(69), 7.0, False), (at(102), 7.0, True), (at(119), -7.0, True),
                      (at(121), 7.0, True), (at(140), -7.0, False), (at(141), 7.0, False), (at(186), 10.0, True),
                      (at(187), -10.0, True)]
    from ...grid_setpieces import straighten
    from ...sequences import used

    data = c.beat_data()
    c.straightened = straighten(data, used(stock_sequences(), {t['enemySequence'] for row in data for t in row['targets']}),
                                c.cycle_passes)
    c.life = {
        'causeways': ((24.0, 1, False), (47.5, -1, True), (76.0, 1, False), (90.5, -1, True)),
        'flights': ((14.0, 1, 13, 22), (37.0, -1, 14, 24), (60.5, 1, 15, 24), (84.0, -1, 13, 22), (97.0, 1, 16, 26)),
        'searchlights': ((36.0, 1), (41.0, 1), (44.5, -1), (48.5, -1)),
    }
    return c
