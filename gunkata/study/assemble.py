"""Assemble each level's placed props, set pieces, palette timeline and markers from s1-s3 output and the study's
decoded chart (Koreography events, gameplay props).

    python3 -m gunkata study --only world

Writes per level, under levels/<Scene>/:
  props.json      every placed prefab instance (LevelData worldObjects/simpleStatic/staticCulling/simpleDynamic/
                  dynamicCulling, and the GeoSet's static/dynamic props): id, source, prefab, pos, rot (x,y,z,w), scale,
                  world AABB (metres, level frame), culling range (16 m slices) where it has one, and whether it
                  listens to an event (set piece). Mesh parts for drawing: prefabs.json + meshlib (LevelData props) or
                  geoset_props.json (GeoSet props).
  setpieces.json  every placed prefab that listens to a Koreography event: event ids, trigger -> state -> clip,
                  played duration (clip length / state speed), the firing times of that event in the Hard chart
                  (seconds and beats), and for each animated transform its world position at the start and end of
                  the clip (and the largest displacement), computed from the decoded clip keys
  palette.json    colour timeline: the LevelData colour shift points if the level has them, otherwise the per-section
                  colours (HSV in the section records, converted to RGB); times in seconds (z / 3 m/s)
  markers.json    Koreography text events (Event and Beat tracks), NoBeat ranges, gameplay prop markers, the world
                  sections (generator class and settings, start/end), the LevelData volumes in metres
"""
import json, math, sys, zlib
from pathlib import Path

import numpy as np

from . import common as C

PREFABS = None


def mat(m):
    return np.array(m, float).reshape(4, 4)


def aabb_world(box, M):
    if not box:
        return None
    a, b = np.array(box[0]), np.array(box[1])
    c = np.array([[x, y, z, 1] for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])]) @ M.T
    return [C.rnd(c[:, :3].min(0).tolist(), 3), C.rnd(c[:, :3].max(0).tolist(), 3)]


def chart(scene):
    return json.load(open(C.CHARTS / f'{scene}_Hard.json'))


def beat_at(ch, t):
    secs = sorted(ch['meta']['tempoSections'], key=lambda s: s['startTime'])
    b = 0.0
    for i, s in enumerate(secs):
        end = secs[i + 1]['startTime'] if i + 1 < len(secs) else 1e9
        if t < end or i == len(secs) - 1:
            return b + (t - s['startTime']) * s['bpm'] / 60.0
        b += (end - s['startTime']) * s['bpm'] / 60.0
    return b


def koreo_events(ch):
    out = []
    for tr in (ch.get('koreography') or {}).get('tracks', []):
        for e in tr['events']:
            txt = (e.get('payload') or {}).get('text')
            asset = (e.get('payload') or {}).get('asset')
            out.append(dict(track=tr['eventID'], t=round(e['start'], 4), t_end=round(e['end'], 4), text=txt,
                            asset=asset.get('asset') if isinstance(asset, dict) else None))
    return out


def instances(ld, gp):
    out = []

    def add(src, it, rng=None):
        key = f"{it['prefabFile']}:{it['prefab'][1]}"
        pf = PREFABS.get(key, {})
        M = C.trs(it['pos'], it['rot'], it['scale'])
        out.append(dict(id=f'p{len(out)}', source=src, prefab=it.get('prefabName') or pf.get('name'), ref=key,
                        pos=C.rnd(it['pos']), rot=C.rnd(it['rot'], 5), scale=C.rnd(it['scale']),
                        aabb=aabb_world(pf.get('aabb'), M), culling=rng,
                        events=sorted({l['event'] for l in pf.get('listeners', []) if l.get('event')}),
                        animated=bool(pf.get('animators')), particles=pf.get('particles', 0)))
    for wo in ld['worldObjects']:
        for it in wo['instances']:
            add('worldObjects', it)
    for it in ld['simpleStatic']:
        add('simpleStatic', it)
    for r in ld['staticCulling']:
        for it in r['members']:
            add('staticCulling', it, [r['lo'], r['hi']])
    for it in ld['simpleDynamic']:
        add('simpleDynamic', it)
    for r in ld['dynamicCulling']:
        for it in r['members']:
            add('dynamicCulling', it, [r['lo'], r['hi']])
    for p in gp['props']:
        out.append(dict(id=f'p{len(out)}', source='geoset_' + p['kind'], prefab=p['prefab'], ref=None, pos=p['pos'],
                        rot=p['rot'], scale=p['scale'], aabb=p['aabb'], culling=None, events=[], animated=False,
                        particles=0))
    return out


