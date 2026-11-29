"""The simulator's command line: what it needs, what it prints, and what its help explains."""
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import contextlib
from importlib.util import find_spec
import io
from pathlib import Path
import sys
import tempfile
import unittest

QA = bool(find_spec("numpy") and find_spec("PIL"))
if QA:
    from test_export import ogg_identification_fixture
    from tools import preview_scene
    from gunkata.chartkit import Chart
    from gunkata.export import build_scene


def run(*arguments):
    argv, sys.argv = sys.argv, ["preview_scene.py", *map(str, arguments)]
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                preview_scene.main()
                status = 0
            except SystemExit as stop:
                status = stop.code
    finally:
        sys.argv = argv
    return status, out.getvalue(), err.getvalue()


@unittest.skipUnless(QA, "Desktop QA dependencies are optional.")
class SimulatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        chart = Chart(120, 0.0, 20)
        chart.phrase(8, "n0 . _ . |L")
        chart.event(12, "FixtureCue")
        draft = chart.draft([("Steady", 0, 20)])
        cls.package = Path(cls.folder.name) / "level.zip"
        cls.package.write_bytes(build_scene(draft, title="Simulator fixture", audio=ogg_identification_fixture(20)))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_the_sheet_is_headed_gunkata_simulator_and_the_help_explains_every_printed_figure(self):
        self.assertEqual(preview_scene.HEADER, "Gunkata simulator")
        scene = preview_scene.Scene(self.package, encounters=True)
        _, stats = preview_scene.render(scene, 5.0, (64, 36), eye_x=0, eye_y=1.65, speed=3.0, fov=94)
        for key in stats:
            self.assertIn(key, preview_scene.LEGEND)
        status, out, _ = run("--help")
        self.assertEqual(status, 0)
        self.assertIn("approximate_camera_envelope_contacts", out)
        self.assertIn("starts to squat 0.55 s before", out)

    def test_the_camera_squats_when_the_help_says_it_does(self):
        scene = preview_scene.Scene(self.package, encounters=True)
        bar = 5.0                                   # the deep bar of the fixture, on beat 10
        heights = [round(scene.player(bar + delta, 1.65)[1], 3) for delta in (-.56, -.10, 0, .10, .30, .51)]
        self.assertEqual(heights[0], 1.65)
        self.assertEqual(heights[1:4], [1.125] * 3)          # 0.25 m under the underside at 1.375 m
        self.assertTrue(1.125 < heights[4] < 1.65)
        self.assertEqual(heights[5], 1.65)
        lean = scene.player(6.0, 1.65)[0]           # the pillar on the left half, on beat 12
        self.assertAlmostEqual(lean, .2)

    def test_times_are_optional_when_another_option_names_the_frames(self):
        output = Path(self.folder.name) / "sheet.png"
        status, out, err = run(self.package, output, "--encounters", "--depth-times", 5)
        self.assertEqual((status, output.exists(), len(out.splitlines())), (0, True, 1), err)
        status, _, err = run(self.package, Path(self.folder.name) / "none.png")
        self.assertEqual(status, 2)
        self.assertIn("Give --times, or --motion-event EVENT", err)
        status, _, err = run(self.package, Path(self.folder.name) / "none.png", "--motion-event", "Nothing")
        self.assertEqual(status, 2)
        self.assertIn("No event named", err)


if __name__ == "__main__":
    unittest.main()
