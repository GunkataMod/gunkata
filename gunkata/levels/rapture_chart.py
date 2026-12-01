"""The chart of the level `rapture`, and where its places are.

Caravan Palace's "Clash", 127 BPM: electro swing played straight (every off-beat drum and note lands on the half
beat, measured on the separated stems), a four-on-the-floor kick under a horn riff, with drops that come back after
stops. A journey through three places: the descent and arrival (the lighthouse, the dive past the bronze giant,
the city's lights coming on, the bathysphere docking); the halls (the welcome hall, the leaking arcade, the
theatre, the diving-suit guardian, the tunnel that floods); and the heart of the city (the founder's office, the
core chamber, the giant that rises out of the core as the dome breaks).

A shot is written on a kick, a snare or a note and a strike on a drum. The level's identity is dread by contrast:
still passages where single figures appear in place and wait, against ambushes that come at once out of a silence,
and its own punch, guards on the drums' syncopation (see `rapture_chart`). Enemies arrive through what the world
stages: citizens come out of shop doors in the arcade and drop through ceiling hatches in the halls. The helpers
below record where and when; the stage reads them.
"""
import re

from ..chartkit import Chart

BPM, OFFSET = 127, 0.225
SPEED = 3.0

# What tools/listen.py heard (separated drums; kick lands +0.2 ms after the grid, middle half within 1.4 ms; by
# quarter +0.3, +0.5, +0.1, +0 ms), in bars (1-based) of four beats, 1.890 s each. Bar lines fall on beat 0:
# every entry and every stop starts a row. No swing: folded on the beat, the off-beat snare, hat and horn peak at
# exactly half a beat in every section (drops, groove, breaks).
#   1       0.2 s   quiet; 2 a hit (+8 dB), then a snare on and off the beat with no kick (3-4, -10 dB)
#   5-14    7.8 s   the kick comes in: kick and snare on 2 and 4, the riff between (-7 rising to -3.5)
#   15-17   26.7 s  the riff thins out (-8.5); 18 a fill
#   19-34   34.2 s  the first drop: kick on every beat, snare on 1 and 3 and the off-beats (-2.5 to -4)
#   35-37   64.5 s  the kick out: the horns alone (-4); 38 a pickup
#   39-41   72.0 s  four on the floor; 42 the kick out for a bar
#   43-50   79.6 s  the groove again;  51 the drums stop (-9);  52 a fill
#   53-60   98.5 s  the second drop
#   61-67   113.6 s the drums stop: the tune alone (-8 rising to -4.5);  68-72 a build, the kick back on 72's last beat
#   73-75   136.3 s four on the floor;  76 the kick out for a bar
#   77-84   143.8 s the third drop;  84 a fill
#   85-89   159.0 s a breakdown, 7 dB down: a snare on the off-beats, a kick on 2 (-11 to -9)
#   90-95   168.4 s the build (-7 to -3)
#   96      179.8 s the drums stop for a bar
#   97-111  181.6 s the last drop (-3 to -2.2);  112 the kick out for a bar
#   113-120 211.9 s the loudest bars of the song (-2);  121 (227.0 s) the last big kick, then the song falls away
BARS = {'hall': 1, 'hit': 2, 'dive': 5, 'giant': 9, 'thin': 15, 'fill': 18, 'reveal': 19, 'whale': 23, 'dock': 35,
        'step': 38, 'welcome': 39, 'out1': 42, 'groove': 43, 'stop1': 51, 'arcade': 53, 'tunnel': 57, 'theatre': 61,
        'build1': 68, 'guardian': 73, 'turns': 76, 'charge': 77, 'cracks': 83, 'office': 85, 'core': 90, 'stop2': 96,
        'giant_rises': 97, 'out2': 112, 'climax': 113, 'dome': 117, 'last': 121}


RUNNER = re.compile(r'^([ntc])([+-]\d)(:\w+)?$')


