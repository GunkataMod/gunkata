"""Step 3: measure how the built-in Hard charts answer their music.

    python3 measure.py HEARD_DIR CHARTS_DIR [--rules rules.json] [--song Akuma]

HEARD_DIR is the output of listen_official.py; CHARTS_DIR holds the decoded chart JSONs.
Prints every table used in docs/music_to_chart.md and, with --rules, writes the
machine-readable summary. `--song NAME` prints that song bar by bar instead.
"""
import argparse, collections, json, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from study import load_all, band, BANDS  # noqa: E402

C = collections.Counter
FEATURES = ['rest', 'empty', 'strike', 'shieldcue', 'pillar', 'duck', 'dodge', 'wall', 'pair', 'heavy', 'pop', 'far', 'near']


def pct(a, b):
    return round(float(100 * a / b), 1) if b else None


def feat(r):
    return {'rest': r['rest'], 'empty': r['empty'], 'strike': r['strikes'] > 0, 'shieldcue': r['shield'] > 0,
            'pillar': r['pillar'] > 0, 'duck': r['duck'] > 0, 'dodge': r['dodges'] > 0, 'wall': r['wall'],
            'pair': r['pair'], 'heavy': r['heavy'] > 0, 'pop': r['pop'] > 0, 'far': r['far'] > 0, 'near': r['nearr'] > 0}


def signature(r):
    dens = 0 if r['n'] == 0 else 1 if r['n'] <= 2 else 2 if r['n'] <= 4 else 3
    return {'verb_shoot': r['shoot'] > 0, 'verb_strike': r['shield'] > 0 or r['strikes'] > 0, 'verb_dodge': r['dodges'] > 0,
            'range': r['dist'], 'height': r['raised'], 'width': r['wide'], 'density': dens}


def music_events(song):
    """{name: [bar index]} for one song. Operational definitions; see docs/music_to_chart.md."""
    bars = song.bars
    ev = collections.defaultdict(list)
    hits = [sum(c in 'KSB' for c in b['pattern']) for b in bars]
    loudbars = [h for h, b in zip(hits, bars) if b['level'] >= -8 and not b['partial']]
    ref = float(np.median(loudbars)) if loudbars else 0
    top = max(range(len(bars)), key=lambda i: bars[i]['level'] if not bars[i]['partial'] else -99)
    ev['loudest'].append(top)
    lv = sorted(b['level'] for b in bars)
    cut = lv[int(len(lv) * .9)]
    for i, b in enumerate(bars):
        if b['partial']:
            continue
        for n in b['notes']:
            ev[n].append(i)
        if b.get('jump', 0) >= 6:
            ev['big_hit'].append(i)
        if 'hit' in b['notes'] and b['level'] >= -6 and i > 0:
            ev['pre_drop'].append(i - 1)
            ev['drop'].append(i)
        if b['level'] >= cut:
            ev['top_decile'].append(i)
        if ref >= 6 and b['level'] >= -8 and 1 <= hits[i] <= .5 * ref:
            ev['half_time'].append(i)
        if ref and b['level'] >= -8 and hits[i] >= 1.5 * ref and hits[i] >= 10:
            ev['double_time'].append(i)
        if i >= 1 and b['kicks'] + b['snares'] == 0 and bars[i - 1]['kicks'] + bars[i - 1]['snares'] == 0 and b['level'] >= -14:
            ev['no_drums_but_music'].append(i)
    return ev, hits, ref


