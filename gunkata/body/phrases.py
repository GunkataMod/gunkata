"""Body phrases: cut a movement score into phrases at rests and seams, give each a compact signature, and say which
phrases make the body do the same thing.

Cutting (decided before looking at any result):
  - a gap of PHRASE_GAP s (2.0) with no body or hand action ends a phrase;
  - a music segment boundary ends a phrase if there is at least one beat of gap there;
  - a phrase longer than 4 bars is cut into 4-bar pieces from its start.
Signature:
  - a token string, mirror-normalised (side 'a' = the side of the phrase's first sided action, 'b' the other), each
    token prefixed by its gap from the previous action in beats (0 together, h half, 1 one, 2 two, r longer):
    La/Lb lean, G gate, Q squat, W bow, P punch, K strike (with the target's side), S1/S2/S4 shot by tier (side);
  - a feature vector of rates (per second) and shares, scaled by fixed constants (below), not fitted.
Similarity of two phrases = 0.5 x cosine of their unigram+bigram token counts + 0.5 x exp(-mean scaled feature
distance). Two phrases with similarity >= SAME (0.70) are "the same body idea". The threshold was set before the
h1+E / favourite comparison and is not tuned to it.
"""
import math
import numpy as np

ACTION = ('lean', 'reach-lean', 'gate', 'squat', 'bow', 'punch', 'strike', 'shot')
SAME = 0.70
# fixed feature scales (a typical spread for each), set from first principles, not fitted
FEATS = [('body_ps', 1.0), ('rev_ps', 0.5), ('squat_ps', 0.4), ('punch_ps', 0.8), ('shot_ps', 1.0), ('pulls_ps', 1.5),
         ('multi_share', 0.4), ('aim_dps', 60.0), ('yaw_spread', 20.0), ('hold_max', 2.0), ('cross_share', 0.4),
         ('simul', 2.0), ('dodge_punch', 0.5)]


def side_of(e):
    if e['type'] in ('lean', 'reach-lean'):
        return e['side']
    if e['type'] in ('punch', 'strike', 'shot'):
        y = e.get('yaw') or 0
        return 'R' if y > 4 else ('L' if y < -4 else 'C')
    return 'C'


def tok(e, ref):
    t = e['type']
    sd = side_of(e)
    rel = '' if sd == 'C' or ref is None else ('a' if sd == ref else 'b')
    if t in ('lean', 'reach-lean'):
        return 'L' + rel
    if t == 'gate':
        return 'G'
    if t == 'squat':
        return 'Q'
    if t == 'bow':
        return 'W'
    if t == 'punch':
        return 'P' + rel
    if t == 'strike':
        return 'K' + rel
    if t == 'shot':
        h = e['hits']
        return 'S%d%s' % (4 if h >= 3 else h, rel)
    return '?'


def gapcode(g):
    if g is None:
        return ''
    if g < 0.2:
        return '0'
    if g < 0.75:
        return 'h'
    if g < 1.5:
        return '1'
    if g < 3:
        return '2'
    return 'r'


def cut(res, grid):
    acts = [e for e in res['score'] if e['type'] in ACTION and not (e['type'] == 'reach-lean' and e.get('m', 0) < 0.12)]
    acts.sort(key=lambda e: e['t'])
    segs = []
    cur = []
    for e in acts:
        if cur:
            gap = e['t'] - cur[-1]['t']
            b0, b1 = grid.pos(cur[-1]['t'])[0], grid.pos(e['t'])[0]
            seam = grid.section(b0) != grid.section(b1) or any(s['startBar'] == b for s in grid.segments for \
                b in range(b0 + 1, b1 + 1))
            if gap >= 2.0 or (seam and gap >= grid.beat_len(e['t']) * 0.95):
                segs.append(cur)
                cur = []
        cur.append(e)
    if cur:
        segs.append(cur)
    out = []
    for s in segs:
        b0 = grid.pos(s[0]['t'])[0]
        pieces = {}
        for e in s:
            k = (grid.pos(e['t'])[0] - b0) // 4
            pieces.setdefault(k, []).append(e)
        out.extend(pieces[k] for k in sorted(pieces))
    return out


