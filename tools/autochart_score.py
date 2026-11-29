"""Score gunkata.autochart against the built-in Hard charts, without a headset.

For every built-in song that was heard by tools/official_study/listen_official.py, this
drafts a chart from the song's accent map alone and lays it beside the game's own Hard
chart on the statistics that can be measured at a desk. A metronome baseline (one enemy
every so many beats at the same rate, random columns, nothing else) is scored the same
way, so the numbers have a floor to stand on.

    python3 tools/autochart_score.py HEARD_DIR CHARTS_DIR
    python3 tools/autochart_score.py HEARD_DIR CHARTS_DIR --style auto --seed 2 --song Akuma --blocks

HEARD_DIR is the output of listen_official.py; CHARTS_DIR holds the decoded
<Scene>_Hard.json files. Nothing from the game is read from, or written to, the repository.

What is compared, per song:
  bars      enemies per bar: correlation and mean absolute error; share of bars with no
            enemy; precision and recall on WHICH bars are empty
  rates     enemies, shots, strikes, obstacles, ducks, walls and heavies per minute
  strikes   share of enemies that are guards; share of strikes with a drum under them
  leans     beats between leans to opposite sides (median) and the closest pair in seconds
  phrase    share of walls and heavies on beat 1 or 5 of the eight-beat phrase
  raised    share of enemies above the floor
  loudness  enemies per bar in each of the seven loudness bands (mean absolute gap)

The resemblance figure is the mean of sub-scores between 0 and 1 (see `resemblance`).
It measures likeness to the built-in chart for the same music. It does not measure fun.

A draft's pop-in is counted on the beat it is written on (the beat it is shot on, which
is this project's convention); a built-in pop-in is counted on its cue.
"""
import argparse
import json
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools' / 'official_study'))
from study import Song  # noqa: E402
from gunkata.autochart import draft_chart  # noqa: E402

LEVELS = [(-99, -18), (-18, -14), (-14, -10), (-10, -7), (-7, -4), (-4, -2), (-2, 99)]
SKIP = ('EnemyTestBed', 'HeathTest', 'QuickGame', 'Tutorial')


def accents_from_heard(h):
    """The dict tools.listen.accent_map would give, from a listen_official.py result.

    A built-in chart can restart its bar count part-way (Koreographer tempo sections); the
    restarts become `drift` steps, which Chart and the accent map both understand.
    """
    bpm = h['sections'][-1][1]
    unit = 60 / bpm
    offset = h['bars'][0]['time']
    onsets = {k: (np.array([t for t, _ in v]), np.array([s for _, s in v])) for k, v in h['onsets'].items()}
    window = min(.045, unit / 4 * .45)

    def near(kind, t):
        ts, ss = onsets[kind]
        lo, hi = np.searchsorted(ts, [t - window, t + window])
        return round(float(ss[lo:hi].max()), 2) if hi > lo else 0.0

    bars, grid, drift = [], [], []
    beat, shift_now = 0.0, 0.0
    prev = None
    for bar in h['bars']:
        steps = len(bar['pattern'])
        shift = bar['time'] - (offset + beat * unit)
        if abs(shift - shift_now) > 2e-3:
            drift += [(beat - 1e-3, shift_now), (beat, shift)] if drift or abs(shift_now) > 0 else [(0.0, 0.0), (beat - 1e-3, 0.0), (beat, shift)]
            shift_now = shift
        for k in range(steps):
            t = bar['time'] + k * unit / 4
            grid.append({'beat': beat + k / 4, 'time': round(t, 4), 'kick': near('kick', t), 'snare': near('snare', t),
                         'tune': near('tune', t)})
        if not bar['partial'] and steps == 16:
            notes = []
            if 'fill' in bar['notes']:
                notes.append('fill')
            if 'quiet' in bar['notes']:
                notes.append('quiet')
            if prev is not None:
                if 'kick_out' in bar['notes']:
                    notes.append('kick out')
                if 'kick_back' in bar['notes']:
                    notes.append('KICK BACK')
                if 'drums_stop' in bar['notes']:
                    notes.append('drums stop')
                jump = bar['level'] - prev['level']
                if jump >= 3.5:
                    notes.append(f'HIT (+{jump:.0f} dB)')
                if jump <= -4:
                    notes.append(f'drop out (-{-jump:.0f} dB)')
            bars.append({'bar': bar['bar'] + 1, 'beat': beat, 'time': bar['time'], 'pattern': bar['pattern'],
                         'kicks': bar['kicks'], 'snares': bar['snares'], 'level': bar['level'], 'notes': notes,
                         'heard_index': bar['bar']})
        prev = bar
        beat += steps / 4
    return {'bpm': bpm, 'offset': offset, 'drift': [list(d) for d in drift], 'duration': h['duration'],
            'separated': False, 'bars': bars, 'grid': grid}


