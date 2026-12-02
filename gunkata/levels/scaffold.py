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
    c.section('Up high', 32)                        # raised enemies: the build stands them on architecture
    c.phrase(32, 'n-1^ . n+1^ . n0^ . . .')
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
    footholds='masonry',            # the build makes what raised enemies stand on and come out of: a style of
                                    # gunkata/footholds.py (masonry, scaffold, timber, rock, crates, neon): docs/layout.md
    perch_style='grid',             # only with footholds=None: a pole perch from gunkata/perches.py
    family=FAMILY,                  # used with --accents; baking it is optional (docs/worlds.md, "Lighting families")
    districts=((12, .45, 12),) * len(FAMILY.acts),    # the road, per phase: (half width, bank height, skyline height).
                                    # 12 m: a column-2 runner starts 11 m out, on the road, not in the bank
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


ENEMIES = '''"""The enemies of the level `@KEY@`: the enemy set "@SET@", as an asset pack (docs/packs.md).

Scaffolded by `python3 -m gunkata pack new`. It builds as it stands: three plain figures that already differ in
size, outline and colour. Reshape them, then:

    python3 -m gunkata pack build @KEY@              # writes gunkata/levels/@KEY@/packs/@ID@/ and checks it
    python3 -m gunkata pack preview @KEY@ local-scenes/@KEY@-enemies.png

and in gunkata/levels/@KEY@.py give LEVEL:  modkit_enemy_set='@SET@', packs=('@KEY@/packs/@ID@',)

Every part is a modelkit Shape, rigid on one bone, placed at the joints of the game's skeleton (`enemy.joints`).
Metres, +y up; the enemy faces +z and its left is -x. docs/packs.md, "Making your own enemies", has the bones,
the proportions and the rules that keep enemies readable.
"""
import numpy as np

from .. import packkit
from ..modelkit import Shape

V = lambda *values: np.array(values, float)
t = lambda point: tuple(float(value) for value in point)


def figure(enemy, paint, bulk=1.0):
    """A plain body on any henchman or robot base: legs, hips, chest, arms, head. -> the middle of the chest"""
    J = enemy.joints
    for side in ('Left', 'Right'):
        for bone, start, end, radius in ((side + 'UpLeg', J[side + 'UpLeg'], J[side + 'Leg'], .085),
                                         (side + 'Leg', J[side + 'Leg'], J[side + 'Foot'], .065),
                                         (side + 'Arm', J[side + 'Arm'], J[side + 'ForeArm'], .06),
                                         (side + 'ForeArm', J[side + 'ForeArm'], J[side + 'Hand'], .05)):
            shape = Shape()
            shape.tube(t(start), t(end), radius * bulk, radius * bulk * .8, sides=6)
            enemy.part(bone, paint, shape)
        ankle, toe = J[side + 'Foot'], J[side + 'ToeBase']
        shape = Shape()
        shape.box((float(ankle[0]), float(ankle[1]) / 2 + .01, float(ankle[2] + toe[2]) / 2 + .03), (.12 * bulk, float(ankle[1]) + .02, .28))
        enemy.part(side + 'Foot', paint, shape)
    shape = Shape()
    shape.box(t(J['Hips']), (.33 * bulk, .22, .22 * bulk))
    enemy.part('Hips', paint, shape)
    shape = Shape()
    shape.tube(t(J['Hips']), t(J['Spine2']), .12 * bulk, .14 * bulk, sides=6)
    enemy.part('Spine', paint, shape)
    middle = (J['Spine2'] + J['Neck']) / 2
    shape = Shape()
    shape.box(t(middle), (.44 * bulk, float(J['Neck'][1] - J['Spine2'][1]) + .14, .25 * bulk))
    enemy.part('Spine2', paint, shape)
    shape = Shape()
    shape.box(t(J['Head'] + V(0, .11, .01)), (.19, .23, .21))
    enemy.part('Head', paint, shape)
    return middle


def lights(enemy, middle, count, bulk=1.0):
    """`count` chest lights in the level's glow colour. Every enemy needs a glow element; here it also counts the hits."""
    shape = Shape()
    for index in range(count):
        x = (index - (count - 1) / 2) * .09
        shape.box((x, float(middle[1]), float(middle[2]) + .125 * bulk + .012), (.06, .10, .024))
    enemy.part('Spine2', packkit.GLOW, shape)


def enemy_pack():
    pack = packkit.EnemyPack('@ID@', '@NAME@', version='1.0.0', author='@AUTHOR@', license='MIT',
                             description='The enemies of @KEY@.')
    group = pack.enemy_set('@SET@', based_on='@BASED_ON@')
    # In the headset an enemy is a tinted silhouette: the game's shimmer covers it and a paint only tints it (blue
    # reads as blue-purple). So the tiers below differ first in size and outline. Keep ONE paint over the whole body
    # of a tier; many small colour blocks blur into the tint. The glow parts are not tinted: make them contrast.
    # Do not rely on colour alone. (Paints on scenery do show as the colour they are.)
    group.body('Slate', (.10, .16, .30))            # linear RGB, 0 to 1: one colour per tier, over its whole body
    group.body('Rust', (.55, .14, .04))
    group.body('Ash', (.55, .55, .50))

    grunt = group.enemy('Normal', '@NORMAL@')       # one hit
    lights(grunt, figure(grunt, 'Slate'), 1)
    grunt.cubes(count=24, edge=(.08, .15))          # shatters

    tough = group.enemy('Tough', '@TOUGH@')         # two hits: wider, another colour, a crest
    lights(tough, figure(tough, 'Rust', bulk=1.15), 2, bulk=1.15)
    crest = Shape()
    crest.box(t(tough.joints['Head'] + V(0, .32, 0)), (.05, .20, .30), taper=(1, .6))
    tough.part('Head', 'Ash', crest)
    tough.detach('Head', impulse=(0, 3.2, -1.4))    # the helmet flies off

    heavy = group.enemy('Heavy', '@HEAVY@', scale=1.1)   # four hits: much wider, a third colour, shoulder blocks
    lights(heavy, figure(heavy, 'Ash', bulk=1.35), 4, bulk=1.35)
    for side, sign in (('Left', -1), ('Right', 1)):
        block = Shape()
        block.box(t(heavy.joints[side + 'Arm'] + V(sign * .07, .06, 0)), (.34, .28, .36))
        heavy.part(side + 'Shoulder', 'Rust', block)
    heavy.detach('LeftShoulder', impulse=(-2.4, 2.2, -.6)).detach('RightShoulder', impulse=(2.4, 2.2, -.6))
    return pack
'''