def node_world(pf, path, M_inst):
    """Matrix prefab-root -> node (including the node's own local transform) and its parent's, in world space."""
    paths = pf.get('paths', {})
    m = mat(paths[path]['m']) if path in paths else np.eye(4)
    parent = path.rsplit('/', 1)[0] if '/' in path else ''
    mp = mat(paths[parent]['m']) if (parent in paths and path) else np.eye(4)
    return M_inst @ m, M_inst @ mp


def clip_moves(pf, a, c, M, crc_to_path):
    moves = []
    for cv in c.get('curves', []):
        if cv['typeID'] != 4 or cv['attribute'] not in (1, 3, 4) or not cv['keys']:
            continue
        base = a['path']
        rel_map = {zlib.crc32(k[len(base) + 1:].encode() if base else k.encode()): k
                   for k in pf.get('paths', {}) if k and (not base or k.startswith(base + '/'))}
        rel = rel_map.get(cv['path'])
        if rel is None and cv['path'] != 0:
            moves.append(dict(path_hash=cv['path'], attribute=cv['attribute'], note='path not resolved'))
            continue
        full = base if cv['path'] == 0 else rel     # clip paths: CRC32 of the path below the animator's GameObject
        k0, k1 = cv['keys'][0], cv['keys'][-1]
        vals = np.array([k[1:] for k in cv['keys']], float)
        rec_m = dict(node=full, attribute={1: 'position', 3: 'scale', 4: 'euler'}[cv['attribute']],
                     local_start=C.rnd(k0[1:]), local_end=C.rnd(k1[1:]), keys=len(cv['keys']))
        if cv['attribute'] == 1 and full in pf.get('paths', {}):
            _, Mp = node_world(pf, full, M)
            w = np.c_[vals, np.ones(len(vals))] @ Mp.T
            rec_m['world_start'] = C.rnd(w[0, :3].tolist(), 3)
            rec_m['world_end'] = C.rnd(w[-1, :3].tolist(), 3)
            rec_m['max_disp_m'] = round(float(np.linalg.norm(w[:, :3] - w[0, :3], axis=1).max()), 3)
        elif cv['attribute'] in (3, 4):
            rec_m['max_change'] = round(float(np.abs(vals - vals[0]).max()), 3)
        moves.append(rec_m)
    return moves


def kind_of(pf):
    n = (pf.get('name') or '').lower()
    if 'audio_emitter' in n or n.startswith('sfx'):
        return 'sound'
    if not pf.get('parts') and pf.get('particles'):
        return 'effect'
    if pf.get('animators'):
        return 'animated'
    return 'other'


def ambient(props):
    """Animated props that are not set off by an event: the default state's clip of each animator (loops)."""
    out = []
    for p in props:
        if not p['ref'] or not p['animated'] or p['events']:
            continue
        pf = PREFABS[p['ref']]
        M = C.trs(p['pos'], p['rot'], p['scale'])
        crc_to_path = {v['crc']: k for k, v in pf.get('paths', {}).items()}
        recs = []
        for a in pf.get('animators', []):
            for lay in a.get('states', []):
                st = lay['states'][lay['default']] if 0 <= lay['default'] < len(lay['states']) else None
                if not st or not st['clips']:
                    continue
                c = next((c for c in a.get('clipData', []) if c['name'] == st['clips'][0]), None)
                if not c:
                    continue
                recs.append(dict(animator=a['path'], state=st['name'], clip=c['name'], loop=st['loop'], speed=st['speed'],
                                 clip_s=round(c.get('stop', 0) - c.get('start', 0), 4), moves=clip_moves(pf, a, c, M, crc_to_path)))
        if recs:
            out.append(dict(prop=p['id'], prefab=p['prefab'], source=p['source'], pos=p['pos'], culling=p['culling'], default_states=recs))
    return out


