"""The figure tools: tokeniser, figures, notation, signature, and the advisor's music table. Synthetic charts only."""
import contextlib
import io
import json
import unittest

from gunkata.chartkit import Chart
from tools import chart_patterns as cp
from tools import pattern_advisor as pa


def official(rows, bpm=120.0, length=120.0):
    """A chart in the decoded built-in format from (beat, targets, obstacles) rows."""
    unit = 60 / bpm
    beats = []
    for beat, targets, obstacles in rows:
        beats.append({'time': beat * unit, 'beat': beat, 'targets': targets, 'obstacles': obstacles,
                      'dynamicObstacles': []})
    return {'meta': {'tempoSections': [{'bpm': bpm}], 'songLength': length, 'trackName': 'synthetic'}, 'beats': beats}


def enemy(col, row=0, kind='Normal', seq='__DefaultEnemySequence', dist='Middle', dx=0.0, dz=0.0):
    return {'enemyType': kind, 'placement': [col, row], 'offset': [dx, 0.0, dz, 0, 1, 0, 0], 'distance': dist,
            'sequence': seq, 'isShielded': False}


def guard(dx=0.0):
    return enemy(0, kind='Shield', seq='__DefaultShieldRun', dx=dx, dz=-11.0)


def analyse_official(chart, bpm=120.0):
    events, info = cp.read_official(chart)
    grid = cp.Grid.regular(bpm, 0.0, chart['meta']['songLength'])
    return cp.analyse(events, grid, info)


class TokeniserTest(unittest.TestCase):
    def test_pillar_side_is_the_lean_away_from_it(self):
        chart = official([(4, [], [{'type': 'Sidestep', 'placement': 'Left'}]),
                          (6, [], [{'type': 'Sidestep', 'placement': 'EvenMoreRight'}]),
                          (8, [], [{'type': 'Sidestep', 'placement': 'EvenMoreLeft'},
                                   {'type': 'Sidestep', 'placement': 'EvenMoreRight'}]),
                          (10, [], [{'type': 'LimboShort', 'placement': 'Center'}])])
        acts = analyse_official(chart)['acts']
        self.assertEqual([(a['verb'], a.get('side')) for a in acts],
                         [('lean', 'R'), ('lean', 'L'), ('gate', 'G'), ('duck', None)])

    def test_a_guard_that_stops_short_is_struck_when_the_player_reaches_it(self):
        chart = official([(8, [enemy(0, kind='Shield', seq='__DefaultShieldRun', dist='Near')], [])])
        strike = analyse_official(chart)['acts'][0]
        self.assertEqual(strike['verb'], 'strike')
        self.assertAlmostEqual(strike['t'] - 4.0, 1.0)       # 4 m ahead, 1 m reach, 3 m a second

    def test_our_pop_ins_are_read_on_the_beat_they_were_written(self):
        chart = Chart(150, 0.0, 60)
        chart.phrase(16, 'n-1:bs n+1')
        events = cp._rows_to_events(chart.beat_data(), 150)
        grid = cp.Grid.regular(150, 0.0, 60)
        cp.actions(events, grid)
        self.assertEqual(sorted(round(e['beat'], 3) for e in events), [16.0, 17.0])


class FigureTest(unittest.TestCase):
    def families(self, rows):
        return {f['family'] for f in analyse_official(official(rows))['figures']}

    def test_a_sweep_and_a_wall(self):
        found = self.families([(8, [enemy(-1)], []), (9, [enemy(-2)], []), (10, [enemy(-3)], []),
                               (16, [enemy(-1), enemy(0), enemy(1)], [])])
        self.assertIn('sweep', found)
        self.assertIn('wall', found)

    def test_a_strike_chain_and_its_hand_off(self):
        found = self.families([(8, [guard()], []), (9, [guard()], []), (10, [guard()], []), (11, [enemy(1)], [])])
        self.assertIn('strike-chain', found)
        self.assertIn('strike-handoff', found)
        self.assertNotIn('lone-strike', found)

    def test_a_slalom_and_a_lean_that_carries_the_aim(self):
        rows = [(8 + 2 * i, [], [{'type': 'Sidestep', 'placement': 'Left' if i % 2 else 'Right'}]) for i in range(4)]
        rows.append((9, [enemy(-1)], []))       # a shot on the side the lean at beat 8 (pillar right) goes to
        found = self.families(rows)
        self.assertIn('slalom', found)
        self.assertIn('lean-shot', found)


