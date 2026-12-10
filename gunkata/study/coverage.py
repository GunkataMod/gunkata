"""Write COVERAGE.md in the study folder: for each level and six kinds of data, what was read (full, partial, none)."""
import collections, json

import numpy as np

from . import common as C


def main(scenes=None):
    OS = {s['name']: s for s in json.load(open(C.OUT / 'obstacle_sets.json'))}
    SLOT = {'Sidestep': 0, 'LimboTall': 2, 'LimboShort': 4, 'Wall': 6, 'TunnelTall': 8, 'TunnelShort': 10}
    rows = ['| level | 1 world triangles | 2 static props | 3 moving props / set pieces | 4 obstacles | 5 colour | 6 design intent |', '|---|---|---|---|---|---|---|']
    for L in (scenes or C.LEVELS):
        d = C.OUT / 'levels' / L
        w = np.load(d / 'world.npz')
        ntri = len(w['vis0_t']) + len(w['vis1_t'])
        props = json.load(open(d / 'props.json'))['props']
        st = [p for p in props if p['source'] not in ('simpleDynamic', 'dynamicCulling')]
        nom = [p for p in st if not p['aabb']]
        c2 = 'none in data (level has no placed props)' if not st else ('full' if not nom else f'partial: {len(st)-len(nom)}/{len(st)} with meshes; no mesh: ' + ', '.join(f'{k} x{v}' for k, v in collections.Counter(p["prefab"] for p in nom).most_common(2)))
        sp = json.load(open(d / 'setpieces.json'))
        S = [s for s in sp['setpieces'] if s['kind'] == 'animated']
        dyn = [p for p in props if p['source'] in ('simpleDynamic', 'dynamicCulling') or p['animated']]
        unres = sum(1 for s in S if not any(l['actions'] for l in s['listeners']))
        unfired = sum(1 for s in S if not any(l['fires'] for l in s['listeners']))
        if not dyn and not sp['setpieces']:
            c3 = 'none in data (no animated or event-driven props)'
        else:
            bits = [f'{len(S)} event-driven animated, {len(sp["ambient"])} looping']
            if unres: bits.append(f'{unres} trigger->clip not resolved')
            if unfired: bits.append(f'{unfired} event never fired in Hard')
            other = sum(1 for s in sp['setpieces'] if s['kind'] in ('effect', 'other'))
            if other: bits.append(f'{other} effect/script-driven (motion not in data)')
            c3 = ('full: ' if not (unres or unfired or other) else 'partial: ') + '; '.join(bits)
        ch = json.load(open(C.CHARTS / f'{L}_Hard.json'))
        used = collections.Counter(o['type'] for b in ch['beats'] for o in b.get('obstacles', []))
        used.update(o.get('type') for b in ch['beats'] for o in b.get('dynamicObstacles', []))
        oset = ch['meta']['obstacleSet']; s = OS.get(oset)
        miss = [t for t in used if t in SLOT and not (s and s['slots'][SLOT[t]] and s['slots'][SLOT[t]].get('parts'))]
        c4 = f'{oset}: ' + ('full' if not miss else 'partial: no model for ' + ', '.join(miss)) + (' (no obstacles in chart)' if not used else '')
        pal = json.load(open(d / 'palette.json'))
        c5 = f'full: {len(pal["segments"])} colour shift points' if pal['source'] == 'colors' else f'partial: {len(pal["segments"])} section colours (HSV read; use by game inferred)'
        mk = json.load(open(d / 'markers.json'))
        ntext = sum(1 for e in mk['koreography'] if e['text'] and e['track'] != 'Beat')
        c6 = f'full: {len(mk["sections"])} sections, {ntext} named events, {len(mk["volumes"])} volumes (purpose unnamed)'
        rows.append(f'| {L} | full: {ntri} tris | {c2} | {c3} | {c4} | {c5} | {c6} |')
    open(C.OUT / 'COVERAGE.md', 'w').write('# Coverage: %d built-in levels (Hard)' % len(scenes or C.LEVELS) + ' x six kinds of data\n\n'
     'full = everything of that kind the file holds was read; partial = some of it could not be read (reason given); none = the level holds none.\n'
     'Common reasons: (2) a prop whose MeshFilter is empty in the shipped data (path id 0) or a particle-only effect; '
     '(3) a listener that drives something other than an Animator (particles, sound, script methods such as SetActive), a trigger whose '
     'controller transition is absent, or an event that never fires in the Hard chart; looping props are listed with their default clip; '
     'decorator cubes (world.npz cubes) bob by moveScale/phase with a formula that is not data; '
     '(4) Spooky set\'s sidestep prefab (PF_RisingPillarVerticalSlow) has empty MeshFilters; '
     '(5) levels without colour shift points: the section HSV is read exactly, that the game paints with it is inferred; '
     '(6) volumes are read exactly but nothing in the data says what they are for.\n\n' + '\n'.join(rows) + '\n')
    print('\n'.join(rows[:6]))
