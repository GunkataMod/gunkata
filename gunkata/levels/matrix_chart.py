"""The chart of System Failure, and where its places are.

Juno Reactor's highway-chase track, 137 BPM. A four-on-the-floor kick with a clap on every beat from the first drop
on, a snare that comes and goes, rolling sixteenth kicks in the second and last grooves. Strikes go on beats (every
beat has a drum under it in the grooves) and lean to the snare bars; shots go on beats and on the tune's notes.

Enemies arrive through what the world stages: guards step out from behind the security desk, police come down the
lobby, raised shooters stand on the mezzanine balconies; on the roof on vents, the water tower and the stair house;
on the freeway every one beside the trailer stands on the roof of a car (the cars are placed under them from the
lists below) and most of them land there from a leap. Units: beats; times are seconds, places metres (z = 3 t).
"""
import os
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



# Which chart LEVEL plays: 'r6' (the passage rework: one lead and one cell a passage, pop-ins on the beat), 'r5' (its
# first take), 'r4' (round 4: the bend, the tens' craft) or 'r3'. One line to revert; GUNKATA_MATRIX_CHART overrides it.
CHART = 'r6'


def matrix_chart(duration):
    """The chart the level plays (CHART selects it)."""
    which = os.environ.get('GUNKATA_MATRIX_CHART') or CHART     # a trial chart builds without changing the default
    chart = {'r3': matrix_chart_r3, 'r4': matrix_chart_r4, 'r5': matrix_chart_r5, 'r6': matrix_chart_r6}[which](duration)
    if which == 'r6':
        from .r5 import temper_early
        temper_early(chart)                 # at most 30% of shooters fire a quarter second after appearing
    return chart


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


def matrix_chart_r4(duration, sway=False):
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
    if sway:
        _sway(c, k)
    else:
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


def _sway(c, k):
    """The intro as the owner heard it: "a synth sound that's like a sway; it would be nice if there was things to
    dodge to that". The pad's filter opens once a bar and peaks a sixteenth after beat 3 (tools/song_gestures.py:
    sweep@3.25 in bars 4, 5, 6 and again in 9, 10, 11; bars 7-8 and 12-13 are still). No hit and no clean note carries
    it, so rounds 3 and 4 could not see it, and round 4 rested the body here because the bars are quiet.

    Statement: three leans, one a bar, the body deepest on the sweep's peak, side to side. Two still bars: stand.
    Return: the sway again, each lean carrying a Near agent on its open side (two things at once). Then air: the
    riser of 13 stays empty for the drop."""
    at = lambda bar, tokens: c.phrase(c.bar(bar, 3.25), tokens)
    at(4, '|L'); at(5, '|R'); at(6, '|L')
    k.desk(9, 1, 'n+1')                                   # the lone snare, as before
    at(9, '|R&nN-1:bs'); at(10, '|L&nN+1:bs'); at(11, '|R&nN-1:bs')


