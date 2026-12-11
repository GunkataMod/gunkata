"""The pattern library: passages of the built-in levels, cut, tagged and searched on the player's own computer.

    python3 -m gunkata study patterns index                       # after `study` (charts): writes <study>/patterns/
    python3 -m gunkata study patterns search --moves "0 shot, 1 shot, 2 punch, 3 duck"
    python3 -m gunkata study patterns search --figure duck_punch --gaps 1
    python3 -m gunkata study patterns search --braid --tempo 128
    python3 -m gunkata study patterns search --tags --where above,below --min-moves 4
    python3 -m gunkata study patterns remix --level LEVEL --at SECONDS --moves "0 shot, 1 punch, 2 lean-left"
    python3 -m gunkata study patterns figures                     # the named figures and their shipped templates

The index reads the charts `python3 -m gunkata study` wrote from the player's own game (the Quest file, or a Steam
folder: `--only charts` is enough) and writes, under <study>/patterns/: one event list per chart (events/), every
passage of a few bars, sliding by a bar, with its tags (passages.jsonl), and INDEX.json. It never writes inside the
repository's tracked tree. What it writes, and what search and remix print, is the game's chart data: it stays on
this computer (local-data/, local-scenes/), and is never committed, pasted or uploaded.

The events. Every enemy is one event at its cue: a punch when it is a shield guard or stands within reach (5.5 m
ahead or less, 2 m or less to the side, not raised), a shot otherwise. Obstacles at one instant are one dodge: a duck
(bars and tunnels) or a lean, with the side the body goes (posts on the left send it right; a post in the middle,
or posts on both sides, leave it free: side C). Positions are where the enemy stands at its cue, in metres from the
player then: x to the right, y up from the track, ahead (z) along it. Arrival comes from the behaviour's name (run,
pop, drop, fly, ride, fixed); the tier from the enemy type, in this project's names (grunt one hit, elite two, brute
four, jackal a shield guard, ghost a rider, bomb, turret, boss).

The search ranks windows of the charts against part of a body score: a list of timed moves in beats (from a design,
or from tools/tap_moments.py's cue list, whose tap words count as any move). Rhythm cost: the score's notes and a
window's cues are aligned in order; each matched pair costs its distance in beats plus a verb penalty, each note with
no cue costs 1, each extra cue 0.5. Figures are named tests on a short stretch of a chart (docs/lessons/figures.md);
their matches are ranked by how close their gaps are to the ones asked for (--gaps) or, without them, to the shipped
template's median gaps. The braid search finds the densest stretches that mix shots, punches and dodges.

Remix fits one found passage onto the score's onsets: each note takes the cue the alignment gave it, with its
enemies and obstacle, and every change is written beside it (a verb turned, a stand borrowed from another cue, a cue
dropped). It prints a suggestion table, not a chart: the designer places the men in their places (CLAUDE.md, step 4).

Without an index, search says so and prints the shipped templates (gunkata/data/reference/figures.json): pooled
numbers only, no level and no passage.
"""
import argparse
import bisect
import csv
import json
import math
import re
import statistics
import sys
from pathlib import Path

from . import common as C

FORMAT = 'gunkata.patterns/1'
SKIP_SCENES = ('Tutorial', 'HeathTest', 'EnemyTestBed', 'QuickGame')    # scenes that are not levels
DEPTH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
PILLAR_X = {'Center': 0.0, 'Left': -0.375, 'Right': 0.375, 'FarLeft': -0.6, 'FarRight': 0.6,
            'EvenMoreLeft': -0.7, 'EvenMoreRight': 0.7}
NAMES = {'Normal': 'grunt', 'Tough': 'elite', 'ChuckNorris': 'brute', 'Shield': 'jackal', 'Mounted Enemy': 'ghost',
         'FlyingBomb': 'bomb', 'Normal Turret': 'turret', 'Minigun Turret': 'turret', 'Boss': 'boss',
         'Trap Enemy': 'trap'}
HITS = {'grunt': 1, 'elite': 2, 'brute': 4, 'jackal': 1, 'ghost': 1, 'bomb': 1, 'turret': 1, 'boss': 0, 'trap': 1}
FAMILY = {'shot': 'shot', 'punch': 'punch', 'duck': 'dodge', 'leanL': 'dodge', 'leanR': 'dodge', 'lean': 'dodge'}
DODGES = ('duck', 'leanL', 'leanR', 'lean')
TEMPO_BANDS = ((0, 110, 'under 110 BPM'), (110, 130, '110 to 130 BPM'), (130, 150, '130 to 150 BPM'),
               (150, 999, '150 BPM and over'))
HELD = 0.6                # beats: a dodge of the same kind this soon after another is held, not a new move
MIN_LEVELS = 5            # a template's numbers are shipped only when its figure is found in this many levels
MIN_MATCHES = 20          # ... and this many times
MOVE_WORDS = {
    'shot': 'shot', 'shoot': 'shot', 's': 'shot', 'punch': 'punch', 'whip': 'punch', 'p': 'punch',
    'duck': 'duck', 'squat': 'duck', 'd': 'duck', 'lean': 'lean', 'dodge': 'dodge',
    'lean-left': 'leanL', 'leanl': 'leanL', 'lean_left': 'leanL', 'dodge-left': 'leanL', 'l': 'leanL',
    'lean-right': 'leanR', 'leanr': 'leanR', 'lean_right': 'leanR', 'dodge-right': 'leanR', 'r': 'leanR',
    'tap': 'any', 'big': 'any', 'held': 'any', 'change': 'any', 'hit': 'any', 'any': 'any', 'x': 'any',
}
PREFIX_WORDS = (('sweep', 'shot'), ('snap', 'shot'), ('shot', 'shot'), ('punch', 'punch'), ('whip', 'punch'))
SKIP_WORDS = ('rest', 'hold', 'travel', 'rise', 'stand')


class PatternError(RuntimeError):
    """The pattern library cannot do what was asked (no index, a bad score, a path inside the tracked tree)."""


# ------------------------------------------------------------------------------------------------ paths

def study_dir(path=None):
    return C.check_out(path or C.default_dir())


def patterns_dir(study=None):
    return study_dir(study) / 'patterns'


def check_private(path):
    """Refuse an output inside the tracked tree: only local-data/, local-scenes/ or outside the repository."""
    path = Path(path).expanduser().resolve()
    repo = C.REPO.resolve()
    if path == repo or repo in path.parents:
        if not any(path == repo / d or (repo / d) in path.parents for d in ('local-data', 'local-scenes')):
            raise PatternError('this output holds the game\'s chart data: write it under local-scenes/ or local-data/, '
                               'or outside the repository, not to %s' % path)
    return path


# ------------------------------------------------------------------------------------------------ events

def _bpm_at(sections, t):
    bpm = sections[0]['bpm'] if sections else 120.0
    for s in sections:
        if s.get('startTime', 0.0) <= t + 1e-6:
            bpm = s['bpm']
    return float(bpm)


def arrival_of(seq, etype):
    s = (seq or '').lower()
    if 'robotland' in s:
        return 'drop'
    if 'flying' in s or etype == 'FlyingBomb':
        return 'fly'
    if 'gallop' in s or 'horse' in s or etype == 'Mounted Enemy':
        return 'ride'
    if 'turret' in (etype or '').lower():
        return 'fixed'
    if any(w in s for w in ('run', 'walk', 'strafe', 'crawl', 'roadie', '__defaultenemysequence')):
        return 'run'
    return 'pop'


def band_of(z):
    return 'close' if z <= 5.5 else 'near' if z <= 9 else 'mid' if z <= 16 else 'far'


def height_of(y):
    return 'above' if y >= 2 else 'below' if y <= -1 else 'level'


def side_of(x):
    return 'L' if x < -1.5 else 'R' if x > 1.5 else 'C'


def _lean_side(xs):
    """The side the body goes past posts at these x: posts on the left send it right."""
    left = any(x < -0.05 for x in xs)
    right = any(x > 0.05 for x in xs)
    if left and not right:
        return 'R'
    if right and not left:
        return 'L'
    return 'C'


