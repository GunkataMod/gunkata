"""The nine levels build to the bytes recorded in tests/fixtures/build_hashes.json (tools/build_hashes.py).

Each level is built as `cinematic` builds it, both the Gunkata and the stock-game build, on the synthetic sequences and
a silent stand-in for the song. A failure means a level's output changed. If that was intended (a declared revision
of that level), say so and record it: `python3 tools/build_hashes.py --write LEVEL`. About 50 s.
"""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))

import build_hashes  # noqa: E402


class BuildHashTests(unittest.TestCase):
    def test_the_stand_in_is_a_silent_ogg_of_the_right_length(self):
        from gunkata.export import ogg_duration

        self.assertAlmostEqual(ogg_duration(build_hashes.stand_in(123.456)), 123.456, places=4)

    def test_the_nine_levels_build_to_their_recorded_bytes(self):
        record = build_hashes.record()
        self.assertEqual(sorted(record), sorted(build_hashes.LEVELS))
        for key in build_hashes.LEVELS:
            for kind in ('modkit', 'stock'):
                with self.subTest(level=key, build=kind):
                    now = build_hashes.hashes(key, modkit=kind == 'modkit')
                    then = record[key][kind]
                    differ = sorted(n for n in set(now['members']) | set(then['members'])
                                    if now['members'].get(n) != then['members'].get(n))
                    self.assertEqual(now['all'], then['all'], f'{key} ({kind}) changed: {", ".join(differ)}. '
                                     'If intended, run python3 tools/build_hashes.py --write ' + key)


if __name__ == '__main__':
    unittest.main()
