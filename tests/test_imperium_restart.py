"""The Scrap Basilica's set pieces survive a restart (docs/worlds.md, "Set pieces must survive a restart").

Every visible change is its own event at its own song time, on its own node, with no wait inside a script; a node
carries one tween and one receiver and moves only itself; long scripts are only the continuous motions (flights,
walks, slow turns and drifts); and each dodge prop comes down on one event and clears on another as the player passes.
"""
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import unittest

from gunkata.fortress import CLAMP_LIFT, CLAMP_LIFT_SIGNAL, LINTEL_CLEAR, LINTEL_CLEAR_SIGNAL
from gunkata.modelkit import script_seconds
from gunkata.scenes import song_scene
from gunkata.siege_setpieces import (BOARDING_ADVANCE, BOARDING_LIGHT, BOARDING_OPEN, KICKS, SETTLED, SWEEPS,
                                     TRAVEL)

DURATION = 259.738
# Continuous motions allowed to run longer than about two seconds.
LONG = ('BasilicaSlagWalker', 'FortressYardWinch', 'FortressScrapCrusher', 'BasilicaHorizonCrawler',
        'BasilicaEmberRedoubt', 'ImperiumThunderhawk', 'ImperiumWarhoundStrider', 'ImperiumWarhoundGate',
        'ImperiumThunderhawkPass')


def _nodes(node):
    yield node
    for child in node.get('children', ()):
        yield from _nodes(child)


class ImperiumRestart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stages = {kit: song_scene('emperor', DURATION, modkit=kit)[1] for kit in (False, True)}

    def test_one_tween_per_node_moving_itself_with_no_wait(self):
        for stage in self.stages.values():
            fired = {name for _, name in stage.events}
            for model in stage.art['propsDictionary']:
                for node in _nodes(model['object']):
                    comps = node.get('components', ())
                    tweens = [c for c in comps if c.get('type') == 'ScriptedTween']
                    receivers = [c for c in comps if c.get('type') == 'LevelEventReceiver']
                    if not (tweens or receivers):
                        continue
                    where = f'{model["key"]}/{node["name"]}'
                    self.assertEqual((len(tweens), len(receivers)), (1, 1), where)
                    script = tweens[0]['Script']
                    self.assertNotIn(';W', ';' + script, where)
                    moved = {f[1:] for f in script.split(';') if f[:1] in 'TRS' and f[1:2] not in '-.0123456789'}
                    self.assertEqual(moved, {node['name']}, where)
                    self.assertIn(receivers[0]['EventId'], fired, where)
                    if not model['key'].startswith(LONG):
                        self.assertLessEqual(script_seconds(script), 2.0, where)

    def test_each_set_piece_keeps_its_moment(self):
        for stage in self.stages.values():
            events = dict((name, at) for at, name in stage.events)
            # Each dodge prop is down on its obstacle SETTLED s before contact and clears as the player passes.
            for contact, _, name in (*SWEEPS, *KICKS):
                self.assertAlmostEqual(events[name + 'Moves'], contact - SETTLED - TRAVEL, places=3)
                self.assertAlmostEqual(events[name + 'MovesAway'], contact, places=3)
            self.assertAlmostEqual(events[CLAMP_LIFT_SIGNAL], CLAMP_LIFT, places=3)
            self.assertAlmostEqual(events[LINTEL_CLEAR_SIGNAL], LINTEL_CLEAR, places=3)
            # The boarding rig: the crawl, the ramp and the lights each on their own cue.
            self.assertAlmostEqual(events['BasilicaBoardingRigMoves'], BOARDING_ADVANCE, places=3)
            self.assertAlmostEqual(events['BasilicaBoardingRampOpens'], BOARDING_OPEN, places=3)
            self.assertAlmostEqual(events['BasilicaBoardingFurnaceLights'], BOARDING_LIGHT, places=3)
            # A volley's tracers one a beat apart, each on its own event.
            first = events['ImperiumTracersFly0']
            self.assertGreater(events['ImperiumTracersFly0_1'], first)
            self.assertGreater(events['ImperiumTracersFly0_4'], events['ImperiumTracersFly0_3'])


if __name__ == '__main__':
    unittest.main()
