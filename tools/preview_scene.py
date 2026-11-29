"""Gunkata simulator: render a built level ZIP from where the player's head is.

    python3 tools/preview_scene.py "local-scenes/Name.zip" out.png --encounters --times 54 55 56 57
    python3 tools/preview_scene.py "local-scenes/Name.zip" out.png --encounters --motion-event EVENT

It draws the level's own meshes and tweens, not the game's art or shaders."""
import argparse
from collections import defaultdict
from dataclasses import dataclass
from itertools import chain
import json
import math
import os
import subprocess
from pathlib import Path
import zipfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# The mapper tag the exporter writes, and the one it wrote before the project was renamed.
MAPPERS = ('Gunkata', 'WhipFit')

if __package__:
    from .target_pose import pose, sequence_moves, target_position
else:
    from target_pose import pose, sequence_moves, target_position


WINDOWS_FONTS = Path(os.environ.get('WINDIR', r'C:\Windows')) / 'Fonts'
BODY_FONTS = ('DejaVuSans.ttf', '/System/Library/Fonts/Avenir Next.ttc',
              WINDOWS_FONTS / 'segoeui.ttf')
MONO_FONTS = ('DejaVuSansMono.ttf', '/System/Library/Fonts/Menlo.ttc',
              WINDOWS_FONTS / 'consola.ttf')
MAX_JSON_SIZE = 64 * 1024 * 1024


