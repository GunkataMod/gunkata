"""Write charts the way the built-in scenes are written.

A chart is authored in beats with a compact phrase notation, uses the stock
enemy sequences that ship with every Pistol Mix export, and places enemies on
the game's own column/row grid. The recipes below (which sequence, which
facing, where a shield guard ends its run) are the most common combinations in
the built-in Hard charts.

Phrase notation: tokens separated by spaces, one token per step, ``.`` is a
rest and ``&`` joins things that share a step.

    n-1      Normal enemy, column -1 (columns -3..3, 0 is dead ahead)
    t+2^     Tough (two hits), column +2, one row up (``^^`` two up, ``v`` down)
    cN0      Heavy (four hits) at Near range; ``F`` is Far, default Middle
    n+1:bsE  choose a sequence by its short name (see SEQUENCES)
    s0       shield guard that runs up to be pistol-whipped; ``s-`` / ``s+``
             bring it in half a metre left or right of centre, ``s--`` / ``s++``
             0.8 m (use these beside a pillar, so the lean carries the strike);
             ``s-&s+`` is one for each hand
    b0^      flying bomb at head height, flying straight at the player; ``b-1`` / ``b+1`` are half a
             metre left or right of the head (lanes, not grid columns: a bomb in grid column 1 passes
             3 m wide and never threatens). ``v`` / ``^`` put it at 0.5 or 1.5 m. m- / m+ a rider
             galloping past on a side
    u-2^     sentry turret
    |L |R    pillar on the left or right half of the lane (lean away from it)
    |C       centre pillar, |FL |FR |EL |ER the outer pillars, |G a narrow gate
    _        deep duck bar, - shallow duck bar, ~ a deep bar that rises at the last second
    ^        after a column puts the enemy on a perch 4 m up (the stage adds the perch;
             a trailing ``!`` leaves it out, for an enemy standing on scenery. Use it only
             after the simulator has shown scenery under those feet: nothing checks it, and
             without it the build fails if a raised enemy has no perch)
"""
from bisect import bisect_right
import copy
import json
from math import ceil, cos, radians, sin
from pathlib import Path

KINDS = {'n': 'Normal', 't': 'Tough', 'c': 'ChuckNorris', 's': 'Shield', 'b': 'FlyingBomb',
         'm': 'Mounted Enemy', 'u': 'Normal Turret', 'g': 'Minigun Turret'}
DISTANCES = {'N': 'Near', 'M': 'Middle', 'F': 'Far'}
SEQUENCES = {
    'def': '__DefaultEnemySequence',            # runs in, arrives on the beat, fires half a second later
    'early': '__DefaultEnemySequence_EarlyFire',
    'nofire': '__DefaultEnemySequence_NoFire',
    'bs': 'BeatSpawn_Stationary',               # appears a beat ahead (see Chart.pop_lead), fires a second after appearing
    'bsE': 'BeatSpawn_Stationary_Early',        # fires a quarter second after appearing: before the beat you are meant to shoot on
    'bsN': 'BeatSpawn_Stationary_NoFire',
    'aim': 'BeatSpawn_Stationary_AimOnly',
    'stE': 'Stationary_Early',
    'once': 'Stationary_ShootOnce',
    'rfs': 'Run Forward_Shoot',
    'rss': 'Run_Shoot_Stop',
    'rbs': 'Run_BeatShoot_Stop',
    'brss': 'BeatSpawn_Run_Shoot_Stop',
    'walk': 'Walk_Shoot_Stop',
    'long': '__Long Run',
    'dance': 'Dance_01',
    'shield': '__DefaultShieldRun',
    'drop': '__RobotLand',                      # drops in from four metres up, lands a beat ahead, fires a second later
    'bomb': 'Gallop_Forward_NoShoot',
    'ride': 'Gallop_Forward_ShootEarly',
    'rideLate': 'Gallop_Forward_ShootLate',
    'rideBeat': 'Gallop_Forward_BeatShoot',
}
RUN_IN = {'def', 'early', 'nofire', 'rfs', 'rss', 'rbs', 'brss', 'walk', 'long'}
PILLARS = {'L': 'Left', 'R': 'Right', 'C': 'Center', 'FL': 'FarLeft', 'FR': 'FarRight',
           'EL': 'EvenMoreLeft', 'ER': 'EvenMoreRight'}
MIRROR_PILLAR = {'L': 'R', 'R': 'L', 'C': 'C', 'FL': 'FR', 'FR': 'FL', 'EL': 'ER', 'ER': 'EL', 'G': 'G'}
# A shield guard at Middle range with its run ending eleven metres closer stops
# right in front of the rail: the built-in charts use this for nine guards in ten.
SHIELD_PULL = -11.0
# A flying bomb flies straight along its facing at 10 m/s and does not home in (Gallop_Forward_NoShoot, the
# sequence the built-in charts give 253 of their 298 bombs). They put 285 of 298 in grid column 0, within half a
# metre of the rail sideways and 0.5 to 1.5 m up, so it comes at the player. A bomb's lane is BOMB_LANE metres.
BOMB_LANE = 0.5
BOMB_REACH = 0.75          # m: a bomb whose path never comes this near the player's body is ignorable
# What the built-in Normal and Easy charts keep of their Hard chart (docs/music_to_chart.md): the
# share of cue moments, one heavy in `heavy` and one Tough in `tough` left as they are, one enemy
# taken from every `multi`-th cue of two or more, and every `dodge`-th plain obstacle removed.
EASIER = {'Normal': {'keep': .82, 'heavy': 2, 'tough': (5, (1, 3)), 'multi': 4, 'walls': False, 'dodge': 4},
          'Easy': {'keep': .69, 'heavy': 4, 'tough': (4, (1, 2, 3)), 'multi': 2, 'walls': True, 'dodge': 3}}
