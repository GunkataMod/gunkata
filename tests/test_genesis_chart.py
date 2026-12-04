"""The hotel's chart: the brawler's level (docs/patterns.md, "Choosing an identity").

The default chart is round 5, second pass (gunkata/levels/r5/genesis.py, its PLAN table): fists in short cells
on the drum fills and the funk (FISTS ON THE DRUM FILL at 70, 74, 78, 86), the gun given whole passages of its own,
the body in four passages (the stomp and corridor 27-41, the slalom 51-57, the fills 70-86, the garage 103-113)
and resting from the impact to the blast, ending on both hands. These tests hold that identity and the chart events
the hotel's set pieces hang on; the round-4 chart (GUNKATA_GENESIS_CHART=r4) and round 3 must still build.
"""
import os
import re
import unittest
from unittest import mock

from gunkata.scenes import DOWNBEATS, GENESIS_BLAST, GENESIS_CHANDELIER, GENESIS_DROP, genesis_chart, genesis_chart_r3

DURATION = 235.009


def m(beat):
    return GENESIS_DROP + beat


def B(bar, beat=1.0):
    """The beat index of a score-sheet bar (bar 1 = beat 3) and a 1-based beat in it."""
    return 4 * bar - 1 + (beat - 1)


def bar_beat(chart, seconds):
    """(score-sheet bar, 1-based beat) of a moment, to the nearest quarter beat: bar 1 is beat 3
    (gunkata/levels/r5/genesis.py)."""
    b = round(chart.beat_at(seconds) * 4) / 4
    return int((b - 3) // 4 + 1), (b - 3) % 4 + 1


class GenesisIdentityTests(unittest.TestCase):
    """Round 5, second pass: the brawler's level, its fists on the drum fills and the funk, the gun with whole
    passages of its own, the body in four passages (the plan in gunkata/levels/r5/genesis.py)."""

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

    def test_strikes_come_in_short_fist_cells_mostly_centred(self):
        # 54 guards (13.8 a minute), within 15%: fists in cells of three or four on the drum hits, handed to shots.
        self.assertTrue(46 <= len(self.strikes) <= 62, len(self.strikes))
        runs = self.runs(moments=True)
        self.assertLessEqual(sum(len(run) == 1 for run in runs), 2)        # the lean-punches of 32 and 110
        in_cells = sum(len(run) for run in self.runs() if len(run) >= 3)
        self.assertGreaterEqual(in_cells / len(self.strikes), .85)
        self.assertTrue(all(len(run) <= 4 for run in runs[:-1]))           # cells, not long runs ...
        self.assertEqual(len(runs[-1]), 7)                                  # ... but the stutter that ends it
        centre = sum(abs(x) < .01 for at, kind, x, *_ in self.chart.hits if kind == 's')
        self.assertGreaterEqual(centre / len(self.strikes), .4)

    def test_the_strike_blocks_are_where_the_plan_puts_them(self):
        # The drop (19, 21), the stomp (28-32), the fists ending Fists (50), the horn stabs (58, 60), FISTS ON THE
        # DRUM FILL (70, 74, 78, 86), the last stabs and the clap (103-107), the lean-punch and the stutter (110-113).
        starts = [bar_beat(self.chart, run[0])[0] for run in self.runs(moments=True)]
        self.assertEqual(starts, [19, 21, 28, 30, 32, 50, 58, 60, 70, 74, 78, 86, 103, 104, 107, 110, 111])
        # The gun's own passages have no fists: the lobby, the funk groove, the corridor, the bar's slalom and
        # build, the service corridors.
        for first, last in ((1, 18), (23, 27), (35, 49), (51, 57), (61, 69), (87, 102)):
            self.assertFalse([s for s in self.strikes if first <= bar_beat(self.chart, s)[0] <= last], (first, last))

    def test_guards_are_never_closer_than_the_guard_margin(self):
        moments = sorted({round(at, 4) for at in self.strikes})
        self.assertGreaterEqual(min(b - a for a, b in zip(moments, moments[1:])), .28)

    def test_runs_use_different_hand_patterns(self):
        hands = {}
        for at, kind, x, *_ in self.chart.hits:
            if kind == 's':
                hands.setdefault(round(at, 3), []).append('C' if abs(x) < .01 else 'L' if x < 0 else 'R')
        patterns = []
        for run in self.runs(moments=True):
            if len(run) >= 3:
                patterns.append(''.join('D' if len(hands[at]) == 2 else hands[at][0] for at in run))
        self.assertGreaterEqual(len(set(patterns)), 8)
        # No same hand twice a beat apart: the second guard runs in hidden behind the first (charting.md, "Guards").
        self.assertFalse(any('LL' in p or 'RR' in p for p in patterns))
        self.assertTrue(patterns[0].startswith('D'))                     # the drop: both hands
        self.assertTrue(patterns[-1].endswith('D'))                      # and both hands to end it: "Fists"
        self.assertEqual(patterns.count('CLRC'), 2)                      # the fill's four, at 78 and 86

    def test_the_body_works_in_four_passages_and_rests_in_the_valley(self):
        # The sway into the drop (15-17), the stomp and the corridor (27-41), the slalom (53-57), the fills (74-85),
        # the garage (104-110); nothing to dodge from the impact to the blast (87-103).
        dodges = [(at, row['obstacles']) for at, row in self.chart.rows.items() if row['obstacles']]
        self.assertTrue(45 <= len(dodges) <= 55, len(dodges))
        for at, _ in dodges:
            bar = bar_beat(self.chart, at)[0]
            self.assertTrue(any(a <= bar <= b for a, b in ((15, 17), (27, 41), (53, 57), (74, 85), (104, 110))), bar)
        compound = sum(len(obstacles) > 1 for _, obstacles in dodges)
        self.assertGreaterEqual(compound / len(dodges), .1)                 # a pillar with a bar, the gates
        line, _ = self.chart.texture(DOWNBEATS['genesis'])
        one, mixed = (int(share) for share in re.findall(r'(\d+)% ', line[0]))
        self.assertGreaterEqual(one, 35)
        self.assertLessEqual(mixed, 12)                # woven, but a four-bar block still has a main verb

    def test_the_corridor_leans_on_the_backbeat(self):
        # Close quarters, bars 36-40: every lean on the snare (beat 2 or 4), each carrying somebody up close.
        leans = [at for at, row in self.chart.rows.items() if row['obstacles'] and 36 <= bar_beat(self.chart, at)[0] <= 40]
        self.assertEqual(len(leans), 8)
        for at in leans:
            self.assertIn(bar_beat(self.chart, at)[1], (2, 4))
        carried = [at for at in leans if any(abs(h[0] - at) < .02 and h[1] != 's' for h in self.chart.hits)]
        self.assertGreaterEqual(len(carried), 4)

    def test_the_corridor_cell_repeats(self):
        # Close quarters: one bar three times running (36-38, the middle one mirrored), then the exit varies it
        # (39, 40); a guest-room door flung open on the kick of 36-39, alternate walls.
        def shape(bar):
            out = []
            for at, row in self.chart.rows.items():
                for o in row['obstacles']:
                    b, beat = bar_beat(self.chart, at)
                    if b == bar:
                        out.append((beat, o['placement']))
            return sorted(out)

        flip = {'Left': 'Right', 'Right': 'Left'}
        self.assertEqual(shape(36), [(2, 'Left'), (4, 'Right')])
        self.assertEqual(shape(38), shape(36))
        self.assertEqual(shape(37), [(beat, flip[p]) for beat, p in shape(36)])
        self.assertNotEqual(shape(39), shape(37))
        self.assertNotEqual(shape(40), shape(38))
        self.assertEqual([bar_beat(self.chart, t + self.chart.pop_lead * self.chart.unit) for t, _, _ in self.chart.doors],
                         [(36, 1), (37, 1), (38, 1), (39, 1)])
        self.assertEqual([side for _, side, _ in self.chart.doors], [1, -1, 1, -1])

    def test_the_body_still_works_between_the_brawls(self):
        lines, flags = self.chart.workout()
        self.assertEqual(flags, [])
        text = '\n'.join(lines)
        squats = float(text.split(' squats/min')[0].split()[-1])
        leans = float(text.split(' leans/min')[0].split()[-1])
        self.assertGreaterEqual(squats, 2.2)                                # 2.6 measured
        self.assertGreaterEqual(leans, 9.5)                                 # 11.2 measured
        self.assertNotIn('? unbalanced', text)

    def test_pop_ins_appear_on_their_beat_and_few_fire_early(self):
        self.assertEqual(self.chart.pop_lead, 0)
        shooters = [t for row in self.chart.rows.values() for t in row['targets'] if t['enemyType'] != 'Shield']
        early = sum(t['enemySequence'] == 'BeatSpawn_Stationary_Early' for t in shooters)
        self.assertLessEqual(early / len(shooters), .3)

    def test_the_chart_reports_no_problems(self):
        _, problems = self.chart.report()
        self.assertEqual(problems, [])


class GenesisPreviousChartTests(unittest.TestCase):
    def test_the_round_4_chart_still_builds_through_its_switch(self):
        # GUNKATA_GENESIS_CHART=r4 plays the chart before this one (gunkata/hotel_chart.py): it must still build clean.
        with mock.patch.dict(os.environ, {'GUNKATA_GENESIS_CHART': 'r4'}):
            chart = genesis_chart(DURATION)
        _, problems = chart.report()
        self.assertEqual(problems, [])
        self.assertEqual(chart.pop_lead, 1)
        self.assertEqual(sum(kind == 's' for _, kind, *_ in chart.hits), 84)
        self.assertEqual(len(chart.doors), 4)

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

    def test_two_side_doors_send_column_one_runners(self):
        # Round 5 keeps two: the left one on beat 4 of the drop's second bar (20), the right one on the chorus (29).
        self.assertEqual([(bar_beat(self.chart, start + 1.25), side) for start, side, _ in self.chart.side_doors],
                         [((20, 4), -1), ((29, 1), 1)])
        for start, side, z in self.chart.side_doors:
            arrives = [h for h in self.chart.hits if abs(h[0] - start - 1.25) < .02 and h[1] != 's']
            self.assertEqual([round(h[2]) for h in arrives], [side])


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

    def bars(self, first, last):
        """Every hit from bar `first` to bar `last`, both included."""
        return [h for h in self.chart.hits if first <= bar_beat(self.chart, h[0])[0] <= last]

    def dodges(self, first, last):
        return [(bar_beat(self.chart, at), row['obstacles']) for at, row in sorted(self.chart.rows.items())
                if row['obstacles'] and first <= bar_beat(self.chart, at)[0] <= last]

    def test_fists_the_side_blast_and_the_skylight_wall(self):
        tough, = self.cues(m(112))                                               # bar 47: the side blast's Tough
        self.assertEqual((tough[1], round(tough[2])), ('t', -1))
        blast = self.chart.time(m(111))
        self.assertFalse([h for h in self.chart.hits if abs(h[0] - blast) < .2])     # the wall goes in a gap
        self.assertFalse([h for h in self.chart.hits if blast - .01 <= h[0] < self.chart.time(m(112)) - .01
                          and h[2] < -.5])                                       # and nobody else on its side
        self.assertEqual(len(self.cues(B(51))), 3)                               # bar 51: the roof light's three
        self.assertFalse([s for s in self.strikes if 0 < self.chart.time(B(51)) - s < .28])
        heavy, = self.cues(m(93))                                                # bar 42: the breach's heavy
        self.assertEqual(heavy[1], 'c')
        self.assertEqual(sorted(round(x, 2) for _, kind, x, *_ in self.bars(50, 50) if kind == 's'), [-.17, 0, .17])

    def test_the_slalom_grows_on_the_doubled_snare(self):
        # Bars 51-57: two on the galleries in the bars between (52, 54), the doubled snare taken with a lean and a
        # duck (53, 55); the dodges grow three, four, four, and a gate on the last snare ends it (57).
        for bar in (52, 54):
            up = self.bars(bar, bar)
            self.assertEqual(len(up), 2)
            self.assertTrue(all(row == 1 for *_, row, _ in up))
        self.assertFalse(self.dodges(51, 52))
        counts = [len(self.dodges(53, 53)), len(self.dodges(54, 55)), len(self.dodges(56, 57))]
        self.assertEqual(counts, [3, 4, 4])
        for bar in (53, 55):
            (_, beat), obstacles = self.dodges(bar, bar)[-1]
            self.assertEqual(beat, 3.75)
            self.assertEqual(sorted(o['type'] for o in obstacles), ['LimboTall', 'Sidestep'])
        (_, beat), gate = self.dodges(57, 57)[-1]
        self.assertEqual((beat, sorted(o['placement'] for o in gate)), (3.75, ['EvenMoreLeft', 'EvenMoreRight']))
        self.assertFalse([h for h in self.bars(51, 57) if h[1] == 's'])          # the gun's and the body's, no fists

    def test_the_gun_alone_builds_to_the_chandelier(self):
        # Bars 61-66: shots only, no fist and no dodge; after the last stab (65, beat 2.75) the chandelier's pillar
        # has the lane alone until the stream out from under it (67).
        self.assertFalse([h for h in self.bars(61, 66) if h[1] == 's'])
        self.assertFalse(self.dodges(58, 69))
        self.assertEqual(bar_beat(self.chart, self.chart.time(m(GENESIS_CHANDELIER))), (66, 3))
        self.assertEqual([o['type'] for o in self.obstacles(m(GENESIS_CHANDELIER))], ['Sidestep'])   # rising, alone
        last = self.chart.time(B(65, 2.75))
        self.assertTrue(self.cues(B(65, 2.75)))
        self.assertFalse([h for h in self.chart.hits if last + .05 < h[0] < self.chart.time(B(67)) - .05])
        self.assertEqual(len(self.bars(67, 68)), 10)                             # the stream across and back
        tank, = self.cues(m(232))                                                # bar 77
        self.assertEqual(tank[1], 'c')
        heavy, = self.cues(m(280))                                               # bar 89
        self.assertEqual(heavy[1], 'c')

    def test_fists_on_the_drum_fill_grow(self):
        # FISTS ON THE DRUM FILL, the level's own figure: the fill's hits in bars 70, 74, 78 and 86, the cell growing
        # in count (three, three, four, four) and in what leads into it (a lean on 74's kick; 78 and 86 add the kick).
        hits = {bar: [beat for (b, beat) in (bar_beat(self.chart, at) for at in self.strikes) if b == bar]
                for bar in (70, 74, 78, 82, 86)}
        self.assertEqual(hits, {70: [2, 2.75, 4], 74: [2, 3.25, 4], 78: [1, 2, 2.75, 4], 82: [], 86: [1, 2, 3.25, 4]})
        self.assertEqual([b for b, _ in self.dodges(74, 74)], [(74, 1)])
        # 82: the fill as dodges, a gate on its last snare.
        self.assertEqual([b for b, _ in self.dodges(82, 82)], [(82, 2), (82, 2.75), (82, 4)])

    def test_the_helicopter_fight(self):
        # Its two bursts walk the glass in bars 85 and 89: nobody to strike under either; the corridor's sway and
        # shoot comes back under it (83-84), the fill's four between the bursts (86), the pair on the impact.
        self.assertFalse([h for h in self.bars(82, 85) if h[1] == 's'])
        self.assertFalse([h for h in self.bars(87, 90) if h[1] == 's'])
        sway = self.dodges(83, 84)
        self.assertEqual([b for b, _ in sway], [(83, 2), (83, 4), (84, 2), (84, 4)])
        for at, row in self.chart.rows.items():
            if row['obstacles'] and bar_beat(self.chart, at)[0] in (83, 84) and bar_beat(self.chart, at)[1] == 2:
                self.assertTrue(any(abs(h[0] - at) < .02 and h[1] != 's' for h in self.chart.hits))
        impact = self.cues(m(288))
        self.assertEqual(sorted(round(x) for _, _, x, *_ in impact), [-1, 1])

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
        # The drop is a guard for each hand on its downbeat, and nothing can be shot before it.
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
        # Fists on K S K, then the room answers on the bass's 2.75 (three, bar 20), fists again (21), then five (22).
        self.assertEqual([len(self.cues(m(b), 's')) for b in (1, 2)], [1, 1])
        self.assertEqual(len([h for h in self.cues(m(5.75)) if h[1] != 's']), 3)
        self.assertEqual([len(self.cues(m(b), 's')) for b in (8, 9, 10)], [1, 1, 1])
        self.assertEqual(len([h for h in self.bars(22, 22) if h[1] != 's']), 4)
        self.assertFalse([h for h in self.chart.hits if h[1] != 's' and abs(h[0] - drop) < .7])

    def test_the_bar_before_the_drop_is_empty(self):
        self.assertFalse(self.bars(18, 18))
        self.assertFalse(self.dodges(18, 18))

    def test_the_garage_brawls_on_the_claps_and_ends_on_both_hands(self):
        # 105-108: fists on the claps (half a beat late), the claps as arrivals stepping out at you, a burst of three.
        claps = {bar: [beat for (b, beat) in (bar_beat(self.chart, at) for at in self.strikes) if b == bar]
                 for bar in (105, 107)}
        self.assertEqual(claps, {105: [2.5, 4.5], 107: [1.5, 2.5, 4.5]})
        self.assertFalse([h for h in self.bars(106, 106) + self.bars(108, 108) if h[1] == 's'])
        self.assertEqual(len(self.cues(B(108, 1.5))), 3)
        # 109-113: the knees on the drop-out, a lean each way (the second a lean and a punch) a second apart, the
        # heavy where the tempo breaks, fists on the stutter's kicks and both hands on the last.
        leans = [at for at, row in self.chart.rows.items() if 225 < at < 228.5
                 and any(o['type'] == 'Sidestep' for o in row['obstacles'])]
        self.assertEqual(len(leans), 2)
        self.assertGreaterEqual(leans[1] - leans[0], .9)
        self.assertEqual(len([h for h in self.cues(442.5) if h[1] == 's']), 1)
        late = [h for h in self.chart.hits if h[0] > 224]
        self.assertTrue(all(abs(self.chart.beat_at(h[0]) * 4 - round(self.chart.beat_at(h[0]) * 4)) < .01 for h in late))
        self.assertFalse([h for h in late if h[1] != 's' and 0 < h[0] - leans[1] < 1.0])
        self.assertEqual([h[1] for h in late if h[0] > leans[1] + .1 and h[1] != 's'], ['c'])
        stutter = [at for at in self.strikes if at > self.chart.time(444.6)]
        self.assertEqual(len(stutter), 8)
        last = [h for h in self.chart.hits if h[0] > max(self.strikes) - .01]
        self.assertEqual(sorted(x > 0 for _, kind, x, *_ in last if kind == 's'), [False, True])
        self.assertEqual(len(last), 2)

    def test_the_body_rests_through_the_impact_and_the_service_corridors(self):
        # 87-103: nothing to dodge from the helicopter's ropes to the blast's duck; patient targets that never fire
        # on the voice's swells (97, 98, 100, 101), Toughs out of steel doors on the kick after the stabs (96, 100).
        self.assertFalse(self.dodges(86, 103))
        patient = [bar_beat(self.chart, h[0]) for h in self.chart.hits if h[4] == 'BeatSpawn_Stationary_NoFire']
        self.assertEqual(patient, [(97, 2), (98, 2), (100, 2), (101, 2)])
        self.assertEqual([(bar_beat(self.chart, t + self.chart.pop_lead * self.chart.unit), side)
                          for t, side, _ in self.chart.service_doors], [((96, 4.5), 1), ((100, 4.5), -1)])
        self.assertFalse([h for h in self.bars(88, 102) if h[1] == 's'])
        duck = self.obstacles(m(GENESIS_BLAST))
        self.assertEqual([o['type'] for o in duck], ['LimboShort'])


if __name__ == '__main__':
    unittest.main()
