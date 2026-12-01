"""The chart of the level `fates`, and where its places are.

Apashe's "Duel Of The Fates", 147 BPM: a choir and strings with no drums, a half-time kick, a build to the first
drop (bar 29), a half-time groove, a hush (bars 62 to 64), the second movement's build to the loudest drop (bar 85)
and the last drop (bar 109). A shot is written on a kick or a note and a strike on a drum; the level is a saber
duel: blocks of guards taken by turns on the drums, the choir's passages given to dodging, short blocks of
shooting between; every drop lands on a guard for each hand. Enemies arrive through what the world stages: destroyers roll in along the catwalk and
unfold, droids are lifted up the sea city's lift tubes, and the lava works' crane lets them down from overhead.
The helpers below record where and when, and the stage reads them.
"""
from ..chartkit import Chart

BPM, OFFSET = 147, 0.052
SPEED = 3.0

# What tools/listen.py heard (separated drums; kick lands -0.9 ms after the grid, middle half within 29.9 ms), in
# bars (1-based) of four beats, 1.633 s each:
#   1-8     0.1 s   choir and strings, no drums, -11 to -6 dB
#   9-16    13.1 s  the kick on 1 and 3 (half time), notes between
#   17-24   26.2 s  the kick on every beat, building to -3 dB
#   25-26   39.2 s  the kick out, the tune alone; 27 is empty; 28 a pickup
#   29-40   45.8 s  the first drop, 4 dB up: both drums on 1 and 3, the snare on 2 and 4
#   41-44   65.4 s  the kick on every beat again;  45-47 a snare build to a full fill
#   48      76.8 s  the drums stop for a bar
#   49-56   78.4 s  a half-time groove
#   57-60   91.5 s  no drums, the tune; 61 empty
#   62-64   99.6 s  a hush, 15 dB down
#   65-72   104.5 s one hit 8 dB up: the second movement, the half-time kick again
#   73-80   117.6 s the kick on every beat, building;  81 a roll; 82 the tune alone; 83-84 empty
#   85-91   137.2 s the loudest drop;  92 the kick out
#   93-100  150.3 s a hit 4 dB up, snares on every off-beat
#   101-107 163.3 s the kick on every beat, then a snare build to a full fill;  108 the drums stop
#   109-116 176.4 s the last drop: kick and snare on every beat
#   117-120 189.4 s the tune alone, falling away;  121 (196.0 s) the last kick, on its first beat
BARS = {'gates': 1, 'kick': 9, 'shaft': 17, 'tune': 25, 'drop': 29, 'grind': 41, 'build': 45, 'stop': 48,
        'sea': 49, 'drift': 57, 'hush': 62, 'monster': 65, 'climb': 73, 'roll': 81, 'hatch': 84,
        'lava': 85, 'out': 92, 'second': 93, 'grind2': 101, 'build2': 105, 'stop2': 108, 'last': 109,
        'helmet': 117, 'seal': 121, 'end': 122}


