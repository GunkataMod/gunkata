"""Clash - Sunken City (level key `rapture`).

Caravan Palace's "Clash", 127 BPM, electro swing played straight. A journey through a sunken art-deco city of
1960, in three places, the changes on the song's section changes:

1. The descent and arrival: a lighthouse hall whose lamps come on with the first hit, the founder's bronze bust
   over the arch and its banner; a glass gallery down past a bronze giant holding up a banner while a bathysphere
   sinks on its cable beside it; on the first drop the city's towers light up round the gallery, neon and all, glass
   tubes link them overhead and a whale overtakes; in the horns-alone bars the bathysphere comes down into its dock
   across the lane, its door swings open and the player walks through it.
2. The halls: the welcome hall with its banners and a neon sign that stutters and dies when the drums stop; the
   leaking arcade (shops, the clown vending machines, a security turret ticking on the wall, citizens stepping out
   of shop doors) and a glass tunnel with water sheeting down its panes; the theatre (the stage, grand staircases,
   plaster figures frozen on plinths) for the drumless break; the promenade where the diving-suit guardian walks
   with the small girl, turns on the player in the kick-out bar (its portholes go red) and charges on the drop,
   its drill thrust across the lane to be ducked; a glass tunnel that cracks and floods behind the player.
3. The heart of the city: the founder's office (the desk, the bust, the golf clubs, the wall of pinned
   photographs, a window on the sea) for the breakdown; the core chamber under the glass dome, where on the last
   drop a giant like a statue come alive rises out of the pit beside the lane, wreathed in the core's lightning;
   the dome cracks across in the loudest bars, the sea pours in, and on the last big kick it comes down and the
   picture goes to black.

    python3 -m gunkata pack build rapture
    python3 -m gunkata cinematic "local-scenes/Clash - Sunken City.zip" --track rapture --audio "song.m4a" \\
        --accents local-scenes/rapture.accents.json

The chart is in `rapture_chart.py`; the frame (World, ground, shells, platforms) in `rapture_places.py`; the
places in `rapture_world.py`; what moves in `rapture_stage.py`; the models in `rapture_models.py`,
`rapture_interiors.py`, `rapture_guardian.py`, `rapture_heart.py` and `rapture_crowd.py`; the enemies in
`rapture_enemies.py` (the pack in `rapture/packs/sunkencity.revellers/`). Units are metres and seconds; the player
is at z = 3 t.
"""
# Source recording: https://www.youtube.com/watch?v=yebo5ILBMC0
# (the audio file this was charted to is 254.0 s and starts with the music; no start offset is assumed)
from ..cinematic import Stage
from ..lighting import Family, Look, family_phases, stage_colours
from . import Level
from . import rapture_corefit as FC, rapture_galleryfit as FG, rapture_hallfit as FH
from . import rapture_places as L, rapture_stage as S, rapture_world as W
from .rapture_chart import BARS, BPM, OFFSET, SPEED, places, rapture_chart
from .rapture_enemies import PACK_ID, SET
from .rapture_palette import Palette

KEY = 'rapture'
_time = lambda bar, beat=1.0: OFFSET + ((bar - 1) * 4 + beat - 1) * 60.0 / BPM
LAST = _time(BARS['last'])                               # the last big kick: the sea comes down, black
BLACK = round(LAST + .45, 2)
ENDS = round(LAST + 2.2, 2)                              # black as the sea comes down; the song's last half minute is not played

# The base look of each place: (start seconds, Look(main, fog, glow)). Plaster and marble take the main colour;
# everything painted keeps its own. Every main and fog reads as a colour in the headset (value 0.8 or less,
# saturation 0.4 or more) and stays clear of black when the kick is out and the look dims, so the black enemies read
# (docs/worlds.md, "Colours that read in the headset"): the core chamber and the giant's acts are lifted for that.
FAMILY = Family(
    acts=((0.0, Look('6E5A3E', '4A3A22', 'FFD08A')),                      # the lighthouse: warm lamplight on bronze
          (_time(BARS['dive']), Look('245A62', '124450', '7AF0E0')),        # the dive: deep teal water
          (_time(BARS['reveal']), Look('2E6E74', '17505C', 'A8FFF0')),      # the city's lights: brighter teal
          (_time(BARS['step']), Look('7A6A44', '1E4A44', 'FFD890')),        # the welcome hall: warm under teal
          (_time(BARS['arcade']), Look('3E5478', '243844', 'FF8AC8')),      # the arcade: neon pink
          (_time(BARS['theatre']), Look('6A3A3A', '4A1E2A', 'FFD070')),     # the theatre: velvet and gold
          (_time(BARS['guardian']), Look('3A6A56', '1C403A', 'FFE070')),    # the promenade: green-teal, amber
          (_time(BARS['office']), Look('5A4632', '3E2C16', 'FFB860')),      # the office: lamplight on wood
          (_time(BARS['core']), Look('34628A', '1C4060', '9AE8FF')),        # the core chamber: blue-white
          (_time(BARS['giant_rises']), Look('3C6A92', '22446A', 'B8F4FF')),  # the giant: electric
          (_time(BARS['dome']), Look('2A6470', '154654', 'C8FFF6')),         # the dome breaks: the sea's light
          (BLACK, Look('000000', '000000', '000000'))),                     # the sea comes down: black
    accent=Look('E8FFFF', 'D8FFF8', 'FFFFFF'),                            # one bar of white, as the giant rises
    enemy='000000', peak=round(_time(BARS['giant_rises']), 2),
    hits=(round(_time(BARS['reveal']), 2), round(_time(BARS['welcome']), 2), round(_time(BARS['charge']), 2),
          round(_time(BARS['climax']), 2)))


