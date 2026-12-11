"""Decode every chart (TrackData) in Pistol Whip 1.6.0.2's data.unity3d to JSON, losslessly.

    python3 -m gunkata study --only charts

The cache comes from cache.py (a dict or a pickle path). Writes OUT_DIR/<Scene>_<Difficulty>.json for every TrackData,
OUT_DIR/INDEX.json, OUT_DIR/sets.json (sequences, enemy sets, obstacle sets, materials) and
OUT_DIR/levels/<Scene>.json (LevelData: song length, colour shifts, maps, raw tail).

The binary layouts were worked out from the game's IL2CPP field lists and verified against an
export of one level made by the developer's own tools. Classes are recognised by the path id
of their MonoScript in globalgamemanagers.assets as 1.6.0.2 numbers them. A cache read from another build (a Steam
1.6.0.3 folder, gunkata/study/steam.py) carries its MonoScripts' class names (`scripts`), and its ids are translated to
1.6.0.2's by class name (CLASS_NAMES) before anything is read.
"""
import base64, collections, json, pickle, re, struct, sys
from pathlib import Path

U = struct.unpack_from

# MonoScript path ids in globalgamemanagers.assets (1.6.0.2)
S_TRACK, S_LEVEL, S_KOREO, S_KTRACK, S_MUSICMAP = 2763, 743, 143, 153, 4542
S_SEQ, S_SEQDB, S_LAD, S_EDB, S_META, S_COLL = 2663, 4252, 1065, 1842, 717, 1128
ACTIONS = {4074: 'EnemyActionAimAndFire', 5396: 'EnemyActionAimStart', 208: 'EnemyActionAimStop',
           2326: 'EnemyActionAimWithoutFacing', 3898: 'EnemyActionDespawn', 3103: 'EnemyActionFacePlayerStart',
           4133: 'EnemyActionFire', 2909: 'EnemyActionGuardInvulnerable', 457: 'EnemyActionInstant',
           5180: 'EnemyActionMove', 3555: 'EnemyActionMoveCurve', 5401: 'EnemyActionPlayAnimationClip',
           2635: 'EnemyActionRootMotion', 3982: 'EnemyActionStopFiring', 1607: 'EnemyActionStrafe', 2335: 'EnemyActionWait'}
ACTOR = ('Wait', 'Move', 'AimStart', 'AimStop', 'Fire', 'AimAndFire', 'Crouch', 'Stand', 'Slide', 'Roll', 'Vault',
         'StandingCoverIdle', 'MeleeKick', 'PopOut', 'HideStanding', 'StopFiring', 'Guard', 'Dance_01', 'Dance_02',
         'Fly', 'AirshipPilot', 'Crawl', 'Land', 'Roadie', 'StrafeFire', 'Shield', 'ShieldRun', 'FacePlayerStart',
         'FacePlayerStop', 'AimWithoutFacingStart', 'Despawn', 'JetpackIdle', 'Dance_03', 'PlayAnimClip', 'MoveCurved',
         'GuardInvulnerable')
ENEMY = ['Normal', 'Tough', 'ChuckNorris', 'FlyingBomb', 'Minigun Turret', 'Shield', 'Boss', 'Normal Turret',
         'Mounted Enemy', 'Trap Enemy']
DIST = ['Near', 'Middle', 'Far']
OBS = ['Sidestep', 'LimboTall', 'LimboShort', 'Wall', 'TunnelTall', 'TunnelShort']
PLACE = {-3: 'EvenMoreLeft', -2: 'FarLeft', -1: 'Left', 0: 'Center', 1: 'Right', 2: 'FarRight', 3: 'EvenMoreRight'}
DIFF = ['Easy', 'Normal', 'Hard']
# The class of each script id above, by name: how a build that numbers its scripts differently is read.
CLASS_NAMES = {**ACTIONS, **{S_TRACK: 'TrackData', S_LEVEL: 'LevelData', S_KOREO: 'Koreography', S_KTRACK: 'KoreographyTrack',
                    S_MUSICMAP: 'MusicMap', S_SEQ: 'EnemySequence', S_SEQDB: 'SequenceDatabase',
                    S_LAD: 'LevelAssetDatabase', S_EDB: 'EnemyDatabase', S_META: 'LevelMetaDatabase',
                    S_COLL: 'SceneSetSo'}}
