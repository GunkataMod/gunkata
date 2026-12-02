"""Footholds and carving (gunkata/footholds.py) on small synthetic levels: every rule the builder keeps."""
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import json
import unittest

import numpy as np

from gunkata import footholds as fh
from gunkata.chartkit import Chart
from gunkata.levels import Level, _problem
from gunkata.modelkit import BODY, Node, prop

DURATION = 60.0


def chart_of(*phrases, side_entry=True):
    c = Chart(120, 0, DURATION, side_entry=side_entry)
    for beat, tokens in phrases:
        c.phrase(beat, tokens)
    return c


def box_model(key, size, at=(0, 0, 0)):
    root = Node(key)
    root.shape(BODY).box((at[0], at[1] + size[1] / 2, at[2]), size)
    return prop(key, root)


def art_of(models=(), placements=()):
    return {'propsDictionary': list(models), 'staticProps': [], 'dynamicProps': [],
            'staticCullingRanges': [{'range': '-1,40', 'members': list(placements)}] if placements else [],
            'dynamicCullingRanges': []}


def put(key, x, y, z):
    return {'name': key, 'point': f'{x:g},{y:g},{z:g},0,0,0,1', 'scale': '1,1,1'}


def run(chart, art=None, settings='masonry', **kw):
    return fh.build(chart, art or art_of(), None, settings, **kw)


