"""The three song scenes, charted in beats on the game's own grid and sequences.

Each chart is written as repeating eight-beat phrases that follow the
recording's sections, the way the built-in Hard charts are: sweeps that carry
the aim across the body, a body move on the phrase boundary, shield guards
that arrive in whipping range on a downbeat, and room to watch each set piece.
"""
from dataclasses import replace

from .chartkit import Chart, stock_sequences  # noqa: F401

SONGS = {
    'derezzed': ('Derezzed - Grid Pursuit', 'Daft Punk'),
    'genesis': ('Genesis - Hotel After Hours', 'Justice'),
    'emperor': ('For The Emperor - Scrap Basilica', 'Nerdburglars'),
}
# Each level's own version. It is not part of the title: it goes into the share manifest
# (`tools/share_level.py pack --level-version`), so a level keeps its name and its slug when it is revised.
VERSIONS = {'derezzed': '1.0.0', 'genesis': '1.0.0', 'emperor': '1.0.0'}
# Fantasy is the knights, shield maidens and demons, and is known to load in a custom scene on Quest.
ENEMY_SETS = {'derezzed': 'Robots', 'genesis': 'Normal', 'emperor': 'Fantasy'}
# Rocks is the one obstacle set whose pillars and bars can rise at the last moment, which a prop
# the player must dodge needs. Its ordinary obstacles are hidden in shells in the scene's style.
OBSTACLE_SETS = {'derezzed': 'Rocks', 'genesis': 'Rocks'}
SHELL_STYLES = {'derezzed': 'grid', 'genesis': 'hotel'}
# Enemy sets the mod kit adds to the game. A mod-kit build uses them; the stock build keeps the game's own.
MODKIT_ENEMY_SETS = {'emperor': 'Marines', 'derezzed': 'Programs'}
# Asset packs a mod-kit build needs beyond what its enemy set implies (docs/packs.md): a level's own enemies.
# The kit's own packs (Marines, Programs) are found from the enemy set and need no entry.
LEVEL_PACKS = {}
PERCH_STYLES = {'derezzed': 'grid', 'genesis': 'hotel', 'emperor': 'basilica'}
# Mod-kit builds of the Basilica: invisible obstacles in painted shells, painted perches. The stock
# build keeps the Castle set's own stone and has no shells.
MODKIT_SHELL_STYLES = {'emperor': 'basilica'}
MODKIT_PERCH_STYLES = {'emperor': 'reliquary'}
# The beat index of a bar line in each chart, for Chart.thinned: which cues are downbeats.
DOWNBEATS = {'derezzed': 2, 'genesis': 3, 'emperor': 0}
ENDS = {}                            # key -> seconds where a level ends before its recording does (Level.ends)
# key -> ((check, name pattern, reason), ...): findings of tools/check_world.py a level makes on purpose
# (Level.checks_allow; docs/worlds.md, "Checking the world"). Empty for the example levels.
WORLD_ALLOW = {}

# The shared vocabulary, each phrase eight beats unless noted. They are shapes the
# built-in charts return to: one thing moves at a time, heavy enemies get air,
# and an idea lasts two to seven bars (docs/charting.md).
VERSE = 'n-2 . t+2:rfs . n-1 . t+1 .'                  # two-beat left/right, the Tough always the answer
RIFF = 'n-1 n+1 n-2 n+2 n-2^ n+2^ . _'               # six shots widening and rising, air, a duck as the full stop
SWEEP_TO_STRIKES = 'n-1 n-2 n-2^ . . s- s+ s-'       # sweep out and up, two beats to recentre, three strikes
KATA = 'n-1 n-2 n-2^ . s- s+ n+1 n+2'                # sweep out and up, two strikes, and the shots step out on the side of the last one
DOUBLE = 's--&s++'                                   # a guard for each hand at once
STRIKE_WALK = 's- . s+ . s- . s+ .'                  # a guard every two beats, alternate hands
BACKBEAT = '. s- . s+ . s- . s+'                     # the same on beats two and four, where the snare is
HALF_TIME = 't-1 . s0 . t+1 . s0 .'                  # a Tough on each downbeat, a strike on each half-time snare
STRIKE_ROLL = 's0 . s0 . s- s+ s- s+'                # every two beats, then every beat: a build
STRIKE_TRIPLES = 's- s+ s- . s+ s- s+ .'             # triples that start on alternate hands; keep them 0.3 s or more apart
STRIKE_SLALOM = '|R&s-- . |L&s++ . |R&s-- . |L&s++ .'   # lean round each pillar into a guard wide on the open side
SLALOM = '|L . |R . |L . - .'                        # footwork only
NEAR_LEANS = 'nN+1&|L . nN-1&|R . nN+1&|L . nN-1&|R .'   # a near enemy on the open side of each pillar: the lean brings the gun onto it
INWARD = 'n-2 n-1 n0 . n+2 n+1 n0 . n-2^ n-1^ n0^ . n+3^ n+2^ n+1^ .'   # four-note sweeps to centre, then the same one row up (step 0.5)
TRIPLES = 'n+1 n+1 . . n0 t-1 . . n0 t0 . . n-1 t+1 . .'         # three on a spot, the Tough third (step 0.5)
RAINBOW = 'n-2 n-2^ n-1^^ n0^^ n+1^^ n+2^ n+2 .'     # one arc over the lane
HIGH_FAR = 'nF-2^ . nF+2^ . nF-1^^ . nF+1^^ .'       # far perches, two beats apart
HEAVY_BREATH = '. . . . cN0 . . .'                   # air, then a heavy on its own