def signature(ph, grid, res):
    ref = None
    for e in ph:
        sd = side_of(e)
        if sd in ('L', 'R'):
            ref = sd
            break
    toks = []
    prev = None
    for e in ph:
        g = None if prev is None else (e['t'] - prev) / grid.beat_len(e['t'])
        toks.append(gapcode(g) + tok(e, ref))
        prev = e['t']
    t0, t1 = ph[0]['t'], ph[-1]['t']
    dur = max(t1 - t0 + grid.beat_len(t1), 1.0)
    body = [e for e in ph if e['type'] in ('lean', 'gate', 'squat', 'bow')]
    hands = [e for e in ph if e['type'] in ('punch', 'strike', 'shot')]
    shots = [e for e in ph if e['type'] == 'shot']
    pulls = sum(e['hits'] for e in shots)
    bars = [b for b in res['bars'] if t0 - 0.01 <= b['t'] <= t1]
    dp = 0
    for i, e in enumerate(ph):
        if e['type'] in ('punch', 'strike'):
            near = [x for x in ph if x['type'] in ('lean', 'gate', 'squat', 'bow') and abs(x['t'] - e['t']) \
                <= grid.beat_len(e['t']) * 1.05]
            dp += bool(near)
    f = {
        'body_ps': len(body) / dur,
        'rev_ps': sum(bool(e.get('reversal')) for e in body) / dur,
        'squat_ps': sum(e['type'] in ('squat', 'bow') for e in body) / dur,
        'punch_ps': sum(e['type'] in ('punch', 'strike') for e in hands) / dur,
        'shot_ps': len(shots) / dur,
        'pulls_ps': pulls / dur,
        'multi_share': (sum(e['hits'] for e in shots if e['hits'] > 1) / pulls) if pulls else 0.0,
        'aim_dps': sum(e.get('aim_travel', 0) for e in shots) / dur,
        'yaw_spread': float(np.std([e['yaw'] for e in shots])) if len(shots) > 1 else 0.0,
        'hold_max': max([e.get('hold', 0) for e in body if e['type'] == 'lean'] + [0]),
        'cross_share': (sum(bool(e.get('cross')) for e in hands) / len(hands)) if hands else 0.0,
        'simul': max([b['simul_max'] for b in bars] + [0]),
        'dodge_punch': (dp / max(1, sum(e['type'] in ('punch', 'strike') for e in hands))),
    }
    grams = {}
    for i, tk in enumerate(toks):
        grams[tk] = grams.get(tk, 0) + 1
        if i:
            g2 = toks[i - 1] + '>' + tk
            grams[g2] = grams.get(g2, 0) + 1
    verbs = []
    if body:
        verbs.append('dodge')
    if any(e['type'] in ('punch', 'strike') for e in hands):
        verbs.append('punch')
    if shots:
        verbs.append('shoot')
    return {'t0': round(t0, 2), 't1': round(t1, 2), 'at': grid.label(t0), 'bar0': grid.pos(t0)[0], 'bar1': \
        grid.pos(t1)[0],
            'section': grid.section(grid.pos(t0)[0]), 'n': len(ph), 'dur': round(dur, 2), 'verbs': '+'.join(verbs),
            'tokens': ' '.join(toks), 'feat': {k: round(v, 3) for k, v in f.items()}, 'grams': grams}


def similarity(a, b):
    ga, gb = a['grams'], b['grams']
    keys = set(ga) | set(gb)
    dot = sum(ga.get(k, 0) * gb.get(k, 0) for k in keys)
    na = math.sqrt(sum(v * v for v in ga.values()))
    nb = math.sqrt(sum(v * v for v in gb.values()))
    cos = dot / (na * nb) if na and nb else 0.0
    d = np.mean([min(abs(a['feat'][k] - b['feat'][k]) / s, 3.0) for k, s in FEATS])
    return 0.5 * cos + 0.5 * math.exp(-d)


def phrases(res, grid, chart=None):
    raw = cut(res, grid)
    ph = [signature(p, grid, res) for p in raw if len(p) >= 2]
    n = len(ph)
    M = np.eye(n)
    for i in range(n):
        for j in range(i + 1, n):
            M[i, j] = M[j, i] = similarity(ph[i], ph[j])
    # greedy clustering in time order: a phrase joins the first earlier idea it matches
    ideas = []
    for i in range(n):
        best, bi = 0, None
        for k, idx in enumerate(ideas):
            s = max(M[i, j] for j in idx)
            if s > best:
                best, bi = s, k
        if bi is not None and best >= SAME:
            ideas[bi].append(i)
            ph[i]['idea'] = bi
        else:
            ideas.append([i])
            ph[i]['idea'] = len(ideas) - 1
    for i in range(n):
        others = [M[i, j] for j in range(n) if j != i]
        cross = [M[i, j] for j in range(n) if j != i and ph[j]['section'] != ph[i]['section']]
        ph[i]['nn'] = round(max(others), 3) if others else None
        ph[i]['nn_other_section'] = round(max(cross), 3) if cross else None
    return {'phrases': ph, 'ideas': ideas, 'matrix': [[round(float(x), 3) for x in r] for r in M]}


def summary(P):
    ph = P['phrases']
    if not ph:
        return {}
    tot = sum(p['dur'] for p in ph)
    size = {}
    for p in ph:
        size[p['idea']] = size.get(p['idea'], 0) + p['dur']
    shares = sorted((v / tot for v in size.values()), reverse=True)
    ent = -sum(s * math.log(s) for s in shares if s > 0)
    nn = [p['nn_other_section'] for p in ph if p['nn_other_section'] is not None]
    M = np.array(P['matrix'])
    iu = np.triu_indices(len(ph), 1)
    # POST-HOC (added after the pre-registered measures failed to separate h1+E from a built-in level; see REPORT.md):
    # how the phrase time divides among verb kinds, and the share where all three verbs are mixed in one phrase
    vk = {}
    for p in ph:
        vk[p['verbs']] = vk.get(p['verbs'], 0) + p['dur']
    vsh = [v / tot for v in vk.values()]
    vent = -sum(x * math.log(x) for x in vsh if x > 0)
    secs_top = len(set(p['section'] for p in ph if p['idea'] == max(size, key=size.get)))
    return {'posthoc_verb_kinds_eff': round(math.exp(vent), 2),
            'posthoc_all_three_share': round(vk.get('dodge+punch+shoot', 0) / tot, 3),
            'posthoc_top_idea_sections': secs_top,
            'n_phrases': len(ph), 'n_ideas': len(P['ideas']), 'ideas_per_min': round(len(P['ideas']) / (tot / 60), 2),
            'top_idea_share': round(shares[0], 3), 'top3_share': round(sum(shares[:3]), 3),
            'idea_entropy': round(ent, 3), 'eff_ideas': round(math.exp(ent), 2),
            'mean_pair_sim': round(float(M[iu].mean()), 3) if len(iu[0]) else None,
            'mean_nn_other_section': round(float(np.mean(nn)), 3) if nn else None}