r5 = lambda x: round(float(x), 6)


class Data:
    def __init__(self, cache):
        c = cache if isinstance(cache, dict) else pickle.load(open(cache, 'rb'))
        self.mbs, self.gos, self.ext = c['mbs'], c['gos'], c['ext']
        if c.get('scripts'):
            self.mbs = translate(self.mbs, c['scripts'])
        self.by = collections.defaultdict(list)
        for k, (s, n, raw) in self.mbs.items():
            if s[0] == 'globalgamemanagers.assets':
                self.by[s[1]].append(k)

    def res(self, file, fid):
        return file if fid == 0 else self.ext[file][fid - 1]

    def get(self, file, fid, pid):
        k = (self.res(file, fid), pid)
        return k, self.mbs.get(k)

    def name_of(self, file, fid, pid):
        """Name of whatever a PPtr points at (MonoBehaviour name, else its GameObject name, else GameObject)."""
        if not pid:
            return None
        k = (self.res(file, fid), pid)
        if k in self.mbs:
            s, n, raw = self.mbs[k]
            if n:
                return n
            g = self.gos.get((k[0], U('<q', raw, 4)[0]))
            return g[0] if g else f'{k[0]}:{pid}'
        if k in self.gos:
            return self.gos[k][0]
        return f'{k[0]}:{pid}'


def translate(mbs, scripts):
    """mbs with the script ids of another build ({path id: class name} of its globalgamemanagers.assets) renumbered
    to 1.6.0.2's, by class name. Classes this reader does not use keep their own id, made negative so that no id of
    another build can stand for one of 1.6.0.2's."""
    quest = {name: sid for sid, name in CLASS_NAMES.items()}
    out = {}
    for k, (s, n, raw) in mbs.items():
        if s[0] == 'globalgamemanagers.assets':
            s = (s[0], quest.get(scripts.get(s[1]), -abs(s[1]) - 1))
        out[k] = (s, n, raw)
    return out


def body(raw):
    l = U('<I', raw, 28)[0]
    return 32 + (l + 3) // 4 * 4


def rstr(b, p):
    l = U('<I', b, p)[0]
    return b[p + 4:p + 4 + l].decode('utf8', 'replace'), p + 4 + (l + 3) // 4 * 4


# ---------------------------------------------------------------- sequences
def parse_action(D, file, pid):
    s, _, b = D.mbs[(file, pid)]
    cls = ACTIONS.get(s[1], f'script:{s[1]}')
    o = body(b)
    d = dict(action=cls, duration=r5(U('<f', b, o)[0]), start=[r5(x) for x in U('<3f', b, o + 4)],
             startRot=[r5(x) for x in U('<4f', b, o + 16)], end=[r5(x) for x in U('<3f', b, o + 32)],
             endRot=[r5(x) for x in U('<4f', b, o + 44)], rawWords60_72=list(U('<3i', b, o + 60)),
             sequenceStartTime=r5(U('<f', b, o + 72)[0]))
    t = b[o + 76:]
    if cls == 'EnemyActionMove':
        f = U('<i', t, 40)[0]
        d.update(destination=[r5(x) for x in U('<3f', t, 0)], destinationRotationRaw=[r5(x) for x in U('<4f', t, 12)],
                 speed=U('<i', t, 28)[0], isOverrideAnimationSpeed=bool(U('<i', t, 32)[0]),
                 animationSpeedOverride=r5(U('<f', t, 36)[0]), facing=['Forward', 'Player', 'Custom'][f] if 0 <= f < 3 else f)
    elif cls == 'EnemyActionWait':
        d.update(waitTime=r5(U('<f', t, 0)[0]))
    elif cls == 'EnemyActionInstant':
        a = U('<i', t, 0)[0]
        d.update(actorAction=ACTOR[a] if 0 <= a < len(ACTOR) else a, triggerHash=U('<i', t, 4)[0])
    elif cls == 'EnemyActionAimAndFire':
        d.update(actionDuration=r5(U('<f', t, 0)[0]), stopFacingOnExit=bool(U('<i', t, 4)[0]),
                 stopLookingOnExit=bool(U('<i', t, 8)[0]), fireTime=r5(U('<f', t, 12)[0]))
    elif cls == 'EnemyActionAimStop':
        d.update(stopFacing=bool(U('<i', t, 0)[0]), stopLooking=bool(U('<i', t, 4)[0]))
    elif cls == 'EnemyActionGuardInvulnerable':
        d.update(shieldTime=r5(U('<f', t, 0)[0]))
    elif cls == 'EnemyActionPlayAnimationClip':
        cf, cp = U('<iq', t, 0)
        d.update(clip=D.name_of(file, cf, cp), enterTime=r5(U('<f', t, 12)[0]), exitTime=r5(U('<f', t, 16)[0]))
    if len(t):
        d['tailHex'] = t.hex()        # lossless: every action's own fields, decoded or not
    return d


