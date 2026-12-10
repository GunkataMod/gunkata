import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import unittest

from gunkata.chartkit import Chart


def chart():
    c = Chart(120, 0.0, 80.0)
    c.section('One', 4)
    c.phrase(4, 'n-1 n+1 t-2 t+2 c0 . . . n-1&n0&n+1 . s- s+ n+1 n+2 . .', repeat=2)
    c.section('Two', 36)
    c.phrase(36, 'n-1 n-1 n+1 n+1 t0 . n-2 n+2', step=.5, repeat=4)
    c.phrase(55, '|L . |R . |L . _ . |R . |L . - .')
    c.section('Three', 70)
    c.phrase(70, 't-1 . n+1 . c0')
    c.duck_at(c.time(78))
    return c


def kinds(c):
    return [t['enemyType'] for seconds in sorted(c.rows) for t in c.rows[seconds]['targets']]



_EXTRAS = []


def setUpModule():          # the released Derezzed and Genesis use stock names beyond the chart kit's (sequence_fixture)
    import sequence_fixture
    context = sequence_fixture.with_extras()
    context.__enter__()
    _EXTRAS.append(context)


def tearDownModule():
    _EXTRAS.pop().__exit__(None, None, None)

class ThinnedTests(unittest.TestCase):
    def test_hard_is_the_chart_itself_and_easier_charts_are_new(self):
        c = chart()
        before = c.beat_data()
        self.assertIs(c.thinned('Hard'), c)
        easy = c.thinned('Easy')
        self.assertEqual(c.beat_data(), before)
        self.assertEqual(easy.beat_data(), c.thinned('Easy').beat_data())
        with self.assertRaises(ValueError):
            c.thinned('Expert')

    def test_keeps_the_measured_share_of_cue_moments(self):
        c = chart()
        self.assertAlmostEqual(c.kept(c.thinned('Normal')), .82, delta=.03)
        self.assertAlmostEqual(c.kept(c.thinned('Easy')), .69, delta=.03)

    def test_half_beat_fills_go_before_whole_beats(self):
        c = chart()
        normal = c.thinned('Normal')
        gone = {round(h[0], 3) for h in c.hits} - {round(h[0], 3) for h in normal.hits}
        self.assertTrue(gone)
        self.assertTrue(all(abs(c.beat_at(t) * 2 % 2 - 1) < .01 or 36 <= c.beat_at(t) < 52 for t in gone), gone)

    def test_guards_walls_heavies_and_section_openers_keep_their_moments(self):
        c = chart()
        for name in ('Normal', 'Easy'):
            easier = c.thinned(name)
            left = {round(h[0], 3) for h in easier.hits}
            self.assertEqual(kinds(easier).count('Shield'), kinds(c).count('Shield'))
            for beat in (4, 8, 12, 36, 70, 74):      # section openers, heavies, the wall, the last cue
                self.assertIn(round(c.time(beat), 3), left, (name, beat))
            self.assertEqual(easier.report()[1], [])

    def test_softens_heavies_toughs_and_walls(self):
        c = chart()
        normal, easy = kinds(c.thinned('Normal')), kinds(c.thinned('Easy'))
        self.assertEqual(kinds(c).count('ChuckNorris'), 3)
        self.assertEqual(normal.count('ChuckNorris'), 2)
        self.assertEqual(easy.count('ChuckNorris'), 1)
        self.assertLess(easy.count('Tough') - 2, normal.count('Tough') - 1)
        wall = c.thinned('Easy').rows[round(c.time(12), 5)]['targets']
        self.assertEqual(len(wall), 2)
        self.assertEqual(len(c.thinned('Easy').hits), len(easy))

    def test_obstacles_stay_unless_asked_and_prop_obstacles_always(self):
        c = chart()
        moves = lambda x: [s for s in sorted(x.rows) if x.rows[s]['obstacles']]
        self.assertEqual(moves(c.thinned('Easy')), moves(c))
        fewer = moves(c.thinned('Easy', keep_obstacles=False))
        self.assertLess(len(fewer), len(moves(c)))
        self.assertIn(round(c.time(78), 5), fewer)       # a prop is built around it
        self.assertIn(round(c.time(55), 5), fewer)       # the first of its section

    def test_downbeats_are_the_last_to_go(self):
        c = Chart(120, 0.0, 60.0)
        c.phrase(2, 'n-1 n+1 n-1 n+1', repeat=20)        # bar lines at beats 2, 6, 10 ...
        easy = c.thinned('Easy', downbeat=2)
        left = {round(c.beat_at(h[0])) for h in easy.hits}
        self.assertTrue(all(beat in left for beat in range(2, 82, 4)))


