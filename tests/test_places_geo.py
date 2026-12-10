"""Compare reusable geometry with the original Ringfall implementation."""
import math
import unittest
from types import SimpleNamespace

from gunkata.levels import halo_ringfall as ring
from gunkata.places.geo import Geo, merge_boxes, sub_box


def original_boxes(geo):
    """Reproduce Ringfall's models loop through the merged, per-material boxes."""
    chunk = ring.CHUNK
    pieces = {}
    cuts = {}
    out = {}
    for box, mat in geo.solids:
        for i in range(math.floor(box[4] / chunk), math.floor((box[5] - 1e-6) / chunk) + 1):
            lo = max(box[4], i * chunk)
            hi = min(box[5], (i + 1) * chunk)
            if hi - lo > 1e-3:
                pieces.setdefault(i, []).append((box[:4] + (lo, hi), mat))
    for box in geo.carves:
        for i in range(math.floor(box[4] / chunk), math.floor((box[5] - 1e-6) / chunk) + 1):
            cuts.setdefault(i, []).append(box)
    for i, items in pieces.items():
        for box, mat in items:
            parts = [box]
            for cut in cuts.get(i, []):
                parts = [p for part in parts for p in sub_box(part, cut)]
            out.setdefault(i, {}).setdefault(mat, []).extend(parts)
    for mat, centre, size, yaw, taper, tilt in geo.free:
        lo = centre[2] - size[2] / 2
        hi = centre[2] + size[2] / 2
        if yaw == 0 and taper == (1, 1) and tilt == (0.0, 0.0) and size[2] > chunk:
            for i in range(math.floor(lo / chunk), math.floor((hi - 1e-6) / chunk) + 1):
                a = max(lo, i * chunk)
                b = min(hi, (i + 1) * chunk)
                if b - a > 1e-3:
                    box = (centre[0] - size[0] / 2, centre[0] + size[0] / 2,
                           centre[1] - size[1] / 2, centre[1] + size[1] / 2, a, b)
                    out.setdefault(i, {}).setdefault(('free', mat), []).append(box)
        else:
            i = math.floor(centre[2] / chunk)
            out.setdefault(i, {}).setdefault(('turned', mat), []).append((centre, size, yaw, taper, tilt))
    for groups in out.values():
        for mat, boxes in groups.items():
            if not isinstance(mat, tuple) or mat[0] != 'turned':
                groups[mat] = merge_boxes(boxes)
    return out


class GeoTests(unittest.TestCase):
    """Exercise subtraction, merging, Ringfall parity and model output."""

    def test_subtraction_and_merge(self):
        """Check subtraction on every axis and merging on every axis."""
        box = (0, 4, 0, 4, 0, 4)
        self.assertEqual(sub_box(box, (5, 6, 0, 1, 0, 1)), [box])
        self.assertEqual(len(sub_box(box, (1, 3, 1, 3, 1, 3))), 6)
        for cut in ((-1, 5, 1, 3, 1, 3), (1, 3, -1, 5, 1, 3), (1, 3, 1, 3, -1, 5)):
            self.assertEqual(len(sub_box(box, cut)), 4)
        for axis in range(3):
            a = [0, 1, 0, 1, 0, 1]
            b = a[:]
            b[axis * 2:axis * 2 + 2] = [1, 2]
            self.assertEqual(len(merge_boxes([tuple(a), tuple(b)])), 1)

    def test_ringfall_equivalence(self):
        """Ringfall builds on gunkata/places' Geo (its own class only names its materials and chunk length): its
        primitives give the places Geo's boxes; tools/build_hashes.py and the take-4 build prove the level's bytes."""
        self.assertTrue(issubclass(ring.Geo, Geo))
        old = ring.Geo()
        new = Geo()
        for g in (old, new):
            g.solid((-4, 4, 0, 5, 0, 20))
            g.side_solid(-1, 4, 5, 0, 4, 0, 20)
            g.carve((-1, 1, 0, 2, 2, 3))
            g.shape('steel', (5, 2, 4), (1, 2, 1), yaw=20)
            g.panel('white', (-2, 2, 5, 5.1, 0, 20))
            g.runway((5, 10), (2, 7))
            g.bay('runner', 1, 1.2, 3.9, 6, run_start=(5, 10))
            g.bay('passage', -1, 1.2, 3.9, 12)
            g.bay('closed', 1, 1.2, 3.9, 17, passage=0)
            g.dark_door(3, 4, 1)
            g.end_door(2, 3)
            e = {'start': [5, 10], 'x': 2, 'z': 7, 'appear': 1, 'bar': 2, 'beat': 1}
            g.cover(e)
            g.door_block(e)
            g.stander(e)
            g.top(4, 4, 8)
            stands = [{'x': 4, 'y': 4, 'z': 14, 'bar': 2, 'beat': 1}]
            if g is old:
                ring.pier(g, 'pier', 1, stands)
                ring.column(g, 6, 14, 4)
            else:
                g.pier('pier', 1, stands)
                g.column(6, 14, 4)
        for name in ('solids', 'carves', 'free', 'openings'):
            self.assertEqual(getattr(old, name), getattr(new, name))
        self.assertEqual(original_boxes(old), new.carved())
        self.assertTrue(any(s[-1] == 4 for s in new.surfaces()))
        materials = {m: m for m in ('rock', 'steel', 'white', 'black', 'bone', 'navy', 'glow', 'blue',
                                     'amber', 'pale', 'hot', 'gold', 'cov', 'red', 'ember', 'green')}
        class World:
            """Record model placements for both implementations."""
            def __init__(self):
                """Initialise model storage and palette."""
                self.models = {}
                self.p = SimpleNamespace(**materials)
            def put(self, *args):
                """Ignore the recorded placement for this count comparison."""
        expected_count = sum(len(boxes) for groups in new.carved().values()
                             for mat, boxes in groups.items()
                             if not isinstance(mat, tuple) or mat[0] != 'turned')
        # Ringfall's models override splits and reskins walls; compare the shared rendering path.
        self.assertEqual(Geo.models(old, World(), materials), expected_count)
        self.assertEqual(new.models(World(), materials), expected_count)
