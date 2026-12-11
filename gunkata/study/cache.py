"""Read the game's data.unity3d once and cache the raw MonoBehaviours and GameObject names (needs UnityPy: .venv).

The cache (a dict, pickled to a temporary file by `study`) holds:
  mbs[(file, path_id)] = (script_id, name, raw bytes)   script_id = path id of the MonoScript in
                                                        globalgamemanagers.assets (identification only)
  gos[(file, path_id)] = (name, [(file_id, path_id) of components])
  ext[file] = [external file names]   (to resolve PPtr file ids)
"""
import pickle, struct, sys

import UnityPy

U = struct.unpack_from


def build(src):
    """The cache of data.unity3d at `src` (or of a list of loose serialized files, a Steam folder's) as a dict."""
    env = UnityPy.load(*src) if isinstance(src, (list, tuple)) else UnityPy.load(src)
    files = {}
    pending = list(env.files.values())
    while pending:
        f = pending.pop()
        if hasattr(f, 'objects') and hasattr(f, 'externals'):
            files[f.name] = f
        elif isinstance(getattr(f, 'files', None), dict):
            pending.extend(f.files.values())
    ext = {n: [(getattr(e, 'path', '') or getattr(e, 'name', '')).replace('\\', '/').split('/')[-1] for e in f.externals]
           for n, f in files.items()}
    mbs, gos = {}, {}
    for n, f in files.items():
        for pid, o in f.objects.items():
            t = o.type.name
            if t == 'MonoBehaviour':
                raw = o.get_raw_data()
                sfid, spid = U('<iq', raw, 16)
                sname = ext[n][sfid - 1] if sfid else n
                ln = U('<I', raw, 28)[0]
                name = raw[32:32 + ln].decode('utf8', 'replace') if ln < 512 else ''
                mbs[(n, pid)] = ((sname, spid), name, raw)
            elif t == 'GameObject':
                raw = o.get_raw_data()
                nc = U('<I', raw, 0)[0]
                comps = [U('<iq', raw, 4 + 12 * i) for i in range(nc)]
                p = 4 + 12 * nc + 4          # m_Layer
                ln = U('<I', raw, p)[0]
                gos[(n, pid)] = (raw[p + 4:p + 4 + ln].decode('utf8', 'replace'), comps)
    print(len(files), 'files', len(mbs), 'MonoBehaviours', len(gos), 'GameObjects', flush=True)
    return dict(mbs=mbs, gos=gos, ext=ext)


def script_names(path):
    """{path id: class name} of the MonoScripts in a globalgamemanagers.assets (a Steam folder has it beside its data)."""
    names = {}
    for f in UnityPy.load(str(path)).files.values():
        for pid, o in getattr(f, 'objects', {}).items():
            if o.type.name == 'MonoScript':
                names[pid] = o.read_typetree().get('m_ClassName')
    return names


def main(src, out):
    pickle.dump(build(src), open(out, 'wb'))


if __name__ == '__main__':
    main(*sys.argv[1:3])
