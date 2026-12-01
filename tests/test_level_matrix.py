import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
from io import BytesIO
import json
import unittest
from zipfile import ZipFile

from test_export import ogg_identification_fixture
import test_level_halo as halo_tests
from gunkata.export import build_scene
from gunkata.scenes import SONGS, song_scene

KEY = 'matrix'
FULL = 285.4             # the recording's length
REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
SPEED = 3.0
# The body of each kind in the level's own pack, as the player sees it: (width, feet, top) in metres. Arms and guns
# are left out; a guard's is his riot shield.
BODY = {'Normal': (.55, 0.0, 1.97), 'Tough': (.75, 0.0, 2.25), 'ChuckNorris': (.6, 0.0, 2.33), 'Shield': (.75, 0.0, 2.2),
        'Mounted Enemy': (1.0, 0.0, 2.25), 'FlyingBomb': (.5, 0.0, .5)}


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


class MatrixLevelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from gunkata.levels import matrix, matrix_chart, matrix_models, matrix_places, matrix_stage
        cls.matrix, cls.models, cls.places, cls.kit = matrix, matrix_models, matrix_places, matrix_stage
        cls.duration = matrix.LEVEL.ends
        cls.chart = matrix_chart.matrix_chart(cls.duration)
        cls.bars = matrix_chart.BARS
        cls.what = matrix.plan(cls.chart)
        cls.where = cls.what['where']
        cls.world = matrix.world_of(cls.chart, modkit=True)
        cls.stage = song_scene(KEY, cls.duration, modkit=True)[1]
        cls.fired = {name: seconds for seconds, name in cls.stage.events}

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
                    draft, stage, _ = song_scene(KEY, self.duration, modkit=modkit, difficulty=difficulty)
                    scene = build_scene(draft, title=SONGS[KEY][0], artist=SONGS[KEY][1],
                                        audio=ogg_identification_fixture(self.duration), stage=stage)
                    with ZipFile(BytesIO(scene)) as archive:
                        level = json.loads(archive.read('level.pw'))
                        self.assertEqual(level['sceneDisplayName'], SONGS[KEY][0])
                        self.assertIsInstance(level['previewTime'], int)
                        self.assertEqual(level['obstacleSet'], 'Hidden' if modkit else 'Rocks')
                        art = json.loads(archive.read(level['sharedLevelArt']))
                    for ranges in ('staticCullingRanges', 'dynamicCullingRanges'):
                        self.assertTrue(all(group['members'] for group in art[ranges]))

    def test_the_public_text_names_nothing_it_should_not(self):
        level = self.matrix.LEVEL
        text = ' '.join((level.title, level.briefing[1], level.modkit_enemy_set, self.matrix.PACK_ID)).lower()
        for word in ('matrix', 'neo', 'smith', 'trinity', 'morpheus', 'zion', 'nebuchadnezzar'):
            self.assertNotIn(word, text.replace('system failure', ''))

    # ---- the chart
    def test_the_chart_has_no_problems_and_is_balanced(self):
        self.assertEqual(self.chart.report()[1], [])
        self.assertEqual(self.chart.workout()[1], [])

    def test_density_is_like_the_other_levels(self):
        count = sum(len(row['targets']) for row in self.chart.rows.values())
        self.assertTrue(55 <= count * 60 / self.duration <= 66, count)

    def test_the_bar_before_each_big_jump_holds_no_enemy_and_the_freeway_lands_on_a_guard_for_each_hand(self):
        # Bullet time (the rechart): the lobby's drop and the crash land on a Near burst; only the landing on the
        # trailer (bar 96) keeps a guard for each hand, the bookend of the one at the end (bar 138).
        busy = {self.bar_of(hit[0] + 1e-3) for hit in self.chart.hits}
        for name in ('drop1', 'crash', 'freeway'):
            bar = self.bars[name]
            self.assertNotIn(bar - 1, busy, name)
        guards = [hit for hit in self.chart.hits if hit[1] == 's' and abs(hit[0] - self.t(self.bars['freeway'])) < .02]
        self.assertEqual(len(guards), 2)
        appears = self.chart.time(self.chart.bar(self.bars['crash']) - self.chart.pop_lead)      # pop-ins appear early
        near = [target for seconds, row in self.chart.rows.items() for target in row['targets']
                if target['distance'] == 'Near' and abs(seconds - appears) < .02]
        self.assertGreaterEqual(len(near), 3)            # the crash's downbeat: a Near burst

    def test_no_strike_where_the_drums_are_out(self):
        # The intro (to bar 13), the shaft (54-57), the drop-out (80-81) and the leap (95) have no drums.
        for hit in self.chart.hits:
            if hit[1] == 's':
                bar = self.bar_of(hit[0] + 1e-3)
                self.assertFalse(bar <= 13 or 54 <= bar <= 57 or bar in (80, 81, 95), f'{hit[0]:.2f}s')

    def test_nobody_in_the_shaft_and_nobody_in_the_air_over_the_gap(self):
        shaft, gap = self.where['shaft'], self.where['gap']
        for seconds, x, y, z, target in self.enemies():
            self.assertFalse(shaft[0] - 1 < z < shaft[1] + 1, f'{seconds:.2f}s')
            self.assertFalse(gap[0] - .5 < z < gap[1] + .5, f'{seconds:.2f}s')

    # The kung-fu blocks (bars, inclusive): the lobby's centred backbeat, the roof peak (backbeat, tresillo, both-hands
    # accents), the freeway's one-hand doubles on the snares of 102, the climax's doubles, the code's both-hands finale.
    BLOCKS = {'lobby': (24, 27, 8), 'roof': (72, 77, 14), 'freeway': (102, 103, 6), 'climax': (128, 129, 8),
              'code': (136, 138, 6)}

    def test_the_strikes_come_in_kung_fu_blocks_never_alone(self):
        # Bullet time is also the kung-fu film: the strikes are five blocks that grow toward the roof and the climax
        # (plus the landing at 96), not one strike a bar. This replaces the house rule of 21 a minute in runs of four.
        minutes = self.duration / 60
        strikes = sorted(hit[0] for hit in self.chart.hits if hit[1] == 's')
        self.assertTrue(10.0 <= len(strikes) / minutes <= 15.0, len(strikes) / minutes)
        inside = 0
        for name, (first, last, least) in self.BLOCKS.items():
            block = [s for s in strikes if first <= self.bar_of(s + 1e-3) <= last]
            self.assertGreaterEqual(len(block), least, name)
            inside += len(block)
        self.assertGreaterEqual(inside / len(strikes), .9)
        self.assertGreater(len([s for s in strikes if 72 <= self.bar_of(s + 1e-3) <= 77]),
                           len([s for s in strikes if 24 <= self.bar_of(s + 1e-3) <= 27]))   # it grows
        beat = 60 / 137
        for i, s in enumerate(strikes):                            # no lone strike: another within two beats
            self.assertTrue(any(abs(s - other) <= 2 * beat + .01 for j, other in enumerate(strikes) if j != i), f'{s:.2f}s')

    def test_it_is_bullet_time_near_range_and_lean_shots_and_no_less_footwork(self):
        targets = [(seconds, target) for seconds, row in self.chart.rows.items() for target in row['targets']
                   if target['enemyType'] not in ('Shield', 'FlyingBomb', 'Mounted Enemy')]
        near = sum(target['distance'] == 'Near' for _, target in targets) / len(targets)
        self.assertTrue(.30 <= near <= .50, near)
        minutes = self.duration / 60
        leans = sum(1 for row in self.chart.rows.values() for o in row['obstacles'] if o['type'] == 'Sidestep')
        squats = sum(1 for row in self.chart.rows.values() for o in row['obstacles'] if o['type'] != 'Sidestep')
        # Bullet time is ducking under fire: twice the old chart's 13 duck bars (the bullet dodge, a prop row, is not
        # counted here), and the lean-shots of the old corridors given over to duck-shots.
        self.assertGreaterEqual(squats, 24)
        self.assertGreaterEqual(squats / minutes, 5.8)
        self.assertGreaterEqual(leans, 25)

    def test_opposite_leans_are_never_closer_than_two_beats(self):
        leans = []
        for seconds, row in sorted(self.chart.rows.items()):
            sides = {o['placement'] for o in row['obstacles'] if o['type'] == 'Sidestep'}
            if len(sides) == 1:
                leans.append((seconds, sides.pop()))
        for (a, left), (b, right) in zip(leans, leans[1:]):
            if left != right:
                self.assertGreaterEqual(b - a, 2 * 60 / 137 - .01)

    def test_the_body_and_the_hands_are_never_idle_for_seven_seconds_while_the_drums_play(self):
        moments = sorted({round(hit[0], 2) for hit in self.chart.hits} |
                         {round(s, 2) for s, row in self.chart.rows.items() if row['obstacles'] or row.get('dynamic')})
        self.assertLess(moments[0], 6.0)
        for a, b in zip(moments, moments[1:]):
            # The ride up the shaft (bars 54 to 57, the drums stopped) is a rest on purpose: the blast and the climb.
            if self.t(14) < a < self.t(138) and not self.t(52) < a < self.t(58):
                self.assertLess(b - a, 7.5, f'{a:.2f}s')

    def test_nobody_is_bunched_on_top_of_anybody_else(self):
        found = bunches(self.chart)
        minutes = self.duration / 60
        for kind in ('covered', 'shooters', 'crowd', 'same spot'):
            self.assertEqual(found[kind], [], kind)
        # Guards that overlap on screen are allowed only inside the kung-fu blocks, where no shooter stands behind
        # them (docs/patterns.md, Shred); everywhere else, as before, at most 2.05 a minute.
        inside = lambda pair: any(first <= self.bar_of(pair[0] + 1e-3) <= last + 1 for first, last, _ in self.BLOCKS.values())
        outside = [pair for pair in found['guards'] if not inside(pair)]
        self.assertLessEqual(len(outside) / minutes, 2.05, outside)
        self.assertLessEqual(len(found['guard and shooter']) / minutes, 5.35, found['guard and shooter'])

    # ---- where enemies stand
    def test_every_raised_enemy_stands_on_a_platform_the_mezzanine_or_the_overpass(self):
        pads = [tuple(float(v) for v in member['point'].split(',')[:3]) for member in self.world.static
                if member['name'].startswith('MatrixPad')]
        for _, x, y, z, target in self.enemies():
            if abs(y) < .5 or target['enemyType'] in ('FlyingBomb', 'Mounted Enemy', 'Shield'):
                continue
            on_pad = any(abs(x - a) < .3 and abs(y - b) < .2 and abs(z + .25 - c) < .6 for a, b, c in pads)
            mezzanine = z < self.where['doors'] and abs(x) >= self.models.BALCONY_EDGE + .3
            overpass = abs(z - self.where['overpass']) < 4.8 and abs(y - 4.0) < .05
            self.assertTrue(on_pad or mezzanine or overpass, (x, y, z))
        self.assertEqual(self.chart.perches, [])

    def test_on_the_freeway_everybody_stands_on_the_trailer_a_car_roof_or_the_raised_lane(self):
        cars = [tuple(float(v) for v in member['point'].split(',')[:3]) for member in self.world.static
                if member['name'].startswith(('MatrixCar', 'MatrixWreck'))]
        start = self.where['freeway'][0]
        for seconds, x, y, z, target in self.enemies():
            if z < start or abs(y) > .5 or target['enemyType'] in ('FlyingBomb', 'Mounted Enemy'):
                continue
            if abs(x) <= self.models.DECK_HALF:
                continue                                                      # on the deck: it rides under the player
            if x >= self.models.RAMP_IN:
                continue
            self.assertTrue(any(abs(x - a) < .5 and abs(z - c) < 1.0 and abs(b - self.matrix_palette().ROAD) < .01 for a, b, c in cars),
                            f'{seconds:.2f}s at x {x:.1f}')

    @staticmethod
    def matrix_palette():
        from gunkata.levels import matrix_palette
        return matrix_palette

    def test_riders_ride_the_raised_lane(self):
        riders = [x for _, x, _, z, target in self.enemies() if target['enemyType'] == 'Mounted Enemy']
        self.assertGreaterEqual(len(riders), 3)
        for x in riders:
            self.assertTrue(self.models.RAMP_IN + .8 < x < self.models.RAMP_OUT - .8, x)

    def test_every_leaping_agent_lands_before_its_enemy_appears(self):
        self.assertGreaterEqual(len(self.chart.leaps), 12)
        for index, (appears, x, z) in enumerate(self.chart.leaps):
            name = f'MatrixLeap{index}Leaps'
            self.assertLess(self.fired[name] + .2 + .38 + .34, appears)
            self.assertGreater(self.fired[name] + .2 + .38 + .34, appears - .15)

    def test_every_bar_and_pillar_has_a_shell_in_the_style_of_its_place(self):
        shells = {}
        for member in self.world.static:
            if member['name'].startswith('ShellMatrix'):
                x, _, z = (float(v) for v in member['point'].split(',')[:3])
                shells[(round(x, 3), round(z, 2))] = member['name']
        count = 0
        for row in self.chart.beat_data():
            for obstacle in row['obstacles']:
                count += 1
                z = round(float(row['time']) * 3 + .5, 2)
                found = [name for (x, at), name in shells.items() if abs(at - z) < .02]
                self.assertTrue(found, row['time'])
                self.assertIn(self.places.place_of(self.where, z), found[0], row['time'])
        self.assertEqual(count, len(shells))
        for style in ('Lobby', 'Roof', 'Freeway'):
            points = [p for _, tri in self.world.models[f'ShellMatrix{style}Pillar'].world_triangles() for p in tri if .05 < p[1] < 3.99]
            for axis in (0, 2):
                self.assertLessEqual(max(p[axis] for p in points) - min(p[axis] for p in points), .75 + .03, style)
            bar = self.world.models.get(f'ShellMatrix{style}LimboShort')
            if bar:
                points = [p for _, tri in bar.world_triangles() for p in tri]
                self.assertGreaterEqual(min(p[1] for p in points if abs(p[0]) < 1.24), 1.371, style)   # 3 mm proud of the collider at most

    # ---- the set pieces
    def test_the_bullets_are_ducked_in_the_silence_and_the_helicopter_hits_the_tower_on_the_biggest_jump(self):
        self.assertEqual(len(self.chart.dodge), 1)
        self.assertEqual(self.bar_of(self.chart.dodge[0] + 1e-3), self.bars['dodge'] + 1)
        self.assertIn(round(self.chart.dodge[0], 5), self.chart.prop_rows)
        rise, fire, crash, _ = self.what['heli']
        self.assertAlmostEqual(crash, self.t(self.bars['crash']), places=4)
        self.assertAlmostEqual(self.matrix.FAMILY.peak, crash, delta=.01)
        self.assertTrue(all(rise < at < self.t(self.bars['dodge']) for at in fire))

    def test_the_elevator_blows_as_the_drums_stop_and_the_freeway_starts_on_the_return(self):
        self.assertAlmostEqual(self.fired['MatrixElevatorBlastGoes'], self.t(self.bars['stop']), places=3)
        self.assertAlmostEqual(self.where['gap'][1] + .5, self.t(self.bars['freeway']) * SPEED, places=3)
        start, end = self.what['flatbed']
        self.assertLess(start, self.t(self.bars['freeway']))

    def test_the_trailer_deck_is_under_the_player_and_clear_of_every_bar_post(self):
        M = self.models
        self.assertLess(M.DECK_HALF, 1.25)                                   # a bar's posts stand from x 1.25
        self.assertLessEqual(M.DECK_BACK, -2.0)
        self.assertGreaterEqual(M.DECK_FRONT, 14.0)                         # a Middle pop-in in the lane stands on it

    def test_the_level_ends_in_the_booth_and_in_black_within_the_installers_window(self):
        level = self.matrix.LEVEL
        self.assertGreater(level.ends, FULL - 45.0)
        self.assertLess(level.ends - self.matrix.RING, 2.5)
        self.assertLess(self.fired['MatrixBlackoutRides'], self.matrix.BLACK)
        self.assertEqual(self.matrix.FAMILY.acts[-1][1].main, '000000')
        booth = self.where['phone']
        self.assertAlmostEqual(booth, self.matrix.RING * SPEED + .9, places=3)
        last = max(self.chart.rows)
        self.assertLess(last, self.matrix.RING)

    def test_every_moving_prop_wakes_before_its_event(self):
        for member, wake, until in self.world.active:
            self.assertLessEqual(wake, until)
        names = [entry for _, entry in self.world.events]
        self.assertEqual(len(names), len(set(names)))


if __name__ == '__main__':
    unittest.main()