# -- one form for the built-in chart, the draft and the baseline -----------------------
def official_events(song):
    c = song.charts['Hard']
    kinds = {'Normal': 'n', 'Tough': 't', 'ChuckNorris': 'c', 'Shield': 's'}
    enemies = [{'t': e['t'], 'k': kinds.get(e['type'], 'o'), 'row': e['row'], 'group': e['group'],
                'arrives': e.get('strike') is not None and abs(e['strike'] - e['t']) < .05} for e in c['targets']]
    return {'enemies': enemies, 'dodges': c['dodges']}


def chart_events(chart):
    times = {}
    for t, kind, col, row, name in chart.hits:
        times.setdefault(round(t, 4), []).append(kind)
    enemies = [{'t': t, 'k': kind if kind in 'ntcs' else 'o', 'row': row, 'group': len(times[round(t, 4)]),
                'arrives': kind == 's'} for t, kind, col, row, name in sorted(chart.hits)]
    dodges = []
    for seconds in sorted(chart.rows):
        row = chart.rows[seconds]
        here = [*row['obstacles'], *row.get('dynamic', ())]
        if not here:
            continue
        places = {o.get('placement') for o in here if o['type'] == 'Sidestep'}
        left = bool(places & {'Left', 'FarLeft', 'EvenMoreLeft'})
        right = bool(places & {'Right', 'FarRight', 'EvenMoreRight'})
        kind = 'duck' if any(o['type'] != 'Sidestep' for o in here) else 'gate' if left and right else 'pillar'
        lean = None if kind != 'pillar' else 'R' if left else 'L' if right else 'C'
        dodges.append({'t': seconds, 'kind': kind, 'lean': lean})
    return {'enemies': enemies, 'dodges': dodges}


def baseline_events(song, rate, seed):
    """One Normal every so many beats at `rate` a minute, random columns, no obstacles, no rests."""
    rng = random.Random(f'baseline:{seed}:{song.scene}')
    every = max(1, round(song.bpm / rate))
    enemies = []
    for bar in song.bars:
        if bar['partial']:
            continue
        for beat in range(4):
            t = bar['time'] + beat * song.spb
            if (bar['in_section'] * 4 + beat) % every == 0 and 4 <= t < song.duration - 6:
                rng.randint(-2, 2)
                enemies.append({'t': t, 'k': 'n', 'row': 0, 'group': 1, 'arrives': False})
    return {'enemies': enemies, 'dodges': []}


