import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import unittest

from gunkata.hotel_boss import AHEAD, GUN, REACH_X, SIDE_X, burst
from gunkata.hotel_dressing import NARROW, WALL, Palette
from gunkata.hotel_setpieces import on_cue
from gunkata.hotel_stunts import hotel_plan, stunt_pieces
from gunkata.scenes import GENESIS_BLAST, GENESIS_DROP, genesis_chart

DURATION = 235.0


def _tweens(node, found):
    for component in node.get('components', ()):
        if component['type'] == 'ScriptedTween':
            found[node['name']] = component['Script']
    for child in node.get('children', ()):
        _tweens(child, found)
    return found


def _listens(node, found):
    for component in node.get('components', ()):
        if component['type'] == 'LevelEventReceiver':
            found[node['name']] = component['EventId']
    for child in node.get('children', ()):
        _listens(child, found)
    return found


def _seconds(script):
    total = 0.0
    parts = script.strip(';').split(';')
    index = 0
    while index < len(parts):
        if parts[index].startswith('W'):
            total += float(parts[index][1:])
            index += 1
        else:
            total += float(parts[index + 3])
            index += 4
    return total


class HotelBossTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart = genesis_chart(DURATION)
        cls.plan, cls.stunts = hotel_plan(cls.chart, GENESIS_DROP, GENESIS_BLAST, DURATION)
        cls.models, cls.active, events = stunt_pieces(cls.stunts)
        cls.events = on_cue(cls.models, events)          # as the build does (gunkata.hotel_setpieces.setpieces)

    def test_bursts_walk_toward_the_player_and_stay_out_of_the_lane(self):
        boss = self.stunts['heli_boss']
        self.assertLess(REACH_X, -6.45)                      # short of column 2, far from the lane
        self.assertGreater(REACH_X, SIDE_X + GUN[0])
        for shots, (lo, hi) in zip(boss['bursts'], boss['glass']):
            self.assertGreaterEqual(len(shots), 6)
            lands = [z for _, _, z in shots]
            self.assertEqual(lands, sorted(lands, reverse=True))
            for at, _, z in shots:
                self.assertTrue(lo <= z <= hi)
                self.assertGreater(z, at * 3 + 3)            # always ahead of the player, where it is seen

    def test_glass_stops_short_of_the_crash_and_is_left_out_of_the_lining(self):
        boss, (_, crash_z, span) = self.stunts['heli_boss'], self.stunts['heli_crash']
        self.assertLessEqual(boss['glass'][0][1], boss['glass'][1][0] + 1e-6)
        self.assertLessEqual(boss['glass'][1][1], crash_z + span[0] + 1e-6)
        for lo, hi in boss['glass']:
            self.assertTrue(any(side == -1 and a <= lo + .2 and b >= hi - .2 for side, a, b in self.plan['open']))

    def test_first_burst_ends_before_the_pillar_and_the_flight_is_in_order(self):
        boss = self.stunts['heli_boss']
        m = GENESIS_DROP
        self.assertAlmostEqual(boss['bursts'][0][0][0], self.chart.time(m + 264), places=3)
        self.assertLess(boss['bursts'][0][-1][0], self.chart.time(m + 266))
        self.assertLess(boss['bursts'][1][-1][0], self.chart.time(m + 284))      # done before the last strikes
        times = [key[0] for key in boss['keys']]
        self.assertEqual(times, sorted(times))
        self.assertLess(times[-1], self.stunts['heli_crash'][0] - .95)           # gone before the crash prop moves
        # While it fires it is level with its station outside the wall.
        for shots in boss['bursts']:
            for at, _, _ in shots:
                before = max(key for key in boss['keys'] if key[0] <= at)
                after = min(key for key in boss['keys'] if key[0] >= at)
                self.assertEqual((before[1], after[1]), (SIDE_X, SIDE_X))
        self.assertLess(SIDE_X, -WALL)
        self.assertGreater(AHEAD, 5)

    def test_each_shot_is_its_own_event_with_its_tracer_and_flash(self):
        from gunkata.hotel_boss import shot_events

        model = next(m for m in self.models if m['key'] == 'HotelHeliStrafe')
        scripts = _tweens(model['object'], {})
        listens = _listens(model['object'], {})
        shots = shot_events('GunkataHotelHeliStrafe', self.stunts['heli_boss']['bursts'])
        self.assertEqual(len(shots), sum(len(b) for b in self.stunts['heli_boss']['bursts']))
        fired = dict((name, at) for at, name in self.events)
        for index, (event, (at, _, _)) in enumerate(shots):
            self.assertAlmostEqual(fired[event], at, places=3)                 # on the shot itself, no wait before it
            for part in ('Tracer', 'Muzzle'):
                name = f'HotelHeliStrafe{part}{index}'
                self.assertEqual(listens[name], event)
                self.assertNotIn(';W', ';' + scripts[name])
                self.assertLess(_seconds(scripts[name]), .1)
                parts = scripts[name].rstrip(';').split(';')
                self.assertEqual([float(v) for v in parts[1].split(',')], [.01] * 3)      # rests out, ends out
                self.assertEqual([float(v) for v in parts[-2].split(',')], [.01] * 3)
        # Each shot's glass bursts on the same shot.
        for glass in ('HotelStrafeGlass1', 'HotelStrafeGlass2'):
            model = next(m for m in self.models if m['key'] == glass)
            for node, event in _listens(model['object'], {}).items():
                if 'Hit' in node:
                    self.assertTrue(any(abs(fired[event] - at) < .02 for _, (at, _, _) in shots), node)

    def test_rappel_roof_light_is_over_the_two_who_drop(self):
        # The two Toughs down the helicopter's ropes come through the gallery's last roof light, on beat 4 of bar 87
        # (the beat before the second burst's pillar, m + 275).
        m = GENESIS_DROP
        lead = self.chart.pop_lead
        seconds = self.chart.time(m + 275 - lead)
        self.assertTrue(any(abs(at - (seconds - .28)) < 1e-6 for at, _ in self.chart.skylights))
        dropped = [h for h in self.chart.hits if abs(h[0] - self.chart.time(m + 275)) < .02]
        self.assertEqual(sorted((kind, round(x)) for _, kind, x, *_ in dropped), [('t', -1), ('t', 1)])
        boss = self.stunts['heli_boss']
        over = [key for key in boss['keys'] if key[2] > 10 and abs(key[1]) < 3]
        self.assertTrue(over and over[0][0] < seconds < over[-1][0])             # it is over the roof as they drop

    def test_service_doors_open_behind_the_toughs(self):
        doors = self.chart.service_doors
        self.assertEqual([side for _, side, _ in doors], [1, -1])          # bar 96 on the right, bar 100 on the left
        placed = {m[0]['name']: m[0]['point'] for m in self.active if m[0]['name'].startswith('HotelServiceDoor')}
        self.assertEqual(len(placed), 2)
        for (at, side, z), point in zip(doors, placed.values()):
            x, _, pz = (float(v) for v in point.split(',')[:3])
            self.assertAlmostEqual(x, side * NARROW)
            self.assertAlmostEqual(pz, z, places=3)
            self.assertTrue(any(abs(at - .35 - when) < 1e-6 for when, name in self.events if 'ServiceDoor' in name))
        service, service_end = self.plan['service']
        for _, _, z in doors:
            self.assertTrue(service + 2 < z < service_end - 2)

    def test_the_wrecks_crew_get_out_once_it_is_still(self):
        from gunkata.hotel_stunts import CRASH_AHEAD, CRASH_LEAD, CRASH_REST, HATCH_OPENS, wreck_crew

        crash, crash_z, _ = self.stunts['heli_crash']
        self.assertAlmostEqual(crash, self.chart.time(GENESIS_DROP + 288))
        self.assertAlmostEqual(crash_z, crash * 3 + CRASH_AHEAD)
        still = crash - CRASH_LEAD + CRASH_REST
        crew = self.chart.wreck
        self.assertEqual(len(crew), 3)
        self.assertEqual(sorted((x, z) for _, x, z in crew), sorted(wreck_crew(crash).values()))
        rows = {round(float(row['time']), 3): row for row in self.chart.beat_data()}
        beat = self.chart.unit
        for index, (appears, x, z) in enumerate(crew):
            # Each appears after the wreck has stopped, on the floor at it, on the room side of the glass.
            self.assertGreater(appears, still)
            self.assertTrue(-WALL < x < -3.5 and abs(z - crash_z) < 2.5)
            target, = rows[round(appears, 3)]['targets']
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            column = int(target['placement'].split(',')[0])
            self.assertAlmostEqual(column * 3 + offset[0], x)
            self.assertAlmostEqual(appears * 3 + 12 + offset[2], z, places=3)
            # Written a beat apart on the beats after the impact, and shot while the wreck is still well ahead.
            shot = self.chart.time(GENESIS_DROP + 290 + index)
            self.assertAlmostEqual(appears, self.chart.time(GENESIS_DROP + 290 + index - self.chart.pop_lead), places=3)
            self.assertGreater(z - shot * 3, 5.5)
        self.assertEqual([abs(x) for _, x, _ in crew], sorted((abs(x) for _, x, _ in crew), reverse=True))   # nearer the lane each time
        # The hatch is open and still before the first of them is there, and nothing else is charted until the next drum.
        wreck = next(m for m in self.models if m['key'] == 'HotelHeliCrash')['object']
        hatch = _tweens(wreck, {})['HotelHeliCrashHatch']
        flung = dict((name, at) for at, name in self.events)[_listens(wreck, {})['HotelHeliCrashHatch']]
        self.assertAlmostEqual(flung, crash - CRASH_LEAD + HATCH_OPENS, places=3)     # its own event, no wait
        self.assertNotIn(';W', ';' + hatch)
        self.assertLess(flung + _seconds(hatch), crew[0][0])
        later = [h[0] for h in self.chart.hits if crew[-1][0] + beat + .01 < h[0] < 194.0]
        self.assertEqual(later, [])

    def test_the_alarm_is_lamps_only(self):
        model = next(m for m in self.models if m['key'] == 'HotelFireAlarm')
        names = []

        def walk(node):
            names.append(node['name'])
            for child in node.get('children', ()):
                walk(child)

        walk(model['object'])
        self.assertFalse([name for name in names if 'Spray' in name])
        self.assertGreaterEqual(sum('Lamp' in name for name in names), 4)
        self.assertNotIn('sprinklers', self.stunts)

    def test_life_stands_outside_the_room(self):
        _, dance_z, _ = self.stunts['dance']
        self.assertTrue(any(side == 1 and a < dance_z < b for side, a, b in self.plan['open']))
        self.assertTrue(self.plan['drop'] < dance_z < self.plan['corridor'][0])
        self.assertGreaterEqual(len(self.stunts['traffic']), 4)
        service_end = self.plan['service'][1]
        for at, side, _ in self.stunts['traffic']:
            self.assertGreater(at * 3, service_end)                              # only once the player is in the garage
        from gunkata.hotel_life import TRAFFIC_X

        self.assertGreater(TRAFFIC_X, 10.5)                                      # beyond the parked cars

    def test_stock_build_uses_only_stock_materials(self):
        from gunkata.hotel_boss import heli_strafe, strafe_glass
        from gunkata.hotel_life import dance_room, service_door, traffic_car

        p = Palette(False)
        boss = self.stunts['heli_boss']
        models = [heli_strafe('s', boss['keys'][0][0], boss['origin'], boss['keys'], boss['bursts'], p),
                  strafe_glass('G', 's', (-8, 8), [(0, .1)], p), dance_room('s', .5, p),
                  service_door('D', 's', 1, p), traffic_car('T', 's', 1, True, 9, p.black, p)]

        def materials(node, found):
            for component in node.get('components', ()):
                found.update(component.get('materials', ()))
            for child in node.get('children', ()):
                materials(child, found)
            return found

        for model in models:
            for material in materials(model['object'], set()):
                self.assertNotIn('Paint', material)
                self.assertNotIn('Flat', material)


if __name__ == '__main__':
    unittest.main()
