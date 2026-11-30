#!/usr/bin/env python3
"""Put two reports of tools/probe_game.py side by side: the Quest build the mod kit is written for, and another.

    python3 tools/compare_probe.py docs/platforms/quest-1.6.0.2.probe.json other.json
    python3 tools/compare_probe.py quest.json other.json --json verdict.json --draft draft-description.json

It prints what matches by name, class, size and content hash and what differs, and ends with one verdict per
feature of the kit:

    likely works as is     every object was found again and has the same shape; only ids change
    needs new offsets      everything was found, but a structure the kit parses by hand has another size
    needs investigation    something is missing, or several objects fit a name and none stands out

A verdict is desktop evidence. It says the data has the shape the kit expects; it does not say the game runs.

`--draft FILE` writes a build description for the other build (modkit/kit/platforms/), filled with every id
that could be identified and null for the rest. It needs the repository (the kit's own description of the
reference build). Standard library only; reads the two reports and nothing else.
"""
import argparse
import copy
import json
import os
import sys

FEATURES = ('obstacles', 'materials', 'enemy_packs', 'fx', 'sound', 'gun')
TITLES = {'obstacles': 'Obstacles (set "Hidden")', 'materials': 'Prop materials (Flat, Paint)', 'enemy_packs': 'Enemy packs (Marines, Programs, any pack)',
          'fx': 'Effects (projectiles, muzzle flashes, deaths)', 'sound': 'Sound (bolter shot in the Wwise bank)', 'gun': 'Gun (boltgun mesh, gun-case entry)'}
OK, OFFSETS, LOOK = 'likely works as is', 'needs new offsets', 'needs investigation'
ORDER = {OK: 0, OFFSETS: 1, LOOK: 2}


def kit_description(build_id):
    kit = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'modkit', 'kit')
    if kit not in sys.path:
        sys.path.insert(0, kit)
    try:
        import platforms
        return platforms.load(build_id)
    except Exception:                                 # noqa: BLE001 - the comparison works without the kit, less exactly
        return None


def reference_match(symbol, entry, build):
    """The one object of the reference report that the kit means by `symbol`."""
    matches = entry.get('matches', [])
    if build is not None and symbol in build.objects:
        want = (build.file(build.objects[symbol]['file']), build.objects[symbol]['path_id'])
        for match in matches:
            if (match['file'], match['path_id']) == want:
                return match
        return None
    return matches[0] if len(matches) == 1 else None


def shape(match):
    """What two objects must share to be 'the same shape': size, script class, mesh counts, prefab contents."""
    return (match.get('bytes'), json.dumps(match.get('mesh'), sort_keys=True), json.dumps(tree_kinds(match), sort_keys=True))


def tree_kinds(match):
    """Prefab contents with script classes reduced to sizes: one report may know class names and the other only ids."""
    kinds = (match.get('tree') or {}).get('kinds')
    if kinds is None:
        return None
    out = {}
    for kind, n in kinds.items():
        key = 'script@' + kind.rsplit('@', 1)[1] if '@' in kind else kind
        out[key] = out.get(key, 0) + n
    return out


def loose_shape(match):
    return ((match.get('script') or {}).get('class'), json.dumps(match.get('mesh'), sort_keys=True), match.get('on'))


def compare_object(symbol, ref, other):
    """-> dict(status, pick, note). status: same_content | same_shape | different_size | ambiguous | missing | no_reference"""
    cands = other.get('matches', [])
    if ref is None and (other.get('via') or {}).get('shaders'):
        shaders = other['via']['shaders']
        if len(shaders) == 1:
            return {'status': 'no_reference', 'pick': {'file': shaders[0]['file'], 'path_id': shaders[0]['path_id'], 'bytes': None},
                    'note': 'the shader of %s: "%s"' % (other['via']['material'], shaders[0].get('name'))}
    if ref is None and not cands:
        return {'status': 'missing', 'pick': None, 'note': 'nothing of this class and name, here or in the reference'}
    if ref is None:
        return {'status': 'no_reference', 'pick': cands[0] if len(cands) == 1 else None,
                'note': 'not in the reference container (the scripts file is in the Quest APK); %d found here' % other.get('found', 0)}
    if not cands:
        return {'status': 'missing', 'pick': None, 'note': 'nothing of this class and name'}
    same = [c for c in cands if c.get('sha256') == ref.get('sha256')]
    if len(same) == 1:
        return {'status': 'same_content', 'pick': same[0], 'note': 'same bytes (sha256)'}
    shaped = [c for c in cands if shape(c) == shape(ref)]
    if len(shaped) == 1:
        return {'status': 'same_shape', 'pick': shaped[0], 'note': 'same size%s' % (', same prefab contents' if ref.get('tree') else '')}
    twin = [c for c in cands if c.get('same_id_as_reference') and c.get('file') == ref.get('file')]
    if twin and shape(twin[0]) == shape(ref):
        return {'status': 'same_shape', 'pick': twin[0], 'note': 'same size, and the same id as in the reference (%d objects share the name)' % other.get('found', len(cands))}
    if len(cands) == 1:
        c = cands[0]
        what = []
        if c.get('bytes') != ref.get('bytes'):
            what.append('%s bytes, reference %s' % (c.get('bytes'), ref.get('bytes')))
        if tree_kinds(c) != tree_kinds(ref):
            what.append('prefab contents differ (%s objects, reference %s)' % ((c.get('tree') or {}).get('objects'), (ref.get('tree') or {}).get('objects')))
        if c.get('mesh') != ref.get('mesh'):
            what.append('mesh %s, reference %s' % (c.get('mesh'), ref.get('mesh')))
        return {'status': 'different_size', 'pick': c, 'note': '; '.join(what) or 'differs'}
    return {'status': 'ambiguous', 'pick': None, 'cands': shaped or cands,
            'note': '%d objects fit the name, %d of them with the reference shape' % (other.get('found', len(cands)), len(shaped))}


