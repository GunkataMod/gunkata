"""Vocabulary of places (per 10 m window) and of enemy staging (per enemy), counted first-party and ours."""
import glob, json, os
from collections import Counter
import numpy as np
from . import layout_lib as L

OUT = os.path.join(L.STUDY, 'layout', 'out')
FLY = {'FlyingBomb'}


def staging_kind(e):
    if e['type'] in FLY:
        return 'flyer'
    near = e['S'][2] - 3.0 * (e['t'] - e['lead'])
    mv = np.array(e['A']) - np.array(e['S'])
    lateral, along = abs(mv[0]), mv[2]
    if e['elevated']:
        st = e.get('stand')
        base = {'facade': 'raised: ledge/balcony/window on a wall', 'top': 'raised: on top of a roof/wall/tower',
                'bridge': 'raised: on a bridge or beam over the lane', 'ledge-slab': 'raised: slab against a structure',
                'floating-pad': 'raised: isolated floating slab', 'pole-pad': 'raised: isolated pad on a pole',
                'none': 'raised: nothing decoded under it', 'low': 'raised: low'}.get(st, 'raised: other')
        if e['dy'] < -1.5:
            return 'drop from above'
        return base
    if e['dy'] < -1.5:
        return 'drop from above'
    hidden = e['hidden_at_spawn'] >= .67
    if hidden and e['run'] > .75:
        return 'run out from behind cover (door, alley, corner)'
    if hidden:
        return 'pop up from behind cover'
    if e['framed'] >= 2 and e['lintel']:
        return 'appear in a doorway/opening'
    if e['run'] > 2.5 and along < -2.0 and lateral < along * -.7:
        if e['near_spawn'] is not None and e['near_spawn'] <= 2.0:
            return 'charge out of a structure (gate, tunnel mouth, doorway)'
        return 'charge down the lane in the open'
    if e['run'] > .75 and lateral > 1.5:
        return 'cross/flank run in view'
    if e['near_spawn'] is not None and e['near_spawn'] <= 2.0:
        return 'appear beside cover (in view)'
    if near >= 18:
        return 'appear in the distance (fog)'
    return 'appear in the open (out of nothing)'


def place_kind(w):
    l, r = w['clearL'], w['clearR']
    narrow = l <= 3.5 and r <= 3.5
    wl, wr = l <= 7 or w['fill9L'] > .25, r <= 7 or w['fill9R'] > .25
    void = w['floorL'] < .3 and w['floorR'] < .3
    roof = w['roof'] >= .5
    if roof and narrow:
        return 'tunnel/corridor'
    if roof and wl and wr:
        return 'hall/interior'
    if roof:
        return 'covered/under a structure'
    if narrow:
        return 'alley/slot/trench'
    if wl and wr:
        return 'street/canyon'
    if void and not (wl or wr):
        return 'bridge/causeway over a void'
    if wl or wr:
        return 'edge: wall one side, open other'
    return 'open ground/plaza'


def count(paths):
    st, pl = Counter(), Counter()
    per = {}
    for p in paths:
        d = json.load(open(p))
        s = Counter(staging_kind(e) for e in d['enemies'])
        q = Counter(place_kind(w) for w in d['windows'])
        st.update(s)
        pl.update(q)
        per[d['name']] = {'staging': s, 'places': q, 'n': len(d['enemies']), 'w': len(d['windows'])}
    return st, pl, per


if __name__ == '__main__':
    fps = sorted(glob.glob(os.path.join(OUT, '*_Hard.json')))
    ours = sorted(glob.glob(os.path.join(OUT, 'ours_*.json')))
    s1, p1, per1 = count(fps)
    s2, p2, per2 = count(ours)
    n1, n2 = sum(s1.values()), sum(s2.values())
    print('STAGING (share of enemies; scenes using it)')
    for k, v in s1.most_common():
        used = sum(1 for x in per1.values() if x['staging'].get(k, 0) >= 3)
        print(f'  {k:50s} fp {v / n1:6.1%} ({used}/43 scenes)   ours {s2.get(k, 0) / n2:6.1%}')
    for k in s2:
        if k not in s1:
            print(f'  {k:50s} fp   0.0%   ours {s2[k] / n2:6.1%}')
    w1, w2 = sum(p1.values()), sum(p2.values())
    print('PLACES (share of 10 m windows; scenes using it)')
    for k, v in p1.most_common():
        used = sum(1 for x in per1.values() if x['places'].get(k, 0) >= 3)
        print(f'  {k:40s} fp {v / w1:6.1%} ({used}/43)   ours {p2.get(k, 0) / w2:6.1%}')
    json.dump({'staging_fp': {k: v / n1 for k, v in s1.items()}, 'staging_ours': {k: v / n2 for k, v in s2.items()},
               'places_fp': {k: v / w1 for k, v in p1.items()}, 'places_ours': {k: v / w2 for k, v in p2.items()},
               'per_ours': {k: {'staging': dict(v['staging']), 'places': dict(v['places'])} for k, v in per2.items()}},
              open(os.path.join(OUT, 'VOCAB.json'), 'w'), indent=1)
