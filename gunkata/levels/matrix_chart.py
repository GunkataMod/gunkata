"""The chart of System Failure, and where its places are.

Juno Reactor's highway-chase track, 137 BPM. A four-on-the-floor kick with a clap on every beat from the first drop
on, a snare that comes and goes, rolling sixteenth kicks in the second and last grooves. Strikes go on beats (every
beat has a drum under it in the grooves) and lean to the snare bars; shots go on beats and on the tune's notes.

Enemies arrive through what the world stages: guards step out from behind the security desk, police come down the
lobby, raised shooters stand on the mezzanine balconies; on the roof on vents, the water tower and the stair house;
on the freeway every one beside the trailer stands on the roof of a car (the cars are placed under them from the
lists below) and most of them land there from a leap. Units: beats; times are seconds, places metres (z = 3 t).
"""
from types import SimpleNamespace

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



# Which chart LEVEL plays: 'r4' (round 4: the bend, the tens' craft) or 'r3' (the chart the owner played before it).
# One line to revert.
CHART = 'r4'


def matrix_chart(duration):
    """The chart the level plays (CHART selects it)."""
    return {'r3': matrix_chart_r3, 'r4': matrix_chart_r4}[CHART](duration)


def _kit(duration):
    """The chart and the helpers both versions write with: (chart, namespace of helpers)."""
    c = Chart(BPM, OFFSET, duration, side_entry=False)      # a lobby, a roof between parapets, a freeway: straight in
    c.cars = []            # (seconds a pop-in appears, x, z): somebody on a car roof beside the trailer
    c.leaps = []           # (seconds, x, z): ... who has just landed there from a leap off another car
    c.desk = []            # (seconds, x, z): a guard who stands up from behind the security desk
    c.dodge = []           # seconds of the duck under the slowed bullets
    P = lambda bar, tokens, **more: c.phrase(c.bar(bar), tokens, **more)

    # Placed like a crowd, not a chessboard (docs/patterns.md, "Feel"): every floor shooter written in a phrase stands
    # a little nearer or further than its grid point, so a pair or a wall arrives as a ragged volley. The cycle is
    # fixed (no randomness): the same chart every build. Guards, bombs, riders, raised shooters (they stand on the
    # world's decks and bridges, placed from c.raised) and the car-roof and desk spots the world builds round are
    # left on their points.
    place = c.foe
    shuffle = {'M': (0.0, 1.3, -.9, 2.0, .6, -1.5, 1.0), 'N': (0.0, .8, 1.5, .5, 1.1)}
    count = [0]

    shuffled = []          # the targets the shuffle moved: put back on their points at the end where it would hurt

    lobby_end = c.time(c.bar(BARS['stop'])) * SPEED + 10.0
    gallery = (0.0, 1.0, -.8, .5)          # raised shooters on the lobby's gallery, which runs the length of the hall

    def foe(beat, col=0, row=0, kind='n', dist='M', seq=None, **more):
        if (kind in 'ntc' and row == 1 and dist == 'M' and 'dz' not in more and abs(col) == 1
                and c.time(beat) * SPEED + 12.0 < lobby_end - 6.0 and c.time(beat) > 23.0):
            more['dz'] = gallery[count[0] % len(gallery)]
            count[0] += 1
            return place(beat, col, row, kind, dist, seq, **more)
        if kind in 'ntc' and row == 0 and dist in shuffle and 'dz' not in more and seq != 'drop':
            cycle = shuffle[dist]
            more['dz'] = cycle[count[0] % len(cycle)]
            count[0] += 1
            before = {key: len(r['targets']) for key, r in c.rows.items()}
            place(beat, col, row, kind, dist, seq, **more)
            for key, r in c.rows.items():
                if len(r['targets']) > before.get(key, 0):
                    shuffled.append((key, r['targets'][-1]))
            return None
        return place(beat, col, row, kind, dist, seq, **more)

    c.foe = foe

    def spot(shot, col, dist=12.0, dx=0.0):
        appears = c.time(shot - c.pop_lead)
        return appears, col * 3.0 + dx, appears * SPEED + dist

    def pop(bar, beat, token):
        c.phrase(c.bar(bar, beat), token)

    def desk(bar, beat, token):
        """A guard who rises from behind the security desk: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        place(shot, col, 0, token[0], 'M', 'bs')
        c.desk.append(spot(shot, col))

    def car(bar, beat, token, leap=True, dist='M'):
        """An agent (or police) on the roof of a car beside the trailer: shot on `bar`, `beat`. With `leap`, the
        figure is seen to land there from a leap off another car. `dist` 'N' puts him on a car roof 4 m ahead of
        where the player is when he appears, instead of 12."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        place(shot, col, 0, token[0], dist, 'bs')
        reach = {'N': 4.0, 'M': 12.0}[dist]
        c.cars.append(spot(shot, col, reach))
        if leap:
            c.leaps.append(spot(shot, col, reach))

    def lift(bar, beat, token):
        """A soldier (or an agent) bursts out of a lift in the elevator lobby's side wall and runs to his spot at
        Middle range: a runner from his own side, though the rest of the chart comes straight down the lane. The
        world finds him by his turn (matrix_places.lifts) and opens a lift where his run starts."""
        col = int(token[1:])
        foe(c.bar(bar, beat), col, 0, token[0], 'M', 'def', yaw=90 if col < 0 else 270)

    def ride(bar, beat):
        """A police motorcyclist on the raised lane right of the trailer."""
        c.rider(c.bar(bar, beat), 1, lane=6.0, seq='rideBeat')

    return c, SimpleNamespace(P=P, place=place, foe=foe, desk=desk, car=car, lift=lift, ride=ride, shuffled=shuffled)