def histogram(entry):
    total = {}
    for found in entry.get('found', []):
        for sizes in found.get('instances', {}).values():
            for size, n in sizes.items():
                total[int(size)] = total.get(int(size), 0) + n
    return dict(sorted(total.items()))


def compare_script(ref, other):
    a, b = histogram(ref), histogram(other)
    if not other.get('found'):
        return 'missing', 'no script class of this name'
    if len(other['found']) > 1:
        return 'ambiguous', '%d script classes have this name' % len(other['found'])
    if not a:
        return 'no_reference', 'sizes here: %s' % b
    if a == b:
        return 'same', 'same sizes and counts %s' % a
    if set(a) == set(b):
        return 'same_sizes', 'same sizes, other counts: %s, reference %s' % (b, a)
    kit = set(ref.get('kit_sizes') or [])
    if kit and kit <= set(b):
        return 'same_sizes', 'every size the kit parses is present; sizes %s, reference %s' % (sorted(b), sorted(a))
    return 'different', 'sizes %s, reference %s' % (sorted(b), sorted(a))


def compare_bank(ref_banks, other_banks):
    def pick(banks):
        for path, facts in banks.items():
            if path.endswith('Global.bnk'):
                return path, facts
        return None, None
    rp, r = pick(ref_banks or {})
    op, o = pick(other_banks or {})
    lines, verdict = [], OK
    if not o:
        return LOOK, ['no Global.bnk found'], None
    lines.append('bank: %s (%d bytes), reference %d bytes; sha256 %s' % (op, o['bytes'], r['bytes'], 'equal' if o['sha256'] == r['sha256'] else 'differs'))
    if o.get('bank_version') != r.get('bank_version'):
        verdict = LOOK
    lines.append('bank version %s, reference %s; HIRC objects %s / %s; media in bank %s / %s'
                 % (o.get('bank_version'), r.get('bank_version'), o.get('hirc_objects'), r.get('hirc_objects'), o.get('media'), r.get('media')))
    lines.append('HIRC object kinds %s' % ('equal' if o.get('hirc_types') == r.get('hirc_types') else 'differ: %s, reference %s' % (o.get('hirc_types'), r.get('hirc_types'))))
    rk, ok = r.get('kit_ids') or {}, o.get('kit_ids') or {}
    nodes = [('event', a, b) for a, b in zip(rk.get('pistol_events', []), ok.get('pistol_events', []))]
    nodes += [('switch', rk.get('pistol_switch'), ok.get('pistol_switch')), ('SFX_01 root', rk.get('sfx01_root'), ok.get('sfx01_root'))]
    for label, a, b in nodes:
        if not b or not b.get('present'):
            verdict = LOOK
            lines.append('%s %s: MISSING' % (label, a and a.get('id')))
        elif (a.get('type'), a.get('bytes')) != (b.get('type'), b.get('bytes')):
            verdict = max(verdict, OFFSETS, key=ORDER.get)
            lines.append('%s %s: present, %s bytes (reference %s)' % (label, a['id'], b.get('bytes'), a.get('bytes')))
        else:
            lines.append('%s %s: present, same kind and size' % (label, a['id']))
    for layer, ids in (rk.get('bolter_layers') or {}).items():
        here = (ok.get('bolter_layers') or {}).get(layer, [])
        present = sum(1 for x in here if x.get('in_bank'))
        same = sum(1 for x, y in zip(ids, here) if x.get('bytes') == y.get('bytes') and y.get('in_bank'))
        lines.append('pistol layer "%s": %d of %d stock samples in the bank, %d the same size (reference: %d in the bank)'
                     % (layer, present, len(ids), same, sum(1 for x in ids if x.get('in_bank'))))
        if present != sum(1 for x in ids if x.get('in_bank')):
            verdict = LOOK
    return verdict, lines, op