class NotationTest(unittest.TestCase):
    def test_a_phrase_comes_back_as_written(self):
        text = 'n-1 t+2^ s- . |L cN0 _ nF+1^'
        chart = Chart(120, 0.0, 60)
        chart.phrase(16, text)
        events = cp._rows_to_events(chart.beat_data(), 120)
        grid = cp.Grid.regular(120, 0.0, 60)
        cp.actions(events, grid)
        step, back, mirrored = cp.notation(events, grid, 16, 24)
        self.assertEqual((step, back, mirrored), (1.0, text, False))

    def test_mirroring_to_the_left(self):
        chart = Chart(120, 0.0, 60)
        chart.phrase(16, 'n+1 n+2 |R')
        events = cp._rows_to_events(chart.beat_data(), 120)
        grid = cp.Grid.regular(120, 0.0, 60)
        cp.actions(events, grid)
        self.assertEqual(cp.notation(events, grid, 16, 19, mirror_to_left=True)[1:], ('n-1 n-2 |L', True))


class SignatureTest(unittest.TestCase):
    def test_passages_of_one_verb_against_a_mixture(self):
        blocks = []
        for bar in range(8):          # two four-bar blocks: shooting, then strikes
            for beat in range(4):
                b = 16 + bar * 4 + beat
                blocks.append((b, [enemy(-1 + beat % 3)] if bar < 4 else [guard()], []))
        pure = analyse_official(official(blocks))['signature']
        mixed = []
        for bar in range(8):
            for beat in range(4):
                b = 16 + bar * 4 + beat
                mixed.append((b, [guard()] if beat == 1 else [enemy(-1)] if beat != 3 else [],
                              [{'type': 'Sidestep', 'placement': 'Left'}] if beat == 3 else []))
        mix = analyse_official(official(mixed))['signature']
        self.assertEqual(pure['one-verb blocks %'], 100)
        self.assertEqual(mix['one-verb blocks %'], 0)
        self.assertGreater(mix['all-three blocks %'], 90)
        self.assertGreater(pure['strikes in runs of 4+ %'], 90)
        self.assertEqual(mix['lone strikes %'], 100)

    def test_compare_prints_a_matrix(self):
        rows = [(16 + i, [enemy(i % 3 - 1)], []) for i in range(40)]
        a = analyse_official(official(rows))
        b = analyse_official(official([(16 + i, [guard()] if i % 2 else [enemy(0)], []) for i in range(40)]))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cp.compare([a, b], cp.load_reference())
        self.assertIn('figure-mix similarity', out.getvalue())

    def test_the_reference_holds_aggregates_only(self):
        ref = cp.load_reference()
        self.assertIsNotNone(ref)
        self.assertEqual(set(ref), {'about', 'charts', 'signature', 'signature_melee', 'melee_charts', 'pairs',
                                    'families'})
        for value in ref['signature'].values():
            self.assertEqual(len(value), 3)
        self.assertNotIn('beats', json.dumps(ref))


class FeelTest(unittest.TestCase):
    def test_a_run_handed_to_shots_against_a_bare_run(self):
        # shot, three strikes a beat apart, shot: the first and last strikes are handed to a shot
        handed = [(16, [enemy(-1)], []), (17, [guard()], []), (18, [guard(-.5)], []), (19, [guard(.5)], []),
                  (20, [enemy(1)], [])]
        sig = analyse_official(official(handed))['signature']
        self.assertAlmostEqual(sig['strikes handed to a shot %'], 200 / 3)
        self.assertEqual(sig['one-beat steps %'], 100)
        bare = [(16 + 2 * i, [guard()], []) for i in range(6)]
        sig = analyse_official(official(bare))['signature']
        self.assertEqual(sig['strikes handed to a shot %'], 0)
        self.assertEqual(sig['two-beat steps %'], 100)
        self.assertEqual(sig['trigger pulls/min'], 0)

    def test_a_strike_beside_a_lean_and_off_the_beat(self):
        rows = [(16, [], [{'type': 'Sidestep', 'placement': 'Left'}]), (16.5, [guard(.8)], []), (24, [guard()], [])]
        sig = analyse_official(official(rows))['signature']
        self.assertEqual(sig['strikes beside a lean %'], 50)
        self.assertEqual(sig['strikes off the beat %'], 50)

    def test_aim_path_and_placement(self):
        rows = [(16, [enemy(-1)], []), (17, [enemy(-1)], []), (18, [enemy(1, dz=2.0)], []), (19, [enemy(1, kind='Tough')], [])]
        sig = analyse_official(official(rows))['signature']
        self.assertAlmostEqual(sig['aim stays %'], 200 / 3)
        self.assertAlmostEqual(sig['aim crosses centre %'], 100 / 3)
        self.assertEqual(sig['enemies off the grid %'], 25)
        self.assertEqual(sig['spots used'], 2)
        self.assertGreater(sig['trigger pulls/min'], 0)

    def test_the_feel_reference_is_merged_and_holds_aggregates_only(self):
        ref = cp.load_reference()
        for key in cp.FEEL_LEGEND:
            self.assertEqual(len(ref['signature'][key]), 3, key)
            self.assertEqual(len(ref['signature_melee'][key]), 3, key)
        raw = json.loads(cp.FEEL_REFERENCE.read_text())
        self.assertEqual(set(raw), {'about', 'charts', 'signature', 'signature_melee'})


