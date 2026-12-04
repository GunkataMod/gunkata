"""The chart of the level `pirates`, and where its places are.

Blasterjaxx's "He's A Pirate", 135 BPM: an orchestral opening whose hits are cannon shots, the theme over
orchestral drums, a long drumless rise, the first drop, a hush, the theme again over drums, a snare build, a
drumless rise and the last drop, which stops dead. A shot is written on a drum or a note and a strike on a drum;
the drums' entry, the first drop and the beast's arrival each land on a broadside (a wall of three on one side).

Enemies arrive through what the world stages (pirates.py reads the chart): skeletons climb out of the surf, the
town's doors burst open, the cursed crew rise out of the heaps of gold, boarders swing across from the black ship
on ropes. Raised enemies stand on the level's own platforms (pirates_places.pads). The beast's tentacles are the
obstacles of the last drop: each is a rising obstacle (`Chart.rising`) that a tentacle bursts up round or slams
down on, recorded in `c.tentacles`.
"""
import os
from ..chartkit import Chart

BPM, OFFSET = 135, 0.048
SPEED = 3.0

# What tools/listen.py heard (separated drums; kick lands 6.6 ms after the grid, middle half within 30.8 ms, by
# quarter -0.8, +6.8, -1.6, +6.9 ms), in bars (1-based) of four beats, 1.778 s each:
#   1-13    0.0 s   the orchestra: hits on bars 2 (+10 dB), 6 (+7), 10 (+4) and 12; quiet between (-24 to -6)
#   14-25   23.2 s  the theme over orchestral drums, -5 dB: drums on most beats, never a steady groove
#   26-27   44.5 s  a few snare hits;  28-37 48.0 s  a drumless rise, -9 to -13 dB; 37 drops to -12.6
#   38-52   65.8 s  the first drop, 11 dB up: kick and snare on every beat; 45 the kick out for a bar, 46 back
#   53      92.5 s  the drums stop; 54 a stutter of kick; 55-57 quiet (-16); 58-61 single hits
#   62-78   108.5 s the theme again over orchestral drums, -5 to -8 dB; the kick out on 64 and 66
#   79-82   138.7 s a snare on the beat, -10 dB;  83-85 145.8 s drumless, rising; 85 drops to -10
#   86      151.2 s the drums come in on its third beat (+6 dB); 87-101 152.9 s the last drop, -1.4 dB
#   102     179.6 s two last blows, on beats 1 and 3; 103 (181.4 s) silence
BARS = {'surf': 1, 'town': 14, 'rise': 28, 'drop': 38, 'out': 45, 'back': 46, 'stop': 53, 'cave': 55, 'crew': 62,
        'ship': 67, 'mast': 75, 'build': 79, 'still': 83, 'beast': 86, 'last': 101, 'under': 102, 'silence': 103}


# Where a crew stands off its grid point (docs/patterns.md, "Feel": a crowd, not a chessboard). A wall of three is
# staggered in depth like a ragged broadside (the first nearest, the last furthest), a single shot is moved a little
# in depth and sideways in a cycle; guards, bombs and riders keep their lanes.
WALL_DEPTH = (0.0, 2.0, 3.5)
SINGLE = ((0.0, -1.5), (.6, 1.0), (0.0, 0.0), (-.7, 2.5), (0.0, .5), (.8, -1.0), (0.0, 0.0), (-.5, 1.5))   # (dx, dz)


