"""The Scrap Basilica's built works: raised enemies stand on architecture, not on pole perches."""
import unittest

from gunkata import basilica_works as works
from gunkata.scenes import emperor_chart

DURATION = 259.738


class WorksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart = emperor_chart(DURATION, True)
        cls.raised = [p for p in cls.chart.perches]
        cls.structures, cls.notes = works.build(cls.chart, True)
        cls.enemies = works.foes(cls.chart)

    def test_almost_every_raised_enemy_stands_on_built_works(self):
        chart = emperor_chart(DURATION, True)
        before = len(chart.perches)
        works.works(chart, True)
        # docs/layout.md: first-party levels stand about 1% on a pole; the target is under 10%. The rest keep a
        # perch only where a moving set piece passes, or where a deck would hide another enemy.
        self.assertLessEqual(len(chart.perches), before * .12)
        self.assertEqual(len(chart.perches) + len(chart.on_scenery) - 2, before)    # the two gunners on the ram

    def test_every_claimed_spot_has_a_deck_under_its_feet_with_room_in_front(self):
        decks = [d for s in self.structures for d in s.decks]
        chart = emperor_chart(DURATION, True)
        works.claim(chart, self.structures)
        for x, y, z in chart.on_scenery:
            if abs(y - round(y / 4) * 4) > .1:
                continue        # the gunners on the Warhound's ram bar
            under = [d for d in decks if d[0] + .25 <= x <= d[1] - .25 and abs(d[2] - y) < .05 and d[3] <= z <= d[4]]
            self.assertTrue(under, f'nothing under the enemy at x {x} y {y} z {z}')

    def test_no_structure_stands_in_a_runners_path_or_hides_a_shot(self):
        for s in self.structures:
            self.assertEqual(works.in_path(s.boxes, self.enemies), [], s.root.name)
        for s in self.structures:
            hidden = works.blocks_view(s.boxes, self.enemies)
            carried = [f for f in hidden if any(d[0] - .3 <= f.x <= d[1] + .3 and abs(f.y - d[2]) < .3
                                                and d[3] <= f.z <= d[4] for d in s.decks)]
            self.assertEqual([f for f in hidden if f not in carried], [], s.root.name)

    def test_nothing_over_the_lane_at_a_pillar_below_its_top(self):
        pillars = [z for z, x, kind in works.obstacles(self.chart) if kind == 'Sidestep']
        for s in self.structures:
            for (x0, y0, z0), (x1, y1, z1) in s.boxes:
                if x0 < .8 and x1 > -.8 and y0 < 4.3:
                    self.assertFalse(any(z0 - .5 < z < z1 + .5 for z in pillars), s.root.name)

    def test_the_route_has_its_places(self):
        names = {s.root.name[:13] for s in self.structures}
        self.assertTrue({'BasilicaWorks', 'BasilicaTrenc', 'BasilicaGate0', 'BasilicaAisle'} <= names, names)
        styles = {(s.kit.style, s.kit.variant) for s in self.structures if s.root.name.startswith('BasilicaWorks')}
        self.assertTrue({('stone', 'gate'), ('stone', 'front'), ('stone', 'ruin'), ('stone', 'drum'),
                         ('forge', 'gate')} <= styles, styles)


if __name__ == '__main__':
    unittest.main()
