"""Where the built-in charters would put each figure in a new song, and what they did in music like it.

    python3 tools/pattern_advisor.py FEATURES.json                       # moments, by bar, with the evidence
    python3 tools/pattern_advisor.py FEATURES.json --track saga          # and what this level's chart does there
    python3 tools/pattern_advisor.py FEATURES.json --similar             # plus the nearest built-in passages
    python3 tools/pattern_advisor.py FEATURES.json --similar --study ~/.gunkata/tmp/study

FEATURES.json is the music of one recording on the level's own beat grid, as `tools/song_features.py`
writes it (stems from demucs, then onsets, loudness, notes, risers, fills and structure for every
bar). The advisor reads it and prints, bar by bar:

- the probability, from models fitted on the 43 built-in Hard charts (coefficients in
  `tools/official_study/pattern_model.json`, statistics only), that a built-in charter puts a
  strike, a dodge, a passage that mixes verbs, a rest, a wall, a height change or a side switch in
  that bar, beside the song's own baseline, and the music evidence behind the highest ones;
- with `--track KEY`, what the level's chart does in each bar, and the bars where the music calls
  for a strike, dodge or mixed passage and the chart has plain shooting or nothing (`MISSED`);
- with `--similar`, for each section, the most musically similar passages of built-in charts and
  what those charts did there, in phrase notation ready to adapt. This reads the decoded built-in
  charts and their features from the study folder (`--study`, default ~/.gunkata/tmp/study), which
  holds game data and stays outside the repository. Do not commit its output.

All of it is desktop statistics: it says where a built-in charter would likely have done
something, not whether it will feel good. docs/patterns.md explains how to use it.
"""
import argparse
from collections import Counter
import json
from math import exp, isfinite, sqrt
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
MODEL = HERE / 'official_study' / 'pattern_model.json'
DEFAULT_STUDY = Path.home() / '.gunkata' / 'tmp' / 'study'

STEMS = ('drums', 'bass', 'other', 'vocals')
FLAG_NAMES = ('level_jump', 'big_jump', 'drop_out', 'quiet', 'kick_out', 'kick_back', 'drums_stop', 'fill')


def _num(x, default=0.0):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return default
    return x if isfinite(x) else default


