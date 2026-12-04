"""Ring Assault, round 5 (second pass): every passage follows ONE thing in the music with ONE cell, stated, repeated
and grown; the gun fed, the entries chosen for what they mean, the strikes taken from the drums.

Selected by GUNKATA_HALO_CHART=r5 (halo_chart.halo_chart); the level's default chart (round 4) is untouched. The world,
its set pieces and every staged arrival (carriers' bays, barricades, the hall's wall bays, the shaft's ledges, the
walker's belly, its beam and lance, the sentinels' volley, the roof hatch's wall on 95) are round 4's; what the player
does is rewritten.

The owner, playing round 4: "some of it felt kind of samey, some of it felt good, but not much". Measured: its dodges
came singly, its body moves were spread over every bar (64% in the busiest quarter of bars), 21% of its enemies ran
in. So here the body works in chains on a few of the song's moments (the drumless theme in the vault and on the
bridge of light, the drop's last eight, the walker, the peak), the gun carries long passages alone in between, and
the hush is a real valley. At 174 BPM a beat is 0.345 s: leans that change side are two beats apart or more, moves
that are two at once four beats apart, Toughs and Brutes two beats or more from any dodge, and the subdivisions go
to the aim.

Second pass (two reviews of round 5): the identity stays (Far, wide, raised shooting over held leans; the
hold-and-swing in the vault and at the peak is the level's signature, and no other level may use it). What changed:
  - the gun is fed: Far patient targets (`bsN`) seed the chant from bar 4, so the first shot is not 28 s in; walls
    on the moments with nothing to dodge (the strings' hit 21 and the first break 37: three on the beat and a fourth
    on the next half beat, four in view at once; the drop 69, the last drop 133, the last arc 159: three); Toughs
    for the weight; more shots on the hats' and the lead's off-beats in every gun passage. The build refuses more
    than three shooters on one beat or five inside 1.5 s (chartkit's crowding check), which at 174 BPM is the
    ceiling: five a 4.35 beats;
  - entries mean something: `stE` sentries standing on the ledges (seen as you come, firing early), `bsE` for the
    threat that answers first (the swing's target, the hall's bays, the peak's Near carriers), `bsN` for patience (the
    chant, the build before the walker's hit), drops from carriers and the walker, runners only where doorways let
    them run; plain `bs` is the exception;
  - strikes are singles taken from the drums (snare 2, kick 3-and; fists on the snares and the gun on the kicks in
    the hall), more of them centred, never both hands at once, and no bar of them repeated;
  - leans carry: the open side of every hold has someone on it now and then (a pillar hides its own side, so only
    holds can carry);
  - the vault's and the peak's cells grow instead of repeating verbatim;
  - the ending: the last arc as one wall of three, two Toughs out wide, two bars of silence while the drums go on,
    a Brute up on the ring, then nothing.

Pop-ins APPEAR on the beat they are written on (c.pop_lead = 0, decided 2026-12-03): the music's accent is the enemy
arriving, the shot follows a beat or so later. A lean carrying a pop-in reads: dodge, then shoot. What that taught
here (tools/check_sightlines.py): a pillar hides its own side of the lane from about five beats before it to a beat
after, so the only pop-ins that live inside a dodge passage are on the open side of a HOLD (pillars on one side,
every beat or two); alternating leans carry nothing. Hence the level's body figure: the hold, then the swing across.

Bars are 1-based, as tools/score_sheet.py counts them. The plan (notation per beat unless marked; A/B = a two-bar cell):

  bars     time   LEAD                                 VERB    CELL                                              AXIS              ENDING
  1-20     0 s    the chant's swells (no drums)        dodge   one lean or bow on each big swell's peak; a Far   depth             a deep bow on 18's swell; 19-20 empty
                                                               patient target on the chant's phrases
  21-36    28 s   the strings; carriers on the swells  shoot   a squad dropped, answered up on the ledges        kind, height      the arc on the ledges (33); two high as the flyer goes (35)
  37-44    50 s   the kick (1 and the 3-and)           shoot   `n-2 . . . . n-1 nF-2^^:stE .` (1/2), side turning what comes        the car's jump (45)
  45-48    61 s   the car, a carrier                   shoot   duck under the car, its crew dropped              -                 the shot on 48's last snare hands in
  49-52    66 s   the snare and the kick's 3-and       strike  `n . s0 . . s+ . .` (1/2): shot on the kick, fists on 2 and 3-and   width   the fill: shots out on its toms
  53-60    72 s   the theme's half notes (no drums)    fused   A `|L&n+1^ |L |L nN-1:bsE`  B `. . t-1^ .`, mirrored, grown   kind   a Brute up on the open side (60)
  61-68    83 s   the theme over the bass riff         dodge   `|R |R |R .` then the mirror (the rock)            kind (the bow)    |C and a deep duck (65); sentries; squeeze; the toms (68)
  69-76    94 s   the drop's kick                      shoot   a wall of three, then a staircase out and up      height, kind      a far Brute high over the shaft, air
  77-84    105 s  the drop's last eight: the snare     fused   lean, lean into guards; then the hold with a bow  what it carries    the fill (84), a bar of air (85)
  86-100   117 s  the break again: the bass's swell    shoot   a bay opens on the 2; sway on the 4-and toward it; fists on the snares, gun on the kicks (89-91)   side   the bays falling away
  101-108  138 s  the hush                             rest    nothing but one bow under the hologram's swell    -                 the door opens on the roll
  109-116  149 s  the walker's steps, the build        shoot   far shots on the lead's notes, rising; patience before the hit  height   one centred fist on the hit
  117-132  160 s  its stomp, its beam                  fused   fists on the kick; the HOLD under its beam (122-124); fists on the drums   width   the beam's duck, the toms
  133-140  182 s  the last drop, under the hull        shoot   a wall at the drop, a near rush, its crew out of the belly   range   a Near Brute (139), two far (140)
  141-148  193 s  eight identical drum bars            fused   A `n+2^ . |L . |L n+3^^ |L .`  B `. . |L&nN+1:bs . |L . |L .` (1/2), stepping out, grown   width   Banshees (147), the widest (148)
  149-164  204 s  the escape                           fused   staircase in, leans, fists with shots handed between, staircase out; the last arc as a wall   -   two bars of silence, the last Brute far and high; then nothing
"""
from ...chartkit import Chart
from ..halo_chart import SPEED, _finish, _kit, far


