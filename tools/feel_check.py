"""What the built-in charts the player calls tens do with the body and the music, measured on a chart.

    python3 tools/feel_check.py --track KEY                              # a registered level, from its code
    python3 tools/feel_check.py --track KEY --features local-scenes/song.features.json   # and the music numbers
    python3 tools/feel_check.py "local-scenes/Song - World.zip" --accents local-scenes/song.accents.json
    python3 tools/feel_check.py --write-reference ~/.gunkata/tmp/study      # remake the reference (study folder)

Each number is printed beside the built-in charts: the 10th percentile, median and 90th percentile of the 43
playable Hard charts, the median of the five the player rates as tens for how they feel on the body (Shred,
Majesty, Work, Religion, Revelations) and the median of the twelve he rates highly. A `<` or `>` marks a number
outside the range the tens span. docs/patterns.md, "What the tens do", says what each number means, the evidence
for it and how to move it. The reference is `tools/official_study/tens_reference.json` (aggregates only).

The numbers are prompts to read the chart, not a score of fun: nothing at a desk says how a level feels.
"""
import argparse
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chart_patterns as cp  # noqa: E402

REFERENCE = Path(__file__).resolve().parent / 'official_study' / 'tens_reference.json'
TENS = ('Shred', 'Majesty', 'Work', 'Religion', 'Revelations')
RATED = TENS + ('BlackMagic_Edit', 'Replicants', 'NobodyWantsYou', 'RUAfraid', 'TheGrave', 'Lilith', 'NotDeadYet')

LEGEND = {
    'body moves/min': 'strikes, leans, squats and gates a minute: how hard the body works',
    'dodges/min': 'leans, squats and gates a minute',
    'shots/min': 'enemies to shoot a minute (the tens shoot less and move more)',
    'dodges carrying an enemy %': 'dodge moments with an enemy cued on the same moment',
    'compound dodges %': 'dodge moments that are two obstacles at once (a pillar and a bar, two pillars)',
    'dodges in chains %': 'dodges whose neighbour dodge is a beat or less away, in chains of three or more',
    'lean-shots on the body side %': 'of shots on or a beat after a lean, the share on the side the body went to',
    'lean-shots across the body %': 'the share on the pillar side: the body goes one way, the gun the other',
    'sides alternate %': 'consecutive side-taking moves (lean, hand, aim off centre) that switch side',
    'Near enemies %': 'shots at Near range (4 m): the enemy is in the player\'s face',
    'Toughs and heavies %': 'shots that need two or four hits',
    'bars in a repeated cell %': 'bars inside a one- or two-bar figure repeated three times or more (rhythm and verbs)',
    'rhythm repeats with the music %': 'when the music of a bar repeats an earlier one, the chart repeats that bar\'s rhythm',
    'two verbs on one moment %': 'moments that ask two things at once: a target on a dodge, a duck under a shot',
    'body moves per loud bar': 'strikes and dodges per bar within 3 dB of the song\'s loudest (needs the music)',
    'body moves per quiet bar': 'strikes and dodges per bar 8 dB or more below the loudest: the tens rest here',
    'gaps of 2 s or more %': 'gaps between moments of two seconds or more: breaths',
    'bar density spread': 'how much the number of moments changes from bar to bar (coefficient of variation)',
    'verb changes bar to bar %': 'consecutive bars whose main verb (shoot, strike, dodge) differs: churn',
    'runners %': 'shots at enemies that run in (seen for 1.25 s) rather than pop in',
    'centre pillars %': 'leans round a centre pillar (the player chooses the side)',
    'moves on a drum hit %': 'strikes and dodges within 45 ms of a kick, snare, tom or cymbal hit (needs --notes)',
    # R132: median dodge-on-drum share is 67%, versus 66.1% chance.
    'dodges on a drum hit, lift': 'weak preference: about 1.1 over chance (1 = chance)',
    # R132: 96.5% of obstacles land on whole beats in the reference levels.
    'obstacles on whole beats %': 'obstacle moments on whole beats; aim for 95% or more',
}
HIGHER = {k: True for k in LEGEND}
HIGHER.update({'shots/min': False, 'lean-shots on the body side %': False, 'body moves per quiet bar': False,
               'verb changes bar to bar %': False})


