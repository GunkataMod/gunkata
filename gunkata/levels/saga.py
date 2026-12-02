"""Main Theme - Rebel Run (level key `saga`).

Waves Grey's EDM remix of the space-opera main theme, 128 BPM. A journey through three places, the changes on the
song's section changes: a desert under two suns (a moisture farm, an ore-crawler grinding along beside the lane, a
spaceport street) to the end of the first drop; through a docking bay onto an ice world (trench lines, snow speeders,
a four-legged walker that steps across the lane and over the player, the shield generator that goes up on the last
kick of the second drop); and, carried by its blast, onto a forest moon of giant trees (a speeder-bike chase between
the trunks, the small furry folk crushing a scout walker with their logs and dropping rocks from gliders, the
pillboxes, and the bunker that blows; on the last kick the battle station hanging huge overhead goes in stages, a
white core, a ring of fire sweeping past, fighters home in a V; then black as the last hit rings away).

    python3 -m gunkata pack build saga
    python3 -m gunkata cinematic "local-scenes/Main Theme - Rebel Run.zip" --track saga --audio "song.m4a" \
        --accents local-scenes/saga.accents.json

The chart is in `saga_chart.py`; the places in `saga_world.py`; what moves in `saga_stage.py`; the sky in
`saga_sky.py`; the models in `saga_models.py`; the enemies in `saga_enemies.py` (the pack in
`saga/packs/maintheme.imperials/`). Units are metres and seconds; the player is at z = 3 t.
"""
# Source recording: https://www.youtube.com/watch?v=E38UQ-YhKYI
# (the audio file this was charted to is 196.9 s and starts with the music; no start offset is assumed)
from ..cinematic import Stage
from ..lighting import Family, Look, family_phases, stage_colours
from . import Level
from . import saga_sky as Y, saga_stage as S, saga_works as K, saga_world as W
from .halo_cues import REPLAY_END
from .saga_chart import BARS, BPM, OFFSET, SPEED, places, saga_chart
from .saga_enemies import PACK_ID, SET
from .saga_palette import Palette

KEY = 'saga'
_time = lambda bar, beat=1.0: OFFSET + ((bar - 1) * 4 + beat - 1) * 60.0 / BPM
LAST_HIT = _time(BARS['end'])                            # the last kick of the song: both hands, the player's last action
BEAT = 60.0 / BPM
# The ending, beat by beat after the last kick (189.4 s). The music leaves one bar of the last hit ringing away
# (bar 103, -12 dB) before it is gone (bar 104, -33 dB): the station's end fills that bar, and the black comes as
# the ring-out dies.
IGNITES = round(LAST_HIT + BEAT, 3)                      # a beat of stillness on the last hit, then a pin-prick of white
RING = round(IGNITES + .5, 3)                            # the core has swallowed it: the fireball, the flat ring spreads
WAVE = round(RING + .5, 3)                               # the ring sweeps out over the player, fragments rain past
FADES = round(WAVE + 1.0, 3)                             # the fireball sinks to a glow
VICTORY = round(WAVE + .9, 3)                            # fighters in a V overhead, level with the player; fireworks
BLACK = round(_time(BARS['end'] + 2), 2)                 # bar 104: the ring-out is gone, the screen goes black
ENDS = round(BLACK + 1.2, 2)                             # the level ends in the black; the song's silent tail is not played
DARK = BLACK + .5                                        # the black box is shut round the eye: props go back to rest unseen
# tools/listen.py with separated drums: kick lands -0.9 ms after the grid (middle half within 13.5 ms), by quarter
# -6, -0.7, -6, -1 ms. Bar lines fall on beat 0: every entry starts a row.

