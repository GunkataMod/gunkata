import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
from io import BytesIO
import json
from math import dist
import re
import unittest
from zipfile import ZipFile

from test_export import ogg_identification_fixture
import test_level_halo as halo_tests
from gunkata.export import build_scene
from gunkata.scenes import SONGS, song_scene

KEY = 'saga'
FULL = 196.905           # the recording's length: the chart is written to the whole song
DURATION = FULL
REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
SPEED = 3.0
# The body of each kind in the level's own pack, as the player sees it: (width, feet, top) in metres. Arms, guns
# and the scout's aerial are left out; a guard's is its blast shield.
BODY = {'Normal': (.6, 0.0, 1.94), 'Tough': (.62, 0.0, 2.1), 'ChuckNorris': (1.0, 0.0, 2.6), 'Shield': (.8, 0.0, 2.03),
        'Mounted Enemy': (1.0, 0.0, 1.94), 'FlyingBomb': (.5, 0.0, .5)}


def bunches(chart):
    """halo's measure of enemies bunched as the player sees them (test_level_halo.bunches), with this pack's bodies."""
    saved = dict(halo_tests.BODY)
    halo_tests.BODY.clear()
    halo_tests.BODY.update(BODY)
    try:
        return halo_tests.bunches(chart)
    finally:
        halo_tests.BODY.clear()
        halo_tests.BODY.update(saved)


class SagaLevelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from gunkata.levels import saga, saga_chart, saga_models, saga_sky, saga_stage, saga_world
        cls.saga, cls.models, cls.sky, cls.kit, cls.places = saga, saga_models, saga_sky, saga_stage, saga_world
        cls.chart = saga_chart.saga_chart(FULL)
        cls.bars = saga_chart.BARS
        cls.what = saga.plan(cls.chart)
        cls.where = cls.what['where']
        cls.world = saga.world_of(cls.chart, modkit=True)
        cls.stage = song_scene(KEY, FULL, modkit=True)[1]

    def t(self, bar, beat=1.0):
        return self.chart.time(self.chart.bar(bar, beat))

    def bar_of(self, seconds):
        return int(self.chart.beat_at(seconds) // 4) + 1

    def enemies(self):
        for seconds, row in self.chart.rows.items():
            for target in row['targets']:
                col, level = (int(v) for v in target['placement'].split(','))
                offset = [float(v) for v in target['enemyOffset'].split(',')]
                yield seconds, col * 3 + offset[0], level * 4 + offset[1], seconds * 3 + REACH[target['distance']] + offset[2], target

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
                        self.assertEqual(level['obstacleSet'], 'Hidden' if modkit else 'Rocks')
                        art = json.loads(archive.read(level['sharedLevelArt']))
                    for ranges in ('staticCullingRanges', 'dynamicCullingRanges'):
                        self.assertTrue(all(group['members'] for group in art[ranges]))

    # ---- the chart
    def test_the_chart_has_no_problems_and_is_balanced(self):
        self.assertEqual(self.chart.report()[1], [])
        self.assertEqual(self.chart.workout()[1], [])

    def test_the_bar_before_each_drop_holds_no_enemy_and_each_drop_lands_on_something_on_its_downbeat(self):
        busy = {self.bar_of(hit[0] + 1e-3) for hit in self.chart.hits}
        for name in ('drop1', 'drop2', 'drop3', 'drop4'):
            bar = self.bars[name]
            self.assertNotIn(bar - 1, busy, name)
            row = self.chart.rows.get(min(self.chart.rows, key=lambda at: abs(at - self.t(bar))))
            self.assertLess(min(abs(at - self.t(bar)) for at in self.chart.rows), .02, name)
            self.assertTrue(row['targets'] or row['obstacles'] or row.get('dynamic'), name)

    def test_the_trench_run_identity(self):
        """The dodge level of the nine: footwork, footwork with a shot, or shooting; strikes in one block only."""
        minutes = FULL / 60
        strikes = sorted(hit[0] for hit in self.chart.hits if hit[1] == 's')
        self.assertLessEqual(len(strikes), 12)
        for at in strikes:                                  # storming the bunker's door, and the last kick
            self.assertTrue(95 <= self.bar_of(at + 1e-3) <= 98 or abs(at - self.saga.LAST_HIT) < .01, f'{at:.2f}s')
        leans = squats = 0
        for seconds, row in self.chart.rows.items():
            things = [*row['obstacles'], *row.get('dynamic', ())]
            leans += len({o['placement'] for o in things if o['type'] == 'Sidestep'}) == 1
            squats += any(o['type'] != 'Sidestep' for o in things)
        self.assertGreaterEqual(leans / minutes, 22)
        self.assertGreaterEqual(squats / minutes, 6)
        # One verb per passage: most four-bar blocks are 85% one verb, and only the finale mixes all three.
        shares = re.findall(r'(\d+)% (?:of four-bar blocks give one verb|mix shooting)', self.chart.texture()[0][0])
        one, three = (float(v) for v in shares)
        self.assertGreaterEqual(one, 45)
        self.assertLessEqual(three, 5)
        # The strike block is a run, not single strikes handed to shots.
        self.assertTrue(all(b - a < 1.0 for a, b in zip(strikes[:-2], strikes[1:-2])))

    def test_no_strike_in_a_drumless_passage(self):
        # The intro (to bar 22) and the breakdown and its build (bars 55 to 70) have no drums.
        for hit in self.chart.hits:
            if hit[1] == 's':
                bar = self.bar_of(hit[0] + 1e-3)
                self.assertFalse(bar <= 22 or 55 <= bar <= 70, f'{hit[0]:.2f}s')

    def test_opposite_leans_are_never_closer_than_the_built_in_charts_allow(self):
        leans = []
        for seconds, row in sorted(self.chart.rows.items()):
            # The side of the lane, not the pillar: |L then |FL half a beat later is one held lean (a trench wall).
            sides = {'left' if 'Left' in o['placement'] else 'right' if 'Right' in o['placement'] else 'centre'
                     for o in row['obstacles'] if o['type'] == 'Sidestep'}
            if len(sides) == 1:
                leans.append((seconds, sides.pop()))
        for (a, left), (b, right) in zip(leans, leans[1:]):
            if left != right:
                self.assertGreaterEqual(b - a, .46)

    def test_the_body_and_the_hands_are_never_idle_for_seven_seconds(self):
        moments = sorted({round(hit[0], 2) for hit in self.chart.hits} |
                         {round(s, 2) for s, row in self.chart.rows.items() if row['obstacles'] or row.get('dynamic')})
        self.assertLess(moments[0], 6.0)
        self.assertLess(max(b - a for a, b in zip(moments, moments[1:])), 7.0)

    def test_nobody_is_bunched_on_top_of_anybody_else(self):
        # halo's measure (its first headset run: "a few too many enemies bunched up on top of each other").
        found = bunches(self.chart)
        minutes = FULL / 60
        for kind in ('covered', 'shooters', 'crowd', 'same spot'):
            self.assertEqual(found[kind], [], kind)
        self.assertLessEqual(len(found['guards']) / minutes, 2.05, found['guards'])
        self.assertLessEqual(len(found['guard and shooter']) / minutes, 5.35, found['guard and shooter'])

    def test_the_song_ends_on_a_guard_for_each_hand_on_the_last_kick_and_then_black(self):
        hits = sorted(self.chart.hits)
        self.assertEqual([hit[1] for hit in hits[-2:]], ['s', 's'])
        self.assertAlmostEqual(hits[-1][0], self.saga.LAST_HIT, places=3)
        self.assertEqual(self.saga.FAMILY.acts[-1][1].main, '000000')
        self.assertAlmostEqual(self.saga.FAMILY.acts[-1][0], self.saga.LAST_HIT, delta=.01)
        self.assertLess(self.saga.LEVEL.ends - self.saga.LAST_HIT, 3.0)
        self.assertGreater(FULL - self.saga.LEVEL.ends, 0)

    # ---- where enemies come from
    def test_every_raised_enemy_stands_on_a_platform(self):
        pads = [tuple(float(v) for v in member['point'].split(',')[:3]) for member in self.world.static
                if member['name'].startswith('SagaPad')]
        asked = [(x, y, z) for _, x, y, z, target in self.enemies()
                 if abs(y) > .5 and target['enemyType'] not in ('FlyingBomb', 'Mounted Enemy', 'Shield')]
        self.assertGreater(len(asked), 30)
        for x, y, z in asked:
            self.assertTrue(any(abs(x - a) < .3 and abs(y - b) < .2 and abs(z + .25 - c) < .6 for a, b, c in pads), (x, y, z))
        self.assertEqual(self.chart.perches, [])

    def test_the_ramp_troopers_appear_at_the_foot_of_the_crawlers_ramp(self):
        path = self.what['crawler']
        opens = self.what['ramp']
        self.assertGreaterEqual(len(self.chart.ramp), 2)
        for appears, x, z in self.chart.ramp:
            self.assertGreaterEqual(appears, opens)
            middle = self.kit.crawler_at(path, appears)
            self.assertLess(abs(z - middle), 2.5, f'{appears:.2f}s')            # the ramp is four metres long
            self.assertGreater(x, 2.5)                                           # on the crawler's side

    def test_the_crawler_never_crosses_the_lane(self):
        x = self.kit.CRAWLER_X - self.models.CRAWLER_HALF
        self.assertGreater(x - self.models.CRAWLER_RAMP_LONG * .7, 4.6)

    def test_whoever_drops_from_the_walker_lands_under_it(self):
        path = self.what['walker']
        self.assertEqual(len(self.chart.belly), 3)
        for appears, x, z in self.chart.belly:
            wx, wz = self.kit.walker_at(path, appears)
            self.assertEqual(wx, 0.0)
            self.assertLess(abs(z - wz), 5.0, f'{appears:.2f}s')
        self.assertLess(self.what['hatch'], min(at for at, _, _ in self.chart.belly))

    def test_the_walker_steps_over_the_lane_ahead_and_never_puts_a_foot_in_it_near_the_player(self):
        path = self.what['walker']
        at = path[0][0]
        while at < path[-1][0]:
            for x, z in self.kit.walker_feet(path, at):
                ahead = z - at * SPEED
                if abs(x) < 4.0 + 1.36:                                        # a foot is 2.7 m across: none of it within 4 m
                    self.assertTrue(ahead > 12.0 or ahead < 0.0, f'{at:.2f}s: a foot at x {x:.1f}, {ahead:.1f} m ahead')
            at += .05
        # It stands astride the lane from before the drop until the player is past it.
        astride = [at for at, x, _ in path if x == 0.0]
        self.assertLessEqual(min(astride), self.t(self.bars['drop2']))
        self.assertGreater(max(astride) * SPEED, path[0][2] + 4.0)

    def test_the_folk_log_has_a_bar_rising_inside_it_and_every_bar_and_pillar_has_a_shell(self):
        self.assertEqual(len(self.chart.trunks), 1)
        for at in self.chart.trunks:
            self.assertIn(round(at, 5), self.chart.prop_rows)
        shells = {}
        for member in self.world.static:
            if member['name'].startswith('ShellSaga'):
                x, _, z = (float(v) for v in member['point'].split(',')[:3])
                shells[(round(x, 3), round(z, 2))] = member['name']
        count = 0
        for row in self.chart.beat_data():
            for obstacle in row['obstacles']:
                count += 1
                z = round(float(row['time']) * 3 + .5, 2)
                found = [name for (x, at), name in shells.items() if abs(at - z) < .02]
                self.assertTrue(found, row['time'])
                self.assertIn(self.places.shell_style(self.where, z), found[0], row['time'])
        self.assertEqual(count, len(shells))
        for style in ('Desert', 'Ice', 'Forest'):
            points = [p for _, tri in self.world.models[f'ShellSaga{style}Pillar'].world_triangles() for p in tri if p[1] < 3.99]
            for axis in (0, 2):
                self.assertAlmostEqual(max(p[axis] for p in points) - min(p[axis] for p in points), .75, delta=.03, msg=style)
            points = [p for _, tri in self.world.models[f'ShellSaga{style}LimboShort'].world_triangles() for p in tri]
            self.assertGreaterEqual(min(p[1] for p in points if abs(p[0]) < 1.24), 1.374, style)

    # ---- the sky and the ending
    def test_the_suns_and_the_station_are_sky_objects(self):
        S = self.sky
        eye = (0.0, S.EYE, 0.0)
        for name in ('SagaSuns', 'SagaStation'):
            ride = self.world.models[name].children[0]
            points = [tuple(a - b for a, b in zip(p, ride.at)) for _, tri in ride.world_triangles() for p in tri]
            self.assertGreater(min(dist(p, eye) for p in points), 20.0, name)
            self.assertLess(max(dist(p, eye) for p in points), 44.0, name)    # inside what the game draws
            self.assertGreater(min(S.elevation(p) for p in points), 14.0, name)
        # The suns are gone before the docking bay, the station is up for the last drop and bursts on its moment.
        self.assertLess(self.what['suns'][1] * SPEED, self.where['bay'][0] + 3)
        fired = dict((name, seconds) for seconds, name in self.stage.events)
        self.assertAlmostEqual(fired['SagaStationGoes0'], self.t(self.bars['burst']), delta=.01)

    def test_the_level_closes_in_black(self):
        fired = dict((name, seconds) for seconds, name in self.stage.events)
        self.assertIn('SagaBlackoutRides', fired)
        self.assertLess(fired['SagaBlackoutRides'], self.saga.LAST_HIT)
        name, begins, _ = __import__('gunkata.lighting', fromlist=['family_phases']).family_phases(self.saga.FAMILY, FULL)[-1]
        self.assertEqual((self.stage.colors[name], *self.stage.lighting[name]), ('000000', '000000', '000000'))

    # ---- the places and their moments
    def test_each_change_of_place_is_on_a_section_change(self):
        self.assertAlmostEqual(self.where['bay'][0] + 6.0, self.t(self.bars['bay']) * SPEED, places=3)
        fired = dict((name, seconds) for seconds, name in self.stage.events)
        self.assertAlmostEqual(fired['SagaGeneratorBlastGoes'], self.t(self.bars['last2']), delta=.01)
        # The blast is before the forest, and the forest's trees are beyond the generator.
        self.assertLess(self.where['generator'], self.where['forest'][0])
        acts = [look for _, look in self.saga.FAMILY.acts]
        self.assertEqual(len({look.main for look in acts}), len(acts))

    def test_every_moving_prop_wakes_before_its_event_and_has_a_model_of_its_own(self):
        fired = {}
        for seconds, name in self.stage.events:
            if name.startswith('Saga'):
                fired.setdefault(name, seconds)
        placed = {}
        for group in self.stage.art['dynamicCullingRanges']:
            for member in group['members']:
                self.assertNotIn(member['name'], placed)
                placed[member['name']] = group['range']
        for signal, at in fired.items():
            owners = [name for name in placed if signal.startswith(name)]
            self.assertTrue(owners, signal)
            key = max(owners, key=len)
            lo, hi = (int(v) for v in placed[key].split(','))
            self.assertLessEqual(lo, int(at * 3 // 16), key)
            self.assertGreaterEqual(hi, int(at * 3 // 16), key)

    def test_no_stretch_of_the_song_goes_long_without_something_happening_in_the_world(self):
        happen = sorted({seconds for seconds, name in self.stage.events if name.startswith('Saga')})
        end = self.saga.LAST_HIT
        gaps = [(b - a, a) for a, b in zip([0.0, *happen], [*happen, end])]
        self.assertLess(max(gaps)[0], 12.0, f'{max(gaps)[1]:.1f}s')

    def test_the_default_build_brings_its_own_enemies_and_the_stock_build_does_not(self):
        from gunkata.scenes import LEVEL_PACKS
        level = self.saga.LEVEL
        self.assertEqual((level.modkit_enemy_set, level.enemy_set), ('Imperials', 'Robots'))
        self.assertEqual(LEVEL_PACKS[KEY], ('saga/packs/maintheme.imperials',))
        self.assertEqual(self.stage.enemy_set, 'Imperials')
        _, stage, _ = song_scene(KEY, FULL, modkit=False)
        self.assertEqual(stage.enemy_set, 'Robots')

    def test_the_set_pieces_are_fired_on_their_musical_moments(self):
        fired = dict((name, seconds) for seconds, name in self.stage.events)
        start, circle, falls = self.what['toppler']
        self.assertAlmostEqual(falls, self.t(53), places=3)                  # the second walker lands on the loudest bar
        self.assertAlmostEqual(fired['SagaFallerComes'], start, delta=.01)
        self.assertAlmostEqual(fired['SagaCatapultThrows'], self.t(80, 3), delta=.01)
        self.assertAlmostEqual(fired['SagaBunkerBlastGoes'], self.t(self.bars['blow']), delta=.01)
        self.assertAlmostEqual(fired['SagaDishFallsFalls'], self.t(self.bars['blow']), delta=.01)
        self.assertIn('SagaFireworksGoes', fired)
        self.assertGreater(fired['SagaFireworksGoes'], self.t(self.bars['burst']))
        self.assertLess(fired['SagaFireworksGoes'] + 1.8, self.saga.LAST_HIT + .5)

    def test_the_second_walker_falls_across_the_lane_and_the_player_ducks_under_its_keel(self):
        from gunkata.obstacle_shells import UNDERSIDE
        start, circle, falls = self.what['toppler']
        under = self.chart.fallen[0]
        self.assertAlmostEqual(under, self.t(55), places=3)                   # the shallow bar under its keel
        self.assertIn(round(under, 5), self.chart.prop_rows)                   # kept at every difficulty
        self.assertGreater(under - falls, 3.0)                                 # it is down well before the player is there
        self.assertGreaterEqual(self.kit.KEEL_LOW, UNDERSIDE['LimboTall'])     # nothing drawn lower than the bar's underside
        self.assertLess(self.kit.KEEL_LOW - UNDERSIDE['LimboTall'], .05)       # and the keel is where the bar is: fair
        zc = under * 3 + .5
        for seconds, x, y, z, target in self.enemies():                       # nobody stands in its wreck while it lies there
            if falls - 4 < seconds < under + 1:
                self.assertFalse(abs(z - zc) < 6.0 and abs(x) < 12.0, (seconds, x, z))


if __name__ == '__main__':
    unittest.main()
