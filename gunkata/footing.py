"""Mirror visible support surfaces into native collision chunks under placed targets."""
from collections import defaultdict
from dataclasses import replace
from itertools import product
from math import floor, isfinite, sqrt

from .terrain import ROAD_Y, SLICE

HEIGHT_TOLERANCE = .12
MATCH_TOLERANCE = .015
EPSILON = 1e-8
IDENTITY = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0))


def _numbers(value):
    return tuple(map(float, value.split(','))) if isinstance(value, str) else tuple(value)


def _matrix(position, rotation, scale):
    length = sqrt(sum(value * value for value in rotation))
    x, y, z, w = (value / length for value in rotation) if length > EPSILON else (0, 0, 0, 1)
    basis = ((1 - 2 * (y*y + z*z), 2 * (x*y - w*z), 2 * (x*z + w*y)),
             (2 * (x*y + w*z), 1 - 2 * (x*x + z*z), 2 * (y*z - w*x)),
             (2 * (x*z - w*y), 2 * (y*z + w*x), 1 - 2 * (x*x + y*y)))
    return tuple(tuple(value * factor for value, factor in zip(row, scale)) + (offset,)
                 for row, offset in zip(basis, position))


def _apply(transform, vector):
    x, y, z = vector
    return tuple(a*x + b*y + c*z + d for a, b, c, d in transform)


def _combine(parent, child):
    columns = tuple(zip(*child))
    return tuple(tuple(sum(a * b for a, b in zip(row[:3], column)) for column in columns[:3]) +
                 (sum(a * b for a, b in zip(row[:3], columns[3])) + row[3],)
                 for row in parent)


def _triangles(vertices, indices):
    for i in range(0, len(indices), 3):
        yield tuple(vertices[index] for index in indices[i:i + 3])


def _animated(node):
    return (any(part['type'] in ('ScriptedTween', 'LevelEventReceiver') for part in node.get('components', ())) or
            any(_animated(child) for child in node.get('children', ())))


def _prop_faces(node, transform, collider=False):
    components = {part['type']: part for part in node.get('components', ())}
    if 'Transform' in components:
        raw = _numbers(components['Transform']['values'])
        transform = _combine(transform, _matrix(raw[:3], raw[3:7], raw[7:]))
    collider = collider or node.get('name', '').casefold() == 'colliders' or 'MeshCollider' in components
    mesh = components.get('MeshFilter')
    if mesh and (collider or 'MeshRenderer' in components):
        vertices = [_apply(transform, _numbers(value)) for value in mesh['verts']]
        indices = mesh['tris']
        for submesh in mesh.get('subMeshes', ({'IndexStart': 0, 'IndexCount': len(indices)},)):
            start = submesh['IndexStart']
            base = submesh.get('BaseVertex', 0)
            faces = _triangles(vertices, [base + i for i in indices[start:start + submesh['IndexCount']]])
            for triangle in faces:
                yield collider, triangle
    for child in node.get('children', ()):
        yield from _prop_faces(child, transform, collider)


def _native_faces(chunk, origin):
    vertices = [tuple(a + b for a, b in zip(_numbers(vertex), origin)) for vertex in chunk['verts']]
    yield from _triangles(vertices, chunk['tris'])


def _floor_face(triangle):
    a, b, c = triangle
    ux, uy, uz = (b[i] - a[i] for i in range(3))
    vx, vy, vz = (c[i] - a[i] for i in range(3))
    nx, ny, nz = uy*vz - uz*vy, uz*vx - ux*vz, ux*vy - uy*vx
    if abs(ny) <= EPSILON or ny*ny < .72 * (nx*nx + ny*ny + nz*nz):
        return None
    # Native floor faces all use the upward winding.
    return triangle if ny > 0 else (a, c, b)


def _height(face, x, z):
    a, b, c = face
    ux, uz = b[0] - a[0], b[2] - a[2]
    vx, vz = c[0] - a[0], c[2] - a[2]
    rx, rz = x - a[0], z - a[2]
    area = ux*vz - uz*vx
    u, v = (rx*vz - rz*vx) / area, (ux*rz - uz*rx) / area
    if min(u, v, 1 - u - v) < -EPSILON:
        return None
    return a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1])


def _rounded(point):
    return tuple(round(value, 6) for value in point)


def _key(face):
    return tuple(sorted(map(_rounded, face)))


class _SupportIndex:
    def __init__(self):
        self.cells = defaultdict(list)

    def add(self, group, triangle):
        face = _floor_face(triangle)
        if face is None:
            return
        for x, z in product(*(range(floor(min(axis) / SLICE), floor(max(axis) / SLICE) + 1)
                               for axis in (tuple(v[0] for v in face), tuple(v[2] for v in face)))):
            self.cells[x, z].append((group, face))

    def at(self, x, z):
        return self.cells.get((floor(x / SLICE), floor(z / SLICE)), ())

    def supports(self, point, tolerance):
        x, y, z = point
        for _, face in self.at(x, z):
            height = _height(face, x, z)
            if height is not None and abs(height - y) <= tolerance:
                return True
        return False