def matrix_chart_r5(duration):
    """Round 5: every passage follows ONE thing in the music with ONE cell, stated, repeated and grown; big moves.

    The owner, playing round 4 (2026-12-02): "kind of easy, not that much punching... I don't feel like I'm moving my
    body too much... everything feels kind of random, not like I'm building to something... samey all the way
    through, not like there's intentional things to do", and of the intro "there's a synth sound that's like a sway.
    It would be nice if there was things to dodge to that". What three outside readings and a held-out test of the
    built-in charts found (docs/patterns.md, "Passages"): the built-in charts are predictable inside a passage and
    contrasted between passages; round 4 was the reverse, a new figure nearly every bar at one constant size. Its
    vocabulary was small too: columns -1..+1, pillars |L and |R only, guards within half a metre, mostly pop-ins.

    So each passage below names its LEAD (what a listener follows), its CELL (one or two bars), its one AXIS of
    growth and its ENDING. Columns go out to 2 and 3, pillars include the centre one and the gate, guards go wide,
    floor enemies run in. Bars are 1-based; `at(bar, beat, tokens)` writes off the beat.
    """
    c, k = _kit(duration)
    P, place, foe, desk, car, lift, ride = k.P, k.place, k.foe, k.desk, k.car, k.lift, k.ride
    at = lambda bar, beat, tokens: c.phrase(c.bar(bar, beat), tokens)

    # ================================================================ 1. THE LOBBY
    # ---- 1-13. LEAD: the pad's sway (its filter opens once a bar, peak a sixteenth after beat 3: bars 4-6, 9-11).
    # CELL: one lean a bar, deepest on the peak, side to side. AXIS: what the lean carries (nothing, a bar, an agent).
    # ENDING: the echo (a centre pillar: choose), the gate on the riser, and the drop.
    c.section('Lobby', 0)
    # The owner, hearing it (2026-12-03): "so much better... it would be cool if you do the sway and then a shoot.
    # Sway, shoot, sway, shoot. Maybe not every time, but some of the times." So an agent hangs in the air on the
    # side the body swayed to, shot on the next downbeat: after the second and third sways, and after the fourth.
    at(4, 3.25, '|L'); at(5, 3.25, '|R'); P(6, 'nN-1:bs'); at(6, 3.25, '|L'); P(7, 'nN+1:bs')     # 7-8 still: stand
    desk(9, 1, 'n+1')                                                    # the lone snare
    at(9, 3.25, '|R'); P(10, 'nN-1:bs'); at(10, 3.25, '|L&nN+1:bs'); at(11, 3.25, '|R&nN-1:bs')
    at(12, 3.25, '|C')                                                   # the weak echo
    at(13, 4, '|G')                                                      # braced in the gate as the riser tops out

    # ---- 14-21. LEAD: the kick, four to the bar. CELL (two bars): near-left, gallery-right, near-right,
    # gallery-left, the gun crossing the hall each beat; then a Tough dead ahead and a wide pair. AXIS: kind.
    c.section('Shootout', c.bar(14))
    P(14, 'n-1&n+1 . nN0 .')                                             # the beat is here
    P(15, 'n-1^ nN+1 n+1^ nN-1'); P(16, 't0 . n-1&n+1 .')
    P(17, 'n+1^ nN-1 n-1^ nN+1'); P(18, 't0 . n-1&n+1 .')
    P(19, 'n-1^ tN+1 n+1^ tN-1'); P(20, 'c0 . n-1&n+1 .')                # 21 a breath

    # ---- 22-29. LEAD: the clap on 2 and 4. The riot line and its volley, then the kung-fu CELL: a wide guard on
    # each clap, left then right, a gallery shot between. AXIS: none (three times exact). ENDING: both hands, wide.
    c.section('Police', c.bar(22))
    place(c.bar(22), -1, 0, 't', 'N', 'rss', dz=.3); place(c.bar(22), 1, 0, 't', 'N', 'rss', dz=-.2)
    place(c.bar(22, 2), 0, 0, 't', 'N', 'bs')
    P(22, '. . . . . - . -')
    P(24, '. s-- n+1^ s++'); P(25, '. s-- n-1^ s++'); P(26, '. s-- n+1^ s++')
    P(27, '. s-- s0 s++')
    P(28, 'n-1:bs&n-1^&n+1:bs n+1^ . . nN-1 nN+1 . .')

    # ---- 30-37. LEAD: the snare runs over the kick. CELL: bob and weave: down on 1, an agent up in your face on
    # 2, a lean on 3, a far runner on the open side on 4. AXIS: depth, then kind. ENDING: a slalom, a wall, the agent.
    c.section('Snare runs', c.bar(30))
    P(30, '- nN+1 |L n+1^'); P(31, '- nN-1 |R n-1^')
    P(32, '_ nN+1 |L n+1^'); P(33, '_ nN-1 |R n-1^')
    P(34, '|L |R |L |R')
    P(35, 's-- s0 s++ .')                                                # the snare run's last bar: fists
    P(36, '. . . . cN0 . . .')

    # ---- 38-45. LEAD: the hi-hat's half beats. The agents' staircases, as rounds 3 and 4 had them (a cell already).
    c.section('Agents', c.bar(38))
    P(38, '. n-1^ n0 . . . nN+1 . . n+1^ n0 . . . n-1^ .', step=.5)
    lift(38, 1, 't-1'); lift(39, 1, 't+1')
    P(40, 'nN-1&nN+1 n+1^ . . c0 . . n-1')
    P(42, '. n-1^ n0 . . . nN+1 . . n+1^ . . . . . .', step=.5, mirror=True)
    lift(42, 1, 't+1'); lift(43, 1, 't-1')
    c.foe(c.bar(43, 2), 0, 0, 'n', 'M', dx=-.9)
    P(44, 'n-1:bs&n0^&n+1:bs . . . . . . .')

    # ---- 46-53. LEAD: the kick again, the lobby's last eight. CELL: the lean that carries its agent (1 and 3), the
    # gun thrown across the hall between (2 and 4). AXIS: kind (Toughs). ENDING: the slalom, the bends, the heavy.
    c.section('Lobby climax', c.bar(46))
    P(46, '|L&nN+1 n+1^ |R&nN-1 n-1^'); P(47, '|L&nN+1 n+1^ |R&nN-1 n-1^')
    P(48, '|L&nN+1 n+1^ |R&nN-1 n-1^'); P(49, '|L&nN+1 n+1^ |R&nN-1 n-1^')
    P(50, '|L |R |L |R')
    P(51, '-&|L . -&|R .')
    foe(c.bar(52), 0, 0, 'c', 'M', dz=-.6)
    P(52, '. . . . n-1:bs n+1^ n+1:bs .')

    c.section('Elevator', c.bar(54))                                     # 54-57: the valley. The tune alone; ride.

    # ================================================================ 2. THE ROOF
    # ---- 58-61. LEAD: the bare kick. CELL: the gun swung from parapet to parapet on 1 and 3. AXIS: a Near agent
    # between (59), kind (60), the gantries (61).
    c.section('Roof', c.bar(58))
    P(58, 'n-2 . n+2 .'); P(59, 'n-2 nN0 n+2 nN0')
    # 60's Near agents pop in: run in, they started among the pillars of 62's slalom. 61's last is Near (at 12 m
    # the slalom's |R hid him) and pops in (run in, he started inside the plant screens' mouth).
    # The owner, playing it: this opening was "a little bit overwhelming in terms of the amount of enemies and dodges
    # all at once", with two-shot enemies he could not get to behind the pillars. So no Toughs here and 61 thins
    # out before the slalom. (61's second runner is out on the parapet, column 2: in column 1 the slalom's first
    # pillar and the next bar's bend hid him.)
    P(60, 'n-2 nN0:bs n+2 nN0:bs'); P(61, 'n-1 . n+2 .')
    # ---- 62-65. LEAD: the tom roll. The body takes it: a slalom, two bends, then fists (dodge, then strike).
    P(62, '|L |R |L |R')
    P(63, '-&|L . -&|R .')
    P(64, 's-- s0 s++ s0')
    P(65, 's-- s0 s++ .')
    # ---- 66-79. LEAD: the thump under the singing. CELL (two bars): a lean each way carrying a wide runner; then
    # down, and a pair. AXIS: height, kind. ENDING: a slalom where the voice stops (73). Then the voice's long
    # phrase leads (74-76): the gun traces it across the roof, no body; two leans and two fists end it (77).
    c.section('Helicopter', c.bar(66))
    P(66, 'n-1^ . n+1^ .')                                               # the arms' breath after the fists
    # The screens' corridor ends with the fists of 64-65 (matrix_roof.plant builds it round one block only), so the
    # roof is open here and the cell's agents are on the floor, Near: one carried on the first lean's open side,
    # and a pair up in your face on the fourth beat after the duck (on the third they appear under the duck's beam).
    P(67, '|L . |R .'); P(68, '_ . . nN-1:bs&nN+1:bs')
    P(69, '|R&nN-1 . |L .'); P(70, '_ . . nN-1:bs&nN+1:bs')
    P(71, '|L&nN+1 . |R .')
    c.section('Kung fu', c.bar(72))
    P(72, '_ . . nN-1:bs&nN+1:bs')
    P(73, '|L |R |L n0')
    P(74, 'n-1 . n0:bs . . n+2 . .', step=.5)
    P(75, 'n+1 . . . n-1:bs . . .', step=.5)
    P(76, '. n-1:bs . t+1:bs . . n+1:bs .', step=.5)
    P(77, '|L |R s- s+')
    P(78, 'cN0 . . .')                                                   # the held note: four hits fill the bar
    P(79, 'n-1&n+1 . . .')                                               # the agent of the bullet dodge stands up on 3
    c.section('Bullets', c.bar(80))
    c.rising(c.bar(81))                                                  # silence: the bullets come slowly
    c.dodge.append(c.time(c.bar(81)))

    # ================================================================ 3. THE FREEWAY
    # ---- 82-94. LEAD: the riff over four on the floor, the biggest jump. CELL: the BEND (lean and bar at once) on
    # the and of 2, the agent up across the body a beat later, and a wide runner on the kick of 4, on the side the
    # next bar's bend leaves open. AXIS: kind. ENDING: slalom, a swing across the whole roof, the heavy alone.
    # (The wide runner was on 1, a raised agent: with a bend every bar, beat 1 sits between two bends' shells and
    # nothing there could be seen. A beat earlier and Near, he is clear of both.)
    c.section('Crash', c.bar(82))
    P(82, 'nN-1:bs&nN0:bs&nN+1:bs . . nN-2')
    P(83, '. . . |R&- . nN+1 nN+2 .', step=.5); P(84, '. . . |R&- . nN+1 nN+2 .', step=.5, mirror=True)
    P(85, '. . . |R&- . nN+1 nN+2 .', step=.5); P(86, '. . . |R&- . nN+1 . .', step=.5, mirror=True)
    # 87-90: the gun's turn (no body): Toughs where nothing has to be dodged, the built-in charts' habit.
    P(87, 't-1 . t+1 .'); P(88, 'n-1 n+1 nN0 .')
    P(89, 't+1 . t-1 .'); P(90, 'n+1 n-1 . .')
    P(91, '|R |L |R |L')
    P(92, 's-- . s++ .')
    P(93, 's0 s-- s0 s++')
    P(94, 'cN0 . . .')                                                   # 95: the leap

    # ---- 96-111. LEAD: the kick and the toms' answers. CELL: the car hop: an agent lands on a car roof left (1),
    # sway right (2), one lands right (3), sway left (4). AXIS: the cars come close (99-100), the lean carries a wide
    # runner (106-108). In the middle the toms' run is fists, wide (102-103), and the twin (104).
    c.section('Freeway', c.bar(96))
    P(96, 's-&s+ . . .')
    P(97, '. |L . |R')
    car(98, 1, 'n-1'); car(98, 3, 'n+1')
    P(99, '. |L . |R')
    car(100, 1, 'n-1', dist='N'); car(100, 3, 'n+1', dist='N')
    P(101, 'tN0:bs . . .')
    ride(101, 3)
    P(102, 's-- s++ . s-- s++ . s-- s++')
    foe(c.bar(104), 0, 0, 'c', 'M', 'walk', dz=0.0)                     # on his point: shuffled on, he walked through a pillar
    P(104, '. . . . . nN0:bs .')
    P(107, '. |L . |R')
    car(108, 1, 'n-1', dist='N'); car(108, 3, 'n+1', dist='N'); P(108, '. . . n-1^')     # (n0^: behind 109's |L)
    P(109, '. |L . |R')                                                  # the sway alone, into the fists
    P(110, 's-- s0 s++ .')
    P(111, 'tN0:bs . . .')
    c.section('Overpass', c.bar(112))
    P(112, 'n-1^&n+1^ . . . _ . . .')
    place(c.bar(113, 4), 0, 0, 't', 'M', 'drop', dz=1.3)

    # ---- 114-129. LEAD: the loop (kick, hats, the bass's two notes): the music does not build, so the space does.
    # CELL (two bars): a lean with a wide runner and a bar under a raised one; then the gun stepped across all four
    # lanes on the four kicks. Three times. The synth drops out (120-121): squeeze through the gates, down twice.
    # It returns grown (122-125: the bend, Toughs, height). ENDING, as the percussion streams in: slalom (126),
    # bends (127), the heavy at a centre pillar with the widest pair (128), fists opening wide (129).
    def swing(bar, first, kind='n', low=False):
        """The shoot bar, the gun stepped across all four lanes: a car roof (1) and the gantry beyond it (2) on one
        side, then the car (3) and the gantry (4) on the other. The cars are Near: at 12 m the next bar's duck stood
        between. The gantry agents are out in columns 2: in column 1 a bar's or pillar's shell hid them. `low`: the
        first gantry agent stands on the raised lane under it instead (he appears while the overpass is overhead)."""
        car(bar, 1, f'{kind}{first:+d}', dist='N'); car(bar, 3, f'{kind}{-first:+d}', dist='N')
        P(bar, f'. n{2 * first:+d}{":bs" if low else "^"} . n{-2 * first:+d}^')
    P(114, '. . |L .'); swing(115, 1, low=True)
    c.section('Pursuit', c.bar(116))
    P(116, '- . |R .'); swing(117, -1)
    P(118, '- . |L .'); swing(119, 1)
    P(120, '|C |G |C |G')
    P(121, '_ . . .')
    P(122, '-&|R . |L .'); swing(123, 1, 't')
    P(124, '-&|L . |R .'); swing(125, -1, 't')
    c.section('Climax', c.bar(126))
    P(126, '|R |L |R |L')
    P(127, '-&|R . |L .')
    P(128, 'cN0 . . .')
    P(129, 's0 s0 s-- s++')
    # ---- 130-138. The arms rest on the gun: agents on the cars, the heavy; the trucks go up (134); the bob; the code.
    car(130, 1, 'n-1'); car(130, 3, 'n+1')
    car(131, 1, 'n+1', dist='N'); car(131, 3, 'n-1', dist='N')
    P(132, 'cN0 . . . n-1^ . n+1^ .')
    car(133, 1, 'n-1'); car(133, 3, 'n+1')
    P(135, '- _ - .')
    c.section('Code', c.bar(136))
    P(136, 's--&s++ . s0 . s--&s++ . s0 .')
    P(138, 's--&s++ . . .')
    return _finish(c, k.shuffled)


