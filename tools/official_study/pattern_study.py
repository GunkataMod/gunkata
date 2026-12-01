"""The figure study behind docs/patterns.md: every built-in chart, its music, and this project's levels.

    ~/.gunkata/study-venv/bin/python tools/official_study/pattern_study.py STUDY [--write-reference]

STUDY is the study folder made from the player's own game (charts/, features/, features/ours/;
see its tools/README.md). Nothing from it is in the repository. The script writes its full results
to STUDY/patterns/ (game-derived: they stay there) and, with --write-reference, the aggregate figures
the tools need: tools/official_study/pattern_reference.json (spreads of the signature numbers and
of each figure's rate) and tools/official_study/pattern_model.json (logistic-regression
coefficients from music features to what the charts do in a bar). Neither holds chart content.
Needs numpy and scikit-learn (the study venv).
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import chart_patterns as cp            # noqa: E402
import pattern_advisor as pa           # noqa: E402

OURS = ['derezzed', 'genesis', 'emperor', 'halo', 'fates', 'saga', 'matrix', 'pirates', 'rapture']


def pct(values, qs=(10, 50, 90)):
    if not values:
        return [0, 0, 0]
    return [round(float(np.percentile(values, q)), 3) for q in qs]


def load_all(study):
    index = json.loads((study / 'charts' / 'INDEX.json').read_text())
    scenes = [s for s in index['scenes'] if s.get('playable')]
    data = {}
    for s in scenes:
        name = s['scene']
        feat = json.loads((study / 'features' / f'{name}.json').read_text())
        grid = cp.Grid.from_features(feat)
        entry = {'features': feat, 'grid': grid, 'bpm': s['bpm'], 'title': s.get('title'), 'charts': {}}
        for diff in ('Easy', 'Normal', 'Hard'):
            path = study / 'charts' / f'{name}_{diff}.json'
            if not path.exists():
                continue
            events, info = cp.read_official(path)
            info['name'] = name
            entry['charts'][diff] = cp.analyse(events, grid, info)
        data[name] = entry
    ours = {}
    for key in OURS:
        feat = json.loads((study / 'features' / 'ours' / f'{key}.json').read_text())
        events, info, _ = cp.read_track(key, feat['duration'])
        grid = cp.Grid.from_features(feat)
        res = cp.analyse(events, grid, info)
        ours[key] = {'features': feat, 'grid': grid, 'bpm': info['bpm'], 'charts': {'Hard': res},
                     'sections': info.get('sections', ())}
    return data, ours


# --------------------------------------------------------------------------
# B. vocabulary
# --------------------------------------------------------------------------
def vocabulary(data, ours):
    fam = {f: {'n': 0, 'scenes': set(), 'bpms': [], 'lengths_beats': [], 'examples': [], 'forms': Counter(),
               'form_scenes': defaultdict(set), 'rhythms': Counter(), 'params': Counter(),
               'per_diff': Counter(), 'ours': Counter()} for f in cp.FAMILIES}
    for name, entry in data.items():
        for diff, res in entry['charts'].items():
            for f in res['figures']:
                fam[f['family']]['per_diff'][diff] += 1
            if diff != 'Hard':
                continue
            grid = entry['grid']
            events = res['events']
            for f in res['figures']:
                d = fam[f['family']]
                d['n'] += 1
                d['scenes'].add(name)
                d['bpms'].append(entry['bpm'])
                d['lengths_beats'].append(f['end'] - f['start'])
                bar, pos, _ = grid.bar_of(f['start'])
                if len(d['examples']) < 400:
                    d['examples'].append((name, bar + 1, round(pos + 1, 2), round(grid.beats[int(f['start'])] if
                                          0 <= int(f['start']) < len(grid.beats) else 0, 1)))
                pad = 1.0 if f['end'] - f['start'] < .5 else 0.0
                start = np.floor((f['start'] - pad) * 2) / 2
                end = min(f['end'] + 1 + pad, start + 16)
                step, text, _ = cp.notation(events, grid, start, end, mirror_to_left=True)
                d['forms'][(step, text)] += 1
                d['form_scenes'][(step, text)].add(name)
                for k, v in f.items():
                    if k not in ('family', 'start', 'end') and not isinstance(v, list):
                        d['params'][f'{k}={v}'] += 1
                    if k == 'gaps':
                        d['rhythms'][' '.join(f'{g:g}' for g in v)] += 1
    for key, entry in ours.items():
        for f in entry['charts']['Hard']['figures']:
            fam[f['family']]['ours'][key] += 1
    out = {}
    for f, d in fam.items():
        forms = sorted(d['forms'].items(), key=lambda kv: (-len(d['form_scenes'][kv[0]]), -kv[1]))
        out[f] = {
            'n': d['n'], 'scenes': len(d['scenes']), 'bpm_range': pct(d['bpms'], (10, 50, 90)),
            'length_beats': pct(d['lengths_beats'], (25, 50, 75)),
            'per_diff': dict(d['per_diff']), 'ours': dict(d['ours']),
            'top_forms': [{'step': s, 'text': t, 'count': c, 'scenes': len(d['form_scenes'][(s, t)])}
                          for (s, t), c in forms[:8]],
            'rhythms': d['rhythms'].most_common(10), 'params': d['params'].most_common(16),
            'examples': d['examples'][::max(1, len(d['examples']) // 12)][:12],
        }
    return out


def sequences(data, ours):
    use = defaultdict(lambda: {'n': 0, 'scenes': set(), 'kinds': Counter(), 'ranges': Counter(), 'raised': 0,
                               'contexts': Counter()})
    for name, entry in data.items():
        res = entry['charts']['Hard']
        bars = {r['bar']: r for r in res['bars']}
        grid = entry['grid']
        for e in res['events']:
            if e['what'] != 'enemy':
                continue
            u = use[e['seq']]
            u['n'] += 1
            u['scenes'].add(name)
            u['kinds'][e['kind']] += 1
            u['ranges'][e['range']] += 1
            u['raised'] += e['h'] >= .5
            row = bars.get(grid.bar_of(e['beat'])[0])
            if row:
                u['contexts'][cp.idea_of(row)] += 1
    ours_use = defaultdict(Counter)
    for key, entry in ours.items():
        for e in entry['charts']['Hard']['events']:
            if e['what'] == 'enemy':
                ours_use[e['seq']][key] += 1
    out = {}
    for seq, u in sorted(use.items(), key=lambda kv: -kv[1]['n']):
        out[seq] = {'n': u['n'], 'scenes': len(u['scenes']), 'family': cp.sequence_family(seq),
                    'kinds': dict(u['kinds']), 'ranges': dict(u['ranges']), 'raised_%': round(100 * u['raised'] / u['n']),
                    'contexts': u['contexts'].most_common(4), 'ours': dict(ours_use.get(seq, {}))}
    out['_ours_only'] = {seq: dict(c) for seq, c in ours_use.items() if seq not in use}
    return out


# --------------------------------------------------------------------------
# C. music triggers
# --------------------------------------------------------------------------
def bar_tables(data, ours):
    """Rows: (scene, bar, z features, raw features, labels, families) for every bar inside the chart."""
    rows = []
    for group, source in (('official', data), ('ours', ours)):
        for name, entry in source.items():
            res = entry['charts']['Hard']
            feat = entry['features']
            table = pa.music_table(feat)
            labels = pa.chart_labels(res['events'], entry['grid'], len(table))
            fams = {r['bar']: r['families'] for r in res['bars']}
            first = min(r['bar'] for r in res['bars'])
            last = max(r['bar'] for r in res['bars'])
            for row, lab in zip(table, labels):
                if not first <= row['bar'] <= last:
                    continue
                rows.append({'group': group, 'scene': name, 'bar': row['bar'], 'time': row['time'], 'z': row['z'],
                             'raw': row['raw'], 'lab': lab, 'fam': dict(fams.get(row['bar'], {})),
                             'bpm': entry['bpm']})
    return rows


def effects(rows, inputs):
    """For each family and target: within-song effect size of each input, and songs that agree."""
    off = [r for r in rows if r['group'] == 'official']
    by_song = defaultdict(list)
    for r in off:
        by_song[r['scene']].append(r)
    targets = {**{f'fam:{f}': (lambda r, f=f: r['fam'].get(f, 0) > 0) for f in cp.FAMILIES},
               **{f'lab:{t}': (lambda r, t=t: r['lab'][t] > 0) for t in pa.TARGETS}}
    out = {}
    for tname, fn in targets.items():
        pos_total = sum(fn(r) for r in off)
        if pos_total < 15:
            continue
        res = {}
        for name in inputs:
            diffs, agree, songs = [], 0, 0
            pooled_pos, pooled_neg = [], []
            for song, rs in by_song.items():
                pos = [r['z'][name] for r in rs if fn(r)]
                neg = [r['z'][name] for r in rs if not fn(r)]
                pooled_pos += pos
                pooled_neg += neg
                if len(pos) >= 3 and len(neg) >= 3:
                    dlt = np.mean(pos) - np.mean(neg)
                    diffs.append(dlt)
                    songs += 1
            if not pooled_pos or not pooled_neg:
                continue
            d = float(np.mean(pooled_pos) - np.mean(pooled_neg))
            agree = sum(1 for x in diffs if np.sign(x) == np.sign(d) and abs(x) > .05)
            res[name] = {'d': round(d, 3), 'songs_agree': agree, 'songs': songs}
        out[tname] = {'n_bars': pos_total, 'n_songs': sum(1 for rs in by_song.values() if any(fn(r) for r in rs)),
                      'base_rate': round(pos_total / len(off), 4),
                      'top': sorted(res.items(), key=lambda kv: -abs(kv[1]['d']))[:12]}
    return out


def binary_rates(rows):
    """P(target | music flag) against the base rate, pooled and per song, for the flags that matter."""
    off = [r for r in rows if r['group'] == 'official']
    flags = ['flag_fill', 'roll_into_next', 'riser_into_next', 'next_big_jump', 'flag_kick_back', 'flag_kick_out',
             'flag_drums_stop', 'flag_drop_out', 'flag_quiet', 'half_time', 'double_time', 'bar1of4', 'bar4of4',
             'bar1of8', 'bar8of8', 'segment_start', 'segment_last', 'repeats_earlier', 'impact', 'cut']
    out = {}
    for t in pa.TARGETS:
        base = np.mean([r['lab'][t] > 0 for r in off])
        row = {'base': round(float(base), 3)}
        for f in flags:
            sel = [r for r in off if r['raw'].get(f, 0) > .5]
            if len(sel) < 20:
                continue
            rate = np.mean([r['lab'][t] > 0 for r in sel])
            songs = defaultdict(list)
            for r in off:
                songs[r['scene']].append(r)
            agree = total = 0
            for song, rs in songs.items():
                a = [r['lab'][t] > 0 for r in rs if r['raw'].get(f, 0) > .5]
                b = [r['lab'][t] > 0 for r in rs if not r['raw'].get(f, 0) > .5]
                if len(a) >= 3 and b and np.mean(b) > 0:
                    total += 1
                    agree += (np.mean(a) > np.mean(b)) == (rate > base)
            row[f] = {'rate': round(float(rate), 3), 'n': len(sel), 'songs_agree': agree, 'songs': total}
        out[t] = row
    return out


def fit_models(rows, inputs):
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    off = [r for r in rows if r['group'] == 'official']
    X = np.array([[r['z'][k] for k in inputs] for r in off])
    groups = np.array([r['scene'] for r in off])
    model = {'about': 'Logistic regressions from a bar\'s music (standardised within the song) to what the built-in '
                      'Hard charts put in that bar. Fitted on all bars between each chart\'s first and last cue in 43 '
                      'scenes by tools/official_study/pattern_study.py. Coefficients only: no chart content.',
             'inputs': inputs, 'targets': {}}
    report = {}
    for t in pa.TARGETS:
        y = np.array([r['lab'][t] > 0 for r in off]).astype(int)
        if y.sum() < 30:
            continue
        preds = np.zeros(len(y))
        for song in sorted(set(groups)):
            test = groups == song
            train = ~test
            if y[train].sum() < 5:
                continue
            clf = LogisticRegression(C=.3, max_iter=2000)
            clf.fit(X[train], y[train])
            preds[test] = clf.predict_proba(X[test])[:, 1]
        auc = roc_auc_score(y, preds)
        # per-song AUC where possible
        aucs = []
        for song in sorted(set(groups)):
            m = groups == song
            if 0 < y[m].sum() < m.sum():
                aucs.append(roc_auc_score(y[m], preds[m]))
        clf = LogisticRegression(C=.3, max_iter=2000).fit(X, y)
        coef = clf.coef_[0]
        model['targets'][t] = {'intercept': round(float(clf.intercept_[0]), 4),
                               'coef': [round(float(c), 4) for c in coef],
                               'auc_leave_one_song_out': round(float(auc), 3), 'base_rate': round(float(y.mean()), 4)}
        top = sorted(zip(inputs, coef), key=lambda kv: -abs(kv[1]))[:10]
        report[t] = {'auc_loso': round(float(auc), 3), 'auc_within_song_median': round(float(np.median(aucs)), 3) if aucs else None,
                     'songs_with_auc_over_0.6': sum(a > .6 for a in aucs), 'songs': len(aucs),
                     'base': round(float(y.mean()), 3), 'top_coef': [(k, round(float(c), 2)) for k, c in top]}
    return model, report


def step_locks(data, ours):
    """Which stem's onset sits under each kind of action, against the same metric positions in the same bars."""
    kinds = ['kick', 'snare', 'hats', 'bass', 'other', 'vocals']
    out = {}
    for group, source in (('official', data), ('ours', ours)):
        acc = {v: {'n': 0, **{k: [0, 0.0] for k in kinds}} for v in ('shoot', 'strike', 'lean', 'duck', 'popin', 'runner')}
        per_song = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
        for name, entry in source.items():
            res = entry['charts']['Hard']
            feat = entry['features']
            steps = feat['steps']
            nsteps = len(steps['kick'])
            grid = entry['grid']
            # base rate by step position within the beat (0..3), over the charted range
            lo = int(min(a['beat'] for a in res['acts']) * 4)
            hi = int(max(a['beat'] for a in res['acts']) * 4)
            base = {k: [np.mean([steps[k][i] >= .3 for i in range(max(0, lo), min(nsteps, hi)) if i % 4 == p] or [0])
                        for p in range(4)] for k in kinds}
            for a in res['acts']:
                verb = a['verb'] if a['verb'] != 'gate' else 'lean'
                labels = [verb]
                if verb == 'shoot':
                    labels.append('popin' if a['src']['fam'] == 'popin' else 'runner')
                i = int(round(a['beat'] * 4))
                if not 0 <= i < nsteps:
                    continue
                for v in labels:
                    acc[v]['n'] += 1
                    for k in kinds:
                        hit = steps[k][i] >= .3
                        acc[v][k][0] += hit
                        acc[v][k][1] += base[k][i % 4]
                        per_song[name][v][k].append(hit - base[k][i % 4])
        res_out = {}
        for v, d in acc.items():
            if not d['n']:
                continue
            res_out[v] = {'n': d['n']}
            for k in kinds:
                obs = d[k][0] / d['n']
                exp = d[k][1] / d['n']
                songs = [np.mean(per_song[s][v][k]) for s in per_song if len(per_song[s][v][k]) >= 10]
                res_out[v][k] = {'on': round(obs, 3), 'expected': round(exp, 3),
                                 'songs_above': sum(x > .03 for x in songs), 'songs_below': sum(x < -.03 for x in songs),
                                 'songs': len(songs)}
        out[group] = res_out
    return out