def chart_events(chart):
    """(level, difficulty, events): one event per enemy and one per dodge (obstacles at one instant), by time."""
    meta = chart['meta']
    secs = sorted(meta.get('tempoSections') or [], key=lambda s: s.get('startTime', 0.0))
    out = []
    for g in chart['beats']:
        t = float(g['time'])
        bpm = _bpm_at(secs, t)
        b = float(g['beat']) if g.get('beat') is not None else t * bpm / 60.0
        for e in g.get('targets', []):
            c, r = e['placement'][:2]
            o = e.get('offset') or [0, 0, 0]
            x, y, z = 3.0 * c + o[0], 4.0 * r + o[1], DEPTH.get(e.get('distance'), 12.0) + o[2]
            et = e.get('enemyType')
            name = NAMES.get(et, str(et).lower())
            close = et == 'Shield' or (z <= 5.5 and abs(x) <= 2.0 and y < 1)
            out.append(dict(t=round(t, 4), b=round(b, 4), bpm=bpm, verb='punch' if close else 'shot', name=name,
                            hits=HITS.get(name, 1), type=et, seq=e.get('sequence') or '',
                            arrival=arrival_of(e.get('sequence'), et), guard=et == 'Shield',
                            x=round(x, 2), y=round(y, 2), z=round(z, 2), band=band_of(z), height=height_of(y),
                            side=side_of(x), fires=bool(e.get('fireTimes'))))
        obs = list(g.get('obstacles', [])) + list(g.get('dynamicObstacles', []))
        ducks = [o for o in obs if str(o.get('type', '')).startswith(('Limbo', 'Tunnel'))]
        leans = [o for o in obs if o not in ducks]
        if ducks:
            out.append(dict(t=round(t, 4), b=round(b, 4), bpm=bpm, verb='duck', name='bar',
                            type=ducks[0].get('type'), seq='', arrival='', x=0.0, y=0.0, z=0.0, side='C'))
        if leans:
            xs = [PILLAR_X.get(o['placement'], 0.0) if 'placement' in o else (o.get('localOffset') or [0])[0]
                  for o in leans]
            side = _lean_side(xs)
            out.append(dict(t=round(t, 4), b=round(b, 4), bpm=bpm, verb='lean' + ('' if side == 'C' else side),
                            name='post', type=leans[0].get('type'), seq=','.join(sorted(
                                str(o.get('placement', 'dynamic')) for o in leans)),
                            arrival='', x=0.0, y=0.0, z=0.0, side=side))
    out.sort(key=lambda e: (e['b'], e['verb']))
    last = {}
    for e in out:                       # a bar or post right after one of the same kind keeps the body where it is
        if e['verb'] in DODGES:
            prev = last.get(e['verb'])
            e['held'] = prev is not None and e['b'] - prev <= HELD + 1e-6
            last[e['verb']] = e['b']
    return meta.get('scene'), meta.get('difficulty'), out


def is_dodge(e):
    return e['verb'] in DODGES


def is_lean(e):
    return e['verb'].startswith('lean')


def onsets(events):
    """Events grouped by instant (within 0.02 beat): [{'b','t','bpm','verbs','events'}]. A held dodge (a bar or
    post right after one of the same kind) is no new move: it is left out."""
    out = []
    for e in events:
        if e.get('held'):
            continue
        if out and abs(e['b'] - out[-1]['b']) <= 0.02:
            out[-1]['events'].append(e)
            out[-1]['verbs'].add(e['verb'])
        else:
            out.append({'b': e['b'], 't': e['t'], 'bpm': e['bpm'], 'verbs': {e['verb']}, 'events': [e]})
    return out


# ------------------------------------------------------------------------------------------------ tags

def tags(events, bars):
    """The tags of a stretch of events (a passage) of `bars` bars. Held dodges are not counted."""
    events = [e for e in events if not e.get('held')]
    ons = onsets(events)
    enemies = [e for e in events if e['verb'] in ('shot', 'punch')]
    fam = [frozenset(FAMILY[v] for v in o['verbs']) for o in ons]
    switches = sum(1 for a, b in zip(fam, fam[1:]) if a != b)
    families = set().union(*fam) if fam else set()
    gaps = [round(b['b'] - a['b'], 3) for a, b in zip(ons, ons[1:])]
    count = lambda key, val: sum(1 for e in enemies if e[key] == val)
    return {
        'onsets': len(ons), 'moves_per_bar': round(len(ons) / bars, 2), 'families': sorted(families),
        'switches': switches, 'braid': braid_score(len(ons), bars, len(families), switches),
        'verbs': ' '.join('+'.join(sorted(o['verbs'])) for o in ons), 'gaps': gaps,
        'enemies': len(enemies), 'shots': sum(1 for e in events if e['verb'] == 'shot'),
        'punches': sum(1 for e in events if e['verb'] == 'punch'),
        'ducks': sum(1 for e in events if e['verb'] == 'duck'),
        'leans_left': sum(1 for e in events if e['verb'] == 'leanL'),
        'leans_right': sum(1 for e in events if e['verb'] == 'leanR'),
        'leans_free': sum(1 for e in events if e['verb'] == 'lean'),
        'ahead': sum(1 for e in enemies if e['side'] == 'C' and e['height'] == 'level'),
        'above': count('height', 'above'), 'below': count('height', 'below'),
        'left': count('side', 'L'), 'right': count('side', 'R'),
        'close': count('band', 'close'), 'near': count('band', 'near'), 'mid': count('band', 'mid'),
        'far': count('band', 'far'),
        'run': count('arrival', 'run'), 'pop': count('arrival', 'pop'), 'drop': count('arrival', 'drop'),
        'fly': count('arrival', 'fly'), 'ride': count('arrival', 'ride'),
        'guards': sum(1 for e in enemies if e['guard']),
        'grunt': count('name', 'grunt'), 'elite': count('name', 'elite'), 'brute': count('name', 'brute'),
    }


def braid_score(n_onsets, bars, n_families, switches):
    """Moves a bar, weighted by how many of shot, punch and dodge are in it and how often the verb changes."""
    if not n_onsets:
        return 0.0
    rate = switches / max(1, n_onsets - 1)
    return round(n_onsets / bars * n_families / 3.0 * (0.5 + 0.5 * rate), 3)


# ------------------------------------------------------------------------------------------------ index

def chart_files(study, difficulty='Hard'):
    charts = study / 'charts'
    if not charts.is_dir():
        return []
    out = []
    for f in sorted(charts.glob('*_%s.json' % difficulty)):
        if f.name.startswith(SKIP_SCENES):
            continue
        out.append(f)
    return out


