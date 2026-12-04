"""He's A Pirate - Black Tide (level key `pirates`).

Blasterjaxx's "He's A Pirate", 135 BPM. A journey through three places and an ending, one to each part of the song:
the port at night under bombardment (the beach and the surf, the town's street, the harbour front under the fort,
with the black ship firing from the bay on the orchestra's hits and on the first drop: a palm, the stalls, the
church's belfry and the crane blown apart); the treasure cave under the fort (heaps of gold, the stone chest on its
hill of coins under a shaft of moonlight, the crew showing as skeletons in the light, then rising out of the gold
when the drums come back); the ship battle (the deck of a ship locked alongside the black ship: boarders swinging
across, the guns answering one by one, the mainmast shot through and falling across the deck, the maelstrom
opening beyond the rail); and the sea beast on the last drop (tentacles rearing out of the sea and bursting up
through the deck as the obstacles, the bow breaking off, the great maw rising ahead, and the player dragged under on
the song's last blow: the sea over the eyes, green, bubbles, black).

    python3 -m gunkata pack build pirates
    python3 -m gunkata cinematic "local-scenes/He's A Pirate - Black Tide.zip" --track pirates \\
        --audio "song.m4a" --accents local-scenes/pirates.accents.json

The chart is in `pirates_chart.py`; the frame (world, ground, shells, platforms) in `pirates_places.py`; the places
and their set pieces in `pirates_port.py`, `pirates_cave.py`, `pirates_deck.py` and `pirates_beast.py`; the black
ship in `pirates_ships.py`; the moon and the lightning in `pirates_sky.py`; the crew as scenery in
`pirates_crowd.py`; the enemies in `pirates_enemies.py` (the pack in `pirates/packs/blacktide.drownedcrew/`).
Units are metres and seconds; the player is at z = 3 t.
"""
# Source recording: https://www.youtube.com/watch?v=Ff1DoJghzLM
# (the audio file this was charted to is 183.6 s and starts with the music; no start offset is assumed)
from ..cinematic import Stage
from ..lighting import Family, Look, family_phases, stage_colours
from . import Level
from . import pirates_beast as X, pirates_captain as Q, pirates_cave as C, pirates_deck as D, pirates_places as L, pirates_port as R, pirates_sky as S
from .pirates_chart import BARS, BPM, OFFSET, SPEED, pirates_chart, places
from .pirates_enemies import PACK_ID, SET
from .pirates_palette import Palette

KEY = 'pirates'
_time = lambda bar, beat=1.0: OFFSET + ((bar - 1) * 4 + beat - 1) * 60.0 / BPM
UNDER = _time(BARS['under'])                     # the song's last blow: the sea comes over the player
BLACK = _time(BARS['silence']) + .6              # a breath into the silence after it: black
# tools/listen.py with separated drums: kick lands 6.6 ms after the grid (middle half within 30.8 ms), by quarter
# -0.8, +6.8, -1.6, +6.9 ms. Bar lines fall on beat 0: every entry starts a row.

# The base look of each place: (start seconds, Look(main, fog, glow)). Timber and rock take the main colour;
# everything painted keeps its own.
FAMILY = Family(
    acts=((0.0, Look('9C6234', 'A0584A', 'FFC27A')),              # the beach at a tropical dusk: gold-lit timber, coral haze
                                                                   # (was 2C4468, 1E2E4A: blue night, over sand that read white)
          (round(_time(14), 2), Look('3A4268', '282E4C', 'FFB866')),   # the town's street
          (round(_time(38), 2), Look('6A3B3B', '4E2A26', 'FFB050')),   # the harbour front burning under the broadside
          (round(_time(53), 2), Look('2C4650', '1A2E38', 'FFD878')),   # the cave: green-black water, gold light
          (round(_time(67), 2), Look('4E7092', '36507A', 'E8F4FF')),   # the ship battle: the open sea under the moon
          (round(_time(79), 2), Look('46708A', '2E5068', 'B8F4FF')),   # the maelstrom: the storm closing in
          (round(_time(86, 3), 2), Look('3E6A60', '2A4E48', 'B8FFDC')),  # the beast: sickly green
          (round(UNDER + 1.5, 2), Look('0C5A44', '08402F', '7CFFC8')),  # under the sea, swallowed
          (round(BLACK, 2), Look('000000', '000000', '000000'))),      # and black
    accent=Look('8A2A12', '5E1C0C', 'FFC060'),                     # one bar of fire, on the first drop: the belfry going up
    enemy='000000', peak=round(_time(38), 2), hits=(round(_time(14), 2), round(_time(62), 2), round(_time(86, 3), 2)))


