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

    def test_it_is_one_of_the_hardest_levels_and_punches_where_the_music_punches(self):
        # The first headset run of this level (round 3): "Bioshock feels like the easiest one. And the song feels like it
        # should be the hardest one ... there's parts of the music where I could be punching, but it's just empty and I'm
        # just dodging a few pillars." Was 55 enemies a minute, 14.7 strikes, 55 trigger pulls and 29% rest bars (a
        # "dread" identity); now in the built-in charts' top third for density, at or above the hotel's strikes, the
        # gun busy, and rest only where the music stops or falls away.
        minutes = self.level.LEVEL.ends / 60
        played = [hit for hit in self.chart.hits if hit[0] < self.level.LEVEL.ends]
        self.assertTrue(68 <= len(played) / minutes <= 82, len(played) / minutes)
        strikes = [hit for hit in played if hit[1] == 's']
        # Round 4 (the push taken by the body) kept the punching: 78 strikes against the intensity chart's 81; its
        # polish gave three of the push's punches to the rise (a shot up out of the dip): 74, within a tenth.
        self.assertGreaterEqual(len(strikes) / minutes, 19.0)
        # A security bot (a flying bomb) is one trigger pull: it is shot down before it reaches the player.
        pulls = sum({'n': 1, 't': 2, 'c': 4, 'b': 1}.get(hit[1], 0) for hit in played)
        self.assertGreaterEqual(pulls / minutes, 68.0)
        busy = {self.bar_of(hit[0] + 1e-3) for hit in played}
        charted = range(5, self.bars['last'] + 1)
        rest = [bar for bar in charted if bar not in busy]
        self.assertLessEqual(len(rest) / len(charted), .19, rest)
        # Every bar the drums play loud (the drops and the grooves) with no enemy at all is a bar before a drop.
        loud = set(range(19, 35)) | set(range(39, 51)) | set(range(53, 61)) | set(range(73, 85)) | set(range(97, 112)) | set(range(113, 121))
        self.assertEqual(sorted(set(rest) & loud), [])
        # The punch is in the loud bars: a strike in at least one bar of every four-bar block of the drops and grooves.
        struck = {self.bar_of(hit[0] + 1e-3) for hit in strikes}
        for first in (21, 25, 45, 57, 81, 101, 105, 113, 117):
            self.assertTrue(struck & set(range(first, first + 4)), first)
        # Every push the drummer plays a sixteenth before beat 3 (the sheet's step-7 snare) in the drops is taken by
        # the body: a strike on it in the punch passages, a bar on it in the body passages (round 4, "take the push").
        squats = {round(s, 2) for s, row in self.chart.rows.items()
                  for o in (*row['obstacles'], *row.get('dynamic', ())) if o['type'] != 'Sidestep'}
        guards = {round(hit[0], 2) for hit in strikes}
        for bar in (12, 24, 26, 28, 46, 48, 58, 70, 72, 82, 94, 100, 102, 104, 106, 110, 112, 118):
            push = round(self.t(bar, 2.75), 2)
            self.assertTrue(push in squats or push in guards, bar)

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

    def test_a_passage_is_given_to_one_verb_and_strikes_are_cells_handed_to_shots(self):
        lines, flags = self.chart.texture()
        one, three = (float(v) for v in re.findall(r'(\d+)% ', lines[0])[:2])
        self.assertGreaterEqual(one, 40, lines[0])          # docs/patterns.md, "Feel": keep 40% or more; hand-offs and the pulse mix the rest
        # The push cell is three verbs in four bars on purpose (a swivel carrying shots, the dip, the punch): 15 at most,
        # the chart's own flag threshold.
        self.assertLessEqual(three, 15, lines[0])
        self.assertEqual(flags, [])
        beat = 60 / self.chart.bpm
        guards = sorted(round(hit[0], 3) for hit in self.chart.hits if hit[1] == 's')   # a guard for each hand counts twice
        # The punch is on the drums: every strike on a beat, the off-beat, or the push a sixteenth before 3.
        for g in guards:
            self.assertIn(round(self.chart.beat_at(g) % 1, 2), (0.0, .5, .75, 1.0), f'{g:.2f}s')
        offbeat = [g for g in guards if round(self.chart.beat_at(g) % 1, 2) in (.5, .75)]
        self.assertGreaterEqual(len(offbeat), 6)
        # Runs are cells: no run has a gap of a beat and a half between two strikes except the bar-84 fill, which
        # the drums play (1, 2.5, 3.5), and no run wanders over more than four different gaps.
        runs, run = [], [guards[0]]
        for a, b in zip(guards, guards[1:]):
            if b - a <= 3 * beat + .01:
                run.append(b)
            else:
                runs.append(run)
                run = [b]
        runs.append(run)
        for r in runs:
            gaps = {round((b - a) / beat, 2) for a, b in zip(r, r[1:]) if b - a > .02}
            self.assertLessEqual(len(gaps), 4, (r[0], sorted(gaps)))
            if 1.5 in gaps:
                self.assertEqual(self.bar_of(r[-1] + 1e-3), 84, r)
        # Lone strikes: the punch up out of the grown push cell's lean-and-dip (28, 110), the centre guard on bar
        # 100's push ahead of the giant's swivel, the arcade's door rush (54), the lean carrying a guard before the
        # glass tunnel's last one-two (59) and the air after the giant's solo (109); everything else in runs or both
        # hands at once. (12, 26 and 102 rise out of the dip into a shot: the polish after the outside review.)
        lone = [r[0] for r in runs if len(r) == 1]
        self.assertEqual(sorted(self.bar_of(g + 1e-3) for g in lone), [28, 54, 59, 100, 109, 110])
        self.assertGreaterEqual(max(len(r) for r in runs), 10)       # the giant's solo: the level's one long run
        # Handed over: 25 to 55 % of strikes have a shot as the moment just before or after, within two beats.
        moments = sorted({(round(hit[0], 3), 'shot' if hit[1] in 'ntc' else 'strike' if hit[1] == 's' else 'other') for hit in self.chart.hits}
                         | {(round(t, 3), 'dodge') for t, row in self.chart.rows.items() if row['obstacles'] or row.get('dynamic')})
        times = sorted({m[0] for m in moments})
        kinds = {t: {k for m, k in moments if m == t} for t in times}
        handed = 0
        strikes = [t for t in times if 'strike' in kinds[t]]
        for t in strikes:
            i = times.index(t)
            near = [times[j] for j in (i - 1, i + 1) if 0 <= j < len(times)]
            handed += any('shot' in kinds[u] and abs(u - t) <= 2 * beat + .01 for u in near)
        self.assertTrue(.25 <= handed / len(strikes) <= .55, handed / len(strikes))
        # Shape: centre guards and three widths; a guard two beats or less after another never on the same side.
        widths = {round(hit[2] * 3, 1) for hit in self.chart.hits if hit[1] == 's'}
        self.assertTrue({-.8, -.5, 0.0, .5, .8} <= widths, widths)
        sides = sorted((round(hit[0], 3), hit[2]) for hit in self.chart.hits if hit[1] == 's')
        for (a, x), (b, y) in zip(sides, sides[1:]):
            if .02 < b - a <= 2 * beat + .01 and x and y:
                self.assertNotEqual(x > 0, y > 0, f'{a:.2f}s')

    def test_shooters_stand_off_the_grid_like_a_crowd(self):
        # Most shooters a metre or two off their grid point (docs/patterns.md, "Feel"); doors and hatches exactly at theirs.
        shooters = [target for _, _, _, _, target in self.enemies() if target['enemyType'] in ('Normal', 'Tough', 'ChuckNorris')]
        off = [t for t in shooters if any(abs(float(v)) > .2 for v in t['enemyOffset'].split(',')[:3])]
        self.assertGreaterEqual(len(off) / len(shooters), .5)

    def test_the_body_works_at_least_as_hard_in_leans_and_squats_and_height_is_used_on_purpose(self):
        minutes = FULL / 60
        leans = sum(o['type'] == 'Sidestep' for row in self.chart.rows.values() for o in row['obstacles'])
        squats = sum(o['type'] != 'Sidestep' for row in self.chart.rows.values() for o in (*row['obstacles'], *row.get('dynamic', ())))
        strikes = sum(hit[1] == 's' for hit in self.chart.hits)
        # Up from the dread chart in strikes (62 in all); at least its leans (45); and round 4's squats: the swing
        # level ducks on the off-beats and the push (the intensity chart had 15).
        self.assertGreaterEqual(leans, 45)
        self.assertGreaterEqual(squats, 22)
        self.assertGreaterEqual(strikes / minutes, 17.0)          # 74 (round 4 polish: three punches became the rise)
        shooters = [hit for hit in self.chart.hits if hit[1] in 'ntc']
        raised = sum(hit[3] > 0 for hit in shooters) / len(shooters)
        self.assertTrue(.15 <= raised <= .30, raised)                  # was 41%: the boxes, balconies, gantries, the lunge

    def test_the_push_is_taken_in_the_knees_after_a_swivel_and_the_body_carries_targets(self):
        # Round 4's special thing (rapture_chart_r4): in the body passages the push is a dip under a shallow bar (in
        # the giant's and the theatre's a lean and a dip at once), and in the tubes and the giant's call it comes
        # after a swivel on beats 1 and 3 of the bar before, each lean carrying an enemy cued on its beat, one of them
        # dead ahead or across the body; then up into a punch on the kick of 4. (In the tubes the swivel is on the
        # kicks of 2 and 4: the first drop's one-two on bar 24's push would run through a pillar on beat 1.)
        rows = {round(s, 2): row for s, row in self.chart.rows.items()}
        def lean(seconds):
            row = rows.get(round(seconds, 2))
            sides = {o['placement'] for o in row['obstacles'] if o['type'] == 'Sidestep'} if row else set()
            return sides.pop() if len(sides) == 1 else None
        def bar_at(seconds):
            row = rows.get(round(seconds, 2))
            return bool(row) and any(o['type'] != 'Sidestep' for o in (*row['obstacles'], *row.get('dynamic', ())))
        for bar in (12, 26, 28, 70, 72, 94, 102, 110, 112):
            self.assertTrue(bar_at(self.t(bar, 2.75)), bar)
        for bar in (70, 72, 94, 102, 110, 112):                       # grown: a lean and a dip at once
            self.assertIsNotNone(lean(self.t(bar, 2.75)), bar)
        for bar, beats in ((26, (2, 4)), (28, (2, 4)), (102, (1, 3))):
            first, second = lean(self.t(bar - 1, beats[0])), lean(self.t(bar - 1, beats[1]))
            self.assertTrue(first and second and first != second, bar)
            carried = [target for when in beats for target in rows[round(self.t(bar - 1, when), 2)]['targets']]
            self.assertEqual(len(carried), 2, bar)
            ahead = [t for t in carried if t['distance'] == 'Near' and t['placement'].startswith('0,')]
            self.assertTrue(ahead, bar)
            # Up out of the dip on 4: the plain dip rises into a shot (the level's dip-and-rise), the grown lean-and-dip
            # into a punch.
            up = {round(hit[0], 2): hit[1] for hit in self.chart.hits if abs(hit[0] - self.t(bar, 4)) < .02}
            self.assertTrue(up and set(up.values()) <= (set('ntc') if bar in (26, 102) else {'s'}), (bar, up))
        # Two things at once: an enemy cued on a lean's or a bar's beat (was 5 in the intensity chart).
        carried = sum(1 for row in self.chart.rows.values() if row['targets'] and (row['obstacles'] or row.get('dynamic')))
        self.assertGreaterEqual(carried, 13)

    def test_the_polish_after_the_outside_review(self):
        """Round 4 polish: the dip on the push rises into a shot (12, 26, 102, and the core's last dip); the core's
        build has fewer squats and enemies in it; the loudest bars (114-117) are one two-bar cell stated twice; no
        lone deep squat in the lull of 17; the right hand never comes back within two beats in bar 60."""
        shots = [hit for hit in self.chart.hits if hit[1] in 'ntc']
        strikes = [hit for hit in self.chart.hits if hit[1] == 's']
        for bar in (12, 26, 102, 95):
            self.assertTrue([h for h in shots if abs(h[0] - self.t(bar, 4)) < .02], bar)
            self.assertFalse([h for h in strikes if abs(h[0] - self.t(bar, 4)) < .02], bar)
        core = [h for h in shots if self.t(90) - .01 <= h[0] < self.t(96) - .01]
        self.assertGreaterEqual(len(core), 2)
        squats = [s for s, row in self.chart.rows.items() for o in (*row['obstacles'], *row.get('dynamic', ()))
                  if o['type'] != 'Sidestep' and self.t(89) - .01 <= s < self.t(96) - .01]
        self.assertLessEqual(len(squats), 7)
        self.assertFalse([s for s, row in self.chart.rows.items() if row['obstacles'] and self.bar_of(s + 1e-3) == 17])
        def bar_hits(bar):
            start = self.t(bar)
            return sorted((round((h[0] - start) / self.chart.unit * 4) / 4, h[1], round(h[2] * 3, 1)) for h in self.chart.hits
                          if start - .01 <= h[0] < self.t(bar + 1) - .01)
        self.assertEqual(bar_hits(114), bar_hits(116))
        self.assertEqual(sorted({(b, k) for b, k, _ in bar_hits(115)}), sorted({(b, k) for b, k, _ in bar_hits(117)}))
        right = sorted(h[0] for h in strikes if h[2] > 0 and self.t(59) <= h[0] < self.t(61))
        self.assertTrue(all(b - a > 2 * self.chart.unit for a, b in zip(right, right[1:])), right)

    def test_the_security_bots_are_its_own_and_come_in_cells(self):
        """The second identity (rapture_chart_r4): what genesis and fates have none of. The security bots (flying bombs)
        come at the player's head, in the lane, about ten a minute of play, in every loud place of the journey; the
        city's tubes state their two-bar cell three times, the welcome hall shoots on every beat for three bars
        between its hatches, and the office puts one figure on each kick of 2 for three bars (feel_check: bars in a
        repeated cell, was 0%). It added to the level: strikes, leans and squats are what they were (75, 54, 23)."""
        minutes = self.level.LEVEL.ends / 60
        bots = [hit for hit in self.chart.hits if hit[1] == 'b']
        self.assertGreaterEqual(len(bots) / minutes, 9.0, len(bots))
        for when, _, x, *_ in bots:
            self.assertLessEqual(abs(x * 3), .51, f'{when:.2f}s')                  # in the lane: it comes at the player
        places = {name: range(first, last + 1) for name, first, last in
                  (('dive', 5, 8), ('city', 19, 34), ('hall', 41, 44), ('arcade', 55, 56), ('giant', 97, 103), ('dome', 115, 120))}
        for name, bars in places.items():
            self.assertTrue([b for b in bots if self.bar_of(b[0] + 1e-3) in bars], name)
        quiet = set(range(1, 5)) | set(range(15, 19)) | set(range(61, 65)) | set(range(85, 97))
        self.assertFalse([b for b in bots if self.bar_of(b[0] + 1e-3) in quiet])
        def rhythm(bar):
            start = self.t(bar)
            return sorted({round((h[0] - start) / self.chart.unit * 4) for h in self.chart.hits
                           if start - .01 <= h[0] < self.t(bar + 1) - .01})
        def kinds(bar):
            start = self.t(bar)
            return sorted((round((h[0] - start) / self.chart.unit * 4), h[1]) for h in self.chart.hits
                          if start - .01 <= h[0] < self.t(bar + 1) - .01)
        for bar in (29, 31, 33):                                    # the tubes' cell: a Near rush, then three bots
            self.assertEqual(rhythm(bar), [0, 4, 8, 12], bar)
            self.assertEqual([k for s, k in kinds(bar) if s > 0], ['b', 'b', 'b'], bar)
            self.assertEqual(rhythm(bar + 1), [0, 12], bar + 1)   # the push bar: a shot on its B, a riser on its kick of 4
        for bar in (41, 42, 43):
            self.assertEqual(rhythm(bar), [0, 4, 8, 12], bar)
        for bar in (85, 86, 87):
            self.assertEqual(rhythm(bar), [4], bar)
        strikes = sum(hit[1] == 's' for hit in self.chart.hits)
        leans = sum(o['type'] == 'Sidestep' for row in self.chart.rows.values() for o in row['obstacles'])
        squats = sum(o['type'] != 'Sidestep' for row in self.chart.rows.values() for o in (*row['obstacles'], *row.get('dynamic', ())))
        self.assertTrue(72 <= strikes <= 78, strikes)
        self.assertGreaterEqual(strikes + leans + squats, 152)

    def test_the_previous_chart_is_one_switch_away_and_still_builds(self):
        # rapture_chart.CHART = 'r3' plays the intensity chart of 2026-12-01 again; it must still build clean.
        from gunkata.levels import rapture
        self.assertEqual(self.places.CHART, 'r4')
        old = self.places.rapture_chart_r3(FULL)
        self.assertEqual(old.report()[1], [])
        self.assertEqual(len([hit for hit in old.hits if hit[1] == 's']), 81)
        world = rapture.world_of(old, modkit=True)
        self.assertEqual(world.padded, [])

    def test_no_strike_where_the_drums_stop_or_the_kick_is_out(self):
        # The horns alone (35-38), the drums stopped (51-52, 61-72, 96, 112) and the breakdown and its build (85-95):
        # the rests the music asks for, so that the punching around them stands out.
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
        # Centre guards one beat from a wide one (0.8 m) in the solo and the dome overlap a little as they run in:
        # inside a pure strike block, where nobody stands behind them to be shot (docs/charting.md, "Guards").
        self.assertLessEqual(len(found['guards']) / minutes, 2.2, found['guards'])
        self.assertLessEqual(len(found['guard and shooter']) / minutes, 5.35, found['guard and shooter'])

    # ---- where enemies stand
    def test_every_raised_enemy_stands_on_architecture_or_a_platform_and_none_stands_in_the_lane(self):
        pads = [(member['name'], tuple(float(v) for v in member['point'].split(',')[:3])) for member in self.world.static
                if member['name'].endswith('Pad') or 'HangingPad' in member['name']]
        asked = [(x, y, z) for _, x, y, z, target in self.enemies()
                 if abs(y) > .5 and target['enemyType'] not in ('FlyingBomb', 'Mounted Enemy', 'Shield')]
        self.assertGreater(len(asked), 30)
        for x, y, z in asked:
            if self.world.on_deck(x, y, z):                       # a gallery, a bridge, a box, a catwalk
                continue
            near = [name for name, (a, b, c) in pads if abs(x - a) < .3 and abs(y - b) < .2 and abs(z + .25 - c) < .6]
            self.assertTrue(near, (x, y, z))
            if abs(x) < 2.4:                                     # over the lane: hung from above, nothing standing in it
                self.assertTrue(all('Hanging' in name for name in near), (x, y, z))
        self.assertEqual(self.chart.perches, [])
        for name in [n for n in self.world.models if 'HangingPad' in n]:
            points = [p for _, tri in self.world.models[name].world_triangles() for p in tri]
            self.assertGreater(min(p[1] for p in points), -.5, name)

    def test_raised_enemies_stand_on_the_places_architecture_not_on_pads(self):
        # Galleries, bridges, boxes, catwalks registered by rapture_galleryfit, _hallfit and _corefit: no pad on a
        # stalk is left (docs/layout.md, "Raised enemies stand on architecture"; was 26 of 32 on pads).
        self.assertEqual(self.world.padded, [])
        left = [n for n in self.world.models if n in ('RaptureTubePad', 'RaptureBalconyPad', 'RaptureGantryPad') or 'HangingPad' in n]
        self.assertEqual(left, [])
        # And the floor pop-ins come out of something: a figure steps, climbs or drops onto most of their spots.
        entrances = [n for n in self.world.models if n.startswith(('RaptureStepOut', 'RaptureClimb', 'RaptureDrop', 'RaptureHFEnter', 'RaptureCoreIn'))]
        self.assertGreaterEqual(len(entrances), 60)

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
        def find(node, name):
            return node if node.name == name else next((f for c in node.children for f in [find(c, name)] if f), None)
        lintel = find(self.world.models['RaptureGuardian'], 'RaptureGuardianLintel')
        # It rests DOWN on its bar (the truth if every event were lost): lifted on Walks by one node, dropped on the
        # hit by another, each on its own event with no wait before it (docs/worlds.md, "Set pieces must survive a
        # restart").
        self.assertAlmostEqual(lintel.at[1], UNDERSIDE['LimboShort'] + .375, places=3)
        for name, signal in (('RaptureGuardianLintelUp', 'RaptureGuardianWalks'), ('RaptureGuardianLintelDrop', 'RaptureGuardianHits')):
            node = find(self.world.models['RaptureGuardian'], name)
            tweens = [c for c in node.components if c['type'] == 'ScriptedTween']
            self.assertEqual(len(tweens), 1, name)
            self.assertFalse(tweens[0]['Script'].startswith('W'), name)
            self.assertEqual([c['EventId'] for c in node.components if c['type'] == 'LevelEventReceiver'], [signal])
        self.assertAlmostEqual(self.fired['RaptureGuardianHits'], charge + .45, places=3)
        self.assertAlmostEqual(self.fired['RaptureGuardianCharges'], charge, places=3)
        self.assertAlmostEqual(self.fired['RaptureGuardianTurns'], turns, places=3)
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

    def test_every_change_is_its_own_event_with_no_wait_before_it_and_one_tween_to_a_node(self):
        # docs/worlds.md, "Set pieces must survive a restart": a step after a wait inside a script lands early, or not
        # at all after a restart. Every node carries at most one tween and one receiver, and no script starts with a
        # wait; a put-back (restore) comes only after the visible step.
        def walk(node):
            yield node
            for child in node.get('children', ()):
                yield from walk(child)
        count = 0
        for model in self.stage.art['propsDictionary']:
            for node in walk(model['object']):
                tweens = [c for c in node.get('components', ()) if c.get('type') == 'ScriptedTween']
                receivers = [c for c in node.get('components', ()) if c.get('type') == 'LevelEventReceiver']
                self.assertLessEqual(len(tweens), 1, node['name'])
                self.assertEqual(len(tweens), len(receivers), node['name'])
                for tween in tweens:
                    count += 1
                    self.assertFalse(tween['Script'].startswith('W'), node['name'])
        self.assertGreater(count, 300)
        # The set pieces on their moments, each by its own event.
        z, lands, opens = self.what['dock']
        self.assertAlmostEqual(self.fired['RaptureBathyDockLands'], lands, places=3)
        self.assertAlmostEqual(self.fired['RaptureBathyDockOpens'], opens, places=3)
        start, rises, end, raises, bolts, hand_up = self.what['giant']
        self.assertAlmostEqual(self.fired['RaptureBossClimbs'], rises, places=3)
        self.assertAlmostEqual(self.fired['RaptureSeaFallsFalls'], self.level.LAST, delta=.01)
        self.assertGreaterEqual(min(at for name, at in self.fired.items() if name.startswith('Rapture')), 1.3)

    def test_the_lights_of_the_city_come_on_on_the_first_drop(self):
        lit = sorted(at for name, at in self.fired.items() if name.startswith('RaptureTowerLit'))
        self.assertGreaterEqual(len(lit), 3)
        reveal, beat = self.t(self.bars['reveal']), 60 / self.chart.bpm
        self.assertAlmostEqual(lit[0], reveal, delta=.02)                       # the nearest on the drop's downbeat,
        self.assertLessEqual(lit[-1], reveal + len(lit) * beat * .5)           # then tower by tower on the half beats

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
        self.assertEqual((level.modkit_enemy_set, level.enemy_set), ('Revellers', 'Normal'))
        self.assertEqual(LEVEL_PACKS[KEY], ('rapture/packs/sunkencity.revellers',))
        self.assertEqual(self.stage.enemy_set, 'Revellers')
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
