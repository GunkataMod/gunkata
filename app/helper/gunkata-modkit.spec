# PyInstaller spec for the app's two helpers, in one folder that runs with nothing installed: the mod-kit helper
# (modkit/gunkata_modkit.py with its Python, numpy and UnityPy) and the share helper (tools/share_level.py). Build it with build.sh (macOS, Linux) or build.ps1 (Windows).
import hashlib
import importlib.util
import os
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, '..', '..'))
MODKIT = os.path.join(ROOT, 'modkit')
KIT = os.path.join(MODKIT, 'kit')
BUILD = os.path.join(SPECPATH, 'build')
os.makedirs(BUILD, exist_ok=True)

# The digest of the source this helper is made from; a frozen helper cannot read its own source.
spec = importlib.util.spec_from_file_location('gunkata_modkit', os.path.join(MODKIT, 'gunkata_modkit.py'))
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)
digest_file = os.path.join(BUILD, 'source_digest.txt')
with open(digest_file, 'w', encoding='ascii') as file:
    file.write(tool.source_digest() + '\n')

# Parts of UnityPy the kit never reaches. fmod_toolkit carries FMOD's library, which may not be redistributed.
# (Pillow stays: UnityPy imports it when it loads. The kit writes the gun icons' textures as raw RGBA32 and reads
# them back the same way, so UnityPy's texture export is not needed.)
EXCLUDED = ['fmod_toolkit', 'pyfmodex', 'tkinter', 'unittest', 'pydoc', 'doctest', 'setuptools', 'pkg_resources',
            'numpy.f2py', 'numpy.testing', 'numpy.distutils']

# kit/platforms/: the description of each build of the game (object ids, offsets, hashes) and the code that reads
# it. The kit's modules bind to one when they are imported; every module of the package is named, so that none is
# left out because nothing imports it in a way PyInstaller sees.
PLATFORMS = ['platforms'] + ['platforms.' + name[:-3] for name in sorted(os.listdir(os.path.join(KIT, 'platforms')))
                             if name.endswith('.py') and name != '__init__.py']

analysis = Analysis(
    [os.path.join(MODKIT, 'gunkata_modkit.py')],
    pathex=[KIT],
    datas=[(os.path.join(MODKIT, 'known_builds.json'), '.'), (digest_file, '.'),
           # The kit's own asset packs (Marines, Programs): plain data the build reads. Without them every build is
           # refused with `missing_builtin_packs`.
           (os.path.join(MODKIT, 'packs'), 'packs'),
           # pw_meshpatch.py is loaded from its path, and the kit looks for it and every gun's OBJ (pw_gun.GUNS: the
           # Boltgun, the Magnum, the Blaster, the Laser Sword, the Flintlock, the Revolver) beside its modules. A gun added to the list adds its OBJ here.
           (os.path.join(KIT, 'pw_meshpatch.py'), '.'), (os.path.join(KIT, 'boltgun.obj'), '.'), (os.path.join(KIT, 'magnum.obj'), '.'), (os.path.join(KIT, 'blaster.obj'), '.'), (os.path.join(KIT, 'lasersword.obj'), '.'),
           (os.path.join(KIT, 'boltgun_mk2.obj'), '.'),
           (os.path.join(KIT, 'flintlock.obj'), '.'), (os.path.join(KIT, 'revolver.obj'), '.'),
           # The guns' recorded sounds (gun_sounds.SOUND_FILES: CC0 recordings), read beside the modules too.
           (os.path.join(KIT, 'magnum_shot_cc0.wav'), '.'), (os.path.join(KIT, 'magnum_reload_cc0.wav'), '.'), (os.path.join(KIT, 'boltgun_reload_cc0.wav'), '.'),
           (os.path.join(KIT, 'flintlock_shot_pan_cc0.wav'), '.'),
           (os.path.join(KIT, 'flintlock_shot_flash_cc0.wav'), '.'),
           (os.path.join(KIT, 'flintlock_shot_musket_cc0.wav'), '.'),
           (os.path.join(KIT, 'flintlock_reload_ratchet_cc0.wav'), '.'),
           (os.path.join(KIT, 'flintlock_reload_halfcock_cc0.wav'), '.'),
           (os.path.join(KIT, 'revolver_shot_service_cc0.wav'), '.'),
           (os.path.join(KIT, 'revolver_shot_blackpowder_cc0.wav'), '.'),
           (os.path.join(KIT, 'revolver_shot_range_cc0.wav'), '.'),
           (os.path.join(KIT, 'revolver_reload_break_cc0.wav'), '.'),
           (os.path.join(KIT, 'revolver_reload_clicks_cc0.wav'), '.'),
           # The "sequences" command loads the level package's sequence reader from its path.
           (os.path.join(ROOT, 'gunkata', 'sequences.py'), '.')]
          + collect_data_files('UnityPy') + collect_data_files('archspec'),
    hiddenimports=['pw_modkit', 'pw_marine', 'pw_models', 'pw_fx', 'pw_gun', 'gun_sounds', 'pw_menus', 'packs', 'pack_bases', 'pw_packs', 'pw_menus', 'pinned_models',
                   'pinned_models.imperium', 'pinned_models.modelkit'] + PLATFORMS + [
                   'numpy', 'zlib', 'copy', 'zipfile', 'struct', 'hashlib', 'time', 'argparse', 'tempfile', 'importlib.util']
                  + [name for name in collect_submodules('UnityPy') if '.export.' not in name],
    excludes=EXCLUDED,
    noarchive=False,
)
# On Windows a Python whose output is a pipe writes in the system's code page, and opens files in it: a name with
# a letter outside that page would stop the helper, and the app reads its lines as UTF-8. UTF-8 mode makes the
# Windows helper behave like the macOS one. (macOS and Linux are left as they were built and tested.)
OPTIONS = [('X utf8', None, 'OPTION')] if sys.platform == 'win32' else []

