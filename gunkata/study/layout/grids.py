"""Grid providers: a first-party GeoSet grid, or one of our built ZIPs voxelized on the same 0.5 m grid."""
import math, sys
from functools import lru_cache

import numpy as np

from . import layout_lib as L

sys.path.insert(0, str(L.REPO / 'tools'))

NX, NY = 64, 64


def tri_samples(tris, step=0.2):
    out = []
    if not len(tris):
        return np.zeros((0, 3))
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    longest = np.max(np.stack([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1),
                               np.linalg.norm(a - c, axis=1)]), axis=0)
    k = np.clip(np.ceil(longest / step).astype(int), 1, 300)
    for n in np.unique(k):
        sel = k == n
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing='ij')
        keep = (i + j) <= n
        u = (i[keep] / n)[None, :, None]
        v = (j[keep] / n)[None, :, None]
        A, B, C = a[sel][:, None], b[sel][:, None], c[sel][:, None]
        out.append((A + (B - A) * u + (C - A) * v).reshape(-1, 3))
    return np.concatenate(out)


def cells(points):
    ix = np.floor((points[:, 0] - L.X0) / L.CELL).astype(int)
    iy = np.floor((points[:, 1] - L.Y0) / L.CELL).astype(int)
    iz = np.floor((points[:, 2] - L.Z0) / L.CELL).astype(int)
    return iz, iy, ix


class FirstPartyGrid:
    kind = 'first-party'

    def __init__(self, scene, diff='Hard'):
        g = L.load_geo(scene, diff)
        self.solid = g['solid']
        self.prop = g['prop']
        self.far = g['far']
        self.meta = g['meta']
        self.cubes = g['cubes']
        self.nz = self.solid.shape[0]

    def window(self, zlo, zhi, t=None):
        a = max(0, int((zlo - L.Z0) / L.CELL))
        b = min(self.nz, int((zhi - L.Z0) / L.CELL) + 1)
        return self.solid[a:b], a, None

    def name_of(self, own, cell):
        return 'geometry'


class OursGrid:
    kind = 'ours'

    def __init__(self, zip_path):
        import preview_scene as ps
        self.ps = ps
        self.scene = ps.Scene(zip_path, encounters=True)
        dur = self.scene.duration
        self.nz = int((dur * 3 + 48 - L.Z0) / L.CELL)
        self.solid = np.zeros((self.nz, NY, NX), bool)
        self.owner = np.full((self.nz, NY, NX), -1, np.int32)
        self.names = []
        self.dynamic = []
        self.far = np.full((int(dur * 3 + 48 - L.Z0), 97), -99.0, np.float32)
        for tri, _, name in self.scene.world:
            self._mark(tri, -1)
        for name, center, transform, node, scripts, windows in self.scene.placements:
            if name.startswith('Shell'):
                continue            # obstacle shells: the first-party grid has no obstacles either
            if scripts:
                self.dynamic.append((name, center, transform, node, scripts, windows))
                continue
            tris = [t for t, m in ps.transformed(node, transform, {}) if not ps.see_through(m)]
            if not tris:
                continue
            self.names.append(name)
            self._mark(np.concatenate(tris), len(self.names) - 1)
        self._cache = {}

    def _mark(self, tri, owner, grid=None, own=None, z_off=0):
        if grid is None and len(tri):
            pts = tri_samples(tri, step=.7)
            fx = np.round(pts[:, 0]).astype(int) + 48
            fz = np.floor(pts[:, 2] - L.Z0).astype(int)
            ok = (fx >= 0) & (fx <= 96) & (fz >= 0) & (fz < self.far.shape[0])
            np.maximum.at(self.far, (fz[ok], fx[ok]), pts[ok, 1])
        grid = self.solid if grid is None else grid
        own = self.owner if own is None else own
        keep = (tri[:, :, 0].min(1) < 16.5) & (tri[:, :, 0].max(1) > -16.5) & (tri[:, :, 1].max(1) > L.Y0) & \
            (tri[:, :, 1].min(1) < 26)
        tri = tri[keep]
        if not len(tri):
            return
        iz, iy, ix = cells(tri_samples(tri))
        iz = iz - z_off
        ok = (ix >= 0) & (ix < NX) & (iy >= 0) & (iy < NY) & (iz >= 0) & (iz < grid.shape[0])
        grid[iz[ok], iy[ok], ix[ok]] = True
        if own is not None:
            own[iz[ok], iy[ok], ix[ok]] = owner

    def window(self, zlo, zhi, t=None):
        a = max(0, int((zlo - L.Z0) / L.CELL))
        b = min(self.nz, int((zhi - L.Z0) / L.CELL) + 1)
        if t is None or not self.dynamic:
            return self.solid[a:b], a, self.owner[a:b]
        key = (a, b, round(t, 2))
        if key in self._cache:
            return self._cache[key][0], a, self._cache[key][1]
        g = self.solid[a:b].copy()
        own = self.owner[a:b].copy()
        view = math.floor(t * 3 / 16)
        for i, (name, center, transform, node, scripts, windows) in enumerate(self.dynamic):
            if not any(lo <= view <= hi for lo, hi in windows):
                continue
            if abs(center[2] - (zlo + zhi) / 2) > 90:
                continue
            ch = self.ps.tween_values(scripts, self.scene.events, t)
            tris = [tt for tt, m in self.ps.transformed(node, transform, ch) if not self.ps.see_through(m)]
            if not tris:
                continue
            tri = np.concatenate(tris)
            zc = tri[:, :, 2].mean(1)
            tri = tri[(zc > zlo - 2) & (zc < zhi + 2)]
            if len(tri):
                self._mark(tri, 100000 + i, g, own, a)
        if len(self._cache) > 64:
            self._cache.clear()
        self._cache[key] = (g, own)
        return g, a, own

    def name_of(self, own, cell):
        o = int(own[cell])
        if o == -1:
            return 'ground'
        if o >= 100000:
            return self.dynamic[o - 100000][0]
        return self.names[o]

    def enemies(self):
        out = []
        for row in self.scene.beat_data:
            cue = float(row['time'])
            for t in row['targets']:
                col, rowv = (float(v) for v in t['placement'].split(','))
                off = [float(v) for v in t['enemyOffset'].split(',')]
                out.append(L.make_enemy(cue, t['enemyType'], col, rowv, t['distance'], off, t['enemySequence'],
                                        {'noGround': t.get('noGround') == 'True', 'noCarve': t.get('noCarve') == 'True',
                                         'shielded': t.get('shielded') == 'True'}))
        return out

    def obstacles(self):
        out = []
        for row in self.scene.beat_data:
            for o in row['obstacles'] + row.get('dynamicObstacles', []):
                out.append({'t': float(row['time']), 'z': float(row['time']) * 3 + .5, 'type': o['type'],
                            'placement': o.get('placement', 'Center')})
        return out