# -- measuring ------------------------------------------------------------------------
def measure(song, events):
    full = [i for i, b in enumerate(song.bars) if not b['partial']]
    index = {i: k for k, i in enumerate(full)}
    counts = np.zeros(len(full))
    for e in events['enemies']:
        i = song.bar_of(e['t'])
        if i in index:
            counts[index[i]] += 1
    minutes = song.duration / 60
    enemies = events['enemies']
    guards = [e for e in enemies if e['k'] == 's']
    strikes = [e for e in guards if e['arrives']]

    def drum(t):
        return max(song.near('kick', t, .06), song.near('snare', t, .06)) >= .4

    def phrase_beat(t):
        bar = song.bars[song.bar_of(t)]
        x = (t - bar['time']) * bar['bpm'] / 60
        return None if abs(x - round(x)) > .08 else (bar['in_section'] % 2) * 4 + int(round(x)) % 4

    cues = {}
    for e in enemies:
        cues.setdefault(round(e['t'], 3), []).append(e)
    walls = [t for t, group in cues.items() if len(group) >= 3]
    heavies = [t for t, group in cues.items() if any(e['k'] == 'c' for e in group)]

    def on_1_or_5(times):
        return float(np.mean([phrase_beat(t) in (0, 4) for t in times])) if times else None

    leans = [(d['t'], d['lean']) for d in events['dodges'] if d['lean'] in ('L', 'R')]
    opposite = [(b[0] - a[0]) for a, b in zip(leans, leans[1:]) if a[1] != b[1] and b[0] - a[0] < 4 * song.spb + .01]
    levels = np.array([song.bars[i]['level'] for i in full])
    bands = [float(counts[(levels >= lo) & (levels < hi)].mean()) if ((levels >= lo) & (levels < hi)).any() else None
             for lo, hi in LEVELS]
    return {
        'counts': counts, 'rest': counts == 0, 'levels': levels,
        'enemies_pm': len(enemies) / minutes, 'shots_pm': (len(enemies) - len(guards)) / minutes,
        'rest_share': float((counts == 0).mean()),
        'strike_share': len(guards) / max(1, len(enemies)), 'strikes_pm': len(guards) / minutes,
        'strike_on_drum': float(np.mean([drum(e['t']) for e in strikes])) if strikes else None,
        'obstacles': len(events['dodges']), 'dodges_pm': len(events['dodges']) / minutes,
        'ducks_pm': sum(d['kind'] == 'duck' for d in events['dodges']) / minutes,
        'lean_gap_beats': float(np.median(opposite) / song.spb) if opposite else None,
        'lean_closest_s': float(min(opposite)) if opposite else None,
        'walls_pm': len(walls) / minutes, 'heavies_pm': len(heavies) / minutes,
        'wall_on_1_or_5': on_1_or_5(walls), 'heavy_on_1_or_5': on_1_or_5(heavies),
        'raised_share': float(np.mean([e['row'] > 0 for e in enemies if e['k'] != 's'] or [0])),
        'bands': bands,
    }


def ratio(a, b):
    if not a and not b:
        return 1.0
    return min(a, b) / max(a, b) if max(a, b) > 0 else 1.0


def resemblance(o, d):
    """Sub-scores between 0 and 1 for a chart `d` against the built-in chart `o`, and their mean."""
    both = float(np.corrcoef(o['counts'], d['counts'])[0, 1]) if o['counts'].std() and d['counts'].std() else 0.0
    mae = float(np.abs(o['counts'] - d['counts']).mean())
    hit = int((o['rest'] & d['rest']).sum())
    precision = hit / int(d['rest'].sum()) if d['rest'].any() else 0.0
    recall = hit / int(o['rest'].sum()) if o['rest'].any() else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    gaps = [abs(a - b) for a, b in zip(o['bands'], d['bands']) if a is not None and b is not None]
    weights = [((o['levels'] >= lo) & (o['levels'] < hi)).sum() for (lo, hi), a in zip(LEVELS, o['bands']) if a is not None]
    band_gap = float(np.average(gaps, weights=weights)) if gaps else 0.0
    mean = float(o['counts'].mean()) or 1.0
    parts = {
        'bar correlation': max(0.0, both),
        'bar error': max(0.0, 1 - mae / (2 * mean)),
        'which bars rest (F1)': f1,
        'rest share': max(0.0, 1 - abs(o['rest_share'] - d['rest_share']) / .3),
        'loudness bands': max(0.0, 1 - band_gap / mean),
        'shots per minute': ratio(o['shots_pm'], d['shots_pm']),
        'strike share': max(0.0, 1 - abs(o['strike_share'] - d['strike_share']) / .15),
        'obstacles': ratio(o['dodges_pm'] + 2, d['dodges_pm'] + 2),
        'walls per minute': ratio(o['walls_pm'] + .5, d['walls_pm'] + .5),
        'heavies per minute': ratio(o['heavies_pm'] + .5, d['heavies_pm'] + .5),
        'raised share': max(0.0, 1 - abs(o['raised_share'] - d['raised_share']) / .3),
    }
    detail = {'r': both, 'mae': mae, 'precision': precision, 'recall': recall, 'f1': f1, 'band_gap': band_gap}
    return float(np.mean(list(parts.values()))), parts, detail


