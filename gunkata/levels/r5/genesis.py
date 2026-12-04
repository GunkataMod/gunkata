"""Hotel After Hours, round 5 and its second pass (take 6): passages that follow what leads in the music, the body
in a few places, fists on the drum fills and on the funk, the gun given whole passages of its own.

Built only with GUNKATA_GENESIS_CHART=r5 (gunkata/scenes.py, `genesis_chart`); the level's default chart is
`genesis_chart_r4` in gunkata/hotel_chart.py. The world, its set pieces and every staging hook it reads from the chart
(lifts, skylights, guest-room doors, side doors, service doors, the wreck crew, the stunts' times, the trolley's and the
chandelier's rising pillars, the blast's duck and the clap guard after it) are kept; what the player does is rewritten.
Pop-ins APPEAR on the beat they are written on (`c.pop_lead = 0`): the accent is the arrival, the shot follows.

Bars are the score sheet's (tools/score_sheet.py): bar 1 is beat 3, the drop is bar 19 (beat 75, 38.69 s), 2.05 s a bar.

The identity, second pass: the brawler's level, the punchiest of the nine, and the one whose gun plays the funk bass.
Its own figures: FISTS ON THE DRUM FILL (70, 74, 78, 86: the fill's own hits, the cell growing in count and in what
leads into it), FUNK OFF-BEAT SHOTS on the bass's notes (1.75 in the odd bars, 2.75 and 4.5 in the even ones), and the
corridor's lean carrying somebody up close (36-40, 83-84). It ends on both hands ("Fists"). It does not use: dotted
centred duel cells (fates), the Near slalom with the gun thrown across as a passage (matrix), centre plus outer
pillar (derezzed), half-beat held leans (saga), swing cues (rapture), a long same-side hold (pirates).
Entries, by what they mean: `stE` stands on the galleries and fires first; `bsE` pops in and fires at once (lifts,
skylights, the bursts); `brss` steps out toward the lane (a guest-room door, a steel door, the stream out
from under the chandelier, the garage's claps); `bsN` is the patient
target of the quiet service corridor; runners carry the groove; Far runners come down the lobby's carpet, the
ballroom and the long service corridor. The body works in four passages (the stomp 27-41, the slalom 51-57, the
fills 70-86, the garage 103-113) and rests from 87 to 102 (the impact and the service corridors).

PLAN (bars, time, LEAD, verb, CELL, AXIS, ENDING). Body passages are marked BODY; the rest is the gun's.

  bars     time     lead                         verb          cell                                axis              ending
  2-14     4-30s    brass fanfare, chord on b3   shoot         `n-2^:stE` on the chord, answer     count, range      hand-off
                                                               across; Far down the carpet
  15-18    30-38s   brass climbing to the drop   BODY dodge    a sway every 2 beats, a raised one  what it carries   bend, bar 18 empty
                                                               on the side the body goes
  19-22    39-47s   the drop: horns on K.S.K.S   strike/shoot  `s-&s+ s0 s0 .` / a stack on the    count (3, 5)      hand-off
                                                               bass's 2.75
  23-26    47-55s   funk bass (1.75 / 2.75 4.5)  shoot         kick, the bass note raised, Tough   kind              hand-off
  27-34    55-71s   chorus backbeat              BODY          `.. . |R` / `|L s0 s0 s0`           verb (fists give  wall on the break; `- . - .`
                                                                                                   way to shots)
  35-42    72-88s   corridor backbeat (S 2, 4)   BODY dodge    `. |L&nN+1 nN-1 |R` + a door        mirror, exit      `|R |R |L&-`, heavy
  43-50    88-104s  loudest groove, K and S      shoot         pair+T / Near rush, funk pickups    kind (n, t)       fists K S K
  51-57    104-119s doubled snare, 53/55/57      BODY dodge    2 on the galleries / slalom + SS    count, carried    the gate
  58-66    119-137s horn stabs                   strike/shoot  fists on S K S / bursts             kind              chandelier alone
  67-90    137-186s snare fill every 4th bar     strike/shoot  shot bar, FISTS ON THE FILL, two    count, lead-in,   a sweep on the four kicks
                                                               gun bars on the funk                verb (82: dodges) into the impact
  91-102   186-211s impact, then the corridor    shoot         the crew; stabs; patient targets    count             VALLEY, the body rests 16 bars
  103-104  211-215s the last brass stabs         strike        `s0 s- s+`, the blast's duck        none              clap guard
  105-108  215-223s the clap, half a beat late   strike/shoot  fists on the claps / claps as       count             a burst
                                                               arrivals
  109-113  223-235s drop-out, glitch, stutter    BODY strike   `_ _`, lean, lean+fist, heavy,      none              both hands
                                                               fists on the stutter's kicks
"""


