"""Mona Lisa Overdrive - System Failure (level key `matrix`).

Juno Reactor's highway-chase track, 137 BPM. A journey through three places of a simulated city, the changes on the
song's own: the lobby of a government building (in through the metal detector, a shootout among square marble
columns that chip and shatter, riot police pouring in, suited agents, the elevator doors blown out by a blast in the
shaft); a roof at night among the towers (the helicopter rising beside it with its side gun raking the parapet, the
bullets that come slowly with rings in the air and the player bending back under them, the helicopter going into a
glass tower and the glass rippling, a leap off the roof's edge); and an elevated freeway on the deck of a flatbed
trailer (stalled and wrecked cars that agents land on, a motorcycle weaving through, two pale twins in a white car,
the overpass, two trucks meeting head-on in a fireball), until the world dissolves into falling green code and a
phone booth stands in the lane with its phone ringing.

    python3 -m gunkata pack build matrix
    python3 -m gunkata cinematic "local-scenes/Mona Lisa Overdrive - System Failure.zip" --track matrix \
        --audio "song.m4a" --accents local-scenes/matrix.accents.json

The chart is in `matrix_chart.py`; the places in `matrix_places.py`; what moves in `matrix_stage.py`; the models in
`matrix_models.py` (and the vehicles and figures in `matrix_vehicles.py`); the enemies in `matrix_enemies.py` (the
pack in `matrix/packs/overdrive.enforcers/`). Units are metres and seconds; the player is at z = 3 t.
"""
# Source recording: https://www.youtube.com/watch?v=QQsf8wRiEoc
# (the audio file this was charted to is 285.4 s and starts with the music; no start offset is assumed)
from ..cinematic import Stage
from ..lighting import Family, Look, family_phases, stage_colours
from . import Level
from . import matrix_freeway as F, matrix_models as M, matrix_places as W, matrix_roof as R, matrix_stage as S
from .halo_cues import REPLAY_END
from .matrix_chart import BARS, BPM, OFFSET, SPEED, matrix_chart, places
from .matrix_enemies import PACK_ID, SET
from .matrix_palette import Palette

KEY = 'matrix'
_time = lambda bar, beat=1.0: OFFSET + ((bar - 1) * 4 + beat - 1) * 60.0 / BPM
RING = _time(BARS['phone'], 3)                       # the phone rings in the booth, the player inside it
BLACK = round(RING + .45, 2)
# tools/listen.py with separated drums at 137 BPM, offset 0.151: kick lands 3.6 ms after the grid (middle half within
# 50 ms: sixteenth kicks), by quarter -10.8, +3.8, +3.9, +5.9 ms. Bar lines fall on beat 0: every entry starts a row.

# The base look of each place: (start seconds, Look(main, fog, glow)). Floors, roofs and road take the main colour;
# everything painted keeps its own. Green throughout: the colour of the world inside the machine.
FAMILY = Family(
    acts=((0.0, Look('3E5A48', '2C4436', 'C8FFD2')),          # the lobby: green-grey marble, cold white-green light
          (_time(BARS['drop1']), Look('46624E', '30493A', 'B0FFC0')),     # the shootout: brighter
          (_time(BARS['stop']), Look('3A4A3A', '26342A', 'FFD890')),       # the elevator and the shaft: the blast's amber
          (_time(BARS['roof']), Look('3E6C5A', '33604F', 'B0FFC4')),       # the roof at night: green, lit towers
          (_time(BARS['crash']), Look('46725F', '3C6A58', 'C4FFD2')),      # after the crash: the tower's glow
          (_time(BARS['freeway']), Look('6C8A70', '93B39A', 'E4FFE0')),    # the freeway by day, through green haze
          (_time(BARS['code']), Look('1A3E22', '163A1E', '50FF78')),       # the code: the world goes dark and green
          (BLACK, Look('000000', '000000', '000000'))),                    # the phone rings: black
    accent=Look('A8642A', 'D9823A', 'FFD08A'),                # one bar of fire-orange, as the helicopter hits the tower
    enemy='000000', peak=round(_time(BARS['crash']), 2),
    hits=(round(_time(BARS['drop1']), 2), round(_time(BARS['roof']), 2), round(_time(BARS['freeway']), 2),
          round(_time(BARS['trucks']), 2)))


