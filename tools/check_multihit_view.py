#!/usr/bin/env python3
"""Seconds in clear view of every two-hit and four-hit enemy that is shot, and whether a shot four-hit stands alone.

The rule, from headset verdicts: a multi-hit enemy to be shot has to be in view 0.9 s (two-hit) or 1.3 s (four-hit)
before his due beat; otherwise he is a close punch target. A four-hit that is shot must also stand alone: nobody else
due within 0.6 s of him (the R3 window of docs/gates.md; --alone to change it). Shield guards are not read. A
multi-hit enemy that never fires is a close punch target: he is listed, never failed.

In --zip mode, in-view time is t_due - t_visible of the body model's event (gunkata.body.pack.from_zip: spawn and the
17 m fog; the sight and eyes gates say whether he is visible from the lane at that time).

Usage:
  python3 tools/check_multihit_view.py --zip "local-scenes/Name.zip" [--alone 0.6]     # any built level
The exit status is 1 when any multi-hit enemy breaks the rule.
"""
import argparse
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

NEED = {'t': .9, 'c': 1.3}
ISOLATION = 1.4
NEED_HITS = {2: .9, 4: 1.3}
ALONE = .6


def multihit_rows(events, alone=ALONE):
    """One dict for each two-hit and four-hit enemy (not a guard) of a pack event list.

    Keys: id, t (due), hits, view (t_due - t_visible), need, silent (never fires), alone (four-hit: nobody else due
    within `alone` s), crowd (the other due times within the window), short, bad."""
    foes = [e for e in events if e.get('kind') != 'obstacle' and e.get('t_due') is not None]
    out = []
    for e in foes:
        if e.get('kind') == 'guard' or e.get('etype') == 'Shield' or e.get('hits') not in NEED_HITS:
            continue
        need = NEED_HITS[e['hits']]
        view = e['t_due'] - e['t_visible']
        silent = e.get('t_first_fire') is None
        crowd = [o['t_due'] for o in foes if o is not e and abs(o['t_due'] - e['t_due']) <= alone + 1e-6]
        is_alone = not crowd
        short = view + 1e-6 < need
        bad = not silent and (short or (e['hits'] == 4 and not is_alone))
        out.append(dict(id=e.get('id'), t=e['t_due'], hits=e['hits'], view=round(view, 3), need=need, silent=silent,
                        alone=is_alone, crowd=crowd, short=short, bad=bad,
                        who=f"{e.get('etype', '?')} {e.get('seq', '?')}"))
    return out


def report_zip(path, alone=ALONE):
    from gunkata.body import pack
    rows = multihit_rows(pack.from_zip(path)['events'], alone)
    for hits, label in ((2, 'two-hit'), (4, 'four-hit')):
        sel = [r for r in rows if r['hits'] == hits]
        if not sel:
            print(f'{label}: none')
            continue
        views = [r['view'] for r in sel]
        shot = [r for r in sel if not r['silent']]
        short = [r for r in shot if r['short']]
        print(f'{label}: {len(sel)} enemies ({len(sel) - len(shot)} never fire); in view min {min(views):.2f} s, '
              f'median {statistics.median(views):.2f} s (needs {NEED_HITS[hits]} s); {len(short)} shot and short')
    for r in rows:
        if r['silent']:
            if r['short'] or not r['alone']:
                print(f"  {r['t']:7.2f}  {r['hits']}-hit {r['id']} ({r['who']}): in view {r['view']:.2f} s, "
                      'never fires (a close punch target, not failed)')
            continue
        why = []
        if r['short']:
            why.append(f"in view {r['view']:.2f} s, needs {r['need']} s")
        if r['hits'] == 4 and not r['alone']:
            why.append('not alone: others due at ' + ', '.join(f'{t:.2f}' for t in r['crowd']))
        if why:
            print(f"  {r['t']:7.2f}  {r['hits']}-hit {r['id']} ({r['who']}): " + '; '.join(why))
    bad = [r for r in rows if r['bad']]
    print(f'{len(bad)} multi-hit enemies break the rule (four-hit alone within {alone} s)')
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--zip', required=True, help='a built level ZIP')
    ap.add_argument('--alone', type=float, default=ALONE,
                    help='a shot four-hit needs nobody else due within this many seconds (default %(default)s)')
    a = ap.parse_args(argv)
    return report_zip(a.zip, a.alone)


if __name__ == '__main__':
    sys.exit(main())
