"""Gunkata Test - Sentinels (level key `sentinels_test`): a short level that brings its own enemies.

It exists to prove one thing end to end: a level can carry an enemy pack (docs/packs.md). The chart is forty
seconds on the grid of Derezzed (120 BPM), cut so that the drop is its beat 2; the world is the scaffold's road.
Its three enemy kinds are the pack in `sentinels_test/packs/example.sentinel-squad/`, made by
`sentinels_test_enemies.py`:

    python3 -m gunkata pack build sentinels_test
    python3 -m gunkata cinematic "local-scenes/Gunkata Test - Sentinels.zip" --track sentinels_test --audio slice.mp3

The audio is seconds 32 to 72 of the recording (`ffmpeg -ss 32 -t 40 -i song.mp3 slice.mp3`), so the grid's
offset is unchanged. The chart uses the three tiers the pack fills and nothing else: no shield guards, riders,
bombs or turrets, which would be the stock ones.
"""
# Source recording: https://www.youtube.com/watch?v=m4lkg-vdsgY (from 0:32, forty seconds)
from dataclasses import replace

from ..chartkit import Chart
from ..cinematic import Stage
from ..lighting import Family, Look, family_phases, stage_colours
from ..modelkit import BODY, GLOW, Node, prop
from ..terrain import street_geometry
from . import Level, placement, static_ranges
from .sentinels_test_enemies import PACK_ID, SET

KEY = 'sentinels_test'
BPM, OFFSET = 120, 0.170
SPEED = 3.0

# A dark blue-grey road so that teal, crimson and gold all stand off it; the glow is a pale cyan.
FAMILY = Family(acts=((0.0, Look('26303F', '161C28', '9FE8FF')),),
                accent=Look('3A2030', '2A1622', 'FFB060'), enemy='000000', peak=None)


def sentinels_test_chart(duration):
    c = Chart(BPM, OFFSET, duration)
    c.section('Sentinels', 2)                       # one-hit Sentinels, alone, left then right
    c.phrase(2, 'n-1 . n+1 . n-2 . n+2 .')
    c.phrase(10, 'n+1 . n-1 . n+2 n-2 . .')
    c.section('Wardens', 18)                        # the two-hit tier enters between Sentinels
    c.phrase(18, 't-1 . . n+1 t+1 . . n-1')
    c.phrase(26, 't-1 . n-2 n+2 t+1 . . .')
    c.section('Footwork', 34)                       # a rest for the arms: lean, lean, duck
    c.phrase(34, '|L . |R . _ . . .')
    c.section('Bulwark', 42)                        # the four-hit tier, close and alone, then with company
    c.phrase(42, 'cN0 . . . n-2 n+2 . .')
    c.phrase(50, 'cN-1 . . . t+1 . n-1 .')
    c.section('All three', 58)                      # every tier in one phrase
    c.phrase(58, 'n-2 n-1 t0 . n+2 n+1 t0 .')
    c.phrase(66, 'cN0 . . . n-1 n+1 . .')
    return c


def lamp_post():
    root = Node('SentinelsTestLampPost')
    root.shape(BODY).box((0, 2.0, 0), (.2, 4.0, .2))
    root.shape(GLOW).box((0, 4.1, 0), (.6, .2, .6))
    return root


def build(duration, modkit=False):
    """(chart, phases, stage) for song_scene."""
    chart = sentinels_test_chart(duration)
    phases = family_phases(FAMILY, duration)
    colors, lighting = stage_colours(FAMILY, phases)
    # The posts stand outside the outermost column the chart uses (6 m), so no enemy is ever behind one.
    lamps = [placement('SentinelsTestLampPost', side * 8.4, 0, z)
             for z in range(8, int(duration * SPEED) + 16, 16) for side in (-1, 1)]
    art = {'propsDictionary': [prop('SentinelsTestLampPost', lamp_post())], 'staticProps': [], 'dynamicProps': [],
           'staticCullingRanges': static_ranges(lamps), 'dynamicCullingRanges': []}
    stage = Stage(colors=colors, art=art, events=(), lighting=lighting, enemy_color=FAMILY.enemy)
    plan = {'duration': duration, 'phases': [{'name': name, 'start': start, 'end': end} for name, start, end in phases]}
    return chart, phases, replace(stage, geometry=street_geometry(plan, KEY, themed=True))


LEVEL = Level(
    key=KEY,
    title='Gunkata Test - Sentinels',
    version='1.0.0',
    artist='Daft Punk',
    builder=build,
    enemy_set='Normal',                             # the --stock build: the game's own enemies
    modkit_enemy_set=SET,                           # the Gunkata build: the set the pack below provides
    packs=(f'{KEY}/packs/{PACK_ID}',),              # gunkata/levels/sentinels_test/packs/example.sentinel-squad/
    downbeat=2,
    briefing=(8, 'A forty-second test of enemies that travel with the level: Sentinels, Wardens and a Bulwark.'),
    perch_style='grid',
    family=FAMILY,
    districts=((9, .45, 12),) * len(FAMILY.acts),
)
