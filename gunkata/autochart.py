"""Write a first-draft chart from what tools/listen.py heard.

``draft_chart(accents)`` takes the accent map (the dict from
``tools.listen.accent_map`` or the JSON it saves) and returns a ``Chart`` that is
complete and passes ``Chart.report()`` with no problems. It is a starting point for
a person or an assistant to refine, not a finished level: it follows the measured
habits of the built-in Hard charts (docs/music_to_chart.md) and the rules in
docs/charting.md, and it has never been played.

    accents = json.loads(Path('song.accents.json').read_text())
    chart = draft_chart(accents, seed=3, style='melee')
    print(explain(chart))            # one line per section: what was heard, what was chosen
    print(to_source(chart))          # the same chart as Python in phrase notation, to paste and edit

How it works, in order:

1. sections: cut where the level jumps or falls away and where the drums enter or
   leave, then split long stretches into ideas of four or eight bars
2. budget: enemies per bar from loudness on the measured density curve, thinned
   over the three bars before a big jump, with the bar before it left empty
3. ideas: one phrase shape per section, never the same as its neighbour, returning
   mirrored when a section like an earlier one comes back
4. placement: strikes only on kick or snare cells of the grid, shots on drum or
   melody cells; obstacles before strikes, never in the two seconds after one
5. repair: build the chart, read ``Chart.report()``, change or drop whatever it
   flags, and repeat until it is clean

There is no scenery here. Raised enemies need perches from the stage, as always.
"""
import json
import random
import re
from math import ceil
from pathlib import Path

from .chartkit import Chart

DRUM, NOTE = .4, .3            # a drum hit a strike may land on; the weakest drum or note a shot may answer
                               # (.4 is what tools/listen.py prints as K or S; .3 is what Chart.against accepts)
# Density relative to the song's mean at a bar level in dB below the loud level (music_to_chart §1).
LEVEL_CURVE = [(-24, .0), (-20, .14), (-16, .31), (-12, .48), (-8.5, .70), (-5.5, .86), (-3, 1.07), (-1, 1.20)]
# Medians per tempo band of the built-in Hard charts (tools/official_study/rules.json, tempo_bands).
# Share of bars with no enemy at each bar level (the same table).
REST_BY_LEVEL = [(-99, -18, .88), (-18, -14, .63), (-14, -10, .49), (-10, -7, .34), (-7, -4, .26), (-4, -2, .18), (-2, 99, .18)]
BANDS = [
    (100, {'epm': 57, 'rest': .18, 'dodges': 18.4, 'ducks': 4.9, 'half': .34}),
    (120, {'epm': 64, 'rest': .12, 'dodges': 10.6, 'ducks': .8, 'half': .11}),
    (135, {'epm': 63, 'rest': .27, 'dodges': 11.4, 'ducks': 2.7, 'half': .05}),
    (156, {'epm': 62.5, 'rest': .22, 'dodges': 16.1, 'ducks': 1.9, 'half': .02}),
    (999, {'epm': 88, 'rest': .19, 'dodges': 7.1, 'ducks': 1.5, 'half': 0}),
]
# What a style changes: enemies per minute (factor), strikes per minute, dodges and ducks (factors),
# and the share of floor enemies that appear in place.
STYLES = {
    'balanced': {'epm': 1.05, 'strikes': 4.0, 'dodges': 1.0, 'ducks': 1.0, 'pop': .08},
    'melee': {'epm': 1.08, 'strikes': 8.0, 'dodges': .7, 'ducks': .6, 'pop': .35},
    'gun': {'epm': 1.08, 'strikes': .5, 'dodges': .7, 'ducks': .5, 'pop': .05},
    'cardio': {'epm': .9, 'strikes': 2.0, 'dodges': 1.8, 'ducks': 2.5, 'pop': .05},
}
# Share of Hard cue moments the easier built-in charts keep (music_to_chart, "Easy, Normal and Hard").
KEEP = {
    'normal': {'whole': .83, 'down': .90, 'off': .72, 'close': .74, 'wall': .84, 'heavy': .87, 'guard': .86,
               'pillar': .77, 'duck': .87, 'stay_heavy': .45, 'stay_tough': .60, 'stay_count': .73, 'stay_wide': .89},
    'easy': {'whole': .71, 'down': .79, 'off': .59, 'close': .58, 'wall': .80, 'heavy': .78, 'guard': .82,
             'pillar': .65, 'duck': .68, 'stay_heavy': .22, 'stay_tough': .28, 'stay_count': .53, 'stay_wide': .60},
}
# Column, row and range of each note of an eight-beat phrase. The second phrase of a pair is mirrored.
SHAPES = {
    'sweep': [('t', 0, 0, 'M'), ('n', -1, 0, 'M'), ('n', -2, 0, 'M'), ('n', -2, 1, 'M'), ('n', -1, 1, 'M'), ('n', 0, 0, 'M')],
    'alternate': [('n', -1, 0, 'M'), ('t', 1, 0, 'M'), ('n', -2, 1, 'M'), ('t', 2, 1, 'M'), ('n', 0, 0, 'M'), ('t', 0, 0, 'M')],
    'stairs': [('n', 0, 0, 'M'), ('n', -1, 0, 'M'), ('n', -1, 1, 'M'), ('n', -2, 1, 'M'), ('n', -2, 2, 'F'), ('n', 0, 0, 'M')],
    'inward': [('n', -2, 1, 'M'), ('n', -1, 0, 'M'), ('t', 0, 0, 'M'), ('n', 2, 1, 'M'), ('n', 1, 0, 'M'), ('t', 0, 0, 'M')],
    'centre': [('n', 0, 0, 'M'), ('n', 0, 0, 'M'), ('t', -1, 0, 'M'), ('n', 0, 0, 'M'), ('n', 1, 0, 'M'), ('t', 0, 0, 'M')],
    'spot': [('n', 1, 0, 'M'), ('n', 1, 0, 'M'), ('t', 1, 0, 'M'), ('n', 0, 0, 'M'), ('n', 0, 0, 'M'), ('t', -1, 0, 'M')],
    'near': [('n', -1, 0, 'N'), ('n', 0, 0, 'N'), ('t', 1, 0, 'N'), ('n', 0, 0, 'N'), ('t', -1, 0, 'N'), ('n', 1, 0, 'N')],
    'overhead': [('n', -1, 1, 'M'), ('n', 0, 1, 'M'), ('n', 1, 1, 'M'), ('t', 0, 0, 'M'), ('n', 1, 1, 'M'), ('n', -1, 1, 'M')],
    'high_far': [('n', -2, 1, 'F'), ('n', 2, 1, 'F'), ('n', -1, 1, 'F'), ('n', 1, 1, 'F')],
    'pops': [('n', -1, 0, 'M', True), ('n', 1, 0, 'M', True), ('t', 0, 0, 'M', True), ('n', 2, 0, 'M', True)],
}
# Which beats of the bar an idea reaches for first.
RHYTHMS = {'even': (0, 2, 1, 3), 'run': (0, 1, 2, 3), 'late': (2, 3, 0, 1), 'push': (0, 3, 2, 1), 'gallop': (0, 1.5, 2, 3.5, 1, 3)}
# idea: (what the explanation says, the axes it sits on)
IDEAS = {
    'sweep': 'shots that sweep out from the centre and up, mirrored in the answer',
    'alternate': 'left and right in turn, the Tough always the answer',
    'stairs': 'a stair of shots out and up to the platforms',
    'inward': 'three-note sweeps from wide in to the centre',
    'centre': 'shots held near the centre line',
    'spot': 'three on one spot, the Tough third',
    'near': 'the same aim brought to Near range',
    'overhead': 'a tight cluster overhead',
    'high_far': 'far enemies two beats apart',
    'pops': 'sparse enemies that appear in place',
    'wall': 'a wall of three on beat 1 of each phrase, singles after it',
    'heavy': 'a heavy on beat 1 or 5 with air after it',
    'near_leans': 'a near enemy on the open side of each pillar, so the lean brings the gun onto it',
    'strike_chain': 'a sweep in to the centre, a chain of strikes on the drums, then shots that step out on the side of the last strike',
    'backbeat': 'a shot on the kick and a strike on the snare',
    'duck_shoot': 'a duck on the downbeat, then shots out wide on beats 3 and 4',
    'weave': 'a lean every two beats with one shot between, on the open side of the pillar ahead',
    'slalom': 'footwork only: a slalom on the pulse with a squat closing each phrase',
    'squats': 'footwork only: squats that speed up',
    'steps': 'footwork only: one slow lean a bar',
    'rest': 'nothing',
}
FOOTWORK = ('slalom', 'squats', 'steps', 'rest')
SHOOT = ('sweep', 'alternate', 'stairs', 'inward', 'centre', 'spot', 'near', 'overhead')


