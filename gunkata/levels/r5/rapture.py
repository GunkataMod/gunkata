"""Round 5 of `rapture` (Clash - Sunken City), second pass: every passage follows ONE thing in the music with ONE cell.

Selected by GUNKATA_RAPTURE_CHART=r5 (the hook at the top of rapture_chart.rapture_chart); the default chart is
untouched. The world, its set pieces, its sections and its identity are round 4's: one of the hardest levels,
punching and shooting where the drums and the brass hit, the security bots, the push taken by the body. What changes
is what the player does, passage by passage (docs/patterns.md, "Passages"): a passage states one cell, repeats its
rhythm and grows one thing; the body works in a few chained passages on the song's best moments and the gun carries
the long stretches between; strikes come in runs on the drums with air after them.

Where the snare is (tools/score_sheet.py, note-level drums): in the dive and the drops the snare (with the kick: `B`)
falls on the chart's beats 1 and 3, the kick alone on 2 and 4, the hats on every off-beat, and the push is a snare a
sixteenth before beat 3 (2.75) in every other bar; the fills put snares on 2.5, 2.75, 3.5 and 3.75. Every entry and
stop still starts on the chart's bar line, so the chart's bar is kept and the backbeat here is beats 1 and 3.

Pop-ins APPEAR on the beat they are written on (c.pop_lead = 0, as matrix_chart_r6): the accent is the arrival and
the shot follows. No Tough or heavy within a beat of a dodge.

THE SECOND PASS (after two outside reviews: "the only level with a signature weapon"; its faults were the gun's
straight quarters over a swung kit, 66 strikes in four-strike bars grown only by width, an unasked-for valley in the
theatre, Near Toughs everywhere and an ending on both hands after the climax):
- SWING THE GUN. Shots go where the kit and the riff put them: the push (2.75), the fills (2.5, 3.5, 3.75), the bass's
  2.5 and 4.5, the singer's pickups. Cues are moved off the downbeat wherever the drums are not on it.
- ENTRIES WITH A MEANING. The shop doors and the dock's hatches open on `bsE` citizens who fire first; the quiet
  bars (the thinning, the horns alone, the theatre's tune, the office) hold `bsN` targets that never fire; the
  welcome hall's balconies hold `stE` figures who stand there as the player comes and fire early; `rss` runners stop
  and shoot in the drops; `drop` through the ceiling hatches as before.
- THE GUN IS FED. On the drops where nothing is dodged (the city, the arcade, the guardian, the giant, the dome) three
  arrive on the downbeat and a fourth on the next drum hit, so four are up at once (Chart.report refuses four on one
  beat and six inside 1.5 s, so a true four-stack cannot be written here); the theatre ramps (one patient figure,
  then two, then the stage) instead of idling.
- STRIKES IN THE DRUMMER'S GRAMMAR. About 45 (from 66), in cells the kit plays: the backbeat cell on B-B-K (1, 3, 4),
  the push cell (1, 2, 2.75), the fill's snares; centred guards where the cell has a middle; growth by rhythm and
  hand order, not by width alone; one both-hands moment, where the giant's hand goes up (113). The fill fists of 50
  became a shot: the halls' gun passage keeps no stray strike.
- THE FINALE ALTERNATES: a strike cell, a bomb barrage, a strike cell, a bomb barrage, and it ENDS on the level's
  own weapon: a bomb on every beat (119 to 120.2), then the giant: the heavy, arriving on 120.3 as the drums come
  back for the last time (on 121 itself the sea falls over him and the screen goes black). No strike at the end.
- DODGES CARRY: in the thinning, the glass tunnel, the theatre's build, the core's first bar and the dome's barrage a
  Near citizen arrives inside a lean on its open side; the guardian's charge carries two up on the balconies. (Only
  Near or raised figures can be seen in a dodge passage here, and only where no bar follows within two beats: every
  carrier tried before a dip or on the core's later bars stood behind the next bar's shell.)

THE PLAN (bars 1-based, 1.890 s each; bar b starts at 0.225 + (b - 1) * 1.890 s)

| bars    | time  | lead                                  | verb   | cell (beats 1-4)                                  | axis              | ending                      |
|---------|-------|---------------------------------------|--------|---------------------------------------------------|-------------------|-----------------------------|
| 1-4     | 0.2   | silence, the hit (2)                  | rest   | the hit leaned past: `|R . . .`                   | -                 | the kick enters             |
| 5-14    | 7.8   | kick on 2 and 4 under the horn riff   | shoot  | `. n-1 . (4.5)n-2:bs` (the riff's late note)      | kind, height,near | the heavy on the kick (13)  |
| 15-18   | 26.7  | the vocal swell on 3.25, no drums     | dodge  | `. . (3.25)|L .` / `nN+1:bsN . (3.25)|R .`        | what the sway carries | the last sway alone (18) |
| 19-20   | 34.2  | the drop                              | shoot  | three and one: four up at once, the gun swung    | -                 | the heavy on the push       |
| 21-24   | 38.0  | B on 1 and 3, kicks on 2 and 4, push  | dodge  | `|EL - |ER -` / `|EL . (2.75)- .`                  | mirror            | the dip rises to a fist     |
| 25-28   | 45.6  | the backbeat and the push             | strike | `s- . s0 s+` / the fill shot: `(2.5) (3) (3.75)`  | hand order        | the push punched (28)       |
| 29-34   | 53.1  | the backbeat, K-B-K                   | shoot  | `nN-1&nN+1 b-1 b0 b+1` / `b-1 . (2.75)n+1:bsE .`  | lanes, kind       | hand-off to the horns       |
| 35-38   | 64.5  | the horns alone, the voice            | shoot  | patient figures beside the dock                   | -                 | two empty bars              |
| 39-44   | 72.0  | the kick, four to the floor           | shoot  | a hatch on 1, the gun across on 2 and the push    | kind (bots, c)    | the heavy (44)              |
| 45-48   | 83.4  | B on 1 and 3, the push in 46 and 48   | strike | `s0 s-- s++ ^` / `(2.5)s- s+ . ^`                 | rhythm            | handed to a shot            |
| 49-52   | 90.9  | the balcony line, the fill, the stop  | shoot  | the bridge's line-up, the fill's two fists (50)   | -                 | silence (51-52)             |
| 53-56   | 98.5  | the drop, the voice                   | shoot  | three and a door: four up; doors on the voice     | kind (bots, c)    | the heavy, the turret bots  |
| 57-60   | 106.1 | B on 1 and 3, the push in 58 and 60   | fused  | `|ER&s-- . |ER s--` / `. s0 (2.75)s+ .`           | mirror            | two fists on the fill       |
| 61-68   | 113.6 | the tune alone, then the singer       | shoot  | one patient figure, then two, then the stage      | count             | the horns' call answered    |
| 69-72   | 130.6 | the build's kicks (2, 4) and the push | dodge  | `. |L . |R` / `. |L (2.75)- |R`, then carrying    | what the lean carries | the dip into the silence |
| 73-76   | 136.3 | four on the floor; the kick out       | shoot  | three and one, a heavy, the voice answered        | -                 | the guardian turns          |
| 77-79   | 143.8 | the drop, the guardian's charge       | dodge  | `|EL&n+1^ . |EL .` / `|ER . (2.75)|ER&- .`        | mirror            | the drill ducked (79)       |
| 80-84   | 149.5 | B on 1 and 3, the fill                | strike | `s+ . s0 s-` / push cell / the fill's snares      | rhythm            | the fill's fists, a shot    |
| 85-89   | 159.0 | the breakdown: the snare's off-beats  | shoot  | `. tN-1:bs . .` (one on the kick of 2)            | kind              | the heavy, an empty bar     |
| 90-95   | 168.4 | the build: kick on 2 and 4            | dodge  | `. |L . |R`                                       | carries, dips, |C | the gate, a deep duck       |
| 96      | 179.8 | the drums stop                        | rest   | -                                                 | -                 | the drop                    |
| 97-104  | 181.6 | the last drop, the giant's hand       | shoot  | three on 1 and one, bots, the push / the heavy    | count, height     | hand-off                    |
| 105-107 | 196.8 | B on 1 and 3, the push                | dodge  | the tubes' cell returned: the dip leans too       | the dip leans     | into the fists              |
| 108-111 | 202.4 | every drum hit                        | strike | a punch bar, a bot barrage, the push answered     | alternation       | a shot, the kick out        |
| 112     | 210.0 | the kick out                          | rest   | -                                                 | -                 | the climax                  |
| 113-120 | 211.9 | the loudest bars, the giant's bolts   | all    | punch cell / bomb barrage, alternating            | kind              | a bomb a beat, the giant    |
"""
from ..rapture_chart import SPEED, _finish, _tools


