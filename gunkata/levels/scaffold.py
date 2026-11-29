"""`python3 -m gunkata new-level KEY --title "Song" --artist "Artist"`: a minimal level that builds.

Writes `gunkata/levels/KEY.py` (a chart stub, a lighting family, a road with a row of lamp posts and
the `LEVEL` registration) and `tests/test_level_KEY.py`. Nothing else is edited: the module registers
itself (`gunkata/levels/__init__.py`).
"""
from pathlib import Path

from . import KEY_PATTERN, NOT_LEVELS

ROOT = Path(__file__).resolve().parent.parent.parent

MODULE = '''"""@TITLE@ (level key `@KEY@`).

Scaffolded by `python3 -m gunkata new-level`. It builds as it stands:

    python3 -m gunkata cinematic "local-scenes/@TITLE@.zip" --track @KEY@ --audio "song.mp3"

Then follow CLAUDE.md from step 2: put the tempo and offset you measured into BPM and OFFSET, replace
the chart (docs/charting.md), give FAMILY the level's own colours, and build the world in `build`
(docs/worlds.md). Units are metres and seconds; the player is at z = 3 t.
"""
from dataclasses import replace

from ..chartkit import Chart
from ..cinematic import Stage
from ..lighting import Family, Look, family_phases, stage_colours
from ..modelkit import BODY, GLOW, Node, prop
from ..terrain import street_geometry
from . import Level, placement, static_ranges

KEY = '@KEY@'
BPM, OFFSET = @BPM@, @OFFSET@          # from tools/listen.py: rerun it until "kick lands" is near zero
SPEED = 3.0

# The base look of each act: (start seconds, Look(main, fog, glow)). The stage's colour sections are
# read from it below, so there is one place to change a colour. `accent` is one bar on the biggest
# hit, in a colour used nowhere else; set `peak` to that second when you know it.
FAMILY = Family(acts=((0.0, Look('2A3550', '1C2438', 'A8D8FF')),),
                accent=Look('5A1622', '4A1A2A', 'FF6A4A'), enemy='000000', peak=None)


def @KEY@_chart(duration):
    c = Chart(BPM, OFFSET, duration)
    c.section('Slalom', 0)                          # no enemies yet: footwork on the pulse
    c.phrase(8, '|L . |R . _ . . .')                # lean left, lean right, squat
    c.section('First shots', 16)                    # one enemy every two beats, left then right
    c.phrase(16, 'n-1 . n+1 . n-2 . n+2 .')
    return c


def lamp_post():
    """A post beside the lane with a lit head. Render it: tools/model_view.py lamp_post out.png --module gunkata.levels.@KEY@"""
    root = Node('@CAMEL@LampPost')
    root.shape(BODY).box((0, 2.0, 0), (.2, 4.0, .2))
    root.shape(GLOW).box((0, 4.1, 0), (.6, .2, .6))
    return root


def build(duration, modkit=False):
    """(chart, phases, stage) for song_scene."""
    chart = @KEY@_chart(duration)
    phases = family_phases(FAMILY, duration)         # one colour section per act of the family
    colors, lighting = stage_colours(FAMILY, phases)
    lamps = [placement('@CAMEL@LampPost', side * 5, 0, z)
             for z in range(8, int(duration * SPEED) + 16, 8) for side in (-1, 1)]
    art = {'propsDictionary': [prop('@CAMEL@LampPost', lamp_post())], 'staticProps': [], 'dynamicProps': [],
           'staticCullingRanges': static_ranges(lamps), 'dynamicCullingRanges': []}
    stage = Stage(colors=colors, art=art, events=(), lighting=lighting, enemy_color=FAMILY.enemy)
    plan = {'duration': duration, 'phases': [{'name': name, 'start': start, 'end': end} for name, start, end in phases]}
    return chart, phases, replace(stage, geometry=street_geometry(plan, KEY, themed=True))


LEVEL = Level(
    key=KEY,
    title=@TITLE_REPR@,          # the name in the game's list
    version='1.0.0',                # the level's own version, for the share manifest: raise it when you revise
    artist=@ARTIST_REPR@,
    builder=build,
    enemy_set='Normal',             # docs/worlds.md, "Enemy sets": which sets are known to load
    downbeat=0,                     # beat index of any bar line of the chart
    briefing=(0, @DESCRIPTION_REPR@),      # (whole seconds where the menu preview starts, description)
    perch_style='grid',             # what raised enemies stand on: gunkata/perches.py
    family=FAMILY,                  # used with --accents; baking it is optional (docs/worlds.md, "Lighting families")
    districts=((9, .45, 12),) * len(FAMILY.acts),     # the road, per phase: (half width, bank height, skyline height)
)
'''

