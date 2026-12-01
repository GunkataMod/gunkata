"""The chart of System Failure, and where its places are.

Juno Reactor's highway-chase track, 137 BPM. A four-on-the-floor kick with a clap on every beat from the first drop
on, a snare that comes and goes, rolling sixteenth kicks in the second and last grooves. Strikes go on beats (every
beat has a drum under it in the grooves) and lean to the snare bars; shots go on beats and on the tune's notes.

Enemies arrive through what the world stages: guards step out from behind the security desk, police come down the
lobby, raised shooters stand on the mezzanine balconies; on the roof on vents, the water tower and the stair house;
on the freeway every one beside the trailer stands on the roof of a car (the cars are placed under them from the
lists below) and most of them land there from a leap. Units: beats; times are seconds, places metres (z = 3 t).
"""
from ..chartkit import Chart

BPM, OFFSET = 137, 0.151
SPEED = 3.0

# What tools/listen.py heard (separated drums), in bars (1-based) of four beats, 1.752 s each:
#   1-13    0.2 s   the intro: no drums, pads swelling from -35 dB to -11; a lone snare on bar 9's downbeat;
#                   bar 13 the build (-8 dB)
#   14-53   22.9 s  the first groove (+7 dB): kick and clap on every beat; snare runs on 28, 31-37, 44, 53;
#                   fills on 35-38, 40, 42, 48
#   54-57   93.0 s  the drums stop: the tune alone (-4 to -6 dB)
#   58-79   100.0 s the second groove; rolling sixteenth kicks from 65, the peak 72-79
#   80-81   138.5 s the drums drop out (-6.5 dB), bar 81 nearly silent (-23 dB)
#   82-94   142.0 s the biggest jump of the song (+20 dB): the third groove, a snare on the fourth sixteenth of beat 2
#   95      164.8 s the drums stop for one bar
#   96-151  166.6 s the long last groove; snare runs 102-103, 110-111; a solid block of fills 115-138
#   139     241.9 s the drums all but stop for half a bar: the level ends here (bar 140's return is cut)
BARS = {'detector': 8, 'drop1': 14, 'police': 22, 'snares': 30, 'agents': 38, 'climax1': 46, 'stop': 54, 'shaft': 56,
        'roof': 58, 'heli': 65, 'peak': 72, 'dodge': 80, 'crash': 82, 'leap': 95, 'freeway': 96, 'twins': 104,
        'overpass': 112, 'fills': 115, 'trucks': 134, 'code': 136, 'last': 138, 'phone': 139}