# The base look of each place: (start seconds, Look(main, fog, glow)). The land and the bark take the main colour;
# everything painted keeps its own.
FAMILY = Family(
    # The desert was first E0C49A / F6E8D2 / FFF6DC (bleached sand, a pale hot sky): in the headset it read white, like
    # the ice. Now in the range of the warm looks that read as their colour there (Halo's, the pirates', the lava's:
    # value at most about 0.8, saturation 0.4 or more): ochre land, an orange-tan haze, gold light. The sand, plaster
    # and sky are paints of the level's own pack (saga_palette), which the lighting does not reach.
    acts=((0.0, Look('B4823E', 'D49A5E', 'FFC060')),          # the desert: ochre sand, orange-tan haze, gold light
          (_time(BARS['bay']), Look('C6D6E6', 'EEF4FA', 'FFFFFF')),     # the ice: a bright blue-white overcast
          (_time(BARS['drop2']), Look('B4C6D8', 'E2EBF4', 'F2FAFF')),   # the walker's drop: colder
          (_time(BARS['breakdown']), Look('7A8C5C', '98AE80', 'FFE0A0')),  # the forest moon: green shade, sunlight
          (_time(BARS['drop3']), Look('6E8250', '8CA672', 'FFD27A')),   # the chase
          (_time(BARS['drop4']), Look('8A6248', 'C08A62', 'FFB070')),   # the bunker at dusk: smoke and fire
          (round(IGNITES + .3, 2), Look('D8BC96', 'FFE4C0', 'FFFFFF')),  # the station's white core: the forest lit by it
          (round(WAVE + .6, 2), Look('9C6440', 'D08A58', 'FFB868')),     # its afterglow: the forest in orange
          (BLACK, Look('000000', '000000', '000000'))),                 # the ring-out gone: to black
    accent=Look('F4F8FF', 'FFFFFF', 'FFFFFF'),                # one bar of white, as the shield generator goes up
    enemy='000000', peak=round(_time(BARS['last2']), 2),
    hits=(round(_time(BARS['drop1']), 2), round(_time(BARS['drop2']), 2), round(_time(BARS['drop3']), 2), round(_time(BARS['drop4']), 2)))


