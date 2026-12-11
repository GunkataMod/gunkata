"""Hotel After Hours' set pieces survive a restart (docs/worlds.md, "Set pieces must survive a restart").

Each visible change is its own level event at its own song time; a node carries one tween and one receiver and moves
only itself; no script waits inside; only the long rides that keep pace with the player run longer than a couple of
seconds; and each piece rests where its script starts, so nothing jumps when its event fires.
"""
import legacy_levels  # noqa: F401  pins the 3.x Derezzed for this module
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import unittest
from collections import defaultdict
from fnmatch import fnmatch

from gunkata.modelkit import euler, quaternion, script_seconds
from gunkata.scenes import GENESIS_CHANDELIER, GENESIS_DROP, genesis_chart, song_scene

HOTEL = 235.009
# The rides: traffic and helicopters that keep pace with the player, the wreck's rotor winding down, the getaway sedan
# driving off, and the limousine's slide and spin through the lobby (one continuous motion each, no wait inside).
LONG_RIDES = ('HotelTraffic*/HotelTraffic*Run', 'HotelHeliPass*/HotelHeliPass*Run', 'HotelHeliPass*/HotelHeliPass*Rotor',
              'HotelHeliPass*/HotelHeliPass*Lamp', 'HotelHeliStrafe/HotelHeliStrafeRun',
              'HotelHeliStrafe/HotelHeliStrafeRotor', 'HotelHeliStrafe/HotelHeliStrafeLamp',
              'HotelHeliCrash/HotelHeliCrashRotor', 'HotelGetawaySedan/Mechanism', 'HotelLimo/LimoSlide',
              'HotelLimo/LimoSpin')


def setUpModule():          # a test of the 3.x level: since 4.0.0 derezzed is the chase
    legacy_levels.pin()


def tearDownModule():
    legacy_levels.unpin()


def _steps(script):
    parts, steps, index = script.rstrip(';').split(';'), [], 0
    while index < len(parts):
        if parts[index][:1] == 'W' and parts[index][1:2] in '0123456789.':
            steps.append(('W', None, None, None, float(parts[index][1:])))
            index += 1
        else:
            kind, node = parts[index][0], parts[index][1:]
            start, end = ([float(v) for v in parts[index + k].split(',')] for k in (1, 2))
            steps.append((kind, node, start, end, float(parts[index + 3])))
            index += 4
    return steps


def _tweened(stage):
    """[(prop key, node JSON, [ScriptedTween], [receiver event ids])] of every node of the hotel's set pieces."""
    found = []

    def walk(key, node):
        components = node.get('components', ())
        tweens = [c for c in components if c.get('type') == 'ScriptedTween']
        receivers = [c['EventId'] for c in components if c.get('type') == 'LevelEventReceiver']
        if tweens or receivers:
            found.append((key, node, tweens, receivers))
        for child in node.get('children', ()):
            walk(key, child)

    for model in stage.art['propsDictionary']:
        walk(model['key'], model['object'])
    return found


def _rest(node):
    for component in node.get('components', ()):
        if component.get('type') == 'Transform':
            values = [float(v) for v in str(component['values']).split(',')]
            return values[:3], values[3:7], values[7:10]
    return [0, 0, 0], [0, 0, 0, 1], [1, 1, 1]


class HotelRestartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.stage, _ = song_scene('genesis', HOTEL, modkit=True)
        cls.chart = genesis_chart(HOTEL)
        cls.nodes = _tweened(cls.stage)
        cls.fired = defaultdict(list)
        for at, name in cls.stage.events:
            cls.fired[name].append(at)

    def test_one_tween_per_node_moving_only_itself_with_no_wait(self):
        self.assertGreater(len(self.nodes), 150)
        for key, node, tweens, receivers in self.nodes:
            self.assertEqual((len(tweens), len(receivers)), (1, 1), f'{key}/{node["name"]}')
            for kind, name, _, _, _ in _steps(tweens[0]['Script']):
                self.assertNotEqual(kind, 'W', f'{key}/{node["name"]} waits inside its script')
                self.assertEqual(name, node['name'], f'{key}/{node["name"]} moves another node')

    def test_every_event_fires_once_after_the_first_second_and_is_heard(self):
        heard = {receivers[0] for _, _, _, receivers in self.nodes}
        for name in heard:
            self.assertEqual(len(self.fired.get(name, ())), 1, name)
            self.assertGreater(self.fired[name][0], 1.3, name)
        hotel = {name for name in self.fired if 'Hotel' in name}
        self.assertEqual(hotel - heard, set())                       # no event left that nothing listens to

    def test_only_the_rides_run_long(self):
        long = []
        for key, node, tweens, _ in self.nodes:
            seconds = script_seconds(tweens[0]['Script'])
            subject = f'{key}/{node["name"]}'
            if seconds > 2.5:                                        # tools/check_world.py SCRIPT_LIMIT
                long.append(subject)
                self.assertTrue(any(fnmatch(subject, ride) for ride in LONG_RIDES), f'{subject} runs {seconds:.1f} s')
            # A switch, a door, a flash, a shot: one short script (the service lift's heavy doors take 1.45 s).
            if any(word in node['name'] for word in ('Flash', 'Door', 'Leaf', 'Rider', 'Tracer', 'Muzzle', 'Hit')):
                self.assertLessEqual(seconds, 1.5, subject)
        self.assertLessEqual(len(long), 20)

    def test_every_piece_rests_where_its_script_starts(self):
        for key, node, tweens, _ in self.nodes:
            at, turn, size = _rest(node)
            firsts, steps = {}, _steps(tweens[0]['Script'])
            if all(start == end for _, _, start, end, _ in steps):
                continue                                             # a switch: a constant value, whatever went before
            for kind, _, start, _, _ in steps:
                firsts.setdefault(kind, start)
            subject = f'{key}/{node["name"]}'
            if 'T' in firsts:
                self.assertTrue(all(abs(a - b) < 1e-3 for a, b in zip(firsts['T'], at)), subject)
            if 'S' in firsts:
                self.assertTrue(all(abs(a - b) < 1e-3 for a, b in zip(firsts['S'], size)), subject)
            if 'R' in firsts:
                q = quaternion(euler(*firsts['R']))
                self.assertGreater(abs(sum(a * b for a, b in zip(q, turn))), 1 - 1e-4, subject)

    def test_each_piece_moves_on_its_moment(self):
        chart = self.chart
        # The bike: through the glass on its cue, stopped (and the rider off it) on the second its enemy appears.
        self.assertAlmostEqual(self.fired['GunkataHotelBikeStops'][0], chart.stunts['bike'], places=4)
        # The alarm: a lamp flashes on every other beat from the cue, alternate lamps on alternate beats.
        alarm, alarm_end = chart.stunts['alarm']
        unit = (alarm_end - alarm) / 46
        flashes = sorted((at, name) for name, (at,) in self.fired.items() if name.startswith('GunkataHotelAlarmBeat'))
        self.assertGreaterEqual(len(flashes), 20)
        for at, name in flashes:
            beat = int(name[len('GunkataHotelAlarmBeat'):])
            self.assertAlmostEqual(at, alarm + beat * unit, places=3)
        # The club room: a rock of the dancers on every beat, a swing of the beams on every other, each its own event.
        dance = self.fired['GunkataHotelDance'][0]
        for name, (at,) in self.fired.items():
            if name.startswith('GunkataHotelDanceBeat'):
                self.assertAlmostEqual(at - dance, int(name[len('GunkataHotelDanceBeat'):]) * chart.unit, places=3)
        # The heavy set pieces: on the cues the chart gives them.
        self.assertAlmostEqual(self.fired['HotelChandelierFalls'][0], chart.time(GENESIS_DROP + GENESIS_CHANDELIER) - 2.1, places=4)
        self.assertAlmostEqual(self.fired['GunkataHotelHeliCrash'][0], chart.stunts['heli_crash'] - .95, places=4)
        self.assertAlmostEqual(self.fired['GunkataHotelTank'][0], chart.stunts['tank'] - .1, places=4)


if __name__ == '__main__':
    unittest.main()