# --------------------------------------------------------------------------
# Derezzed: 120 BPM, first pulse at 0.170 s
# --------------------------------------------------------------------------
# The riff starts on beat 2, and every entry after it (the filter cut at 22, the
# drop at 66, each return of the kick at 82, 102, 118 and 138) falls on beat
# 2 + 4n. Phrases start there. The finale restarts the count on beat 184.
def derezzed_chart(duration):
    c = Chart(120, 0.170, duration)
    c.pods = []       # (seconds the enemy appears, x, y, z, hover, slant): a pod of light brings each (grid_arrivals)

    def pod(beat, col, row=0, dist='M', hover=0.0, slant=(-.4, .5), runner=False):
        """The enemy written at `beat` in this column comes down in a pod: one that lands and opens
        round a pop-in, or (with `hover`) stops overhead and lets a `:drop` enemy fall out of it.
        A `runner` steps out of a pod that lands where its run starts: five metres out to its own
        side, a second and a quarter before the beat."""
        reach = {'N': 4.0, 'M': 12.0, 'F': 24.0}[dist]
        if runner:
            side = -1 if col < 0 else 1
            c.pods.append((c.time(beat) - 1.25, col * 3.0 + side * 5.0, 0.0, c.time(beat) * 3 + reach, hover, slant))
            return
        pop = c.time(beat - c.pop_lead)
        c.pods.append((pop, col * 3.0, row * 4.0, pop * 3 + reach, hover, slant))

    def crew(beat, ship):
        """One of a landed ship's crew on each wing, for each hand. They appear when it is down, and
        it does not lift again until the player is under it."""
        from .grid_chase import FLYOVERS, LIMBO_CENTER_AHEAD

        wing_z = FLYOVERS[ship][1] * 3 + LIMBO_CENTER_AHEAD - .3
        for side in (-1, 1):
            c.foe(beat, side, 0, 'n', 'M', 'bs', dx=side * .6, dy=2.32,
                  dz=wing_z - (c.time(beat - c.pop_lead) * 3 + 12), perch=False)

    # Beats 2-21. The riff alone. No one to shoot yet: a slalom on the riff's own
    # two-beat pulse, so the body is already moving when the level starts.
    c.section('Launch slalom', 0)
    c.phrase(4, '|L . |R . |L . |R . - . |L . |R . ~ .')      # the last duck is a ribbon of light a skimmer lays across the lane

    # Beats 22-37. The filter closes and the drums are gone. The slalom goes on,
    # now with a squat closing each phrase.
    c.section('Filter slalom', 22)
    c.phrase(22, '|R . |L . |R . _ .')
    c.phrase(30, '|L . |R . |L . - .')

    # Beats 38-53. One robot between leans, always on the side the lean carried
    # you to, then on platforms overhead.
    c.section('First shots', 38)
    # Each robot is on the open side of the pillar still ahead. The third comes after the duck:
    # a robot a beat before a bar stands behind its beam, and one at column 1 behind its post.
    c.phrase(38, '|L n-2 |R n+2 |L . _ n-1')
    pod(39, -2, runner=True)                       # the first two enemies of the level step out of pods of light,
    pod(41, 2, runner=True, slant=(.4, .5))        # one each side, eleven metres out
    c.phrase(46, '|R n+1^ |L n-1^ |R . - n+1^')

    # Beats 54-65. The build: a lean every two beats, then one on every beat for
    # the last four, and nothing on the beat before the drop.
    c.section('Build', 54)
    c.phrase(54, '|L . |R . |L . |R . _ . - .')      # leans stay two beats apart: a lean takes that long to undo

    # Beats 66-81. The drop lands on a guard for each hand. Light cycles pass with
    # a rider beside each, then shots widening and rising; the mirror ends in a
    # duck where the kick cuts out.
    c.section('Arena riff', 66)
    c.phrase(66, 's-&s+ . m-:rideBeat m+:rideBeat n-1^ n+1^ . _')
    # Up out of the duck into a strike and a shot up on its side, both ways, one higher, and under again.
    # Everyone is on a pad: the next duck bar's posts would hide column 1 on the floor.
    c.phrase(74, 's- n-2^ s+ n+2^ n-1^^ . _ .')

    # Beats 82-97. The kick comes back on a guard for each hand, then a look up and right.
    # Sweep out and up, two strikes, and the shots step out on the side of the
    # last strike. Nothing while the kick is out at 98.
    c.section('Kata', 82)
    # A lean opens each pair of strikes: round the pillar into the first guard, and the sweep before it
    # is on that pillar's open side.
    c.phrase(82, DOUBLE + ' . n+1^&n+1^^ n-1 n-2 n-2^ |R s-- s+ n+1 n+2 n+2^ |L s+ s- .')

    # Beats 102-109. The stutter: a strike, then a pair on one spot at half-beat pace and a
    # Tough to finish, on each side. The first ship comes in to land far down the lane.
    c.section('Stutter', 102)
    c.phrase(102, 's+ . n+1 n+1 t+1 . s- . n-1 n-1 t-1 .', step=.5)

    # Beats 110-125. The viaduct. Lean round a pillar into a guard, twice; shots up
    # at the platforms either side of the landed ship; under the ship while the
    # kick is out; and up into a guard for each hand as the kick returns for the
    # loudest bars of the track. The same again for the second ship.
    c.section('Viaduct', 110)
    c.phrase(110, '|R |L s- . . . ~ . ' + DOUBLE + ' . n0^&n0^^ . . . ~ .')
    crew(113, 0)       # on the wings of the first ship, a second and a half after it sets down
    crew(121, 1)       # and of the second

    # Beats 126-137. Peak, straight out from under the second ship: a strike and two shots that step
    # out and up on its side at half-beat pace, both ways; a Tough on the last kick, then a heavy
    # on the one kick left in the gap.
    c.section('Pursuit peak', 126)
    c.phrase(126, 's- n-1 n-2^ . s+ n+1 n+2^ . t0', step=.5)
    c.phrase(134, 'cN0:drop')
    pod(134, 0, dist='N', hover=4.4, slant=(0, 2.0))     # out of a pod that comes in down the road and stops overhead

    # Beats 138-160. The kick returns on both hands, with cycles and riders after;
    # then the escape lane, a lean round each pillar into a guard wide on its open side with two
    # shots stepping out and up from it, three strikes, and a wall on the platforms for the last kick.
    c.section('Escape lane', 138)
    c.phrase(138, 's-&s+ . m-:rideBeat m+:rideBeat n-1 n+1 t-1 .')
    c.phrase(146, '|R&s-- n-1 n-2^ . |L&s++ n+1 n+2^ . . . s- . s+ s- n-1^&n0^&n+1^')

    # Beats 161-183. No drums: the breather. Far platforms and a heavy either
    # side, two beats apart, then footwork alone into the finale, as at the start.
    c.section('Relay break', 161)
    c.phrase(162, 'nF-2^ c-1:drop nF+2^ . nF-1^ c+1:drop nF+1^ .', step=2)      # the last one on the open side of the first pillar
    pod(164, -1, hover=4.4, slant=(-.5, .4))       # each heavy falls out of a pod the gunship and the barge leave behind
    pod(172, 1, hover=4.4, slant=(.5, .4))
    c.phrase(168, '|L')       # one lean between the heavies: the second drops on the side it opens
    c.phrase(177, '|L . |R . |L |R .')

    # Beats 184-206. The carrier arrives on the biggest hit of the track: both
    # hands, then cycles and riders either side. Each falling fin throws a guard
    # at you with one shot between; a heavy, the lane clear while the carrier
    # breaks apart, and both hands again on the final hit.
    c.section('Carrier', 184)
    c.phrase(184, 's-&s+ . m+:rideBeat m-:rideBeat n-2^ n+2^ . |R s+ n+1 |L s- cN0:drop . . . '
                  '|L n+1^ n-1^ t0^^ _ . s-&s+')      # rising over the last duck bar, which would hide them on the floor
    # The carrier is the opponent, and each thing it does has its answer in the chart (grid_arrivals):
    #   184 it arrives: both hands.          185 its guns range in either side of the lane.
    #   186-187 its cycles and riders.       188-189 two escort pods land on the pads: a shot each.
    #   190 it fires again.                  191-195 a shot-off fin, a guard, a shot; the other fin, a guard.
    #   196 it drops a heavy on the lane.    197 a last salvo.   198 the hull cracks and a deck plate comes down.
    #   200 lean round the plate.            201-203 three written in overhead.   204 under the bar.
    #   206 both hands, and the core goes.
    pod(188, -2, 1, slant=(-.9, 1.2))
    pod(189, 2, 1, slant=(-1.1, 1.2))
    pod(196, 0, dist='N', hover=4.4, slant=(-.5, 2.0))

    # Enemy craft and set pieces (seconds), in rests and on the returns of the kick. gunkata/grid_craft.py builds them.
    at = c.time
    c.stunts = {
        'drones': ((at(8), 1), (at(170), -1)),           # over the opening slalom; through the break
        'ribbon': at(18),                                # the slalom's full stop
        'sentinels': ((at(30), 1), (at(150), -1)),       # standing watch over the filter slalom and the escape lane
        'barges': ((at(56), -1), (at(174), 1)),          # alongside through the build and the break
        'derez': at(66),                                 # the wall across the road goes as the drop lands
        'gunships': ((at(98), 1), (at(164), -1)),        # the bar the kick is out; the start of the break
    }
    # Arrivals and the carrier's fire (gunkata/grid_arrivals.py).
    c.arrivals = {
        'pods': c.pods,
        'lift': at(159),                                 # the deck under the wall that closes the escape lane
        # The carrier's guns, on the rests: (impact, side, metres ahead of the player).
        'bolts': ((at(185), -1, 10), (at(185.5), 1, 11), (at(190), 1, 9), (at(190.5), -1, 10),
                  (at(197), -1, 9), (at(197.5), 1, 10)),
        'core': at(206),                                 # the final hit
    }
    # Light cycles race past each time the kick comes back in: a pair on the drop, rivals at the peak and
    # the finale. (seconds level with the player, lane x, rival). Each trails a wall of light thirty
    # metres long, and a wall is solid: its lane is a metre outside column 2, where people stand, and
    # any runner whose way in from the side would cross one comes straight down its column instead.
    c.cycle_passes = [(at(68), -7.0, False), (at(69), 7.0, False), (at(102), 7.0, True), (at(119), -7.0, True),
                      (at(121), 7.0, True), (at(140), -7.0, False), (at(141), 7.0, False), (at(186), 6.2, True),
                      (at(187), -6.2, True)]
    from .grid_setpieces import straighten
    from .sequences import used

    data = c.beat_data()
    c.straightened = straighten(data, used(stock_sequences(), {t['enemySequence'] for row in data for t in row['targets']}),
                                c.cycle_passes)
    # Life in the middle distance (gunkata/grid_life.py): never in the lane, nothing to answer.
    c.life = {
        'causeways': ((24.0, 1, False), (47.5, -1, True), (76.0, 1, False), (90.5, -1, True)),
        'flights': ((14.0, 1, 13, 22), (37.0, -1, 14, 24), (60.5, 1, 15, 24), (84.0, -1, 13, 22), (97.0, 1, 16, 26)),
        'searchlights': ((36.0, 1), (41.0, 1), (44.5, -1), (48.5, -1)),
    }
    return c


