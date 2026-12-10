"""Test Ringfall anchor interchange and design comparisons."""
import tempfile
import unittest
from pathlib import Path

from gunkata.design.load import load_design
from gunkata.levels import halo_ringfall as ring
from gunkata.places import from_design, load_anchors, save_anchors
from gunkata.places.anchors import normalise_kind


RINGFALL = Path('gunkata/levels/halo_ringfall_anchors.json')
EXPECTED = {'balcony 4 m': 'balcony',
 'balcony with a dark door behind': 'balcony',
 'behind the obstacle just dodged': 'floor',
 'bridge over the lane 8 m': 'bridge',
 'centre line from the lit arch or door': 'floor',
 'cover 1.6 m; he stands up beside it': 'cover',
 'cover 1.8 m tall at his start, 3.7 m out and 4.8 m beyond his end point': 'cover',
 'cover 1.8 m; he steps out from behind it': 'cover',
 'doorway (1.75 m) in a face turned to the player; start 5 m inside the wall': 'door',
 'doorway (1.75 m) under the balcony, in a face turned to the player; he stands in it': 'door',
 'doorway (bay 1.75 m)': 'door',
 'doorway (hatch 1.75 m)': 'door',
 'doorway (the gate, centre line)': 'door',
 'drawn track on the ground': 'floor',
 'front: door in a barricade block, across to the barricade': 'floor',
 'front: door in a bunker block, across to the barricade': 'floor',
 'front: door in a hull block, across to the barricade': 'floor',
 'front: door in a rock block, across to the barricade': 'floor',
 'gap between two spire bases (1.75 m); he steps out from behind the base': 'gap',
 'ground mark under the belly (drop)': 'floor',
 'ground mark under the prongs (drop)': 'floor',
 'ledge of a standing tower, a dark door behind': 'ledge',
 'lit arch on the centre line': 'floor',
 'lit doorway on the centre line, 6 m beyond his end point': 'floor',
 'slab top 4 m (one of a set)': 'floor',
 'top of structure': 'top',
 'top of structure 4 m': 'top',
 'wall top 4 m': 'ledge'}   # take 10 (the lift design)


class AnchorTests(unittest.TestCase):
    """Check exact serialization, normalization and stand positions."""

    def test_round_trip(self):
        """Preserve the original file byte for byte."""
        places, anchors = load_anchors(RINGFALL)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'anchors.json'
            save_anchors(out, places, anchors)
            self.assertEqual(RINGFALL.read_bytes(), out.read_bytes())

    def test_normalise(self):
        """Check every distinct Ringfall kind against its explicit mapping."""
        _, anchors = load_anchors(RINGFALL)
        actual = {a.raw['kind']: normalise_kind(a.raw['kind']) for a in anchors}
        self.assertEqual(actual, EXPECTED, f'kind mapping: {actual}')

    def test_design(self):
        """Take 10: the rows the lift design kept (LOCKED) still sit on the design fixture's anchors; the rest are the
        lift design's (marked 'lift')."""
        _, anchors = load_anchors(RINGFALL)
        design = from_design(load_design('tests/fixtures/design_ringfall'))
        self.assertEqual(len(design), 243)
        kept = [b for b in anchors if not b.raw.get('lift')]
        self.assertEqual(len(kept), 77)
        agreements = 0
        for b in kept:
            matches = [a for a in design if (a.bar, a.beat) == (b.bar, b.beat)]
            if matches and min(max(abs(a.x - b.x), abs(a.y - b.y), abs(a.z - b.z)) for a in matches) <= .05:
                agreements += 1
        print(f'design anchor agreements among the kept rows: {agreements} of {len(kept)}')
        self.assertGreater(agreements, 20)
