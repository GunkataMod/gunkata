"""Aggregate the per-scene outputs into a spread table (10th, median, 90th percentile) and print it."""
import glob, json, os, sys
from collections import Counter
import numpy as np
from . import layout_lib as L

OUT = os.path.join(L.STUDY, 'layout', 'out')
FLY = {'FlyingBomb'}


def metrics(d):
    en = d['enemies']
    nf = [e for e in en if e['type'] not in FLY]
    el = [e for e in nf if e['elevated']]
    st = Counter(e.get('stand') for e in el)
    m = {}
    m['raised share'] = len(el) / max(1, len(nf))
    sup = [e for e in el if e.get('stand') not in ('none',)]
    m['raised unsupported share'] = st.get('none', 0) / max(1, len(el))
    small = st.get('pole-pad', 0) + st.get('floating-pad', 0)
    m['raised on isolated pad share'] = small / max(1, len(el))
    m['raised on pole-pad share'] = st.get('pole-pad', 0) / max(1, len(el))
    m['raised on structure share'] = (st.get('facade', 0) + st.get('top', 0) + st.get('bridge', 0) + st.get('ledge-slab', 0)) / max(1, len(el))
    m['raised facade share'] = st.get('facade', 0) / max(1, len(el))
    m['raised top share'] = st.get('top', 0) / max(1, len(el))
    m['raised bridge share'] = st.get('bridge', 0) / max(1, len(el))
    lab = Counter(e['staging'] for e in nf)
    n = max(1, len(nf))
    m['open spawn share'] = sum(v for k, v in lab.items() if k.startswith('open')) / n
    m['hidden spawn share'] = sum(v for k, v in lab.items() if k.startswith('hidden')) / n
    m['doorway share'] = lab.get('doorway', 0) / n
    m['drop share'] = (lab.get('drop', 0) + lab.get('hidden-drop', 0)) / n
    m['rise share'] = (lab.get('rise', 0) + lab.get('hidden-rise', 0)) / n
    m['structure within 2 m of spawn share'] = sum(1 for e in nf if e['near_spawn'] is not None and e['near_spawn'] <= 2) / n
    m['structure within 4 m of spawn share'] = sum(1 for e in nf if e['near_spawn'] is not None) / n
    m['nothing within 4 m at action point share'] = sum(1 for e in nf if e['near_action'] is None) / n
    def nothing(e):
        near = e['S'][2] - 3.0 * (e['t'] - e['lead'])
        return (e['hidden_at_spawn'] < .67 and (e['near_spawn'] is None or e['near_spawn'] > 2.0)
                and near < 18.0 and e['dy'] > -1.5)
    m['out of nothing share'] = sum(nothing(e) for e in nf) / n
    m['spawn distance median m'] = float(np.median([e['S'][2] - 3.0 * (e['t'] - e['lead']) for e in nf]))
    em = [e['emerge'] for e in nf if e['emerge']]
    m['emerge distance median m'] = float(np.median(em)) if em else 0.0
    runs = [e for e in nf if e['run'] > .75]
    m['runner share'] = len(runs) / n
    m['runner path inside share'] = sum(e['path_inside'] > 0 for e in runs) / max(1, len(runs))
    m['runner clearance median m'] = float(np.median([e['path_clear'] for e in runs])) if runs else 0.0
    ws = d['windows']
    for k in ('fill6', 'fill9', 'fill12'):
        m[f'{k} median'] = float(np.median([w[k] for w in ws]))
    m['fill9 p10'] = float(np.percentile([w['fill9'] for w in ws], 10))
    m['barren share (fill9<0.05)'] = float(np.mean([w['fill9'] < .05 for w in ws]))
    empty = [w['fill12'] < .05 and w['roof'] < .5 and (w.get('horizon') is None or w['horizon'] < 8) for w in ws]
    m['empty share (nothing within 12 m, no roof, no skyline)'] = float(np.mean(empty))
    run = best = 0
    for flag in empty:
        run = run + 1 if flag else 0
        best = max(best, run)
    m['longest empty stretch s'] = best * 10 / 3
    m['lane clearance median m'] = float(np.median([min(w['clearL'], w['clearR']) for w in ws]))
    m['roofed share'] = float(np.mean([w['roof'] >= .5 for w in ws]))
    m['height levels median'] = float(np.median([w['levels'] for w in ws]))
    tops = [max([v for v in (w['topL'], w['topR']) if v is not None], default=0) for w in ws]
    m['side top median m'] = float(np.median(tops))
    m['side top max m'] = float(max(tops))
    m['places'] = len(d['places'])
    m['place length median s'] = float(np.median([p['end'] - p['start'] for p in d['places']]))
    m['places per minute'] = len(d['places']) / (d['duration'] / 60)
    s = d['summary']
    if s.get('sections'):
        m['sections with place change share'] = s['section_with_place_change']
        m['chance of that'] = s['section_change_chance']
    ob = d['obstacles']
    if ob:
        m['obstacle gate share'] = sum(o['gate'] for o in ob) / len(ob)
        m['obstacle arch share'] = sum(o['arch'] for o in ob) / len(ob)
        m['obstacle side clear median m'] = float(np.median([min(o['clearL'], o['clearR']) for o in ob]))
    hz = [w.get('horizon') for w in ws if w.get('horizon') is not None]
    if hz:
        m['skyline beyond 16 m >= 8 m share'] = sum(h >= 8 for h in hz) / len(ws)
    m['label mix'] = dict(Counter(w['label'] for w in ws))
    return m


def spread(rows):
    keys = [k for k in rows[0] if k != 'label mix']
    out = {}
    for k in keys:
        v = [r[k] for r in rows if k in r]
        out[k] = [round(float(np.percentile(v, 10)), 3), round(float(np.median(v)), 3), round(float(np.percentile(v, 90)), 3)]
    return out


if __name__ == '__main__':
    fp = {}
    for p in sorted(glob.glob(os.path.join(OUT, '*_Hard.json'))):
        d = json.load(open(p))
        fp[d['name'][:-5]] = metrics(d)
    ours = {}
    for p in sorted(glob.glob(os.path.join(OUT, 'ours_*.json'))):
        d = json.load(open(p))
        ours[d['name'][5:]] = metrics(d)
    sp = spread(list(fp.values()))
    json.dump({'first_party': fp, 'spread': sp, 'ours': ours}, open(os.path.join(OUT, 'AGGREGATE.json'), 'w'), indent=1)
    for k, v in sp.items():
        row = '  '.join(f'{n}={ours[n][k]:.2f}' for n in ours if k in ours[n])
        print(f'{k:42s} {v}  {row}')