def _derezzed(duration, modkit=False):
    from .grid_chase import grid_chase
    from .terrain import street_geometry
    from .track_choreography import track_draft

    old = track_draft('derezzed', duration)
    stage = grid_chase(old, modkit)
    stage = replace(stage, geometry=street_geometry(old, 'derezzed', themed=True))
    chart = derezzed_chart(duration)
    phases = [(p['name'], p['start'], p['end']) for p in old['phases']]
    from .grid_setpieces import light_cycles, wall_crossings
    from .sequences import used

    data = chart.beat_data()
    crossed = wall_crossings(data, used(stock_sequences(), {t['enemySequence'] for row in data for t in row['targets']}),
                             chart.cycle_passes)
    if crossed:
        raise ValueError('Enemies in a light wall:\n  ' + '\n  '.join(crossed))
    models, active, events = light_cycles(chart.cycle_passes, modkit)
    from .grid_craft import grid_craft, recolour

    craft, flying, cues = grid_craft(chart.stunts, modkit)
    models, active, events = models + craft, active + flying, events + cues
    from math import floor

    from . import grid_arrivals as arrivals, grid_life as life
    from .grid_craft import GridPalette

    p, static = GridPalette(modkit), []
    plan = chart.arrivals
    # Every raised pop-in is written in by a column of light, except the two a pod brings.
    parts = [arrivals.rez_beams(arrivals.spots(chart.beat_data()), p, skip=[(pod[0], pod[1]) for pod in plan['pods']]),
             arrivals.pods(plan['pods'], p),
             arrivals.lift_deck(plan['lift'], plan['lift'] * 3 + 12, p),
             arrivals.bolts([(t, (side * 5.4, t * 3 + ahead), _carrier_at(t)) for t, side, ahead in plan['bolts']], p),
             # The carrier is thirty-seven metres off on the last hit, which is in the fog: the ring opens
             # on the line to it, seventeen metres ahead and well above the lane, so that it is seen.
             arrivals.core_blast(plan['core'], (2.5, 11.0, plan['core'] * 3 + 17), p),
             life.flights(chart.life['flights'], p),
             life.searchlights(chart.life['searchlights'], p)]
    roads, static, moving, cues = life.causeways(chart.life['causeways'], p)
    parts.append((roads, moving, cues))
    for more, flying, cues in parts:
        models, active, events = models + list(more), active + list(flying), events + list(cues)
    art = dict(stage.art)
    if modkit:
        recolour(art['propsDictionary'])
    groups = list(art.get('staticCullingRanges', ()))
    for member in static:
        cell = floor(float(member['point'].split(',')[2]) / 16)
        groups.append({'range': f'{max(-1, cell - 5)},{cell + 1}', 'members': [member]})
    art.update(propsDictionary=[*art['propsDictionary'], *models], staticCullingRanges=groups,
               dynamicCullingRanges=[*art.get('dynamicCullingRanges', ()), *_awake(active)])
    stage = replace(stage, art=art, events=tuple(stage.events) + tuple(events))
    return chart, phases, stage


def _carrier_at(seconds):
    """Roughly where the relay carrier's hull is: it comes in from the left over 7 s from 92.17 s
    (grid_chase places and moves it), then drifts on as it breaks up."""
    first = min(1.0, max(0.0, (seconds - 92.17) / 7.0))
    second = min(1.0, max(0.0, (seconds - 99.17) / 4.65))
    return (-31 + 35.8 * first + 6.6 * second, 21.5 - 2.2 * first - 1.6 * second, 346.0)


# --------------------------------------------------------------------------
# Genesis: 117 BPM. The groove's first downbeat is beat 75 (38.692 s).
# --------------------------------------------------------------------------
# The brass introduction sits about 50 ms behind the groove's grid and the
# closing section about 95 ms behind it.
GENESIS_DRIFT = ((0, .052), (60, .052), (66, 0.0), (360, 0.0), (372, .095))
GENESIS_DROP = 75
GENESIS_CHANDELIER, GENESIS_BLAST = 190, 342      # beats after the drop


