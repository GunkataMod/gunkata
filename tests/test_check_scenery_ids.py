"""tools/check_scenery_ids.py on synthetic scenery: the two faults the Derezzed load freeze was cured by fixing."""
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools import check_scenery_ids as check


def _prop(key, name=None, events=()):
    receivers = [{'name': f'{key}Part{i}', 'components': [{'type': 'LevelEventReceiver', 'EventId': e}], 'children': []}
                 for i, e in enumerate(events)]
    return {'key': key, 'object': {'name': name or key, 'components': [], 'children': receivers}}


def _art(props, placed):
    return {'propsDictionary': props, 'staticProps': [], 'dynamicProps': [], 'staticCullingRanges': [],
            'dynamicCullingRanges': [{'range': '-1,4', 'members': [{'name': key}]} for key in placed]}


def _events(*payloads):
    return {'eventsData': [{'track': 'Event', 'events': [{'startSample': str(i), 'endSample': str(i), 'payload': p}
                                                          for i, p in enumerate(payloads)]}]}


class SceneryIds(unittest.TestCase):
    def codes(self, art, events, **kw):
        return sorted((level, code) for level, code, _ in check.check(art, events, **kw))

    def test_clean_scenery_passes(self):
        art = _art([_prop('Road_a'), _prop('Beam1', events=['Beam1'])], ['Road_a', 'Beam1'])
        self.assertEqual(self.codes(art, _events('Beam1')), [])

    def test_key_differing_from_name_and_repeated_names_fail(self):
        art = _art([_prop('Road_a', 'Road'), _prop('Road_b', 'Road')], ['Road_a', 'Road_b'])
        self.assertEqual(self.codes(art, _events()),
                         [('MUST FIX', 'name'), ('MUST FIX', 'name'), ('MUST FIX', 'repeat')])

    def test_overfired_event_fails_and_mild_surplus_warns(self):
        # one model placed six times listens six times; 36 firings is six per listener (the frozen build's RimRez)
        art = _art([_prop('Rim', events=['Rim'])], ['Rim'] * 6)
        self.assertEqual(self.codes(art, _events(*['Rim'] * 36)), [('MUST FIX', 'fired')])
        self.assertEqual(self.codes(art, _events(*['Rim'] * 6)), [])
        self.assertEqual(self.codes(art, _events(*['Rim'] * 12)), [('WARN', 'surplus')])

    def test_events_without_listeners_are_not_counted(self):
        art = _art([_prop('Road_a')], ['Road_a'])
        self.assertEqual(self.codes(art, _events(*['Nobody'] * 50)), [])

    def test_reads_a_zip_and_sets_the_exit_status(self):
        art = _art([_prop('Rim', events=['Rim'])], ['Rim'])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'level.zip'
            with zipfile.ZipFile(path, 'w') as z:
                z.writestr('level.pw', json.dumps({'sharedLevelArt': 'x.pw_art', 'maps': ['m']}))
                z.writestr('x.pw_art', json.dumps(art))
                z.writestr('m.pw_event', json.dumps(_events('Rim')))
            self.assertEqual(check.main([str(path)]), 0)
            with zipfile.ZipFile(path, 'a') as z:
                z.writestr('m.pw_event', json.dumps(_events(*['Rim'] * 4)))
            # the archive now holds two members of that name; zipfile reads the last one written
            self.assertEqual(check.main([str(path)]), 1)


if __name__ == '__main__':
    unittest.main()
