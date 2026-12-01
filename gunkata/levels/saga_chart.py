"""The chart of Rebel Run, and where its places are.

Waves Grey's EDM remix of the space-opera main theme, 128 BPM. The drops come in two kinds and each comes twice: a
march (the kick on the first beat of every other bar, the snare on every eighth) and a four-on-the-floor (kick and
snare together on every beat). A shot is written on a kick or a note and a strike on a snare. Enemies arrive through
what the world stages: down the ore-crawler's ramp, up out of the trenches, out of the walker's belly, round the
trunks on speeder bikes, out of the bunker's door. The helpers below record where and when; the stage reads them.
"""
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


def saga_chart(duration):
    c = Chart(BPM, OFFSET, duration)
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
        c.foe(shot, col, 0, token[0], 'M', 'bs')
        c.ramp.append(spot(shot, col))

    def trench(bar, beat, token):
        """Somebody who comes up out of a trench beside the lane: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', 'bs')
        c.trench.append(spot(shot, col))

    def belly(bar, beat, token):
        """Somebody who drops out of the walker while it stands over the lane: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', 'drop')
        c.belly.append(spot(shot, col))

    def door(bar, beat, token):
        """Somebody who comes out of the bunker's door: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', 'bs')
        c.door.append(spot(shot, col))

    def log(bar, beat):
        """A log the folk swing down across the lane: duck it (a bar rises inside it)."""
        c.rising(c.bar(bar, beat))
        c.trunks.append(c.time(c.bar(bar, beat)))

    def pop(bar, beat, token):
        """A pop-in written on any fraction of a beat (the intro's booms fall between beats)."""
        c.phrase(c.bar(bar, beat), token)

    # The identity: the trench run. The dodge level of the nine, about travel across the lane and ducks at speed: a
    # passage is footwork, footwork with shooting, or plain shooting. Palette: lean-runs (a wall of two or three
    # pillars on one side, held), the trench walls (a wall, then troopers across the lane on the side the next wall
    # leaves open, then the wall on the other side), lean-ducks and duck-runs (a bar every two beats on the snare
    # rolls, every bar under the dish volleys), duck-shots (a trooper a beat after a bar), lean-shots kept for the
    # chase, and between them shooting blocks of pairs, walls, call and response and one near rush. Strikes come in
    # one block only, storming the bunker's door, and on the last kick. The trench walls are shown simply in the
    # street (27-30), return with riders in the chase (71-76) and at half beats in the last drop (87-92).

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
    pop(14, 1, 'n-1:bs')
    P(15, '|R . |R . . . _ .')                       # the quiet bars: a wall and a squat
    pop(17, 1.5, 'n+2')                              # the boom on bar 17, on the side the next wall sends you
    P(17, '. . |FL . |FL . _ .')
    P(19, '|L |L |FL . . . . . n+2^ . . . |R . . .', step=.5)   # the ore-crawler comes up on the right
    P(21, '|R . _ . . . . .')                        # bar 22 holds no enemy: the drop is next

    # ---- The first drop: the march. Shooting: a heavy on the left on the downbeat, the troopers come down the
    # ore-crawler's ramp on the right, a raised squad answers on the left; pairs, then a near rush of Toughs.
    c.section('Ore-crawler', c.bar(23))
    P(23, 'c-2 . . n+2^ . n-1^ n-2^ n-1:bs')         # a heavy on the left on the drop, the ramp on the right
    ramp(23, 3, 'n+1')
    ramp(24, 1, 'n+1')
    P(25, 'n+1:bs&n+2^ . n-1:bs&n-2^ . tN+1:rss tN-1:rss tN+1:rss tN-1:rss')     # pairs, then a near rush on 26
    # The spaceport street: the trench walls in their simple form. A wall of three on one side, held; then two
    # troopers across the lane on the side the next wall leaves open; then the wall on the other side.
    P(27, '|R |R |FR . nN+1 n+1 . . |L |L |FL . nN-1 n-1 . .', step=.5)
    P(29, '|R |R |FR . nN+1 n+1 . . |L |L |FL . nN+1 n+1 . .', step=.5)   # fighters overhead on 29.3

    # ---- 2. Through the docking bay (bar 31) and out into the ice: the build, all footwork. A lean-run each way
    # with a trooper up out of the trench on the open side, a lean-duck, then a duck-run on the snare roll.
    c.section('Trenches', c.bar(31))
    P(31, '|L . |L . |FL . . . |R . |R nN-1 |FR . . .', step=.5)
    trench(31, 4, 'n+2')                             # on the open side of the wall ahead
    P(33, '|L |FL _ . |R |FR _ .')
    P(35, '- . _ . - . _ .')                         # the roll: a bar every two beats, shallow and deep
    P(37, '- n+2 |L .')                              # and a duck-shot out of it; bar 38 holds no enemy

    # ---- The second drop, four on the floor, under the walker: shooting. A wall on the drop, the crew out of its
    # belly, call and response, walls and their mirror, a lone heavy close; then the ion shot (a squat).
    c.section('Under the walker', c.bar(39))
    P(39, 'n-2^&n0&n+2^ . t-1 . . . . n+2^')
    belly(40, 1, 'n+1')
    belly(40, 3, 'n-1')
    belly(41, 1, 't-1')
    P(41, '. n+1&n+1^ . . n-1&n-2 . t+1 n+2^')
    P(43, 'n-2&n-1&n+1 . . t+2^ n+2&n+1&n-1 . . t-2^')
    P(45, 'cN0 . . . n+2^ n-2^ _ .')                 # a lone heavy close; 46.3 the ion shot: squat
    # The dish volleys: a duck-run under the bolts, a bar on every downbeat and a trooper up out of the trench a
    # beat after each (a duck-shot), then a pad trooper on the other side.
    P(47, '_ nN-2 . n+2^ - nN+2 . n-2^')
    P(49, '_ nN-2 . n+2^ - nN+2 . .')
    P(51, '|L |L |FL .')                             # lean right under the left-hand volley; then clear for the fall
    # Bars 52 to 54 hold nothing: the second walker falls across the lane on 53, the generator goes up on 54.
    c.rising(c.bar(55), 'LimboTall')                  # under the fallen walker's keel: a shallow duck
    c.fallen.append(c.time(c.bar(55)))

    # ---- 3. The forest moon. The breakdown: no drums. The trunks two beats apart; the swell on 59 with a patrol rider
    # (on the other side from the scenery's bike) and lean-shots: the chase in its first, simple form; the swell on 63
    # and the drumless build as lean-runs that close up toward the jump, then lean-ducks.
    c.section('Giant trees', c.bar(55))
    P(56, '|FL . |FR . |FL . |FR .')
    P(58, '_ n+2 . . |L&m+:rideBeat n+2^ |L&nN+1 .')   # the patrol bike passes on the left on 59
    P(60, '|R&nN-1 . |R . |L&nN+1 . . . _ . . .')
    P(63, '|R . |R . |FR nN+1 . . |L . |L . |FL . . .', step=.5)   # the patrol bike passes on the right on 63
    P(65, '|R |R |FR . . nN+1 . . |L |L |FL . . . . .', step=.5)
    P(67, '_ . |L |FL _ nN-2 |R |FR')
    P(69, '_ . |L |FL . . . .')                      # bar 70 holds no enemy

    # ---- The third drop, the march: the chase. Each lean is held across two trunks, a bar each way; a rider comes
    # past on beat 1 on the side the scenery's bike of that bar does not use, a pad trooper takes beat 2 and a Near
    # trooper beat 3, all on the side the lean carries you to.
    c.section('Bike chase', c.bar(71))
    P(71, '|L&m+:rideBeat n+2^ |L&nN+1 . |FR&m-:rideBeat n-2^ |R&nN-1 .')
    P(73, '|FL&m+:rideBeat n+1^ |L&nN+1 . |FR&m-:rideBeat n-1^ |R&nN-1 .')
    P(75, '|L&m+:rideBeat t+2^ |L&nN+1 . |FR&m-:rideBeat t-2^ |R .')   # returns with Toughs on the pads
    P(77, '. . _ n+2 . . n-2^ .')                    # duck the tripped walker's debris, a duck-shot; then the left

    # ---- The build: the battle the player watches is on the left (the walkers, the folk's logs and gliders), so
    # the shooting is on the right; a log dropped across the lane opens a duck-run on the roll.
    c.section('The folk', c.bar(79))
    P(79, 'n+1:bs n+1^ n+2^ . t+1 . n+1^ n+2:bs')    # a sweep up the right
    P(81, 't+2^ . n+2:bs&n+1^ . n+2^ n+1^ . .')
    log(83, 1)
    P(83, '. . - . _ . - n+2')                       # the duck-run: 83.1 (the log), 83.3, 84.1, 84.3, a duck-shot
    P(85, '|L . |FL .')                              # the logs crush the walker's head on 85; bar 86 holds no enemy

    # ---- The last drop, four on the floor, at the bunker. The trench walls at half beats, a Near trooper between
    # each wall and the next on the side it leaves open; a duck-run with duck-shots,
    # then the one punch sequence of the level (storming the bunker's door: the backbeat, then every beat, then both
    # hands), the last shooting as the bunker blows, and both hands on the last kick as it goes black.
    c.section('The bunker', c.bar(87))
    P(87, '|R |R |FR . nN-1 . n-2^ . |L |L |FL . . . . .', step=.5)
    door(88, 3, 'n+1')
    P(89, 'n-2^ . . . n+2^ . . . _ . n+2 . n-2 . . .', step=.5)
    P(91, '|L |FL nN-1 . |R |FR nN+1 . |L |FL nN-1 . |R |FR nN+1 .', step=.5)
    door(93, 2, 't+2')
    P(93, '. . n-1^ n-2^')                           # the left answers the door
    P(94, '. _ n+2 .')                               # the fill: a squat and a duck-shot
    P(95, '. s- . s+ . s- . s+')                     # the backbeat
    P(97, 's- s+ s- s+ . s-&s+ . .')                 # every beat, then both hands
    door(99, 1, 'c+1')                               # a heavy out of the last pillbox, alone
    P(99, '. . . n-2^')
    P(100, '|R&nN-1 . |L&nN+1 n+2^')                 # the bunker blows on 100
    P(101, 'n-1 n+1 n+2^ .')                         # the station bursts on 101
    P(102, 's-&s+ . . .')                            # and the last kick: both hands, as it goes black
    # Raised enemies stand on the level's own platforms (saga_world.pads), placed from this list.
    c.raised = list(c.perches)
    c.on_scenery.extend(c.perches)
    c.perches = []
    return c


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