def genesis_chart(duration):
    c = Chart(117, 0.230, duration, drift=GENESIS_DRIFT, side_entry=False)

    def m(beat):
        return GENESIS_DROP + beat

    def run(start, rows):
        for index, row in enumerate(rows):
            phrase, step, flip = (row, 1, False) if isinstance(row, str) else row
            c.phrase(m(start + index * 8), phrase, step=step, mirror=flip)

    c.lifts, c.skylights, c.doors = [], [], []

    def lift(beat, side, kind='n'):
        """Someone steps out of a lift in the side wall: written on the beat to shoot them."""
        c.foe(beat, 2 * side, 0, kind, 'M', 'bs')
        seconds = c.time(beat - c.pop_lead)
        c.lifts.append((seconds, side, seconds * 3 + 12))

    from .hotel_stunts import bike_stop, guest_doors

    rooms = guest_doors(c.time, GENESIS_DROP)

    def door(beat, side, ahead=10.0):
        """Somebody steps out of a guest-room door as it is flung open: written on the beat to shoot them.

        They stand in front of the door on that side nearest to `ahead` metres from the player on
        that beat, and appear a beat earlier, as the lifts' people do.
        """
        seconds = c.time(beat - c.pop_lead)
        z = min(rooms, key=lambda room: abs(room - c.time(beat) * 3 - ahead))
        c.foe(beat, side, 0, 'n', 'M', 'bs', dx=side * 1.35, dz=z - (seconds * 3 + 12))
        c.doors.append((seconds, side, z))

    def skylight(beat, tokens='n-1:drop&n+1:drop'):
        """A roof light bursts and they drop through it, landing a beat before this one."""
        c.phrase(beat, tokens)
        seconds = c.time(beat - c.pop_lead) - .28
        c.skylights.append((seconds, c.time(beat - c.pop_lead) * 3 + 12))

    c.service_doors = []

    def service_door(beat, side, kind='t', ahead=4.5):
        """Somebody comes out of a steel door in the service corridor wall, `ahead` metres off on the beat."""
        seconds = c.time(beat - c.pop_lead)
        z = c.time(beat) * 3 + ahead
        c.foe(beat, side, 0, kind, 'M', 'bs', dx=side * 1.25, dz=z - (seconds * 3 + 12))
        c.service_doors.append((seconds, side, z))

    # The lobby. Brass alone, no drums at all: a figure on a balcony for each phrase,
    # pairs on the floor, a heavy. Then footwork through the last brass line, and
    # eight beats of nothing, because the recording goes quiet before the drop.
    c.section('Lobby', 0)
    # The pair before the duck are on balconies: on the floor they would be behind its beam.
    # The first of the floor pair steps out of a lift in the right wall; the second runs in on the left.
    c.phrase(8, 'nF0^ . . . . . . . nF-1^ . . . nF+1^ . . . t0 . . . . . n-2 . n-1^ . n+1^ . - . . .')
    # A motorbike comes in through a window on the right in that first rest and skids to a stop. Its
    # rider gets off: he appears where the bike stops, a beat before the brass note he is shot on.
    bike_stops = c.time(14 - c.pop_lead)
    _, x, z = bike_stop(c.time, GENESIS_DROP, bike_stops)
    c.foe(14, 1, 0, 'n', 'M', 'bs', dx=x - 3, dz=z - (bike_stops * 3 + 12))
    lift(28, 1)
    c.phrase(40, 'c0 . . . . . . . n-2^ . n+2^ . t+1 . . . n-1&n+1 . . .')
    # The first pillar of the footwork is a luggage trolley shoved down the carpet: it comes up inside it.
    c.rising(60, 'Sidestep', x=-.375)
    c.phrase(62, '|R . |L . _ .')

    # The ballroom (bars 1-14 of the groove). The drop: a guard for each hand as a
    # limousine comes through the wall behind them, then shots that follow the car
    # across. Verse: left and right on the kick, the Tough always the answer.
    c.section('Ballroom verse', m(0))
    # The heavy is on beat 5 of its phrase, where the built-in charts put one, with three beats of air after it.
    # Each answer takes a strike on a snare: after the Tough, and into the heavy.
    run(0, ('s-&s+ . . . t0 s+ n+1 n+2', 'n+2^ . s+ s- n-1 n-2 n-2^ .', '. . . . n+1^ . . _',
            'n-2 . t+1 s+ cN0 . . .'))

    lift(m(16), 1)
    lift(m(18), -1, 't')

    # Chorus: sweep out and up into four strikes, a whole bar of kick and snare, mirrored; the bass
    # push and two strikes on its last snare and kick; then a wall on the one kick of the two-bar
    # break, and nothing.
    c.section('Ballroom chorus', m(32))
    sweep = 'n-1 n-2 n-2^ . s+ s- s+ s-'
    run(32, (sweep, (sweep, 1, True),
             ('n-1 . . n+1 . n-2 . n+2 t0 . s- . s+ . . .', .5, False), 'n-1^&n0^&n+1^ . . . . . . .'))

    # Close quarters (bars 17-24): an enemy on the open side of each pillar, then a heavy with air. Most
    # are at arm's length beside the pillar. Four step out of guest-room doors further down the corridor,
    # on alternate sides: the lean still brings the gun onto them.
    c.section('Close quarters', m(64))
    run(64, ('nN+1&|L . nN-1&|R . |L . nN-1&|R .', '|R . nN+1&|L . nN-1&|R . |L .',
             'nN+1&|L . |R . . . _ .', HEAVY_BREATH))
    door(m(68), 1)
    door(m(72), -1)
    door(m(78), 1)
    door(m(82), -1, 6.0)      # the nearer door: the far one is beyond the duck bar

    # Fists (bars 25-32): a shot on each kick and a strike on each snare; dotted
    # triples through the kick fill; a slalom of guards; then a wall.
    c.section('Fists', m(96))
    # The snare comes and goes in these bars, so each bar is written to its own drums:
    # a shot on a kick, a strike only where the snare actually is, a lean where it is not.
    # The two leans are on kicks with no snare. A guard is wide on the open side of the second pillar,
    # so the lean carries the strike (one beside the first would run through the second). The last
    # bar's third beat is a kick too.
    run(96, ('n-1 s- n-1 . |R . n-1 s+', 't-1 s- n-1 n-1 |R . |L&s++ .', 't-1 s- t+1 s+ n+1 . n-1 s-',
             't+1 s+ t-1 s- n0 s+ s- .'))
    # The wall that closes Fists comes down through a roof light just inside the bar, seen from the corridor.
    skylight(m(127), 'n-1:drop&n0:drop&n+1:drop')

    # The bar (bars 33-46). The band thins out: the mezzanine, footwork alone, a
    # stair up and back, heavies one at a time; then the full groove returns and
    # strikes hand off to shots on each side.
    c.section('Bar', m(128))
    run(128, ('nF-2^ . nF+2^ . tF+1^ . . .', SLALOM,      # off centre, or the slalom's pillars hide it
              'n-1^ n0^ n+1^ . n+1 n0 n-1 .', '. . . . . . . .',
              '. . . . . . . .', 's- s+ n+1 n+2 n+2^ . |L .',
              's+ s- n-1 n-2 n-2^ . s- .'))      # one more on the last kick before it drops out

    # A heavy steps out of a lift on each side; then the roof light goes and three drop in as the groove returns.
    lift(m(152), -1, 'c')
    lift(m(156), 1, 'c')
    skylight(m(161), 'n-1:drop&n+1:drop')
    c.phrase(m(163), 't0:drop')
    c.phrase(m(164), 'n-1 s- n+1 s+')      # the groove is back: a shot on each kick, a strike on each snare

    # The gallery (bars 49-72). The music runs in four-bar phrases that each end in
    # a snare fill: shots for three bars, strikes on the fill, and the fill grows
    # each time round like a drum solo.
    c.section('Gallery', m(192))

    def fill(bar_start, hits):
        """Strikes on a snare fill. `hits` are (beats into the bar, offsets of the guards)."""
        for offset, sides in hits:
            for side in sides:
                c.shield(m(bar_start + offset), dx=side)

    left, right, both = (-.5,), (.5,), (-.5, .5)
    c.phrase(m(192), 'n-2 n-1 n0 . n+2 n+1 n0 .', step=.5)
    # The third bar of each phrase is shot, strike, shot, strike into the fill: a strike on the snare
    # that ends bar two as the pair drop in, another on the snare between them and the Tough.
    c.phrase(m(196), 'n-2^ n-1^ n0^ s- . s+ t+1 .')
    skylight(m(200))
    fill(204, ((1.0, left), (1.75, right), (3.0, left)))
    c.phrase(m(208), 'n+1 n+2 n0 . n-1 n-2 n0 .', step=.5)
    c.phrase(m(212), 'n-2^ n-1^ n0^ s- . s+ t+1 .', mirror=True)
    skylight(m(216))
    fill(220, ((1.0, right), (1.75, left), (3.0, right)))
    c.phrase(m(224), TRIPLES, step=.5)
    c.phrase(m(232), 'cN0 . . .')
    fill(236, ((1.0, both), (2.25, right), (3.0, left)))
    c.phrase(m(240), 'n-1 . n+1 . n-2 . n+2 . n-2^ . n+2^ . . . s- .', step=.5)
    # On the open side of the pillar, and so are both guards: the lean round it is into the second.
    c.phrase(m(248), 'n-1^ s- |R .')
    fill(252, ((1.75, left), (3.0, right)))       # the kick is out; the snare is late
    c.phrase(m(256), KATA)
    c.phrase(m(264), 'n+2^ . |L .')
    fill(268, ((1.0, both), (1.75, right), (3.0, left)))
    # The last phrase: the riff, a heavy, a strike on each of the four kicks that
    # build to the impact, and a shot straight up on the impact itself.
    # The helicopter is the opponent from m(254) to the impact (gunkata/hotel_boss.py). It holds the
    # player's pace outside the left windows through the kata; its gun walks a burst along the glass
    # toward the player over m(264)-m(266), and the pillar that follows is on the left, so the lean is
    # away from the fire. It climbs over the roof during the fill, and the two Toughs of this phrase
    # come down its ropes through a roof light. A second burst while the heavy is finished, then it
    # peels away and comes back through the glass on the impact.
    c.phrase(m(272), 'n+1 n-1 n+2 n-2 . . . .')      # low ceiling here: everyone on the floor
    skylight(m(276), 't-1:drop&t+1:drop')
    c.phrase(m(280), 'cN0 . . . s0 s- s+ s0 n-1&n+1')

    # The service corridors: the breather. The drums are down to single hits and
    # each one is something close: a guard, a Tough at arm's length, both hands.
    c.section('Service corridors', m(288))
    # The helicopter has come through the glass on the impact and its crew get out: one under the side
    # hatch as it is flung open, one down off the cabin roof, one round the nose. The recording is silent
    # here (the next drum is seven seconds on, by when the wreck is behind the player), so they are on
    # the three beats after the wreck comes to rest, while it is still ahead, nearer the lane each time.
    from .hotel_stunts import wreck_crew

    c.wreck = []      # (seconds each appears, x, z), for the tests and the simulator
    crew = wreck_crew(c.time(m(288)))
    for beat, spot, kind, seq in ((290, 'hatch', 'n', 'bs'), (291, 'roof', 't', 'drop'), (292, 'nose', 'n', 'bs')):
        x, z = crew[spot]
        appears = c.time(m(beat) - c.pop_lead)
        col = round(x / 3)
        c.foe(m(beat), col, 0, kind, 'M', seq, dx=x - col * 3, dz=z - (appears * 3 + 12))
        c.wreck.append((appears, x, z))
    # The two Toughs come out of steel doors in the corridor walls as they are flung open.
    for seconds, token in ((194.18, 's0'), (198.53, -1), (202.38, 's0'), (206.74, 1), (210.59, 's-&s+')):
        beat = round(c.beat_at(seconds) * 2) / 2
        if isinstance(token, str):
            c.phrase(beat, token)
        else:
            service_door(beat, token)
    c.rising(m(GENESIS_CHANDELIER), 'Sidestep')     # comes up inside the fallen chandelier
    c.duck(m(GENESIS_BLAST))
    c.shield(m(GENESIS_BLAST + 1.5), dx=.5)      # the clap that starts the garage's pattern, a bar early

    # The garage. Claps on every beat: a shot and a strike in turn, then strikes
    # into a look up and a roll. The glitched kick roll takes two strikes, the
    # tempo breaks up on a heavy, and both hands meet the gate crash.
    c.section('Garage', m(344))
    # The clap falls every two beats, half a beat late (345.5, 347.5 ...): a strike on
    # each clap and a shot on the note before it.
    for index, token in enumerate(('n-1', 'n+1', 't0', 'n+1^', 'n-1^', 't0', 'n-1', 'n+1')):
        c.phrase(m(344 + 2 * index), token)
        c.shield(m(345.5 + 2 * index), dx=-.5 if index % 2 == 0 else .5)
    c.shield(c.beat_at(224.23), dx=-.5)
    c.shield(c.beat_at(224.60), dx=.5)
    c.phrase(c.beat_at(227.255), 'cN0')
    # The stutter's own beats: five of its kicks, the first a second and a half after the heavy.
    for seconds, side in ((228.78, .5), (229.21, -.5), (230.18, .5), (230.58, 0), (231.16, -.5)):
        c.shield(c.beat_at(seconds), dx=side)
    c.phrase(c.beat_at(232.10), 's-&s+')

    # Scenery events (seconds), each in a rest or on an accent. gunkata/hotel_stunts.py builds them.
    c.stunts = {
        'bike': bike_stops,                 # the second it stops; through a lobby window in the first rest, 0.64 s before
        'mezzanine': c.time(38),            # the rest between the lobby's duck and its heavy
        'trolley': c.time(60),              # the first step of the footwork
        'tank': c.time(m(232)),             # the gallery heavy's downbeat: the aquarium beside it bursts
        'alarm': (c.time(m(296)), c.time(m(342))),      # the alarm lamps, from the two silent bars to the blast
        # After the lobby heavy; through the bar's footwork. Its third visit is the gallery's boss passage.
        'heli_pass': ((c.time(44), -1), (c.time(m(140)), 1)),
        # Cars on the street outside the garage: (seconds alongside, side, True if it overtakes).
        'traffic': ((c.time(m(348)), 1, True), (c.time(m(351)), -1, False), (c.time(m(354)), 1, True),
                    (c.time(m(357)), -1, False), (226.0, 1, True), (229.5, -1, False)),
        'van': c.time(m(32)),               # the chorus downbeat: through the wall where its first two appear
        'ropes': c.time(m(55)),             # the three on the balcony for the one kick of the break
        'doors': c.time(m(60)),             # kicked open in the silence, a bar before close quarters
        'breach': c.time(m(89)),            # the heavy's four beats of air: the wall goes and it comes through
        'side_blast': (c.time(m(111)), c.time(m(112))),     # a rest in Fists: the wall goes beside the Tough due a beat later
        'shelf': c.time(m(183)),            # the rest before the chandelier
        'heli_crash': c.time(m(288)),       # the impact, the biggest hit in the recording
        'cart': 200.4,                      # between two single hits of the breather
        'car': 225.05,                      # where the tempo breaks up, before the heavy
    }
    return c