def compare(ref, other, build=None):
    out = {'reference': ref.get('game', {}), 'other': other.get('game', {}), 'objects': {}, 'scripts': {}, 'features': {}, 'general': []}
    g, h = ref.get('game', {}), other.get('game', {})
    for label, key in (('game version', 'version'), ('Unity version', 'unity_version')):
        out['general'].append((label, g.get(key), h.get(key), g.get(key) == h.get(key)))
    out['general'].append(('scripting backend', (g.get('scripting_backend') or {}).get('kind'), (h.get('scripting_backend') or {}).get('kind'),
                           (g.get('scripting_backend') or {}).get('kind') == (h.get('scripting_backend') or {}).get('kind')))
    out['general'].append(('data layout', ref.get('data_layout'), other.get('data_layout'), ref.get('data_layout') == other.get('data_layout')))
    out['general'].append(('type trees in the data', g.get('type_trees'), h.get('type_trees'), g.get('type_trees') == h.get('type_trees')))
    out['general'].append(('script class names readable', (ref.get('script_names') or {}).get('from'), (other.get('script_names') or {}).get('from'), True))
    out['files'] = {}
    for name, facts in (ref.get('serialized') or {}).items():
        here = (other.get('serialized') or {}).get(name)
        out['files'][name] = None if here is None else {
            'objects': (facts['objects'], here['objects']), 'classes_equal': facts['classes'] == here['classes'],
            'class_differences': {c: (facts['classes'].get(c, 0), here['classes'].get(c, 0))
                                  for c in sorted(set(facts['classes']) | set(here['classes'])) if facts['classes'].get(c, 0) != here['classes'].get(c, 0)}}
    for symbol, entry in (ref.get('objects') or {}).items():
        o = (other.get('objects') or {}).get(symbol, {'matches': [], 'found': 0})
        res = compare_object(symbol, reference_match(symbol, entry, build), o)
        res['features'] = entry.get('features', [])
        res['want'] = entry.get('want')
        out['objects'][symbol] = res
    for cls, entry in (ref.get('scripts') or {}).items():
        status, note = compare_script(entry, (other.get('scripts') or {}).get(cls, {}))
        out['scripts'][cls] = {'status': status, 'note': note}
    # a script-reference object only has to name its class: any instance does when the class itself was found once
    for symbol, res in out['objects'].items():
        want = res.get('want') or {}
        if res['status'] == 'ambiguous' and want.get('script') and out['scripts'].get(want['script'], {}).get('status') in ('same', 'same_sizes'):
            if symbol.startswith('script_ref.'):
                res['status'], res['pick'] = 'same_shape', res['cands'][0]
                res['note'] = 'stands for its script class only; the class was found with the same sizes, so any instance serves (%s)' % res['note']
    used = {}
    for symbol, res in out['objects'].items():
        script = (res.get('want') or {}).get('script')
        for feature in res['features']:
            used.setdefault(feature, set())
            if script:
                used[feature].add(script)
    for feature in FEATURES:
        symbols = [s for s, r in out['objects'].items() if feature in r['features']]
        counts = {}
        for s in symbols:
            counts[out['objects'][s]['status']] = counts.get(out['objects'][s]['status'], 0) + 1
        verdict, why = OK, []
        bad = [s for s in symbols if out['objects'][s]['status'] in ('missing', 'ambiguous')]
        sized = [s for s in symbols if out['objects'][s]['status'] == 'different_size']
        scripts_bad = [c for c in sorted(used.get(feature, ())) if out['scripts'].get(c, {}).get('status') in ('different', 'missing', 'ambiguous')]
        if sized or scripts_bad:
            verdict = OFFSETS
            why += ['%s: %s' % (s, out['objects'][s]['note']) for s in sized] + ['script %s: %s' % (c, out['scripts'][c]['note']) for c in scripts_bad]
        if bad:
            verdict = LOOK
            why += ['%s: %s' % (s, out['objects'][s]['note']) for s in bad]
        entry = {'verdict': verdict, 'objects': len(symbols), 'counts': counts, 'why': why}
        if feature == 'sound':
            bank_verdict, lines, path = compare_bank(ref.get('sound_banks'), other.get('sound_banks'))
            entry['bank'] = lines
            entry['bank_path'] = path
            entry['verdict'] = max(verdict, bank_verdict, key=ORDER.get)
        out['features'][feature] = entry
    seq = [c for c in (ref.get('scripts') or {}) if c == 'SequenceDatabase' or c.startswith('EnemyAction') or c == 'EnemySequence']
    states = {c: out['scripts'][c]['status'] for c in seq}
    out['sequences'] = {'classes': len(seq), 'same': sum(1 for v in states.values() if v == 'same'),
                        'verdict': OK if all(v in ('same', 'same_sizes', 'no_reference') for v in states.values()) and seq else LOOK,
                        'differences': {c: out['scripts'][c]['note'] for c, v in states.items() if v != 'same'}}
    return out