class FootholdTests(unittest.TestCase):
    def assertClean(self, plan, pads_too=False):
        """No generated part hides any enemy or stands in any enemy's path."""
        for s in plan.built:
            if s.kind == 'pad' and not pads_too:
                continue
            self.assertEqual(plan.bodies.hidden_by(s.world()), set(), s.name)
            lo, hi = s.arrays()
            self.assertEqual(plan.bodies.touched(lo, hi), set(), s.name)
            self.assertEqual(plan._touched_by(s.world()), set(), s.name)

    def test_every_raised_spot_leaves_the_perch_list_for_architecture(self):
        chart = chart_of((8, 'n-1^ . . . n+1^ . . . n-2^ . . . n+2^ . . . n0^ . . . n-1^^ . . . n+1^^ . . .'))
        raised = len(chart.perches)
        art, report, plan = run(chart)
        self.assertEqual(chart.perches, [])
        self.assertEqual(len(chart.on_scenery), raised)
        self.assertEqual(sum(plan.counts.values()), raised)
        self.assertLessEqual(plan.counts['pad'], raised * .1)
        self.assertIn('footholds (masonry):', report)
        self.assertClean(plan)
        # Every claimed spot has a deck under its feet.
        decks = [d for s in plan.built for d in s.decks]
        for x, y, z in chart.on_scenery:
            self.assertTrue(any(x0 - .01 <= x <= x1 + .01 and abs(top - y) < .01 and z0 <= z <= z1
                                for x0, x1, top, z0, z1 in decks) or
                            any(s.kind == 'pad' and (x, y, z) in s.carries for s in plan.built), (x, y, z))

    def test_the_chart_still_reports_nobody_floating(self):
        chart = chart_of((8, 'n-1^ . n+1^ . n0^ . . .'))
        run(chart)
        self.assertEqual(chart.floating([]), [])

    def test_nothing_is_built_in_the_lane_below_head_height_or_beside_an_obstacle(self):
        chart = chart_of((8, '|L . n-1^ . _ . n+1^ . |R . n0^ . _ . n-1^'))
        art, report, plan = run(chart)
        obstacles = [z for z, _ in ((s * 3 + .5, r) for s, r in chart.rows.items() if r['obstacles'])]
        for s in plan.built:
            for (x0, y0, z0), (x1, y1, z1) in s.boxes:
                if y0 < fh.CLEAR_Y:
                    self.assertFalse(x0 < fh.LANE and x1 > -fh.LANE, s.name)
                    for z in obstacles:
                        self.assertFalse(x0 < 3.0 and x1 > -3.0 and z0 < z + 1.5 and z1 > z - 1.5, s.name)

    def test_neighbouring_spots_on_one_side_become_one_structure(self):
        chart = chart_of((8, 'n-2^ . n-2^ . n-2^ . . . . . . .'))
        art, report, plan = run(chart)
        carriers = [s for s in plan.built if s.carries]
        self.assertEqual(len(carriers), 1)
        self.assertEqual(len(carriers[0].carries), 3)

    def test_spots_facing_each_other_across_the_lane_share_a_bridge(self):
        chart = chart_of((8, 'n-1^&n+1^ . . . . . . .'))
        art, report, plan = run(chart)
        self.assertEqual(plan.counts['bridge'], 2)
        bridge = next(s for s in plan.built if s.kind == 'bridge')
        self.assertEqual(len(bridge.carries), 2)
        self.assertClean(plan)

    def test_a_structure_of_the_level_that_carries_a_spot_is_claimed(self):
        chart = chart_of((8, 'n-2^ . . .'))
        z = chart.perches[0][2]
        art = art_of([box_model('Roof', (3.0, 4.0, 3.0))], [put('Roof', -6, 0, z), put('Roof', 6, 0, z + 40)])
        _, report, plan = run(chart, art)
        self.assertEqual(plan.counts['existing'], 1)
        self.assertFalse([s for s in plan.built if s.carries])

    def test_a_wall_of_the_level_beside_a_spot_gets_a_ledge(self):
        chart = chart_of((8, 'n-2^ . . .'))
        z = chart.perches[0][2]
        art = art_of([box_model('Facade', (1.0, 9.0, 6.0))], [put('Facade', -8.5, 0, z), put('Facade', 8.5, 0, z + 60)])
        _, report, plan = run(chart, art)
        self.assertEqual(plan.counts['ledge'], 1)
        ledge = next(s for s in plan.built if s.kind == 'ledge')
        self.assertLessEqual(max(abs(lo[0]) for lo, hi in ledge.boxes) , 8.1)
        self.assertClean(plan)

    def test_where_nothing_fits_a_pad_is_the_last_resort_and_is_reported(self):
        chart = chart_of((8, 'n-1^ . . .'))
        settings = fh.Footholds('masonry', keep_clear=((0, DURATION),), entrances=False)
        _, report, plan = run(chart, settings=settings)
        self.assertEqual(plan.counts['pad'], 1)
        pad = next(s for s in plan.built if s.kind == 'pad')
        self.assertTrue(pad.name.startswith('Perch'))      # tools/check_staging.py counts it as a pad
        self.assertIn('bare pad:', report)
        self.assertEqual(chart.perches, [])

    def test_a_runner_through_a_ground_floor_gets_a_passage(self):
        # A side runner crosses where a terrace would stand: the terrace keeps a doorway for it, or stands elsewhere.
        chart = chart_of((8, 'n-2^ . n-1 . n-2^ . . .'))
        _, _, plan = run(chart)
        self.assertClean(plan)

    def test_carving_opens_a_repeated_wall_in_a_runners_way(self):
        chart = chart_of((8, '. . . . n+1 . . .'))
        runner = next(e for e in fh.enemies(chart) if e.target['enemyType'] == 'Normal')
        z = float(runner.foot[2])
        walls = [put('Wall', 4.0, 0, z + dz) for dz in (-8, -4, 0, 4, 8)]
        art = art_of([box_model('Wall', (.4, 3.0, 3.9))], walls)
        out, report, plan = run(chart, art, fh.Footholds('masonry', entrances=False))
        self.assertEqual(plan.opened, 1)
        self.assertEqual(plan.left, [])
        members = [m for g in out['staticCullingRanges'] for m in g['members'] if m['name'] == 'Wall']
        self.assertNotIn(put('Wall', 4.0, 0, z), members)
        # The wall that is left is clear of the runner's body.
        again = fh.Scenery(out)
        hits = [i for i in range(len(plan.bodies.centres)) if plan.bodies.foes[plan.bodies.owner[i]] is runner
                and len(again.near(plan.bodies.centres[i], plan.bodies.radii[i] - fh.GRAZE))]
        self.assertEqual([i for i in hits if plan.bodies.part[i] > 0], [])

    def test_no_carve_and_set_pieces_are_reported_not_carved(self):
        chart = chart_of((8, '. . . . n+1 . . .'))
        runner = next(e for e in fh.enemies(chart) if e.target['enemyType'] == 'Normal')
        z = float(runner.foot[2])
        walls = [put('Wall', 4.0, 0, z + dz) for dz in (-4, 0, 4)]
        art = art_of([box_model('Wall', (.4, 3.0, 3.9))], walls)
        out, report, plan = run(chart, art, fh.Footholds('masonry', no_carve=('Wall',), entrances=False))
        self.assertEqual(out['staticCullingRanges'], art['staticCullingRanges'])
        self.assertIn('marked no_carve', report)
        self.assertIn('runs through', report)
        art = art_of([box_model('Monument', (.4, 3.0, 3.9))], [put('Monument', 4.0, 0, z)])
        out, report, plan = run(chart, art, fh.Footholds('masonry', entrances=False))
        self.assertIn('placed once: a set piece', report)
        self.assertEqual(out['staticCullingRanges'], art['staticCullingRanges'])

    def test_an_opening_variant_replaces_the_instance_in_the_way(self):
        chart = chart_of((8, '. . . . n+1 . . .'))
        runner = next(e for e in fh.enemies(chart) if e.target['enemyType'] == 'Normal')
        z = float(runner.foot[2])
        door = Node('WallDoor')
        for dz in (-1.5, 1.5):
            door.shape(BODY).box((0, 1.5, dz), (.4, 3.0, .9))
        art = art_of([box_model('Wall', (.4, 3.0, 3.9)), prop('WallDoor', door)],
                     [put('Wall', 4.0, 0, z + dz) for dz in (-4, 0, 4)])
        out, report, plan = run(chart, art, fh.Footholds('masonry', openings=(('Wall', 'WallDoor'),), entrances=False))
        self.assertEqual(plan.carved['swapped'], 1)
        names = [m['name'] for g in out['staticCullingRanges'] for m in g['members']]
        self.assertEqual(names.count('WallDoor'), 1)

    def test_an_enemy_out_of_nothing_gets_an_entrance(self):
        chart = chart_of((8, 'n-1:bs . . . n+1 . . .'))
        _, report, plan = run(chart)
        self.assertGreaterEqual(plan.entrances, 1)
        self.assertClean(plan)

    def test_the_same_chart_builds_the_same_world(self):
        def once():
            chart = chart_of((8, 'n-1^ . n+1^ . n-2 . n+2^ . n0^ . . . n-1^^ . n+1 .'))
            art, report, _ = run(chart)
            return json.dumps(art, sort_keys=True), report
        self.assertEqual(once(), once())

    def test_every_style_builds_and_keeps_its_parts_clear(self):
        for style in fh.STYLES:
            with self.subTest(style=style):
                chart = chart_of((8, 'n-1^ . n+1^ . n-2 . n+2^ . n0^ . . . n-1 . n+1^^ .'))
                art, report, plan = run(chart, settings=style, modkit=style == 'neon')
                self.assertEqual(chart.perches, [])
                self.assertClean(plan)
                self.assertLessEqual(plan.triangles, fh.Footholds().budget)
                self.assertTrue(all(m['key'] for m in art['propsDictionary']))

    def test_a_style_of_your_own(self):
        class Plain(fh.Style):
            name = 'plainblock'

        chart = chart_of((8, 'n-1^ . n+1^ . . . . .'))
        _, report, plan = run(chart, settings=fh.Footholds(Plain()))
        self.assertIn('footholds (plainblock)', report)
        self.assertClean(plan)

    def test_the_level_option_is_checked(self):
        def level(value):
            return Level(key='x', title='X', artist='Y', builder=lambda d, modkit=False: None, footholds=value)
        self.assertIsNone(_problem(level('rock'), 'x'))
        self.assertIsNone(_problem(level(fh.Footholds('crates', no_carve=('Ship*',))), 'x'))
        self.assertIn('footholds', _problem(level('marble'), 'x'))


if __name__ == '__main__':
    unittest.main()