def _genesis(duration, modkit=False):
    from .hotel import hotel
    from .terrain import street_geometry
    from .track_choreography import track_draft

    old = track_draft('genesis', duration)
    stage = hotel(old)
    if stage.geometry is None:
        stage = replace(stage, geometry=street_geometry(old, 'genesis', themed=True))
    chart = genesis_chart(duration)
    phases = [(p['name'], p['start'], p['end']) for p in old['phases']]
    from .hotel_setpieces import setpieces

    from .hotel_dressing import dress
    from .hotel_stunts import hotel_plan

    plan, stunts = hotel_plan(chart, GENESIS_DROP, GENESIS_BLAST, duration)
    models, active, events = setpieces(chart.time(GENESIS_DROP), chart.time(GENESIS_DROP + GENESIS_CHANDELIER),
                                       chart.time(GENESIS_DROP + GENESIS_BLAST), chart.lifts, chart.skylights,
                                       modkit=modkit, stunts=stunts)
    dressing = dress(chart.beat_data(), modkit, plan)
    furniture, groups = dressing.result()
    art = dict(stage.art)
    art.update(propsDictionary=[*art['propsDictionary'], *models, *furniture],
               staticCullingRanges=[*art.get('staticCullingRanges', ()), *groups],
               dynamicCullingRanges=[*art.get('dynamicCullingRanges', ()), *_awake(active)])
    stage = replace(stage, art=art, events=tuple(stage.events) + tuple(events))
    return chart, phases, stage


def _awake(active):
    """Culling ranges that keep each animated prop alive from before its first cue until well past it."""
    from math import floor

    groups = []
    for member, first_cue in active:
        first = floor(first_cue * 3 / 16) - 2
        last = floor(float(member['point'].split(',')[2]) / 16) + 4
        groups.append({'range': f'{max(-1, first)},{max(last, first + 4)}', 'members': [member]})
    return groups


# --------------------------------------------------------------------------
# For The Emperor: 150 BPM, first pulse at 0.070 s, 162 bars
# --------------------------------------------------------------------------
# A played recording: the kick sits behind the grid by the amounts below
# (beat, seconds), measured per sixteen beats, and the outro slows down.
EMPEROR_DRIFT = (
    (40, -.003), (56, -.013), (72, .002), (88, -.007), (104, -.002), (152, .002), (168, -.006), (184, -.009),
    (216, -.005), (232, -.014), (264, -.021), (280, -.004), (296, -.012), (344, -.013), (360, -.007),
    (376, -.024), (408, -.030), (424, -.026), (440, -.037), (456, -.042), (488, -.055), (504, -.063),
    (520, -.067), (536, -.074), (552, -.073), (568, -.060), (576, -.044), (584, -.021), (592, -.020),
    (596, 0.0), (600, .025), (608, .040), (616, .050), (620, .075), (624, .085), (632, .100))