def plan(chart):
    """When and where the set pieces are, from the chart's own times. One function, so the tests can ask it too."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    where = places(chart)
    return {
        'where': where,
        # The black ship in the bay: it keeps pace from the start to the cave's mouth and fires on the orchestra's
        # hits and the drop's beats; each ball lands a second after its volley.
        'bay': (1.4, t(53, 3)),                                       # nothing before the picture fades in (docs/worlds.md)
        'volleys': (t(2), t(6), t(10), t(12), t(14), t(18), t(20), t(22), t(26), t(30), t(33), t(35), t(37, 3) - .1, t(40), t(42), t(44),
                    t(45, 3) - .1, t(48), t(50)),
        'palm': (t(6) + 1.0, -1),
        'longboats': (t(7, 3), t(11, 3)),                             # boats of skeletons run up on the sand
        'impacts': ((t(2) + 1.0, 9.0, 'sea'), (t(10) + 1.0, -7.0, 'sand'), (t(12) + 1.0, 8.5, 'sea'), (t(26) + 1.0, -7.2, 'stone'),
                    (t(30) + 1.0, 7.2, 'stone'), (t(33) + 1.0, 8.5, 'sea'), (t(35) + 1.0, -7.0, 'stone'), (t(40) + 1.0, 8.0, 'sea'),
                    (t(44) + 1.0, 9.5, 'sea'), (t(48) + 1.0, 8.0, 'sea'), (t(50) + 1.0, -7.5, 'stone')),
        'stalls': ((t(14) + 1.0, 1), (t(18) + 1.0, -1), (t(20) + 1.0, 1), (t(22) + 1.0, -1)),
        'tower': (t(38), -1),                                         # the belfry goes on the drop
        'crane': t(46),                                               # the crane on the kick's return
        'cave_walk': (t(55, 3), t(56) * SPEED + 12.0),               # the crew cross a shaft of moonlight in the hush
        'chest': t(62),                                               # the chest's gold flares as the drums come back
        'moon': ((1.4, t(53, 3)), (t(66, 3), BLACK)),
        'flashes': (t(79), t(80, 3), t(82), t(83, 3), t(86, 3), t(90), t(94), t(98)),
        'helm': t(67) - 2.0,
        'alongside': (t(66, 3) - 1.0, t(86), t(84)),                 # she keeps pace until she sheers off in the still
        'broadsides': tuple(t(bar, beat) for bar in range(67, 83) for beat in (1,) if bar != 75) + (t(72, 3), t(76, 3), t(80, 3)),
        'mast': (t(72), t(75)),                                       # shot through, and down 4 s before the bar it falls on
        'maelstrom': (t(79), t(87)),
        'eruption': t(86, 3),
        'rears': tuple((t(bar), -1 if bar % 2 else 1) for bar in range(87, 101)),
        'grips': tuple((t(bar, 3), 1 if bar % 2 == 0 else -1) for bar in range(88, 101)),       # tentacles over the rail, to stay: the deck narrows
        'gratings': ((t(89, 3), 1), (t(92, 3), -1), (t(95, 3), 1), (t(98, 3), -1)),             # up through the hatch gratings
        'mast_wrap': (t(93), t(96), 1),                               # the mainmast wrapped, then snapped
        'lifts': ((t(90, 3), -1, 'gun'), (t(97), 1, 'man')),         # a gun and one of our crew lifted and thrown
        'sheets': (t(99), t(102)),                                    # the sea running back along the deck
        'heave': t(99, 3),                                            # the deck ahead heaves up
        'end': (t(101), UNDER, BLACK),
        'bow': UNDER * SPEED + 6.0,
    }


def world_of(chart, modkit=False, settle=True):
    """The whole world for a chart: a pirates_places.World holding every model, placement, animated prop and event.
    `settle=False` leaves every tween as it was written (one script per prop part, with waits): the tests read those."""
    p = Palette(modkit)
    what = plan(chart)
    where = what['where']
    world = L.World(p, chart)
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    ahead = lambda at, metres=12.0: at * SPEED + metres

    # The places.
    tower_z = ahead(what['tower'][0], 20.0)
    R.places(world, where, keep=((tower_z - 6.0, tower_z + 6.0),))
    C.places(world, where)
    D.places(world, dict(where, deck=(where['deck'][0], what['bow'])), what['helm'], where['beast'])
    L.shells(world, where, modkit)
    L.pads(world, where)

    # The sky.
    for index, (start, end) in enumerate(what['moon']):
        S.moon(world, f'PiratesMoon{index}', start, end)
    S.lightning(world, 'PiratesStorm', t(78), BLACK, what['flashes'])

    # 1. The port: the ship in the bay, what its balls hit, the skeletons out of the surf, the crew out of the doors.
    R.ship_in_the_bay(world, 'PiratesBayShip', *what['bay'], what['volleys'])
    at, side = what['palm']
    R.palm_falls(world, 'PiratesPalmFalls', at, side, ahead(at, 13.0))
    for index, (at, x, what_) in enumerate(what['impacts']):
        R.impact(world, f'PiratesImpact{index}', at, x, ahead(at, 13.0), y=-.3 if what_ == 'sea' else 0.0,
                 debris={'sea': p.moon, 'sand': p.sand, 'stone': p.stone}[what_])
    for index, (at, side) in enumerate(what['stalls']):
        R.blown_stall(world, f'PiratesStallBlown{index}', at, side, ahead(at, 12.0))
    at, side = what['tower']
    R.bell_tower(world, 'PiratesBelfry', at, side, tower_z)
    R.crane(world, 'PiratesCraneJib', what['crane'], ahead(what['crane'], 14.0))
    for index, at in enumerate(what['longboats']):
        R.longboat_lands(world, f'PiratesLongboat{index}', at, ahead(at, 12.0))
    beach_end, mouth, gangway = where['beach'][1], where['mouth'], where['gangway']
    kinds = {'Normal': 'deckhand', 'Tough': 'officer', 'ChuckNorris': 'brute'}
    for index, (appears, x, z, kind) in enumerate(L.pop_ins(chart)):
        figure = kinds[kind]
        if kind == 'ChuckNorris':                                         # the captain comes up out of the sea
            Q.arrives(world, index, appears, x, z, 'quay' if z < mouth else 'cave' if z < gangway else 'deck')
        elif z < beach_end:
            R.rises_from_surf(world, index, appears, x, z, figure)
        elif z < where['quay'][0]:
            R.runs_out(world, index, appears, x, z, figure)
        elif z < mouth:
            (R.rises_from_surf if x > 1.0 else R.runs_out)(world, index, appears, x, z, figure)
        elif z < gangway:
            C.rises_from_gold(world, index, appears, x, z, figure)
        elif z < where['beast']:
            D.swings_across(world, index, appears, x, z, figure)
        else:
            R.runs_out(world, index, appears, x, z, figure)

    # 2. The cave: the crew in the moonlight, the chest's gold waking.
    at, z = what['cave_walk']
    world.put(world.model('PiratesMoonShaft', C._shaft), -6.0, z)
    C.walk_through_light(world, 'PiratesMoonWalk', at, -6.0, z)
    C.chest_wakes(world, 'PiratesChestWakes', what['chest'], where['chest'])

    # 3. The ship battle.
    start, end, leaves = what['alongside']
    D.alongside(world, 'PiratesAlongside', start, end, what['broadsides'], leaves)
    z, index = gangway + 14.0, 0
    while z < where['beast'] - 8:
        beat = chart.beat_at((z - 9.0) / SPEED)
        D.our_gun(world, f'PiratesOurGun{index}', chart.time(round(beat)), z)
        index += 1
        z += 8.0
    D.mast_falls(world, 'PiratesMast', *what['mast'], modkit=modkit)
    for index, at in enumerate(sorted(what['broadsides'])[1::2]):         # every other volley strikes our bulwark
        D.deck_hit(world, f'PiratesDeckHit{index}', at + .4, -6.3, ahead(at + .4, 11.0))
    D.maelstrom(world, 'PiratesMaelstrom', *what['maelstrom'])

    # 4. The beast.
    X.eruption(world, 'PiratesErupt', what['eruption'], what['eruption'] * SPEED)
    for index, (at, side) in enumerate(what['grips']):
        X.grips(world, f'PiratesGrips{index}', at, side, ahead(at, 13.0), dark_at=BLACK)
    for index, (at, side) in enumerate(what['rears']):
        X.rears(world, f'PiratesRears{index}', at, side, ahead(at, 15.0))
    for index, (beat, kind, x) in enumerate(chart.tentacles):
        cue = chart.time(beat)
        if kind == 'Sidestep':
            X.pillar_tentacle(world, f'PiratesTentacle{index}', cue, x, cue * SPEED + .5, modkit)
        else:
            X.arch_tentacle(world, f'PiratesTentacle{index}', cue, cue * SPEED, kind, modkit)
    rises, under, black = what['end']
    X.bow_breaks(world, 'PiratesBow', rises + .9, what['bow'], heaves=what['heave'], dark_at=black)
    for index, (at, side) in enumerate(what['gratings']):
        X.through_grating(world, f'PiratesGrating{index}', at, side, ahead(at, 14.0))
    at, snaps, side = what['mast_wrap']
    X.mast_wrapped(world, 'PiratesMainmast', at, snaps, side, snaps * SPEED + 11.0)
    for index, (at, side, cargo) in enumerate(what['lifts']):
        X.lifts(world, f'PiratesLifts{index}', at, side, ahead(at, 12.0), cargo)
    X.water_sheets(world, 'PiratesSheet', *what['sheets'])
    X.the_end(world, 'PiratesEnd', rises, under, black, under * SPEED)
    # Every set piece as events, never waits: each run of a script on its own node, at its own song time.
    return L.events_not_waits(world) if settle else world


def build(duration, modkit=False):
    """(chart, phases, stage) for song_scene."""
    chart = pirates_chart(duration)
    phases = family_phases(FAMILY, duration)
    colors, lighting = stage_colours(FAMILY, phases)
    world = world_of(chart, modkit)
    # The obstacle set is the mod kit's invisible one (it collides and rises; the shells and the tentacles are what
    # is seen), or the stock game's Rocks, whose boulders the shells are built to hide.
    stage = Stage(colors=colors, art=world.art(), events=tuple(sorted(world.events)), lighting=lighting, enemy_color=FAMILY.enemy,
                  geometry=L.ground(duration, places(chart)), obstacle_set='Hidden' if modkit else 'Rocks')
    return chart, phases, stage


LEVEL = Level(
    key=KEY,
    title="He's A Pirate - Black Tide",
    version='2.0.0',
    artist='Blasterjaxx',
    builder=build,
    enemy_set='Normal',                             # the --stock build: the game's own henchmen
    modkit_enemy_set=SET,                           # the Gunkata build: the set the pack below provides
    packs=(f'{KEY}/packs/{PACK_ID}',),
    downbeat=0,
    ends=round(BLACK + 1.2, 2),                     # dragged under and black: the last second of the recording is not played
    briefing=(66, 'A port under the guns of a black ship, a cave of cursed gold, a battle at sea, and the beast from the deep.'),
    family=FAMILY,
    checks_allow=(('replay', '*Run[0-9]*', 'events_not_waits cuts each script into runs on nested nodes, each moving its '
                   'part by its own change; a run that throws a part out and the later run that puts it back are two '
                   'nodes, so each ends away from its own rest while the part ends at rest (the level test '
                   'test_every_set_piece_is_driven_by_events_never_by_waits checks the sum)'),
                  ('detached', 'PiratesChestBeam*', 'motes of dust hanging in the shaft of moonlight: they float on purpose'),
                  ('detached', 'PiratesMoonShaft*', 'motes of dust hanging in the shaft of moonlight: they float on purpose')),
    # No perch_style or shell_style: the level stands its own platforms and shells, a style to each place.
)