def sequences(D):
    seqs = {}
    for file, pid in D.by[S_SEQ]:
        _, _, b = D.mbs[(file, pid)]
        o = body(b)
        go = D.gos.get((file, U('<q', b, 4)[0]))
        n = U('<I', b, o + 28)[0]
        acts = [U('<iq', b, o + 32 + 12 * i) for i in range(n)]
        e = o + 32 + 12 * n
        tail = b[e + 32:]
        d = dict(id=f'{file}:{pid}', name=go[0] if go else None, headWords=list(U('<3i', b, o)),
                 forceCheevoID=U('<i', b, o + 12)[0], noGround=bool(U('<i', b, o + 16)[0]),
                 noCarve=bool(U('<i', b, o + 20)[0]), destroyGround=bool(U('<i', b, o + 24)[0]),
                 playerActionLerp=r5(U('<f', b, e)[0]), localActionPoint=[r5(x) for x in U('<7f', b, e + 4)],
                 autospawn=U('<i', tail, 0)[0] if len(tail) >= 4 else None,
                 isThreat=U('<i', tail, 4)[0] if len(tail) >= 8 else None,
                 duration=r5(U('<f', tail, 8)[0]) if len(tail) >= 12 else None, tailHex=tail.hex(),
                 actions=[parse_action(D, D.res(file, f), p) for f, p in acts if p])
        d['fireOffsets'] = sorted([a['sequenceStartTime'] for a in d['actions'] if a['action'] == 'EnemyActionFire'] +
                                  [r5(a['sequenceStartTime'] + a['fireTime']) for a in d['actions'] if a['action'] == 'EnemyActionAimAndFire'])
        d['travel'] = [r5(d['actions'][-1]['end'][i] - d['actions'][0]['start'][i]) for i in range(3)] if d['actions'] else [0, 0, 0]
        seqs[(file, pid)] = d
    # the sequence database: names the charts use
    (file, pid), = D.by[S_SEQDB]
    _, _, b = D.mbs[(file, pid)]
    o = body(b)
    n = U('<I', b, o)[0]
    ptrs = [U('<iq', b, o + 4 + 12 * i) for i in range(n)]
    p = o + 4 + 12 * n
    nn = U('<I', b, p)[0]; p += 4
    names = []
    for _ in range(nn):
        s, p = rstr(b, p); names.append(s)
    db = []
    for (f, sp), nme in zip(ptrs, names):
        k = (D.res(file, f), sp)
        sid = None
        if k in seqs:
            sid = seqs[k]['id']
        elif k in D.gos:
            for cf, cp in D.gos[k][1]:
                kk = (D.res(k[0], cf), cp)
                if kk in seqs:
                    sid = seqs[kk]['id']; break
        if sid:
            next(s for s in seqs.values() if s['id'] == sid).setdefault('databaseNames', []).append(nme)
        db.append(dict(name=nme, sequenceId=sid))
    return seqs, db


# ---------------------------------------------------------------- koreography
PAYLOAD_LISTS = ['Asset', 'Color', 'Curve', 'Float', 'Gradient', 'Int', 'Spectrum', 'Text']


def read_curve(b, p):
    n = U('<I', b, p)[0]; p += 4
    keys = []
    for _ in range(n):
        t, v, i_s, o_s = U('<4f', b, p); wm = U('<i', b, p + 16)[0]; iw, ow = U('<2f', b, p + 20)
        keys.append(dict(time=r5(t), value=r5(v), inSlope=r5(i_s), outSlope=r5(o_s), weightedMode=wm, inWeight=r5(iw), outWeight=r5(ow)))
        p += 28
    pre, post, rot = U('<3i', b, p); p += 12
    return dict(keys=keys, preInfinity=pre, postInfinity=post, rotationOrder=rot), p