def _side(a):
    if a['verb'] == 'shoot':
        return 0 if abs(a['col']) < .2 else (1 if a['col'] > 0 else -1)
    if a['verb'] == 'strike':
        return {'L': -1, 'R': 1}.get(a['hand'], 0)
    if a['verb'] == 'lean':
        return {'L': -1, 'R': 1}.get(a['side'], 0)
    return 0


def _vclass(e):
    if e['what'] == 'lean':
        return 'G' if e['side'] == 'G' else 'L'
    if e['what'] == 'duck':
        return 'U'
    return 'K' if e['kind'] == 's' else 'S'


def bars_of(events, grid):
    """Per bar of the grid: a list of (sixteenth slot, event)."""
    out = [[] for _ in grid.bar_starts]
    for e in events:
        if e['what'] == 'other':
            continue
        i, pos, _ = grid.bar_of(e.get('nbeat', e['beat']))
        if i is not None and 0 <= i < len(out):
            out[i].append((int(round(pos * 4)), e))
    return out


def _jaccard_distance(a, b):
    a, b = set(a), set(b)
    return 1 - len(a & b) / len(a | b) if (a or b) else 0.0


def measure(events, grid, music=None):
    """The numbers of LEGEND for one chart. `music`: optional dict with `repeat_of` (per bar of the grid: [earlier
    bar, similarity]), `bar_levels` (per bar of the grid: dB below the song's loud level) and `drum_times` (sorted
    seconds of kick, snare, tom and cymbal hits)."""
    acts = cp.actions(events, grid)
    out = {}
    if not acts:
        return out
    minutes = max(.5, (acts[-1]['t'] - acts[0]['t']) / 60)
    verbs = Counter(a['verb'] for a in acts)
    dodge_n = verbs['lean'] + verbs['duck'] + verbs['gate']
    out['body moves/min'] = (verbs['strike'] + dodge_n) / minutes
    out['dodges/min'] = dodge_n / minutes
    out['shots/min'] = verbs['shoot'] / minutes
    dodges = [a for a in acts if a['verb'] in ('lean', 'duck', 'gate')]
    shots = [a for a in acts if a['verb'] == 'shoot']
    if dodges:
        out['obstacles on whole beats %'] = 100 * sum(abs(a['beat'] - round(a['beat'])) < .06 for a in dodges) / len(dodges)
    enemy_beats = [e.get('nbeat', e['beat']) for e in events if e['what'] == 'enemy']
    obstacle_events = [e for e in events if e['what'] in ('lean', 'duck')]
    if obstacle_events:
        out['dodges carrying an enemy %'] = 100 * sum(
            1 for o in obstacle_events if any(abs(o['beat'] - b) < .05 for b in enemy_beats)) / len(obstacle_events)
    moments = {}
    for a in dodges:
        moments.setdefault(round(a['beat'] * 4), []).append(a)
    if moments:
        out['compound dodges %'] = 100 * sum(
            1 for v in moments.values()
            if len(v) > 1 or (v[0]['verb'] == 'lean' and len(v[0]['src'].get('codes', [])) > 1)) / len(moments)
        keys = sorted(moments)
        chains, run = [], 1
        for a, b in zip(keys, keys[1:]):
            if (b - a) / 4 <= 1.01:
                run += 1
            else:
                chains.append(run)
                run = 1
        chains.append(run)
        out['dodges in chains %'] = 100 * sum(c for c in chains if c >= 3) / max(1, sum(chains))
    body = pillar = total = 0
    for lean in (a for a in dodges if a['verb'] == 'lean'):
        for s in shots:
            if -.05 <= s['beat'] - lean['beat'] <= 1.05:
                total += 1
                if abs(s['col']) >= .2:
                    if (s['col'] < 0) == (lean['side'] == 'L'):
                        body += 1
                    else:
                        pillar += 1
    if total >= 4:
        out['lean-shots on the body side %'] = 100 * body / total
        out['lean-shots across the body %'] = 100 * pillar / total
    sides = [_side(a) for a in acts if _side(a)]
    if len(sides) > 1:
        out['sides alternate %'] = 100 * sum(1 for a, b in zip(sides, sides[1:]) if a != b) / (len(sides) - 1)
    if shots:
        out['Near enemies %'] = 100 * sum(1 for a in shots if a['src']['range'] == 'Near') / len(shots)
        out['Toughs and heavies %'] = 100 * sum(1 for a in shots if a['hits'] >= 2) / len(shots)
    bars = bars_of(events, grid)
    filled = [i for i, b in enumerate(bars) if b]
    if filled:
        first, last = filled[0], filled[-1]
        span = bars[first:last + 1]
        sig = [tuple(sorted(set((s, _vclass(e)) for s, e in b))) for b in span]
        in_cell = [False] * len(span)
        for period in (1, 2):
            i = 0
            while i + period <= len(span):
                unit = tuple(sig[i:i + period])
                if not any(unit):
                    i += 1
                    continue
                j = i + period
                while j + period <= len(span) and tuple(sig[j:j + period]) == unit:
                    j += period
                if (j - i) // period >= 3:
                    for k in range(i, j):
                        in_cell[k] = True
                    i = j
                else:
                    i += 1
        active = [k for k, b in enumerate(span) if b]
        out['bars in a repeated cell %'] = 100 * sum(in_cell[k] for k in active) / len(active)
        if music and music.get('repeat_of'):
            rhythm = [tuple(sorted(set(s for s, _ in b))) for b in bars]
            hit = n = 0
            for i in range(first, last + 1):
                rep = music['repeat_of'][i] if i < len(music['repeat_of']) else None
                if not rep or rep[0] is None or rep[1] is None or rep[1] < .8:
                    continue
                j = rep[0]
                if i - j < 4 or not bars[i] or not bars[j]:
                    continue
                n += 1
                hit += _jaccard_distance(rhythm[i], rhythm[j]) <= .25
            if n >= 6:
                out['rhythm repeats with the music %'] = 100 * hit / n
    # Two verbs on one moment, verb churn, density spread, breaths.
    def vclass(a):
        return {'shoot': 'S', 'strike': 'K'}.get(a['verb'], 'D')
    moments = {}
    for a in acts:
        moments.setdefault(round(a['beat'] * 8), set()).add(vclass(a))
    out['two verbs on one moment %'] = 100 * sum(1 for v in moments.values() if len(v) > 1) / len(moments)
    times = sorted(set(round(a['t'], 2) for a in acts))
    gaps = [b - a for a, b in zip(times, times[1:])]
    if gaps:
        out['gaps of 2 s or more %'] = 100 * sum(g >= 2 for g in gaps) / len(gaps)
    if filled:
        counts = [len(set(s for s, _ in bars[i])) for i in range(first, last + 1)]
        mean = sum(counts) / len(counts)
        out['bar density spread'] = (sum((c - mean) ** 2 for c in counts) / len(counts)) ** .5 / max(1e-9, mean)
        main_verb = []
        for i in range(first, last + 1):
            c = Counter(_vclass(e).replace('L', 'D').replace('U', 'D').replace('G', 'D') for _, e in bars[i])
            main_verb.append(c.most_common(1)[0][0] if c else None)
        pairs = [(a, b) for a, b in zip(main_verb, main_verb[1:]) if a and b]
        if pairs:
            out['verb changes bar to bar %'] = 100 * sum(a != b for a, b in pairs) / len(pairs)
    if shots:
        out['runners %'] = 100 * sum(1 for a in shots if a['src']['fam'] == 'runner') / len(shots)
    leans = [e for e in events if e['what'] == 'lean']
    if leans:
        out['centre pillars %'] = 100 * sum('C' in e['codes'] for e in leans) / len(leans)
    body_acts = [a for a in acts if a['verb'] != 'shoot']
    if music and music.get('bar_levels') and filled:
        levels = music['bar_levels']
        loud, quiet = [], []
        for i in range(first, last + 1):
            if i < len(levels) and levels[i] is not None:
                (loud if levels[i] > -3 else quiet if levels[i] <= -8 else []).append(i)
        per_bar = Counter(grid.bar_of(a['beat'])[0] for a in body_acts)
        if loud:
            out['body moves per loud bar'] = sum(per_bar[i] for i in loud) / len(loud)
        if quiet:
            out['body moves per quiet bar'] = sum(per_bar[i] for i in quiet) / len(quiet)
    if music and music.get('drum_times') and body_acts:
        import bisect
        hits = music['drum_times']

        def on(t):
            k = bisect.bisect_left(hits, t - .045)
            return k < len(hits) and hits[k] <= t + .045
        out['moves on a drum hit %'] = 100 * sum(on(a['t']) for a in body_acts) / len(body_acts)
        dodge_acts = [a for a in body_acts if a['verb'] != 'strike']
        if len(dodge_acts) >= 8:
            # Chance: every sixteenth of the chart's span at the same place in the beat as each dodge.
            lo, hi = int(acts[0]['beat']), int(acts[-1]['beat']) + 1
            def at(beat):
                i = int(beat)
                if i + 1 >= len(grid.beats):
                    return grid.beats[-1]
                return grid.beats[i] + (beat - i) * (grid.beats[i + 1] - grid.beats[i])
            phase = Counter(round(a['beat'] * 4) % 4 for a in dodge_acts)
            chance = 0.0
            for p, n in phase.items():
                spots = [at(b + p / 4) for b in range(max(0, lo), min(hi, len(grid.beats) - 1))]
                chance += n * sum(on(t) for t in spots) / max(1, len(spots))
            chance /= len(dodge_acts)
            share = sum(on(a['t']) for a in dodge_acts) / len(dodge_acts)
            if chance > 0:
                out['dodges on a drum hit, lift'] = share / chance
    return out


