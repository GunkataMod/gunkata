"""The chart of the level `fates`, and where its places are.

Apashe's "Duel Of The Fates", 147 BPM: a choir and strings with no drums, a half-time kick, a build to the first
drop (bar 29), a half-time groove, a hush (bars 62 to 64), the second movement's build to the loudest drop (bar 85)
and the last drop (bar 109). A shot is written on a kick or a note and a strike on a drum; the level is a saber
duel: blocks of guards taken by turns on the drums, the choir's passages given to dodging, short blocks of
shooting between; every drop lands on a guard for each hand. Enemies arrive through what the world stages: destroyers roll in along the catwalk and
unfold, droids are lifted up the sea city's lift tubes, and the lava works' crane lets them down from overhead.
The helpers below record where and when, and the stage reads them.
"""
import os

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


# Which chart the level plays: 'r4' (round 4, the half-time clash: docs/patterns.md, "What the tens do") or 'r3' (the
# round-3 chart the owner played on 2026-12-01). One line reverts the rechart. 'r4alt' is an alternative to r4 that
# adds the level a motif of its own (fates_chart_r4alt); it is built as a separate level by setting the environment
# variable GUNKATA_FATES_CHART=r4alt, and the default build does not change.
CHART = 'r4'
CHARTS = ('r3', 'r4', 'r4alt')


def chart_choice():
    """The chart a build plays: GUNKATA_FATES_CHART if it is set, else CHART."""
    which = os.environ.get('GUNKATA_FATES_CHART') or CHART
    if which not in CHARTS:
        raise ValueError(f'GUNKATA_FATES_CHART={which!r}: choose one of {", ".join(CHARTS)}')
    return which


def fates_chart(duration):
    if os.environ.get('GUNKATA_FATES_CHART', 'r5') == 'r5':     # the chart the level plays; GUNKATA_FATES_CHART=r4 builds the one before
        from .r5.fates import chart as _r5
        from .r5 import temper_early
        _c = _r5(duration)
        temper_early(_c)
        return _c
    return {'r3': fates_chart_r3, 'r4': fates_chart_r4, 'r4alt': fates_chart_r4alt}[chart_choice()](duration)


def _finish(c):
    # Raised enemies stand on the level's own platforms (fates_places.pads), which the stage places from this list:
    # the same promise a trailing `!` makes, kept by the builder and checked by the level's test.
    c.raised = list(c.perches)
    c.on_scenery.extend(c.perches)
    c.perches = []
    return c


