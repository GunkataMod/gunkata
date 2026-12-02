"""tools/score_sheet.py on a synthetic notes file: drum line, motifs, tension, sections, the chart lane."""
import unittest

from tools import chart_patterns as cp
from tools import score_sheet as ss


def notes_file(bars=8, bpm=120.0):
    """Kick on 1 and 3, snare on 2 and 4; a bass riff (E2 E2 G2 on steps 0, 3, 6) that changes in the last two bars;
    louder from bar 4 on."""
    beat = 60 / bpm
    drums = {'kick': [], 'snare': [], 'hihat': [], 'tom': [], 'cymbal': []}
    bass = []
    for b in range(bars):
        t0 = b * 4 * beat
        drums['kick'] += [[t0, .9], [t0 + 2 * beat, .9]]
        drums['snare'] += [[t0 + beat, .8], [t0 + 3 * beat, .8]]
        riff = ((0, 40), (3, 40), (6, 43)) if b < bars - 2 else ((0, 45), (8, 45), (12, 47))
        for step, midi in riff:
            t = t0 + step * beat / 4
            bass.append([t, t + .1, midi, .6])
    loud = [(-20.0 if i * .1 < 4 * 4 * beat else -6.0) for i in range(int(bars * 4 * beat / .1) + 10)]
    return {'drums': drums, 'notes': {'bass': bass}, 'words': [[2 * beat, 2.2 * beat, 1, .9]],
            'loudness': {'hop': .1, 'mix': loud}}


class ScoreSheetTest(unittest.TestCase):
    def setUp(self):
        self.grid = cp.Grid.regular(120.0, 0.0, 20.0)

    def test_drum_line_and_bass_motifs(self):
        lines = ss.sheet(notes_file(), self.grid)
        drums = [l.split()[-1] for l in lines if l.strip().startswith('drums')]
        self.assertEqual(drums[0], 'K...S...K...S...')
        bass = [l for l in lines if l.strip().startswith('bass')]
        letters = [l.split()[2] for l in bass]
        self.assertEqual(letters[:6], ['A'] * 6)           # the riff comes back: the same letter
        self.assertNotEqual(letters[6], 'A')                # a new riff: a new letter
        self.assertIn('E2', bass[0])
        self.assertTrue(any(l.strip().startswith('voice  ..') for l in lines))

    def test_tension_rises_with_the_level_and_a_section_starts(self):
        lines = [l for l in ss.sheet(notes_file(), self.grid) if not l.startswith('       ')]
        tension = [int(l.split()[3][1]) for l in lines]
        self.assertGreater(tension[5], tension[1])
        sections = [l.split()[4] for l in lines]
        self.assertTrue(sections[0].startswith('*'))
        self.assertTrue(any(s.startswith('*') for s in sections[3:6]))   # the loud half is a new section

    def test_motif_letters(self):
        a = ((0, 3, 6), (0, 0, 3))
        b = ((0, 8, 12), (0, 0, 2))
        same_rhythm = ((0, 3, 6), (0, 5, 7))
        self.assertEqual(ss.motif_letters([a, a, b, same_rhythm, None]), ['A', 'A', 'B', "A'", ' '])

    def test_the_chart_lane(self):
        rows = [{'time': 16 * .5, 'beat': 16, 'targets': [], 'obstacles': [{'type': 'Sidestep', 'placement': 'Right'}],
                 'dynamicObstacles': []},
                {'time': 17 * .5, 'beat': 17, 'targets': [{'enemyType': 'Normal', 'placement': [1, 0],
                                                           'offset': [0, 0, 0, 0, 1, 0, 0], 'distance': 'Middle',
                                                           'sequence': '__DefaultEnemySequence'}],
                 'obstacles': [], 'dynamicObstacles': []}]
        events, _ = cp.read_official({'meta': {'tempoSections': [{'bpm': 120.0}], 'songLength': 20.0}, 'beats': rows})
        cp.actions(events, self.grid)
        lines = ss.sheet(notes_file(), self.grid, events, 5, 5)
        chart = [l for l in lines if l.strip().startswith('chart')][0]
        self.assertEqual(chart.split()[-1], '<...o...........')


if __name__ == '__main__':
    unittest.main()