def music_table(features):
    """One dict of named numbers per bar of a features file.

    Raw values (`raw`) and values standardised within the song (`z`), plus the bar's phrase
    position and the events that end in or before it. Every name is documented in docs/patterns.md.
    """
    bars = features['bars']
    grid = features['grid']
    n = len(bars)
    beats = grid['beats']
    # Phrase position: bars since the start of the tempo section, and since the start of the
    # structure segment the bar is in.
    section_bars = []
    starts = sorted(s.get('firstBeat', 0) for s in grid.get('sections', [])) or [0]
    for b in bars:
        first = max([s for s in starts if s <= b['firstBeat']] or [0])
        section_bars.append(sum(1 for c in bars if first <= c['firstBeat'] < b['firstBeat']))
    segs = features.get('structure', {}).get('segments', [])
    seg_pos, seg_len, seg_label = [0] * n, [n] * n, [''] * n
    for s in segs:
        for i in range(s['startBar'], min(n, s['endBar'])):
            seg_pos[i] = i - s['startBar']
            seg_len[i] = s['endBar'] - s['startBar']
            seg_label[i] = s['label']
    label_count = Counter(seg_label)
    repeat_of = features.get('structure', {}).get('repeat_of', [[None, -1]] * n)
    novelty = features.get('structure', {}).get('novelty', [0] * n)
    # Events by bar.
    times = [b['time'] for b in bars]

    def bar_at(t):
        lo, hi = 0, n - 1
        if t < times[0]:
            return -1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if times[mid] <= t + 1e-6:
                lo = mid
            else:
                hi = mid - 1
        return lo
    ev = [Counter() for _ in range(n)]
    for e in features.get('events', []):
        kind = e['kind']
        if kind in ('riser', 'snare_roll', 'sweep_down'):
            target = e.get('ends_before_bar')
            if target is not None and 0 <= target < n:
                ev[target][kind + '_into'] += 1          # the build ends at this bar line
                if target - 1 >= 0:
                    ev[target - 1][kind + '_last'] += 1   # the bar the build finishes in
        else:
            i = bar_at(e['start'])
            if 0 <= i < n:
                ev[i][kind] += 1
    lead_notes = features.get('notes', {}).get('lead', [])
    vocal_notes = features.get('notes', {}).get('vocals', [])
    raw = []
    for i, b in enumerate(bars):
        L = b.get('loud_db', {})
        J = b.get('jump_db', {})
        oc = b.get('onset_count', {})
        ow = b.get('onset_weight', {})
        sy = b.get('syncopation', {})
        nt = b.get('notes', {})
        flags = set(b.get('flags', []))
        feel = b.get('feel') or ''
        nxt = bars[i + 1] if i + 1 < n else None
        nxt2 = bars[i + 2] if i + 2 < n else None
        prv = bars[i - 1] if i > 0 else None
        row = {
            'mix_db': _num(L.get('mix'), -60), 'drums_db': _num(L.get('drums'), -60), 'bass_db': _num(L.get('bass'), -60),
            'other_db': _num(L.get('other'), -60), 'vocals_db': _num(L.get('vocals'), -60),
            'jump_db': _num(J.get('mix')), 'drums_jump_db': _num(J.get('drums')),
            'next_jump_db': _num(nxt.get('jump_db', {}).get('mix')) if nxt else 0.0,
            'next2_jump_db': _num(nxt2.get('jump_db', {}).get('mix')) if nxt2 else 0.0,
            'kicks': _num(oc.get('kick')), 'snares': _num(oc.get('snare')), 'hats': _num(oc.get('hats')),
            'crashes': _num(oc.get('crash')), 'bass_onsets': _num(oc.get('bass')), 'other_onsets': _num(oc.get('other')),
            'vocal_onsets': _num(oc.get('vocals')), 'drum_weight': _num(ow.get('drums_all')),
            'sync_drums': _num(sy.get('drums_all')), 'sync_other': _num(sy.get('other')), 'sync_bass': _num(sy.get('bass')),
            'offbeat_drums': _num(b.get('offbeat_share', {}).get('drums_all')),
            'vocal_presence': _num(b.get('vocal_presence')), 'harmonic_change': _num(b.get('harmonic_change')),
            'brightness': _num(b.get('brightness')), 'flux': _num(b.get('flux')),
            'centroid': _num(b.get('centroid')),
            'lead_notes': _num(nt.get('lead', {}).get('count')), 'lead_range': _num(nt.get('lead', {}).get('range')),
            'vocal_notes': _num(nt.get('vocals', {}).get('count')), 'bass_notes': _num(nt.get('bass', {}).get('count')),
            'snare_2nd_half': sum(c != '.' for c in b.get('pattern', {}).get('snare', '')[8:]),
            'kick_on_beats': sum(c != '.' for c in b.get('pattern', {}).get('kick', '')[::4]),
            'snare_on_backbeat': sum(c != '.' for c in b.get('pattern', {}).get('snare', '')[4::8]),
            'half_time': 1.0 if 'half_time' in feel or 'snare_on_3' in feel else 0.0,
            'double_time': 1.0 if 'double_time' in feel else 0.0,
            'phrase4': section_bars[i] % 4, 'phrase8': section_bars[i] % 8,
            'bar1of4': 1.0 if section_bars[i] % 4 == 0 else 0.0, 'bar4of4': 1.0 if section_bars[i] % 4 == 3 else 0.0,
            'bar8of8': 1.0 if section_bars[i] % 8 == 7 else 0.0, 'bar1of8': 1.0 if section_bars[i] % 8 == 0 else 0.0,
            'segment_start': 1.0 if seg_pos[i] == 0 else 0.0, 'segment_last': 1.0 if seg_pos[i] == seg_len[i] - 1 else 0.0,
            'segment_recurs': 1.0 if label_count[seg_label[i]] > 1 else 0.0,
            'novelty': _num(novelty[i] if i < len(novelty) else 0),
            'repeats_earlier': 1.0 if (i < len(repeat_of) and repeat_of[i][0] is not None and _num(repeat_of[i][1]) >= .8) else 0.0,
            'song_pos': i / max(1, n - 1),
            'riser_into_next': 1.0 if i + 1 < n and ev[i + 1]['riser_into'] else 0.0,
            'roll_into_next': 1.0 if i + 1 < n and ev[i + 1]['snare_roll_into'] else 0.0,
            'riser_into': 1.0 if ev[i]['riser_into'] else 0.0, 'roll_into': 1.0 if ev[i]['snare_roll_into'] else 0.0,
            'impact': min(2.0, ev[i]['impact']), 'crash_event': min(2.0, ev[i]['crash']),
            'cut': 1.0 if (ev[i]['cut'] or ev[i]['dead_stop']) else 0.0, 'silence': 1.0 if ev[i]['silence'] else 0.0,
            'prev_mix_db': _num(prv.get('loud_db', {}).get('mix'), -60) if prv else -60.0,
        }
        for name in FLAG_NAMES:
            row['flag_' + name] = 1.0 if name in flags else 0.0
        row['next_big_jump'] = 1.0 if nxt and 'big_jump' in nxt.get('flags', []) else 0.0
        row['next_jump'] = 1.0 if nxt and 'level_jump' in nxt.get('flags', []) else 0.0
        row['vocals_enter'] = 1.0 if 'vocals_enters' in flags else 0.0
        row['drums_enter'] = 1.0 if 'drums_enters' in flags else 0.0
        # Melody: runs that move one way, and the direction of the lead and the vocal in the bar.
        row['lead_dir'] = _direction(lead_notes, b['time'], b['end'])
        row['vocal_dir'] = _direction(vocal_notes, b['time'], b['end'])
        raw.append(row)
    # Standardise within the song.
    names = list(raw[0]) if raw else []
    z = [dict() for _ in raw]
    for name in names:
        vals = [r[name] for r in raw]
        m = sum(vals) / len(vals)
        sd = sqrt(sum((v - m) ** 2 for v in vals) / max(1, len(vals) - 1)) or 1.0
        for r, out in zip(raw, z):
            out[name] = (r[name] - m) / sd
    return [{'bar': i, 'time': b['time'], 'end': b['end'], 'firstBeat': b['firstBeat'], 'raw': r, 'z': zz,
             'label': seg_label[i]} for i, (b, r, zz) in enumerate(zip(bars, raw, z))]


