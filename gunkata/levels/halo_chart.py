"""The chart of Ring Assault, and where its places are.

John B's drum and bass version of the theme, 174 BPM, on the half-time backbeat: kick on 1 and 3-and, snare on 2
and 4. Every enemy arrives through something the world stages: out of a carrier's bays, from behind an energy
barricade, on a hovering pad, out of a wall bay, down from the walker's belly. The helpers below record where and
when, and the stage reads them.

Identity: high and far. The player is a marksman on a ring world, shooting up and out at enemies on hovering pads
and far ledges in long unbroken passages, one cue a beat at most (never a half-beat stream at this tempo). Palette:
  - far perches (`nF-2^`), Far written through FAR below, so one switch can bring them all to Middle a row higher;
  - staircases (`nN+2 n+1^ nF0^^`: in, up and away) and arcs of pads over the lane (`n-2^ n-1^^ . n+1^^ n+2^`);
  - Banshee passes answered by a far perch on the other side (`m-:rideBeat . nF+2^`);
  - dodge passages of their own: slaloms two beats apart, squeezes (`|L . |FL . |EL`), squats on the swells, and
    duck-shots (a squat, then a runner pair);
  - strikes in a few blocks only, each a run on the drums with the hands in turn: the gate's backbeat and fill
    (49-52), wide guards in the sentinels' hall (89-91), the walker's kick roll (109-110), its stomp (117-120) and
    a cross-body run under its legs (127-129, s+ and s--); and two short mixed passages, the climax
    figure: a slalom into a run of guards into a staircase, first simply on the bridge (77-80), then developed at
    the climax of the escape (149-153). Both hands on the walker's hit (115) and on the last kick (164).
Each passage is given one verb; a returning section keeps its verb and changes the figure.
"""
import re

from ..chartkit import Chart

BPM, OFFSET = 174, 0.077
SPEED = 3.0
# The range of every far perch. Far stands 24 m off, past the fog the headset was fitted to (about 15 m): if a take
# reports smudges, 'M' brings every far perch to Middle one row higher (capped at two), keeping the height.
FAR = 'F'

# What tools/listen.py heard (separated drums), in bars (1-based) of four beats, 1.379 s each:
#   1-20    0.1 s   a chant, no drums, quiet; it swells on bars 9 and 18
#   21-36   27.7 s  the strings enter 8 dB up on one kick, and climb; still no drums (a kick on 29)
#   37-51   49.7 s  the first break: kick on 1, snare on 2, kick on 3-and, snare on 4
#   52      70.4 s  a snare fill
#   53-66   71.8 s  the theme at full level with no drums at all
#   67-68   91.1 s  snares build
#   69-84   93.9 s  the drop: the loudest sixteen bars; 84 is a fill
#   85      115.9 s the drums stop for a bar
#   86-100  117.3 s the break again, thinner, falling away over the last two bars
#   101-108 138.0 s a hush; one swell on 105
#   109-110 149.0 s a roll of kicks; 111-114 a drumless build
#   115     157.3 s one hit, 5 dB up; 116 holds its breath
#   117-130 160.1 s the break returns (117-118 kick only, on 1 and 3-and)
#   131-132 179.4 s two bars without the kick
#   133-164 182.1 s the last drop, thirty-two bars, fading from 158; the last kick is in 164
BARS = {'strings': 21, 'break': 37, 'fill': 52, 'vault': 53, 'bridge': 61, 'drop': 69, 'stop': 85, 'hall': 86,
        'hush': 101, 'swell': 105, 'roll': 109, 'hit': 115, 'return': 117, 'turn': 131, 'last': 133, 'out': 139,
        'escape': 145, 'lift': 157, 'fade': 158, 'end': 165}
# Where the strikes are: the level's punch sequences, and nowhere else.
STRIKE_BARS = {49, 50, 51, 52, 78, 79, 89, 90, 91, 109, 110, 115, 117, 118, 119, 120, 127, 128, 129,
               151, 152, 153, 164}


def far(tokens):
    """Phrase tokens with every Far perch at the range FAR says (see FAR)."""
    if FAR == 'F':
        return tokens
    return re.sub(r'(?<![A-Za-z|])([ntc])F([+-]?\d)(\^*)',
                  lambda m: f'{m[1]}{m[2]}{"^" * min(2, len(m[3]) + 1)}', tokens)