def render(result, ref_name, other_name):
    lines = ['Comparison of two probe reports', '  reference: %s' % ref_name, '  other:     %s' % other_name, '']
    lines.append('GENERAL')
    for label, a, b, same in result['general']:
        lines.append('  %-30s %-22s | %-22s %s' % (label, a, b, '' if same else '<-- differs'))
    lines += ['', 'DATA FILES (objects: reference / other)']
    for name, facts in result['files'].items():
        if facts is None:
            lines.append('  %-24s not in the other build' % name)
        else:
            lines.append('  %-24s %6d / %-6d %s' % (name, facts['objects'][0], facts['objects'][1],
                                                 'same count of every class' if facts['classes_equal'] else 'class counts differ: %s' % facts['class_differences']))
    lines += ['', 'OBJECTS THE KIT DEPENDS ON']
    by_status = {}
    for symbol, res in result['objects'].items():
        by_status.setdefault(res['status'], []).append(symbol)
    names = {'same_content': 'same bytes (sha256 equal)', 'same_shape': 'found, same size and shape (ids inside differ)',
             'different_size': 'found once, different size', 'ambiguous': 'several fit the name', 'missing': 'MISSING',
             'no_reference': 'not in the reference container'}
    for status in ('same_content', 'same_shape', 'different_size', 'ambiguous', 'missing', 'no_reference'):
        symbols = by_status.get(status, [])
        lines.append('  %-48s %d' % (names[status], len(symbols)))
        if status not in ('same_content', 'same_shape'):
            for symbol in symbols:
                lines.append('      %-44s %s' % (symbol, result['objects'][symbol]['note']))
    lines += ['', 'SCRIPT CLASSES (hand-parsed layouts are compared by serialized size)']
    counts = {}
    for cls, res in result['scripts'].items():
        counts[res['status']] = counts.get(res['status'], 0) + 1
    lines.append('  ' + ', '.join('%s: %d' % kv for kv in sorted(counts.items())))
    for cls, res in result['scripts'].items():
        if res['status'] not in ('same',):
            lines.append('      %-36s %-12s %s' % (cls, res['status'], res['note']))
    lines += ['', 'ENEMY SEQUENCES', '  %d of %d script classes have the same sizes and counts: %s'
              % (result['sequences']['same'], result['sequences']['classes'], result['sequences']['verdict'])]
    for cls, note in result['sequences']['differences'].items():
        lines.append('      %-36s %s' % (cls, note))
    lines += ['', 'SOUND BANK']
    lines += ['  ' + line for line in result['features']['sound'].get('bank', [])]
    lines += ['', 'VERDICT PER KIT FEATURE (desktop evidence: shape of the data, not a played game)']
    for feature in FEATURES:
        entry = result['features'][feature]
        lines.append('  %-46s %s' % (TITLES[feature], entry['verdict'].upper()))
        lines.append('      %d objects: %s' % (entry['objects'], ', '.join('%s %d' % kv for kv in sorted(entry['counts'].items())) or '-'))
        for why in entry['why'][:12]:
            lines.append('      - ' + why)
    return '\n'.join(lines) + '\n'