def _direction(notes, start, end):
    inside = [nn[2] for nn in notes if start <= nn[0] < end]
    if len(inside) < 3:
        return 0.0
    rise = inside[-1] - inside[0]
    return 1.0 if rise >= 3 else -1.0 if rise <= -3 else 0.0


# The inputs of the fitted models: standardised within the song, so that a song's own loud
# passages count as loud whatever its mastering.
MODEL_INPUTS = ['mix_db', 'drums_db', 'bass_db', 'other_db', 'vocals_db', 'jump_db', 'next_jump_db', 'next2_jump_db',
                'kicks', 'snares', 'hats', 'bass_onsets', 'other_onsets', 'vocal_onsets', 'sync_drums', 'sync_other',
                'vocal_presence', 'harmonic_change', 'brightness', 'lead_notes', 'snare_2nd_half', 'kick_on_beats',
                'snare_on_backbeat', 'half_time', 'double_time', 'bar1of4', 'bar4of4', 'bar1of8', 'bar8of8',
                'segment_start', 'segment_last', 'segment_recurs', 'novelty', 'repeats_earlier', 'song_pos',
                'riser_into_next', 'roll_into_next', 'impact', 'cut', 'flag_drop_out', 'flag_kick_out',
                'flag_kick_back', 'flag_drums_stop', 'flag_fill', 'flag_quiet', 'next_big_jump']
TARGETS = {
    'strike': 'a strike (a guard to pistol-whip)',
    'strike_run': 'two or more strikes',
    'dodge': 'a lean or a squat',
    'duck': 'a squat',
    'mixed': 'two or more verbs (shoot, strike, dodge)',
    'three_verb': 'shooting, striking and dodging inside this bar and the next',
    'rest': 'no enemy',
    'wall': 'three or more enemies on one cue',
    'heavy': 'a heavy',
    'height_change': 'shots more than a row apart in height',
    'side_switch': 'shots on both sides of the lane',
    'popin': 'a pop-in',
    'near': 'a Near enemy',
}


