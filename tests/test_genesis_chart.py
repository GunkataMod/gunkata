"""The hotel's chart: the brawler's level (docs/patterns.md, "Choosing an identity").

From the drop on: punch sequences of mostly centred guards on the stomp, and since round 4 the body on the
funk backbeat woven through them (gunkata/hotel_chart.py): leans on the snare carrying a target or a guard,
compound dodges, a shot across the body. These tests hold that identity and the chart events the hotel's set
pieces hang on; the round-3 chart (`genesis_chart_r3`) must still build.
"""
import re
import unittest

from gunkata.scenes import DOWNBEATS, GENESIS_BLAST, GENESIS_CHANDELIER, GENESIS_DROP, genesis_chart, genesis_chart_r3

DURATION = 235.009


def m(beat):
    return GENESIS_DROP + beat


class GenesisIdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart = genesis_chart(DURATION)
        cls.strikes = sorted(at for at, kind, *_ in cls.chart.hits if kind == 's')
        cls.shots = sorted(at for at, kind, *_ in cls.chart.hits if kind != 's')

    def runs(self, moments=False):
        """Guards grouped into runs, each two beats or less from the last (chart_patterns' strike chains).

        With `moments`, a guard for each hand counts once."""
        times = sorted({round(at, 3) for at in self.strikes}) if moments else [round(at, 3) for at in self.strikes]
        groups, gap = [[times[0]]], 2 * self.chart.unit + .01
        for at in times[1:]:
            if at - groups[-1][-1] <= gap:
                groups[-1].append(at)
            else:
                groups.append([at])
        return groups

    def test_strikes_come_in_runs_mostly_centred(self):
        per_minute = len(self.strikes) * 60 / DURATION
        self.assertGreater(per_minute, 20)                       # within 15% of the 23.5 before hand-offs came back
        in_long = sum(len(run) for run in self.runs() if len(run) >= 4)
        lone = sum(len(run) == 1 for run in self.runs())
        self.assertGreaterEqual(in_long / len(self.strikes), .75)
        self.assertLessEqual(lone / len(self.strikes), .1)      # a lone strike answers a heavy (melee median 11%)
        # One bare signature run of eight or more (the garage), the rest short enough to be handed to shots.
        self.assertGreaterEqual(max(len(run) for run in self.runs(moments=True)), 8)
        self.assertLessEqual(sum(len(run) >= 10 for run in self.runs(moments=True)), 1)
        centre = sum(abs(x) < .01 for at, kind, x, *_ in self.chart.hits if kind == 's')
        self.assertGreaterEqual(centre / len(self.strikes), .4)

    def test_guards_are_never_closer_than_the_guard_margin(self):
        moments = sorted({round(at, 4) for at in self.strikes})
        self.assertGreaterEqual(min(b - a for a, b in zip(moments, moments[1:])), .28)

    def test_runs_use_different_hand_patterns(self):
        hands = {}
        for at, kind, x, *_ in self.chart.hits:
            if kind == 's':
                hands.setdefault(round(at, 3), []).append('C' if abs(x) < .01 else 'L' if x < 0 else 'R')
        patterns = set()
        for run in self.runs(moments=True):
            if len(run) >= 4:
                patterns.add(''.join('D' if len(hands[at]) == 2 else hands[at][0] for at in run))
        self.assertGreaterEqual(len(patterns), 6)
        # No same hand twice a beat apart: the second guard runs in hidden behind the first (charting.md, "Guards").
        self.assertFalse(any('LL' in p or 'RR' in p for p in patterns))
        self.assertTrue(any('DCC' in p or 'CCD' in p for p in patterns))                         # both hands as a cadence
        self.assertTrue(any('LRLR' in p for p in patterns))                                      # alternating
        self.assertTrue(any('CCCC' in p for p in patterns))                                      # a centre run

    def test_the_body_joins_the_fists(self):
        # Round 4 (docs/patterns.md, "What the tens do"): the brawler keeps its punches (75 strikes or more, round 3
        # had 87) and the body works with them instead of in blocks of one verb: compound dodges, leans that punch.
        self.assertGreaterEqual(len(self.strikes), 75)
        dodges = [(at, row['obstacles']) for at, row in self.chart.rows.items() if row['obstacles']]
        compound = sum(len(obstacles) > 1 for _, obstacles in dodges)
        self.assertGreaterEqual(compound / len(dodges), .1)                 # a pillar with a bar, two pillars
        lean_punches = 0
        for at, kind, x, *_ in self.chart.hits:
            if kind == 's':
                lean_punches += any(abs(t - at) < .02 and any(
                    ('Left' in o.get('placement', '')) == (x > 0) and o['type'] == 'Sidestep' for o in obstacles)
                    for t, obstacles in dodges)
        self.assertGreaterEqual(lean_punches, 3)                            # a guard on the side the body leans to
        line, _ = self.chart.texture(DOWNBEATS['genesis'])
        one, mixed = (int(share) for share in re.findall(r'(\d+)% ', line[0]))
        self.assertLessEqual(mixed, 12)                # woven, but a four-bar block still has a main verb

    def test_the_body_leans_on_the_backbeat(self):
        # From the drop to the impact the kit plays kick on 1 and 3, snare on 2 and 4: the dodges land on the snare.
        loop = [at for at, row in self.chart.rows.items()
                if row['obstacles'] and self.chart.time(m(0)) - .01 <= at < self.chart.time(m(288))]
        beats = [self.chart.beat_at(at) - GENESIS_DROP for at in loop]
        on_snare = sum(abs(b - round(b)) < .05 and round(b) % 2 == 1 for b in beats)
        self.assertGreaterEqual(len(loop), 40)
        self.assertGreaterEqual(on_snare / len(loop), .7)

    def test_the_corridor_cell_repeats(self):
        # Close quarters, bars 36-40: one bar five times running (alternate bars mirrored), a door on the kick of the
        # first four (round 4 polish: the review's bars 39-40 repeat 37-38 exactly).
        def bar(start):
            out = []
            for at, row in self.chart.rows.items():
                for o in row['obstacles']:
                    out.append((round(self.chart.beat_at(at) - m(start), 2), o['placement']))
            return sorted(b for b in out if 0 <= b[0] < 4)
        shapes = [bar(start) for start in (68, 72, 76, 80, 84)]
        self.assertEqual(shapes[0], shapes[2])
        self.assertEqual(shapes[2], shapes[4])
        self.assertEqual(shapes[1], shapes[3])
        self.assertEqual([round(self.chart.beat_at(t + self.chart.pop_lead * self.chart.unit)) - GENESIS_DROP
                          for t, _, _ in self.chart.doors[:4]], [68, 72, 76, 80])

    def test_the_body_still_works_between_the_brawls(self):
        lines, flags = self.chart.workout()
        self.assertEqual(flags, [])
        text = '\n'.join(lines)
        squats = float(text.split(' squats/min')[0].split()[-1])
        leans = float(text.split(' leans/min')[0].split()[-1])
        self.assertGreaterEqual(squats, 1.4)
        self.assertGreaterEqual(leans, 3.5)
        self.assertNotIn('? unbalanced', text)