def emperor_chart(duration, modkit=False):
    c = Chart(150, 0.070, duration, drift=EMPEROR_DRIFT, side_entry=False)
    bar = c.bar

    # The obstacle inside a prop the player dodges. In the Castle set it is stone that stands in the
    # lane and the prop comes down on it. In a mod-kit build it is invisible and rises inside the
    # prop, which is then the only thing there to see: no shell is added for it.
    c.piers = []      # mod kit: bars that need their two end posts shown, because the prop is only a beam

    def prop_duck(seconds, posts=True):
        if not modkit:
            return c.duck_at(seconds)
        c.rising(c.beat_at(seconds), 'LimboShort')
        if posts:
            c.piers.append(seconds)

    def prop_pillar(seconds, where):
        if modkit:
            c.rising(c.beat_at(seconds), 'Sidestep', x={'L': -.375, 'R': .375}[where])
        else:
            c.pillar_at(seconds, where)

    def run(start, rows):
        for index, row in enumerate(rows):
            phrase, step, flip = (row, 1, False) if isinstance(row, str) else row
            c.phrase(bar(start + index * 2), phrase, step=step, mirror=flip)

    # Arrivals (gunkata/imperium_events.py builds them). Each is written on the beat its enemy is shot
    # on; the enemy appears in place two beats earlier, as the doors open.
    c.pods, c.bunkers = [], []

    def pod(beat, col, kind='n', dx=0.0):
        """A drop pod slams down behind this spot and its doors blow open on whoever it carried."""
        appears = c.time(beat - c.pop_lead)
        c.foe(beat, col, 0, kind, 'M', 'bs', dx=dx)
        side = -1 if col < 0 else 1
        c.pods.append((appears, col * 3.0 + dx + side * .9, appears * 3.0 + 12.0 + 2.3))

    def bunker(beat, side, kind='n'):
        """A trench bunker's blast door drops and one steps out beside the lane."""
        appears = c.time(beat - c.pop_lead)
        c.foe(beat, side, 0, kind, 'M', 'bs', dx=side * .4)
        c.bunkers.append((appears, side, side * 5.3, appears * 3.0 + 12.0))

    def stop(number):
        """The band stops dead on this bar: a strike on each of its two snare hits, then silence."""
        c.shield(bar(number) + .5, dx=-.5)
        c.shield(bar(number) + 2, dx=.5)

    # Bars 1-8. Two knights, a Tough on the crash bar, one guard to learn the strike, three on the fill.
    c.section('Ash field', 0)
    c.phrase(6, 'n-1 . . . . . t+1 . . . . . . . s0 . . . nF0^')
    c.phrase(bar(8), 's- s+ s- .')

    # Bars 9-16. Verse: enemies on the kick, left and right, the Tough as the answer; a duck on the last.
    c.section('Trench verse', bar(9))
    # The Castle set's bars are stone that stands in the lane from far off, and a bar's beam is at eye
    # height: nobody on the floor behind it can be seen for the last two and a half seconds. The
    # knight before each duck in this chart is therefore on a perch, out at column 2 or at Near range.
    # The verse's first knight steps out of a bunker on the left.
    bunker(bar(9), -1)
    # Each answer takes a strike on the snare, and the middle two phrases open on a lean into a guard
    # wide on the open side: dodge and punch in one motion, then the shots step out on that side.
    run(9, ('. . t+1 s+ n+1 . t-1 .', '|R&s-- . n-1 n-2^ . . t+1 .', '|L&s++ . n+1 n+2^ . s- t-1 .',
            'n+2 . t-2 . n+1^ . . _'))

    # Bars 17-24. Chorus: the riff phrase, answered by a sweep into two strikes and a duck; then both mirrored.
    c.section('Trench chorus', bar(17))
    riff = RIFF.replace('n-1 n+1 ', 'n-1 n+2 ')      # column 1 on the second beat would be behind the duck bar's post
    # Up out of each duck into a strike on the snare, shots out on its side, and two more strikes.
    answer = '. s+ n+1 n+2^ . s- s+ n+1'
    run(17, (riff, answer, (riff, 1, True), (answer, 1, True)))
    stop(25)

    # Bars 26-33. The band comes back on a heavy at arm's length that walked in
    # during the silence, then strikes into shots; a slalom and demons to close.
    c.section('Curtain wall', bar(26))
    # The slalom opens with a pillar on the left, so the two shots before it are both on the right.
    # A knight at arm's length on the open side of each pillar: the lean brings the gun onto him.
    run(26, ('cN0 . . . s- . s+ n+1', 'cN0 . . . s+ . n+1 n+2', 'nN+1&|L . nN-1&|R . |L . - .',      # none before the bar: its beam would hide him
             'b-1 . b+1 . . . . .'))

    # Bars 34-40. Fists: strikes on the snare, a slalom of guards, triples, then air and one heavy.
    c.section('Fists', bar(34))
    # Bar 34 has no snare, so its strikes ride the kick; the snare takes over from bar 35.
    # Then a slalom of guards five beats apart, which is as soon as a lean may follow a guard on the other
    # side: its strikes fall on beat 1, 2, 3 and 4 of four bars, kick, snare, kick, snare.
    c.phrase(bar(34), 's- n-1 s+ n+1 . s- n-1 .')
    c.phrase(bar(36), '|R&s-- n-1 . . . |L&s++ n+1 . . . |R&s-- n-1 . . . |L&s++')
    c.phrase(bar(40), 'cN0')      # near: at Middle range it would stand behind the walker's first yoke

    # Bars 41-48. The slag walker: its sweeps and kicked plate set the body moves
    # (fixed below). A guard after each, with the shots stepping out from it.
    c.section('Slag walker', bar(41))
    # Nobody stands on the floor behind a yoke: the knights before each are up on perches, and the
    # Tough before the plate is on the side the lean opens.
    # The heavy closes the section on the downbeat of bar 47 (beat 1 of its phrase, on the kick), where the
    # built-in charts put one, with seven beats of air after it.
    c.phrase(bar(41), 'n-1^ n+1^ . . . . s- n-1 n-2 . t-1 . . n-1^ n+1^ . '
                      'n+1^ . . . . s+ n+1 n+2 c0 . . . . . . .')
    prop_duck(65.671)
    prop_pillar(68.863, 'R')
    c.shield(c.beat_at(68.863), dx=-.8)       # wide on the open side of the kicked plate: the lean carries the strike
    prop_duck(71.547)

    # Bars 49-56. The winch yard: look up. Far perches, a stair up each side, a far row swept across, and a rest.
    c.section('Winch yard', bar(49))
    # Each stair starts beside a pillar, on its open side: the lean brings the gun onto the first step.
    run(49, ('nF-2^ . nF+2^ . nF0^^ . s+ .', '|L&n+2 n+2^ n+1^^ . |R&n-2 n-2^ n-1^^ s-', 'nF-2^ nF-1^ . nF+1^ nF+2^^ . - .'))     # the last one clears the bar's beam; none in the centre, behind the pillar to come
    # Out of the squat: lean into a guard and shoot on that side, both ways, in the two bars that were empty.
    c.phrase(bar(55), '|R&s-- n-1 . . . |L&s++ n+1 .')

    # Bars 57-64. The nave, first peak: a knight on every beat, sweeping in to
    # centre from each side, then the same along the perches.
    c.section('Nave sweeps', bar(57))
    nave = 'n-2 n-1 nN0 s+ n+1 n+2 n+2^ .'      # sweep in to centre, strike, and the shots step out and up on its side
    run(57, (nave, (nave, 1, True), 'n-2^ n-1^ n-1^^ . |R&s-- n-1 n-2^^ .', 'n+2^ n+1^ n+1^^ . |L&s++ n+1 n+2^^ .'))
    # Bars 65-70. Cavalry: riders either side, a wall, two strikes into raised shots, and the second stop.
    c.section('Nave cavalry', bar(65))
    # The wall's two outer knights come out of drop pods that land either side as the riders pass.
    run(65, ('m- . m+ . n0^ . . .', 's- s+ n+1^ n+2^ . . |L&s++ n+1'))
    pod(bar(65, 5), -2)
    pod(bar(65, 5), 2)
    c.phrase(bar(69), 'm+:rideBeat . m-:rideBeat .')
    stop(70)

    # Bars 71-78. The band returns on another heavy. Demons dive down the lane: both
    # hands, then a lean, a demon, a lean, a demon and a squat.
    c.section('Demon gallery', bar(71))
    # The second Tough is on the left, the open side of the pillar that follows.
    run(71, ('cN0 . b-1 . b+1 . s-&s+ .', 'b0 . t+1 . b0 . t-1 .', '|R b0 |L b0 . . _ .', 's+ s- . . cN0 . . .'))

    # Bars 79-86. The charge: riders and demons cross each other; two strikes on
    # the snare roll that tips the band into half time.
    c.section('The charge', bar(79))
    # A lean toward each rider's side of the lane, the demon on the open side of the pillar still ahead; a strike on each
    # snare between demons; and round a pillar into a guard, the Tough on its open side.
    run(79, ('m-:rideBeat&|R . b+1 . m+:rideBeat&|L . b-1 .', 'n-2 n-1 . s- b-1 s+ b+1 .',
             'm+:rideBeat . m-:rideBeat . t-1 . |R&s-- n-1'))
    c.phrase(bar(86) + 1, 's- s+')

    # Bars 87-96. Half time: a Tough on each downbeat and a strike on each snare,
    # then with a shot off each strike. A heavy, the crusher clamp on the fill,
    # and strikes on the rest of the fill as you come up.
    c.section('Half time', bar(87))
    run(87, ('t-1 . s- n-1 t+1 . s+ n+1', '|L . s+ n+1 t-1 . . .'))
    c.phrase(bar(91), 'cN0')      # near: the clamp is already down on its bar twelve metres on
    prop_duck(147.250, posts=False)       # the clamp's own jaws stand where the posts are
    c.phrase(bar(93) + 1, 's- . s+ s- . n+1^ s+')
    c.phrase(bar(95), 'c0 . . . n-1&n+1 . . .')
    # Bars 97-102. A Warhound wades across the road ahead, planting a foot on every
    # other beat: a strike on each snare as it goes, far perches between, then the riff.
    c.section('Warhound', bar(97))
    run(97, ('. . s- . . . s+ .', 'nF-2^ . s- . nF+2^ . s+ .', 'n-1 s- n+1 s+ n-2^ n+2^ . .'))

    # Bars 103-108. The breakdown: something on the one kick of every bar. Then triples on the tom fill.
    c.section('Breakdown', bar(103))
    # Each heavy comes down in a drop pod, in the silence after the bar's one kick.
    c.phrase(bar(103), '. . . . nF+2^ . |L . . . . . nF-2^ . |R . t-1 . . . t+1')      # footwork on the third beat
    pod(bar(103), -1, 'c', dx=-.6)
    pod(bar(105), 1, 'c', dx=.6)
    # The fill, on the hits the drums play: kick and snare, two snares, then a shot on each of two kicks.
    for beat, side in ((bar(109), -.5), (bar(109, 2.25), .5), (bar(110), -.5), (bar(110, 1.75), .5)):
        c.shield(beat, dx=side)
    c.phrase(bar(110, 3.25), 'n+1 n-1', step=.75)

    # Bars 111-118. Half time again, heavier: pairs, stacked shots and riders on the downbeats, a strike on each snare.
    c.section('Last stand', bar(111))
    # The opening pair step out of a bunker on each side.
    bunker(bar(111), -1)
    bunker(bar(111), 1)
    run(111, ('. . s- . n0^&n0^^ . s+ .', 'tN+1 . s+ . |L . s+ n+2^', 'tN-1 . s- . |R . s- n-2^'))
    c.phrase(bar(117), 'cN0')

    # Bars 119-126. The drums stop: the breather. A Thunderhawk crosses the left
    # flank and its ordnance comes down the lane. Four strikes on the snare roll,
    # and on the downbeat that follows, the biggest hit in the recording, one
    # figure stands on its hull: your shot brings it down.
    c.section('Thunderhawk', bar(119))
    # No drums: footwork between the bombs, each bomb on the side the last lean opened.
    c.phrase(bar(120), 'b-1 . . . |L . . . b+1 . . . |R . . . b-1')
    c.phrase(bar(126), 's-&s+')        # the one snare hit that launches the missile: both hands, then watch it fly

    # Bars 128-132. Through the breach as it comes apart: shots out to a side and a
    # strike on that side, both ways, then under the lintel.
    c.section('Breach', bar(128))
    # The last three before the lintel are at Near range: at Middle they would be behind its posts.
    c.phrase(bar(128), 'n+2 n+1 s+ . n-1 n+1 s- . nN+1 nN-1 tN+1 . . . . . n-1 s- t+1 s+')
    prop_duck(208.910)
    # Bars 133-140. Third peak: sweeps in to a Tough from each side, one along the perches, two leans,
    # riders and a pair of Toughs, sweep to strikes.
    c.section('Sanctuary', bar(133))
    # The perch sweep ends up, not in to centre, where the two pillars would hide it; the Toughs are
    # on perches because the bar's beam would hide them on the floor.
    c.phrase(bar(133), 'n-1 s- t-1 . n+1 . s+ t+1 n+2^ n+1^ n+1^^ . |L . |R&s-- .')
    run(137, ('m+:rideBeat . m-:rideBeat . t-1^&t+1^ . - .', 'n-1 s- n-2^ . . s+ s- s+'))

    # Bars 141-149. The gate Warhound is the opponent (its guns have been firing once a bar since bar 139:
    # gunkata/imperium_stage.py). Two knights down the trench while it plants a foot in the lane, a clear
    # lane while its hull comes down, two gunners on the ram bar under the hull, on the right, the open
    # side of the foot; round the foot, under the bar, both hands on the way out as it goes up behind
    # you, an arc of three over the lane beyond it, and a heavy on the far side.
    c.section('Under the Warhound', bar(141))
    from .imperium_stage import BOSS_DUCK, BOSS_PILLAR, BOSS_RIDERS_Y

    c.phrase(bar(141), 'n-1 . n-2 .')
    # Both at its right-hand end: the tilt plate hangs in front of the middle of the bar.
    for beat, kind, x in ((bar(143), 't', 1.35), (bar(143, 3), 'n', 1.9)):
        # They stand on the bar, which has been down and still since the middle of bar 142.
        appears = c.time(beat - c.pop_lead) * 3.0 + 12.0
        c.foe(beat, 0, 0, kind, 'M', 'bs', dx=x, dy=BOSS_RIDERS_Y, dz=BOSS_DUCK * 3.0 + .5 - appears, perch=False)
    prop_pillar(BOSS_PILLAR, 'L')       # the stanchion on the inside of the planted foot
    prop_duck(BOSS_DUCK, posts=False)       # the bar's own stabilisers stand where the posts are
    run(145, ('. . s-&s+ . n-1^ n0^^ n+1^ .', 'c0 . . . . . . .'))

    c.phrase(bar(149), 'n-1^&n0^&n+1^')        # three on the perches as the band winds up

    # Bars 150-158. The gallop: shots out and a strike, each side; the same along
    # the perches; a roll that ends with both hands; the rig's plate with a guard
    # behind it, its yoke, and one heavy on the final hit.
    c.section('Gallop', bar(150))
    c.phrase(bar(150), 'n-2 n-1 s- . n+2 n+1 s+ . n-2^ n-1^ s- s+ n+2^ n+1^ s+ s- t0 . s- s+ s- s+ s-&s+')
    prop_pillar(249.653, 'L')
    c.shield(c.beat_at(249.653), dx=.8)
    prop_duck(251.668)
    c.phrase(round(c.beat_at(252.95) * 2) / 2, 'c0')
    return c