def matrix_chart_r3(duration):
    """Round 3's chart (played by the owner on 2026-12-01): kept whole, selectable with CHART = 'r3'."""
    c, k = _kit(duration)
    P, place, foe, desk, car, lift, ride = k.P, k.place, k.foe, k.desk, k.car, k.lift, k.ride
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
    P(14, 'nN-1:bs&nN+1:bs . nN0:bs . n-1^ n-1 n+1^ n+1')
    P(16, 'n-1 nN-1 . n+1^ n+1 nN+1 . n+1^')            # hold the left, hold the right, up to the gallery
    P(18, '|L&nN+1:bs . n+1^ . |R&nN-1:bs . n-1^ .')
    P(20, '|L&nN+1:bs . n+1^ . . . _ .')
    # ---- The police: a riot line of Near Toughs and a duck under their volley; a pop-in burst on the snares of 28.
    c.section('Police', c.bar(22))
    # The riot line comes through the hall's doors and stops short of the bars it makes the player duck under: the
    # middle one steps out of the doors' mouth (a pop-in), his neighbours run in either side of it.
    place(c.bar(22), -1, 0, 't', 'N', 'rss', dz=.3); place(c.bar(22), 1, 0, 't', 'N', 'rss', dz=-.2)
    place(c.bar(22, 2), 0, 0, 't', 'N', 'bs')               # a beat later: clear of the duck of bar 21
    P(22, '. . . . _ . _ .')                              # down under the line's volley
    # ---- The first kung-fu block: the riot police charge down the hall on the backbeat (the clap on 2 and 4), and
    # the gun kata between them: a shot from the gallery on each downbeat hands the hands over. A phrase, not a loop:
    # centre, centre, a guard for each hand, then out to the sides and back to the centre, into 28's triple.
    P(24, '. s0 n+1^ s0 n-1^ s0 . s-&s+')
    P(26, '. s- n+1^ s+ . s0 n+1^ s0')
    P(28, 'n-1:bs&n-1^&n+1:bs n+1^ . . nN-1:bs nN+1:bs . .')
    # ---- The snare runs: duck runs under fire, a Near runner up out of each duck, then the bullet-time corridor (a
    # pillar each side a bar apart, a Near pop-in on its open side, a shooter on the mezzanine between) with Toughs;
    # the first agent on the fill.
    c.section('Snare runs', c.bar(30))
    P(30, '_ nN-1&nN+1 . . _ nN-1 . .')                  # ducking under fire: Near runners up out of each duck
    P(32, '_ nN+1 . . _ nN-1&nN+1 . .')
    P(34, '|L&tN+1:bs . n+1^ . |R&tN-1:bs . n-1^ .', mirror=True)
    P(36, '_ . . . cN0 . . .')                            # duck, then the first agent on the fill
    # ---- Agents: half-beat staircases, called and answered; a Middle agent; bar 45 a breath.
    c.section('Agents', c.bar(38))
    # Soldiers (the Toughs) burst out of the lifts either side and run to the foot of each stair; beat 4 steps on to
    # the next stair.
    P(38, '. n-1^ n0 . . . nN+1 . . n+1^ n0 . . . n-1^ .', step=.5)
    lift(38, 1, 't-1'); lift(39, 1, 't+1')
    P(40, 'nN-1:bs&nN+1:bs n+1^ . . c0 . . n-1')
    P(42, '. n-1^ n0 . . . nN+1 . . n+1^ . . . . . .', step=.5, mirror=True)
    lift(42, 1, 't+1'); lift(43, 1, 't-1')
    c.foe(c.bar(43, 2), 0, 0, 'n', 'M', dx=-.9)        # left of the pillar of bar 46 that stands in his run
    P(44, 'n-1:bs&n0^&n+1:bs . . . . . . .')
    # ---- The last of the lobby: lean-shots and duck-shots, the mezzanine's shooters on the brass.
    c.section('Lobby climax', c.bar(46))
    P(46, '|R&nN-1:bs n-1^ |R . _ . . nN+1:bs')
    P(48, '|L . n+1^ . nN-1 . n-1^ .')
    P(50, '|R&nN-1:bs n-1^ |R . . . _ .')
    foe(c.bar(52), 0, 0, 'c', 'M', dz=-.6)              # the agent comes from the elevators' doors
    P(52, '. . . . n-1:bs n+1^ n+1:bs .')

    # ---- The drums stop: the elevator's doors blow out and the player rides up the shaft in the tune alone.
    c.section('Elevator', c.bar(54))

    # ================================================================ 2. THE ROOF
    # ---- Out of the shaft into a near rush; a raised wall on the roof's pads; another rush; ducks as the helicopter rises.
    c.section('Roof', c.bar(58))
    P(58, 'nN-1:rfs&nN+1:rfs . nN0 . t-1 t+1 . n+1^')
    P(60, 'nN-1 nN+1 . . n-1^&n0^&n+1^ . n+1 .')
    P(62, '. nN+1 nN-1 . tN-1 . . .')                     # hold the left: two in a column
    P(64, '_ nN+1 . . _ nN-1 . .')                        # down under the helicopter as it rises
    # ---- The rolling kicks: the helicopter's gunner rakes from the right; lean away from him, then duck under him.
    c.section('Helicopter', c.bar(66))
    P(66, '|R&nN-1:bs n-1^ |R . |R&nN-1:bs n-1^ |R .')
    P(68, '_ . _ . . nN-1:bs&nN+1:bs . .')                # down under the gunner's bursts
    P(70, '_ . . nN-1:bs&nN0:bs&nN+1:bs . . . .')
    # ---- Kung fu: the longest strike block, no shot inside it. Then the last agent of the peak, and air.
    c.section('Kung fu', c.bar(72))
    # The guards come out of the far mouth of the plant screens' corridor: the backbeat with shots from the screens'
    # catwalks between, then triples on the beat that start on alternate hands, a guard for each hand, two shots up
    # on the catwalks and a last centre guard into the agent.
    P(72, 'n-1^ s0 . s0 n+1^ s0 . s0')
    P(74, 's- s+ s- . s+ s- s+ .')
    P(76, 's-&s+ . n-1^ n+1^ s0 . s0 .')
    P(78, 'cN0 . . . . . . .')
    # ---- The drums drop out (80) and fall silent (81): the bullets come slowly; the player bends back under them.
    c.section('Bullets', c.bar(80))
    c.rising(c.bar(81))
    c.dodge.append(c.time(c.bar(81)))

    # ================================================================ 3. THE FREEWAY
    # ---- The biggest jump: the helicopter goes into the glass tower. A Near burst on the downbeat.
    c.section('Crash', c.bar(82))
    P(82, 'nN-1:bs&nN0:bs&nN+1:bs . . . . n-1^&n0^&n+1^ . .')
    P(84, 'c-1 . n-1^ . nN+1 nN0 . .')
    P(86, 'n+2^ nN+1 nN-1 . tN-1 . . .')
    P(88, '_ nN+1 . . _ nN-1 . .')
    P(90, 'nN-1 nN0 nN+1 . . . n+1 . n+1^ n0^ n-1^ . . . . .', step=.5)
    P(92, 'n-1&n-1^ . . n+1&n+1^ . . . .')                # nothing Middle after bar 92 beat 4: the gap
    P(94, 'cN0 . . .')

    # The player is on the deck of a flatbed trailer. Beside it every enemy stands on a car roof (car()), landed
    # there from a leap; the police motorcycles ride the raised lane on the right; signs hang from the gantries.
    c.section('Freeway', c.bar(96))
    P(96, 's-&s+ . . .')
    car(97, 1, 'n-1'); car(97, 1, 'n+1'); P(97, '. n+1^ n0^ .')     # landings: a pair on the car roofs, one on the gantry
    P(98, 'nN0:bs . . |L t0:bs . . .')
    car(99, 1, 'n+1'); car(99, 2, 'n-1')
    P(100, '. nN0:bs . . t0:bs n0^ . .')
    ride(101, 3)
    P(102, 's- s+ . s- s+ . s- s+')                       # the snares of 102: pairs, the same hand three beats apart
    P(104, 'c0:walk . . . . . nN0:bs .')                 # the twins' car comes up on the left
    car(106, 1, 'n+1', dist='N'); P(106, '. . . . t0:bs . . .')
    car(107, 1, 'n+1'); car(107, 2, 'n-1')                     # the left one after the twins' car has passed
    P(108, 'n+1^ . . . n-1^ . . .')
    P(109, '|R . . .')                                    # lean left into the shot on the gantry
    ride(109, 3)
    car(110, 1, 'n+1'); car(110, 3, 'n-1'); P(110, '. . . n0^')
    P(111, 'tN0:bs . . .')
    # ---- The overpass: two on its deck, the duck under it; an agent drops off it.
    c.section('Overpass', c.bar(112))
    P(112, 'n-1^&n+1^ . . . _ . . .')
    place(c.bar(113, 4), 0, 0, 't', 'M', 'drop', dz=2.2)   # off the far edge of the overpass's deck, not through it
    P(114, 'b-1&b0&b+1 . c0 . . . . .')                  # a row of bombs across the head, ahead of the corridor's pillars
    # ---- The fills: the densest stretch of the song, and the top tier: Near agents landing on the car roofs either
    # side, the corridor at Middle range, duck-shots.
    c.section('Pursuit', c.bar(116))
    P(116, 'nN0:bs . t0:bs .')
    car(117, 1, 'n-1', dist='N'); car(117, 2, 'n+1', dist='N')
    P(118, '. . |R . |L . |R .')                          # the corridor again, at Middle range
    car(118, 3, 'n-1'); car(119, 1, 'n+1'); car(119, 3, 'n-1')
    car(120, 4, 'n-1', dist='N'); P(120, '|L . . .')
    P(121, '_ . . .')
    car(122, 1, 'n-1', dist='N'); car(122, 2, 'n+1', dist='N')
    P(123, '_ . . .')
    ride(123, 2)
    car(124, 1, 'n+1', dist='N'); car(124, 2, 'n-1', dist='N')
    P(124, '. . . . _ . . n+1^')
    # ---- The climax: the level's one punch-shoot-dodge passage, on the rolling kicks of the fills. The lobby's
    # bullet-time corridor comes back on the car roofs, the hands take eight guards in doubles, then a wall, a
    # lean-duck and the last agent.
    c.section('Climax', c.bar(126))
    P(126, '|L . |L . |R . |R .')
    car(126, 1, 'n+1'); car(126, 3, 'n+1', dist='N'); car(127, 3, 'n-1', dist='N')
    P(128, 's+ s- s+ s- s0 . s-&s+ .')                  # alternate hands on the kicks, two centre, both on the cadence
    car(130, 3, 'n-1', dist='N'); car(130, 3, 'n+1', dist='N')
    P(130, 'n+1^ . . . |L . _ .')                         # the hand-off: up to the gantry two beats after the chord
    P(132, 'cN0 . . . n-1^ . n+1^ .')
    car(133, 1, 'n-1'); car(133, 3, 'n+1')
    P(135, '_ . _ .')                                     # 134: the trucks meet head-on
    # ---- The world dissolves into falling code: the last kung-fu block, both hands on the accents.
    c.section('Code', c.bar(136))
    P(136, 's-&s+ . s0 . s-&s+ . s0 .')
    P(138, 's-&s+ . . .')
    return _finish(c, k.shuffled)


