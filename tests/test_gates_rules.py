"""Synthetic checks for play rules, chart bounds, and gate reporting."""
import csv
import tempfile
import unittest
from pathlib import Path

from gunkata.gates import cli, rules


def enemy(t, kind='enemy', etype='Normal', **changes):
    event = dict(kind=kind, etype=etype, arrival='stands', t_cue=t, t_due=t,
                 t_appear=t - 1, x_due=2, y_due=0, ahead_due=5,
                 t_first_fire=t, hits=1, seq='test')
    event.update(changes)
    return event


def obstacle(t):
    return dict(kind='obstacle', otype='wall', t_contact=t)


def chart(*events):
    return dict(id='synthetic', duration=200, grid=dict(bpm=120, beat_times=[i * .5 for i in range(401)]),
                events=list(events))


def gate(gates, name):
    return next(g for g in gates if g['id'] == name)


def motif(answer='punch', status='confirmed', time=10):
    return dict(motif='test', bar='5', beat='1', time_s=str(time), status=status, answer=answer)


class PlayRulesTests(unittest.TestCase):
    def test_punch_spacing(self):
        for delta, status in ((.30, 'FAIL'), (.40, 'PASS')):
            with self.subTest(delta=delta):
                events = [enemy(10, kind='guard', etype='Shield'),
                          enemy(10 + delta, x_due=.6, ahead_due=1.4)]
                self.assertEqual(gate(rules.play_rules(chart(*events)), 'R1a')['status'], status)

    def test_shot_then_punch(self):
        for delta, status in ((.2, 'FAIL'), (.5, 'PASS')):
            with self.subTest(delta=delta):
                events = [enemy(10), enemy(10 + delta, x_due=0, ahead_due=1)]
                self.assertEqual(gate(rules.play_rules(chart(*events)), 'R1b')['status'], status)

    def test_punch_motif_and_missing_table(self):
        cases = [([enemy(11, kind='guard', etype='Shield', t_cue=10.25)], 'PASS', 'PASS'),
                 ([enemy(10, x_due=0, ahead_due=1)], 'FAIL', 'PASS'),
                 ([], 'FAIL', 'FAIL')]
        for events, r2, r5 in cases:
            with self.subTest(events=events):
                gates = rules.play_rules(chart(*events), [motif()], .5)
                self.assertEqual((gate(gates, 'R2')['status'], gate(gates, 'R5')['status']), (r2, r5))
        gates = rules.play_rules(chart(), [motif(status='guess')], .5)
        self.assertEqual([(gate(gates, g)['status'], gate(gates, g)['value']) for g in ('R2', 'R5')],
                         [('PASS', '0 / 0'), ('PASS', '0 / 0')])
        gates = rules.play_rules(chart(), None, .5)
        self.assertEqual([gate(gates, g)['status'] for g in ('R2', 'R5')], ['N/A', 'N/A'])

    def test_any_and_dodge_answers(self):
        for answer, events, expected in (
            ('any', [enemy(10.25)], 'PASS'),
            ('any', [enemy(11, kind='guard', etype='Shield', t_cue=10.25)], 'PASS'),
            ('any', [enemy(10.3)], 'FAIL'),
            ('dodge', [obstacle(10.25)], 'PASS'),
            ('dodge', [enemy(10), obstacle(10.3)], 'FAIL'),
        ):
            with self.subTest(answer=answer, events=events):
                self.assertEqual(rules.motif_gate(chart(*events), [motif(answer)], .5)['status'], expected)

    def test_brute_alone_and_shield_exclusion(self):
        for delta, status in ((.3, 'FAIL'), (1.0, 'PASS')):
            with self.subTest(delta=delta):
                events = [enemy(10, etype='ChuckNorris', hits=4), enemy(10 + delta)]
                self.assertEqual(gate(rules.play_rules(chart(*events)), 'R3')['status'], status)
        events = [enemy(10, etype='Shield', hits=4), enemy(10.3)]
        self.assertEqual(gate(rules.play_rules(chart(*events)), 'R3')['value'], 0)

    def test_movers_beside_player(self):
        def mover(t, x=1):
            return enemy(t, arrival='runs_in', x_due=x, ahead_due=1, t_first_fire=t + 1.5)
        for count, status in ((6, 'PASS'), (7, 'FAIL')):
            with self.subTest(count=count):
                g = gate(rules.play_rules(chart(*(mover(i * 2) for i in range(count)))), 'R4')
                self.assertEqual((g['value'], g['status']), (count, status))
        g = gate(rules.play_rules(chart(*(mover(i * 2) for i in range(6)), mover(20, .5))), 'R4')
        self.assertEqual((g['value'], g['status']), (6, 'PASS'))

    def test_optional_punches(self):
        events = [enemy(1, x_due=.6, ahead_due=.6), enemy(2, x_due=0, ahead_due=1),
                  enemy(3, etype='Shield', x_due=0, ahead_due=1),
                  enemy(4, kind='bomb', x_due=0, ahead_due=1), enemy(5)]
        g = rules.optional_punches(chart(*events))
        self.assertEqual((g['value'], g['status']), (2, 'REPORT'))

    def test_read_motifs_csv(self):
        rows = [motif(), motif('dodge', 'guess', 12)]
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            path = Path(folder) / 'motifs.csv'
            with path.open('w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            self.assertEqual(rules.read_motifs(path), rows)


class ChartBoundsTests(unittest.TestCase):
    def assert_bound(self, name, events, value, status):
        g = gate(rules.chart_bounds(chart(*events), .5), name)
        self.assertEqual((g['value'], g['status']), (value, status))

    def test_c1_whole_beats(self):
        self.assert_bound('C1', [enemy(0), obstacle(1)], 100.0, 'PASS')
        self.assert_bound('C1', [enemy(0), obstacle(1.25)], 0.0, 'FAIL')

    def test_c2_longest_gap(self):
        self.assert_bound('C2', [enemy(0), enemy(17)], 17.0, 'PASS')
        self.assert_bound('C2', [enemy(0), enemy(18)], 18.0, 'FAIL')

    def test_c3_number_of_gaps(self):
        for count, status in ((4, 'PASS'), (5, 'FAIL')):
            with self.subTest(count=count):
                self.assert_bound('C3', [enemy(i * 9) for i in range(count + 1)], count, status)

    def test_c4_armed_share(self):
        self.assert_bound('C4', [enemy(i) for i in range(17)] +
                          [enemy(i + 17, t_first_fire=None) for i in range(3)], 85.0, 'PASS')
        self.assert_bound('C4', [enemy(i) for i in range(16)] +
                          [enemy(i + 16, t_first_fire=None) for i in range(4)], 80.0, 'FAIL')

    def test_c5_gentle_opening(self):
        for count, status in ((4, 'PASS'), (5, 'FAIL')):
            with self.subTest(count=count):
                self.assert_bound('C5', [enemy(1) for _ in range(count)], count, status)

    def test_c6_heavy_bars(self):
        for count, status in ((6, 'PASS'), (7, 'FAIL')):
            with self.subTest(count=count):
                events = [event for bar in range(count)
                          for event in ([enemy(bar * 2 + .1 * i) for i in range(4)] +
                                        [obstacle(bar * 2 + .5 * i) for i in range(3)])]
                self.assert_bound('C6', events, count, status)


class CliTests(unittest.TestCase):
    def test_tiers(self):
        for gid in ('R1a', 'S1', 'W5', 'P7c', 'P9a', 'P9b', 'P9c', 'P9d', 'P9e', 'P9f'):
            with self.subTest(gid=gid):
                self.assertEqual(cli.tier_of(dict(id=gid, status='FAIL')), 'FIRM')
        for gid in ('W1', 'W3', 'W4', 'D1'):
            with self.subTest(gid=gid):
                self.assertEqual(cli.tier_of(dict(id=gid, status='FAIL')), 'DESCRIPTIVE')
        for status in ('REPORT', 'CHECK'):
            self.assertEqual(cli.tier_of(dict(id='P2a', status=status)), 'DESCRIPTIVE')
        self.assertEqual(cli.tier_of(dict(id='P2a', status='FAIL')), 'BOUNDED')

    def test_body_gates(self):
        """S3 is FIRM (under half of an enemy visible when due); D3 reports the WARN lines (under 70 %)."""
        def target(verdict, text, at):
            return {'written': at, 'token': 'n+1^', 'enemy': 'Normal',
                    'body': {'verdict': verdict, 'findings': [[verdict, text]] if text else []}}
        rep = {'target_count': 3, 'targets': [target('MUST FIX', 'body: 40% of him visible when due', 45.59),
                                              target('WARN', 'body: 60% of him visible when due', 28.7),
                                              target('clear', '', 3.0)]}
        s3, d3 = cli.body_gates(rep, {'summary': {'body_must_fix': 1}})
        self.assertEqual((s3['id'], s3['value'], s3['status'], cli.tier_of(s3)), ('S3', 1, 'FAIL', 'FIRM'))
        self.assertEqual(s3['offenders'][0]['t'], 45.59)
        self.assertIn('the eyes count 1', s3['detail'])
        self.assertEqual((d3['id'], d3['value'], d3['status'], cli.tier_of(d3)), ('D3', 1, 'REPORT', 'DESCRIPTIVE'))
        rep['targets'] = rep['targets'][1:]
        self.assertEqual(cli.body_gates(rep)[0]['status'], 'PASS')

    def test_report_tier_counts(self):
        gates = [rules._gate('R1a', 'firm', 1, '0', False),
                 rules._gate('P2a', 'bounded', 0, '0', True),
                 rules._gate('D1', 'descriptive', 1, '0', False)]
        for g in gates:
            g['tier'] = cli.tier_of(g)
        report = cli.report({'title': 'x'}, gates)
        for heading in ('FIRM  (1 gates, 1 failing)', 'BOUNDED  (1 gates, 0 failing)',
                        'DESCRIPTIVE  (1 gates, 1 failing)'):
            self.assertIn(heading, report)


if __name__ == '__main__':
    unittest.main()