def run(songs):
    R = {}
    out = print

    # ------------------------------------------------------------------ alignment
    lands = [s.h['kick_lands_ms'] for s in songs]
    R['songs'] = {'with_audio': len(songs), 'scenes': [s.scene for s in songs],
                  'kick_lands_ms_median': float(np.median(lands)), 'kick_lands_ms_range': [min(lands), max(lands)]}
    out(f'songs with audio: {len(songs)}; strong kicks sit a median {np.median(lands):.1f} ms after the chart grid '
        f'(range {min(lands)} to {max(lands)})')

    # ------------------------------------------------------------------ per-bar tables
    table = collections.defaultdict(lambda: {k: C() for k in ('here', 'prev', 'next', 'next2')})
    count = collections.defaultdict(lambda: {'bars': 0, 'songs': set(), 'n': [], 'n_prev': [], 'n_next': [], 'rel': [],
                                             'rel_prev': [], 'rel_next': [], 'body': [], 'change': C(), 'down': C()})
    base = C(); base_n = 0; base_change = C(); base_down = C(); base_dens = []
    dens_rows = []          # (song, level, kicks, snares, hits, rel density, n, body, in span)
    ramps = collections.defaultdict(lambda: collections.defaultdict(list))
    per_song = {}
    for s in songs:
        rows = s.per_bar('Hard'); F = [feat(r) for r in rows]; sig = [signature(r) for r in rows]
        first, last = s.span('Hard')
        ev, hits, ref = music_events(s)
        inside = [i for i in range(first, last + 1) if not s.bars[i]['partial']]
        mean_n = np.mean([rows[i]['n'] for i in inside]) or 1
        mean_body = np.mean([rows[i]['body'] for i in inside])
        per_song[s.scene] = {'rows': rows, 'F': F, 'ev': ev, 'first': first, 'last': last, 'mean_n': mean_n, 'hits': hits}

        def down(i):
            b = s.bars[i]; spb = 60 / b['bpm']
            here = [e for e in rows[i]['items']['targets'] if e['t'] - b['time'] < .26 * spb]
            dodge = [d for d in rows[i]['items']['dodges'] if d['t'] - b['time'] < .26 * spb]
            strike = [x for x in rows[i]['items']['strikes'] if x - b['time'] < .26 * spb]
            if strike or any(e['type'] == 'Shield' for e in here):
                return 'strike/guard'
            if here:
                if any(e['type'] == 'ChuckNorris' for e in here):
                    return 'heavy'
                return 'wall(3+)' if len(here) >= 3 else 'pair' if len(here) == 2 else 'single'
            return 'obstacle' if dodge else 'nothing'

        def changed(i):
            return {k for k in sig[i] if sig[i][k] != sig[i - 1][k]} if i > 0 else set()

        for i in inside:
            base_n += 1
            for k, v in F[i].items():
                base[k] += v
            for k in changed(i):
                base_change[k] += 1
            base_change['any'] += bool(changed(i) - {'density'})
            base_down[down(i)] += 1
            base_dens.append(rows[i]['n'] / mean_n)
        for name, idx in ev.items():
            for i in idx:
                if not first <= i <= last:
                    continue
                c = count[name]; c['bars'] += 1; c['songs'].add(s.scene)
                for where, j in (('prev', i - 1), ('here', i), ('next', i + 1), ('next2', i + 2)):
                    if 0 <= j < len(rows):
                        for k, v in F[j].items():
                            table[name][where][k] += v
                        table[name][where]['_n'] += 1
                c['n'].append(rows[i]['n']); c['rel'].append(rows[i]['n'] / mean_n); c['body'].append(rows[i]['body'])
                if i > 0:
                    c['n_prev'].append(rows[i - 1]['n']); c['rel_prev'].append(rows[i - 1]['n'] / mean_n)
                if i + 1 < len(rows):
                    c['n_next'].append(rows[i + 1]['n']); c['rel_next'].append(rows[i + 1]['n'] / mean_n)
                for k in changed(i):
                    c['change'][k] += 1
                c['change']['any'] += bool(changed(i) - {'density'})
                c['down'][down(i)] += 1
                for off in range(-4, 5):
                    j = i + off
                    if 0 <= j < len(rows):
                        ramps[name][off].append(rows[j]['n'] / mean_n)
        for i, (b, r) in enumerate(zip(s.bars, rows)):
            if not b['partial']:
                dens_rows.append((s.scene, b['level'], b['kicks'], b['snares'], hits[i], r['n'] / mean_n, r['n'], r['body'],
                                  first <= i <= last, s.bpm, r['body'] / mean_body if mean_body else 0))

    R['baseline'] = {'bars': base_n, **{k: pct(base[k], base_n) for k in FEATURES},
                     'change_from_previous_bar': {k: pct(v, base_n) for k, v in base_change.items()},
                     'downbeat': {k: pct(v, base_n) for k, v in base_down.most_common()}}
    out('\n== bars inside the charted span (Hard): baseline ==')
    out(f'n={base_n} bars  ' + '  '.join(f'{k} {pct(base[k], base_n)}%' for k in FEATURES))
    out('  change from previous bar: ' + ', '.join(f'{k} {pct(v, base_n)}%' for k, v in base_change.most_common()))
    out('  on the downbeat: ' + ', '.join(f'{k} {pct(v, base_n)}%' for k, v in base_down.most_common()))
    R['events'] = {}
    order = ['hit', 'big_hit', 'drop', 'pre_drop', 'drop_out', 'kick_out', 'kick_back', 'fill', 'drums_stop', 'quiet',
             'no_drums_but_music', 'loudest', 'top_decile', 'half_time', 'double_time']
    for name in order:
        if name not in count:
            continue
        c = count[name]; t = table[name]
        row = {'bars': c['bars'], 'songs': len(c['songs']), 'targets_mean': round(float(np.mean(c['n'])), 2),
               'density_vs_song_mean': round(float(np.mean(c['rel'])), 2),
               'density_prev': round(float(np.mean(c['rel_prev'])), 2) if c['rel_prev'] else None,
               'density_next': round(float(np.mean(c['rel_next'])), 2) if c['rel_next'] else None,
               'body_moves_mean': round(float(np.mean(c['body'])), 2),
               'change_from_previous_bar': {k: pct(v, c['bars']) for k, v in c['change'].most_common()},
               'downbeat': {k: pct(v, c['bars']) for k, v in c['down'].most_common()},
               'ramp': {str(o): round(float(np.mean(v)), 2) for o, v in sorted(ramps[name].items())}}
        for where in ('prev', 'here', 'next', 'next2'):
            row[where] = {k: pct(t[where][k], t[where]['_n']) for k in FEATURES}
        R['events'][name] = row
        out(f'\n== {name}: {c["bars"]} bars in {len(c["songs"])} songs; density x{row["density_prev"]} -> x{row["density_vs_song_mean"]} '
            f'-> x{row["density_next"]} of song mean; body moves {row["body_moves_mean"]} ==')
        for where in ('prev', 'here', 'next'):
            out(f'  {where:5s} ' + '  '.join(f'{k} {row[where][k]}' for k in FEATURES))
        out('  change: ' + ', '.join(f'{k} {v}%' for k, v in row['change_from_previous_bar'].items()))
        out('  downbeat: ' + ', '.join(f'{k} {v}%' for k, v in row['downbeat'].items()))
        out('  ramp -4..+4: ' + ' '.join(str(v) for v in row['ramp'].values()))

    # ------------------------------------------------------------------ accents under strikes and shots
    out('\n== what things land on ==')
    acc = collections.defaultdict(C); grid = collections.defaultdict(C); bib = collections.defaultdict(C)

    def gridclass(s, t):
        v = s.beat_in_bar(t)
        f = v % 1
        return 'beat' if min(f, 1 - f) < .06 else 'half' if abs(f - .5) < .06 else 'other'

    hit_down = C()
    for s in songs:
        c = s.charts['Hard']; P = per_song[s.scene]; rows = P['rows']
        active = [i for i in range(P['first'], P['last'] + 1) if rows[i]['n'] and not s.bars[i]['partial']]
        for i in active:
            b = s.bars[i]
            for k in range(8):
                t = b['time'] + k * 30 / b['bpm']
                acc['all whole beats' if k % 2 == 0 else 'all half beats'][s.accent(t)] += 1
        for e in c['targets']:
            cls = s.accent(e['t']); g = gridclass(s, e['t']); beatno = int(round(s.beat_in_bar(e['t']) * 2)) / 2 % 4
            if e['type'] == 'Shield':
                acc['guard cue'][cls] += 1
                if e.get('strike') is not None and e['strike'] - e['t'] < .25:
                    acc['strike (guard arrives on its cue)'][cls] += 1; grid['strike'][g] += 1; bib['strike'][beatno] += 1
                    acc['strike, ' + ('melee level' if len(c['strikes']) / max(1, len(c['targets'])) >= .1 else 'other level')][cls] += 1
                elif e.get('strike') is not None:
                    acc['strike (modelled later contact)'][s.accent(e['strike'])] += 1
                continue
            kind = 'pop-in' if e['pop'] else 'runner'
            acc[f'{kind} cue'][cls] += 1; grid[kind][g] += 1; bib[kind][beatno] += 1
            if g == 'beat':
                acc[f'{kind} cue on a whole beat'][cls] += 1
            for lead in (.5, 1, 2):
                acc[f'{kind} cue + {lead:g} beat'][s.accent(e['t'] + lead * s.spb)] += 1
            if e['fire']:
                acc[f'{kind} first shot at player'][s.accent(e['fire'][0])] += 1
                grid[f'{kind} first fire'][gridclass(s, e['fire'][0])] += 1
        for d in c['dodges']:
            acc[d['kind']][s.accent(d['t'])] += 1; grid[d['kind']][gridclass(s, d['t'])] += 1
            bib[d['kind']][int(round(s.beat_in_bar(d['t']) * 2)) / 2 % 4] += 1
        # pop-in versus runner around a drop downbeat
        for i in P['ev'].get('hit', []):
            if not P['first'] <= i <= P['last']:
                continue
            b = s.bars[i]; spb = 60 / b['bpm']
            near = [e for e in c['targets'] if abs(e['t'] - b['time']) < 2.1 * spb and e['type'] != 'Shield']
            hit_down['hit bars'] += 1
            for kind in ('pop-in', 'runner'):
                for off in (-2, -1, 0, 1):
                    if any(abs(e['t'] - (b['time'] + off * spb)) < .1 * spb and (e['pop'] == (kind == 'pop-in')) for e in near):
                        hit_down[f'{kind} at {off:+d}'] += 1
    R['accents'] = {}
    for k in sorted(acc):
        n = sum(acc[k].values())
        drum = acc[k]['kick'] + acc[k]['snare'] + acc[k]['both']
        R['accents'][k] = {'n': n, 'kick_pct': pct(acc[k]['kick'] + acc[k]['both'], n), 'snare_pct': pct(acc[k]['snare'] + acc[k]['both'], n),
                           'any_drum_pct': pct(drum, n), 'melody_only_pct': pct(acc[k]['tune'], n), 'nothing_pct': pct(acc[k]['none'], n)}
        out(f'  {k:38s} n={n:5d}  kick {R["accents"][k]["kick_pct"]:5}  snare {R["accents"][k]["snare_pct"]:5}  '
            f'any drum {R["accents"][k]["any_drum_pct"]:5}  melody only {R["accents"][k]["melody_only_pct"]:5}  nothing {R["accents"][k]["nothing_pct"]:5}')
    R['grid_position'] = {k: {g: pct(v, sum(grid[k].values())) for g, v in grid[k].most_common()} | {'n': sum(grid[k].values())} for k in grid}
    R['beat_in_bar'] = {k: {str(g): pct(v, sum(bib[k].values())) for g, v in sorted(bib[k].items())} for k in bib}
    for k in grid:
        out(f'  grid {k:20s} ' + str(R['grid_position'][k]))
    for k in bib:
        out(f'  beat-in-bar {k:10s} ' + str(R['beat_in_bar'][k]))
    R['around_hit_downbeat'] = dict(hit_down)
    out('  around a HIT downbeat: ' + str(dict(hit_down)))

    # ------------------------------------------------------------------ density against the music
    out('\n== density against level and drums (all full bars) ==')
    D = np.array([(a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[8], a[9], a[10]) for a in dens_rows], dtype=float)
    R['density'] = {'by_level': [], 'by_kicks': [], 'by_drum_hits': []}
    for lo, hi in ((-99, -18), (-18, -14), (-14, -10), (-10, -7), (-7, -4), (-4, -2), (-2, 99)):
        m = (D[:, 0] >= lo) & (D[:, 0] < hi)
        row = {'level_db': [lo, hi], 'bars': int(m.sum()), 'density_vs_song_mean': round(float(D[m, 4].mean()), 2),
               'targets_per_bar': round(float(D[m, 5].mean()), 2), 'body_moves_per_bar': round(float(D[m, 6].mean()), 2),
               'rest_pct': pct((D[m, 5] == 0).sum(), m.sum())}
        R['density']['by_level'].append(row); out('  level ' + str(row))
    for lo, hi in ((0, 1), (1, 3), (3, 5), (5, 7), (7, 10), (10, 17)):
        m = (D[:, 1] >= lo) & (D[:, 1] < hi)
        row = {'kicks': [lo, hi - 1], 'bars': int(m.sum()), 'density_vs_song_mean': round(float(D[m, 4].mean()), 2),
               'targets_per_bar': round(float(D[m, 5].mean()), 2), 'body_moves_per_bar': round(float(D[m, 6].mean()), 2),
               'rest_pct': pct((D[m, 5] == 0).sum(), m.sum())}
        R['density']['by_kicks'].append(row); out('  kicks ' + str(row))
    for lo, hi in ((0, 1), (1, 4), (4, 7), (7, 10), (10, 13), (13, 17)):
        m = (D[:, 3] >= lo) & (D[:, 3] < hi)
        row = {'drum_steps': [lo, hi - 1], 'bars': int(m.sum()), 'density_vs_song_mean': round(float(D[m, 4].mean()), 2),
               'targets_per_bar': round(float(D[m, 5].mean()), 2), 'body_moves_per_bar': round(float(D[m, 6].mean()), 2),
               'rest_pct': pct((D[m, 5] == 0).sum(), m.sum())}
        R['density']['by_drum_hits'].append(row); out('  drum steps ' + str(row))
    from scipy.stats import spearmanr
    rho_l, rho_k, rho_b = [], [], []
    for s in songs:
        rows = [a for a in dens_rows if a[0] == s.scene]
        lv = [a[1] for a in rows]; n = [a[6] for a in rows]
        # two-bar smoothing: a rest bar inside a loud passage is phrasing, not a quiet section
        n2 = np.convolve(n, np.ones(4) / 4, 'same')
        rho_l.append(spearmanr(lv, n2)[0]); rho_k.append(spearmanr([a[4] for a in rows], n2)[0])
        rho_b.append(spearmanr(lv, np.convolve([a[7] for a in rows], np.ones(4) / 4, 'same'))[0])
    R['density']['spearman_level_vs_4bar_density'] = {'median': round(float(np.nanmedian(rho_l)), 2), 'min': round(float(np.nanmin(rho_l)), 2),
                                                      'max': round(float(np.nanmax(rho_l)), 2),
                                                      'songs_below_0.2': [s.scene for s, r in zip(songs, rho_l) if r < .2]}
    R['density']['spearman_drum_hits_vs_4bar_density'] = {'median': round(float(np.nanmedian(rho_k)), 2)}
    R['density']['spearman_level_vs_4bar_body_moves'] = {'median': round(float(np.nanmedian(rho_b)), 2)}
    out(f'  per-song Spearman, level vs 4-bar density: median {np.nanmedian(rho_l):.2f} (min {np.nanmin(rho_l):.2f}, max {np.nanmax(rho_l):.2f}); '
        f'drum steps vs density {np.nanmedian(rho_k):.2f}; level vs body moves {np.nanmedian(rho_b):.2f}')
    out('  weakest: ' + ', '.join(f'{s.scene} {r:.2f}' for s, r in sorted(zip(songs, rho_l), key=lambda x: x[1])[:6]))
    # peak: densest 4-bar window
    peak = collections.defaultdict(list); peak_level = []; peak_pos = []
    for s in songs:
        P = per_song[s.scene]; n = [r['n'] for r in P['rows']]
        w = [sum(n[i:i + 4]) for i in range(len(n) - 3)]
        p = int(np.argmax(w))
        lv = sorted(b['level'] for b in s.bars)
        peak_level.append(np.mean([np.searchsorted(lv, s.bars[j]['level']) / len(lv) for j in range(p, p + 4)]))
        peak_pos.append(s.bars[p]['time'] / s.duration)
        for off in range(-12, 13):
            j = p + off
            if 0 <= j < len(n):
                peak[off].append(n[j] / P['mean_n'])
    R['density']['peak_window'] = {'ramp_bars_-12..+12': [round(float(np.mean(peak[o])), 2) for o in range(-12, 13)],
                                   'peak_loudness_percentile_median': round(float(np.median(peak_level)), 2),
                                   'position_in_song_median': round(float(np.median(peak_pos)), 2),
                                   'position_quartiles': [round(float(np.percentile(peak_pos, q)), 2) for q in (25, 75)]}
    out('  densest 4 bars: ' + str(R['density']['peak_window']))

    # ------------------------------------------------------------------ passages and phrase lengths
    out('\n== passages ==')
    R['passages'] = {}
    bound_hits = C()
    for label, key in (('active stretch between rests of a bar or more', lambda r: r['n'] > 0),
                       ('rest (bars with no enemy)', lambda r: r['n'] == 0),
                       ('dodge passage (gaps of one bar allowed)', lambda r: r['dodges'] > 0),
                       ('strike passage (gaps of one bar allowed)', lambda r: r['strikes'] > 0 or r['shield'] > 0),
                       ('no-dodge stretch', lambda r: r['dodges'] == 0)):
        lens = []; starts_mod4 = C(); at_music = 0; total = 0
        for s in songs:
            P = per_song[s.scene]; rows = P['rows']
            flags = [bool(key(r)) for r in rows[P['first']:P['last'] + 1]]
            if 'gaps' in label:
                for i in range(1, len(flags) - 1):
                    if not flags[i] and flags[i - 1] and flags[i + 1]:
                        flags[i] = True
            music = set()
            for name in ('hit', 'drop_out', 'kick_out', 'kick_back', 'drums_stop'):
                music.update(P['ev'].get(name, []))
            i = 0
            while i < len(flags):
                if flags[i]:
                    j = i
                    while j < len(flags) and flags[j]:
                        j += 1
                    lens.append(j - i); gi = i + P['first']
                    starts_mod4[s.bars[gi]['in_section'] % 4] += 1
                    total += 1; at_music += any(gi + d in music for d in (-1, 0, 1))
                    i = j
                else:
                    i += 1
        lens = np.array(lens)
        row = {'n': len(lens), 'median_bars': float(np.median(lens)), 'quartiles': [float(np.percentile(lens, 25)), float(np.percentile(lens, 75))],
               'p90': float(np.percentile(lens, 90)), 'max': int(lens.max()),
               'length_hist': {str(k): pct(int((lens == k).sum()), len(lens)) for k in (1, 2, 3, 4, 6, 8, 12, 16)},
               'starts_on_bar_mod4': {str(k): pct(v, total) for k, v in sorted(starts_mod4.items())},
               'starts_within_a_bar_of_a_music_boundary_pct': pct(at_music, total)}
        R['passages'][label] = row; out(f'  {label}: {row}')
    # how often any bar is within a bar of a music boundary (base rate)
    near = tot = 0
    for s in songs:
        P = per_song[s.scene]; music = set()
        for name in ('hit', 'drop_out', 'kick_out', 'kick_back', 'drums_stop'):
            music.update(P['ev'].get(name, []))
        for i in range(P['first'], P['last'] + 1):
            tot += 1; near += any(i + d in music for d in (-1, 0, 1))
    R['passages']['base_rate_bar_within_a_bar_of_music_boundary_pct'] = pct(near, tot)
    out(f'  base rate: {pct(near, tot)}% of bars are within a bar of a music boundary')
    # where in a four-bar and eight-bar phrase things sit (bars counted from the tempo section start)
    pos4 = collections.defaultdict(C); pos8 = collections.defaultdict(C)
    for s in songs:
        P = per_song[s.scene]
        for i in range(P['first'], P['last'] + 1):
            r = P['rows'][i]; b = s.bars[i]
            for name, v in (('bars', 1), ('targets', r['n']), ('rest', r['rest']), ('pillar', r['pillar']), ('duck', r['duck']),
                            ('wall', r['wall']), ('heavy', r['heavy']), ('strike', r['strikes']),
                            ('hit', 'hit' in b['notes']), ('fill', 'fill' in b['notes']), ('kick_out', 'kick_out' in b['notes'])):
                pos4[name][b['in_section'] % 4] += v; pos8[name][b['in_section'] % 8] += v
    R['phrase_position'] = {'bar_mod_4': {k: [pct(v[i], sum(v.values())) for i in range(4)] for k, v in pos4.items()},
                            'bar_mod_8': {k: [pct(v[i], sum(v.values())) for i in range(8)] for k, v in pos8.items()}}
    for k in pos4:
        out(f'  bar-in-4 {k:9s} {R["phrase_position"]["bar_mod_4"][k]}   bar-in-8 {R["phrase_position"]["bar_mod_8"][k]}')

    # ------------------------------------------------------------------ dodges
    out('\n== dodges ==')
    gaps = collections.defaultdict(list); share = C(); order = C(); per_band_gap = collections.defaultdict(list)
    for s in songs:
        c = s.charts['Hard']; d = c['dodges']; tt = sorted({e['t'] for e in c['targets'] if e['type'] != 'Shield'})
        cue_guard = sorted(e['t'] for e in c['targets'] if e['type'] == 'Shield'); st = c['strikes']
        for a, b in zip(d, d[1:]):
            g = b['t'] - a['t']
            if g > 8 * s.spb:
                continue
            if a['kind'] == 'pillar' and b['kind'] == 'pillar' and a['lean'] in 'LR' and b['lean'] in 'LR':
                kind = 'lean to opposite lean' if a['lean'] != b['lean'] else 'lean to same-side lean'
            elif 'duck' in (a['kind'], b['kind']):
                kind = 'duck to duck' if a['kind'] == b['kind'] else 'lean/duck mixed'
            else:
                kind = 'other pillar pairs'
            gaps[kind].append((g, g / s.spb))
            if kind == 'lean to opposite lean':
                per_band_gap[band(s.bpm)].append(g)
        for x in d:
            share['dodge cues'] += 1
            share['enemy cue on the same moment'] += any(abs(t - x['t']) < .05 for t in tt)
            share['guard cue on the same moment'] += any(abs(t - x['t']) < .05 for t in cue_guard)
            share['strike on the same moment'] += any(abs(t - x['t']) < .05 for t in st)
            share['enemy cue within 1 s after'] += any(.05 <= t - x['t'] <= 1 for t in tt)
            share['enemy cue within 1 s before'] += any(.05 <= x['t'] - t <= 1 for t in tt)
            share['strike within 1 s after'] += any(.05 <= t - x['t'] <= 1 for t in st)
            share['strike within 1 s before'] += any(.05 <= x['t'] - t <= 1 for t in st)
            share['strike within 2 s before'] += any(.05 <= x['t'] - t <= 2 for t in st)
            share['nothing within 1 s either side'] += not any(abs(t - x['t']) <= 1 for t in tt + st)
        for x in st:
            order['strikes'] += 1
            order['dodge within 1 s before the strike'] += any(.05 <= x - q['t'] <= 1 for q in d)
            order['dodge within 1 s after the strike'] += any(.05 <= q['t'] - x <= 1 for q in d)
            order['dodge on the strike'] += any(abs(q['t'] - x) < .05 for q in d)
            order['shot cue within 0.3 s of the strike'] += any(abs(t - x) <= .3 for t in tt)
            order['shot cue on the strike'] += any(abs(t - x) <= .05 for t in tt)
            order['shot cue within 1 s after'] += any(.05 < t - x <= 1 for t in tt)
            order['shot cue within 1 s before'] += any(.05 < x - t <= 1 for t in tt)
    R['dodges'] = {'spacing': {}, 'sharing_pct_of_dodge_cues': {k: pct(v, share['dodge cues']) for k, v in share.items() if k != 'dodge cues'},
                   'n_dodge_cues': share['dodge cues'],
                   'around_strikes_pct': {k: pct(v, order['strikes']) for k, v in order.items() if k != 'strikes'}, 'n_strikes': order['strikes'],
                   'opposite_lean_gap_seconds_by_tempo': {}}
    for k, v in gaps.items():
        sec = np.array([a for a, _ in v]); bt = np.array([b for _, b in v])
        R['dodges']['spacing'][k] = {'n': len(v), 'seconds_p5_p25_p50_p75': [round(float(np.percentile(sec, q)), 2) for q in (5, 25, 50, 75)],
                                     'min_seconds': round(float(sec.min()), 2),
                                     'beats_hist': {str(b): pct(int((np.abs(bt - b) < .06).sum()), len(bt)) for b in (.5, 1, 2, 3, 4, 8)}}
        out(f'  {k}: {R["dodges"]["spacing"][k]}')
    for k, v in per_band_gap.items():
        R['dodges']['opposite_lean_gap_seconds_by_tempo'][k] = {'n': len(v), 'p5': round(float(np.percentile(v, 5)), 2), 'median': round(float(np.median(v)), 2)}
    out('  opposite-lean gap by tempo: ' + str(R['dodges']['opposite_lean_gap_seconds_by_tempo']))
    out(f'  of {share["dodge cues"]} dodge cues: ' + str(R['dodges']['sharing_pct_of_dodge_cues']))
    out(f'  of {order["strikes"]} strikes: ' + str(R['dodges']['around_strikes_pct']))

    # ------------------------------------------------------------------ difficulty
    out('\n== Easy / Normal / Hard on the same music ==')
    ratio = collections.defaultdict(lambda: collections.defaultdict(list)); keep = collections.defaultdict(lambda: collections.defaultdict(C))
    for s in songs:
        if len(s.charts) < 3:
            continue
        H = s.charts['Hard']
        rowsH = per_song[s.scene]['rows']

        def summary(c):
            cue = collections.defaultdict(list)
            for e in c['targets']:
                cue[e['t']].append(e)
            return {'targets': len(c['targets']), 'cues': len(cue), 'guards': sum(e['type'] == 'Shield' for e in c['targets']),
                    'heavies': sum(e['type'] == 'ChuckNorris' for e in c['targets']), 'toughs': sum(e['type'] == 'Tough' for e in c['targets']),
                    'pillar cues': sum(d['kind'] != 'duck' for d in c['dodges']), 'ducks': sum(d['kind'] == 'duck' for d in c['dodges']),
                    'deep ducks': sum(d['deep'] for d in c['dodges']),
                    'walls (3+)': sum(len(v) >= 3 for v in cue.values()), 'pairs': sum(len(v) == 2 for v in cue.values()),
                    'off-beat cues': sum(gridclass(s, t) != 'beat' for t in cue), 'pop-ins': sum(e['pop'] for e in c['targets']),
                    'far': sum(e['dist'] == 'Far' for e in c['targets']), 'near': sum(e['dist'] == 'Near' for e in c['targets']),
                    'raised': sum(e['row'] >= 1 for e in c['targets']), 'wide (col 2+)': sum(abs(e['col']) >= 2 for e in c['targets']),
                    'rest bars': sum(r['rest'] for r in s.per_bar([k for k, v in s.charts.items() if v is c][0])[per_song[s.scene]['first']:per_song[s.scene]['last'] + 1])}
        sm = {d: summary(s.charts[d]) for d in s.charts}
        for d in ('Easy', 'Normal'):
            for k in sm['Hard']:
                if sm['Hard'][k] >= 5:
                    ratio[d][k].append(sm[d][k] / sm['Hard'][k])
            L = s.charts[d]
            lt = np.array(sorted({e['t'] for e in L['targets']}))
            cueH = collections.defaultdict(list)
            for e in H['targets']:
                cueH[e['t']].append(e)
            times = sorted(cueH)
            for qi, t in enumerate(times):
                kept = bool(len(lt)) and np.min(np.abs(lt - t)) < .03
                g = cueH[t]
                cats = ['all cues', 'on the beat' if gridclass(s, t) == 'beat' else 'off the beat',
                        'single' if len(g) == 1 else 'pair' if len(g) == 2 else 'wall (3+)']
                cats.append('guard' if any(e['type'] == 'Shield' for e in g) else 'heavy' if any(e['type'] == 'ChuckNorris' for e in g) else
                            'tough' if any(e['type'] == 'Tough' for e in g) else 'normal only')
                gap_prev = (t - times[qi - 1]) / s.spb if qi else 99
                cats.append('half a beat or less after the previous cue' if gap_prev <= .56 else 'one beat after' if gap_prev <= 1.06 else
                            'two beats after' if gap_prev <= 2.06 else 'more than two beats after')
                cats.append('downbeat' if s.beat_in_bar(t) % 4 < .06 else 'not downbeat')
                nb = rowsH[s.bar_of(t)]['n']
                cats.append('in a bar of 1-3 enemies' if nb <= 3 else 'in a bar of 4-6' if nb <= 6 else 'in a bar of 7+')
                for k in cats:
                    keep[d][k]['n'] += 1; keep[d][k]['kept'] += kept
            ld = np.array(sorted(x['t'] for x in L['dodges']))
            for x in H['dodges']:
                kept = bool(len(ld)) and np.min(np.abs(ld - x['t'])) < .03
                keep[d]['dodge: ' + x['kind']]['n'] += 1; keep[d]['dodge: ' + x['kind']]['kept'] += kept
            # type softening on kept cues
            byt = collections.defaultdict(list)
            for e in L['targets']:
                byt[round(e['t'], 2)].append(e)
            for t, g in cueH.items():
                lg = byt.get(round(t, 2))
                if not lg:
                    continue
                for ty in ('ChuckNorris', 'Tough'):
                    if any(e['type'] == ty for e in g):
                        keep[d][f'kept cue with a {ty}: still has one']['n'] += 1
                        keep[d][f'kept cue with a {ty}: still has one']['kept'] += any(e['type'] == ty for e in lg)
                if len(g) >= 2:
                    keep[d]['kept multi cue: same or more enemies']['n'] += 1
                    keep[d]['kept multi cue: same or more enemies']['kept'] += len(lg) >= len(g)
    R['difficulty'] = {'count_ratio_to_hard_median': {d: {k: round(float(np.median(v)), 2) for k, v in ratio[d].items()} for d in ratio},
                       'songs_in_ratio': {d: {k: len(v) for k, v in ratio[d].items()} for d in ratio},
                       'hard_cue_kept_pct': {d: {k: {'n': v['n'], 'kept_pct': pct(v['kept'], v['n'])} for k, v in keep[d].items()} for d in keep}}
    for d in ('Normal', 'Easy'):
        out(f'  {d}/Hard median count ratio: ' + ', '.join(f'{k} {v}' for k, v in R['difficulty']['count_ratio_to_hard_median'][d].items()))
        for k, v in R['difficulty']['hard_cue_kept_pct'][d].items():
            out(f'    Hard -> {d} kept {v["kept_pct"]:5}%  n={v["n"]:5d}  {k}')

    # ------------------------------------------------------------------ openings and endings
    out('\n== openings and endings ==')
    op = collections.defaultdict(list); last_type = C(); first_seq = C(); first_at = C(); end_music = C()
    for s in songs:
        c = s.charts['Hard']; P = per_song[s.scene]; rows = P['rows']
        t0 = min(e['t'] for e in c['targets']); bars = s.bars
        op['first enemy s'].append(t0); op['first enemy bars'].append(t0 / (4 * s.spb))
        if c['dodges']:
            op['first dodge s'].append(c['dodges'][0]['t']); op['first dodge after first enemy s'].append(c['dodges'][0]['t'] - t0)
        if c['strikes']:
            op['first strike s'].append(c['strikes'][0]); op['first strike share of song'].append(c['strikes'][0] / s.duration)
        fe = [e for e in c['targets'] if e['t'] == t0]
        first_seq['pop-in' if fe[0]['pop'] else 'runner'] += 1; first_seq['single' if len(fe) == 1 else 'group'] += 1
        fk = next((i for i, b in enumerate(bars) if b['kicks'] >= 3), None)
        fb = s.bar_of(t0)
        first_at['before the kick enters' if fk is None or fb < fk else 'in the bar the kick enters' if fb == fk else 'after the kick enters'] += 1
        op['first enemy bar level dB'].append(bars[fb]['level'])
        n16 = sum(1 for e in c['targets'] if e['t'] < t0 + 16 * s.spb)
        op['enemies in first 16 beats'].append(n16)
        op['density of first 8 charted bars vs song'].append(np.mean([r['n'] for r in rows[fb:fb + 8]]) / P['mean_n'])
        tl = max(e['t'] for e in c['targets']); lb = s.bar_of(tl)
        op['last enemy to end s'].append(s.duration - tl); op['last enemy to end bars'].append((s.duration - tl) / (4 * s.spb))
        le = [e for e in c['targets'] if e['t'] == tl]
        last_type['heavy' if any(e['type'] == 'ChuckNorris' for e in le) else 'guard' if any(e['type'] == 'Shield' for e in le) else
                  'wall (3+)' if len(le) >= 3 else 'pair' if len(le) == 2 else 'single ' + le[0]['type']] += 1
        op['density of last 8 charted bars vs song'].append(np.mean([r['n'] for r in rows[max(0, lb - 7):lb + 1]]) / P['mean_n'])
        op['density of last 4 charted bars vs song'].append(np.mean([r['n'] for r in rows[max(0, lb - 3):lb + 1]]) / P['mean_n'])
        op['dodges in last 8 charted bars'].append(sum(r['dodges'] for r in rows[max(0, lb - 7):lb + 1]))
        op['last enemy bar level dB'].append(bars[lb]['level'])
        # is the last enemy at the music's last loud bar?
        loud = [i for i, b in enumerate(bars) if b['level'] >= -8]
        end_music['last enemy within a bar of the last loud bar' if loud and abs(lb - loud[-1]) <= 1 else
                  'last enemy before the last loud bar' if loud and lb < loud[-1] else 'last enemy after the last loud bar'] += 1
        op['last loud bar to end s'].append(s.duration - bars[loud[-1]]['end'] if loud else np.nan)
    R['openings_endings'] = {k: {'median': round(float(np.nanmedian(v)), 2), 'p10': round(float(np.nanpercentile(v, 10)), 2),
                                 'p90': round(float(np.nanpercentile(v, 90)), 2), 'n': len(v)} for k, v in op.items()}
    R['openings_endings']['first enemy'] = dict(first_seq); R['openings_endings']['first enemy vs kick'] = dict(first_at)
    R['openings_endings']['last cue'] = dict(last_type); R['openings_endings']['last enemy vs music'] = dict(end_music)
    for k, v in R['openings_endings'].items():
        out(f'  {k}: {v}')

    # ------------------------------------------------------------------ tempo bands and styles
    out('\n== per tempo band (Hard) ==')
    R['tempo_bands'] = {}; R['per_song'] = {}
    rowsb = collections.defaultdict(lambda: collections.defaultdict(list))
    for s in songs:
        c = s.charts['Hard']; P = per_song[s.scene]; rows = P['rows']; mins = s.duration / 60
        span = rows[P['first']:P['last'] + 1]
        cues = sorted({e['t'] for e in c['targets']})
        iv = np.diff(cues) / s.spb
        st = np.diff(c['strikes']) if len(c['strikes']) > 1 else np.array([])
        stats = {'bpm': s.bpm, 'enemies_per_min': len(c['targets']) / mins, 'enemies_per_charted_bar': float(np.mean([r['n'] for r in span])),
                 'busiest_bar': max(r['n'] for r in span), 'p90_bar': float(np.percentile([r['n'] for r in span], 90)),
                 'rest_bar_share': float(np.mean([r['rest'] for r in span])),
                 'half_beat_or_faster_share': float(np.mean(iv <= .56)) if len(iv) else 0, 'one_beat_share': float(np.mean(np.abs(iv - 1) < .06)),
                 'two_beat_share': float(np.mean(np.abs(iv - 2) < .06)),
                 'fastest_stream_seconds': float(np.percentile(np.diff(cues), 5)),
                 'dodges_per_min': len(c['dodges']) / mins, 'ducks_per_min': sum(d['kind'] == 'duck' for d in c['dodges']) / mins,
                 'strikes_per_min': len(c['strikes']) / mins, 'guard_share': sum(e['type'] == 'Shield' for e in c['targets']) / len(c['targets']),
                 'body_moves_per_min': (len(c['dodges']) + len(c['strikes'])) / mins,
                 'min_strike_gap_s': float(st.min()) if len(st) else None,
                 'pop_in_share': float(np.mean([e['pop'] for e in c['targets']])),
                 'first_enemy_s': cues[0], 'last_enemy_to_end_s': s.duration - cues[-1]}
        R['per_song'][s.scene] = {k: (round(v, 3) if isinstance(v, float) else v) for k, v in stats.items()}
        R['per_song'][s.scene]['style'] = 'melee' if stats['guard_share'] >= .1 else 'dodge' if stats['dodges_per_min'] >= 14 else 'shooting'
        for k, v in stats.items():
            if v is not None:
                rowsb[band(s.bpm)][k].append(v); rowsb['style:' + R['per_song'][s.scene]['style']][k].append(v)
    for name in [b[2] for b in BANDS] + ['style:melee', 'style:dodge', 'style:shooting']:
        if name not in rowsb:
            continue
        R['tempo_bands'][name] = {'songs': len(rowsb[name]['bpm']), **{k: round(float(np.median(v)), 2) for k, v in rowsb[name].items()}}
        out(f'  {name}: {R["tempo_bands"][name]}')
    out('  styles: ' + str({k: [s for s, v in R['per_song'].items() if v['style'] == k] for k in ('melee', 'dodge')}))
    extra(songs, per_song, R, out, gridclass)
    never(songs, per_song, R, out)
    consistency(songs, per_song, R, out, gridclass)
    return R, per_song