def settle(tokens, pit=False):
    """A floor shooter due on the beat after a guard, on that guard's side, is behind the guard's hatch in its last
    metres (test_level_halo.bunches, 'guard and shooter'). It crosses to the other side of the lane, unless that side
    is behind the pillar the guard is leaned past (or one in the next two beats) or the next beat brings a guard there, and then it goes up on a pad,
    clear over both. With `pit` (the core chamber, the pit beyond the rail on the left) whoever crosses to the left
    appears in place rather than running in over the drop."""
    out = tokens.split()
    side_of = lambda t: {-1 if '-' in g else 1 if '+' in g else 0 for g in t.split('&') if g.startswith('s')}
    for k in range(1, len(out)):
        guards = side_of(out[k - 1])
        found = RUNNER.match(out[k])
        if not guards or not found:
            continue
        side = -1 if found.group(2).startswith('-') else 1
        if side not in guards and 0 not in guards:
            continue
        after = side_of(out[k + 1]) if k + 1 < len(out) else set()
        near = out[k - 1:k + 3]                       # the pillar the guard is leaned past, or the next ones
        pillar = {-1 if p in ('|L', '|FL', '|EL') else 1 for t in near for p in t.split('&') if p.startswith('|') and p not in ('|C', '|G')}
        if 0 in guards or -side in after or 0 in after or -side in pillar:
            out[k] = found.group(1) + found.group(2) + '^'
        else:
            seq = found.group(3) or (':bs' if pit and side > 0 else '')
            out[k] = found.group(1) + ('+' if side < 0 else '-') + found.group(2)[1:] + seq
    return ' '.join(out)