def koreo_track(D, file, pid, rate):
    _, name, b = D.mbs[(file, pid)]
    p = body(b)
    eid, p = rstr(b, p)
    ne = U('<I', b, p)[0]; p += 4
    ev = [dict(startSample=s, endSample=e, start=r5(s / rate), end=r5(e / rate)) for s, e in
          (U('<ii', b, p + 8 * i) for i in range(ne))]
    p += 8 * ne
    nt = U('<I', b, p)[0]; p += 4
    types = []
    for _ in range(nt):
        s, p = rstr(b, p); types.append(s)
    undecoded = None
    try:
        for kind in PAYLOAD_LISTS:
            n = U('<I', b, p)[0]; p += 4
            vals = []
            for _ in range(n):
                if kind == 'Asset':
                    f, ap = U('<iq', b, p); p += 12
                    vals.append(dict(asset=D.name_of(file, f, ap), pptr=[D.res(file, f) if ap else None, ap]))
                elif kind == 'Color':
                    vals.append([r5(x) for x in U('<4f', b, p)]); p += 16
                elif kind == 'Float':
                    vals.append(r5(U('<f', b, p)[0])); p += 4
                elif kind == 'Int':
                    vals.append(U('<i', b, p)[0]); p += 4
                elif kind == 'Text':
                    s, p = rstr(b, p); vals.append(s)
                elif kind == 'Curve':
                    c, p = read_curve(b, p); vals.append(c)
                else:
                    raise ValueError(f'{kind} payloads not decoded')
            m = U('<I', b, p)[0]; p += 4
            idx = list(U(f'<{m}i', b, p)); p += 4 * m
            for v, i in zip(vals, idx):
                if 0 <= i < len(ev):
                    ev[i]['payload'] = {kind.lower(): v}
    except (ValueError, struct.error) as ex:
        undecoded = dict(error=repr(ex), restHex=b[p:].hex())
    out = dict(name=name, eventID=eid, payloadTypes=types, events=ev)
    if undecoded:
        out['undecoded'] = undecoded
    elif p != len(b):
        out['trailingHex'] = b[p:].hex()
    return out


def koreography(D, file, pid):
    _, name, b = D.mbs[(file, pid)]
    p = body(b)
    clip_f, clip_p = U('<iq', b, p); p += 12
    path, p = rstr(b, p)
    rate, ignore, cnt = U('<IiI', b, p); p += 12
    secs = []
    for _ in range(cnt):
        sn, p = rstr(b, p)
        st, spb, bpmeas, newm = U('<idii', b, p); p += 20
        secs.append(dict(name=sn, startSample=st, startTime=r5(st / rate), samplesPerBeat=spb, bpm=round(rate * 60 / spb, 4),
                         beatsPerMeasure=bpmeas, startNewMeasure=bool(newm)))
    nt = U('<I', b, p)[0]; p += 4
    tracks = []
    for i in range(nt):
        f, tp = U('<iq', b, p + 12 * i)
        if tp:
            tracks.append(koreo_track(D, D.res(file, f), tp, rate))
    p += 12 * nt
    return dict(name=name, sourceClip=D.name_of(file, clip_f, clip_p), audioPath=path, sampleRate=rate,
                ignoreLatencyOffset=bool(ignore), tempoSectionsAsStored=secs, tracks=tracks,
                trailingHex=b[p:].hex() if p < len(b) else '')


def music_map(D, file, pid, rate_hint):
    _, name, b = D.mbs[(file, pid)]
    p = body(b)
    rate, nt = U('<II', b, p); p += 8
    tracks = []
    for _ in range(nt):
        nm, p = rstr(b, p)
        ne = U('<I', b, p)[0]; p += 4
        ev = [dict(startSample=s, endSample=e, start=r5(s / rate), end=r5(e / rate)) for s, e in
              (U('<ii', b, p + 8 * i) for i in range(ne))]
        p += 8 * ne
        tracks.append(dict(eventID=nm, events=ev))
    return dict(name=name, sampleRate=rate, tracks=tracks, trailingHex=b[p:].hex() if p < len(b) else '')


