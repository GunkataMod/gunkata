"""Drawing for posters: a z-buffer for low-polygon models, light and colour, and compositing.

Everything works on float images (H, W, 3) with values 0 to 1. A poster puts the level's own models (modelkit
nodes, a pack's enemies, props of a built level) into one scene, renders it once with `shade`, then paints the
result in flat tones layer by layer (gunkata/poster/style.py). Needs numpy, scipy and Pillow.
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import fonts as _fonts

REPO = Path(__file__).resolve().parents[2]
TOOLS = REPO / 'tools'


def _tools_on_path():
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))


# ---------------------------------------------------------------- meshes
class Mesh:
    """Triangles (N,3,3) world space, colour (N,3) 0-255 float, emissive (N,) float 0..1, layer id."""

    def __init__(self, tris, colour, emissive=0.0, layer=0, name='', rim=1.0):
        tris = np.asarray(tris, dtype=np.float64).reshape(-1, 3, 3)
        n = len(tris)
        colour = np.asarray(colour, dtype=np.float64)
        if colour.ndim == 1:
            colour = np.tile(colour, (n, 1))
        em = np.asarray(emissive, dtype=np.float64)
        if em.ndim == 0:
            em = np.full(n, float(em))
        self.tris, self.colour, self.emissive, self.layer, self.name = tris, colour, em, layer, name
        self.rim = rim


def concat(meshes):
    meshes = [m for m in meshes if len(m.tris)]
    tris = np.concatenate([m.tris for m in meshes])
    colour = np.concatenate([m.colour for m in meshes])
    em = np.concatenate([m.emissive for m in meshes])
    layer = np.concatenate([np.full(len(m.tris), m.layer) for m in meshes])
    rimw = np.concatenate([np.full(len(m.tris), getattr(m, 'rim', 1.0)) for m in meshes])
    return tris, colour, em, layer, rimw


def transform(tris, at=(0, 0, 0), yaw=0.0, pitch=0.0, roll=0.0, scale=1.0):
    """Rotate (degrees: yaw about y, pitch about x, roll about z), scale, then translate."""
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    cr, sr = math.cos(math.radians(roll)), math.sin(math.radians(roll))
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    Rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    R = Ry @ Rx @ Rz
    return np.asarray(tris) @ (R.T * scale) + np.asarray(at, dtype=float)


# ---------------------------------------------------------------- camera
class Camera:
    def __init__(self, eye, target, fov=40.0, size=(1152, 2048), up=(0, 1, 0), roll=0.0, shift=(0.0, 0.0)):
        self.eye = np.asarray(eye, float)
        self.size = size
        f = np.asarray(target, float) - self.eye
        f /= np.linalg.norm(f)
        r = np.cross(np.asarray(up, float), f)
        r /= np.linalg.norm(r)
        u = np.cross(f, r)
        if roll:
            c, s = math.cos(math.radians(roll)), math.sin(math.radians(roll))
            r, u = c * r + s * u, -s * r + c * u
        self.R = np.stack([r, u, f])         # rows: right, up, forward
        w, h = size
        self.focal = (h / 2) / math.tan(math.radians(fov / 2))       # fov is vertical
        self.cx, self.cy = w / 2 + shift[0] * w, h / 2 - shift[1] * h

    def to_cam(self, pts):
        return (np.asarray(pts) - self.eye) @ self.R.T

    def project(self, pts):
        c = self.to_cam(pts)
        z = c[..., 2]
        return np.stack([self.cx + self.focal * c[..., 0] / z, self.cy - self.focal * c[..., 1] / z], -1), z


def _clip_near(cam_tris, near):
    """Clip camera-space triangles to z >= near. Returns (tris, source index)."""
    z = cam_tris[:, :, 2]
    inside = z >= near
    count = inside.sum(1)
    keep = count == 3
    out = [cam_tris[keep]]
    src = [np.nonzero(keep)[0]]
    for i in np.nonzero((count > 0) & (count < 3))[0]:
        poly = []
        tri = cam_tris[i]
        for k in range(3):
            a, b = tri[k], tri[(k + 1) % 3]
            ina, inb = a[2] >= near, b[2] >= near
            if ina:
                poly.append(a)
            if ina != inb:
                t = (near - a[2]) / (b[2] - a[2])
                poly.append(a + t * (b - a))
        for k in range(1, len(poly) - 1):
            out.append(np.array([[poly[0], poly[k], poly[k + 1]]]))
            src.append(np.array([i]))
    return np.concatenate(out), np.concatenate(src)


def rasterize(cam, tris, near=0.05, far=1e9):
    """Z-buffer. Returns (tri id buffer int32 (-1 empty), depth buffer (camera z), clipped->source index map)."""
    w, h = cam.size
    ct = cam.to_cam(tris.reshape(-1, 3)).reshape(-1, 3, 3)
    zmin = ct[:, :, 2].min(1)
    zmax = ct[:, :, 2].max(1)
    pre = np.nonzero((zmax > near) & (zmin < far))[0]
    ct, src = _clip_near(ct[pre], near)
    src = pre[src]
    z = ct[:, :, 2]
    sx = cam.cx + cam.focal * ct[:, :, 0] / z
    sy = cam.cy - cam.focal * ct[:, :, 1] / z
    x0 = np.floor(sx.min(1)).clip(0, w); x1 = np.ceil(sx.max(1)).clip(0, w)
    y0 = np.floor(sy.min(1)).clip(0, h); y1 = np.ceil(sy.max(1)).clip(0, h)
    ok = (x1 > x0) & (y1 > y0)
    den = (sy[:, 1] - sy[:, 2]) * (sx[:, 0] - sx[:, 2]) + (sx[:, 2] - sx[:, 1]) * (sy[:, 0] - sy[:, 2])
    ok &= np.abs(den) > 1e-9
    iz = 1.0 / z
    zbuf = np.zeros(w * h, dtype=np.float64)            # stores 1/z, larger is nearer
    idbuf = np.full(w * h, -1, dtype=np.int64)
    span = np.maximum(x1 - x0, y1 - y0)
    order = np.nonzero(ok)[0]

    def batch(idx, S):
        gx = x0[idx, None, None] + np.arange(S)[None, None, :] + .5
        gy = y0[idx, None, None] + np.arange(S)[None, :, None] + .5
        gx = np.broadcast_to(gx, (len(idx), S, S)); gy = np.broadcast_to(gy, (len(idx), S, S))
        X, Y = sx[idx], sy[idx]
        d = den[idx][:, None, None]
        a = ((Y[:, 1, None, None] - Y[:, 2, None, None]) * (gx - X[:, 2, None, None]) +
             (X[:, 2, None, None] - X[:, 1, None, None]) * (gy - Y[:, 2, None, None])) / d
        b = ((Y[:, 2, None, None] - Y[:, 0, None, None]) * (gx - X[:, 2, None, None]) +
             (X[:, 0, None, None] - X[:, 2, None, None]) * (gy - Y[:, 2, None, None])) / d
        c = 1 - a - b
        e = -1e-6
        inside = (a >= e) & (b >= e) & (c >= e) & (gx < x1[idx, None, None]) & (gy < y1[idx, None, None])
        I = iz[idx]
        dep = a * I[:, 0, None, None] + b * I[:, 1, None, None] + c * I[:, 2, None, None]
        tid = np.broadcast_to(idx[:, None, None], inside.shape)
        pix = (gy.astype(np.int64) * w + gx.astype(np.int64))
        pix, dep, tid = pix[inside], dep[inside], tid[inside]
        np.maximum.at(zbuf, pix, dep)
        win = dep >= zbuf[pix]
        idbuf[pix[win]] = tid[win]

    for S in (4, 8, 16, 32, 64, 128):
        sel = order[(span[order] <= S)]
        order = order[span[order] > S]
        if not len(sel):
            continue
        per = max(1, int(6e6 // (S * S)))
        for k in range(0, len(sel), per):
            batch(sel[k:k + per], S)
    # big ones: one by one over their bounding box
    for i in order:
        X0, X1, Y0, Y1 = int(x0[i]), int(x1[i]), int(y0[i]), int(y1[i])
        gx, gy = np.meshgrid(np.arange(X0, X1) + .5, np.arange(Y0, Y1) + .5)
        X, Y = sx[i], sy[i]
        a = ((Y[1] - Y[2]) * (gx - X[2]) + (X[2] - X[1]) * (gy - Y[2])) / den[i]
        b = ((Y[2] - Y[0]) * (gx - X[2]) + (X[0] - X[2]) * (gy - Y[2])) / den[i]
        c = 1 - a - b
        inside = (a >= -1e-6) & (b >= -1e-6) & (c >= -1e-6)
        dep = a * iz[i, 0] + b * iz[i, 1] + c * iz[i, 2]
        pix = (gy.astype(np.int64) * w + gx.astype(np.int64))[inside]
        dep = dep[inside]
        cur = zbuf[pix]
        win = dep > cur
        zbuf[pix[win]] = dep[win]
        idbuf[pix[win]] = i
    idbuf = idbuf.reshape(h, w)
    depth = np.where(zbuf > 0, 1.0 / np.maximum(zbuf, 1e-12), np.inf).reshape(h, w)
    # map clipped ids back to source triangles
    out = np.where(idbuf >= 0, src[np.maximum(idbuf, 0)], -1)
    return out, depth


def face_normals(tris):
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    l = np.linalg.norm(n, axis=1)
    l[l == 0] = 1
    return n / l[:, None]


def shade(cam, meshes, *, key=(-.5, .7, -.5), key_col=(1, 1, 1), key_amt=.85, ambient=.35,
          sky_col=None, rim=None, rim_col=(1, 1, 1), rim_amt=0.0, rim_pow=2.5, ssaa=1, near=.05, far=1e9):
    """Render meshes. Returns dict of float arrays at cam.size: rgb (0-1 linear-ish), depth, emissive, layer, mask.

    key: direction toward the key light. rim: direction toward a back light (rim term uses view angle too).
    """
    tris, colour, em, layer, rimw = concat(meshes)
    if ssaa > 1:
        big = Camera.__new__(Camera)
        big.__dict__.update(cam.__dict__)
        big.size = (cam.size[0] * ssaa, cam.size[1] * ssaa)
        big.focal = cam.focal * ssaa
        big.cx, big.cy = cam.cx * ssaa, cam.cy * ssaa
        rc = big
    else:
        rc = cam
    ids, depth = rasterize(rc, tris, near=near, far=far)
    n = face_normals(tris)
    # face the normal toward the camera
    centre = tris.mean(1)
    view = centre - cam.eye
    flip = (n * view).sum(1) > 0
    n[flip] *= -1
    vdir = view / np.linalg.norm(view, axis=1)[:, None]
    k = np.asarray(key, float); k /= np.linalg.norm(k)
    lam = np.clip(n @ k, 0, 1)
    light = ambient + key_amt * lam[:, None] * np.asarray(key_col)[None, :]
    if sky_col is not None:
        light = light + .25 * np.clip(n[:, 1], 0, 1)[:, None] * np.asarray(sky_col)[None, :]
    base = colour / 255.0
    lit = base * light
    if rim is not None and rim_amt:
        r = np.asarray(rim, float); r /= np.linalg.norm(r)
        fres = (1 - np.abs((n * vdir).sum(1))) ** rim_pow
        facing = np.clip(n @ r, 0, 1) * .7 + .3
        lit = lit + rim_amt * (fres * facing * rimw)[:, None] * np.asarray(rim_col)[None, :]
    lit = np.where(em[:, None] > 0, base * (1 + em[:, None] * .0) * np.maximum(em[:, None], 0) +
                   lit * (1 - np.minimum(em[:, None], 1)), lit)
    mask = ids >= 0
    safe = np.maximum(ids, 0)
    rgb = np.where(mask[..., None], lit[safe], 0.0)
    emis = np.where(mask, em[safe], 0.0)
    lay = np.where(mask, layer[safe], -1)
    nb = np.where(mask[..., None], n[safe], 0.0)
    out = dict(rgb=rgb, depth=depth, emissive=emis, layer=lay, mask=mask.astype(float), normal=nb, ids=ids)
    if ssaa > 1:
        out = downsample(out, ssaa)
    return out


def downsample(out, s):
    def pool(a):
        h, w = a.shape[:2]
        return a.reshape(h // s, s, w // s, s, *a.shape[2:]).mean((1, 3))
    res = {}
    for key in ('rgb', 'emissive', 'mask', 'normal'):
        res[key] = pool(out[key].astype(float))
    d = np.where(np.isfinite(out['depth']), out['depth'], 1e6)
    res['depth'] = pool(d)
    lay = out['layer']
    h, w = lay.shape
    res['layer'] = lay.reshape(h // s, s, w // s, s)[:, s // 2, :, s // 2]
    # per-layer coverage for matting
    res['_layers_full'] = lay
    res['_s'] = s
    return res


def layer_alpha(out, layer_id):
    lay = out.get('_layers_full')
    if lay is None:
        return (out['layer'] == layer_id).astype(float)
    s = out['_s']
    h, w = lay.shape
    return (lay == layer_id).reshape(h // s, s, w // s, s).mean((1, 3))


# ---------------------------------------------------------------- colour helpers
def hexrgb(h):
    h = h.strip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lerp(a, b, t):
    return np.asarray(a, float) + (np.asarray(b, float) - np.asarray(a, float)) * t


def vgrad(size, stops):
    """Vertical gradient image (H,W,3) 0-1 from [(pos 0..1, (r,g,b) 0-255), ...]."""
    w, h = size
    y = np.linspace(0, 1, h)
    cols = np.zeros((h, 3))
    ps = [p for p, _ in stops]
    for c in range(3):
        cols[:, c] = np.interp(y, ps, [col[c] / 255 for _, col in stops])
    return np.broadcast_to(cols[:, None, :], (h, w, 3)).copy()


def radial(size, centre, radius, power=2.0):
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.hypot((xx - centre[0] * w) / (radius * h), (yy - centre[1] * h) / (radius * h))
    return np.clip(1 - d, 0, 1) ** power


def blur(a, radius):
    """Gaussian blur of a float array (H,W) or (H,W,3), via scipy."""
    from scipy.ndimage import gaussian_filter
    if radius <= 0:
        return a
    if a.ndim == 3:
        return np.stack([gaussian_filter(a[..., c], radius) for c in range(a.shape[2])], -1)
    return gaussian_filter(a, radius)


def bloom(rgb, emissive_rgb, radii=(4, 16, 48), weights=(.6, .45, .35)):
    out = rgb.copy()
    for r, wgt in zip(radii, weights):
        out += wgt * blur(emissive_rgb, r)
    return out


def fog(rgb, depth, fog_rgb, start=0.0, dist=30.0, power=1.0, mask=None, max_amt=1.0):
    d = np.maximum(depth - start, 0)
    f = (1 - np.exp(-(d / dist) ** power)) * max_amt
    if mask is not None:
        f = f * mask
    fr = np.asarray(fog_rgb, float)
    if fr.ndim == 1:
        fr = fr / 255.0
    return rgb * (1 - f[..., None]) + fr * f[..., None]


def grain(rgb, amount=.035, seed=1):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, rgb.shape[:2])
    n = blur(n, .6)
    return rgb + amount * n[..., None]


def vignette(rgb, amount=.55, power=2.2, centre=(.5, .5)):
    h, w = rgb.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.hypot((xx / w - centre[0]) * (w / h) * 1.0, (yy / h - centre[1]))
    d = d / d.max()
    v = 1 - amount * d ** power
    return rgb * v[..., None]


def tonemap(rgb, exposure=1.0, gamma=1.0):
    x = rgb * exposure
    x = x / (1 + np.maximum(x - .8, 0) * .9)          # soft shoulder above .8
    x = np.clip(x, 0, 1)
    if gamma != 1.0:
        x = x ** (1 / gamma)
    return x


def to_image(rgb):
    return Image.fromarray((np.clip(rgb, 0, 1) * 255 + .5).astype(np.uint8))


def from_image(img):
    return np.asarray(img.convert('RGB'), dtype=float) / 255.0


def over(base, top_rgb, alpha):
    a = alpha[..., None] if alpha.ndim == 2 else alpha
    return base * (1 - a) + top_rgb * a


def screen(base, top):
    return 1 - (1 - base) * (1 - np.clip(top, 0, None))


# ---------------------------------------------------------------- typography
def font(name, size):
    """A Pillow font: `name` is a Face, a role or a file name (gunkata/poster/fonts.py)."""
    return _fonts.as_face(name).truetype(size)


def text_mask(size, text, fnt, xy, anchor='mm', tracking=0, stroke=0, scale_x=1.0):
    """A float mask (H,W) with the text drawn. tracking in pixels between letters; scale_x stretches horizontally."""
    w, h = size
    if scale_x != 1.0:
        big = text_mask((int(w / scale_x) + 1, h), text, fnt, (xy[0] / scale_x, xy[1]), anchor, tracking / scale_x, stroke)
        img = Image.fromarray((big * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)
        return np.asarray(img, float) / 255
    img = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(img)
    if tracking == 0:
        d.text(xy, text, font=fnt, fill=255, anchor=anchor, stroke_width=stroke, stroke_fill=255)
    else:
        widths = [d.textlength(ch, font=fnt) for ch in text]
        total = sum(widths) + tracking * (len(text) - 1)
        x = xy[0] - (total / 2 if anchor[0] == 'm' else total if anchor[0] == 'r' else 0)
        for ch, cw in zip(text, widths):
            d.text((x, xy[1]), ch, font=fnt, fill=255, anchor='l' + anchor[1], stroke_width=stroke, stroke_fill=255)
            x += cw + tracking
    return np.asarray(img, float) / 255


def text_width(text, fnt, tracking=0):
    d = ImageDraw.Draw(Image.new('L', (4, 4)))
    return sum(d.textlength(ch, font=fnt) for ch in text) + tracking * (len(text) - 1) if tracking else d.textlength(text, font=fnt)


def fit_font(name, text, max_w, start, tracking_em=0.0, min_size=8):
    size = start
    while size > min_size:
        f = font(name, size)
        if text_width(text, f, tracking_em * size) <= max_w:
            return f, size
        size -= 2
    return font(name, size), size


# ---------------------------------------------------------------- output
COVER = (180, 320)


# ---------------------------------------------------------------- level scenes and models
_PREVIEW = None


def preview_module():
    global _PREVIEW
    if _PREVIEW is None:
        import importlib.util
        _tools_on_path()
        spec = importlib.util.spec_from_file_location('gunkata_poster_preview', TOOLS / 'preview_scene.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _PREVIEW = mod
    return _PREVIEW


def load_scene(zip_path):
    """A built level, read by the desktop simulator, to take props from as they stand at a time."""
    P = preview_module()
    return P.Scene(str(zip_path), encounters=False)


def material_colour(scene, material, palette):
    """(rgb 0-255, emissive 0..1) as the simulator would colour it."""
    P = preview_module()
    name = material.casefold()
    pm = getattr(scene, 'prop_materials', {}) if scene is not None else {}
    if material in pm:
        kind, rgb, op = pm[material]
        return tuple(rgb), (1.0 if kind in ('additive', 'flat', 'glow') else 0.0)
    if 'glowinvert' in name:
        return hexrgb(palette['glowColor']), 1.0
    if 'glow' in name:
        return hexrgb(palette['glowColor']), 1.0
    if name.endswith('livemat_pedestriansalt'):
        return hexrgb(palette.get('enemyColor') or palette['mainColor']), 0.0
    tail = name.rsplit('livemat_', 1)[-1]
    if tail in P.MODKIT_PAINTS:
        return P.MODKIT_PAINTS[tail], (1.0 if tail.startswith('flat_') else 0.0)
    return hexrgb(palette['mainColor']), 0.0


def scene_meshes(scene, at, ref_z, palette=None, *, keep=None, drop=None, layer_of=None, recolour=None,
                 world=True):
    """Meshes of a level at time `at` around ref_z. keep/drop: predicates on prop name. layer_of(name)->int.
    recolour(name, material, rgb, em) -> (rgb, em)."""
    palette = palette or scene.color(at)
    groups = {}
    for tris, material, name in scene.geometry(at, ref_z):
        if name.startswith('World') and not world:
            continue
        if keep and not keep(name):
            continue
        if drop and drop(name):
            continue
        groups.setdefault((name, material), []).append(np.asarray(tris))
    out = []
    for (name, material), parts in groups.items():
        tris = np.concatenate(parts)
        if name.startswith('World') and material == 'world':
            rgb, em = hexrgb(palette['mainColor']), 0.0
        else:
            rgb, em = material_colour(scene, material, palette)
        if recolour:
            rgb, em = recolour(name, material, rgb, em)
        out.append(Mesh(tris, rgb, em, layer_of(name) if layer_of else 0, name))
    return out


def prop_names(scene):
    return sorted({p[0] for p in scene.placements})


def placements_of(scene, pred):
    return [(p[0], p[1]) for p in scene.placements if pred(p[0])]


def node_meshes(node, colours, *, at=(0, 0, 0), yaw=0.0, pitch=0.0, roll=0.0, scale=1.0, layer=0, pose=None,
                default=(140, 140, 150)):
    """A modelkit Node as meshes. colours: {material constant or substring: (rgb, em)}."""
    groups = {}
    for material, tri in node.world_triangles(pose=pose):
        groups.setdefault(material, []).append(tri)
    out = []
    for material, tris in groups.items():
        spec = colours.get(material)
        if spec is None:
            for k, v in colours.items():
                if k.casefold() in material.casefold():
                    spec = v
                    break
        if spec is None:
            spec = (default, 0.0)
        t = transform(np.asarray(tris, float), at, yaw, pitch, roll, scale)
        out.append(Mesh(t, spec[0], spec[1], layer, material))
    return out


def modelkit_colours(glow=(255, 226, 150), body=(92, 104, 128), stone=(120, 116, 108), invert=(255, 96, 66),
                     enemy=(36, 40, 52), enemy_glow=(120, 240, 255)):
    from gunkata import modelkit as mk
    P = preview_module()
    c = {mk.BODY: (body, 0.0), mk.STONE: (stone, 0.0), mk.GLOW: (glow, 1.0), mk.INVERT: (invert, 1.0),
         mk.ENEMY: (enemy, 0.0), mk.ENEMY_GLOW: (enemy_glow, 1.0)}
    for k, v in P.MODKIT_PAINTS.items():
        c['LiveMat_' + k.capitalize().replace('_', '_')] = (v, 1.0 if k.startswith('flat') else 0.0)
    return c


def pack_enemy(pack_dir, set_name, enemy_type='Normal', *, at=(0, 0, 0), yaw=0.0, scale=1.0, layer=0,
               glow=(120, 240, 255), real_paint=True):
    """A pack enemy posed to aim, as meshes. real_paint: the paint itself, not the headset tint."""
    _tools_on_path()
    import enemy_models as EK
    EK.register_pack(Path(pack_dir))
    out = []
    for tris, cname, lit in EK.enemy_model(set_name, enemy_type):
        rgb = EK.colour_of(cname, glow) if real_paint else EK.shown(cname, glow)
        out.append(Mesh(transform(tris, at, yaw, 0, 0, scale), rgb, 1.0 if lit else 0.0, layer, cname))
    return out


class Paints:
    """Colour of any material name, the way the simulator would: pack prop materials, kit paints, glow, main."""

    def __init__(self, main='808080', glow='FFE0A0', packs=(), overrides=None, linear_flat_boost=1.0):
        P = preview_module()
        self.packmats = P.pack_prop_materials([Path(p) for p in packs])
        self.main, self.glow = hexrgb(main) if isinstance(main, str) else main, hexrgb(glow) if isinstance(glow, str) else glow
        self.overrides = overrides or {}

    def __call__(self, material):
        P = preview_module()
        for k, v in self.overrides.items():
            if k.casefold() in material.casefold():
                return v
        if material in self.packmats:
            kind, rgb, op = self.packmats[material]
            rgb = tuple(255 * (c / 255) ** (1 / 2.2) for c in rgb)      # pack colours are linear
            return rgb, (1.0 if kind in ('additive', 'flat') else 0.0)
        name = material.casefold()
        if 'enemyglow' in name:
            return self.glow, 1.0
        if 'glow' in name:
            return self.glow, 1.0
        tail = name.rsplit('livemat_', 1)[-1]
        if tail in P.MODKIT_PAINTS:
            return P.MODKIT_PAINTS[tail], (1.0 if tail.startswith('flat_') else 0.0)
        if 'enemies' in name:
            return (40, 44, 56), 0.0
        return self.main, 0.0


def node_mesh(node, paints, *, at=(0, 0, 0), yaw=0.0, pitch=0.0, roll=0.0, scale=1.0, layer=0, pose=None, name=''):
    groups = {}
    for material, tri in node.world_triangles(pose=pose):
        groups.setdefault(material, []).append(tri)
    out = []
    for material, tris in groups.items():
        rgb, em = paints(material)
        t = transform(np.asarray(tris, float), at, yaw, pitch, roll, scale)
        out.append(Mesh(t, rgb, em, layer, name or material))
    return out


def materials_of(node):
    return sorted({m for m, _ in node.world_triangles()})


# ---------------------------------------------------------------- lettering effects
def shadow(rgb, mask, offset=(0, 6), radius=10, opacity=.7, colour=(0, 0, 0)):
    m = np.roll(np.roll(mask, offset[1], 0), offset[0], 1)
    m = blur(m, radius) * opacity
    return over(rgb, np.asarray(colour, float) / 255 * np.ones_like(rgb), np.clip(m, 0, 1))


def glow(rgb, mask, colour, radius=20, strength=1.0):
    g = blur(mask, radius) * strength
    return rgb + g[..., None] * (np.asarray(colour, float) / 255)


def bevel_shade(mask, radius=3, light=(-1, -1.4)):
    """Emboss term in -1..1 from a text mask."""
    h = blur(mask, radius)
    gy, gx = np.gradient(h)
    l = np.asarray(light, float); l /= np.linalg.norm(l)
    s = -(gx * l[0] + gy * l[1]) * radius * 2.2
    return np.clip(s, -1, 1)


def metal_fill(mask, top, mid, bottom, y0, y1, *, bevel=0.0, bevel_radius=3, horizon=.55):
    """A metallic vertical gradient (top -> mid at `horizon` -> bottom) between rows y0..y1, plus bevel. -> rgb"""
    h, w = mask.shape
    stops = [(0, top), (horizon - .02, mid), (horizon + .02, bottom), (1, lerp(bottom, top, .5))]
    yy = np.clip((np.arange(h) - y0) / max(1, y1 - y0), 0, 1)
    cols = np.zeros((h, 3))
    for c in range(3):
        cols[:, c] = np.interp(yy, [p for p, _ in stops], [col[c] / 255 for _, col in stops])
    img = np.broadcast_to(cols[:, None, :], (h, w, 3)).copy()
    if bevel:
        b = bevel_shade(mask, bevel_radius)
        img = img + bevel * b[..., None] * .5
    return np.clip(img, 0, 1.2)


def stroke_mask(mask, width):
    from scipy.ndimage import grey_dilation
    if width <= 0:
        return mask
    k = int(width) * 2 + 1
    yy, xx = np.mgrid[-int(width):int(width) + 1, -int(width):int(width) + 1]
    fp = (xx ** 2 + yy ** 2) <= width ** 2
    return grey_dilation(mask, footprint=fp)


def particles(size, count, seed, *, radius=(1, 3), region=(0, 0, 1, 1), bright=(.3, 1.0), soft=1.0):
    """A float (H,W) mask of soft dots."""
    w, h = size
    rng = np.random.default_rng(seed)
    img = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(img)
    for _ in range(count):
        x = rng.uniform(region[0], region[2]) * w
        y = rng.uniform(region[1], region[3]) * h
        r = rng.uniform(*radius)
        v = int(255 * rng.uniform(*bright))
        d.ellipse((x - r, y - r, x + r, y + r), fill=v)
    m = np.asarray(img, float) / 255
    return blur(m, soft) if soft else m


def rays(size, origin, count, seed, *, spread=(-.6, .6), width=(.01, .04), length=1.0, falloff=1.5):
    """God rays from origin (fractions), as a float mask."""
    w, h = size
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    ox, oy = origin[0] * w, origin[1] * h
    ang = np.arctan2(xx - ox, yy - oy)      # 0 is straight down
    dist = np.hypot(xx - ox, yy - oy) / h
    out = np.zeros((h, w))
    for _ in range(count):
        a = rng.uniform(*spread)
        wd = rng.uniform(*width)
        s = rng.uniform(.3, 1.0)
        out += s * np.exp(-((ang - a) / wd) ** 2)
    out *= np.clip(1 - dist / length, 0, 1) ** falloff
    return out


def prop_meshes(scene, name, at, *, layer=0, recolour=None, palette=None):
    """The meshes of one placed prop (exact name) at time `at`, in world space, and its bbox (lo, hi).

    With no scene (the built level was not given), ([], None)."""
    if scene is None:
        return [], None
    found = None
    for p in scene.placements:
        if p[0] == name:
            found = p
            break
    ms = scene_meshes(scene, at, found[1][2] if found else 3 * at, palette, keep=lambda n: n == name,
                      layer_of=lambda n: layer, recolour=recolour)
    if not ms:
        return [], None
    pts = np.concatenate([m.tris.reshape(-1, 3) for m in ms])
    return ms, (pts.min(0), pts.max(0))


def moved(meshes, offset=(0, 0, 0), yaw=0.0, pivot=(0, 0, 0), scale=1.0, layer=None):
    out = []
    pv = np.asarray(pivot, float)
    for m in meshes:
        t = transform(m.tris - pv, offset, yaw, 0, 0, scale) + pv
        out.append(Mesh(t, m.colour, m.emissive, m.layer if layer is None else layer, m.name, getattr(m, 'rim', 1.0)))
    return out
