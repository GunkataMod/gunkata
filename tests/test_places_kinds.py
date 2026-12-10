"""Paper checks for each place builder and its dispatch report."""
import unittest

from gunkata.places import Anchor, Geo, build_places


def anchor(kind, x=4, z=5, y=0):
    """Make a synthetic anchor in place p."""
    return Anchor('a', kind, 'p', x, y, z, None, 0, 'pop', 1, 1, 'a', {})


class KindTests(unittest.TestCase):
    """Check openings, lane clearance and rejections for each kind."""

    def test_builders(self):
        """Dispatch each kind, including each one-sided pier configuration."""
        cases = [('tight', ['door', 'ledge'], 1.2, {}), ('hall', ['door', 'balcony'], 4.5, {}),
                 ('street', ['gap', 'top'], 3.5, {}), ('side', ['balcony', 'balcony'], 3.6, {}),
                 ('side', ['balcony', 'balcony'], 3.6, {'sides': (-1,)}),
                 ('side', ['balcony', 'balcony'], 3.6, {'sides': (1,)}),
                 ('open', ['cover', 'top'], 1.9, {}), ('void', ['bridge', 'floor'], 1.8, {})]
        for kind, kinds, lane, options in cases:
            with self.subTest(kind=kind, options=options):
                side = options.get('sides', (1,))[0]
                entries = [anchor(kinds[0], side * 5, 5), anchor(kinds[1], side * 5, 13, 4),
                           anchor('invalid', 5, 18)]
                if kind == 'hall':
                    entries[1].x = side * 5.5
                if kind == 'side' and 'sides' not in options:
                    entries[1].x = -5
                if kind == 'open':
                    entries[0].start = (side * 7, 7)
                    entries[0].arrival = 'run'
                geo = Geo()
                p = {'key': 'p', 'kind': kind + ' extra words', 'z0': 0, 'z1': 20, 'options': options}
                report = build_places(geo, [p], entries)['p']
                self.assertEqual(report['built'], entries[:2])
                self.assertEqual(report['unbuilt'][0]['reason'], 'wrong anchor kind for this place')
                for a in entries[:2]:
                    if a.kind in ('door', 'gap', 'balcony', 'ledge', 'top'):
                        found = [o for o in geo.openings if o[1] == a.kind and abs(o[5] - a.z) < 1]
                        self.assertTrue(found, a.kind)
                        if a.kind in ('door', 'gap'):
                            self.assertTrue(.75 <= found[0][2] <= 2.75)
                for groups in geo.carved().values():
                    for material, boxes in groups.items():
                        if isinstance(material, tuple):
                            continue
                        for x0, x1, y0, y1, z0, z1 in boxes:
                            self.assertFalse(x0 < lane and x1 > -lane and y0 < 1.8 and y1 > .3
                                             and z0 < 20 and z1 > 0, (kind, material))
                if kind == 'open':
                    self.assertTrue(any(o[1] == 'door' and .75 <= o[2] <= 2.75 for o in geo.openings))
                if kind == 'void':
                    self.assertFalse(geo.solids)

    def test_mixed_and_rejections(self):
        """Dispatch a mixed place and explain overlaps and out-of-range anchors."""
        geo = Geo()
        entries = [anchor('balcony', 5, 5, 4), anchor('balcony', -5, 10, 4),
                   anchor('floor', 5, 25)]
        place = {'key': 'p', 'kind': 'mixed place', 'z0': 0, 'z1': 20,
                 'options': {'builder': 'piers', 'sides': (1,)}}
        report = build_places(geo, [place], entries)['p']
        self.assertEqual(report['built'], entries[:1])
        self.assertEqual([r['reason'] for r in report['unbuilt']],
                         ['outside the built sides', 'outside the place'])
        # no builder named: the one that accepts most of the anchors
        entries = [anchor('door', 5, 5), anchor('door', -5, 10)]
        place = {'key': 'p', 'kind': 'mixed', 'z0': 0, 'z1': 20}
        self.assertEqual(build_places(Geo(), [place], entries)['p']['builder'], 'tight')
        place = {'key': 'p', 'kind': 'mixed', 'z0': 0, 'z1': 20}
        self.assertEqual(build_places(Geo(), [place], [])['p']['builder'], 'open')
        entries = [anchor('gap', 5, 5), anchor('gap', 5, 5.5)]
        place = {'key': 'p', 'kind': 'street', 'z0': 0, 'z1': 20}
        report = build_places(Geo(), [place], entries)['p']
        self.assertEqual(report['unbuilt'][0]['reason'], 'two anchors closer than 1 m')