def fates_chart(duration):
    c = Chart(BPM, OFFSET, duration)
    c.rolls = []           # (seconds a destroyer appears, x, z): it rolls in along the catwalk as a wheel and unfolds
    c.lifts = []           # (seconds, x, z): a droid lifted up through the sea city's floor
    c.drops = []           # (seconds, x, z): a droid let down from the lava works' crane
    P = lambda bar, tokens, **more: c.phrase(c.bar(bar), tokens, **more)

    def spot(shot, col, dist=12.0):
        appears = c.time(shot - c.pop_lead)
        return appears, col * 3.0, appears * SPEED + dist

    def roll(bar, beat, col, kind='c'):
        """A destroyer that rolls in along the catwalk and unfolds on its spot: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        c.foe(shot, col, 0, kind, 'M', 'bs')
        c.rolls.append(spot(shot, col))

    def lift(bar, beat, col, kind='n'):
        """A droid lifted up through the gallery's floor: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        c.foe(shot, col, 0, kind, 'M', 'bs')
        c.lifts.append(spot(shot, col))

    def drop(bar, beat, col, kind='n'):
        """A droid let down from the crane overhead: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        c.foe(shot, col, 0, kind, 'M', 'drop')
        c.drops.append(spot(shot, col))

    # The identity: a saber duel. Each duel is a block of guards, six to twelve, taking turns by hand on a rhythm of
    # the drums (four rhythms, one a duel: on the beat, three against four, the one-two, the roll); the choir's
    # passages are dodge blocks, slaloms with a Near droid on the side each lean carries you to, or leans and ducks;
    # between the duels come short blocks of shooting: Toughs in pairs and walls, and the heavies the world stages.
    # One passage weaves all three (the lean-strike weave, bars 37 to 40). Margins that shape every duel: the same
    # hand at least three beats apart, opposite leans at least two beats, no pillar on a guard's half for five beats.

    # ---- 1. The laser gates, bars 1-8: the choir, no drums. DODGE: lean-runs through the gates, then down under one.
    c.section('Laser gates', 0)
    P(2, '|L |L . . |R |R . . _ . . . . . . .')
    P(6, '|R |R . . |L |L . . - . . .')
    # Bars 9-16, the half-time kick. SHOOT: Toughs and pairs on beats 1 and 3, the left answered by the right.
    c.section('First droids', c.bar(9))
    # The corridor's walls stand 5.2 m out: columns -1 to 1, on the floor.
    P(9, 't-1:bs . n+1:bs . t+1:bs . n-1:bs .')
    P(11, 'n-1:bs&n+1:bs . . . t0:bs . n-1:bs&n+1:bs .')
    P(13, 'n-1:bs&n0:bs&n+1:bs . t-1:bs&t+1:bs . . . t0:bs . . . c0 .')

    # ---- 2. The generator shaft, 17-20: the kick on every beat, no choir. STRIKE: the first duel, on the beat.
    c.section('Generator shaft', c.bar(17))
    P(17, 's- . s+ . s- . s+ . s- . s+ . s- . s+ .')
    # 21-24: the choir enters. DODGE: a slalom two beats a side, a Near droid on the side each lean carries you to.
    c.section('Choir', c.bar(21))
    P(21, '. |L&nN+1:bs . |R&nN-1:bs . |L&nN+1:bs . |R&nN-1:bs . |L&nN+1:bs . |R&nN-1:bs . _ . n+1^')
    # 25-27: the kick out, the tune alone: footwork. Bar 28 holds nobody: the wheels are rolling in.
    P(25, '|L |L . . |R |R . . _ . . .')
    # ---- The first drop, 29-32. STRIKE: the duel of three against four, both hands on the drop.
    c.section('First drop', c.bar(29))
    P(29, 's-&s+ . . . . . s- . . s+ . . s- . . . s+ . . s- . . s+ . . s- . . s+ . . .', step=.5)
    # 33-36. SHOOT: the destroyers roll in along the catwalk and unfold; Toughs answer.
    c.section('Destroyers', c.bar(33))
    roll(33, 1, -1)
    P(33, '. . t+1:bs&t+2:bs . . . n+2^&n-2^ .')
    roll(35, 1, 1)
    P(35, '. . t+2:bsE . . . . .')
    roll(36, 1, 0)
    # 37-40, the fill bars (drums on 1 and 3 only). The lean-strike weave: lean into each guard, shoot on the open side.
    c.section('Weave', c.bar(37))
    P(37, '|L&s++ . s- . n-2^ . |R&s-- . s+ . n+2^ . |L&s++ . s- .')
    # 41-44: the kick on every beat, the choir. DODGE: leans and ducks, a Near droid on each.
    c.section('Grind', c.bar(41))
    P(41, '. |R |R . nN-1:bs . _ . nN0:bs . |L |L . nN+1:bs . - . . .')
    # 45-47: the snare builds to the fill. STRIKE: the roll, a guard every three eighths, by turns.
    c.section('Build', c.bar(45))
    P(45, '. . s- . . s+ . . s- . . s+ . . s- . . s+ . . s- . . s+', step=.5)
    #   bar 48: the drums stop; the blast door at the end of the shaft parts

    # ---- 3. The sea city 49-56, a half-time groove. SHOOT: Toughs in pairs on the kick, walls, the lifts.
    c.section('Sea city', c.bar(49))
    P(49, 't-1&t-2:bs . n+2^ . t+1&t+2:bs . n-2^ .')
    lift(51, 1, 1, 't')
    P(51, '. . n-1&n-2:bs . t0 . n+2^&n-2^ .')
    P(53, 't-1&t+1 . n-1&n-2&n-2^ . . . n+1&n+2&n+2^ . t-1&n-2:bs . . . n+1&n+2^ . . .')
    lift(55, 3, 1, 'c')
    # 57-61: no drums, the tune. DODGE, slow: a pillar, a droid up on the open side, twice, then down.
    c.section('Drift', c.bar(57))
    P(57, '|L . . . n+2^ . . . |R . . . n-2^ . . . _ . . . . . . .')
    c.section('Hush', c.bar(62))                       # the great fish passes the glass
    P(62, '|R . . . . . . . |L . . . . . . .')
    c.section('The monster', c.bar(65))                # one hit, 8 dB up: the monster takes the fish
    lift(65, 1, 0)
    P(66, '. . . . t-2^ . . . c0 . . . t+2^ . . .')
    lift(69, 1, 1, 't')
    P(71, 'n-1&n-2^ . . . n+1&n+2^ . . .')
    # 73-80: the kick builds. DODGE: leans and ducks, then the choir's slalom again, mirrored.
    c.section('Climb', c.bar(73))
    P(73, '|L |L . . _ . . . |R |R . . - . . .')
    P(77, '|R&nN-1 . |L&nN+1 . |R&nN-1 . |L&nN+1 . |R&nN-1 . |L&nN+1 . . . . .')
    P(81, 's- . . s+ . . s- .', step=.5)               # the roll; 82 the tune alone
    P(82, 'n-2^ . n+2^ .')                              # 83 and 84 hold nobody: the hatch opens

    # ---- 4. The lava works. The loudest drop: the one-two duel; a gantry goes down into the lava.
    c.section('Lava works', c.bar(85))
    P(85, 's-&s+ . . . . . s- . s+ . . . s- . s+ . . . s- . s+ . . . s- . s+ . s- . . .', step=.5)
    # 89-92. SHOOT: a wall on the right answered on the left (each away from that beat's lava fountain), a rider, a
    # destroyer close, a Tough up; 92 holds nobody but the bar.
    P(89, 'n+1:rbs&n0:rbs&t+1^ . . . n-1:bs&n-2:bs&t-2^ . m-:rideBeat . cN0 . t-2^ . . . _ .')
    # 93-96: the second hit. STRIKE: three against four again, from the right hand, widening.
    c.section('Second hit', c.bar(93))
    P(93, 's-&s+ . . . . . s+ . . s- . . s+ . . s- . . s++ . . . s-- . . s++ . . s-- . . .', step=.5)
    # 97-100. SHOOT: the crane lets Toughs down, pairs answer, then a stack and a line.
    drop(97, 1, 1, 't')
    P(97, '. . t-1:rss&t-2:rss . n-2^&n+2^ . t+1:bs&n+1^ .')
    drop(99, 1, -1, 't')
    P(99, '. . n-1&n+1&t+1^ . . . . .')
    # 101-104: the choir over the kick. DODGE: the slalom with Near droids, a duck-shot in the middle.
    P(101, '|L&nN+1 . |R&nN-1 . |L&nN+1 . |R . _ . nN0 . |L&nN+1 . |R&nN-1 .')
    # 105-107: the snare build. STRIKE: the roll again, from the right; nobody on the right (the barge goes over).
    P(105, '. . s+ . . s- . . s+ . . s- . . s+ . . s- . . s+ . . s-', step=.5)
    #   bar 108 holds nobody
    # ---- The last drop: the longest duel; the control tower goes down; its droids fold up where they stand.
    c.section('Last drop', c.bar(109))
    P(109, 's-&s+ . . . . . s- . . s+ . . s- . . s+ . . s- . . s+ . . s- . . s+ . . . .', step=.5)
    P(113, 's- . t-1:rbs&n0:rbs . n-1^&n+1^ . t+1:rbs&n+2:bs . m-:rideBeat . n+1 . . . m+:rideBeat .')
    P(116, 's-&s+ . . .')
    c.section('The helmet', c.bar(117))
    P(117, 'cN0 . . . . . . .')                        # the last destroyer, close; then the helmet comes down
    # Raised enemies stand on the level's own platforms (fates_places.pads), which the stage places from this list:
    # the same promise a trailing `!` makes, kept by the builder and checked by the level's test.
    c.raised = list(c.perches)
    c.on_scenery.extend(c.perches)
    c.perches = []
    return c


def places(chart):
    """Where each place begins and ends along the route (z in metres), from the chart's own times."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    z = lambda bar, beat=1.0: t(bar, beat) * SPEED
    return {
        'corridor': (-20.0, z(17)),                   # the laser gates
        'shaft': (z(17), z(48) + 4.0),                # the catwalk over the generator shaft
        'door': z(48) + 4.0,                          # the blast door out of the reactor
        'sea': (z(48) + 4.0, z(85) - 1.0),            # the sea city's gallery
        'hatch': z(85) - 1.0,                         # the dock hatch out of the sea city
        'lava': (z(85) - 1.0, chart.duration * SPEED + 40.0),
        'tower': z(109),                              # the control tower beside the lane
        'helmet': z(121),                             # where the player is when the helmet seals
    }
