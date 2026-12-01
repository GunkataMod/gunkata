import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
from io import BytesIO
import json
from math import dist
import re
from pathlib import Path
import unittest
from zipfile import ZipFile

from test_export import ogg_identification_fixture
import test_level_halo as halo_tests
from gunkata.export import build_scene
from gunkata.scenes import SONGS, song_scene

KEY = 'rapture'
FULL = 254.05            # the recording's length: the chart is written to the whole song
REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
SPEED = 3.0
# The body of each kind in the level's own pack, as the player sees it: (width, feet, top) in metres. Arms, guns
# and the thug's ears are left out; a guard's is its hatch.
BODY = {'Normal': (.6, 0.0, 1.95), 'Tough': (.75, 0.0, 2.15), 'ChuckNorris': (1.1, 0.0, 2.45), 'Shield': (1.0, 0.0, 2.02),
        'Mounted Enemy': (1.0, 0.0, 2.35), 'FlyingBomb': (.5, 0.0, .5)}
DROPS = ('reveal', 'welcome', 'arcade', 'guardian', 'giant_rises', 'climax')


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


class RaptureLevelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from gunkata.levels import rapture, rapture_chart, rapture_guardian, rapture_places, rapture_world
        cls.level, cls.places, cls.guardian, cls.frame, cls.world_module = rapture, rapture_chart, rapture_guardian, rapture_places, rapture_world
        cls.chart = rapture_chart.rapture_chart(FULL)
        cls.bars = rapture_chart.BARS
        cls.what = rapture.plan(cls.chart)
        cls.where = cls.what['where']
        cls.world = rapture.world_of(cls.chart, modkit=True)
        cls.stage = song_scene(KEY, FULL, modkit=True)[1]
        cls.fired = {}
        for seconds, name in cls.stage.events:
            cls.fired.setdefault(name, seconds)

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
                    draft, stage, _ = song_scene(KEY, FULL, modkit=modkit, difficulty=difficulty)
                    scene = build_scene(draft, title=SONGS[KEY][0], artist=SONGS[KEY][1],
                                        audio=ogg_identification_fixture(FULL), stage=stage)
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

    def test_the_density_is_that_of_dread_by_contrast_over_what_is_played(self):
        # Sparse stalking passages against dense ambushes: thinner than the other levels (58 to 70 a minute when
        # every bar mixed everything), never as thin as a level that forgot to happen.
        played = [hit for hit in self.chart.hits if hit[0] < self.level.LEVEL.ends]
        per_minute = len(played) / (self.level.LEVEL.ends / 60)
        self.assertGreater(per_minute, 50)
        self.assertLess(per_minute, 62)

    def test_the_bar_before_each_drop_holds_no_enemy_and_each_drop_lands_on_its_downbeat(self):
        busy = {self.bar_of(hit[0] + 1e-3) for hit in self.chart.hits}
        for name in DROPS:
            bar = self.bars[name]
            self.assertNotIn(bar - 1, busy, name)
            first = min(hit[0] for hit in self.chart.hits if hit[0] > self.t(bar) - .02)
            self.assertAlmostEqual(first, self.t(bar), delta=.02, msg=name)
        # Both hands only where the giant's hand goes up (and on the last kick); the other drops are ambushes.
        guards = [hit for hit in self.chart.hits if hit[1] == 's' and abs(hit[0] - self.t(self.bars['climax'])) < .02]
        self.assertEqual(len(guards), 2)
        for name in ('reveal', 'arcade', 'guardian'):           # out of a silence, they are already close
            near = [target for row in self.chart.rows.values() for target, act in zip(row['targets'], row.get('acts', ()))
                    if abs(act[0] - self.t(self.bars[name])) < .02 and target['distance'] == 'Near']
            self.assertGreaterEqual(len(near), 1, name)
            self.assertFalse([hit for hit in self.chart.hits if hit[1] == 's' and abs(hit[0] - self.t(self.bars[name])) < .02], name)

    def test_a_passage_is_given_to_one_verb_and_strikes_come_in_swing_runs(self):
        lines, flags = self.chart.texture()
        one, three = (float(v) for v in re.findall(r'(\d+)% ', lines[0])[:2])
        self.assertGreaterEqual(one, 60, lines[0])          # the built-in median; the mixed passages are the guardian and the dome
        self.assertLessEqual(three, 10, lines[0])
        self.assertEqual(flags, [])
        guards = sorted(round(hit[0], 3) for hit in self.chart.hits if hit[1] == 's')   # a guard for each hand counts twice
        beat = 60 / self.chart.bpm
        runs, run = [], [guards[0]]
        for a, b in zip(guards, guards[1:]):
            if b - a <= 3 * beat + .01:                               # a run breathes for a beat or two, never three
                run.append(b)
            else:
                runs.append(run)
                run = [b]
        runs.append(run)
        self.assertTrue(all(len(r) >= 2 for r in runs), runs)        # no lone strike: runs, or both hands at once
        in_four = sum(len(r) for r in runs if len(r) >= 4)
        self.assertGreaterEqual(in_four / len(guards), .6)
        self.assertGreaterEqual(max(len(r) for r in runs), 12)       # the guardian's run through the flood
        # Syncopated: guards a quarter beat off the beat (the push before 3) and on the half beat.
        offbeat = [g for g in guards if abs(self.chart.beat_at(g) % 1 - .75) < .02 or abs(self.chart.beat_at(g) % 1 - .5) < .02]
        self.assertGreaterEqual(len(offbeat), 10)
        # A guard two beats or less after another takes the other hand, or the second runs in hidden behind the first.
        sides = sorted((round(hit[0], 3), hit[2]) for hit in self.chart.hits if hit[1] == 's')
        for (a, x), (b, y) in zip(sides, sides[1:]):
            if .02 < b - a <= 2 * beat + .01:
                self.assertNotEqual(x > 0, y > 0, f'{a:.2f}s')

    def test_the_body_works_at_least_as_hard_in_leans_and_squats_and_height_is_used_on_purpose(self):
        minutes = FULL / 60
        leans = sum(o['type'] == 'Sidestep' for row in self.chart.rows.values() for o in row['obstacles'])
        squats = sum(o['type'] != 'Sidestep' for row in self.chart.rows.values() for o in (*row['obstacles'], *row.get('dynamic', ())))
        strikes = sum(hit[1] == 's' for hit in self.chart.hits)
        # Traded: fewer strikes than the old mixture (86), in runs, for more leans (was 7.1 a minute) and squats (1.9).
        self.assertGreaterEqual(leans / minutes, 9.0)
        self.assertGreaterEqual(squats / minutes, 3.0)
        self.assertGreaterEqual(strikes / minutes, 12.0)
        shooters = [hit for hit in self.chart.hits if hit[1] in 'ntc']
        raised = sum(hit[3] > 0 for hit in shooters) / len(shooters)
        self.assertTrue(.15 <= raised <= .30, raised)                  # was 41%: the boxes, balconies, gantries, the lunge

    def test_no_strike_where_the_drums_stop_or_the_kick_is_out(self):
        # The horns alone (35-38), the drums stopped (51-52, 61-72, 96, 112) and the breakdown and its build (85-95).
        quiet = set(range(35, 39)) | {51, 52, 96, 112} | set(range(61, 73)) | set(range(85, 96))
        for hit in self.chart.hits:
            if hit[1] == 's':
                self.assertNotIn(self.bar_of(hit[0] + 1e-3), quiet, f'{hit[0]:.2f}s')

    def test_every_strike_is_on_a_drum_and_every_shot_on_a_drum_or_a_note(self):
        path = Path(__file__).resolve().parents[1] / 'local-scenes' / 'rapture.accents.json'
        if not path.exists():
            self.skipTest('the accent map is made from the recording and is not in the repository')
        lines = self.chart.against(json.loads(path.read_text()))
        self.assertEqual(len(lines), 1, lines)
        strikes, shots = lines[0].split(';')
        for part in (strikes, shots):
            done, total = part.split(':')[1].strip().split('/')
            self.assertEqual(done, total, lines[0])

    def test_opposite_leans_are_never_closer_than_the_built_in_charts_allow(self):
        leans = []
        for seconds, row in sorted(self.chart.rows.items()):
            sides = {o['placement'] for o in row['obstacles'] if o['type'] == 'Sidestep'}
            if len(sides) == 1:
                leans.append((seconds, sides.pop()))
        for (a, left), (b, right) in zip(leans, leans[1:]):
            if left != right:
                self.assertGreaterEqual(b - a, .46)

    def test_the_body_and_the_hands_are_never_idle_for_seven_seconds(self):
        moments = sorted({round(hit[0], 2) for hit in self.chart.hits} |
                         {round(s, 2) for s, row in self.chart.rows.items() if row['obstacles'] or row.get('dynamic')})
        self.assertLess(moments[0], 6.0)
        played = [m for m in moments if m < self.level.LEVEL.ends]
        self.assertLess(max(b - a for a, b in zip(played, played[1:])), 7.0)

    def test_nobody_is_bunched_on_top_of_anybody_else(self):
        found = bunches(self.chart)
        minutes = FULL / 60
        for kind in ('covered', 'shooters', 'crowd', 'same spot'):
            self.assertEqual(found[kind], [], kind)
        self.assertLessEqual(len(found['guards']) / minutes, 2.05, found['guards'])
        self.assertLessEqual(len(found['guard and shooter']) / minutes, 5.35, found['guard and shooter'])

    # ---- where enemies stand
    def test_every_raised_enemy_stands_on_a_platform_and_none_stands_in_the_lane(self):
        pads = [(member['name'], tuple(float(v) for v in member['point'].split(',')[:3])) for member in self.world.static
                if member['name'].endswith('Pad') or 'HangingPad' in member['name']]
        asked = [(x, y, z) for _, x, y, z, target in self.enemies()
                 if abs(y) > .5 and target['enemyType'] not in ('FlyingBomb', 'Mounted Enemy', 'Shield')]
        self.assertGreater(len(asked), 30)
        for x, y, z in asked:
            near = [name for name, (a, b, c) in pads if abs(x - a) < .3 and abs(y - b) < .2 and abs(z + .25 - c) < .6]
            self.assertTrue(near, (x, y, z))
            if abs(x) < 2.4:                                     # over the lane: hung from above, nothing standing in it
                self.assertTrue(all('Hanging' in name for name in near), (x, y, z))
        self.assertEqual(self.chart.perches, [])
        for name in [n for n in self.world.models if 'HangingPad' in n]:
            points = [p for _, tri in self.world.models[name].world_triangles() for p in tri]
            self.assertGreater(min(p[1] for p in points), -.5, name)

    def test_every_obstacle_has_a_shell_in_the_style_of_its_place_and_no_wider_than_its_collider(self):
        from gunkata.obstacle_shells import UNDERSIDE
        shells = {}
        for member in self.world.static:
            if member['name'].startswith('ShellRapture'):
                x, _, z = (float(v) for v in member['point'].split(',')[:3])
                shells[(round(x, 3), round(z, 2))] = member['name']
        count = 0
        for row in self.chart.beat_data():
            for obstacle in row['obstacles']:
                count += 1
                z = round(float(row['time']) * 3 + .5, 2)
                found = [name for (x, at), name in shells.items() if abs(at - z) < .02]
                self.assertTrue(found, row['time'])
                self.assertIn(self.frame.shell_style(self.where, z), found[0], row['time'])
        self.assertEqual(count, len(shells))
        for style in ('Deco', 'Glass', 'Velvet', 'Iron'):
            name = f'ShellRapture{style}Pillar'
            if name not in self.world.models:
                continue
            points = [p for _, tri in self.world.models[name].world_triangles() for p in tri if p[1] < 3.99]
            for axis in (0, 2):
                self.assertLessEqual(max(p[axis] for p in points) - min(p[axis] for p in points), .75 + .03, style)
            for kind in ('LimboShort', 'LimboTall'):
                name = f'ShellRapture{style}{kind}'
                if name in self.world.models:
                    points = [p for _, tri in self.world.models[name].world_triangles() for p in tri]
                    self.assertGreaterEqual(min(p[1] for p in points if abs(p[0]) < 1.24), UNDERSIDE[kind] - .001, name)

    # ---- the guardian
    def test_the_guardian_brings_the_lintel_down_early_and_it_is_exactly_the_bar(self):
        from gunkata.obstacle_shells import UNDERSIDE
        G = self.guardian
        z_bar, walks, turns, charge, leaves = self.what['guardian']
        drill = self.chart.drill[0]
        self.assertIn(round(drill, 5), self.chart.prop_rows)                   # the bar rises inside it at every difficulty
        self.assertAlmostEqual(z_bar, drill * SPEED + .5, places=3)
        self.assertAlmostEqual(turns, self.t(self.bars['turns']), places=3)  # it turns on the kick-out bar
        self.assertAlmostEqual(charge, self.t(self.bars['charge']), places=3)  # and charges on the drop
        self.assertLessEqual(charge + .45 + .5, drill - 2.0)                  # the lintel is down before the bar starts to rise
        # The lintel is exactly the bar: 4 m across, 0.75 deep, its underside the bar's; the piers are its posts.
        lintel = next(c for c in self.world.models['RaptureGuardian'].children if c.name.endswith('Lintel'))
        pts = [p for mat, tri in lintel.world_triangles() for p in tri]
        xs, zs = [p[0] for p in pts if abs(p[1] - lintel.at[1]) < .38], [p[2] for p in pts if abs(p[1] - lintel.at[1]) < .38]
        self.assertAlmostEqual(min(xs), -2.0, delta=.02)
        self.assertAlmostEqual(max(xs), 2.0, delta=.02)
        self.assertLessEqual(max(zs) - min(zs), .78)
        self.assertGreaterEqual(min(p[1] for p in pts) - lintel.at[1] + UNDERSIDE['LimboShort'] + .375, UNDERSIDE['LimboShort'] - .001)
        piers = sorted(float(m['point'].split(',')[0]) for m in self.world.static if m['name'] == 'RaptureStump')
        self.assertEqual(piers, [-1.625, 1.625])
        # Nobody stands on the floor where the guardian lunges, nor just beyond it.
        for seconds, x, y, z, target in self.enemies():
            if abs(y) < .5 and target['enemyType'] not in ('Shield', 'FlyingBomb', 'Mounted Enemy'):
                self.assertFalse(-2.0 < z - z_bar < 6.0 and abs(x) < 4.5, f'{seconds:.2f}s')

    # ---- the descent and the dock
    def test_the_bathysphere_docks_and_opens_before_the_player_walks_through_it(self):
        z, lands, opens = self.what['dock']
        self.assertAlmostEqual(lands, self.t(self.bars['dock']), places=3)    # it comes down as the horns start alone
        self.assertLess(lands + 3.0, opens)
        self.assertLess(opens + 1.0, (z - 3.0) / SPEED)                        # wide open before the player is at the door
        for seconds, x, y, z_enemy, target in self.enemies():                  # nobody appears inside it
            if target['enemyType'] != 'Shield':
                self.assertFalse(abs(z_enemy - z) < 3.0 and abs(x) < 2.6, (seconds, x, z_enemy))

    def test_the_lights_of_the_city_come_on_on_the_first_drop(self):
        lit = [(name, at) for name, at in self.fired.items() if name.startswith('RaptureTowerLit')]
        self.assertGreaterEqual(len(lit), 3)
        for name, at in lit:
            self.assertAlmostEqual(at, self.t(self.bars['reveal']), delta=.01, msg=name)

    # ---- the ending
    def test_the_song_ends_on_a_guard_for_each_hand_on_the_last_kick_and_then_black(self):
        hits = sorted(self.chart.hits)
        self.assertEqual([hit[1] for hit in hits[-2:]], ['s', 's'])
        self.assertAlmostEqual(hits[-1][0], self.level.LAST, places=3)
        self.assertEqual(self.level.FAMILY.acts[-1][1].main, '000000')
        self.assertLess(self.level.LEVEL.ends - self.level.LAST, 3.0)
        self.assertTrue(200 <= self.level.LEVEL.ends <= 230)                   # 3:20 to 3:50 of play
        self.assertLess(FULL - self.level.LEVEL.ends, 45)                       # a shared copy is recognised as the recording
        self.assertIn('RaptureBlackoutRides', self.fired)
        self.assertLess(self.fired['RaptureBlackoutRides'], self.level.LAST)
        self.assertAlmostEqual(self.fired['RaptureSeaFallsFalls'], self.level.LAST, delta=.01)

    def test_the_end_window_is_beyond_where_the_player_stops(self):
        self.assertGreater(self.where['window'], self.level.LEVEL.ends * SPEED + 3.0)
        self.assertLess(self.where['window'] - self.t(self.bars['dome']) * SPEED, 45.0)   # inside what the game draws when it cracks
        cracks = [at for name, at in self.fired.items() if name.startswith('RaptureDomeCrack')]
        self.assertGreaterEqual(len(cracks), 6)
        self.assertGreaterEqual(min(cracks), self.t(self.bars['dome']) - .01)

    def test_the_giant_rises_ahead_on_the_last_drop_over_the_lane_and_inside_what_the_game_draws(self):
        from gunkata.levels import rapture_heart as H
        start, rises, end, raises, bolts, hand_up = self.what['giant']
        self.assertAlmostEqual(rises, self.t(self.bars['giant_rises']), places=3)
        self.assertAlmostEqual(hand_up, self.t(self.bars['climax']), places=3)
        body = self.world.models['RaptureBoss'].children[0].children[0]
        points = [p for _, tri in body.world_triangles() for p in tri]
        eye = (0.0, 1.65 - H.BOSS_FEET, -H.BOSS_AHEAD)
        self.assertLess(max(dist(p, eye) for p in points), 44.0)              # inside what the game draws
        self.assertGreater(min(p[1] for p in points) + H.BOSS_FEET, 4.05)    # over every shell and pillar of the lane
        # It comes to rest ahead of where the player stops, before the end window.
        self.assertGreater(self.where['boss'], self.level.LEVEL.ends * SPEED + 5.0)
        self.assertLess(self.where['boss'], self.where['window'] - 5.0)

    # ---- the places
    def test_each_change_of_place_is_on_a_section_change_and_has_its_own_look(self):
        self.assertAlmostEqual(self.where['city'][0], self.t(self.bars['reveal']) * SPEED, places=3)
        self.assertAlmostEqual(self.where['theatre'][0], self.t(self.bars['theatre']) * SPEED, places=3)
        self.assertAlmostEqual(self.where['office'][0], self.t(self.bars['office']) * SPEED, places=3)
        self.assertAlmostEqual(self.where['core'][0], self.t(self.bars['core']) * SPEED, places=3)
        acts = [look for _, look in self.level.FAMILY.acts]
        self.assertEqual(len({look.main for look in acts}), len(acts))

    def test_every_moving_prop_wakes_before_its_event_and_has_a_model_of_its_own(self):
        placed = {}
        for group in self.stage.art['dynamicCullingRanges']:
            for member in group['members']:
                self.assertNotIn(member['name'], placed)
                placed[member['name']] = group['range']
        for signal, at in self.fired.items():
            if not signal.startswith('Rapture'):
                continue
            owners = [name for name in placed if signal.startswith(name)]
            self.assertTrue(owners, signal)
            key = max(owners, key=len)
            lo, hi = (int(v) for v in placed[key].split(','))
            self.assertLessEqual(lo, int(at * 3 // 16), key)
            self.assertGreaterEqual(hi, int(at * 3 // 16), key)

    def test_no_stretch_of_the_song_goes_long_without_something_happening_in_the_world(self):
        happen = sorted({seconds for seconds, name in self.stage.events if name.startswith('Rapture')})
        gaps = [(b - a, a) for a, b in zip([0.0, *happen], [*happen, self.level.LAST])]
        self.assertLess(max(gaps)[0], 16.0, f'{max(gaps)[1]:.1f}s')

    def test_the_route_is_lined_on_both_sides_every_eight_metres(self):
        z = 0.0
        while z < self.level.LEVEL.ends * SPEED - 8:
            for side in (-1, 1):
                near = [m for m in self.world.static
                        if z <= float(m['point'].split(',')[2]) < z + 9
                        and (2.5 < side * float(m['point'].split(',')[0]) < 18.0
                             or any(w in m['name'] for w in ('Rib', 'Arch', 'Bulkhead', 'OfficeDoor')))]
                self.assertTrue(near, f'{z:.0f} m, side {side}')
            z += 8.0

    # ---- the level's own enemies, and its public text
    def test_the_default_build_brings_its_own_enemies_and_the_stock_build_does_not(self):
        from gunkata.scenes import LEVEL_PACKS
        level = self.level.LEVEL
        self.assertEqual((level.modkit_enemy_set, level.enemy_set), ('Splicers', 'Normal'))
        self.assertEqual(LEVEL_PACKS[KEY], ('rapture/packs/sunkencity.splicers',))
        self.assertEqual(self.stage.enemy_set, 'Splicers')
        _, stage, _ = song_scene(KEY, FULL, modkit=False)
        self.assertEqual(stage.enemy_set, 'Normal')

    def test_the_public_text_is_generic_and_the_source_is_recorded(self):
        from gunkata.levels import rapture_enemies
        pack = rapture_enemies.enemy_pack()
        words = ('bioshock', 'rapture', 'ryan', 'big daddy', 'little sister', 'fontaine', 'atlas', 'splicer ', 'adam')
        public = ' '.join((self.level.LEVEL.title, self.level.LEVEL.briefing[1], rapture_enemies.PACK_ID, pack.description)).lower()
        for word in words:
            self.assertNotIn(word, public)
        source = Path(self.level.__file__).read_text()
        self.assertIn('# Source recording: https://www.youtube.com/watch?v=yebo5ILBMC0', source)


if __name__ == '__main__':
    unittest.main()
