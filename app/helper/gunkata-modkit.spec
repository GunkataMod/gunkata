# PyInstaller spec for the mod-kit helper: modkit/gunkata_modkit.py with its Python, numpy and UnityPy,
# as one folder that runs with nothing installed. Build it with build.sh (macOS, Linux) or build.ps1 (Windows).
import hashlib
import importlib.util
import os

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
# (Pillow stays: UnityPy imports it when it loads, although the kit never touches a texture.)
EXCLUDED = ['fmod_toolkit', 'pyfmodex', 'tkinter', 'unittest', 'pydoc', 'doctest', 'setuptools', 'pkg_resources',
            'numpy.f2py', 'numpy.testing', 'numpy.distutils']

analysis = Analysis(
    [os.path.join(MODKIT, 'gunkata_modkit.py')],
    pathex=[KIT],
    datas=[(os.path.join(MODKIT, 'known_builds.json'), '.'), (digest_file, '.'),
           # pw_meshpatch.py is loaded from its path, and the kit looks for both beside its modules.
           (os.path.join(KIT, 'pw_meshpatch.py'), '.'), (os.path.join(KIT, 'boltgun.obj'), '.'),
           # The "sequences" command loads the level package's sequence reader from its path.
           (os.path.join(ROOT, 'gunkata', 'sequences.py'), '.')]
          + collect_data_files('UnityPy') + collect_data_files('archspec'),
    hiddenimports=['pw_modkit', 'pw_marine', 'pw_models', 'pw_fx', 'pw_gun', 'pinned_models',
                   'pinned_models.imperium', 'pinned_models.modelkit',
                   'numpy', 'zlib', 'copy', 'zipfile', 'struct', 'hashlib', 'time', 'argparse', 'tempfile', 'importlib.util']
                  + [name for name in collect_submodules('UnityPy') if '.export.' not in name],
    excludes=EXCLUDED,
    noarchive=False,
)
pyz = PYZ(analysis.pure)
exe = EXE(pyz, analysis.scripts, [], exclude_binaries=True, name='gunkata-modkit', console=True, strip=False, upx=False,
          # The app signs every file itself (app/helper/sign-macos.sh); PyInstaller's ad-hoc signature is replaced.
          codesign_identity=None, entitlements_file=None, target_arch=None)
COLLECT(exe, analysis.binaries, analysis.datas, strip=False, upx=False, name='gunkata-modkit')
