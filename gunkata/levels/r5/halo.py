"""Ring Assault, round 9: the gun traces the bass and lead stabs, the body the drums; the load cut to what a body reads at 174.

Selected by GUNKATA_HALO_CHART=r5 (halo_chart.halo_chart, the default); round 4 is still a switch away. The world, its
set pieces and every staged arrival (carriers' bays, barricades, the hall's wall bays, the shaft's ledges, the walker's
belly, its beam and lance, the sentinels' volley, the roof hatch's wall on 95) are round 4's.

Round 8 (two outside reviews of round 5, and the owner: "Halo can get a little overwhelming"). Measured before this
pass: 75% of enemy cues arrived with six or more shootable enemies alive (first-party at this tempo 30-47%); a third of
the enemies stood Far and three in five stood up off the ground; the song's figure was charted on quarters; 27 strikes
came singly; the chant was seeded with eight Far targets standing on silence; the ending trailed off.

THE FIGURE, measured on the separated stems (spectral-flux onsets on the chart's grid, every bar of each passage):
the bass plays six eighths a bar, 1.5 2 2.5 3 . 4 4.5, leaving 1 and 3.5 to the kick (snare on 2 and 4); its loudest
note is the 1.5. The lead synth stabs with it on 1.5, 2.5, 3 and 4.5 (strongest 1.5, 2.5 and 4.5). Counted bar by
bar: 69-76 (bass 1.5 2 2.5 3 4 4.5 in 6/6 bars), 77-84 (other: 4.5 7/8, 2.5 7/8, 3 6/8, 1.5 5/8), 89-94 (bass 6/6 on
1.5 2.5 3 4 4.5), 133-147 (bass 12-13/13), 141-148 (other 4.5 7/8, 1.5 5/8). The reviews' "0.5 1.5 2.0 3.5" is this
figure, confirmed. In the first break (37-48) it is thinner: bass 4.5 10/12, 3 9/12, 2.5 7/12, 1.5 5/12. In the
walker's stomp (117-132) the bass rolls on every eighth with no gaps (median strengths equal), so the figure there is
the drums' (kick 1 and 1.25, snare 2, kick 3.5 and 3.75, snare 4): the reviews' claim that 119/122/126 carry the stab
cell is not confirmed on the audio. The chant (4-18) has no onset under any of round 5's eight targets, nor under the
two hits round 8 kept (9 and 18: the level moves 1.5 dB there, against 11 dB on the strings' entry at 21).

ROUND 9 (the owner on take 8: "the grunts that pop up immediately in front of you... so many times", "felt mostly like
shooting all the time"; and two reviews: round 8 put the fists on the bass off-beats, 9 of 34 strikes on a drum, while
the kick and snare went unmarked). Measured A-weighted on the stems, the kit is 8-17 dB louder than the bass in every
drum passage (37-52: drums 35-38 dB, bass 21-26; 69-100: 38-41 against 24-31; 117-158: 35-40 against 20-29); the lead
synth ("other") is level with the kit but sustained, its stabs riding over it. So:
  - the BODY takes the drums: kick 1 and 3.5, snare 2 and 4 (the stomp's doubled kicks 1.25 and 3.75). Strikes in
    choreographed runs at the big moments, wide hands alternating (s-- s++, so no guard runs in behind another), a
    centre pillar on a kick between them (|C stands clear of a guard 0.8 m out); runs of two to four bars, then air;
  - the GUN keeps the stabs (1.5, 2.5, 4.5) in the passages between; strikes never under it;
  - Near enemies in the middle of the lane only twice (the drop's wall 69, the last drop's 133); everywhere else they
    come out of bays, off ledges, as runners on their beat, or stand at Middle range off the centre;
  - the old chart's encounters back where the reviews found them lost: the wall on 21's kick, the Banshees on 39-40,
    44's kick, 71's pads and Tough, 75's Brute on the downbeat, 110 and 112 on the walker's build, 141/143 wide on
    the kick, 91's sentry; and the ending's breath (161-162 empty, the last Brute far and high on 163).
  Bars that shoot only, of 21-164: 70 (round 8: 72); body only 25 (17); both 33 (40); rest 16 (15).

LOAD. Enemies alive at once (from appearing, or the start of a run, to passing the player): Far 8 s, Middle 4 s,
Near 1.3 s. A fast bar holds two or three Middle at most; Far only as the flyer passes (35), the walker's three
footfalls (109) and the last Brute (163). Toughs and Brutes on impacts and phrase heads.

Bars are 1-based, as tools/score_sheet.py counts them. (1/2) = a cell in half beats. The plan:

  bars     time   LEAD (verified hits)                     VERB    CELL                                    AXIS            ENDING
  1-20     0 s    the chant's swells                       dodge   a lean or bow on each big swell         depth           the deep bow on 18; 19-20 empty
  21-36    28 s   strings' chord on each bar head, pickup  shoot   a carrier's or barricade's arrival on   kind            the flyer: one Far high (35)
                  on 4; the kick on 21                             the head, a ledge answering on the 4
  37-44    50 s   kick 1; bass 2.5 / 4.5                   shoot   a runner on the kick, the gun up on the kind            44's kick, before the car
                                                                   stabs; the Banshees (39-40)
  45-48    61 s   the car; stabs 2.5 / 4.5                 shoot   duck under the car, its crew dropped    -               up on 48's last stab
  49-52    66 s   the drums: kick 1 / 3.5, snare 2         BODY    `|C . s-- . . s++ . .`, `s-- . s++ . . |C . .`  hands     the fill's snare: a shot, round the pillar
  53-60    72 s   the theme's half notes (no drums)        fused   the HOLD and the SWING (round 5's)      kind            a Brute up on the open side (60)
  61-68    83 s   the theme over the bass riff             dodge   the ROCK (round 5's)                    kind (the bow)  |C and a deep duck (65); the toms (68)
  69-76    94 s   the stabs over the drop's kick           shoot   `. n-1^ . n-2^ . . . n+1^`; 71 pads; 73 riders; 75 Brute     the singing (76)
  77-84    105 s  the snare, then kick-snare-kick          BODY    leans on the snares; `s-- . s++ . . |C . .` x2  -     the hold with a bow (81-83), the fill
  86-100   117 s  the bass under the break: 1.5 2.5 4.5    fused   bays on the 1.5, sway on the 4.5 (87-88); the BODY on the drums
                                                                   (89-91); then the gun on the stabs with the bays                        the toms (100)
  101-108  138 s  the hush                                 rest    one bow under the hologram's swell      -               the door opens on the roll
  109-116  149 s  the roll, the build's notes              shoot   three Far on the footfalls; 110/112 on the kick pairs and notes  height   114 empty; the hit: one centred fist
  117-132  160 s  the stomp: kick 1 1.25 / 3.5 3.75        BODY    four fists on its kicks, then kick-snare-kick (119); the HOLD under its beam;
                                                                   fists again (127-128)                                    the beam's duck, the toms
  133-140  182 s  the stabs, then the drums                fused   a wall; the gun off the centre (135-136); the BODY on the drums (137-138)   a Brute out from under (139)
  141-148  193 s  the backbeat; stabs 1.5                  fused   the hold through the backbeat, the gun on the 1.5 and out wide on the kick  width   Banshees (147)
  149-158  204 s  the drums                                fused   leans, then fists on kick and snare (151-153), the gun out; the slalom with a bow
  159-163  218 s  the last arc                             fused   ENDING: a wall; the vault's hold and swing once (160); two bars of breath;
                                                                   round 5's last Brute far and high on the ring (163); then nothing
"""
from ...chartkit import Chart
from ..halo_chart import SPEED, _finish, _kit, far