def _emperor(duration, modkit=False):
    from math import floor

    from .fortress import fortress
    from .imperium_stage import imperium
    from .siege_choreography import emperor_draft

    old = emperor_draft(duration)
    stage = fortress(old, modkit)
    art = dict(stage.art)
    models, static, active, events = imperium(modkit)
    chart = emperor_chart(duration, modkit)
    from .imperium_events import imperium_events

    arrivals, arriving, cues = imperium_events(chart, modkit)
    models, active, events = models + arrivals, active + arriving, events + cues
    if chart.piers:
        from .imperium_stage import _placement
        from .obstacle_shells import basilica_piers

        piers = basilica_piers()
        models.append(piers)
        static += [_placement(piers['key'], 0, 0, seconds * 3.0 + .5) for seconds in chart.piers]
    # The Thunderhawk takes the old carrier's place; the Warhound walks where a scrap engine stood.
    def keep(member):
        z = float(member['point'].split(',')[2])
        return not (member['name'] == 'FortressFractureCarrier' or
                    (member['name'] == 'FortressScrapEngine' and abs(z - 158.6 * 3) < 1))

    def cleaned(groups):
        return [{**group, 'members': [m for m in group['members'] if keep(m)]} for group in groups]

    static_groups = cleaned(art['staticCullingRanges'])
    for member in static:
        cell = floor(float(member['point'].split(',')[2]) / 16)
        reach = 9 if 'Warhound' in member['name'] else 4
        static_groups.append({'range': f'{max(-1, cell - reach)},{cell + 2}', 'members': [member]})
    dynamic_groups = cleaned(art['dynamicCullingRanges']) + _awake(active)
    art.update(staticCullingRanges=static_groups, dynamicCullingRanges=dynamic_groups,
               propsDictionary=[m for m in art['propsDictionary'] if m['key'] != 'FortressFractureCarrier'] + models)
    skip = {'AshfieldFleetPass', 'FortressCarrierBreak'}
    stage = replace(stage, art=art,
                    events=tuple(e for e in stage.events if e[1] not in skip) + tuple(events))
    phases = [(p['name'], p['start'], p['end']) for p in old['phases']]
    return chart, phases, stage