def font(candidates, size):
    for candidate in candidates:
        try:
            return ImageFont.truetype(str(candidate), size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def record(archive, name):
    member = archive.getinfo(name)
    if member.file_size > MAX_JSON_SIZE:
        raise ValueError(f'{name} exceeds the 64 MiB JSON limit.')
    return json.loads(archive.read(member))


def values(text):
    return np.fromstring(text, sep=',') if isinstance(text, str) else np.asarray(text, dtype=float)


def rotation(q):
    n = np.linalg.norm(q)
    if n < 1e-10:
        return np.eye(3)
    x, y, z, w = q / n
    return np.array([
        [1 - 2 * (y*y + z*z), 2 * (x*y - z*w), 2 * (x*z + y*w)],
        [2 * (x*y + z*w), 1 - 2 * (x*x + z*z), 2 * (y*z - x*w)],
        [2 * (x*z - y*w), 2 * (y*z + x*w), 1 - 2 * (x*x + y*y)],
    ])


def matrix(position, quat, scale):
    output = np.eye(4)
    output[:3, :3] = rotation(quat) * scale
    output[:3, 3] = position
    return output


@dataclass(frozen=True)
class Node:
    name: str
    transform: np.ndarray
    meshes: tuple
    children: tuple
    signals: tuple


def parse_node(node):
    parts = defaultdict(list)
    for part in node.get('components', []):
        parts[part['type']].append(part)
    transform = values(parts['Transform'][0]['values']) if parts['Transform'] else values('0,0,0,0,0,0,1,1,1,1')
    mesh_parts = []
    if parts['MeshFilter'] and parts['MeshRenderer'] and node['name'] != 'Colliders':
        mesh = parts['MeshFilter'][0]
        verts = np.array([values(vertex) for vertex in mesh['verts']])
        indices = np.asarray(mesh['tris'], dtype=int)
        materials = parts['MeshRenderer'][0]['materials']
        for index, group in enumerate(mesh['subMeshes']):
            start = group['IndexStart']; end = start + group['IndexCount']
            if end > start:
                triangles = verts[(indices[start:end] + group.get('BaseVertex', 0)).reshape(-1, 3)]
                material = materials[min(index, len(materials) - 1)] if materials else ''
                mesh_parts.append((triangles, material))
    names = tuple(part['EventId'] for part in parts['LevelEventReceiver']
                  if part.get('ActionType') == 'ScriptedTweenTrigger')
    signals = tuple((name, part['Script']) for name in names for part in parts['ScriptedTween'])
    return Node(node['name'], transform, tuple(mesh_parts),
                tuple(parse_node(child) for child in node.get('children', [])
                      if child['name'] != 'Colliders'), signals)


def all_signals(node):
    yield from node.signals
    for child in node.children:
        yield from all_signals(child)


def payload_event(payload):
    if isinstance(payload, str):
        try:
            parsed = json.loads(payload)
        except json.JSONDecodeError:
            return payload
        return payload_event(parsed)
    if isinstance(payload, dict):
        return next((payload[key] for key in ('eventId', 'EventId', 'name') if key in payload), '')
    return ''


def tween_values(scripts, signals, at):
    overrides = {}
    for signal, script in scripts:
        starts = [start for start in signals.get(signal, []) if start <= at]
        if not starts:
            continue
        progress = at - max(starts)
        fields = script.rstrip(';').split(';')
        index = 0
        while index < len(fields):
            step = fields[index]
            opcode = step[0]
            if opcode == 'W':
                progress -= float(step[1:]); index += 1
                if progress < 0:
                    break
                continue
            if opcode not in ('T', 'R', 'S') or index + 3 >= len(fields):
                raise ValueError(f'Unhandled tween action {step!r}; inspect serialized script.')
            origin, end = map(values, fields[index + 1:index + 3])
            duration = float(fields[index + 3])
            portion = min(1, max(0, progress / duration)) if duration > 0 else 1
            overrides[(opcode, step[1:].split('/')[-1])] = origin + portion * (end - origin)
            progress -= duration; index += 4
            if progress < 0:
                break
    return overrides


def euler_rotation(degrees):
    x, y, z = map(math.radians, degrees)
    cx, sx = math.cos(x), math.sin(x)
    cy, sy = math.cos(y), math.sin(y)
    cz, sz = math.cos(z), math.sin(z)
    rx = np.array([(1, 0, 0), (0, cx, -sx), (0, sx, cx)])
    ry = np.array([(cy, 0, sy), (0, 1, 0), (-sy, 0, cy)])
    rz = np.array([(cz, -sz, 0), (sz, cz, 0), (0, 0, 1)])
    return ry @ rx @ rz


def transformed(node, parent, overrides):
    properties = node.transform
    place = overrides.get(('T', node.name), properties[:3])
    scale = overrides.get(('S', node.name), properties[7:])
    local = matrix(place, properties[3:7], scale)
    if (angles := overrides.get(('R', node.name))) is not None:
        local[:3, :3] = euler_rotation(angles) * scale
    world = parent @ local
    for triangles, material in node.meshes:
        yield triangles @ world[:3, :3].T + world[:3, 3], material
    for child in node.children:
        yield from transformed(child, world, overrides)


def chart_name(level, difficulty=None):
    maps = level.get('maps', ())
    if difficulty is None and maps:
        return next((name for name in maps if name.startswith('Normal/')), maps[0])
    default = level.get('difficulty', 'Normal')
    wanted = difficulty or default
    for name in maps:
        prefix, separator, _ = name.partition('/')
        if (prefix if separator else default) == wanted:
            return name
    raise ValueError(f'This package has no {wanted} chart.')


class Scene:
    def __init__(self, package, *, encounters=False, difficulty=None):
        self.encounters = encounters
        self.pop_grace = .55        # a pop-in is written a beat ahead of the beat it is shot on (two at fast tempos)
        with zipfile.ZipFile(package) as archive:
            self.level = record(archive, 'level.pw')
            beat = 60 / float(self.level.get('tempo') or 120)
            # chartkit places a pop-in whole beats early, never less than half a second.
            self.pop_grace = max(1, math.ceil(.5 / beat - .05)) * beat + .05
            if self.level.get('version') != '0.4' or self.level.get('mapper') not in MAPPERS:
                raise ValueError('Choose a v0.4 ZIP exported by Gunkata (or by WhipFit, its former name).')
            art = record(archive, self.level['sharedLevelArt'])
            beat_name = chart_name(self.level, difficulty)
            event = record(archive, beat_name + '.pw_event')
            self.beat_data = record(archive, beat_name + '.pw_beat')['beatData']
            if encounters:
                dictionary = record(archive, self.level['sequenceDictionary'])
                self.target_lifetimes = {
                    item['name']: max((float(a['properties']['SequenceStartTime']) +
                                       float(a['properties']['Duration']) for a in item['enemySequence']), default=0)
                    for item in dictionary['sequences']
                }
            geo = record(archive, beat_name + '.pw_geo')
            with archive.open(self.level['songLocation']) as audio:
                header = audio.read(64)
        rate_pos = header.find(b'\x01vorbis') + 12
        rate = int.from_bytes(header[rate_pos:rate_pos+4], 'little')
        if not header.startswith(b'OggS') or rate_pos < 12 or rate <= 0:
            raise ValueError('Expected a Gunkata ZIP with an Ogg Vorbis soundtrack.')
        self.colors = art['colors']
        self.duration = float(self.level['songLength'])
        self.models = {entry['key']: parse_node(entry['object']) for entry in art['propsDictionary']}
        events = defaultdict(list)
        for track in event['eventsData']:
            if track['track'] == 'Event':
                for cue in track['events']:
                    events[payload_event(cue['payload'])].append(float(cue['startSample']) / rate)
        self.events = dict(events)
        self.placements = []
        placement_ranges = defaultdict(list)
        for mode in ('static', 'dynamic'):
            for prop in art.get(mode + 'Props', []):
                identity = prop['name'], prop['point'], prop['scale']
                placement_ranges[identity].append((-math.inf, math.inf))
            for group in art.get(mode + 'CullingRanges', []):
                window = tuple(map(int, group['range'].split(',')))
                for prop in group['members']:
                    identity = prop['name'], prop['point'], prop['scale']
                    placement_ranges[identity].append(window)
        for (name, point_text, scale_text), windows in placement_ranges.items():
            point = values(point_text); scale = values(scale_text)
            model = self.models[name]
            self.placements.append((name, point[:3], matrix(point[:3], point[3:], scale),
                                    model, tuple(all_signals(model)), windows))
        self.world = []
        slices = [item for item in geo.get('chunkSlices', []) if item['verts']]
        chunks = slices or [item for item in geo.get('chunkData', []) if item['verts']]
        for chunk in chunks:
            offset = (0, 0, 16 * int(chunk['id'])) if slices else values(chunk['id']) * 16
            verts = np.asarray([values(vert) for vert in chunk['verts']]) + offset
            indices = np.asarray(chunk['tris'], dtype=int).reshape(-1, 3)
            self.world.append((verts[indices], 'world', f'World {chunk["id"]}'))

        if encounters:
            self.target_moves = sequence_moves(package, self.level['sequenceDictionary'])
            # An enemy appears `lead` seconds before its cue and is at its action point on the cue.
            self.target_leads = {}
            with zipfile.ZipFile(package) as archive:
                for sequence in record(archive, self.level['sequenceDictionary'])['sequences']:
                    ends = [float(a['properties'].get('SequenceStartTime', 0)) + float(a['properties'].get('Duration', 0))
                            for a in sequence['enemySequence']]
                    self.target_leads[sequence['name']] = float(sequence.get('playerActionLerp', 0)) * max(ends, default=0)

    def target_markers(self, at):
        """Project unshot target markers until the last authored sequence action ends."""
        if not self.encounters:
            return
        # Original marker geometry. Head and shoulders keep the
        # approximate height readable against the actual architecture.
        sections = ((0, .14, .11), (.78, .18, .13), (1.34, .27, .14), (1.48, .11, .09),
                    (1.55, .15, .14), (1.77, .14, .13), (1.82, .07, .08))
        shape = []
        rings = [np.array([(w * math.cos(i * math.pi / 3), h, d * math.sin(i * math.pi / 3))
                           for i in range(6)]) for h, w, d in sections]
        for low, high in zip(rings, rings[1:]):
            for i in range(6):
                j = (i + 1) % 6
                shape.extend(((low[i], high[i], high[j]), (low[i], high[j], low[j])))
        proxy = np.asarray(shape)
        for row in self.beat_data:
            cue = float(row['time'])
            if cue > at + 4:
                break
            for target in row['targets']:
                name = target['enemySequence']
                lead = self.target_leads.get(name, 0.0)
                # Shown from the moment the game spawns it until just after the player should have dealt with it.
                gone = cue + (.2 if target['enemyType'] == 'Shield' else .15 if lead else self.pop_grace)
                if not cue - lead <= at <= gone:
                    continue
                foot, facing = target_position(target, cue)
                moves = self.target_moves.get(name, ())
                move = pose(moves, at - (cue - lead)) - pose(moves, lead)
                yield (proxy + move) @ facing.T + foot, 'target marker', target['enemyType']

    # -- the game's own obstacles ------------------------------------------
    RISE_KEYS = ((0.0, 0.0), (0.811, 0.322), (1.0, 1.0))      # DynamicObstacleRise curve, from the game data
    PILLAR_X = {'Left': -.375, 'Right': .375, 'Center': 0.0, 'FarLeft': -.6, 'FarRight': .6,
                'EvenMoreLeft': -.7, 'EvenMoreRight': .7}

    @staticmethod
    def _box(lo, hi):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        c = [np.array(p, dtype=float) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                                (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
        quads = ((0, 1, 2, 3), (5, 4, 7, 6), (4, 0, 3, 7), (1, 5, 6, 2), (3, 2, 6, 7), (4, 5, 1, 0))
        return [tri for q in quads for tri in ((c[q[0]], c[q[1]], c[q[2]]), (c[q[0]], c[q[2]], c[q[3]]))]

    @classmethod
    def collider_boxes(cls, o, z):
        """The boxes a pillar or bar collides with, as (low corner, high corner) pairs."""
        if o['type'] == 'Sidestep':
            x = cls.PILLAR_X[o['placement']] if 'placement' in o else float(o['localOffset'].split(',')[0])
            return [((x - .375, 0, z - .375), (x + .375, 4.0, z + .375))]
        low = 1.375 if o['type'] == 'LimboShort' else 1.525
        return [((-2, low, z - .375), (2, low + .75, z + .375)),
                ((-2, 0, z - .375), (-1.25, 2, z + .375)), ((1.25, 0, z - .375), (2, 2, z + .375))]

    def player(self, at, eye_y):
        """Where a player who dodges everything has their head: (sideways lean, eye height).

        Leans half a metre away from each pillar and squats under each bar, easing in
        over half a second and out over four tenths, the way a body does.
        """
        lean, height = 0.0, eye_y
        if not self.encounters:
            return lean, height
        for row in self.beat_data:
            cue = float(row['time'])
            if cue < at - .5 or cue > at + .6:
                continue
            weight = max(0.0, min(1.0, (at - (cue - .55)) / .45)) if at < cue else max(0.0, 1 - (at - cue - .1) / .4)
            weight = min(1.0, weight)
            for o in (*row['obstacles'], *row.get('dynamicObstacles', ())):
                if o['type'] == 'Sidestep':
                    x = self.PILLAR_X[o['placement']] if 'placement' in o else float(o['localOffset'].split(',')[0])
                    away = (-1 if x > 0 else 1) * (.375 + abs(x) * 0 + .2) + x
                    lean += (away - lean) * weight
                else:
                    under = (1.375 if o['type'] == 'LimboShort' else 1.525) - .25
                    height += (min(height, under) - height) * weight
        return lean, height

    def obstacles(self, at, speed=3.0):
        """The game's pillars and bars at collider size: exactly what the player has to clear.

        Ordinary obstacles stand from far away. Rising ones (which only the Rocks set
        can do) stay buried and come up on the game's own curve over the two seconds
        before their cue.
        """
        if not self.encounters:
            return
        rises = self.level.get('obstacleSet') == 'Rocks'
        for row in self.beat_data:
            cue = float(row['time'])
            if cue < at - 1 or cue > at + 40:
                continue
            z = cue * speed + .5
            entries = [(o, 0.0) for o in row['obstacles']]
            for o in row.get('dynamicObstacles', ()):
                sink = 0.0
                if rises:
                    u = min(1.0, max(0.0, (at - (cue - 2.0)) / 2.0))
                    sink = -4.5 * (1 - float(np.interp(u, [k[0] for k in self.RISE_KEYS], [k[1] for k in self.RISE_KEYS])))
                entries.append((o, sink))
            for o, sink in entries:
                for lo, hi in self.collider_boxes(o, z):
                    lo, hi = (lo[0], lo[1] + sink, lo[2]), (hi[0], hi[1] + sink, hi[2])
                    if hi[1] > 0:
                        # Drawn 4 mm inside the true faces, so a shell built to exactly collider size hides it
                        # cleanly and does not flicker against it.
                        lo = (lo[0] + .004, max(lo[1], 0), lo[2] + .004)
                        hi = (hi[0] - .004, hi[1] - .004, hi[2] - .004)
                        yield np.asarray(self._box(lo, hi)), 'obstacle', o['type']

    def camera_sweep(self, *, speed, eye_y):
        """Report conservative mesh broad-phase contacts around the forward camera route."""
        contacts = set()

        def inspect(triangles, name, lo_z, hi_z, label):
            minimum, maximum = triangles.min(axis=1), triangles.max(axis=1)
            overlaps = (minimum <= (0.17, eye_y + 0.2, hi_z)).all(axis=1) & (
                maximum >= (-0.17, eye_y - 0.2, lo_z)).all(axis=1)
            if overlaps.any():
                contacts.add((label, name, round(float(minimum[overlaps, 2].min()) / speed, 3),
                              round(float(maximum[overlaps, 2].max()) / speed, 3)))

        for triangles, _, name in self.world:
            inspect(triangles, name, -0.24, self.duration * speed + 0.24, 'static')
        for name, _, transform, node, scripts, _ in self.placements:
            if not scripts:
                for triangles, _ in transformed(node, transform, {}):
                    inspect(triangles, name, -0.24, self.duration * speed + 0.24, 'static')
                continue
            for at in np.arange(0, self.duration, 0.1):
                z = at * speed
                changes = tween_values(scripts, self.events, at)
                for triangles, _ in transformed(node, transform, changes):
                    inspect(triangles, name, z - 0.24, z + 0.24, '10 Hz moving')
        return sorted(contacts)

    def geometry(self, at, reference_z):
        yield from self.world
        view_slice = math.floor(reference_z / 16)
        for name, center, transform, node, scripts, windows in self.placements:
            if not any(lo <= view_slice <= hi for lo, hi in windows):
                continue
            if not scripts and abs(center[2] - reference_z) > 225:
                continue
            changes = tween_values(scripts, self.events, at)
            for triangles, material in transformed(node, transform, changes):
                yield triangles, material, name

    def motion_state(self, at, event=None):
        states = {}
        for name, _, transform, _, scripts, _ in self.placements:
            if not scripts:
                continue
            if event is not None:
                scripts = tuple((signal, text) for signal, text in scripts if signal == event)
            for (action, part), local in tween_values(scripts, self.events, at).items():
                if action == 'T':
                    states[name + '/' + part] = np.round(transform[:3,:3] @ local + transform[:3,3], 3).tolist()
            if scripts and event and not states:
                states[name] = np.round(transform[:3,3], 3).tolist()
        return states

    def color(self, at):
        for index in range(len(self.colors) - 1, -1, -1):
            color = self.colors[index]
            age = at - color.get('secondsStart', 0)
            if age < 0:
                continue
            fade = float(color.get('transitionTime', 0))
            if index == 0 or fade <= 0 or age >= fade:
                return color
            prior = self.colors[index - 1]
            fraction = age / fade
            return {**color, **{
                key: ''.join(f'{round(a + (b - a) * fraction):02X}'
                             for a, b in zip(hex_rgb(prior[key]), hex_rgb(color[key])))
                for key in ('mainColor', 'fogColor', 'glowColor')
            }}
        return self.colors[0]

    def cue_note(self, at):
        window = [entry for entry in self.beat_data if abs(float(entry['time']) - at) <= 0.85]
        targets = sum(len(row['targets']) for row in window)
        obstacles = sum(len(row['obstacles']) for row in window)
        return f'Chart data within ±0.85s: {targets} targets, {obstacles} obstacles'


# The mod kit's paint materials, at roughly the colours the patched game gives them.
MODKIT_PAINTS = {'paint_blue': (38, 70, 170), 'paint_red': (160, 30, 28), 'paint_gold': (196, 150, 50),
                 'paint_bone': (214, 200, 164), 'paint_gunmetal': (70, 76, 86), 'paint_black': (24, 24, 28),
                 'paint_green': (46, 110, 60), 'paint_white': (232, 232, 232), 'flat_red': (220, 40, 36),
                 'flat_gold': (240, 190, 60), 'flat_blue': (60, 110, 240), 'flat_bone': (232, 220, 186)}


def clip_triangle(points, near):
    if np.max(points[:, 2]) < near:
        return []
    if np.min(points[:, 2]) >= near:
        return [points]
    polygon = []
    for index in range(3):
        a, b = points[index], points[(index + 1) % 3]
        above_a, above_b = a[2] >= near, b[2] >= near
        if above_a:
            polygon.append(a)
        if above_a != above_b:
            polygon.append(a + (near - a[2]) / (b[2] - a[2]) * (b - a))
    return [np.asarray([polygon[0], polygon[index], polygon[index + 1]])
            for index in range(1, len(polygon) - 1)]


def raster(frame, depth, normals, points, focal, color, normal):
    height, width, _ = frame.shape
    p = points[:, :2] / points[:, 2:] * (focal, -focal) + (width / 2, height / 2)
    x0 = max(0, math.floor(np.min(p[:, 0]))); x1 = min(width - 1, math.ceil(np.max(p[:, 0])))
    y0 = max(0, math.floor(np.min(p[:, 1]))); y1 = min(height - 1, math.ceil(np.max(p[:, 1])))
    if x0 > x1 or y0 > y1:
        return
    p0, p1, p2 = p
    u = p1 - p0; v = p2 - p0
    denom = u[0] * v[1] - u[1] * v[0]
    if abs(denom) < 1e-7:
        return
    x = np.arange(x0, x1 + 1)[None, :] + 0.5 - p0[0]
    y = np.arange(y0, y1 + 1)[:, None] + 0.5 - p0[1]
    w1 = (x * v[1] - y * v[0]) / denom
    w2 = (u[0] * y - u[1] * x) / denom
    w0 = 1 - w1 - w2
    inv = w0 / points[0, 2] + w1 / points[1, 2] + w2 / points[2, 2]
    samples = depth[y0:y1 + 1, x0:x1 + 1]
    drawn = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6) & (inv > samples)
    samples[drawn] = inv[drawn]
    frame[y0:y1 + 1, x0:x1 + 1][drawn] = color
    normals[y0:y1 + 1, x0:x1 + 1][drawn] = normal


def hex_rgb(value):
    return tuple(bytes.fromhex(value.strip('#')[:6]))


FOG_DISTANCE = 17.0
HEADER = 'Gunkata simulator'
# Printed by --help: what the lines on stdout mean, and how the camera moves.
LEGEND = """\
stdout: one line per frame, a dict with
  time, eye                the frame's time in seconds and the camera position (x, y, z) in metres.
                           With --encounters x and y include the lean and the squat.
  approximate_camera_envelope_contacts
                           names of meshes with a triangle whose bounding box reaches a box round the
                           head (0.34 m wide, 0.40 m high, 0.48 m deep). A name here means the camera
                           is touching or inside that prop, enemy marker ('Normal', 'Shield', ...) or
                           obstacle ('Sidestep', 'LimboShort', 'LimboTall'). It is a coarse test: look
                           at the frame before calling it a defect.
  frame_geometry_percent   share of the frame's pixels covered by any mesh. Near 100 with the camera
                           inside something; near 0 when nothing is in view.
  animated_part_world_positions
                           where each part a tween has moved is at that time, as 'Prop/Part': [x, y, z].
                           Empty until an event has fired.

the camera (with --encounters) moves 3 m a second and dodges like a player:
  bar     it starts to squat 0.55 s before the bar's time, is fully down from 0.10 s before to
          0.10 s after, and is upright again 0.50 s after. Down means 0.25 m under the bar's
          underside. The bar itself is centred 0.5 m beyond the point the player is at on its time.
          So a frame more than 0.55 s before a bar shows an upright camera: if it is inside the
          prop round the bar then, the prop reaches too far toward the player.
  pillar  it leans to 0.2 m clear of the pillar's inner face on the same timing.
Without --encounters the camera runs straight and upright, and enemies and the game's obstacles
are not drawn.

the picture (with --encounters): red boxes are the game's pillars and bars at collider size, amber
figures are enemies (every kind is the same figure), and the fog is fitted to playtest reports
(about 17 m), not read from the game. Desktop frames do not show how it looks in the headset."""


def render(scene, at, size, *, eye_x, eye_y, speed, fov, depth_view=False):
    width, height = size
    frame = np.zeros((height, width, 3), dtype=np.uint8)
    depth = np.zeros((height, width), dtype=np.float32)
    normals = np.zeros((height, width, 3), dtype=np.float32)
    lean, eye_y = scene.player(at, eye_y)
    eye = np.asarray([eye_x + lean, eye_y, speed * at]); palette = scene.color(at)
    focal = width / (2 * math.tan(math.radians(fov / 2)))
    max_relative_x = width / (2 * focal); max_relative_y = height / (2 * focal)
    hits = []
    fog = np.array(hex_rgb(palette['fogColor']))
    if scene.encounters:
        frame[:] = fog * .48
    for triangles, material, label in chain(scene.geometry(at, eye[2]), scene.obstacles(at, speed),
                                            scene.target_markers(at)):
        camera = triangles - eye
        z = camera[:, :, 2]
        x, y = camera[:, :, 0], camera[:, :, 1]
        volume = np.all(np.min(camera, axis=1) <= (0.17, 0.20, 0.24), axis=1) & \
            np.all(np.max(camera, axis=1) >= (-0.17, -0.20, -0.24), axis=1)
        if volume.any():
            hits.append(label)
        valid = (z.max(1) >= 0.12) & (z.min(1) <= 180)
        valid &= ~((x < -z * max_relative_x).all(1) | (x > z * max_relative_x).all(1) |
                   (y < -z * max_relative_y).all(1) | (y > z * max_relative_y).all(1))
        material_name = material.casefold()
        if 'glow' in material_name:
            color = hex_rgb(palette['glowColor'])
        elif material_name.endswith('livemat_pedestriansalt'):
            color = hex_rgb(palette.get('enemyColor') or palette['mainColor'])
        elif material_name.rsplit('livemat_', 1)[-1] in MODKIT_PAINTS:
            color = MODKIT_PAINTS[material_name.rsplit('livemat_', 1)[-1]]
        elif 'livemat_paint_' in material_name or 'livemat_flat_' in material_name:
            # The mod kit's own colours. These are stand-ins for review, not the game's values.
            color = {'blue': (52, 96, 190), 'red': (176, 40, 44), 'gold': (196, 150, 60), 'bone': (214, 204, 180),
                     'gunmetal': (84, 90, 100), 'black': (26, 26, 30), 'green': (50, 130, 70),
                     'white': (232, 232, 232)}.get(material_name.rsplit('_', 1)[-1], (200, 200, 200))
            if 'livemat_flat_' in material_name:
                color = tuple(min(255, int(v * 1.25) + 30) for v in color)
        else:
            color = hex_rgb(palette['mainColor'])
        candidates = camera[valid]
        vectors = np.cross(candidates[:, 1] - candidates[:, 0], candidates[:, 2] - candidates[:, 0])
        lengths = np.linalg.norm(vectors, axis=1)
        for triangle, vector, length in zip(candidates, vectors, lengths):
            if length < 1e-10:
                continue
            normal = vector / length
            if normal @ triangle[0] > 0:
                normal = -normal
            face_color = color
            if scene.encounters:
                # The game's fog is close. This curve is fitted to playtest reports (a ship landing
                # 15-20 m out went unseen, a walker at 30 m was barely visible), not read from the game.
                haze = 1 - math.exp(-(max(0, triangle[:, 2].mean()) / FOG_DISTANCE) ** 2)
                if material == 'target marker':
                    base, shade = (255, 166, 47), .85 + .3 * normal[1]
                elif material == 'obstacle':
                    base, shade = (236, 78, 86), .8 + .3 * normal[1] - .15 * normal[0]
                else:
                    base = color
                    shade = 1 if 'glow' in material_name or 'livemat_flat_' in material_name else .72 + .40 * normal[1] - .18 * normal[0]
                    haze *= .8 if 'glow' in material_name else 1       # lights carry a little further
                face_color = np.clip(np.asarray(base) * shade * (1 - haze) + fog * .48 * haze, 0, 255)
            for inside in clip_triangle(triangle, 0.12):
                raster(frame, depth, normals, inside, focal, face_color, normal)
    covered = int(np.count_nonzero(depth))
    # Geometry-only overlay. Darken a pixel where the depth or surface normal jumps.
    def edges(left, right, n1, n2):
        return (abs(left - right) > 0.095 * np.maximum(left, right)) | ((n1 * n2).sum(2) < 0.94)

    outline = np.zeros_like(depth, dtype=bool)
    outline[:, 1:] |= edges(depth[:, :-1], depth[:, 1:], normals[:, :-1], normals[:, 1:])
    outline[1:] |= edges(depth[:-1], depth[1:], normals[:-1], normals[1:])
    frame[outline] = (frame[outline] * 0.48).astype(np.uint8)
    if depth_view:
        # Review overlay only. Distance bands expose surface boundaries at constant material color.
        z = np.divide(1, depth, out=np.zeros_like(depth), where=depth > 0)
        depth_factor = np.where((z.astype(int) // 4) % 2, 0.60, 1.0)
        frame = np.asarray(frame * depth_factor[:, :, None], dtype=np.uint8)
    stats = {'time': at, 'eye': eye.tolist(), 'approximate_camera_envelope_contacts': sorted(set(hits)),
             'frame_geometry_percent': round(100 * covered / depth.size, 1),
             'animated_part_world_positions': scene.motion_state(at)}
    return Image.fromarray(frame), stats


def contact_sheet(scene, views, output, fov, speed, eye_y, motion_event, overwrite):
    tile_w, tile_h = 645, 355
    width = 1366; column_gap = 16; outer = 30
    rows = math.ceil(len(views) / 2)
    panel_h = tile_h + 71
    height = 152 + rows * panel_h
    page = Image.new('RGB', (width, height), (16, 20, 26))
    draw = ImageDraw.Draw(page)
    small = font(MONO_FONTS, 13); h1 = font(BODY_FONTS, 40)
    heading = (225, 234, 246); muted = (157, 174, 193); accent = (135, 206, 192)
    draw.text((outer, 22), scene.level['sceneDisplayName'], fill=heading, font=h1)
    draw.text((outer, 78), HEADER, fill=accent, font=small)
    mode_label = ('Illustrative shading and fog. Amber figures mark estimated target positions.'
                  if scene.encounters else 'Flat colors with mesh edges. Black shows empty space.')
    draw.text((outer, 101), f'Camera forward +Z at {speed:.2f} units/s, Y {eye_y:.2f}, horizontal FOV {fov:g}°. '
                           + mode_label, fill=muted, font=small)
    draw.text((outer, 122), 'Serialized prop windows use 16-unit slices. Game assets and shaders require headset testing.',
              fill=muted, font=small)
    stats = []
    for index, (at, eye_x, label, depth_view) in enumerate(views):
        x = outer + (index % 2) * (tile_w + column_gap)
        y = 151 + index // 2 * panel_h
        frame, stat = render(scene, at, (tile_w, tile_h), eye_x=eye_x, eye_y=eye_y, speed=speed,
                             fov=fov, depth_view=depth_view)
        page.paste(frame, (x, y + 21))
        draw.rectangle((x, y + 21, x + tile_w, y + tile_h + 21), outline=(51, 60, 74))
        draw.text((x, y), f'{at:06.2f}s    {label}', fill=heading, font=small)
        draw.text((x, y + tile_h + 29), scene.cue_note(at), fill=muted, font=small)
        if label.startswith('MOTION') and (positions := scene.motion_state(at, event=motion_event)):
            part, position = list(positions.items())[0]
            note = f'{part.partition("/")[0]} at X {position[0]:.2f}, Y {position[1]:.2f}, Z {position[2]:.2f}'
            draw.text((x, y + tile_h + 49), note, fill=muted, font=small)
        palette = scene.color(at)
        for chip, key in enumerate(('mainColor', 'glowColor')):
            draw.rectangle((x + 614 + 16 * chip, y + tile_h + 29, x + 626 + 16 * chip, y + tile_h + 41),
                           fill=hex_rgb(palette[key]))
        stats.append(stat)
        print(stat, flush=True)
    with output.open('wb' if overwrite else 'xb') as file:
        page.save(file, 'PNG', optimize=True)
    return stats



def moving_clip(scene, output, start, stop, fov, speed, eye_y, fps, overwrite):
    width, height, banner = 800, 450, 50
    command = ['ffmpeg', '-nostdin', '-loglevel', 'error', '-y' if overwrite else '-n', '-f', 'rawvideo',
               '-pixel_format', 'rgb24', '-video_size', f'{width}x{height + banner}',
               '-framerate', str(fps), '-i', '-', '-c:v', 'libx264', '-crf', '20',
               '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(output)]
    small = font(MONO_FONTS, 14)
    with subprocess.Popen(command, stdin=subprocess.PIPE) as ffmpeg:
        for at in np.arange(start, stop, 1 / fps):
            frame, _ = render(scene, float(at), (width, height), eye_x=0, eye_y=eye_y,
                              speed=speed, fov=fov)
            page = Image.new('RGB', (width, height + banner), (16, 20, 26))
            page.paste(frame, (0, banner))
            draw = ImageDraw.Draw(page)
            draw.text((12, 7), f'{scene.level["sceneDisplayName"]}  /  {at:06.2f}s',
                      fill=(225, 234, 246), font=small)
            draw.text((12, 28), HEADER, fill=(135, 206, 192), font=small)
            ffmpeg.stdin.write(page.tobytes())
        ffmpeg.stdin.close()
        if ffmpeg.wait() != 0:
            raise RuntimeError('FFmpeg could not write the geometry clip.')

def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog=LEGEND,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('package', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--times', type=float, nargs='+', default=[],
                        help='Frame times in seconds. Not needed with --motion-event, --stereo or --depth-times.')
    parser.add_argument('--stereo', type=float)
    parser.add_argument('--encounters', action='store_true', help='Show estimated enemy markers and illustrative shading.')
    parser.add_argument('--difficulty', choices=('Easy', 'Normal', 'Hard'), help='Choose the chart to preview.')
    parser.add_argument('--eye-y', type=float, default=1.65)
    parser.add_argument('--fov', type=float, default=94)
    parser.add_argument('--speed', type=float, default=3.0)
    parser.add_argument('--depth-times', type=float, nargs='*', default=[])
    parser.add_argument('--report', type=Path)
    parser.add_argument('--motion-event', metavar='EVENT',
                        help='Add four frames round the first firing of this level event: 1 s before, '
                             'and 0.5, 1.5 and 3 s after.')
    parser.add_argument('--clip', type=Path)
    parser.add_argument('--clip-range', type=float, nargs=2, metavar=('START', 'STOP'))
    parser.add_argument('--fps', type=int, default=10, help='Video frame rate, 1 to 60')
    parser.add_argument('--overwrite', action='store_true', help='Replace existing preview outputs')
    args = parser.parse_args()
    if (args.clip is None) != (args.clip_range is None):
        parser.error('Use --clip and --clip-range together.')
    if not 1 <= args.fps <= 60 or not 20 <= args.fov <= 145 or args.speed <= 0:
        parser.error('Use 1–60 video frames/s, a 20–145° field of view, and a positive camera speed.')
    destinations = [args.output] + [path for path in (args.clip, args.report) if path is not None]
    resolved = {path.resolve() for path in destinations}
    if len(destinations) != len(resolved) or args.package.resolve() in resolved:
        parser.error('Use separate paths for the input ZIP and each output.')
    if not args.overwrite:
        existing = next((path for path in destinations if path.exists()), None)
        if existing is not None:
            parser.error(f'{existing} already exists. Choose another file or pass --overwrite.')
    try:
        scene = Scene(args.package, encounters=args.encounters, difficulty=args.difficulty)
    except (ValueError, KeyError, OSError, zipfile.BadZipFile) as error:
        parser.error(str(error))
    views = [(at, 0, 'CENTER EYE', False) for at in args.times]
    if args.stereo is not None:
        views += [(args.stereo, -0.032, 'LEFT EYE  /  −0.032', False),
                  (args.stereo, 0.032, 'RIGHT EYE  /  +0.032', False)]
    views += [(at, 0, 'DEPTH BANDS  /  FOUR WORLD UNITS', True) for at in args.depth_times]
    if args.motion_event:
        if args.motion_event not in scene.events:
            parser.error(f'No event named {args.motion_event!r} in this scene.')
        at = scene.events[args.motion_event][0]
        # An event in the first second or the last three still gets its frames, moved inside the level.
        views += [(min(max(at + delta, 0), scene.duration), 0, f'MOTION EVENT  /  {delta:+.2f}s', False)
                  for delta in (-1, 0.5, 1.5, 3)]
    if not views:
        parser.error('Give --times, or --motion-event EVENT, --stereo or --depth-times.')
    if any(not 0 <= at <= scene.duration for at, *_ in views):
        parser.error('View time falls outside the scene.')
    if args.clip and not 0 <= args.clip_range[0] < args.clip_range[1] <= scene.duration:
        parser.error('Choose a clip start and end within the scene.')
    stats = contact_sheet(scene, views, args.output, args.fov, args.speed, args.eye_y,
                         args.motion_event, args.overwrite)
    if args.clip:
        start, stop = args.clip_range
        moving_clip(scene, args.clip, start, stop, args.fov, args.speed, args.eye_y,
                    args.fps, args.overwrite)
    if args.report:
        data = {'samples': stats, 'level_events': scene.events,
                'world_mesh_count': len(scene.world), 'props': len(scene.placements),
                'camera_envelope_broad_phase': scene.camera_sweep(speed=args.speed, eye_y=args.eye_y)}
        with args.report.open('w' if args.overwrite else 'x', encoding='utf-8') as file:
            file.write(json.dumps(data, indent=2) + '\n')


if __name__ == '__main__':
    main()