def features(n_bars=24, bpm=120.0):
    """A synthetic features file: loud groove, a drumless break, the groove again."""
    unit = 60 / bpm
    beats = [i * unit for i in range(n_bars * 4 + 1)]
    bars = []
    for i in range(n_bars):
        quiet = 8 <= i < 12
        bars.append({'bar': i, 'time': beats[i * 4], 'end': beats[i * 4 + 4], 'beats': 4, 'firstBeat': i * 4,
                     'loud_db': {'mix': -12 if quiet else -3, 'drums': -60 if quiet else -8, 'bass': -10, 'other': -9,
                                 'vocals': -20},
                     'jump_db': {'mix': 9 if i == 12 else 0, 'drums': 0},
                     'onset_count': {'kick': 0 if quiet else 4, 'snare': 0 if quiet else 2, 'hats': 4},
                     'onset_weight': {'drums_all': 0 if quiet else 6}, 'syncopation': {}, 'offbeat_share': {},
                     'pattern': {'kick': '................' if quiet else 'X...X...X...X...',
                                 'snare': '................' if quiet else '....X.......X...'},
                     'notes': {}, 'flags': ['big_jump'] if i == 12 else [], 'feel': None, 'vocal_presence': 0.0})
    return {'duration': beats[-1], 'grid': {'beats': beats, 'barStarts': list(range(0, n_bars * 4, 4)),
                                            'sections': [{'firstBeat': 0, 'bpm': bpm}]},
            'bars': bars, 'events': [], 'notes': {}, 'structure': {'segments': [
                {'startBar': 0, 'endBar': 8, 'label': 'A'}, {'startBar': 8, 'endBar': 12, 'label': 'B'},
                {'startBar': 12, 'endBar': 24, 'label': 'A'}]}}


class AdvisorTest(unittest.TestCase):
    def test_music_table_and_sections(self):
        table = pa.music_table(features())
        self.assertEqual(len(table), 24)
        self.assertEqual(table[11]['raw']['next_big_jump'], 1.0)
        self.assertLess(table[9]['z']['drums_db'], 0)
        sections = pa.song_sections(features())
        self.assertEqual([(a, b, label) for a, b, label, _ in sections], [(0, 8, 'A'), (8, 12, 'B'), (12, 24, 'A')])
        self.assertEqual(sections[2][3], 0)          # the groove returns: section 1 again

    def test_the_model_gives_probabilities_and_a_rest_where_the_drums_stop(self):
        model = pa.load_model()
        self.assertIsNotNone(model)
        table = pa.music_table(features())
        probs = [pa.predict(model, row) for row in table]
        for p in probs:
            self.assertTrue(all(0 < v < 1 for v in p.values()))
        self.assertGreater(probs[9]['rest'], probs[3]['rest'])

    def test_advise_runs_without_the_study_folder(self):
        lines = pa.advise(features(), pa.load_model())
        self.assertTrue(any(line.startswith('Section 3 (A)') and 'Returns section 1' in line for line in lines))


