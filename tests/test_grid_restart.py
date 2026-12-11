"""Grid Pursuit's set pieces survive a restart (docs/worlds.md, "Set pieces must survive a restart").

Every visible change is its own event at its own song time, on its own node, with no wait inside a script; a node
carries one tween and one receiver and moves only itself; a motion longer than a leg is a chain of legs; long
scripts are only the continuous rides past the player; and each set piece keeps its musical moment.
"""
import legacy_levels  # noqa: F401  pins the 3.x Derezzed for this module
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import unittest

from gunkata import grid_arrivals as arrivals
from gunkata.grid_chase import FLYOVERS
from gunkata.grid_finale import HAZARDS
from gunkata.modelkit import script_seconds
from gunkata.scenes import derezzed_chart, song_scene

DURATION = 105.047
# The only scripts allowed to run longer than about two seconds: continuous rides and crossings past the player,
# far from the start of the level (the drones, which fly over the opening, are in legs), and the carrier's
# entrance and break-up, a long way off.
RIDES = ('GridSearchlight', 'GridCrossTraffic', 'GridFlight', 'GridLightCycle', 'GridBarge', 'GridGunship',
         'GridRelayCarrier')


def setUpModule():          # a test of the 3.x level: since 4.0.0 derezzed is the chase
    legacy_levels.pin()


def tearDownModule():
    legacy_levels.unpin()


def _nodes(node, key):
    yield key, node
    for child in node.get('children', ()):
        yield from _nodes(child, key)


def _tweens(stage):
    """[(prop key, node, script, event id)] of every tween in the stage."""
    found = []
    for model in stage.art['propsDictionary']:
        for key, node in _nodes(model['object'], model['key']):
            comps = node.get('components', ())
            tweens = [c for c in comps if c.get('type') == 'ScriptedTween']
            receivers = [c for c in comps if c.get('type') == 'LevelEventReceiver']
            if tweens or receivers:
                found.append((key, node, tweens, receivers))
    return found


