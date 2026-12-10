"""Narrate movement phrases from a body analysis and its phrase summary."""
import collections
import contextlib
import io
import json
import sys

from gunkata import reference


def narrate(v, cal=None):
    """Return the original per-phrase body summary as text."""
    if cal is None:
        cal = reference.load('body')
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        def mm(t):
            return '%d:%02d' % (int(t // 60), int(t % 60))
        sc = v['score']
        ph = v['phrases']['phrases']
        prev_end = 0
        for p in ph:
            es = [e for e in sc if p['t0'] - 0.01 <= e['t'] <= p['t1'] + 0.01]
            gap = p['t0'] - prev_end
            if gap >= 4:
                print('   ---- rest %s-%s (%.0f s)' % (mm(prev_end), mm(p['t0']), gap))
            prev_end = p['t1']
            leans = [e for e in es if e['type'] == 'lean']
            lean_s = ''.join(e['side'] for e in leans)
            sq = sum(e['type'] in ('squat', 'bow') for e in es)
            gates = sum(e['type'] == 'gate' for e in es)
            pun = [e for e in es if e['type'] in ('punch', 'strike')]
            pside = ''.join('L' if e['yaw'] < -4 else ('R' if e['yaw'] > 4 else 'C') for e in pun)
            pcross = sum(bool(e['cross']) for e in pun)
            sh = [e for e in es if e['type'] == 'shot']
            tiers = collections.Counter(e['hits'] for e in sh)
            sside = ''.join('L' if e['yaw'] < -4 else ('R' if e['yaw'] > 4 else 'C') for e in sh)
            rush = sum(1 for e in es if (e['type'] in ('lean', 'gate') and e.get('slack') is not None and \
                e['slack'] < cal['lean_tight'])
                       or (e['type'] == 'shot' and e['aim_slack'] < cal['aim_tight']))
            stacked = sum(1 for e in sh if e['hits'] > 1 and e.get('given') == 'stacked')
            slips = sum(e['type'] == 'slip' for e in es)
            hold = max([e['hold'] for e in leans] + [0])
            bars = [b for b in v['bars'] if p['t0'] - 0.01 <= b['t'] <= p['t1']]
            print('%s-%s bars %d-%d %s idea%-3d %-18s | lean %-14s sq %d gate %d | punch %-10s (x%d) | '
                  'shot %2d %s tiers %s | tight %d stacked %d slips %d hold %.1f atonce %d'
                  % (mm(p['t0']), mm(p['t1']), p['bar0'], p['bar1'], p['section'], p['idea'], p['verbs'], \
                      lean_s[:14], sq, gates, pside[:10],
                     pcross, len(sh), sside[:12], dict(tiers), rush, stacked, slips, hold, \
                         max([b['simul_max'] for b in bars] + [0])))
    return output.getvalue()


def main():
    """Read a JSON analysis containing phrases and print its narrative."""
    with open(sys.argv[1], encoding='utf-8') as stream:
        print(narrate(json.load(stream)), end='')


if __name__ == '__main__':
    main()
