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
        'ship': 67, 'mast': 73, 'build': 79, 'still': 83, 'beast': 86, 'last': 101, 'under': 102, 'silence': 103}


def pirates_chart(duration):
    c = Chart(BPM, OFFSET, duration, side_entry=False)
    c.tentacles = []        # (beat, kind, x): an obstacle the beast's tentacle bursts up round or slams down on
    c.masts = []            # (beat,): the mast that is shot through and falls across the deck
    P = lambda bar, tokens, **more: c.phrase(c.bar(bar), tokens, **more)

    def tentacle(bar, beat, kind, x=0.0):
        at = c.bar(bar, beat)
        c.rising(at, kind, x)
        c.tentacles.append((at, kind, x))

    # ---- Identity: Broadside. Volleys of pop-ins fired like a ship's guns: a wall of three from one side, answered
    # by the mirror wall a bar later (call and response; the aim travels the width of the lane), escalated to pop-in
    # bursts (a wall and one more) on the drops. Each exchange is closed by a sword clash, never a lone guard: a guard
    # for each hand or a one-two. Four duels on the drums of the loudest instrumental bars, each in its own rhythm:
    # the crane (46-47: both hands, two one-twos), the quay as the first drop ends (50-52: one-two-one, a blow, both
    # hands, a one-two), the snares of the maelstrom (78-81: ten strikes, one-twos across the bar lines) and the
    # beast's back (99-101: two one-twos, both hands); shorter fights in the street (24-25) and on the deck (69-70). A
    # guard on one side is three beats or more after the last on that side, so none runs in behind another.
    # Dodging sits in its own passages: a duck under the first cannon shot, lean-duck figures and a squeeze in the
    # drumless rise, a lean-run and ducks through the cave, a duck run under the fallen mast, lean-ducks in the
    # maelstrom, the beast's tentacles with a shot on the open side.
    # Palette: wall, call-response, popburst, double strike, lean-duck, duck run, duck-shot, lean-shot, a rider and
    # cannon balls. Two mixed passages only: the mast into the maelstrom duel (73-81) and the beast's last bars (97-101).

    # ---- 1. The port at night. The orchestra's hits are the black ship's broadsides; the skeletons answer them.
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
    P(14, 'n-1:bs&n-2^&t-1^ . . .')                    # broadside from the left ...
    P(15, 'n+1:bs&n+2^&t+1^ . . .')                    # ... answered from the right a bar later
    P(16, 's-&s+ . . .')                               # sword clash
    P(17, 'n-1:bs . n+1:bs n-2:bs')
    P(18, 'n+1:bs&n+2^&t+1^ . . .')
    P(19, 'n-1:bs&n-2^&t-1^ . . .')
    P(20, 's- . s+ .')                                 # a slow one-two
    P(21, '. . . n+1:brss')
    P(22, 'n-1:bs&n-2:bs&t-1^ n-2^ . .')               # the broadside in bursts: four inside a beat ...
    P(23, 'n+1:bs&n+2:bs&t+1^ n+2^ . .')               # ... mirrored
    P(24, 's-&s+ . . s-')                              # a street fight on the syncopated kicks: both hands ...
    P(25, 's+ . s- .')                                 # ... and a one-two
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
    P(39, 'n+1:bs&n+2:bs&t+1^ . n-1^ n-2^')
    P(40, 'c0:bs . . .')
    P(41, 'n+2^ . t-1:brss t+1:brss')
    P(42, 'n-1:bs&n-2:bs&t-1^ . . .')
    P(43, 'n+1:bs&n+2:bs&t+1^ . n-1^ .')
    P(44, 'b-1^ n+1:bs b+1^ n-1:bs')                   # cannon balls
    P(45, 'n-1^&n+1^ . |L .')                          # the kick out for a bar: a pair, both sides, a lean
    P(46, 's-&s+ . . s-')                              # the first duel, as the crane's jib breaks: both hands, then
    P(47, 's+ . s- s+')                                # two one-twos
    P(48, 'n+1:bs&n+2^&t+1^ n+2:bs . .')               # the broadside in bursts ...
    P(49, 'n-1:bs&n-2:bs&t-1^ n-2^ . .')               # ... mirrored ...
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
    P(66, 'c0:bs . . .')

    # ---- 3. The ship battle: the deck of a ship locked alongside the black ship. Boarders swing across.
    c.section('Boarding', c.bar(67))
    P(67, 'n-1:bs&n-2^&t-1^ . . .')                    # boarders swing across from the black ship ...
    P(68, 'n+1:bs&n+2^&t+1^ . . .')                    # ... the answer from the right
    P(69, 's-&s+ . . .')
    P(70, 's- s+ . t+1:drop')                          # the clash goes on (a one-two); a boarder off the rigging
    P(71, 'n-1:bs&n-2^&t-1^ . n+1^ .')
    P(72, 'n+1^ . n-1^ .')
    c.rising(c.bar(73), 'LimboShort')                 # the mast, shot through, falls across the deck
    c.masts.append(c.bar(73))
    P(73, '. . _ .')                                   # a duck run under the wreckage ...
    P(74, '_ . _ .')
    P(75, '. . n-1^ n+1:bs')                           # ... then the shooting again
    P(76, 'n-1:bs&n-2^&t-1^ . . .')
    P(77, 'n+1:bs&n+2^&t+1^ . . .')
    P(78, 's- s+ . s-')                                # the second duel, one-twos across the bar line ...
    c.section('Maelstrom', c.bar(79))
    P(79, 's+ . . s-')                                 # ... on into the snares of the maelstrom
    P(80, 's+ . s- s+')                                # ... a sword fight on every snare ...
    P(81, '. s- s+ .')
    P(82, 'n+1^ . |EL . |L . |ER n-1^ |R . _ . _ . |R .')   # the maelstrom opens beyond the rail
    #   bar 85: nobody: the sea goes still

    # ---- 4. The sea beast. Its tentacles come up through the deck and down across it; at the end it takes the ship.
    c.section('Beast', c.bar(86))
    P(86, '. . n-1:bs&n-2^&t-1^ .')                    # a broadside on the eruption ...
    P(87, '. . n+1:bs&n+2^&t+1^ .')                    # ... answered
    tentacle(88, 1, 'Sidestep', -.375)
    P(88, 'n+1:bs . m-:rideBeat .')                    # on the open side of the tentacle; a cannon ball along the rail
    P(89, 'n+1:bs&n+2^&t+1^ . . .')
    P(90, 'n-2^ . n-1^ .')
    tentacle(91, 1, 'LimboShort')
    P(92, 'n+1:bs&n+2^&n-1:bs . . .')
    P(93, 'cN0 . . .')
    tentacle(94, 1, 'Sidestep', .375)
    P(94, 'n-1:bs . . .')                              # on the open side of the tentacle
    P(95, 'n+1:bs&n+2:bs&t+1^ n+2^ . .')               # the broadside in bursts, the last time ...
    P(96, 'n-1:bs&n-2:bs&t-1^ n-2^ b+1^ .')            # ... mirrored, and a ball
    tentacle(97, 3, 'Sidestep', -.375)
    P(97, '. . n+1:bs .')
    P(98, 'n+2:bs . . .')
    tentacle(99, 1, 'Sidestep', -.375)
    P(99, 'n+1:bs . s+ s-')                            # the last duel, on the beast's back: two one-twos ...
    P(100, '. s+ s- .')
    P(101, '. s-&s+ . .')                              # ... and both hands on the last blow; then the beast takes the ship
    # Raised enemies stand on the level's own platforms (pirates_places.pads), which the stage places from this list:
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
