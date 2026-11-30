#!/usr/bin/env python3
"""A stand-in for the app's share helper: the real tools/share_level.py, with one thing faked.

The helper inside the app is that file frozen with numpy and Pillow, and its `pack` draws preview frames
with tools/preview_scene.py. The test levels are too bare for that renderer, so after a real `pack` this
puts a plain PNG in as the preview when FAKE_SHARE_PREVIEW names one. Everything else, `validate --strict`
included, is the real tool.
"""
import json
import os
from pathlib import Path
import runpy
import shutil
import sys

tool = Path(__file__).resolve().parents[3] / 'tools' / 'share_level.py'
args = sys.argv[1:]
preview = os.environ.get('FAKE_SHARE_PREVIEW')
if args and args[0] == 'pack':
    args.insert(1, '--no-previews') if '--no-previews' not in args else None
    sys.argv = [str(tool), *args]
    module = runpy.run_path(str(tool), run_name='share_level')
    import contextlib
    import io
    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        status = module['main'](args)
    line = captured.getvalue().strip().splitlines()[-1] if captured.getvalue().strip() else '{}'
    result = json.loads(line)
    if status == 0 and preview:
        folder = Path(result['folder'])
        shutil.copy(preview, folder / 'preview-1.png')
        manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
        manifest['files']['previews'] = ['preview-1.png']
        (folder / 'manifest.json').write_bytes((json.dumps(manifest, indent=1) + '\n').encode('utf-8'))
        result['previews'] = 1
    print(json.dumps(result))
    sys.exit(status)
sys.argv = [str(tool), *args]
runpy.run_path(str(tool), run_name='__main__')