def plan(chart):
    """When and where the set pieces are, from the chart's own times. One function, so the tests can ask it too."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    z = lambda bar, beat=1.0: t(bar, beat) * SPEED
    where = places(chart)
    quiet = {21, 29, 37, 45}
    return {
        'where': where,
        # The checkpoint's alarm: it trips two beats before the player steps through the detector (8.3), so its
        # lamps flash ahead of him, and the beacons down the hall flash with it on every beat to the desk guard's snare.
        'alarm': tuple(t(BARS['detector'], 1) + k * 60.0 / BPM for k in range(8)),
        # Chips off the arcade's columns on the second beat of every bar of the lobby's fight, and on the fourth too
        # in its last eight bars.
        'chips': tuple(t(bar, beat) for bar in range(BARS['drop1'], BARS['stop']) if bar not in quiet
                       for beat in ((2, 4) if bar >= BARS['climax1'] else (2,))),
        'squad': t(21),
        'casings': ((t(46, 2), -1), (t(48, 3), 1), (t(50, 2), -1), (t(52, 2), 1)),
        'blast': t(BARS['stop']),
        'shaft': (t(55), t(BARS['roof'])),
        'heli': (t(BARS['heli']), tuple(t(bar, beat) for bar in range(66, 80) for beat in (1, 3)), t(BARS['crash']), t(87)),
        'dodge': ((t(80), t(80, 2), t(80, 3)), t(81), t(80, 4)),
        'curtain': (t(BARS['freeway']), z(BARS['freeway']) - 1.2),
        'flatbed': (t(BARS['freeway']) - F.LANDS, chart.duration),   # under the player as the leap lands
        'oncoming': tuple(t(BARS['freeway']) + 2.3 * k + (.6 if k % 3 == 1 else 0) for k in range(31)),
        'flips': ((t(99, 1), -6.0, 1), (t(119, 3), 3.0, 1)),
        'bike': (t(116) - .5, t(119) + 1.0),
        'overtakers': (t(102, 3), t(120, 3), t(124), t(127), t(130, 3)),
        'sky_flip': t(115),
        'twins': (t(BARS['twins']) - 1.0, t(108), t(111, 3)),
        'trucks': t(BARS['trucks']),
        'rain': (t(BARS['code']), chart.duration),
        'ring': RING,
        'black': BLACK,
    }


def world_of(chart, modkit=False):
    """The whole world for a chart: a World (halo_places) holding every model, placement, animated prop and event."""
    p = Palette(modkit)
    what = plan(chart)
    where = what['where']
    world = W.World(p, chart)
    world.decks = []                    # (x0, x1, z0, z1, y): floors above the ground the architecture offers (matrix_places.on_deck)
    # Runners come straight down their column (side_entry=False): keep the dressing off the five metres they run.
    for seconds, row in chart.rows.items():
        for target in row['targets']:
            col, level = (int(v) for v in target['placement'].split(','))
            if level == 0 and col and target['enemySequence'].startswith('__Default') and target['enemyType'] != 'Shield':
                reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}[target['distance']]
                world.spots.extend((col * 3.0, seconds * SPEED + reach + step) for step in (1.5, 3.0, 4.5, 6.0))
    cars = [(x, z) for _, x, z in chart.cars]
    rise, fire, crash, gone = what['heli']
    heli_clear = (rise * SPEED - 6.0, crash * SPEED + 40.0)
    first, phase, leave = what['twins']
    clear = [(-7.6, -1.6, first * SPEED - 22.0, leave * SPEED + 24.0),                  # the twins' car keeps pace in the left lane
             (-7.6, -4.4, (what['trucks'] - 4.0) * SPEED - 18.0, what['trucks'] * SPEED + 45.0)]   # the truck that swerves
    for at, lane, side in what['flips']:
        clear.append((lane - 1.6, lane + 1.6, at * SPEED + 8.0, at * SPEED + 26.0))
    for at, x, zz in chart.leaps:
        side = 1 if x > 0 else -1
        clear.append((min(x, x + side * 4.0) - 1.2, max(x, x + side * 4.0) + 1.2, zz - .5, zz + 7.0))
    W.reserve(world, 13.0, (heli_clear[0] + heli_clear[1]) / 2, 2.0, (heli_clear[1] - heli_clear[0]) / 2)

    # The places.
    squad = what['squad'] * SPEED + 17.0                            # where the riot squad runs across the hall
    rooms = W.lobby(world, where, keep=((squad - .5, squad + 6.5),))
    R.plant(world, where, clear=(heli_clear,))
    W.roof(world, where, clear=(heli_clear,), tower=(S.TOWER_FACE, (crash + .75) * SPEED + S.IMPACT_AHEAD + 5.0))
    F.structures(world, where, cars=cars, clear=clear)
    W.freeway(world, where, cars=cars, clear=clear)
    W.shells(world, where, modkit)
    W.pads(world, where)

    # 1. The lobby.
    S.detector_alarm(world, what['alarm'], where['detector'], where['hall'])
    S.column_fire(world, what['chips'], rooms['columns'])          # the bullets chip the columns and the lift wall
    S.squad_crossing(world, 'MatrixSquad', what['squad'])
    for index, (at, side) in enumerate(what['casings']):
        S.casings(world, f'MatrixCasings{index}', at, side * (M.GALLERY_EDGE + .3), at * SPEED + 10.0)
    for index, (cue, side, z) in enumerate(rooms['lifts']):
        S.lift_doors(world, f'MatrixLift{index}', cue, side, z)
    for index, (appears, x, z, column) in enumerate(rooms['bursts']):
        S.steps_out(world, f'MatrixBurst{index}', appears, x, z, column)
    if rooms['desk'] and chart.desk:
        S.desk_guard(world, chart.desk[0][0], *rooms['desk'])
    S.elevator_blast(world, what['blast'], where['doors'])
    S.shaft(world, *what['shaft'], *where['shaft'])
    # 2. The roof.
    S.code_sky(world, 'MatrixSkyRoof', what['shaft'][1], what['curtain'][0], where['roof'][0] + 10, where['roof'][1])
    S.helicopter(world, rise, fire, crash, gone)
    shots, duck, leaves = what['dodge']
    S.bullet_dodge(world, shots, duck, leaves)
    S.code_curtain(world, 'MatrixCurtain', *what['curtain'])
    # 3. The freeway.
    S.flatbed(world, *what['flatbed'])
    S.code_sky(world, 'MatrixSkyRoad', what['curtain'][0], what['rain'][0], where['freeway'][0] + 12, what['rain'][0] * SPEED + 10,
               high=(13.0, 24.0), half=16.0, inner=5.0)
    for index, at in enumerate(what['oncoming']):
        S.oncoming(world, f'MatrixOncoming{index}', at, (-13.0, -16.2)[index % 2], kind=(index * 5) % 4 if index % 6 else 3)
    for index, (lands, x, zz) in enumerate(chart.leaps):
        S.agent_leap(world, f'MatrixLeap{index}', lands, x, zz)
    # Whoever appears on the bare trailer roof lands there from a leap off a car alongside (the film's move), from
    # the left and the right in turn; soldiers (the Toughs) as soldiers.
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    trailer = 0
    for seconds, row in sorted(chart.rows.items()):
        for target in row['targets']:
            col, level = (int(v) for v in target['placement'].split(','))
            dx, dy, dz = (float(v) for v in target['enemyOffset'].split(',')[:3])
            x, z = col * 3 + dx, seconds * SPEED + reach[target['distance']] + dz
            if (level == 0 and abs(x) < 1.0 and z > where['freeway'][0] and target['enemySequence'].startswith('BeatSpawn')
                    and z < where['code'] + 10):
                S.agent_leap(world, f'MatrixDeckLeap{trailer}', seconds, x, z, side=(-1, 1)[trailer % 2],
                             kind='trooper' if target['enemyType'] == 'Tough' else 'agent')
                trailer += 1
    for index, (at, lane, side) in enumerate(what['flips']):
        S.car_flip(world, f'MatrixFlip{index}', at, lane, side=-side if lane < 0 else side)
    S.motorcycle(world, 'MatrixBike', *what['bike'])
    for index, at in enumerate(what['overtakers']):
        S.overtaker(world, f'MatrixOvertaker{index}', at, S.TWINS_LANE, paint=(p.steel, p.black, p.white, p.red, p.steel)[index])
    S.sky_flip(world, 'MatrixSkyFlip', what['sky_flip'])
    S.twins(world, 'MatrixTwins', first, phase, leave)
    S.head_on(world, 'MatrixTrucks', what['trucks'], end=chart.duration)
    S.code_rain(world, 'MatrixCodeRain', *what['rain'])
    S.phone_rings(world, what['ring'], where['phone'])
    S.blackout(world, what['black'], chart.duration)
    return world


def build(duration, modkit=False):
    """(chart, phases, stage) for song_scene."""
    chart = matrix_chart(duration)
    phases = family_phases(FAMILY, duration)
    colors, lighting = stage_colours(FAMILY, phases)
    world = world_of(chart, modkit)
    stage = Stage(colors=colors, art=world.art(), events=tuple(sorted(world.events)), lighting=lighting, enemy_color=FAMILY.enemy,
                  geometry=W.ground(duration, places(chart)), obstacle_set='Hidden' if modkit else 'Rocks')
    return chart, phases, stage


LEVEL = Level(
    key=KEY,
    title='Mona Lisa Overdrive - System Failure',
    version='2.0.1',
    artist='Juno Reactor',
    builder=build,
    enemy_set='Normal',                             # the --stock build: the game's suited henchmen
    modkit_enemy_set=SET,                           # the Gunkata build: the set the pack below provides
    packs=(f'{KEY}/packs/{PACK_ID}',),
    downbeat=0,
    ends=round(RING + 1.6, 2),                      # the phone rings, black; the song goes on for 40 s more and is cut
    briefing=(142, 'A government lobby, a rooftop among night towers, and a freeway chase on a trailer deck, until the world dissolves into falling code.'),
    family=FAMILY,
    # No perch_style or shell_style: the level stands its own pads and shells, a style to each place (matrix_places).
    checks_allow=(('cover', 'MatrixDodge*', 'the bullet dodge: a lattice of slowed bullets and ripple rings fills the bar, seen through on purpose'),
                  ('detached', 'MatrixCodeBlock*', 'the dissolving buildings are columns of separate glyphs: each stands alone on purpose'),
                  ('detached', 'MatrixCodeRoad*', 'the dissolving road is drawn in separate glyphs on purpose'),
                  ('rides', 'MatrixCodeRain*', 'the code rain falls round the player as the world dissolves: what is left of it stands in the rain'),
                  ('rides', 'MatrixFlatbed*', 'the trailer is under the player as the leap off the roof lands, so its guards of bar 96 appear on it: its back end overlaps the last metre of the roof for half a second')) +
    tuple(('replay', pattern, REPLAY_END + why) for pattern, why in (
        ('MatrixChips*', 'marble chips lying at the foot of a column, off the lane'),
        ('MatrixCasings*', 'spent brass lying on the floor under the mezzanine'),
        ('MatrixLift*', 'the lift doors shut again behind the soldier on an event of their own (as they began)'),
        ('MatrixElevatorBlast/*', 'the blown elevator leaves lying beside the lane'),
        ('MatrixRoof*Door*', 'a door in a wall beside the lane, shut again behind its runner on an event of its own'),
        ('MatrixTrucks/*', 'trailer panels lying round the wreck, off the lane'),
    ))
    # Not a check_world finding, so not listed above: on the freeway the trailer's roof is left bare on purpose (the
    # owner: "riding on top of a truck was kind of cool"), so tools/check_staging.py counts the guards who run down it,
    # and the enemies who land on it or stand on the car roofs beside it, as appearing "out of nothing" (about 60
    # enemies, 0.27 of the level) and the freeway's two spans as "lonely". The bare roof is the set piece; the trailer
    # enemies are staged by leaps off the cars alongside (trailer leaps in world_of).
)