SOFTER = {'ChuckNorris': 'Tough', 'Tough': 'Normal'}


def stock_sequences():
    """The game's sequence dictionary, from the local cache `python3 -m gunkata setup` makes."""
    from .sequences import load
    return load()


def _number(value):
    return f'{value:.6f}'.rstrip('0').rstrip('.') if abs(value) > 5e-7 else '0'


class Chart:
    """Collects enemies, obstacles and scenery events on a (possibly drifting) beat grid."""
    allowed_guard_pairs = ()    # (t0, t1) seconds of shield-guard pairs a design allows closer than 0.28 s (one swing takes both)
    allowed_crowding = ()       # guard times with a deliberately staged wide shooter or rider
    record_leads = False        # True for a level that gives enemies a spawn lead of its own: their due times go into the
                                # ZIP (gunkata_due.pw_meta) for the desk tools; a level that does not ask writes nothing

    def __init__(self, bpm, offset, duration, *, drift=(), side_entry=True):
        self.bpm, self.offset, self.duration = bpm, offset, duration
        self.unit = 60 / bpm
        # A pop-in enemy (BeatSpawn sequence) appears this many beats before the beat it is
        # written on, so the player sees it, then shoots it on the beat. Half a second or more.
        self.pop_lead = max(1, ceil(.5 / self.unit - .05))
        # Whether runners may enter from beyond the side columns. False in corridors,
        # where the walls would hide them until they arrive.
        self.side_entry = side_entry
        self.hits = []         # (seconds the player should act, kind, col, row, sequence) for the review
        # drift: (beat, seconds) corrections, linearly interpolated, for live recordings.
        self.drift = sorted(drift)
        self.rows = {}
        self.perches = []      # world positions of enemies that need something to stand on
        self.on_scenery = []   # raised enemies written with a trailing `!`: scenery is said to be under them
        self.prop_rows = set() # times of obstacles a scenery prop is built around: never thinned out
        self.difficulty = 'Hard'
        self.events = []
        self.sections = []
        self.notes = []

    # -- time ------------------------------------------------------------
    def time(self, beat):
        shift = 0.0
        if self.drift:
            beats = [b for b, _ in self.drift]
            i = bisect_right(beats, beat)
            if i == 0:
                shift = self.drift[0][1]
            elif i == len(self.drift):
                shift = self.drift[-1][1]
            else:
                (b0, s0), (b1, s1) = self.drift[i - 1], self.drift[i]
                shift = s0 + (s1 - s0) * (beat - b0) / (b1 - b0)
        return self.offset + beat * self.unit + shift

    def beat_at(self, seconds):
        """Invert time() by bisection. Drift is small, so this converges fast."""
        lo, hi = -8.0, self.duration / self.unit + 8
        for _ in range(48):
            mid = (lo + hi) / 2
            if self.time(mid) < seconds:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    @staticmethod
    def bar(number, beat=1.0):
        """Beat index of a 1-based bar and 1-based beat within it (4/4)."""
        return (number - 1) * 4 + (beat - 1)

    def _row(self, beat):
        seconds = round(self.time(beat), 5)
        if not 0.3 <= seconds < self.duration - 0.4:
            raise ValueError(f'Beat {beat:g} ({seconds:.2f}s) is outside the playable part of the track.')
        return self.rows.setdefault(seconds, {'beat': beat, 'targets': [], 'obstacles': []})

    # -- enemies ---------------------------------------------------------
    def foe(self, beat, col=0, row=0, kind='n', dist='M', seq=None, *, dx=0.0, dy=0.0, dz=0.0,
            yaw=None, shielded=False, bonus=False, perch=True):
        if kind not in KINDS or dist not in DISTANCES or not -3 <= col <= 3 or not -2 <= row <= 2:
            raise ValueError(f'Bad enemy at beat {beat:g}.')
        if seq is None:
            seq = {'s': 'shield', 'b': 'bomb', 'm': 'ride', 'u': 'once', 'g': 'bs'}.get(kind, 'def')
            if row and kind in 'ntc':
                # An enemy on a perch appears there instead of running in.
                seq = 'bs'
        name = SEQUENCES.get(seq, seq)
        if yaw is None:
            # Runners enter from their own side of the stage; everything else faces the rail.
            yaw = 180 if (seq not in RUN_IN or col == 0 or kind in 'sbm' or not self.side_entry) \
                else (90 if col < 0 else 270)
        act = (self.time(beat), kind, col + dx / 3, row, name)
        self.hits.append(act)
        if name.startswith(('BeatSpawn', '__RobotLand')):
            beat -= self.pop_lead
            if self.record_leads and self.pop_lead != max(1, ceil(.5 / self.unit - .05)):
                # A lead of this enemy's own: the built ZIP does not show it, so record its designer's time
                # (export writes it to gunkata_due.pw_meta; gunkata.body.pack and the gates read it).
                self.__dict__.setdefault('lead_marks', []).append(
                    {'cue': round(self.time(beat), 5), 'placement': f'{col},{row}', 'seq': name,
                     'due': round(act[0], 5)})
        half = radians(yaw) / 2
        offset = (dx, dy, dz, 0, sin(half), 0, cos(half))
        if (row > 0 or dy > .5) and kind in 'ntcug':
            reach = {'N': 4.0, 'M': 12.0, 'F': 24.0}[dist]
            spot = (col * 3.0 + dx, row * 4.0 + dy, self.time(beat) * 3.0 + reach + dz)
            (self.perches if perch else self.on_scenery).append(spot)
        self._row(beat).setdefault('acts', []).append(act)      # parallel to targets: when and where each is dealt with
        self._row(beat)['targets'].append({
            'enemyType': KINDS[kind], 'distance': DISTANCES[dist], 'placement': f'{col},{row}',
            'enemyOffset': ','.join(_number(v) for v in offset), 'enemySequence': name,
            'bonusEnemy': str(bool(bonus)), 'shielded': str(bool(shielded)),
            'noGround': 'False', 'noCarve': 'False',
        })

    def shield(self, beat, dx=0.0):
        """A shield guard that finishes its run in whipping range on this beat."""
        self.foe(beat, 0, 0, 's', 'M', 'shield', dx=dx, dz=SHIELD_PULL)

    def bomb(self, beat, lane=0, height=1.0):
        """A flying bomb that flies at the player: `lane` half-metres left (-) or right (+) of the rail."""
        self.foe(beat, 0, 0, 'b', 'M', 'bomb', dx=lane * BOMB_LANE, dy=height)

    def rider(self, beat, side, lane=4.5, seq='ride'):
        self.foe(beat, 0, 0, 'm', 'M', seq, dx=side * lane)

    # -- obstacles ---------------------------------------------------------
    def pillar(self, beat, where):
        row = self._row(beat)
        for code in (('EL', 'ER') if where == 'G' else (where,)):
            row['obstacles'].append({'type': 'Sidestep', 'placement': PILLARS[code]})

    def duck(self, beat, deep=True):
        self._row(beat)['obstacles'].append({'type': 'LimboShort' if deep else 'LimboTall',
                                             'placement': 'Center'})

    def rising(self, beat, kind='LimboShort', x=0.0):
        """An obstacle that stays buried and comes up in the last half second before the beat.

        Use it where a scenery prop is the thing to dodge: the prop arrives on an
        empty lane and the obstacle rises inside it. Only the Rocks obstacle set
        does this; in any other set the obstacle simply stands there.
        """
        if kind not in ('LimboShort', 'LimboTall', 'Sidestep'):
            raise ValueError(f'Unknown rising obstacle {kind}.')
        self.prop_rows.add(round(self.time(beat), 5))
        self._row(beat).setdefault('dynamic', []).append({
            'type': kind, 'localOffset': f'{_number(x)},0,0.5', 'rotation': '0,0,0,1', 'count': '1',
            'spacing': '0', 'startPoint': '0.5', 'duration': '0', 'isStatic': 'False'})

    def duck_at(self, seconds, deep=True):
        """A duck bar at a fixed time, for bars that a scenery prop is built around."""
        beat = self.beat_at(seconds)
        self.duck(beat, deep)
        self.prop_rows.add(round(self.time(beat), 5))

    def pillar_at(self, seconds, where):
        beat = self.beat_at(seconds)
        self.pillar(beat, where)
        self.prop_rows.add(round(self.time(beat), 5))

    # -- scenery -----------------------------------------------------------
    def event(self, beat, name, *, lead=0.0):
        """Fire a scenery event `lead` seconds before a beat."""
        self.events.append((round(self.time(beat) - lead, 5), name))

    def event_at(self, seconds, name):
        self.events.append((round(seconds, 5), name))

    def section(self, name, beat):
        self.sections.append((name, beat))

    # -- phrases -----------------------------------------------------------
    def phrase(self, start, tokens, step=1.0, *, mirror=False, repeat=1, every=None):
        """Lay out a phrase. `repeat` plays it again every `every` beats (default its length)."""
        steps = tokens.split()
        length = len(steps) * step
        every = length if every is None else every
        for turn in range(repeat):
            for index, cell in enumerate(steps):
                beat = start + turn * every + index * step
                for token in cell.split('&'):
                    if token != '.':
                        self._token(beat, token, mirror)
        return start + repeat * every

    def _token(self, beat, token, mirror):
        sign = -1 if mirror else 1
        if token == '_':
            return self.duck(beat, True)
        if token == '-':
            return self.duck(beat, False)
        if token == '~':
            return self.rising(beat)       # needs the Rocks obstacle set; see docs/format.md
        if token[0] == '|':
            code = token[1:]
            if code not in MIRROR_PILLAR:
                raise ValueError(f'Unknown pillar {token!r}.')
            return self.pillar(beat, MIRROR_PILLAR[code] if mirror else code)
        body, _, seq = token.partition(':')
        perch = not body.endswith('!')
        body = body.rstrip('!')
        kind, rest = body[0], body[1:]
        if kind not in KINDS:
            raise ValueError(f'Unknown token {token!r}.')
        dist = 'M'
        if rest[:1] in DISTANCES:
            dist, rest = rest[0], rest[1:]
        row = rest.count('^') - rest.count('v')
        rest = rest.replace('^', '').replace('v', '')
        if kind == 's':
            side = {'': 0, '0': 0, '-': -.5, '+': .5, '--': -.8, '++': .8}[rest]
            return self.shield(beat, dx=sign * side)
        if kind == 'm':
            side = {'-': -1, '+': 1}[rest[:1]]
            return self.rider(beat, sign * side, seq=seq or 'ride')
        col = sign * int(rest or 0)
        if kind == 'b':
            return self.bomb(beat, col, height=1.0 + .5 * row)
        self.foe(beat, col, row, kind, dist, seq or None, perch=perch)

    # -- output ------------------------------------------------------------
    def beat_data(self):
        groups = []
        for seconds in sorted(self.rows):
            row = self.rows[seconds]
            groups.append({'time': _number(seconds), 'sample': '0', 'label': '',
                           'targets': row['targets'], 'obstacles': row['obstacles'],
                           'dynamicObstacles': row.get('dynamic', [])})
        return groups

    def draft(self, phases):
        """A draft for gunkata.export.build_scene. `phases` are (name, start, end) in seconds."""
        counts = {'target': sum(len(r['targets']) for r in self.rows.values()),
                  'duck': sum(o['type'] != 'Sidestep' for r in self.rows.values()
                              for o in (*r['obstacles'], *r.get('dynamic', ()))),
                  'sidestep': sum(o['type'] == 'Sidestep' for r in self.rows.values() for o in r['obstacles'])}
        from .sequences import used as used_sequences
        beat_data = self.beat_data()
        # The level carries only the definitions it names. The game uses its own copy of any sequence
        # it knows (docs/format.md); the desktop tools read these for timing.
        names = {target['enemySequence'] for group in beat_data for target in group['targets']}
        draft = {
            'bpm': self.bpm, 'duration': self.duration, 'offset': self.offset,
            'seed': 0, 'profile': 'chartkit', 'density': 1,
            'phases': [{'name': name, 'start': start, 'end': end} for name, start, end in phases],
            'counts': counts, 'events': [],
            'beat_data': beat_data, 'sequence_dictionary': used_sequences(stock_sequences(), names),
        }
        if self.__dict__.get('lead_marks'):
            draft['due_marks'] = list(self.lead_marks)      # only a level that sets a lead of its own has any
        return draft

    def floating(self, placements):
        """Raised enemies with nothing under their feet, as report lines.

        `placements` are the perches the stage added. Every enemy above the floor (riders and
        flying bombs aside) must stand on one of them, or have been written with a trailing
        `!`, which is a promise that scenery checked in the simulator is under it.
        """
        decks = [tuple(float(v) for v in p['point'].split(',')[:3]) for p in placements]
        reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
        found = []
        for seconds, row in sorted(self.rows.items()):
            for target in row['targets']:
                if target['enemyType'] in ('FlyingBomb', 'Mounted Enemy', 'Shield'):
                    continue
                offset = [float(v) for v in target['enemyOffset'].split(',')]
                col, level = (int(v) for v in target['placement'].split(','))
                x, y, z = col * 3 + offset[0], level * 4 + offset[1], seconds * 3 + reach[target['distance']] + offset[2]
                if y <= .5:
                    continue
                if any(abs(x - a) < .3 and abs(y - b) < .2 and abs(z - c) < .6 for a, b, c in decks):
                    continue
                if any(abs(x - a) < .05 and abs(y - b) < .05 and abs(z - c) < .05 for a, b, c in self.on_scenery):
                    continue
                found.append(f'{seconds:.2f}s: an enemy {y:g} m up at x {x:g} has nothing to stand on')
        return found

    # -- easier difficulties -------------------------------------------------
    def thinned(self, difficulty, *, downbeat=0, keep_obstacles=True):
        """The Normal or Easy chart derived from this (Hard) one, as a new Chart.

        It removes what the built-in charts remove first (docs/music_to_chart.md): cues half a
        beat after another, cues off the beat, the extras of a bar of seven or more, then other
        whole beats and last of all downbeats, until 82% (Normal) or 69% (Easy) of the cue
        moments are left. Every guard, every wall's and heavy's moment, the first cue of each
        section and the last cue of the chart stay. What stays is softened: most heavies become
        Toughs, some Toughs Normals, and some cues of two or more lose their widest enemy.
        Nobody is moved, so every enemy that is left stands where the Hard chart was checked.

        `downbeat` is the beat index of any bar line. Obstacles all stay unless `keep_obstacles`
        is false, and then only plain ones go: never one a prop is built around (`rising`,
        `duck_at`, `pillar_at`). A scene whose art carries a shell or a perch per obstacle must
        keep them all, because the difficulties of one scene share the art.
        """
        if difficulty == 'Hard':
            return self
        if difficulty not in EASIER:
            raise ValueError('Choose Easy, Normal or Hard.')
        rule = EASIER[difficulty]
        new = copy.copy(self)
        new.difficulty = difficulty
        new.rows = {seconds: {**row, 'targets': [dict(t) for t in row['targets']], 'acts': list(row.get('acts', ())),
                              'obstacles': list(row['obstacles']), 'dynamic': list(row.get('dynamic', ()))}
                    for seconds, row in self.rows.items()}
        # A cue moment is everything dealt with at one time, wherever its row is (a pop-in's row is early).
        moments = {}
        for seconds in sorted(new.rows):
            row = new.rows[seconds]
            for target, act in zip(row['targets'], row['acts']):
                moments.setdefault(round(act[0], 3), []).append((seconds, target))
        order = sorted(moments)
        beats = {at: self.beat_at(at) for at in order}
        marks = sorted(self.time(beat) for _, beat in self.sections)
        protected = {order[-1]} if order else set()
        for mark in marks:
            later = [at for at in order if at >= mark - .01]
            if later:
                protected.add(later[0])
        per_bar = {}
        for at in order:
            bar = (round(beats[at]) - downbeat) // 4
            per_bar[bar] = per_bar.get(bar, 0) + len(moments[at])
        tiers = {}
        for index, at in enumerate(order):
            kinds = [target['enemyType'] for _, target in moments[at]]
            if at in protected or 'Shield' in kinds or 'ChuckNorris' in kinds or len(kinds) >= 3:
                continue
            beat = beats[at]
            whole = abs(beat - round(beat)) < .1
            score = 0 if whole and (round(beat) - downbeat) % 4 == 0 else 1 if whole else 4
            if index and beat - beats[order[index - 1]] <= .55:
                score += 3
            if per_bar[(round(beat) - downbeat) // 4] >= 7:
                score += 2
            tiers.setdefault(score, []).append(at)
        remove = round(len(order) * (1 - rule['keep']))
        gone = set()
        for score in sorted(tiers, reverse=True):
            tier = tiers[score]
            take = min(remove - len(gone), len(tier))
            if take <= 0:
                break
            # Spread what goes evenly through the song instead of emptying its start.
            gone.update(tier[int((i + .5) * len(tier) / take)] for i in range(take))
        for at in gone:
            for seconds, target in moments[at]:
                row = new.rows[seconds]
                index = next(i for i, t in enumerate(row['targets']) if t is target)
                del row['targets'][index], row['acts'][index]
        # Soften what is left.
        heavies = toughs = multis = 0
        letters = {'Tough': 't', 'Normal': 'n'}
        for at in order:
            if at in gone:
                continue
            group = moments[at]
            for seconds, target in group:
                kind = target['enemyType']
                if kind == 'ChuckNorris':
                    soften = heavies % rule['heavy'] != 0
                    heavies += 1
                elif kind == 'Tough':
                    soften = toughs % rule['tough'][0] in rule['tough'][1]
                    toughs += 1
                else:
                    continue
                if soften:
                    row = new.rows[seconds]
                    index = next(i for i, t in enumerate(row['targets']) if t is target)
                    target['enemyType'] = SOFTER[kind]
                    row['acts'][index] = (row['acts'][index][0], letters[SOFTER[kind]], *row['acts'][index][2:])
            shooters = [(seconds, target) for seconds, target in group
                        if target['enemyType'] in ('Normal', 'Tough', 'ChuckNorris')]
            if len(shooters) >= 2:
                multis += 1
                if multis % rule['multi'] == 0 or (rule['walls'] and len(shooters) >= 3):
                    def width(item):
                        col = int(item[1]['placement'].split(',')[0]) * 3 + float(item[1]['enemyOffset'].split(',')[0])
                        return (item[1]['enemyType'] != 'ChuckNorris', abs(col), col)
                    seconds, target = max(shooters, key=width)
                    row = new.rows[seconds]
                    index = next(i for i, t in enumerate(row['targets']) if t is target)
                    del row['targets'][index], row['acts'][index]
        if not keep_obstacles:
            count = 0
            first = set()
            plain = [seconds for seconds in sorted(new.rows)
                     if new.rows[seconds]['obstacles'] and seconds not in self.prop_rows]
            for mark in marks:
                later = [seconds for seconds in plain if seconds >= mark - .01]
                if later:
                    first.add(later[0])
            for seconds in plain:
                count += 1
                if count % rule['dodge'] == 0 and seconds not in first:
                    new.rows[seconds]['obstacles'] = []
        new.rows = {seconds: row for seconds, row in new.rows.items()
                    if row['targets'] or row['obstacles'] or row['dynamic']}
        for row in new.rows.values():
            if not row['dynamic']:
                del row['dynamic']
        new.hits = sorted(act for row in new.rows.values() for act in row['acts'])
        return new

    def kept(self, other):
        """The share of this chart's cue moments that `other` (a thinned chart) still has."""
        mine = {round(h[0], 3) for h in self.hits}
        return len({round(h[0], 3) for h in other.hits} & mine) / max(1, len(mine))

    # -- the workout ---------------------------------------------------------
    def workout(self):
        """What the chart asks of the body, as report lines, and the lines that flag a lopsided chart.

        Squats and leans a minute, strike sides, the longest run of squats, shots above head height, how the work and the
        rests over two seconds are spread, and the left/right balance of leans, strikes and aim.
        """
        minutes = self.duration / 60
        ducks, deep, leans = [], 0, {'left': 0, 'right': 0, 'either': 0}
        for seconds in sorted(self.rows):
            row = self.rows[seconds]
            things = [*row['obstacles'], *row.get('dynamic', ())]
            bars = [o for o in things if o['type'] != 'Sidestep']
            if bars:
                ducks.append(seconds)
                deep += any(o['type'] == 'LimboShort' for o in bars)
            sides = set()
            for o in things:
                if o['type'] == 'Sidestep':
                    x = float(o['localOffset'].split(',')[0]) if 'localOffset' in o else \
                        (-1 if 'Left' in o['placement'] else 1 if 'Right' in o['placement'] else 0)
                    sides.add('right' if x < 0 else 'left' if x > 0 else 'either')      # lean away from the pillar
            if len(sides) == 1:
                leans[sides.pop()] += 1
        best, run = (0, 0.0, 0.0), []
        for seconds in ducks:
            run = [*run, seconds] if run and seconds - run[-1] <= 3.0 else [seconds]
            if len(run) > best[0]:
                best = (len(run), run[0], run[-1] - run[0])
        strikes = {'left': 0, 'right': 0, 'either': 0}
        aim = {'left': 0, 'right': 0}
        high = 0
        for _, kind, col, level, _ in self.hits:
            side = 'left' if col < -.05 else 'right' if col > .05 else 'either'
            if kind == 's':
                strikes[side] += 1
            else:
                high += level >= 1
                if side != 'either':
                    aim[side] += 1
        moments = sorted({round(h[0], 2) for h in self.hits} | {round(t, 2) for t in self.rows
                         if self.rows[t]['obstacles'] or self.rows[t].get('dynamic')})
        work, rests, start = [], [], moments[0] if moments else 0.0
        for a, b in zip(moments, moments[1:]):
            if b - a > 2.0:
                work.append(a - start)
                rests.append(b - a)
                start = b
        if moments:
            work.append(moments[-1] - start)
        middle = sorted(work)[len(work) // 2] if work else 0.0
        lines = [
            f'  workout: {len(ducks) / minutes:.1f} squats/min ({deep} deep, {len(ducks) - deep} shallow; longest run '
            f'{best[0]} in {best[2]:.1f}s from {best[1]:.1f}s), {sum(leans.values()) / minutes:.1f} leans/min',
            f'  strikes: {strikes["left"]} left side, {strikes["right"]} right, {strikes["either"]} centre '
            f'({sum(strikes.values()) / minutes:.1f}/min); {high} shots above head height',
            f'  work and rest: {len(work)} spells of work (median {middle:.1f}s, longest {max(work, default=0):.1f}s), '
            f'{len(rests)} rests over 2s (longest {max(rests, default=0):.1f}s, {sum(rests):.0f}s in all)',
        ]
        shares, flags = [], []
        for name, sides in (('leans', leans), ('strikes', strikes), ('aim', aim)):
            total = sides['left'] + sides['right']
            if not total:
                continue
            left = sides['left'] / total
            shares.append(f'{name} {left * 100:.0f}/{(1 - left) * 100:.0f}')
            # R018: the 90th percentile of lean imbalance is 83.2%.
            if total >= 10 and not ((.15 <= left <= .85) if name == 'leans' else (.4 <= left <= .6)):
                flags.append(f'  ? unbalanced {name}: {sides["left"]} left, {sides["right"]} right')
        lines.append('  balance left/right: ' + ', '.join(shares))
        return lines + flags, flags

    def texture(self, downbeat=0):
        """How the chart groups its verbs into passages, as report lines, and the lines that flag a mixture.

        Four-bar blocks from the bar line at `downbeat`: the share given to one verb (85% or more of
        their shots, strikes and dodges) and the share that mix all three (15% or more each). The
        built-in Hard charts give a median 60% of blocks to one verb and mix all three in 5% at the
        90th percentile; this project's first nine levels were 0 to 12% and 8 to 41%
        (docs/patterns.md). A flag does not stop the build.
        """
        from collections import Counter
        acts = [(self.beat_at(h[0]), 'K' if h[1] == 's' else 'S') for h in self.hits]
        acts += [(self.beat_at(seconds), 'D') for seconds, row in self.rows.items()
                 if row['obstacles'] or row.get('dynamic')]
        if not acts:
            return [], []
        bars = {}
        for beat, verb in acts:
            bars.setdefault(int((beat - downbeat + .01) // 4), Counter())[verb] += 1
        blocks = []
        first = min(int((beat - downbeat + .01) // 4) for beat, verb in acts if verb != 'D')     # from the first enemy
        for start in range(first, max(bars) + 1, 4):
            c = Counter()
            for bar in range(start, start + 4):
                c.update(bars.get(bar, {}))
            total = sum(c.values())
            if total >= 3:
                blocks.append((max(c.values()) / total >= .85, all(c[v] / total >= .15 for v in 'SKD')))
        if not blocks:
            return [], []
        one = 100 * sum(a for a, _ in blocks) / len(blocks)
        three = 100 * sum(b for _, b in blocks) / len(blocks)
        lines = [f'  texture: {one:.0f}% of four-bar blocks give one verb (built-in median 60%), {three:.0f}% mix '
                 f'shooting, striking and dodging (built-in 90th percentile 5%)']
        flags = []
        if one < 30:
            flags.append('  ? few passages of one verb: give each passage a shooting figure, a punch sequence or a '
                         'dodge sequence (docs/patterns.md, "The method")')
        if three > 15:
            flags.append('  ? many four-bar blocks mix all three verbs: keep that for a climax (docs/patterns.md)')
        return lines + flags, flags

    # -- review ------------------------------------------------------------
    def against(self, accents):
        """Compare every strike and shot with what tools/listen.py heard at that moment.

        `accents` is the saved map (a dict or a path). A strike should land on a drum; a
        shot on a drum or a note. Returns lines for the report: the share that do,
        then each strike that lands on no drum and each shot that lands on nothing, with
        its time, its bar and beat as `Chart.bar` counts them, and its token.
        """
        if not isinstance(accents, dict):
            accents = json.loads(Path(accents).read_text())
        grid = accents['grid']
        times = [cell['time'] for cell in grid]

        def heard(seconds):
            i = bisect_right(times, seconds)
            best = min((j for j in (i - 1, i) if 0 <= j < len(grid)), key=lambda j: abs(times[j] - seconds))
            cell = grid[best]
            if abs(cell['time'] - seconds) > .07:
                return 0.0, 0.0
            return max(cell['kick'], cell['snare']), cell['tune']

        def where(hit):
            beat = round(self.beat_at(hit[0]) * 4) / 4
            return f'    {hit[0]:7.2f}s  bar {int(beat // 4) + 1} beat {beat % 4 + 1:g}  {self._hit_token(hit)}'

        strikes = [(hit, *heard(hit[0])) for hit in sorted(self.hits) if hit[1] == 's']
        shots = [(hit, *heard(hit[0])) for hit in sorted(self.hits) if hit[1] != 's']
        on_drum = sum(d >= .3 for _, d, _ in strikes)
        on_any = sum(max(d, n) >= .3 for _, d, n in shots)
        # R019: median drum alignment is 77.8% for strikes and 84.6% for shots.
        lines = [f'  strikes on a drum hit: {on_drum}/{len(strikes)}; shots on a drum or note: {on_any}/{len(shots)}']
        loose = [where(hit) for hit, d, _ in strikes if d < .3]
        if loose:
            lines += ['  strikes with no drum under them (aim for 70% or more on a drum; consider moving these; time, bar and beat by Chart.bar, token):', *loose]
        loose = [where(hit) for hit, d, n in shots if max(d, n) < .3]
        if loose:
            lines += ['  shots with no drum or note under them (aim for 75% or more on one; consider moving these; time, bar and beat by Chart.bar, token):', *loose]
        return lines

    @staticmethod
    def _hit_token(hit):
        """The phrase token of a `hits` entry, as near as the entry allows (range is not kept)."""
        _, kind, col, row, name = hit
        if kind == 's':
            side = {0: '0', -.5: '-', .5: '+', -.8: '--', .8: '++'}.get(round(col * 3, 2))
            return 's' + side if side else f's (dx={col * 3:g})'
        if kind == 'm':
            token = 'm-' if col < 0 else 'm+'
        elif kind == 'b' and abs(col * 3 / BOMB_LANE - round(col * 3 / BOMB_LANE)) < 1e-6:
            token = 'b' + f'{round(col * 3 / BOMB_LANE):+d}'.replace('+0', '0')
        else:
            whole = abs(col - round(col)) < 1e-6
            token = kind + (f'{round(col):+d}'.replace('+0', '0') if whole else f'{col:+.2f}') + '^' * max(0, row) \
                + 'v' * max(0, -row)
        short = next((key for key, value in SEQUENCES.items() if value == name), name)
        usual = {'b': 'bomb', 'm': 'ride', 'u': 'once', 'g': 'bs'}.get(kind, 'bs' if row else 'def')
        return token if short == usual else f'{token}:{short}'

    def _clipping(self, notes=False):
        """Enemies that would run or stand inside one of the game's obstacles.

        A guard runs the last five metres to the player: an obstacle on its path within one beat of its cue
        (two beats above 170 BPM) stops the build; one from there up to 1.9 s is a note (punch leads into a
        dodge: R011, the built-in levels do it as often as the reverse). A centre-column enemy that stands
        where an obstacle due about four seconds later will be stops the build.
        """
        spans = {'Left': (-.75, 0), 'Right': (0, .75), 'Center': (-.375, .375), 'FarLeft': (-.98, -.23),
                 'FarRight': (.23, .98), 'EvenMoreLeft': (-1.08, -.33), 'EvenMoreRight': (.33, 1.08)}
        blocks = []
        for seconds, row in self.rows.items():
            for o in (*row['obstacles'], *row.get('dynamic', ())):
                if o['type'] != 'Sidestep':
                    blocks.append((seconds, (-2, 2)))
                elif 'placement' in o:
                    blocks.append((seconds, spans[o['placement']]))
                else:
                    x = float(o['localOffset'].split(',')[0])
                    blocks.append((seconds, (x - .375, x + .375)))
        found = []
        reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
        for seconds, row in self.rows.items():
            for target in row['targets']:
                offset = [float(v) for v in target['enemyOffset'].split(',')]
                col, level = (int(v) for v in target['placement'].split(','))
                x = col * 3 + offset[0]
                if target['enemyType'] == 'Shield':
                    # R011: guard-to-obstacle minimum has a median of 1.546 s.
                    limit = max(.15, 60 / self.bpm) * (2 if self.bpm > 170 else 1)
                    hit = [t for t, (lo, hi) in blocks if .1 < t - seconds < 1.9 and lo - .3 < x < hi + .3]
                    for t in hit:
                        if notes and t - seconds >= limit:
                            found.append(f'{seconds:.2f}s: note: punch leads into a dodge at {t:.2f}s')
                        elif not notes and t - seconds < limit:
                            found.append(f'{seconds:.2f}s: a guard runs through the obstacle at {t:.2f}s')
                elif not notes and level == 0 and offset[1] < .5 and target['enemyType'] not in ('FlyingBomb', 'Mounted Enemy'):
                    stands = seconds + (reach[target['distance']] + offset[2] - .5) / 3
                    hit = [t for t, (lo, hi) in blocks if abs(t - stands) < .3 and lo - .3 < x < hi + .3]
                    if hit:
                        found.append(f'{seconds:.2f}s: an enemy stands inside the obstacle at {hit[0]:.2f}s')
        return found

    def _punch_then_dodge_notes(self):
        return self._clipping(notes=True)

    def _bombs(self):
        """Flying bombs whose straight flight never comes within BOMB_REACH of the player's body.

        The bomb flies at 10 m/s along its facing from about a second before its cue for four seconds; the
        player rides the rail at 3 m/s, body from 0.3 to 1.75 m up.
        """
        reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
        found = []
        for seconds, row in sorted(self.rows.items()):
            for target in row['targets']:
                if target['enemyType'] != 'FlyingBomb' or not target['enemySequence'].startswith('Gallop'):
                    continue            # the skull sequences dive and curve: tools/check_paths.py follows them
                o = [float(v) for v in target['enemyOffset'].split(',')]
                col, level = (int(v) for v in target['placement'].split(','))
                qx, qy, qz, qw = o[3:7]
                heading = (2 * (qx * qz + qy * qw), 1 - 2 * (qx * qx + qy * qy))      # facing's x and z
                x, z, y = col * 3 + o[0], reach[target['distance']] + o[2], level * 4 + o[1]
                vx, vz = 10 * heading[0], 10 * heading[1] - 3.0
                speed = vx * vx + vz * vz
                t = 0.0 if speed < 1e-9 else max(-1.1, min(3.0, -(x * vx + z * vz) / speed))
                side = ((x + vx * t) ** 2 + (z + vz * t) ** 2) ** .5
                up = max(0.0, .3 - y, y - 1.75)
                miss = (side * side + up * up) ** .5
                if miss > BOMB_REACH:
                    found.append(f'{seconds:.2f}s: a flying bomb passes {miss:.1f} m from the player and never '
                                 f'comes at them (write it in the lane: b0, b-1, b+1)')
        return found

    def _crowding(self):
        """Moments that ask for more than two hands can do. Hard is fast, not simultaneous."""
        hits = sorted(self.hits)
        guns = [h for h in hits if h[1] != 's']
        guards = [h for h in hits if h[1] == 's']
        found = []
        seen = set()
        for at in sorted({h[0] for h in hits}):
            same = [h for h in guns if abs(h[0] - at) < .02]
            # R005: the median built-in maximum is six shooters on one beat.
            if len(same) > 6:
                found.append(f'{at:.2f}s: {len(same)} shooters on one beat')
            burst = [h for h in guns if at <= h[0] < at + 1.5]
            # R006: the median built-in maximum is eight shooters in 1.5 s.
            if len(burst) > 8 and round(at) not in seen:
                seen.add(round(at))
                found.append(f'{at:.2f}s: {len(burst)} shooters inside 1.5 s')
        for at in sorted({h[0] for h in guards}):
            pair = sum(abs(h[0] - at) < .02 for h in guards) > 1
            close = [h for h in guns if -.2 < at - h[0] < .28]
            before = [h for h in guns if .28 <= at - h[0] < 1.0]
            wide = [h for h in guns if -.6 < h[0] - at < .6 and (abs(h[2]) > 1.2 or h[1] == 'm') and not h[3]]
            if close:
                found.append(f'{at:.2f}s: a shot due in the quarter second before a strike')
            if len(before) > 2:
                found.append(f'{at:.2f}s: {len(before)} shooters arrive in the second before a strike')
            if wide and not any(abs(at - allowed) < .005 for allowed in self.allowed_crowding):
                found.append(f'{at:.2f}s: a shooter out wide or a rider while a guard is on you')
            if pair and [h for h in guns if abs(h[0] - at) < .7]:
                found.append(f'{at:.2f}s: a shot within 0.7 s of a guard for each hand')
        return found

    def _crowding_notes(self):
        guns = [h for h in self.hits if h[1] != 's']
        beats = [(at, sum(abs(h[0] - at) < .02 for h in guns)) for at in sorted({h[0] for h in guns})]
        notes = [f'{at:.2f}s: note: {n} shooters on one beat: one shape, one weight?'
                 for at, n in beats if 4 <= n <= 6]
        # R005: the median is 0.98 beats per minute with more than three shooters.
        count = sum(n > 3 for _, n in beats)
        if count > self.duration / 60:
            notes.append(f'note: {count} beats with more than 3 shooters; more than about one beat a minute')
        return notes

    def report(self):
        """Density by section and the checks a playtester would otherwise find by dying."""
        times = sorted(self.rows)
        targets = [t for t in times for _ in self.rows[t]['targets']]
        moves = [t for t in times if self.rows[t]['obstacles'] or self.rows[t].get('dynamic')]
        lines = [f'{len(targets)} enemies ({len(targets) * 60 / self.duration:.0f}/min), '
                 f'{len(moves)} obstacle beats over {self.duration:.0f}s']
        marks = sorted(self.sections, key=lambda item: item[1]) or [('all', 0)]
        bounds = [self.time(b) for _, b in marks] + [self.duration]
        for (name, _), lo, hi in zip(marks, bounds, bounds[1:]):
            n = sum(lo <= t < hi for t in targets)
            m = sum(lo <= t < hi for t in moves)
            if hi > lo:
                lines.append(f'  {name:<22} {lo:6.1f}-{hi:6.1f}s  {n:3d} enemies ({n * 60 / (hi - lo):3.0f}/min)  '
                             f'{m:2d} moves')
        peak = max((sum(1 for u in targets if t <= u < t + 8) for t in targets), default=0)
        lines.append(f'  peak {peak} enemies in 8s')
        problems = []
        for seconds in times:
            row = self.rows[seconds]
            kinds = [o['placement'] for o in row['obstacles'] if o['type'] == 'Sidestep']
            ducks = [o for o in row['obstacles'] if o['type'] != 'Sidestep']
            if 'Left' in kinds and 'Right' in kinds:
                problems.append(f'{seconds:.2f}s: pillars on both halves leave no way through')
            if ducks and any(t['enemyType'] == 'Shield' for t in row['targets']):
                problems.append(f'{seconds:.2f}s: shield guard under a duck bar')
            near = [t for t in times if 0 < abs(t - seconds) < .2]
            if row['obstacles'] and any(self.rows[t]['obstacles'] for t in near):
                problems.append(f'{seconds:.2f}s: two obstacle rows within 0.2s')
        shields = [t for t in times if any(x['enemyType'] == 'Shield' for x in self.rows[t]['targets'])]
        for a, b in zip(shields, shields[1:]):
            if b - a < .28 and not any(abs(a - x) < .005 and abs(b - y) < .005 for x, y in self.allowed_guard_pairs):
                problems.append(f'{a:.2f}s: shield guards {b - a:.2f}s apart')
        problems.extend(self._crowding())
        problems.extend(self._clipping())
        problems.extend(self._bombs())
        lines.extend('  ! ' + p for p in problems)
        lines.extend('  ' + p for p in self._punch_then_dodge_notes() + self._crowding_notes())
        return '\n'.join(lines), problems