def show(value, digits=1):
    return '   -' if value is None else f'{value:.{digits}f}'


def block(scene, song, rows):
    """A table for one song: the built-in chart, the draft and the baseline side by side."""
    o = rows['official']
    lines = [f'{scene}  ({song.bpm:g} BPM, {song.duration:.0f} s, {len(o["counts"])} bars)',
             f'  {"":28}{"built-in":>9}{"draft":>9}{"baseline":>9}']

    def line(label, key, digits=1, scale=1):
        cells = [show(None if rows[w][key] is None else rows[w][key] * scale, digits) for w in ('official', 'draft', 'baseline')]
        lines.append(f'  {label:28}' + ''.join(f'{c:>9}' for c in cells))
    line('enemies per minute', 'enemies_pm')
    line('shots per minute', 'shots_pm')
    line('rest bars %', 'rest_share', 0, 100)
    line('guards % of enemies', 'strike_share', 1, 100)
    line('strikes on a drum %', 'strike_on_drum', 0, 100)
    line('obstacle cues', 'obstacles', 0)
    line('ducks per minute', 'ducks_pm')
    line('opposite leans, beats apart', 'lean_gap_beats')
    line('closest opposite leans, s', 'lean_closest_s', 2)
    line('walls per minute', 'walls_pm')
    line('walls on beat 1 or 5 %', 'wall_on_1_or_5', 0, 100)
    line('heavies per minute', 'heavies_pm')
    line('heavies on beat 1 or 5 %', 'heavy_on_1_or_5', 0, 100)
    line('raised %', 'raised_share', 0, 100)
    for k, (lo, hi) in enumerate(LEVELS):
        name = f'per bar, {"under -18" if lo < -50 else "above -2" if hi > 50 else f"{lo} to {hi}"} dB'
        cells = [show(rows[w]['bands'][k], 2) for w in ('official', 'draft', 'baseline')]
        lines.append(f'  {name:28}' + ''.join(f'{c:>9}' for c in cells))
    for who in ('draft', 'baseline'):
        score, parts, d = rows[who + '_score']
        lines.append(f'  {who}: bar r {d["r"]:+.2f}, error {d["mae"]:.2f} a bar; empty bars precision {d["precision"]:.2f} '
                     f'recall {d["recall"]:.2f}; resemblance {score * 100:.0f}')
    return '\n'.join(lines)


def pick_style(o):
    return 'melee' if o['strike_share'] >= .10 else 'cardio' if o['dodges_pm'] >= 14 else 'gun'