def rapture_chart(duration):
    c = Chart(BPM, OFFSET, duration)
    c.doors = []           # (seconds a citizen appears, x, z): steps out of a shop door in the arcade
    c.hatches = []         # (seconds, x, z): drops through a hatch in a hall's ceiling
    c.drill = []           # seconds of the bar that rises under the guardian's drill
    P = lambda bar, tokens, **more: c.phrase(c.bar(bar), settle(tokens, pit=bar >= BARS['giant_rises']), **more)

    def spot(shot, col, dist=12.0):
        appears = c.time(shot - c.pop_lead)
        return appears, col * 3.0, appears * SPEED + dist

    def door(bar, beat, token):
        """A citizen who steps out of a shop door in the arcade: shot on `bar`, `beat` (a pop-in, column 2)."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', 'bs')
        c.doors.append(spot(shot, col))

    def hatch(bar, beat, token):
        """A citizen who drops through a hatch in the ceiling: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        col = int(token[1:])
        c.foe(shot, col, 0, token[0], 'M', 'drop')
        c.hatches.append(spot(shot, col))

    def at(bar, figure):
        """Tokens each on a beat of its own, counted from beat 1 of `bar` (and on past 4 into the next bars):
        '1s- 2s+ 2.75s- 4s+' is the swing figure, a guard on the push a sixteenth before beat 3."""
        for item in figure.split():
            beat, token = re.match(r'(\d+(?:\.\d+)?)(.+)$', item).groups()
            c.phrase(c.bar(bar, float(beat)), token)

    # The identity: dread by contrast. Stalking passages where single figures appear in place and wait (the
    # lighthouse, the docking, the theatre, the office) against ambushes that come at once out of a silence: Near
    # runners and a heavy closing in on the first beat of a drop. Between them the level's own figure, the swing
    # punch: runs of guards on the drums' syncopation (the push a sixteenth before beat 3, the off-beat snare), a
    # different hand pattern each time it comes back (alternating, both hands then singles, off-beat led, straight
    # into swung), each with a beat of approach and an empty beat or two after. Dodging comes in corridors: lean
    # runs to one side closed by a duck on the push. A passage is given to one verb; the guardian's charge and the
    # dome breaking are the two places where shooting, punching and dodging mix. Height is used on purpose: the
    # theatre's boxes, the hall's balconies at its far end, the guardian's lunge (nobody on its floor), the gantries
    # facing the giant. Not everywhere.

    # ---- 1. The lighthouse. A hit, then the snare alone: the hall's columns, and nobody yet.
    c.section('Lighthouse', 0)
    P(2, '|R . . . . . |L .')

    # ---- The dive. The kick comes in on 2 and 4: figures appear on the backbeat, then a corridor through the tube
    # (leans to one side, a duck on the 'a' of 3) with someone waiting over it, then the first heavy, alone.
    c.section('The dive', c.bar(5))
    P(5, '. n-1:bs . n+1:bs . n-1:bs t0:bs n+1:bs')
    P(7, 'n0:bs . n+1:bs n-1:bs . n+2:bs . t-1:bs')
    at(9, '2|L 4|L 6|L 7.75_ 10|R 12|R 14|R 16n-1^')
    P(13, 'c0 . . . n+1:bs . n-1:bs n+1:bs')
    # The riff thins out: two figures in three bars, a duck on the kick; bar 18 holds nobody.
    c.section('Thinning', c.bar(15))
    P(15, '. . n+1^ . . . n-1:bs .')
    at(17, '4_')

    # ---- The first drop: the lights of the city come on, and they are already close (a near rush, a heavy at
    # arm's length). Then the swing punch in its simple form: alternating hands, two on the beat and a beat's
    # breath, a three-beat cell across the four-beat bar. A corridor, then shooting with a heavy alone.
    c.section('The city', c.bar(19))
    P(19, 'tN-1&tN+1 . n+2:bs n-1:bs&n+1:bs cN0 . . .')
    at(21, '1s- 2s+ 4s- 5s+ 7s- 8s+ 10s- 11s+ 13s- 14s+ 16n0^')
    at(25, '2|L 4|L 6|L 7.75_ 10|R 12|R 14|R 15.75_')
    P(29, '. . n-1:bs n+1:bs n-2:bs&n+2:bs . t0:bs n-1:bs')
    P(31, 'nF-1^&nF+1^ . n0:bs n+1:bs c0 . . n+2:bs')
    P(33, 'n-1:bs&n0:bs&n+1:bs . n-2:bs n+2:bs . n0:bs . n+1:bs')
    # The horns alone: the bathysphere comes down into its dock ahead; figures wait beside the lane, nobody in it.
    c.section('Docking', c.bar(35))
    P(35, 'n-1:bs . . . n+1:bs . n-1:bs .')

    # ---- 2. The welcome hall. Four on the floor: they come through the ceiling on the kicks, and the heavy close.
    # Then the swing punch again, both hands at once and then one each, on a seven-beat cycle across the bars.
    c.section('Welcome hall', c.bar(39))
    hatch(39, 1, 't0')
    P(39, '. n-1^ . n+1^ . n-1:bs . n+2:bs')
    hatch(41, 1, 'n1'); hatch(41, 3, 'n-1')
    at(41, '2n+2:bs 6n-2:bs 7n0:bs')
    hatch(43, 1, 't1'); hatch(43, 3, 't-1')
    at(44, '1cN0')
    at(45, '1s-&s+ 4s- 5s+ 8s-&s+ 11s- 12s+ 15s-&s+')
    # The far end of the hall: a line up on the balconies, then the floor.
    P(49, 'n-1^&n0^&n+1^ . n-2:bs . n+2:bs n-1:bs n+1:bs n0:bs')
    #   bar 51: the drums stop; 52 a fill: nobody

    # ---- The arcade: the second drop. Two rush in from the dark; then the shop doors open one after another down
    # both sides and the heavy comes out of the last. The glass tunnel is footwork: lean runs, ducks on the push.
    c.section('Arcade', c.bar(53))
    P(53, 'tN-1&nN0&tN+1 . . . n-1:bs&n+1:bs . n0:bs .')
    door(53, 3, 'n2'); door(53, 4, 'n-2'); door(54, 2, 't2'); door(54, 4, 'n-2'); door(55, 1, 'n2'); door(55, 3, 't-2')
    at(55, '4n-1:bs')
    P(56, 'cN0 . . .')
    at(57, '1|R 3|R 5|R 6.75_ 9|L 11|L 13|L 14.75_')
    # ---- The theatre. The drums stop: the tune alone. One figure at a time up in the boxes, then nothing; a Tough
    # on the stage as the curtains part (66). The build is a corridor into the silent bar.
    c.section('Theatre', c.bar(61))
    P(61, '. . n+2^ . . n-2^:aim . .')
    P(63, '. . . . n+1^:bsN . . .')
    P(65, '. . . . t0:bs . . n-2^')
    at(68, '4n+1^')
    at(69, '1|L 3|L 5|L 6.5_ 9|R 11|R 13|R 14.5_')

    # ---- The guardian: four on the floor. A rush out of the silent bar 72 ending on a heavy at arm's length; it
    # turns on the player in the kick-out bar and charges on the drop. During its lunge only the raised and the
    # wide; the drill thrust is ducked, and then the longest punch so far, led off the beat, through the flood.
    c.section('The guardian', c.bar(73))
    P(73, 'tN-1 . tN+1 n-2:bs nN-1 nN+1 . cN0')
    at(75, '3n-1:bs 4n+1:bs 8n-2:bs')
    c.rising(c.bar(79), 'LimboShort')                   # the drill thrust across the lane: duck it
    c.drill.append(c.time(c.bar(79)))
    P(77, 'n-1^&n+1^ . n-2^ . n-2:bs . n-1^ .')         # nobody on the floor ahead of the guardian's lunge
    at(79, '4n0^')
    at(80, '2s- 2.75s+ 5s- 7s+ 8s- 9.5s+ 10.75s- 12s+ 13s- 14.5s+ 16s- 17s+ 18.5s- 19.5s+')
    # ---- 3. The founder's office. A breakdown: the snare on the off-beats, quiet; two figures and the heavy close.
    c.section('Office', c.bar(85))
    P(85, '. t-1:bs . . . n+1:bs . .')
    at(86, '4n-1:bs')
    P(87, '. cN0 . . . . n-1^ .')
    at(89, '1_')
    # ---- The core chamber: the build. Catwalk corridors on the off-beat snare, a duck on the 'and' inside each,
    # someone waiting on the gantry at the end of each, then a slalom into the stop.
    c.section('Core', c.bar(90))
    at(90, '2|L 3.5|L 4.5_ 6|L 8n-1^ 10|R 11.5|R 12.5_ 14|R 16n+1^ 18|L 20|R 22|L 24|R')
    #   bar 96: the drums stop: nobody

    # ---- The last drop: the giant rises out of the core. Beyond the rail on the left is the pit, so whoever stands
    # on the left of the catwalk appears in place (a pop-in) rather than running in over the drop. A line on the
    # gantries as it rises, rushes on the right, heavies; then the swing punch, straight into swung, and a corridor.
    c.section('The giant', c.bar(97))
    P(97, 'n-1^&n0:bs&n+1^ . tN+1 . n-1:bs n+1:bs tN+1 n+2^')
    P(99, 'cN0 . . . n-2:bs n+2:bs n-1:bs .')
    P(101, 'n-1:bs&n0:bs&n+1:bs n+2:bs . tN+1 . n-1^ n+1^ .')
    P(103, 'cN0 . . . n-2:bs n+1:bs n+2:bs .')
    at(105, '1s- 2s+ 4s- 5s+ 6.75s- 8s+ 10s- 11.5s+ 12.5s- 14s+ 14.75s- 16.5s+')
    at(109, '3nF-1^ 6|R 7|R 8|R 9.75_ 11|L 12|L 13|L 14.75_')
    #   bar 112: the kick out: nobody
    # ---- The dome breaks: the loudest bars, and the second passage that mixes all three. Both hands as the giant's
    # hand goes up; a rush; the swing punch; a burst; a corridor and a duck; the punch again; the heavy; and both
    # hands on the last kick as the sea comes in.
    c.section('The dome breaks', c.bar(113))
    at(113, '1s-&s+ 3tN+1 4n+2^ 5s- 6s+ 8s-')
    at(115, '1n-1^&n+1^ 2t+1:bs 3n-2:bs 4n+2:bs 5|L 6|L 6.75_ 9s+ 10s- 11.5s+ 13s- 15n+1:bs 16n-1:bs')
    at(119, '1cN0 4tN+1 7n-1:bs&n+1:bs')
    P(121, 's-&s+ . . .')                               # the last big kick: both hands, and the sea comes in
    # Raised enemies stand on the level's own platforms (rapture_places.pads), placed from this list.
    c.raised = list(c.perches)
    c.on_scenery.extend(c.perches)
    c.perches = []
    return c