def lock_by_section(data):
    """For each song and structure segment: which stem the shot cues line up with best (lift over base)."""
    kinds = ['kick', 'snare', 'hats', 'bass', 'other', 'vocals']
    results = Counter()
    switches = []
    for name, entry in data.items():
        res = entry['charts']['Hard']
        feat = entry['features']
        steps = feat['steps']
        n = len(steps['kick'])
        segs = pa.sections_from_features(feat, 4)
        winners = []
        for s0, s1, label in segs:
            b0 = feat['bars'][s0]['firstBeat']
            b1 = feat['bars'][s1 - 1]['firstBeat'] + feat['bars'][s1 - 1]['beats']
            idx = [int(round(a['beat'] * 4)) for a in res['acts'] if a['verb'] in ('shoot', 'strike') and b0 <= a['beat'] < b1]
            idx = [i for i in idx if 0 <= i < n]
            if len(idx) < 12:
                continue
            lifts = {}
            for k in kinds:
                on = np.mean([steps[k][i] >= .3 for i in idx])
                base = np.mean([steps[k][i] >= .3 for i in range(b0 * 4, min(n, b1 * 4)) if i % 2 == 0] or [0])
                lifts[k] = on - base
            best = max(lifts, key=lifts.get)
            if lifts[best] > .1:
                winners.append(best)
                results[best] += 1
            else:
                winners.append('none')
                results['none'] += 1
        if len(winners) >= 2:
            switches.append(len(set(winners)) > 1)
    return {'sections_by_best_stem': dict(results), 'songs_where_it_changes': sum(switches), 'songs': len(switches)}