def chart(duration):
    from ...scenes import _HotelChart, GENESIS_DRIFT, GENESIS_DROP, GENESIS_CHANDELIER, GENESIS_BLAST
    from ...hotel_stunts import bike_stop, guest_doors, wreck_crew

    c = _HotelChart(117, 0.230, duration, drift=GENESIS_DRIFT, side_entry=False)
    c.pop_lead = 0                       # pop-ins appear on their beat; the helpers below read it live

    def m(beat):
        return GENESIS_DROP + beat

    def B(bar, beat=1.0):
        """The beat index of a score-sheet bar (bar 1 = beat 3) and a 1-based beat in it."""
        return 4 * bar - 1 + (beat - 1)

    def P(bar, tokens, beat=1.0, step=1.0, mirror=False):
        c.phrase(B(bar, beat), tokens, step=step, mirror=mirror)

    def at(bar, beat, tokens):
        """One moment: tokens joined by `&` on a 1-based beat of a bar."""
        c.phrase(B(bar, beat), tokens)

    def staged(beat, tokens, **options):
        """A phrase whose enemies stand exactly where the world stages them (no crowd offset)."""
        c.keep_grid = True
        try:
            c.phrase(beat, tokens, **options)
        finally:
            c.keep_grid = False

    def fists(bar, hits):
        """Guards on given beats of a bar: [(beat, dx)]."""
        for beat, dx in hits:
            c.shield(B(bar, beat), dx=dx)

    c.lifts, c.skylights, c.doors = [], [], []

    def lift(beat, side, kind='n', seq='bsE'):
        """Someone steps out of a lift in the side wall, appearing on the beat (and firing at once)."""
        c.keep_grid = True
        c.foe(beat, 2 * side, 0, kind, 'M', seq)
        c.keep_grid = False
        seconds = c.time(beat - c.pop_lead)
        c.lifts.append((seconds, side, seconds * 3 + 12))

    rooms = guest_doors(c.time, GENESIS_DROP)

    def door(beat, side, ahead=10.0, seq='brss'):
        """Somebody steps out of a guest-room door as it is flung open, on the beat: `brss` steps two metres
        toward the lane and fires."""
        seconds = c.time(beat - c.pop_lead)
        z = min(rooms, key=lambda room: abs(room - c.time(beat) * 3 - ahead))
        yaw = (90 if side < 0 else 270) if seq == 'brss' else None
        c.foe(beat, side, 0, 'n', 'M', seq, dx=side * 1.35, dz=z - (seconds * 3 + 12), yaw=yaw)
        c.doors.append((seconds, side, z))

    def skylight(beat, tokens='n-1:drop&n+1:drop'):
        """A roof light bursts and they drop through it."""
        staged(beat, tokens)
        seconds = c.time(beat - c.pop_lead) - .28
        c.skylights.append((seconds, c.time(beat - c.pop_lead) * 3 + 12))

    c.service_doors = []

    def service_door(beat, side, kind='t', ahead=4.5, seq='bs'):
        """Somebody comes out of a steel door in the service corridor wall, `ahead` metres off on the beat."""
        seconds = c.time(beat - c.pop_lead)
        z = c.time(beat) * 3 + ahead
        yaw = (90 if side < 0 else 270) if seq == 'brss' else None
        c.foe(beat, side, 0, kind, 'M', seq, dx=side * 1.25, dz=z - (seconds * 3 + 12), yaw=yaw)
        c.service_doors.append((seconds, side, z))

    c.side_doors = []

    def side_door(beat, side, kind='n'):
        """Somebody runs out of a doorway in the side wall to column `side` (±1), arriving on the beat."""
        c.keep_grid = True
        c.foe(beat, side, 0, kind, 'M', None, yaw=90 if side < 0 else 270)
        c.keep_grid = False
        c.side_doors.append((c.time(beat) - 1.25, side, c.time(beat) * 3 + 12))

    # ============================================================== THE LOBBY (bars 1-18): brass alone, no drums
    # ---- 2-14. LEAD: the brass fanfare, a four-bar phrase whose chord lands on beat 3 (bars 2, 6, 10) and is
    # answered on the next bar's beat 3. VERB: shoot. CELL (two bars): somebody standing on a balcony on the chord
    # (`stE`: there before you, firing first), the other side on the answer; in the bars between, a runner far down
    # the carpet on the bass's note. AXIS: count (one, a pair, the floor's Tough, a pair wide) and range (Far
    # between). Pass 2: no empty bar after the first chord, so the level starts once (reviewer M).
    c.section('Lobby', 0)
    at(2, 3, 'n-2^:stE')
    at(3, 3, 'n+2^:stE')
    bike_stops = c.time(14 - c.pop_lead)                   # the bike skids into the window bay; its rider stays
    _, x, z = bike_stop(c.time, GENESIS_DROP, bike_stops)
    c.foe(14, 1, 0, 'n', 'M', 'bsE', dx=x - 3, dz=z - (bike_stops * 3 + 12))
    at(4, 3.5, 'nF0')                                      # down the carpet, on the bass
    at(5, 2.75, 'n0')
    at(6, 3, 'n-1^:stE&n-2^:stE')
    at(7, 3, 'n+1^:stE&n+2^:stE')
    lift(28, 1)                                            # bar 7 beat 2
    at(8, 3, 'n-2^:bsE&n+1^:bsE')                          # bar 11's figure stated plain (reviewer M)
    at(9, 4.5, 'nF0')                                      # the snare's one hit of the intro
    at(10, 3, 't0')                                        # the lone kick of the intro
    at(11, 3, 'n-2^:stE&n+2^:stE')
    at(11, 4.5, 'nF-1')
    # ---- 12-14. LEAD: the voice over the busy bass. VERB: shoot. CELL: one moment a bar, at the phrase's head.
    # AXIS: kind (a walker, a pair that fires at once, a pair on the balconies). ENDING: hand-off to the sway.
    at(12, 1, 't0:walk')
    at(13, 1, 'n-1:bsE&n+1:bsE')
    P(14, 'n-2^:stE . . n+2^:stE')
    # ---- 15-18. LEAD: the brass climbing to the drop. VERB: dodge. CELL: a sway every two beats, side to side; the
    # trolley's pillar is the first. AXIS: what the sway carries: pass 2 puts a balcony figure on the side the body
    # goes, popping in as it leans ("sway, shoot"). (A Near one carried by a sway was hidden by the trolley and by
    # the duck.) ENDING: a lean with a duck, then bar 18 empty: the drop-out before the drop.
    c.rising(60, 'Sidestep', x=-.375)                      # bar 15 beat 2: the trolley (body right)
    P(15, '. . . |FR')
    P(16, '. |FL&n+2^:bsE . |FR&n-2^:bsE')
    P(17, '. |L . |R&_')

    # ============================================================== THE BALLROOM (bars 19-34): the funk kit
    # ---- 19-22. LEAD: the drop, the horn line over K . S . K . S. VERB: strike, then shoot. CELL (two bars): fists
    # on K S K as the limousine comes through the wall, then the room answers on the bass's 2.75. AXIS: count (the
    # first answer three, the second five, arpeggiated on 2.75 and 3). ENDING: hand-off to the groove. The level's
    # first of its two both-hands moments is here.
    c.section('Ballroom verse', B(19))
    P(19, 's-&s+ s0 s0 .')
    at(20, 2.75, 'n-2^:bsE&n-1&n+1')
    side_door(B(20, 4), -1)
    P(21, 's0 s- s+ .')
    at(22, 2.75, 'n-2^:stE&n-1&n+2^:stE')
    at(22, 3, 't0')
    # ---- 23-26. LEAD: the funk bass (its pickup on 1.75 in the odd bars, 2.75 and 4.5 in the even). VERB: shoot.
    # CELL (one bar): somebody on the kick, a raised one on the bass note, a Tough on its last note. AXIS: kind (lifts,
    # then Toughs, then Far). The aim dwells: the kick's man and the bass note's stand in one column. ENDING: hand-off.
    c.section('Ballroom groove', B(23))
    lift(B(23, 1), 1)
    at(23, 1.75, 'n-1^:stE')
    lift(B(23, 3), -1, 't')
    at(24, 1, 'n+1')
    at(24, 2.75, 'n+1^:stE')
    at(24, 4.5, 't0')
    at(25, 1, 'n-1')
    at(25, 1.75, 'n-2^:bsE')
    at(25, 3, 'nF-1&n+1')
    at(26, 1, 'nF+1')
    at(26, 2.75, 'n+2^:stE')
    at(26, 4.5, 't-1&t+1')

    # ---- 27-34. LEAD: the chorus's backbeat. BODY PASSAGE 1, the stomp. CELL (two bars): shots, a lean on the
    # snare of 4, then fists on K S K (S). AXIS (pass 2, reviewer M): the shots eat the fists: three, then two with a
    # gap (syncopation by subtraction), then one between two shots. ENDING: payoff, three on the gallery on the
    # break's one kick, then the drumless bar empty but for the knees.
    c.section('Ballroom chorus', B(27))
    P(27, 'n-1 n-2 . |FR')
    P(28, '|L s0 s0 s0')
    side_door(B(29, 1), 1)
    at(29, 1.75, 'n+2')
    P(29, '. . . |R')
    P(30, '|L s0 . s+')
    P(31, 'n-1^:stE&n+1^:stE . . |R&-')
    P(32, '|L nN-1 s++ n+1^:bsE')
    for col in (-1, 0, 1):                                 # the three the ropes drop to, on the gallery over the
        c.keep_grid = True                                 # doors: they appear on the break's kick, standing where
        c.foe(B(33), col, 1, 'n', 'M', 'bs', dz=-1.54)    # the doors' wall leaves them in view
        c.keep_grid = False
    P(34, '- . - .')                                       # the drumless bar: the knees keep the pulse

    # ============================================================== CLOSE QUARTERS (bars 35-42): the guest corridor
    # Walls 4.7 m out, ceiling 4.4 m: everyone on the floor in columns 0 and 1.
    # ---- 35-42. LEAD: the backbeat (snare on 2 and 4). BODY PASSAGE 2, sway and shoot. CELL (one bar): lean on the
    # snare carrying somebody up close on the open side, the shot across the body on the kick, lean back on the
    # next snare; a guest-room door flung open on the kick (37's man steps out toward the lane; the others stand in
    # the doorway, where a step would put them into the next bar's pillar). AXIS: side
    # (mirrored each bar), then the exit (reviewer C: 39 takes its cross shot on the off-beat and holds, 40 leaves
    # the lean-back out). ENDING: a held lean into a lean with a duck as the breach wall goes, the heavy a beat clear.
    c.section('Close quarters', B(35))
    P(35, 'n-1 . tN-1 .')
    cell, mirror = '. |L&nN+1 nN-1 |R', '. |R&nN-1 nN+1 |L'
    for bar, row in ((36, cell), (37, mirror), (38, cell)):
        P(bar, row)
    P(39, '. |R&nN-1 . .')
    at(39, 3.5, 'nN+1')
    P(40, '. |L&nN+1 nN-1 .')
    for bar, side, seq in ((36, 1, 'bsE'), (37, -1, 'brss'), (38, 1, 'bsE'), (39, -1, 'bsE')):
        door(B(bar), side, seq=seq)
    P(41, '. |FR |R |L&-')
    P(42, '. cN0 . n+1')

    # ============================================================== FISTS (bars 43-50): the loudest groove, still
    # in the corridor. LEAD: the kick and snare at full weight, the bass's pickups. VERB: shoot (the gun's second
    # stretch: no dodge for eight bars). CELL (two bars): a pair and a Tough on the kicks with a pop-in on the bass's
    # last note, then a rush up close on every beat. AXIS: kind (Normals, then Toughs). ENDING: fists on K S K, beat
    # 4 left clear before the skylight (reviewer C).
    c.section('Fists', B(43))
    at(43, 1, 'n-1&n+1')
    at(43, 3, 't0')
    at(43, 4.25, 'n0:bsE')
    P(44, 'nN-1 nN+1 nN-1 nN+1')
    at(44, 4.5, 'n0:bsE')
    at(45, 1, 't0')
    at(45, 2.75, 'n-1&n+1')
    at(45, 3.25, 'n0:bsE')
    P(46, 'tN+1 tN-1 tN+1 .')
    at(46, 4.5, 'n0')
    at(47, 1, 't-1')                                       # the side blast's Tough
    at(47, 3, 'nF0')
    at(47, 3.5, 'n+1:bsE')
    P(48, 'n-1&n+1 . cN0 .')
    at(49, 2, 'n+1')
    at(49, 2.75, 'n-1')
    at(49, 3.5, 'n0:bsE')
    P(50, 's- s0 s+ .')

    # ============================================================== THE BAR (bars 51-66)
    # ---- 51-57. LEAD: the doubled snare at the end of every other bar (53, 55, 57). BODY PASSAGE 3, the slalom.
    # CELL (two bars): two standing on the galleries on the snares; then a lean on the snare and the doubled snare
    # taken with a lean and a duck. AXIS: count of dodges (three, four, four) and what the slalom carries (a balcony
    # figure on the side the body goes, from 55). ENDING (reviewer M): the gate, a squeeze as the full stop.
    c.section('Bar', B(51))
    skylight(B(51), 'n-1:drop&n0:bsE&n+1:drop')
    P(52, 'n-1^:stE n+1^:stE . .')
    P(53, '. |R |L .')
    at(53, 3.75, '|R&-')
    P(54, 'n+1^:stE n-1^:stE . .')
    P(55, '|L |R |L .')
    at(55, 3.75, '|C&-')
    lift(B(56), -1, 'c', seq='bs')
    at(56, 1, 'n+1^:bsE')
    P(57, '|R |L |R .')
    at(57, 3.75, '|G&n0^:bsE')
    # ---- 58-66. LEAD: the horns' stabs over the backbeat. VERB: strike, then shoot. CELL (two bars): three fists on
    # S K S, then arrivals on the kicks and a burst. AXIS: kind (fists, drops, a burst, pairs). ENDING: the horn line
    # builds to the chandelier, the gun alone, the chandelier's pillar the only move.
    c.section('Bar stabs', B(58))
    P(58, '. s0 s- s+')
    skylight(B(59))
    staged(B(59, 3), 't0:drop')
    P(60, 's0 s- s0 .')
    P(61, 'n-2^:bsE n+2^:bsE n-2^:bsE', step=.25)
    at(61, 3, 'n+2^:bsE')
    P(62, 'n-1&n+1 . t0 .')
    at(62, 1.75, 'n-2^:stE')
    P(63, 'n+1 . n0 .')
    at(63, 1.75, 'n+1^:stE')
    at(63, 4.25, 'nF-1')
    at(64, 2, 'n+1^:stE')
    at(64, 3, 'n-1')
    at(64, 4.5, 'n-1:bsE')
    at(65, 1, 'n-1&n+1')
    at(65, 2.75, 'n-2^:stE')
    c.rising(m(GENESIS_CHANDELIER), 'Sidestep')             # comes up inside the fallen chandelier

    # ============================================================== THE GALLERY (bars 67-90)
    # ---- 67-68. Out from under the chandelier: a stream across the room and back: four step out toward you, four
    # pop in on the gallery and fire at once.
    c.section('Gallery', B(67))
    P(67, 'n-2:brss n-1:brss n0:brss n+1:brss . . . . n+2^:bsE n+1^:bsE n0^:bsE n-1^:bsE n-2 . t+1:walk .', step=.5)
    # ---- 69-90. LEAD: the snare fill in the second bar of every four (70, 74, 78, 82, 86: S on 2, 2.75, 3.25, 4).
    # CELL (four bars): a groove bar shot, FISTS ON THE FILL's hits, two loud bars for the gun on the funk bass.
    # AXIS: count and what leads in: three centred on the fill (70); a lean on the kick, then the fill's other three
    # (74); the kick and the fill, four (78); the fill as dodges, a gate on its last snare, and the corridor's
    # sway-and-shoot back for two bars under the helicopter (82-85); the kick, the fill and the next kick, five
    # (86-87). ENDING (pass 2): no fists on the four kicks into the impact: a sweep across the gallery, and the
    # body rests from here to the service corridor's last stabs.
    skylight(B(69))
    at(69, 3, 'n-1:rbs&n0:rbs&n+1:rbs')
    fists(70, ((2, 0), (2.75, 0), (4, .5)))
    at(71, 1, 'n-1&n+1')
    at(71, 2.75, 'n-2^:stE')
    at(71, 4.5, 'n0:bsE')
    at(72, 1, 't0')
    at(72, 2.75, 'n+2^:stE')
    at(72, 4, 'nF+1')
    at(73, 1, 'n0')
    at(73, 3.5, 'n-1:bsE')
    at(74, 1, '|R&n-1^:bsE')
    fists(74, ((2, 0), (3.25, -.5), (4, .5)))
    at(75, 1, 'nF0')
    at(75, 2.5, 'n-2^:stE')
    at(75, 2.75, 'n-1^:stE')
    at(76, 1, 'n0')
    at(76, 2.25, 'n+2^:bsE')
    at(76, 2.75, 'n+1^:bsE')
    P(77, 'cN0 . . .')                                     # the tank's heavy
    fists(78, ((1, 0), (2, -.5), (2.75, .5), (4, 0)))
    skylight(B(79))
    at(79, 2.75, 'n+2^:stE')
    at(79, 4.5, 'n-1:bsE')
    at(80, 1, 't-1')
    at(80, 2.5, 'n-2^:bsE')
    at(80, 3, 't+1')
    at(81, 1, 'n-1&n+1')
    at(81, 3, 'n+2^:stE')
    at(82, 2, '|L')
    at(82, 2.75, '|R')
    at(82, 4, '|G')
    P(83, '. |L&nN+1 nN-1 |R')                             # the helicopter is the opponent from 82: the
                                                           # corridor's sway and shoot comes back under its fire
    P(84, '. |R&nN-1 nN+1 |L')
    P(85, 'n+2^:stE . |L&n+1^:bsE .')                               # its burst walks the glass: the lean is away from it
    fists(86, ((1, 0), (2, -.8), (3.25, .8), (4, 0)))
    at(87, 2.5, 'n0')
    at(87, 3.5, 'n0')
    skylight(B(87, 4), 't-1:drop&t+1:drop')                 # down the helicopter's ropes
    at(88, 2.75, 'nF-1')
    P(89, 'cN0 . . .')
    P(90, 'n-1 n0 n+1 nN0')

    # ============================================================== THE SERVICE CORRIDORS (bars 91-104)
    # ---- 91-94. The impact, then the valley: the drums are gone; the wreck's crew, nothing to dodge.
    c.section('Service corridors', B(91))
    at(91, 1, 'n-1&n+1')
    c.wreck = []
    crew = wreck_crew(c.time(m(288)))
    for beat, spot, kind in ((290, 'hatch', 'n'), (291, 'roof', 't'), (292, 'nose', 'n')):
        x, z = crew[spot]
        appears = c.time(m(beat) - c.pop_lead)
        col = round(x / 3)
        c.foe(m(beat), col, 0, kind, 'M', 'bs', dx=x - col * 3, dz=z - (appears * 3 + 12))
        c.wreck.append((appears, x, z))
    at(94, 4, 'n+1')
    # ---- 95-102. LEAD: the brass's four stabs on the beat (95, 99), a kick on 4.5 the bar after, the voice's swell
    # on beat 2 between. VERB: shoot: the body rests. CELL (four bars): the four stabs, a Tough out of a steel door
    # on the kick, then on each swell a patient one that never fires (`bsN`) and a long shot down the corridor.
    # AXIS: count on the stabs (a sweep, then pairs with the centre between). ENDING: hand-off to the last stabs.
    P(95, 'n-1 nN0 n+1 .')
    service_door(B(96, 4.5), 1, seq='brss')
    at(97, 2, 'n-1:bsN')
    at(97, 4, 'nF0')
    at(98, 2, 'n+1:bsN')
    at(98, 4, 'n+1')
    P(99, 'n-1&n+1 nN0 n-1&n+1 nN0')
    at(100, 2, 'n-1:bsN')
    service_door(B(100, 4.5), -1, seq='bsE')
    at(101, 2, 'n+1:bsN')
    at(101, 3.5, 'n+1')
    P(102, '. n-1 . n+1')
    # ---- 103-104. The last stabs: fists, then the blast's duck and the clap guard after it.
    P(103, 's0 s- s+ .')
    c.duck(m(GENESIS_BLAST))                                # bar 104 beat 3
    c.shield(m(GENESIS_BLAST + 1.5), dx=.5)                 # the clap that starts the garage's pattern

    # ============================================================== THE GARAGE (bars 105-113)
    # ---- 105-108. LEAD: the clap, half a beat late. CELL (two bars): fists on the claps, then the claps as
    # arrivals stepping out at you. AXIS: count (the kick of 107 joins). ENDING: a burst on the claps, three at once.
    c.section('Garage', B(105))
    fists(105, ((2.5, 0), (4.5, -.5)))
    at(106, 2.5, 'n-1:brss')
    at(106, 3.5, 'n+1:brss')
    at(106, 4.5, 'n0:bsE')
    fists(107, ((1.5, 0), (2.5, .5), (4.5, -.5)))
    at(108, 1.5, 'nN-1:bsE&nN0:bsE&nN+1:bsE')
    at(108, 2.5, 'tN-1')
    at(108, 3.5, 'nN+1:bsE')
    # ---- 109-113. LEAD: the drop-out, the glitched kicks, then the stutter. The last brawl: the knees on the
    # drop-out, a lean each way on the kicks (the second a lean and a punch), the heavy where the tempo breaks, then
    # fists on the stutter's kicks (111 4.25; 112 1.25 2.25 3.25 4; 113 1) and both hands on the last kick: "Fists".
    P(109, '. . _ .')                                      # the drums stop: the knees keep the time (as in 34)
    P(110, '_')
    c.phrase(440.5, '|L')
    c.phrase(442.5, '|R&s--')
    c.phrase(444.5, 'cN0')
    for beat, side in ((446.25, 0), (447.25, -.5), (448.25, 0), (449.25, .5), (450.0, 0), (451.0, -.5)):
        c.shield(beat, dx=side)
    c.phrase(452.0, 's-&s+')

    # Scenery events (seconds), each in a rest or on an accent. gunkata/hotel_stunts.py builds them.
    c.stunts = {
        'bike': bike_stops,
        'mezzanine': c.time(38),
        'trolley': c.time(60),
        'tank': c.time(m(232)),
        'alarm': (c.time(m(296)), c.time(m(342))),
        'heli_pass': ((c.time(44), -1), (c.time(m(140)), 1)),
        'traffic': ((c.time(m(348)), 1, True), (c.time(m(351)), -1, False), (c.time(m(354)), 1, True),
                    (c.time(m(357)), -1, False), (226.0, 1, True), (229.5, -1, False)),
        'van': c.time(m(32)),
        'ropes': c.time(m(55)),
        'doors': c.time(m(60)),
        'breach': c.time(m(89)),
        'side_blast': (c.time(m(111)), c.time(m(112))),
        'shelf': c.time(m(183)),
        'heli_crash': c.time(m(288)),
        'cart': 200.4,
        'car': 225.05,
    }
    return c