def halo_chart(duration):
    c = Chart(BPM, OFFSET, duration)
    c.bays = {}            # carrier number -> [(seconds a passenger appears, x, z)]: they drop out of its bays
    c.covers = []          # (seconds, x, z): somebody steps out from behind an energy barricade
    c.alcoves = []         # (seconds, side, z): somebody steps out of a wall bay in the hall
    c.belly = []           # (seconds, x, z): somebody drops out of the walker as it stands over the lane
    c.pads = []            # (x, y, z): hovering pads at or below the level of the bridge
    c.beams = []           # seconds of the bars that rise inside the walker's beam
    c.lances = []          # (seconds, x): pillars that rise inside a beam the walker plants in the lane
    c.volleys = []         # seconds of the bars that rise inside a beam the hall's sentinels hold
    P = lambda bar, tokens, **more: c.phrase(c.bar(bar), far(tokens), **more)

    def spot(shot, col, dist=12.0):
        appears = c.time(shot - c.pop_lead)
        return appears, col * 3.0, appears * SPEED + dist

    def bay(ship, bar, beat, token):
        """Somebody who drops out of carrier `ship`'s bays: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', 'drop')
        c.bays.setdefault(ship, []).append(spot(shot, col))

    def cover(bar, beat, col, kind='n'):
        """Somebody who steps out from behind an energy barricade: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        c.foe(shot, col, 0, kind, 'M', 'bs')
        c.covers.append(spot(shot, col))

    def alcove(bar, beat, side, kind='n'):
        """Somebody who steps out of a wall bay of the hall, in column 2: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        c.foe(shot, 2 * side, 0, kind, 'M', 'bs')
        appears, _, z = spot(shot, 2 * side)
        c.alcoves.append((appears, side, z))

    def pad(bar, beat, col, kind='n', down=0.0):
        """Somebody on a hovering pad beside the bridge, level with it or `down` metres below: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        c.foe(shot, col, 0, kind, 'M', 'bs', dy=-down)
        appears, x, z = spot(shot, col)
        c.pads.append((x, -down, z))

    def belly(bar, beat, token):
        """Somebody who drops out of the walker while it stands over the lane: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', 'drop')
        c.belly.append(spot(shot, col))

    def beam(bar, beat):
        """A bar that rises inside the walker's beam: duck it."""
        c.rising(c.bar(bar, beat))
        c.beams.append(c.time(c.bar(bar, beat)))

    def volley(bar, beat):
        """A bar that rises inside the beam two sentinels hold across the hall: duck it."""
        c.rising(c.bar(bar, beat))
        c.volleys.append(c.time(c.bar(bar, beat)))

    def lance(bar, beat, side):
        """A pillar that rises inside a beam the walker plants on one half of the lane: lean away from it."""
        c.rising(c.bar(bar, beat), 'Sidestep', x=side * .375)
        c.lances.append((c.time(c.bar(bar, beat)), side * .375))

    # ---- 1. The crash site. DODGE. A chant, no drums, nobody to shoot: the level's slalom, two beats apart, a
    # squeeze, and a squat on each swell, while lifeboats come down (3, 7, 10 b3), the cruiser passes overhead (bar 9)
    # and a dropship lands its squad (bar 16).
    c.section('Crash site', 0)
    P(1, '. . |L . |R . _ .')                        # on the opening kicks
    P(3, '|R . |FR . |ER . |L .')                        # away from the first lifeboat as it lands on the right
    P(5, '|L . |FL . |R . . . |L . |R . _ . . .')      # 7 b1: the second lifeboat
    P(9, '_ . |R . |L . |R .')                        # under the cruiser's shadow; 10 b3 the third lifeboat
    P(11, '|L . |FR . |R . |L . |R . _ . . . . .')     # a slalom two beats apart
    P(14, '_ . |R . |L . |FL . |EL . |R . . . . .')    # the dropship comes over low: squeezed out to the right
    P(17, '|R . |L . _ . |L . |R . |L . |R . . .')             # the swell on 18; bar 20 is empty: the strings come in 8 dB up

    # ---- 2. The landing zone. SHOOT. Strings, still no drums: a carrier lets its squad drop; sentries on pads and
    # the first far perches answer the turret's targets; the first staircase and the first arc. No footwork.
    c.section('Landing zone', c.bar(21))
    P(21, 'n-2^&n+2^')                                          # the strings' hit: a pair on pads either side
    bay(1, 22, 2.5, 'n-1')
    bay(1, 23, 1, 'n+1')
    bay(2, 24, 4.5, 't+1')                                      # the first carrier lifts away; a second is behind it
    bay(2, 25, 1, 'n-1')
    bay(2, 25, 4, 'n+1')
    cover(26, 1, -2)
    cover(26, 3, 2)                                             # two from behind barricades, under the carrier as it goes
    P(26, '. . . tF-2^&nF+2^')                                  # far perches between the barricades and the turret's
    P(27, '. . . t0^ . . . n+1^')                               # two targets
    P(29, 'n-1 n-2 . t-1 n+1')                                  # the third carrier's squad runs in from the left; then
    P(30, '. . . . nN+2 n+1^ . . nF0^^', step=.5)               # the first staircase, on the strings' notes: in, up, away
    cover(31, 1, 2)
    cover(31, 3, 1, 't')                                        # two step out from behind barricades on the right
    P(32, '. nF-1^ . . . . tF+1^ .', step=.5)
    cover(33, 1, -2)
    P(33, '. . . nF+2^^')
    P(36, '_')                                                  # under the riser
    P(34, 'n+2^ n+1^^ . n-1^ n-2^ . . .')                      # an arc over the lane; bar 36 holds no enemy

    # ---- 3. The first break. SHOOT: an arc of three far off on the drop, Banshee passes answered far on the other
    # side, call and response a row up, a duck-shot under the car's jump. Then the gate fill is a PUNCH sequence.
    c.section('First break', c.bar(37))
    P(37, 'nF-2^&tF0^^&nF+2^ . . . n-1 . n0^ n+1')              # the drop: an arc of three far off, then a sweep
    P(39, 'm-:rideBeat . nF+1^^ . m+:rideBeat . nF-1^^ .')
    P(41, 'n-1^ n-2^ . n-2^^ n+1^ n+2^ . n+2^^')                # call and response, stepping out and up
    P(43, 'tF-1^^ . . t+2^')                                    # nothing on the left floor: the car's crowd is there
    P(44, '. . . nF+1^', step=.5)
    P(45, '_ . . t+1')                                          # the car jumps the lane: under it, then a duck-shot
    bay(4, 46, 1, 'n-1')
    bay(4, 46, 3, 'n+1')
    P(47, 'nF+1^ . nF-2^ . . t+2^ . n-2^')                      # the last Far the vault gate allows; then the PUNCH
    # sequence in front of the gate: guards
    P(49, '. s- . s+')
    P(50, '. . s- . . . s+ . . . s- . . s+ . .', step=.5)      # on the backbeat's snares, the hands in turn, into the
    P(52, 's- . . . . . . . . . s+ . . . s- .', step=.25)     # fill's snares

    # ---- 4. The vault. SHOOT. The theme at full level with no drums: monitors drifting down the corridor in pairs,
    # sentries on pads, a Brute with air after him. Corridor: columns -1 to 1, raised at ^ only.
    c.section('Vault', c.bar(53))
    P(53, '. . n-1^&n+1^ . b-1^ . b+1^ .')
    P(55, 'n-1^&n+1^ . b+1 . t0^ . . n+1:bs')
    P(57, 'b0^ . b-1^ . . . n0^ .')
    P(59, 'c0^ . . . . . n+1^ .')
    # The wall falls away and a bridge of light runs out across the shaft (bar 61). DODGE: the slalom two beats apart
    # (pop-ins appear two beats early, so a sentry inside it would appear behind the next pillar); sentries on pads
    # either side once the lane is clear; then a squeeze.
    c.section('Light bridge', c.bar(61))
    P(61, '|L . |R . |L . |R . |L . |R . _ . . .')             # six leans two beats apart, a squat on 64
    pad(64, 4, 2)                                               # up out of the squat
    pad(65, 1, -2)
    pad(65, 3, 2)
    pad(66, 1, -2, 't')
    pad(66, 3, 2)                                               # sentries on pads either side, in the open
    P(67, '|L . |FL . |EL . _ .')                               # squeezed out to the right, a squat; nobody in 68

    # ---- 5. The drop, on the bridge. SHOOT, the loudest sixteen bars: staircases, a symmetric pair on pads, Banshees
    # answered far, a far Brute over the shaft, a pair below the bridge's edge; the climax figure in its simple form
    # (two leans into a run of four guards, 77-79); the staircase mirrored (Middle: the far door's frame hides Far
    # from bar 80 on); a dodge fill into the stop.
    c.section('The drop', c.bar(69))
    P(69, 'nN0 n-1^ tF-2^^ . . n+1^ tF+2^^ .')                  # staircase left, then right
    pad(71, 1, -2)
    pad(71, 1, 2)
    P(71, '. . t0^ . tF-1^&tF+1^ . n-1^&n+1^ .')                # a Tough, then pairs far and near
    P(73, 'm-:rideBeat . . nF+1^ m+:rideBeat . . nF-1^')
    P(75, 'cF0^^ . . . . . . .')                                # a far Brute high over the shaft, and air (the singing)
    P(76, 'n-1^&n+1^')
    pad(76, 3, -2, down=2.0)
    pad(76, 3, 2, down=2.0)                                     # a pair below the bridge's edge
    P(77, '|L . |R .')                                          # dodge, dodge...
    P(78, '. s- . s+ . s- . s+')                                # ...four guards on the snares, the hands in turn...
    P(80, 'nN0 n+1^ n+2^^ .')                                   # ...and the staircase mirrored
    P(81, 'm+:rideBeat . . n-2^ m-:rideBeat n+2^^ |R .')         # the Banshees' answer mirrored
    P(83, '|L . |R . |L . |R _ |L . |R .')                                # the fill: footwork into the stop
    #   bar 85: the drums stop; the far door has parted

    # ---- 6. The hall beyond. SHOOT: the break again, thinner. A duck-shot under the sentinels' beam, alcoves in call
    # and response, far perches down the hall, Banshees, the roof-hatch wall, a lone heavy. Raised at ^ only.
    c.section('Hall of sentinels', c.bar(86))
    volley(86, 2)                                               # two sentinels throw a beam across the lane: under it
    P(86, '. . n-1&n+1 .')                                      # and up into a pair
    P(87, 'n-1^ . . . n+1^ . . .')
    alcove(87, 2, -1)
    alcove(88, 2, 1)
    P(89, '. s-- . s++ . s-- . s++')                            # PUNCH: the sentinels' hall, wide guards on the snares
    P(91, '. s--')
    alcove(92, 1, -1, 't')
    alcove(92, 4, 1)                                            # and out of the bays again
    P(93, 'm-:rideBeat . nF+1^ . m+:rideBeat . nF-1^ .')
    P(95, 'n-1:drop&n0:drop&n+1:drop . . . . . t-2^ t+2^')    # a wall on beat 1, let down from the ceiling
    P(97, 'c-1 . . . . . . .')
    P(98, 'n+1^')
    alcove(98, 2, -1)
    alcove(98, 4, 1)
    alcove(99, 1, -1, 't')                                      # falling away
    P(100, '|R . |L .')

    # ---- 7. The hush, in the control room. DODGE: slow footwork, through the hologram of the ring on its one swell.
    c.section('Control room', c.bar(101))
    P(101, '|R . |L . _ . |R . |L . . .')
    P(103, '. . |R . . . . .')
    P(106, '|L . . . |R . |L . _ . . .')                         # bar 108 is empty: the door opens on the roll, 5 dB up

    # ---- 8. Out into the snow. PUNCH: the walker's footfalls are the roll's kicks, hands taking turns. Then SHOOT
    # far up on the build's notes as it looms, and both hands on the hit.
    c.section('The walker comes', c.bar(109))
    P(109, 's- . . . . . . s+ . . . . . . s- .', step=.25)      # K..KKK.KK.KK.KKK: five guards on its kicks, the hands
    P(110, '. . . . s+ . . . . . s- . . . . .', step=.25)       # .KKKK....KK.....  in turn, 1.75 and 1.5 beats apart
    P(111, '. . nF+2^ nF-2^ . . tF+1^^ tF-1^^')                 # rising on the build's notes
    P(113, 't0^ . n+2^ n-2^')                                   # bar 114 holds no enemy
    P(115, 's-&s+ . . .')                                       # the hit; bar 116 holds its breath

    # ---- 9. Beside the walker. PUNCH on its stomp (a centred guard on the kick after the silent bar, then a run on the
    # snares as they come back, the hands in turn), SHOOT its crew, DODGE its lance (a squeeze to the left, shooting
    # up on the left), SHOOT, duck its beam. A guard's hand comes round again only after 3.5 beats or more: at this
    # tempo a guard a beat or three behind another on the same side runs in hidden behind it.
    # No Far and no ^^ from bar 126 to 138: the walker stands astride the lane ahead.
    c.section('Beside the walker', c.bar(117))      # it strides on the right, so the floor's wide runners come from the left
    P(117, 's-&s+ . . . . . . s-')                                 # its stomp: a centred guard on the kick, then a run on
    P(119, '. s+ . s- . s+ . s-')                               # the snares as they come back, the hands in turn
    P(121, 'n-1 . . t-1 n-2 . n-2^ .')
    lance(123, 1, 1)                                            # its beam comes down on the right half: lean left,
    P(123, '. . |R n-2^ |FR n-1^ . .')                          # and squeezed further left, shooting up on the left
    P(125, 'c0 . . . n+2^ . . n-2^')                            # a Brute on the road, air, then up either side
    P(127, '. s+ . s-- . s+ . s--')        # the crew, call and response on the floor
    P(129, '. s+ . s-- . . . .')
    P(131, '|R')
    beam(131, 3)                                                # the walker's beam across the lane: duck it
    P(132, '|L . |R .')                                         # two bars without the kick; nobody in bar 132

    # ---- 10. The last drop, under the walker. SHOOT, close and on the floor: a Near pair, its crew dropping out of
    # its belly, and a near rush under the hull.
    c.section('Under the walker', c.bar(133))
    P(133, 'nN-1&nN+1 . . . t0:rbs . . .')
    belly(134, 1, 'n+1')
    belly(134, 3, 'n-1')
    belly(135, 1, 't-1')
    P(135, '. . n+1:rbs . n-1 . nN+1 .')
    P(137, 'tN+1:early . tN-1:early . nN+1 nN-1 . .')           # the near rush

    # ---- 11. Out from under. SHOOT a Near Brute and far ahead of its head; then the bridge's slalom returns, mirrored,
    # into two squats and a duck-shot (runners: a pop-in there would appear behind the bar).
    c.section('Out from under', c.bar(139))
    P(139, 'cN0 . . . . tF+2^ . nF-2^')
    P(141, '|R . |L . |R . |L . |R . _ . _ . n-1&n+1 .')         # the rockfall lands on the right on 142

    # ---- 12. The escape. SHOOT, the finale of high and far, with the climax (149-153): the bridge's figure developed,
    # a staircase in, three leans (the last carries the first guard), four guards mirrored, a staircase out. Then a
    # slalom and a duck-shot under the dropship, a last arc, the last Brute and both hands on the last kick.
    c.section('Escape', c.bar(145))
    P(145, 'tF-2^&tF+2^ . n-1 . nF0^^ . n+2 n-2^')
    P(147, 'm-:rideBeat . . tF+2^ m+:rideBeat . . nF-1^^')      # Banshees, answered far
    P(149, 'nN+2 n+1^ n+2^^ . |L . |R . |L')                    # the climax: a staircase in, the slalom...
    P(151, '. s+ . s- . s+ . s-')                               # ...the bridge's four guards, mirrored...
    P(153, '. s+ . s- . nN-2 n-1^ nF0^^')                # ...and the staircase out (the car is on the right)
    P(155, 'm-:rideBeat . . nF-2^ m+:rideBeat . . nF+2^')
    P(157, '|L . |R . _ . n-1&n+1 .')                           # the dropship comes: slalom, squat, a pair
    P(159, 'n-2^ n-1^^ . n+1^^ n+2^ tF-2^:bsE . .')             # the last arc, and a quick far one (the last Far)
    P(161, 'cN0 . . . . . . .')                                 # the last Brute, close (the fourth sweep)
    P(164, 's-&s+ . . .')                                       # and the last kick of the song: both hands
    # Raised enemies stand on the level's own hovering pads (halo_places.pads), which the stage places from this
    # list: the same promise a trailing `!` makes, kept by the builder and checked by the level's test.
    c.raised = list(c.perches)
    c.on_scenery.extend(c.perches)
    c.perches = []
    return c


def places(chart):
    """Where each place begins and ends along the route (z in metres), from the chart's own times."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    z = lambda bar, beat=1.0: t(bar, beat) * SPEED
    return {
        'beach': (-20.0, z(21)),
        'landing': (z(21), z(53) + 1.0),
        'door': z(53) + 1.0,                # the gate in the cliff
        'vault': (z(53) + 1.0, z(61)),      # corridors
        'ledge': z(61),                     # where the floor ends and the bridge begins
        'island': z(69),                    # the platform round the pillar of light, half way over
        'far_door': z(86),
        'hall': (z(86), z(102) + 2.0),
        'control': (z(102) + 2.0, z(109) + 1.0),
        'hologram': z(105),
        'exit': z(109) + 1.0,
        'canyon': (z(109) + 1.0, chart.duration * SPEED + 40.0),
        'escape': z(145),
    }