class BarNumberTest(unittest.TestCase):
    """A cue on a bar line is in that bar; pop-ins keep chartkit's lead; both tools number bars alike."""

    def test_a_cue_on_a_bar_line_is_in_its_own_bar_at_any_tempo(self):
        for bpm, offset in ((174, .137), (150, 0.0), (117, .33), (128, .023)):
            chart = Chart(bpm, offset, 120)
            for beat in range(8, 200, 4):
                chart.phrase(beat, 'n-1:bs')                # every one a pop-in on a downbeat
            events = cp._rows_to_events(chart.beat_data(), bpm)
            grid = cp.Grid([chart.time(i) for i in range(400)], list(range(0, 400, 4)), bpm)
            cp.actions(events, grid)
            positions = {grid.bar_of(e['beat'])[1] for e in events}
            self.assertEqual(positions, {0.0}, bpm)
            self.assertEqual(sorted(grid.bar_of(e['beat'])[0] for e in events), list(range(2, 50)))

    def test_the_pop_in_lead_is_chartkits(self):
        for bpm in (100, 126, 127, 150, 174, 240):
            self.assertEqual(cp.pop_lead_beats(bpm), Chart(bpm, 0.0, 10).pop_lead, bpm)
        self.assertEqual((cp.pop_lead_beats(126), cp.pop_lead_beats(127)), (1, 2))

    def test_a_pop_in_on_a_drifting_grid_is_read_on_its_written_beat(self):
        chart = Chart(174, 0.1, 120, drift=((0, 0.0), (60, 0.04), (120, -0.03)))
        chart.phrase(56, 'n-1:bs n+1:bs . n0')
        chart.phrase(64, 'n0:bs')
        events = cp._rows_to_events(chart.beat_data(), 174)
        grid = cp.Grid([chart.time(i) for i in range(400)], list(range(0, 400, 4)), 174)
        cp.actions(events, grid)
        self.assertEqual(sorted(round(e['beat'], 3) for e in events), [56.0, 57.0, 59.0, 64.0])

    def test_advisor_and_chart_patterns_number_bars_alike_with_a_downbeat(self):
        downbeat, bpm = 2, 120.0
        feats = features(n_bars=24, bpm=bpm)
        unit = 60 / bpm
        # As tools/song_features.py writes a level grid whose downbeat is not 0: a two-beat pickup is bar 0.
        starts = [0] + list(range(downbeat, 24 * 4, 4))
        feats['grid']['barStarts'] = starts
        ends = starts[1:] + [24 * 4 + 1]
        feats['bars'] = [dict(feats['bars'][min(i, 23)], bar=i, time=s * unit, end=min(e, 24 * 4) * unit,
                              firstBeat=s, beats=e - s) for i, (s, e) in enumerate(zip(starts, ends))]
        chart = Chart(bpm, 0.0, 60)
        chart.phrase(downbeat + 4 * 3, 'n-1 n0 n+1')       # the fourth bar of the level
        events = cp._rows_to_events(chart.beat_data(), bpm)
        regular = cp.Grid.regular(bpm, 0.0, 60, downbeat)
        acts = cp.actions(events, regular)
        index, pos, _ = regular.bar_of(acts[0]['beat'])
        self.assertEqual((regular.number(index), pos), (4, 0.0))
        self.assertEqual(int((acts[0]['beat'] - downbeat + .01) // 4) + 1, 4)      # Chart.texture's count
        from_features = cp.Grid.from_features(feats)
        events = cp._rows_to_events(chart.beat_data(), bpm)
        cp.actions(events, from_features)
        self.assertEqual(from_features.number(from_features.bar_of(events[0]['beat'])[0]), 4)
        lines = pa.advise(feats, pa.load_model(), chart=(events, from_features), bars=True)
        table = [line for line in lines if line.startswith('  ') and line.split()[0].lstrip('-').isdigit()]
        busy = [line.split()[0] for line in table if line.rstrip().endswith(' 3')]
        self.assertEqual(busy, ['4'])
        self.assertTrue(table[0].split()[0] == '0')             # the pickup


if __name__ == '__main__':
    unittest.main()


class ChartTextureTest(unittest.TestCase):
    def test_the_build_report_names_a_mixture(self):
        mixed = Chart(120, 0.0, 120)
        for bar in range(8):
            mixed.phrase(16 + bar * 4, 'n-1 s- . |L')
        lines, flags = mixed.texture()
        self.assertIn('0% of four-bar blocks give one verb', lines[0])
        self.assertEqual(len(flags), 2)
        blocks = Chart(120, 0.0, 120)
        blocks.phrase(16, 'n-1 n+1 n-2 n+2', repeat=4)
        blocks.phrase(32, 's0 . s0 .', repeat=4)
        lines, flags = blocks.texture()
        self.assertIn('100% of four-bar blocks give one verb', lines[0])
        self.assertEqual(flags, [])
