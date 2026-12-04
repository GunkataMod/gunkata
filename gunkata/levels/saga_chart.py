"""The chart of Rebel Run, and where its places are.

Waves Grey's EDM remix of the space-opera main theme, 128 BPM. The drops come in two kinds and each comes twice: a
march (the kick on the first beat of every other bar, the snare on every eighth) and a four-on-the-floor (kick and
snare together on every beat). A shot is written on a kick or a note and a strike on a snare. Enemies arrive through
what the world stages: down the ore-crawler's ramp, up out of the trenches, out of the walker's belly, round the
trunks on speeder bikes, out of the bunker's door. The helpers below record where and when; the stage reads them.
"""
import os
from ..chartkit import Chart

BPM, OFFSET = 128, 0.023
SPEED = 3.0

# What tools/listen.py heard (separated drums), in bars (1-based) of four beats, 1.875 s each:
#   1-22    0.0 s   the intro: no groove, orchestral booms on bars 2-3, 5, 7, 12 and 17; quietest 13-16
#   23-30   41.3 s  the first drop (+4 dB): the march
#   31-38   56.3 s  a build: snare eighths, a sixteenth roll on 35-37, bar 38 nearly empty
#   39-53   71.3 s  the second drop: four on the floor; bar 46 drops the kick for a bar
#   54      99.4 s  the last kick of the drop on its downbeat, then the tune alone, falling away (55)
#   56-62   103.1 s the breakdown: no drums, quiet; a swell (+4 dB) on 59
#   63-70   116.3 s a swell (+4 dB) and a drumless build
#   71-78   131.3 s the third drop: the march again
#   79-86   146.3 s the build again, its roll on 83-85, bar 86 nearly empty
#   87-102  161.3 s the last drop: four on the floor; 94 is a fill; the last kick is on 102's downbeat (189.4 s)
#   103-    191.3 s the fade
BARS = {'boom': 5, 'speeder': 12, 'crawler': 19, 'drop1': 23, 'street': 27, 'bay': 31, 'build': 31, 'roll': 35,
        'drop2': 39, 'stop': 46, 'last2': 54, 'forest': 55, 'breakdown': 56, 'swell': 59, 'rise': 63, 'drop3': 71,
        'build2': 79, 'crush': 85, 'drop4': 87, 'fill': 94, 'blow': 100, 'burst': 101, 'end': 102}


class SagaChart(Chart):
    """The chartkit Chart with two things of this level's own:

    - A token may carry an offset in metres from its grid point, `n-1@-.6,2.5` (dx to the right, dz further down the
      lane; dx is mirrored with the phrase). `@0,0` keeps an enemy on its grid point.
    - Every Normal, Tough and heavy written without an offset is moved off its grid point by a small step from a fixed
      cycle (`NUDGE`): a line arrives as a ragged volley and two enemies in one column are not stacked, as in the
      built-in charts (docs/patterns.md, "Feel"; 74% of their enemies stand off the grid point). A Near enemy only
      steps back and out; a raised one only along its ledge (the structure under it is built where it stands).
    """
    NUDGE = ((0.0, 1.5), (.5, -1.0), (-.4, 0.0), (0.0, 2.0), (.7, -1.5), (-.6, 1.0), (.3, 2.5), (0.0, -.5))

    def __init__(self, *args, **more):
        super().__init__(*args, **more)
        self._given = None

    def _token(self, beat, token, mirror):
        if '@' in token:
            token, _, given = token.partition('@')
            dx, dz = (float(v) for v in given.split(','))
            self._given = (-dx if mirror else dx, dz)
        try:
            return super()._token(beat, token, mirror)
        finally:
            self._given = None

    def foe(self, beat, col=0, row=0, kind='n', dist='M', seq=None, *, dx=None, dy=0.0, dz=None, **more):
        if dx is None and dz is None:
            if self._given is not None:
                dx, dz = self._given
            elif kind in 'ntc':
                # Chosen by where and when the enemy is written, so an edit elsewhere does not move it.
                dx, dz = self.NUDGE[(int(round(beat * 4)) + 3 * col + 5 * row) % len(self.NUDGE)]
                out = 1 if col > 0 else -1 if col < 0 else 0
                if row > 0:                                   # along its ledge only
                    dx, dz = 0.0, max(-1.2, min(1.5, dz))
                elif dist == 'N':                             # back and out, never nearer the player
                    dx, dz = out * abs(dx) * .6, abs(dz) * .5
                elif not col:
                    dx *= .6
                if not self.side_entry and not row and dist == 'M' and seq in (None, 'def'):
                    dz = 1.5 + abs(dz) * .4                   # a charge down the lane out of the fog (18 m or more)
        super().foe(beat, col, row, kind, dist, seq, dx=dx or 0.0, dy=dy, dz=dz or 0.0, **more)