def matrix_chart_r6(duration):
    """Round 6: round 5 with every pop-in APPEARING on the beat it is written on, as the built-in charts do; then its
    second pass (2026-12-03), after two reviews against the game's 43 charts.

    The owner, playing round 5 (2026-12-03, "huge upgrade... a lot more Pistol Whip feeling... a lot less random"):
    "I'm wondering if Cloudhead has it right with having the enemies appear on beat rather than have to shoot on
    beat... that might be some of the missing sauce... the shield guys are definitely ones to put on beat."
    So here a pop-in's token is the beat it APPEARS on (the music's accent is the enemy arriving; the shot follows),
    runners and guards arrive on their beat as before. A lean that carries a pop-in now reads dodge, then shoot.

    The second pass keeps the passages, the intro's sway, the Near slalom (46-49), the squats and the set pieces, and
    changes what the reviews measured as one author's habits:
    - entries: pop-ins that fire early (`bsE`: the built-in default) from the gallery, the cars and the trailer;
      runners that shoot as they come (`rfs`) and pop in and run (`brss`) in the lobby and on the roof; walkers;
      patient targets that never fire (`bsN`) in the intro and far off down the freeway; plain `bs` is now rare;
    - the freeway (94-112) is the gun's: nineteen bars with no body move, the car hop shot, the toms' runs traced
      by the gun instead of the fists; the body is in its passages (intro, snare runs, the slalom, the shaft, the
      roof's toms, the helicopter, the bends, the pursuit);
    - strikes: 30-odd instead of 50, runs on the drummer's dotted figures (0, 0.75, 1.5), more of them centred, no
      bar of guards repeated, no guard for each hand: the level ends on the bend and ONE centred fist;
    - feet in the drumless bars as the doors blow and the shaft rises (55-57);
    - volleys at the drops: three on the crash's kick and a fourth on the next (82), four inside three sixteenths
      in the code (136); the build refuses four shooters on one beat, so no wall of four on a single beat;
    - Far targets down the hall, across the roof and on the far cars; cues on the toms' and the snare's off-beats.
    """
    c, k = _kit(duration)
    c.pop_lead = 0                                                       # appear on the beat (the helpers read it live)
    P, place, foe, desk, lift, ride = k.P, k.place, k.foe, k.desk, k.lift, k.ride
    at = lambda bar, beat, tokens: c.phrase(c.bar(bar, beat), tokens)
    reach = {'N': 4.0, 'M': 12.0, 'F': 24.0}

    def pinned(bar, beat, col, row, kind, dz, seq=None):
        """A Middle shooter at `dz`, written through foe() so that he still takes his turn in the crowd's cycle:
        every shooter after him keeps the place round 5 gave him."""
        before = {key: len(r['targets']) for key, r in c.rows.items()}
        perches = len(c.perches)
        foe(c.bar(bar, beat), col, row, kind, 'M', seq)
        for key, r in c.rows.items():
            if len(r['targets']) > before.get(key, 0):
                offset = r['targets'][-1]['enemyOffset'].split(',')
                shift = dz - float(offset[2])
                offset[2] = f'{dz:g}'
                r['targets'][-1]['enemyOffset'] = ','.join(offset)
                if len(c.perches) > perches:
                    x, y, z = c.perches[-1]
                    c.perches[-1] = (x, y, z + shift)

    def deepen(bar, beat, dz):
        """Stand the floor enemy just written on `bar`, `beat` at `dz` instead of where the crowd's cycle put him
        (he keeps his turn in it, so everybody after him stays put), and keep _finish from putting him back."""
        target = c.rows[round(c.time(c.bar(bar, beat)), 5)]['targets'][-1]
        offset = target['enemyOffset'].split(',')
        offset[2] = f'{dz:g}'
        target['enemyOffset'] = ','.join(offset)
        k.shuffled[:] = [pair for pair in k.shuffled if pair[1] is not target]

    deal = [0]
    stagger = (0.0, 1.2, -.8, 1.8, .5)       # the cars at 12 and 24 m stand a little nearer or further, like traffic

    def car(bar, beat, token, dist='M', seq='bsE', leap=True):
        """The kit's car() with an entry of its own: an agent (or a soldier) on the roof of a car beside the trailer,
        appearing on `bar`, `beat`; with `leap` he is seen to land there off another car. By default he fires a
        quarter second after he lands (`bsE`); `bsN` is a patient one, far off, who never fires. `dist` 'N', 'M' or
        'F': the car is 4, 12 or 24 m ahead of the player as he appears."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        dz = 0.0
        if dist != 'N':
            dz = stagger[deal[0] % len(stagger)]
            deal[0] += 1
        place(shot, col, 0, token[0], dist, seq, dz=dz)
        appears = c.time(shot - c.pop_lead)
        spot = (appears, col * 3.0, appears * SPEED + reach[dist] + dz)
        c.cars.append(spot)
        if leap:
            c.leaps.append(spot)

    # ================================================================ 1. THE LOBBY
    # ---- 1-13. LEAD: the pad's sway (its filter opens once a bar, peak a sixteenth after beat 3: bars 4-6, 9-11).
    # CELL: one lean a bar, deepest on the peak, side to side. AXIS: what the lean carries (nothing, a bar, an agent).
    # ENDING: the echo (a centre pillar: choose), the gate on the riser, and the drop.
    c.section('Lobby', 0)
    # The owner, hearing it (2026-12-03): "so much better... it would be cool if you do the sway and then a shoot.
    # Sway, shoot, sway, shoot. Maybe not every time, but some of the times." So an agent hangs in the air on the
    # side the body swayed to, shot on the next downbeat: after the second and third sways, and after the fourth.
    # (The owner played this and loved it: unchanged but for the three agents shot after a sway, who now never fire:
    # patient targets in the quiet, as the built-in charts use them.)
    at(4, 3.25, '|L'); at(5, 3.25, '|R'); P(6, 'nN-1:bsN'); at(6, 3.25, '|L'); P(7, 'nN+1:bsN')     # 7-8 still: stand
    # The desk guard rises a beat before the lone snare and is shot on it: rising on the snare itself he stood
    # 2.6 m deeper, where 9's sway pillar covered him half a second later.
    desk(8, 4, 'n+1')
    at(9, 3.25, '|R'); P(10, 'nN-1:bsN'); at(10, 3.25, '|L&nN+1:bs'); at(11, 3.25, '|R&nN-1:bs')
    at(12, 3.25, '|C')                                                   # the weak echo
    at(13, 4, '|G')                                                      # braced in the gate as the riser tops out

    # ---- 14-21. LEAD: the kick, four to the bar. CELL (two bars): gallery-left, near-right, gallery-right,
    # near-left, the gun crossing the hall each beat; then a Tough dead ahead on the second kick and a pair. AXIS:
    # kind. The drop opens with a line of three across the hall. The gallery fires first (`bsE`), the Near police
    # run in shooting (`rfs`).
    c.section('Shootout', c.bar(14))
    P(14, 'n-1&n0:bsE&n+1 . nN0:rfs n-1^:bsE')                           # the beat is here
    P(15, 'n-1^:stE nN+1:rfs n+1^:stE nN-1:rfs'); P(16, '. t0 . .'); pinned(16, 3, -1, 0, 'n', 1.0); pinned(16, 3, 1, 0, 'n', 0.0)
    P(17, 'n+1^:bsE nN-1:rfs n-1^:bsE nN+1:rfs'); P(18, '. t0 n-1&n+1 nN0:bsE')
    P(19, 'n-1^:stE tN+1:rfs n+1^:stE tN-1:rfs'); pinned(20, 1, 0, 0, 'c', -1.5); P(20, '. . n-1&n+1 .')     # 21 a breath

    # ---- 22-29. LEAD: the clap on 2 and 4. The riot line and its volley, then the kung-fu CELL: a guard on each
    # clap, a gallery shot between. AXIS: width and hand (narrow, centred, then wide), not a stamp. ENDING: the
    # widest pair crossed, and the gallery opens up.
    c.section('Police', c.bar(22))
    place(c.bar(22), -1, 0, 't', 'N', 'rss', dz=.3); place(c.bar(22), 1, 0, 't', 'N', 'rss', dz=-.2)
    place(c.bar(22, 2), 0, 0, 't', 'N', 'bsE')
    P(22, '. . . . . - . -')
    P(24, '. s- n+1^:bsE s+'); P(25, '. s0 n-1^:bsE s+'); P(26, '. s0 n+1^:bsE s-')
    P(27, 's0 s++ . s--')
    P(28, 'n-1:bsE&n+1:bsE n-1^:stE&n+1^:bsE tN+1:rfs . nN-1 nN+1 . .')     # the floor, then the gallery opens up

    # ---- 30-37. LEAD: the snare runs over the kick. CELL: bob and weave: down on 1, an agent up in your face on
    # 2, the gallery agent on the and of 2, a lean on 3 held through 4. AXIS: depth, then kind. ENDING: a slalom
    # whose last lean carries the first fist, three more on the kicks, the heavy.
    # (Appearing on 4, where round 5 shot him, the gallery agent stood behind the next bar's duck beam from the
    # moment he appeared: whatever appears in the two beats before a beam is hidden by it. On the and of 2, a snare or
    # a note in each of these bars, he is up before the lean and shot through it.)
    c.section('Snare runs', c.bar(30))
    P(30, '- . nN+1 . |L . |L .', step=.5); pinned(30, 2.5, 1, 1, 'n', -.8, 'bsE')     # (further back, 31's
    P(31, '- . nN-1 n-1^:bsE |R . |R .', step=.5)                       # beam and pillar covered him)
    P(32, '_ . nN+1 n+1^:bsE |L . |L .', step=.5); P(33, '_ . nN-1 n-1^:bsE |R . |R .', step=.5)
    P(34, '|L |R |L |R&s-')                                             # the last lean carries the first fist
    P(35, 's+ s0 . s-')                                                  # the snare run's last bar: fists
    P(36, '. . . . cN0 . . .')

    # ---- 38-45. LEAD: the hi-hat's half beats. The agents' staircases, as rounds 3 and 4 had them (a cell already).
    # The centre agents run in shooting; one waits far down the hall in the quiet bar before the climax.
    c.section('Agents', c.bar(38))
    P(38, '. n-1^:bs n0:rfs . . . nN+1 . . n+1^:bs n0:rfs . . . n-1^:bs .', step=.5)
    lift(38, 1, 't-1'); lift(39, 3, 't+1')
    deepen(39, 3, 1.5)                                  # (2.4 m deeper: 40's Near agent runs in down his column)
    P(40, 'nN-1&nN+1 n+1^:bs . . c0 . nF+1:bsE n-1')
    P(42, '. n-1^:bs n0:rfs . . . nN+1 . . n+1^:bs . . . . . .', step=.5, mirror=True)
    lift(42, 1, 't+1'); lift(43, 3, 't-1')
    c.foe(c.bar(43, 2), 0, 0, 'n', 'M', dx=-.9)
    P(44, 't-1:bsE&n+1:bsE n0^:bsE . . . . . .', step=.5)     # the centre one on the snare after: on 1, 46's pillar hid him

    # ---- 46-53. LEAD: the kick again, the lobby's last eight. CELL: the lean that carries its agent (1 and 3), the
    # gun thrown across the hall between (2 and 4). AXIS: the fourth beat drops out (48), then the gallery shot
    # moves onto the hat's pickup and the open side takes the fourth (49). ENDING: the slalom, the bends, the heavy
    # with the toms' two answers from the gallery.
    # The gallery agent appears across the hall from the Near agent the lean carried: on the same side the next
    # lean's pillar covered him from the moment he appeared. In 49 the slalom of 50 covers the gallery on both
    # sides, so the passage's last agent comes down Near, on the open side.
    c.section('Lobby climax', c.bar(46))
    P(46, '|L&nN+1 n-1^:bsE |R&nN-1 n+1^:bsE'); P(47, '|L&nN+1 n-1^:bsE |R&nN-1 n+1^:bsE')
    P(48, '|L&nN+1 n-1^:bsE |R&nN-1 .')
    at(49, 1, '|L&nN+1'); at(49, 2.5, 'n-1^:bsE'); at(49, 3, '|R&nN-1'); at(49, 4, 'nN+1')
    P(50, '|L |R |L |R')
    P(51, '-&|L . -&|R .')
    foe(c.bar(52), 0, 0, 'c', 'M', dz=-1.5)                           # (at -0.6 his run began in 55's column)
    at(52, 2.5, 'n-1^:bsE'); at(52, 3.5, 'n+1^:bsE')                  # the toms
    P(53, 'n-1:bsE n+1^:bsE t+1:bsE .')
    deepen(53, 3, -1.0)                                 # (a metre nearer: clear of the elevator doors that blow on 54)

    # ---- 54-57. The drums stop; the tune alone. The doors blow (54: a breath), then the body keeps the pulse the
    # drums dropped, the gun holstered: a sway each way under the voice in the elevator lobby (55), again as the
    # shaft takes him up (56, a bend on its fourth), the centre and the gate as it tops out (57). In the shaft the
    # obstacles are its steel framing (matrix_places: the Shaft shells).
    c.section('Elevator', c.bar(54))
    P(55, '|L . |R .'); P(56, '. |L . -&|R'); P(57, '|C . |G .')

    # ================================================================ 2. THE ROOF
    # ---- 58-61. LEAD: the bare kick. CELL: the gun swung from parapet to parapet on 1 and 3. AXIS: a Near agent
    # between (59), kind of entry (60: popping in and running), the gantries (61). The parapet agents stand and
    # fire early; one waits far across the roof.
    c.section('Roof', c.bar(58))
    P(58, 'n-2:stE . n+2:stE nF-1:bsN'); P(59, 'n-2 nN0:rfs n+2 nN0:rfs')
    # 60's Near agents pop in: run in, they started among the pillars of 62's slalom. 61's last is Near (at 12 m
    # the slalom's |R hid him) and pops in (run in, he started inside the plant screens' mouth).
    # The owner, playing it: this opening was "a little bit overwhelming in terms of the amount of enemies and dodges
    # all at once", with two-shot enemies he could not get to behind the pillars. So no Toughs here and 61 thins
    # out before the slalom. (61's second runner is out on the parapet, column 2: in column 1 the slalom's first
    # pillar and the next bar's bend hid him.)
    P(60, 'n-2:brss nN0:bsE n+2 nN0:bsE'); P(61, 'n-1 . . .'); pinned(61, 3, 2, 0, 'n', 0.0)
    # ---- 62-65. LEAD: the tom roll. The body takes it: a slalom, two bends, then fists on the roll's kicks (1, 2,
    # the and of 3, the and of 4; then the and of 1 and the and of 2): dodge, then strike.
    P(62, '|L |R |L |R')
    P(63, '-&|L . -&|R .')
    at(64, 1, 's0'); at(64, 2, 's-'); at(64, 3.5, 's+'); at(64, 4.5, 's0')
    at(65, 1.5, 's-'); at(65, 2.5, 's+')
    # ---- 66-79. LEAD: the thump under the singing. CELL (two bars): a lean each way carrying a wide runner; then
    # down, and a pair. AXIS: height, kind. ENDING: a slalom where the voice stops (73). Then the voice's long
    # phrase leads (74-76): the gun traces it across the roof, no body; two leans and two fists end it (77).
    c.section('Helicopter', c.bar(66))
    # The arms' breath after the fists: two on the floor (raised, the plant screens just passed hid them), on 1 and
    # on the and of 2 (on 3 the right one stood behind 68's duck beam).
    pinned(66, 1, -1, 0, 'n', 1.3); pinned(66, 2.5, 1, 0, 'n', -.9)
    # The screens' corridor ends with the fists of 64-65 (matrix_roof.plant builds it round one block only), so the
    # roof is open here and the cell's agents are on the floor, Near: one carried on the first lean's open side,
    # and a pair up in your face on the third beat after the duck (appearing on the fourth, the one on the side of
    # the next bar's lean was behind its pillar). The last pair has a Tough in it, two beats clear of each dodge.
    P(67, '|L . |R .'); P(68, '_ . nN-1:bsE&nN+1:bsE .')
    P(69, '|R&nN-1 . |L .'); P(70, '_ . nN-1:bsE&nN+1:bsE .')
    P(71, '|L&nN+1 . |R .')
    c.section('Kung fu', c.bar(72))
    P(72, '_ . nN-1:bsE&tN+1:bsE .')
    P(73, '|L |R |L n0')
    P(74, 't-1 . n0:bsE . . n+2 . .', step=.5)
    P(75, 'n+1 . . . n-1:brss . . .', step=.5)
    # (The Tough is the first of 76, two and a half beats clear of 77's lean; the last comes Near, as at Middle
    # range 77's pillar covered him.)
    pinned(76, 1.5, -1, 0, 't', 0.0, 'stE'); P(76, '. . . n+1:bsE . . nN+1:bsE .', step=.5)     # the Tough on his point
    P(77, '|L |R&s- . s+')
    at(78, 2, 'tN-1:bsE&tN+1:bsE'); at(78, 4, 'nN0:bsE')                 # the held note: two Toughs on the voice
    P(79, 'n-1&n+1 . . .')                                               # the agent of the bullet dodge stands up on 3
    c.section('Bullets', c.bar(80))
    c.rising(c.bar(81))                                                  # silence: the bullets come slowly
    c.dodge.append(c.time(c.bar(81)))

    # ================================================================ 3. THE FREEWAY
    # ---- 82-94. LEAD: the riff over four on the floor, the biggest jump. A volley of four (three on the kick, the
    # fourth on the next). CELL: a lean on the kick held into the BEND (lean and bar at once) on the and of 2, the
    # agent up across the body a beat later, and a wide runner on the kick of 4, on the side the next bar's bend
    # leaves open. AXIS: kind. ENDING: slalom, fists on the snare's figure, two agents on the last hits as the
    # drums stop for the leap.
    # (The wide runner was on 1, a raised agent: with a bend every bar, beat 1 sits between two bends' shells and
    # nothing there could be seen. A beat earlier and Near, he is clear of both.)
    c.section('Crash', c.bar(82))
    P(82, 'nN-1:bsE&nN0:bsE&nN+1:bsE nN-2:bsE . .')
    P(83, '|R . . |R&- . nN+1 nN+2 .', step=.5); P(84, '|R . . |R&- . nN+1 nN+2 .', step=.5, mirror=True)
    P(85, '|R . . |R&- . nN+1 nN+2 .', step=.5); P(86, '|R . . |R&- . nN+1 . .', step=.5, mirror=True)
    # 87-90: the gun's turn (no body): Toughs walking in where nothing has to be dodged, the built-in charts' habit,
    # on the second and fourth kicks; the snare's off-beat; one far off across the roof.
    P(87, '. t-1:walk . t+1:walk'); P(88, 'n-1:rss n+1:rss nN0 .'); at(88, 4.5, 'nN0:bsE')
    P(89, '. t+1:walk . t-1:walk'); P(90, 'n+1 n-1 . .')
    P(91, '|R |L |R |L&s+')                                             # the last lean carries the first fist
    at(92, 1, 's-'); at(92, 2, 's0'); at(92, 3.5, 's+')                 # the snare's figure: 1, 2, the and of 3
    at(93, 1, 's0'); at(93, 2, 's-'); at(93, 4, 's+')
    at(94, 1, 'nN-1:bsE'); at(94, 1.5, 'nN+1:bsE')                     # the last hits; 95: the leap

    # ---- 95-112. LEAD: the kick and the toms' answers. The gun's long passage: no body for eighteen bars. CELL (two
    # bars): the car hop: an agent lands on a car roof left (1) and right (3), one lands on the trailer ahead; then
    # the answer from the raised lane on the right and a car further off. AXIS: the cars come close (99-100),
    # Toughs (101, 106); the toms' runs (102-103, 110-111) are traced by the gun on their off-beats; the twin (104).
    c.section('Freeway', c.bar(96))
    car(96, 1, 'n-1'); car(96, 1, 't+1'); at(96, 2, 'n0:bsE'); at(96, 4, 'n+2:brss')
    at(97, 2, 'tN0:bsE'); car(97, 4, 'n-1', dist='F', seq='bsN')
    car(98, 1, 'n-1'); car(98, 3, 't+1'); at(98, 4.5, 'n0:bsE')
    at(99, 2, 'n+2:rfs'); car(99, 2.5, 'n-1', dist='N')
    car(100, 1, 'n-1', dist='N'); car(100, 3, 'n+1', dist='N'); at(100, 4.5, 'nF+2:bsE')
    P(101, '. tN0:bsE . .'); car(101, 4, 'n-1', dist='F', seq='bsN')
    ride(101, 3)
    car(102, 1.5, 'n-1', dist='N'); at(102, 2.5, 'n0:bsE'); car(102, 4.25, 'n+1', dist='N')     # the toms' run
    at(103, 1.25, 'n+2:bsE'); at(103, 2.75, 'n0:bsE'); at(103, 4, 't+2:bsE')
    foe(c.bar(104), 0, 0, 'c', 'M', 'walk', dz=0.0)                     # on his point: shuffled on, he walked through a pillar
    at(104, 1.5, 'n+2:bsE'); P(104, '. . . . . nN0:bsE .'); car(105, 4, 'n+1', dist='F', seq='bsN')
    car(106, 1.5, 't-1'); car(106, 4.5, 't+1')
    at(107, 2, 'n+2:rfs'); car(107, 3.5, 'n-1', dist='F', seq='bsN')
    car(108, 1, 'n-1', dist='N'); car(108, 3, 'n+1', dist='N'); P(108, '. . . n+1^:bsE')
    at(109, 2, 'n0:bsE'); car(109, 3, 'n-1', dist='F'); at(109, 4, 'n+2:brss')
    car(110, 1.5, 'n+1', dist='N'); at(110, 2.25, 'n0:bsE'); at(110, 3.75, 'n+2:bsE')   # the toms' run again (the twins' car is on the left)
    P(111, '. tN0:bsE . .')
    c.section('Overpass', c.bar(112))
    # The two on the overpass's deck appear on the beat before the bar, a little nearer, so they stand where round 5
    # put them (the world builds the deck there): appearing on 112 they were under its edge and it hid them.
    place(c.bar(111, 4), -1, 1, 'n', 'M', 'bsE', dz=-1.3); place(c.bar(111, 4), 1, 1, 'n', 'M', 'bsE', dz=-1.3)
    P(112, '. . . . _ . . .')
    place(c.bar(113, 4), 0, 0, 't', 'M', 'drop', dz=-1.3)                # lands where round 5's did, off the deck

    # ---- 114-129. LEAD: the loop (kick, hats, the bass's two notes): the music does not build, so the space does.
    # CELL (two bars): a lean with a car agent landing on its open side and a bar under a raised one; then the gun
    # stepped across all four lanes on the four kicks. Three times. The synth drops out (120-121): squeeze through
    # the gates, down twice. It returns grown (122-125: the bend, Toughs, height). ENDING, as the percussion streams
    # in: slalom (126), bends (127), the heavy at a centre pillar with the widest pair (128), fists on the toms (129).
    def swing(bar, first, kind='n', low=False):
        """The shoot bar, the gun stepped across all four lanes: a car roof on the open side of the dodge bar's lean
        (on its beat: the lean carries him), the gantry beyond it on the kick (1), then the gantry on the other side
        (2) and the car under it (the and of 2). Appearing on the beat, nothing can appear on the shoot bar's 3 or 4:
        the next bar's duck beam stood in front of them from the moment they appeared. The cars are Near: at 12 m a
        duck stood between. The gantry agents are out in columns 2: in column 1 a bar's or pillar's shell hid them.
        `low`: the first gantry agent stands on the raised lane under it instead (he appears while the overpass is
        overhead). `kind` 't': the two gantry agents are Toughs, two beats or more from any dodge."""
        car(bar - 1, 3, f'n{first:+d}', dist='N')
        P(bar, f'{kind}{2 * first:+d}{":bsE" if low else "^:stE"} {kind}{-2 * first:+d}^:stE . .')
        car(bar, 2.5, f'n{-first:+d}', dist='N')
    P(114, '. . |L .'); swing(115, 1, low=True)
    c.section('Pursuit', c.bar(116))
    P(116, '- . |R .'); swing(117, -1)
    P(118, '- . |L .'); swing(119, 1)
    P(120, '|C |G |C |G')
    P(121, '_ . . .')
    P(122, '-&|R . |L .'); swing(123, 1, 't')
    P(124, '-&|L . |R .'); swing(125, -1, 't')
    c.section('Climax', c.bar(126))
    P(126, '|R |L |R |L')
    P(127, '-&|R . |L .'); car(127, 3, 'n+1', dist='N')
    P(128, 'cN0 . . .')
    at(129, 1, 's0'); at(129, 1.75, 's-'); at(129, 2.5, 's+'); at(129, 4.5, 's0')
    # ---- 130-138. The arms rest on the gun: agents on the cars, the heavy; the trucks go up (134); the bob. The
    # code (136-137): the last volley, four inside three sixteenths, then two soldiers on the cars. ENDING: the bend on the
    # drums' last full bar, ONE centred fist on its last hit; the phone.
    car(130, 1, 'n-1', dist='F'); at(130, 2.5, 't0:bsE'); car(130, 3, 'n+1')
    car(131, 1, 'n+1', dist='N'); car(131, 2, 'n+1', dist='F', seq='bsN'); car(131, 3, 'n-1', dist='N')
    P(132, 'cN0:bs . . n+2:bsE n-1^:bsE . n+1^:bsE .')
    car(133, 1, 't-1'); car(133, 3, 'n+1', dist='N')                    # at 12 m he stood behind 135's duck beam
    P(135, '- _ - .')
    c.section('Code', c.bar(136))
    car(136, 1, 'n-1'); car(136, 1, 'n+1'); at(136, 1.5, 'nN0:bsE'); at(136, 1.75, 'n+2:bsE')
    car(137, 1, 't+1', dist='N'); car(137, 1.5, 't-1', dist='N')
    at(138, 1, '-&|R'); at(138, 3, 's0')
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
