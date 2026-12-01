"""The hotel's chart: the brawler's level (docs/patterns.md, "Choosing an identity").

From the drop on, the fight comes in blocks of one verb: punch sequences of mostly centred guards on
the stomp, pure shooting between them, and rationed footwork. These tests hold that identity and the
chart events the hotel's set pieces hang on.
"""
import re
import unittest

from gunkata.scenes import DOWNBEATS, GENESIS_BLAST, GENESIS_CHANDELIER, GENESIS_DROP, genesis_chart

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
        self.assertGreater(per_minute, 20)                       # the melee anchor of the nine levels
        in_long = sum(len(run) for run in self.runs() if len(run) >= 4)
        lone = sum(len(run) == 1 for run in self.runs())
        self.assertGreaterEqual(in_long / len(self.strikes), .75)
        self.assertLessEqual(lone / len(self.strikes), .05)
        self.assertGreaterEqual(max(len(run) for run in self.runs(moments=True)), 12)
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
        self.assertTrue(any('LL' in p for p in patterns) and any('RR' in p for p in patterns))   # one-hand doubles
        self.assertTrue(any('LRLR' in p for p in patterns))                                      # alternating
        self.assertTrue(any('CCCC' in p for p in patterns))                                      # a centre run

    def test_passages_are_one_verb_at_a_time(self):
        line, flags = self.chart.texture(DOWNBEATS['genesis'])
        self.assertEqual(flags, [])
        one, three = (int(share) for share in re.findall(r'(\d+)% ', line[0]))      # this chart's two shares
        self.assertGreaterEqual(one, 50)
        self.assertLessEqual(three, 5)

    def test_the_body_still_works_between_the_brawls(self):
        lines, flags = self.chart.workout()
        self.assertEqual(flags, [])
        text = '\n'.join(lines)
        squats = float(text.split(' squats/min')[0].split()[-1])
        leans = float(text.split(' leans/min')[0].split()[-1])
        self.assertGreaterEqual(squats, 1.4)
        self.assertGreaterEqual(leans, 3.5)
        self.assertNotIn('? unbalanced', text)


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
        self.assertFalse([h for h in self.chart.hits if self.chart.time(m(180)) <= h[0] < self.chart.time(m(192))])
        self.assertEqual([o['type'] for o in self.obstacles(m(GENESIS_CHANDELIER))], ['Sidestep'])
        tank, = self.cues(m(232))
        self.assertEqual(tank[1], 'c')
        heavy, = self.cues(m(280))
        self.assertEqual(heavy[1], 'c')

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


if __name__ == '__main__':
    unittest.main()