def _kit(duration):
    """A fresh chart and the helpers both charts write with: (chart, P, kit)."""
    from types import SimpleNamespace
    c = SagaChart(BPM, OFFSET, duration)
    c.ramp = []            # (seconds a passenger appears, x, z): they come down the ore-crawler's ramp
    c.trench = []          # (seconds, x, z): somebody comes up out of a trench beside the lane
    c.belly = []           # (seconds, x, z): somebody drops out of the walker as it stands over the lane
    c.door = []            # (seconds, x, z): somebody comes out of the bunker's door
    c.trunks = []          # seconds of the bars that rise inside a log the folk swing across the lane
    c.fallen = []          # seconds of the bar that rises under the fallen walker's keel
    P = lambda bar, tokens, **more: c.phrase(c.bar(bar), tokens, **more)

    def spot(shot, col, dist=12.0):
        appears = c.time(shot - c.pop_lead)
        return appears, col * 3.0, appears * SPEED + dist

    def ramp(bar, beat, token):
        """Somebody who walks down the ore-crawler's ramp: shot on `bar`, `beat` (a pop-in at its foot, column 2)."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', 'bs', dx=0.0, dz=0.0)
        c.ramp.append(spot(shot, col))

    def trench(bar, beat, token):
        """Somebody who comes up out of a trench beside the lane: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', 'bs', dx=0.0, dz=0.0)
        c.trench.append(spot(shot, col))

    def belly(bar, beat, token, dz=0.0):
        """Somebody who drops out of the walker while it stands over the lane: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', 'drop', dx=0.0, dz=dz)
        c.belly.append(spot(shot, col, 12.0 + dz))

    def door(bar, beat, token):
        """Somebody who comes out of the bunker's door: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', 'bs', dx=0.0, dz=0.0)
        c.door.append(spot(shot, col))

    def log(bar, beat):
        """A log the folk swing down across the lane: duck it (a bar rises inside it)."""
        c.rising(c.bar(bar, beat))
        c.trunks.append(c.time(c.bar(bar, beat)))

    def pop(bar, beat, token):
        """A pop-in written on any fraction of a beat (the intro's booms fall between beats)."""
        c.phrase(c.bar(bar, beat), token)

    def riders(bar, *sides):
        """Speeder-bike riders on beat 1 of successive bars, 4 m out: inside the bikes of the scenery and the ferns."""
        for k, side in enumerate(sides):
            c.rider(c.bar(bar + k), side, lane=4.0, seq='rideBeat')

    return c, P, SimpleNamespace(ramp=ramp, trench=trench, belly=belly, door=door, log=log, pop=pop, riders=riders)


def _raised_to_architecture(c):
    """Raised enemies stand on the level's own architecture (saga_works) or, where none reaches, its platforms
    (saga_world.pads), placed from this list."""
    c.raised = list(c.perches)
    c.on_scenery.extend(c.perches)
    c.perches = []
    return c