def beat_of(secs, rate, t):
    """Cumulative beat from the first tempo section's start, using sections sorted by start sample."""
    s = t * rate; acc = 0.0
    for i, sec in enumerate(secs):
        nxt = secs[i + 1]['startSample'] if i + 1 < len(secs) else None
        if nxt is None or s < nxt:
            return acc + (s - sec['startSample']) / sec['samplesPerBeat']
        acc += (nxt - sec['startSample']) / sec['samplesPerBeat']


# ---------------------------------------------------------------- track data
def parse_track(b):
    o = body(b)
    lvl_f, lvl, diff, k_f, koreo, m_f, mmap, speed, rate, n = U('<iqiiqiqffI', b, o)
    times = U(f'<{n}f', b, o + 52)
    pos = o + 52 + 4 * n
    assert U('<I', b, pos)[0] == n; pos += 4
    beats = []
    for t in times:
        bt, tc = U('<fI', b, pos); pos += 8
        assert abs(bt - t) < 1e-3 and tc < 64
        targets = []
        for _ in range(tc):
            dist, px, py, et = U('<iffi', b, pos)
            off = U('<7f', b, pos + 16)
            sf, sp = U('<iq', b, pos + 44)
            boss, ignore, c = U('<iiI', b, pos + 56)
            fire = U(f'<{c}f', b, pos + 68)
            q = pos + 68 + 4 * c
            cheevo, shield, nog, nosw, cm, rc = U('<iiiiiI', b, q)
            req = U(f'<{rc}i', b, q + 24)
            q += 24 + 4 * rc
            banned, nocarve, oes = U('<iii', b, q)
            pos = q + 12
            targets.append(dict(distance=dist, placement=(px, py), enemyType=et, offset=off, seq=(sf, sp), boss=boss,
                                ignore=ignore, fireTimes=fire, cheevoID=cheevo, shielded=shield, noGround=nog, noSwap=nosw,
                                colorMatch=cm, requiredMods=req, banned=banned, noCarve=nocarve, overriddenEnemySet=oes))
        oc = U('<I', b, pos)[0]; assert oc < 64
        obs = [U('<ii', b, pos + 4 + 8 * i) for i in range(oc)]
        pos += 4 + 8 * oc
        dc = U('<I', b, pos)[0]; assert dc < 64
        dyn = [U('<i7fifffi', b, pos + 4 + 52 * i) for i in range(dc)]
        pos += 4 + 52 * dc
        beats.append(dict(time=bt, targets=targets, obstacles=obs, dyn=dyn))
    # gameplay props
    np_ = U('<I', b, pos)[0]; prop_times = list(U(f'<{np_}f', b, pos + 4)); pos += 4 + 4 * np_
    nm = U('<I', b, pos)[0]; pos += 4
    markers = []
    for _ in range(nm):
        t, nt = U('<fI', b, pos); pos += 8
        props = []
        for _ in range(nt):
            dist, px, py, pf, pp = U('<iffiq', b, pos)
            off = U('<7f', b, pos + 24); nog = U('<i', b, pos + 52)[0]
            props.append((dist, px, py, pf, pp, off, nog)); pos += 56
        markers.append((t, props))
    return dict(level=(lvl_f, lvl), difficulty=diff, koreo=(k_f, koreo), musicMap=(m_f, mmap), speed=speed, rate=rate,
                beatTimes=list(times), beats=beats, propTimes=prop_times, propMarkers=markers, tail=b[pos:])


def pptr_lists(D, file, tail):
    """The remaining TrackData lists (gameplayPropObjects, gameplayPropsSimple, ...), read as PPtr lists while that works."""
    out, p = {}, 0
    try:
        for key in ('gameplayPropObjects', 'gameplayPropsSimple'):
            n = U('<I', tail, p)[0]; p += 4
            items = []
            for _ in range(n):
                pos = U('<3f', tail, p); rot = U('<4f', tail, p + 12); f, q = U('<iq', tail, p + 28)
                sc = U('<3f', tail, p + 40); w = U('<i', tail, p + 52)[0]
                items.append(dict(position=[r5(v) for v in pos], rotation=[r5(v) for v in rot], prefab=D.name_of(file, f, q),
                                  scale=[r5(v) for v in sc], word52=w))
                p += 56
            out[key] = items
    except (struct.error, IndexError):
        pass
    return out, tail[p:].hex()


