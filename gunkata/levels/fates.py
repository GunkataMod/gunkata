"""Duel of the Fates - Fall to Darkness (level key `fates`).

Apashe's "Duel Of The Fates", 147 BPM: dubstep with an orchestra and a choir. A journey through three places, one
to each movement of the song: the reactor (a corridor of red laser gates, then a catwalk over the bottomless
generator shaft, where the destroyers come rolling in on the first drop); the sea city (a glass gallery between
glowing domes on the sea floor, where in the hush a great fish passes and on the hit the sea monster takes it);
and the lava works (a causeway through rivers of lava, where a gantry goes down on the loudest drop and the control
tower falls on the last, its rank of droids folding up where they stand). On the last kick the black helmet seals
round the player and the picture goes to black.

    python3 -m gunkata pack build fates
    python3 -m gunkata cinematic "local-scenes/Duel of the Fates - Fall to Darkness.zip" --track fates \\
        --audio "song.m4a" --accents local-scenes/fates.accents.json

The chart is in `fates_chart.py`; the frame (world, ground, shells, platforms) in `fates_places.py`; the places
and their set pieces in `fates_reactor.py`, `fates_sea.py` and `fates_lava.py`; the rank of droids in
`fates_crowd.py`; the helmet in `fates_finale.py`; the enemies in `fates_enemies.py` (the pack in
`fates/packs/duelfates.automatons/`). Units are metres and seconds; the player is at z = 3 t.
"""
# Source recording: https://www.youtube.com/watch?v=5JwMLB3aJu0
# (the audio file this was charted to is 202.5 s and starts with the music; no start offset is assumed)
import os

from ..cinematic import Stage
from ..lighting import Family, Look, family_phases, stage_colours
from . import Level
from . import fates_crowd as K, fates_facility as M, fates_finale as F, fates_lava as A, fates_places as L, fates_reactor as R, fates_sea as S
from .fates_chart import BARS, BPM, OFFSET, SPEED, fates_chart, places
from .fates_enemies import PACK_ID, SET
from .fates_palette import Palette

KEY = 'fates'
_time = lambda bar, beat=1.0: OFFSET + ((bar - 1) * 4 + beat - 1) * 60.0 / BPM
SEAL = _time(BARS['seal'])                               # the last kick: the helmet shuts and the picture goes black
ENDS = round(SEAL + 1.9, 2)                              # sealed in and black: the recording's last seconds are not played
# tools/listen.py with separated drums: kick lands -0.9 ms after the grid (middle half within 29.9 ms), by quarter
# -7.4, -0.1, -0.9, +2.7 ms. Bar lines fall on beat 0: every entry starts a row.

# The base look of each place: (start seconds, Look(main, fog, glow)).
FAMILY = Family(
    acts=((0.0, Look('4A505E', '2A2F3C', 'FF8A70')),            # the laser gates: gunmetal, red light
          (_time(17), Look('3E4C5E', '24364A', 'A6FFE0')),       # the generator shaft: steel blue, the columns' pale green
          (_time(48), Look('3A8AA0', '2A6E8E', '9AF6FF')),       # the sea city: teal water, lit
          (_time(62), Look('245468', '1C3E58', '5AD8FF')),       # the hush: deeper
          (_time(65), Look('3A7E96', '26688A', '9AF4FF')),       # the monster
          (_time(85), Look('A04A26', 'C25A26', 'FFC870')),       # the lava works: lit orange from below
          (_time(109), Look('B0482A', 'D06028', 'FFD890')),      # the last drop: everything burning
          (_time(115), Look('4A2016', '7A2A14', 'FF7040')),      # the light begins to go
          (_time(117), Look('3A1612', 'A0381C', 'FF5A3A')),      # the helmet: dark ground, the sky still burning behind it
          (round(SEAL, 2), Look('000000', '000000', '000000'))),     # sealed in: black
    accent=Look('FFF2E8', 'FFE6D6', 'FFFFFF'),                  # one bar of white-out, on the loudest drop
    enemy='000000', peak=round(_time(85), 2), hits=(round(_time(29), 2), round(_time(65), 2), round(_time(109), 2)))