pyz = PYZ(analysis.pure)
exe = EXE(pyz, analysis.scripts, OPTIONS, exclude_binaries=True, name='gunkata-modkit', console=True, strip=False, upx=False,
          # The app signs every file itself (app/helper/sign-macos.sh); PyInstaller's ad-hoc signature is replaced.
          codesign_identity=None, entitlements_file=None, target_arch=None)

# A second program in the same folder: tools/share_level.py, which packs and validates shared levels for the
# app's "Submit a level" page. It shares the Python, numpy and Pillow above. tools/preview_scene.py (the
# preview frames) and gunkata/scene.py (the "inspect" check) are loaded from their paths, so they travel as data
# and what they import is named here. No ffmpeg is included: the app computes the audio fingerprint itself.
# tools/enemy_models.py draws the kit's own enemy models into those frames: it travels the same way, and the kit
# modules it builds them with (geometry only, no UnityPy) are named for this program too. It checks a level's own
# asset packs with the kit's pack reader (packs.py and its allow-list pack_bases.py: numpy and the standard library).
share = Analysis(
    [os.path.join(ROOT, 'tools', 'share_level.py')],
    pathex=[KIT],
    datas=[(os.path.join(ROOT, 'tools', 'preview_scene.py'), '.'), (os.path.join(ROOT, 'tools', 'target_pose.py'), '.'),
           (os.path.join(ROOT, 'tools', 'enemy_models.py'), '.'), (os.path.join(ROOT, 'gunkata', 'scene.py'), '.')],
    hiddenimports=['pw_modkit', 'pw_marine', 'pw_models', 'packs', 'pack_bases', 'pinned_models', 'pinned_models.imperium',
                   'pinned_models.modelkit'] + PLATFORMS + ['stat', 'functools', 'struct', 'hashlib', 'copy', 'time', 'shutil',
                   'importlib.util',
                   'numpy', 'PIL', 'PIL.Image', 'PIL.ImageDraw', 'PIL.ImageFont', 'argparse', 'collections', 'dataclasses',
                   'itertools', 'json', 'math', 'os', 'subprocess', 'pathlib', 'zipfile', 're', 'urllib.parse'],
    excludes=EXCLUDED,
    noarchive=False,
)
share_pyz = PYZ(share.pure)
share_exe = EXE(share_pyz, share.scripts, OPTIONS, exclude_binaries=True, name='gunkata-share', console=True, strip=False,
                upx=False, codesign_identity=None, entitlements_file=None, target_arch=None)
COLLECT(exe, share_exe, analysis.binaries + share.binaries, analysis.datas + share.datas, strip=False, upx=False,
        name='gunkata-modkit')