def predict(model, row):
    """Probability of each target for one bar's standardised features."""
    out = {}
    for target, m in model['targets'].items():
        s = m['intercept'] + sum(w * row['z'].get(name, 0.0) for name, w in zip(model['inputs'], m['coef']))
        out[target] = 1 / (1 + exp(-max(-30, min(30, s))))
    return out


def evidence(model, row, target, top=3):
    """The inputs that pushed this bar's probability up most."""
    m = model['targets'][target]
    parts = [(w * row['z'].get(name, 0.0), name) for name, w in zip(model['inputs'], m['coef'])]
    parts.sort(reverse=True)
    return [describe(name, row['raw'][name]) for value, name in parts[:top] if value > .15]


def describe(name, value):
    text = {
        'mix_db': f'level {value:.0f} dB', 'drums_db': f'drums {value:.0f} dB', 'bass_db': f'bass {value:.0f} dB',
        'other_db': f'synths/guitars {value:.0f} dB', 'vocals_db': f'vocals {value:.0f} dB',
        'jump_db': f'jump {value:+.0f} dB', 'next_jump_db': f'next bar {value:+.0f} dB',
        'next2_jump_db': f'bar after next {value:+.0f} dB', 'kicks': f'{value:.0f} kicks',
        'snares': f'{value:.0f} snares', 'hats': f'{value:.0f} hats', 'bass_onsets': f'{value:.0f} bass notes',
        'other_onsets': f'{value:.0f} synth/guitar onsets', 'vocal_onsets': f'{value:.0f} vocal onsets',
        'sync_drums': f'syncopated drums {value:.1f}', 'sync_other': f'syncopated melody {value:.1f}',
        'vocal_presence': f'singing {value * 100:.0f}% of the bar', 'harmonic_change': f'chord change {value:.2f}',
        'brightness': f'bright {value:.2f}', 'lead_notes': f'{value:.0f} lead notes',
        'snare_2nd_half': f'{value:.0f} snares in the second half', 'kick_on_beats': f'kick on {value:.0f} beats',
        'snare_on_backbeat': f'snare on {value:.0f} backbeats', 'half_time': 'half-time feel',
        'double_time': 'double-time feel', 'bar1of4': 'bar 1 of 4', 'bar4of4': 'bar 4 of 4', 'bar1of8': 'bar 1 of 8',
        'bar8of8': 'bar 8 of 8', 'segment_start': 'a section starts', 'segment_last': 'last bar of a section',
        'segment_recurs': 'a section that comes back', 'novelty': 'new material', 'repeats_earlier': 'repeats an earlier bar',
        'song_pos': f'{value * 100:.0f}% through', 'riser_into_next': 'a riser ends at the next bar line',
        'roll_into_next': 'a snare roll ends at the next bar line', 'impact': 'an impact', 'cut': 'a cut or dead stop',
        'flag_drop_out': 'music drops out', 'flag_kick_out': 'kick drops out', 'flag_kick_back': 'kick returns',
        'flag_drums_stop': 'drums stop', 'flag_fill': 'snare fill', 'flag_quiet': 'quiet', 'next_big_jump': 'big jump next bar',
    }
    return text.get(name, name)


def load_model():
    return json.loads(MODEL.read_text()) if MODEL.exists() else None


