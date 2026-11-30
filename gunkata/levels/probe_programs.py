"""Probe - Programs (level key `probe_programs`): a level for looking at an enemy set, not for playing.

It answers one question on a patched game: does the kit's enemy set load, and does each kind look like
itself? Nothing has to be dodged for forty seconds, so a player who stands still sees every enemy.

- From 4 s, one enemy every two seconds, alone, in the centre or the column beside it. The first fires; the
  others stand and never fire. The one-hit, two-hit and four-hit kinds come twice at twelve metres and once
  close, then two shield guards, both turrets and a flying bomb.
- After 40 s, one pillar and one duck bar, six seconds apart, to compare each shell with what collides.
- Beside the lane, a row of one-metre blocks, one per painted and flat material of the kit.

`probe_marines.py` is the same level with the Marines set. Built on the grid of Derezzed (120 BPM):

    python3 -m gunkata cinematic "local-scenes/Probe - Programs.zip" --track probe_programs --audio song.mp3

Desktop checks only. It is a test fixture, not a level to share.
"""
from dataclasses import replace

from .. import modelkit
from ..chartkit import Chart
from ..cinematic import Stage
from ..lighting import Family, Look, family_phases, stage_colours
from ..modelkit import BODY, Node, prop
from ..terrain import street_geometry
from . import Level, placement, static_ranges

KEY = 'probe_programs'
BPM, OFFSET = 120, 0.170
SPEED = 3.0

# A mid grey road and fog, so that every swatch and every enemy stands off it.
FAMILY = Family(acts=((0.0, Look('4A4E58', '2A2E36', 'E8F4FF')),),
                accent=Look('4A4E58', '2A2E36', 'E8F4FF'), enemy='000000', peak=None)

PAINTS = ('PAINT_BLUE', 'PAINT_RED', 'PAINT_GOLD', 'PAINT_BONE', 'PAINT_GUNMETAL', 'PAINT_BLACK',
          'PAINT_GREEN', 'PAINT_WHITE')
FLATS = ('FLAT_RED', 'FLAT_GOLD', 'FLAT_BLUE', 'FLAT_BONE')


def probe_chart(duration):
    c = Chart(BPM, OFFSET, duration)
    # Only the first enemy fires. The rest stand and never fire (`bsN`), so a player who neither dodges
    # nor shoots is still alive to see every kind. Each appears twelve metres ahead and is passed four
    # seconds later; the columns alternate so that two never overlap.
    c.section('One that fires', 8)
    c.phrase(8, 'n0:bs . . .')
    c.section('Walking kinds', 12)                 # one-hit, two-hit, four-hit, twice each
    c.phrase(12, 'n-1:bsN . . . t+1:bsN . . . c-1:bsN . . . n+1:bsN . . . t-1:bsN . . . c+1:bsN . . .')
    c.section('Close and centred', 36)             # the same three, four metres ahead, in the centre
    c.phrase(36, 'nN0:bsN . . . tN0:bsN . . . cN0:bsN . . .')
    c.section('Other kinds', 48)                   # shield guard, turret, minigun turret, then a flying bomb
    c.phrase(48, 's0 . . . u-1:bsN . . . g+1:bsN . . . s+ . . . b0 . . .')
    c.section('Obstacles', 88)                     # after 40 s: one pillar, then one duck bar
    c.phrase(88, '|L . . . . . . . . . . . _ . . .')
    return c


def swatch(name, material):
    root = Node(name)
    root.shape(material).box((0, .5, 0), (1.0, 1.0, 1.0))
    return root


def build(duration, modkit=False, key=KEY):
    """(chart, phases, stage) for song_scene. The stock-game build paints every swatch with the prop material."""
    chart = probe_chart(duration)
    phases = family_phases(FAMILY, duration)
    colors, lighting = stage_colours(FAMILY, phases)
    camel = ''.join(part.title() for part in key.split('_'))
    props, placed = [], []
    for index, material in enumerate(PAINTS + FLATS):
        name = f'{camel}Swatch{material.title().replace("_", "")}'
        props.append(prop(name, swatch(name, getattr(modelkit, material) if modkit else BODY)))
        side = -1 if material in PAINTS else 1
        slot = PAINTS.index(material) if material in PAINTS else FLATS.index(material)
        # The row repeats every 36 m (twelve seconds), 5.5 m out: outside the columns the chart uses.
        for start in range(18, int(duration * SPEED) + 36, 36):
            placed.append(placement(name, side * 5.5, 0, start + slot * 1.5))
    art = {'propsDictionary': props, 'staticProps': [], 'dynamicProps': [],
           'staticCullingRanges': static_ranges(placed), 'dynamicCullingRanges': []}
    stage = Stage(colors=colors, art=art, events=(), lighting=lighting, enemy_color=FAMILY.enemy)
    plan = {'duration': duration, 'phases': [{'name': name, 'start': start, 'end': end} for name, start, end in phases]}
    return chart, phases, replace(stage, geometry=street_geometry(plan, key, themed=True))


LEVEL = Level(
    key=KEY,
    title='Probe - Programs',
    version='1.0.0',
    artist='Gunkata',
    builder=build,
    enemy_set='Robots',                             # the --stock build
    modkit_enemy_set='Programs',                    # the Gunkata build: the kit's Program figures
    shell_style='grid',
    downbeat=0,
    briefing=(4, 'A test fixture: every kind of the Programs set, alone, then one pillar and one duck bar.'),
    perch_style='grid',
    family=FAMILY,
    districts=((9, .45, 12),) * len(FAMILY.acts),
)