class WorkoutTests(unittest.TestCase):
    def test_counts_squats_leans_strikes_and_high_shots(self):
        c = Chart(120, 0.0, 60.0)
        c.phrase(4, '|L . |R . |L . _ . _ . - .')
        c.phrase(20, 's- s+ s- s0 n-1^ n+1^^ n+2 .')
        lines, flags = c.workout()
        text = '\n'.join(lines)
        self.assertIn('3.0 squats/min (2 deep, 1 shallow; longest run 3 in 2.0s from 5.0s), 3.0 leans/min', text)
        self.assertIn('strikes: 2 left side, 1 right, 1 centre', text)
        self.assertIn('2 shots above head height', text)
        self.assertIn('leans 33/67', text)       # two pillars on the left are two leans to the right
        self.assertEqual(flags, [])

    def test_work_and_rest(self):
        c = Chart(120, 0.0, 60.0)
        c.phrase(4, 'n0 n0 n0 n0 n0')            # 2.0-4.0 s
        c.phrase(20, 'n0 n0 n0')                 # 10.0-11.0 s
        text = '\n'.join(c.workout()[0])
        self.assertIn('2 spells of work (median 2.0s, longest 2.0s), 1 rests over 2s (longest 6.0s, 6s in all)', text)

    def test_flags_a_lopsided_chart(self):
        c = Chart(120, 0.0, 60.0)
        c.phrase(4, 's- s- s- s+ s- s- s- s+ s- s- s- s-', step=2)
        lines, flags = c.workout()
        self.assertEqual(flags, ['  ? unbalanced strikes: 10 left, 2 right'])
        self.assertIn(flags[0], lines)
        even = Chart(120, 0.0, 60.0)
        even.phrase(4, 's- s+ s- s+ s- s+ s- s+ s- s+ s- s+', step=2)
        self.assertEqual(even.workout()[1], [])


class SceneDifficultyTests(unittest.TestCase):
    def test_each_stock_level_thins_cleanly_and_shares_its_stage(self):
        from gunkata.scenes import song_scene

        for track, duration in (('derezzed', 105.047), ('genesis', 235.01), ('emperor', 259.74)):
            hard, stage, text = song_scene(track, duration)
            self.assertIn('Normal: ', text)
            self.assertIn('squats/min', text)
            self.assertNotIn('? unbalanced', text)
            counts = [hard['counts']['target']]
            for name in ('Normal', 'Easy'):
                draft, same, _ = song_scene(track, duration, difficulty=name)
                self.assertEqual(same.art, stage.art)
                self.assertEqual(same.events, stage.events)
                self.assertEqual(same.palette_cues, stage.palette_cues)
                # Every obstacle stays: each has a shell, a prop or a perch in the shared art.
                self.assertEqual((draft['counts']['duck'], draft['counts']['sidestep']),
                                 (hard['counts']['duck'], hard['counts']['sidestep']))
                counts.append(draft['counts']['target'])
            self.assertGreater(counts[0], counts[1])
            self.assertGreater(counts[1], counts[2])
            self.assertGreater(counts[2], counts[0] * .55)


if __name__ == '__main__':
    unittest.main()