def contour(data):
    """Does the column or height of consecutive shots move with the lead or vocal pitch?"""
    out = {}
    for which in ('lead', 'vocals'):
        same = opp = 0
        per_song = []
        for name, entry in data.items():
            notes = entry['features'].get('notes', {}).get(which, [])
            if len(notes) < 20:
                continue
            starts = np.array([nn[0] for nn in notes])
            pitch = np.array([nn[2] for nn in notes])
            shots = [a for a in entry['charts']['Hard']['acts'] if a['verb'] == 'shoot']
            s_same = s_opp = 0
            for a, b in zip(shots, shots[1:]):
                if not 0 < b['t'] - a['t'] <= 1.2:
                    continue
                ia = np.searchsorted(starts, a['t'] + .05) - 1
                ib = np.searchsorted(starts, b['t'] + .05) - 1
                if ia < 0 or ib < 0 or ia == ib or abs(starts[ia] - a['t']) > .12 or abs(starts[ib] - b['t']) > .12:
                    continue
                dp = pitch[ib] - pitch[ia]
                move = (b['h'] - a['h']) * 1.5 + (b['col'] - a['col'])
                if abs(dp) < 1 or abs(move) < .5:
                    continue
                if np.sign(dp) == np.sign(move):
                    s_same += 1
                else:
                    s_opp += 1
            same += s_same
            opp += s_opp
            if s_same + s_opp >= 10:
                per_song.append((name, s_same, s_opp))
        # height only, the "pitch up = up" reading
        out[which] = {'same_direction': same, 'opposite': opp,
                      'songs_more_same': sum(1 for _, a, b in per_song if a > b * 1.3),
                      'songs_more_opposite': sum(1 for _, a, b in per_song if b > a * 1.3), 'songs': len(per_song),
                      'strongest': sorted(per_song, key=lambda x: -(x[1] - x[2]) / (x[1] + x[2]))[:5]}
    return out