def music_from_features(features):
    """`measure`'s music dict from a features JSON (tools/song_features.py): repetition and loudness per bar."""
    return {'repeat_of': features['structure']['repeat_of'],
            'bar_levels': [b['loud_db']['mix'] for b in features['bars']]}


def music_from_accents(accents, grid):
    """Loudness per bar of `grid` from an accent map (tools/listen.py --json)."""
    levels = [None] * len(grid.bar_starts)
    for bar in accents['bars']:
        i, _, _ = grid.bar_of(bar['beat'])
        if i is not None and 0 <= i < len(levels):
            levels[i] = bar['level']
    return {'bar_levels': levels}


def drum_times(notes, velocity=.3):
    """Sorted seconds of kick, snare, tom and cymbal hits in a notes file (tools/song_notes.py)."""
    return sorted(e[0] for k in ('kick', 'snare', 'tom', 'cymbal') for e in notes.get('drums', {}).get(k, ())
                  if e[1] >= velocity)


def write_reference(study, out=REFERENCE, notes_dir=None):
    """Aggregates of `measure` over the study's playable Hard charts (needs charts/ and features/; with
    `notes_dir`, a folder of <Scene>.json note files, also the drum-hit number)."""
    study = Path(study).expanduser()
    index = json.loads((study / 'charts' / 'INDEX.json').read_text())
    names = [s['scene'] for s in index['scenes'] if s.get('playable')]
    per = {}
    for name in names:
        features = json.loads((study / 'features' / f'{name}.json').read_text())
        events, _ = cp.read_official(study / 'charts' / f'{name}_Hard.json')
        grid = cp.Grid.from_features(features)
        music = music_from_features(features)
        note_file = Path(notes_dir).expanduser() / f'{name}.json' if notes_dir else None
        if note_file and note_file.exists():
            music['drum_times'] = drum_times(json.loads(note_file.read_text()))
        per[name] = measure(events, grid, music)

    def q(vals, p):
        vals = sorted(vals)
        k = (len(vals) - 1) * p
        lo = int(k)
        return vals[lo] + (vals[min(lo + 1, len(vals) - 1)] - vals[lo]) * (k - lo)
    data = {'charts': len(per), 'tens': list(TENS), 'rated': list(RATED), 'numbers': {}}
    for key in LEGEND:
        allv = [m[key] for m in per.values() if key in m]
        tens = [per[n][key] for n in TENS if key in per.get(n, {})]
        rated = [per[n][key] for n in RATED if key in per.get(n, {})]
        if len(tens) < 3:
            continue
        spread = len(allv) >= 10
        data['numbers'][key] = {
            'charts': len(allv),
            'p10': round(q(allv, .1), 2) if spread else None, 'median': round(q(allv, .5), 2) if spread else None,
            'p90': round(q(allv, .9), 2) if spread else None,
            'tens_min': round(min(tens), 2) if tens else None, 'tens_median': round(statistics.median(tens), 2) if tens else None,
            'tens_max': round(max(tens), 2) if tens else None,
            'rated_median': round(statistics.median(rated), 1) if rated else None}
    Path(out).write_text(json.dumps(data, indent=1) + '\n')
    return data