def _begin(duration):
    """The chart, its phrase helper and the staged arrivals the world reads: -> (c, P, roll, lift, drop)."""
    c = Chart(BPM, OFFSET, duration)
    c.rolls = []           # (seconds a destroyer appears, x, z): it rolls in along the catwalk as a wheel and unfolds
    c.lifts = []           # (seconds, x, z): a droid lifted up through the sea city's floor
    c.drops = []           # (seconds, x, z): a droid let down from the lava works' crane
    P = lambda bar, tokens, **more: c.phrase(c.bar(bar), tokens, **more)

    def spot(shot, col, dist=12.0):
        appears = c.time(shot - c.pop_lead)
        return appears, col * 3.0, appears * SPEED + dist

    # Placement like a crowd, not a chessboard (docs/patterns.md, "Feel"): every droid written with a token stands a
    # little off its grid point, in depth (a line arrives as a ragged volley) and, on the floor, sideways. The offsets
    # are a fixed cycle, so the chart is the same on every build; guards, riders and the staged arrivals (roll, lift,
    # drop) keep their exact spots.
    grid_foe, count, placed = c.foe, [0], []
    DZ = (1.5, -1.0, 2.0, -.5, 1.0, -1.5, .75, -2.0)
    DX = (.0, .6, -.5, .0, .8, -.6, .4, .0)
    reach = {'N': 4.0, 'M': 12.0, 'F': 24.0}

    def foe(beat, col=0, row=0, kind='n', dist='M', seq=None, **more):
        if kind in 'ntc':
            pops = row or (seq or 'def').startswith(('bs', 'brss', 'drop', 'aim')) or seq in ('stE', 'once')
            at = lambda dx, dz: (col * 3 + dx, row * 4, c.time(beat - (c.pop_lead if pops else 0)) * SPEED + reach[dist] + dz)
            # Raised droids over the middle columns keep their grid spot: the decks crossing the lane are built round
            # them (a walkway and a tower's gallery must line up, and a nearer deck must not hide a later droid). Those
            # on the balconies and terraces along the sides of the sea city and the lava works move along them, half as
            # far (the generator's crossings and walks are trimmed round the droids where they stand).
            if dist != 'N' and (not row or abs(col) >= 2 and row == 1 and beat >= c.bar(49)) and not more.get('dx') and not more.get('dz'):
                # (Near droids keep their spots: they stand on the open side of a pillar the player is leaning past.)
                k = count[0]
                count[0] += 1
                dx = abs(DX[k % len(DX)]) * (1 if col > 0 else -1) if not row and col else 0.0     # out from the lane only
                # The first of these offsets that keeps 2.4 m from the droids placed just before (no two on one spot):
                # the cycle's, its mirror in depth, a longer step either way, or none; else the roomiest.
                d = DZ[k % len(DZ)] * (.5 if row else 1.0)
                run = 0.0 if pops or not col else (5.0 if col > 0 else -5.0)

                def room(o):
                    # The nearest of the droids placed just before, from anywhere along this one's run in from the side
                    # (and along theirs).
                    x, y, z = at(*o)
                    gaps = [9.0]
                    for a0, a1, h, b in placed[-12:]:
                        if abs(h - y) < 1:
                            lo, hi = min(x, x + run), max(x, x + run)
                            near = max(0.0, max(lo, min(a0, a1)) - min(hi, max(a0, a1)))
                            gaps.append((near ** 2 + (z - b) ** 2) ** .5)
                    return min(gaps)
                options = [(dx, d), (dx, -d), (dx, 2.5 if d > 0 else -2.5), (dx, -2.5 if d > 0 else 2.5), (0.0, 0.0)]
                if not col and not pops:            # a runner down the lane: nearer, never into what stands beyond it
                    options = [(0.0, -abs(d)), (0.0, -2.5), (0.0, 0.0)]
                more['dx'], more['dz'] = next((o for o in options if room(o) > 2.4), max(options, key=room))
            x, y, z = at(more.get('dx', 0.0), more.get('dz', 0.0))
            sideways = 0.0 if pops or not col else (5.0 if col > 0 else -5.0)
            placed.append((x, x + sideways, y, z))
        grid_foe(beat, col, row, kind, dist, seq, **more)
    c.foe = foe
    # (r4alt: where a droid of round 4 is left out, its turn in the cycle of offsets is kept, so that every droid after
    # it stands where it stands in round 4.)
    c.skip_offsets = lambda n=1: count.__setitem__(0, count[0] + n)

    def roll(bar, beat, col, kind='c'):
        """A destroyer that rolls in along the catwalk and unfolds on its spot: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        grid_foe(shot, col, 0, kind, 'M', 'bs')
        c.rolls.append(spot(shot, col))

    def lift(bar, beat, col, kind='n'):
        """A droid lifted up through the gallery's floor: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        grid_foe(shot, col, 0, kind, 'M', 'bs')
        c.lifts.append(spot(shot, col))

    def drop(bar, beat, col, kind='n'):
        """A droid let down from the crane overhead: shot on `bar`, `beat`."""
        shot = c.bar(bar, beat)
        grid_foe(shot, col, 0, kind, 'M', 'drop')
        c.drops.append(spot(shot, col))

    return c, P, roll, lift, drop


