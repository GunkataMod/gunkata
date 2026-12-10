"""Passage-by-passage comparison of two charts of the SAME recording (same music table, so the 8-bar windows align).

Per window: verbs (cosine of the gun / whip / dodge counts), effort (1 - |a-b|/(a+b) of EXERTION), rests (Jaccard of the
bars with no action, by position in the window; 1 if neither rests). Each is turned into a SKILL beyond chance: the
mean over aligned windows minus the mean over every misaligned pair (window i of one against window j != i of the
other), divided by (1 - that chance level). So 0 = no better than a random pairing of the same windows. Whole level:
arc (Spearman of the two exertion series) and repetition (Pearson of the two window self-similarity matrices: does the
generated chart repeat where the reference repeats), both already 0 at chance. Agreement = mean of the five; range
-1..1, 0 = chance.

Two first-party charters of one recording only agree so much: the one built-in song charted twice gives the realistic
ceiling, shipped with the body reference (versus_ceiling) and printed with every comparison.
"""
import math

import numpy as np

from . import score as K


def _verbs(w):
    c = w['counts']
    return np.array([c['shots'], c['whips'], c['leans'] + c['squats'] + c['gates']], float)


def _rest_bars(w, res, grid):
    busy = set(grid.pos(e['t'])[0] for e in K.actions(res) if w['t0'] <= e['t'] < w['t1'])
    return set(range(w['bar0'], w['bar1'])) - busy


def _selfsim(wins):
    n = len(wins)
    M = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            M[i, j] = K.cos(wins[i]['_bag'], wins[j]['_bag'])
    return M[np.triu_indices(n, 1)]


def _vsim(va, vb):
    if va.sum() == 0 and vb.sum() == 0:
        return 1.0
    if va.sum() == 0 or vb.sum() == 0:
        return 0.0
    return float(va @ vb / (np.linalg.norm(va) * np.linalg.norm(vb)))


def _esim(ea, eb):
    return 1.0 if ea + eb == 0 else 1 - abs(ea - eb) / (ea + eb)


def _rsim(ra, rb):
    return 1.0 if not ra and not rb else len(ra & rb) / len(ra | rb)


def _skill(M):
    """Agreement of aligned windows beyond chance: (mean of the diagonal - mean off the diagonal) / (1 - off). 0 = no
    better than pairing each window with a random other window of the reference, 1 = identical."""
    n = len(M)
    if n < 2:
        return 0.0, float(M.mean()) if n else 0.0, 0.0
    d = float(np.mean(np.diag(M)))
    off = float((M.sum() - np.trace(M)) / (n * n - n))
    return (d - off) / (1 - off) if off < 1 else 0.0, d, off


def compare(A, B, by_index=False):
    """A, B: dicts with 'wins' (as score.py builds them). A = generated, B = reference. by_index pairs the k-th window of
    each instead of the same bars (used only for the floor: two first-party charts of different songs)."""
    if by_index:
        n = min(len(A['wins']), len(B['wins']))
        wa = {i * K.WIN_BARS: dict(w, bar0=i * K.WIN_BARS) for i, w in enumerate(A['wins'][:n])}
        wb = {i * K.WIN_BARS: dict(w, bar0=i * K.WIN_BARS) for i, w in enumerate(B['wins'][:n])}
    else:
        wa = {w['bar0']: w for w in A['wins']}
        wb = {w['bar0']: w for w in B['wins']}
    keys = sorted(set(wa) | set(wb))
    va, vb, ea, eb, ra, rb = [], [], [], [], [], []
    for k in keys:
        a, b = wa.get(k), wb.get(k)
        va.append(_verbs(a) if a else np.zeros(3))
        vb.append(_verbs(b) if b else np.zeros(3))
        ea.append(a['exertion'] if a else 0.0)
        eb.append(b['exertion'] if b else 0.0)
        ra.append(set(a['rest_offsets']) if a else set(range(K.WIN_BARS)))
        rb.append(set(b['rest_offsets']) if b else set(range(K.WIN_BARS)))
    n = len(keys)
    MV = np.array([[_vsim(va[i], vb[j]) for j in range(n)] for i in range(n)])
    ME = np.array([[_esim(ea[i], eb[j]) for j in range(n)] for i in range(n)])
    MR = np.array([[_rsim(ra[i], rb[j]) for j in range(n)] for i in range(n)])
    rows = []
    for i, k in enumerate(keys):
        rows.append({'bars': '%d-%d' % (k, k + K.WIN_BARS - 1), 'db': (wa.get(k) or wb.get(k))['db'],
                     'verbs_gen': '%d/%d/%d' % tuple(va[i]), 'verbs_ref': '%d/%d/%d' % tuple(vb[i]),
                     'exertion_gen': round(ea[i], 2), 'exertion_ref': round(eb[i], 2),
                     'rest_gen': sorted(x + k for x in ra[i]), 'rest_ref': sorted(x + k for x in rb[i]),
                     'verbs': round(float(MV[i, i]), 3), 'effort': round(float(ME[i, i]), 3), 'rests': round(float(MR[i, i]), 3)})
    common = [k for k in keys if k in wa and k in wb]
    arc = K.spearman([wa[k]['exertion'] for k in common], [wb[k]['exertion'] for k in common])
    sa, sb = _selfsim([wa[k] for k in common]), _selfsim([wb[k] for k in common])
    rep = float(np.corrcoef(sa, sb)[0, 1]) if len(sa) > 2 and sa.std() > 0 and sb.std() > 0 else 0.0
    rep = rep if math.isfinite(rep) else 0.0
    sv, sv_d, sv_o = _skill(MV)
    se, se_d, se_o = _skill(ME)
    sr, sr_d, sr_o = _skill(MR)
    parts = {'verbs': sv, 'effort': se, 'rests': sr, 'arc': arc, 'repetition': rep}
    raw = {'verbs': (round(sv_d, 3), round(sv_o, 3)), 'effort': (round(se_d, 3), round(se_o, 3)),
           'rests': (round(sr_d, 3), round(sr_o, 3))}
    return {'agreement': round(float(np.mean(list(parts.values()))), 3), 'parts': {k: round(v, 3) for k, v in parts.items()},
            'raw_aligned_vs_chance': raw, 'arc_rho': round(arc, 3), 'repetition_r': round(rep, 3), 'windows': rows}
