#!/usr/bin/env python3
"""Does every punch target END in front of the player, within reach, without running across his path first?

    python3 tools/check_punch_end.py "local-scenes/Name.zip" [--centre 0.3] [--side 0.6] [--reach 1.5]

Found in a headset (Derezzed take 21, a playtest): a shield guard "starts on the right, goes to the left, and then I
had to punch, like, a foot out to my left to catch him because he was running past me". The desk checks measured reach
at the due time only; a guard whose diagonal crossed the lane centre and ended on the far side passed them.

A punch target is a shield guard, or any enemy whose run ends 2 m ahead or nearer (a close four-hit walking in).
For each one, from the enemy paths the game's own sequences give (gunkata.body.pack.from_zip):
- end: x and distance ahead at the due time;
- lateral speed at due (m/s, from the last leg of his path);
- crossed: whether his path crosses the lane centre (x = 0) before due, coming from one side and ending on the other.

MUST FIX when he crosses the centre before due, ends more than --centre m from the lane centre (unless on the side the
dodge next to him leaves the body, up to --side m: the first lean within 0.6 s after due, else the last within
1.0 s before), or ends more than --reach m ahead.
Exit status 1 while any MUST FIX remains.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gunkata.body import pack  # noqa: E402


def punch_targets(events):
    return [e for e in events if 'path' in e and (e['etype'] == 'Shield' or e['ahead_due'] <= 2.0)]


def dodge_side(events, due):
    """The side a lean next to the punch takes the body: the first lean within 0.6 s after `due` (he stands where that
    lean will take the player), else the last lean within 1.0 s before it; 'left', 'right' or None."""
    pillars = [o for o in events if o.get('kind') == 'obstacle' and o.get('otype') == 'pillar']
    after = [o for o in pillars if due < o['t_contact'] <= due + .6]
    if after:
        return after[0]['body_side']
    before = [o for o in pillars if due - 1.0 <= o['t_contact'] < due]
    return before[-1]['body_side'] if before else None


def judge(e, events, centre=.3, side=.6, reach=1.5):
    path = [p for p in e['path'] if p[0] <= e['t_due'] + 1e-6] or e['path'][:1]
    x_end, ahead = e['x_due'], e['ahead_due']
    a, b = (path[-2], path[-1]) if len(path) > 1 else (path[0], path[0])
    dt = b[0] - a[0]
    lat = (b[1] - a[1]) / dt if dt > 1e-6 else 0.0
    x0 = path[0][1]
    crossed = abs(x0) > .05 and abs(x_end) > .05 and (x0 > 0) != (x_end > 0)
    leaves = dodge_side(events, e['t_due'])
    ok_x = abs(x_end) <= centre + 1e-6 or (leaves == 'right' and 0 < x_end <= side + 1e-6) \
        or (leaves == 'left' and -side - 1e-6 <= x_end < 0)
    faults = []
    if crossed:
        faults.append(f'crosses the lane centre (from x {x0:+.2f} to {x_end:+.2f})')
    if not ok_x:
        faults.append(f'ends at x {x_end:+.2f}' + (f' (the dodge before leaves him {leaves})' if leaves else ''))
    if ahead > reach + 1e-6:
        faults.append(f'ends {ahead:.2f} m ahead')
    return dict(id=e['id'], t=e['t_due'], etype=e['etype'], x_start=x0, x=x_end, ahead=ahead, lateral=lat,
                crossed=crossed, leaves=leaves, faults=faults)


def report(path, centre=.3, side=.6, reach=1.5):
    events = pack.from_zip(path)['events']
    return [judge(e, events, centre, side, reach) for e in punch_targets(events)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('zip')
    ap.add_argument('--centre', type=float, default=.3)
    ap.add_argument('--side', type=float, default=.6)
    ap.add_argument('--reach', type=float, default=1.5)
    a = ap.parse_args(argv)
    rows = report(a.zip, a.centre, a.side, a.reach)
    print(f'{"due":>7} {"type":<11} {"from x":>7} {"end x":>6} {"ahead":>6} {"lat m/s":>8} {"cross":>5}  verdict')
    bad = 0
    for r in rows:
        verdict = 'MUST FIX ' + '; '.join(r['faults']) if r['faults'] else 'ok'
        bad += bool(r['faults'])
        print(f'{r["t"]:7.2f} {r["etype"]:<11} {r["x_start"]:+7.2f} {r["x"]:+6.2f} {r["ahead"]:6.2f} {r["lateral"]:+8.2f} '
              f'{"yes" if r["crossed"] else "no":>5}  {verdict}')
    print(f'{len(rows)} punch targets; {bad} MUST FIX')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
