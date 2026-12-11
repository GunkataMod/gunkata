import legacy_levels  # noqa: F401  pins the 3.x Derezzed for this module
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import json
import unittest

from gunkata.scenes import derezzed_chart, genesis_chart, song_scene

HOTEL, GRID = 235.009, 105.047


def setUpModule():          # a test of the 3.x level: since 4.0.0 derezzed is the chase
    legacy_levels.pin()


def tearDownModule():
    legacy_levels.unpin()


def materials(stage):
    return {material for material in json.dumps(stage.art['propsDictionary']).split('"') if 'LiveMat' in material}


def _components(node):
    yield from node.get('components', ())
    for child in node.get('children', ()):
        yield from _components(child)


class HotelDressingTests(unittest.TestCase):
    def test_furniture_keeps_out_of_the_lane_and_the_columns_enemies_run_in(self):
        from gunkata.hotel_dressing import HEADROOM, LANE, Dresser, Palette, dress
        from gunkata.hotel_stunts import hotel_plan
        from gunkata.scenes import GENESIS_BLAST, GENESIS_DROP

        chart = genesis_chart(HOTEL)
        plan, _ = hotel_plan(chart, GENESIS_DROP, GENESIS_BLAST, HOTEL)
        dressing = dress(chart.beat_data(), False, plan)
        self.assertGreater(len(dressing.members), 400)
        self.assertGreater(dressing.rejected, 0)       # some were in somebody's way and were left out
        with self.assertRaises(ValueError):
            Dresser(chart.beat_data(), Palette()).put('HotelPalm', LANE - .2, 50.0)
        self.assertLess(HEADROOM, 3.0)
        for key, node in dressing.nodes.items():
            self.assertLess(node.triangle_count(), 500, key)

    def test_hotel_events_come_every_half_minute_or_less_and_avoid_strikes(self):
        chart = genesis_chart(HOTEL)
        _, stage, _ = song_scene('genesis', HOTEL)
        times = sorted(at for at, name in stage.events if name.startswith(('GunkataHotel', 'Hotel')))
        self.assertGreaterEqual(len(times), 20)
        self.assertLess(max(b - a for a, b in zip(times, times[1:])), 30)
        strikes = [at for at, kind, *_ in chart.hits if kind == 's']
        for name in ('doors', 'breach', 'shelf', 'cart', 'car'):
            at = chart.stunts[name]
            self.assertTrue(all(abs(at - strike) > .2 for strike in strikes), name)

    def test_guest_room_doors_open_just_before_somebody_appears_in_front_of_them(self):
        from gunkata.hotel_stunts import DOOR_LEAD, guest_doors
        from gunkata.scenes import GENESIS_DROP

        chart = genesis_chart(HOTEL)
        _, stage, _ = song_scene('genesis', HOTEL)
        self.assertTrue(3 <= len(chart.doors) <= 5)
        sides = [side for _, side, _ in chart.doors]
        self.assertTrue(all(a != b for a, b in zip(sides, sides[1:])))          # alternate walls
        rooms = guest_doors(chart.time, GENESIS_DROP)
        strikes = [at for at, kind, *_ in chart.hits if kind == 's']
        opened = sorted(at for at, name in stage.events if name.startswith('GunkataHotelRoomDoor'))
        self.assertEqual(len(opened), len(chart.doors))
        for (appears, side, z), cue in zip(chart.doors, opened):
            self.assertAlmostEqual(appears - cue, DOOR_LEAD, places=3)
            self.assertIn(z, rooms)
            row, = [row for row in chart.beat_data() if abs(float(row['time']) - appears) < 1e-4]
            target, = row['targets']
            # A pop-in (it appears in the doorway): one that stands, or one that steps out toward the lane (`brss`).
            self.assertIn(target['enemySequence'], ('BeatSpawn_Stationary', 'BeatSpawn_Stationary_Early',
                                                    'BeatSpawn_Run_Shoot_Stop'))
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            self.assertAlmostEqual(appears * 3 + 12 + offset[2], z, places=3)   # in front of that door
            self.assertLess(abs(side * 3 + offset[0]), 4.7)                     # and not inside the wall
            self.assertTrue(all(abs(strike - appears) > 1 for strike in strikes))

    def test_trolley_is_built_round_a_rising_pillar_and_the_van_lands_within_the_fog(self):
        from gunkata.hotel_stunts import TROLLEY_LEAD, hotel_plan
        from gunkata.scenes import GENESIS_BLAST, GENESIS_DROP

        chart = genesis_chart(HOTEL)
        row, = [row for row in chart.beat_data() if abs(float(row['time']) - chart.stunts['trolley']) < 1e-4]
        self.assertEqual([o['type'] for o in row['dynamicObstacles']], ['Sidestep'])
        self.assertEqual(row['obstacles'], [])
        _, stunts = hotel_plan(chart, GENESIS_DROP, GENESIS_BLAST, HOTEL)
        self.assertGreater(TROLLEY_LEAD, 2.5)                                    # at rest well before the player arrives
        at, z, _ = stunts['van']
        self.assertLessEqual(z - at * 3, 10.5)
        for name in ('bike', 'mezzanine', 'tank'):                               # each within about twelve metres
            at, z, _ = stunts[name]
            self.assertLess(z - at * 3, 13, name)

    def test_bike_rider_is_replaced_by_an_enemy_where_the_bike_stops(self):
        from gunkata.hotel_stunts import BIKE_HIT, BIKE_STOP, BIKE_SWAP, hotel_plan
        from gunkata.scenes import GENESIS_BLAST, GENESIS_DROP

        chart = genesis_chart(HOTEL)
        stops = chart.stunts['bike']
        row, = [row for row in chart.beat_data() if abs(float(row['time']) - stops) < 1e-4]
        rider, = row['targets']
        self.assertTrue(rider['enemySequence'].startswith('BeatSpawn_Stationary'))   # appears as the bike stops
        self.assertAlmostEqual(stops, chart.time(14 - chart.pop_lead), places=4)    # and is shot on beat 14
        _, stunts = hotel_plan(chart, GENESIS_DROP, GENESIS_BLAST, HOTEL)
        _, z, side = stunts['bike']
        offset = [float(v) for v in rider['enemyOffset'].split(',')]
        column = int(rider['placement'].split(',')[0])
        self.assertAlmostEqual(column * 3 + offset[0], side * BIKE_STOP[0], places=3)
        self.assertAlmostEqual(stops * 3 + 12 + offset[2], z + BIKE_STOP[1], places=3)
        _, stage, _ = song_scene('genesis', HOTEL)
        cue, = [at for at, name in stage.events if name == 'GunkataHotelBike']
        stopped, = [at for at, name in stage.events if name == 'GunkataHotelBikeStops']
        bike, = [m for m in stage.art['propsDictionary'] if m['key'] == 'HotelBikeJump']
        scripts = {c['Name']: c['Script'].rstrip(';').split(';') for c in _components(bike['object'])
                   if c.get('type') == 'ScriptedTween'}
        # The bike is at its stop, and the prop rider gone, on the second the enemy appears: the flight ends there,
        # and the stop is an event of its own, on which the rider goes in one constant step.
        fly = scripts['GunkataHotelBikeHotelBikeJumpFly']
        self.assertAlmostEqual(cue + sum(float(v) for v in fly[3::4]), stops, places=3)
        self.assertEqual([round(float(v), 3) for v in fly[-2].split(',')], [side * BIKE_STOP[0], 0, BIKE_STOP[1]])
        self.assertAlmostEqual(stopped, stops, places=4)
        gone = scripts['GunkataHotelBikeStopsHotelBikeJumpRider']
        self.assertEqual(gone[1], gone[2])
        self.assertLessEqual(float(gone[3]), .02)
        self.assertGreater(BIKE_HIT + BIKE_SWAP, .9)                            # a second on stage with its rider

    def test_stock_builds_use_only_stock_materials_and_mod_kit_builds_have_two_sides(self):
        for track, duration in (('genesis', HOTEL), ('derezzed', GRID)):
            _, stock, _ = song_scene(track, duration)
            _, kit, _ = song_scene(track, duration, modkit=True)
            self.assertFalse([m for m in materials(stock) if 'Paint_' in m or 'Flat_' in m], track)
            self.assertTrue([m for m in materials(kit) if 'Flat_Red' in m], track)

    def test_ribbon_is_built_round_a_rising_duck(self):
        chart = derezzed_chart(GRID)
        row, = [row for row in chart.beat_data() if abs(float(row['time']) - chart.stunts['ribbon']) < 1e-4]
        self.assertEqual([o['type'] for o in row['dynamicObstacles']], ['LimboShort'])
        self.assertEqual(row['obstacles'], [])
        _, stage, _ = song_scene('derezzed', GRID)
        cue, = [at for at, name in stage.events if name == 'GunkataGridRibbonCutter']
        self.assertGreater(chart.stunts['ribbon'] - cue, 2.5)       # down well before the player reaches it


if __name__ == '__main__':
    unittest.main()