def chart(duration):
    c, P, bay, _cover, _alcove, _pad, belly, beam, volley, lance = _kit(duration)
    c.pop_lead = 0                                       # appear on the beat; the kit's spots read it live
    at = lambda bar, beat, tokens, **more: c.phrase(c.bar(bar, beat), far(tokens), **more)
    E = lambda bar, tokens: P(bar, tokens, step=.5)      # one bar in eighths: 1 1.5 2 2.5 3 3.5 4 4.5

    # The kit's staged arrivals, with the sequence chosen per passage (the kit's own always write plain `bs`).
    def spot(shot, col):
        appears = c.time(shot - c.pop_lead)
        return appears, col * 3.0, appears * SPEED + 12.0

    def cover(bar, beat, col, kind='n', seq='bs'):
        """Somebody who steps out from behind an energy barricade (halo_chart's `cover`, with a sequence)."""
        shot = c.bar(bar, beat)
        Chart.foe(c, shot, col, 0, kind, 'M', seq)
        c.covers.append(spot(shot, col))

    def alcove(bar, beat, side, kind='n', seq='bsE'):
        """Somebody who steps out of a wall bay of the hall, in column 2 (halo_chart's `alcove`, with a sequence)."""
        shot = c.bar(bar, beat)
        Chart.foe(c, shot, 2 * side, 0, kind, 'M', seq)
        appears, _, z = spot(shot, 2 * side)
        c.alcoves.append((appears, side, z))

    def pad(bar, beat, col, kind='n', seq='stE'):
        """Somebody on a ledge of the shaft wall level with the bridge (halo_chart's `pad`, never below the floor)."""
        shot = c.bar(bar, beat)
        Chart.foe(c, shot, col, 0, kind, 'M', seq)
        _, x, z = spot(shot, col)
        c.pads.append((x, 0.0, z))

    # ================================================================ 1. THE CRASH SITE (1-20)
    # ---- LEAD: the chant, no drums and no onset under it (round 8's two targets on "hits" at 9 and 18 stood on a level
    # change of 1.5 dB: gone). The body moves on its big swells (tools/song_gestures.py: 4@3.25, 9@3, 11@4.25,
    # 13@3.75, 18@4), deepest on each peak. ENDING: the deep bow on 18's swell; 19 and 20 empty for the strings.
    c.section('Crash site', 0)
    at(4, 3.25, '|R')                                    # the first swell
    at(9, 3, '_')                                        # under the cruiser, on the big swell
    at(11, 4.25, '|EL')                                  # the biggest swell of the chant
    at(13, 3.75, '|ER&-')                                # a lean with a bow in it
    at(18, 3.75, '_')                                    # the swell: the deepest bow

    # ================================================================ 2. THE LANDING ZONE (21-36)
    # ---- LEAD: the strings, still no drums; measured, their chord lands on each bar head (other 7-9 on 26-31 and 35)
    # with a pickup on the 4 (26, 27, 34, 35: 8-9), and the bass swells in on the 2 (21-27). CELL: an arrival on the
    # head (a carrier's drop, a barricade, a runner out of a doorway), answered on the 4 by a sentry on a ledge. AXIS:
    # kind. ENTRY (21, the strings' hit, once): a deep bow on the hit itself, and the level's first wall stands up on
    # the bass's swell a beat later, its centre Far on the ground. 26 enemies where round 5 had 42; no body to 44.
    # ENDING: one Far high on the right as the flyer goes (35).
    c.section('Landing zone', c.bar(21))
    at(20, 4, '_')                                       # a bow into the strings' hit (the bar is empty of enemies)
    at(21, 1, 'n-2^:stE&n+2^:stE')                       # the strings' hit, on its kick: a pair up on the ledges
    bay(1, 22, 2.5, 'n-1')
    bay(1, 23, 1, 'n+1')
    at(23, 4, 'n-2^:stE')                                # the pickup, answered up on the ledge
    bay(2, 24, 4.5, 't+1')                               # the first carrier lifts away; a second is behind it
    bay(2, 25, 1, 't-1')                                 # the phrase head: a Tough
    bay(2, 25, 4, 'n+1')
    cover(26, 1, -2)
    cover(26, 4, 2, seq='bsE')                           # out from behind a barricade on the pickup
    at(27, 1, 'n-2')                                     # out of a doorway on the chord
    at(27, 4, 'n+2^:stE')
    at(28, 2, 'n-1^:stE')                                # the strings' accent on the 2 (other 9)
    at(29, 1, 'n-1')                                     # the third carrier's squad runs in from the left, on the kick
    at(30, 1, 'n-1^:bsE')
    cover(31, 1, 2)
    cover(31, 4, 1)
    cover(33, 1, -2, seq='bsE')
    at(33, 4, 'n+2^:bsE')                                # out on the ledges before the flyer crosses (34)
    at(35, 1, 'nF+1^^:bsE')                              # high on the right as the flyer goes: the section's one Far
    at(35, 4, 'n+2^:stE')

    # ================================================================ 3. THE FIRST BREAK (37-52)
    # ---- 37-44. LEAD: the kick (1 and 3.5) and snare (2 and 4), 8-11 dB over the bass, which answers on 2.5 and 4.5
    # (measured 37-48: 4.5 in 10 bars of 12, 2.5 in 7). CELL: a runner arriving on the kick, the gun up on a stab.
    # The drop lands on a wall of three (37). Round 5's Banshees return on 39 and 40's kicks (both reviews). AXIS:
    # kind (a Tough runs in on the phrase head, 41; the 4.5 goes up, 42). ENDING: one up on 44's kick, before the car.
    c.section('First break', c.bar(37))
    E(37, 't-2^:stE&n0^:stE&t+2^:stE . . . . . . .')      # the drop: a wall, Toughs out wide
    E(38, 'n-1 . . . . . . n-2^')                          # a runner on the kick, a shot up on the bass's 4.5
    E(39, 'm-:rideBeat . . n+2^ . . . .')                 # round 5's Banshees, on the kicks of 39 and 40
    E(40, 'm+:rideBeat . . . . . . n+1^')
    E(41, 't+2 . . . . . . n-1^')                         # the phrase head: a Tough runs in on the kick
    E(42, 'n-1 . . . . . . n0^:bsE')               # grown: the 4.5 goes up
    E(43, 'n+2 . . . . . . n+2^')
    E(44, 'n+2^ . . . . . . .')                           # the kick, before the car
    # ---- 45-48. The car jumps the lane: under it, then its crew; the carrier's drop on the 1 and the 3; shots on the
    # stabs 2.5 and 4.5; the shot on 48's last stab hands the hands in.
    E(45, '|L&_ . . . . . . n+1')
    bay(4, 46, 1, 'n-1')
    bay(4, 46, 3, 'n+1')
    E(46, '. . . . . . . n-2^')
    E(47, '. . . n+1 . . . n-1')
    E(48, '. . . n+2^ . . . n-2^')
    # ---- 49-52. The first break's BODY. LEAD: the kit (A-weighted 38 dB against the bass's 21): kick 1 and 3.5,
    # snare 2. CELL (two bars): `|C . s-- . . s++ . .` then `s-- . s++ . . |C . .`: a move on every kick and snare
    # but the 4 (0.17 s after the 3.5: too close), the hands alternating wide, a centre pillar on a kick between them.
    # The gun waits. ENDING: the fill's first snare to the gun, then round the pillar into the vault's hold.
    E(49, '|C . s-- . . s++ . .')
    E(50, 's-- . s++ . . |C . .')
    E(51, '|C . s-- . . s++ . .')
    E(52, 'n+1^ . . . |C . . .')                         # the fill: a shot on its first snare, then round the pillar

    # ================================================================ 4. THE VAULT AND THE BRIDGE (53-68)
    # ---- 53-60. LEAD: the theme at full level with no drums, in half notes. CELL (two bars): the HOLD and the
    # SWING, round 5's and the level's signature. The body leans one way on three beats of the first bar, the first
    # lean carrying a sentry up on the open side; on the 4 it swings across to a sentry in its face on the pillars'
    # side. The second bar: one Tough up on that side. Then the mirror. GROWS on the return (57-59). ENDING: a Brute
    # on the open side of the bridge's first hold, with air round him. (Round 8: the patient one in 58 is no longer Far.)
    c.section('Vault', c.bar(53))
    P(53, '|L&n+1^ |L |L n-1:bsE')
    P(54, '. . t-1^:stE .')
    P(55, '|R&n-1^ |R |R n+1:bsE')
    P(56, '. . t+1^:stE .')
    P(57, '|L&n+1^ |L&nN+1:bs |L n-1:bsE')              # grown: the hold carries a second, close, inside the lean
    P(58, '. n0^:bsN . . t-1^ nN-1:bsE . .', step=.5)       # grown: patience, the Tough, a shot on the bass's 3-and
    P(59, '|R&n-1^ |R |R nN+1:bsE')                     # (Near: the bridge is the only floor here, and the pillar hides the rest)
    c.foe(c.bar(60, 1.5), -1, 1, 'c', 'M', 'bs', dx=1.4)   # the Brute, in from the ledge the Tough before him stood on

    # ---- 61-68. LEAD: the theme over the bass riff, the bridge of light. CELL: the ROCK: three beats held one way, a
    # beat to cross, three held the other way. AXIS: kind (a bow in the third lean of 63-64; the centre pillar and a
    # deep duck as the section returns, 65). ENDING: a sentry on the shaft's ledge and one up, on the side the squeeze
    # leaves open; then the build's toms (68): down, and out.
    c.section('Light bridge', c.bar(61))
    pad(61, 1, -2)                                       # the rock carries one on a shaft ledge, open side
    pad(62, 1, 2)
    P(61, '|R |R |R .')
    P(62, '|L |L |L .')
    P(63, '|R |R |R&- .')
    P(64, '|L |L |L&- .')
    P(65, '|C . _ .')
    pad(66, 1, 2)                                        # (on the left the island's pillar of light stands in the way)
    P(67, '|L . |FL .')
    P(68, '. _ . . . |ER . .', step=.5)

    # ================================================================ 5. THE DROP, ON THE BRIDGE (69-85)
    # ---- 69-76. LEAD: the stabs (bass 1.5 2 2.5 3 4 4.5 in every bar measured; other 1.5 2.5 4.5) over the loudest
    # kick of the song. CELL: the gun on the stabs, up on the shaft ledges, 1.5 and 2.5 on one side, the 4.5 across.
    # The drop lands on a wall of three (69: the level's first of two Near enemies dead ahead). Round 5's encounters
    # where the reviews found them lost: 71 (a pair on the shaft's pads on the downbeat, a Tough over the shaft on the
    # 3), Banshees on 73's head, 75's Brute on the downbeat. No body: the loud first half belongs to the gun.
    c.section('The drop', c.bar(69))
    E(69, 'nN0:bsE&n-2^:stE&n+2^:stE . . . . . . .')    # the drop: a wall
    E(70, '. n-1^:bsE . n-2^ . . . .')
    pad(71, 1, -2)                                       # round 5's 71: a pair on the shaft's pads on the downbeat,
    pad(71, 1, 2)
    P(71, '. . t0^:stE .')                             # a Tough up over the shaft on the 3, one more on the snare
    E(72, '. . . . . . . n+1^')
    P(73, 'm-:rideBeat . m+:rideBeat .')                 # the phrase head: Banshees, one each side, on the 1 and the 3
    E(74, '. n+1^:bsE . . . . . n-1^')
    E(75, 'c+1^:stE . . . . . . .')                      # round 5's Brute up on the ledge on the downbeat, and air
    E(76, 'n-2^ . . . . . . .')
    # ---- 77-84. The drop's BODY. LEAD: the snare (77), then kick-snare-kick (78-80). Two leans on the snares; the
    # body run `s-- . s++ . . |C . .` twice; a last fist on 80's snare, the gun out on the last stab. Then the HOLD
    # with a bow in it (round 5's, 81-83). ENDING: the fill (down on its 3-and, out on its last tom), a bar of air (85).
    P(77, '. |L . |R&n-2^')                              # the second lean carries one up on its open side
    E(78, 's-- . s++ . . |C . .')                        # the kick, the snare, the kick
    E(79, 's-- . s++ . . |C . .')
    E(80, '. . s-- . . . . n-1^')                        # the snare, and the gun out on the last stab
    P(81, '. . |R&n-1^ . |R n-2^ |R .', step=.5)          # the hold: lean left on both snares, shots up on the left
    P(82, '. . |R . |R . |R&- .', step=.5)                # held, and the bow in it
    P(83, '. . |L . |L . |L&- .', step=.5)                # the mirror (nothing to shoot: the far gate is still shut)
    P(84, '. . . . . _ . |R', step=.5)                   # the fill: down on its 3-and, out on its last tom; 85 air

    # ================================================================ 6. THE HALL OF SENTINELS (86-100)
    # ---- LEAD: the break again, thinner, and the bass under it (measured 87-99: 1.5 in 13 bars of 13, 2.5 13, 4.5
    # 13, 3 12), the kit 9-13 dB over it. CELL: a bay opens on the 1.5, a sentry up on its side on the snare (4), and the
    # body sways toward them on the 4.5 (87, then the mirror, 88). Then the seam (89-91): the BODY on the drums,
    # snare, kick, round a centre pillar, round 5's sentry high in the middle on 91's downbeat. Then the gun alone on
    # the stabs (92-99): the bays (their sentinels fire first), the wall let down from the roof hatch on 95, a Brute
    # standing in the hall, the bays falling away. ENDING: the toms (100): a lean and a deep duck.
    c.section('Hall of sentinels', c.bar(86))
    volley(86, 2)                                        # two sentinels throw a beam across the lane: under it
    P(86, '. . . n-1')                                   # and up into a shot on the snare
    alcove(87, 1.5, -1)
    E(87, '. . . . . . n-2^ |R')                          # the bass's 4-and: sway toward the bay that opened
    alcove(88, 1.5, 1)
    E(88, '. . . . . . n+2^ |L')                          # and back, into the fists
    E(89, '. . s-- . . s++ . .')                          # the seam: the snare, the kick
    E(90, 's-- . s++ . . |C . .')                        # the kick, the snare, round the pillar on the kick
    E(91, 'n0^:stE . s-- . . s++ . n-1^')                   # round 5's sentry high in the middle on the downbeat
    alcove(92, 1.5, -1)                                  # the seam's answer: the stabs in the gun, a bay opening
    E(92, '. . . . . . . n+1^')
    alcove(93, 1.5, -1, 't')                             # the phrase head: a Tough out of a bay
    E(93, '. . . . . . . n+1^:stE')
    E(94, '. n+1:bsE . n+2^ . . . .')
    P(95, 'n-1:drop&n0:drop&n+1:drop . . .')             # a wall on beat 1, let down from the ceiling
    E(96, '. n-2^ . . . . . .')
    E(97, '. c-1:stE . . . . . .')                       # a Brute standing in the hall, waiting
    alcove(98, 1.5, -1)
    E(98, '. . . n+1^ . . . .')
    alcove(98, 4.5, 1)
    alcove(99, 1.5, -1)                                  # falling away
    P(100, '. |R . _')                                   # on its toms

    # ================================================================ 7. THE HUSH (101-108)
    # ---- The valley: no drums, no notes to shoot on, eleven seconds. One bow under the hologram's swell; the door
    # opens on the roll.
    c.section('Control room', c.bar(101))
    P(105, '|R&-')

    # ================================================================ 8. THE WALKER COMES (109-116)
    # ---- The song's biggest silence ends here (the hush, then the roll). LEAD: its footfalls (109: kicks on 1, 2
    # and 3 among the roll), the kick pairs (110: 1.25-2, 3.25-3.5), then the drumless build's notes (111: 3 4; 112:
    # 3 3.5 4 4.5; 113: 1 1.5 2.5 3 4 4.5). ONCE: three Far up on the ring, left to right, one on each footfall (the
    # level's only Far in a drum passage). Then a shot on the head of the build's notes, Middle and up (113: 1, 2.5,
    # 4). 114 holds nothing (the bar before the hit; a lean or a bow there hid 109's and 113's targets).
    # The hit (115): the level's one centred
    # fist, a shot either side after it (the hit's ring, and the kick that closes the bar); 116 holds its breath.
    c.section('The walker comes', c.bar(109))
    E(109, 'nF-2^:stE . nF0^:bsE . nF+2^:stE . . .')     # the walker's three footfalls
    E(110, '. n+1:bsE . n-1:bsE t-2:bs . . .')          # round 5's 110 on the kick pairs (1.25-2, 3), Middle and on the road
    E(111, '. . . . n-2^:bsE . . .')
    E(112, '. . . . t+1:bs . t-1:bs .')                  # round 5's 112 on the build's notes (3, 4), on the road
    E(113, 'n+1:bs . . . . . n+1^ .')
    # (114: nothing at all, the bar before the hit; a bow there hid 113's last target)
    at(115, 1, 's0')                                     # the hit: one fist, centred
    at(115, 2, 'n-2^:bsE')                               # its ring
    at(115, 4.75, 'n+2^:bsE')                            # and the kick that closes the bar; 116 holds its breath

    # ================================================================ 9. BESIDE THE WALKER (117-132)
    # ---- LEAD: its stomp: the kick back alone (117-118: 1 and 1.25, 3.25-3.75), then the snares join (2 and 4).
    # The bass rolls on every eighth here, so the drums are the figure. CELL: four fists on the kicks (1, 3.5), wide
    # and alternating; then kick, snare, kick as the snares join (119). Then its beam comes down on the right half:
    # the HOLD, the body tilted left for three bars (122-124, the lance inside the beam on 123), shots up on the left.
    # A Brute on the road with air; the fists again on the kicks (127-128), a shot on 127's snare; the beam across the
    # lane to duck, leaning; the toms.
    c.section('Beside the walker', c.bar(117))
    E(117, 's-- . . . . s++ . .')
    E(118, 's-- . . . . s++ . .')
    E(119, '|C . s-- . . s++ . n+2^')                       # the snares join (from 119): kick, snare, kick
    E(120, '. . . . n-1^:bsE . . .')                     # 120: a breath before the hold (a note on its 3)
    E(121, 'n-1 . . . . n-2 . .')                        # runners on the kicks; the guard's path stays clear
    P(122, '. . |R&n-2^ . |R . |R .', step=.5)            # the hold begins: lean left, a sentry up on the left
    lance(123, 1, 1)                                     # its beam comes down on the right half
    P(123, '. |R |R&n-2^ . |FR&n-2^ . |FR&n-1^ .')           # held, then squeezed further left, shooting up on the left
    P(125, '. c0 . . . . . n-1:bsE')
    at(125, 4.5, 'n+2^:bsE')                             # a Brute on the road, air, then up either side
    at(126, 2.5, 't+1:bs')                               # (round 5's Far Tough high on a bridge, brought down to the road)
    E(127, 's+ . n-1^ . . s- . .')
    E(128, 's+ . . . . s- . .')
    E(129, '. . . n-1:bsE . . . n-2^:stE')              # the notes on 2.5 and 4.5
    E(130, '. n+2^:stE . . . . . .')
    P(131, '|R . |R')
    beam(131, 3)                                         # the walker's beam across the lane: duck it, leaning
    P(132, '|L . . _ . |R . .', step=.5)                 # the toms; nobody in bar 132

    # ================================================================ 10. UNDER THE WALKER (133-140)
    # ---- LEAD: the stabs again (bass 1.5 2 2.5 3 4 4.5, 12-13 bars of 13), the kit over them. A wall at the drop
    # (a Tough Near in the middle, the level's second and last Near enemy dead ahead; two up on the ledges), its crew
    # out of the belly; the gun on the stabs off the centre, a runner out of the canyon's side (135-136); then the BODY
    # on the drums, kick-snare-kick round a centre pillar (137-138). ENDING: out from under, a Brute (139).
    c.section('Under the walker', c.bar(133))
    P(133, 'n-2^:stE&tN0:bs&n+2^:stE . . .')         # the last drop: a Near wall, a Tough in its middle (Near at
                                                         # column 2 stood 56 degrees off, outside the view)
    belly(133, 3, 'n+1')                                 # its crew drop out of the belly as it passes over
    belly(134, 1, 'n-1')
    belly(134, 3, 't-1')
    E(135, '. n-1:bsE . n-2 . . . .')             # Middle, off the centre; a runner out of the canyon's side
    E(136, '. n+1:bsE . n+2 . . . .')
    E(137, '|C . s-- . . s++ . .')                       # the body takes the drums: kick, snare, kick
    E(138, 's-- . s++ . . |C . n+1^')
    c.section('Out from under', c.bar(139))
    P(139, '. c-1:bs . .')
    E(140, '. . . n+2^:bsE . . . .')

    # ================================================================ 11. THE PEAK AND THE ESCAPE (141-164)
    # ---- 141-148. LEAD: the backbeat; the stabs over it (other: 4.5 in 7 bars of 8, 1.5 in 5). CELL (two bars):
    # the hold through the backbeat (pillars on 2, 3 and 4, one side), the gun up on the 1.5 and, after the pillars,
    # out wide on the kick (143: round 5's wide one) or the 4.5; the second bar held on all four beats with a
    # pop-in on the 2 on the open side. AXIS: width (the pillars step out, |L, |FR, |EL). ENDING: Banshees (147).
    E(141, '. n+2^ |L . |L . |L n+1^')
    E(142, '|L . |L&n+1:bs . |L . |L .')
    E(143, '. n-2^ |FR . |FR n-3^:bsE |FR .')
    E(144, '|FR . |FR&n-2^:bsE . |FR . |FR .')
    c.section('Escape', c.bar(145))
    E(145, '. n+2^ |EL . |EL . |EL n+1^:bsE')
    E(146, '|EL n+2^ |EL&n+1:bsE . |EL . |EL .')
    E(147, 'm-:rideBeat . . . m+:rideBeat . . .')
    E(148, '. . |L . |L . |L n+1^:bsE')
    # ---- 149-158. LEAD: the drums. Two leans with a shot across; the BODY on kick and snare (151-153), hands wide
    # and alternating, round a centre pillar; the gun out (154); Banshees; the dropship comes (157): the slalom on the
    # snares with a bow, a pair on the stabs.
    E(149, '. n+1:bsE . . . . . .')
    E(150, '|L . . . |R . . n+1^')                        # across the lean
    E(151, '|L . n+2^ . . s++ . .')                         # the fists on the drums: kick
    E(152, 's-- . s++ . . |C . .')                       # kick, snare, round the pillar on the kick
    E(153, '. . s-- . . s++ . n-1^')                         # snare, kick: the run's last pair
    E(154, '. n-2:bsE . . . . . n+1^:stE')           # the gun out
    E(155, 'm-:rideBeat . . . m+:rideBeat . . .')
    E(156, '. n+2^:bsE . . . . . .')
    P(157, '. |L . |R&-')
    E(158, '. n-1 . n+1 . . . .')
    # ---- 159-163. ENDING, once. The last arc as one wall of three on the downbeat; the vault's hold and swing quoted
    # once (160); then two bars of breath while the drums go on (both reviews: round 8 filled them); round 5's last
    # Brute far and high on the ring (163), then nothing.
    E(159, 't-2^:stE&n+1:bsE&n+2^:stE . . n+2:bs . . . .')
    P(160, '|L&n+2^ |L |L n-1:bsE')                     # the vault's hold and swing, once more
    # 161-162: the breath, while the drums go on
    at(163, 1, 'cF-2^')                                  # round 5's last Brute, far and high on the ring; then nothing
    return _finish(c)