def repeated_sections(data, ours):
    """How a bar that repeats an earlier bar of the music is charted: same, mirrored, varied, escalated."""
    out = {}
    for group, source in (('official', data), ('ours', ours)):
        kinds = Counter()
        for name, entry in source.items():
            res = entry['charts']['Hard']
            bars = {r['bar']: r for r in res['bars']}
            rep = entry['features']['structure'].get('repeat_of', [])
            for i, (j, sim) in enumerate(rep):
                if j is None or sim is None or sim < .85 or i not in bars or j not in bars:
                    continue
                a, b = bars[j], bars[i]
                if not a['enemies'] and not b['enemies']:
                    kinds['both rest'] += 1
                elif a['key'] == b['key']:
                    kinds['identical'] += 1
                elif a['key'] == b['mirror_key'] and a['key']:
                    kinds['mirrored'] += 1
                elif a['rhythm'] == b['rhythm']:
                    more = sum(e['hits'] for _, e in b['enemies']) - sum(e['hits'] for _, e in a['enemies'])
                    kinds['same rhythm, ' + ('more hits' if more > 0 else 'fewer hits' if more < 0 else 'moved')] += 1
                else:
                    ea = sum(e['hits'] for _, e in a['enemies'])
                    eb = sum(e['hits'] for _, e in b['enemies'])
                    va, vb = set(a['verbs']), set(b['verbs'])
                    if vb > va:
                        kinds['different, adds a verb'] += 1
                    elif eb > ea * 1.25:
                        kinds['different, escalated'] += 1
                    elif eb < ea * .8:
                        kinds['different, thinner'] += 1
                    else:
                        kinds['different'] += 1
        out[group] = dict(kinds)
    return out


