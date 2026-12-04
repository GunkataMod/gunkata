"""Round 5 of `pirates` (He's A Pirate - Black Tide), second pass: the melody's phrases lead, one cell a passage, the
body where the song builds, and a gun that speaks the ship's language. Selected by GUNKATA_PIRATES_CHART=r5; the
level's default chart is unchanged.

135 BPM, bars of four beats (1.778 s) counted as pirates_chart counts them (bar 1 at 0.048 s, downbeat 0). The tune
rolls in compound time: a written beat is a dotted quarter of the theme, split in three (the toms' `Kt.t` and the
risers' `BB.B` on the score sheet are triplets read on a sixteenth grid). So a beat here is the kick's pulse in the
drops, a bar is two of the theme's 6/8 bars, a melodic half-phrase two bars and a phrase four. The off-beats of this
song are the triplet's thirds, not half beats: `T` (1/3) and `TT` (2/3) below. A first statement of a cell stays on
whole beats; when the cell RETURNS it is syncopated on those thirds (a pickup on the last third of the beat before,
the triplet ripple of the toms), so the player hears the cell come back grown by placement.

THE GUN'S LANGUAGE (second pass)
  - BROADSIDE: a ship's guns fire one after another, not at once. A broadside is three to five crewmen ARPEGGIATED
    along one side (whole beats when first heard, on the toms' triplet ripple when it returns), mostly `bsE` (they
    fire as they show: the threat that shoots first), with a Tough at its end. Its answer is a `walk` boarder
    coming down the street or the deck. The aim dwells on one side for the volley, then crosses once.
  - Patient targets (`bsN`, never fire) in the quiet bars: lookouts on the quay, the crew on the gold in the cave.
  - Cannon balls (bombs) at the head on the first drop's last bar.
  - A volley of four inside one beat where nothing has to be dodged: the first drop (38, two pairs on the first two
    kicks), the crew's burst (62, on the ripple), the beast (87.3, on the ripple) and the finale (99). The build
    refuses four on one instant (chartkit: three is a wall), so the four ride the beat or its thirds.
  - Toughs off the downbeat (the second gun of a volley, the end of a ripple), and the dodges of the body passages
    carry a Near boarder on the lean's open side where the world lets him be seen.

THE PLAN (bars 1-based; time at the bar's start)
  bars    time   lead                                  verb    cell                                                axis            ending
  1-5     0.0    the orchestra's first hit (2), hush   rest    `_` under the black ship's first shot                -               silence 3-5
  6-13    8.9    the strings' theme, hits 6, 10, 12    shoot   2 bars: a pair out of the surf on the hit (bsE) /    count (pair,    payoff: 12's hit; 13 empty
                                                               the answer walking up the beach; patient lookouts    then a wall)
  14-17   23.2   theme A over orchestral drums         shoot   2 bars: BROADSIDE arpeggiated on the drum hits /     kind (a Tough)  a shot hands in to the stabs
                                                               the answer walking down the street
  18-21   30.3   the orchestra's stabs                 strike  `s0 . s+ .` / `. . s- .` / `s0 ..s-- .`: centred    width           handed out on 21.1
  22-25   37.4   theme A again                         shoot   the broadside RETURNS syncopated (pickups on TT)     range (Near),   runners on 1 and 3
                                                                                                                    kind
  26-27   44.5   the snare fill and the roll           dodge   CLOSER 1: `. . |C |R` / `|R . |R&- .`               -               into the drumless rise
  28-29   48.0   the drumless rise                     shoot   one patient lookout                                  -               -
  30-33   51.6   the four even beats under the         DODGE   2 bars: the SWAY, a lean every two beats on the       what fills the  the pulse doubles (33)
                 melody's V W V' W'                            drum, side to side; `|L - |R -` / `|L . |R .`         off-beat
  34-36   58.7   the triplet gallop riser              DODGE   the HOLD: `|EL |FL |L |L` / `. |ER |FR |R`, a        side            CLOSER 2: `|R&- . |L&- .`
                                                               boarder on the open side of the first
  37      64.0   silence                               rest    -                                                    -               -
  38-45   65.8   the theme over four on the floor      shoot   2 bars: a VOLLEY of four on the first two kicks /    kind (captain,  cannon balls (44), a raised
                                                               the answer; the broadside ripples on the toms (41)    Toughs)         pair in the kick-out (45)
  46-49   80.0   the triplet toms                      strike  the crane's duel `s-&s+ . . s0` / `s+ .. s-` (the     -               the broadside in bursts (48-49)
                                                               level's one both-hands moment, as the jib breaks)
  50-52   87.2   the drop's last phrase                DODGE   the HEEL: `|R |R |R&s-- .` (a boarder on the low      side            a blow as the drums stop
                                                               side), `|R n+1^ . |L` / `|L&s++ . . s-`
  53-57   92.5   the roll alone, a kick, the hush      rest    VALLEY: one crewman on 54's kick, then nothing        -               -
  58-61   101.4  the snare on 1 and 3 in the cave      shoot   one or two crewmen up out of the gold a bar,         count           the crew's burst
                                                               patient at first (bsN), then firing
  62-66   108.5  the theme returns over the drums      shoot   2 bars: the crew rise out of the gold in a ripple /  count           the captain on 66's hit
                                                               two walk down the cave; the burst returns on 64's
                                                               triplet
  67-70   117.4  the theme on the deck                 shoot   2 bars: BROADSIDE of boarders, syncopated (it is a   kind            a shot hands in to the stabs
                                                               return) / the answer
  71-74   124.5  the stabs again                       strike  `s- . s0 .` / `s++ .. s-- .` / `. . s0 .`             width           out on 74.1
  75-78   131.6  the loud F bars; the mast falls       dodge   under the mast (75.1, 75.3), a lean-duck (76)         -               a ripple, two blows (77-78)
  79-82   138.7  the snare on every beat, the bass     DODGE   the SWAY returns, syncopated: `|L . |R .` carrying   depth,          hand-off into the riser
                 climbing                                      a boarder, then `|L - - ..|R` (late), then             placement
                                                               `|L&- - |R&- -`
  83-84   145.8  the gallop riser again                DODGE   the HOLD returns: `|EL |FL |L ..|L` (late), a shot    centre          CLOSER 3: `|C&-`, a centre
                                                               on the open side                                                     pillar and a duck at once
  85      149.4  the sea goes still                    rest    -                                                    -               -
  86-93   151.2  the beast; the theme on four on the   shoot   the drop's BROADSIDE returns on the beast's deck,    kind (Near,     the captain alone (93)
                 floor                                         rippled on the triplets                              Far)
  94-98   165.4  the build and the theme's last        DODGE   the HEEL returns on the tentacles: up on the right    length          the masts each carry a shot
                 statement                     +SHOOT          on every beat for seven beats (the body's alone:      (three kicks,   on the open side; a blow on
                                                               the arms hide everything ahead), a lookout before;    then seven)     the high side (97.4)
                                                               then the other way past the masts, the gun on the
                                                               right
  99-101  174.3  the last phrase                       SHOOT   the last volley (99), then the crane's duel returns  -               one centred blow on the
                                               +strike         on the dotted rhythm of the toms, one hand at a                       last kick's triplet
                                                               time

The arc: the gun carries the song in three long passages (the surf and the town, the first drop's broadsides, the
cave's crew and the deck's boarders) and the body works in four blocks: the rise (30-36), the end of the first drop
(46-52), the maelstrom (79-84) and the beast (94-101), where the gun now keeps firing through the loudest music of
the song. The cave is the valley. The sections close on the same gesture, grown: a lean held into a lean-duck (27),
lean-ducks both ways (36), a centre pillar with a duck (84).
"""
from ...chartkit import Chart
from ..pirates_chart import BPM, OFFSET, _stagger