def matrix_chart(duration):
    c = Chart(BPM, OFFSET, duration, side_entry=False)      # a lobby, a roof between parapets, a freeway: straight in
    c.cars = []            # (seconds a pop-in appears, x, z): somebody on a car roof beside the trailer
    c.leaps = []           # (seconds, x, z): ... who has just landed there from a leap off another car
    c.desk = []            # (seconds, x, z): a guard who stands up from behind the security desk
    c.dodge = []           # seconds of the duck under the slowed bullets
    P = lambda bar, tokens, **more: c.phrase(c.bar(bar), tokens, **more)

    def spot(shot, col, dist=12.0, dx=0.0):
        appears = c.time(shot - c.pop_lead)
        return appears, col * 3.0 + dx, appears * SPEED + dist

    def pop(bar, beat, token):
        c.phrase(c.bar(bar, beat), token)

    def desk(bar, beat, token):
        """A guard who rises from behind the security desk: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', 'bs')
        c.desk.append(spot(shot, col))

    def car(bar, beat, token, leap=True, dist='M'):
        """An agent (or police) on the roof of a car beside the trailer: shot on `bar`, `beat`. With `leap`, the
        figure is seen to land there from a leap off another car. `dist` 'N' puts him on a car roof 4 m ahead of
        where the player is when he appears, instead of 12."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], dist, 'bs')
        reach = {'N': 4.0, 'M': 12.0}[dist]
        c.cars.append(spot(shot, col, reach))
        if leap:
            c.leaps.append(spot(shot, col, reach))

    def ride(bar, beat):
        """A police motorcyclist on the raised lane right of the trailer."""
        c.rider(c.bar(bar, beat), 1, lane=6.0, seq='rideBeat')

    # The identity: bullet time, in a kung-fu film. Enemies close (Near, 4 m), pop-ins that hang in the air, near
    # rushes, walls of three, and ducking under fire: duck runs with a Near runner coming up out of each duck. The
    # strikes are five kung-fu blocks with no shot inside them, each with its own rhythm, growing toward the roof and
    # the climax: the lobby's centred backbeat (24-27), the roof peak (72-77: backbeat, tresillo, both-hands
    # accents), one-hand doubles on the freeway's snares (102-103), doubles in the climax (128-129) and both-hands
    # accents in the code (136-138); plus the landing on the trailer (96).
    # Two acts, three tiers. Act one: single lean-shots and pairs in the lobby (tier 1), the duck-shots, corridor and
    # mezzanine (tier 2), the helicopter and the roof's kung-fu peak (the act's top). Act two starts again at tier 2
    # on the crash, holds a long shooting run of landings on the freeway, and keeps the fastest material for the
    # fills (116-138): Near agents on the car roofs, duck-shots, the punch-shoot-dodge climax and the code finale.
    # Visibility, found with tools/check_sightlines.py: a Near pop-in appears two beats before its shot, so the pillar
    # the player passes then must be on the other side from it (a lean run, or pillars a bar apart), and no pop-in
    # appears on a duck or within half a second of one.

    # ================================================================ 1. THE LOBBY
    # ---- The intro: no drums. Slow-motion lean-shots, about one every two bars: a pillar and a Near pop-in on its
    # open side. Through the metal detector (bar 8, no obstacle); the guard behind the desk is shot on the lone snare
    # of bar 9. Bar 13, the build, holds a duck and no enemy: the drop is next.
    c.section('Lobby', 0)
    P(3, '. . . . |L&nN+1:bs . . .')
    P(5, '_ . . . |L&nN+1:bs . . .')
    P(7, '|R&nN-1:bs . . . . . . .')                      # nothing in bar 8: the detector
    desk(9, 1, 'n+1')
    P(9, '|L . . . . . |L&nN+1:bs .')                     # a lean toward the desk guard on the lone snare
    P(11, '. . |R&nN-1:bs . . . |L&nN+1:bs .')
    P(13, '_ . . .')

    # ---- The first groove: the shootout. The verb is shoot: a Near trio on the drop, call and response, a lean-shot
    # pair; bar 21 a breath (the riot squad crosses).
    c.section('Shootout', c.bar(14))
    P(14, 'nN-1:bs&nN+1:bs . nN0:bs . n-1^ . n+1^ .')
    P(16, 'n-1 nN-1 . n+1^ n+1 nN+1 . .')
    P(17, 'n-1^ . n+2^ n+1^')
    P(18, '|L&nN+1:bs . n+2^ . |R&nN-1:bs . n-1^ .')
    P(20, '|L&nN+1:bs . n+1^ . . . _ .')
    # ---- The police: a riot line of Near Toughs and a duck under their volley; a pop-in burst on the snares of 28.
    c.section('Police', c.bar(22))
    P(22, 'tN-1:rss&tN0:rss&tN+1:rss . . . _ . _ .')     # the riot line, then down under its volley
    # ---- The first kung-fu block: centred guards on the backbeat, four bars, no shot.
    P(24, '. s0 . s0 . s0 . s0')
    P(26, '. s0 . s0 . s0 . s0')
    P(28, 'n-1:bs&n-1^&n+1:bs . . . nN-1:bs . nN+1:bs .')
    # ---- The snare runs: duck runs under fire, a Near runner up out of each duck, then the bullet-time corridor (a
    # pillar each side a bar apart, a Near pop-in on its open side, a shooter on the mezzanine between) with Toughs;
    # the first agent on the fill.
    c.section('Snare runs', c.bar(30))
    P(30, '_ nN-1&nN+1 . . _ nN-1 . .')                  # ducking under fire: Near runners up out of each duck
    P(32, '_ nN+1 . . _ nN-1&nN+1 . .')
    P(34, '|L&tN+1:bs . n+2^ . |R&tN-1:bs . n-2^ .', mirror=True)
    P(36, 'cN0 . . . _ . . .')
    # ---- Agents: half-beat staircases, called and answered; a Middle agent; bar 45 a breath.
    c.section('Agents', c.bar(38))
    P(38, 'n-1 n-1^ n0 . . . . . n+1 n+1^ n0 . . . . .', step=.5)
    P(40, 'nN-1:bs&nN+1:bs . . . c0 . . .')
    P(42, 'n-1 n-1^ n0 . . . . . n+1 n+1^ n0 . . . . .', step=.5, mirror=True)
    P(44, 'n-1:bs&n0^&n+1:bs . . . . . . .')
    # ---- The last of the lobby: lean-shots and duck-shots, the mezzanine's shooters on the brass.
    c.section('Lobby climax', c.bar(46))
    P(46, '|R&nN-1:bs n-2^ |R . _ . . nN+1:bs')
    P(48, '|L . n+2^ . nN0 . n-1^ .')
    P(50, '|R&nN-1:bs n-2^ |R . . . _ .')
    P(52, 'c0 . . . n-1:bs n+2^ n+1:bs .')

    # ---- The drums stop: the elevator's doors blow out and the player rides up the shaft in the tune alone.
    c.section('Elevator', c.bar(54))

    # ================================================================ 2. THE ROOF
    # ---- Out of the shaft into a near rush; a raised wall on the roof's pads; another rush; ducks as the helicopter rises.
    c.section('Roof', c.bar(58))
    P(58, 'nN-1:rfs&nN+1:rfs . nN0 . t-1 . t+1 .')
    P(60, 'nN-1 . nN+1 . n-1^&n0^&n+1^ . . .')
    P(62, '. nN+1 nN0 . tN-1 . . .')
    P(64, '_ nN+1 . . _ nN-1 . .')                        # down under the helicopter as it rises
    # ---- The rolling kicks: the helicopter's gunner rakes from the right; lean away from him, then duck under him.
    c.section('Helicopter', c.bar(66))
    P(66, '|R&nN-1:bs n-1^ |R . |R&nN-1:bs n-1^ |R .')
    P(68, '_ . _ . . nN-1:bs&nN+1:bs . .')                # down under the gunner's bursts
    P(70, '_ . . nN-1:bs&nN0:bs&nN+1:bs . . . .')
    # ---- Kung fu: the longest strike block, no shot inside it. Then the last agent of the peak, and air.
    c.section('Kung fu', c.bar(72))
    P(72, '. s0 . s0 . s0 . .')
    P(74, 's- . . s+ . . s- . . . . . s+ . . .', step=.25)
    P(75, 's+ . . s- . . s+ . . . . . s- . . .', step=.25)
    P(76, 's-&s+ . s- . s+ . s-&s+ .')
    P(78, 'cN0 . . . . . . .')
    # ---- The drums drop out (80) and fall silent (81): the bullets come slowly; the player bends back under them.
    c.section('Bullets', c.bar(80))
    c.rising(c.bar(81))
    c.dodge.append(c.time(c.bar(81)))

    # ================================================================ 3. THE FREEWAY
    # ---- The biggest jump: the helicopter goes into the glass tower. A Near burst on the downbeat.
    c.section('Crash', c.bar(82))
    P(82, 'nN-1:bs&nN0:bs&nN+1:bs . . . . n-1^&n0^&n+1^ . .')
    P(84, 'c-1 . . . nN+1 . nN0 .')
    P(86, 'n+2^ nN+1 nN-1 . tN0 . . .')
    P(88, '_ nN+1 . . _ nN-1 . .')
    P(90, 'nN-1 nN0 nN+1 . . . . . n+1^ n0^ n-1^ . . . . .', step=.5)
    P(92, 'n-1&n-1^ . . n+1&n+1^ . . . .')                # nothing Middle after bar 92 beat 4: the gap
    P(94, 'cN0 . . .')

    # The player is on the deck of a flatbed trailer. Beside it every enemy stands on a car roof (car()), landed
    # there from a leap; the police motorcycles ride the raised lane on the right; signs hang from the gantries.
    c.section('Freeway', c.bar(96))
    P(96, 's-&s+ . . .')
    car(97, 1, 'n-1'); car(97, 1, 'n+1'); P(97, '. . n0^ .')     # landings: a pair on the car roofs, one on the gantry
    P(98, 'nN0:bs . . . t0:bs . . .')
    car(99, 1, 'n+1'); car(99, 3, 'n-1')
    P(100, '. . nN0:bs . t0:bs . n0^ .')
    ride(101, 3)
    P(102, 's- s- . s+ s+ . s- s-')                       # the snares of 102: one-hand doubles
    P(104, 'c0:walk . . . . . nN0:bs .')                 # the twins' car comes up on the left
    P(106, 'nN0:bs . . . t0:bs . . .')
    car(107, 1, 'n+1'); car(107, 3, 'n-1')                     # the left one after the twins' car has passed
    P(108, 'n+1^ . . . n-1^ . . .')
    ride(109, 3)
    car(110, 1, 'n+1'); car(110, 3, 'n-1'); P(110, '. . . n0^')
    P(111, 'tN0:bs . . .')
    # ---- The overpass: two on its deck, the duck under it; an agent drops off it.
    c.section('Overpass', c.bar(112))
    P(112, 'n-1^&n+1^ . . . _ . . .')
    P(113, '. . . tN0:drop')
    P(114, '. . c0 . b-1 . b+1 .')
    # ---- The fills: the densest stretch of the song, and the top tier: Near agents landing on the car roofs either
    # side, the corridor at Middle range, duck-shots.
    c.section('Pursuit', c.bar(116))
    P(116, 'nN0:bs . t0:bs .')
    car(117, 1, 'n-1', dist='N'); car(117, 3, 'n+1', dist='N')
    P(118, '. . |R . |L . |R .')                          # the corridor again, at Middle range
    car(118, 3, 'n-1'); car(119, 1, 'n+1'); car(119, 3, 'n-1')
    car(120, 4, 'n-1', dist='N')
    P(121, '_ . . .')
    car(122, 1, 'n-1', dist='N'); car(122, 3, 'n+1', dist='N')
    P(123, '_ . . .')
    ride(123, 2)
    car(124, 1, 'n+1', dist='N'); car(124, 3, 'n-1', dist='N')
    P(124, '. . . . _ . . n+1^')
    # ---- The climax: the level's one punch-shoot-dodge passage, on the rolling kicks of the fills. The lobby's
    # bullet-time corridor comes back on the car roofs, the hands take eight guards in doubles, then a wall, a
    # lean-duck and the last agent.
    c.section('Climax', c.bar(126))
    P(126, '|L . |L . |R . |R .')
    car(126, 1, 'n+1'); car(126, 3, 'n+1', dist='N'); car(127, 3, 'n-1', dist='N')
    P(128, 's+ s+ s- s- s+ s+ s- s-')
    car(130, 3, 'n-1', dist='N'); car(130, 3, 'n+1', dist='N')
    P(130, '. . n+1^ . |L . _ .')
    P(132, 'cN0 . . . n-1^ . n+1^ .')
    car(133, 1, 'n-1'); car(133, 3, 'n+1')
    P(135, '_ . _ .')                                     # 134: the trucks meet head-on
    # ---- The world dissolves into falling code: the last kung-fu block, both hands on the accents.
    c.section('Code', c.bar(136))
    P(136, 's-&s+ . s0 . s-&s+ . s0 .')
    P(138, 's-&s+ . . .')
    # Raised enemies stand on the level's own platforms (matrix_places.pads), placed from this list.
    c.raised = list(c.perches)
    c.on_scenery.extend(c.perches)
    c.perches = []
    return c


def places(chart):
    """Where each place begins and ends along the route (z in metres), from the chart's own times."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    z = lambda bar, beat=1.0: t(bar, beat) * SPEED
    return {
        'lobby': (-16.0, z(BARS['stop']) + 10.0),
        'detector': z(BARS['detector'], 3),
        'shootout': z(BARS['drop1']) + 12.0,              # the first columns shot at               # the player walks through the metal detector here
        'desk': z(9) + 2.0,                               # the security desk, the x-ray belt beside it
        'doors': z(BARS['stop']) + 10.0,                  # the elevator doors at the end of the hall
        'shaft': (z(BARS['stop']) + 10.0, z(BARS['roof']) - 1.0),
        'roof': (z(BARS['roof']) - 1.0, z(BARS['leap']) + 1.0),
        'gap': (z(BARS['leap']) + 1.0, z(BARS['freeway']) - .5),
        'freeway': (z(BARS['freeway']) - .5, chart.duration * SPEED + 40.0),
        'overpass': z(BARS['overpass'] - 1, 3) + 16.4,     # the first two on it stand just inside its near edge
        'code': z(BARS['code']),
        'phone': z(BARS['phone'], 3) + .9,                # the booth: the player is in it as the phone rings
    }