def chart(duration):
    c, P, bay, _cover, _alcove, _pad, belly, beam, volley, lance = _kit(duration)
    c.pop_lead = 0                                       # appear on the beat; the kit's spots read it live
    at = lambda bar, beat, tokens, **more: c.phrase(c.bar(bar, beat), far(tokens), **more)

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
    # ---- LEAD: the chant, no drums, quiet; it does not repeat, so the body mostly rests, and moves only on its big
    # swells (tools/song_gestures.py: 4@3.25, 9@3, 11@4.25, 13@3.75, 18@4), the body deepest on each peak. AXIS: depth
    # (a half pillar, a bow, an outer pillar, a lean with a bow in it, the deep bow). From the chant's entry (9) a Far
    # patient target (`bsN`: appears, never fires) stands up on the ring on the chant's phrases, two of them on the
    # open side of a lean: the gun is seeded, quietly, a preview of 21's wall. ENDING: the deep bow on 18's swell;
    # 19 and 20 empty for the strings.
    c.section('Crash site', 0)
    at(4, 3.25, '|R&nF-2^:bsN')                         # the swell; far off on the open side, one waits
    at(10, 1.75, 'nF-2^:bsN')                             # after the bow, somebody far up on the ring, waiting
    at(9, 3, '_')                                        # under the cruiser, on the big swell
    at(11, 4.25, '|EL&nF+2^:bsN')                        # the biggest swell of the chant; one on the open side
    at(12, 2.75, 'nF-1^^:bsN')
    at(13, 3.75, '|ER&-')                                # a lean with a bow in it
    at(14, 2, 'nF-2^:bsN')
    at(15, 1.5, 'nF0^^:bsN')                             # high over the lane
    at(16, 3, 'nF+2^:bsN')
    at(18, 1, 'nF-1^^:bsN')
    at(18, 3.75, '_')                                    # the swell: the deepest bow

    # ================================================================ 2. THE LANDING ZONE (21-36)
    # ---- LEAD: the strings, still no drums; the bass swells a beat in, every bar from 22 to 27. CELL: a carrier's
    # squad dropped on the swell, then answered up on the ledges by sentries standing there (`stE`: seen as you come,
    # firing early). AXIS: kind (drops, barricades, the turret's targets running out of the doorways, far perches).
    # The strings' hit (21) is the level's first wall: three up on the ledges and a fourth on its echo. ENDING: the arc
    # out on the ledges (33), two high on the right as the flyer goes (35). No body from 19 to 44: the gun's first
    # long passage (the bend round 36 is gone).
    c.section('Landing zone', c.bar(21))
    at(21, 1, 'n-2^:stE&nF+1^&n+2^:stE')                 # the strings' hit: three on the ledges and the ring,
    at(21, 1.5, 'nF-1^:bsE')                            # and a fourth on its echo: four in view at once
    bay(1, 22, 2.5, 'n-1')
    at(22, 4, 'tF+2^:stE')                               # answered up on the ledge
    bay(1, 23, 1, 'n+1')
    at(23, 2.5, 't-2^:stE')
    at(24, 2, 'n-2^:bsE')
    bay(2, 24, 4.5, 't+1')                               # the first carrier lifts away; a second is behind it
    bay(2, 25, 1, 't-1')
    at(25, 2.5, 'n+2^:stE')
    bay(2, 25, 4, 'n+1')
    cover(26, 1, -2)
    cover(26, 3, 2, seq='bsE')                           # two from behind barricades, under the carrier as it goes
    P(26, '. . . tF-2^:stE&nF+2^:stE')
    P(27, '. nF0^^:bsE . t-2 . . . n+2')                 # the turret's two targets, running out of the doorways
    at(28, 2.5, 't-1^:stE')
    P(29, 'n-1 t-2^:stE . t-1 n+1')                      # the third carrier's squad runs in from the left
    P(30, '. . . . nN0:bsE n+1^:bsE . . nF0^^:stE', step=.5)    # the first staircase: in, up, away
    cover(31, 1, 2)
    cover(31, 3, 1, 't')
    P(32, '. nF-1^:bsE . . tF+1^:stE . . .', step=.5)
    at(32, 4, 't-2^:stE')
    cover(33, 1, -2, seq='bsE')
    P(33, '. n-2^:bsE t-2^^ n+2^:bsE')   # the arc, out on the ledges, before the flyer crosses (34)
    at(35, 1.5, 'nF+1^^:bsE')                            # high on the right as the flyer goes
    at(35, 2.5, 't+2^^:stE')

    # ================================================================ 3. THE FIRST BREAK (37-52)
    # ---- 37-44. LEAD: the kick, on 1 and the and of 3 (the snare's 2 and 4 are the body's, later). The drop lands
    # on a wall of three far off and high and a fourth on the hat (37), then a sweep and the Banshees answered far (38-40). CELL (41-44): one
    # bar, a runner on the 1 out of a doorway and a second on the 3-and on the same side, and a sentry standing up on
    # that side on the 4, so the aim holds; the next bar the other side. AXIS: height (the 3-and goes up on 42-43).
    # No body: the gun learns the beat.
    c.section('First break', c.bar(37))
    P(37, 'tF-2^:stE&nF0^^:stE&tF+2^:stE . . . n-1 . t+1^ n+1')   # the drop: a wall of three far off, then a sweep
    at(37, 1.5, 'n+2^:bsE')                             # a fourth on the hat: four in view at once
    at(38, 2.5, 'tF-1^^:stE')
    P(39, 'm-:rideBeat . tF+1^^ n+1 m+:rideBeat . nF-2^^:bsN .')
    at(40, 3.5, 'n-2^:stE')
    P(41, 'n-2 . . . . . tF-1^^:stE .', step=.5)         # the kick cell, stated: a runner on the 1 and on the 3-and,
    c.foe(c.bar(41, 3.5), -1, 0, 'n', 'M', dz=2.5)         # the 3-and runs in 2.5 m deeper, clear of the 1's spot
    P(42, 'n+2 . . . . n+2^^:bsE t+2^:stE .', step=.5)      # the 1 runs in, out of a doorway; the 3-and up over him
    P(43, 'n-2 . . . . n-2^^:bsE . .', step=.5)      # the 3-and up high
    P(44, 'n+2^ . . .')        # (nothing on the left, nothing late: 45's bar)
    # ---- 45-48. The car jumps the lane: under it, then its crew; the carrier's drop; the shot on 48's last snare
    # hands the hands in.
    P(45, '|L&_ . . t+1')
    bay(4, 46, 1, 'n-1')
    bay(4, 46, 3, 'n+1')
    at(46, 4.5, 'tF-2^')
    P(47, '. . n+1 n-1 . t+2^^ . n-2^')               # (the far one before the vault gate, not in it)
    # ---- 49-52. LEAD: the snare on 2 and the kick on the 3-and. CELL: a shot on the bar's kick, a fist on the
    # snare and the other on the 3-and (half a metre out, centred, then wide). ENDING: the fill's toms (52), shots out
    # on the right, where the vault's first hold leaves the lane open. Nothing to dodge until 1.9 s after.
    P(49, 'n+1^:bsE . s0 . . s+ . .', step=.5)
    P(50, 'nN+1:bsE . s0 . . . . .', step=.5)
    P(51, 'nN-1:bsE . s-- . . s++ . .', step=.5)
    P(52, 'n+1^ . . . . nN+1:bsE . .', step=.5)     # the fill: shots out on its toms

    # ================================================================ 4. THE VAULT AND THE BRIDGE (53-68)
    # ---- 53-60. LEAD: the theme at full level with no drums, in half notes. CELL (two bars): the HOLD and the
    # SWING. The body leans one way on three beats of the first bar, the first lean carrying a sentry up on the open
    # side; on the 4 it swings across to a sentry in its face on the pillars' side, who fires first (`bsE`: a pillar
    # hides its own side from about five beats before it, so the swing lands only after the last one). The second
    # bar: one Tough up on that side, two beats clear of any dodge. Then the mirror. GROWS on the return (57-59): the
    # second lean carries a second, Near, inside the lean; the answer bar gains a patient one high in the middle and
    # a Near one on the bass's 3-and. ENDING: a Brute on the open side of the bridge's first hold, with air round him.
    c.section('Vault', c.bar(53))
    P(53, '|L&n+1^ |L |L nN-1:bsE')
    P(54, '. . t-1^:stE .')
    P(55, '|R&n-1^ |R |R nN+1:bsE')
    P(56, '. . t+1^:stE .')
    P(57, '|L&n+1^ |L&nN+1:bs |L nN-1:bsE')              # grown: the hold carries a second, close, inside the lean
    P(58, '. nF0^^:bsN . . t-1^ nN-1:bsE . .', step=.5)      # grown: patience, the Tough, a shot on the bass's 3-and
    P(59, '|R&n-1^ |R |R nN+1:bsE')
    c.foe(c.bar(60, 1.5), -1, 1, 'c', 'M', 'bs', dx=1.4)   # the Brute, in from the ledge the Tough before him stood on

    # ---- 61-68. LEAD: the theme over the bass riff (61-64, its eighths the pulse), the bridge of light. CELL: the
    # ROCK: three beats held one way, a beat to cross, three held the other way; nobody to shoot (the bridge is the
    # lane and nothing more). AXIS: kind (a bow in the third lean of 63-64; the centre pillar and a deep duck as the
    # section returns, 65). ENDING: the music thins (66-67): a sentry on the shaft's ledge and one up, on the side
    # the squeeze leaves open; then the build's toms (68): down, and out.
    c.section('Light bridge', c.bar(61))
    pad(61, 1, -2)                                       # the rock carries one on a shaft ledge, open side
    pad(62, 1, 2)
    P(61, '|R |R |R .')
    P(62, '|L |L |L .')
    P(63, '|R |R |R&- .')
    P(64, '|L |L |L&- .')
    P(65, '|C . _ .')
    pad(66, 1, 2)                                        # (on the left the island's pillar of light stands in the way)
    P(66, '. . n+1^ .')
    P(67, '|L . |FL .')
    P(68, '. _ . . . |ER . .', step=.5)

    # ================================================================ 5. THE DROP, ON THE BRIDGE (69-85)
    # ---- 69-76. LEAD: the kick of the loudest sixteen bars, the hats on the 1-and and the 3. CELL (two bars): a
    # staircase out and up, left then right, shots on the hats between. The drop itself lands on a wall of three and one on the hat.
    # AXIS: kind and height (sentries standing on the shaft's ledges, Banshees answered far, a far Brute over the
    # shaft). No body: the loud first half belongs to the gun.
    c.section('The drop', c.bar(69))
    P(69, 'nN0:bsE&nF-2^^:stE&nF+2^^:stE n-1^:bsE . . tF-2^:bsE . . .', step=.5)   # the drop: a wall, one more on the hat
    P(70, '. nF+1^^:bsE . . tF+2^^:stE . t+2^ .', step=.5)
    pad(71, 1, -2)
    pad(71, 1, 2)
    P(71, '. . t0^^:stE n0^ . . n-1^:bsE&n+1^ .')
    at(72, 1.5, 'tF-1^:stE')
    P(73, 'm-:rideBeat tF-1^:stE . tF+1^:stE m+:rideBeat nF0^^:bsE . nF-1^^:bsN')
    P(75, 'cF+1^^:stE . . . nF-2^ . . .')                     # a far Brute high over the shaft, and air: the singing
    at(75, 3.5, 'nF+2^^:bsN')                            # (the sentinel escort keeps pace on the right)
    # ---- 77-84. LEAD: the snare of the drop's last eight. The climax figure in its simple form: two leans on the
    # snares into a guard on the open side, fists on the drums with a shot handed between, the staircase out. Then the
    # HOLD with a bow in it, the level's closing gesture: held one way, the first lean carrying a sentry on the open
    # side, a second up there on the 3-and; held again, its first lean carrying one in your face, the bow on the 4;
    # the mirror (nothing to shoot: the far gate is still shut). ENDING: the fill (down on its 3-and, out on its last
    # tom), a whole bar of air (85).
    P(77, '. |L . |R')
    P(78, '|R&s-- . nF+1^^ s+ . s0 . s-')
    P(80, 'n-1^:bsE . n-2^^ . . . . .', step=.5)        # the staircase out
    P(81, '. . |R&n-1^ . |R n-2^^ |R .', step=.5)          # the hold: lean left on both snares, shots up on the left
    P(82, '. . |R . |R . |R&- .', step=.5)                # held, and the bow in it
    P(83, '. . |L . |L . |L&- .', step=.5)                # the mirror (nothing to shoot: the far gate is still shut)
    P(84, '. . . . . _ . |R', step=.5)                   # the fill: down on its 3-and, out on its last tom; 85 air

    # ================================================================ 6. THE HALL OF SENTINELS (86-100)
    # ---- LEAD: the break again, thinner, and the bass's swell on the 4-and of every bar (tools/song_gestures.py,
    # 86-96). CELL: a bay opens on the 2, a sentry up on its side on the 4, and the body sways toward them on the
    # swell (87, then the mirror, 88): sway, shoot. Then the seam (89-91): the gun on the kicks, a fist on the
    # snares, centred more often than not. Then the gun alone (92-99): the bays again (their sentinels fire first),
    # Banshees answered far, the wall let down from the roof hatch on 95, a Brute standing in the hall, the bays
    # falling away. ENDING: the toms (100): a lean and a deep duck.
    c.section('Hall of sentinels', c.bar(86))
    volley(86, 2)                                        # two sentinels throw a beam across the lane: under it
    P(86, '. . . n-1')                                   # and up into a shot
    alcove(87, 2, -1)
    P(87, '. . . . . . n-2^ |R', step=.5)                 # the bass's swell on the 4-and: sway toward the bay that opened
    alcove(88, 2, 1)
    P(88, '. . . . . . n+2^ |L', step=.5)                 # and back, into the punch
    P(89, 'n-1^:bsE . s++ . . . s0 .', step=.5)          # the gun on the kick, fists on the snares
    P(90, '. . s0 . . n+2^:bsE . .', step=.5)
    P(91, 'nF0^^:stE . s0 . . . s- .', step=.5)
    at(92, 1, 'tF+1^^:stE')
    alcove(92, 2, -1, 't')
    at(92, 3.5, 'n-1^:bsE')
    alcove(92, 4, 1)
    P(93, 'm-:rideBeat . tF+1^ t+1^ m+:rideBeat . tF-1^:stE .')
    P(95, 'n-1:drop&n0:drop&n+1:drop . . . . . t-1 t+2^:stE')   # a wall on beat 1, let down from the ceiling
    at(95, 3, 'tF+2^^:stE')
    P(97, '. c-1:stE . . . . . .')                       # a Brute standing in the hall, waiting
    P(98, 't+1 . nF0^^:stE')
    alcove(98, 2, -1)
    alcove(98, 4, 1)
    alcove(99, 1, -1, 't')                               # falling away
    at(99, 3, 'nF-1^^:bsN')
    P(100, '. |R . _')                                   # on its toms

    # ================================================================ 7. THE HUSH (101-108)
    # ---- The valley: no drums, no notes to shoot on, eleven seconds. One bow under the hologram's swell; the door
    # opens on the roll.
    c.section('Control room', c.bar(101))
    P(105, '|R&-')

    # ================================================================ 8. THE WALKER COMES (109-116)
    # ---- LEAD: its footfalls, then the drumless build's notes, then the hit. The gun alone: far shots on the lead's
    # notes (109: 1.25, 2.75; 110: 1.5, 2.5, 3), rising on the build's eighths; on its last bar three far up on the ring
    # who wait (patience before the hit); one centred fist on the hit, shots either side after it; 116 holds its
    # breath.
    c.section('The walker comes', c.bar(109))
    at(109, 1.25, 'nF-1^^:stE')
    at(109, 2.75, 'nF-2^:bsE')
    at(110, 1.5, 'nF+1^^:bsE')
    at(110, 3, 'tF-2^')
    at(110, 2.5, 'nF0^^:bsE')
    P(111, '. . nF+2^:bsE nF-2^:bsE . . tF+1^ tF-1^^:stE')
    at(111, 1.5, 'tF0^^:stE')
    P(113, '. . tF0^ n-2^')
    P(114, 'nF-2^:bsN . nF+1^^:bsN . nF0^^:bsN . . .', step=.5)
    P(115, 's0 . n+2^:bsE n-2^:bsE')                     # the hit: one fist, centred; 116 holds its breath

    # ================================================================ 9. BESIDE THE WALKER (117-132)
    # ---- LEAD: its stomp (the kick back alone, on 1 and the 3-and; then the snares): fists on the kick, a shot
    # handed between. Then its beam comes down on the right half: the HOLD, the body tilted left for three bars
    # (122-124, eight pillars and the lance that rises inside the beam on 123), shots up on the left where it leans,
    # one in its face, squeezed further out at the end. A Brute on the road with air; fists on the drums with a shot
    # on each 1; the beam across the lane to duck, leaning; the toms.
    c.section('Beside the walker', c.bar(117))
    P(117, 's0 . . . . s- . .', step=.5)
    P(118, 's0 . . . tF-2^:stE . tF+1^^:stE .', step=.5)
    P(119, '. t+2:bsE . t-2^:stE')                       # 120: a breath before the hold
    P(121, 'n-1 . . . . n-2 . .', step=.5)               # the guard's path stays clear for 1.9 s: shots only
    at(121, 2, 'tF-1^^:stE')
    P(122, '. . |R&n-2^ . |R . |R .', step=.5)   # the hold begins: lean left, a sentry up on the left
    lance(123, 1, 1)                                     # its beam comes down on the right half
    P(123, '. |R |R&n-2^ . |FR&n-2^^ . |FR&n-1^ .')          # held, then squeezed further left, shooting up on the left
    P(125, '. c0 . . . . . nF-2^:bsE')
    at(125, 4.5, 'n+2^:bsE')                     # a Brute on the road, air, then up either side
    # The Tough high over the middle: 6.5 m nearer and 1 m right of where its phrase offset put him (dx -.5, dz 1.3), so
    # he stands on a bridge of the builders short of where the walker crosses the lane (no bridge may cross the route
    # under its hull), and the flyer that has just overtaken (RingFlyer4) does not cover him on his beat.
    c.foe(c.bar(126, 2.5), 0, 2, 't', 'F', 'stE', dx=.5, dz=-5.2)
    P(127, 'n-1^:bsE . s0 . . . s-- .', step=.5)
    P(128, '. . s0 . . s++ . .', step=.5)
    P(129, 'tF-2^:stE . nN-1:bsE . . . n-2^ .', step=.5)
    P(130, '. t-2^:stE . . . . . .', step=.5)
    P(131, '|R . |R')
    beam(131, 3)                                         # the walker's beam across the lane: duck it, leaning
    P(132, '|L . . _ . |R . .', step=.5)                 # the toms; nobody in bar 132

    # ================================================================ 10. UNDER THE WALKER (133-140)
    # ---- LEAD: the last drop's kick. SHOOT, close and on the floor: a wall at the drop (a Near pair, two far up on
    # the ring), its crew out of the belly, a near rush under the hull; out from under, a Near Brute alone and two far.
    c.section('Under the walker', c.bar(133))
    P(133, 'nN-2:bsE&nN0:bs&nN+2:bsE . . . . t0:rbs . .')
    belly(133, 3, 'n+1')                                 # its crew drop out of the belly as it passes over (a drop
    belly(134, 1, 'n-1')                                 # appears on its beat now, so two beats before round 4's,
    belly(134, 3, 't-1')                                 # to land where they did, under the hull)
    P(135, '. . n+1:rbs . . . nN0:bsE .')
    at(135, 1.5, 'tF0^^:stE')
    at(136, 1.5, 'n0')
    at(136, 4.5, 'nF+1^^:bsE')
    P(137, 'tN+1:early . tN-1:early . . nN-1 . .')
    at(138, 1.5, 'nN0:bsE')
    at(138, 3.5, 'tF+2^^:stE')
    c.section('Out from under', c.bar(139))
    P(139, 'cN-1 . . .')
    P(140, '. . . . . nF+2^^:bsE . .', step=.5)
    at(139, 4.5, 'tF-2^:stE')

    # ================================================================ 11. THE PEAK AND THE ESCAPE (141-164)
    # ---- 141-148. LEAD: eight identical drum bars (K.h.S.h.h.K.S.h.). CELL (two bars): the hold through the
    # backbeat (pillars on 2, 3 and 4, one side), the gun on the kicks on the open side: up on the 1, out on the
    # widest ledge on the 3-and; the second bar the first pillar carries a Near pop-in on the open side and the
    # 3-and rests (anything there stands behind the next bar's first pillar). Then the mirror. AXIS: width (the
    # pillars step out, |L, |FR, |EL, the shots to column 3) and what the hold carries (the Near ones fire first from
    # 144; 146 carries two). ENDING: Banshees (147), then the widest: the cell with the 1 doubled and a carrier.
    P(141, 'n+2^ . |L . |L n+3^^ |L .', step=.5)
    P(142, '|L . |L&nN+1:bs . |L . |L .', step=.5)
    P(143, 'n-2 . |FR . |FR n-3^^:bsE |FR .', step=.5)
    P(144, '|FR . |FR&nN-1:bsE . |FR . |FR .', step=.5)
    c.section('Escape', c.bar(145))
    P(145, 'n+2 . |EL&nN0:bsE . |EL n+3^^:bsE |EL .', step=.5)
    P(146, '|EL . |EL&nN+1:bsE . |EL&nF+2^^:bsN . |EL .', step=.5)
    P(147, 'm-:rideBeat . . . m+:rideBeat . tF+2^ .', step=.5)
    P(148, 'n+2^ . |L . |L n+3^^:bsE |L&nN+1:bsE .', step=.5)
    # ---- 149-156. The climax figure developed: a staircase in, three leans (the last before the first guard), a
    # fist on each snare with shots handed between on the kicks, the staircase out; Banshees and the last far shots.
    P(149, 'nN+2:bsE t+1 n+2^^:stE . |L . |R . |L')
    P(151, '. s++ . s0 n-1^:bsE s- . s0')
    P(153, '. s0 . . . nN-2:bsE t0^ tF-1^^:bsE')
    at(153, 1, 'tF+1^^:stE')
    P(155, 'm-:rideBeat . . . m+:rideBeat . t+2^^ .', step=.5)
    at(156, 1.5, 'nF+2^^:bsE')
    # ---- 157-164. The dropship comes: the slalom on the snares with a bow, a pair; the last arc as ONE wall of
    # three on the downbeat, two Toughs out wide; two bars of silence while the drums go on; the last Brute far and
    # high on the ring; then nothing.
    P(157, '. |L . |R&- . t-1&n+1 . .')
    P(159, 'n-2^:stE&nN0:bsE&n+2^:stE . tF-2^:bsE t+2^:bsE')
    P(163, 'cF-2^ . . .')                                # the last Brute, after silence; then nothing
    return _finish(c)