def matrix_chart_r4(duration):
    """Round 4's chart: bullet time as THE BEND, and the tens' craft on top of round 3's.

    The figure: the body goes down (a bar) or down and sideways at once (a pillar with a shallow bar on the same
    beat: the film's lean-back under fire), and the agent is in your face a beat or two later on the other side of
    where the body went: a shot across the body. It climbs a ladder through the level: the duck-up in the lobby's
    snare runs (shallow, shallow, deep, deep), the first bends in the lobby's climax, the bob (three bars a beat apart,
    shallow-deep-shallow) on the roof's tom roll, the bend on the off-beat snare after the crash, and the bend back on
    the freeway in the fills. The intro rests (the pads swell in drumless bars: enemies hang in the air, one lean on
    the lone snare); the kung-fu blocks stand as round 3 had them. Sides: `|R` is a pillar on the right, the body goes
    LEFT; the shot across is on the pillar's side.
    """
    c, k = _kit(duration)
    P, place, foe, desk, car, lift, ride = k.P, k.place, k.foe, k.desk, k.car, k.lift, k.ride

    # ================================================================ 1. THE LOBBY
    # ---- The intro: no drums, the pads swelling. The body rests; slow pop-ins hang in the air, one every bar or two.
    # The metal detector (bar 8) trips; one lean on the only drum hit, the desk guard's snare (9.1).
    c.section('Lobby', 0)
    P(4, 'nN+1:bs')
    P(6, 'nN-1:bs')
    desk(9, 1, 'n+1')
    P(9, '|L . . . . . nN+1:bs .')
    P(11, '. . nN-1:bs . . . nN+1:bs .')

    # ---- The first groove: the shootout. The Near trio on the drop, call and response; then the corridor with the
    # gun across: the lean carries its Near pop-in, the shot a beat later is on the pillar's side. Bar 21 a breath.
    c.section('Shootout', c.bar(14))
    P(14, 'nN-1:bs&nN+1:bs . nN0:bs . n-1^ n-1 n+1^ n+1')
    P(16, 'n-1 nN-1 . n+1^ n+1 nN+1 . n+1^')
    P(18, '|L&nN+1:bs n-1 n+1^ . |R&nN-1:bs n+1 n-1^ .')
    P(20, '|L&nN+1:bs n-1 n+1^ .')
    # ---- The police: the riot line, and the first bob under its volley (shallow, deep, shallow, a beat apart).
    c.section('Police', c.bar(22))
    place(c.bar(22), -1, 0, 't', 'N', 'rss', dz=.3); place(c.bar(22), 1, 0, 't', 'N', 'rss', dz=-.2)
    place(c.bar(22, 2), 0, 0, 't', 'N', 'bs')
    P(22, '. . . . - . - .')                             # down twice under the volley, two beats apart
    # ---- The first kung-fu block, as round 3 had it.
    P(24, '. s0 n+1^ s0 n-1^ s0 . s-&s+')
    P(26, '. s- n+1^ s+ . s0 n+1^ s0')
    P(28, 'n-1:bs&n-1^&n+1:bs n+1^ . . nN-1 nN+1 . .')
    # ---- [C1] The snare runs: the duck-up, four times, depth growing (shallow, shallow, deep, deep), the agent in
    # your face a beat after each; the corridor with the soldiers' bursts, its second shot across; the bob.
    c.section('Snare runs', c.bar(30))
    P(30, '- nN-1&nN+1 . . - tN-1 . .')
    P(32, '_ nN+1 . . _ nN-1&nN+1 . .')
    P(34, '|L&tN+1:bs . n+1^ . |R&tN-1:bs nN+1 . .', mirror=True)
    P(36, '_ . - . cN0 . . .')                            # down twice, two beats apart, then the first agent on the fill
    # ---- Agents: as round 3 (half-beat staircases, the lift soldiers, the bridge); bar 45 a breath.
    c.section('Agents', c.bar(38))
    P(38, '. n-1^ n0 . . . nN+1 . . n+1^ n0 . . . n-1^ .', step=.5)
    lift(38, 1, 't-1'); lift(39, 1, 't+1')
    P(40, 'nN-1&nN+1 n+1^ . . c0 . . n-1')
    P(42, '. n-1^ n0 . . . nN+1 . . n+1^ . . . . . .', step=.5, mirror=True)
    lift(42, 1, 't+1'); lift(43, 1, 't-1')
    c.foe(c.bar(43, 2), 0, 0, 'n', 'M', dx=-.9)
    P(44, 'n-1:bs&n0^&n+1:bs . . . . . . .')
    # ---- [C2] The lobby climax: the bend. A lean held, then the lean with a shallow bar (lean and duck at once),
    # the shot across a beat later; the gallery's shooters on the casings' beats (46.2, 48.3, 50.2).
    c.section('Lobby climax', c.bar(46))
    P(46, '|R&nN-1:bs n-1^ . . |R&- n+1 . .')          # 47.1: 46.3 stood in the run of 43.2's agent
    P(48, '|L&nN+1:bs . n+1^ |L&- n-1 . . .')
    P(50, '|R&nN-1:bs n-1^ |R&- n+1 . . . .')
    foe(c.bar(52), 0, 0, 'c', 'M', dz=-.6)
    P(52, '. . . . n-1:bs n+1^ n+1:bs .')

    c.section('Elevator', c.bar(54))

    # ================================================================ 2. THE ROOF
    c.section('Roof', c.bar(58))
    P(58, 'nN-1:rfs&nN+1:rfs . nN0 . t-1 t+1 . n+1^')
    P(60, 'nN-1 nN+1 . . n-1^&n0^&n+1^ . nN+1 .')
    # ---- [C3] The tom roll: a lean carrying its Near, the bend, a Near Tough across; then the bob, a Near up out
    # of it, and a deep one as the helicopter rises.
    P(62, '. . . |L&- tN-1 . . .')
    P(64, '- _ - tN+1 . . _ nN-1')
    c.section('Helicopter', c.bar(66))
    P(66, '|R&nN-1 n-1^ |R . |R&nN-1:bs n-1^ |R .')        # away from the gunner (a shot back at his side stood behind
    #                                                        the pillar or the duck bar of 68 in every place tried)
    P(68, '_ . _ . . nN-1&nN+1 . .')
    P(70, '_ . . nN-1:bs&nN0:bs&nN+1:bs . . . .')           # 71 empty: the bar before the peak
    # ---- Kung fu: as round 3.
    c.section('Kung fu', c.bar(72))
    P(72, 'n-1^ s0 . s0 n+1^ s0 . s0')
    P(74, 's- s+ s0 . s- s+ s0 .')                        # one-two-centre twice: each hand every four beats
    P(76, 's-&s+ . n-1^ n+1^ s0 s- s0 .')
    P(78, 'cN0 . . . . . . .')                            # 79 holds nobody: the agent of the bullet dodge stands up in
                                                          # the lane on its third beat, fires on 80, the duck is 81
    c.section('Bullets', c.bar(80))
    c.rising(c.bar(81))
    c.dodge.append(c.time(c.bar(81)))

    # ================================================================ 3. THE FREEWAY
    c.section('Crash', c.bar(82))
    P(82, 'nN-1:bs&nN0:bs&nN+1:bs . . . . n-1^&n0^&n+1^ . .')
    P(84, 'c-1 . n-1^ . nN+1 nN0 . .')
    P(86, 'n+2^ nN+1 nN-1 . tN-1 . . .')
    # ---- [C4] The bend on the off-beat snare, four bars, the agent up across the body on the hit after it.
    # Locked as one cell, four times: the bend on the and of 2, the agent across a beat later.
    P(88, '. . . |R&- . nN+1 . .', step=.5)
    P(89, '. . . |L&- . tN-1 . .', step=.5)
    P(90, '. . . |R&- . nN+1 . .', step=.5)
    P(91, '. . . |L&- . tN-1 . .', step=.5)
    P(92, 't+1 . . n+1&n+1^ . . . .')                   # 92.1 runs in: a raised pop-in there stood behind 91's bend
    P(94, 'cN0 . . .')

    c.section('Freeway', c.bar(96))
    P(96, 's-&s+ . . .')
    car(97, 1, 'n-1'); car(97, 1, 'n+1'); P(97, '. n+1^ n0^ .')
    # Groove 1 returns, so the lobby's corridor returns on the trailer: an outer pillar, a soldier landing dead ahead.
    P(98, '|EL&tN0:bs . . . t0:bs . . .')
    car(99, 1, 'n+1'); car(99, 2, 'n-1')
    P(99, '. . |ER .')                                   # aside on the snare, into the second corridor
    P(100, '|ER&tN0:bs . n-1^ . t0:bs n0^ . .')
    ride(101, 3)
    P(102, 's- s+ . s- s+ . s- s+')
    P(104, 'c0:walk . . . . . nN0:bs .')
    car(106, 1, 'n+1', dist='N'); P(106, '. . . . t0:bs . . .')
    car(107, 1, 'n+1'); car(107, 2, 'n-1')
    P(108, 'n+1^ . . . n-1^ . . .')
    P(109, '|R . . .')
    ride(109, 3)
    car(110, 1, 'n+1'); car(110, 3, 'n-1'); P(110, '. . . n0^')
    P(111, 'tN0:bs . . .')
    c.section('Overpass', c.bar(112))
    P(112, 'n-1^&n+1^ . . . _ . . .')
    place(c.bar(113, 4), 0, 0, 't', 'M', 'drop', dz=2.2)
    P(114, 'b-1&b0&b+1 . . . . . . .')                   # a row of bombs across the head
    foe(c.bar(114, 3), 0, 0, 'c', 'M', dz=1.0)              # behind where the bombs were, not in their cone
    c.section('Pursuit', c.bar(116))
    P(116, 'nN0:bs . t0:bs .')
    car(117, 1, 'n-1', dist='N'); car(117, 2, 'n+1', dist='N')
    P(118, '. . |R . |L . |R .')
    car(118, 3, 'n-1'); car(119, 1, 'n+1'); car(119, 3, 'n-1')
    # ---- [C5] The crash's music again, so the bend returns: a bend each bar, the shot across up on the gantries.
    P(120, '|L . |L . |R&- . . .')
    car(121, 4, 'n+1', dist='N')
    car(122, 1, 'n-1', dist='N'); car(122, 2, 'n+1', dist='N')
    P(123, '|L&- . . .')
    ride(123, 2)
    car(124, 1, 'n+1', dist='N'); car(124, 2, 'n-1', dist='N')
    P(124, '. . . . _ . . n+1^')
    c.section('Climax', c.bar(126))
    P(126, '|L . |L . |R . |R .')
    car(126, 1, 'n+1'); car(126, 3, 'n+1', dist='N'); car(127, 3, 'n-1', dist='N')
    P(128, 's+ s- s0 . s0 . s-&s+ .')                     # one-two-centre, centre, both: each hand four beats apart
    car(130, 3, 'n-1', dist='N'); car(130, 3, 'n+1', dist='N')
    P(130, 'n+1^ . . . |L . _ .')
    P(132, 'cN0 . . . n-1^ . n+1^ .')
    car(133, 1, 'n-1'); car(133, 3, 'n+1')
    P(135, '- _ - .')                                     # the bob after the trucks' fireball (134)
    c.section('Code', c.bar(136))
    P(136, 's-&s+ . s0 . s-&s+ . s0 .')
    P(138, 's-&s+ . . .')
    return _finish(c, k.shuffled)