def saga_chart_r3(duration):
    """The round-3 chart (the one the owner played), kept behind `CHART` so a rechart can be reverted in one line."""
    c, P, k = _kit(duration)
    ramp, trench, belly, door, log, pop, riders = k.ramp, k.trench, k.belly, k.door, k.log, k.pop, k.riders

    # The identity: the trench run. The dodge level of the nine, about travel across the lane and ducks at speed: a
    # passage is footwork, footwork with shooting, or plain shooting. Palette: lean-runs (a wall of two or three
    # pillars on one side, held), the trench walls (a wall, then troopers across the lane on the side the next wall
    # leaves open, then the wall on the other side), lean-ducks and duck-runs (a bar every two beats on the snare
    # rolls, every bar under the dish volleys), duck-shots (a trooper a beat after a bar), lean-shots kept for the
    # chase, and between them shooting blocks of pairs, walls, call and response and one near rush. The strikes are
    # short cells handed to shots in every drop (a guard on the far side from the shots before it, the shot after it
    # on the side of the last strike; under the walker the crew drops out of its belly between them), one lean into a
    # guard, and one bare run as the signature: storming the bunker's door, then both hands on the last kick.

    # ---- 1. The moisture farm. No groove: footwork. Rows of vaporators held (two or three pillars on one side), a
    # squat to close a phrase, a trooper or two on the booms between the walls, where no pillar hides them; the
    # pop-ins of bars 11-14 alone; the quietest bars (13-16) nearly empty.
    c.section('Moisture farm', 0)
    P(2, '. . |R |R |FR . n-1:bs . n-2:bs . . .')     # a row of vaporators on the right, held; then two on the left
    P(5, '|L . |FL . |L . _ .')                      # 5.1, 5.3, 6.1: lean right; 6.3 squat
    P(7, '|R . _ . |R . |FR . . n+2:bs . . |L . |FL .')    # 7.1, 7.3 squat, 8.1, 8.3; the boom on 9.2; 10.1, 10.3
    pop(11, 2, 'n-2:bs')
    pop(12, 2.5, 'n-2:bs')                           # the boom on bar 12; the speeder overtakes on the left
    pop(12, 3, 'n-2^')
    pop(14, 1, 'n0:bs@-.8,0')                              # the quiet: one trooper straight ahead
    P(15, '|R . |R . . . _ .')                       # the quiet bars: a wall and a squat
    pop(17, 1.5, 'n+2')                              # the boom on bar 17, on the side the next wall sends you
    P(17, '. . |FL . |FL . _ .')
    P(19, '|L |L |FL . . . . . n-2^ . . . |R . . .', step=.5)   # the ore-crawler comes up on the right: he is on the left
    P(21, '|R . _ . . . . .')                        # bar 22 holds no enemy: the drop is next

    # ---- The first drop: the march. Shooting: a heavy on the left on the downbeat, the troopers come down the
    # ore-crawler's ramp on the right, a raised squad answers on the left; a pair handed to a strike, then a near rush
    # of Toughs (the crawler has shut its ramp: the right-hand ones come from beside it, the left-hand ones from the
    # street's doors).
    c.section('Ore-crawler', c.bar(23))
    P(23, 'c-2 . . n+2^ . n-1^ n-2^ .')         # a heavy on the left on the drop, the ramp on the right
    ramp(23, 3, 'n+1')
    ramp(24, 1, 'n+1')
    P(25, 'n+1:bs@-.3,1.5&n+2^ s- . n-1:bs@-.5,0')                   # the strike handed in from the right and out to the left
    P(26, 'tN+1@-.8,0 tN-1@1.0,2.0 tN+1@-.8,1.0 tN-1@1.0,2.5')     # the near rush
    # The spaceport street and the docking bay: the trench walls in their simple form. A wall of three on one side,
    # held; then two troopers across the lane on the side the next wall leaves open; then the wall on the other side.
    # They charge down the street and through the bay's mouth: from the side they would come through its walls.
    c.side_entry = False
    P(27, '|R |R |FR . nN+1 n+1 . . |L |L |FL . nN-1 n-1 . .', step=.5)
    P(29, '|R |R |FR . nN+1 n+1 . . |L |L |FL . nN+1 n+1 . .', step=.5)   # fighters overhead on 29.3

    # ---- 2. Through the docking bay (bar 31) and out into the ice: the build, all footwork. A lean-run each way
    # with a trooper up out of the trench on the open side, a lean-duck, then a duck-run on the snare roll. Between
    # the trench lines every runner comes straight down the lane (from the side it would come through the berms).
    c.section('Trenches', c.bar(31))
    P(31, '|L . |L . |FL . . . |R . |R nN-1 |FR . . .', step=.5)
    trench(31, 4, 'n+2')                             # on the open side of the wall ahead
    P(33, '|L |FL _ . |R |FR _ .')
    P(35, '- . _ . - . _ .')                         # the roll: a bar every two beats, shallow and deep
    P(37, '- n+1@.5,0 |L .')                         # and a duck-shot out of it; bar 38 holds no enemy

    # ---- The second drop, four on the floor, under the walker: shooting. A wall on the drop, the crew out of its
    # belly handed to strikes, a centre lane-hold, mirrored strike cells (a pair, a guard on the far side, a raised
    # Tough on the strike's side), a lone heavy close; then the ion shot (a squat).
    c.section('Under the walker', c.bar(39))
    P(39, 'n-2^&n0&n+2^ . . n0@.3,2')
    belly(39, 3, 't-1', dz=1.5)                     # under its belly as it comes over
    belly(40, 1, 'n+1')
    P(40, '. s- . s+')                               # the belly drops handed to strikes
    belly(40, 3, 'n-1')
    belly(41, 1, 't-1')
    P(41, '. n0&n+1@.6,1.5 . t-1@-.4,0 n-1@-.6,0&n0@.4,2.5 nF+2^ t+1@.6,0 n+2^')
    P(43, 'n-1@-.7,0&n-1@.5,3.0 . s+ t+2^ n+1@.7,0&n+1@-.5,3.0 . s- t-2^')
    P(45, 'cN+1@0,0 . . . n+2^ n-2^ _ .')                 # a lone heavy close; 46.3 the ion shot: squat
    # The dish volleys: a duck-run under the bolts, a bar on every downbeat and a trooper up a beat after each
    # (a duck-shot), then a raised trooper on the other side.
    P(47, '_ nN-1@-.8,0 . t+2^@0,0 - nN+1@.8,0 . n-2^')
    P(49, '_ nN-1@-.8,0 . t+2^@0,0 - nN+1@.8,0 . .')
    P(51, '|L |L |FL .')                             # lean right under the left-hand volley; then clear for the fall
    # Bars 52 to 54 hold nothing: the second walker falls across the lane on 53, the generator goes up on 54.
    c.rising(c.bar(55), 'LimboTall')                  # under the fallen walker's keel: a shallow duck
    c.fallen.append(c.time(c.bar(55)))
    c.side_entry = True

    # ---- 3. The forest moon. The breakdown: no drums. The trunks two beats apart; the swell on 59 with a patrol rider
    # (on the other side from the scenery's bike) and lean-shots: the chase in its first, simple form; the swell on 63
    # and the drumless build as lean-runs that close up toward the jump, then lean-ducks.
    c.section('Giant trees', c.bar(55))
    P(56, '|FL . |FR . |FL . |FR .')
    P(58, '_ nN+1 . . |L n+2^ |L&nN+1 .')             # a trooper up the path after the squat; the patrol bike on 59
    riders(59, 1)
    P(60, '|R&nN-1 . |R . |L&nN+1 . . . _ . . .')
    P(63, '|R . |R . |FR nN+1 . . |L . |L . |FL . . .', step=.5)   # the patrol bike passes on the right on 63
    P(65, '|R |R |FR . . nN+1 . . |L |L |FL . . . . .', step=.5)
    P(67, '_ . |L |FL _ nN-2 |R |FR')
    P(69, '_ . |L |FL . . . .')                      # bar 70 holds no enemy

    # ---- The third drop, the march: the chase. Each lean is held across two trunks, a bar each way; a rider comes
    # past on beat 1 on the side the scenery's bike of that bar does not use, a raised trooper takes beat 2 and a Near
    # trooper beat 3, all on the side the lean carries you to; then a strike pair after the tripped walker.
    c.section('Bike chase', c.bar(71))
    P(71, '|L n+2^ |L&nN+1 . |FR n-2^@0,-3 |R&nN-1@.6,0 .')
    P(73, '|FL n+1^ |L&nN+1 . |FR n-1^ |R&nN-1@0,0 .')
    P(75, '|L t+2^@0,3 |L&nN+1 . |FR t-2^ |R .')         # returns with Toughs up in the trees
    riders(71, 1, -1, 1, -1, 1, -1)
    P(77, '. . _ n+1@0,-3 s- . s+ .')                # duck the tripped walker's debris, a duck-shot; a strike pair

    # ---- The build: the battle the player watches is on the left (the walkers, the folk's logs and gliders), so
    # the shooting is on the right; a log dropped across the lane opens a duck-run on the roll.
    c.section('The folk', c.bar(79))
    P(79, 'n+1:bs@0,0 n+1^ n+2^@0,0 . t+1 . s- s+')          # a sweep up the right, handed to a strike pair
    P(81, 't+2^ . n+2:bs&n+1^ . n+2^^ n+1^@0,-2.5 . .')     # and out of it up the right, one up in the folk's village
    log(83, 1)
    P(83, '. . - . _ . - nN+1')                       # the duck-run: 83.1 (the log), 83.3, 84.1, 84.3, a duck-shot
    P(85, '|L . |FL .')                              # the logs crush the walker's head on 85; bar 86 holds no enemy

    # ---- The last drop, four on the floor, at the bunker. The trench walls at half beats, a Near trooper between
    # each wall and the next on the side it leaves open, and the last wall leaned into a guard; a duck-run with
    # duck-shots, then the one bare punch run of the level (storming the bunker's door: the backbeat, centre guards,
    # then every beat, then both hands), the last shooting as the bunker blows with a strike handed in and out, and
    # both hands on the last kick as it goes black.
    c.section('The bunker', c.bar(87))
    P(87, '|R |R |FR . nN-1 . n-2^ . |L |L |FL . . . . .', step=.5)
    door(88, 3, 'n+1')
    P(89, 't-2^ . . . n+2^ . . . _ . nN+1@.4,.75 . n-2@0,0 . . .', step=.5)
    P(91, '|L |FL nN-1 . |R |FR nN+1 . |L |FL . . |R&s-- . . .', step=.5)
    door(93, 2, 't+2')
    P(93, '. . n-1^ n-2^')                           # the left answers the door
    P(94, '. _ nN0 .')                               # the fill: a squat and a duck-shot
    P(95, '. s- . s+ . s0 . s0')                     # the backbeat
    P(97, 's- s+ s- s+ . s-&s+ . .')                 # every beat, then both hands
    door(99, 1, 'c+1')                               # a heavy out of the last pillbox, alone
    P(99, '. . . n-2^')
    P(100, '|R&nN-1 . |L&nN+1 n+2^@0,-2')                 # the bunker blows on 100
    P(101, 'n-1 s+ n+2^@0,3 .')                          # the station bursts on 101
    P(102, 's-&s+ . . .')                            # and the last kick: both hands, as it goes black
    return _raised_to_architecture(c)