def what_fills(rows, data):
    """What the built-in charts put in bars our guide leaves to plain shooting or footwork."""
    off = [r for r in rows if r['group'] == 'official']
    sel = {
        'drumless intro (before the drums first enter, loud > -14 dB)': lambda r: r['raw']['drums_db'] < -30 and r['raw']['song_pos'] < .25 and r['raw']['mix_db'] > -14,
        'drumless bar inside the song (drums under -30 dB, level over -14 dB)': lambda r: r['raw']['drums_db'] < -30 and r['raw']['song_pos'] >= .25 and r['raw']['mix_db'] > -14,
        'snare fill bar': lambda r: r['raw']['flag_fill'] > .5,
        'bar a snare roll ends into': lambda r: r['raw']['roll_into_next'] > .5,
        'first bar of a big jump (drop)': lambda r: r['raw'].get('jump_db', 0) >= 6,
        'loud groove bar (top quarter of level, kick on 3+ beats)': lambda r: r['z']['mix_db'] > .67 and r['raw']['kick_on_beats'] >= 3,
        'vocal phrase over drums (singing > 50% of bar, drums on)': lambda r: r['raw']['vocal_presence'] > .5 and r['raw']['drums_db'] > -20,
        'half-time bar': lambda r: r['raw']['half_time'] > .5,
        'syncopated melody (top decile)': lambda r: r['z']['sync_other'] > 1.28,
    }
    out = {}
    for name, fn in sel.items():
        bars = [r for r in off if fn(r)]
        if not bars:
            continue
        ideas = Counter()
        verbs = Counter()
        for r in bars:
            fam = r['fam']
            label = next((f for f in cp.IDEA_ORDER if fam.get(f)), 'shots')
            ideas[label] += 1
            verbs[r['lab']['verbs'] or '-'] += 1
        out[name] = {'bars': len(bars), 'songs': len({r['scene'] for r in bars}),
                     'verbs': {k: round(100 * v / len(bars)) for k, v in verbs.most_common()},
                     'ideas': {k: round(100 * v / len(bars)) for k, v in ideas.most_common(10)}}
    return out