def chart(duration):
    c, P, at, _door, hatch = _tools(duration, near_pop_dz=1.5)
    c.pop_lead = 0                                       # pop-ins appear on their beat (the helpers read it live)

    def door(bar, beat, token, seq='bsE'):
        """A citizen who steps out of a shop door in the arcade and fires first (the arcade's own entry)."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', seq, dx=0.0, dz=0.0)
        appears = c.time(shot - c.pop_lead)
        c.doors.append((appears, col * 3.0, appears * SPEED + 12.0))

    # ================================================================ 1. THE DESCENT
    # ---- 1-4. LEAD: silence and the hit (2: the lamps come on). The hit is leaned past; nobody yet.
    c.section('Lighthouse', 0)
    P(2, '|R . . .')

    # ---- 5-14. LEAD: the kick on 2 and 4 under the horn riff (snare on 1 and 3). CELL (one bar): a runner on the
    # kick of 2 and a pop-in on the riff's late note (the bass's and the lead's 4.5, the lead's 3.75). AXIS: kind and
    # height, one thing each two bars: a bot and Toughs (7-8), up on the footbridges (9-10), Near (11-12). ENDING:
    # the heavy on the kick (13) and a hand-off into the thinning.
    c.section('The dive', c.bar(5))
    at(5, '2n-1 4.5n-1:bs 6n+1:rss 8.5n0:bsE')
    at(7, '1b0 2n-1 4.5t-2:bsE 5b0 6n+1 7.5t+2:bsE')
    at(9, '2n-1^:bsN 3.5n-2:bs 6n+1^:bsE 7.5n+2:bsE')
    at(11, '2nN-1 3.5n-1:bsE 6nN+1 6.75n+1:rss 8.5nF-1:bsE')
    at(13, '2c+1 6n-1:walk 8.5n-1:bsN')

    # ---- 15-18. LEAD: the vocal swell on 3.25 of every bar, the drums gone. CELL: one sway a bar on the swell, side
    # to side; a patient figure hangs on the side the body swayed to and is shot on the next downbeat ("sway,
    # shoot"); AXIS: the third sway carries its own. ENDING: the last sway alone in the empty bar before the drop.
    c.section('Thinning', c.bar(15))
    at(15, '3.25|L&nN+1:bsN 7.25|R 9nN-1:bsN 11.5|L&nN+1:bs 15.25|R')

    # ---- 19-20. The drop: the city's lights come on and they are already close: three at once on the downbeat and a
    # fourth on the kick (nothing to dodge), the heavy on the push.
    c.section('The city', c.bar(19))
    # (Nothing at Middle range in 20 but the heavy, Near and in from the right: the tubes' pillars and bars stand
    # in front of the rest of the lane.)
    at(19, '1nN-1&tN0&nN+1 2n+2:bsE 4n-1:bs 5n-2:bsE 6.75cN+1')
    # ---- 21-24. LEAD: B on 1 and 3 (kick and snare), the kicks on 2 and 4, the push in 22 and 24. The tubes. CELL
    # (two bars): lean on the B of 1, down on the kick of 2, the other way on 3, down on 4; then lean on 1 and dip on
    # the push. Mirrored. ENDING: the last dip rises into a fist (dodge, then strike). Nothing to shoot.
    at(21, '1|EL 2- 3|ER 4- 5|EL 6.75-')              # (a shot on the rise stood behind 23's bars: dodge only)
    at(23, '1|ER 2- 3|EL 4- 5|ER 6.75- 8s0')
    # ---- 25-28. LEAD: the backbeat and the push. CELL (two bars): the backbeat cell, B-B-K (1, 3, 4): left, centre,
    # right; then the gun takes the fill's snares (2.5, 3, 3.75). Answered with the hands turned round (27), and the
    # push punched (28: 1, 2, 2.75), handed to a shot on 4.
    at(25, '1s- 3s0 4s++ 6.5n-1:bsE 7.75t+1:bsE')
    at(27, '1s+ 3s0 4s-- 5n-1:bsE 6s++ 6.75s0 8n+1:bsE')
    # ---- 29-34. LEAD: the backbeat with the kicks between. CELL (two bars), three times: a pair close on the B, three
    # bots across the head on K-B-K, one more on the next B; a pop-in on the push. From 31 the bots stack by height in
    # the right lane, rising then falling. AXIS: lanes, then kind (Toughs). ENDING: hand-off to the horns.
    at(29, '1nN-1:bsE&nN+1:bs 2b-1 3b0 4b+1 5b-1 7.75n0:bsE')
    at(31, '1nN-1&nN+1 2b+1v 3b+1 4b+1^ 5b+1v 6.75t0:bsE')
    at(33, '1nN-1&nN+1 2b+1^ 3b+1 4b+1v 5t-1:bs 7.5nN+1:bsE 8n+1:rss')

    # ---- 35-38. LEAD: the horns alone, the voice. The bathysphere comes down into its dock; patient figures wait
    # either side of it, one fires first out of the bulkhead's hatch; nobody in the lane, and no dodge: the first
    # breath. 38 the pickup: empty.
    c.section('Docking', c.bar(35))
    P(35, 'n-1:bsN . . .')
    c.foe(c.bar(35, 3), 1, 0, 'n', 'M', 'bsE', dx=.9, dz=-2.35)    # out of the dock bulkhead's hatches, either side of
    c.foe(c.bar(36, 1), -1, 0, 'n', 'M', 'bsN', dx=-.7, dz=-4.8)    # the sphere (where round 4's stood: two beats on)

    # ================================================================ 2. THE HALLS
    # ---- 39-44. LEAD: the kick, four to the floor (39-41), then the groove. CELL (one bar): one through the ceiling
    # on 1 and on 3, the gun across the hall on 2 and the push. AXIS: kind: the bots between the hatches (41-42, on
    # the hats when the kick goes out), Toughs out of the ceiling (43), the heavy (44).
    c.section('Welcome hall', c.bar(39))
    hatch(39, 1, 't0')
    # The raised walk out onto the hall's own balconies and galleries (rapture_hallfit.welcome) and fire early
    # (they must be pop-ins: the hall walks each out of a door onto its spot): the first balcony, the left gallery (x -7.5), the lounge's balconies, the right
    # gallery, the bridge across the far end, the arcade's.
    c.foe(c.bar(39, 1), -1, 1, 'n', 'M', 'bsE', dx=-.6, dz=-3.0)
    c.foe(c.bar(39, 4), 2, 1, 'n', 'M', 'bsE', dx=1.7, dz=2.0)
    at(40, '2n+1:bsE 3t0:bs 4nF-1:bsE')
    hatch(41, 1, 'n1'); hatch(41, 3, 'n-1')
    at(41, '2b+1 4b-1 6.5b0 7.5b+1 8b-1')
    hatch(43, 1, 'n1'); hatch(43, 2.5, 't-1')
    at(43, '2b0 4b+1 5c0 7b-1')
    c.foe(c.bar(44, 2), -2, 1, 'n', 'M', 'bsE', dx=-2.0, dz=0.0)
    # ---- 45-48. LEAD: B on 1 and 3, the snares of 46 (2.5, 4.5), the push in 48. CELL (two bars): centre, wide
    # left, wide right on 1-2-3 and a shot up on a balcony on 4; then the snare's off-beat and the B, a shot up.
    # AXIS: rhythm: the second statement swaps to the push (48: 1, 2, 2.75). The last shot on the floor.
    at(45, '1s0 2s-- 3s++ 9s0 10s++ 11s-- 14s0 14.75s++ 16n+1:bsE')
    c.foe(c.bar(45, 4), -1, 1, 'n', 'M', 'bsE', dx=-.3, dz=-2.6)    # the lounge's first balcony
    c.foe(c.bar(46, 4), -2, 1, 'n', 'M', 'bsE', dx=.54, dz=1.7)      # its second
    c.foe(c.bar(47, 4), 1, 1, 'n', 'M', 'bsE', dx=0.0, dz=-4.2)      # the balcony across from it
    # ---- 49-52. The far end of the hall: a line up on the bridge, the floor, the fill's two fists. 51-52 silent.
    for col, kind, dz in ((-1, 'n', -4.4), (0, 't', -5.2), (1, 'n', -5.2)):     # each at the front of its deck
        c.foe(c.bar(49), col, 1, kind, 'M', 'stE', dx=0.0, dz=dz)
    at(49, '3n-2:brss 4.75n+2:bsE')
    at(50, '1n-1:bs 3.5n0:bsE')

    # ---- 53-56. LEAD: the drop and the voice. Three at once on the downbeat (two rush in from the dark, a Tough
    # beyond), the first shop door on the voice's pickup; then the doors open down both sides on the voice's pickups and fire
    # first; the turret's bots; the heavy out of the dark. Shooting only.
    c.section('Arcade', c.bar(53))
    at(53, '1nN-1&nN+1&t0:bsE')
    door(53, 1.75, 'n2')
    door(53, 2.75, 'n-2'); door(54, 2.75, 't2'); at(54, '1n-1:bsE 4.5n0:bsE')
    door(55, 1, 'n-2'); door(55, 1.5, 'n2'); door(55, 3.5, 't-2')
    at(55, '3b-1')
    c.foe(c.bar(56), 0, 0, 'c', 'M', dx=-1.0, dz=0.0)
    at(56, '2b0 3b0v 4b0')
    # ---- 57-60. LEAD: B on 1 and 3, the push in 58 and 60. The glass tunnel. CELL (two bars): an outer pillar on 1
    # with a wide guard on its open side, the lean held on 3, the same hand on 4; then a fist on 2 and on the push.
    # Mirrored; the fill's two fists end it.
    at(57, '1|ER&s-- 3|ER&nN-1:bs 6s0 6.75s++ 11|EL&s++ 13|EL&nN+1:bs 15s- 15.75s+')

    # ---- 61-68. LEAD: the tune alone, then the half-time groove and the singer. A ramp, not a hole: one patient
    # figure up in the theatre's boxes (61-62), two on the tune's rise (63), the kick's first note answered (64),
    # the stage's Tough as the curtains part (66); the horns' call answered from both sides (67-68). No body.
    c.section('Theatre', c.bar(61))
    at(61, '3n+2^:bsN 7n-2^:bsN')
    at(63, '1n-1:bsE&n+2:bs 3n+1^:bsN 7n-1^:bsE 8n0:bs')
    at(65, '1.5t0:bs 3n-1 3.5n+1^:bsN 5t0:bs 7.5n-1 8n-2^:bsE')
    at(67, '3.5n-2:bsE&n-1:bsN 7n+2:bsE&n+1:bs')
    # ---- 69-72. LEAD: the build's kick figure (kicks on 2 and 4) and the push in 70 and 72. CELL (two bars): a sway
    # on the kick of 2 and of 4; then the sway, the push dipped. AXIS: what the sway carries: the second statement's
    # leans each bring a Near citizen on their open side. ENDING: the dip into the silent bar.
    at(69, '2|L&nN+1:bs 4|R&nN-1:bs 6|L 6.75- 8|R 10|EL 12|ER&nN-1:bs 14|EL 14.75-')

    # ---- 73-76. LEAD: four on the floor, the voice. Three at once out of the build's last dip and a fourth on the off-beat; a heavy behind it;
    # the guardian turns on the player in the kick-out bar (76).
    c.section('The guardian', c.bar(73))
    at(73, '1nN-1&nN+1&n-2:bsE 1.5n+2:bs 3t+1:bs 4.5n-2:bsE 5nN-1')
    c.foe(c.bar(74, 2), 1, 0, 'n', 'N', None, dx=.2, dz=.8)
    c.foe(c.bar(74, 4), 0, 0, 'c', 'M', dx=0.0, dz=1.6)
    at(75, '2n+2:bsE 2.5n-1:rss 3.5n+1:bsE 8n+2:bsN')
    # ---- 77-79. LEAD: the drop and the guardian's charge. CELL: a lean held past two pillars on the B of 1 and 3, one
    # up on its open side; mirrored, the push dipped; the drill thrust ducked (79). Nobody on the floor ahead of its
    # lunge; whoever appears does so on the open side of every pillar still ahead.
    at(77, '1|EL&n+1^ 3|EL 5|ER 6.75|ER&-')
    c.foe(c.bar(78), -2, 1, 'n', 'M', None, dx=1.5, dz=-5.67)   # on the walkway's balcony, on the body's side of the lean
    c.rising(c.bar(79), 'LimboShort')                   # the drill thrust across the lane: duck it
    c.drill.append(c.time(c.bar(79)))
    c.foe(c.bar(79, 2), 0, 1, 'n', 'M', None, dx=0.0, dz=2.3)   # on the gallery over the flood tunnel's gate
    # ---- 80-84. LEAD: B on 1 and 3, the fill (84). CELL: the backbeat cell (B-B-K) come back with the hands turned
    # round, a shot on the hats; the push cell (82); a bar of shots; the fill's snares (2.5, 3.5) punched, a shot on
    # its last.
    at(80, '1s+ 3s0 4s-- 5.5n+1:bsE 7t0:bs 8n-1^:bsE 9s0 10s-- 10.75s++ 12n+1:bsE 13n+1:bs 14.5n+1:bsE 15n0 16t-1:bs '
           '19.5s- 20.5s+')

    # ================================================================ 3. THE HEART
    # ---- 85-89. LEAD: the breakdown, quiet: the snare on the off-beats, the kick on 2. CELL: one figure on each kick
    # of 2. AXIS: kind (a Tough, a Far one that never fires, the heavy). The second breath; 89 empty.
    c.section('Office', c.bar(85))
    at(85, '2tN-1:bs 6nF+1:bsN 10c0:bs 15.75n-1:bsN')
    # ---- 90-95. LEAD: the build, the kick on 2 and 4 under the snare's eighths. The body keeps the pulse. CELL: lean
    # on the kick of 2, back on the kick of 4. AXIS: what the lean carries (91, 93), a dip on 3 from 92, then the
    # centre pillar: choose a side (94), then the gate (95). ENDING: 96 silent.
    c.section('Core', c.bar(90))
    P(90, '. |L&nN+1:bs . |R&nN-1:bs'); P(91, '. |L - |R')
    P(92, '- |L - |R'); P(93, '- |L - |R')
    P(94, '|C - |C -'); P(95, '|G . |G _')

    # ---- 97-104. LEAD: the last drop, the giant rising, its hand on 101 and 103. CELL (two bars): a line of three on
    # 1 (on the gantries and the floor) and a fourth on the bass's 1.5, a bot on the kick, the gun on the bass's 2.5 and the push; then the heavy.
    # AXIS: count and height (Far up on the gantries in 101). Shooting only. Beyond the rail on the left is the
    # pit: whoever stands left appears in place.
    c.section('The giant', c.bar(97))
    at(97, '1n-1^:bsE&t0:bsE&n+1^:bsE 1.5n+2:bs 3.5t+1:bs 4.5n-2:bsE 5.5t-1:bs 6b0v 6.75n0:bsE 8nF+2^')
    c.foe(c.bar(99), 0, 0, 'c', 'M', dx=0.0, dz=0.0)
    at(99, '2b0v 3n-1:bs 3.5t-1:bs 5nF+1^ 6.75n0:bsE 8n+1:walk')
    at(101, '1nF-1^&n0:bsE&nF+1^ 2.5n-2:bsE 4t+1:bs 5.5t-1:bs 6b0 6.75n+1:bsE 8n+1^:bsE')
    c.foe(c.bar(103), 0, 0, 'c', 'N', dx=-.5)          # Near: at Middle range 105's pillars stood in front of him
    at(103, '3nN+1 4n+1 5nN-1:bsE 6.5nN+1')            # (104's out of a bank door)
    # ---- 105-107. LEAD: B on 1 and 3, the push. The tubes' cell (21-24) returned, grown: the dip leans too; then the
    # lean on 1 and 3 again, into the fists (dodge, then strike). (A shot on the rise stood behind 107's pillars.)
    at(105, '1|EL 2- 3|ER 4- 5|EL 6.75|EL&- 9|ER 10- 11|EL 12-')
    # ---- 108-111. LEAD: every drum hit. A punch bar (108: 1, 2, 3, a shot on 4), a bot barrage with the gun (109),
    # the push answered with the fists (110: 1, 2.75, 4), handed to the gun (111). 112, the kick out, is empty.
    at(108, '1s-- 2s++ 3s0 4n-1:bsE 5n+1:bsE 6b0 7n-1^:bsE 8b-1 9s++ 10.75s0 12s-- 13n-1^:bsE 15n-2:bsE')

    # ---- 113-120. LEAD: the loudest bars, the giant's bolts on 1 and 3. Both hands as the giant's hand goes up
    # (113, the level's one), then the finale ALTERNATES: a punch cell (114, 116, 118, each its own rhythm: B-K-B,
    # B-B-K, the push and the kick of 4) and a barrage (115: a pair up high, a pop-in, a lean carrying a shot, a bot;
    # 117: three at once with a bot among them, a bot, a lean carrying a shot). ENDING: a bomb on every beat from
    # 119, the level's own weapon, then the giant: the heavy arriving on 120.3, the drums' last return, before the
    # sea comes down on 121.
    c.section('The dome breaks', c.bar(113))
    at(113, '1s-&s+ 3tN+1 4n+1^:bsE 5s0 6s-- 7s++ 8n0:bsE')
    at(115, '1n+1^:bsE&n+2^ 2n0:bs 3|EL&nN+1:bs 3.5b0 5s+ 7s0 8s-- '
            '9n-1^:bsE&b0&n0:bsE 10b+1 11|ER&nN-1:bs 12.75n+1:bsE 14s+ 14.75s- 16s0')
    at(119, '1b0 2b-1 3b+1 4b0 5b-1 6b+1 7c0')

    # The dive's gates, each built only where it hides nobody; plain frames round the dive's pillars likewise. The
    # two up on the footbridges (9, 10) stand on landings out from the glass on their own side (59.45 left, 65.12
    # right), each reaching to x 1.6 only, so neither landing stands in front of the other's figure.
    from ..rapture_galleryfit import POST, WIDE
    c.gallery_gates = ((59.45, True, (), 2.0, WIDE, False, -1.6), (65.12, True, (), 2.0, POST, False, 1.6),
                       (96.1, True, (1,), 2.0, POST, True),
                       (158.1, False, (), 0, POST, True), (193.3, True, (-1, 1), 2.0, WIDE, True))
    c.gallery_frames = True
    c.gallery_runs_clear = True
    return _finish(c)