def _select_visible(stage, geometry):
    supports, collisions = _SupportIndex(), _SupportIndex()
    panels = defaultdict(list)
    for piece in geometry.get('chunkSlices', ()):
        group = ('slice', piece['id'])
        for face in _native_faces(piece, (0, 0, SLICE * int(piece['id']))):
            if upward := _floor_face(face):
                supports.add(group, upward)
                panels[group].append(upward)
    models = {entry['key']: entry['object'] for entry in stage.art.get('propsDictionary', ())}
    static = list(stage.art.get('staticProps', ()))
    static.extend(member for group in stage.art.get('staticCullingRanges', ()) for member in group['members'])
    seen = set()
    for entry in static:
        group = (entry['name'], entry['point'], entry['scale'])
        if group in seen or entry['name'] not in models or _animated(models[entry['name']]):
            continue
        seen.add(group)
        pose = _numbers(entry['point'])
        transform = _matrix(pose[:3], pose[3:], _numbers(entry['scale']))
        for collider, face in _prop_faces(models[entry['name']], transform):
            if collider:
                collisions.add(group, face)
            elif upward := _floor_face(face):
                supports.add(group, upward)
                panels[group].append(upward)
    for chunk in geometry.get('chunkData', ()):
        origin = tuple(SLICE * int(value) for value in chunk['id'].split(','))
        for face in _native_faces(chunk, origin):
            collisions.add(chunk['id'], face)
    return supports, collisions, panels


def _same_panel(seed, face):
    if len(set(map(_rounded, seed)).intersection(map(_rounded, face))) < 2:
        return False
    # Accept the neighboring triangle of the same ledge, not a lower step or wall.
    a, b, c = seed
    ux, uz = b[0] - a[0], b[2] - a[2]
    vx, vz = c[0] - a[0], c[2] - a[2]
    area = ux*vz - uz*vx
    for x, y, z in face:
        rx, rz = x - a[0], z - a[2]
        u, v = (rx*vz - rz*vx) / area, (ux*rz - uz*rx) / area
        if abs(y - (a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1]))) > MATCH_TOLERANCE:
            return False
    return True


def _clip(polygon, axis, boundary, side):
    output = []
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        da, db = (a[axis] - boundary) * side, (b[axis] - boundary) * side
        if da >= 0:
            output.append(a)
        if (da < 0 < db) or (db < 0 < da):
            t = da / (da - db)
            point = [a[i] + t * (b[i] - a[i]) for i in range(3)]
            point[axis] = boundary
            output.append(tuple(point))
    return output


def _chunk_pieces(triangle):
    triangle = tuple(map(_rounded, triangle))

    def bounds(axis):
        low, high = min(axis), max(axis)
        first = floor(low / SLICE)
        last = first if high - low <= EPSILON else floor((high - EPSILON) / SLICE)
        return range(first, last + 1)

    for index in product(*map(bounds, zip(*triangle))):
        if not (-3 <= index[0] <= 2 and -3 <= index[1] <= 2):
            continue
        polygon = list(triangle)
        for axis, cell in enumerate(index):
            polygon = _clip(polygon, axis, cell * SLICE, 1)
            polygon = _clip(polygon, axis, (cell + 1) * SLICE, -1)
        for i in range(1, len(polygon) - 1):
            if face := _floor_face((polygon[0], polygon[i], polygon[i + 1])):
                yield index, face


def _covered_face(face, collisions):
    centroid = tuple(sum(axis) / 3 for axis in zip(*face))
    return all(collisions.supports(point, MATCH_TOLERANCE) for point in (*face, centroid))


def _eligible_positions(draft):
    moving = {sequence['name'] for sequence in draft.get('target_sequences', ())
              if any(action['enemyAction'] == 'EnemyActionMove' for action in sequence['enemySequence'])}
    for event in draft['events']:
        point = event.get('target_position')
        if (event['kind'] == 'target' and point is not None and
                not event.get('target_no_ground') and not event.get('target_motion') and
                event.get('target_sequence') not in moving and len(point) == 3 and
                all(isfinite(value) for value in point) and point[1] > ROAD_Y + .18):
            yield point


def _append(chunk, origin, face):
    first = len(chunk['verts'])
    for point in face:
        fields = (round(value - base, 6) for value, base in zip(point, origin))
        chunk['verts'].append(','.join(f'{value:g}' for value in fields))
    chunk['tris'].extend(range(first, first + 3))
    chunk['meshSizes'][-1] += 3


def add_perch_colliders(stage, draft):
    """Return a stage with native colliders only where a raised target has visible footing."""
    points = tuple(_eligible_positions(draft))
    geometry = stage.geometry
    if not points or not geometry:
        return stage
    visible, collisions, panels = _select_visible(stage, geometry)
    selected = {}
    for x, y, z in points:
        closest = None
        for group, face in visible.at(x, z):
            height = _height(face, x, z)
            if height is None or abs(height - y) > HEIGHT_TOLERANCE:
                continue
            if closest is None or abs(height - y) < abs(closest[0] - y):
                closest = height, group, face
        if closest is None or collisions.supports((x, closest[0], z), MATCH_TOLERANCE):
            continue
        _, group, seed = closest
        for panel in panels[group]:
            if _same_panel(seed, panel):
                selected.setdefault(_key(panel), panel)
    if not selected:
        return stage

    chunks = {piece['id']: piece for piece in geometry.get('chunkData', ())}
    updated = {}
    processed = set()
    for face in selected.values():
        for index, part in _chunk_pieces(face):
            signature = _key(part)
            if signature in processed or _covered_face(part, collisions):
                continue
            processed.add(signature)
            identifier = ','.join(map(str, index))
            if identifier not in updated:
                previous = chunks.get(identifier, {'id': identifier, 'verts': [], 'tris': [], 'meshSizes': [0, 0]})
                updated[identifier] = {**previous, 'verts': list(previous['verts']), 'tris': list(previous['tris']),
                                       'meshSizes': list(previous['meshSizes'] or [0, 0])}
            _append(updated[identifier], tuple(SLICE * value for value in index), part)
    if not updated:
        return stage
    chunks.update(updated)
    ordered = sorted(chunks.values(), key=lambda piece: tuple(reversed(tuple(map(int, piece['id'].split(','))))))
    return replace(stage, geometry={**geometry, 'chunkData': ordered})