def _stagger(c):
    """Wrap c.foe so that every crewman written without an offset gets one, never within 2.3 m of another standing
    there in the same few seconds (two on one spot read as one)."""
    plain, count, turn, placed = c.foe, {}, [0], []
    reach = {'N': 4.0, 'M': 12.0, 'F': 24.0}

    def where(beat, col, row, dist, seq, dx, dz):
        pop = seq in ('bs', 'brss', 'drop', 'bsE', 'bsN', 'aim') or (seq is None and row > 0)
        at = c.time(beat - (c.pop_lead if pop else 0))
        return at, (col * 3.0 + dx, row * 4.0, at * 3.0 + reach[dist] + dz)

    def clear(at, spot):
        return all(abs(at - t) > 3.0 or sum((a - b) ** 2 for a, b in zip(spot, other)) ** .5 >= 2.3 for t, other in placed)

    def foe(beat, col=0, row=0, kind='n', dist='M', seq=None, **more):
        if kind in 'ntc' and not any(k in more for k in ('dx', 'dy', 'dz')) and int(beat // 4) + 1 not in c.on_grid:
            index = count.get(beat, 0)
            count[beat] = index + 1
            side = 1 if col >= 0 else -1
            if index:                                   # the second and third of a wall: further back
                first = ((.5 if index == 1 else -.4) * side, WALL_DEPTH[min(index, 2)])
                tries = [first, (first[0], first[1] + 1.5), (first[0], first[1] - 1.5), (-first[0], first[1] + 3.0)]
            else:
                start = turn[0] % len(SINGLE)
                turn[0] += 1
                tries = [SINGLE[(start + k) % len(SINGLE)] for k in range(len(SINGLE))]
            chosen = tries[0]
            for dx, dz in tries:
                if not row and col and dx * col > 0:     # a floor shooter beside the lane stays inside the strike margin,
                    dx = min(abs(dx), .55) * side if abs(col) < 2 else 0.0    # and inside the ship's rail
                if dist == 'N':
                    dz = max(dz, -.5)
                if clear(*where(beat, col, row, dist, seq, dx, dz)):
                    chosen = (dx, dz)
                    break
            more['dx'], more['dz'] = chosen
        if kind in 'ntc':
            placed.append(where(beat, col, row, dist, seq, more.get('dx', 0.0), more.get('dz', 0.0)))
        return plain(beat, col, row, kind, dist, seq, **more)
    c.foe = foe
    # A passage rewritten later keeps every offset after it where it was: it skips the turns its old crewmen took
    # (and writes its own new crewmen with explicit offsets), so the architecture built round them still fits.
    c.skip_turns = lambda n: turn.__setitem__(0, turn[0] + n)


def pirates_chart_r3(duration):
    """Round 3's chart (Broadside, one verb per passage), kept selectable: set CHART = 'r3' to play it again."""
    c = Chart(BPM, OFFSET, duration, side_entry=False)
    c.tentacles = []        # (beat, kind, x): an obstacle the beast's tentacle bursts up round or slams down on
    c.masts = []            # (beat,): the mast that is shot through and falls across the deck
    c.on_grid = {58, 59, 60, 61, 68, 71, 87, 89, 98, 99}     # bars whose crew stand on their grid points: beside a pillar, a tentacle, the mast
    _stagger(c)
    P = lambda bar, tokens, **more: c.phrase(c.bar(bar), tokens, **more)

    def tentacle(bar, beat, kind, x=0.0):
        at = c.bar(bar, beat)
        c.rising(at, kind, x)
        c.tentacles.append((at, kind, x))

    # ---- Identity: Broadside. Volleys fired like a ship's guns: a wall of three from one side, answered by the
    # mirror wall a bar later (call and response; the aim travels the width of the lane), escalated to bursts on the
    # drops. In each exchange one wall shows itself in the architecture (crews on galleries, wall-walks, gangways and
    # in doorways: pop-ins the world stages) and the answer charges: a runner down the lane out of a gate, a door or a
    # hatch. Each wall is staggered in depth, a ragged broadside. Every sword fight is handed to and from the gun: a
    # raised shot two beats before a guard for each hand, one beat before a one-two, and a shot on the side of the
    # last strike after it. Four duels on the drums of the loudest instrumental bars, each in its own rhythm: the crane
    # (46-47), the quay as the first drop ends (50-52), the snares of the maelstrom (78-81: the signature run, from the
    # level's first centre guard out to the widest) and the beast's back (99-101); shorter fights in the street
    # (16, 20, 24-25) and on the deck (69-70). A guard on one side is three beats or more after the last on that side.
    # Dodging sits in its own passages: a duck under the first cannon shot, lean-duck figures and a squeeze in the
    # drumless rise, a lean-run and ducks through the cave, a duck run under the fallen mast, lean-ducks in the
    # maelstrom, the beast's tentacles with a shot on the open side. The captain (four hits) arrives three times,
    # each time out of the sea: on the quay after the drop (40), out of the gold (66) and up through the deck (93).

    # ---- 1. The port. The orchestra's hits are the black ship's broadsides; the skeletons answer them.
    c.section('Surf', 0)
    P(1, '. . _ .')                                    # down on the sand ...
    P(2, '_ . . .')                                    # ... and under the first shot from the black ship
    P(3, '|L . . . _ . . . |R . . .')                  # quiet: footwork along the beach, nobody to shoot
    P(6, 'n+1:bs&n+2^ . . .')                          # a pair out of the surf on the hit ...
    P(7, 'n-1:bs&n-2^ . n+1^ .')                       # ... answered from the left
    P(8, 'n-1^ . n+2:bs .')
    P(9, 'n-1^ _ . .')
    P(10, 't+1:bs&n+1^&n+2^ . . .')                    # walls of three on the hits of 10 and 11
    P(11, 't-1:bs&n-1^&n-2^ . . .')
    P(12, 'n+1:bs . n-1:bs n0^')
    P(13, '. . |R .')                                  # the bar before the drums: nobody
    # The town: the theme over orchestral drums. Three exchanges, broadside, answer, clash; the third in bursts.
    c.section('Town', c.bar(14))
    P(14, 'n-1:bs&n-2^&t-1^ . . n0^')                  # broadside from the galleries on the left; one on the gate
    P(15, 'n+1&n+2^&t+1^ . n+1^ .')                    # ... answered from the right, a runner down the street
    P(16, 's-&s+ . n-1^ .')                            # sword clash, handed back to the gun
    P(17, 'n-2:drop n0^ n+1:bs .')                     # a sweep: one drops from a gallery, the gate, a door
    # The stab motif (bars 18-20: the orchestra's staccato chords on beat 1 and on 3, 3 1/4, 3 1/2 of each bar,
    # with the kick under most of them): a strike on the stabs the drums play, out of the street's doors. Handed in
    # by a shot from a balcony: centre, the widest right, the left (19's first stab has no drum: it is left to the
    # orchestra), the right, out wide on the left on the last stab; handed out on the next bar's downbeat.
    c.foe(c.bar(17, 4), -1, 1, 'n', dx=-.3, dz=1.0)
    P(18, 's0 . s++ .')
    c.skip_turns(2)
    P(19, '. . s- .')
    c.skip_turns(2)
    P(20, 's+ . s-- .')
    c.foe(c.bar(21), 1, 1, 'n', dx=.4, dz=.5)
    P(21, '. . . n+1:brss')
    P(22, 'n-1:bs&n-2:bs&t-1^ n-2^ . .')               # the broadside in bursts: four inside a beat ...
    P(23, 'n+1:bs&n+2:bs&t+1^ . . .')                  # ... mirrored
    c.foe(c.bar(23, 2), 2, 1, 'n', dx=-.7, dz=2.0)      #   (on the balcony's floor, not its edge)
    c.skip_turns(1)
    P(24, 'n+2^ . . s-')                               # a shot announces the boarders; a blow on the snare ...
    P(25, 's+ . . .')                                  # ... the other hand on the kick, handed back to the gun:
    c.foe(c.bar(25, 3), 1, 1, 'n', dx=.3, dz=.5)
    P(26, '. . |R . . . |L .')                         # the snares of 26
    c.phrase(c.bar(26) + .5, 'n-1^')                  # on the snares, each on the open side of the pillar ahead
    c.phrase(c.bar(27) + .5, 'n+1^')
    # The drumless rise: dodging only, down the quay under the rigging; the shot of the bay passes overhead.
    c.section('Rise', c.bar(28))
    P(28, '|EL . |L . |ER . |R . _ . _ . . . . .')     # lean-duck under the quay's rigging ...
    P(31, '|R . _ .')
    P(32, '|ER . |R . |EL . |L . _ . _ . _ . . .')     # ... mirrored, with a duck more
    # Lookouts on the quay between the leans, each on the open side of the pillar ahead, on a note of the rise
    c.phrase(c.bar(28) + .75, 'n+1^')
    c.phrase(c.bar(32) + 1.75, 'n-1^:aim')            # one only takes aim
    P(36, '. n+1^ . .')
    P(35, '. . |EL . |FL . |L .')                      # a squeeze to the right as the riser climbs
    #   bar 37: nobody, no obstacle: the fort's bell tower is about to go
    # ---- The first drop: the harbour front under the full broadside.
    c.section('Bombardment', c.bar(38))
    P(38, 'n-1:bs&n-2:bs&t-1^ . n+1^ n+2^')
    P(39, 'n+1&n+2:bs&t+1^ . n-1^ n-2^')               # the answer charges out of the water gate
    P(40, 'c0:bs . . n+1^')                            # the captain comes up out of the harbour
    P(41, 'n+2^ . t-1:brss t+1:brss')
    P(42, 'n-1:bs&n-2:bs&t-1^ . . n0^')
    P(43, 'n+1&n+2:bs&t+1^ . n-1^ .')
    P(44, 'b+1v&b+1&b+1^ . n-1^ n-2^')                 # cannon balls, a column of three right at the head
    c.foe(c.bar(45), -1, 1, 'n', dx=-1.4, dz=1.0)       # out at the back of the fort's gallery: the plank in front
    c.foe(c.bar(45), 1, 1, 'n', dx=.5)                  #   of the 44 figure would hide it nearer the lane
    P(45, '. . |L .')                          # the kick out for a bar: a pair, both sides, a lean
    P(46, 's-&s+ . . s-')                              # the first duel, as the crane's jib breaks: both hands, then
    P(47, 's+ . s- s+')                                # two one-twos
    P(48, 'n+1:bs&n+2^&t+1^ . . n+1^')            # the broadside in bursts ...
    P(49, 'n-1&n-2:bs&t-1^ n-2^ . n0^')                # ... mirrored, charging ...
    P(50, 's- s+ . s-')                                # ... and the drop ends in a duel on the quay: one-two-one,
    P(51, 's+ . . s-&s+')                              # a blow, both hands,
    P(52, '. . s- s+')                                 # a one-two as the drums stop
    #   bar 53: the drums stop; the cave's mouth opens under the fort

    # ---- 2. The treasure cave. A hush, single hits, then the theme again: the cursed crew rise out of the gold.
    c.section('Cave', c.bar(54))
    P(54, 'n-1:bs . |R . |FR . . .')                   # squeezed against the cave wall
    P(56, '_ . _ . |L . . .')                          # quiet: ducking through the cave, past the chest
    P(58, '_ . . . n+1:bs . |R . |FR n-1^ |R . n-1:bs . . .')   # past the chest, between the heaps of gold
    c.section('Crew', c.bar(62))
    P(62, 'n-1:bs&n0:bs&n+1:bs n-2^ n+2^ .')           # the crew rise out of the gold in a burst ...
    P(63, 'n-1:bs . n+2^ .')
    P(64, 'n+1:bs&n0:bs&n-1:bs n+2^ n-2^ .')           # ... and again, mirrored
    P(65, 'n+1:bs . t-2^ n+2^')
    P(66, 'c0:bs . . .')                               # the captain rises out of the hoard

    # ---- 3. The ship battle: the deck of a ship locked alongside the black ship. Boarders swing across.
    c.section('Boarding', c.bar(67))
    P(67, 'n-1:bs&n-2^&t-1^ . . .')                  # boarders swing across from the black ship ...
    P(68, 'n+1&n+2^&t+1^ . n-1^ .')                    # ... the answer from the right: one out of the hatch
    c.foe(c.bar(69), -1, 0, 'n', 'M', 'bs', dx=-.3)    # the broadside again from the left ...
    c.foe(c.bar(69), -2, 1, 'n', dx=-.5, dz=2.0)
    c.foe(c.bar(69), -1, 1, 't', dx=.4, dz=3.5)
    c.foe(c.bar(69, 3), 1, 1, 'n', dx=.5, dz=1.0)       # ... a shot on the right,
    c.skip_turns(1)
    c.foe(c.bar(70, 3), 1, 1, 't', dx=.5, dz=1.0)        # an officer on the break,
    c.foe(c.bar(70, 4), -1, 1, 'n', dx=-.4, dz=.5)      # and one on the left hands in to the stabs
    # The stab motif again (bars 71-73), developed: three bars, wider, out of the quarterdeck break's doors.
    P(71, 's- . s+ .')                                 # every stab's downbeat, the hands taking turns, widening ...
    P(72, 's-- . s++ .')
    c.skip_turns(2)
    P(73, '. . s-&s+ .')                               # ... a breath on 73's first stab, both hands on its last
    c.foe(c.bar(74), 1, 1, 'n', dx=.5, dz=.5)            # handed out on the next downbeat
    c.rising(c.bar(75), 'LimboShort')                 # the mast, shot through, falls across the deck
    c.masts.append(c.bar(75))
    P(75, '. . _ .')                                   # a duck run under the wreckage
    c.skip_turns(2)
    P(76, '_ . . .')
    c.skip_turns(1)
    P(77, 'n+1:bs&n+2^&t+1^ . . t-1^&t+1^')            # the doors of the break: two officers, one each side
    P(78, 's0 s- . s+')                                # the second duel, out of the level's first centre guard ...
    c.section('Maelstrom', c.bar(79))
    P(79, 's- . . s+')                                 # ... on into the snares of the maelstrom
    P(80, 's0 . s-- s++')                              # ... a sword fight on every snare, out to the widest ...
    P(81, '. s- s+ .')
    P(82, 'n+1^ . |EL . |L . |ER n-1^ |R . _ . _ . |R .')   # the maelstrom opens beyond the rail
    #   bar 85: nobody: the sea goes still

    # ---- 4. The sea beast. Its tentacles come up through the deck and down across it; at the end it takes the ship.
    c.section('Beast', c.bar(86))
    P(86, '. . n-1:bs&n-2^&t-1^ .')                    # a broadside on the eruption ...
    P(87, '. . n+1&n+2^&t+1^ n-2^')                    # ... answered, charging
    tentacle(88, 1, 'Sidestep', -.375)
    P(88, 'n+1:bs . m-:rideBeat .')                  # on the open side of the tentacle; a cannon ball along the rail
    P(89, 'n+1:bs&n+2^&t+1^ . . .')
    P(90, 'n-2^ . n-1^ .')
    tentacle(91, 1, 'LimboShort')
    P(92, 'n+1:bs&n+2^&n-1:bs . . n+1^')
    c.foe(c.bar(93), 0, 0, 'c', 'M', 'bs', dx=-.9, dz=-1.0)    # the captain comes up through the deck, left of the tentacle
    tentacle(94, 1, 'Sidestep', .375)
    P(94, 'n-1:bs . . n-1^')                           # on the open side of the tentacle
    P(95, 'n+1:bs&n+2:bs&t+1^ n+2^ . .')            # the broadside in bursts, the last time ...
    P(96, 'n-1:bs&n-2:bs&t-1^ n-2^ . .')               # ... mirrored
    tentacle(97, 3, 'Sidestep', -.375)
    P(97, '. . n+1:bs .')
    P(98, 'n+2:bs . . .')
    tentacle(99, 1, 'Sidestep', -.375)
    P(99, '. . s+ s-')                            # the last duel, on the beast's back: two one-twos ...
    P(100, '. s+ s- .')
    P(101, '. s-&s+ . .')                              # ... and both hands on the last blow; then the beast takes the ship
    # Raised enemies stand on the level's own architecture (pirates_places.World.seat) or, where it does not reach,
    # its own platforms (pirates_places.pads), which the stage places from this list: the same promise a trailing `!`
    # makes, kept by the builder and checked by the level's test.
    c.raised = list(c.perches)
    c.on_scenery.extend(c.perches)
    c.perches = []
    return c


# Which chart the level plays: 'r4' (round 4: the deck heels under the broadside) or 'r3' (round 3, kept as it was).
CHART = 'r4'


def pirates_chart(duration):
    if os.environ.get('GUNKATA_PIRATES_CHART', 'r5') == 'r5':     # the chart the level plays; GUNKATA_PIRATES_CHART=r4 builds the one before
        from .r5.pirates import chart as _r5
        from .r5 import temper_early
        _c = _r5(duration)
        temper_early(_c)
        return _c
    return (pirates_chart_r4 if CHART == 'r4' else pirates_chart_r3)(duration)


def pirates_chart_r4(duration):
    """Round 4: Broadside, and every broadside moves the ship.

    The exchange stays (a wall of three from one side, answered by the mirror wall), and the body now answers the
    gun on the drums: after a wall the deck heels, a lean held over two or three consecutive kicks, the first pillar
    carrying a boarder (most often across the body: the lean goes away from the pillar, the gun to the boarder who
    stands beyond it, Near), a strike on the high side on the second kick; and an exchange closes with a lean and a
    duck at once under falling rigging. The two risers (34-36, 83-84) are the same eighth-note chain both times. The
    quiet bars rest: the surf has only its cannon hits, the rise and the cave almost nothing. Near pop-ins are written
    a beat and a half deep (dz 1.5): at 135 BPM a pop-in shows two beats early, and at Near range without it the
    boarder would stand at the player's elbow.
    """
    c = Chart(BPM, OFFSET, duration, side_entry=False)
    c.tentacles = []
    c.masts = []
    c.on_grid = {39, 41, 43, 50, 58, 59, 60, 61, 63, 65, 67, 68, 71, 87, 88, 89, 97, 98, 99}
    _stagger(c)
    P = lambda bar, tokens, **more: c.phrase(c.bar(bar), tokens, **more)

    def tentacle(bar, beat, kind, x=0.0):
        at = c.bar(bar, beat)
        c.rising(at, kind, x)
        c.tentacles.append((at, kind, x))

    def boarder(bar, beat, col, kind='n'):
        """A boarder at Near range beside the pillar of this beat, standing beyond it (across the body)."""
        c.foe(c.bar(bar, beat), col, 0, kind, 'N', 'bs', dx=0.0, dz=1.5)

    # ---- 1. The port. The orchestra's hits are the black ship's broadsides; the body moves only on them.
    c.section('Surf', 0)
    P(2, '_ . . .')                                    # under the first shot from the black ship (the kick on 2)
    P(6, 'n+1:bs&n+2^ . . .')                          # a pair out of the surf on the hit ...
    P(7, 'n-1:bs&n-2^ . n+1^ .')                       # ... answered from the left
    P(8, 'n-1^ . n+2:bs .')
    P(9, '_ . . .')                                    # down on the snare hit
    P(10, 't+1:bs&n+1^&n+2^ . . .')                    # walls of three on the hits of 10 and 11
    P(11, 't-1:bs&n-1^&n-2^ . . .')
    P(12, 'n+1:bs . n-1:bs n0^')
    #   13: nothing at all: a breath before the drums
    # The town. [CELL A] the gun's bar (a wall on the B of 1) and the body's bar (the heel on the snare of 3).
    c.section('Town', c.bar(14))
    P(14, 'n-1:bs&n-2^&t-1^ . . |L')                   # broadside from the left; the deck heels away from it on the kick
    boarder(14, 4, -1)                                 # ... and a boarder stands on the wall's side, beyond the pillar
    P(15, 'n+1&t+1^ . . |L')                           # the mirror wall, one charging down the street; the deck still lists
    c.foe(c.bar(15), 2, 1, 'n', dx=-.6, dz=1.0)
    P(16, 's-&s+ . n-1^ .')                            # the clash on the B, handed back
    P(17, 'n-2:drop n0^ n+1 .')
    # The stab motif (18-20), exactly as round 3: a strike on the stabs the drums play, handed in and out by the gun.
    c.foe(c.bar(17, 4), -1, 1, 'n', dx=-.3, dz=1.0)
    P(18, 's0 . s++ .')
    c.skip_turns(2)
    P(19, '. . s- .')
    c.skip_turns(2)
    P(20, 's+ . s-- .')
    c.foe(c.bar(21), 1, 1, 'n', dx=.4, dz=.5)
    P(21, '. . . n+1:brss')
    P(22, 'n-1:bs&n-2^&t-1^ . . |L')                   # [CELL A] again: the theme's G bars return, so does the exchange
    boarder(22, 4, -1)
    P(23, 'n+1:bs&n+2:bs&t+1^ . . |R&nN-1')              # ... grown: a runner on the body side
    c.foe(c.bar(23, 2), 2, 1, 'n', dx=-.7, dz=2.0)
    c.skip_turns(1)
    P(24, 'n-2^ . . s-')                               # a shot announces the boarders; a blow on the snare ...
    P(25, 's+ . . .')                                  # ... the other hand on the kick, handed back to the gun
    c.foe(c.bar(25, 3), 1, 1, 'n', dx=.3, dz=.5)
    P(26, '. . |ER .')                                 # the snare fill: lean left round the outer pillar
    P(27, '. . |L&- .')                                # the roll: lean right and duck at once
    c.phrase(c.bar(26) + .5, 'n-1^')                  # on the snare, on the open side of the pillar ahead
    # The rise: rest, two lookouts on the quiet kick, then [CELL B] the riser: a chain on the eighth-note roll
    # closing in, a lean and a duck at once, the mirror chain.
    c.section('Rise', c.bar(28))
    # [CELL D] the drums' four even beats (30-33): a pair charging down the street on 1 and 3, mirrored bar to bar,
    # three times, grown by a lookout on the fill of 33. Written with their own offsets (the stagger's turns of the two
    # pop-ins they replace are skipped), so every crewman after them stands where he stood.
    for bar, first in ((30, -1), (31, 1), (32, -1), (33, -1)):
        c.foe(c.bar(bar, 1), first, 0, 'n', dx=(.3, .3, .3, .3)[bar - 30] * first, dz=(-1.0, 1.0, 0.0, .5)[bar - 30])
        c.foe(c.bar(bar, 3), -first, 0, 'n', dx=-.4 * first, dz=(1.5, 0.0, 2.0, -.5)[bar - 30])
    c.foe(c.bar(33, 4), 2, 1, 'n', dx=0.0, dz=.5)
    c.skip_turns(2)
    P(34, '|EL . |FL . |EL |FL |L |L&- . |ER |R |R&-')
    c.foe(c.bar(35, 1), 1, 0, 'n', 'N', dx=0.0, dz=-.5)   # a boarder carried on the long heel, on the body's side,
                                                       # this side of the bar three beats on (a beat before it, any
                                                       # enemy is hidden behind it)
    #   37: nobody, no obstacle: the fort's bell tower is about to go
    # ---- The first drop. [CELL C] the heel: the wall's bar, then the deck listing over consecutive kicks, the
    # boarder beyond the first pillar, a strike on the high side on the second; grown from two kicks to three.
    c.section('Bombardment', c.bar(38))
    P(38, 'n-1:bs&n-2:bs&t-1^ . . n+1^')
    P(39, '|L |L&s+ . n+1:bs')
    boarder(39, 1, -1)
    c.foe(c.bar(40), 0, 0, 'c', 'M', 'bs', dx=-.9, dz=-1.5)    # the captain comes up out of the harbour, clear of 41's pillars
    c.foe(c.bar(40, 4), -2, 1, 'n', dx=0.0, dz=1.0)    # the wall bar's last shot, as at 38 and 42 (the cell exact),
                                                       # on the left: 41's heel pillars are on the right
    P(41, '|R |R&s- . n+1:bs')
    boarder(41, 1, 1)
    P(42, 'n-1:bs&n-2:bs&t-1^ . . n+1^')
    P(43, '|L |L&s+ . n+1^')                           # = 39: the cell three times, token for token
    boarder(43, 1, -1)
    P(44, 'b+1v&b+1&b+1^ . n-1^ n-2^')                 # cannon balls in a column beside the head
    c.foe(c.bar(45), -1, 1, 'n', dx=-1.4, dz=1.0)
    c.foe(c.bar(45), 1, 1, 'n', dx=.5)
    P(45, '. . |L .')                                  # the kick out: still listing
    P(46, 's-&s+ . . s-')                              # the crane's duel: both hands as the jib breaks ...
    P(47, 's+ . s- s+')                                # ... two one-twos
    P(48, 'n+1:bs&n+2^&t+1^ . . n+1^')
    P(49, 'n-1:bs&n-2:bs&t-1^ n-2^ . |R')
    P(50, '|R&nN-1 |R&s- |R n-2:bs')                     # the heel's last statement, grown to four kicks (49.4-50.3), a
                                                       # runner on the body side
    P(51, '. |R |R&- .')                               # held into the lean-duck
    P(52, 's+ . s- s+')                                # the one-two-one as the drums stop
    #   53: nothing (the drums stop)

    # ---- 2. The treasure cave: the deep valley, almost nothing to do.
    c.section('Cave', c.bar(54))
    P(54, 'n-1:bs . . .')                              # the single kick
    P(58, '|R . . . n+1:bs . . . |L . n-1:bs . n+1^ . . .')   # a lean on a hit, the shot on the next hit as the pillar passes
    c.section('Crew', c.bar(62))
    P(62, 'n-1:bs&n-2^&n+1:bs . n-2^ n+2^')            # the crew rise out of the gold
    P(63, 'n-1:bs . |L&nN+1 .')                        # [CELL A] returns with the theme
    P(64, 'n+1:bs&n+2:bs n+2^ . n-2^')
    P(65, 'n+2:bs |L&nN+1 . .')
    c.foe(c.bar(66), 0, 0, 'c', 'M', 'bs', dx=.6, dz=1.0)     # the captain rises out of the hoard

    # ---- 3. The ship battle.
    c.section('Boarding', c.bar(67))
    P(67, 'n-1:bs&n-2^&t-1^ . . |L')                   # = 14
    boarder(67, 4, -1)
    P(68, 'n+1:bs&n+2^&t+1^ . . |R')                   # = 15 grown: the second boarder across the body too
    boarder(68, 4, 1)
    c.foe(c.bar(69), -1, 0, 'n', 'M', 'bs', dx=-.3)
    c.foe(c.bar(69), -2, 1, 'n', dx=-.5, dz=2.0)
    c.foe(c.bar(69), -1, 1, 't', dx=.4, dz=3.5)
    c.foe(c.bar(69, 3), 1, 1, 'n', dx=.5, dz=1.0)
    c.skip_turns(1)
    c.foe(c.bar(70, 3), 1, 1, 't', dx=.5, dz=1.0)
    c.foe(c.bar(70, 4), -1, 1, 'n', dx=-.4, dz=.5)
    # The stab motif again (71-73), exactly as round 3.
    P(71, 's- . s+ .')
    P(72, 's-- . s++ .')
    c.skip_turns(2)
    P(73, '. . s-&s+ .')
    c.foe(c.bar(74), 1, 1, 'n', dx=.5, dz=.5)
    c.rising(c.bar(75), 'LimboShort')                  # the mast, shot through, falls across the deck
    c.masts.append(c.bar(75))
    P(75, '. . _ .')                                   # under the wreckage
    P(76, '|R&- . . .')                                # lean and duck under the last of the spar
    P(77, 'n+1:bs&n+2^&t+1^ . . t-1^&t+1^')
    P(78, 's0 . s- s+')                                # the boarding ends on three blows on the loud F bar
    c.section('Maelstrom', c.bar(79))
    P(79, '. n-1^ . . . n+1^ . . . . n-2^ .')          # the quiet build: one in the rigging a bar, aim only
    P(82, 'n+1^ . |EL .')
    c.foe(c.bar(82, 3), 1, 0, 'n', 'N', dx=0.0, dz=.5)   # the reprise grown: a boarder on the lean into it ...
    P(83, '|EL |FL |L |L&- . |ER |R |R&-')             # [CELL B] = 35-36: the same riser, the same chain, grown
    c.foe(c.bar(83, 1), 1, 0, 'n', 'N', dx=0.0, dz=-.5)   # ... and the boarder of 35.1 on the heel
    #   85: nobody: the sea goes still

    # ---- 4. The sea beast. [CELL C] on its tentacles; the crane's duel returns mirrored on its back.
    c.section('Beast', c.bar(86))
    P(86, '. . n-1:bs&n-2^&t-1^ .')
    P(87, '. . n+2:bs&n+2^&t+1^ n-2^')
    tentacle(88, 1, 'Sidestep', -.375)
    P(88, '. |L&s+ . .')                               # a tentacle bursts up on the left: the heel, held, a blow on the high side
    boarder(88, 1, -1)
    P(89, 'n+2&n+2^&t+1^ . . .')
    P(90, 'n-2^ . |R&- .')                             # lean and duck as the arm comes over ...
    tentacle(91, 1, 'LimboShort')                      # ... and slams down
    P(92, 'n+1&n+2^&n-1:bs . . n+1^')
    c.foe(c.bar(93), 0, 0, 'c', 'M', 'bs', dx=-.9, dz=-1.0)    # the captain comes up through the deck
    tentacle(94, 1, 'Sidestep', .375)
    P(94, '. |R&s- . n-1^')                            # a tentacle up on the right: the heel held left, a blow on the high side
    P(95, 'n+1:bs&n+2:bs&t+1^ n+2^ . .')
    tentacle(96, 3, 'Sidestep', .375)                  # a tentacle up on the right: lean left on the kick
    P(96, 'n-1:bs&n-2:bs&t-1^ n-2^ . .')
    tentacle(97, 3, 'Sidestep', -.375)
    boarder(97, 3, -1)
    P(98, 'n+2:bs . . .')
    P(98, '. . . s-&s+')                               # the crane's duel mirrored on the beast's back ...
    P(99, '. . s+ s-')
    P(100, '. s+ s- .')
    P(101, '. s-&s+ . .')                              # ... grown: both hands on the peak's kick; then the beast takes the ship
    c.raised = list(c.perches)
    c.on_scenery.extend(c.perches)
    c.perches = []
    return c


def places(chart):
    """Where each place begins and ends along the route (z in metres), from the chart's own times."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    z = lambda bar, beat=1.0: t(bar, beat) * SPEED
    return {
        'beach': (-20.0, z(14) - 4.0),                # the beach below the town, the surf on the right
        'town': (z(14) - 4.0, z(33)),                 # the street through the town
        'quay': (z(33), z(53) + 6.0),                 # the harbour front under the fort
        'mouth': z(53) + 6.0,                         # the cave's mouth under the fort
        'cave': (z(53) + 6.0, z(66, 3)),
        'chest': z(61) + 1.0,                         # the chest on its hill of gold, seen ahead after the bar at 58
        'gangway': z(66, 3),                          # out of the cave onto the deck
        'deck': (z(66, 3), chart.duration * SPEED + 40.0),
        'beast': z(86, 3),                            # where the player is when the beast comes up
        'under': z(102),                              # where the player is taken under
    }
