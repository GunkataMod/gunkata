"""Colour cues that follow the music.

`accent_cues(accents, family, duration)` turns the accent map that tools/listen.py saves
(one record per bar: loudness, kick and snare counts, notes such as "kick out" and "HIT")
and a level's palette family into the cue list the exporter writes into the art file:

* while the kick is out the scene dims and its glow is pulled down;
* the last bars of a long drop-out ramp back up (a build), one cue with a long fade;
* the return of the kick and every HIT snap to the brightest look with no fade, hold a
  bar and relax;
* the biggest hit gets one bar of the family's contrasting accent;
* the loudest bars pulse on their downbeats, as often as the cue budget allows.

A family is a handful of base looks by act (where the player is), so a level keeps its
identity: every other look is derived from the act the cue falls in.

Cues are (start, end, main, fog, glow, fade, enemy) in seconds and RRGGBB. Budget and
sizes stay inside what a published community level is known to play (53 cues, cues a
third of a second long, fades of 0 and 0.1 s): at most 44 cues, none under half a second.

`python3 -m gunkata.lighting derezzed=map.json ...` bakes the cues for the stock levels
into gunkata/data/lighting.json, because the accent maps derive from the recordings and
are not in the repository.
"""
from bisect import bisect_right
import colorsys
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

MAX_CUES = 44
MIN_CUE = .5              # seconds: nothing shorter is written
READABLE = .13            # least distance (0..1.73, RGB) between the enemy colour and main or fog
BAKED = Path(__file__).with_name('data') / 'lighting.json'
PRIORITY = {'accent': 5, 'bright': 4, 'dim': 3, 'build': 3, 'base': 2, 'pulse': 1}


@dataclass(frozen=True)
class Look:
    main: str
    fog: str
    glow: str


@dataclass(frozen=True)
class Family:
    """A level's palette. `acts` are (start seconds, Look) in order; the first starts at 0."""
    acts: tuple
    accent: Look                  # one bar on the biggest hit: a colour the level uses nowhere else
    enemy: str = '000000'         # enemy colour for ordinary cues
    hot_enemy: str = None         # enemy colour while the scene is bright or on the accent (not on a pulse)
    hot: Look = None              # what the bright look leans toward (None: the act's own colours, lifted)
    hot_mix: float = .5
    peak: float = None            # seconds of the biggest hit, when the level knows better than the map
    hits: tuple = ()              # extra moments (seconds) that snap bright: a set piece's last blow
    pulses: bool = True