def extra(songs, per_song, R, out, gridclass):
    """Chart-centred questions: what the music does where the chart rests, re-enters, strikes and leans."""
    out('\n== rests and re-entries seen from the chart (gaps of 6 beats or more between enemy cues) ==')
    re_ = C(); ex = C(); rest = C(); re_pos = C(); gaplen = []
    for s in songs:
        c = s.charts['Hard']; ld = np.array(s.h['loud_db']); kt, ks = s.on['kick']
        cue = collections.defaultdict(list)
        for e in c['targets']:
            cue[e['t']].append(e)
        times = sorted(cue)
        dodge_t = [d['t'] for d in c['dodges']]

        def lvl(a, b):
            part = ld[max(0, int(a / .05)):max(int(a / .05) + 1, int(b / .05))]
            return float(part.mean()) if len(part) else -60.0

        def kicks(a, b):
            return int(((kt >= a + s.shift - .03) & (kt < b + s.shift - .03) & (ks >= .4)).sum())

        def kind(g):
            return ('guard' if any(e['type'] == 'Shield' for e in g) else 'heavy' if any(e['type'] == 'ChuckNorris' for e in g) else
                    'wall (3+)' if len(g) >= 3 else 'pair' if len(g) == 2 else 'single')
        for a, b in zip(times, times[1:]):
            beats = (b - a) / s.spb
            if beats < 6:
                continue
            gaplen.append(beats)
            w = 2 * s.spb
            rest['rests'] += 1
            inside = lvl(a + s.spb, b - .5 * s.spb); before = lvl(a - 4 * s.spb, a)
            rest['quieter than the 4 beats before by 3 dB or more'] += inside <= before - 3
            rest['louder by 3 dB or more'] += inside >= before + 3
            kin = kicks(a + s.spb, b - .5 * s.spb) / max(1e-9, (b - a) / s.spb - 1.5); kb = kicks(a - 4 * s.spb, a) / 4
            rest['kick thinner than half the rate before'] += kb >= .5 and kin < .5 * kb
            rest['no kick at all in the rest'] += kicks(a + s.spb, b - .5 * s.spb) == 0
            rest['neither quieter nor thinner kick'] += not (inside <= before - 3) and not (kb >= .5 and kin < .5 * kb)
            rest['holds a dodge'] += any(a < t < b for t in dodge_t)
            rest['holds 3+ dodges'] += sum(a < t < b for t in dodge_t) >= 3
            ex['exit: ' + kind(cue[a])] += 1
            ex['exit on ' + ('downbeat' if s.beat_in_bar(a) % 4 < .06 else 'beat 3' if abs(s.beat_in_bar(a) - 2) < .06 else 'other')] += 1
            # re-entry
            jump = lvl(b, b + w) - lvl(b - w, b)
            re_['re-entries'] += 1
            re_['level rises 3 dB+ at the cue'] += jump >= 3
            re_['level rises 3 dB+ within a beat after the cue'] += max(lvl(b + k * s.spb, b + k * s.spb + w) - lvl(b + k * s.spb - w, b + k * s.spb) for k in (0, .5, 1)) >= 3
            re_['level rises 3 dB+ one to four beats before the cue'] += max(lvl(b - k * s.spb, b - k * s.spb + w) - lvl(b - k * s.spb - w, b - k * s.spb) for k in (1, 2, 3, 4)) >= 3 and jump < 3
            kb2, ka2 = kicks(b - 4 * s.spb, b - .1), kicks(b - .05, b + 4 * s.spb)
            re_['kick enters at the cue (0-1 kicks in the 4 beats before, 3+ after)'] += kb2 <= 1 and ka2 >= 3
            re_['kick already running'] += kb2 >= 3
            re_['entry: ' + kind(cue[b])] += 1
            re_['entry is a pop-in'] += any(e['pop'] for e in cue[b])
            v = s.beat_in_bar(b)
            re_pos['downbeat' if v % 4 < .06 else 'beat 2' if abs(v - 1) < .06 else 'beat 3' if abs(v - 2) < .06 else 'beat 4' if abs(v - 3) < .06 else 'off beat'] += 1
            re_pos['bar %d of 4' % (s.bars[s.bar_of(b)]['in_section'] % 4 + 1)] += 1
    n = rest['rests']
    R['rests'] = {'n': n, 'beats_median': float(np.median(gaplen)), 'beats_hist': {str(k): pct(int((np.abs(np.array(gaplen) - k) < .3).sum()), n) for k in (6, 7, 8, 10, 12, 16, 24, 32)},
                  'music_pct': {k: pct(v, n) for k, v in rest.items() if k != 'rests'}, 'last_cue_before_pct': {k: pct(v, n) for k, v in ex.most_common()},
                  're_entry_pct': {k: pct(v, n) for k, v in re_.most_common() if k != 're-entries'}, 're_entry_position_pct': {k: pct(v, n) for k, v in re_pos.most_common()}}
    for k, v in R['rests'].items():
        out(f'  {k}: {v}')

    out('\n== the bar of a level jump: where its first enemy cue sits ==')
    first = C()
    for s in songs:
        P = per_song[s.scene]; c = s.charts['Hard']; times = sorted({e['t'] for e in c['targets']})
        for i in P['ev'].get('hit', []):
            if not P['first'] <= i <= P['last']:
                continue
            b = s.bars[i]; spb = 60 / b['bpm']
            near = [(t - b['time']) / spb for t in times if -1.05 <= (t - b['time']) / spb < 4]
            first['n'] += 1
            if not near:
                first['none in the bar'] += 1
            else:
                v = min(near, key=abs) if any(abs(x) < .06 for x in near) else near[0]
                first['on the downbeat' if abs(v) < .06 else 'one beat or less before it' if v < 0 else 'beat 2' if v <= 1.06 else 'beat 3' if v <= 2.06 else 'later in the bar'] += 1
    R['hit_bar_first_cue_pct'] = {k: pct(v, first['n']) for k, v in first.most_common() if k != 'n'} | {'n': first['n']}
    out('  ' + str(R['hit_bar_first_cue_pct']))

    out('\n== where in an 8-beat and a 16-beat phrase things sit (beats counted from the tempo section start) ==')
    ph = collections.defaultdict(C); ph16 = collections.defaultdict(C)
    for s in songs:
        c = s.charts['Hard']

        def pos(t, m):
            b = s.bars[s.bar_of(t)]
            return int(round((b['in_section'] * 4 + (t - b['time']) * b['bpm'] / 60) * 2) / 2 % m)
        cue = collections.defaultdict(list)
        for e in c['targets']:
            cue[e['t']].append(e)
        for t, g in cue.items():
            name = ('guard' if any(e['type'] == 'Shield' for e in g) else 'heavy' if any(e['type'] == 'ChuckNorris' for e in g) else
                    'wall' if len(g) >= 3 else 'pair' if len(g) == 2 else 'single')
            ph[name][pos(t, 8)] += 1; ph16[name][pos(t, 16)] += 1
        for d in c['dodges']:
            k = 'duck' if d['kind'] == 'duck' else 'pillar/gate'
            ph[k][pos(d['t'], 8)] += 1; ph16[k][pos(d['t'], 16)] += 1
    R['phrase_position']['beat_mod_8'] = {k: [pct(v[i], sum(v.values())) for i in range(8)] | {} if False else [pct(v[i], sum(v.values())) for i in range(8)] for k, v in ph.items()}
    R['phrase_position']['beat_mod_16'] = {k: [pct(v[i], sum(v.values())) for i in range(16)] for k, v in ph16.items()}
    for k in ph:
        out(f'  {k:12s} n={sum(ph[k].values()):5d} 8-beat {R["phrase_position"]["beat_mod_8"][k]}')
        out(f'  {"":12s}         16-beat {R["phrase_position"]["beat_mod_16"][k]}')

    out('\n== strikes against the song they are in (guards that arrive on their cue) ==')
    rows = []; tot = C(); seqs = C(); chain = C()
    for s in songs:
        c = s.charts['Hard']
        st = [e for e in c['targets'] if e['type'] == 'Shield' and e.get('strike') is not None and e['strike'] - e['t'] < .25]
        if len(st) < 8:
            continue
        P = per_song[s.scene]
        bars = {s.bar_of(e['t']) for e in st}
        basek = bases = n = 0
        for i in bars:
            b = s.bars[i]
            for k in range(4):
                a = s.accent(b['time'] + k * 60 / b['bpm']); n += 1
                basek += a in ('kick', 'both'); bases += a in ('snare', 'both')
        whole = [e for e in st if gridclass(s, e['t']) == 'beat']
        ak = sum(s.accent(e['t']) in ('kick', 'both') for e in whole); as_ = sum(s.accent(e['t']) in ('snare', 'both') for e in whole)
        an = sum(s.accent(e['t']) == 'none' for e in st)
        rows.append({'scene': s.scene, 'strikes': len(st), 'on_whole_beat_pct': pct(len(whole), len(st)), 'snare_under_strike_pct': pct(as_, len(whole)),
                     'snare_under_any_beat_of_those_bars_pct': pct(bases, n), 'kick_under_strike_pct': pct(ak, len(whole)),
                     'kick_under_any_beat_pct': pct(basek, n), 'nothing_under_strike_pct': pct(an, len(st))})
        out('  ' + str(rows[-1]))
        # what follows and precedes a strike
        ev = sorted([(e['t'], 'S') for e in st] + [(t, 'x') for t in {e['t'] for e in c['targets'] if e['type'] != 'Shield'}] +
                    [(d['t'], 'd') for d in c['dodges']])
        for (ta, a), (tb, b) in zip(ev, ev[1:]):
            if tb - ta <= 2 * s.spb + .05 and 'S' in (a, b):
                seqs[a + '>' + b] += 1
        ts = sorted(e['t'] for e in st); run = 1
        for a, b in zip(ts, ts[1:] + [1e9]):
            if b - a <= 2 * s.spb + .05:
                run += 1
            else:
                chain[min(run, 8)] += 1; run = 1
            if b < 1e9:
                tot['gaps'] += 1; g = (b - a) / s.spb
                tot['half beat'] += abs(g - .5) < .06; tot['one beat'] += abs(g - 1) < .06; tot['two beats'] += abs(g - 2) < .06
                tot['under 0.3 s'] += b - a < .3; tot['under 0.4 s'] += b - a < .4
    R['strikes'] = {'per_song': rows, 'neighbours_within_two_beats': dict(seqs), 'chain_lengths': {str(k): v for k, v in sorted(chain.items())},
                    'gap_pct': {k: pct(v, tot['gaps']) for k, v in tot.items() if k != 'gaps'}, 'n_gaps': tot['gaps']}
    out('  neighbours within two beats (S strike, x shot cue, d dodge): ' + str(dict(seqs)))
    out('  chain lengths: ' + str(dict(sorted(chain.items()))) + '   gaps: ' + str(R['strikes']['gap_pct']))

    out('\n== events in the melee levels only (guard share 10%+) ==')
    melee = [s for s in songs if R['per_song'][s.scene]['style'] == 'melee']
    tb = collections.defaultdict(C)
    for s in melee:
        P = per_song[s.scene]
        for i in range(P['first'], P['last'] + 1):
            b = s.bars[i]; r = P['rows'][i]
            names = ['all bars'] + [n for n in ('hit', 'fill', 'kick_out', 'kick_back', 'drop_out', 'quiet') if n in b['notes']]
            names += [n for n in ('half_time', 'double_time', 'pre_drop', 'drop', 'top_decile') if i in P['ev'].get(n, [])]
            for n in names:
                tb[n]['n'] += 1; tb[n]['strike'] += r['strikes'] > 0; tb[n]['strikes'] += r['strikes']; tb[n]['dodge'] += r['dodges'] > 0
    R['melee_levels'] = {'songs': [s.scene for s in melee], 'bars_with_a_strike_pct': {k: {'n': v['n'], 'pct': pct(v['strike'], v['n']), 'strikes_per_bar': round(v['strikes'] / v['n'], 2)} for k, v in tb.items()}}
    out('  ' + str(R['melee_levels']))

    out('\n== leans: Left and Right pillars only (the two that sit against the centre line) ==')
    g = collections.defaultdict(list); tight = C()
    for s in songs:
        ob = sorted((o['t'], o['place']) for o in s.charts['Hard']['obstacles'] if o['type'] == 'Sidestep')
        by = collections.defaultdict(set)
        for t, p in ob:
            by[t].add(p)
        single = [(t, next(iter(p))) for t, p in sorted(by.items()) if len(p) == 1 and next(iter(p)) in ('Left', 'Right')]
        for (ta, a), (tb_, b) in zip(single, single[1:]):
            if tb_ - ta <= 4 * s.spb + .05 and not any(ta < t < tb_ for t in by):
                g['opposite' if a != b else 'same'].append((tb_ - ta, (tb_ - ta) / s.spb, s.scene))
                if a != b:
                    g['opposite, ' + band(s.bpm) + ' BPM'].append((tb_ - ta, (tb_ - ta) / s.spb, s.scene))
    R['leans_left_right_only'] = {}
    for k, v in g.items():
        sec = np.array([a for a, _, _ in v]); bt = np.array([b for _, b, _ in v])
        R['leans_left_right_only'][k] = {'n': len(v), 'songs': len({x for _, _, x in v}), 'seconds_p5_p25_p50': [round(float(np.percentile(sec, q)), 2) for q in (5, 25, 50)],
                                         'min_seconds': round(float(sec.min()), 2),
                                         'under_0.5_s_pct': pct(int((sec < .5).sum()), len(sec)), 'under_0.8_s_pct': pct(int((sec < .8).sum()), len(sec)),
                                         'beats_hist': {str(b): pct(int((np.abs(bt - b) < .06).sum()), len(bt)) for b in (.5, 1, 2, 3, 4)}}
        out(f'  {k}: {R["leans_left_right_only"][k]}')


