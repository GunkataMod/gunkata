"""Every enemy due while the player is under a duck bar or leaning round a pillar (a desk check from headset verdicts).

In the headset the player was shot and surprised by men who appeared above or beyond a duck bar while he was ducking,
and on another level said "some of the dodging makes it hard to see enemies" (docs/lessons/mistakes.md, 21). A man is listed when his due time falls
from 0.7 s before an obstacle's contact to 1.0 s after it (the player is low or leaning and the obstacle's shell is in
his view). A shield guard (or anything in arm's reach) punched right after the dodge is the allowed exception and is
marked. A gate (a pair of pillars either side, walked through upright) asks for no lean and is not read.

Usage:
  python3 tools/check_duck_window.py --zip "local-scenes/Name.zip"             # any built level, ducks and lean pillars
The exit status is 1 when any man who is not the punch after the dodge is listed.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BEFORE, AFTER = .7, 1.0
REACH_X, REACH_LO, REACH_HI = .6, .6, 1.4


def dodge_window_men(events):
    """(contact, what, due, who, x, y, ahead, allowed) for every enemy due in a dodge window of a pack event list."""
    obstacles = [e for e in events if e['kind'] == 'obstacle']
    dodges = {}
    for o in obstacles:
        if o['otype'].startswith('duck') or (o['otype'] == 'pillar' and not o.get('gate')):
            what = o['otype'] if o['otype'] != 'pillar' else f'pillar {o["placement"]}'
            dodges.setdefault(o['t_contact'], what)
    found = []
    for tc, what in sorted(dodges.items()):
        for e in events:
            if e['kind'] == 'obstacle':
                continue
            d = e['t_due'] - tc
            if not -BEFORE <= d < AFTER - 1e-6:
                continue
            reach = abs(e['x_due'] or 0) <= REACH_X and REACH_LO <= (e['ahead_due'] or 0) <= REACH_HI
            punch = e['kind'] == 'guard' or e.get('etype') == 'Shield' or reach
            allowed = punch and .3 <= d <= AFTER
            found.append((tc, what, e['t_due'], f'{e["etype"]} {e["seq"]}', e['x_due'], e['y_due'], e['ahead_due'], allowed))
    return found


def zip_window_men(path):
    """(contact, what, due, who, x, y, ahead, allowed) for every man in a dodge window of a built ZIP."""
    from gunkata.body import pack
    return dodge_window_men(pack.from_zip(path)['events'])


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--zip', required=True, help='a built level ZIP: ducks and lean pillars')
    a = ap.parse_args(argv)
    rows = zip_window_men(a.zip)
    bad = [r for r in rows if not r[7]]
    for tc, what, t, who, x, y, ahead, allowed in rows:
        print(f'{what:13s} {tc:7.2f}  due {t:7.2f} ({t - tc:+.2f} s)  {who}  x {x:+.1f}  y {y:g}  ahead {ahead:g}'
              f'{"  (the punch after the dodge)" if allowed else ""}')
    print(f'{len(rows)} enemies due in a dodge window, {len(bad)} not the punch after it')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