def plan(chart):
    """When and where the set pieces are, from the chart's own times. One function, so the tests can ask it too."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    where = places(chart)
    return {
        'where': where,
        'door': (where['door'], t(BARS['stop'] - 3, 3)),            # the blast door parts in the build, before the guards beyond it appear
        'hatch': (where['hatch'], t(BARS['hatch'] - 1, 1)),         # the dock hatch rolls open in the empty bar
        'hunt': (t(BARS['hush']), t(BARS['monster'])),              # the fish comes in the hush; the monster bites on the hit
        'schools': ((t(51), 8.5, 1), (t(58), 7.5, -1), (t(70), 8.0, 1), (t(74), 7.0, -1), (t(78), 8.5, -1)),
        'gantry': (t(BARS['lava']), 1, t(BARS['lava']) * SPEED + 12.0),   # goes down on the drop, right of the lane
        'gantry2': (t(113), 1, t(113) * SPEED + 14.0),                    # and another, in the last drop's second phrase
        'rafts': ((t(89), 1, 0), (t(95), -1, 2), (t(101), 1, 1), (t(104), -1, 2)),
        'tower': (t(BARS['last']), -1, t(BARS['last']) * SPEED + 17.0),   # falls on the last drop, left of the lane, ahead
        'rank': (t(BARS['last']) * SPEED + 5.0, t(BARS['last']) * SPEED + 24.0),
        'helmet': (t(BARS['helmet']), SEAL, SEAL * SPEED),
    }


def world_of(chart, modkit=False):
    """The whole world for a chart: a fates_places.World holding every model, placement, animated prop and event."""
    p = Palette(modkit)
    what = plan(chart)
    where = what['where']
    world = L.World(p, chart)
    world.ends = ENDS                 # nothing may still be moving when the level ends (replay-safe)
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))

    # Keep the dressing clear of the rank of droids and of the set pieces beside the lane.
    rank_from, rank_to = what['rank']
    spots = K.rank_spots(world, rank_from, rank_to, side=what['tower'][1])
    world.spots += spots
    _, gantry_side, gantry_z = what['gantry']
    _, tower_side, tower_z = what['tower']
    fish_from, bite = what['hunt']
    _, side2, z2 = what['gantry2']
    keep = ((gantry_z - 8, gantry_z + 8, gantry_side), (tower_z - 8, tower_z + 8, tower_side), (z2 - 8, z2 + 8, side2),
            (t(102) * SPEED + 12.0, t(108) * SPEED + 34, 1))       # the barge, from 4 m behind its stern as it breaks away

    # The places.
    R.corridor(world, where, chart.unit)
    R.shaft(world, where)
    R.tier_catwalks(world, where)
    # The city outside the glass on the right stays open while the hunt passes it: from the fish's tail as it comes
    # up from behind to where the giant sinks away (its reach after the bite).
    hunt_clear = ((fish_from * SPEED - 18, bite * SPEED + 46, 1),)
    S.gallery(world, where, keep_clear=hunt_clear)
    S.terraces(world, where, keep_clear=hunt_clear)
    # The Mustafar facility round the chart (fates_facility): its blocks, walkways, towers and pipe runs carry the
    # droids and stage their arrivals; what it covers is kept clear of the works' dressing, fountains and booms.
    built = M.facility(world, where, keep, rank=(rank_from, rank_to), overhead_until=what['helmet'][2] - 34.0)
    world.aprons = built
    covered = lambda x, z, margin=2.0: any(a - margin < z < b + margin and side * x > 0 and inner - margin < abs(x) < outer + margin
                                           for a, b, side, inner, outer in built)
    A.works(world, where, keep_clear=keep + tuple((a - 4, b, side) for a, b, side, inner, outer in built if outer > 8))
    M.landmarks(world, where, rank=(rank_from, rank_to), helmet=what['helmet'][2])
    L.shells(world, where, modkit, beat=60.0 / BPM)
    L.pads(world, where)
    L.ledges(world, where)
    A.piers(world, where)

    # 1. The reactor: the destroyers roll in, the blast door parts.
    # The columns of light pulse on the kick while the player is near each, from the shaft's first bar to the stop.
    shaft_from, shaft_to = where['shaft']
    index, z = 0, shaft_from + 10.0
    while z < shaft_to - 4:
        side = -1 if index % 2 == 0 else 1
        near = [chart.time(beat) for beat in range(int(chart.bar(BARS['shaft'])), int(chart.bar(BARS['stop'])))
                if z - 22.0 < chart.time(beat) * SPEED < z + 4.0 and beat % 2 == 0]
        if near:
            R.column_pulses(world, f'FatesPulse{index}', side * 9.6, z, near)
        index += 1
        z += 12.0
    for index, (bar, side) in enumerate(((19, 1), (27, -1), (42, 1))):     # squads crossing far below
        at = t(bar)
        z = at * SPEED + 12.0
        z = shaft_from + 12.0 + 12.0 * round((z - shaft_from - 12.0) / 12.0) + 2.0       # on a deep crossing
        R.deep_patrol(world, f'FatesPatrol{index}', at, z, side=side)
    for index, (bar, side) in enumerate(((21, -1), (36, 1))):
        at = t(bar)                                     # level with the catwalk ten to fourteen metres ahead
        R.cargo_lift(world, f'FatesCargo{index}', at - 2.6, side, at * SPEED + 14.0)
    for index, (appears, x, z) in enumerate(chart.rolls):
        R.roll_in(world, index, appears, x, z)
    R.blast_door(world, 'FatesBlastDoor', what['door'][0], what['door'][1])
    world.put(world.model('FatesRoundPit', R._round_pit), -12.2, what['door'][0] - 22.0)     # the round pit the catwalk skirts

    # 2. The sea city: lifts, schools of fish, the hunt, the hatch.
    for index, (appears, x, z) in enumerate(chart.lifts):
        S.lift(world, index, appears, x, z)
    for index, (at, y, side) in enumerate(what['schools']):
        S.school(world, f'FatesSchool{index}', at, y, side)
    S.hunt(world, fish_from, bite)
    for index, (bar, side) in enumerate(((54, 1), (76, -1))):
        S.submersible(world, f'FatesSub{index}', t(bar), side)
    for index, (bar, side, bars) in enumerate(((49, 1, 4), (73, -1, 4), (69, 1, 3))):
        hits = [chart.time(beat) for beat in range(int(chart.bar(bar)), int(chart.bar(bar + bars)), 2)]
        S.shoal(world, f'FatesShoal{index}', t(bar) - 1.0, hits, side)
    S.dock_hatch(world, 'FatesDockHatch', *what['hatch'])

    # 3. The lava works: the gantry, the rafts, the cranes, the tower and its rank.
    lava_from = where['lava'][0]
    A.ash_sky(world, 'FatesAsh', lava_from / SPEED - 1.0, t(117), [t(bar, 2) for bar in (86, 90, 94, 98, 102, 106, 110, 114)])
    for index, (dz, side) in enumerate(((40.0, -1), (96.0, 1), (150.0, -1))):
        z = lava_from + dz
        world.side(world.model('FatesCone', A._cone), side, 30.0, z)
        # It erupts on the downbeats while it is beside and ahead of the player (within the draw depth).
        beats = [chart.time(beat) for beat in range(0, int(chart.beat_at(SEAL)), 4)]
        bursts = [b for b in beats if 6.0 < z - b * SPEED < 30.0][::2][:3]
        A.eruption(world, f'FatesEruption{index}', side * 30.0, z, 26.0, bursts)
    for index, (bar, side) in enumerate(((87, -1), (97, 1), (103, -1))):
        at = t(bar)
        if covered(side * 8.8, at * SPEED + 14.0, margin=1.5):           # a block of the facility stands there
            continue
        A.dipping_boom(world, f'FatesDip{index}', at - 1.0, side, at * SPEED + 14.0, [t(bar, 1), t(bar + 2, 1)])
    world.side(world.model('FatesShieldPlatform', A._shield_platform), 1, 12.0, lava_from + 64.0)
    world.side(world.model('FatesShieldPlatform', A._shield_platform), -1, 12.0, lava_from + 124.0)
    A.embers(world, t(113) * SPEED, SEAL * SPEED + 8, every=5.0, prefix='FatesStorm', out=6.8, both=True,
             stop=ENDS)   # the build to the helmet
    A.collapse(world, 'FatesGantryFalls', what['gantry'][0], gantry_side, gantry_z)
    A.collapse(world, 'FatesGantryFallsAgain', what['gantry2'][0], side2, z2)
    # The river moves the whole way; fountains burst beside the lane on the drops' downbeats; skimmers cross.
    at = t(85) - 1.0
    while at < t(116):
        for side in (-1, 1):
            A.flow(world, f'FatesFlow{int(at * 10)}{"L" if side < 0 else "R"}', at, side, at * SPEED, stop=ENDS)
        at += 12.0
    index = 0
    for first, last in ((85, 91), (93, 99), (109, 115)):                  # two to every bar pair of the drops, side to side
        for bar in range(first, last + 1, 2):
            for beat, side in ((1, -1 if bar % 4 == 1 else 1), (3, 1 if bar % 4 == 1 else -1)):
                at = t(bar, beat)
                if covered(side * 6.5, at * SPEED + 10.0):          # a building stands there: burst on the other side
                    side = -side
                if covered(side * 6.5, at * SPEED + 10.0):
                    continue
                A.fountain(world, f'FatesFountain{index}', at, side, at * SPEED + 10.0)
                index += 1
    for index, (bar, side) in enumerate(((91, -1), (100, 1), (106, -1))):
        A.skimmer(world, f'FatesSkimmer{index}', t(bar), side)
    # The breakaway: the arm's platform rides the river on the right from bar 101 and goes over the fall on the stop.
    lip_z, lip = A.breakaway(world, 'FatesBreakaway', t(102), t(108), 1, level_at=t(106, 3))
    world.models[lip.name] = lip
    world.put(lip.name, 0, lip_z)
    for index, (at, side, cargo) in enumerate(what['rafts']):
        A.raft(world, f'FatesRaft{index}', at, side, cargo=cargo)
    for index, (appears, x, z) in enumerate(chart.drops):
        A.crane(world, index, appears, x, z)
    at = what['tower'][0]
    A.tower_falls(world, 'FatesTowerFalls', at, tower_side, tower_z)
    K.rank(world, 'FatesRank', at, spots, K.drum_beats(chart, at, at + 6.0))
    world.put(world.model('FatesRankPier', lambda node, p: node.shape(p.black).box((tower_side * 7.6, -.05, 0), (3.2, .3, rank_to - rank_from + 3.0))), 0, (rank_from + rank_to) / 2)

    # 4. The helmet.
    start, seal, z_face = what['helmet']
    F.helmet(world, seal, start, z_face)
    return world


def build(duration, modkit=False):
    """(chart, phases, stage) for song_scene."""
    if os.environ.get('GUNKATA_FATES_REWORK'):
        from .fates_rework import build as rework
        return rework(duration, modkit)
    chart = fates_chart(duration)
    phases = family_phases(FAMILY, duration)
    colors, lighting = stage_colours(FAMILY, phases)
    world = world_of(chart, modkit)
    stage = Stage(colors=colors, art=world.art(), events=tuple(sorted(world.events)), lighting=lighting, enemy_color=FAMILY.enemy,
                  geometry=L.ground(duration, places(chart)), obstacle_set='Hidden' if modkit else 'Rocks')
    return chart, phases, stage


LEVEL = Level(
    key=KEY,
    title='Duel of the Fates - Fall to Darkness',
    version='2.0.1',
    artist='Apashe',
    builder=build,
    enemy_set='Robots',                             # the --stock build: the game's robots
    modkit_enemy_set=SET,                           # the Gunkata build: the set the pack below provides
    packs=(f'{KEY}/packs/{PACK_ID}',),
    downbeat=0,
    ends=ENDS,                      # sealed in and black: the recording's last seconds are not played
    # the description the game's menu and the library show: the owner's note on Jedi mode (2026-12-02) after the journey
    briefing=(137, 'A reactor of laser gates, a city under the sea, a works over rivers of lava, and the helmet at the end. '
                   'To play it in Jedi mode: turn on Brawler, pick the Laser Sword, and turn on Deflector.'),
    family=FAMILY,
    checks_allow=(('replay', 'FatesHelmetDark/*', 'the black lining that seals the player in at the end: it is still closed '
                   'when the level ends, so a replay shows it in the lane for the 4 s before the seal (putting it back would '
                   'flash the world in the last frame)'),),
    # No perch_style or shell_style: the level stands its own platforms and shells, a style to each place.
)
