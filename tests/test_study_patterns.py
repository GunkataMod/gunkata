"""Synthetic, offline tests for the pattern library (gunkata/study/patterns.py) and the study's Steam source."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest

from gunkata.study import charts, common, patterns, steam
from tests.pattern_fixture import BRAID, chart, write_study


def run(argv):
    lines = []
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        status = patterns.main(argv, out=lines.append)
    return status, '\n'.join(lines), err.getvalue()


class EventTests(unittest.TestCase):
    def test_verbs_sides_arrivals_and_held_dodges(self):
        c = chart('SynthA', 120, [
            (0, 'shot', {'x': 6.0, 'y': 4.0}), (1, 'punch'), (2, 'guard'), (3, 'post', {'place': 'Left'}),
            (4, 'post', {'place': 'FarRight'}), (5, 'post', {'place': 'Center'}), (6, 'duck'), (6.5, 'duck'),
            (8, 'drop'), (9, 'shot', {'type': 'ChuckNorris', 'y': -2.0, 'ahead': 20.0})])
        level, diff, ev = patterns.chart_events(c)
        self.assertEqual((level, diff), ('SynthA', 'Hard'))
        by = {e['b']: e for e in ev}
        self.assertEqual(by[0]['verb'], 'shot')
        self.assertEqual((by[0]['height'], by[0]['side'], by[0]['band']), ('above', 'R', 'mid'))
        self.assertEqual((by[1]['verb'], by[1]['arrival'], by[1]['band']), ('punch', 'run', 'close'))
        self.assertEqual((by[2]['verb'], by[2]['name'], by[2]['guard']), ('punch', 'jackal', True))
        self.assertEqual(by[3]['verb'], 'leanR')         # a post on the left sends the body right
        self.assertEqual(by[4]['verb'], 'leanL')
        self.assertEqual(by[5]['verb'], 'lean')          # a post in the middle: either side
        self.assertFalse(by[6]['held'])
        self.assertTrue(by[6.5]['held'])                 # a bar half a beat after a bar keeps the body down
        self.assertEqual(by[8]['arrival'], 'drop')
        self.assertEqual((by[9]['name'], by[9]['hits'], by[9]['height'], by[9]['band']), ('brute', 4, 'below', 'far'))
        self.assertEqual(len(patterns.onsets(ev)), 9)    # the held bar is no new move

    def test_tags_of_a_braid(self):
        _, _, ev = patterns.chart_events(chart('SynthA', 120, BRAID))
        t = patterns.tags(ev, 1)
        self.assertEqual(t['onsets'], 8)
        self.assertEqual(t['families'], ['dodge', 'punch', 'shot'])
        self.assertEqual((t['shots'], t['punches'], t['ducks'], t['leans_left'], t['leans_right']), (3, 2, 1, 1, 1))
        self.assertEqual(t['guards'], 1)
        self.assertGreater(t['braid'], 4)


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        filler = [(b, 'shot', {'x': 3.0 if b % 8 else -3.0}) for b in range(40, 120, 4)]
        figure = [(16, 'duck'), (17, 'punch'), (19.5, 'punch')]
        self.charts = {
            'SynthA': chart('SynthA', 128, figure + [(60, 'duck'), (61, 'punch')] + filler),
            'SynthB': chart('SynthB', 126, [(8, 'duck'), (9.5, 'punch')] + [(32 + b, k, *o) for b, k, *o in BRAID]
                            + filler),
            'SynthC': chart('SynthC', 90, [(24, 'post', {'place': 'Left'}), (25, 'shot'), (26, 'duck')] + filler),
        }
        self.study = write_study(self.tmp.name, self.charts)
        patterns.build_index(self.study, log=lambda *_: None)
        self.index = patterns.load_index(self.study)

    def test_index_writes_events_passages_and_index(self):
        out = self.study / 'patterns'
        self.assertEqual(sorted(p.name for p in (out / 'events').iterdir()),
                         ['SynthA_Hard.json', 'SynthB_Hard.json', 'SynthC_Hard.json'])
        meta = json.loads((out / 'INDEX.json').read_text())
        self.assertEqual((meta['levels'], meta['bars']), (['SynthA', 'SynthB', 'SynthC'], 2))
        rows = patterns.load_passages(self.study)
        self.assertEqual(meta['passages'], len(rows))
        self.assertTrue(all({'level', 'bar', 't', 'bpm', 'moves_per_bar', 'verbs', 'above'} <= set(r) for r in rows))

    def test_index_refuses_the_tracked_tree(self):
        with self.assertRaises(common.StudyError):
            patterns.build_index(common.REPO / 'docs' / 'study-here', log=lambda *_: None)
        with self.assertRaises(patterns.PatternError):
            patterns.check_private(common.REPO / 'gunkata' / 'lifts.csv')
        self.assertTrue(str(patterns.check_private(common.REPO / 'local-scenes' / 'x.csv')).endswith('x.csv'))

    def test_figure_search_counts_levels_and_ranks_by_gaps(self):
        ms = patterns.figure_matches(self.index, 'duck_punch')
        self.assertEqual(sorted({m['level'] for m in ms}), ['SynthA', 'SynthB'])
        ranked = patterns.rank_by_gaps(ms, [1.5])
        self.assertEqual((ranked[0]['level'], ranked[0]['gaps']), ('SynthB', [1.5]))
        ms = patterns.figure_matches(self.index, 'duck_punch_punch')
        self.assertEqual([(m['level'], m['gaps']) for m in ms], [('SynthA', [1.0, 2.5])])
        self.assertEqual(len(patterns.figure_matches(self.index, 'duck_punch', tempo=90)), 0)

    def test_rhythm_search_finds_the_planted_passage_first(self):
        score = patterns.parse_moves('0 duck, 1 punch, 3.5 punch')
        hits = patterns.rhythm_search(self.index, score)
        self.assertEqual((hits[0]['level'], hits[0]['b'], hits[0]['cost']), ('SynthA', 16.0, 0.0))
        taps = patterns.parse_moves('0 tap, 1 tap, 2 big')
        hits = patterns.rhythm_search(self.index, taps, max_cost=0.01)
        self.assertIn(('SynthC', 24.0), [(h['level'], h['b']) for h in hits])

    def test_braid_finds_the_densest_mixed_bar(self):
        ws = patterns.braid_windows(self.index, bars=1)
        self.assertEqual((ws[0]['level'], ws[0]['b']), ('SynthB', 32.0))
        self.assertEqual(ws[0]['tags']['onsets'], 8)
        self.assertEqual(patterns.braid_windows(self.index, bars=1, tempo=90), [])

    def test_remix_maps_verbs_and_reports_changes(self):
        ons = patterns.onsets(self.index['SynthB'])
        start = next(i for i, o in enumerate(ons) if o['b'] == 32)
        win = [o for o in ons[start:] if o['b'] < 36]
        score = patterns.parse_moves('0 shot, 0.5 punch, 1 punch, 1.5 lean-right, 3 duck, 3.75 shot')
        cost, rows, summary = patterns.remix(win, score)
        changes = {r['beat']: r['change'] for r in rows if r['beat'] is not None}
        self.assertEqual(changes[0], 'kept')
        self.assertTrue(changes[0.5].startswith('shot turned punch'))
        self.assertEqual([r for r in rows if r['beat'] == 0.5][0]['what'], 'jackal')
        self.assertEqual(changes[1.5], 'kept')                          # the source post on the left sends it right
        self.assertEqual(summary['dropped'], len([r for r in rows if r['beat'] is None]))
        self.assertGreater(summary['dropped'], 0)
        _, mirrored, _ = patterns.remix(win, patterns.parse_moves('0 shot, 1.5 lean-left'), mirror=True)
        first = [r for r in mirrored if r['beat'] == 0][0]
        self.assertEqual(first['x'], -3.0)                              # the braid's first man stands at x +3
        self.assertEqual([r['change'] for r in mirrored if r['beat'] == 1.5], ['kept'])

    def test_cli_search_remix_and_templates(self):
        status, text, _ = run(['search', '--study', str(self.study), '--figure', 'duck_punch', '--gaps', '1'])
        self.assertEqual(status, 0)
        self.assertIn('matches in 2 levels', text)
        status, text, _ = run(['search', '--study', str(self.study), '--braid', '--brief'])
        self.assertIn('SynthB', text.splitlines()[1])
        status, text, _ = run(['search', '--study', str(self.study), '--tags', '--where', 'guards', '--brief'])
        self.assertIn('SynthB', text)
        status, text, _ = run(['remix', '--study', str(self.study), '--level', 'SynthA', '--at', '7.5',
                               '--moves', '0 duck, 1 punch, 3 punch', '--bpm', '140'])
        self.assertEqual(status, 0)
        self.assertIn('kept 3', text)
        status, _, err = run(['remix', '--study', str(self.study), '--level', 'SynthA', '--at', '7.5',
                              '--moves', '0 duck', '--csv', str(common.REPO / 'lifts.csv')])
        self.assertEqual(status, 2)
        self.assertIn('local-scenes', err)
        out = Path(self.tmp.name) / 'figures.json'
        status, _, _ = run(['templates', '--study', str(self.study), '-o', str(out)])
        t = json.loads(out.read_text())
        self.assertEqual(t['schema'], 'gunkata.reference.figures/1')
        self.assertNotIn('gaps', t['figures']['duck_punch'])     # found in 2 levels: no numbers
        self.assertEqual(t['figures']['duck_punch']['levels_found'], 2)
        self.assertNotIn('Synth', json.dumps(t))

    def test_without_an_index_search_falls_back_to_the_templates(self):
        empty = Path(self.tmp.name) / 'empty'
        status, text, _ = run(['search', '--study', str(empty), '--figure', 'duck_punch'])
        self.assertEqual(status, 0)
        self.assertIn('No passage index', text)
        self.assertIn('patterns index', text)
        self.assertIn('duck_punch', text)


class TemplateTests(unittest.TestCase):
    def test_numbers_only_from_enough_levels_and_matches(self):
        index = {}
        for n in range(6):
            items = [(16 * k, 'duck') for k in range(4)] + [(16 * k + 1, 'punch') for k in range(4)]
            index['Synth%d' % n] = patterns.chart_events(chart('Synth%d' % n, 100 + 10 * n, items))[2]
        t = patterns.build_templates(index)
        rec = t['figures']['duck_punch']
        self.assertEqual((rec['levels_found'], rec['verbs']), (6, ['duck', 'punch']))
        self.assertEqual(rec['gaps'][0]['median'], 1.0)
        self.assertEqual(rec['stands'][1]['ahead_m']['median'], 1.0)
        few = {k: v for k, v in list(index.items())[:4]}
        self.assertNotIn('gaps', patterns.build_templates(few)['figures']['duck_punch'])

    def test_shipped_templates_are_pooled_and_name_no_level(self):
        shipped = json.loads((common.REPO / 'gunkata' / 'data' / 'reference' / 'figures.json').read_text())
        self.assertEqual(shipped['schema'], 'gunkata.reference.figures/1')
        self.assertEqual(set(shipped['figures']), set(patterns.FIGURES))
        for name, rec in shipped['figures'].items():
            if 'gaps' in rec:
                self.assertGreaterEqual(rec['levels_found'], shipped['min_levels'], name)
        text = json.dumps(shipped)
        for scene in common.LEVELS:
            self.assertNotIn('"%s"' % scene, text)


class ScoreTests(unittest.TestCase):
    def test_moves_and_cue_lists(self):
        self.assertEqual(patterns.parse_moves('0 shot; 1:punch\n2 lean-left, 2 rest, 3 tap'),
                         [(0.0, 'shot'), (1.0, 'punch'), (2.0, 'leanL'), (3.0, 'any')])
        with self.assertRaises(patterns.PatternError):
            patterns.parse_moves('0 cartwheel')
        with tempfile.TemporaryDirectory() as tmp:
            cues = Path(tmp) / 'score.cues.txt'
            cues.write_text('10.50  duck  bar 3\n11.00  punch-left  x\n11.25 sweep-right\nnot a cue\n')
            self.assertEqual(patterns.read_score(cues, 120, offset=0.5),
                             [(0.0, 'duck'), (1.0, 'punch'), (1.5, 'shot')])
            with self.assertRaises(patterns.PatternError):
                patterns.read_score(cues, None)


class SteamSourceTests(unittest.TestCase):
    def test_a_folder_that_is_not_the_game_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(common.StudyError):
                steam.resolve(tmp, log=lambda *_: None)
            data = Path(tmp) / steam.DATA_FOLDER
            data.mkdir()
            for name in steam.DATA_FILES + (steam.SCRIPTS_FILE,):
                (data / name).write_bytes(b'not the game')
            with self.assertRaises(common.StudyError) as caught:
                steam.resolve(tmp, log=lambda *_: None)
            self.assertIn('Nothing was written', str(caught.exception))

    def test_script_ids_are_translated_by_class_name(self):
        mbs = {('resources.assets', 1): (('globalgamemanagers.assets', 9001), 'Track', b''),
               ('resources.assets', 2): (('globalgamemanagers.assets', 9002), 'Other', b''),
               ('resources.assets', 3): (('level1', 5), 'Local', b'')}
        out = charts.translate(mbs, {9001: 'TrackData', 9002: 'SomethingElse'})
        self.assertEqual(out[('resources.assets', 1)][0], ('globalgamemanagers.assets', charts.S_TRACK))
        self.assertLess(out[('resources.assets', 2)][0][1], 0)
        self.assertEqual(out[('resources.assets', 3)][0], ('level1', 5))

    def test_the_steam_folder_gives_the_same_charts(self):
        game = os.environ.get('GUNKATA_STEAM_FOLDER', '')
        if not game:
            self.skipTest('set GUNKATA_STEAM_FOLDER to a Steam copy of the game to read its charts')
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            self.skipTest('reading the game files needs UnityPy (modkit/requirements.txt)')
        from gunkata.study import cli
        saved = {name: getattr(common, name) for name in ('OUT', 'CHARTS', 'PACK', 'OBB')}
        self.addCleanup(lambda: [setattr(common, name, value) for name, value in saved.items()])
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stdout(io.StringIO()):
                cli.run(game, tmp, {'charts'}, log=lambda *_: None)
            got = sorted(p.name for p in (Path(tmp) / 'charts').glob('*_Hard.json'))
            self.assertGreaterEqual(len(got), 43)
            quest = Path(os.environ.get('GUNKATA_STUDY_DIR', common.REPO / 'local-data' / 'study')) / 'charts'
            if not quest.is_dir():
                return
            for name in got:
                with self.subTest(chart=name):
                    a = json.loads((quest / name).read_text())
                    b = json.loads((Path(tmp) / 'charts' / name).read_text())
                    self.assertEqual(_gameplay(a), _gameplay(b))


def _gameplay(c):
    """A chart without the ids of where it was read (which differ between builds)."""
    def strip(o):
        if isinstance(o, dict):
            return {k: strip(v) for k, v in o.items() if k != 'sequenceId'}
        if isinstance(o, list):
            return [strip(v) for v in o]
        return o
    return strip([c['beats'], c['beatTimes'], c['meta']['tempoSections'], c['meta']['songLength']])


if __name__ == '__main__':
    unittest.main()