T, TT = 1 / 3, 2 / 3                                   # the triplet's thirds: the off-beats of this song


def chart(duration):
    c = Chart(BPM, OFFSET, duration, side_entry=False)
    c.pop_lead = 0                                     # a pop-in appears on the beat it is written on (round 5)
    c.tentacles = []
    c.masts = []
    c.on_grid = set()
    _stagger(c)
    P = lambda bar, tokens, step=1.0, **more: c.phrase(c.bar(bar), tokens, step, **more)

    def at(bar, beat, tokens, step=1.0):
        """Tokens from a 0-based beat of a bar (fractions allowed: T, TT)."""
        c.phrase(c.bar(bar, 1 + beat), tokens, step)

    def tentacle(bar, beat, kind, x=0.0):
        """A tentacle the player dodges: a pillar (`Sidestep`, x -.375 on the left, .375 on the right) or a bar."""
        b = c.bar(bar, beat)
        c.rising(b, kind, x)
        c.tentacles.append((b, kind, x))

    def fixed(bar, beat, col, row=0, kind='n', dist='M', seq='bsE', dx=0.0, dz=0.0):
        """One crewman at a chosen offset (0-based beat), keeping the crowd's cycle: everybody after him stands where
        the cycle would have put him anyway."""
        c.foe(c.bar(bar, 1 + beat), col, row, kind, dist, seq, dx=dx, dz=dz)
        c.skip_turns(1)

    def extra(bar, beat, col, row=0, kind='n', dist='M', seq='bsE', dx=0.0, dz=0.0):
        """A crewman added at a chosen offset (0-based beat) without taking a turn of the crowd's cycle."""
        c.foe(c.bar(bar, 1 + beat), col, row, kind, dist, seq, dx=dx, dz=dz)

    def near(bar, beat, col, kind='n', dz=1.0, seq='bs'):
        """A boarder at Near range, appearing on the beat (a pop-in), a little deeper than four metres. `beat` is
        1-based, as c.bar counts."""
        c.foe(c.bar(bar, beat), col, 0, kind, 'N', seq, dx=0.0, dz=dz)

    # ================================================================ 1. THE PORT
    # ---- 1-5. The orchestra's first hit is the black ship's first shot: under it. Then the hush.
    c.section('Surf', 0)
    P(2, '_ . . .')
    # ---- 6-13. LEAD: the strings' theme, the hits on 6, 10 and 12. CELL (2 bars): a pair out of the surf on the
    # hit, firing as they show (the hit is a cannon shot); the answer walks up the beach the bar after, past a
    # lookout who only watches. AXIS: count (a pair, then a wall). ENDING: 12's hit, 13 empty.
    P(6, 'n+1:bsE&n+2^:bsE . . .')
    P(7, 'n-1:walk . n-2^:bsN .')
    P(8, 'n+1^:bsE . t+1:bs .')                        # the aim stays on the right
    P(9, 'n0:walk . . .')                              # the snare hit: one walks straight up the beach
    extra(9, 2, 1, dist='F', seq='bsN')                # far out in the surf, one who only watches
    P(10, 't+1:bsE&n+1^:bsE&n+2^:bsE . . .')           # the hit: a wall
    P(11, 'n-1 . n-1^:bsE .')
    P(12, 'n+1:bsE . n-1 n0^')                         # the last hit; 13 empty before the drums

    # ---- 14-17. LEAD: theme A over the orchestral drums. CELL (2 bars): BROADSIDE, the galleries on one side
    # firing one after another on the drum hits (0, 2, 3); the answer walks down the street from the other side.
    # AXIS: kind (a Tough closes the second volley). ENDING: a shot on 17.4 hands in to the stabs.
    c.section('Town', c.bar(14))
    P(14, 'n-1:bsE . n-2^:bsE t-1^:bsE')
    P(15, 't+1:walk . n+2^ n+1^:bsE')
    P(16, 'n-1:bsE&n-2^:bsE . t-1^:bsE .')
    P(17, 'n+1 . t0^ .')                               # the centre gate: the aim rests there into the stabs
    fixed(17, 3, 0, dx=-2.0)                             # (2 m left of the gate: the guard of 18.1 runs in down the centre)
    # ---- 18-21. LEAD: the orchestra's stabs (beat 1 and 3 of each bar, the kick under most). CELL: a blow on each
    # stab the drums play, mostly centred; the last on the pickup (20, 1+TT: the snare). AXIS: width. ENDING: handed
    # out on 21.1.
    P(18, 's0 . s+ .')
    P(19, '. . s- .')
    extra(19, 0, 1)
    P(20, 's0 . . .')
    extra(20, 3, 0)
    at(20, 1 + TT, 's--')
    P(21, 'n+1^:bsE . . n+1')
    # ---- 22-25. LEAD: theme A again. The broadside RETURNS syncopated: a pickup on the last third before the
    # downbeat, the volley rippling on the drums' thirds (22: 1, 1+T). The answer comes Near, a Tough on the gallery.
    # ENDING: runners on 1 and 3.
    at(21, 3 + TT, 'n-1^:bsE')
    P(22, 'n-1:bsE . . .')
    at(22, 1, 'n-2^:bsE t-1^:bsE', T)
    P(23, 'nN+1 . t+2^:bsE n+1^')
    P(24, 'n-1^:bsE . nN+1 .')
    P(25, 'n-1 . . .')
    fixed(25, 2, 1, kind='t', dx=.55, dz=-1.0)                   # (in front of 27's duck, not beyond it)
    # ---- 26-27. LEAD: the snare fill and the roll. CLOSER (first statement): a centre pillar on the fill, the
    # deck listing (a lean held over three pillars), the last with a duck at once on the roll.
    P(26, '. . |C |R')
    P(27, '|R . |R&- .')

    # ---- 28-29. The drumless rise: one lookout, who only watches.
    c.section('Rise', c.bar(28))
    P(28, 'n-1^:bsN . . .')
    c.skip_turns(1)                                    # (a second lookout stood behind 30's sway: his turn kept)
    # ---- 30-33. LEAD: the drums' four even beats under the melody's two-bar phrase (V W, V' W'). CELL (2 bars): the
    # SWAY, a lean every two beats on the drum, side to side. AXIS: what fills the off-beats: a duck (30), a boarder
    # on the lean's open side, one lean (32) then both (31: a duck after a lean hid him), the duck again (33). ENDING: handed into the riser.
    P(30, '|L - |R -')
    P(31, '|L . |R .')
    near(31, 1, 1)
    near(31, 3, -1)
    P(32, '|L . |R .')
    near(32, 1, 1)
    P(33, '|L - |R -')
    # ---- 34-36. LEAD: the triplet gallop of the riser. CELL: the HOLD, same-side pillars on each beat closing in,
    # then the other side; a boarder on the open side of the first (the second's lean-duck hid him). ENDING: CLOSER (second statement): lean-ducks.
    P(34, '|EL |FL |L |L')
    near(34, 3, 1)
    P(35, '. |ER |FR |R')
    P(36, '|R&- . |L&- .')
    #   37: nothing at all: the fort's bell tower is about to go

    # ---- 38-44. LEAD: the theme over four on the floor (the first drop). CELL (2 bars): a VOLLEY of four on the
    # first two kicks (a pair each side), then the answer charging down the quay; the next statement
    # ripples on the toms' triplets (41.3) and the third is arpeggiated over the bar (42). AXIS: kind (the captain,
    # Toughs). ENDING: the cannon balls (44).
    c.section('Bombardment', c.bar(38))
    P(38, 'n-1:bsE&n-1^:bsE n+1:bsE&n+1^:bsE t0:walk .')
    P(39, 't+1 n+1^:bsE . nN+1')
    c.foe(c.bar(40), 0, 0, 'c', 'M', 'bsE', dx=-.9, dz=-1.5)    # the captain comes up out of the harbour
    P(40, '. . . n+1^:bsE')
    P(41, 'n0 . . .')
    at(41, 2, 'n-1^:bsE n0^:bsE n-1:bsE', T)          # the broadside on the toms' ripple
    P(42, 'n+1:bsE n+1^:bsE . tF0:bsE')
    at(42, 2 + TT, 't+1^:bsE')
    P(43, 't-1:walk n-1^:bsE . n0:bsE')
    P(44, 'b+1v&b+1&b+1^ . . .')                       # cannon balls, a column at the head
    fixed(44, 2, -1, 1, dx=-.5, dz=1.5)
    fixed(44, 3, -2, 1, dz=-1.5)
    # ---- 45. The kick out: a raised pair, nothing to dodge.
    c.foe(c.bar(45), -1, 1, 'n', seq='bsN', dx=-1.4, dz=1.0)
    c.foe(c.bar(45), 1, 1, 'n', dx=.5)
    # ---- 46-49. LEAD: the triplet toms. The crane's duel on the kicks: both hands as the jib breaks (the level's
    # one both-hands moment), a centred blow, then one hand on the kick and the other on the toms' last third. The
    # broadside in bursts hands it back, rippled on the toms.
    P(46, 's-&s+ . . s0')
    extra(46, 2, -1)
    P(47, 's+ . . .')
    extra(47, 1, 1)
    at(47, 2 + TT, 's-')
    P(48, 'n+1:bsE&n+2^:bsE . . n+1:bsE')
    at(48, 1 + TT, 't+1^:bsE')
    P(49, 'n-1:bsE&n-2^:bsE . . .')
    extra(49, TT, -1, dist='N', dz=1.0)              # (its own offset: the crowd's cycle unchanged)
    # ---- 50-52. LEAD: the drop's last phrase, the snare galloping. CELL: the HEEL, the deck listing over three
    # kicks (pillars held on one side), a boarder on the low side as it starts, a blow on the high side on the
    # third; then the other way. ENDING: a blow as the drums stop.
    c.on_grid |= {50, 51}
    P(50, '|R |R |R&s-- .')
    near(50, 1, -1)
    near(51, 1, -1)
    P(51, '|R n+1^ . |L')
    P(52, '|L&s++ . . s-')
    #   53: the drums alone

    # ================================================================ 2. THE TREASURE CAVE
    # ---- 53-57. The valley: one crewman on 54's kick, who never fires, then the hush.
    c.section('Cave', c.bar(54))
    P(54, 'n-1:bsN . . .')
    # ---- 58-61. LEAD: the snare on 1 and 3. The gun only: one or two crewmen up out of the gold a bar, patient at
    # first, then firing; the body still resting from the valley. ENDING: handed to the crew's burst.
    P(58, '. nF0:bsN . .')
    P(59, 'n-1:bs . . n+1^:bsN')
    P(60, 'n-1:bsE . t0:bsE .')
    fixed(61, 0, 0, seq='bs', dx=.4, dz=1.0)                # (clear of the stalagmites)
    P(61, '. . n+1^:bsE .')
    c.section('Crew', c.bar(62))
    # ---- 62-66. LEAD: the theme returns over the drums. CELL (2 bars): the crew rise out of the gold in a ripple of
    # four, then two walk down the cave at the player. The burst RETURNS on 64's triplet (3, 3+T, 3+TT: the only
    # drums of that bar). AXIS: count. ENDING: the captain out of the hoard on 66's hit.
    P(62, 'n-1:bsE&n-2^:bsE . . n+1:bsE')
    at(62, T, 'n+1:bsE n0:bsE', T)
    P(63, 't-1:walk . n0:walk .')
    P(64, 'n+1:bsE&n+2:bsE . . .')
    at(64, 3, 'n0:bsE n-2^:bsE n+1:bsE', T)
    P(65, 't+1:walk . t-1^:bsE n-1')
    c.foe(c.bar(66, 4), 0, 0, 'c', 'M', 'bs', dx=.6, dz=1.0)

    # ================================================================ 3. THE SHIP BATTLE
    # ---- 67-70. LEAD: the theme on the deck. CELL (2 bars): BROADSIDE of boarders swinging across from the black
    # ship, RETURNED syncopated (the last third of beat 2 lands the third gun), the answer walking down the deck.
    # AXIS: kind (Toughs). ENDING: a shot on 70.3 hands in to the stabs.
    c.section('Boarding', c.bar(67))
    P(67, 'n-2:bsE . t-2^:bsE .')
    at(67, 2 + TT, 'n-1^:bsE')
    fixed(68, 0, 1, kind='t', seq='walk')             # (down the deck clear of the capstan)
    P(68, '. . . nF+1:bsE')
    at(68, 1 + T, 'n+1^:bsE')
    P(69, 'n-1:bsE&n-2^:bsE . t-1^:bsE n+2^')
    fixed(70, 0, 1, 1, kind='t', seq='bsE')           # (on the gangway, not past its end)
    fixed(70, 2, -1, 1, dx=-.5, dz=1.5)
    # ---- 71-74. LEAD: the stabs again, wider, and on the drums' thirds (72.1+T, the tom). ENDING: out on 74.1.
    P(71, 's- . s0 .')
    extra(71, 3, 1, dz=6.0)                            # (6 m deeper: clear of the s++ guard of 72.1 as it runs in)
    P(72, 's++ . . .')
    at(72, 1 + T, 's--')
    P(73, 'n+1^:bsE . s0 .')
    P(74, '. n+1^:bsE . .')
    # ---- 75-78. LEAD: the loud F bars. The mast, shot through, falls across the deck (75.1); a duck run under the
    # wreckage, a lean-duck under the last spar; the volley rippled, a Tough on each side, and two blows end the
    # boarding.
    c.rising(c.bar(75), 'LimboShort')
    c.masts.append(c.bar(75))
    P(75, '. . _ .')
    P(76, '|R&- . |L .')
    extra(76, 2, 1, dist='N', seq='bs', dz=1.0)         # a boarder on the open side of the last spar
    P(77, 'n+1^:bsE n+2^:bsE t+1^:bsE t-1^:bsE')
    P(78, 's0 . . .')
    at(78, 1 + TT, 's+')
    extra(78, 3, -1, dz=-4.0)                          # (4 m nearer: clear of the boarder of 79.2 running in)

    # ---- 79-82. LEAD: the snare on every beat, the bass climbing. Two boarders run in (79); the SWAY returns, grown
    # in depth and in placement: a lean carrying its boarder (80), the right lean late on the last third (81: the
    # deck rolls behind the beat), the lean and a duck at once with a duck between (82).
    c.section('Maelstrom', c.bar(79))
    c.on_grid |= {80, 81, 82}
    P(79, '. nN-1 . nN+1')                            # the arms come off the blows: two boarders run in
    P(80, '|L . |R .')
    near(80, 1, 1)
    P(81, '|L - - .')
    at(81, 2 + TT, '|R')
    P(82, '|L&- - |R&- -')
    # ---- 83-84. LEAD: the gallop riser again. The HOLD returns, its last pillar late on the riser's last third,
    # a lookout on the open side; it ends on the CLOSER (third statement): a centre pillar and a duck at once.
    P(83, '|EL |FL |L .')
    at(83, 3 + TT, '|L')
    at(83, 1, 'n+1^:bsE')
    P(84, '. . |C&- .')
    #   85: nobody: the sea goes still

    # ================================================================ 4. THE SEA BEAST
    c.section('Beast', c.bar(86))
    P(86, '. . n-1:bsE&n-2^:bsE&t-1^:bsE .')         # the broadside on the eruption
    # ---- 87-93. LEAD: the theme over four on the floor. The drop's BROADSIDE cell returns on the beast's deck,
    # rippled on the triplets; the gun's turn: nothing to dodge until the captain has been dealt with.
    P(87, 't+1 . . n+2^:bsE')
    at(87, 2, 'n+1^:bsE nF+1:bsE n0:bsE', T)
    P(88, 'n-1:walk . nN+1:bs t0^:bsE')
    P(89, 'n0:bsE t-2:bsE . n-1:bsE')
    P(90, 'nN-1 . t+1 .')
    at(90, 1 + TT, 'nF-1:bsE')
    c.foe(c.bar(91, 2), -1, 1, 'n', dx=-.3, dz=1.0)      # (written with their own offsets: everybody after them
    c.foe(c.bar(91, 4), 1, 1, 'n', dx=.3, dz=.5)        #  keeps the place the crowd's cycle gave him)
    P(92, 'n-1:bsE t-1^:bsE . .')
    at(92, 1 + TT, 'n-2:bsE')
    c.foe(c.bar(93), 0, 0, 'c', 'M', 'bs', dx=-.9, dz=-1.0)    # the captain comes up through the deck
    # ---- 94-98. LEAD: the build and the theme's last statement. The HEEL returns on the tentacles: they burst up
    # on the right on every beat (the lean held over seven), a lookout shot just before the first arm. Then the other
    # way past the ship's masts, the gun on the right now, each mast carrying a crewman on the open side, a blow on the
    # high side. AXIS: length. (No shot or guard INSIDE the run of arms: an arm hides everything ahead from the moment
    # it is a third of a beat away until well after it is passed, so the eight-beat hold is the body's alone. A guard
    # on 95.3 and shots on the half beats between the arms were tried and hidden.)
    c.on_grid |= {94, 95, 96, 97, 98}
    R, L = .375, -.375
    for bar, beat, x in ((94, 2, R), (94, 3, R), (94, 4, R), (95, 2, R), (95, 3, R), (95, 4, R), (96, 2, R)):
        tentacle(bar, beat, 'Sidestep', x)
    # The other way the ship's own masts: a tentacle's hook, rearing over the lane, hid the guard's run on the right.
    at(96, 3, '|L |L . |L')
    at(93, 1 + T, 'n-1^:bsE')                          # the lookout before the arms
    at(96, 3, 'n+1^:bsE')                              # the masts on the left, the gun on the right
    P(97, 'n+1^:bsE . . s++')                          # a blow on the high side
    extra(97, 2, 1, dz=8.0)                            # (7 m deeper: clear of the s++ guard of 97.4 as it runs in)
    P(98, '|L&n+1:bsE . . t+1^:bsE')
    # ---- 99-101. The last volley (a boarder each side Near, in front of the forecastle break that would hide
    # anyone beyond it, then the break's edge on the toms' ripple), then the crane's duel returns on the beast's back
    # on the drums' thirds, a shot between each blow: centred, right, left, right, and centred last on the final
    # kick's triplet. One hand at a time to the end.
    P(99, 'nN-1:bsE&nN+1:bsE . . s0')
    at(99, T, 'n-1^:bsE n+1^:bsE', T)
    P(100, 'nN+1:bsE s+ . .')
    at(100, 2 + T, 's-')
    extra(100, 3 + T, -1)
    P(101, 'nN-1:bsE . . .')
    at(101, 1 + TT, 's+')
    at(101, 2 + TT, 's0')
    c.raised = list(c.perches)
    c.on_scenery.extend(c.perches)
    c.perches = []
    return c