def plan(chart):
    """When and where the set pieces are, from the chart's own times. One function, so the tests can ask it too."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    where = places(chart)
    return {
        'where': where,
        'suns': (.35, (where['bay'][0] + 2.0) / SPEED),
        'speeders': ((t(BARS['boom'], 2), 1), (t(BARS['speeder'], 2), -1), (t(17), 1)),
        'crawler': S.crawler_path(chart, BARS),
        'ramp': t(BARS['drop1']),
        'ramp_shuts': t(24, 2.5),                    # wound up after its two passengers, before the near rush of 26
        'fighters': ((t(9, 3), -1), (t(25, 3), 1), (t(29, 3), -1)),             # two fighters scream over the street on the march
        'snow_speeders': ((t(32, 3), 1), (t(34, 3), -1), (t(36, 3), 1), (t(44), -1), (t(48), 1), (t(51), -1)),
        'walker': S.walker_path(chart, BARS),
        'walker_guns': tuple(t(bar, beat) for bar, beat in ((40, 2), (40, 4), (41, 2), (41, 4), (42, 2))),
        'hatch': min(at for at, _, _ in chart.belly) - .4,
        'volleys': (((40, 1), (40, 3), (41, 1), (41, 3), 1), ((44, 1), (44, 3), (45, 1), -1), ((48, 1), (48, 3), (49, 1), (49, 3), 1),
                    ((51, 1), (51, 3), (52, 1), -1)),
        'ion': t(BARS['stop']),
        'transport': (t(33), t(34) * SPEED + 10.0),
        'snow': (t(BARS['bay']) + 1.0, t(55)),
        'toppler': (t(47), t(50, 3), t(53)),
        'far_walkers': ((t(BARS['drop2']), t(53), 30.0, 26.0), (t(43), t(55), -32.0, 34.0)),
        'blast': t(BARS['last2']),
        'bikes': ((t(71, 3), -1, None), (t(72, 3), 1, None), (t(73, 3), -1, None), (t(74, 3), 1, None), (t(75, 3), -1, None),
                  (t(76, 3), 1, 1.6), (t(77, 3), -1, None), (t(78, 2), 1, None)),
        'gliders': tuple(t(bar, 2) for bar in (79, 80, 81, 82)),
        # The breakdown: the folk's gliders sail over, scouts on bikes come past on the swells.
        'flyovers': ((t(57), 1), (t(61), -1), (t(65), 1), (t(68, 3), -1), (t(90), 1), (t(93), -1), (t(97), 1)),
        'patrols': ((t(BARS['swell']), -1), (t(BARS['rise']), 1)),
        'scout': (t(BARS['build2']) - 2.0, t(BARS['crush'])),
        'blow': t(BARS['blow']),
        'burst': t(BARS['burst']),
        'station': (t(BARS['drop4']) - 1.0, ENDS - .1),
        'finale': {'Escape': t(BARS['burst'], 2), 'Ignites': IGNITES, 'Ring': RING, 'Wave': WAVE, 'Fades': FADES},
        'victory': VICTORY,
        'black': BLACK,
    }


def world_of(chart, modkit=False):
    """The whole world for a chart: a World (halo_places) holding every model, placement, animated prop and event."""
    p = Palette(modkit)
    what = plan(chart)
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    where = what['where']
    world = W.SagaWorld(p, chart)
    path = what['crawler']
    scout_at, crush = what['scout']
    battle = (scout_at * SPEED - 4, crush * SPEED + 30)
    pillboxes = [(x, z, 1 if x > 0 else -1) for _, x, z in chart.door]

    # The architecture enemies stand on and come out of first (saga_works), so the places' dressing gives way to it.
    K.desert_works(world, what)
    K.ice_works(world, what)
    K.forest_works(world, what)
    W.desert(world, where, crawler=(path[0][1], path[-1][1]))
    W.ice(world, where, where['generator'], what['walker'])
    rides = [(at * SPEED - 20, at * SPEED + 30) for at, _ in what['patrols']] + [(where['chase'][0] - 10, where['chase'][1] + 10)]
    W.forest(world, where, where['bunker'], pillboxes=pillboxes, clear=(battle,), riders=rides)
    W.approach(world, t(95) * SPEED + 8.0, t(99) * SPEED + 2.0)      # the guards storm the door down it
    W.shells(world, where, modkit)
    W.pads(world, where)

    # 1. The desert.
    Y.suns(world, *what['suns'])
    for index, (at, side) in enumerate(what['speeders']):
        S.speeder_pass(world, f'SagaSpeeder{index}', at, side)
    S.crawler(world, path, what['ramp'], what['ramp_shuts'])
    for index, (at, side) in enumerate(what['fighters']):
        S.snow_speeder_pass(world, f'SagaFighter{index}', at, side, high=9.0)
    # 2. The ice.
    for index, (at, side) in enumerate(what['snow_speeders']):
        target = None
        here = S.walker_at(what['walker'], at)
        if here is not None and abs(here[0]) < 10:
            target = (here[0], 11.0, here[1] - at * SPEED - 2.0)     # at the walker's head and back as it stands over the lane
        S.snow_speeder_pass(world, f'SagaSnowSpeeder{index}', at, side, target=target)
        S.snow_speeder_pass(world, f'SagaSnowSpeederWing{index}', at + .45, side, high=8.0)     # they fly in pairs
    S.big_walker(world, chart, what['walker'], what['hatch'], guns=what['walker_guns'])
    for index, volley in enumerate(what['volleys']):
        *beats, side = volley
        S.dish_volley(world, f'SagaVolley{index}', [t(bar, beat) for bar, beat in beats], side)
    S.ion_shot(world, 'SagaIonShot', what['ion'])
    S.transport_lift(world, 'SagaTransport', *what['transport'])
    S.snowfall(world, *what['snow'])
    start, circle, falls = what['toppler']
    S.walker_fall(world, chart, start, circle, falls, chart.fallen[0])
    S.ground_shake(world, 'SagaShake', falls)
    for index, (start, end, x, ahead) in enumerate(what['far_walkers']):
        S.far_walker(world, f'SagaFarWalker{index}', start, end, x, start * SPEED + ahead, end * SPEED + ahead - 25)
    S.generator_blast(world, what['blast'], where['generator'])
    # 3. The forest.
    for index, (at, side) in enumerate(what['flyovers']):
        S.glider_flyover(world, f'SagaFlyover{index}', at, side)
    for index, (at, side) in enumerate(what['patrols']):
        S.bike_pass(world, f'SagaPatrol{index}', at, side, lane=5.7, weave=.7)
    for index, (at, side, crash) in enumerate(what['bikes']):
        S.bike_pass(world, f'SagaBike{index}', at, side, crash=crash, lane=5.7, weave=.7)     # outside the riders at 4 m
    S.gliders(world, 'SagaGliders', what['gliders'])
    S.scout_walker_crush(world, scout_at, crush)
    S.trip_walker(world, 'SagaTripper', t(77), t(82))
    S.catapult(world, 'SagaCatapult', t(80, 3))
    S.tumbling_troopers(world, 'SagaTumble', t(80, 3) + 1.4, [(-7.6 + dx, 0, t(80, 3) * SPEED + 26.0 + dz)
                                                                for dx, dz in ((0, 0), (-.9, .8), (.6, 1.4), (-.4, -.9))])
    drum_z = t(77) * SPEED + 16.0
    S.folk_drummers(world, 'SagaDrums', t(77), t(87), [(8.2, 0, drum_z), (9.0, 0, drum_z + 1.6), (8.4, 0, drum_z + 3.4),
                                                        (9.4, 0, drum_z + 14.0), (8.6, 0, drum_z + 15.8)])
    for index, at in enumerate(chart.trunks):
        S.folk_log(world, f'SagaFolkLog{index}', at)
    for index, (appears, x, z) in enumerate(chart.door):
        S.door_opens(world, index, appears, x, z, 1 if x > 0 else -1)
    S.bunker_blast(world, what['blow'], where['bunker'], dark=DARK)
    S.dish_falls(world, 'SagaDishFalls', what['blow'], 17.5, where['bunker'], dark=DARK)
    # The attack run: two fighters overtake overhead toward the station as the bunker's shield is down.
    for index, at in enumerate((what['burst'] + .35, what['burst'] + .9)):
        S.snow_speeder_pass(world, f'SagaFinaleFighter{index}', at, 1 if index else -1, high=10.0, speed=16.0, seconds=4.0)
    # The station's end (saga_sky.station), then the victory: a V of fighters overhead, the folk cheering beside the
    # path and fireworks over the trees in the afterglow, then black.
    Y.station(world, *what['station'], what['finale'])
    win = what['victory']
    S.formation(world, 'SagaVictory', win)
    end_z = win * SPEED
    S.cheering_folk(world, 'SagaCheer', what['finale']['Wave'], [(-7.6, 0, end_z + 6.0), (-8.4, 0, end_z + 7.5), (-7.9, 0, end_z + 10.0),
                                                                 (8.2, 0, end_z + 8.0), (8.8, 0, end_z + 10.5), (-8.8, 0, end_z + 12.5)])
    S.fireworks(world, 'SagaFireworks', [what['finale']['Wave'] + .5 + .25 * k for k in range(4)], ahead=14.0)
    S.blackout(world, what['black'], ENDS - 1.05)          # its ride ends inside the level
    return world


def build(duration, modkit=False):
    """(chart, phases, stage) for song_scene."""
    chart = saga_chart(duration)
    phases = family_phases(FAMILY, duration)
    colors, lighting = stage_colours(FAMILY, phases)
    world = world_of(chart, modkit)
    stage = Stage(colors=colors, art=world.art(), events=tuple(sorted(world.events)), lighting=lighting, enemy_color=FAMILY.enemy,
                  geometry=W.ground(duration), obstacle_set='Hidden' if modkit else 'Rocks')
    return chart, phases, stage


LEVEL = Level(
    key=KEY,
    title='Main Theme - Rebel Run',
    version='1.0.0',
    artist='Waves Grey',
    builder=build,
    enemy_set='Robots',                             # the --stock build: the game's robots
    modkit_enemy_set=SET,                           # the Gunkata build: the set the pack below provides
    packs=(f'{KEY}/packs/{PACK_ID}',),
    downbeat=0,
    ends=ENDS,                                      # black as the last hit's ring-out dies; the silent tail is not played
    briefing=(71, 'A desert under two suns, trenches on an ice world under a walker, and a speeder-bike chase through a forest of giant trees to the bunker.'),
    family=FAMILY,
    # No perch_style or shell_style: the level stands its own platforms and shells, a style to each place (saga_world).
    checks_allow=(('rides', 'SagaBlackout*', 'the black box round the eye at the end: the player is inside it, in the dark'),
                  ('rides', 'SagaSand', 'the ground tile under the ore-crawler\'s tracks: it drives on it'),
                  ('rides', 'SagaSnowfall*', 'falling snow round the player: scenery is meant to stand in it'),) +
    tuple(('replay', pattern, REPLAY_END + why) for pattern, why in (
        ('SagaCrawler/*', 'the ore-crawler parked 14 m off the lane'),
        ('SagaGeneratorBlast/*', 'the generator\'s globe gone, its shards lying off the lane'),
        ('SagaGliders/*', 'the glider riders gone: dressing in the sky'),
        ('SagaCatapult/*', 'the catapult\'s arm thrown: dressing beside the lane'),
        ('SagaFolkLog*', 'the log in place round its bar: the honest state over an obstacle'),
        ('SagaTripper/*', 'the logs lying where the scout walker tripped, 11 m off the lane'),
        ('SagaTumble/*', 'troopers thrown by the blast: dressing off the lane'),
        ('SagaScout/*', 'the swinging logs hanging still, 8 m off the lane'),
        ('SagaDoor*', 'a pillbox door standing open'),
        ('SagaBunkerBlast/*', 'the bunker door lying 5.6 m off the lane'),
        ('SagaDishFalls/*', 'the dish fallen off the ridge'),
    )),
)