def places(chart):
    """Where each place begins and ends along the route (z in metres), from the chart's own times."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    z = lambda bar, beat=1.0: t(bar, beat) * SPEED
    return {
        'lighthouse': (-20.0, z(5) + 4.0),           # the round hall, the bust over the lane, the moon pool
        'board': 15.0,                               # the bathysphere the player walks through, about 5 s in
        'dive': (z(5) + 4.0, z(19)),                 # the glass tube down past the bronze giant
        'city': (z(19), z(37) + 2.0),                # the tube among the towers, the lights on
        'dock': z(38),                               # the bathysphere docked across the lane: walked through
        'welcome': (z(38) + 3.0, z(51) + 4.0),       # the welcome hall
        'arcade': (z(51) + 4.0, z(61)),              # the leaking arcade, then a glass tunnel with water on its panes
        'tunnel': (z(57), z(61)),
        'theatre': (z(61), z(73) - 2.0),             # the theatre: the grand staircase, the stage
        'guardian': (z(73) - 2.0, z(85)),            # the promenade where the guardian walks
        'flood': (z(83), z(85)),                     # the glass tunnel that cracks and floods
        'office': (z(85), z(90)),                    # the founder's office
        'core': (z(90), chart.duration * SPEED + 40.0),   # the core chamber under the glass dome
        'last': z(121),
        'boss': z(121) + 13.0,                      # where the giant comes to rest: beyond where the level ends (z(121) + 6.6)
        'window': z(121) + 21.0,                    # the chamber's end window, behind the giant
    }