def fates_chart_r3(duration):
    """The round-3 chart (played by the owner on 2026-12-01), kept behind `CHART` so the level can go back to it."""
    c, P, roll, lift, drop = _begin(duration)

    # The identity: a saber duel. Each duel is a block of guards taking turns by hand, a rhythmic cell the drums play
    # (round 3: on the beat, the off-beat snares, the build that doubles, the one-two), widening as it goes and ending
    # on a cadence (both hands, a centre guard, or the shot it hands to); the choir's passages are dodge blocks; between
    # the duels come short blocks of shooting, every beat of the loud bars filled. Where a duel runs on the drop, raised
    # droids answer each strike a beat later from the catwalks and walkways overhead (the hand-off). Margins that shape
    # every duel: the same hand at least three beats apart unless the hands alternate on the beat, opposite leans at
    # least two beats, no pillar on a guard's half for five beats.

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

    # ---- 2. The generator shaft, 17-20: the kick on every beat, no choir. STRIKE: the first duel, on the beat: a
    # phrase, not a pattern (the hands by turns, then the middle on its own, a raised answer, both hands wide).
    c.section('Generator shaft', c.bar(17))
    P(17, 's- . s+ . s- . s+ . . s0 . n-1^ s-- . s++ .')
    # 21-24: the choir enters. DODGE: a slalom two beats a side, a Near droid on the side each lean carries you to.
    c.section('Choir', c.bar(21))
    P(21, '. |L&nN+1:bs . |R&nN-1:bs . |L&nN+1:bs . |R&nN-1:bs . |L&nN+1:bs . |R&nN-1:bs . _ . n+1^')
    # 25-27: the kick out, the tune alone: footwork. Bar 28 holds nobody: the wheels are rolling in.
    P(25, '|L |L . . |R |R . . _ . . .')
    # ---- The first drop, 29-32. STRIKE, handed over: both hands on the drop, then each strike on the beat answered a
    # beat later by a droid on the catwalks overhead.
    c.section('First drop', c.bar(29))
    P(29, 's-&s+ . . n+1^ s- n+1^ s+ n-1^ s- n-1^ . n+1^ s- n+2^ s+ .')
    # 33-36. SHOOT: the destroyers roll in along the catwalk and unfold; Toughs and singles fill the beats between.
    c.section('Destroyers', c.bar(33))
    roll(33, 1, -1)
    P(33, '. . t+1:bs&t+2:bs n+2^ t-2:bs n-1^ . n+1^')
    roll(35, 1, 1)
    P(35, '. . t+2:bsE n+1:bs')
    roll(36, 1, 0)
    P(36, '. . n-2^ n+1^')
    # 37-40, the fill bars (drums on 1 and 3 only). The lean-strike weave: lean into each guard, shoot on the open side.
    c.section('Weave', c.bar(37))
    P(37, '|L&s++ . s- . n-2^ . |R&s-- . s+ . n+2^ . |L&s++ . s- .')
    # 41-44: the kick on every beat, the choir. DODGE: leans and ducks, a Near droid on each.
    c.section('Grind', c.bar(41))
    P(41, '. |R |R . nN-1:bs . _ . nN0:bs . |L |L . nN+1:bs . - . . .')
    # 45-47: the snare builds to the fill. STRIKE: the build, on the beat, doubling: every other beat, then every beat.
    c.section('Build', c.bar(45))
    P(45, 's- . s+ . s- . s+ . s-- s0 s++ s--')
    #   bar 48: the drums stop; the blast door at the end of the shaft parts

    # ---- 3. The sea city 49-56, a half-time groove. SHOOT: Toughs in pairs on the kick, a single on every beat
    # between them from the terraces, the lifts.
    c.section('Sea city', c.bar(49))
    P(49, 't-1&t-2:bs n-1^ n+2^ n+1^ t+1&t+2:bs . n-2^ .')
    lift(51, 1, 1, 't')
    P(51, '. n+2^ n-1&n-2:bs n-1^ t0 n-2^ n+2^&n-2^ .')
    P(53, 't-1&t+1 n+2^ n-1&n-2^ . . . n+1&n+2^ n+1^ t-1&n-2^ . . . n+1&n+2^ . . n+1^')
    lift(55, 3, 1, 'c')
    # 57-61: no drums, the tune. DODGE, slow: a pillar, a droid up on the open side, twice, then down.
    c.section('Drift', c.bar(57))
    P(57, '|L . . . n+2^ . . . |R . . . n-2^ . . . _ . . . . . . .')
    c.section('Hush', c.bar(62))                       # the great fish passes the glass
    P(62, '|R . . . . . . . |L . . . . . . .')
    c.section('The monster', c.bar(65))                # one hit, 8 dB up: the monster takes the fish
    lift(65, 1, 0)
    P(66, '. . . . t-2^ n-1:bs . . c0 . . . t+2^ . . .')
    lift(69, 1, 1, 't')
    P(71, 'n-1&n-2^ . . . n+1&n+2^ . . .')
    # 73-80: the kick builds. DODGE: leans and ducks, then the choir's slalom again, mirrored.
    c.section('Climb', c.bar(73))
    P(73, '|L |L . . _ . . . |R |R . . - . . .')
    P(77, '|R&nN-1 . |L&nN+1 . |R&nN-1 . |L&nN+1 . |R&nN-1 . |L&nN+1 . . . . .')
    P(81, 's++ s0 s-- s++')                                # the roll, on the beat; 82 the tune alone
    P(82, 'n-2^ . n+2^ .')                              # 83 and 84 hold nobody: the hatch opens

    # ---- 4. The lava works. The loudest drop: the one-two duel; a gantry goes down into the lava.
    c.section('Lava works', c.bar(85))
    P(85, 's-&s+ . . . . . s- . s+ . . . s- . s+ . . . s- . s+ . . . s-- . s++ . s0 . . .', step=.5)
    # 89-92. SHOOT: a wall on the right answered on the left (each away from that beat's lava fountain), a rider, a
    # destroyer out of the control centre's door, a Tough up on its balcony; 92 holds nobody but the bar.
    P(89, 'n+1:rbs&n0:rbs&t+1^ . n+2^^ . n-1:bs&n-2:bs&t-2^ . m-:rideBeat . cN-1 . t-2^ . . . _ .')
    # 93-96: the second hit, snares on every off-beat. STRIKE: the off-beat cell, held, widening, a centre cadence.
    c.section('Second hit', c.bar(93))
    P(93, 's-&s+ . . . . . n+1^ . . s- . . . s+ . . . s-- . . . . . s++ . . . . s0 . n-2^ .', step=.5)
    # 97-100. SHOOT: the crane lets Toughs down, pairs answer, then a stack and a line.
    drop(97, 1, 1, 't')
    P(97, '. . t-1&t-2 . n-2^&n+2^ . t+1:bs&n+2^ n-2^')
    drop(99, 1, -1, 't')
    P(99, '. . n-1&n+1&t+2^ . n+2^ . n-1:bs .')
    # 101-104: the choir over the kick. DODGE: the slalom with Near droids, a duck-shot in the middle.
    P(101, '|L&nN+1 . |R&nN-1 . |L&nN+1 . |R . _ . nN0 . |L&nN+1:bs . |R&nN-1 .')   # (104: the barge breaks away on the right)
    # 105-107: the snare build. STRIKE: the build again, now answered from the balconies on the left (nobody on the
    # right: the barge goes over), then doubling.
    P(105, 's+ . s- . s+ . s- . s++ s0 s-- s++')
    c.foe(c.bar(105, 2), -2, 1, 'n', 'M', dz=-1.5)        # two balconies apart along the workshop's face
    c.foe(c.bar(105, 4), -2, 1, 'n', 'M', dz=2.5)
    #   bar 108 holds nobody
    # ---- The last drop: the longest duel, on the beat, widening; the control tower goes down; its droids fold up.
    c.section('Last drop', c.bar(109))
    P(109, 's-&s+ . . n+1^ s-- s0 s++ s-- s0 s++ s-- s0 s++ . . .')
    P(113, 's-&s+ . t-1:rbs&n0:rbs . n-1^&n+1^ . t+1:rbs&n-1:bs . t-1:rbs . n+1 . . . m+:rideBeat .')
    P(116, 's-&s+ . . .')
    c.section('The helmet', c.bar(117))
    P(117, 'cN0 . . . . . . .')                        # the last destroyer, close; then the helmet comes down
    return _finish(c)