def _token(item):
    kind = item['k']
    if kind == '|':
        return '|' + item['where']
    if kind in '_-':
        return kind
    if kind == 's':
        return 's' + (item['side'] or '0')
    col = item['col']
    text = kind + ('' if item['dist'] == 'M' else item['dist']) + (f'{col:+d}' if col else '0') + '^' * item['row']
    return text + (':bs' if item.get('pop') and not item['row'] else '')


def _foe(kind='n', col=0, row=0, dist='M', pop=False):
    return {'k': kind, 'col': col, 'row': row, 'dist': dist, 'pop': pop}


class _Draft:
    def __init__(self, accents, seed, style, difficulty, ceiling, drumless):
        if style not in STYLES:
            raise ValueError(f'Unknown style {style!r}: use one of {", ".join(STYLES)}.')
        if difficulty not in ('hard', 'normal', 'easy'):
            raise ValueError(f'Unknown difficulty {difficulty!r}.')
        self.rng = random.Random(f'autochart:{seed}')
        self.seed, self.style_name, self.difficulty = seed, style, difficulty
        self.style, self.ceiling, self.drumless = STYLES[style], max(0, min(2, ceiling)), drumless
        self.bpm, self.offset, self.duration = accents['bpm'], accents['offset'], accents['duration']
        self.drift = [tuple(d) for d in accents.get('drift', ())]
        self.unit = 60 / self.bpm
        self.clock = Chart(self.bpm, self.offset, self.duration, drift=self.drift)
        self.lead = self.clock.pop_lead * 4
        self.band = next(values for top, values in BANDS if self.bpm < top)
        self.grid = {round(c['beat'] * 4): (c['kick'], c['snare'], c['tune']) for c in accents['grid']}
        self.bars = []
        for bar in accents['bars']:
            if len(bar['pattern']) != 16:
                continue
            step = round(bar['beat'] * 4)
            self.bars.append({'step': step, 'time': self.T(step), 'level': bar['level'], 'pattern': bar['pattern'],
                              'kicks': sum(ch in 'KB' for ch in bar['pattern']),
                              'snares': sum(ch in 'SB' for ch in bar['pattern']), 'notes': list(bar.get('notes', ())),
                              'number': bar.get('bar', len(self.bars) + 1)})
        self.cells = {}
        self.sections = []
        self.fixes = []
        self.rest_scale = .85

    # -- time and neighbours -------------------------------------------------
    def T(self, step):
        return self.clock.time(step / 4)

    def playable(self, step, pop=False):
        return self.T(step - (self.lead if pop else 0)) >= 1.0 and self.T(step) < self.duration - 1.6

    def near(self, step, before, after):
        """(seconds from `step`, step, item) for everything from `before` seconds earlier to `after` later."""
        t = self.T(step)
        span = int((max(before, after) / self.unit + 1) * 4) + 1
        for other in range(step - span, step + span + 1):
            items = self.cells.get(other)
            if items:
                dt = self.T(other) - t
                if -before - 1e-6 <= dt <= after + 1e-6:
                    for item in items:
                        yield dt, other, item

    def drum(self, step):
        k, s, _ = self.grid.get(step, (0, 0, 0))
        return max(k, s) >= DRUM

    def accent(self, step):
        k, s, m = self.grid.get(step, (0, 0, 0))
        return max(k, s, m) >= NOTE

    # -- 1. sections -----------------------------------------------------------
    def segment(self):
        bars, n = self.bars, len(self.bars)
        level = [b['level'] for b in bars]
        self.jump = [0.0] + [level[i] - level[i - 1] for i in range(1, n)]
        drummed = [b['kicks'] + b['snares'] >= 2 for b in bars]
        for i in range(1, n - 1):                    # one odd bar does not change the state
            if drummed[i - 1] == drummed[i + 1] != drummed[i]:
                drummed[i] = drummed[i - 1]
        self.drummed = drummed
        # A big jump is the thing a chart answers: 6 dB or more, or 3.5 dB landing within 6 dB of the loud level.
        self.big = [self.jump[i] >= 6 and level[i] >= -12 for i in range(n)]
        self.hit = [self.jump[i] >= 3.5 and level[i] >= -6 for i in range(n)]
        rank = {'hit': 3, 'kick back': 2, 'drop out': 1, 'kick out': 0}
        cuts = {}
        for i in range(1, n):
            if self.big[i] or self.hit[i]:
                cuts[i] = 'hit'
            elif drummed[i] and not drummed[i - 1]:
                cuts[i] = 'kick back'
            elif self.jump[i] <= -4 and (i + 1 >= n or level[i + 1] <= level[i - 1] - 3):
                cuts[i] = 'drop out'
            elif drummed[i - 1] and not drummed[i]:
                cuts[i] = 'kick out'
        order = sorted(cuts)
        for a, b in zip(order, order[1:]):           # no one-bar sections: the stronger event keeps its cut
            if a in cuts and b in cuts and b - a < 2:
                del cuts[a if rank[cuts[a]] <= rank[cuts[b]] else b]
        if 1 in cuts:
            del cuts[1]
        unit = min((4, 8), key=lambda u: abs(u * 4 * self.unit - 15))
        marks = [0, *sorted(cuts), n]
        loud_bars = [i for i in range(n) if level[i] >= -6]
        first_loud = loud_bars[0] if loud_bars else n
        last_loud = loud_bars[-1] if loud_bars else -1
        for lo, hi in zip(marks, marks[1:]):
            starts = list(range(lo, hi, unit))
            if len(starts) > 1 and hi - starts[-1] < max(2, unit // 2):
                starts.pop()
            for k, a in enumerate(starts):
                b = starts[k + 1] if k + 1 < len(starts) else hi
                span = range(a, b)
                mean = sum(level[i] for i in span) / len(span)
                drums = sum(drummed[i] for i in span) / len(span)
                event = cuts.get(a, 'start') if k == 0 else 'carries on'
                rises = b < n and (self.big[b] or self.hit[b])
                if b <= first_loud and (drums < .5 or mean < -10):
                    label = 'intro'
                elif a > last_loud and mean < -8:
                    label = 'outro'
                elif mean < -14:
                    label = 'quiet'
                elif drums < .3:
                    label = 'build' if rises else 'break'
                elif event in ('hit', 'kick back'):
                    label = 'drop'
                elif rises and mean < -5:
                    label = 'build'
                elif mean >= -2.5:
                    label = 'peak'
                else:
                    label = 'groove'
                self.sections.append({'bars': list(span), 'label': label, 'event': event, 'level': mean,
                                      'drums': drums, 'jump': self.jump[a] if k == 0 else 0.0, 'pos': 0,
                                      'drumless': drums < .3, 'owed': 0, 'placed': {'shots': 0, 'strikes': 0, 'moves': 0}})

    # -- 3. ideas ----------------------------------------------------------------
    def choose_ideas(self):
        rng, style = self.rng, self.style_name
        total = sum(len(s['bars']) for s in self.sections) or 1
        seen, done, strikes, moves = {}, 0, 0, 0
        jumps = sorted((s['jump'] for s in self.sections if s['label'] == 'drop'), reverse=True)
        biggest = jumps[min(len(jumps) - 1, max(0, len(jumps) // 3))] if jumps else 99
        previous = None
        for sec in self.sections:
            label, n = sec['label'], len(sec['bars'])
            share = done / total
            done += n
            want_strikes = strikes < self.style['strikes'] * self.duration / 60 * (share + .08)
            want_moves = moves < self.band['dodges'] * self.style['dodges'] * self.duration / 60 * (share + .08)
            sec['rhythm'] = rng.choice(sorted(RHYTHMS)[:5] if self.band['half'] >= .05 else ['even', 'run', 'late', 'push'])
            sec['mirror'] = rng.random() < .5
            sec['guard'] = None
            if sec['drumless'] and self.drumless == 'footwork':
                if sec['level'] < -18:
                    pool = {'rest': 1}
                elif label == 'quiet':
                    pool = {'steps': 1}
                elif label == 'build':
                    pool = {'slalom': 2, 'squats': 1 if style != 'cardio' else 3}
                else:
                    pool = {'slalom': 3 if want_moves or style == 'cardio' else 1, 'steps': 1}
            elif sec['drumless'] or label == 'quiet':
                pool = {'pops': 3, 'high_far': 1 if self.ceiling and label != 'quiet' else 0}
            elif label == 'intro':
                pool = {'pops': 2, 'centre': 2, 'alternate': 1}
            elif label == 'outro':
                pool = {'pops': 2, 'heavy': 2, 'centre': 1}
            else:
                pool = {'sweep': 3, 'alternate': 3, 'inward': 2, 'centre': 3, 'spot': 1.5, 'near': 1.5, 'wall': 2.5, 'heavy': 2,
                        'stairs': 1.5 if self.ceiling else 0, 'overhead': 1.5 if self.ceiling else 0}
                if label in ('peak', 'drop'):
                    pool['wall'] += 1.5
                if label == 'build':
                    pool = {'alternate': 2, 'spot': 2, 'centre': 2, 'near': 1}
                if want_strikes and label != 'build' and sec['level'] > -10 and self.T(self.bars[sec['bars'][0]]['step']) > 6:
                    weight = {'melee': 6, 'balanced': 2.5, 'cardio': 1.5, 'gun': 0}[style]
                    pool['strike_chain'] = weight
                    pool['backbeat'] = weight * .8 if any(self.bars[b]['snares'] for b in sec['bars']) else 0
                if want_moves:
                    weight = {'melee': 1, 'balanced': 2, 'cardio': 5, 'gun': 1.5}[style]
                    pool['near_leans'] = weight
                    pool['weave'] = weight * .7
                    pool['duck_shoot'] = weight * .5 * self.style['ducks']
            key = (label, round(sec['level'] / 4), sec['drumless'])
            pool = {k: w for k, w in pool.items() if w > 0}
            if key in seen and seen[key]['idea'] in pool and seen[key]['idea'] != previous and rng.random() < .55:
                first = seen[key]
                sec.update(idea=first['idea'], rhythm=first['rhythm'], mirror=not first['mirror'], back=first, tough=True)
            else:
                if previous in pool and len(pool) > 1:
                    del pool[previous]
                names = sorted(pool)
                sec.update(idea=rng.choices(names, [pool[k] for k in names])[0], back=None, tough=False)
                seen[key] = sec
            previous = sec['idea']
            if sec['idea'] in ('strike_chain', 'backbeat'):
                strikes += {'strike_chain': 1.2, 'backbeat': 1.0}[sec['idea']] * n
            if sec['idea'] in ('near_leans', 'weave', 'duck_shoot', 'slalom', 'squats', 'steps'):
                moves += {'near_leans': 1, 'weave': 2, 'duck_shoot': .5, 'slalom': 2, 'squats': 2, 'steps': 1}[sec['idea']] * n
            # A drop or the return of the kick lands on a guard: one for each hand on the biggest.
            if label == 'drop' and sec['idea'] not in FOOTWORK and self.drum(self.bars[sec['bars'][0]]['step']):
                if style == 'gun':
                    sec['guard'] = 'both' if sec['jump'] >= max(biggest, 8) else None
                else:
                    sec['guard'] = 'both' if sec['jump'] >= biggest and sec['jump'] >= 5 else 'one'
                strikes += 1 if sec['guard'] else 0

    # -- 2. budget ---------------------------------------------------------------
    def capacity(self, b):
        base = self.bars[b]['step']
        whole = sum(self.accent(base + 4 * i) for i in range(4))
        half = sum(self.accent(base + 4 * i + 2) for i in range(4)) if self.unit / 2 >= .2 and self.band['half'] else 0
        return whole + min(half, 2 if self.band['half'] < .2 else 4)

    def set_budget(self):
        n, bars = len(self.bars), self.bars
        raw, plain, closing = [0.0] * n, [0.0] * n, {}
        self.empty = set()               # bars that stay empty whatever else happens
        for sec in self.sections:
            for j, b in enumerate(sec['bars']):
                level = bars[b]['level']
                lo = max((p for p in LEVEL_CURVE if p[0] <= level), default=LEVEL_CURVE[0])
                hi = min((p for p in LEVEL_CURVE if p[0] > level), default=LEVEL_CURVE[-1])
                x = lo[1] if hi[0] <= lo[0] else lo[1] + (hi[1] - lo[1]) * (level - lo[0]) / (hi[0] - lo[0])
                x *= 1.05 if j % 2 == 0 else .95      # bars 1 and 3 of a phrase carry a little more
                raw[b] = plain[b] = x
                if j and (j == len(sec['bars']) - 1 or j % 4 == 3):
                    closing[b] = .1
        # R062: half the bars before a large jump are empty at the median.
        self.thin = {i - 1 for i in range(1, n) if self.jump[i] >= 6}
        for i in range(1, n):
            if self.jump[i] >= 6:
                # Thin the three preceding bars. The measured curve is 0.74, 0.62, 0.40 of the mean,
                # but those bars are quieter too and the loudness curve has already taken most of that.
                for back, factor in ((3, .9), (2, .75)):
                    if i - back >= 0:
                        raw[i - back] *= factor
                raw[i - 1] *= .4
                raw[i] *= 1.19
            if self.jump[i] <= -4:
                for ahead, factor in ((0, .6), (1, .8)):
                    if i + ahead < n:
                        raw[i + ahead] *= factor
        charted = [b for b in range(n) if raw[b] > 0]
        for k, b in enumerate(charted[:8]):
            raw[b] *= .8                             # the opening runs thin (two thirds, with its low level)
        for b in range(n):
            if bars[b]['time'] < max(2 * 4 * self.unit, 3.5) or bars[b]['time'] + 4 * self.unit > self.duration - 6.5:
                raw[b] = 0
                if bars[b]['time'] + 4 * self.unit > self.duration - 6.5:
                    self.empty.add(b)
            if b in self.empty:
                raw[b] = 0
        # The scale is set with the footwork-only sections still counted, so that leaving them
        # without enemies does not pile their share onto the loud sections.
        target = self.band['epm'] * self.style['epm'] * self.duration / 60
        caps = [self.capacity(b) for b in range(n)]
        whole = sum(raw) or 1
        open_bars = set()
        for sec in self.sections:
            for j, b in enumerate(sec['bars']):
                if sec['idea'] in FOOTWORK:
                    raw[b] = 0
                elif not (j == 0 and sec['event'] in ('hit', 'kick back')):
                    open_bars.add(b)
        target *= sum(raw) / whole
        scale = target / (sum(raw) or 1)
        # Rests: each loudness band rests as often as it does in the built-in charts (§1). Inside a
        # band the bars the music has already thinned go first, then the bar that closes a unit.
        self.breaths = set()
        self.budget = [0] * n
        for turn in range(5):
            x = [0 if b in self.breaths else min(caps[b], raw[b] * scale) for b in range(n)]
            self.budget = [min(1, int(v + .5)) if b in self.thin else int(v + .5) for b, v in enumerate(x)]
            if turn == 0:
                for lo, hi, share in REST_BY_LEVEL:
                    inside = [b for b in range(n) if lo <= bars[b]['level'] < hi]
                    need = share * self.rest_scale * len(inside) - sum(self.budget[b] == 0 for b in inside)
                    weakest = sorted((round(raw[b] / (plain[b] or 1), 2) - closing.get(b, 0), self.rng.random(), b)
                                     for b in inside if b in open_bars and self.budget[b] > 0)
                    self.breaths.update(b for _, _, b in weakest[:max(0, int(need + .5))])
                continue
            total = sum(self.budget)
            if total:
                scale *= (target / total) ** .7

    # -- 4. placement --------------------------------------------------------------
    def shooters(self, step, before, after):
        return [(dt, s, i) for dt, s, i in self.near(step, before, after) if i['k'] in 'ntc']

    def closed(self, step, enemy=True):
        """True where nothing may go: outside the bars, in a bar kept empty, or (for enemies) in footwork."""
        b = self.bar_of.get(step)
        return b is None or b in self.empty or (enemy and self.idea_of[b] in FOOTWORK)

    def put_foe(self, step, item):
        if self.closed(step) or not self.playable(step, item.get('pop') or item['row'] > 0) or not self.accent(step):
            return False
        item = dict(item, row=min(item['row'], self.ceiling))
        if (item['row'] or item.get('pop')) and self.bar_of.get(step - self.lead) in self.empty:
            item.update(row=0, pop=False)        # a pop-in would appear inside the bar that is kept empty
        if item['dist'] == 'F' and not item['row'] and not item['col']:
            item['col'] = 2
        if self.bar_of.get(step) in self.thin and any(self.bar_of.get(s) == self.bar_of[step] for s in self.cells):
            return False
        here = self.cells.get(step, [])
        if any(i['k'] == 's' for i in here) or sum(i['k'] in 'ntc' for i in here) >= 6:
            return False
        if any(i['k'] in 'ntc' and (i['col'], i['row']) == (item['col'], item['row']) for i in here):
            return False
        # R024: a median 57.1% of heavies have three clear beats.
        air = max(.15, self.unit) - .01
        if any(i['k'] == 'c' for dt, _, i in self.near(step, air, 0) if dt < 0):
            return False
        if item['k'] == 'c' and any(dt > 0 for dt, _, _ in self.shooters(step, 0, air)):
            return False
        guards = [(dt, s) for dt, s, i in self.near(step, 1.05, 1.05) if i['k'] == 's']
        for dt, s in guards:                      # dt: the guard's time minus this shot's
            double = sum(i['k'] == 's' for i in self.cells[s]) > 1
            if -.22 < dt < .3 or (double and abs(dt) < .72):
                return False
            if abs(dt) < .62 and abs(item['col']) > 1 and not item['row']:
                item['col'] = 1 if item['col'] > 0 else -1
            if .26 <= dt < 1.02 and sum(.26 <= self.T(s) - self.T(o) < 1.02 for _, o, _ in self.shooters(s, 1.05, 0)) >= 2:
                return False
        around = sorted(self.T(s) for _, s, _ in self.near(step, 1.52, 1.52))
        mine = self.T(step)
        guns = [self.T(s) for _, s, _ in self.shooters(step, 1.52, 1.52)] + [mine]
        for start in around + [mine]:
            if start <= mine < start + 1.5 and sum(start <= g < start + 1.5 for g in guns) > 8:
                return False
        self.cells.setdefault(step, []).append(item)
        return True

    def put_guard(self, step, side='-'):
        t = self.T(step)
        if self.bar_of.get(step) in self.thin and any(self.bar_of.get(s) == self.bar_of[step] for s in self.cells):
            return False
        if self.closed(step) or not self.drum(step) or t < 6.0 or not self.playable(step):
            return False
        if self.bars[self.bar_of[step]]['level'] < -14:
            return False
        sides = ('-', '+') if side == 'both' else (side,)
        if self.bar_of.get(step) in self.thin and len(sides) > 1:
            return False
        if self.cells.get(step):
            return False
        for dt, s, i in self.near(step, 1.05, 2.02):
            if i['k'] == 's' and abs(dt) < .3:
                return False
            if i['k'] == 's' and abs(dt) < .72 and (side == 'both' or sum(x['k'] == 's' for x in self.cells[s]) > 1):
                return False
            # R011: the median minimum guard-to-obstacle gap is 1.546 s.
            if i['k'] in '|_-' and -.05 < dt < max(.15, self.unit) * (2 if self.bpm > 170 else 1):
                return False
            if i['k'] in 'ntc':
                if -.3 < dt < .22 or (side == 'both' and abs(dt) < .72):
                    return False
                if abs(dt) < .62 and abs(i['col']) > 1 and not i['row']:
                    return False
        if sum(-1.02 < dt <= -.26 for dt, _, _ in self.shooters(step, 1.05, 0)) > 2:
            return False
        self.cells[step] = [{'k': 's', 'side': s} for s in sides]
        return True

    def put_move(self, step, kind, where=None):
        if self.closed(step, enemy=False) or not self.playable(step) or self.cells.get(step):
            return False
        if self.bar_of.get(step) in self.thin and any(self.bar_of.get(s) == self.bar_of[step] for s in self.cells):
            return False
        # R011: the median minimum guard-to-obstacle gap is 1.546 s.
        limit = max(.15, self.unit) * (2 if self.bpm > 170 else 1)
        for dt, s, i in self.near(step, max(2.02, limit), max(2 * self.unit, .5)):
            if i['k'] == 's' and -limit < dt <= .05:
                return False
            if i['k'] in '|_-' and s != step:
                gap, beats = abs(dt), abs(s - step) / 4
                if gap < .22:
                    return False
                both = i['k'] == '|' and kind == '|'
                if both and i['where'] != where and (beats < 2 or gap < .46):
                    return False
                if not both and (beats < 1 or gap < .4):
                    return False
        if any(dt > 0 and i['k'] == 's' for dt, _, i in self.near(step, 0, .12)):
            return False
        self.cells[step] = [{'k': '|', 'where': where} if kind == '|' else {'k': kind}]
        return True

    def cells_for(self, b, n, order, lo=0, hi=4):
        """Up to n accented steps of bar b: whole beats in the idea's order, then half beats."""
        base = self.bars[b]['step']
        beats = [x for x in order if lo <= x < hi] + [x for x in (0, 1, 2, 3) if lo <= x < hi]
        if self.unit / 2 >= .2 and self.band['half']:
            beats += [x + .5 for x in (1, 3, 0, 2) if lo <= x < hi]
        # R024: a median 57.1% of heavies have three clear beats; try those slots first.
        beats.sort(key=lambda x: any(i['k'] == 'c' and 0 < -dt < 3 * self.unit - .01
                                     for dt, _, i in self.near(base + round(x * 4), 3 * self.unit, 0)))
        picked = []
        for x in beats:
            step = base + round(x * 4)
            if step not in picked and self.accent(step) and len(picked) < n:
                if x % 1 and self.unit / 2 < .2:
                    continue
                picked.append(step)
        return sorted(picked)

    def shots(self, sec, b, n, shape, flip, lo=0, hi=4, lead=None):
        """Lay n shots of a shape on bar b. `lead` puts a wall, a pair or a heavy on the first of them."""
        placed = 0
        # The last cue before a rest is often a heavy (§6): it has the empty bar to be finished in.
        tail = b + 1 < len(self.bars) and self.budget[b + 1] == 0 and b + 1 not in self.empty \
            and sec['level'] > -9 and self.rng.random() < .6
        notes = SHAPES[shape]
        steps = self.cells_for(b, n, RHYTHMS[sec['rhythm']], lo, hi)
        # Half the walls and pairs open the bar; the rest fall wherever the phrase has a drum (§7: 45% on beat 1 or 5).
        lead_at = 0 if lead == 'heavy' or self.rng.random() < .5 or not steps else self.rng.randrange(len(steps))
        for k, step in enumerate(steps):
            if placed >= n:
                break
            kind, col, row, dist, *pop = notes[sec['pos'] % len(notes)]
            sec['pos'] += 1
            if flip:
                col = -col
            if sec['tough'] and kind == 'n' and sec['pos'] % 3 == 0:
                kind = 't'
            pop = bool(pop) or (not row and self.rng.random() < self.style['pop'])
            if k == lead_at and lead and self.drum(step):
                if lead == 'heavy':
                    if self.put_foe(step, _foe('c', 0, 0, 'N' if self.rng.random() < .6 else 'M')):
                        placed += 1
                        continue
                else:
                    row = 1 if (lead == 'wall' and self.ceiling and self.rng.random() < .5) else 0
                    cols = (-1, 0, 1) if lead == 'wall' else ((-1, 1) if self.rng.random() < .6 else (0, 1))
                    got = sum(self.put_foe(step, _foe('n', -c if flip else c, row, 'M')) for c in cols)
                    if got:
                        placed += got
                        continue
            if k == len(steps) - 1 and tail and step - self.bars[b]['step'] >= 4 and self.drum(step) \
                    and self.put_foe(step, _foe('c', 0, 0, 'N' if self.rng.random() < .6 else 'M')):
                placed += 1
                continue
            placed += self.put_foe(step, _foe(kind, col, row, dist, pop))
        sec['placed']['shots'] += placed
        return placed

    def lead_for(self, n, second):
        """What opens a bar of n shots: walls take the busy bars, a heavy a bar it can have to itself."""
        roll = self.rng.random() * (1 if not second else 1.5)
        if n >= 3:
            return 'wall' if roll < .36 else 'pair' if roll < .54 else 'heavy' if roll < .62 else None
        return 'heavy' if roll < .5 else 'pair' if roll < .62 and n == 2 else None

    def strikes(self, sec, b, count, flip, beats=(0, 1, 2, 3)):
        """Guards on the drum hits of bar b, alternate hands. Returns the steps used."""
        base = self.bars[b]['step']
        snares = [x for x in beats if self.grid.get(base + round(x * 4), (0, 0, 0))[1] >= DRUM]
        used = []
        hand = '+' if flip else '-'
        for x in sorted(dict.fromkeys([*snares, *beats]).keys() if len(snares) >= count else beats):
            if len(used) >= count:
                break
            step = base + round(x * 4)
            if self.put_guard(step, hand):
                used.append(step)
                hand = '+' if hand == '-' else '-'
        sec['placed']['strikes'] += len(used)
        return used

    def move(self, sec, b, beat, kind, where=None):
        ok = self.put_move(self.bars[b]['step'] + round(beat * 4), kind, where)
        sec['placed']['moves'] += ok
        return ok

    def fill(self, sec):
        idea = sec['idea']
        A, B = ('R', 'L') if sec['mirror'] else ('L', 'R')
        length = len(sec['bars'])
        for j, b in enumerate(sec['bars']):
            if b in self.empty:
                continue
            phrase, second = j // 2, j % 2
            flip = sec['mirror'] ^ (phrase % 2 == 1)
            if not second:
                sec['pos'] = 0
            n = self.budget[b]
            if n > 0:
                n = max(0, n + max(-1, min(1, sec['owed'])))
            self.fill_bar(sec, idea, j, b, n, flip, A, B, length)
            if self.budget[b] > 0:
                sec['owed'] += self.budget[b] - sum(
                    i['k'] in 'ntcs' for s in range(self.bars[b]['step'], self.bars[b]['step'] + 16) for i in self.cells.get(s, ()))

    def fill_bar(self, sec, idea, j, b, n, flip, A, B, length):
        phrase, second = j // 2, j % 2
        base = self.bars[b]['step']
        stops = 'drums stop' in self.bars[b]['notes'] or 'drums_stop' in self.bars[b]['notes']
        near_end = b + 1 in self.empty or b + 2 in self.empty
        if idea == 'rest':
            return
        if idea in ('slalom', 'steps', 'squats'):
            first, other = (B, A) if flip else (A, B)
            if idea == 'steps':
                self.move(sec, b, 0, '|', first if not second else other)
            elif idea == 'squats' and (j >= length // 2 or near_end):
                for beat, kind in ((0, '_'), (2, '-')) if not near_end else ((0, '_'), (1, '-'), (2, '_'), (3, '-')):
                    self.move(sec, b, beat, kind)
            elif not second:
                self.move(sec, b, 0, '|', first)
                self.move(sec, b, 2, '|', other)
            else:
                self.move(sec, b, 0, '|', first)
                if not stops:
                    self.move(sec, b, 2, '-' if phrase % 2 == 0 else '_')
            return
        if j == 0 and sec['guard']:
            if self.put_guard(base, sec['guard'] if sec['guard'] == 'both' else ('+' if flip else '-')):
                sec['placed']['strikes'] += 1
                n = max(0, n - 1)
            else:
                sec['guard'] = None
        if n <= 0:
            return
        if idea in SHAPES:
            lead = None
            if idea in SHOOT and sec['level'] > -9 and not (j == 0 and sec['guard']):
                lead = self.lead_for(n, second)
            self.shots(sec, b, n, idea, flip, lead=lead)
        elif idea == 'wall':
            self.shots(sec, b, n, 'sweep' if phrase % 2 else 'centre', flip,
                       lead=('wall' if n >= 3 else 'pair' if n == 2 else None) if not second else self.lead_for(n, 1))
        elif idea == 'heavy':
            self.shots(sec, b, n, 'alternate', flip, lead='heavy' if n <= 3 else self.lead_for(n, second))
        elif idea == 'near_leans':
            if not second:
                got = 0
                for beat, where in ((0, B if flip else A), (2, A if flip else B)):
                    step = base + beat * 4
                    if self.accent(step) and self.put_move(step, '|', where):
                        sec['placed']['moves'] += 1
                        self.cells[step].append(_foe('n', 1 if where == 'L' else -1, 0, 'N'))
                        got += 1
                sec['placed']['shots'] += got
                if n > got + 1:
                    self.shots(sec, b, n - got, 'centre', flip, lo=3)
            else:
                self.shots(sec, b, n, 'centre', flip)
        elif idea == 'weave':
            first, other = (B, A) if flip else (A, B)
            self.move(sec, b, 0, '|', first)
            self.move(sec, b, 2, '|', other)
            got = 0
            for beat, where in ((1, other), (3, first)):       # the open side of the pillar still ahead
                if got < n:
                    got += self.put_foe(base + beat * 4, _foe('n', -2 if where == 'R' else 2))
            sec['placed']['shots'] += got
        elif idea == 'duck_shoot':
            if not second and not stops:
                self.move(sec, b, 0, '_')
                self.shots(sec, b, n, 'high_far' if self.ceiling else 'inward', flip, lo=2)
            else:
                self.shots(sec, b, n, 'alternate', flip)
        elif idea == 'strike_chain':
            if not second:
                self.shots(sec, b, n, 'inward', flip)
            else:
                count = min(max(2, n - 1), 4 if self.style_name == 'melee' else 3)
                used = self.strikes(sec, b, count, flip)
                if used and n > len(used):
                    last = self.cells[used[-1]][0]['side']
                    side = 1 if last == '+' else -1
                    after = (used[-1] - base) // 4 + 1
                    got = 0
                    for k, beat in enumerate(range(after, 4)):
                        if got < n - len(used):
                            got += self.put_foe(base + beat * 4, _foe('n', side * min(2, k + 1)))
                    sec['placed']['shots'] += got
                elif not used:
                    self.shots(sec, b, n, 'centre', flip)
        elif idea == 'backbeat':
            # The strike goes on the snare late in the bar; the shots take the kicks before it.
            want = 2 if self.style_name == 'melee' else 1
            late = [x for x in (3, 1) if self.grid.get(base + x * 4, (0, 0, 0))[1] >= DRUM][:want]
            used = self.strikes(sec, b, len(late), flip, beats=tuple(sorted(late))) if late and (second or want > 1) else []
            self.shots(sec, b, max(0, n - len(used)), 'alternate' if not sec['tough'] else 'centre', flip)

    def dodge_fill(self):
        """Bring dodges up to the band's rate in rests that stay inside loud music (38% of rests hold one)."""
        minutes = self.duration / 60
        target = self.band['dodges'] * self.style['dodges'] * minutes
        ducks_left = 1.5 * self.band['ducks'] * self.style['ducks'] * minutes - sum(
            i['k'] in '_-' for items in self.cells.values() for i in items)
        have = sum(i['k'] in '|_-' for items in self.cells.values() for i in items)
        spots = []
        for sec in self.sections:
            if sec['idea'] in FOOTWORK or sec['label'] in ('quiet', 'intro'):
                continue
            for b in sec['bars']:
                base = self.bars[b]['step']
                if b in self.empty or self.bars[b]['time'] < 12:
                    continue
                used = [s for s in range(base, base + 16) if self.cells.get(s)]
                if not used or len(used) <= 2:
                    spots.append((0 if not used else 1, self.rng.random(), b, sec))
        for tier, _, b, sec in sorted(spots, key=lambda s: s[:3]):
            if have >= target:
                break
            base = self.bars[b]['step']
            side = self.rng.choice('LR')
            other = 'R' if side == 'L' else 'L'
            stops = any(n.startswith('drums') for n in self.bars[b]['notes'])
            roll = self.rng.random()
            if tier == 0:
                if ducks_left >= 1 and roll < .4 and not stops:
                    plan = [(0, '_', None)] if roll < .2 else [(0, '-', None), (2, '-', None)]
                elif roll < .55:
                    plan = [(0, '|', side), (2, '|', other)]
                elif roll < .8:
                    plan = [(0, '|', side), (1, '|', side), (2, '|', side)]
                else:
                    plan = [(2, '|', side)]
            else:
                free = [x for x in (3, 1, 2, 0) if not any(self.cells.get(base + x * 4 + d) for d in (-2, -1, 0, 1, 2))]
                plan = [(free[0], '|', side)] if free else []
            for beat, kind, where in plan:
                if self.put_move(base + beat * 4, kind, where):
                    have += 1
                    ducks_left -= kind != '|'
                    sec['placed']['moves'] += 1

    def closing(self):
        """Stop on something heavy: the last cue of a built-in chart is most often a lone heavy."""
        foes = [s for s, items in self.cells.items() if any(i['k'] in 'ntcs' for i in items)]
        if not foes:
            return
        last = max(foes)
        if any(i['k'] in 'cs' for i in self.cells[last]):
            return
        for step in range(last + 16 - last % 4, last + 48, 4):
            if self.drum(step) and self.T(step) < self.duration - 4.5:
                if not any(True for _ in self.near(step, 1.2, 1.2)) and self.put_foe(step, _foe('c', 0, 0, 'N')):
                    return

    def tidy_sightlines(self):
        """A bar hides the floor behind it and a pillar hides its own side: move those enemies into view."""
        moves = [(s, i) for s, items in sorted(self.cells.items()) for i in items if i['k'] in '|_-']
        for step, move in moves:
            for dt, s, foe in list(self.near(step, 2.5, 0)):
                if foe['k'] not in 'ntc' or foe['row'] or (foe['dist'] == 'N' and (dt < -1.5 or s == step)):
                    continue
                guarded = any(i['k'] == 's' for d, _, i in self.near(s, .65, .65))
                if move['k'] == '|':
                    if s == step and foe['dist'] != 'N':
                        foe['dist'] = 'N'
                    open_side = {'L': 1, 'R': -1, 'C': 1 if foe['col'] >= 0 else -1}[move['where']]
                    if foe['col'] * open_side <= 0:
                        foe['col'] = open_side * max(1, abs(foe['col']))
                elif dt < 0 and abs(foe['col']) < 2:
                    if guarded and self.ceiling:
                        foe['row'] = 1
                    elif guarded:
                        self.cells[s].remove(foe)
                    else:
                        foe['col'] = 2 if foe['col'] > 0 or (foe['col'] == 0 and s % 8 == 0) else -2
            items = self.cells.get(step, [])
            seen = set()
            for foe in [i for i in items if i['k'] in 'ntc']:      # two moved onto one spot
                if (foe['col'], foe['row']) in seen:
                    items.remove(foe)
                seen.add((foe['col'], foe['row']))

    # -- difficulty ----------------------------------------------------------------
    def soften(self):
        keep = KEEP[self.difficulty]
        rng = random.Random(f'autochart:{self.seed}:{self.difficulty}')
        bar_starts = {b['step'] for b in self.bars}
        previous = None
        for step in sorted(self.cells):
            items = self.cells[step]
            foes = [i for i in items if i['k'] in 'ntc']
            chance = keep['down'] if step in bar_starts else keep['whole'] if step % 4 == 0 else keep['off']
            if previous is not None and step - previous <= 2:
                chance = min(chance, keep['close'])
            if len(foes) >= 3:
                chance = max(chance, keep['wall']) if step % 4 == 0 else chance
            elif any(i['k'] == 'c' for i in items):
                chance = keep['heavy']
            elif any(i['k'] == 's' for i in items):
                chance = keep['guard']
            elif not foes:
                chance = keep['duck'] if items[0]['k'] in '_-' else keep['pillar']
            previous = step
            if rng.random() >= chance:
                del self.cells[step]
                continue
            if len(foes) > 1 and rng.random() >= keep['stay_count']:
                items.remove(foes.pop())
            for foe in foes:
                if foe['k'] == 'c' and rng.random() >= keep['stay_heavy']:
                    foe['k'] = 't'
                elif foe['k'] == 't' and rng.random() >= keep['stay_tough']:
                    foe['k'] = 'n'
                if abs(foe['col']) >= 2 and rng.random() >= keep['stay_wide']:
                    foe['col'] -= 1 if foe['col'] > 0 else -1
                    if any(o is not foe and o['k'] in 'ntc' and (o['col'], o['row']) == (foe['col'], foe['row']) for o in items):
                        items.remove(foe)
                if foe['dist'] == 'F' and not foe['row'] and self.difficulty == 'easy' and rng.random() < .4:
                    foe['dist'] = 'M'

    # -- output ------------------------------------------------------------------
    def phrases(self):
        """(section index, beat, tokens, step) covering every cell: what the chart and the source are both made from."""
        out = []
        for index, sec in enumerate(self.sections):
            for b in sec['bars']:
                base = self.bars[b]['step']
                used = [s for s in range(base, base + 16) if self.cells.get(s)]
                if not used:
                    continue
                grain = 4 if all((s - base) % 4 == 0 for s in used) else 2 if all((s - base) % 2 == 0 for s in used) else 1
                tokens = ['&'.join(_token(i) for i in self.cells[s]) if self.cells.get(s) else '.'
                          for s in range(base, base + 16, grain)]
                if out and out[-1][0] == index and out[-1][3] == grain / 4 and \
                        abs(out[-1][1] + len(out[-1][2]) * grain / 4 - base / 4) < 1e-9 and len(out[-1][2]) * grain < 32:
                    out[-1][2].extend(tokens)
                else:
                    out.append([index, base / 4, tokens, grain / 4])
        for row in out:
            while len(row[2]) > 1 and row[2][-1] == '.':
                row[2].pop()
        return [(i, beat, ' '.join(tokens), step) for i, beat, tokens, step in out]

    def build(self):
        chart = Chart(self.bpm, self.offset, self.duration, drift=self.drift)
        phrases = self.phrases()
        for index, sec in enumerate(self.sections):
            chart.section(sec['name'], self.bars[sec['bars'][0]]['step'] / 4)
        for _, beat, tokens, step in phrases:
            chart.phrase(beat, tokens, step)
        return chart, phrases

    # -- 5. repair -------------------------------------------------------------------
    def step_at(self, seconds, want):
        """The step nearest a time that holds something `want` accepts (cue rows of pop-ins sit a lead earlier)."""
        best = None
        for step, items in self.cells.items():
            for item in items:
                if not want(item):
                    continue
                for s in (step, step - self.lead):
                    gap = abs(self.T(s) - seconds)
                    if gap < .03 and (best is None or gap < best[0]):
                        best = (gap, step, item)
        return best

    def drop(self, step, item):
        self.cells[step].remove(item)
        if not self.cells[step]:
            del self.cells[step]

    def repair(self, problem):
        at = float(problem.split('s:')[0])
        gun = lambda i: i['k'] in 'ntc'                      # noqa: E731
        guard = lambda i: i['k'] == 's'                      # noqa: E731
        move = lambda i: i['k'] in '|_-'                     # noqa: E731

        def guns(lo, hi):
            return sorted(((self.T(s), s, i) for s, items in self.cells.items() for i in items
                           if gun(i) and lo <= self.T(s) - at < hi), key=lambda g: (g[0], g[1]))
        if 'shooters on one beat' in problem or 'inside 1.5 s' in problem:
            found = guns(-.02, .02) if 'one beat' in problem else guns(-.001, 1.5)
            off = [g for g in found if g[1] % 4] or found
            if off:
                return self.drop(off[-1][1], off[-1][2])
        elif 'quarter second before a strike' in problem:
            for _, s, i in guns(-.29, .21):
                self.drop(s, i)
            return
        elif 'second before a strike' in problem:
            found = guns(-1.01, -.27)
            if found:
                return self.drop(found[0][1], found[0][2])
        elif 'out wide' in problem:
            for _, s, i in guns(-.61, .61):
                if abs(i['col']) > 1 and not i['row']:
                    i['col'] = 1 if i['col'] > 0 else -1
                    if sum(gun(o) and (o['col'], o['row']) == (i['col'], i['row']) for o in self.cells[s]) > 1:
                        self.drop(s, i)
            return
        elif 'guard for each hand' in problem:
            for _, s, i in guns(-.71, .71):
                self.drop(s, i)
            return
        elif 'pillars on both halves' in problem or 'two obstacle rows' in problem or 'under a duck bar' in problem:
            found = self.step_at(at, move)
            if found:
                return self.drop(found[1], found[2])
        elif 'shield guards' in problem:
            later = sorted((self.T(s), s) for s, items in self.cells.items() if any(guard(i) for i in items)
                           and 0 < self.T(s) - at < .3)
            if later:
                self.cells.pop(later[0][1])
                return
        elif 'runs through the obstacle' in problem or 'stands inside the obstacle' in problem:
            where = float(re.search(r'obstacle at ([\d.]+)s', problem).group(1))
            block = self.step_at(where, move)
            if 'runs through' in problem:
                if block:
                    return self.drop(block[1], block[2])
            else:
                foe = self.step_at(at, lambda i: gun(i) and not i['row'] and abs(i['col']) <= 0)
                if foe:
                    side = {'L': 1, 'R': -1}.get(block[2].get('where'), 1 if foe[1] % 8 else -1) if block else 1
                    foe[2]['col'] = side
                    if sum(gun(o) and (o['col'], o['row']) == (side, 0) for o in self.cells[foe[1]]) > 1:
                        self.drop(foe[1], foe[2])
                    return
        # Anything not understood: clear the moment.
        found = self.step_at(at, lambda i: True)
        if found:
            self.cells.pop(found[1], None)

    # -- the log ---------------------------------------------------------------------
    def describe(self, chart):
        counts = {}
        for index, sec in enumerate(self.sections):
            lo = self.bars[sec['bars'][0]]['step']
            hi = self.bars[sec['bars'][-1]]['step'] + 16
            items = [i for s in range(lo, hi) for i in self.cells.get(s, ())]
            counts[index] = (sum(i['k'] in 'ntc' for i in items), sum(i['k'] == 's' for i in items),
                             sum(i['k'] in '|_-' for i in items))
        lines = [f'{self.duration:.0f} s at {self.bpm:g} BPM, style {self.style_name}, difficulty {self.difficulty}, '
                 f'seed {self.seed}: {len(self.sections)} sections, {len(chart.hits)} enemies '
                 f'({len(chart.hits) * 60 / self.duration:.0f}/min), '
                 f'{sum(c[1] for c in counts.values())} strikes, {sum(c[2] for c in counts.values())} obstacles']
        for index, sec in enumerate(self.sections):
            first, last = self.bars[sec['bars'][0]], self.bars[sec['bars'][-1]]
            levels = [self.bars[b]['level'] for b in sec['bars']]
            kicks = sum(self.bars[b]['kicks'] for b in sec['bars']) / len(sec['bars'])
            snares = sum(self.bars[b]['snares'] for b in sec['bars']) / len(sec['bars'])
            heard = f'{min(levels):.0f} to {max(levels):.0f} dB'
            if sec['event'] == 'hit':
                heard += f', jumps {sec["jump"]:+.0f} dB'
            elif sec['event'] != 'carries on' and sec['event'] != 'start':
                heard += f', {sec["event"]}'
            heard += ', no drums' if sec['drumless'] else f', {kicks:.0f} kick and {snares:.0f} snare steps a bar'
            fills = sum('fill' in self.bars[b]['notes'] for b in sec['bars'])
            if fills:
                heard += f', {fills} fill{"s" if fills > 1 else ""}'
            chose = IDEAS[sec['idea']]
            if sec['guard']:
                chose = ('a guard for each hand on the downbeat, then ' if sec['guard'] == 'both'
                         else 'a guard on the downbeat, then ') + chose
            if sec['back'] is not None:
                chose += f' (bars {self.bars[sec["back"]["bars"][0]]["number"]} on, back mirrored with Toughs)'
            quiet = [self.bars[b]['number'] for b in sec['bars'] if b in self.empty]
            breath = [self.bars[b]['number'] for b in sec['bars'] if b in self.breaths]
            if quiet:
                chose += f'; bar {", ".join(map(str, quiet))} left empty before the jump' if quiet[-1] != self.bars[-1]['number'] \
                    else '; the ending left empty'
            if breath:
                chose += f'; a breath in bar {", ".join(map(str, breath))}'
            shots, strikes, moves = counts[index]
            sec['line'] = (f'bars {first["number"]}-{last["number"]} ({first["time"]:.1f}-{last["time"] + 4 * self.unit:.1f} s) '
                           f'{sec["label"]}: heard {heard}. Chose {chose}. '
                           f'{shots} shots, {strikes} strikes, {moves} obstacles.')
            lines.append(sec['line'])
        if self.fixes:
            lines.append(f'repairs after Chart.report(): {len(self.fixes)} ('
                         + '; '.join(sorted({re.sub(r"^[\d.]+s: ", "", f) for f in self.fixes}))[:400] + ')')
        return lines


def draft_chart(accents, *, seed=0, style='balanced', difficulty='hard', ceiling=1, open_sky=False,
                drumless='footwork'):
    """A complete first-draft chart for a recording.

    accents     the dict from tools.listen.accent_map, or the path of its JSON
    seed        the same seed gives the same chart
    style       'balanced', 'melee' (more strikes), 'gun' (almost none), 'cardio' (more leans and squats)
    difficulty  'hard', or 'normal' / 'easy', which remove cues the way the built-in charts do
    ceiling     rows an enemy may be raised: 0 under a low roof, 1 by default; open_sky allows 2
    drumless    'footwork': a stretch with no drums gets only leans and squats (docs/charting.md);
                'sparse': it gets a few enemies that appear in place, as the built-in charts do

    The chart carries ``log`` (see explain), ``phrases`` (see to_source) and ``plan``.
    """
    if not isinstance(accents, dict):
        accents = json.loads(Path(accents).read_text())
    d = _Draft(accents, seed, style, difficulty, 2 if open_sky else ceiling, drumless)
    if not d.bars:
        raise ValueError('The accent map has no full bars.')
    d.segment()
    d.choose_ideas()
    d.set_budget()
    d.bar_of = {bar['step'] + k: b for b, bar in enumerate(d.bars) for k in range(16)}
    d.idea_of = {b: sec['idea'] for sec in d.sections for b in sec['bars']}
    numbers = {}
    for sec in d.sections:
        numbers[sec['label']] = numbers.get(sec['label'], 0) + 1
        sec['name'] = f'{sec["label"].capitalize()} {numbers[sec["label"]]}: {sec["idea"].replace("_", " ")}'
        d.fill(sec)
    d.dodge_fill()
    d.closing()
    if difficulty != 'hard':
        d.soften()
    d.tidy_sightlines()
    for _ in range(400):
        chart, phrases = d.build()
        problems = chart.report()[1]
        if not problems:
            break
        d.fixes.append(problems[0])
        d.repair(problems[0])
    else:
        raise RuntimeError('The draft could not be repaired: ' + '; '.join(problems[:5]))
    chart.log = d.describe(chart)
    chart.phrases = phrases
    chart.plan = {'bpm': d.bpm, 'offset': d.offset, 'duration': d.duration, 'drift': d.drift, 'seed': seed,
                  'style': style, 'difficulty': difficulty,
                  'sections': [{'name': s['name'], 'label': s['label'], 'idea': s['idea'], 'line': s['line'],
                                'beat': d.bars[s['bars'][0]]['step'] / 4, 'bars': len(s['bars']),
                                'first_bar': d.bars[s['bars'][0]]['number'], 'drumless': s['drumless'],
                                'mirror': s['mirror']} for s in d.sections],
                  'empty_bars': sorted(d.bars[b]['number'] for b in d.empty),
                  'budget': list(d.budget)}
    return chart


def explain(chart):
    """What was heard and what was chosen, one line per section."""
    return '\n'.join(chart.log)


def to_source(chart, name='song_chart'):
    """The draft as a Python function in the phrase notation of gunkata/scenes.py.

    `name` is the function's name: pass `'KEY_chart'` for the level it goes into."""
    plan = chart.plan

    def number(value):
        return f'{value:g}'
    drift = f', drift={[tuple(d) for d in plan["drift"]]!r}' if plan['drift'] else ''
    lines = [f'def {name}(duration):',
             f'    # Drafted by gunkata.autochart (seed {plan["seed"]}, style {plan["style"]}, {plan["difficulty"]}).',
             '    # Desktop checks only: nobody has played this. Refine it section by section.',
             f'    c = Chart({number(plan["bpm"])}, {number(plan["offset"])}, duration{drift})']
    for index, sec in enumerate(plan['sections']):
        lines.append('')
        text = sec['line']
        while text:
            cut = text if len(text) <= 104 else text[:text.rfind(' ', 0, 104)]
            lines.append('    # ' + cut)
            text = text[len(cut):].lstrip()
        lines.append(f'    c.section({sec["name"]!r}, {number(sec["beat"])})')
        for _, beat, tokens, step in (p for p in chart.phrases if p[0] == index):
            lines.append(f'    c.phrase({number(beat)}, {tokens!r}' + (f', step={number(step)}' if step != 1 else '') + ')')
    lines += ['', '    return c', '']
    return '\n'.join(lines)