def setpieces(scene, props, events, ch):
    out = []
    by_text = {}
    for e in events:
        if e['text']:
            by_text.setdefault(e['text'], []).append(e['t'])
    for p in props:
        if not p['events'] or not p['ref']:
            continue
        pf = PREFABS[p['ref']]
        M = C.trs(p['pos'], p['rot'], p['scale'])
        crc_to_path = {v['crc']: k for k, v in pf.get('paths', {}).items()}
        rec = dict(prop=p['id'], prefab=p['prefab'], kind=kind_of(pf), source=p['source'], pos=p['pos'], culling=p['culling'],
                   aabb=p['aabb'], listeners=[])
        for l in pf.get('listeners', []):
            ev = l.get('event')
            if not ev:
                continue
            strs = [s for s in l['strings'] if s != ev]
            fires = by_text.get(ev, [])
            L = dict(event=ev, listener_path=l['path'], script=l['script'], strings=strs[:6],
                     targets=[dict(type=t['type'], name=t['name']) for t in l['targets']][:6],
                     fires=[dict(t=t, beat=round(beat_at(ch, t), 3)) for t in fires], actions=[])
            anim_targets = [t['name'] for t in l['targets'] if t['type'] == 'Animator']
            for a in pf.get('animators', []):
                # the animator this listener drives: one it points at, else any in the prefab
                if anim_targets and a['path'].rsplit('/', 1)[-1] not in anim_targets and pf['name'] not in anim_targets:
                    continue
                trig = None
                for s in strs + [ev]:
                    if s in a.get('triggers', {}):
                        trig = s; break
                if trig is None:
                    continue
                for tdef in a['triggers'][trig]:
                    clips = [c for c in a.get('clipData', []) if c['name'] in tdef['clips']]
                    for c in clips[:1]:
                        speed = tdef.get('speed') or 1.0
                        length = (c.get('stop', 0) - c.get('start', 0))
                        moves = clip_moves(pf, a, c, M, crc_to_path)
                        L['actions'].append(dict(animator=a['path'], controller=a.get('name'), trigger=trig, state=tdef['state'],
                                                 clip=c['name'], clip_s=round(length, 4), speed=speed,
                                                 played_s=round(length / abs(speed), 4) if speed else None, moves=moves))
            rec['listeners'].append(L)
        out.append(rec)
    return out


def palette(ld, ch, events):
    segs = []
    if ld['colors']:
        for c in ld['colors']:
            t0 = c['secondsStart'] if c['secondsStart'] >= 0 else c['start'] * C.HALF / C.SPEED
            t1 = c['secondsEnd'] if c['secondsEnd'] >= 0 else (c['end'] + 1) * C.HALF / C.SPEED
            segs.append(dict(source='colors', start_hm=c['start'], end_hm=c['end'], t0=round(t0, 3), t1=round(t1, 3),
                             main=C.rnd(c['main'][:3]), fog=C.rnd(c['fog'][:3]), glow=C.rnd(c['glow'][:3]),
                             enemy=C.rnd(c['enemy'][:3]) if c['useEnemyColor'] else None, lerpTime=c['lerpTime']))
    else:
        for s in ld['sectionData']:
            def rgb(pfx):
                return C.rnd(list(C.hsv_rgb(s[pfx + 'Hue'], s[pfx + 'Saturation'], s[pfx + 'Value'])))
            segs.append(dict(source='sections', start_hm=s['start'], end_hm=s['end'], t0=round(s['start'] * C.HALF / C.SPEED, 3),
                             t1=round((s['end'] + 1) * C.HALF / C.SPEED, 3), main=rgb('color'), fog=rgb('fog'), glow=rgb('glow'),
                             enemy=rgb('enemy') if s.get('_customEnemyColor') else None,
                             customColors=bool(s.get('_customColors')), lerpTime=None))
    for g in segs:
        for k in ('main', 'fog', 'glow', 'enemy'):
            if g[k] is not None:
                h, s, v = C.rgb_hsv(*g[k])
                g[k + '_hsv'] = [round(h * 360, 1), round(s, 3), round(v, 3)]
    # a change = consecutive segments whose main or fog colour differs
    changes = []
    for a, b in zip(segs, segs[1:]):
        dm = max(abs(x - y) for x, y in zip(a['main'] + a['fog'] + a['glow'], b['main'] + b['fog'] + b['glow']))
        if dm > 0.02:
            dh = min(abs(a['main_hsv'][0] - b['main_hsv'][0]), 360 - abs(a['main_hsv'][0] - b['main_hsv'][0]))
            changes.append(dict(t=b['t0'], beat=round(beat_at(ch, b['t0']), 3), main_hue_shift_deg=round(dh, 1), max_channel_delta=round(dm, 3)))
    colour_events = [e for e in events if e['text'] and 'colo' in e['text'].lower()]
    return dict(source='colors' if ld['colors'] else 'sections', segments=segs, changes=changes,
                colour_named_events=colour_events,
                note='colors: LevelData colour shift points (start/end in 0.5 m units, -1 seconds = position-timed); '
                     'sections: no shift points in this level; the per-section editor colours (HSV) are given. That the game '
                     'uses the section colours when the shift list is empty is inferred (the developer export of The Fall '
                     'carries 12 colour sections = its 12 world sections), not read from code.')