def _rgb(text):
    return tuple(int(text[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _hex(rgb):
    return ''.join(f'{round(max(0, min(1, v)) * 255):02X}' for v in rgb)


def _shade(colour, value=1.0, saturation=1.0, floor=0.0):
    h, s, v = colorsys.rgb_to_hsv(*_rgb(colour))
    return _hex(colorsys.hsv_to_rgb(h, min(1, s * saturation), max(floor, min(1, v * value))))


def _mix(a, b, amount):
    return _hex(tuple(x + (y - x) * amount for x, y in zip(_rgb(a), _rgb(b))))


def distance(a, b):
    return sum((x - y) ** 2 for x, y in zip(_rgb(a), _rgb(b))) ** .5


def readable(enemy, look):
    """Whether an enemy colour stands off both the main and the fog colour."""
    return min(distance(enemy, look.main), distance(enemy, look.fog)) >= READABLE


def variant(family, base, mode):
    """The look for a mode, derived from the base look of the act it falls in."""
    if mode == 'accent':
        return family.accent
    if mode == 'dim':
        return Look(_shade(base.main, .68, .9), _shade(base.fog, .62, .9), _shade(base.glow, .5, .8))
    if mode in ('bright', 'pulse'):
        lifted = Look(_shade(base.main, 1.25, 1.2), _shade(base.fog, 1.2, 1.15), _shade(base.glow, 1.1, 1.1, floor=1.0))
        if family.hot and mode == 'bright':
            lifted = Look(*(_mix(a, b, family.hot_mix) for a, b in
                            zip((lifted.main, lifted.fog, lifted.glow),
                                (family.hot.main, family.hot.fog, family.hot.glow))))
        if mode == 'bright':
            return lifted
        # A pulse is the act's own colours lifted halfway: it never leans toward the hot look,
        # so the enemy colour that reads against the base reads against the pulse too.
        lifted = Look(_shade(base.main, 1.25, 1.2), _shade(base.fog, 1.2, 1.15), _shade(base.glow, 1.1, 1.1, floor=1.0))
        return Look(_mix(base.main, lifted.main, .5), _mix(base.fog, lifted.fog, .5), _mix(base.glow, lifted.glow, .5))
    return base


def family_phases(family, duration):
    """Phases `[(name, start, end), ...]` that follow the family's acts: one colour section per act."""
    starts = [start for start, _ in family.acts if start < duration]
    return [(f'Act {index + 1}', start, end)
            for index, (start, end) in enumerate(zip(starts, [*starts[1:], duration]))]


def stage_colours(family, phases):
    """`(colors, lighting)` for a `Stage`, read from the family: each phase takes the look of the act
    in force when it starts. Use it so the stage's base colours and the family cannot drift apart."""
    starts = [start for start, _ in family.acts]
    colors, lighting = {}, {}
    for name, start, _ in phases:
        look = family.acts[max(0, bisect_right(starts, start + 1e-6) - 1)][1]
        colors[name], lighting[name] = look.main, (look.fog, look.glow)
    return colors, lighting


def _enemy(family, look, mode):
    wanted = family.hot_enemy if mode in ('bright', 'accent') and family.hot_enemy else family.enemy
    for colour in (wanted, family.enemy, '000000', 'FFFFFF'):
        if readable(colour, look):
            return colour
    return max(('000000', 'FFFFFF'), key=lambda c: min(distance(c, look.main), distance(c, look.fog)))


def _bars(accents, duration):
    """Per bar: start, length, level, whether the kick is in, notes, and when its first kick lands."""
    bars = [dict(b) for b in accents['bars'] if b['time'] < duration - MIN_CUE]
    grid = accents.get('grid', ())
    times = [cell['time'] for cell in grid]
    for index, bar in enumerate(bars):
        end = bars[index + 1]['time'] if index + 1 < len(bars) else min(duration, bar['time'] + (
            bar['time'] - bars[index - 1]['time'] if index else 2.0))
        bar['length'] = end - bar['time']
        bar['notes'] = [note.split(' (')[0] for note in bar.get('notes', ())]
        first = bar['time']
        for cell in grid[bisect_right(times, bar['time'] - .01):]:
            if cell['time'] >= end - .01:
                break
            if cell['kick'] >= .3:
                first = cell['time']
                break
        bar['kick_at'] = max(0.0, first)
        bar['in'] = bar.get('kicks', 0) > 1
    # One bar of kick inside a drop-out is a single hit, not a return, unless the map says so.
    for index, bar in enumerate(bars):
        alone = (index == 0 or not bars[index - 1]['in']) and (index + 1 == len(bars) or not bars[index + 1]['in'])
        bar['lone'] = bar['in'] and alone
    for bar in bars:
        if bar['lone'] and not {'KICK BACK', 'HIT'} & set(bar['notes']):
            bar['in'] = False
    return bars


def accent_cues(accents, family, duration, *, max_cues=MAX_CUES):
    """Colour cues for a level from its accent map. See the module text for the rules."""
    if not isinstance(accents, dict):
        accents = json.loads(Path(accents).read_text())
    bars = _bars(accents, duration)
    if not bars:
        return ()
    starts = [bar['time'] for bar in bars]

    def bar_at(seconds):
        return bars[max(0, bisect_right(starts, seconds + 1e-6) - 1)]

    # -- the background: base while the kick is in, dim while it is out --------------------
    background = []       # (time, mode, fade)
    opened = False        # the kick has been in at least once
    returns = []          # (time, bar) where the kick comes back or the map hears a HIT
    index = 0
    while index < len(bars):
        bar = bars[index]
        beat = bar['length'] / 4
        if bar['in']:
            noted = {'KICK BACK', 'HIT'} & set(bar['notes'])
            if noted and (not background or background[-1][1] != 'dim'):
                returns.append((bar['kick_at'], bar))
            if background and background[-1][1] != 'base' or not background:
                background.append((bar['time'], 'base', 2 * beat if background else 0.0))
            opened = True
            index += 1
            continue
        run = index
        while run < len(bars) and not bars[run]['in']:
            run += 1
        out = bars[index:run]
        last = run == len(bars)
        if not opened:
            # A drumless introduction keeps the act's own look; only a hush before the drop dims.
            if not background:
                background.append((0.0, 'base', 0.0))
            for position, quiet in enumerate(out):
                previous = out[position - 1]['level'] if position else quiet['level']
                if quiet['level'] <= previous - 4.5:
                    background.append((quiet['time'], 'dim', quiet['length'] / 4))
                    break
        else:
            background.append((bar['time'], 'dim', (2 if last else 1) * bar['length'] / (1 if last else 4)))
            ramp = min(4, len(out) // 2)
            if ramp and not last:
                start = out[-ramp]['time']
                background.append((start, 'build', bars[run]['time'] - start))
        if not last:
            back = bars[run]
            if len(out) > 1 or not opened or {'KICK BACK', 'HIT'} & set(back['notes']):
                returns.append((back['kick_at'], back))
        index = run
    if background[0][0] > 0:
        background.insert(0, (0.0, 'base', 0.0))

    def backdrop(seconds):
        mode = 'base'
        for time, name, _ in background:
            if time <= seconds + 1e-6:
                mode = 'base' if name == 'build' else name
        return mode

    # -- the shots: accent on the biggest hit, bright on each return and HIT, pulses -------
    peak = family.peak
    if peak is None:
        jumps = [(b['level'] - a['level'], b['kick_at']) for a, b in zip(bars, bars[1:])]
        heard = [(jump, at) for jump, at in jumps if any(abs(at - r) < .01 for r, _ in returns)]
        peak = max(heard or jumps or [(0, bars[0]['time'])])[1]
    shots = [(peak, 'accent')]
    for seconds in sorted({round(t, 3) for t, _ in returns} | {round(t, 3) for t in family.hits}):
        if abs(seconds - peak) > bar_at(seconds)['length'] * 1.25 and 0 <= seconds < duration - MIN_CUE:
            shots.append((seconds, 'bright'))
    shots.sort()
    kept = []
    for seconds, mode in shots:       # two shots inside a bar: the stronger stays
        if kept and seconds - kept[-1][0] < bar_at(seconds)['length']:
            if PRIORITY[mode] > PRIORITY[kept[-1][1]]:
                kept[-1] = (seconds, mode)
            continue
        kept.append((seconds, mode))
    shots = kept

    def points_for(pulses):
        points = {}

        def put(seconds, mode, fade):
            seconds = round(seconds, 3)
            if seconds >= duration - MIN_CUE:
                return
            if seconds not in points or PRIORITY[mode] >= PRIORITY[points[seconds][0]]:
                points[seconds] = (mode, fade)

        holds = []
        for seconds, mode in (*shots, *pulses):
            bar = bar_at(seconds)
            hold = max(MIN_CUE, bar['length'] / 4) if mode == 'pulse' else bar['length']
            holds.append((seconds, seconds + hold, mode, bar['length']))
        holds.sort()
        for time, mode, fade in background:
            if not any(lo - 1e-6 <= time < hi for lo, hi, *_ in holds):
                put(time, mode, fade)
        for position, (lo, hi, mode, length) in enumerate(holds):
            put(lo, mode, 0.0)
            following = holds[position + 1][0] if position + 1 < len(holds) else duration
            if hi < following - MIN_CUE:
                put(hi, backdrop(hi), max(MIN_CUE, length / 4) if mode == 'pulse' else length / 2)
        for start, _ in family.acts[1:]:
            if not any(abs(start - seconds) < 1.0 for seconds in points) and \
                    not any(lo <= start < hi for lo, hi, *_ in holds):
                put(start, backdrop(start), 1.0)
        return sorted((seconds, mode, fade) for seconds, (mode, fade) in points.items())

    def cues_for(points):
        cues = []
        mode_now = 'base'
        for position, (seconds, mode, fade) in enumerate(points):
            end = points[position + 1][0] if position + 1 < len(points) else duration
            if end - seconds < MIN_CUE and cues:
                continue
            base = [look for start, look in family.acts if start <= seconds + 1e-6][-1]
            mode_now = 'base' if mode == 'build' else mode
            look = variant(family, base, mode_now)
            cue = (seconds, end, look.main, look.fog, look.glow, int(min(fade, end - seconds) * 1000) / 1000,
                   _enemy(family, look, mode_now))
            if cues and cues[-1][2:5] == cue[2:5] and cues[-1][6] == cue[6]:
                cues[-1] = (*cues[-1][:1], end, *cues[-1][2:])
                continue
            if cues:
                cues[-1] = (cues[-1][0], seconds, *cues[-1][2:5], min(cues[-1][5], int((seconds - cues[-1][0]) * 1000) / 1000),
                            cues[-1][6])
            cues.append(cue)
        return tuple(cues)

    # Pulses on the downbeats of the loudest bars, at the closest spacing the budget allows.
    loudest = max(bar['level'] for bar in bars)
    busy = [(lo - bar_at(lo)['length'], hi + bar_at(lo)['length']) for lo, _ in shots
            for hi in (lo + bar_at(lo)['length'],)]
    best = cues_for(points_for(()))
    if family.pulses:
        for spacing in (2, 4, 8, 16):
            pulses, run = [], 0
            for bar in bars:
                loud = bar['in'] and bar['level'] >= loudest - 2.5
                if loud and run % spacing == 0 and not any(lo <= bar['time'] < hi for lo, hi in busy) \
                        and backdrop(bar['time']) == 'base':
                    pulses.append((bar['kick_at'] if bar['kick_at'] - bar['time'] < bar['length'] / 8 else bar['time'],
                                   'pulse'))
                run = run + 1 if loud else 0
            trial = cues_for(points_for(pulses))
            if len(trial) <= max_cues:
                best = trial
                break
    return best[:max_cues] if len(best) > max_cues else best


def check(cues, duration):
    """Problems with a cue list, as lines. Empty when it is fit to export."""
    found = []
    if len(cues) > MAX_CUES:
        found.append(f'{len(cues)} cues: more than {MAX_CUES}')
    last = 0.0
    for start, end, main, fog, _, fade, enemy in cues:
        if not (last - 1e-6 <= start < end <= duration + 1e-6):
            found.append(f'{start:.2f}s: cues out of order or outside the music')
        if end - start < MIN_CUE - 1e-6:
            found.append(f'{start:.2f}s: a cue of {end - start:.2f}s')
        if not 0 <= fade <= end - start:
            found.append(f'{start:.2f}s: fade longer than the cue')
        if not readable(enemy, Look(main, fog, '')):
            found.append(f'{start:.2f}s: enemy colour {enemy} too close to {main} or {fog}')
        last = end
    return found


def fingerprint(family):
    return hashlib.sha256(repr(family).encode()).hexdigest()[:12]


def baked(track, family, duration=None):
    """Cues baked for a stock level, or None if there are none, the family has changed since
    or they were baked for a recording of another length."""
    if not BAKED.exists():
        return None
    entry = json.loads(BAKED.read_text()).get(track)
    if not entry or entry['family'] != fingerprint(family):
        return None
    if duration is not None and abs(entry['duration'] - duration) > .25:
        return None
    return tuple(tuple(cue) for cue in entry['cues'])


def bake(maps):
    """Write cues for {track: accent map path} into the data file. Returns {track: cues}."""
    from .productions import FAMILIES

    data = json.loads(BAKED.read_text()) if BAKED.exists() else {}
    result = {}
    for track, path in maps.items():
        accents = json.loads(Path(path).read_text())
        cues = accent_cues(accents, FAMILIES[track], accents['duration'])
        problems = check(cues, accents['duration'])
        if problems:
            raise ValueError(f'{track}: ' + '; '.join(problems))
        data[track] = {'family': fingerprint(FAMILIES[track]), 'duration': accents['duration'],
                       'cues': [list(cue) for cue in cues]}
        result[track] = cues
    BAKED.write_text(json.dumps(data, indent=1) + '\n')
    return result


if __name__ == '__main__':
    import sys

    for name, cues in bake(dict(arg.split('=', 1) for arg in sys.argv[1:])).items():
        print(f'{name}: {len(cues)} cues')
        for cue in cues:
            print('  {:7.2f}-{:7.2f}  main {} fog {} glow {} fade {:<5} enemy {}'.format(*cue))
