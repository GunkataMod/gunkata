"""R6: a ZIP whose first tempo section starts later than one beat is refused (FIRM)."""
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from gunkata.gates import rules as RU


def _zip(start, spb=24000.0):
    path = Path(tempfile.mkdtemp()) / 'probe.zip'
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('Gunkata-abc.pw_event', json.dumps({'tempoSections': [
            {'startSample': start, 'samplesPerBeat': spb, 'beatsPerMeasure': 4}]}))
    return path


class FirstTempoTests(unittest.TestCase):
    def test_sample_zero_and_inside_the_first_beat_pass(self):
        for start in (0, 8160, 24000):
            gate = RU.first_tempo_gate(_zip(start))
            self.assertEqual((gate['id'], gate['status']), ('R6', 'PASS'), start)

    def test_later_than_one_beat_fails(self):
        gate = RU.first_tempo_gate(_zip(57600))          # 2.4 beats in: the take that froze on load
        self.assertEqual(gate['status'], 'FAIL')
        self.assertEqual(gate['value'], 2.4)
        self.assertEqual(RU.first_tempo_gate(_zip(24001))['status'], 'FAIL')

    def test_a_zip_without_a_tempo_section_is_not_applicable(self):
        path = Path(tempfile.mkdtemp()) / 'none.zip'
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('readme.txt', 'x')
        self.assertEqual(RU.first_tempo_gate(path)['status'], 'N/A')

    def test_the_gate_is_firm(self):
        from gunkata.gates import cli
        self.assertEqual(cli.tier_of({'id': 'R6', 'status': 'FAIL'}), 'FIRM')


if __name__ == '__main__':
    unittest.main()
