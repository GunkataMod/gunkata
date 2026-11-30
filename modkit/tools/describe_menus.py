#!/usr/bin/env python3
"""describe_menus.py - write the `menus_on_top` section of a build description from the original game data
(developer tool; never part of a build).

    python modkit/tools/describe_menus.py ORIGINAL --work DIR [--platform ID] [--write]

ORIGINAL is the original Quest 1.6.0.2 OBB, or for --platform steam-windows-1.6.0.3 the Steam game folder; both are
only read. The section's inputs are names, kept in the description by hand with their evidence: the rigs the game
may use on that build (`possible_rigs`), the menu canvases (`canvases`), the layer and the URP camera data script.
From those names this tool finds, by path and class, every camera of every possible rig, decides for each rig
whether it can draw the menu layer after the patch (`overlay`), draws it already (`draws`) or cannot (`cannot`),
lists every GameObject under each canvas that moves to the layer or keeps its own (button triggers: a Collider or a
Rigidbody), and says whether the feature applies. It prints that, and with --write puts it into the description
module (kit/platforms/<build>.py). The build derives the same thing again from the player's file and stops when it
differs from the description (kit/pw_menus.py).
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(os.path.dirname(HERE), 'kit')
sys.path.insert(0, KIT)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('original'); ap.add_argument('--work', required=True)
    ap.add_argument('--platform', default='quest-1.6.0.2')
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()
    import platforms
    build = platforms.select(a.platform)
    import pw_modkit as K
    import pw_menus as M
    section = build.doc.get('menus_on_top')
    if not section:
        raise SystemExit('the description of %s has no menus_on_top section: write its inputs first (see kit/pw_menus.py)' % build.id)
    if K.CONTAINER == 'loose-files':
        K.loose_originals(os.path.abspath(a.original))
        files = K.LooseData(os.path.abspath(a.original)).files
    else:
        assert K.sha256(a.original) == build.container('sha256'), 'not the original game file of %s' % build.id
        import UnityPy
        data = K.extract_data(a.original, os.path.join(os.path.abspath(a.work), 'orig', 'data.unity3d'))
        assert K.sha256(data) == K.DATA_SHA256
        files = list(UnityPy.load(data).files.values())[0].files
    found = M.describe(files, section)
    for name in section['possible_rigs']:
        r = found['rigs'][name]
        print('%-24s %-8s %s' % (name, r['verdict'], r['why']))
        for c in r['cameras']:
            print('    %-48s camera %-6d %-7s %s mask 0x%08x %s stack %s clear depth %d' % (
                c['path'], c['camera'], 'Base' if c['type'] == 0 else 'Overlay', 'on ' if c['active'] and c['enabled'] else 'off',
                c['mask'], 'active' if c['active'] else 'inactive', c['stack'], c['clear_depth']))
    for c in found['menu_objects']:
        print('%s: %d GameObjects move, %d keep their layer (button triggers)' % (c['path'], len(c['moved']), len(c['kept'])))
    print('applies:', found['applies'], '-', found['why'])
    same = M.found_of(section) == found
    print('the description %s' % ('already says this' if same else 'differs from this'))
    if a.write and not same:
        new = dict(section); new.update(found)
        path = os.path.join(KIT, 'platforms', build.id.replace('-', '_').replace('.', '_') + '.py')
        text = open(path, encoding='utf-8').read()
        line = ' "menus_on_top": %s,\n' % json.dumps(new, separators=(', ', ': '))
        text, n = re.subn(r'(?m)^ "menus_on_top": .*,\n', lambda _: line, text)
        assert n == 1, 'one menus_on_top line expected in %s' % path
        open(path, 'w', encoding='utf-8').write(text)
        print('written to', path)


if __name__ == '__main__':
    main()