# --------------------------------------------------------------------------
# What a chart does in each bar (the same labels the models were fitted on)
# --------------------------------------------------------------------------
def chart_labels(events, grid, n_bars):
    """Per bar of the features grid: the targets above, measured from a chart's events."""
    sys.path.insert(0, str(HERE))
    import chart_patterns as cp
    acts = cp.actions(events, grid)
    labels = [Counter() for _ in range(n_bars)]
    enemies = [e for e in events if e['what'] == 'enemy']
    for a in acts:
        b = grid.bar_of(a['beat'])[0]
        if 0 <= b < n_bars:
            labels[b][a['verb']] += 1
    by_bar = [[] for _ in range(n_bars)]
    for e in enemies:
        b = grid.bar_of(e['beat'])[0]
        if 0 <= b < n_bars:
            by_bar[b].append(e)
    out = []
    for i in range(n_bars):
        c, es = labels[i], by_bar[i]
        verbs = {'S' if c['shoot'] else '', 'K' if c['strike'] else '', 'D' if (c['lean'] + c['duck'] + c['gate']) else ''}
        verbs.discard('')
        shots = [e for e in es if e['kind'] != 's']
        cues = Counter(round(e['beat'], 2) for e in shots)
        hs = [e['h'] for e in shots]
        cols = [e['col'] for e in shots]
        out.append({
            'strike': int(c['strike'] > 0), 'strike_run': int(c['strike'] >= 2), 'dodge': int(c['lean'] + c['duck'] + c['gate'] > 0),
            'duck': int(c['duck'] > 0), 'mixed': int(len(verbs) >= 2), 'rest': int(not es),
            'wall': int(any(v >= 3 for v in cues.values())), 'heavy': int(any(e['kind'] == 'c' for e in es)),
            'height_change': int(bool(hs) and max(hs) - min(hs) >= .9),
            'side_switch': int(any(x < -.4 for x in cols) and any(x > .4 for x in cols)),
            'popin': int(any(e['fam'] == 'popin' for e in es)), 'near': int(any(e['range'] == 'Near' for e in es)),
            'verbs': ''.join(sorted(verbs)), 'enemies': len(es),
        })
    for i in range(n_bars):
        nxt = set(out[i + 1]['verbs']) if i + 1 < n_bars else set()
        out[i]['three_verb'] = int({'S', 'K', 'D'} <= set(out[i]['verbs']) | nxt)
    return out


# --------------------------------------------------------------------------
# Retrieval: the most similar built-in passages
# --------------------------------------------------------------------------
RETRIEVAL_INPUTS = ['mix_db', 'drums_db', 'bass_db', 'other_db', 'vocals_db', 'kicks', 'snares', 'hats', 'bass_onsets',
                    'other_onsets', 'vocal_presence', 'sync_drums', 'sync_other', 'lead_notes', 'half_time',
                    'snare_on_backbeat', 'kick_on_beats']


def _window_vector(table, i, length):
    vec = []
    for k in range(length):
        row = table[min(len(table) - 1, i + k)]
        vec += [row['z'][name] for name in RETRIEVAL_INPUTS]
        vec += [row['raw']['mix_db'] / 6, row['raw']['drums_db'] / 6]       # absolute level matters too
    # where in the phrase and what comes next
    vec += [table[i]['z']['jump_db'], table[min(len(table) - 1, i + length)]['z']['jump_db'] if i + length < len(table) else 0]
    return vec


def _bpm_of(features):
    beats = features['grid']['beats']
    return 60 * (len(beats) - 1) / (beats[-1] - beats[0])


