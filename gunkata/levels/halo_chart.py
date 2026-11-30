"""The chart of Ring Assault, and where its places are.

John B's drum and bass version of the theme, 174 BPM, on the half-time backbeat: kick on 1 and 3-and, snare on 2
and 4. A shot is written on a kick or a note and a strike on a snare; fills carry the bursts. Every enemy arrives
through something the world stages: out of a carrier's bays, from behind an energy barricade, on a hovering pad,
out of a wall bay, down from the walker's belly. The helpers below record where and when, and the stage reads them.
"""
from ..chartkit import Chart

BPM, OFFSET = 174, 0.077
SPEED = 3.0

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
#   117-130 160.1 s the break returns
#   131-132 179.4 s two bars without the kick
#   133-164 182.1 s the last drop, thirty-two bars, fading from 158; the last kick is in 164
BARS = {'strings': 21, 'break': 37, 'fill': 52, 'vault': 53, 'bridge': 61, 'drop': 69, 'stop': 85, 'hall': 86,
        'hush': 101, 'swell': 105, 'roll': 109, 'hit': 115, 'return': 117, 'turn': 131, 'last': 133, 'out': 139,
        'escape': 145, 'lift': 157, 'fade': 158, 'end': 165}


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
    P = lambda bar, tokens, **more: c.phrase(c.bar(bar), tokens, **more)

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

    # ---- 1. The crash site. A chant, no drums, nobody to shoot: a lean a bar and a squat on each swell, while
    # lifeboats come down either side, the cruiser passes overhead (bar 9) and a dropship lands its squad (bar 16).
    c.section('Crash site', 0)
    P(3, '|R . . . . . |L .')                        # away from the first lifeboat as it lands on the right
    P(5, '|L . . . |R . . . |L . |R . _ . . .')
    P(9, '_ . . . |L . |R .')                        # under the cruiser's shadow
    P(11, '|R . . _ . . |L .')
    P(13, '_ . . . |L . . . |R . |L .')              # the dropship comes over low
    P(16, '|R . . . |L . _ .')
    P(18, '_ . . . |R . |L .')                       # bar 20 is empty: the strings come in 8 dB up

    # ---- 2. The landing zone. Strings, still no drums: a carrier comes down over the lane on the hit and lets
    # its squad drop; then sentries on hovering pads, a second carrier on the left, and pairs from behind barricades.
    c.section('Landing zone', c.bar(21))
    # The strings' notes are few until bar 29 (22 beat 2-and, 23 beat 1, 24 beat 4-and, 25 beats 1 and 4, most
    # of 26, beat 4 of 27 and 28): each is one enemy.
    bay(1, 22, 2.5, 'n-1')
    bay(1, 23, 1, 'n+1')
    bay(2, 24, 4.5, 't+1')                                      # the first carrier lifts away; a second is behind it
    bay(2, 25, 1, 'n-1')
    bay(2, 25, 4, 'n+1')
    cover(26, 1, -2)
    cover(26, 3, 2)                                             # two from behind barricades, under the carrier as it goes
    P(27, '|L . . t0^ |R . . n+1^')                             # look up; a lean before each
    P(29, 'n-1 n-2 . t-1 n+1 . . .')                             # the third carrier's squad runs in from the left
    cover(31, 1, 2)
    cover(31, 3, 1, 't')                                        # two step out from behind barricades on the right
    P(31, '. . . . . |R . n-2^')
    cover(33, 1, -2)
    P(33, '. . |L n+2^ n-1 . t+1 .')
    P(35, 'n-1 . |R . . . . .')                                 # thinning; bar 36 holds no enemy

    # ---- The first break. The drums: a guard for each hand, then shot on the kick and strike on the snare. The
    # scout car comes up on the left and its gunner opens fire; riders skim past; mortar shells land on the snares.
    c.section('First break', c.bar(37))
    P(37, 's-&s+ . . . n-1 t0 n+1 .')
    P(39, 'm-:rideBeat . n+1 . m+:rideBeat . n-1 s+')                # each shot stands on the other side from the guard behind it
    P(41, 'n+2^ s- . s+ n+1^ s- . s+')                            # the hands take turns: no guard runs in behind another
    P(43, 'nN-1 nN+1 . t-2^ n+2^ . . t+1^')                    # up and out, left then right
    P(45, '_ . . .')                                            # the car jumps the lane: under it
    bay(4, 46, 1, 'n-1')
    bay(4, 46, 3, 'n+1')                                        # another carrier; two drop between strikes
    P(46, '. s+ . s- n+1:bs . n+2^ n-2^')
    P(48, '|R&s-- n-1 . . . . . |L&s++')                        # a lean carries each strike
    P(50, 'n-1 . nN-1 s- nN+1 s+ . .')                         # close work in front of the gate, which parts in bar 52
    P(52, 's+ . . . . s- . s+', step=.5)                        # the fill: its first snare and its last two

    # ---- 3. The vault. The theme at full level with no drums: inside, between leaning walls, with the monitors
    # drifting down the corridor (shoot them before they arrive) and sentries on pads; footwork between.
    c.section('Vault', c.bar(53))
    P(53, '. . . . . |L . |R')
    P(55, 'n-1^ . b+1 . |L . n+1^ .')
    P(57, '. . b0^ . |R . b-1 .')
    P(59, 'c+1^ . . . . . |L .')                                # a Brute on a pad, and air after it
    # The wall falls away and a bridge of light runs out across the shaft (bar 61). Footwork: its pylons and beams.
    c.section('Light bridge', c.bar(61))
    P(61, '. . . . |R . |L .')
    P(63, '_ . . . |L . |R .')
    P(65, 'b+1 . b+1^ . . . . .')
    pad(66, 2, 2, 'n')
    pad(66, 4, 2, 't')                                          # two on pads level with the bridge, off its edge
    P(67, '|L . . . _ . . .')                                  # snares build; nobody in bar 68

    # ---- 4. The drop, on the bridge: both hands, then the fight on the pads either side, above and below.
    c.section('The drop', c.bar(69))
    P(69, 's-&s+ . . n0 . . t-2^ .')
    pad(70, 1, -1)
    pad(70, 2, -2)
    P(71, 'n0 . . t+2^ s- s+ . .')
    pad(71, 2, 1)
    pad(71, 3, 2)
    P(73, 'm-:rideBeat . . s- . m+:rideBeat . s+')
    pad(73, 3, 1)
    pad(74, 3, -1)
    P(75, 'c0 . . . n+2^ s- n-2^ s-')                           # a Brute down the bridge, and air after him
    P(77, '|R&s-- . . . . . . |L&s++')
    pad(77, 2, -1)
    pad(78, 1, 2, 't')
    P(79, 'n+1^ s- . s+ t0^ . n-2^ n+2^')                       # the one between two guards stands above them
    pad(79, 3, -1)
    P(81, 't-1^ n-2^ . t+1^ n+2^ . . .')
    P(83, '. s- n-1^ s+ . s- . s+')                             # the fill's snares; the one between two guards stands above them
    pad(83, 1, 1)
    #   bar 85: the drums stop; the far door has parted

    # ---- The hall beyond. The break again, thinner: they come out of the wall bays either side.
    c.section('Hall of sentinels', c.bar(86))
    volley(86, 2)                                               # two sentinels throw a beam across the lane: under it
    P(86, '. . . n-1')                                          # nobody stands in the centre behind a guard that is coming
    P(87, 't+1:bs s- . . t-1:bs s+ . .')
    alcove(87, 4, 1)
    alcove(88, 4, -1)
    P(89, 'n-2^ s- . s+ n+2^ s- . s+')
    P(91, 'n+1^ s- . . n-1:bs . . .')
    alcove(91, 4, 1)
    alcove(92, 4, -1)
    P(93, '|L . |R . |L&s++ n+1:bs . .')
    P(95, 'n-1:drop&n0:drop&n+1:drop . . . t-2^ s- t+2^ s+')    # a wall on beat 1, let down from the ceiling
    P(97, 'c-1 . . . . . . .')
    alcove(98, 2, -1)
    alcove(98, 4, 1)
    alcove(99, 1, -1, 't')                                      # falling away

    # ---- 5. The hush, in the control room: slow footwork, through the hologram of the ring on its one swell.
    c.section('Control room', c.bar(101))
    P(102, '_ . . . |L . . .')
    P(103, '. . |R . . . . .')
    P(106, '|L . . . |R . . . _ . . .')                         # bar 108 is empty: the door opens on the roll, 5 dB up

    # ---- 6. Out into the snow. The walker's footfalls are the kicks; then a build with no drums, and its gun.
    c.section('The walker comes', c.bar(109))
    P(109, 's- s+ s- . . s+ . n-2^')
    P(111, '. . . _ . . n+2^ t-1^')
    P(113, 'n-2^ . . . |R . |L .')                              # bar 114 holds no enemy
    P(115, 's-&s+ . . .')                                       # the hit; bar 116 holds its breath

    c.section('Beside the walker', c.bar(117))      # it strides on the right, so the floor's wide runners come from the left
    P(117, 't+1 . . s+ t-1 . . s-')
    P(119, 'n-2^ s+ . s- t-1^ s+ . s-')
    P(121, 'n+1 n-2:bs . n-2^ m-:rideBeat . . .')
    lance(123, 1, 1)                                            # its beam comes down on the right half: lean left,
    P(123, '. . |L . |R&s-- . . n-1')                           # then the ordinary slalom into a guard
    P(125, 'c0 . . . n+2^ . . n-2^')
    P(127, 'n+1 s- n-1^ s+ t-1 . n+2^ n0^')
    P(129, 'n-1 s+ n+1^ s- n+2^ . n-2^ .')                        # and mirrored
    beam(131, 3)                                                # the walker's beam across the lane: duck it
    P(132, '|L . |R .')                                         # two bars without the kick; nobody in bar 132

    # The last drop, under the walker: it has stepped across and stands over the lane. Both hands, and its crew
    # drop out of its belly; then out from under its head and run.
    c.section('Under the walker', c.bar(133))
    P(133, 's-&s+ . . . . s- . .')
    belly(134, 1, 'n+1')
    belly(134, 3, 'n-1')
    belly(135, 1, 't-1')                                        # each lands clear of the guard that follows it
    P(135, '. s+ n+1 s- . . n-1:bs s+')
    P(137, 'n+1 s- n-1:bs . n-1 s+ n+1:bs .')

    c.section('Out from under', c.bar(139))
    P(139, 'cN0 . . . n-2^ s+ n+2^ s+')
    P(141, '|L&s++ n+1 . . . . . |R&s--')
    P(143, 'n-1 s+ n+1 s- t0^ . n+2^ n-2^')

    # The escape: the ground is going up either side, the car is alongside and the dropship is ahead.
    c.section('Escape', c.bar(145))
    P(145, 't+1^ n+2^ . t-1^ n-2^ . _ .')
    P(147, 'n-1 s+ n-2^ s- . s+ . .')                           # bar 148 is a fill: its snares
    P(149, '. . . _ t-1 s+ . n+2^')
    P(151, 'n-1&n0&n+1 . . . t+2^ s+ t-2^ s-')                  # a wall on beat 1
    P(153, '. . n0 . |R&s-- n-1 . .')
    P(155, 'm-:rideBeat . . n-2^ m+:rideBeat . . n+2^')
    P(157, 'n-1 s+ . s- n-1^ s+ . s-')
    P(159, 't-1 s+ n+2^ . t+1 s- n-2^ .')
    P(161, 'cN0 . . . . . . .')                                 # the last Brute, close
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