def show(song, P):
    rows = P['rows']
    print(f'{song.scene}: {song.bpm:g} BPM, {song.duration:.1f} s, kick lands {song.h["kick_lands_ms"]} ms after the grid')
    print('bar   time  level  1...2...3...4...  music notes                | chart (Hard)')
    for i, (b, r) in enumerate(zip(song.bars, rows)):
        items = []
        for e in r['items']['targets']:
            items.append((e['t'], {'Normal': 'n', 'Tough': 't', 'ChuckNorris': 'H', 'Shield': 'G', 'Mounted Enemy': 'm', 'FlyingBomb': 'b'}.get(e['type'], 'u')
                          + ('*' if e['pop'] else '') + {'Near': 'N', 'Middle': '', 'Far': 'F'}[e['dist']] + f'{e["col"]:+d}' + ('^' * max(0, e['row']))))
        for d in r['items']['dodges']:
            items.append((d['t'], {'duck': '_', 'gate': '|G', 'pillar': '|'}[d['kind']] + (d['lean'] or '') if d['kind'] == 'pillar' else {'duck': '_', 'gate': '|G'}[d['kind']]))
        cells = collections.defaultdict(list)
        for t, tok in sorted(items):
            cells[round((t - b['time']) * b['bpm'] / 60 * 2) / 2].append(tok)
        text = ' '.join(f'{k:g}:{"&".join(v)}' for k, v in sorted(cells.items()))
        print(f'{i + 1:3d} {b["time"]:6.1f} {b["level"]:6.1f}  {b["pattern"]:16s}  {", ".join(b["notes"]):26s} | {text}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('heard'); ap.add_argument('charts')
    ap.add_argument('--rules', type=Path); ap.add_argument('--song')
    a = ap.parse_args()
    songs = load_all(a.heard, a.charts)
    if a.song:
        s = next(x for x in songs if x.scene == a.song)
        rows = s.per_bar('Hard')
        show(s, {'rows': rows}); return
    R, _ = run(songs)
    if a.rules:
        doc = {'about': 'Measured from the built-in Pistol Whip 1.6.0.2 Hard charts against their own decoded music. '
                        'Produced by tools/official_study/measure.py; see docs/music_to_chart.md for definitions and caveats.',
               'songs_with_audio': R['songs']['with_audio'],
               'definitions': {
                   'level': 'bar RMS in dB relative to the 95th percentile of 50 ms RMS frames of the song (0 dB is about as loud as it gets)',
                   'hit': 'bar at least 3.5 dB louder than the bar before', 'big_hit': 'at least 6 dB louder',
                   'drop': 'a hit whose own level is -6 dB or higher', 'pre_drop': 'the bar before a drop',
                   'drop_out': 'bar at least 4 dB quieter than the bar before', 'quiet': 'bar level under -14 dB',
                   'kick_out': '3+ kick steps in the previous bar and 0-1 in this one', 'kick_back': 'the reverse',
                   'drums_stop': '3+ drum steps in the previous bar and none in this one',
                   'fill': '3+ snare steps in the second half of the bar and more than in the first half',
                   'half_time': 'loud bar (-8 dB+) with at most half the song\'s median drum steps per loud bar',
                   'double_time': 'loud bar with at least 1.5x the median drum steps and 10+ of 16',
                   'rest': 'bar with no enemy cue', 'empty': 'bar with no enemy, obstacle or strike',
                   'strike': 'a Shield enemy whose run ends a metre in front of the player on its cue',
                   'pop-in': 'enemy on a BeatSpawn_ sequence: its cue is the moment it appears', 'runner': 'any other enemy: its cue is its arrival',
                   'wall': 'three or more enemies on one cue', 'dodge': 'a moment with one or more obstacles (pillar, gate or duck bar)'},
               'rules': decision_rules(R), 'tempo_bands': R['tempo_bands'], 'limits': R['limits'], 'measurements': R}
        a.rules.write_text(json.dumps(doc, indent=1))



def never(songs, per_song, R, out):
    """Limits no built-in Hard chart crosses (or crosses only a handful of times)."""
    out('\n== limits ==')
    N = {}
    last = [(s.duration - max(e['t'] for e in s.charts['Hard']['targets']), s.scene) for s in songs]
    first = [(min(e['t'] for e in s.charts['Hard']['targets']), s.scene) for s in songs]
    N['shortest_gap_last_enemy_to_end_s'] = [round(min(last)[0], 2), min(last)[1]]
    N['earliest_first_enemy_s'] = [round(min(first)[0], 2), min(first)[1]]
    fs = [(s.charts['Hard']['strikes'][0], s.scene) for s in songs if s.charts['Hard']['strikes']]
    N['earliest_strike_s'] = [round(min(fs)[0], 2), min(fs)[1]]
    fd = [(s.charts['Hard']['dodges'][0]['t'], s.scene) for s in songs if s.charts['Hard']['dodges']]
    N['earliest_dodge_s'] = [round(min(fd)[0], 2), min(fd)[1]]
    runs = []; maxbar = []; maxdodge = []; quiet_strike = quiet_bars = stop_duck = stop_bars = 0
    cue4 = C(); fast = C()
    for s in songs:
        P = per_song[s.scene]; rows = P['rows']; run = best = 0
        for i in range(P['first'], P['last'] + 1):
            run = 0 if rows[i]['rest'] else run + 1; best = max(best, run)
            quiet_bars += 'quiet' in s.bars[i]['notes']; quiet_strike += 'quiet' in s.bars[i]['notes'] and rows[i]['strikes'] > 0
            stop_bars += 'drums_stop' in s.bars[i]['notes']; stop_duck += 'drums_stop' in s.bars[i]['notes'] and rows[i]['duck'] > 0
        runs.append(best * 4 * s.spb); maxbar.append(max(r['n'] for r in rows)); maxdodge.append(max(r['dodges'] for r in rows))
        cue = collections.defaultdict(int)
        for e in s.charts['Hard']['targets']:
            cue[e['t']] += 1
        times = sorted(cue)
        for a, b in zip(times, times[1:]):
            fast['gaps'] += 1; fast['under 0.15 s'] += b - a < .15; fast['under 0.2 s'] += b - a < .2; fast['under 0.25 s'] += b - a < .25
        for t, n in cue.items():
            cue4['cues'] += 1; cue4['4 or more enemies'] += n >= 4; cue4['6 or more enemies'] += n >= 6
    N['longest_stretch_without_a_rest_bar_s'] = {'median': round(float(np.median(runs)), 1), 'p90': round(float(np.percentile(runs, 90)), 1), 'max': round(max(runs), 1)}
    N['most_enemies_in_one_bar'] = {'median': float(np.median(maxbar)), 'max': int(max(maxbar))}
    N['most_dodge_cues_in_one_bar'] = {'median': float(np.median(maxdodge)), 'max': int(max(maxdodge))}
    N['strikes_in_quiet_bars'] = [quiet_strike, quiet_bars]; N['ducks_in_drums_stop_bars'] = [stop_duck, stop_bars]
    N['cue_gap_pct'] = {k: pct(v, fast['gaps']) for k, v in fast.items() if k != 'gaps'}
    N['cue_size_pct'] = {k: pct(v, cue4['cues']) for k, v in cue4.items() if k != 'cues'}
    R['limits'] = N
    for k, v in N.items():
        out(f'  {k}: {v}')


def consistency(songs, per_song, R, out, gridclass):
    """How many songs each pooled finding holds in on its own (songs with 3+ cases of the event)."""
    out('\n== song by song: in how many songs does each finding hold ==')
    K = {}

    def bar_rule(name, event, feature, where=0, need=3):
        yes = n = 0
        for s in songs:
            P = per_song[s.scene]; F = P['F']
            idx = [i + where for i in P['ev'].get(event, []) if P['first'] <= i <= P['last'] and 0 <= i + where < len(F)]
            if len(idx) < need:
                continue
            base = np.mean([F[i][feature] for i in range(P['first'], P['last'] + 1)])
            n += 1; yes += np.mean([F[i][feature] for i in idx]) > base
        K[name] = [int(yes), n]
    bar_rule('pre-drop bar rests more than the song does', 'pre_drop', 'rest')
    bar_rule('bar before any level jump rests more', 'hit', 'rest', -1)
    bar_rule('drop bar holds a wall more often', 'drop', 'wall')
    bar_rule('drop bar holds a heavy more often', 'drop', 'heavy')
    bar_rule('drop-out bar rests more', 'drop_out', 'rest')
    bar_rule('kick-out bar rests more', 'kick_out', 'rest')
    bar_rule('kick-back bar holds a wall more often', 'kick_back', 'wall')
    bar_rule('kick-back bar holds a heavy more often', 'kick_back', 'heavy')
    bar_rule('fill bar holds a dodge more often', 'fill', 'dodge', need=8)
    bar_rule('top-decile bar rests less', 'top_decile', 'rest')
    K['top-decile bar rests less'][0] = K['top-decile bar rests less'][1] - K['top-decile bar rests less'][0]
    w = h = dk = pop = off = nw = nh = nd = npop = noff = 0
    for s in songs:
        c = s.charts['Hard']
        cue = collections.defaultdict(list)
        for e in c['targets']:
            cue[e['t']].append(e)

        def pos8(t):
            b = s.bars[s.bar_of(t)]
            return int(round((b['in_section'] * 4 + (t - b['time']) * b['bpm'] / 60) * 2) / 2 % 8)
        walls = [t for t, g in cue.items() if len(g) >= 3]
        heav = [t for t, g in cue.items() if any(e['type'] == 'ChuckNorris' for e in g)]
        if len(walls) >= 6:
            nw += 1; w += np.mean([pos8(t) in (0, 4) for t in walls]) > .25
        if len(heav) >= 6:
            nh += 1; h += np.mean([pos8(t) in (0, 4) for t in heav]) > .25
        du = [d for d in c['dodges'] if d['kind'] == 'duck']
        if len(du) >= 6:
            nd += 1; dk += np.mean([s.bars[s.bar_of(d['t'])]['in_section'] % 4 == 0 for d in du]) > .25
        p = [e for e in c['targets'] if e['pop'] and e['type'] != 'Shield']; r = [e for e in c['targets'] if not e['pop'] and e['type'] != 'Shield']
        if len(p) >= 20 and len(r) >= 20:
            npop += 1
            pop += np.mean([s.accent(e['t'] + s.spb) not in ('none', 'tune') for e in p]) > np.mean([s.accent(e['t']) not in ('none', 'tune') for e in p])
        if 'Easy' in s.charts:
            et = np.array(sorted({e['t'] for e in s.charts['Easy']['targets']}))
            on = [np.min(np.abs(et - t)) < .03 for t in cue if gridclass(s, t) == 'beat']; of = [np.min(np.abs(et - t)) < .03 for t in cue if gridclass(s, t) != 'beat']
            if len(of) >= 10:
                noff += 1; off += np.mean(of) < np.mean(on)
    K['walls sit on beat 1 or 5 of 8 more than chance'] = [int(w), nw]
    K['heavies sit on beat 1 or 5 of 8 more than chance'] = [int(h), nh]
    K['ducks sit in bar 1 of 4 more than chance'] = [int(dk), nd]
    K['a drum hit is likelier one beat after a pop-in appears than when it appears'] = [int(pop), npop]
    K['Easy drops off-beat cues more than on-beat cues'] = [int(off), noff]
    K['density follows level (Spearman 0.2+)'] = [len(songs) - len(R['density']['spearman_level_vs_4bar_density']['songs_below_0.2']), len(songs)]
    R['songs_where_it_holds'] = K
    for k, v in K.items():
        out(f'  {v[0]:2d} of {v[1]:2d} songs: {k}')


def decision_rules(R):
    """The measurements restated as when/then records an auto-charter can read."""
    E, B = R['events'], R['baseline']
    rules = []

    def add(when, then, p, n, baseline=None, otherwise=None, kind='measured'):
        rules.append({'when': when, 'then': then, 'probability_pct': p, 'n': n, 'baseline_pct': baseline, 'otherwise': otherwise, 'kind': kind})
    add('bar level under -18 dB of the song\'s loud level', 'no enemy in the bar', R['density']['by_level'][0]['rest_pct'], R['density']['by_level'][0]['bars'], B['rest'])
    add('bar before a level jump of 6 dB or more', 'no enemy in the bar', E['big_hit']['prev']['rest'], E['big_hit']['bars'], B['rest'], 'a dodge-only bar or thin shooting')
    add('bar before a jump of 3.5 dB+ into a loud bar (pre-drop)', 'no enemy in the bar', E['pre_drop']['here']['rest'], E['pre_drop']['bars'], B['rest'])
    add('pre-drop bar', 'dodges only or dodges with enemies', E['pre_drop']['here']['dodge'], E['pre_drop']['bars'], B['dodge'])
    add('drop bar (level jump into a loud bar)', 'a wall of 3+ somewhere in the bar', E['drop']['here']['wall'], E['drop']['bars'], B['wall'])
    add('drop bar', 'a heavy somewhere in the bar', E['drop']['here']['heavy'], E['drop']['bars'], B['heavy'])
    add('bar of a level jump', 'first enemy cue exactly on the downbeat', R['hit_bar_first_cue_pct'].get('on the downbeat'), R['hit_bar_first_cue_pct']['n'], None, 'beat 2 or 3, or no enemy in the bar')
    add('level falls 4 dB+ (drop out)', 'no enemy in the bar', E['drop_out']['here']['rest'], E['drop_out']['bars'], B['rest'], 'shooting continues at about 0.4x density')
    add('kick drops out', 'no enemy in the bar', E['kick_out']['here']['rest'], E['kick_out']['bars'], B['rest'], 'shooting continues at about 0.6x density')
    add('kick returns', 'wall of 3+ in the bar', E['kick_back']['here']['wall'], E['kick_back']['bars'], B['wall'])
    add('kick returns', 'previous bar had no enemy', E['kick_back']['prev']['rest'], E['kick_back']['bars'], B['rest'])
    add('drums stop dead', 'no enemy in the bar', E['drums_stop']['here']['rest'], E['drums_stop']['bars'], B['rest'])
    add('fill bar', 'a strike in the bar', E['fill']['here']['strike'], E['fill']['bars'], B['strike'], 'no measurable response to fills')
    add('loudest bar of the song', 'a heavy in the bar', E['loudest']['here']['heavy'], E['loudest']['bars'], B['heavy'])
    add('quiet bar (under -14 dB) inside the chart', 'a strike in the bar', E['quiet']['here']['strike'], E['quiet']['bars'], B['strike'])
    add('quiet bar inside the chart', 'pop-in enemies', E['quiet']['here']['pop'], E['quiet']['bars'], B['pop'])
    add('a rest of 6+ beats in the chart', 'the music neither got 3 dB quieter nor lost its kick', R['rests']['music_pct']['neither quieter nor thinner kick'], R['rests']['n'], None,
        'rests are phrasing, not only an answer to a quiet passage')
    add('placing a pop-in enemy', 'cue (the moment it appears) on a drum hit', R['accents']['pop-in cue']['any_drum_pct'], R['accents']['pop-in cue']['n'], R['accents']['all whole beats']['any_drum_pct'])
    add('placing a pop-in enemy', 'drum hit one beat after it appears', R['accents']['pop-in cue + 1 beat']['any_drum_pct'], R['accents']['pop-in cue + 1 beat']['n'], R['accents']['all whole beats']['any_drum_pct'])
    add('placing a running enemy', 'cue (arrival) on a drum hit', R['accents']['runner cue']['any_drum_pct'], R['accents']['runner cue']['n'], R['accents']['all whole beats']['any_drum_pct'])
    add('placing a strike', 'on a drum hit', R['accents']['strike (guard arrives on its cue)']['any_drum_pct'], R['accents']['strike (guard arrives on its cue)']['n'], R['accents']['all whole beats']['any_drum_pct'])
    add('placing a dodge', 'no enemy cue on the same moment', round(100 - R['dodges']['sharing_pct_of_dodge_cues']['enemy cue on the same moment'], 1), R['dodges']['n_dodge_cues'])
    add('placing a wall of 3+', 'beat 1 or 5 of an 8-beat phrase', round(R['phrase_position']['beat_mod_8']['wall'][0] + R['phrase_position']['beat_mod_8']['wall'][4], 1), None, 25.0)
    add('placing a heavy', 'beat 1 or 5 of an 8-beat phrase', round(R['phrase_position']['beat_mod_8']['heavy'][0] + R['phrase_position']['beat_mod_8']['heavy'][4], 1), None, 25.0)
    add('opposite leans (Left then Right pillar)', 'one or two beats apart, never under 0.46 s', round(R['leans_left_right_only']['opposite']['beats_hist']['1'] + R['leans_left_right_only']['opposite']['beats_hist']['2'], 1),
        R['leans_left_right_only']['opposite']['n'])
    return rules


if __name__ == '__main__':
    main()