def nearest_passages(features, start_bar, length, study, top=3, bpm_window=.25, exclude=None, per_scene=1):
    """The `top` built-in Hard passages of `length` bars whose music is most like bars start_bar.. of `features`.

    Each is a dict: scene, bar (1-based), time, distance, bpm, `bars` as (bar, step, notation) and
    `kind`, the block kind (chart_patterns.block_kind) and leading idea of what that chart did there.
    """
    sys.path.insert(0, str(HERE))
    import chart_patterns as cp
    cache = _library(study)
    mine = music_table(features)
    target = _window_vector(mine, start_bar, length)
    bpm = _bpm_of(features)
    scored = []
    for scene, item in cache.items():
        if exclude and scene == exclude:
            continue
        table, scene_bpm = item['table'], item['bpm']
        tempo_ratio = min(abs(scene_bpm / bpm - r) for r in (.5, 1, 2))
        if tempo_ratio > bpm_window:
            continue
        for i in range(0, len(table) - length):
            if i not in item['rows']:
                continue
            vec = _window_vector(table, i, length)
            d = sqrt(sum((a - b) ** 2 for a, b in zip(target, vec)) / len(vec))
            scored.append((d + tempo_ratio, scene, i))
    scored.sort()
    picked, used = [], Counter()
    for d, scene, i in scored:
        if used[scene] >= per_scene or any(p['scene'] == scene and abs(p['index'] - i) < length for p in picked):
            continue
        used[scene] += 1
        item = cache[scene]
        grid, events, table = item['grid'], item['events'], item['table']
        lines = []
        for b in range(length):
            if i + b + 1 >= len(grid.bar_starts):
                break
            s, e = grid.bar_starts[i + b], grid.bar_starts[i + b + 1]
            step, text, _ = cp.notation(events, grid, s, e)
            lines.append((grid.number(i + b), step, text))
        rows = [item['rows'][k] for k in range(i, i + length) if k in item['rows']]
        c = Counter()
        ideas = Counter()
        for r in rows:
            for _, a in r['acts']:
                c[cp.verb_class(a)] += 1
            ideas[cp.idea_of(r)] += 1
        picked.append({'scene': scene, 'bar': grid.number(i), 'index': i, 'time': table[i]['time'], 'distance': d, 'bars': lines,
                       'bpm': item['bpm'], 'kind': cp.block_kind(c), 'idea': ideas.most_common(1)[0][0]})
        if len(picked) >= top:
            break
    return picked


_LIBRARY = {}


def _library(study):
    """Every built-in Hard chart with its music table and bar rows, read once from the study folder."""
    key = str(study)
    if key in _LIBRARY:
        return _LIBRARY[key]
    sys.path.insert(0, str(HERE))
    import chart_patterns as cp
    study = Path(study)
    index_path = study / 'charts' / 'INDEX.json'
    if not index_path.exists():
        raise SystemExit(f'No study folder at {study} (charts/INDEX.json is missing). --similar needs it.')
    index = json.loads(index_path.read_text())
    cache = {}
    for s in index['scenes']:
        if not s.get('playable'):
            continue
        feat_path = study / 'features' / f"{s['scene']}.json"
        chart_path = study / 'charts' / f"{s['scene']}_Hard.json"
        if not feat_path.exists() or not chart_path.exists():
            continue
        features = json.loads(feat_path.read_text())
        events, info = cp.read_official(chart_path)
        grid = cp.Grid.from_features(features)
        result = cp.analyse(events, grid, info)
        cache[s['scene']] = {'table': music_table(features), 'events': events, 'grid': grid,
                             'bpm': _bpm_of(features), 'rows': {r['bar']: r for r in result['bars']}}
    _LIBRARY[key] = cache
    return cache


def vote(picks):
    """What the matched built-in passages were given to: block kinds and leading ideas, by count."""
    kinds = Counter(p['kind'] for p in picks)
    ideas = Counter(p['idea'] for p in picks if p['kind'] != 'air')
    return kinds, ideas


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------
SHOW = ('strike', 'strike_run', 'dodge', 'duck', 'rest', 'wall', 'height_change', 'side_switch')
SHORT = {'strike': 'K', 'strike_run': 'KK', 'dodge': 'D', 'duck': 'V', 'mixed': 'mix', 'three_verb': '3v',
         'rest': 'rest', 'wall': 'wall', 'height_change': 'hgt', 'side_switch': 'side', 'popin': 'pop', 'near': 'near'}


def song_sections(features, min_bars=4, max_bars=16):
    """Sections of the song: structure segments, split where the level jumps or the drums stop or return,
    merged to at least `min_bars` and split to at most `max_bars`. (start bar, end bar, label, earlier section index
    with the same label or None)."""
    bars = features['bars']
    n = len(bars)
    cuts = {0}
    for s in features.get('structure', {}).get('segments', []):
        cuts.add(s['startBar'])
    for i, b in enumerate(bars):
        flags = set(b.get('flags', []))
        if flags & {'big_jump', 'drums_stop', 'kick_back', 'drop_out'}:
            cuts.add(i)
    cuts = sorted(c for c in cuts if 0 <= c < n)
    merged = []
    for c in cuts:
        if merged and c - merged[-1] < min_bars:
            continue
        merged.append(c)
    bounds = merged + [n]
    labels = {}
    for s in features.get('structure', {}).get('segments', []):
        for i in range(s['startBar'], min(n, s['endBar'])):
            labels[i] = s['label']
    out = []
    for a, b in zip(bounds, bounds[1:]):
        if b - a < min_bars and out:
            out[-1] = (out[-1][0], b)
            continue
        while b - a > max_bars:
            step = 8 if b - a - 8 >= min_bars else b - a - min_bars
            out.append((a, a + step))
            a += step
        out.append((a, b))
    result = []
    for a, b in out:
        label = labels.get(a, '?')
        earlier = next((k for k, r in enumerate(result) if r[2] == label and label != '?'), None)
        result.append((a, b, label, earlier))
    return result