def _finish(c, shuffled):
    """Put shuffled shooters back where the shuffle would hurt, and hand the raised spots to the world."""
    # The shuffle never puts a floor shooter behind an obstacle it stood in front of, its run across one, or him over
    # the roof's edge or into the elevators' doors: there he goes back on his point.
    where = places(c)
    barriers = sorted([s * SPEED + .5 for s, row in c.rows.items() if row['obstacles']] + [where['gap'][0], where['doors']])
    reach = {'Near': 4.0, 'Middle': 12.0}
    for key, target in shuffled:
        offset = target['enemyOffset'].split(',')
        dz = float(offset[2])
        point = key * SPEED + reach[target['distance']]
        near = lambda lo, hi: any(lo <= b <= hi for b in barriers)
        runs = not target['enemySequence'].startswith('BeatSpawn')
        if dz and (near(min(point, point + dz) - .8, max(point, point + dz) + .8) or
                   runs and near(point + dz, point + dz + 6.3) and not near(point, point + 6.3)):
            offset[2] = '0'
            target['enemyOffset'] = ','.join(offset)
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
        # The three rooms of the lobby: the entrance hall to 'hall', the column hall to 'lifts', the elevator lobby to
        # 'doors'; each change on a bay of eight metres (the bays start at -16).
        'hall': -16.0 + 8.0 * round((z(BARS['drop1']) - 4.0 + 16.0) / 8.0),
        'lifts': -16.0 + 8.0 * round((z(BARS['agents'] - 1) + 16.0) / 8.0),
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
