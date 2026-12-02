"""Build a level with a pilot chart in place of its own, to a separate ZIP, so old and new can be played back to back.

    python3 tools/build_pilot.py genesis "local-scenes/Genesis - Hotel After Hours (pilot).zip" \
        --audio local-scenes/genesis.48k.wav --accents local-scenes/genesis.accents.json [--overwrite] [--stock]

A pilot chart is `pilot_chart(duration)` in `gunkata/levels/KEY_pilot_chart.py`. It replaces the level's chart
function (`KEY_chart`, wherever the level's modules hold it) for this build only: the world, its set pieces and
everything they read from the chart are the level's own, so the pilot must keep the chart's staging hooks (the
lifts, doors and skylights a level's world reads from its chart). The registered level and its tests are untouched.
The title is the level's own with " (pilot)" added unless --title is given. Every other option goes to
`python3 -m gunkata cinematic`.
"""
import argparse
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def install_pilot(key):
    """Swap the level's chart function for the pilot's in every loaded gunkata module. Returns the modules patched."""
    from gunkata import scenes, levels
    levels.install()
    pilot = importlib.import_module(f'gunkata.levels.{key}_pilot_chart').pilot_chart
    name = f'{key}_chart'
    patched = []
    for module_name, module in list(sys.modules.items()):
        if module_name.startswith('gunkata') and not module_name.endswith('_pilot_chart') \
                and callable(getattr(module, name, None)):
            setattr(module, name, pilot)
            patched.append(module_name)
    if not patched:
        raise SystemExit(f'No module holds {name}: the level {key} keeps its chart elsewhere.')
    return patched, scenes.SONGS[key][0]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('key')
    ap.add_argument('output')
    ap.add_argument('--title')
    args, rest = ap.parse_known_args(argv)
    # Load the level's modules first, so the chart function is found where its builder looks it up.
    importlib.import_module('gunkata.scenes')
    try:
        importlib.import_module(f'gunkata.levels.{args.key}')
    except ModuleNotFoundError:
        pass                                    # an example level: its chart lives in gunkata/scenes.py
    patched, title = install_pilot(args.key)
    print(f'pilot chart for {args.key} in: {", ".join(sorted(patched))}')
    from gunkata.__main__ import main as gunkata_main
    return gunkata_main(['cinematic', args.output, '--track', args.key, '--title', args.title or f'{title} (pilot)'] + rest)


if __name__ == '__main__':
    sys.exit(main())