class GridRestart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart = derezzed_chart(DURATION)
        cls.stages = {kit: song_scene('derezzed', DURATION, modkit=kit)[1] for kit in (False, True)}

    def test_one_tween_per_node_moving_itself_with_no_wait(self):
        for stage in self.stages.values():
            fired = {name for _, name in stage.events}
            for key, node, tweens, receivers in _tweens(stage):
                self.assertEqual((len(tweens), len(receivers)), (1, 1), f'{key}/{node["name"]}')
                script = tweens[0]['Script']
                self.assertNotIn(';W', ';' + script, f'{key}/{node["name"]}: a wait inside a script')
                steps = [field for field in script.split(';') if field[:1] in 'TRS' and not field[1:2].isdigit()
                         and field[1:2] not in '-.']
                self.assertEqual({step[1:] for step in steps}, {node['name']}, f'{key}: moves another node')
                self.assertIn(receivers[0]['EventId'], fired, f'{key}/{node["name"]}: its event never fires')

    def test_scripts_are_short_but_for_the_rides(self):
        for stage in self.stages.values():
            for key, node, tweens, _ in _tweens(stage):
                seconds = script_seconds(tweens[0]['Script'])
                if key.startswith(RIDES):
                    continue
                self.assertLessEqual(seconds, 2.2, f'{key}/{node["name"]}')
            # Nothing a restart could leave running in view of the start: the first twenty seconds' scripts are
            # a second or less (the ribbon's sweep, one motion, is 1.25 s), the drones' flight over the opening
            # included; the rides then are far off in the sky (check_world's `restart` finds none in view).
            early = {name for at, name in stage.events if at < 20}
            for key, node, tweens, receivers in _tweens(stage):
                if receivers[0]['EventId'] in early and not key.startswith(RIDES):
                    limit = 1.25 if node['name'] == 'GridRibbonCutterCut' else 1.0
                    self.assertLessEqual(script_seconds(tweens[0]['Script']), limit + 1e-6, f'{key}/{node["name"]}')

    def test_each_set_piece_keeps_its_moment(self):
        at = self.chart.time
        stunts = self.chart.stunts
        for stage in self.stages.values():
            events = {}
            for seconds, name in stage.events:
                events.setdefault(name, seconds)
            # The sentinels turn for 6.2 s from 3.4 s before the player passes, in legs of a second or less.
            for index, (passing, _) in enumerate(stunts['sentinels'], 1):
                legs = sorted(t for name, t in events.items() if name == f'GunkataGridSentinel{index}'
                              or name.startswith(f'GunkataGridSentinel{index}Leg'))
                self.assertAlmostEqual(legs[0], passing - 3.4, places=3)
                self.assertGreaterEqual(len(legs), 7)
            # The ribbon sweeps 2.9 s before the duck; its pylons rise as it reaches them.
            cue = stunts['ribbon'] - 2.9
            self.assertAlmostEqual(events['GunkataGridRibbonCutter'], cue, places=3)
            self.assertAlmostEqual(events['GunkataGridRibbonCutterPylon0'], cue + .62, places=3)
            self.assertAlmostEqual(events['GunkataGridRibbonCutterPylon1'], cue + .67, places=3)
            # The derez wall goes from the middle outward and the bottom up, on the drop.
            wall = sorted(t for name, t in events.items() if name.startswith('GunkataGridDerezWall'))
            self.assertAlmostEqual(wall[0], stunts['derez'] - .55 + .025, places=3)
            self.assertAlmostEqual(wall[-1] - wall[0], .28, places=3)
            # The interdictors set down on their cue and lift off half a second after the player is under them.
            for cue, move, signal, _ in FLYOVERS:
                self.assertAlmostEqual(events[signal], cue, places=3)
                self.assertAlmostEqual(events[signal + 'Leave'], move + .5, places=3)
            # The louvers swing in on their cue, flash as they settle and swing away .14 s after.
            for start, contact, _, name in HAZARDS:
                signal = 'Gunkata' + name + 'Drops'
                self.assertAlmostEqual(events[signal], start, places=3)
                self.assertAlmostEqual(events[signal + 'Flash'], contact - .06, places=3)
                self.assertAlmostEqual(events[signal + 'Away'], contact + .14, places=3)
            # A column of light half a second before each raised pop-in, narrowing as the figure appears.
            for name, t in events.items():
                if name.startswith('GunkataGridRezBeam') and not name.endswith('Fade'):
                    self.assertAlmostEqual(events[name + 'Fade'] - t, arrivals.BEAM_LEAD - .14, places=3)
            # The carrier's bolts burst on impact; the core's shards leave one after another from the last hit.
            for index, (impact, *_) in enumerate(self.chart.arrivals['bolts'], 1):
                self.assertAlmostEqual(events[f'GunkataGridCarrierBolt{index}Burst'], impact, places=3)
            self.assertAlmostEqual(events['GunkataGridCarrierCoreShard5'] - events['GunkataGridCarrierCore'], .3,
                                   places=3)
            # The launch locks open as the slalom ends, in legs; the white drains on the final hit.
            self.assertAlmostEqual(events['GunkataGridLaunchOpen'], 11.17, places=3)
            self.assertAlmostEqual(events['GunkataGridPortalWhiteDrain'], self.chart.finale['hit'], places=3)

    def test_parts_rest_in_the_state_that_is_true_without_their_event(self):
        for stage in self.stages.values():
            props = {m['key']: m for m in stage.art['propsDictionary']}

            def rest(key, name):
                for _, node in _nodes(props[key]['object'], key):
                    if node['name'] == name:
                        return [float(v) for v in node['components'][0]['values'].split(',')]
                raise KeyError(name)

            # The ribbon waits off to the side and its pylons under the floor; the wall stands; the lift deck is down.
            self.assertEqual(rest('GridRibbonCutter', 'GridRibbonCutterCut')[:3], [-34, 0, 0])
            self.assertEqual(rest('GridRibbonCutter', 'GridRibbonCutterPylon0')[1], -1.5)
            self.assertEqual(rest('GridDerezWall', 'GridDerezWallFall0')[1], .78)
            self.assertEqual(rest('GridLiftDeck', 'GridLiftDeckRise')[:3], [0, -4.7, 0])
            # Every leg rests at no offset, so a chain whose events never come is the part at rest.
            for model in stage.art['propsDictionary']:
                for _, node in _nodes(model['object'], model['key']):
                    if 'Leg' in node['name'] and node['name'][-1].isdigit():
                        values = [float(v) for v in node['components'][0]['values'].split(',')]
                        self.assertEqual(values[:7], [0, 0, 0, 0, 0, 0, 1], node['name'])
            # Columns of light, pods' rays and the white rest collapsed to nothing.
            self.assertEqual(rest('GridRezBeam1', 'GridRezBeam1Column')[7:], [.003] * 3)
            self.assertEqual(rest('GridLightPod1', 'GridLightPod1Ray')[7:], [.003] * 3)
            self.assertEqual(rest('GridPortalWhite', 'GridPortalWhiteClose')[7:], [.003] * 3)


if __name__ == '__main__':
    unittest.main()