# --------------------------------------------------------------------------
# D. identity
# --------------------------------------------------------------------------
def identity(data, ours):
    sigs = {name: e['charts']['Hard']['signature'] for name, e in data.items()}
    ours_sigs = {key: e['charts']['Hard']['signature'] for key, e in ours.items()}
    keys = list(next(iter(sigs.values())).keys())
    spread = {k: pct([s[k] for s in sigs.values()]) for k in keys}
    melee = ['GoodNews', 'HalloweenParty', 'Majesty', 'SayMas', 'Shred', 'Soulbound', 'TheWayHome']
    spread_melee = {k: pct([sigs[m][k] for m in melee if m in sigs]) for k in keys}
    pairs_d, pairs_mix = [], []
    names = sorted(sigs)
    nn = {}
    for a in names:
        best = (9e9, None)
        for b in names:
            if a == b:
                continue
            d, mix = cp.distance(sigs[a], sigs[b], spread)
            if b > a:
                pairs_d.append(d)
                pairs_mix.append(100 * (1 - mix))
            best = min(best, (d, b))
        nn[a] = best
    ours_pairs_d, ours_pairs_mix = [], []
    matrix = {}
    for a in OURS:
        for b in OURS:
            if a < b:
                d, mix = cp.distance(ours_sigs[a], ours_sigs[b], spread)
                ours_pairs_d.append(d)
                ours_pairs_mix.append(100 * (1 - mix))
                matrix[f'{a}~{b}'] = (round(d, 2), round(100 * (1 - mix)))
    ours_nn_official = {}
    for a in OURS:
        best = min((cp.distance(ours_sigs[a], sigs[b], spread)[0], b) for b in names)
        ours_nn_official[a] = (round(best[0], 2), best[1])
    families = {}
    for fam in cp.FAMILIES:
        key = f'fig {fam}/min'
        if key not in keys:
            continue
        rates = [s[key] for s in sigs.values()]
        used = [r for r in rates if r > 0]
        families[fam] = {'charts_using_%': round(100 * len(used) / len(rates)),
                         'median_rate_where_used': round(float(np.median(used)), 3) if used else 0,
                         'rate_percentiles': pct(rates),
                         'ours': {k: round(ours_sigs[k][key], 2) for k in OURS}}
    return {'spread': spread, 'spread_melee': spread_melee, 'pairs': {'distance': pct(pairs_d), 'mix_similarity_%': pct(pairs_mix)},
            'ours_pairs': {'distance': pct(ours_pairs_d), 'mix_similarity_%': pct(ours_pairs_mix)},
            'ours_matrix': matrix, 'nearest_official': {k: (round(v[0], 2), v[1]) for k, v in nn.items()},
            'ours_nearest_official': ours_nn_official, 'families': families,
            'signatures': {k: {kk: round(vv, 2) for kk, vv in v.items()} for k, v in sigs.items()},
            'ours_signatures': {k: {kk: round(vv, 2) for kk, vv in v.items()} for k, v in ours_sigs.items()}}