def plan(chart):
    """When and where the set pieces are, from the chart's own times. One function, so the tests can ask it too."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    where = places(chart)
    drill = chart.drill[0]
    return {
        'where': where,
        'lamps': t(BARS['hit']),
        'sinks': t(9) - 1.0,                                       # the bathysphere sinks past as the giant comes up
        'statue': t(11) * SPEED + 14.0,                            # the bronze giant, right of the gallery
        'lights': t(BARS['reveal']),                               # the city's lights come on
        'whale': t(BARS['whale']) - 1.0,
        'schools': ((t(21), 11.0, 1), (t(29), 12.5, -1), (t(13), 10.5, -1)),
        'dock': (where['dock'], t(35), t(36, 4)),                  # (z, lands, door opens)
        'sign': (where['welcome'][1] - 6.0, t(45), [t(47, 2), t(49, 3.5)], t(BARS['stop1']), t(BARS['arcade'])),
        'turret': (-(L.HALL - .3), where['arcade'][0] + 18.0),
        'curtains': (t(BARS['theatre']), t(66)),                  # the curtains part as the drums stop, and on the tune's rise
        'guardian': (drill * SPEED + .5, t(73), t(BARS['turns']), t(BARS['charge']), drill + 2.0),
        'flood': (t(83), [t(83, 1.5), t(83, 2.5), t(83, 3.5), t(84, 1.5), t(84, 2.5)], [t(84, 1.5), t(84, 2.5), t(84, 3.5)], t(BARS['office'])),
        'giant': (t(96), t(BARS['giant_rises']), LAST + 3.0, [t(bar) for bar in (101, 103, 105, 107, 109)],
                  [t(bar, beat) for bar in range(113, 121) for beat in (1, 3)], t(BARS['climax'])),
        'dome': ([t(bar, beat) for bar in range(117, 121) for beat in (1, 3)],
                 ((t(119), -12.0, 2.0), (t(119, 3), 12.5, 2.0), (t(120), -6.5, 1.5), (t(120, 3), 7.0, 1.5)), LAST),
        'black': BLACK,
    }


def world_of(chart, modkit=False):
    """The whole world for a chart: a rapture_places.World holding every model, placement, animated prop and event."""
    p = Palette(modkit)
    what = plan(chart)
    where = what['where']
    world = L.World(p, chart)
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    z_bar = what['guardian'][0]

    # The places.
    W.lighthouse(world, where)
    W.galleries(world, where)
    W.dive(world, where, what['statue'])
    ribs = where['dive'][0] + 2.0                         # the gallery's ribs stand every 8 m from here: cross between two
    whale_z = ribs + 8.0 * round((what['whale'] * SPEED + 40.0 - ribs) / 8.0) + 4.0
    staged = W.city(world, where, lit_now=60.0, whale_z=whale_z)
    W.dock(world, where)
    stages = tuple((where['theatre'][0] + dz - 7.0, where['theatre'][0] + dz + 7.0, side) for side, dz in W.STAGES)
    W.halls(world, where, keep=((z_bar - 8, z_bar + 3, 1),) + stages)
    W.arcade(world, where, doors=chart.doors)
    W.theatre(world, where)
    W.promenade(world, where, z_bar)
    W.fittings(world, where)
    W.office(world, where)
    W.chamber(world, where)
    # The architecture enemies stand on and come out of, place by place (each module registers its decks).
    for fitting in (FG, FH, FC):
        fitting.fit(world, where, chart, what)
    L.shells(world, where, modkit)
    L.pads(world, where)

    # 1. The descent and arrival.
    a, b = where['lighthouse']
    S.lighthouse_lights(world, what['lamps'], a, b, W.LIGHTHOUSE_HALF)
    S.bathysphere_sinks(world, what['sinks'])
    S.bubbles(world, where['dive'][0], where['city'][1])
    for index, (at, y, side) in enumerate(what['schools']):
        S.school(world, f'RaptureSchool{index}', at, y, side)
    S.city_lights(world, staged, what['lights'], chart.unit)
    S.whale_crossing(world, what['whale'], whale_z)
    S.tube_trains(world, *where['city'], [(where['city'][0] + dz, 16.0 + k * 2) for k, dz in enumerate((24.0, 60.0, 88.0))])
    S.bathysphere_docks(world, *what['dock'])
    # 2. The halls.
    a, b = where['welcome']
    S.lighthouse_lights(world, t(BARS['welcome']), a, a + 48.0, L.HALL, name='RaptureWelcomeLamps', y=6.2)
    S.welcome_sign(world, *what['sign'])
    S.security_cameras(world, [(1, where['welcome'][0] + 28.0), (-1, where['welcome'][0] + 60.0), (1, where['arcade'][0] + 22.0),
                               (-1, where['guardian'][0] + 30.0), (1, where['guardian'][0] + 50.0)], None)
    for index, (appears, x, z) in enumerate(chart.hatches):
        S.ceiling_hatch(world, index, appears, x, z)
    for index, (appears, x, z) in enumerate(chart.doors):
        S.shop_door(world, index, appears, x, z)
    tx, tz = what['turret']
    S.turret_ticks(world, tx, tz, [t(bar, beat) for bar in range(53, 61) for beat in (1, 2, 3, 4)], t(53) - .1)
    S.water_sheets(world, *where['tunnel'], t(BARS['theatre']))
    a = where['theatre'][0]
    for index, ((side, dz), opens) in enumerate(zip(W.STAGES, what['curtains'])):
        S.stage_show(world, f'RaptureStageShow{index}', side, L.HALL + 1.4, a + dz, 28, opens)
    S.guardian_charge(world, *what['guardian'])
    cracks_at, cracks, jets, surge = what['flood']
    S.flood(world, *where['flood'], cracks, jets, surge)
    # 3. The heart.
    for index, dz in enumerate(W.CORES):
        z = where['core'][0] + dz
        beats = [chart.time(beat) for beat in range(int(chart.beat_at(max(0, (z - 40) / SPEED))), int(chart.beat_at(min(z / SPEED, LAST))))
                 if chart.time(beat) * SPEED > z - 40]
        if beats:
            S.core_arcs(world, W.CORE_X, z, beats, index)
    start, rises, end, raises, bolts, hand_up = what['giant']
    flares = [t(bar) for bar in range(BARS['giant_rises'] + 2, BARS['last'])]
    S.boss_ahead(world, start, rises, where['boss'], end, flares, sorted(raises + bolts), hand_up, black=what['black'])
    S.coil_flares(world, sorted(raises + bolts[::2]))
    cracks, torrents, burst = what['dome']
    S.dome_breaks(world, cracks, torrents, burst, ENDS, where['window'], what['black'])
    S.blackout(world, what['black'], ENDS)
    return world


def build(duration, modkit=False):
    """(chart, phases, stage) for song_scene."""
    chart = rapture_chart(duration)
    phases = family_phases(FAMILY, duration)
    colors, lighting = stage_colours(FAMILY, phases)
    world = world_of(chart, modkit)
    stage = Stage(colors=colors, art=world.art(), events=tuple(sorted(world.events)), lighting=lighting, enemy_color=FAMILY.enemy,
                  geometry=L.ground(duration, places(chart)), obstacle_set='Hidden' if modkit else 'Rocks')
    return chart, phases, stage


LEVEL = Level(
    key=KEY,
    title='Clash - Sunken City',
    version='1.0.0',
    artist='Caravan Palace',
    builder=build,
    enemy_set='Normal',                             # the --stock build: the game's own enemies
    modkit_enemy_set=SET,                           # the Gunkata build: the set the pack below provides
    packs=(f'{KEY}/packs/{PACK_ID}',),
    downbeat=0,
    ends=ENDS,
    briefing=(34, 'Down past a bronze giant into a sunken art-deco city: neon halls, a diving-suit guardian, and a giant rising from the core as the dome gives way.'),
    family=FAMILY,
    # No perch_style or shell_style: the level stands its own platforms and shells, a style to each place.
    checks_allow=(('rides', 'RaptureBlackout*', 'the black box round the eye at the end: the player is inside it, in the dark'),),
)