def main(scenes):
    global PREFABS
    PREFABS = json.load(open(C.OUT / 'prefabs.json'))
    for scene in scenes:
        d = C.level_dir(scene)
        ld = json.load(open(d / 'leveldata.json'))
        gp = json.load(open(d / 'geoset_props.json'))
        ch = chart(scene)
        events = koreo_events(ch)
        for e in events:
            e['beat'] = round(beat_at(ch, e['t']), 3)
        props = instances(ld, gp)
        C.dump(dict(scene=scene, frame='metres, level frame = chart frame (player z = 3 t)', props=props), d / 'props.json')
        sp = setpieces(scene, props, events, ch)
        # pairing firings with listeners: equal counts -> in order of z (inferred, flagged); else left unpaired
        by_ev = {}
        for rec in sp:
            for L in rec['listeners']:
                by_ev.setdefault(L['event'], []).append((rec['pos'][2], rec['prop'], L))
        for ev, lst in by_ev.items():
            fires = lst[0][2]['fires']
            lst.sort(key=lambda x: (x[0], x[1]))
            if len(lst) == len(fires) and len(lst) > 1:
                for (z, pid, L), f in zip(lst, fires):
                    L['paired_fire'] = dict(f, how='inferred: equal number of listeners and firings, paired in order of z')
            elif len(lst) == 1 and len(fires) >= 1:
                lst[0][2]['paired_fire'] = dict(fires[0], how='single listener: first firing (a listener may respond to every firing; not read)')
        C.dump(dict(scene=scene, setpieces=sp, ambient=ambient(props)), d / 'setpieces.json')
        pal = palette(ld, ch, events)
        C.dump(dict(scene=scene, **pal), d / 'palette.json')
        gpm = ch.get('gameplayProps', {}).get('markers', [])
        secs = []
        for s in ld['sectionData']:
            keep = {k: v for k, v in s.items() if not k.endswith(('Hue', 'Saturation', 'Value')) and k not in ('debris',)}
            keep['t0'] = round(s['start'] * C.HALF / C.SPEED, 3); keep['t1'] = round((s['end'] + 1) * C.HALF / C.SPEED, 3)
            keep['z0_m'] = s['start'] * C.HALF; keep['z1_m'] = (s['end'] + 1) * C.HALF
            secs.append(keep)
        vols = [dict(centre_m=[v[0] * C.HALF, v[1] * C.HALF, v[2] * C.HALF], min_m=[v[3] * C.HALF, v[4] * C.HALF, v[5] * C.HALF],
                     max_m=[v[6] * C.HALF, v[7] * C.HALF, v[8] * C.HALF], word9=v[9]) for v in ld['volumes']]
        C.dump(dict(scene=scene, koreography=events, gameplayProps=gpm, sections=secs, volumes=vols,
                    obstacleSet=ch['meta'].get('obstacleSet'), materialPropertiesSet=ch['meta'].get('materialPropertiesSet'),
                    enemySet=ch['meta'].get('enemySet')), d / 'markers.json')
        print(scene, 'props', len(props), 'setpieces', len(sp), 'fired', sum(1 for s in sp for l in s['listeners'] if l['fires']),
              'palette', pal['source'], len(pal['segments']), 'changes', len(pal['changes']), flush=True)


if __name__ == '__main__':
    main(sys.argv[1:] or C.LEVELS)
