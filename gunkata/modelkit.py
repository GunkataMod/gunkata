"""Flat-shaded low-polygon modelling kit for articulated scene props.

A model is a tree of :class:`Node` objects. Each node owns a local transform and
one mesh per material, so a tween can move an arm, a leg or a hull section about
its own pivot. Every primitive emits outward-facing triangles with one normal
per face, which is what the game's prop shader expects.
"""
from math import atan2, cos, pi, radians, sin, sqrt
from numbers import Real

BODY = "(DoNotEdit)LiveMat_Props"
GLOW = "(DoNotEdit)LiveMat_Glow"
INVERT = "(DoNotEdit)LiveMat_GlowInvert"
STONE = "(DoNotEdit)LiveMat_LevelGeoSimple"
ENEMY = "(DoNotEdit)LiveMat_Enemies"
ENEMY_GLOW = "(DoNotEdit)LiveMat_EnemyGlow"
# Mod-kit builds only: the patched game adds these, chosen by name like the stock ones.
# PAINT_* are lit, FLAT_* unlit (they read as emissive lines). A stock game does not have them.
PAINT_BLUE, PAINT_RED, PAINT_GOLD, PAINT_BONE, PAINT_GUNMETAL, PAINT_BLACK, PAINT_GREEN, PAINT_WHITE = (
    f"(DoNotEdit)LiveMat_Paint_{name}" for name in ("Blue", "Red", "Gold", "Bone", "Gunmetal", "Black", "Green", "White"))
FLAT_RED, FLAT_GOLD, FLAT_BLUE, FLAT_BONE = (
    f"(DoNotEdit)LiveMat_Flat_{name}" for name in ("Red", "Gold", "Blue", "Bone"))


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _unit(v):
    length = sqrt(_dot(v, v))
    return (v[0] / length, v[1] / length, v[2] / length) if length > 1e-12 else (0.0, 1.0, 0.0)


def euler(x=0, y=0, z=0):
    """Rotation matrix for Unity's Euler order (Z, then X, then Y), in degrees."""
    cx, sx, cy, sy, cz, sz = (f(radians(a)) for a in (x, y, z) for f in (cos, sin))
    rx = ((1, 0, 0), (0, cx, -sx), (0, sx, cx))
    ry = ((cy, 0, sy), (0, 1, 0), (-sy, 0, cy))
    rz = ((cz, -sz, 0), (sz, cz, 0), (0, 0, 1))
    return _mul(ry, _mul(rx, rz))


def _mul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def _apply(m, v):
    return tuple(m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] for i in range(3))


