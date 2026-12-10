"""Paper conversion and aim-path regression checks."""
import json
import unittest
from pathlib import Path

from gunkata.body.aim_path import _measure, aim_path
from gunkata.body import pack, skeleton
from gunkata.design.to_chart import _targets, compare, design_chart
from gunkata.levels.halo_ringfall import DATA
from gunkata.levels.halo_ringfall_dress import chart as ring_chart

FIXTURE = Path(__file__).parent / 'fixtures' / 'design_ringfall'


class G2Design(unittest.TestCase):
    def test_fixture_conversion_matches_its_frozen_reference(self):
        """The paper conversion of the fixture is unchanged (tests/fixtures/design_ringfall/expected_targets.json).
        The fixture is Ringfall's design revision 3; the level has moved on since (lifted staging, the pit), so the
        conversion is pinned to its own frozen output rather than to the current module."""
        paper, notes = design_chart(FIXTURE)
        frozen = json.loads((FIXTURE / 'expected_targets.json').read_text())['targets']
        got = [[round(t[0], 3), t[1]['enemyType'], t[1]['distance'], t[1]['placement'], t[1]['enemySequence']]
               for t in _targets(paper)]
        self.assertEqual(got, frozen)
        self.assertIn('Set-piece cues', '\n'.join(notes))

    def test_comparison_with_the_level_and_its_locked_guards(self):
        """compare() reports in its format, and every shield guard of the paper (the horn answers, locked since the
        design) is still due on its beat in the released level."""
        paper, _ = design_chart(FIXTURE)
        level = ring_chart(paper.duration, DATA)
        report = compare(paper, level)
        self.assertIn('Matched', report[0])
        self.assertTrue(all(line.startswith(('enemy ', 'obstacle ')) for line in report[1:]))
        guards = [t for t in _targets(paper) if t[1]['enemyType'] == 'Shield']
        theirs = [t for t in _targets(level) if t[1]['enemyType'] == 'Shield']
        self.assertEqual(len(guards), 36)
        # Halo's release (gunkata/levels/halo_release.py) moved the horn answers onto the horn's measured attacks
        # (the triple's third hit from beat 4.25 to beat 3): those guards are checked against the release's times
        from gunkata.levels.halo_release import ON_THE_ATTACK, REACH_LAG, horn_onsets  # noqa: F401
        from gunkata.levels.halo_release import triple_times
        later = triple_times()
        moved = [(pin, later[min(later, key=lambda k: abs(k - pin))] if what in ('triple 2', 'triple 3') else
                  onset - (0.0 if pin in ON_THE_ATTACK else REACH_LAG)) for pin, onset, what in horn_onsets()]
        for g in guards:
            at = paper.time(g[0])
            want = next((t for pin, t in moved if abs(pin - at) < .01), at)
            self.assertTrue(any(abs(level.time(t[0]) - want) <= .02 for t in theirs), g[0])

    def test_declared_place_boundaries(self):
        """The gates receive the paper's place names and world boundaries."""
        from gunkata.design.load import load_design
        from gunkata.gates.cli import design_places
        design = load_design(FIXTURE)
        declared = design_places(design)
        place = design.places[0]
        self.assertEqual(declared[0]['name'], place.name)
        self.assertAlmostEqual(declared[0]['t1'], design.song.t(place.last_bar + 1))
        self.assertAlmostEqual(declared[0]['z1'], declared[0]['t1'] * design.song.speed)

    def test_aim_path_sweep(self):
        """An outside-in ordering swings wider and reverses more than a sweep."""
        def events(yaws):
            return [dict(t=i, yaw=yaw) for i, yaw in enumerate(yaws)]
        outside = _measure(events([-30, 30, -15, 15]))
        sweep = _measure(events([-30, -15, 15, 30]))
        self.assertGreater(outside['widest'], sweep['widest'])
        self.assertGreater(outside['reversals'], sweep['reversals'])

    def test_fixture_body_path(self):
        """The design produces body-model aim blocks."""
        chart = pack.from_design(FIXTURE)
        self.assertTrue(aim_path(chart, skeleton.Grid(chart)))


if __name__ == '__main__':
    unittest.main()