def knn_check(data, k=10):
    """Leave one song out: does the most similar music elsewhere predict what a four-bar block is given to?"""
    vecs, kinds, ideas, songs, bpms = [], [], [], [], []
    for name, entry in data.items():
        table = pa.music_table(entry['features'])
        res = entry['charts']['Hard']
        rows = {r['bar']: r for r in res['bars']}
        for i in range(0, len(table) - 4, 4):
            if not all(j in rows for j in range(i, i + 4)):
                continue
            c = Counter()
            idea = Counter()
            for j in range(i, i + 4):
                for _, a in rows[j]['acts']:
                    c[cp.verb_class(a)] += 1
                idea[cp.idea_of(rows[j])] += 1
            vecs.append(pa._window_vector(table, i, 4))
            kinds.append(cp.block_kind(c))
            ideas.append(idea.most_common(1)[0][0])
            songs.append(name)
            bpms.append(entry['bpm'])
    X = np.array(vecs)
    kinds = np.array(kinds)
    songs = np.array(songs)
    hits = base_hits = 0
    by_kind = Counter()
    hit_kind = Counter()
    for i in range(len(X)):
        other = songs != songs[i]
        d = np.sqrt(((X[other] - X[i]) ** 2).mean(1))
        idx = np.argsort(d)[:k]
        guess = Counter(kinds[other][idx]).most_common(1)[0][0]
        majority = Counter(kinds[other]).most_common(1)[0][0]
        hits += guess == kinds[i]
        base_hits += majority == kinds[i]
        by_kind[kinds[i]] += 1
        hit_kind[kinds[i]] += guess == kinds[i]
    return {'blocks': len(X), 'accuracy': round(hits / len(X), 3), 'majority_baseline': round(base_hits / len(X), 3),
            'by_kind': {kk: (by_kind[kk], round(hit_kind[kk] / by_kind[kk], 2)) for kk in by_kind}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study', type=Path)
    parser.add_argument('--write-reference', action='store_true')
    parser.add_argument('--only', help='comma-separated parts: vocab,seq,effects,rates,models,locks,contour,repeats,fills,identity')
    args = parser.parse_args()
    out_dir = args.study / 'patterns'
    out_dir.mkdir(exist_ok=True)
    parts = set(args.only.split(',')) if args.only else None
    data, ours = load_all(args.study)
    print(f'{len(data)} scenes, {len(ours)} levels of ours')
    results = {}

    def want(p):
        return parts is None or p in parts
    if want('vocab'):
        results['vocabulary'] = vocabulary(data, ours)
    if want('seq'):
        results['sequences'] = sequences(data, ours)
    rows = None
    if want('effects') or want('rates') or want('models') or want('fills'):
        rows = bar_tables(data, ours)
    if want('effects'):
        results['effects'] = effects(rows, pa.MODEL_INPUTS + ['lead_dir', 'vocal_dir'])
    if want('rates'):
        results['rates'] = binary_rates(rows)
    if want('models'):
        model, report = fit_models(rows, pa.MODEL_INPUTS)
        results['models'] = report
        if args.write_reference:
            pa.MODEL.write_text(json.dumps(model, indent=1) + '\n')
    if want('locks'):
        results['locks'] = step_locks(data, ours)
        results['locks_by_section'] = lock_by_section(data)
    if want('contour'):
        results['contour'] = contour(data)
    if want('repeats'):
        results['repeats'] = repeated_sections(data, ours)
    if want('fills'):
        results['fills'] = what_fills(rows, data)
    if want('knn'):
        results['knn'] = knn_check(data)
    if want('identity'):
        results['identity'] = identity(data, ours)
        if args.write_reference:
            ident = results['identity']
            ref = {'about': 'Spreads (10th percentile, median, 90th percentile) of the chart_patterns.py signature over '
                            'the 43 built-in Hard charts of Pistol Whip 1.6.0.2, the share of charts that use each '
                            'figure and its median rate where used, and the spread of pairwise sameness between '
                            'charts. Aggregates only: no chart content. Written by tools/official_study/pattern_study.py.',
                   'charts': len(data), 'signature': ident['spread'], 'pairs': ident['pairs'],
                   'signature_melee': ident['spread_melee'],
                   'melee_charts': 'the seven built-in Hard charts with 10% or more guards (docs/music_to_chart.md)',
                   'families': {f: {k: v for k, v in d.items() if k != 'ours'} for f, d in ident['families'].items()}}
            cp.REFERENCE.write_text(json.dumps(ref, indent=1) + '\n')
    for name, value in results.items():
        (out_dir / f'{name}.json').write_text(json.dumps(value, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o)))
    print('written', ', '.join(results), 'to', out_dir)


if __name__ == '__main__':
    main()