def load_reference():
    return json.loads(REFERENCE.read_text()) if REFERENCE.exists() else None


def report(name, numbers, reference):
    lines = [f'{name}: what the tens do with the body and the music (docs/patterns.md, "What the tens do")',
             f"{'':34s} {'this':>7s}   {'built-in p10/med/p90':>20s}  {'tens med (range)':>18s}  {'rated':>6s}"]
    ref = (reference or {}).get('numbers', {})
    for key in LEGEND:
        if key not in numbers:
            continue
        v = numbers[key]
        r = ref.get(key)
        flag = ''
        if r and r.get('tens_min') is not None:
            if HIGHER[key] and v < r['tens_min']:
                flag = '<'
            elif not HIGHER[key] and v > r['tens_max']:
                flag = '>'
        spread = f"{r['p10']:5.1f}/{r['median']:5.1f}/{r['p90']:5.1f}" if r and r.get('p10') is not None else \
            (f"({r['charts']} charts)" if r else '')
        d = 2 if r and r.get('tens_max') is not None and abs(r['tens_max']) < 5 else 0
        tens = f"{r['tens_median']:5.{max(1, d)}f} ({r['tens_min']:.{d}f}-{r['tens_max']:.{d}f})" if r and r.get('tens_median') is not None else ''
        rated = f"{r['rated_median']:6.1f}" if r and r.get('rated_median') is not None else ''
        lines.append(f'{flag:1s} {key:32s} {v:7.2f}   {spread:>20s}  {tens:>18s}  {rated:>6s}' if abs(v) < 5 else
                     f'{flag:1s} {key:32s} {v:7.1f}   {spread:>20s}  {tens:>18s}  {rated:>6s}')
    lines.append('')
    lines.append('< : lower than all five tens; > : higher than all five, for the numbers where the tens are low. '
                 'A prompt to read those passages, not a verdict.')
    for key in LEGEND:
        if key in numbers:
            lines.append(f'  {key}: {LEGEND[key]}')
    return '\n'.join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('chart', nargs='?', help='a level ZIP or a decoded built-in chart JSON')
    ap.add_argument('--track', help='a registered level key (built from its code)')
    ap.add_argument('--features', help='the song features JSON (tools/song_features.py): bar lines and music numbers')
    ap.add_argument('--accents', help='an accent map (tools/listen.py --json): the grid of a ZIP and its drum steps')
    ap.add_argument('--notes', help="the song's notes file (tools/song_notes.py): drum hits")
    ap.add_argument('--downbeat', type=int, help='beat index of a bar line, for a ZIP read on an accent map\'s grid')
    ap.add_argument('--write-reference', metavar='STUDY', help='remake the reference from a study folder')
    ap.add_argument('--reference-notes', metavar='DIR', help='with --write-reference: a folder of <Scene>.json note files')
    args = ap.parse_args(argv)
    if args.write_reference:
        data = write_reference(args.write_reference, notes_dir=args.reference_notes)
        print(f"{REFERENCE}: {data['charts']} charts, {len(data['numbers'])} numbers")
        return 0
    if not args.chart and not args.track:
        ap.error('give a chart or --track KEY')
    events, info, grid = cp.load(args.chart, track=args.track, features=None if args.track else args.features,
                                 accents=None if args.track else args.accents, downbeat=args.downbeat)
    music = {}
    if args.features:
        music.update(music_from_features(json.loads(Path(args.features).read_text())))
    elif args.accents:
        music.update(music_from_accents(json.loads(Path(args.accents).read_text()), grid))
    if args.notes:
        music['drum_times'] = drum_times(json.loads(Path(args.notes).read_text()))
    print(report(info['name'], measure(events, grid, music), load_reference()))
    return 0


if __name__ == '__main__':
    sys.exit(main())