def fates_chart_r4(duration):
    """Round 4: the half-time clash (~/.gunkata round-4 brief; docs/patterns.md, "What the tens do").

    The song is a duel and its drops are half-time, one big snare a bar on beat 3. On that snare the body makes one
    two-verb move: a lean INTO a guard (`|L&s++`: the lean carries the blade to the strike), answered next bar by a
    squeeze between a centre and an outer pillar (`|C&|EL`), then mirrored; the gun answers on the next downbeat's
    kick ACROSS the body (two beats after the lean: above 126 BPM a pop-in shows two beats early, so it appears as the
    pillar passes, on the side the body left). Full in the weave, mirrored in the sea
    city, with a duck in the grind, on the second hit's four-on-the-floor and on the last drop. The duels of the
    shaft, the drops, the builds and the roll stay as they were (they trace the drums step for step). The body works
    on the drummer's hits and rests in the drumless choir and the hush. For a sword player with the deflector, the
    shooters of the clash stand in front, in the open, on the kick after the lean, where a blade meets their bolt.
    Margins (docs/charting.md): opposite leans two beats or more apart; after a guard only pillars on the far half or
    the centre for 1.9 s (never a duck); no pop-in on the side of a pillar a beat before it.
    """
    c, P, roll, lift, drop = _begin(duration)

    def near(bar, beat, side, kind='n'):
        """A droid close on the pillar's side ON the lean's beat (`side` = the pillar's): the body goes one way, the
        gun the other. It pops in a metre and a half beyond its Near spot, so the pillar it appears behind has passed."""
        c.foe(c.bar(bar, beat), side, 0, kind, 'N', 'bs', dz=1.5)

    # ---- 1. The laser gates, bars 1-8: the choir, no drums. Kept exactly as round 3: the corridor's gates stand where
    # its obstacles are, and the build whose first two gates stand open from the start (no Shuts or Opens in the first
    # second and a half) is the one the owner saw load correctly every time. Do not thin this opening.
    c.section('Laser gates', 0)
    P(2, '|L |L . . |R |R . . _ . . . . . . .')
    P(6, '|R |R . . |L |L . . - . . .')
    # Bars 9-16, the half-time kick. SHOOT: pairs and Toughs on the kicks, Near droids close in front. No obstacle is
    # added here: the corridor's gates stand where its obstacles are, and its round-3 gates must stay as they were.
    # The corridor's walls stand 5.2 m out: columns -1 to 1, on the floor, popping in.
    c.section('First droids', c.bar(9))
    P(9, 't-1:bs&n+1:bs . . . t+1:bs&n-1:bs . . .')
    near(9, 3, -1)
    near(10, 3, 1)
    P(11, 'n-1:bs&n+1:bs . . . t0 . n-1:bs&n+1:bs .')
    P(13, 't-1:bs&t+1:bs . . . n-1:bs&n+1:bs . . . n+1:bs . . . t-1:bs&n+1:bs . . .')
    near(14, 3, 1)                                      # close shooters in front: a blade meets their bolts
    P(15, '. . n-1:bs . . . n+1:bs .')

    # ---- 2. The generator shaft, 17-20: the kick on every beat. STRIKE: the first duel, on the beat (as round 3).
    c.section('Generator shaft', c.bar(17))
    P(17, 's- . s+ . s- . s+ . . s0 . n-1^ s-- . s++ .')
    # 21-25: the choir over sparse kicks. A lean on each kick, the shot across on the next; the squeeze on 24's kick.
    c.section('Choir', c.bar(21))
    P(21, '. . . |L&n+2^ . n-1:bs |R . nN+1:bs . . . |C&|EL&n+2^ . n-1:bs n-2^')
    P(25, '|R')
    near(25, 1, 1)                                       # the last kick; 26-27 the tune falls away: empty
    P(28, '. . - .')                                    # the pickup (nobody: the wheels are rolling in)
    # ---- The first drop, 29-32. STRIKE, handed over (as round 3): a strike on each kick and snare, a shot on the hats.
    c.section('First drop', c.bar(29))
    P(29, 's-&s+ . . n+1^ s- n+1^ s+ n-1^ s- n-1^ . n+1^ s- n+2^ s+ .')
    # 33-36. SHOOT: the destroyers roll in along the catwalk and unfold; the body on the busy bars' snares.
    c.section('Destroyers', c.bar(33))
    roll(33, 1, -1)
    P(33, '. n-2^ |L&t+1:bs&t+2:bs n+2^ t-2:bs |R&n-1^ n-2^ n+1^')     # 34 b2: the snare (B.hhS...)
    roll(35, 1, 1)
    P(35, '. n+1^ |L&t+2:bsE n+1:bs')                             # 35 b3: the snare
    roll(36, 1, 0)
    P(36, '. . |L&s++ .')                                 # the clash's first cut, on the snare
    # 37-40, the weave becomes the clash: on each bar's snare a lean into a guard, then the squeeze, then mirrored;
    # the shot on each kick across the body, on the catwalks overhead.
    c.section('Weave', c.bar(37))
    P(37, 'n-2^ . |L&s++ . n-2^ . |C&|EL . n-2^ . |R&s-- . n+2^ . |C&|ER .')
    # 41-44: the choir over a broken kick. The clash grown with a duck, the shots across.
    c.section('Grind', c.bar(41))
    P(41, 'n+2^ . |L&- . n-2^ . |R . n+1:bs . |L . . |R n-2^ .')   # 43 b3: a lean on the kick
    near(42, 3, 1)
    # 45-47: the snare builds to the fill. STRIKE, doubling (as round 3).
    c.section('Build', c.bar(45))
    P(45, '|R&s- . s+ . s- . s+ . s-- s0 s++ s--')
    #   bar 48: the drums stop; the blast door at the end of the shaft parts

    # ---- 3. The sea city 49-56, half-time, B on 1 and 3: the clash mirrored, then carrying the lifts.
    c.section('Sea city', c.bar(49))
    P(49, 't-1&t-2:bs . |R&s-- . n+1 t-1 n-2^ .')
    lift(51, 1, 1, 't')                                 # up out of the floor on the right, across the body
    P(51, '. . |L&s++ . n+1^ n-2^ |C&|EL .')              # 52 b2: the answer across the body, up on a terrace (on
                                                         # b1 it would appear behind the lean's pillar as it passes)
    P(53, 't+1&t+2 . |L . n-1 . |R&t-1&n-2^ . n+1^ .')    # 53-55, one cell three times: a shot on the kick, a
                                                         # lean carrying a Near droid on the snare (the crowd's
                                                         # droids in the same order, so their places hold); grown on 56
    near(53, 3, -1)
    near(54, 3, 1)
    lift(55, 3, 1, 'c')                                 # the heavy rises on the side the body goes to
    P(55, '. . |L . |R . |L .')
    near(56, 3, -1)
    # 57-61: no drums, the tune. DODGE, slow, the shots across.
    c.section('Drift', c.bar(57))
    P(57, '|L . n+1 . n-1 . t-1 . |R . n-2^ . n+2^ . n+1^ . _ . . .')
    c.section('Hush', c.bar(62))                       # the great fish passes the glass: still
    P(64, '. . |R .')
    c.section('The monster', c.bar(65))                # one hit, 8 dB up: the monster takes the fish
    lift(65, 1, 0)
    P(66, '. . n+1 .')
    P(67, 't-2^ . n-1:bs .')
    P(68, 'c0:bs . . .')
    lift(69, 1, 1, 't')
    P(70, '. . n-2 .')
    P(71, '|R&n-1&n-2^ . . . n+1&n-1 . . .')
    # 73-80: the choir climbs. 73-76 drumless: four dodges. 77-80, the choir of 21-24 returns: its figure returns
    # mirrored, grown by a second squeeze.
    c.section('Climb', c.bar(73))
    P(73, '|L . . . _ . . . |R . . . - . . .')
    P(77, '. . . |R&n-2^ . n+1 |L . nN-1 . |C&|EL&n+2^ . |C&|ER . |L&n+1 . .')
    P(81, 's++ s0 s-- s++')                                # the roll, on the beat; 82 the tune alone
    P(82, 'n-2^ . n+2^ .')                              # 83 and 84 hold nobody: the hatch opens

    # ---- 4. The lava works. The loudest drop: the one-two duel; a gantry goes down into the lava.
    c.section('Lava works', c.bar(85))
    # 85-88, four identical bars of four-on-the-floor: the drop lands on both hands, then the one-two on 1 and 3, three
    # times (86-88), widening on the last. (A centre guard between them, on every beat, stands in its neighbours' view.)
    P(85, 's-&s+ . . s+ s- . s+ . s- . s+ . s-- . s++ .')
    # 89-92: a wall on the right answered on the left, the squeeze, a Near heavy, the rider; 92 holds only the bar.
    P(89, 'n+1:rbs&n-1:rbs&t+1^ . n+2^^ . n-2:bs&t-2^ . |C&|ER |R |R&cN-1 . t-2^ . . . _ .')
    # 93-96: the second hit, snares on every off-beat. STRIKE: the off-beat cell (as round 3).
    c.section('Second hit', c.bar(93))
    P(93, 's-&s+ . . . . . n+1^ . . s- . . . s+ . . . s-- . . . . . s++ . . . . s0 . n-2^ .', step=.5)
    # 97-100: the crane lets Toughs down; then the clash on the four-on-the-floor.
    drop(97, 1, 1, 't')
    P(97, '. n+1 t-1&t-2 .')
    P(98, 'n+2^ . |R&s-- .')
    drop(99, 1, -1, 't')                                # the crane lets a Tough down on the left
    P(99, '. n-2^ |C&|ER .')
    c.foe(c.bar(99, 2), 2, 1, 'n', 'M', dz=1.0)         # and the answer across the body on b2, up on a balcony (its
                                                        # own spot: the crowd's cycle of offsets stays as it was)
    P(100, 'n+1 . |L&s++ .')
    # 101-104: the kick on every beat. The outer pillar carrying a Near Tough dead ahead, then the level's chain: a
    # lean, a duck, a lean, a beat apart; a Near one up out of it on the left (the barge breaks away on the right).
    P(101, 'n+1 n+1^ |EL&tN0:bs . n+2:bs . |L . |R - |L . nN-1 n-1:bs |R .')   # 103 b2: a shallow duck between
                                                                                  # the opposite leans
    near(102, 3, -1)
    # 105-107: the snare build. STRIKE (as round 3), answered from the balconies on the left.
    P(105, 's+ . s- . s+ . s- . s++ s0 s-- s++')
    c.foe(c.bar(105, 2), -2, 1, 'n', 'M', dz=-1.5)        # two balconies apart along the workshop's face
    c.foe(c.bar(105, 4), -2, 1, 'n', 'M', dz=2.5)
    #   bar 108 holds nobody
    # ---- The last drop: the longest duel, on the beat, widening; then the last clash on the kicks of 3.
    c.section('Last drop', c.bar(109))
    P(109, 's-&s+ . . n+1^ s-- s0 s++ s-- s0 s++ s-- s0 s++ s-- s0 s++')   # 110-112: one cell three times,
                                                                           # sweeping (each hand every three beats)
    P(113, '. . t-1:rbs . n-1^&n+1^ . |L&s++ . t+1 . |EL . s-&s+ . m+:rideBeat .')   # air after the sweep
    # (115 b3 is an outer pillar alone, not the squeeze: a squeeze there hides the guards of 116 b1 as they run in.)
    c.section('The helmet', c.bar(117))
    P(117, 'cN0 . . . . . . .')                        # the last destroyer, close; then the helmet comes down
    return _finish(c)