# --------------------------------------------------------------------------
# Assembly
# --------------------------------------------------------------------------
# key: builder(duration, modkit) -> (chart, phases, stage). Levels in gunkata/levels/ join it below.
BUILDERS = {'derezzed': _derezzed, 'genesis': _genesis, 'emperor': _emperor}


def song_scene(track, duration, accents=None, modkit=False, difficulty='Hard'):
    """Return (draft, stage, report) for a supported recording.

    `accents` is a map saved by tools/listen.py; with it the report says which strikes land on no
    drum and the lighting follows the music. `difficulty` chooses the chart in the draft: the
    Hard chart as written, or the Normal or Easy chart thinned from it. The stage is the same for
    all three, so one scene's difficulties can share its art.
    """
    from .lighting import accent_cues, baked, check
    from .productions import BRIEFINGS, FAMILIES, PALETTE_CUES

    if track not in BUILDERS:
        raise ValueError(f'No chart for {track}. Registered: {", ".join(BUILDERS)}.')
    chart, phases, stage = BUILDERS[track](duration, modkit)
    text, problems = chart.report()
    if problems:
        raise ValueError('Chart problems:\n' + text)
    if accents:
        text += '\n' + '\n'.join(chart.against(accents))
    text += '\n' + '\n'.join(chart.workout()[0])
    # Every obstacle stays in the easier charts: each has a shell, a prop or a perch in the shared art.
    charts = {'Hard': chart}
    for name in ('Normal', 'Easy'):
        easier = charts[name] = chart.thinned(name, downbeat=DOWNBEATS[track])
        wrong = easier.report()[1]
        if wrong:
            raise ValueError(f'{name} chart problems:\n  ' + '\n  '.join(wrong))
        text += (f'\n  {name}: {len(easier.hits)} enemies, {chart.kept(easier) * 100:.0f}% of the cue moments'
                 + (' (this build)' if name == difficulty else ''))
    if difficulty not in charts:
        raise ValueError('Choose Easy, Normal or Hard.')
    art = dict(stage.art)
    if chart.perches:
        from math import floor

        from .perches import perches

        style = (MODKIT_PERCH_STYLES.get(track) if modkit else None) or PERCH_STYLES.get(track)
        if not style:
            raise ValueError(f'The {track} chart has raised enemies and the level has no perch style. Set one '
                             '(perch_style in its Level, or PERCH_STYLES): docs/worlds.md, "Perches".')
        models, placements = perches(style, chart.perches)
        groups = list(art.get('staticCullingRanges', ()))
        for member in placements:
            cell = floor(float(member['point'].split(',')[2]) / 16)
            groups.append({'range': f'{max(-1, cell - 4)},{cell + 2}', 'members': [member]})
        art.update(staticCullingRanges=groups, propsDictionary=[*art['propsDictionary'], *models])
    else:
        placements = []
    floating = chart.floating(placements)
    if floating:
        raise ValueError('Enemies floating in mid-air:\n  ' + '\n  '.join(floating))
    shell_style = SHELL_STYLES.get(track) or (MODKIT_SHELL_STYLES.get(track) if modkit else None)
    if shell_style:
        from math import floor

        from .obstacle_shells import shells

        # With the mod kit's invisible obstacles the shell is exactly the collider: what you see is what you hit.
        models, placements = shells(shell_style, chart.beat_data(), .75 if modkit else .86)
        groups = list(art.get('staticCullingRanges', ()))
        for member in placements:
            cell = floor(float(member['point'].split(',')[2]) / 16)
            groups.append({'range': f'{max(-1, cell - 4)},{cell + 2}', 'members': [member]})
        art.update(staticCullingRanges=groups, propsDictionary=[*art['propsDictionary'], *models])
        stage = replace(stage, obstacle_set='Hidden' if modkit else OBSTACLE_SETS[track])
    # The game expects every culling range to hold something.
    for key in ('staticCullingRanges', 'dynamicCullingRanges'):
        art[key] = [group for group in art.get(key, ()) if group['members']]
    stage = replace(stage, art=art)
    # Lighting: from the accent map when there is one, else the cues baked from it for the stock
    # levels (gunkata/data/lighting.json), else the hand-written cues.
    family = FAMILIES.get(track)
    if accents and family:
        cues, source = accent_cues(accents, family, duration), 'the accent map'
    else:
        cues, source = (baked(track, family, duration) if family else None), 'gunkata/data/lighting.json'
    if cues:
        # The map's length is rounded: the last cue ends with this recording.
        cues = tuple(cue if cue[1] <= duration else (cue[0], duration, *cue[2:5], min(cue[5], duration - cue[0]), *cue[6:])
                     for cue in cues if cue[0] < duration - .5)
        wrong = check(cues, duration)
        if wrong:
            raise ValueError('Lighting cues:\n  ' + '\n  '.join(wrong))
        text += f'\n  lighting: {len(cues)} colour cues from {source}'
    else:
        cues = PALETTE_CUES[track]
        text += f'\n  lighting: {len(cues)} hand-written colour cues'
    preview, description = BRIEFINGS[track]
    from .cover import cover_for

    # gunkata/covers/KEY.png when there is one, else a default made from the title and the opening colours.
    cover, made = cover_for(track, SONGS[track][0], stage, phases)
    if made:
        text += f'\n  cover: {made}'
    events = tuple(sorted(set(stage.events) | set(chart.events)))
    enemy_set = MODKIT_ENEMY_SETS.get(track, ENEMY_SETS[track]) if modkit else ENEMY_SETS[track]
    packs = ()
    if modkit:
        from . import packkit

        # Every pack is read and checked by the kit's own reader here: a level never builds with a pack the kit
        # would refuse, or with an enemy set no pack of its own provides.
        try:
            packs = tuple(packkit.resolve(LEVEL_PACKS.get(track, ()), enemy_set, key=track))
        except packkit.PackKitError as error:
            raise ValueError(f'Enemy packs: {error}') from error
        if packs:
            text += '\n  enemy packs: ' + ', '.join(f"{pack['id']} {pack['version']}" + (' (built in)' if pack['builtin'] else '')
                                                    for pack in packs)
    stage = replace(stage, events=events, enemy_set=enemy_set, packs=packs,
                    preview_time=preview, description=description,
                    palette_cues=cues, cover=cover)
    return charts[difficulty].draft(phases), stage, text


# Levels written as modules of gunkata/levels/ (python3 -m gunkata new-level) join the registries above.
from .levels import install as _install_levels  # noqa: E402

_install_levels()