def draft_description(result, ref, other, build, build_id):
    """A build description for the other build: the reference description with every id replaced by the object
    identified here (null when it was not), the files that hold them, and their hashes."""
    doc = copy.deepcopy(build.doc)
    game = other.get('game', {})
    doc.update(id=build_id, status='draft', platform='steam' if 'windows' in str(game.get('platform')) else str(game.get('platform')),
               os='windows' if 'windows' in str(game.get('platform')) else 'unknown',
               note='DRAFT written by tools/compare_probe.py from a probe report. Ids were found by class and name; layouts are copied '
                    'from %s and hold only where the comparison says the sizes are the same.' % build.id)
    doc['game'] = {'name': 'Pistol Whip', 'version': game.get('version'), 'unity': game.get('unity_version'),
                   'scripting_backend': (game.get('scripting_backend') or {}).get('kind'),
                   'steam_appid': (other.get('steam') or {}).get('appid'), 'steam_buildid': (other.get('steam') or {}).get('buildid')}
    key_of = {name: key for key, name in build.files.items()}
    files_used, unresolved = set(), []
    for symbol, e in doc['objects'].items():
        res = result['objects'].get(symbol, {})
        pick = res.get('pick')
        if not pick:
            e['path_id'] = None
            e['resolve'] = 'todo'
            e['why'] = res.get('note', 'not compared')
            unresolved.append(symbol)
            continue
        e['file'] = key_of.get(pick['file'], pick['file'])
        e['path_id'] = pick['path_id']
        if 'size' in e or e['class'] != 'GameObject':
            e['size'] = pick.get('bytes')
        if pick.get('script'):
            e['script_id'] = pick['script']['path_id']
        e.pop('why', None)
        files_used.add(pick['file'])
    for cls, s in doc.get('scripts', {}).items():
        found = (other.get('scripts') or {}).get(cls, {}).get('found', [])
        s['script_id'] = found[0]['path_id'] if len(found) == 1 else None
    seq = doc.get('sequences', {})
    seq['scripts'] = {cls: ((other.get('scripts') or {}).get(cls, {}).get('found') or [{}])[0].get('path_id') for cls in seq.get('scripts', {})}
    data_folder = game.get('data_folder') or ''
    hashes = {f['path']: f for f in other.get('files', [])}
    sa1 = build.file('sa1')
    doc['layouts']['stock_top'] = {'file': 'sa1', 'path_id': ((other.get('serialized') or {}).get(sa1) or {}).get('highest_path_id')}
    bank = result['features']['sound'].get('bank_path')
    container = {'type': 'loose-files', 'folder': 'steamapps/common/Pistol Whip', 'data_folder': data_folder, 'files': {}}
    for name in sorted(files_used | {sa1, build.file('lv1')}):
        path = '%s/%s' % (data_folder, name)
        if path in hashes and name != build.file('scripts'):
            container['files'][path] = {'sha256': hashes[path].get('sha256'), 'bytes': hashes[path]['bytes']}
    if bank:
        container['files'][bank] = {'sha256': hashes.get(bank, {}).get('sha256'), 'bytes': hashes.get(bank, {}).get('bytes')}
        container['sound_bank'] = {'path': bank, 'sha256': hashes.get(bank, {}).get('sha256')}
    container['data'] = {'kind': 'loose-serialized-files' if other.get('data_layout') == 'loose files' else 'unityfs-bundle'}
    doc['container'] = container
    doc['custom_levels'] = {'kind': 'zip-folder', 'path': None, 'todo': 'see docs/steam.md'}
    doc['todo'] = ['unresolved objects: %s' % ', '.join(unresolved)] if unresolved else []
    doc['verdicts'] = {feature: result['features'][feature]['verdict'] for feature in FEATURES}
    return doc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('reference', help='The probe report of the build the kit supports (docs/platforms/quest-1.6.0.2.probe.json).')
    parser.add_argument('other', help='The probe report of the other build.')
    parser.add_argument('--json', help='Also write the whole comparison as JSON.')
    parser.add_argument('--draft', help='Write a draft build description for the other build.')
    parser.add_argument('--draft-id', default='steam-windows', help='The id the draft description gets.')
    args = parser.parse_args(argv)
    with open(args.reference, encoding='utf-8') as file:
        ref = json.load(file)
    with open(args.other, encoding='utf-8') as file:
        other = json.load(file)
    for name, report in ((args.reference, ref), (args.other, other)):
        if report.get('tool') != 'gunkata-probe' or not report.get('objects'):
            print('%s is not a probe report with object facts (was UnityPy installed when it was made?).' % name, file=sys.stderr)
            return 2
    build = kit_description(ref.get('targets_from') or 'quest-1.6.0.2')
    result = compare(ref, other, build)
    sys.stdout.write(render(result, os.path.basename(args.reference), os.path.basename(args.other)))
    if args.json:
        with open(args.json, 'w', encoding='utf-8') as file:
            json.dump(result, file, indent=1, default=list)
            file.write('\n')
    if args.draft:
        if build is None:
            print('--draft needs the repository (modkit/kit).', file=sys.stderr)
            return 2
        with open(args.draft, 'w', encoding='utf-8') as file:
            json.dump(draft_description(result, ref, other, build, args.draft_id), file, indent=1)
            file.write('\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