def quaternion(m):
    """Unit quaternion (x, y, z, w) of a rotation matrix."""
    trace = m[0][0] + m[1][1] + m[2][2]
    if trace > 0:
        s = sqrt(trace + 1) * 2
        return ((m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, s / 4)
    if m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = sqrt(1 + m[0][0] - m[1][1] - m[2][2]) * 2
        return (s / 4, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s, (m[2][1] - m[1][2]) / s)
    if m[1][1] > m[2][2]:
        s = sqrt(1 + m[1][1] - m[0][0] - m[2][2]) * 2
        return ((m[0][1] + m[1][0]) / s, s / 4, (m[1][2] + m[2][1]) / s, (m[0][2] - m[2][0]) / s)
    s = sqrt(1 + m[2][2] - m[0][0] - m[1][1]) * 2
    return ((m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, s / 4, (m[1][0] - m[0][1]) / s)


IDENTITY = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


class Shape:
    """Triangles for one material. Primitives take an optional rotation and origin."""

    def __init__(self):
        self.triangles = []

    # -- low level -------------------------------------------------------
    def _place(self, points, rot, at):
        if rot is not None:
            points = [_apply(rot, p) for p in points]
        return [(p[0] + at[0], p[1] + at[1], p[2] + at[2]) for p in points]

    def polygon(self, corners, outward=None):
        """Add a planar convex polygon. Flip it if it faces away from `outward`."""
        corners = list(corners)
        normal = None
        for i in range(1, len(corners) - 1):
            candidate = _cross(_sub(corners[i], corners[0]), _sub(corners[i + 1], corners[0]))
            if _dot(candidate, candidate) > 1e-14:
                normal = candidate
                break
        if normal is None:
            return
        if outward is not None and _dot(normal, outward) < 0:
            corners.reverse()
        for i in range(1, len(corners) - 1):
            self.triangles.append((corners[0], corners[i], corners[i + 1]))

    def hull(self, rings, rot=None, at=(0, 0, 0), caps=True):
        """Skin consecutive rings of equal point count into a convex-ish solid."""
        rings = [self._place(ring, rot, at) for ring in rings]
        points = [p for ring in rings for p in ring]
        center = tuple(sum(p[i] for p in points) / len(points) for i in range(3))
        for lower, upper in zip(rings, rings[1:]):
            count = len(lower)
            for i in range(count):
                j = (i + 1) % count
                quad = (lower[i], lower[j], upper[j], upper[i])
                middle = tuple(sum(p[k] for p in quad) / 4 for k in range(3))
                outward = _sub(middle, tuple((sum(p[k] for p in lower) + sum(p[k] for p in upper))
                                             / (2 * count) for k in range(3)))
                # Split along the shorter diagonal so twisted quads stay tidy.
                self.polygon((quad[0], quad[1], quad[2]), outward)
                self.polygon((quad[0], quad[2], quad[3]), outward)
        if caps:
            for ring in (rings[0], rings[-1]):
                middle = tuple(sum(p[k] for p in ring) / len(ring) for k in range(3))
                self.polygon(ring, _sub(middle, center))

    # -- primitives ------------------------------------------------------
    def box(self, center, size, rot=None, at=(0, 0, 0), taper=(1, 1), top_shift=(0, 0)):
        """A box whose top face can be scaled (`taper`) and slid (`top_shift`) in x and z."""
        x, y, z = center
        a, b, c = size[0] / 2, size[1] / 2, size[2] / 2
        tx, tz = taper
        sx, sz = top_shift
        bottom = [(x - a, y - b, z - c), (x + a, y - b, z - c), (x + a, y - b, z + c), (x - a, y - b, z + c)]
        top = [(x + sx - a * tx, y + b, z + sz - c * tz), (x + sx + a * tx, y + b, z + sz - c * tz),
               (x + sx + a * tx, y + b, z + sz + c * tz), (x + sx - a * tx, y + b, z + sz + c * tz)]
        self.hull([bottom, top], rot, at)

    def tube(self, start, end, radius, end_radius=None, sides=8, rot=None, at=(0, 0, 0), squash=1.0):
        """A cylinder or cone between two points. `squash` flattens it across its width."""
        end_radius = radius if end_radius is None else end_radius
        axis = _unit(_sub(end, start))
        helper = (0, 1, 0) if abs(axis[1]) < .9 else (1, 0, 0)
        u = _unit(_cross(helper, axis))
        v = _cross(axis, u)
        rings = []
        for point, r in ((start, radius), (end, end_radius)):
            rings.append([tuple(point[k] + r * (cos(t) * u[k] * squash + sin(t) * v[k]) for k in range(3))
                          for t in (i * 2 * pi / sides + pi / sides for i in range(sides))])
        self.hull(rings, rot, at)

    def lathe(self, start, end, profile, sides=8, rot=None, at=(0, 0, 0), squash=1.0):
        """Revolve (fraction along axis, radius) pairs about the line from start to end."""
        axis = _unit(_sub(end, start))
        helper = (0, 1, 0) if abs(axis[1]) < .9 else (1, 0, 0)
        u = _unit(_cross(helper, axis))
        v = _cross(axis, u)
        rings = []
        for fraction, r in profile:
            point = tuple(start[k] + (end[k] - start[k]) * fraction for k in range(3))
            rings.append([tuple(point[k] + r * (cos(t) * u[k] * squash + sin(t) * v[k]) for k in range(3))
                          for t in (i * 2 * pi / sides + pi / sides for i in range(sides))])
        self.hull(rings, rot, at)

    def dome(self, center, radii, sides=8, bands=3, sweep=180, rot=None, at=(0, 0, 0), cut=0.0):
        """An ellipsoid cap about +y. sweep=180 is a full ball, 90 a hemisphere.

        `cut` trims the cap's lower angle so a pauldron or helmet can be open below.
        """
        rx, ry, rz = radii
        rings = []
        first = radians(cut)
        last = radians(sweep)
        for band in range(bands + 1):
            phi = first + (last - first) * band / bands
            ring_radius, height = sin(phi), cos(phi)
            if ring_radius < 1e-6:
                ring_radius = 0.04
            rings.append([(center[0] + rx * ring_radius * cos(t), center[1] + ry * height,
                           center[2] + rz * ring_radius * sin(t))
                          for t in (i * 2 * pi / sides + pi / sides for i in range(sides))])
        self.hull(rings, rot, at)

    def profile(self, outline, low, high, axis="x", rot=None, at=(0, 0, 0), bevel=0.0):
        """Extrude a 2-D outline (any simple polygon) along x, y or z.

        For axis "x" the outline is given as (z, y) pairs, for "z" as (x, y) and
        for "y" as (x, z). `bevel` shrinks both end caps toward the centroid to
        chamfer the long edges.
        """
        outline = list(outline)
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
        if area < 0:
            outline.reverse()
        cu = sum(p[0] for p in outline) / len(outline)
        cv = sum(p[1] for p in outline) / len(outline)

        def lift(point, depth, shrink=0.0):
            u = point[0] + (cu - point[0]) * shrink
            v = point[1] + (cv - point[1]) * shrink
            return {"x": (depth, v, u), "z": (u, v, depth), "y": (u, depth, v)}[axis]

        steps = [(low, bevel and .12), (low + bevel, 0), (high - bevel, 0), (high, bevel and .12)] if bevel \
            else [(low, 0), (high, 0)]
        rings = [self._place([lift(p, depth, shrink) for p in outline], rot, at) for depth, shrink in steps]
        along = _sub(rings[-1][0], rings[0][0])
        count = len(outline)
        sample = rings[0]
        normal = _cross(_sub(sample[1], sample[0]), _sub(sample[2], sample[0]))
        # The triangulated cap normal tells us which way the outline winds in 3-D.
        tris = _ear_clip(outline)
        a, b, c = (sample[i] for i in tris[0])
        normal = _cross(_sub(b, a), _sub(c, a))
        flip = _dot(normal, along) > 0
        for lower, upper in zip(rings, rings[1:]):
            for i in range(count):
                j = (i + 1) % count
                quad = (lower[i], lower[j], upper[j], upper[i])
                if not flip:
                    quad = quad[::-1]
                self.triangles.append((quad[0], quad[1], quad[2]))
                self.triangles.append((quad[0], quad[2], quad[3]))
        for ring, facing_start in ((rings[0], True), (rings[-1], False)):
            for i, j, k in tris:
                tri = (ring[i], ring[j], ring[k])
                reverse = flip if facing_start else not flip
                self.triangles.append(tri[::-1] if reverse else tri)

    def plate(self, corners, thickness, rot=None, at=(0, 0, 0)):
        """Thicken a planar polygon (3-D corners) equally to both sides."""
        corners = list(corners)
        normal = _unit(_cross(_sub(corners[1], corners[0]), _sub(corners[2], corners[0])))
        half = thickness / 2
        front = [tuple(p[k] + normal[k] * half for k in range(3)) for p in corners]
        back = [tuple(p[k] - normal[k] * half for k in range(3)) for p in corners]
        self.hull([back, front], rot, at)

    def merge(self, other, rot=None, at=(0, 0, 0), scale=1.0, mirror=False):
        for tri in other.triangles:
            points = [(p[0] * scale * (-1 if mirror else 1), p[1] * scale, p[2] * scale) for p in tri]
            points = self._place(points, rot, at)
            self.triangles.append(tuple(points[::-1] if mirror else points))

    def mirrored(self):
        """Append a copy reflected across the x=0 plane."""
        self.triangles.extend(tuple((-p[0], p[1], p[2]) for p in tri[::-1]) for tri in list(self.triangles))
        return self

    # -- output ----------------------------------------------------------
    def component(self, name, material):
        verts, normals, tris = [], [], []
        for tri in self.triangles:
            normal = _cross(_sub(tri[1], tri[0]), _sub(tri[2], tri[0]))
            if _dot(normal, normal) < 1e-16:
                continue
            normal = _fmt(_unit(normal))
            start = len(verts)
            verts.extend(_fmt(p) for p in tri)
            normals.extend((normal, normal, normal))
            tris.extend((start, start + 1, start + 2))
        return {"name": name, "children": [], "components": [
            {"type": "Transform", "values": "0,0,0,0,0,0,1,1,1,1"},
            {"type": "MeshRenderer", "materials": [material]},
            {"type": "MeshFilter", "verts": verts, "tris": tris, "normals": normals, "subMeshes": [
                {"IndexStart": 0, "IndexCount": len(tris), "Topology": "Triangles", "BaseVertex": 0}]},
        ]}


def _fmt(values):
    return ",".join(f"{value:.4f}".rstrip("0").rstrip(".") if abs(value) > 5e-5 else "0" for value in values)


def _ear_clip(outline):
    """Triangulate a simple counter-clockwise polygon. Returns index triples."""
    indices = list(range(len(outline)))
    result = []

    def convex(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 1e-12

    def inside(p, a, b, c):
        d1 = (p[0] - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (p[1] - b[1])
        d2 = (p[0] - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (p[1] - c[1])
        d3 = (p[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (p[1] - a[1])
        negative = d1 < -1e-12 or d2 < -1e-12 or d3 < -1e-12
        positive = d1 > 1e-12 or d2 > 1e-12 or d3 > 1e-12
        return not (negative and positive)

    guard = 0
    while len(indices) > 3 and guard < 10000:
        guard += 1
        for n in range(len(indices)):
            i, j, k = indices[n - 1], indices[n], indices[(n + 1) % len(indices)]
            a, b, c = outline[i], outline[j], outline[k]
            if not convex(a, b, c):
                continue
            if any(inside(outline[m], a, b, c) for m in indices if m not in (i, j, k)):
                continue
            result.append((i, j, k))
            indices.pop(n)
            break
        else:
            break
    if len(indices) == 3:
        result.append(tuple(indices))
    return result


def _scale(scale, owner):
    """A scale as given, checked: a number, or three numbers as a tuple."""
    if isinstance(scale, (tuple, list)):
        if len(scale) != 3 or not all(isinstance(v, Real) for v in scale):
            raise ValueError(f'{owner}: scale must be one number or three (x, y, z), not {scale!r}.')
        return tuple(scale)
    if isinstance(scale, bool) or not isinstance(scale, Real):
        raise ValueError(f'{owner}: scale must be one number or three (x, y, z), not {scale!r}.')
    return scale


class Node:
    """A named transform with meshes per material and child nodes."""

    def __init__(self, name, at=(0, 0, 0), rot=None, scale=1.0):
        """`scale` is one number, or `(x, y, z)` for a node that rests stretched along its own axes."""
        self.name = name
        self.at = tuple(at)
        self.rot = rot
        self.scale = _scale(scale, f'Node {name!r}')
        self.shapes = {}
        self.children = []
        self.components = []

    def shape(self, material=BODY):
        return self.shapes.setdefault(material, Shape())

    def add(self, child):
        self.children.append(child)
        return child

    def child(self, name, at=(0, 0, 0), rot=None, scale=1.0):
        return self.add(Node(name, at, rot, scale))

    def tween(self, signal, script, restore=None):
        """Run a scripted tween on this node when a level event fires.

        `script` is a list of steps: ('T'|'R'|'S', start, end, seconds) or
        ('W', seconds). Steps play one after another. The node should rest at
        the first step's start value, because nothing is applied until the
        event fires. Rotations are local Euler degrees blended by the shortest
        arc, so keep each step under 180 degrees.

        `restore`: seconds to wait after the last step before every property
        the script moves jumps (0.01 s) back to its value at rest, so the prop
        ends the run as it began. A level played again without relaunching the
        game starts from the state the last run left (docs/worlds.md, "Set
        pieces must survive a replay"). Choose a moment when the part is out
        of the player's view (behind the player) and its culling range is
        still awake. Not on a switch the player must read (a wall, a pane over
        an obstacle): the wait makes the script long, and a restart breaks
        waits inside a script (docs/worlds.md, "Set pieces must survive a
        restart"); make each change its own event instead.
        """
        if restore is not None:
            script = list(script) + restore_steps(self, script, restore)
        parts = []
        for step in script:
            if step[0] == 'W':
                parts.append(f'W{step[1]:.4g};')
            else:
                kind, start, end, seconds = step
                parts.append(f'{kind}{self.name};{_fmt(start)};{_fmt(end)};{max(seconds, .01):.4g};')
        self.components.extend((
            {'type': 'ScriptedTween', 'Name': f'{signal}{self.name}', 'Script': ''.join(parts)},
            {'type': 'LevelEventReceiver', 'EventId': signal, 'ActionType': 'ScriptedTweenTrigger'},
        ))
        return self

    def transform_values(self):
        q = quaternion(self.rot) if self.rot is not None else (0, 0, 0, 1)
        scale = self.scale if isinstance(self.scale, (tuple, list)) else (self.scale,) * 3
        return _fmt((*self.at, *q, *scale))

    def to_json(self):
        labels = {BODY: "Plate", GLOW: "Lumen", INVERT: "Ember", STONE: "Stone",
                  ENEMY: "Armour", ENEMY_GLOW: "Lens"}
        children = [shape.component(f"{self.name} {labels.get(material) or material.rsplit('LiveMat_', 1)[-1]}", material)
                    for material, shape in self.shapes.items() if shape.triangles]
        children.extend(child.to_json() for child in self.children)
        return {"name": self.name, "children": children,
                "components": [{"type": "Transform", "values": self.transform_values()}, *self.components]}

    def triangle_count(self):
        return sum(len(s.triangles) for s in self.shapes.values()) + sum(c.triangle_count() for c in self.children)

    def world_triangles(self, parent_rot=IDENTITY, parent_at=(0, 0, 0), parent_scale=1.0, pose=None):
        """Yield (material, triangle) in root space. `pose` overrides node transforms by name."""
        at, rot, scale = self.at, self.rot or IDENTITY, self.scale
        if pose and self.name in pose:
            override = pose[self.name]
            at = override.get("at", at)
            rot = override.get("rot", rot)
            scale = override.get("scale", scale)
        world_rot = _mul(parent_rot, rot)
        offset = _apply(parent_rot, tuple(v * parent_scale for v in at))
        world_at = tuple(parent_at[k] + offset[k] for k in range(3))
        if isinstance(scale, (tuple, list)):
            # Stretched along its own axes: the stretch goes into the matrix (its columns), which the
            # children inherit, as Unity's transform hierarchy does. `parent_rot` may itself be such a matrix.
            scale = _scale(scale, f'Node {self.name!r}')
            world_rot = tuple(tuple(world_rot[i][j] * scale[j] * parent_scale for j in range(3)) for i in range(3))
            scale = parent_scale = 1.0
        world_scale = parent_scale * scale
        for material, shape in self.shapes.items():
            for tri in shape.triangles:
                yield material, tuple(
                    tuple(world_at[k] + _apply(world_rot, p)[k] * world_scale for k in range(3)) for p in tri)
        for child in self.children:
            yield from child.world_triangles(world_rot, world_at, world_scale, pose)


def restore_steps(node, script, wait):
    """Steps that put back, after `wait` seconds, every property `script` leaves away from its value at rest: the
    node's own position and scale, and for a turn the first turn step's start (a node rests there)."""
    rest, last = {}, {}
    for step in script:
        if step[0] in ('T', 'R', 'S'):
            rest.setdefault(step[0], step[1])
            last[step[0]] = step[2]
    rest['T'] = node.at
    if 'S' in rest:
        rest['S'] = node.scale if isinstance(node.scale, (tuple, list)) else (node.scale,) * 3
    out = [('W', max(.01, wait))]
    for kind, end in last.items():
        here = end if isinstance(end, (tuple, list)) else (end,) * 3
        if max(abs(a - b) for a, b in zip(here, rest[kind])) > 1e-6:
            out.append((kind, tuple(here), tuple(rest[kind]), .01))
    return out if len(out) > 1 else []


def script_seconds(script):
    """Total length of a tween script, waits included: a list of steps as `Node.tween` takes them, or the serialized
    text the exporter writes ('W0.5;SName;1,1,1;0,0,0;0.04;...'). A restart part-way through a level may leave a
    script running on into the next run (docs/worlds.md, "Set pieces must survive a restart"), so a switch that must
    land on its moment is its own short script."""
    if not isinstance(script, str):
        return sum(step[1] if step[0] == 'W' else step[3] for step in script)
    fields, total, index = script.rstrip(';').split(';'), 0.0, 0
    while index < len(fields):
        if fields[index][:1] == 'W':
            total += float(fields[index][1:])
            index += 1
        elif index + 3 < len(fields):
            total += float(fields[index + 3])
            index += 4
        else:
            break
    return total


def long_scripts(art, limit):
    """[(seconds, prop key, node name, event id)] of every tween script in a level's art longer than `limit` seconds."""
    found = []

    def walk(key, node):
        listens = [c['EventId'] for c in node.get('components', ()) if c.get('type') == 'LevelEventReceiver']
        for component in node.get('components', ()):
            if component.get('type') == 'ScriptedTween':
                seconds = script_seconds(component['Script'])
                if seconds > limit:
                    found.append((seconds, key, node['name'], listens[0] if listens else None))
        for child in node.get('children', ()):
            walk(key, child)

    for model in art.get('propsDictionary', ()):
        walk(model['key'], model['object'])
    return sorted(found, reverse=True)


def prop(key, root):
    """Wrap a node tree as a propsDictionary entry. The root keeps an identity transform."""
    holder = {"name": key, "components": [{"type": "Transform", "values": "0,0,0,0,0,0,1,1,1,1"}],
              "children": [root.to_json()]}
    return {"key": key, "object": holder}


def yaw_to(dx, dz):
    """Degrees of yaw that turn +z toward (dx, dz)."""
    return atan2(dx, dz) * 180 / pi
