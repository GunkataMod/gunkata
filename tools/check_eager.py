#!/usr/bin/env python3
"""The eager player: where in the loud music does a player who takes everything at once run out of things to do?

    python3 tools/check_eager.py "local-scenes/Name.zip" --design KEY [--eyes EYES.json] [--gap 1.9] [--all]

Found in a playtest: a row of eight men swept across the top was "great" to shoot, and then there were about three
seconds of nothing until the next barrier: "I shot all those guys and then there was no threat." Every desk check
passed at zero on that level. The checks ask whether a thing is fair; none asked whether the player is left waiting.

The eager player shoots every shot target as soon as it is in clear view (plus a reaction of 0.25 s), one at a time
(0.25 s a one-hit, 0.18 s between pulls on a multi-hit), punches each punch target when it is due (it has to reach
him), and dodges each obstacle at its contact. Every stretch of --gap s or more with nothing to do is listed with the
loudness class of the music under it (the design's loudness.csv, through `--design`). A rest in quiet music is kept;
a gap in mid or loud music is a fault: put a threat there (a runner out of the next cover, a man to punch), do not
just thin what comes before it.

"In clear view" is the eyes' t_clear when an eyes report is given
(`python3 -m gunkata.body.eyes ZIP --json EYES.json`), else the moment the target appears (the most eager reading:
occlusion ignored, so the gaps it finds are the longest). A punch target is a shield guard, or an enemy who ends 1.4 m
ahead or nearer, within 0.6 m of the lane centre, at floor height.

Without --design every gap is listed with the class `?`. Exit status 1 while a mid or loud gap remains.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gunkata.body import pack  # noqa: E402

REACT, ONE, PULL = .25, .25, .18


def is_punch(e):
    if e['kind'] == 'guard':
        return True

    def v(k, default):
        return default if e.get(k) is None else e[k]
    return e['kind'] == 'enemy' and v('ahead_due', 9) <= 1.4 and abs(v('x_due', 9)) <= .6 and v('y_due', 0) < .5


def actions(events, clear=None):
    """(time, kind, what) for every action of the eager player, in time order."""
    clear = clear or {}
    acts, shots = [], []
    for e in events:
        if e['kind'] == 'obstacle':
            acts.append((e['t_contact'], 'dodge', f"{e.get('otype', '')} {e.get('placement', '')}".strip()))
        elif is_punch(e):
            acts.append((e['t_due'], 'punch', f"{e.get('etype', '')} x {e.get('x_due') or 0:+.1f}"))
        else:
            seen = clear.get(e.get('id'))
            if seen is None:
                seen = e.get('t_visible') or e.get('t_appear') or e['t_due']
            shots.append((seen + REACT, e))
    t_free = -9.0
    for ready, e in sorted(shots, key=lambda s: (s[0], s[1]['t_due'])):
        t = max(ready, t_free)
        hits = e.get('hits', 1) or 1
        acts.append((t, 'shot', f"{e.get('etype', '')} {hits}h due {e['t_due']:.2f}"))
        t_free = t + ONE + PULL * (hits - 1)
    return sorted(acts, key=lambda a: a[0])


def gaps(acts, *, gap=1.9, loudness_at=None):
    """Stretches of `gap` s or more between consecutive actions: (t0, t1, class, before, after)."""
    out = []
    for (t0, k0, w0), (t1, k1, w1) in zip(acts, acts[1:]):
        if t1 - t0 < gap:
            continue
        cls = loudness_at(t0, t1) if loudness_at else '?'
        out.append((t0, t1, cls, f'{k0} ({w0})', f'{k1} ({w1})'))
    return out


def design_loudness(key):
    """A function (t0, t1) -> 'quiet' | 'mid' | 'loud' from a design's grid and loudness.csv."""
    from gunkata.design.load import find_design, load_design
    design = load_design(find_design(key))
    song, loud = design.song, design.loudness

    def bar_at(t):
        return song.bar_beat(t)[0]

    def classify(t0, t1):
        classes = [loud.get(b, 'quiet') for b in range(bar_at(t0), bar_at(t1) + 1)]
        if classes.count('quiet') * 2 > len(classes):
            return 'quiet'
        return 'loud' if 'loud' in classes else 'mid'
    return classify


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('zip')
    ap.add_argument('--design', help='the level key or design folder whose loudness.csv classes the music')
    ap.add_argument('--eyes', help='an eyes report (python3 -m gunkata.body.eyes ZIP --json OUT)')
    ap.add_argument('--gap', type=float, default=1.9)
    ap.add_argument('--all', action='store_true', help='list quiet gaps too')
    a = ap.parse_args(argv)
    events = pack.from_zip(a.zip)['events']
    clear = {}
    if a.eyes:
        for r in json.loads(Path(a.eyes).read_text())['targets']:
            if r.get('t_clear') is not None:
                clear[r['id']] = r['t_clear']
    acts = actions(events, clear)
    if not acts:
        print('eager player: nothing to do in this level')
        return 0
    found = gaps(acts, gap=a.gap, loudness_at=design_loudness(a.design) if a.design else None)
    bad = [g for g in found if g[2] != 'quiet']
    quiet = [g for g in found if g[2] == 'quiet']
    print(f'eager player: {len(acts)} actions to {acts[-1][0]:.1f} s; view from '
          f'{"eyes t_clear" if clear else "appearance"}')
    label = 'MID/LOUD' if a.design else 'ALL (no --design: loudness unknown)'
    print(f'{label} gaps >= {a.gap} s: {len(bad)}')
    for t0, t1, cls, before, after in bad:
        print(f'  GAP {t0:7.2f} -> {t1:7.2f}  {t1 - t0:4.2f} s  [{cls:5}] after {before}, before {after}')
    print(f'quiet gaps (rests kept): {len(quiet)}')
    if a.all:
        for t0, t1, cls, before, after in quiet:
            print(f'  rest {t0:7.2f} -> {t1:7.2f}  {t1 - t0:4.2f} s  after {before}, before {after}')
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