# r4alt's motif: the deflect volley. Four droids fire in turn, one a beat: a Tough running in on the right, then three
# up on the structures, left, right further out, left further out: a sword swings across to meet each bolt, a gun
# swings with it. (kind, column, row, metres further down the lane)
VOLLEY = (('t', 1, 0, .75), ('n', -1, 1, -.75), ('n', 2, 1, .75), ('n', -2, 1, -1.25))


def fates_chart_r4alt(duration):
    """An alternative to round 4 (GUNKATA_FATES_CHART=r4alt): the same level, every clash, duel and dodge of r4 kept,
    with a motif of its own added, the deflect volley.

    Measured against the other levels (tools/chart_patterns.py --compare), r4 was 92 % alike in its figures to the
    hotel (genesis): both carried a target on most leans and handed strikes to shots. The alternative changes only
    shooting: (1) the deflect volley, four droids firing in turn, one a beat on the drums, a Tough running in on the
    right, then three up on the structures, left, right further out, left further out: an exactly repeated cell,
    `t+1 n-1^ n+2^ n-2^`, on the terraces of the sea city (50, 57-58, 82) and the walkways, balconies and a stair
    tower of the lava works (89, 97, where the crane's Tough opens it); (2) where r4 had a lean carry a droid on the
    side the body goes to (a beat or less from it), the droid is left out, moved two beats before the lean, or moved
    across the body two beats after it, as the clash answers. Every strike, lean and duck of r4 stands where it was,
    and so do bars 1-16 (the laser corridor). Measured on 1 December 2026: 81 % alike to the hotel (r4: 92 %), and
    less alike than r4 to each of the other levels; not played in a headset.
    """
    c, P, roll, lift, drop = _begin(duration)

    def near(bar, beat, side, kind='n'):
        c.foe(c.bar(bar, beat), side, 0, kind, 'N', 'bs', dz=1.5)

    def volley(bar, beat=1):
        """The deflect volley: t+1 n-1^ n+2^ n-2^, a beat apart from `bar`, `beat` (the Tough runs in)."""
        for k, (kind, col, row, dz) in enumerate(VOLLEY):
            c.foe(c.bar(bar, beat + k), col, row, kind, 'M', 'bs' if row else None, dz=dz)

    # ---- 1. The laser gates, bars 1-8, and the first droids 9-16: as r4, token for token.
    c.section('Laser gates', 0)
    P(2, '|L |L . . |R |R . . _ . . . . . . .')
    P(6, '|R |R . . |L |L . . - . . .')
    c.section('First droids', c.bar(9))
    P(9, 't-1:bs&n+1:bs . . . t+1:bs&n-1:bs . . .')
    near(9, 3, -1)
    near(10, 3, 1)
    P(11, 'n-1:bs&n+1:bs . . . t0 . n-1:bs&n+1:bs .')
    P(13, 't-1:bs&t+1:bs . . . n-1:bs&n+1:bs . . . n+1:bs . . . t-1:bs&n+1:bs . . .')
    near(14, 3, 1)
    P(15, '. . n-1:bs . . . n+1:bs .')                  # 14-16: r4's cell, three times (the polish locked it)

    # ---- 2. The generator shaft, 17-20: as r4.
    c.section('Generator shaft', c.bar(17))
    P(17, 's- . s+ . s- . s+ . . s0 . n-1^ s-- . s++ .')
    # 21-25: the choir. As r4, but the leans of 21 b4 and 24 b1 carry nobody (r4 put a droid on the side the body
    # goes to there): 21's droid comes two beats before its lean, on the choir's note; 24 b4's stands with 24 b3's,
    # two beats before the lean of 25 b1.
    c.section('Choir', c.bar(21))
    P(21, '. . . |L . n-1:bs |R . nN+1:bs . . . |C&|EL . n-1:bs&n-2^ .')
    c.foe(c.bar(21, 2), 1, 0, 'n', 'M', 'bs', dz=1.0)
    P(25, '|R')
    near(25, 1, 1)
    P(28, '. . - .')
    # ---- The first drop, 29-32 (as r4).
    c.section('First drop', c.bar(29))
    P(29, 's-&s+ . . n+1^ s- n+1^ s+ n-1^ s- n-1^ . n+1^ s- n+2^ s+ .')
    # 33-36 (as r4).
    c.section('Destroyers', c.bar(33))
    roll(33, 1, -1)
    P(33, '. n-2^ |L&t+1:bs&t+2:bs n+2^ t-2:bs |R&n-1^ n-2^ n+1^')
    roll(35, 1, 1)
    P(35, '. n+1^ |L&t+2:bsE n+1:bs')
    roll(36, 1, 0)
    P(36, '. . |L&s++ .')
    # 37-40: the clash (as r4).
    c.section('Weave', c.bar(37))
    P(37, 'n-2^ . |L&s++ . n-2^ . |C&|EL . n-2^ . |R&s-- . n+2^ . |C&|ER .')
    # 41-44 (as r4, but 44 b3's droid, on the side the body goes to a beat after the lean, is 44 b4's across the
    # body, on the snare, up where the pillar has passed).
    c.section('Grind', c.bar(41))
    P(41, 'n+2^ . |L&- . n-2^ . |R . n+1:bs . |L . . |R . n+2^')
    near(42, 3, 1)
    c.section('Build', c.bar(45))
    P(45, '|R&s- . s+ . s- . s+ . s-- s0 s++ s--')

    # ---- 3. The sea city 49-56: the clash mirrored (as r4); 50, after the first cut, the volley on the terraces,
    # into the Tough the lift brings up on 51 b1.
    c.section('Sea city', c.bar(49))
    P(49, 't-1&t-2:bs . |R&s-- .')
    c.skip_offsets(3)                                    # r4's n+1, t-1 and n-2^ of bar 50
    volley(50)
    lift(51, 1, 1, 't')
    P(51, '. . |L&s++ . n+1^ n-2^ |C&|EL .')
    # 53-55 (as r4, but 54 b3's lean carries only its Near droid across the body, not r4's Tough and droid on the
    # side the body goes to).
    P(53, 't+1&t+2 . |L . n-1 . |R . n+1^ .')
    c.skip_offsets(2)
    near(53, 3, -1)
    near(54, 3, 1)
    lift(55, 3, 1, 'c')
    P(55, '. . |L . |R . |L .')
    near(56, 3, -1)
    # 57-61: the drift. As r4, but 57 b3 to 58 b2 is the volley on the terraces (r4: n+1 and n-1 two beats apart),
    # and 58 b3's Tough gets a droid up on the terrace above it, so that the volley stands on its own.
    c.section('Drift', c.bar(57))
    c.skip_offsets(2)                                    # r4's n+1 on 57 b3 and n-1 on 58 b1
    P(57, '|L . . . . . t-1 . |R . n-2^ . n+2^ . n+1^ . _ . . .')
    volley(57, 3)
    c.foe(c.bar(58, 3), -1, 1, 'n', 'M', 'bs', dz=1.0)
    c.section('Hush', c.bar(62))
    P(64, '. . |R .')
    c.section('The monster', c.bar(65))
    lift(65, 1, 0)
    P(66, '. . n+1 .')
    P(67, 't-2^ . n-1:bs .')
    P(68, 'c0:bs . . .')
    lift(69, 1, 1, 't')
    P(70, '. . n-2 .')
    P(71, '|R . n+1&n-2^ . n+1&n-1 . . .')        # (r4: 71 b1's pair on the side the body goes to; here on b3)
    # 73-80: the climb (as r4); the choir's return carries nobody on its leans (as 21-25 here).
    c.section('Climb', c.bar(73))
    P(73, '|L . . . _ . . . |R . . . - . . .')
    c.skip_offsets(1)                                    # r4's n-2^ on 77 b4
    P(77, '. . . |R . n+1 |L . nN-1 . |C&|EL . |C&|ER . |L . .')
    c.foe(c.bar(77, 2), -1, 0, 'n', 'M', dz=-.5)        # as 21 b2, mirrored
    c.skip_offsets(2)                                    # r4's n+2^ on 79 b3 and n+1 on 80 b3
    P(81, 's++ s0 s-- s++')
    # 82, the tune alone after the roll: the volley on the terraces (r4: n-2^ and n+2^ on 1 and 3).
    c.skip_offsets(2)
    volley(82)

    # ---- 4. The lava works (as r4).
    c.section('Lava works', c.bar(85))
    P(85, 's-&s+ . . s+ s- . s+ . s- . s+ . s-- . s++ .')
    # 89 (r4: a wall of three on the downbeat and a droid up on a collector tower): the volley on the walkways and
    # balconies, two beats after the duel's last cut; 90-92 as r4, but the Near heavy r4 put on the lean of 91 b1, on
    # the side the body goes to, comes two beats after it, alone (r4: a Tough up there).
    c.skip_offsets(2)                                    # r4's runners on 89 b1
    volley(89)
    P(90, 'n-2:bs&t-1:bs . |C&|ER |R |R . cN-1 . . . _ .')   # (r4: t-2^ on 90 b1, behind the volley's walkway)
    c.skip_offsets(1)                                    # r4's t-2^ on 91 b3
    c.section('Second hit', c.bar(93))
    P(93, 's-&s+ . . . . . n+1^ . . s- . . . s+ . . . s-- . . . . . s++ . . . . s0 . n-2^ .', step=.5)
    # 97: the crane's Tough on 1 opens the volley (in place of the runner), the rest up on the walkways and
    # balconies, into 98 b1 (r4: n+1 and a pair of Toughs on 2 and 3).
    drop(97, 1, 1, 't')
    c.skip_offsets(3)
    for k, (kind, col, row, dz) in enumerate(VOLLEY[1:]):
        c.foe(c.bar(97, 2 + k), col, row, kind, 'M', 'bs', dz=dz)
    P(98, 'n+2:bs . |R&s-- .')                          # (r4: n+2^, behind the volley's droid of 97 b3)
    drop(99, 1, -1, 't')
    P(99, '. . |C&|ER .')                                # (r4 had a droid on 99 b2 on the side the body goes to)
    c.skip_offsets(1)
    c.foe(c.bar(99, 2), 2, 1, 'n', 'M', dz=1.0)
    P(100, 'n+1 . |L&s++ .')
    # 101-104 (as r4, but 101 b2's and 104 b2's droids, a beat before a lean on its side, move to the beat before
    # with their neighbours).
    P(101, 'n+1&n+1^ . |EL&tN0:bs . n+2:bs . |L . |R - |L . nN-1&n-1:bs . |R .')
    near(102, 3, -1)
    P(105, 's+ . s- . s+ . s- . s++ s0 s-- s++')
    c.foe(c.bar(105, 2), -2, 1, 'n', 'M', dz=-1.5)
    c.foe(c.bar(105, 4), -2, 1, 'n', 'M', dz=2.5)
    c.section('Last drop', c.bar(109))
    P(109, 's-&s+ . . n+1^ s-- s0 s++ s-- s0 s++ s-- s0 s++ s-- s0 s++')
    P(113, '. . t-1:rbs . n-1^&n+1^ . |L&s++ . t+1 . |EL . s-&s+ . m+:rideBeat .')
    c.section('The helmet', c.bar(117))
    P(117, 'cN0 . . . . . . .')
    c.stair_footings = True          # fates_facility: 89 b3's droid, where no block stands on the right, on a stair tower
    return _finish(c)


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