def score_song(heard_path, charts, style='balanced', seed=0, drumless='footwork', ceiling=1):
    song = Song(heard_path, charts)
    official = measure(song, official_events(song))
    accents = accents_from_heard(song.h)
    used = pick_style(official) if style == 'auto' else style
    chart = draft_chart(accents, seed=seed, style=used, drumless=drumless, ceiling=ceiling)
    problems = chart.report()[1]
    draft = measure(song, chart_events(chart))
    base = measure(song, baseline_events(song, official['enemies_pm'] if official['enemies_pm'] > 10 else 63, seed))
    rows = {'official': official, 'draft': draft, 'baseline': base, 'style': used, 'problems': len(problems),
            'draft_score': resemblance(official, draft), 'baseline_score': resemblance(official, base)}
    return song, rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('heard', type=Path, help='folder of listen_official.py results')
    ap.add_argument('charts', type=Path, help='folder of decoded <Scene>_Hard.json charts')
    ap.add_argument('--style', default='balanced', help="balanced, melee, gun, cardio, or auto (taken from the built-in chart)")
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--seeds', type=int, default=1, help='average the summary over this many seeds')
    ap.add_argument('--drumless', default='footwork', choices=('footwork', 'sparse'))
    ap.add_argument('--ceiling', type=int, default=1)
    ap.add_argument('--song', action='append', help='only these scenes')
    ap.add_argument('--blocks', action='store_true', help='print the full table for every song, not one line each')
    ap.add_argument('--json', type=Path, help='also save every number here')
    a = ap.parse_args()
    paths = [p for p in sorted(a.heard.glob('*.json')) if not p.stem.startswith(SKIP)
             and (not a.song or p.stem in a.song) and (a.charts / f'{p.stem}_Hard.json').exists()]
    if not paths:
        sys.exit('No heard songs with a matching Hard chart were found.')
    done, failed = [], []
    head = (f'{"song":22}{"bpm":>4} {"style":8}{"r":>6}{"err":>5}{"rest% o/d":>10}{"P":>5}{"R":>5}{"epm o/d":>9}'
            f'{"guard% o/d":>11}{"obst o/d":>9}{"wall/m":>8}{"heavy/m":>8}{"raised%":>8}{"score":>6}{"base":>5}')
    if not a.blocks:
        print(head)
    for path in paths:
        try:
            song, rows = score_song(path, a.charts, a.style, a.seed, a.drumless, a.ceiling)
            more = [score_song(path, a.charts, a.style, a.seed + k, a.drumless, a.ceiling) for k in range(1, a.seeds)]
        except Exception as error:                      # a song the drafter cannot handle is a result, not a crash
            failed.append((path.stem, repr(error)))
            continue
        done.append((song, rows))
        done.extend(more)
        o, d = rows['official'], rows['draft']
        score, _, det = rows['draft_score']
        if a.blocks:
            print(block(song.scene, song, rows) + '\n')
        else:
            print(f'{song.scene[:21]:22}{song.bpm:4.0f} {rows["style"]:8}{det["r"]:+6.2f}{det["mae"]:5.2f}'
                  f'{o["rest_share"] * 100:5.0f}/{d["rest_share"] * 100:<4.0f}{det["precision"]:5.2f}{det["recall"]:5.2f}'
                  f'{o["enemies_pm"]:5.0f}/{d["enemies_pm"]:<3.0f}{o["strike_share"] * 100:6.0f}/{d["strike_share"] * 100:<4.0f}'
                  f'{o["obstacles"]:5.0f}/{d["obstacles"]:<3.0f}{o["walls_pm"]:4.1f}/{d["walls_pm"]:<3.1f}'
                  f'{o["heavies_pm"]:4.1f}/{d["heavies_pm"]:<3.1f}{o["raised_share"] * 100:4.0f}/{d["raised_share"] * 100:<3.0f}'
                  f'{score * 100:5.0f}{rows["baseline_score"][0] * 100:5.0f}')

    def mean(who, key):
        values = [rows[who][key] for _, rows in done if rows[who][key] is not None]
        return float(np.mean(values)) if values else None

    print(f'\nSUMMARY: {len(done) // a.seeds} songs scored, style {a.style}, '
          f'{"seed " + str(a.seed) if a.seeds == 1 else str(a.seeds) + " seeds from " + str(a.seed)}, drumless {a.drumless}'
          + (f'; {len(failed)} failed: {failed}' if failed else ''))
    print(f'  drafts with a problem from Chart.report(): {sum(rows["problems"] > 0 for _, rows in done)}')
    print(f'  {"mean over songs":30}{"built-in":>9}{"draft":>9}{"baseline":>9}')
    for label, key, digits, scale in (
            ('enemies per minute', 'enemies_pm', 1, 1), ('shots per minute', 'shots_pm', 1, 1), ('rest bars %', 'rest_share', 0, 100),
            ('guards % of enemies', 'strike_share', 1, 100), ('strikes on a drum %', 'strike_on_drum', 0, 100),
            ('obstacle cues', 'obstacles', 0, 1), ('obstacle cues per minute', 'dodges_pm', 1, 1), ('ducks per minute', 'ducks_pm', 1, 1),
            ('opposite leans, beats apart', 'lean_gap_beats', 1, 1), ('closest opposite leans, s', 'lean_closest_s', 2, 1),
            ('walls per minute', 'walls_pm', 1, 1), ('walls on beat 1 or 5 %', 'wall_on_1_or_5', 0, 100),
            ('heavies per minute', 'heavies_pm', 1, 1), ('heavies on beat 1 or 5 %', 'heavy_on_1_or_5', 0, 100),
            ('raised %', 'raised_share', 0, 100)):
        cells = [mean(w, key) for w in ('official', 'draft', 'baseline')]
        print(f'  {label:30}' + ''.join(f'{show(None if c is None else c * scale, digits):>9}' for c in cells))
    for k, (lo, hi) in enumerate(LEVELS):
        name = f'per bar, {"under -18" if lo < -50 else "above -2" if hi > 50 else f"{lo} to {hi}"} dB'
        cells = []
        for who in ('official', 'draft', 'baseline'):
            values = [rows[who]['bands'][k] for _, rows in done if rows[who]['bands'][k] is not None]
            cells.append(show(float(np.mean(values)), 2) if values else '   -')
        print(f'  {name:30}' + ''.join(f'{c:>9}' for c in cells))
    print(f'\n  {"against the built-in chart":30}{"":9}{"draft":>9}{"baseline":>9}')
    for label, key in (('bar count correlation', 'r'), ('bar count error', 'mae'), ('empty bars: precision', 'precision'),
                       ('empty bars: recall', 'recall'), ('empty bars: F1', 'f1'), ('loudness-band gap per bar', 'band_gap')):
        cells = [float(np.mean([rows[w + '_score'][2][key] for _, rows in done])) for w in ('draft', 'baseline')]
        print(f'  {label:30}{"":9}' + ''.join(f'{c:>9.2f}' for c in cells))
    for part in done[0][1]['draft_score'][1]:
        cells = [float(np.mean([rows[w + '_score'][1][part] for _, rows in done])) for w in ('draft', 'baseline')]
        print(f'  {"sub-score: " + part:30}{"":9}' + ''.join(f'{c:>9.2f}' for c in cells))
    cells = [float(np.mean([rows[w + '_score'][0] for _, rows in done])) * 100 for w in ('draft', 'baseline')]
    wins = sum(rows['draft_score'][0] > rows['baseline_score'][0] for _, rows in done)
    print(f'  {"RESEMBLANCE (0-100)":30}{"":9}' + ''.join(f'{c:>9.1f}' for c in cells)
          + f'   draft ahead in {wins} of {len(done)} drafts')
    if a.json:
        out = {}
        for song, rows in done:
            out[song.scene] = {who: {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in rows[who].items()}
                               for who in ('official', 'draft', 'baseline')}
            out[song.scene].update(style=rows['style'], draft_score=rows['draft_score'][0], draft_parts=rows['draft_score'][1],
                                   draft_detail=rows['draft_score'][2], baseline_score=rows['baseline_score'][0])
        a.json.write_text(json.dumps(out))


if __name__ == '__main__':
    main()
