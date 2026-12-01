#!/usr/bin/env python3
"""reference_builds.py - build every reference build of this kit and record its hash (developer tool; never part of a build).

    python modkit/tools/reference_builds.py ORIGINAL_OBB --work DIR [--steam GAME_FOLDER] [--pack ID=PATH ...]
                                            [--write] [--keep-obb KEY=FOLDER]

Builds, with the kit's command line (`build`, then `verify` for the default), each set of packs that
`reference_builds.by_packs` of modkit/known_builds.json names, and with --steam the default for the Steam build.
The kit's own packs are found by id; any other pack is found in modkit/examples/ by its pack.json id, or given as
--pack ID=PATH (a level's pack, e.g. ringassault.covenant=local-scenes/<level>.packs/ringassault.covenant). A set
whose packs cannot be found is reported and left as it is.

It prints old -> new for each build. With --write it records the results in known_builds.json: the new hashes in
reference_builds (default and by_packs), a `files` entry for the new default (kit_version KIT_VERSION, gun layout
gun-case), and for Steam a `folder_builds` entry. Entries of older kits are kept: they name their kit_version, so
`status` calls those builds older and the app offers the update. --keep-obb KEY=FOLDER keeps the OBB built for the
pack set KEY ("" is the base alone; ids joined by spaces) in FOLDER; every other build is deleted when hashed.

Needs the Python that has the kit's requirements (modkit/requirements.txt); a build takes about a minute and 4 GB.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MODKIT = os.path.dirname(HERE)
CLI = os.path.join(MODKIT, 'gunkata_modkit.py')
KNOWN = os.path.join(MODKIT, 'known_builds.json')
OBB_NAME = 'main.2105.com.cloudheadgames.pistolwhip.obb'
STEAM = 'steam-windows-1.6.0.3'


def run(*args):
    """-> the final JSON line of the command line, which exits 0."""
    done = subprocess.run([sys.executable, CLI, *args], capture_output=True, text=True)
    lines = [line for line in done.stdout.splitlines() if line.startswith('{')]
    result = json.loads(lines[-1]) if lines else {}
    if done.returncode != 0 or not result.get('ok', True) or 'output_sha256' not in result and 'files' not in result and 'verified' not in result:
        raise SystemExit('%s failed (%d): %s\n%s' % (' '.join(args[:1]), done.returncode, result or done.stdout[-2000:], done.stderr[-2000:]))
    return result


def pack_tokens(key, known, extra):
    """-> the --packs tokens of a by_packs key, or None when a pack cannot be found."""
    own = {entry['id']: entry for entry in known['builtin_packs']}
    examples = {}
    for name in sorted(os.listdir(os.path.join(MODKIT, 'examples'))):
        path = os.path.join(MODKIT, 'examples', name, 'pack.json')
        if os.path.isfile(path):
            with open(path, encoding='utf-8') as file: examples[json.load(file)['id']] = os.path.dirname(path)
    tokens = []
    for pack in key.split():
        if pack in own: tokens.append('builtin:' + own[pack]['folder'])
        elif pack in extra: tokens.append(extra[pack])
        elif pack in examples: tokens.append(examples[pack])
        else: return None
    return tokens


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('original'); ap.add_argument('--work', required=True)
    ap.add_argument('--steam', help='a Steam 1.6.0.3 game folder (only read)')
    ap.add_argument('--pack', action='append', default=[], metavar='ID=PATH')
    ap.add_argument('--keep-obb', action='append', default=[], metavar='KEY=FOLDER')
    ap.add_argument('--write', action='store_true', help='record the results in known_builds.json')
    a = ap.parse_args()
    extra = dict(item.split('=', 1) for item in a.pack); keep = dict(item.split('=', 1) for item in a.keep_obb)
    with open(KNOWN, encoding='utf-8') as file: known = json.load(file)
    sys.path.insert(0, MODKIT)
    import gunkata_modkit as cli
    ref = known['reference_builds']; default_key = ' '.join(entry['id'] for entry in known['builtin_packs'])
    work = os.path.abspath(a.work); os.makedirs(work, exist_ok=True); results = {}
    for key in [k for k in ref['by_packs'] if k != 'note']:
        tokens = pack_tokens(key, known, extra)
        if tokens is None:
            print('%-55s skipped: a pack is not found (give it as --pack ID=PATH)' % (repr(key),), flush=True); continue
        out_dir = os.path.join(work, 'out'); shutil.rmtree(out_dir, ignore_errors=True); out = os.path.join(out_dir, OBB_NAME)
        built = run('build', a.original, out, '--work', os.path.join(work, 'work'), '--packs', *tokens)
        if key == default_key:
            verified = run('verify', a.original, out, '--work', os.path.join(work, 'work'), '--packs', *tokens)
            assert verified.get('verified') is True, verified
        results[key] = built['output_sha256']
        print('%-55s %s -> %s%s' % (repr(key), ref['by_packs'][key][:12], results[key][:12], '  (verified)' if key == default_key else ''), flush=True)
        if key in keep:
            os.makedirs(keep[key], exist_ok=True); shutil.move(out, os.path.join(keep[key], OBB_NAME))
            shutil.move(out + '.json', os.path.join(keep[key], OBB_NAME + '.json')) if os.path.exists(out + '.json') else None
        shutil.rmtree(out_dir, ignore_errors=True)
    steam_files = None
    if a.steam:
        out_dir = os.path.join(work, 'steam-out'); shutil.rmtree(out_dir, ignore_errors=True)
        built = run('--platform', STEAM, 'build', a.steam, out_dir, '--work', os.path.join(work, 'work'))
        verified = run('--platform', STEAM, 'verify', a.steam, out_dir, '--work', os.path.join(work, 'work'))
        assert verified.get('verified') is True, verified
        steam_files = {rel: (entry['sha256'] if isinstance(entry, dict) and 'sha256' in entry else entry.get('after', {}).get('sha256') if isinstance(entry, dict) else entry)
                       for rel, entry in built['files'].items()}
        old = [b for b in known['folder_builds'] if b['platform'] == STEAM and b['gun_layout'] == 'gun-case'][:1]
        for rel, digest in sorted(steam_files.items()):
            print('steam %-49s %s -> %s' % (rel.rsplit('/', 1)[-1], (old[0]['files'].get(rel, '?') if old else '?')[:12], digest[:12]), flush=True)
        shutil.rmtree(out_dir, ignore_errors=True)
    if not a.write: return
    names = [gun['name'] for gun in cli.load_kit().import_gun().GUNS]
    gun_names = ', '.join(names[:-1]) + ' and ' + names[-1] if len(names) > 1 else names[0]
    ref['by_packs'].update(results)
    if default_key in results and results[default_key] != ref['default']:
        ref['default'] = results[default_key]
        if not any(entry['sha256'] == ref['default'] for entry in known['files']):
            known['files'].append({'sha256': ref['default'], 'kind': 'patched', 'game_version': cli.GAME_VERSION,
                                   'label': 'Gunkata %s: complete enemy sets and effects, the stock pistol, and the %s '
                                            'in the gun case (desktop-verified, not played)' % (cli.KIT_VERSION, gun_names),
                                   'kit_version': cli.KIT_VERSION, 'gun_layout': 'gun-case', 'packs': default_key.split(), 'status': 'desktop-verified',
                                   'features': list(known['kit_features'])})
    if steam_files and not any(b['platform'] == STEAM and b['files'] == steam_files for b in known['folder_builds']):
        known['folder_builds'].insert(0, {'platform': STEAM, 'label': 'Gunkata %s default for Steam 1.6.0.3: the gun case (desktop-verified, not played)' % cli.KIT_VERSION,
                                          'kit_version': cli.KIT_VERSION, 'gun_layout': 'gun-case', 'packs': default_key.split(),
                                          'status': 'desktop-verified', 'files': steam_files})
    with open(KNOWN, 'w', encoding='utf-8') as file:
        json.dump(known, file, indent=1, ensure_ascii=False); file.write('\n')
    print('recorded in', KNOWN)


if __name__ == '__main__':
    main()