TEST = '''import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
from io import BytesIO
import json
import unittest
from zipfile import ZipFile

from test_export import ogg_identification_fixture
from gunkata.export import build_scene
from gunkata.scenes import SONGS, song_scene

KEY = '@KEY@'
DURATION = 60.0


class @CAMEL@LevelTests(unittest.TestCase):
    def test_every_difficulty_builds_for_both_games(self):
        for modkit in (False, True):
            for difficulty in ('Hard', 'Normal', 'Easy'):
                with self.subTest(modkit=modkit, difficulty=difficulty):
                    draft, stage, _ = song_scene(KEY, DURATION, modkit=modkit, difficulty=difficulty)
                    scene = build_scene(draft, title=SONGS[KEY][0], artist=SONGS[KEY][1],
                                        audio=ogg_identification_fixture(DURATION), stage=stage)
                    with ZipFile(BytesIO(scene)) as archive:
                        level = json.loads(archive.read('level.pw'))
                        self.assertEqual(level['sceneDisplayName'], SONGS[KEY][0])
                        self.assertIsInstance(level['previewTime'], int)
                        art = json.loads(archive.read(level['sharedLevelArt']))
                    for ranges in ('staticCullingRanges', 'dynamicCullingRanges'):
                        self.assertTrue(all(group['members'] for group in art[ranges]))

    # Add tests for this level's own invariants here: a set piece's lead-in, an enemy that must stay
    # visible, a rest the chart must keep. tests/test_chartkit.py has examples.


if __name__ == '__main__':
    unittest.main()
'''


def scaffold(key, title, artist, *, bpm=120.0, offset=0.0, description=None, root=ROOT):
    """Write the two files under `root` and return their paths. Refuses to replace anything."""
    from .. import scenes

    if not KEY_PATTERN.match(key) or key in NOT_LEVELS:
        raise ValueError(f'{key!r} cannot be a level key: use lower-case letters, digits and underscores, '
                         'starting with a letter.')
    if key in scenes.SONGS:
        raise ValueError(f'There is already a level named {key}.')
    root = Path(root)
    module = root / 'gunkata' / 'levels' / f'{key}.py'
    test = root / 'tests' / f'test_level_{key}.py'
    for path in (module, test):
        if path.exists():
            raise ValueError(f'{path} already exists.')
        if not path.parent.is_dir():
            raise ValueError(f'{path.parent} is not a folder: run this from a Gunkata checkout.')
    camel = ''.join(part.title() for part in key.split('_'))
    values = {'@KEY@': key, '@CAMEL@': camel, '@TITLE@': title.replace('"""', "'''"), '@TITLE_REPR@': repr(title),
              '@ARTIST_REPR@': repr(artist), '@BPM@': f'{bpm:g}', '@OFFSET@': f'{offset:g}',
              '@DESCRIPTION_REPR@': repr(description or f'{title}: a Gunkata level.')}
    for path, text in ((module, MODULE), (test, TEST)):
        for name, value in values.items():
            text = text.replace(name, value)
        path.write_text(text, encoding='utf-8')
    return module, test