# Which chart the level plays: 'r4' (the round-4 rechart below) or 'r3' (the chart played in the headset in round 3).
CHART = 'r4'


def saga_chart(duration):
    """The level's chart: the one `CHART` names."""
    if os.environ.get('GUNKATA_SAGA_CHART', 'r5') == 'r5':     # the chart the level plays; GUNKATA_SAGA_CHART=r4 builds the one before
        from .r5.saga import chart as _r5
        from .r5 import temper_early
        _c = _r5(duration)
        temper_early(_c)
        return _c
    return (saga_chart_r4 if CHART == 'r4' else saga_chart_r3)(duration)


def saga_chart_r4(duration):
    """Round 4: the trench run, flown twice. The same identity (the dodge level: travel across the lane and ducks at
    speed) with the craft of the built-in charts the owner rates ten (docs/patterns.md, "What the tens do"): the body
    moves on the drummer's hits (in the intro, on the orchestra's booms, which fall between the beats), rests in the
    quiet bars and the breakdown, and works in the drops; dodges carry targets and come in compounds (a pillar with a
    bar over it: the girder); the shot after a wall comes from the wall's side, across the body.

    The signature is the trench wall: three pillars on one side on three sixteenths of the march's snare, held, then
    the gun on the side the wall was on. The song flies its run twice (bars 71-102 are bars 23-54 again), and each time
    the music comes back the wall comes back with one thing more: the street (27-30) plain with a girder on its last
    wall; the trenches (33-34) a girder on every wall; the chase (75-76) the street's wall with the girder and a rider
    on the open side; the bunker (87-92) on every beat, then the lean into a guard and the bare punch run.
    """
    c, P, k = _kit(duration)
    ramp, trench, belly, door, log, pop, riders = k.ramp, k.trench, k.belly, k.door, k.log, k.pop, k.riders

    # ---- 1. The moisture farm. No groove: the orchestra's booms are the drums, and they fall between the beats.
    # Every lean and squat is on a boom, every shot on a boom or a phrase of the tune; the quietest bars (1-2, 13-16)
    # hold no body move. A row of vaporators held on one side, then the trooper on the side the row was on; the
    # speeders and the fighter of the scenery pass on their booms (5.2, 9.3, 12.2, 17.1).
    c.section('Moisture farm', 0)
    pop(2, 4.25, 'n-2^')                                             # the first boom: the first trooper (3.4 s)
    pop(3, 4.5, 'n+2^')                                              # the kick boom
    P(4, '. |L . . . . |FL&n+2^ . . . . . . . n-1:bs .', step=.25)   # S 1.25, S 2.5 held right (one up on the roof
                                                                     # as you pass), the trooper across on S 4.5
    P(5, '. . . |R&n-2^ . . . . . . . . . . . n+2:bs', step=.25)    # B 1.75 lean left as the speeder passes right,
                                                                     # one up on the left; across on the bass's 4.75
    P(6, '. |R . .')                                                 # the tom on 2: still left
    P(7, '. . |R . . . |FR . . n+2 . . . . . .', step=.25)           # S 1.5, S 2.5 held left; across on B 3.25
    P(8, '. . |L . . . . . . . . |FL . . . .', step=.25)             # S 1.5, S 3.75 held right
    P(9, '. n+1:bs . . . n-2^ . . . n-1^ . . . . . |R', step=.25)    # three snare booms shot; the fighter goes
                                                                     # over on 3 and the big boom on 4.75 sends you left
    P(10, '. |FR . .')                                               # B 2: held left
    pop(10, 4.25, 'n-1^')                                            # S 4.25: across
    pop(11, 2.5, 'n-2:bs')
    P(11, '. . . . . . . . |L . n+1:bs . . . . .', step=.25)         # S 3: lean right, the trooper on that side on t 3.5
    P(12, '. . . . . |L&n-2^ . . . . . . . . . .', step=.25)         # B 2.25: held right as the speeder overtakes on
                                                                     # the left, the trooper across on its side
    pop(14, 1, 'n0:bs@-.8,0')                                        # the valley: one trooper, no body (13-16)
    P(17, '|L . . . . n-2^ . .', step=.5)                            # S on 1 with the speeder; across on the tune's 3.5
    P(18, '. . _ .')                                                 # S on 3: a squat
    P(19, '. . |R . . . |FR . . . . . . . . .', step=.25)            # S 1.5, B 2.5: the crawler comes up on the right
    P(20, '|L&n-2^ . . . . . . . . n-2:bs . . . . . .', step=.25)    # B 1: lean right, raised across; S 3.25 out of the
                                                                     # doorway under him
    P(21, '. . . |R')                                                # B on 4; bar 22 holds no enemy: the drop is next

    # ---- The first drop: the march. Shooting: a heavy on the left on the downbeat, the troopers down the ore-
    # crawler's ramp on the right, a raised squad answering on the left, a lean on 24.4 toward the pair handed to the
    # strike, then the near rush of Toughs.
    c.section('Ore-crawler', c.bar(23))
    P(23, 'c-2 . . n+2^ . n-1^ n-2^ |L')                # 24.4: lean right toward the pair handed to the strike
    ramp(23, 3, 'n+1')
    ramp(24, 1, 'n+1')
    P(25, 'n+1:bs@-.3,1.5&n+2^ s- . n-1:bs@-.5,0')                   # the strike handed in from the right and out to the left
    P(26, 'tN+1@-.8,0 tN-1@1.0,2.0 tN+1@-.8,1.0 tN-1@1.0,2.5')     # the near rush
    # [C1] The spaceport street: the trench wall, rung 1, plain. A wall of three on one side on three snare
    # sixteenths, held, its first pillar carrying a trooper on the open side; then the troopers across, on the wall's
    # side; then the wall on the other side: one bar, four times (a cell). No girder yet: a shallow bar here would hide
    # the street's runners for the four seconds before it. Runners charge down the street: from the side they would
    # come through its walls.
    c.side_entry = False
    P(27, '|R&n-2^ |R |FR . nN+1 n+1 . . |L&nN+1@.8,1 |L |FL . nN-1 n-1 . .', step=.5)
    P(29, '|R&nN-1@-.8,1 |R |FR . nN+1 n+1 . . |L&nN+1@.8,1 |L |FL . nN-1 n-1 . .', step=.5)   # fighters overhead on 29.3:
                                                     # 29-30 is 27-28 shot for shot (30.3.5 across, as at 28)

    # ---- 2. Through the docking bay (31) onto the ice: the build. [C2] The trench wall, rung 2: the wall over the
    # eighths with a trooper up out of the trench on the open side, then a girder on every wall with the Near trooper
    # across a beat later; the snare roll as ducks two beats apart, then a chain of three on its last bar.
    c.section('Trenches', c.bar(31))
    P(31, '|R . |R . |FR . . . |L . |L nN+1 |FL . . .', step=.5)   # the right side first: 30.3.5's trooper is left
    trench(31, 4, 'n-2')                             # on the open side of the wall ahead
    P(33, '|L |FL&- tN-1 . |R |FR&- tN+2 .')
    P(35, '|L |L |FL . tN-1 . . . |R |R |FR . tN+1 . . .', step=.5)   # the roll: the trench wall on its sixteenths,
                                                     # each way, the Tough across (rung 1's cell in the build; 33-37
                                                     # held eight squats in ten seconds, now three)
    P(37, '. . -&|R nN+2')                           # the lean-duck on the roll's end, and up; 38 empty

    # ---- The second drop, four on the floor, under the walker. The drop lands on a choice: a centre pillar with a
    # raised trooper each side. The crew out of its belly handed to strikes, the dense shooting block, mirrored strike
    # cells, a lone heavy close, the ion shot (a squat).
    c.section('Under the walker', c.bar(39))
    P(39, '|C&n-2^&n+2^ . . .')
    belly(39, 4, 't-1', dz=1.5)                     # under its belly as it comes over
    belly(40, 1, 'n+1')
    P(40, '. s- . s+')                               # the belly drops handed to strikes
    belly(40, 3, 'n-1')
    belly(41, 1, 't-1')
    P(41, '. n0&n+1@.6,1.5 . t-1@-.4,0 n-1@-.6,0&n0@.4,2.5 nF+2^ t+1@.6,0 n+2^')
    P(43, 'n-1@-.7,0&n-1@.5,3.0 . s+ t+2^ n+1@.7,0&n+1@-.5,3.0 . s- t-2^')
    P(45, 'cN+1@0,0 . . . . n-2^ _ .')                  # a lone heavy close and a breath; 46.3 the ion shot: squat
    # [C3] The dish volleys: a one-bar cell four times, a bend on every downbeat under the bolts (a duck with a lean
    # away from the volley's side) and the trooper up a beat later on the pillar's side, across the body.
    P(47, '_&|L nN-1@-.8,0 . t+2^@0,0 -&|R nN+1@.8,0 . n-2^')
    P(49, '_&|L nN-1@-.8,0 . t+2^@0,0 -&|R nN+1@.8,0 . n-2^')   # the pair again, token for token (L R L R)
    P(51, '|L |L |FL .')                             # lean right under the left-hand volley; then clear for the fall
    # The second walker falls across the lane on 53, the song's loudest bar, its head hitting the snow on the left:
    # the trench wall once more on the left as it comes down (75's cell without its girder), the body held right,
    # away from it. No trooper answers: nobody may stand in its wreck (the test), so the gun is quiet from 52 to 55;
    # 52 and 54 hold nothing (the generator goes up on 54).
    P(53, '|L |L |FL .', step=.5)
    c.rising(c.bar(55), 'LimboTall')                  # under the fallen walker's keel: a shallow duck
    c.fallen.append(c.time(c.bar(55)))
    c.side_entry = True

    # ---- 3. The forest moon. The breakdown: no drums, the quietest bars of the song: rest. Shots on the bass notes,
    # the patrol rider on the swell carried by a lean toward it.
    c.section('Giant trees', c.bar(55))
    pop(57, 1, 'n+2:bs')                             # bass A#1
    riders(59, 1)
    P(59, '|L . . n-2^')                             # the swell: lean right with the rider passing right, one up across
    pop(60, 2.5, 'n-2:bs')                           # 61 and 62 hold nothing (to 63.1: 5.4 s)
    # [C5] The rise: the wall's slow form on the bass notes, a bar each side, the shot across on 4; then the duck-up,
    # and the falling bass run as a chain of three; bar 70 holds no enemy.
    P(63, '|R&n-2^ . . . . nN+1:bs . .', step=.5)     # crash and bass on 1: carry on the open side, across on 3.5;
                                                     # a bar's breath (64), then the same the other way (65-66)
    P(65, '|L&n+2^ . . nN-1')
    P(67, '|R |FR _ nN-1')                           # duck on 3, Near up on 4
    P(68, '. . |L .')
    P(69, '- _ -&|R nN+1')                            # the falling bass run; bar 70 holds no enemy

    # ---- The third drop, the march: the chase. A rider on beat 1 of each bar, a lean held across two trunks a bar each
    # way (three trunks: the wall again), the raised trooper on 2 and the Near one on 3 on the side the lean carries
    # you to, and on 4 the Near one from the other side, across the body: one bar, three times (not 74's 4: the
    # girders of 75 would hide it, and they hide riders, so the riders are 71-73).
    c.section('Bike chase', c.bar(71))
    P(71, '|L |FL&n+2^ |L&nN+1 nN-1 |FR |R&n-2^@0,-3 |R&nN-1@.6,0 nN+1')
    P(73, '|FL |L&n+1^ |L&nN+1 nN-1 |FR |R&n-1^ |R&nN-1@0,0 .')
    riders(71, 1, -1, 1)
    # [C1+C2] The trench wall, rung 3: the street's wall (27-28, this is its music) mirrored, with the girder, and the
    # trooper across a Tough.
    P(75, '|L |L |FL&- . tN-1 . . . |R |R |FR&- . tN+1 . . .', step=.5)
    P(77, '|L . _ n+1@0,-3 s- . s+ .')              # duck the tripped walker's debris, a duck-shot; a strike pair

    # ---- The build again: the battle the player watches is on the left (walkers, the folk's logs and gliders), so
    # the shooting is on the right; then the log across the lane and the roll as a chain; the crush a held wall with
    # its girder.
    c.section('The folk', c.bar(79))
    P(79, 'n+1:bs@0,0 n+1^ n+2^@0,0 |R t+1 . s- s+')        # a sweep up the right, handed to a strike pair
    P(81, 't+2^ . n+2:bs&n+1^ . n+2^^ n+1^@0,-2.5 |L |FL')       # and out of it up the right, one up in the folk's
                                                            # village; then a held lean right into the log
    log(83, 1)
    P(83, '. . - .')                                 # the log at 83.1, a shallow duck on 3
    P(84, '_ - -&|R nN+1')                            # the roll: three a beat apart, and up
    P(85, '|L |L |FL&- .')                           # the logs crush the walker's head on 85; bar 86 holds no enemy

    # ---- [C4] The last drop, four on the floor, at the bunker: the trench wall, rung 4, on every beat. The drop lands
    # on the centre pillar as at 39; a wall with its girder, the Near across; the walls at half beats, the first with
    # its girder, the last leaned into a guard; a duck-shot; then the one bare punch run of the level (storming the
    # bunker's door: the backbeat, centre guards, then every beat, then both hands), the last shooting as the bunker
    # blows with a strike handed in and out, and both hands on the last kick as it goes black.
    c.section('The bunker', c.bar(87))
    P(87, '|C&n-2:bs&n+2:bs . |R |FR&-')
    P(88, 'nN+1 . . |L')
    door(88, 3, 'n+1')
    P(89, '|L&nN+1:bs |FL nN-1 .')
    P(90, '|R nN+1@.4,.75 nN-2@0,0 .')
    P(91, '|L&- |FL nN-1 . |R |FR nN+1 . |L |FL . . |R&s-- . . .', step=.5)
    door(93, 2, 't+2')
    P(93, '. . n-2^@0,-2 n-2^')                      # the left answers the door, two up on the landing platform
    P(94, '. _ nN0 .')                               # the fill: a squat and a duck-shot
    P(95, '. s- . s+ . s0 . s0')                     # the backbeat
    P(97, 's- s+ s- s+ . s-&s+ . .')                 # every beat, then both hands
    door(99, 3, 'c+1')                               # a breath after the run; a heavy out of the last pillbox, alone
    P(99, '. . . n-2^')                              # the raised trooper on the left
    P(100, '|R nN+1 . n+2^@0,-2')                    # the bunker blows on 100: one lean, the gun across, then up
    P(101, 'n-1 s+ n+2^@0,3 .')                      # the station bursts on 101
    P(102, 's-&s+ . . .')                            # and the last kick: both hands, as it goes black
    return _raised_to_architecture(c)


def places(chart):
    """Where each place begins and ends along the route (z in metres), from the chart's own times."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    z = lambda bar, beat=1.0: t(bar, beat) * SPEED
    bay = z(31)
    return {
        'desert': (-20.0, bay - 6.0),
        'street': (z(27) - 4.0, bay - 6.0),
        'bay': (bay - 6.0, bay + 6.0),          # the docking bay: a short hangar between the two worlds
        'ice': (bay + 6.0, z(56) + 9.0),
        'generator': z(54) + 11.0,               # the shield generator, right of the lane, as it blows
        'forest': (z(56) + 9.0, chart.duration * SPEED + 40.0),
        'chase': (z(71), z(79)),
        'clearing': (z(87) + 20.0, chart.duration * SPEED + 40.0),
        'bunker': z(100) + 16.0,
    }
