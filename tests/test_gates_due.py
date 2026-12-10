"""The gates read a ZIP's pop-in due times as the designer's time, the same as gunkata.body.pack."""
import io
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest

import sequence_fixture  # synthetic sequence definitions
from test_export import ogg_identification_fixture
from gunkata.chartkit import Chart
from gunkata.export import build_scene
from gunkata.gates import place_gates as PG


class GateDueTests(unittest.TestCase):
    def test_off_grid_pop_in_due(self):
        chart = Chart(120, 0.3, 20)
        chart.foe(10.37, 0, 0, 'n', 'M', 'bs')
        draft = chart.draft([('Steady', 0, 20)])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'level.zip'
            path.write_bytes(build_scene(draft, title='Fixture', audio=ogg_identification_fixture(20)))
            F, PL, ML, R, BP, analyze, grids, L, CPth = PG._imports()
            with redirect_stdout(io.StringIO()):
                grid = grids.OursGrid(str(path))
            built = PG.zip_chart(path, grid)
        pops = [e for e in built['events'] if e.get('arrival') == 'pops_in']
        self.assertEqual(len(pops), 1)
        self.assertAlmostEqual(pops[0]['t_due'], chart.time(10.37), delta=0.002)

    def test_own_lead_due(self):
        chart = Chart(120, 0.3, 20)
        chart.record_leads = True
        chart.pop_lead = 3
        chart.foe(14.4, 1, 0, 'n', 'M', 'bs')
        chart.pop_lead = 1
        draft = chart.draft([('Steady', 0, 20)])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'level.zip'
            path.write_bytes(build_scene(draft, title='Fixture', audio=ogg_identification_fixture(20)))
            F, PL, ML, R, BP, analyze, grids, L, CPth = PG._imports()
            with redirect_stdout(io.StringIO()):
                grid = grids.OursGrid(str(path))
            built = PG.zip_chart(path, grid)
        pops = [e for e in built['events'] if e.get('arrival') == 'pops_in']
        self.assertAlmostEqual(pops[0]['t_due'], chart.time(14.4), delta=0.002)


if __name__ == '__main__':
    unittest.main()