PACK_ID = __import__('re').compile(r'[a-z0-9]+(?:[.-][a-z0-9]+)*\Z')
SET_NAME = __import__('re').compile(r'[A-Z][A-Za-z0-9]{2,23}\Z')


def scaffold_enemies(key, pack_id, set_name, *, name=None, author='Unknown', based_on='Normal', root=ROOT):
    """Write gunkata/levels/KEY_enemies.py: three enemy tiers that build as they stand. Refuses to replace anything."""
    if not KEY_PATTERN.match(key):
        raise ValueError(f'{key!r} is not a level key.')
    if not PACK_ID.match(pack_id) or len(pack_id) < 3 or pack_id.startswith('gunkata.'):
        raise ValueError(f'{pack_id!r} cannot be a pack id: lower-case words joined by "." or "-", like yourname.wardens '
                         '(ids under "gunkata." are the kit\'s own).')
    if not SET_NAME.match(set_name):
        raise ValueError(f'{set_name!r} cannot be an enemy set name: a capital letter, then 2 to 23 letters and digits.')
    if based_on not in ('Normal', 'Robots'):
        raise ValueError('A set is based on Normal or Robots.')
    module = Path(root) / 'gunkata' / 'levels' / f'{key}_enemies.py'
    if module.exists():
        raise ValueError(f'{module} already exists.')
    bases = ('henchman_1sh', 'henchman_2sh', 'henchman_4sh') if based_on == 'Normal' else ('robot_1sh', 'robot_2sh', 'robot_4sh')
    text = ENEMIES
    for old, new in (('@KEY@', key), ('@ID@', pack_id), ('@SET@', set_name), ('@NAME@', (name or set_name).replace("'", '')),
                     ('@AUTHOR@', author.replace("'", '')), ('@BASED_ON@', based_on), ('@NORMAL@', bases[0]),
                     ('@TOUGH@', bases[1]), ('@HEAVY@', bases[2])):
        text = text.replace(old, new)
    module.write_text(text, encoding='utf-8')
    return module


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