class GenesisPreviousChartTests(unittest.TestCase):
    def test_the_round_3_chart_still_builds(self):
        # GENESIS_CHART = 'r3' in gunkata/scenes.py plays it again: it must still build clean.
        chart = genesis_chart_r3(DURATION)
        _, problems = chart.report()
        self.assertEqual(problems, [])
        self.assertEqual(sum(kind == 's' for _, kind, *_ in chart.hits), 87)
        self.assertEqual(len(chart.doors), 4)


class GenesisFeelTests(unittest.TestCase):
    """Round 3 (docs/patterns.md, "Feel"): strikes handed to shots, enemies off the chessboard."""

    @classmethod
    def setUpClass(cls):
        cls.chart = genesis_chart(DURATION)

    def test_strikes_are_handed_to_shots(self):
        moments = sorted((round(at, 3), kind == 's') for at, kind, *_ in self.chart.hits)
        strikes = [at for at, strike in moments if strike]
        shots = [at for at, strike in moments if not strike]
        window = 2 * self.chart.unit + .01
        handed = 0
        for at in strikes:
            before = [m for m, _ in moments if m < at - .01]
            after = [m for m, _ in moments if m > at + .01]
            near = [m for m in (before[-1:] + after[:1]) if abs(m - at) <= window]
            handed += any(m in shots for m in near)
        self.assertGreaterEqual(handed / len(strikes), .3)

    def test_most_enemies_stand_off_the_grid_point(self):
        targets = [t for row in self.chart.rows.values() for t in row['targets']
                   if t['enemyType'] not in ('Shield', 'FlyingBomb', 'Mounted Enemy')]
        moved = sum(any(abs(float(v)) > .05 for v in t['enemyOffset'].split(',')[:3]) for t in targets)
        self.assertGreaterEqual(moved / len(targets), .4)

    def test_side_doors_are_column_one_runners(self):
        self.assertGreaterEqual(len(self.chart.side_doors), 5)
        for start, side, z in self.chart.side_doors:
            self.assertIn(side, (-1, 1))


class GenesisSetPieceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart = genesis_chart(DURATION)
        cls.strikes = [at for at, kind, *_ in cls.chart.hits if kind == 's']

    def cues(self, beat, kind=None):
        at = self.chart.time(beat)
        return [h for h in self.chart.hits if abs(h[0] - at) < .02 and (kind is None or h[1] == kind)]

    def obstacles(self, beat):
        row = self.chart.rows.get(round(self.chart.time(beat), 5)) or {}
        return row.get('obstacles', []) + row.get('dynamic', [])

    def test_the_drop_the_van_and_the_ropes(self):
        self.assertTrue(self.cues(m(0)))                                         # the limousine
        first_two = sorted(h for h in self.chart.hits if h[0] >= self.chart.time(m(32)) - .01)[:2]
        self.assertTrue(all(kind != 's' and x < 0 for _, kind, x, *_ in first_two))   # the van's, on the left
        ropes = self.cues(m(56))
        self.assertEqual(sorted(round(x) for _, _, x, *_ in ropes), [-1, 0, 1])
        self.assertTrue(all(row == 1 for *_, row, _ in ropes))
        self.assertFalse([h for h in self.chart.hits if self.chart.time(m(57)) <= h[0] < self.chart.time(m(64))])

    def test_the_corridor_keeps_everyone_on_the_floor_inside_its_walls(self):
        # Close quarters and Fists: the walls are 4.7 m out and the ceiling 4.4 m up.
        for at, kind, x, row, seq in self.chart.hits:
            if self.chart.time(m(57)) <= at < self.chart.time(m(120)) and seq != '__RobotLand':
                self.assertEqual(row, 0, at)
                self.assertLessEqual(abs(x), 1.5, at)

    def test_fists_the_side_blast_and_the_skylight_wall(self):
        tough, = self.cues(m(112))
        self.assertEqual((tough[1], round(tough[2])), ('t', -1))
        self.assertFalse([h for h in self.chart.hits
                          if self.chart.time(m(110)) - .01 <= h[0] <= self.chart.time(m(111)) + .01])
        self.assertEqual(len(self.cues(m(127))), 3)
        self.assertFalse([s for s in self.strikes if 0 < self.chart.time(m(127)) - s < .28])
        heavy, = self.cues(m(92))
        self.assertEqual(heavy[1], 'c')

    def test_the_bar_chandelier_and_gallery_heavies(self):
        # The riser climbs to the last kick before the drums drop out; then the chandelier has the lane alone.
        self.assertFalse([h for h in self.chart.hits if self.chart.time(m(184.5)) <= h[0] < self.chart.time(m(192))])
        self.assertEqual([o['type'] for o in self.obstacles(m(GENESIS_CHANDELIER))], ['Sidestep'])
        tank, = self.cues(m(232))
        self.assertEqual(tank[1], 'c')
        heavy, = self.cues(m(280))
        self.assertEqual(heavy[1], 'c')

    def targets(self, start, end):
        """(beat after the drop, kind, distance, row) of every target due from m(start) up to m(end).

        A row is keyed by when its enemies appear: a pop-in or a drop appears `pop_lead` beats before it is due."""
        out = []
        for seconds, row in self.chart.rows.items():
            for t in row['targets']:
                beat = self.chart.beat_at(seconds) - GENESIS_DROP
                if t['enemySequence'].startswith(('BeatSpawn', '__Robot')):
                    beat += self.chart.pop_lead
                if start - .01 <= beat < end - .01:
                    level = int(t['placement'].split(',')[1])
                    out.append((round(beat, 2), t['enemyType'], t['distance'], level))
        return sorted(out)

    def test_the_drop_lands_on_a_punch(self):
        # Round 3: the drop is a guard for each hand on its downbeat, and nothing can be shot before it.
        hands = self.cues(m(0))
        self.assertEqual(len(hands), 2)
        self.assertTrue(all(kind == 's' for _, kind, *_ in hands))
        self.assertEqual(sorted(x > 0 for _, _, x, *_ in hands), [False, True])
        drop = self.chart.time(m(0))
        lead = self.chart.pop_lead * self.chart.unit
        for at, kind, x, row, seq in self.chart.hits:
            if kind == 's' or not drop - 4 * self.chart.unit - .01 <= at < self.chart.time(m(8)):
                continue
            appears = at - (lead if seq.startswith(('BeatSpawn', '__Robot')) else 1.25)
            self.assertGreaterEqual(appears, drop, at)          # no shooter in view during the bar before the drop
        # Two more strikes on the snare and the kick, then the shooting: a wall on beat 5.
        self.assertEqual([len(self.cues(m(b), 's')) for b in (1, 2)], [1, 1])
        self.assertEqual(len([h for h in self.cues(m(4)) if h[1] != 's']), 3)
        self.assertFalse([h for h in self.chart.hits if h[1] != 's' and abs(h[0] - drop) < .7])

    def test_the_bar_builds_with_the_drums(self):
        # Bars 51-54: the stomp goes on under the roof light's three (round 4 polish: no longer empty): a Tough at arm's
        # length on its kick, the backbeat lean once (one up on a gallery on an outer pillar's open side, one across
        # on the kick), then the slalom has the lane, nobody to shoot.
        self.assertEqual([(b, kind, distance, row) for b, kind, distance, row in self.targets(128, 144)],
                         [(130, 'Tough', 'Near', 0), (133, 'Normal', 'Middle', 1), (134, 'Normal', 'Middle', 1)])
        self.assertFalse(self.targets(135, 144))
        self.assertEqual([o['placement'] for o in self.obstacles(m(133))], ['EvenMoreRight'])
        self.assertGreaterEqual(len([b for b in range(128, 144) if self.obstacles(m(b))]), 8)
        # Bars 55-58: a pair up on the galleries, then the floor joins them, then the heavies; the enemies a bar climb.
        up, both = self.targets(144, 148), self.targets(148, 152)
        self.assertTrue(all(row == 1 for *_, row in up))
        self.assertEqual({row for *_, row in both}, {0, 1})
        counts = [len(self.targets(bar, bar + 4)) for bar in (144, 148, 152, 156)]
        self.assertEqual(counts, sorted(counts))
        self.assertLess(counts[0], counts[-1])
        # The heavies out of the lifts, each answered by a strike, and both hands on the crash ending it.
        for bar in (152, 156):
            kinds = [k for _, k, _, _ in self.targets(bar, bar + 4)]
            self.assertIn('ChuckNorris', kinds)
            self.assertIn('Shield', kinds)
        self.assertEqual(len(self.cues(m(159), 's')), 2)
        self.assertFalse([h for h in self.chart.hits if self.chart.time(m(159)) + .05 < h[0] < self.chart.time(m(161)) - .05])

    def test_the_riser_closes_in_before_the_chandelier(self):
        # Bars 64-65: up on the gallery, then the floor, a guard on the kick, and both hands on the last kick
        # before the drums drop out (the shelf's snare between has no strike); denser than the bar before it.
        climb = self.targets(180, 185)
        self.assertEqual([b for b, k, _, _ in climb if k != 'Shield'], [180, 181])
        self.assertEqual([row for _, k, _, row in climb if k != 'Shield'], [1, 0])
        self.assertEqual([b for b, k, _, _ in climb if k == 'Shield'], [182, 184, 184])
        self.assertGreater(len(climb), len(self.targets(176, 180)))

    def test_the_helicopter_fight(self):
        # Nobody to strike while its first burst walks in or the lean away from it; the last strikes start
        # after its second burst; the pair on the impact.
        self.assertFalse([s for s in self.strikes if self.chart.time(m(262.5)) <= s <= self.chart.time(m(266))])
        self.assertFalse([s for s in self.strikes if self.chart.time(m(276)) <= s < self.chart.time(m(284))])
        self.assertEqual(len([s for s in self.strikes if self.chart.time(m(284)) - .01 <= s < self.chart.time(m(288))]),
                         4)
        impact = self.cues(m(288))
        self.assertEqual(sorted(round(x) for _, _, x, *_ in impact), [-1, 1])

    def test_the_garage_is_a_brawl_with_footwork_at_its_loudest(self):
        start, end = self.chart.time(m(GENESIS_BLAST)), DURATION
        garage = [h for h in self.chart.hits if start <= h[0] < end]
        self.assertGreaterEqual(sum(kind == 's' for _, kind, *_ in garage) / len(garage), .85)
        leans = [at for at, row in self.chart.rows.items() if 225 < at < 228.5 and row['obstacles']]
        self.assertEqual(len(leans), 2)
        # Round 4 polish: from the clap's last on everything sits on the quarter-beat grid, the two leans a second
        # apart, and nothing to shoot in the second after the lean-punch.
        late = [h for h in self.chart.hits if h[0] > 224]
        self.assertTrue(all(abs(self.chart.beat_at(h[0]) * 4 - round(self.chart.beat_at(h[0]) * 4)) < .01 for h in late))
        self.assertGreaterEqual(leans[1] - leans[0], .9)
        self.assertFalse([h for h in late if h[1] != 's' and 0 < h[0] - leans[1] < 1.0])

    def test_the_service_corridors_lean_once_a_hit(self):
        # Round 4 polish: the breather keeps the backbeat lean at its sparest: one lean on each of four single drum
        # hits, the first and third carrying a Tough at arm's length on the body's side, the others toward the
        # steel door that opens on the body's side.
        start, end = self.chart.time(m(296)), self.chart.time(m(340))
        leans = [(at, row) for at, row in sorted(self.chart.rows.items()) if start <= at < end and row['obstacles']]
        self.assertEqual(len(leans), 4)
        for at, row in leans:
            pillar = -1 if 'Left' in row['obstacles'][0]['placement'] else 1
            here = [h for h in self.chart.hits if abs(h[0] - at) < .02 and h[1] != 's']
            here += [(t, 'door', side) for t, side, _ in self.chart.service_doors
                     if abs(t + self.chart.pop_lead * self.chart.unit - at) < .02]
            self.assertTrue(here and all(h[2] * pillar < 0 for h in here), at)


if __name__ == '__main__':
    unittest.main()
