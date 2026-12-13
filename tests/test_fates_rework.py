"""Check the optional 15b chart against its movement score and the supporting world."""
import math
import os
import re
import unittest
from collections import Counter
from unittest.mock import patch

from tests import sequence_fixture, skeleton_fixture  # synthetic game data
from gunkata.design.load import load_design
from gunkata.design.to_chart import _targets
from gunkata.levels import fates
from gunkata.levels.fates_rework import DESIGN, WORLD, adjusted_design
from gunkata.levels.fates_rework_setpieces import cue_time, read_cues

DURATION = 202.501
RANKS = {'R5': 137.19, 'R6': 188.59}
PAIRS = {'R4': 113.40}
APPROACH = 1.25
COUNTS = Counter(pillar=52, duck=28, shot=124, punch=80)   # take 15b, including the gate pickups and six recovered notes


class FatesReworkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, {'GUNKATA_FATES_REWORK': '1', 'GUNKATA_FATES_DRESS': ''}):
            cls.chart, _, cls.stage = fates.build(DURATION)
        cls.design = adjusted_design(load_design(DESIGN))
        cls.t = cls.design.song.t
        cls.enemies = sorted((r for r in cls.design.rows if r['kind'] == 'enemy'), key=lambda r: r['t'])
        cls.obstacles = [r for r in cls.design.rows if r['kind'] == 'obstacle']
        cls.punches = [r for r in cls.enemies if r['role'] == 'punch']
        cls.shots = [r for r in cls.enemies if r['role'] == 'shoot']

    def test_chart_matches_the_paper_due_grid(self):
        self.assertFalse(self.chart.report()[1])
        targets = _targets(self.chart)
        self.assertEqual(len(targets), 207)           # 204 enemies and three turrets
        self.assertEqual(Counter(t['enemyType'] for _, t, _ in targets)['Shield'], 50)
        targets = [x for x in targets if x[1]['enemyType'] != 'Normal Turret']
        self.assertCountEqual([round(act[0], 6) for _, _, act in targets],
                              [round(self.t(r['bar'], r['beat']), 6) for r in self.enemies])
        self.assertEqual(sum(len(row['obstacles']) + len(row.get('dynamic', [])) for row in self.chart.rows.values()),
                         len(self.obstacles))          # take 12: prop-carried leans are rising posts

    def test_every_move_on_its_score_time(self):
        """Each row names the score move it realises; it is due (or met) within 20 ms of that time. Of the score's 200
        moves (the rise excluded) 195 are on the chart (take 13): the 0.35 s lean (too early to see), three shots whose every
        stand is blanked by the duck shell ahead (97.60, 146.55, 172.73) and the lean at 133.49 (0.30 s after a post on
        the other side: travel) are not; 16 leans are realised as the shots of a swept row on their stresses."""
        counts = Counter()
        for r in self.enemies + self.obstacles:
            m = re.search(r'score (\w[\w-]*) (\d+\.\d\d)', r['note'])
            self.assertTrue(m, r['note'])
            self.assertLessEqual(abs(r['t'] - float(m.group(2))), .0201, r['note'])
            counts['punch' if r['role'] == 'punch' else r['what'] if r['kind'] == 'obstacle' else 'shot'] += 1
        # take 13: two leans turned into ducks (69.52, 166.55); 16 leans restaged as rows (their stresses are shots), 7 as
        # rushers, one (133.49) as travel; ranks of three and the mirrored pair count each man
        self.assertEqual(counts, COUNTS)

    def test_return_notes_have_their_own_clear_ledge(self):
        """A dropped answer used to disappear from both the chart and the expected counts."""
        for due in (85.16, 88.40, 138.38, 175.14, 177.43, 184.76):
            with self.subTest(due=due):
                shot, = [r for r in self.shots if abs(r['t'] - due) < .005]
                self.assertEqual(shot['what'], 'grunt')
                self.assertTrue(shot['anchor'].startswith('return balcony'))
                self.assertGreater(shot['y'], 2)
                self.assertLessEqual(math.degrees(math.atan2(shot['y'] + 1.05 - 1.65, shot['ahead'])), 20)
        for due in (22.10, 85.82, 93.73, 185.36, 187.05):
            guard, = [r for r in self.punches if abs(r['t'] - due) < .005]
            self.assertEqual((guard['what'], guard['seq']), ('jackal', 'shield'))

    def test_return_bays_support_each_shot_and_leave_the_lane_open(self):
        from gunkata.levels.fates_rework_places import return_bay
        from gunkata.places import Geo

        pickups = [r for r in self.shots if r['anchor'].startswith(('return balcony (take 15b)', 'recess (take 15b)'))]
        self.assertEqual(len(pickups), 19)
        for r in pickups:
            with self.subTest(at=r['t']):
                g = Geo()
                return_bay(g, r)
                x, y, z = r['x'], r['y'], r['world_z']
                boxes = [b for b, _ in g.solids]
                self.assertTrue(boxes)
                if y > 0:
                    self.assertTrue(any(x0 < x < x1 and z0 < z < z1 and y1 == y
                                        for x0, x1, _, y1, z0, z1 in boxes))
                for x0, x1, y0, y1, z0, z1 in boxes:
                    self.assertTrue(x1 <= -1 or x0 >= 1 or y0 >= 2)
                    if x0 <= x <= x1 and z0 <= z <= z1:
                        self.assertLessEqual(y1, y)
                    if r['arrival'] == 'drop':
                        self.assertTrue(x1 < x - .4 or x0 > x + .4)

    def test_no_four_hit_and_standing_guards(self):
        """Take 14: no four-hit at all (the pack's rolling four-hit cannot be punched); where two punches are under
        1.25 s apart the stander is a shield guard who pops in and stands (BeatSpawn_Stationary_Shield)."""
        from gunkata.levels.fates_rework import STAND_SHIELD
        self.assertFalse([r for r in self.enemies if r['what'] == 'brute'])
        stand = [r for r in self.punches if '[stand shield]' in r['note']]
        self.assertGreaterEqual(len(stand), 5)
        for r in stand:
            self.assertEqual((r['what'], r['seq'], r['arrival']), ('jackal', STAND_SHIELD, 'guard'))
        types = Counter(t['enemyType'] for _, t, _ in _targets(self.chart))
        self.assertNotIn('ChuckNorris', types)

    def test_gunkata_build_has_no_rising_posts(self):
        """Take 14: in the Gunkata (Hidden) build the prop-carried leans are ordinary posts (no rising-rock sound)."""
        from gunkata.levels.fates_rework import build
        with patch.dict(os.environ, {'GUNKATA_FATES_REWORK': '1', 'GUNKATA_FATES_DRESS': ''}):
            chart, _, _ = build(DURATION, modkit=True)
        self.assertFalse(any(row.get('dynamicObstacles') for row in chart.beat_data()))
        self.assertEqual(sum(len(row['obstacles']) for row in chart.beat_data()), len(self.obstacles))

    def test_mask_and_opening_slides_reset_behind_the_player(self):
        from tools.check_world import parse_steps
        from gunkata.levels.fates_rework import BLACK_HOLD, SEAL_BAR, is_rising

        events = {signal: at for at, signal in self.stage.events}
        reset = {'FatesHelmetJawDrops': max(o['t'] for o in self.obstacles)}
        for i, row in enumerate([o for o in self.obstacles if is_rising(o)][:2]):
            reset[f'FatesVehicleGo{i:02d}'] = row['t']
        slides = {m['name']: group['range'] for group in self.stage.art['dynamicCullingRanges']
                  for m in group['members'] if m['name'].startswith(('FatesVehicle00', 'FatesVehicle01'))}
        self.assertEqual(len(slides), 2)
        for name, window in slides.items():
            first, last = map(int, window.split(','))
            self.assertGreater(first, 0)
            signal = 'FatesVehicleGo' + name[len('FatesVehicle'):][:2]
            self.assertLess(first * 16 / 3, events[signal] - 5)
            self.assertGreater((last + 1) * 16 / 3, reset[signal] + 2.01)
        checked = set()
        for entry in self.stage.art['propsDictionary']:
            if not entry['key'].startswith(('FatesHelmetUpperJaw', 'FatesVehicle')):
                continue
            stack = [entry['object']]
            while stack:
                node = stack.pop()
                stack.extend(node.get('children', ()))
                for part in node.get('components', ()):
                    if part.get('type') != 'ScriptedTween':
                        continue
                    signal = part['Name'].removesuffix(node['name'])
                    if signal not in reset:
                        continue
                    steps = parse_steps(part['Script'])
                    self.assertEqual(tuple(steps[-1][3]), tuple(steps[0][2]))
                    restored = events[signal] + sum(step[-1] for step in steps)
                    self.assertGreater(restored, reset[signal] + 1)
                    self.assertLess(restored, min(reset[signal] + 3, self.t(SEAL_BAR, 1) + BLACK_HOLD))
                    checked.add(signal)
        self.assertEqual(checked, set(reset))

    def test_final_duck_belongs_to_the_jaw(self):
        """Check obstacle identity and timing. The face can still be hidden by the jaw."""
        last = [o for o in self.obstacles if o['t'] > 196.64 - 3.0]
        self.assertEqual([(o['what'], round(o['t'], 2)) for o in last], [('duck', 195.94)])
        self.assertIn('[jaw]', last[0]['note'])

    def test_one_punch_target_approaching_at_a_time(self):
        moves = sorted({round(r['t'], 3): r for r in self.punches}.values(), key=lambda r: r['t'])
        for a, b in zip(moves, moves[1:]):
            self.assertGreaterEqual(b['t'] - a['t'], .35, (a['t'], b['t']))
            if b['t'] - a['t'] < APPROACH and not ('[peak braid]' in a['note'] or '[peak braid]' in b['note']):
                # pass 2: one of the two is a close non-firing four-hit who STANDS in the path ahead (a pop-in with a lead
                # of his own, in view 1.2 s or more), so only the guard is approaching
                stand = [r for r in (a, b) if '[stand shield]' in r['note']]
                self.assertEqual(len(stand), 1, (a['t'], b['t']))
                self.assertRegex(stand[0]['note'], r'\[lead (2\.9|3\.5)\]')

    def test_wide_punches_are_declared_ranks(self):
        for tag, at in RANKS.items():
            rank = [r for r in self.punches if r['run_tag'] == tag]
            self.assertEqual(len(rank), 3, tag)
            self.assertTrue(all(abs(r['t'] - at) < .02 for r in rank))
            self.assertEqual(sorted(r['x'] for r in rank), [-.3, 0, .3])
            for r in rank:          # take 13: each from his own side, never across the lane (tools/check_punch_end.py)
                if abs(r['x']) > .01:
                    self.assertEqual(r['from_side'], 1 if r['x'] > 0 else -1)
        for tag, at in PAIRS.items():
            pair = [r for r in self.punches if r['run_tag'] == tag]
            self.assertEqual(sorted(r['x'] for r in pair), [-.3, .3], tag)
            self.assertTrue(all(abs(r['t'] - at) < .02 for r in pair))

    def test_dodge_windows(self):
        """Nobody due 0.7 s before to 1.0 s after a contact but the designed allowances: a punch 0.35 s or more
        after (or before) it, a shot 0.25 s or more from it on the side the lean goes to (6 m or more) or low under a
        bar (7 m or more)."""
        for o in self.obstacles:
            for r in self.enemies:
                d = r['t'] - o['t']
                if not -.7 <= d < 1.0 or '[peak braid]' in r['note']:
                    continue          # The contact tests also cover the marked peak passages.
                if r['role'] == 'punch':
                    self.assertTrue(d >= .35 - 1e-6 or d <= -.35 + 1e-6, (o['t'], r['t']))
                    continue
                self.assertGreaterEqual(abs(d), .25 - 1e-6, (o['t'], r['t']))
                if o['what'] == 'duck':
                    self.assertTrue(r['y'] <= .3 and r['ahead'] >= 7, (o['t'], r['t']))
                elif d < .32:
                    lean = -1 if o['lean_to'] == 'L' else 1
                    self.assertTrue(r['x'] * lean > .8 and r['ahead'] >= 6, (o['t'], r['t']))

    def test_leans_block_the_centre(self):
        for o in self.obstacles:
            if o['what'] == 'pillar':
                self.assertIn(o['where'], ('L', 'R'))
                self.assertNotEqual(o['where'], o['lean_to'])

    def test_one_gun_hand(self):
        """A punch 0.30 s or more after a shot; a shot 0.21 s or more after a punch (take 15: the da of his gallop pair
        after the DUM's punch, and the chart's own check that no shot is due in the 0.2 s after a guard)."""
        for s in self.shots:
            for p in self.punches:
                d = p['t'] - s['t']
                self.assertTrue(d >= .30 or d <= -.195, (s['t'], p['t']))

    def test_no_four_hit_shot_and_clean_two_hits(self):
        self.assertFalse([r for r in self.shots if r['what'] == 'brute'])
        for r in self.shots:
            if r['what'] != 'elite':
                continue
            self.assertFalse([o for o in self.obstacles if r['t'] - .9 <= o['t'] <= r['t']], r['t'])
            self.assertFalse([p for p in self.punches if r['t'] - .9 <= p['t'] <= r['t'] + .3], r['t'])

    def test_shots_stand_on_take_9s_stands(self):
        world = [r for r in load_design(WORLD).rows if r['kind'] == 'enemy' and r['role'] == 'shoot']
        keys = {(w['x'], w['y'], round(w['world_z'], 1)) for w in world}
        for r in self.shots:
            if 'take 1' in r['anchor'] or 'ping-pong' in r['anchor']:
                continue          # a lane floor mark where no take-9 stand fits
            self.assertIn((r['x'], r['y'], round(r['world_z'], 1)), keys, r['t'])

    def test_leans_have_several_vehicles(self):
        """Take 12: at most a third of the leans are plain pillars, no passage of three or more leans is all pillars;
        the others are props that arrive (slide, drop, swing, rise) round a post that rises in its last 0.4 s."""
        from gunkata.levels.fates_rework import is_rising
        leans = [o for o in self.obstacles if o['what'] == 'pillar']
        rising = [o for o in leans if is_rising(o)]
        self.assertLessEqual(len(leans) - len(rising), len(leans) * .4)    # take 15b: the anchors' leans are bare posts
        dynamic = sum(len(row.get('dynamic', [])) for row in self.chart.rows.values())
        self.assertEqual(dynamic, len(rising))
        self.assertEqual({o['prop'] for o in rising}, {'rise:slide', 'rise:drop', 'rise:swing', 'rise:rise'})

    def test_punch_follows_the_lean_and_sides_balance(self):
        """After a lean (within 1 s) the punch target ends on the side the body went to, or in the middle."""
        sides = []
        for p in self.punches:
            if p['run_tag']:
                continue
            lean = [o for o in self.obstacles if o['what'] == 'pillar' and 0 < p['t'] - o['t'] <= 1.0]
            if lean:
                went = -1 if lean[-1]['lean_to'] == 'L' else 1
                self.assertGreaterEqual(p['x'] * went, -1e-6, p['t'])
            if abs(p['x']) > .01 and p['what'] != 'brute':
                sides.append(p['x'] > 0)
        self.assertLessEqual(max(sides.count(True), sides.count(False)) / len(sides), .6)

    def test_guards_are_at_most_about_half_the_punches(self):
        moves = {}
        for p in self.punches:
            moves.setdefault(round(p['t'], 2), p)
        guards = sum(1 for p in moves.values() if p['arrival'] == 'guard')
        self.assertLessEqual(guards, len(moves) * .6)      # take 15: the row ends and the braids' guards
        self.assertGreaterEqual(sum(1 for p in moves.values() if p['arrival'] == 'run'), len(moves) / 3)

    def test_turrets_fire_on_the_beat_before_their_dodge(self):
        from gunkata.levels.fates_rework import vehicles_file
        turrets = vehicles_file()['turrets']
        self.assertTrue(turrets)
        cues = [round(act[0], 3) for _, t, act in _targets(self.chart) if t['enemyType'] == 'Normal Turret']
        self.assertCountEqual(cues, [round(u['t'], 3) for u in turrets])
        for u in turrets:
            self.assertTrue(any(abs(o['t'] - u['lean']) < .03 for o in self.obstacles), u)

    def test_dressing_keeps_the_chart(self):
        with patch.dict(os.environ, {'GUNKATA_FATES_REWORK': '1', 'GUNKATA_FATES_DRESS': '1'}):
            chart, phases, stage = fates.build(DURATION)
        self.assertEqual(chart.beat_data(), self.chart.beat_data())
        self.assertAlmostEqual(phases[-1][1], chart.time(chart.bar(122)))
        events = {signal: at for at, signal in stage.events}
        from gunkata.levels.fates_rework_setpieces import FURNACE_STEPS, GALLERY_ECHOES
        for i, at in enumerate(FURNACE_STEPS):
            self.assertAlmostEqual(events[f'FatesVent{i:02d}Lift'], at, places=4)
        self.assertEqual(len(GALLERY_ECHOES), 11)
        for i, (at, action) in enumerate(GALLERY_ECHOES):
            self.assertAlmostEqual(events[f'FatesRibStroke{i:02d}'], at, places=4)
            anchors = self.obstacles if action == 'duck' else self.punches
            self.assertTrue(any(.13 <= at - r['t'] <= .26 for r in anchors), (at, action))
        for cue in read_cues():
            with self.subTest(cue=cue['name']):
                self.assertAlmostEqual(events[cue['name']], cue_time(chart, cue), delta=.0001)

    def test_waves_are_lines_swept_on_the_beat(self):
        """Take 13: each wave is 5-7 one-hit men on a gantry across the view (or in the trench below), dealt neighbour to
        neighbour in one direction, all in view before the first is due, look-up 20 degrees or less, 9-12 m ahead."""
        waves = {}
        for r in self.shots:
            if '[wave]' in r['note']:
                waves.setdefault(r['anchor'].rsplit(' ', 1)[1], []).append(r)
        self.assertEqual(sorted(waves), ['W1', 'W2', 'W4', 'W6'])      # pass 3: W3 is a drop sweep; take 15: W5 gone
        sweep = sorted((r for r in self.shots if '[drop sweep]' in r['note']), key=lambda r: r['t'])
        self.assertEqual(len(sweep), 6)
        self.assertEqual([r['x'] for r in sweep], sorted(r['x'] for r in sweep))
        self.assertTrue(all(r['seq'] == 'drop' for r in sweep))
        for tag, line in waves.items():
            line.sort(key=lambda r: r['t'])
            self.assertTrue(5 <= len(line) <= 7, tag)
            xs = [r['x'] for r in line]
            self.assertTrue(xs == sorted(xs) or xs == sorted(xs, reverse=True), (tag, xs))
            self.assertGreater(max(xs) - min(xs), 6 if tag in ('W5', 'W6') else 10, tag)
            first = line[0]['t']
            for r in line:
                self.assertEqual(r['what'], 'grunt')
                self.assertTrue(8.9 <= r['ahead'] <= 12.1, (tag, r['t']))
                look = math.degrees(math.atan2(r['y'] + 1.05 - 1.65, r['ahead']))
                self.assertLessEqual(look, 20.0, (tag, r['t']))
                lead = float(re.search(r'\[lead ([\d.]+)\]', r['note']).group(1)) * 60 / self.design.song.bpm
                self.assertGreaterEqual(r['t'] - lead, first - 1.21, (tag, r['t']))
                if '[second half]' in r['note']:   # take 14: every row in halves, the second popping in as the first ends
                    self.assertGreaterEqual(lead, .89, (tag, r['t']))
                else:
                    self.assertLessEqual(r['t'] - lead, first - .2, (tag, r['t']))     # rippling in, 0.06 s a man
            self.assertFalse([o for o in self.obstacles if line[0]['t'] - .3 < o['t'] < line[-1]['t'] + .3], tag)


    def test_pingpong_once(self):
        """Take 13: P9 only: lean away from a post, a close man (4-6 m, 40-60 degrees) on the POST's side due before the
        next, mirrored lean."""
        men = [r for r in self.shots if '[pingpong]' in r['note']]
        self.assertEqual(len(men), 1)        # take 15: the second and third swings are punched
        punched = [r for r in self.punches if '[pingpong punch]' in r['note']]
        self.assertEqual(len(punched), 2)
        for r in men:
            lean = max((o for o in self.obstacles if o['what'] == 'pillar' and o['t'] < r['t']), key=lambda o: o['t'])
            nxt = min((o for o in self.obstacles if o['t'] > r['t']), key=lambda o: o['t'])
            post = 1 if lean['where'] == 'R' else -1
            self.assertGreater(r['x'] * post, 0, r['t'])
            self.assertNotEqual(nxt['lean_to'], lean['lean_to'])
            self.assertTrue(4 <= math.hypot(r['x'], r['ahead']) <= 6, r['t'])
            self.assertTrue(40 <= math.degrees(math.atan2(abs(r['x']), r['ahead'])) <= 60, r['t'])

    def test_fewer_leans_and_no_three_to_a_side(self):
        leans = sorted((o for o in self.obstacles if o['what'] == 'pillar'), key=lambda o: o['t'])
        self.assertTrue(45 <= len(leans) <= 55, len(leans))
        for a, b, c in zip(leans, leans[1:], leans[2:]):
            self.assertFalse(a['lean_to'] == b['lean_to'] == c['lean_to'], a['t'])
        for a, b in zip(leans, leans[1:]):      # tools/check_pillar_gap.py: opposite sides 0.45 s apart or more
            if a['where'] != b['where']:
                self.assertGreaterEqual(b['t'] - a['t'], .45, a['t'])

    def test_punch_targets_end_on_the_centre_line(self):
        """Take 13 (tools/check_punch_end.py): within 0.2 m of the centre, or up to 0.45 m on the side a lean next to
        him takes the body; never from the far side."""
        for p in self.punches:
            self.assertLessEqual(abs(p['x']), .45, p['t'])
            if p['arrival'] in ('guard', 'run') and abs(p['x']) > .01 and '[stand shield]' not in p['note']:
                self.assertEqual(p['from_side'], 1 if p['x'] > 0 else -1, p['t'])

    def test_places_only_and_switch_off(self):
        with patch.dict(os.environ, {'GUNKATA_FATES_REWORK': 'places', 'GUNKATA_FATES_DRESS': '1'}):
            chart, _, stage = fates.build(DURATION)
            self.assertFalse(_targets(chart))
            self.assertFalse(any(row['obstacles'] for row in chart.rows.values()))
            self.assertFalse(stage.events)
        with patch.dict(os.environ, {'GUNKATA_FATES_REWORK': ''}), \
                patch('gunkata.levels.fates_rework.build', side_effect=AssertionError('rework called with switch off')):
            chart, _, _ = fates.build(DURATION)
        self.assertEqual(chart.report(), fates.fates_chart(DURATION).report())


if __name__ == '__main__':
    unittest.main()