def describe_section(table, a, b, features):
    rows = table[a:b]
    raw = [r['raw'] for r in rows]

    def mean(k):
        return sum(r[k] for r in raw) / len(raw)
    parts = [f"level {mean('mix_db'):.0f} dB"]
    drums = mean('drums_db')
    parts.append('no drums' if drums < -30 else f"drums {drums:.0f} dB")
    if mean('kick_on_beats') >= 3:
        parts.append('kick on the beats')
    if mean('snare_on_backbeat') >= 1.5:
        parts.append('backbeat')
    if mean('half_time') > .5:
        parts.append('half time')
    sung = mean('vocal_presence')
    parts.append(f'singing {sung * 100:.0f}%' if sung > .15 else 'instrumental')
    if mean('hats') >= 6:
        parts.append('busy hats')
    fills = sum(r['flag_fill'] for r in raw)
    if fills:
        parts.append(f'{fills:.0f} fill bars')
    if any(r['riser_into_next'] for r in raw[-2:]):
        parts.append('a riser into the next section')
    if any(r['roll_into_next'] for r in raw[-2:]):
        parts.append('a snare roll into the next section')
    if raw and raw[0]['jump_db'] >= 6:
        parts.append(f"starts on a {raw[0]['jump_db']:+.0f} dB jump")
    if b < len(table) and table[b]['raw']['jump_db'] >= 6:
        parts.append(f"the next section jumps {table[b]['raw']['jump_db']:+.0f} dB: leave its last bar empty")
    return ', '.join(parts)