def build_index(study=None, difficulty='Hard', bars=2, log=print):
    """Cut every chart of the study into passages of `bars` bars, sliding by one bar; write <study>/patterns/."""
    study = study_dir(study)
    files = chart_files(study, difficulty)
    if not files:
        raise PatternError('no charts in %s: run `python3 -m gunkata study --game-file ...` first (the charts step is '
                           'enough: --only charts)' % (study / 'charts'))
    out = study / 'patterns'
    (out / 'events').mkdir(parents=True, exist_ok=True)
    levels, n_pass = [], 0
    with open(out / 'passages.jsonl', 'w') as fp:
        for f in files:
            chart = json.loads(f.read_text())
            level, diff, ev = chart_events(chart)
            (out / 'events' / f.name).write_text(json.dumps({'format': FORMAT, 'level': level, 'difficulty': diff,
                                                             'events': ev}, separators=(',', ':')))
            levels.append(level)
            if not ev:
                continue
            last = ev[-1]['b']
            start = 0.0
            while start <= last:
                stretch = [e for e in ev if start <= e['b'] < start + 4 * bars]
                if stretch:
                    rec = {'level': level, 'difficulty': diff, 'bar': int(start // 4) + 1, 'beat': start,
                           't': stretch[0]['t'], 'bpm': stretch[0]['bpm']}
                    rec.update(tags(stretch, bars))
                    fp.write(json.dumps(rec, separators=(',', ':')) + '\n')
                    n_pass += 1
                start += 4
    (out / 'INDEX.json').write_text(json.dumps({'format': FORMAT, 'difficulty': difficulty, 'bars': bars,
                                                'levels': levels, 'passages': n_pass}, indent=1))
    log('%d charts, %d passages of %d bars -> %s' % (len(levels), n_pass, bars, out))
    return out


def load_index(study=None):
    """{level: events} from <study>/patterns/events, or None when there is no index."""
    p = patterns_dir(study)
    if not (p / 'INDEX.json').is_file():
        return None
    meta = json.loads((p / 'INDEX.json').read_text())
    out = {}
    for f in sorted((p / 'events').glob('*.json')):
        d = json.loads(f.read_text())
        if d.get('difficulty') == meta.get('difficulty'):
            out[d['level']] = d['events']
    return out


def load_passages(study=None):
    p = patterns_dir(study) / 'passages.jsonl'
    if not p.is_file():
        return None
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


# ------------------------------------------------------------------------------------------------ score

def move_word(token):
    w = token.strip().lower()
    if w in SKIP_WORDS:
        return None
    if w in MOVE_WORDS:
        return MOVE_WORDS[w]
    for prefix, verb in PREFIX_WORDS:
        if w.startswith(prefix):
            return verb
    if w.startswith('lean') or w.startswith('dodge'):
        return 'leanL' if 'left' in w else 'leanR' if 'right' in w else 'lean'
    raise PatternError('unknown move %r: use shot, punch, duck, lean, lean-left, lean-right, dodge or any (tap)' % token)


def parse_moves(text):
    """[(beat, verb)] from 'BEAT VERB, BEAT VERB' (also BEAT:VERB, one a line)."""
    out = []
    for part in re.split(r'[,;\n]+', text):
        part = part.strip()
        if not part:
            continue
        m = re.match(r'^(-?\d+(?:\.\d+)?)\s*[: ]\s*([A-Za-z][\w-]*)', part)
        if not m:
            raise PatternError('cannot read %r: write a beat then a move, e.g. "2.5 duck"' % part)
        verb = move_word(m.group(2))
        if verb:
            out.append((float(m.group(1)), verb))
    if not out:
        raise PatternError('the score has no moves')
    return sorted(out)


def read_score(path, bpm, offset=0.0, start=None, stop=None):
    """[(beat, verb)] from a cue list in seconds (`SECONDS MOVE ...`, tools/cue_track.py --moves and
    tools/tap_moments.py's .cues.txt) or a JSON list of {"t": seconds, "move": word}; beats from the score's start."""
    if not bpm:
        raise PatternError('a score in seconds needs the song\'s --bpm (and --offset, the time of beat 0)')
    text = Path(path).read_text()
    rows = []
    if text.lstrip().startswith('['):
        for r in json.loads(text):
            rows.append((float(r['t']), str(r.get('move') or r.get('kind') or 'any')))
    else:
        for line in text.splitlines():
            m = re.match(r'^\s*(\d+(?:\.\d+)?)\s+([A-Za-z][\w-]*)', line)
            if m:
                rows.append((float(m.group(1)), m.group(2)))
    out = []
    for t, word in rows:
        if (start is not None and t < start) or (stop is not None and t > stop):
            continue
        verb = move_word(word)
        if verb:
            out.append(((t - offset) * bpm / 60.0, verb))
    if not out:
        raise PatternError('no moves in %s%s' % (path, ' between those times' if start or stop else ''))
    b0 = math.floor(out[0][0] * 4 + 1e-6) / 4
    return sorted((round(b - b0, 3), v) for b, v in out)


def group_score(score):
    out = []
    for b, v in score:
        if out and abs(b - out[-1][0]) <= 0.02:
            out[-1][1].add(v)
        else:
            out.append((b, {v}))
    return out


# ------------------------------------------------------------------------------------------------ alignment

def verb_cost(want, have):
    """0 when the cue does what the note asks; up to 1 when it does something else."""
    total = 0.0
    for v in want:
        best = 1.0
        for h in have:
            if v == 'any' or v == h:
                c = 0.0
            elif v == 'dodge' and h in DODGES:
                c = 0.0
            elif v in DODGES and h in DODGES:
                c = 0.25 if 'lean' in (v, h) and v != 'duck' and h != 'duck' else 0.5
            elif {v, h} == {'shot', 'punch'}:
                c = 0.75
            else:
                c = 1.0
            best = min(best, c)
        total += best
    extra = max(0, len(have) - len(want)) * 0.1
    return total / len(want) + extra


MISS, EXTRA = 1.0, 0.5
COST_PER_NOTE = 0.5


def align(query, window, pos_q, pos_w):
    """Order-keeping alignment of query notes and window cues (first to first). -> (cost, [(k, j or None)])."""
    n, m = len(query), len(window)
    INF = float('inf')
    D = [[INF] * (m + 1) for _ in range(n + 1)]
    P = [[None] * (m + 1) for _ in range(n + 1)]
    D[1][1] = abs(pos_q[0] - pos_w[0]) + verb_cost(query[0][1], window[0]['verbs'])
    P[1][1] = 'M'
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if i == 1 and j == 1:
                continue
            best, how = INF, None
            if i > 1 and j > 1 and D[i - 1][j - 1] < INF:
                c = D[i - 1][j - 1] + abs(pos_q[i - 1] - pos_w[j - 1]) + verb_cost(query[i - 1][1], window[j - 1]['verbs'])
                best, how = c, 'M'
            if i > 1 and D[i - 1][j] + MISS < best:
                best, how = D[i - 1][j] + MISS, 'Q'
            if j > 1 and D[i][j - 1] + EXTRA < best:
                best, how = D[i][j - 1] + EXTRA, 'W'
            D[i][j], P[i][j] = best, how
    i, j, pairs = n, m, []
    while i >= 1 and j >= 1 and P[i][j]:
        how = P[i][j]
        if how == 'M':
            pairs.append((i - 1, j - 1)); i -= 1; j -= 1
        elif how == 'Q':
            pairs.append((i - 1, None)); i -= 1
        else:
            j -= 1
        if (i, j) == (0, 0):
            break
    return D[n][m], pairs[::-1]


def _positions(score, unit, bpm):
    if unit == 'seconds':
        return [b * 60.0 / bpm for b, _ in score]
    return [b for b, _ in score]


def rhythm_search(index, score, unit='beats', bpm=None, tempo=None, tempo_tol=10.0, max_cost=None, levels=None):
    """Every window of every level that fits the score -> [match], best first, overlapping windows of a level merged."""
    query = group_score(score)
    span = query[-1][0] - query[0][0]
    max_cost = max_cost if max_cost is not None else COST_PER_NOTE * len(query)
    pos_q = _positions([(b - query[0][0], None) for b, _ in query], unit, bpm or 120.0)
    hits = []
    for level, ev in index.items():
        if levels and level not in levels:
            continue
        ons = onsets(ev)
        bs = [o['b'] for o in ons]
        ts = [o['t'] for o in ons]
        for i, o in enumerate(ons):
            if tempo and abs(o['bpm'] - tempo) > tempo_tol:
                continue
            if unit == 'seconds':
                end = bisect.bisect_right(ts, o['t'] + span * 60.0 / (bpm or 120.0) + 0.3)
                win = ons[i:end]
                pos_w = [w['t'] - o['t'] for w in win]
            else:
                end = bisect.bisect_right(bs, o['b'] + span + 0.5)
                win = ons[i:end]
                pos_w = [w['b'] - o['b'] for w in win]
            if len(win) < max(1, len(query) // 3):
                continue
            cost, pairs = align(query, win, pos_q, pos_w)
            if cost <= max_cost:
                hits.append({'level': level, 'cost': round(cost, 3), 'onsets': win, 'pairs': pairs,
                             't': o['t'], 'b': o['b'], 'bpm': o['bpm']})
    return merge_overlaps(sorted(hits, key=lambda h: (h['cost'], h['level'], h['t'])))


def merge_overlaps(hits):
    kept, taken = [], {}
    for h in hits:
        lo, hi = h['onsets'][0]['t'], h['onsets'][-1]['t']
        spans = taken.setdefault(h['level'], [])
        if any(lo <= b and a <= hi for a, b in spans):
            continue
        spans.append((lo, hi))
        kept.append(h)
    return kept


# ------------------------------------------------------------------------------------------------ figures

def _W(ev, b0, b1):
    return [e for e in ev if b0 <= e['b'] < b1]


def _first(ev, b0, b1, test):
    for e in _W(ev, b0, b1):
        if test(e):
            return e
    return None


def fig_duck_punch(ev, i):
    e = ev[i]
    if e['verb'] != 'duck':
        return None
    p = _first(ev, e['b'] + .5, e['b'] + 2.5, lambda x: x['verb'] == 'punch')
    return [e, p] if p else None


def fig_duck_lean(ev, i):
    e = ev[i]
    if e['verb'] != 'duck':
        return None
    p = _first(ev, e['b'] + 1, e['b'] + 2.5, is_lean)
    return [e, p] if p else None


def fig_lean_punch_follow(ev, i):
    """a lean, then within 2 beats a punch on the side the body went to (or straight ahead)"""
    e = ev[i]
    if e['verb'] not in ('leanL', 'leanR'):
        return None
    want = -1 if e['verb'] == 'leanL' else 1
    p = _first(ev, e['b'] + .25, e['b'] + 2, lambda x: x['verb'] == 'punch')
    return [e, p] if p and p['x'] * want >= -0.1 else None


def fig_duck_punch_punch(ev, i):
    e = ev[i]
    if e['verb'] != 'duck':
        return None
    p1 = _first(ev, e['b'] + .5, e['b'] + 1.6, lambda x: x['verb'] == 'punch')
    if not p1:
        return None
    p2 = _first(ev, p1['b'] + 2, p1['b'] + 4.2, lambda x: x['verb'] == 'punch')
    return [e, p1, p2] if p2 else None


def fig_duck_in_lean_run(ev, i):
    e = ev[i]
    if e['verb'] != 'duck':
        return None
    a = [x for x in _W(ev, e['b'] - 2.5, e['b'] - .5) if is_lean(x)]
    b = _first(ev, e['b'] + .5, e['b'] + 2.5, is_lean)
    return [a[-1], e, b] if a and b else None


def fig_shots_in_lean_run(ev, i):
    e = ev[i]
    if not is_lean(e):
        return None
    s = _first(ev, e['b'] + .4, e['b'] + 2, lambda x: x['verb'] == 'shot')
    n = _first(ev, e['b'] + .5, e['b'] + 2.5, is_dodge)
    return [e, s, n] if s and n and s['b'] < n['b'] else None


def fig_shot_lean_punch(ev, i):
    e = ev[i]
    if not is_lean(e):
        return None
    nxt = _first(ev, e['b'] + .5, e['b'] + 6, lambda x: x['verb'] == 'punch' or is_dodge(x))
    s = _first(ev, e['b'] + .5, e['b'] + 5, lambda x: x['verb'] == 'shot')
    if nxt and nxt['verb'] == 'punch' and s and s['b'] < nxt['b']:
        return [e, s, nxt]
    return None


def _raised_line(ev, e, beats, n):
    if e['verb'] != 'shot' or e['y'] < 2:
        return None
    line = [x for x in _W(ev, e['b'], e['b'] + beats) if x['verb'] == 'shot' and x['y'] >= 2]
    return line if len(line) >= n else None


def fig_row_then_guard(ev, i):
    """a raised row of 4+ shots inside 6 beats, then a shield guard by its end"""
    line = _raised_line(ev, ev[i], 6, 4)
    if not line:
        return None
    end = line[-1]['b']
    g = _first(ev, end - 2, end + 5, lambda x: x.get('guard'))
    return [line[0], line[-1], g] if g else None


def fig_row_rusher_duck(ev, i):
    line = _raised_line(ev, ev[i], 6, 5)
    if not line or max(x['x'] for x in line) - min(x['x'] for x in line) < 6:
        return None
    end = line[-1]['b']
    p = _first(ev, end, end + 6, lambda x: x['verb'] == 'punch')
    d = _first(ev, end, end + 6, lambda x: x['verb'] == 'duck')
    return [line[0], line[-1], p, d] if p and d and p['b'] < d['b'] else None


def fig_sweep_then_rusher(ev, i):
    e = ev[i]
    if e['verb'] != 'shot':
        return None
    sw = [x for x in _W(ev, e['b'], e['b'] + 5) if x['verb'] == 'shot']
    if len(sw) < 4:
        return None
    xs = [x['x'] for x in sw]
    if not (xs == sorted(xs) or xs == sorted(xs, reverse=True)) or abs(xs[-1] - xs[0]) < 5:
        return None
    end = sw[-1]['b']
    p = _first(ev, end, end + 3, lambda x: x['verb'] == 'punch' and x['arrival'] == 'run')
    return [sw[0], sw[-1], p] if p else None


def fig_punch_chain(ev, i):
    e = ev[i]
    if e['verb'] != 'punch':
        return None
    p = [e]
    for x in _W(ev, e['b'] + .5, e['b'] + 8):
        if x['verb'] == 'punch' and 1.8 <= x['b'] - p[-1]['b'] <= 3.2:
            p.append(x)
    return p[:3] if len(p) >= 3 else None


def fig_drop_after_row(ev, i):
    e = ev[i]
    if e['arrival'] != 'drop':
        return None
    line = [x for x in _W(ev, e['b'] - 6, e['b']) if x['verb'] == 'shot' and x['y'] >= 2]
    return [line[0], e] if len(line) >= 3 else None


def fig_drop_sweep(ev, i):
    """four or more drop-ins 0.5 to 1.1 s apart (the first of a run only)"""
    e = ev[i]
    if e['arrival'] != 'drop' or e['verb'] != 'shot':
        return None
    drops = [x for x in ev if x['arrival'] == 'drop' and x['verb'] == 'shot']
    k = next(n for n, x in enumerate(drops) if x is e)
    if k and .5 <= e['t'] - drops[k - 1]['t'] <= 1.1:
        return None
    run = [e]
    for x in drops[k + 1:]:
        if .5 <= x['t'] - run[-1]['t'] <= 1.1:
            run.append(x)
        elif x['t'] - run[-1]['t'] > 1.1:
            break
    return run if len(run) >= 4 else None


def fig_low_row_raised_heavy(ev, i):
    e = ev[i]
    if e['verb'] != 'shot' or e['y'] > -1:
        return None
    line = [x for x in _W(ev, e['b'], e['b'] + 6) if x['verb'] == 'shot' and x['y'] < -1]
    if len(line) < 3:
        return None
    hv = _first(ev, line[-1]['b'], line[-1]['b'] + 4,
                lambda x: x['verb'] == 'shot' and x['y'] >= 2 and x['hits'] >= 2)
    return [line[0], line[-1], hv] if hv else None


def fig_shot_before_duck(ev, i):
    """a shot due 0.25 to 0.5 s before a duck, the man low (y 0.5 or less) and 7 m or more ahead"""
    s = ev[i]
    if s['verb'] != 'shot' or s['y'] > .5 or s['z'] < 7:
        return None
    d = next((x for x in ev[i + 1:] if x['verb'] == 'duck' and .25 <= x['t'] - s['t'] <= .5), None)
    return [s, d] if d else None


def fig_shot_before_lean(ev, i):
    """a shot due 0.25 to 0.5 s before a lean, on the side the lean goes to, 6 m or more ahead"""
    s = ev[i]
    if s['verb'] != 'shot' or s['z'] < 6:
        return None
    for x in ev[i + 1:]:
        if x['t'] - s['t'] > .5:
            break
        if x['verb'] in ('leanL', 'leanR') and x['t'] - s['t'] >= .25:
            go = -1 if x['verb'] == 'leanL' else 1
            if s['x'] * go > .8:
                return [s, x]
    return None


def fig_lean_shot_duck(ev, i):
    """a shot between a lean (0.32 s or more after it) and a duck (0.25 to 0.5 s before it), low and far"""
    hit = fig_shot_before_duck(ev, i)
    if not hit:
        return None
    s = hit[0]
    leans = [x for x in ev[:i] if x['verb'] in ('leanL', 'leanR') and .32 <= s['t'] - x['t'] <= 1.0]
    return [leans[-1], s, hit[1]] if leans else None


def fig_last_duck(ev, i):
    e = ev[i]
    if e['verb'] != 'duck' or any(is_dodge(x) for x in ev[i + 1:]):
        return None
    pre = [x for x in _W(ev, e['b'] - 6, e['b']) if x['verb'] in ('shot', 'punch')]
    return [pre[-1], e] if pre else None


def fig_standing_guard(ev, i):
    e = ev[i]
    if not e.get('guard') or e['arrival'] != 'pop':
        return None
    p = [x for x in _W(ev, e['b'] - 3.5, e['b'] + 3.5) if x['verb'] == 'punch' and x is not e]
    return [e] + p[:1] if p else None


def fig_pingpong(ev, i):
    """lean one way and shoot on that side, then lean the other way and shoot on that side, inside 6 beats"""
    e = ev[i]
    if e['verb'] not in ('leanL', 'leanR'):
        return None
    go = -1 if e['verb'] == 'leanL' else 1
    s1 = _first(ev, e['b'] + .25, e['b'] + 1.6, lambda x: x['verb'] == 'shot' and x['x'] * go > .8)
    if not s1:
        return None
    other = 'leanR' if e['verb'] == 'leanL' else 'leanL'
    l2 = _first(ev, s1['b'] + .25, e['b'] + 4, lambda x: x['verb'] == other)
    if not l2:
        return None
    s2 = _first(ev, l2['b'] + .25, l2['b'] + 1.6, lambda x: x['verb'] == 'shot' and x['x'] * -go > .8)
    return [e, s1, l2, s2] if s2 else None


def fig_mirrored_pair(ev, i):
    """two shots due together (within a quarter beat) on opposite sides, mirror images within 1 m"""
    e = ev[i]
    if e['verb'] != 'shot' or e['x'] >= -1.5:
        return None
    for x in _W(ev, e['b'] - .25, e['b'] + .26):
        if x['verb'] == 'shot' and x['x'] > 1.5 and abs(x['x'] + e['x']) <= 1 and abs(x['y'] - e['y']) <= 1:
            return [e, x]
    return None


def fig_volley(ev, i):
    """three or more shots due inside half a beat (a pop-in volley), the first of a run only"""
    e = ev[i]
    if e['verb'] != 'shot':
        return None
    if any(x['verb'] == 'shot' for x in _W(ev, e['b'] - .5, e['b']) if x is not e):
        return None
    v = [x for x in _W(ev, e['b'], e['b'] + .5) if x['verb'] == 'shot']
    return v if len(v) >= 3 else None


# name: (test, what it is, gap unit)
FIGURES = {
    'duck_punch': (fig_duck_punch, 'a duck, then a punch 0.5 to 2.5 beats after', 'beats'),
    'duck_lean': (fig_duck_lean, 'a duck, then a lean 1 to 2.5 beats after', 'beats'),
    'lean_punch_follow': (fig_lean_punch_follow, 'a lean, then a punch on the side the body went to', 'beats'),
    'duck_punch_punch': (fig_duck_punch_punch, 'a duck, a punch just after it, a second punch 2 to 4 beats later',
                         'beats'),
    'duck_in_lean_run': (fig_duck_in_lean_run, 'lean, duck, lean, each within 2.5 beats: a duck inside a lean run',
                         'beats'),
    'shots_in_lean_run': (fig_shots_in_lean_run, 'a lean, a shot, the next dodge, all within 2.5 beats', 'beats'),
    'shot_lean_punch': (fig_shot_lean_punch, 'a lean, a shot, then a punch before any other dodge', 'beats'),
    'row_then_guard': (fig_row_then_guard, 'a raised row of 4+ shots, then a shield guard ending it', 'beats'),
    'row_rusher_duck': (fig_row_rusher_duck, 'a wide raised row of 5+, then a close runner, then a duck', 'beats'),
    'sweep_then_rusher': (fig_sweep_then_rusher, 'a sweep of 4+ shots one way, then a close runner', 'beats'),
    'punch_chain': (fig_punch_chain, 'three punches 2 to 3 beats apart', 'beats'),
    'drop_after_row': (fig_drop_after_row, 'a raised row of 3+, then a man dropping in', 'beats'),
    'drop_sweep': (fig_drop_sweep, 'four or more drop-ins 0.5 to 1.1 s apart', 'beats'),
    'low_row_raised_heavy': (fig_low_row_raised_heavy, 'a row of 3+ below the track, then a raised multi-hit',
                             'beats'),
    'shot_before_duck': (fig_shot_before_duck, 'a shot 0.25 to 0.5 s before a duck, the man low and far', 'seconds'),
    'shot_before_lean': (fig_shot_before_lean, 'a shot 0.25 to 0.5 s before a lean, on its side', 'seconds'),
    'lean_shot_duck': (fig_lean_shot_duck, 'a shot between a lean and a duck, low and far', 'seconds'),
    'last_duck': (fig_last_duck, 'the level ends its dodges on a duck, a shot or punch before it', 'beats'),
    'standing_guard': (fig_standing_guard, 'a shield guard popping in to stand, another punch beside it', 'beats'),
    'pingpong': (fig_pingpong, 'lean and shoot on that side, lean back and shoot on the other', 'beats'),
    'mirrored_pair': (fig_mirrored_pair, 'two shots due together, mirror images across the lane', 'beats'),
    'volley': (fig_volley, 'three or more shots due inside half a beat', 'beats'),
}


def figure_matches(index, name, levels=None, tempo=None, tempo_tol=10.0):
    """[{'level', 'events', 'gaps', 't', 'bpm'}] of a named figure, one per anchor, in index order."""
    test, _, unit = FIGURES[name]
    out = []
    for level, ev in index.items():
        if levels and level not in levels:
            continue
        for i in range(len(ev)):
            if tempo and abs(ev[i]['bpm'] - tempo) > tempo_tol:
                continue
            m = test(ev, i)
            if not m:
                continue
            key = 't' if unit == 'seconds' else 'b'
            gaps = [round(b[key] - a[key], 3) for a, b in zip(m, m[1:])]
            out.append({'level': level, 'events': m, 'gaps': gaps, 't': ev[i]['t'], 'b': ev[i]['b'],
                        'bpm': ev[i]['bpm'], 'unit': unit, 'all': ev})
    return out


def rank_by_gaps(matches, gaps):
    if not gaps:
        for m in matches:
            m['cost'] = 0.0
        return matches
    for m in matches:
        k = min(len(m['gaps']), len(gaps))
        m['cost'] = round(sum(abs(g - o) for g, o in zip(m['gaps'][:k], gaps[:k])) + 2 * abs(len(m['gaps']) - len(gaps)),
                          3)
    return sorted(matches, key=lambda m: (m['cost'], m['level'], m['t']))


# ------------------------------------------------------------------------------------------------ braid

def braid_windows(index, bars=1, tempo=None, tempo_tol=10.0, families=3, step=2.0):
    """Every stretch of `bars` bars (sliding by `step` beats) with its braid numbers, densest mixed first."""
    out = []
    for level, ev in index.items():
        if not ev:
            continue
        start = 0.0
        last = ev[-1]['b']
        while start <= last:
            stretch = [e for e in ev if start <= e['b'] < start + 4 * bars]
            if stretch and (not tempo or abs(stretch[0]['bpm'] - tempo) <= tempo_tol):
                tg = tags(stretch, bars)
                if len(tg['families']) >= families:
                    out.append({'level': level, 't': stretch[0]['t'], 'b': start, 'bpm': stretch[0]['bpm'],
                                'tags': tg, 'events': stretch})
            start += step
    out.sort(key=lambda w: (-w['tags']['braid'], -w['tags']['onsets'], w['level'], w['t']))
    kept, spans = [], {}
    for w in out:
        lo, hi = w['events'][0]['t'], w['events'][-1]['t']
        s = spans.setdefault(w['level'], [])
        if any(lo <= b and a <= hi for a, b in s):
            continue
        s.append((lo, hi))
        kept.append(w)
    return kept


# ------------------------------------------------------------------------------------------------ templates

def _q(values):
    v = sorted(values)
    if not v:
        return None
    pick = lambda f: v[min(len(v) - 1, max(0, int(round(f * (len(v) - 1)))))]
    return {'p10': round(pick(.1), 2), 'median': round(statistics.median(v), 2), 'p90': round(pick(.9), 2)}


def build_templates(index, n_levels=None):
    """The shipped catalogue's numbers, pooled over the levels of an index: per figure the verbs, the gaps and the
    stands (p10, median, p90), and in how many levels it is found; the densest braids by tempo band. A figure found
    in fewer than MIN_LEVELS levels or MIN_MATCHES times keeps its description and level count only; the numbers of
    a figure come from its most common verb order, and only when that order alone passes the same two bars."""
    n_levels = n_levels or len(index)
    figures = {}
    for name, (_, what, unit) in FIGURES.items():
        ms = figure_matches(index, name)
        found = len({m['level'] for m in ms})
        rec = {'what': what, 'gap_unit': unit, 'levels_found': found, 'levels': n_levels}
        if found >= MIN_LEVELS and len(ms) >= MIN_MATCHES:
            orders = {}
            for m in ms:
                orders.setdefault(' '.join('lean' if is_lean(e) else e['verb'] for e in m['events']), []).append(m)
            verbs, common = max(orders.items(), key=lambda kv: (len(kv[1]), kv[0]))
            if len(common) < MIN_MATCHES or len({m['level'] for m in common}) < MIN_LEVELS:
                figures[name] = rec
                continue
            rec['verbs'] = verbs.split()
            rec['gaps'] = [_q([m['gaps'][k] for m in common]) for k in range(len(common[0]['gaps']))]
            stands = []
            for k in range(len(common[0]['events'])):
                es = [m['events'][k] for m in common]
                if es[0]['verb'] in ('shot', 'punch'):
                    stands.append({'role': es[0]['verb'], 'side_m': _q([abs(e['x']) for e in es]),
                                   'height_m': _q([e['y'] for e in es]), 'ahead_m': _q([e['z'] for e in es]),
                                   'arrival': _share([e['arrival'] for e in es])})
                else:
                    stands.append({'role': 'lean' if is_lean(es[0]) else es[0]['verb']})
            rec['stands'] = stands
            rec['tempo'] = _q([m['bpm'] for m in ms])
        figures[name] = rec
    bands = {}
    for lo, hi, label in TEMPO_BANDS:
        sub = {lv: ev for lv, ev in index.items() if ev and lo <= statistics.median(e['bpm'] for e in ev) < hi}
        if len(sub) < MIN_LEVELS:
            bands[label] = {'levels': len(sub), 'note': 'fewer than %d levels at this tempo: no numbers' % MIN_LEVELS}
            continue
        peaks_moves, peaks_braid, mixed, switches = [], [], 0, []
        mixed_moves, mixed_switches, n_bars = [], [], 0
        for lv, ev in sub.items():
            ws = sorted(braid_windows({lv: ev}, bars=1, families=1),
                        key=lambda w: (-w['tags']['onsets'], -w['tags']['braid'], w['t']))
            n_bars += len(ws)
            for w in ws:
                if len(w['tags']['families']) == 3:
                    mixed_moves.append(w['tags']['moves_per_bar'])
                    mixed_switches.append(w['tags']['switches'])
            top = ws[:max(1, len(ws) // 20)]            # the level's densest twentieth of bars: its peaks
            for w in top:
                peaks_moves.append(w['tags']['moves_per_bar'])
                peaks_braid.append(w['tags']['braid'])
                switches.append(w['tags']['switches'])
                mixed += len(w['tags']['families']) == 3
        bands[label] = {'levels': len(sub), 'peak_moves_per_bar': _q(peaks_moves),
                        'peak_switches_per_bar': _q(switches), 'peak_braid': _q(peaks_braid),
                        'peak_bars_with_all_three_pct': round(100.0 * mixed / max(1, len(peaks_moves)), 1),
                        'bars_with_all_three_pct': round(100.0 * len(mixed_moves) / max(1, n_bars), 1),
                        'mixed_bars_moves_per_bar': _q(mixed_moves), 'mixed_bars_switches': _q(mixed_switches)}
    return {'schema': 'gunkata.reference.figures/1',
            'about': 'Figure templates and the densest braids, pooled over the built-in Hard levels: no level, no '
                     'time, no single passage. Gaps in beats (or seconds where gap_unit says so); stands in metres '
                     '(side_m is the distance to the side of the lane). Written by python3 -m gunkata study patterns '
                     'templates; see docs/lessons/figures.md.',
            'min_levels': MIN_LEVELS, 'min_matches': MIN_MATCHES, 'figures': figures, 'braid_by_tempo': bands}


def _share(values):
    out = {}
    for v in values:
        out[v or 'none'] = out.get(v or 'none', 0) + 1
    return {k: round(100.0 * n / len(values)) for k, n in sorted(out.items())}


def shipped_templates():
    from gunkata import reference
    return reference.load('figures')


# ------------------------------------------------------------------------------------------------ remix

def remix(onsets_window, score, mirror=False):
    """Fit a source window's cues onto the score's notes -> (cost, rows, summary)."""
    query = group_score(score)
    win = onsets_window
    if mirror:
        win = [dict(o, events=[_mirror(e) for e in o['events']], verbs={_mirror_verb(v) for v in o['verbs']})
               for o in win]
    pos_q = [b - query[0][0] for b, _ in query]
    pos_w = [o['b'] - win[0]['b'] for o in win]
    cost, pairs = align(query, win, pos_q, pos_w)
    rows, used = [], set()
    summary = {'kept': 0, 'changed': 0, 'borrowed': 0, 'invented': 0, 'dropped': 0}
    every = [e for o in win for e in o['events']]
    for k, j in pairs:
        beat, verbs = query[k]
        src = win[j] if j is not None else None
        for verb in sorted(verbs):
            rows.extend(_fit(beat, verb, src, every, summary, used))
    for e in every:
        if id(e) not in used:
            rows.append(_row(None, None, e, 'dropped: no note of the score takes it'))
            summary['dropped'] += 1
    rows.sort(key=lambda r: (r['beat'] if r['beat'] is not None else 1e9, r['src_t'] or 0))
    return round(cost, 3), rows, summary


def _mirror(e):
    e = dict(e, x=-e['x'], side={'L': 'R', 'R': 'L'}.get(e['side'], e['side']))
    e['verb'] = _mirror_verb(e['verb'])
    return e


def _mirror_verb(v):
    return {'leanL': 'leanR', 'leanR': 'leanL'}.get(v, v)


def _row(beat, verb, e, change):
    return {'beat': beat, 'move': verb, 'src_t': e['t'] if e else None, 'src_beat': e['b'] if e else None,
            'src_move': e['verb'] if e else None, 'what': e['name'] if e else None,
            'x': e['x'] if e else None, 'y': e['y'] if e else None, 'ahead': e['z'] if e else None,
            'arrival': e['arrival'] if e else None, 'src_seq': e['seq'] if e else None, 'change': change}


def does(verb, e):
    """Whether the source event does what the note asks (a free lean does either side)."""
    if verb in ('any', e['verb']):
        return True
    if verb == 'dodge':
        return is_dodge(e)
    if verb == 'lean':
        return is_lean(e)
    return verb in ('leanL', 'leanR') and e['verb'] == 'lean'


def _fit(beat, verb, src, every, summary, used):
    here = [e for e in (src['events'] if src else []) if id(e) not in used]
    exact = [e for e in here if does(verb, e)]
    if exact:
        summary['kept'] += 1
        used.update(id(e) for e in exact)
        return [_row(beat, e['verb'] if verb == 'any' else verb, e,
                     'kept' + (' (%d together)' % len(exact) if len(exact) > 1 else '')
                     + ('' if verb in ('any', e['verb']) else '; a free %s, written as %s' % (e['verb'], verb)))
                for e in exact]
    if here:
        e = here[0]
        if verb in ('shot', 'punch') and e['verb'] in ('shot', 'punch'):
            summary['changed'] += 1
            used.add(id(e))
            if verb == 'punch':
                side = -1 if e['x'] < 0 else 1
                new = dict(e, x=0.5 * side, y=0.0, z=1.0, name='jackal', arrival='run')
                return [_row(beat, verb, new, 'shot turned punch: a shield guard on a diagonal from the source '
                                              'man\'s side (x %+.1f), ending 1 m ahead in the path' % e['x'])]
            new = dict(e, z=max(9.0, e['z']), x=e['x'] if abs(e['x']) >= 1.5 else (2.0 if e['x'] >= 0 else -2.0))
            return [_row(beat, verb, new, 'punch turned shot: pushed back to %.0f m on its side' % new['z'])]
        if verb in DODGES and is_dodge(e):
            summary['changed'] += 1
            used.add(id(e))
            return [_row(beat, verb, e, '%s turned %s' % (e['verb'], verb))]
    near = sorted((e for e in every if does(verb, e)),
                  key=lambda e: (id(e) in used, abs(e['b'] - (src['b'] if src else beat))))
    if near:
        summary['borrowed'] += 1
        e = near[0]
        used.add(id(e))
        note = ('borrowed the stand of the %s %+.2f beats away' % (e['verb'], e['b'] - src['b'])) if src else \
            'no cue of the source here: borrowed the stand of the nearest %s' % e['verb']
        return [_row(beat, verb, e, note)]
    summary['invented'] += 1
    return [_row(beat, verb, None, 'invented: the source passage has no %s to lift' % verb)]


# ------------------------------------------------------------------------------------------------ printing

def fmt_event(e):
    if e['verb'] in ('shot', 'punch'):
        return '%8.2f s %-6s %-6s %-5s %-26s x%+5.1f y%+5.1f ahead%5.1f %s' % (
            e['t'], e['verb'], e['name'], e['arrival'], e['seq'][:26], e['x'], e['y'], e['z'],
            '/'.join((e['band'], e['height'])))
    return '%8.2f s %-6s %-6s %s' % (e['t'], e['verb'], e['type'] or '', e['seq'])


def describe_window(events, b0, unit_b=True):
    return [('   %+6.2f b ' % (e['b'] - b0)) + fmt_event(e) for e in events]


def _levels(hits):
    return len({h['level'] for h in hits})


def print_templates(names=None, out=print, tempo=None):
    try:
        t = shipped_templates()
    except FileNotFoundError:
        out('No shipped templates found (gunkata/data/reference/figures.json).')
        return
    for name, rec in t['figures'].items():
        if names and name not in names:
            continue
        line = '  %-20s %s; found in %d of %d levels' % (name, rec['what'], rec['levels_found'], rec['levels'])
        out(line)
        if rec.get('gaps'):
            gaps = ', '.join('%.2f (%.2f to %.2f)' % (g['median'], g['p10'], g['p90']) for g in rec['gaps'] if g)
            out('      %s; gaps in %s, median (p10 to p90): %s' % (' '.join(rec['verbs']), rec['gap_unit'], gaps))
            for s in rec.get('stands', []):
                if 'ahead_m' in s:
                    out('      %-5s side %.1f m, height %+.1f m, ahead %.1f m (medians); arrival %% %s' % (
                        s['role'], s['side_m']['median'], s['height_m']['median'], s['ahead_m']['median'],
                        ', '.join('%s %d' % kv for kv in s['arrival'].items())))
    if not names:
        out('  The densest braids (each level\'s densest twentieth of bars), by tempo:')
        for label, b in t['braid_by_tempo'].items():
            if 'peak_moves_per_bar' in b:
                q = b['peak_moves_per_bar']
                out('      %-18s %d levels: peak bars %.1f moves (%.1f to %.1f), all three verbs in %.0f%% of them; '
                    'bars with all three: %.0f%% of bars, %s moves (p10 to p90 %s to %s)'
                    % (label, b['levels'], q['median'], q['p10'], q['p90'], b['peak_bars_with_all_three_pct'],
                       b['bars_with_all_three_pct'], *(lambda m: (m['median'], m['p10'], m['p90']) if m else
                                                       ('-', '-', '-'))(b['mixed_bars_moves_per_bar'])))
            else:
                out('      %-18s %s' % (label, b['note']))


def no_index_message(study=None):
    return ('No passage index in %s. For real passages, read your own game once and index it:\n'
            '  .venv/bin/python -m gunkata study --game-file "/path/to/main.2105.com.cloudheadgames.pistolwhip.obb" '
            '--only charts\n'
            '  .venv/bin/python -m gunkata study --game-file "/path/to/Pistol Whip"          # or a Steam folder\n'
            '  python3 -m gunkata study patterns index\n'
            'Without the game, use the shipped templates (pooled numbers, no passages):' % patterns_dir(study))


# ------------------------------------------------------------------------------------------------ command line

def _score_from(a):
    if a.moves:
        return parse_moves(a.moves)
    if a.score:
        return read_score(a.score, a.bpm, a.offset or 0.0, a.start, a.stop)
    return None


def cmd_index(a, out):
    build_index(a.study, a.difficulty, a.bars, log=out)
    return 0


def cmd_search(a, out):
    index = load_index(a.study)
    names = None
    if a.figure:
        names = [n.strip() for n in a.figure.split(',')]
        bad = [n for n in names if n not in FIGURES]
        if bad:
            raise PatternError('no figure %s; python3 -m gunkata study patterns figures lists them' % ', '.join(bad))
    if index is None:
        out(no_index_message(a.study))
        print_templates(names, out)
        return 0
    levels = set(a.levels.split(',')) if a.levels else None
    tempo = a.tempo
    if a.figure:
        for name in names:
            ms = figure_matches(index, name, levels, tempo, a.tempo_tol)
            gaps = [float(g) for g in a.gaps.split(',')] if a.gaps else _template_gaps(name)
            ms = rank_by_gaps(ms, gaps or [])
            out('=== %s: %s; %d matches in %d levels%s' % (name, FIGURES[name][1], len(ms), _levels(ms),
                                                          '; ranked against gaps %s' % gaps if gaps else ''))
            _print_hits(ms, a, out, lambda m: '%s %3.0f BPM at %.2f s, gaps %s (%s), rhythm cost %.2f' % (
                m['level'], m['bpm'], m['t'], m['gaps'], m['unit'], m['cost']),
                lambda m: _context(m['all'], m['events'][0]['b'] - 1, m['events'][-1]['b'] + 1.5,
                                   m['events'][0]['b']))
        return 0
    score = _score_from(a)
    if a.tags:
        return _search_tags(a, out)
    if score:
        hits = rhythm_search(index, score, a.unit, a.bpm, tempo, a.tempo_tol, a.max_cost, levels)
        if a.braid:                       # every note a move first, then the most mixed
            bars = max(0.25, (score[-1][0] - score[0][0] + 1) / 4.0)
            for h in hits:
                tg = tags([e for o in h['onsets'] for e in o['events']], bars)
                h['missed'] = sum(1 for _, j in h['pairs'] if j is None)
                h['braid'], h['families'] = tg['braid'], len(tg['families'])
            hits = [h for h in hits if h['families'] >= a.families]
            hits.sort(key=lambda h: (h['missed'], -h['braid'], h['cost']))
        q = group_score(score)
        out('=== score: %s' % ' '.join('%g:%s' % (b, '+'.join(sorted(v))) for b, v in q))
        out('    %d windows within rhythm cost %.2f in %d levels%s' % (
            len(hits), a.max_cost if a.max_cost is not None else COST_PER_NOTE * len(q), _levels(hits),
            ' (ranked by braid)' if a.braid else ''))
        _print_hits(hits, a, out, lambda h: '%s %3.0f BPM at %.2f s (beat %.2f), gaps %s, rhythm cost %.2f%s' % (
            h['level'], h['bpm'], h['t'], h['b'],
            [round(y['b'] - x['b'], 2) for x, y in zip(h['onsets'], h['onsets'][1:])], h['cost'],
            ', %d notes with no cue, braid %.2f' % (h['missed'], h['braid']) if 'braid' in h else ''),
            lambda h: describe_window([e for o in h['onsets'] for e in o['events']], h['b']))
        return 0
    if a.braid:
        ws = braid_windows(index, a.bars, tempo, a.tempo_tol, a.families)
        if levels:
            ws = [w for w in ws if w['level'] in levels]
        out('=== the densest mixed stretches of %d bar(s)%s: %d stretches in %d levels' % (
            a.bars, ' at %g BPM (within %g)' % (tempo, a.tempo_tol) if tempo else '', len(ws), _levels(ws)))
        _print_hits(ws, a, out, lambda w: '%s %3.0f BPM at %.2f s: %d moves a bar, %s, %d switches, braid %.2f' % (
            w['level'], w['bpm'], w['t'], w['tags']['moves_per_bar'], '/'.join(w['tags']['families']),
            w['tags']['switches'], w['tags']['braid']),
            lambda w: ['   verbs: ' + w['tags']['verbs'], '   gaps: %s' % w['tags']['gaps']]
            + describe_window(w['events'], w['b']))
        return 0
    raise PatternError('say what to search for: --moves, --score, --figure, --braid or --tags')


def _template_gaps(name):
    try:
        rec = shipped_templates()['figures'].get(name) or {}
    except FileNotFoundError:
        return None
    gaps = rec.get('gaps')
    return [g['median'] for g in gaps if g] if gaps else None


def _context(ev, b0, b1, anchor):
    return describe_window(_W(ev, b0, b1), anchor)


def _print_hits(hits, a, out, head, body):
    per, shown = {}, 0
    for h in hits:
        if per.get(h['level'], 0) >= a.per_level:
            continue
        per[h['level']] = per.get(h['level'], 0) + 1
        out('  ' + head(h))
        if not a.brief:
            for line in body(h):
                out(line)
        shown += 1
        if shown >= a.top:
            break


def _search_tags(a, out):
    ps = load_passages(a.study)
    if ps is None:
        out(no_index_message(a.study))
        return 0
    where = [w.strip() for w in (a.where or '').split(',') if w.strip()]
    keep = []
    for p in ps:
        if a.tempo and abs(p['bpm'] - a.tempo) > a.tempo_tol:
            continue
        if a.min_moves and p['moves_per_bar'] < a.min_moves:
            continue
        if any(not p.get(w) for w in where):
            continue
        if len(p['families']) < a.families:
            continue
        keep.append(p)
    keep.sort(key=lambda p: (-p['braid'], -p['enemies'], p['level'], p['t']))
    out('=== passages with %s: %d in %d levels' % (', '.join(where) or 'any tags', len(keep), _levels(keep)))
    per, shown = {}, 0
    for p in keep:
        if per.get(p['level'], 0) >= a.per_level:
            continue
        per[p['level']] = per.get(p['level'], 0) + 1
        out('  %s %3.0f BPM bar %d at %.2f s: %.1f moves a bar, %s; %d enemies (above %d, below %d, left %d, '
            'right %d; close %d, near %d, mid %d, far %d; run %d, pop %d, drop %d; guards %d)' % (
                p['level'], p['bpm'], p['bar'], p['t'], p['moves_per_bar'], '/'.join(p['families']), p['enemies'],
                p['above'], p['below'], p['left'], p['right'], p['close'], p['near'], p['mid'], p['far'],
                p['run'], p['pop'], p['drop'], p['guards']))
        if not a.brief:
            out('     verbs: ' + p['verbs'])
        shown += 1
        if shown >= a.top:
            break
    return 0


def cmd_remix(a, out):
    index = load_index(a.study)
    if index is None:
        out(no_index_message(a.study))
        return 2
    if a.level not in index:
        raise PatternError('no level %r in the index' % a.level)
    score = _score_from(a)
    if not score:
        raise PatternError('remix needs the score to fit onto: --moves or --score')
    csv_path = check_private(a.csv) if a.csv else None
    ons = onsets(index[a.level])
    start = min(range(len(ons)), key=lambda i: abs(ons[i]['t'] - a.at))
    span = score[-1][0] - score[0][0]
    win = [o for o in ons[start:] if o['b'] - ons[start]['b'] <= (a.span if a.span else span + 0.5)]
    cost, rows, summary = remix(win, score, a.mirror)
    src_bpm = win[0]['bpm']
    out('=== remix of %s from %.2f s (%.0f BPM, %d cues) onto %d notes; rhythm cost %.2f%s' % (
        a.level, win[0]['t'], src_bpm, len(win), len(group_score(score)), cost, '; mirrored' if a.mirror else ''))
    if a.bpm and abs(a.bpm - src_bpm) > 1:
        out('    the source runs at %.0f BPM, the score at %.0f: a stand at the same distance ahead is seen for %.0f%% '
            'of the time it had' % (src_bpm, a.bpm, 100.0 * src_bpm / a.bpm))
    out('    kept %(kept)d, changed %(changed)d, borrowed %(borrowed)d, invented %(invented)d, '
        'dropped %(dropped)d' % summary)
    cols = ['beat', 'seconds', 'move', 'what', 'x', 'y', 'ahead', 'arrival', 'src_t', 'src_move', 'src_seq', 'change']
    for r in rows:
        r['seconds'] = round((a.offset or 0.0) + r['beat'] * 60.0 / a.bpm, 3) if a.bpm and r['beat'] is not None \
            else None
    out('  %6s %8s %-6s %-6s %6s %6s %6s %-7s %8s %-6s  %s' % ('beat', 'seconds', 'move', 'what', 'x', 'y', 'ahead',
                                                            'arrival', 'src s', 'src', 'change'))
    for r in rows:
        f = lambda v, p='%6.2f': (p % v) if isinstance(v, (int, float)) else '%6s' % '-'
        out('  %6s %8s %-6s %-6s %6s %6s %6s %-7s %8s %-6s  %s' % (
            f(r['beat']), f(r['seconds'], '%8.2f'), r['move'] or '-', r['what'] or '-', f(r['x'], '%+6.1f'),
            f(r['y'], '%+6.1f'), f(r['ahead'], '%6.1f'), r['arrival'] or '-', f(r['src_t'], '%8.2f'),
            r['src_move'] or '-', r['change']))
    if csv_path:
        path = csv_path
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'w', newline='') as fp:
            w = csv.DictWriter(fp, fieldnames=cols, extrasaction='ignore')
            w.writeheader()
            w.writerows(rows)
        out('wrote %s' % path)
    return 0


def cmd_figures(a, out):
    out('Figures (python3 -m gunkata study patterns search --figure NAME); the shipped templates are pooled over the '
        'built-in levels:')
    print_templates(None, out)
    return 0


def cmd_templates(a, out):
    index = load_index(a.study)
    if index is None:
        out(no_index_message(a.study))
        return 2
    t = build_templates(index)
    path = Path(a.output).expanduser() if a.output else study_dir(a.study) / 'reference' / 'figures.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(t, indent=1) + '\n')
    out('wrote %s (%d figures; %d with numbers)' % (path, len(t['figures']),
                                                    sum(1 for f in t['figures'].values() if 'gaps' in f)))
    return 0


def parser():
    ap = argparse.ArgumentParser(prog='python3 -m gunkata study patterns', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument('--study', help='the study folder (default local-data/study, or $GUNKATA_STUDY_DIR)')
    common.add_argument('--difficulty', default='Hard', help='index: the charts to cut (default Hard)')
    p = sub.add_parser('index', parents=[common], help='cut the study\'s charts into tagged passages')
    p.add_argument('--bars', type=int, default=2, help='bars a passage (default 2), sliding by a bar')
    score = argparse.ArgumentParser(add_help=False)
    score.add_argument('--moves', help='the score inline, in beats: "0 shot, 0.5 shot, 1 punch, 2 lean-left"')
    score.add_argument('--score', help='a cue list in seconds (tools/cue_track.py --moves, tools/tap_moments.py '
                                       '.cues.txt) or a JSON list of {"t", "move"}')
    score.add_argument('--bpm', type=float, help='the song\'s tempo (to read --score, and seconds in remix)')
    score.add_argument('--offset', type=float, default=0.0, help='the time of the song\'s beat 0, in seconds')
    score.add_argument('--from', dest='start', type=float, help='--score: from this time (s)')
    score.add_argument('--to', dest='stop', type=float, help='--score: to this time (s)')
    p = sub.add_parser('search', parents=[common, score], help='rank passages that fit a score, a figure or a braid')
    p.add_argument('--figure', help='a named figure (or several, comma-separated): `patterns figures` lists them')
    p.add_argument('--gaps', help='--figure: the gaps to rank by, comma-separated (default: the template\'s medians)')
    p.add_argument('--braid', action='store_true', help='the densest stretches mixing shot, punch and dodge (with '
                                                        '--moves: rank the rhythm matches by braid)')
    p.add_argument('--tags', action='store_true', help='filter the tagged passages (--where, --min-moves)')
    p.add_argument('--where', help='--tags: tags each passage must have, e.g. above,below,drop,guards')
    p.add_argument('--min-moves', type=float, help='--tags: at least this many moves a bar')
    p.add_argument('--families', type=int, default=3, help='--braid/--tags: verb families at least (default 3)')
    p.add_argument('--bars', type=int, default=1, help='--braid: bars a stretch (default 1)')
    p.add_argument('--tempo', type=float, help='only passages at this tempo (BPM)')
    p.add_argument('--tempo-tol', type=float, default=10.0, help='BPM either side of --tempo (default 10)')
    p.add_argument('--unit', choices=('beats', 'seconds'), default='beats',
                   help='compare rhythm in beats (default) or seconds (needs --bpm)')
    p.add_argument('--max-cost', type=float, help='rhythm cost a match may have (default %.1f a note)' % COST_PER_NOTE)
    p.add_argument('--levels', help='only these levels, comma-separated')
    p.add_argument('--top', type=int, default=8, help='matches to print (default 8)')
    p.add_argument('--per-level', type=int, default=2, help='matches to print per level (default 2)')
    p.add_argument('--brief', action='store_true', help='one line a match, without its cues')
    p = sub.add_parser('remix', parents=[common, score], help='fit one found passage onto the score\'s onsets')
    p.add_argument('--level', required=True, help='the source level, as search printed it')
    p.add_argument('--at', type=float, required=True, help='the source time in seconds, as search printed it')
    p.add_argument('--span', type=float, help='beats of source to read (default: the score\'s span)')
    p.add_argument('--mirror', action='store_true', help='mirror the source left to right')
    p.add_argument('--csv', help='also write the table as CSV (under local-scenes/ or local-data/)')
    sub.add_parser('figures', parents=[common], help='the named figures and their shipped templates')
    p = sub.add_parser('templates', parents=[common], help='pool the index into the catalogue\'s numbers '
                                                           '(<study>/reference/figures.json)')
    p.add_argument('-o', dest='output', help='where to write (default <study>/reference/figures.json)')
    return ap


def main(argv=None, out=None):
    out = out or print
    a = parser().parse_args(argv)
    if getattr(a, 'unit', 'beats') == 'seconds' and not a.bpm:
        print('patterns: --unit seconds needs --bpm', file=sys.stderr)
        return 2
    try:
        return {'index': cmd_index, 'search': cmd_search, 'remix': cmd_remix, 'figures': cmd_figures,
                'templates': cmd_templates}[a.cmd](a, out)
    except (PatternError, C.StudyError) as e:
        print('patterns: %s' % e, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