# ---------------------------------------------------------------- databases
def enemy_sets(D):
    (k,) = D.by[S_EDB]; edb = D.mbs[k][2]
    p = 1452; out = []
    while p < len(edb) - 8:
        try:
            name, q = rstr(edb, p)
            if not name or not name.isprintable():
                break
            q += 28
            n = U('<I', edb, q)[0]; prefabs = [U('<iq', edb, q + 4 + 12 * i) for i in range(n)]; q += 4 + 12 * n
            n2 = U('<I', edb, q)[0]; q += 4 + 12 * n2 + 24
            n3 = U('<I', edb, q)[0]; q += 4 + 12 * n3
            out.append(dict(index=len(out), name=name,
                            prefabsByEnemyType={(ENEMY[i] if i < len(ENEMY) else str(i)): D.name_of(k[0], f, pp)
                                                for i, (f, pp) in enumerate(prefabs)}))
            p = q
        except (struct.error, UnicodeDecodeError):
            break
    return out


def obstacle_and_material_sets(D):
    (k,) = D.by[S_LAD]; b = D.mbs[k][2]
    p = 120; sets = []
    for i in range(15):
        name, p = rstr(b, p)
        pp = [U('<iq', b, p + 12 * j) for j in range(12)]; p += 144
        sets.append(dict(index=i, name=name, prefabSlots=[D.name_of(k[0], f, q) for f, q in pp],
                         slotNote='12 serialized prefab slots; the first six are sidestep, (unknown), limboTall, limboTall_noBar, '
                                  'limboShort, limboShort_noBar by prefab names (inferred)'))
    mats = []; p = 2480
    while p < len(b) - 8:
        l = U('<I', b, p)[0]
        if 4 <= l <= 40 and p + 4 + l <= len(b):
            s = b[p + 4:p + 4 + l]; pad = b[p + 4 + l:p + 4 + (l + 3) // 4 * 4]
            if all(32 <= c < 127 for c in s) and not any(pad) and re.match(rb'^[A-Za-z0-9][A-Za-z0-9 _\-]+$', s):
                mats.append(s.decode()); p += 4 + (l + 3) // 4 * 4; continue
        p += 4
    return sets, mats[:16]


def level_meta(D):
    (k,) = D.by[S_META]; b = D.mbs[k][2]
    key2name = {x: D.mbs[x][1] for x in D.by[S_LEVEL]}
    out = {}
    for at in range(body(b), len(b) - 12, 4):
        fid, pid = U('<iq', b, at)
        if fid < 0 or fid > len(D.ext[k[0]]) or not pid:
            continue
        lk = (D.res(k[0], fid), pid)
        if lk not in key2name or key2name[lk] in out:
            continue
        p = at + 12; vals = []
        try:
            for _ in range(6):
                s, p = rstr(b, p); vals.append(s)
        except (struct.error, UnicodeDecodeError):
            continue
        out[key2name[lk]] = dict(menuName=vals[0], songTitle=vals[1], sceneTitle=vals[2], artist=vals[3],
                                 description=vals[4], descriptionKey=vals[5])
    return out


def collections_(D):
    out = {}
    for k in D.by[S_COLL]:
        _, n, b = D.mbs[k]
        strs = [x.decode() for x in re.findall(rb'[\x20-\x7e]{3,}', b)]
        out[n] = strs
    return out


def level_data(D, file, pid):
    _, name, b = D.mbs[(file, pid)]
    o = body(b)
    d = dict(name=name, songLength=r5(U('<f', b, o + 28)[0]), bpmVisualsDivisor=U('<i', b, o + 32)[0],
             bpmVisualsDivisorOffset=r5(U('<f', b, o + 36)[0]), headHex=b[o:o + 28].hex())
    o_, m_, e_, mv, uc = U('<5i', b, len(b) - 84)
    d.update(obstacleSetIndex=o_, materialPropertiesSetIndex=m_, enemySetIndex=e_, moveMode=mv, useCustomMainMenuColor=bool(uc),
             mainMenuColors=[[r5(x) for x in U('<4f', b, len(b) - 64 + 16 * i)] for i in range(4)])
    return d, b


# ---------------------------------------------------------------- main
def main(cache, out):
    D = Data(cache)
    out = Path(out); out.mkdir(parents=True, exist_ok=True); (out / 'levels').mkdir(exist_ok=True)
    seqs, sdb = sequences(D)
    esets = enemy_sets(D)
    osets, mats = obstacle_and_material_sets(D)
    meta_db = level_meta(D)
    colls = collections_(D)
    gname = lambda l, i: l[i]['name'] if 0 <= i < len(l) else i
    index = []
    levels_done = {}
    for file, pid in sorted(D.by[S_TRACK]):
        _, tname, b = D.mbs[(file, pid)]
        t = parse_track(b)
        lk, lvrec = D.get(file, *t['level']) if t['level'][1] else (None, None)
        lv = None
        if lvrec:
            lv, lraw = level_data(D, *lk)
            # GameMap entries: located by the PPtr to this TrackData
            # GameMap = {data: PPtr<LevelData> (itself), trackData: PPtr<TrackData>, geoSetReference: guid string, ...}
            gm = None
            for m_ in re.finditer(re.escape(struct.pack('<iq', 0, lk[1])), lraw):
                at = m_.start()
                if at % 4 or at + 24 > len(lraw):
                    continue
                tf, tp = U('<iq', lraw, at + 12)
                if tp != pid or D.res(lk[0], tf) != file:
                    continue
                q = at + 24
                try:
                    guid, q = rstr(lraw, q); s1, q = rstr(lraw, q); s2, q = rstr(lraw, q)
                    v = U('<9i', lraw, q)
                    gm = dict(guid=guid, strings=[s1, s2], words=list(v), enemyCount=v[3], rankedEnemyCount=v[4], hitCount=v[5],
                              rankedHitCount=v[6], trueMaxScore=v[7], rankMaxScore=v[8])
                except struct.error:
                    gm = None
        kor = koreography(D, *D.get(file, *t['koreo'])[0]) if t['koreo'][1] else None
        mm = music_map(D, *D.get(file, *t['musicMap'])[0], None) if t['musicMap'][1] else None
        rate = kor['sampleRate'] if kor else (t['rate'] if t['rate'] > 0 else 44100)
        secs = sorted(kor['tempoSectionsAsStored'], key=lambda s: s['startSample']) if kor else []
        beats = []; ntar = nrank = 0
        for bt in t['beats']:
            tg = []
            for x in bt['targets']:
                sk = (D.res(file, x['seq'][0]), x['seq'][1]) if x['seq'][1] else None
                sq = seqs.get(sk) if sk else None
                ntar += 1; nrank += not x['ignore']
                d = dict(enemyType=ENEMY[x['enemyType']] if 0 <= x['enemyType'] < len(ENEMY) else x['enemyType'],
                         enemyTypeIndex=x['enemyType'], distance=DIST[x['distance']], placement=[r5(v) for v in x['placement']],
                         offset=[r5(v) for v in x['offset']], sequence=sq['name'] if sq else None,
                         sequenceId=sq['id'] if sq else (f'unresolved:{sk}' if sk else None),
                         bossSequence=x['boss'], ignoreForLevelRank=bool(x['ignore']), fireTimes=[r5(v) for v in x['fireTimes']],
                         cheevoID=x['cheevoID'], isShielded=bool(x['shielded']), noGround=bool(x['noGround']), noSwap=bool(x['noSwap']),
                         colorMatchSetting=x['colorMatch'], requiredMods=list(x['requiredMods']), bannedModifiers=x['banned'],
                         noCarve=bool(x['noCarve']), overriddenEnemySet=gname(esets, x['overriddenEnemySet']) if x['overriddenEnemySet'] != -1 else None)
                if sq:
                    d['sequenceFireOffsets'] = sq['fireOffsets']
                tg.append(d)
            ob = [dict(type=OBS[ty] if 0 <= ty < len(OBS) else ty, placement=PLACE.get(pl, pl), column=pl) for pl, ty in bt['obstacles']]
            dy = [dict(type=OBS[v[0]] if 0 <= v[0] < len(OBS) else v[0], localOffset=[r5(a) for a in v[1:4]], rotation=[r5(a) for a in v[4:8]],
                       count=v[8], spacing=r5(v[9]), startPoint=r5(v[10]), duration=r5(v[11]), isStatic=bool(v[12])) for v in bt['dyn']]
            e = dict(time=r5(bt['time']))
            if secs:
                e['beat'] = round(beat_of(secs, rate, bt['time']), 4)
            e.update(targets=tg, obstacles=ob, dynamicObstacles=dy)
            beats.append(e)
        props = []
        for tm, ps in t['propMarkers']:
            props.append(dict(time=r5(tm), beat=round(beat_of(secs, rate, tm), 4) if secs else None,
                              props=[dict(distance=DIST[dd] if 0 <= dd < 3 else dd, placement=[r5(px), r5(py)],
                                          prop=D.name_of(file, pf, pp), propPPtr=[D.res(file, pf), pp],
                                          offset=[r5(v) for v in off], noGround=bool(nog)) for dd, px, py, pf, pp, off, nog in ps]))
        lists, rest = pptr_lists(D, file, t['tail'])
        scene = lv['name'].replace('_Data', '') if lv else re.sub(r'_(Easy|Hard)$', '', tname)
        diff = DIFF[t['difficulty']] if 0 <= t['difficulty'] < 3 else str(t['difficulty'])
        md = meta_db.get(lv['name']) if lv else None
        memb = [c for c, s in colls.items() if scene in s]
        meta = dict(scene=scene, trackName=tname, difficulty=diff, source=f'{file}:{pid}', songLength=lv and lv['songLength'],
                    playerSpeed=r5(t['speed']), trackSampleRate=t['rate'], sampleRate=rate,
                    koreography=kor and kor['name'], audioPath=kor and kor['audioPath'],
                    tempoSections=secs, tempoSectionsAsStored=kor and kor['tempoSectionsAsStored'],
                    obstacleSet=lv and gname(osets, lv['obstacleSetIndex']),
                    materialPropertiesSet=lv and (mats[lv['materialPropertiesSetIndex']] if 0 <= lv['materialPropertiesSetIndex'] < len(mats) else lv['materialPropertiesSetIndex']),
                    enemySet=lv and gname(esets, lv['enemySetIndex']),
                    moveMode=lv and (['Moving', 'Stationary'][lv['moveMode']] if 0 <= lv['moveMode'] < 2 else lv['moveMode']),
                    levelData=lv and lv['name'], title=md and md['songTitle'], artist=md and md['artist'], menuName=md and md['menuName'],
                    description=md and md['description'], collections=memb,
                    targetCount=ntar, rankedTargetCount=nrank, beatCount=len(beats),
                    levelDataGameMap=gm if lvrec else None,
                    units=dict(time='seconds from the start of the recording', beat='cumulative beats from the first tempo section start (sections sorted by start sample)',
                               offset='enemyOffset: x,y,z metres then rotation quaternion x,y,z,w', placement='grid column, row'))
        chart = dict(meta=meta, beatTimes=[r5(x) for x in t['beatTimes']], beats=beats, gameplayProps=dict(propTimes=[r5(x) for x in t['propTimes']], markers=props,
                     otherLists=lists, restHex=rest), koreography=kor, musicMap=mm)
        (out / f'{scene}_{diff}.json').write_text(json.dumps(chart, separators=(',', ':')))
        index.append(meta)
        if lv and scene not in levels_done:
            levels_done[scene] = lv
            lrec = dict(lv, note='LevelData: songLength, bpmVisualsDivisor and the set indices are decoded; maps (GameMap) are in each '
                                 'chart meta. sections (TrackSection world generation), volumes, colors (ColorShiftPoint), worldObjects '
                                 'are NOT decoded; the whole object is kept as rawHex for later decoding.',
                        source=f'{lk[0]}:{lk[1]}', rawHex=lraw.hex())
            (out / 'levels' / f'{scene}.json').write_text(json.dumps(lrec))
    sets = dict(enemyTypeEnum=ENEMY, distanceEnum=DIST, obstacleTypeEnum=OBS, placementEnum=PLACE, obstacleSets=osets, enemySets=esets,
                materialPropertiesSets=mats, sequenceDatabase=sdb, sequences=sorted(seqs.values(), key=lambda s: (s['name'] or '', s['id'])),
                levelMeta=meta_db, collections=colls)
    (out / 'sets.json').write_text(json.dumps(sets, indent=1))
    (out / '_meta_index.json').write_text(json.dumps(index, indent=1))
    print(len(index), 'charts;', len(seqs), 'sequences;', len(sdb), 'database names;', len(esets), 'enemy sets;', len(osets), 'obstacle sets')
    return index


if __name__ == '__main__':
    main(*sys.argv[1:3])