def advise(features, model, chart=None, sections=(), study=None, top=3, length=4, exclude=None, bars=False):
    """Lines of the report: section by section, and with `bars` the bar-by-bar table."""
    sys.path.insert(0, str(HERE))
    import chart_patterns as cp
    table = music_table(features)
    probs = [predict(model, row) for row in table]
    base = {t: max(1e-6, sum(p[t] for p in probs) / len(probs)) for t in model['targets']}
    labels = chart_labels(chart[0], chart[1], len(table)) if chart else None
    lines = ['Section by section. "Model" is how much more likely than an average bar of this song a built-in charter '
             'is to put each thing here (1.0 = average), from music alone: the models are weak except for rests '
             '(docs/patterns.md, "What the music decides"), so read them as hints. "Built-in passages" are the most '
             'similar music in the built-in charts and what they did there: block kind (one verb, two, all three, air) '
             'and leading figure. The level\'s identity decides the rest.']
    secs = song_sections(features)
    number = cp.Grid.from_features(features).number      # bar numbers as chart_patterns prints them
    for k, (a, b, label, earlier) in enumerate(secs):
        row = table[a]
        lines.append('')
        head = f"Section {k + 1} ({label}) bars {number(a)}-{number(b - 1)} {row['time']:.1f}-{table[b - 1]['end']:.1f}s: "
        head += describe_section(table, a, b, features)
        if earlier is not None:
            ea, eb = secs[earlier][0], secs[earlier][1]
            head += f'. Returns section {earlier + 1} (bars {number(ea)}-{number(eb - 1)}): keep its verb, change the figure'
        lines.append(head)
        ratio = {t: sum(probs[i][t] for i in range(a, b)) / (b - a) / base[t] for t in model['targets']}
        lines.append('  model: ' + ', '.join(f'{SHORT.get(t, t)} {ratio[t]:.1f}' for t in SHOW if t in ratio))
        if labels:
            c = Counter()
            ideas = Counter()
            for i in range(a, b):
                for v in labels[i]['verbs']:
                    c[v] += 1
            rows = (chart[2] if len(chart) > 2 else {})
            for i in range(a, b):
                if i in rows:
                    ideas[cp.idea_of(rows[i])] += 1
            verbs = ' '.join(f'{v}{n}' for v, n in sorted(c.items()))
            lines.append(f"  chart now: bars with {verbs or 'nothing'}; enemies {sum(labels[i]['enemies'] for i in range(a, b))}"
                         + (f"; ideas {', '.join(f'{x} {n}' for x, n in ideas.most_common(3))}" if ideas else ''))
        if study:
            picks = nearest_passages(features, a, min(length, b - a), study, top=max(top, 10), exclude=exclude,
                                     per_scene=1)
            kinds, ideas = vote(picks)
            lines.append('  built-in passages like it were given to: ' + ', '.join(f'{x} {n}' for x, n in kinds.most_common())
                         + ('; leading figures ' + ', '.join(f'{x} {n}' for x, n in ideas.most_common(4)) if ideas else ''))
            for p in picks[:top]:
                lines.append(f"    {p['scene']} bar {p['bar']} ({p['time']:.1f}s, {p['bpm']:.0f} BPM, distance "
                             f"{p['distance']:.2f}): {p['kind']}, {p['idea']}")
                for bar, step, text in p['bars']:
                    lines.append(f'        step {step:g}: {text}')
    if bars:
        lines += ['', 'Bar by bar: model ratios (' + ', '.join(f'{SHORT[t]} {TARGETS[t]}' for t in SHOW) + ').',
                  '  bar   time  level ' + ''.join(f'{SHORT[t]:>6}' for t in SHOW) + ('  chart' if labels else '')]
        for i, (row, p) in enumerate(zip(table, probs)):
            cells = ''.join(f'{p[t] / base[t]:6.1f}' for t in SHOW)
            chart_text = f"  {labels[i]['verbs'] or '-':<4}{labels[i]['enemies']:2d}" if labels else ''
            lines.append(f"  {number(i):3d} {row['time']:7.2f} {row['raw']['mix_db']:6.1f}{cells}{chart_text}")
    if labels:
        lines.append('')
        for t in ('strike', 'strike_run', 'dodge', 'rest', 'wall', 'height_change', 'side_switch'):
            expected = sum(p[t] for p in probs)
            actual = sum(lab[t] for lab in labels)
            lines.append(f'  {TARGETS[t]:<45} an average built-in chart: about {expected:5.1f} bars; this chart {actual:3d}')
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('features', help="the song's features JSON (tools/song_features.py)")
    parser.add_argument('--track', help="a registered level: show what its chart does in each section")
    parser.add_argument('--similar', action='store_true', help='nearest built-in passages for each section')
    parser.add_argument('--bars', action='store_true', help='add the bar-by-bar table')
    parser.add_argument('--study', default=str(DEFAULT_STUDY), help='the study folder (built-in charts and features)')
    parser.add_argument('--length', type=int, default=4, help='bars per retrieved passage (default 4)')
    parser.add_argument('--top', type=int, default=3, help='passages printed per section (default 3)')
    parser.add_argument('--exclude', help='a built-in scene to leave out of the retrieval (when testing on it)')
    args = parser.parse_args(argv)
    model = load_model()
    if model is None:
        raise SystemExit(f'No model at {MODEL}.')
    features = json.loads(Path(args.features).read_text())
    chart, sections = None, ()
    if args.track:
        sys.path.insert(0, str(HERE))
        import chart_patterns as cp
        events, info, _ = cp.read_track(args.track, features.get('duration'))
        grid = cp.Grid.from_features(features)
        result = cp.analyse(events, grid, info)
        chart = (events, grid, {r['bar']: r for r in result['bars']})
        sections = info.get('sections', ())
    print('\n'.join(advise(features, model, chart, sections, study=args.study if args.similar else None,
                           top=args.top, length=args.length, exclude=args.exclude, bars=args.bars)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
