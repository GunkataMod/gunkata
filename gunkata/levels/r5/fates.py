"""Round 5 of `fates` (GUNKATA_FATES_CHART=r5), second pass ("take 6"): the duel, the choir and the ostinato.

The identity: a saber duel in three places. THE DUEL is the level's signature and nobody else's: each duel is a strike
cell on a DOTTED rhythm read off the drum stem (the kick's 1.5 and 2.5 in the first drop, the build's 3+3+2 over its
snare stream, the roll's dotted sixteenths, the kick's 0.75 in the lava drop), mostly centred guards (`s0`) with the
hands taking the side strokes; no two duels alike, and the first drop's cell returns grown as the last duel. Both hands
at once only twice: the loudest drop and the last kick. THE CHOIR leads the footwork: each choir phrase is a dodge
passage of same-side holds and squeezes carrying Near droids on the open side, and where the choir sings alone the gun
gets PATIENT targets (`bsN`, a droid that never fires). THE OSTINATO leads the gun: runners on the kick and droids on
its off-beat answers that fire first (`bsE`), droids standing on the tiers and terraces that fire early (`stE`),
Toughs running down the gallery shooting (`rfs`), a pop-in that runs (`brss`); its sweep in the second movement is the
sway. Drops land on a stack of droids or on a duel, never both. The gate on each drop's pickup grows (`|G`, `|C |G`,
`|C |G` in the stop). The ending: the duel's last cell, both hands on the last B, then the heavy.

    bars     time    lead                          verb     cell (positions in beats from the bar line)          axis         ending
    1-8      0.1     choir phrases, no drums       dodge    |L . |L . / _ . . .  (hold, down on the swell)       side         |G on 7's swell
    9-15     13.1    the ostinato over the kick    shoot    0:runner 1.75:nN:bsE 2:n:bs / 3.25:nN:bsE (2 bars)   kind, range  a wall of three bsE (15)
    16-19    24.5    the kick, four to the bar     shoot    0:^stE 1:bsE 2:bs 3:^stE, across the catwalk         kind         a Far Tough; 20 air
    21-25    32.7    choir over sparse kicks       dodge    a hold on every beat, a Near droid on the open side  count        the squeeze carrying a droid
    28       44.1    the pickup                    dodge    2:|G                                                 -            the refrain, first
    29-32    45.8    the first drop                duel+gun 29 `0:s0 1.5:s- 2.5:s0`, two bars of gun,           -            32 `0:s0 2:s+ 2.75:s0`
                                                            then the pickup figure
    33-36    52.3    the hats; destroyers roll in  shoot    roll on 1, the tier on the off-beats                 side         36 a stack of four
    37-40    58.8    the snare on 3                shoot    the deflect volley, flammed onto 2.5 and 3           kind         a raised pair, air
    41-44    65.4    strings over a broken kick    shoot    one a beat on the strings' off-beats, a Far droid    kind         the build
    45-47    71.9    the snare build               duel     `0:s0 1.5:s- 3:s0` / `0:s+ 1.5:s0 3:s-` (3+3+2,      rate         48 air: the door
                                                            Majesty 30 at Majesty's speed) / `0:s0 .75:s- 1.5:s0 2.25:s+`
    49-56    78.4    the half-time wobble          shoot    0:rfs Tough 1.25:bsE/brss 2:^stE 3.25:^bsE (2 bars)  count, kind  53 a stack; runners
    57-61    91.5    the choir alone (drift)       patient  one bsN a choir phrase, Far and up on the terraces   side         the valley
    62-64    99.6    the hush                      rest     nothing: the fish passes the glass                   -            -
    65-72    104.5   the ostinato's sweep          sway     lift, |L, lift across / ^stE, |R carrying, answer    kind         72 the sway alone
    73-80    117.6   the choir climbs              dodge    _ |R |FR -> _ |R |FR |R, then 21's holds grown        rate, kind   into the roll
    81       130.7   the roll                      duel     `0:s0 .75:s- 1.5:s+ 2.25:s0` (the roll's own hits)   -            82 a patient pair
    84       135.6   the pickup                    dodge    2:|C 3.25:|G                                         -            the refrain, grown
    85-88    137.2   four on the floor, loudest    duel+gun 85 both hands; 86 `0:s0 .75:s- 2:s0`; 88 a stack    -            the footwork
    89-92    143.7   the kicks                     dodge    |R |G / |C |G |L / squeezes held / down              -            -
    93-100   150.3   the off-beat hats; the crane  shoot    a wall on the hit, the gun on the hats' off-beats    kind         96 `.5:s0 2:s- 3:s0`
    101-105  163.3   choir over every-beat kick    dodge    21's holds at their biggest, Near droids             kind         into the build
    106-107  171.5   the snare build               duel     45-47 returned a bar shorter                         -            108 `2.25:|C 3.25:|G`
    109-113  176.4   the last drop                 shoot    a stack of five on the drop, the gun on off-beats    count        113 squeezes
    114-116  184.5   the last duel                 duel     29's cell, grown dotted, both hands on the last B    -            -
    117      189.4   the tune falls away           shoot    cN0                                                  -            the helmet

Pop-ins appear on the beat they are written on (`c.pop_lead = 0`).
"""
from ..fates_chart import _begin, _finish


def chart(duration):
    c, P, roll, lift, drop = _begin(duration)
    c.pop_lead = 0                       # pop-ins appear on the beat (_begin's helpers read it live)

    def Q(bar, spec):
        """Cues at beat positions in a bar: '0:s0 1.75:n+1:bsE&n-1:bs' (positions from the bar line, in beats)."""
        for cell in spec.split():
            pos, _, tokens = cell.partition(':')
            for token in tokens.split('&'):
                c._token(c.bar(bar) + float(pos), token, False)

    def run(bar, pos, col, kind='n', dist='M', seq=None, aside=None):
        """A runner that comes straight down its own column (the corridor's walls, the gallery's ribs and the works'
        buildings stand where a runner from the side would start). `aside`: (dx, dz), a centre runner set off to one
        side of the catwalk at the depth the cycle gave him, its turn in the cycle of offsets kept."""
        if aside:
            c.foe(c.bar(bar) + pos, col, 0, kind, dist, seq, yaw=180, dx=aside[0], dz=aside[1])
            c.skip_offsets(1)
        else:
            c.foe(c.bar(bar) + pos, col, 0, kind, dist, seq, yaw=180)

    # ================================================================ 1. THE REACTOR
    # ---- 1-8. LEAD: the choir's phrases, no drums. CELL: hold a lean through the phrase, down on its swell. AXIS:
    # side. ENDING: a gate on the swell of 7, a shallow bar into the kick. (As the first pass: the corridor's gates
    # stand where its obstacles are.)
    c.section('Laser gates', 0)
    P(2, '|L . |L .')
    P(4, '_ . . .')
    P(6, '|R . |R .')
    P(7, '. . . |G')
    P(8, '. . - .')
    # ---- 9-15. LEAD: the ostinato over the half-time kick. CELL (two bars): a runner down the corridor on the kick,
    # a Near droid on the ostinato's off-beat answer that fires first (bsE), a droid across on the second kick; then
    # mirrored with the answer late (3.25). AXIS: kind (Toughs run), range (Far down the corridor). ENDING: a wall of
    # three on 15's kick, each firing first. The corridor's walls stand 5.2 m out: columns -1 to 1.
    c.section('First droids', c.bar(9))
    run(9, 0, -1); Q(9, '1.75:nN+1:bsE 2:n0:bs')
    run(10, 0, 1); Q(10, '2:n-1:bsE 3.25:nN-1:bsE')
    run(11, 0, -1, 't'); Q(11, '1.75:nN+1:bsE 2:nF0:bsE')
    run(12, 0, 1, 't'); run(12, 2, -1); Q(12, '3.25:nN0:bsE')
    run(13, 0, -1); run(13, 0, 1); Q(13, '2:t0:bsE 3.25:nN+1:bsE')
    run(14, 0, -1, 't'); Q(14, '2:nF0:bsE 3.25:nN-1:bsE')
    Q(15, '0:n-1:bsE&nN0:bsE&n+1:bsE 2.5:t+1:bs')

    # ---- 16-19. LEAD: the kick, then four to the bar. CELL: a droid standing up on the tier out wide (stE: it is there
    # as you come, and fires early), the gun thrown across the catwalk on each kick, the other tier on the fourth.
    # AXIS: kind. ENDING: a Far Tough down the catwalk; 20 air before the choir.
    Q(16, '0.5:t0:bsE 2:n0:bs 3.25:n+1:bsE')
    c.section('Generator shaft', c.bar(17))
    Q(17, '0:n-2^:stE 1:n-1:bsE 2:n+1:bs 3:n+2^:stE')
    Q(18, '0:n+2^:stE 1:n+1:bsE 2:nN0:bs 3.25:t-2^:bsE')      # the pickup on the ostinato's 3.25
    Q(19, '0.5:tF+1:bs 1.5:n+2:bsE 3:n-1:bsE')

    # ---- 21-25. LEAD: the choir over sparse kicks. CELL: a hold to one side on every beat of a choir phrase, then the
    # other side; a Near droid inside the lean, on the side the body goes to (one on the pillar's side, round 4's
    # figure, was hidden by the laser pillar's shell in every place: none). AXIS: count. ENDING: the squeeze on 25's
    # kick, carrying a droid.
    c.section('Choir', c.bar(21))
    Q(21, '0:|L 1:|L 2:|FL 3:|L&nN+1:bs')
    Q(22, '1:|R 2:|FR 3:|R')
    Q(23, '0:_ 2:|C&|EL&nN+1:bs')
    Q(24, '0:|R 2:|FR&nN-1:bs 3:|R')
    Q(25, '0:|C&|ER&nN-1:bs')
    Q(28, '2:|G')                                          # the refrain: a gate on the pickup's snare

    # ---- 29-32. LEAD: the drop: the B on 1, the kick's dotted answers (1.5, 2.5 in 29; 2, 2.75 in 32). CELL: the
    # first duel, a centred guard on the drop and a hand on each answer; two bars of the gun on the hats between; the
    # pickup bar's own figure. ENDING: hand-off to the destroyers. (The last drop's duel, 114, starts from 29's cell.)
    c.section('First drop', c.bar(29))
    Q(29, '0:s0 1.5:s- 2.5:s0')
    Q(30, '1:n+1^:bsE 2:t0:bs 3:n-2^:stE')
    Q(31, '0:n+2:stE 1.25:nN+1:bsE 2:t-1^:bsE'); run(31, 3, 0, aside=(-1.8, -.5))
    Q(32, '0:s0 2:s+ 2.75:s0')

    # ---- 33-36. LEAD: the hats' drive, the bass's off-beats. CELL (two bars): a destroyer rolls in on 1, the tier
    # answers on the bass (1.75, 1.25) and the kick. AXIS: side. ENDING: a stack on the break (36), a bomb of droids.
    c.section('Destroyers', c.bar(33))
    roll(33, 1, -1)
    Q(33, '1:n0 1.5:t+2^:bsE 3:n-2:bsE')
    Q(34, '0:n+1^:stE 1.25:t-1^:bsE 2:n+2:bs 3:nF0:bsE')
    roll(35, 1, 1)
    Q(35, '1.5:n-2:bsE')
    Q(36, '0:n-2^:bsE&nN0:bsE&n+2^:bsE 0.5:t+1:bs 3:n-1:bsE')

    # ---- 37-40. LEAD: the snare on 3. CELL: the deflect volley, one from each of four places, now flammed onto the
    # bass (2.5 and 3). AXIS: kind (a heavy between). ENDING: a raised pair on the kick, a droid on the snare, air.
    c.section('Volley', c.bar(37))
    Q(37, '0:nN0:bsE 1:t-1^:bsE 2.5:n+2^:stE 3:n-2^:bsE')
    Q(38, '0:n+1:bsE 1.25:n-1:bsE 2:cN0:bs')
    Q(39, '0:n+1:bsE 1:t-1:bs 2.5:n+2^:bsE 3:n-2^:stE')          # (the tier's span over 37's droid hides one up in -1)
    Q(40, '0:n-1^:bsE&n+1^:bsE 2:n-2:bs')

    # ---- 41-44. LEAD: the strings over the broken kick. Round 5 danced this; the body now rests here so that the
    # choir passages around it can be fuller: the gun's last stretch in the shaft, one target a beat on the strings'
    # off-beats (1.25, 1.75, 2.25), a Far droid down the catwalk, Toughs on the kicks. ENDING: the build's duel.
    c.section('Gauntlet', c.bar(41))
    run(41, 0, 0); Q(41, '1.25:n-2:bsE 2:t+1:bs 3:n-1:bsE')
    Q(42, '0.5:nN+1:bsE 1.75:n+2^:stE 2.5:n-2:bs')
    Q(43, '0:t-1^:bsE 1.5:nF0:bsE 2.25:n+1:bsE')
    Q(44, '1:n-2:bsE 3:n+2^:bsE'); run(44, 2, 0, aside=(1.2, -1.5))
    # ---- 45-47. LEAD: the snare build, every eighth. CELL: the duel on 3+3+2 over the stream (0, 1.5, 3 twice): at
    # 147 BPM this IS Majesty 30's figure at Majesty's speed (its sixteenths, 0.19 s apart, are our eighths; written in
    # our sixteenths its 0.5-beat gaps would be 0.20 s, under the build's 0.28 s floor for guards); then the fill's
    # dotted sixteenths (0, 0.75, 1.5, 2.25). ENDING: 48 the drums stop: air.
    c.section('Build', c.bar(45))
    Q(45, '0:s0 1.5:s- 3:s0')
    Q(46, '0:s+ 1.5:s0 3:s-')
    Q(47, '0:s0 0.75:s- 1.5:s0 2.25:s+')

    # ================================================================ 2. THE SEA CITY
    # ---- 49-56. LEAD: the half-time groove and its wobble (the bass at 1.25 and 3.25). CELL (two bars): a Tough runs
    # down the gallery shooting on the kick (rfs), a droid answers the wobble and fires first, one stands on the
    # terrace on the snare, one up on the far terrace on the second wobble; mirrored. AXIS: count (the lifts join, a
    # stack), kind (the lifted heavy). ENDING: two runners on 56's kick, then the valley.
    c.section('Sea city', c.bar(49))
    run(49, 0, -1, 't', seq='rfs'); Q(49, '1.25:n+1:brss 2:t-2^:stE 3.25:n-1^:bsE')
    run(50, 0, 1, 't', seq='rfs'); Q(50, '1.75:n-1:bsE 2:t+2^:stE 3.25:n+1^:bsE')
    lift(51, 1, -1)
    Q(51, '1.25:nN+1:bsE 2:n-2^:stE 3.25:nN-1:bsE')
    lift(52, 1, 1)
    run(52, 1.75, -1, seq='walk')
    Q(53, '0:nN-1:bsE&nN0:bsE&nN+1:bsE 0.5:t-2^:bsE 2.5:n+2^:stE')
    lift(54, 1, 1, 'c')
    Q(54, '2:n-1^:bsE 3.25:tF0:bs')
    Q(55, '0.5:t-2^:stE 1.25:n+1:brss 2.5:t+2^:stE')
    run(56, 0, -1); run(56, 0, 1)

    # ---- 57-61. LEAD: the choir alone over the tune. The valley: PATIENT targets, one on each choir phrase, Far down
    # the gallery and up on the terraces; none of them fires (bsN). 62-64 the hush: nothing.
    c.section('Drift', c.bar(57))
    Q(57, '0:nF0:bsN 2.5:n+2^:bsN')
    Q(58, '2.5:nF-1:bsN')
    Q(59, '2:n-2^:bsN')
    Q(60, '0:nF+1:bsN')
    Q(61, '0.25:nF-1:bsN')
    c.section('Hush', c.bar(62))                       # the great fish passes the glass: still

    # ---- 65-72. LEAD: the ostinato returns over the half-time kick. CELL (two bars): a droid lifted on the open side,
    # sway on the sweep, the next lifted across the body; a droid up on the next kick, sway back, the bass's answer.
    # AXIS: kind (a Tough standing on the terrace; the call answered differently each time). ENDING: 72 the sway alone.
    c.section('The monster', c.bar(65))                # one hit, 8 dB up: the monster takes the fish
    lift(65, 1, 1); Q(65, '1:|L'); lift(65, 3, -1)
    Q(66, '0:n-2^:bsE 2:|R&nN-1:bs 3.5:n+1^:bsE')
    lift(67, 1, 1); Q(67, '1:|L 2.5:n-2:bsE')
    Q(68, '0:t-2^:stE 2:|R 3:n+2^:bsN')
    lift(69, 1, 1); Q(69, '1:|L 2:n-2:bsE')
    Q(70, '0:t-2^:stE 2:|R&n-2^:bsN 3:n+1^:bsE')
    lift(71, 1, 1); Q(71, '1:|L 2:n-2:bsE')
    Q(72, '2:|R')

    # ---- 73-80. LEAD: the choir climbs, drumless (73-76), then over sparse kicks (77-80). CELL: down on the downbeat,
    # then a hold on the choir's next two notes; doubling to three (the body keeps the pulse where the drums are gone;
    # the glass arches hide anybody up beyond them, so nobody stands here); then 21's figure returns grown (Near droids
    # on the open side, a squeeze, a gate). ENDING: the lean that carries the duel into the roll.
    c.section('Climb', c.bar(73))
    Q(73, '0:_ 1:|R 2:|FR')
    Q(74, '0:_ 1:|L 2:|FL')
    Q(75, '0:_ 1:|R 2:|FR 3:|R')
    Q(76, '0:_ 1:|L 2:|FL 3:|L')
    Q(77, '1:|L&nN+1:bs 2:|FL 3:|C&|EL')
    Q(78, '1:|R&nN-1:bs 2:|FR 3:|G')
    Q(79, '1:- 2:|FR&n-2^:bsN 3:|R')
    Q(80, '0:|C&|ER 3:|ER')
    # ---- 81. LEAD: the roll. The duel on the roll's own dotted hits (0, 0.75, 1.5, 2.25). 82-83 the tune alone: a
    # patient pair; the hatch opens.
    Q(81, '0:s0 0.75:s- 1.5:s+ 2.25:s0')
    Q(82, '0.25:nN+1:bsN 1:nN-1:bsN')
    Q(84, '2:|C 3.25:|G')                              # the refrain, grown, on the pickup's snare and kick

    # ================================================================ 3. THE LAVA WORKS
    # ---- 85-88. LEAD: four on the floor, the loudest. CELL: both hands on the drop (the level's first of two); the
    # duel on the kick's 0.75; the gun across; a stack of four on 88 (three on the kick, a Tough up on the off-beat).
    # ENDING: the footwork.
    c.section('Lava works', c.bar(85))
    Q(85, '0:s-&s+')
    Q(86, '0:s0 0.75:s- 2:s0')
    Q(87, '0.5:t-1:bsE 1.75:n+2:bsE')
    Q(88, '0:n-1:bsE&nN0:bsE&n+1:bsE 0.5:t+1^:bsE 2.5:t-2:stE')
    # ---- 89-92. LEAD: the kicks. CELL: the footwork: |G |C |G, squeezes, a Near droid on the open side; down on the
    # pickup.
    Q(89, '0:n-2:bsE&nN+1:bs 2:|R 3:|G')
    Q(90, '0:|C 1:|G 2:|L')
    Q(91, '0:|C&|EL 1:|EL 2:|C&|ER 3:|ER')
    Q(92, '1:|L 2:_')
    # ---- 93-100. LEAD: the off-beat hats. CELL (four bars): a wall on the hit (a runner shooting down the causeway
    # and two that fire first), the gun on the hats' off-beats, the crane's Toughs. AXIS: kind. ENDING: a duel closes
    # the first four (on the snare's 0.5); the second four ends on the gun, into the choir.
    c.section('Second hit', c.bar(93))
    run(93, 0, 0, seq='rfs')                           # (in columns 1 the causeway's kerb stands over a runner's feet)
    Q(93, '0:n-1:bsE&n+1:bsE 2:n-2^:stE 3:t+2^:bsE')
    Q(94, '0.5:t-2^:bsE 1.5:n-1^:bsE 2.5:n+1^:bsE 3.5:nF0:bsE')
    run(95, 0, 0); Q(95, '0.5:nN0:bsE 2:t-2:stE 3:n+2:bsE')
    Q(96, '0.5:s0 2:s- 3:s0')
    drop(97, 1, 1, 't')
    Q(97, '1.5:n-1:bsE 2.5:n0^:stE 3.5:n-2^:bsE')
    Q(98, '0:n+2^:stE 1.5:n+1:bs 2.5:nN-1:bsE 3.5:tF-1:bs')
    drop(99, 1, -1, 't')
    Q(99, '1.25:nN0:bsE 2.5:n+2^:stE')
    Q(100, '0.5:n-2^:bsE 1.5:n+1:bs 2.5:n+1^:bsE')
    # ---- 101-105. LEAD: the choir over the kick on every beat. CELL: 21's holds, at their biggest: an outer pillar or
    # a lean, then the squeeze, each side; a Near droid on the open side of the first lean each way. ENDING: a lean
    # held into the build.
    c.section('Choir over the works', c.bar(101))
    Q(101, '0:|L 1:|FL 2:|EL&nN+1:bs')
    Q(102, '0:|L&nN+1:bs 1:|FL 2:|C&|EL')
    Q(103, '1:|R&nN-1:bs 2:|FR 3:|C&|ER')
    Q(104, '0:_ 1:|FL 2:|L&nN+1:bs')
    c.section('Build 2', c.bar(105))
    Q(105, '1:|EL&nN+1:bs 2:|L 3:|C&|EL')
    # ---- 106-107. LEAD: the snare build, eighths then sixteenths. CELL: 45-47 returns a bar shorter, its last hand
    # turned: the 3+3+2, then the fill's dotted sixteenths. ENDING: the refrain at its latest, `2.25:|C 3.25:|G`, in
    # the stop.
    Q(106, '0:s0 1.5:s- 3:s+')
    Q(107, '0:s- 0.75:s0 1.5:s+')
    Q(108, '2.25:|C 3.25:|G')

    # ---- 109-113. LEAD: the last drop, the ostinato's sweeps. CELL: a stack of five on the drop as the tower falls,
    # the gun on the off-beats and the sweeps. ENDING: the squeezes (113).
    c.section('Last drop', c.bar(109))
    Q(109, '0:n-1:bsE&nN0:bsE&n+2^:bsE 0.5:t-1^:bsE 1:t+1^:bsE')
    Q(110, '1:n+1:bs 1.5:n+1^:bsE 2.75:t-1^:stE 3.5:n0^:bsE')
    Q(111, '0:n-1^:bsE 1:nN-1:bs 2:n+1^:stE')
    c.foe(c.bar(111, 4), 1, 0, 'n', 'M', 'bs', dz=-.5)     # on his point: shuffled out, a kerb tower hid him
    c.foe(c.bar(112), 1, 0, 't', 'M', 'bs', dz=-.5)     # on his point: shuffled out he stood behind a kerb tower
    Q(112, '1:t+1^:bsE 2.5:nN+1:bsE')       # (the kerb towers stand in columns 2; 113's squeeze hides the left)
    Q(113, '0:|C&|EL 1:|L&nN+1:bs 3:|C&|ER')
    # ---- 114-116. The last duel: 29's cell returns (0, 1.5, 2.5 on the snares), grows by the dotted sixteenth (0,
    # 0.75, 1.5, 2.5), and closes with both hands on the last B (the level's second and last).
    Q(114, '0:s0 1.5:s- 2.5:s+')
    Q(115, '0:s0 0.75:s+ 1.5:s- 2.5:s0')
    Q(116, '0:s0 2:s-&s+')
    c.section('The helmet', c.bar(117))
    Q(117, '0:cN0')                                    # the last destroyer, close; then the helmet comes down
    return _finish(c)
