"""Axis-aligned place geometry, in metres."""
from math import atan2, ceil, degrees, floor, hypot

from ..modelkit import Node, euler


def sub_box(a, b):
    """Box a minus box b, as boxes (x0, x1, y0, y1, z0, z1)."""
    ax0, ax1, ay0, ay1, az0, az1 = a
    bx0, bx1, by0, by1, bz0, bz1 = b
    if bx0 >= ax1 or bx1 <= ax0 or by0 >= ay1 or by1 <= ay0 or bz0 >= az1 or bz1 <= az0:
        return [a]
    out = []
    if bx0 > ax0:
        out.append((ax0, bx0, ay0, ay1, az0, az1))
    if bx1 < ax1:
        out.append((bx1, ax1, ay0, ay1, az0, az1))
    cx0, cx1 = max(ax0, bx0), min(ax1, bx1)
    if by0 > ay0:
        out.append((cx0, cx1, ay0, by0, az0, az1))
    if by1 < ay1:
        out.append((cx0, cx1, by1, ay1, az0, az1))
    cy0, cy1 = max(ay0, by0), min(ay1, by1)
    if bz0 > az0:
        out.append((cx0, cx1, cy0, cy1, az0, bz0))
    if bz1 < az1:
        out.append((cx0, cx1, cy0, cy1, bz1, az1))
    return [o for o in out if o[1] - o[0] > 1e-3 and o[3] - o[2] > 1e-3 and o[5] - o[4] > 1e-3]


def merge_boxes(boxes):
    """Join boxes of one material that share a whole face, along z, then x, then y."""
    for axis in (2, 0, 1):
        lo, hi = axis * 2, axis * 2 + 1
        keyed = {}
        for box in boxes:
            key = tuple(round(v, 4) for i, v in enumerate(box) if i not in (lo, hi))
            keyed.setdefault(key, []).append(box)
        boxes = []
        for group in keyed.values():
            group.sort(key=lambda b: b[lo])
            run = list(group[0])
            for box in group[1:]:
                if abs(box[lo] - run[hi]) < 1e-4:
                    run[hi] = box[hi]
                else:
                    boxes.append(tuple(run))
                    run = list(box)
            boxes.append(tuple(run))
    return boxes


class Geo:
    """Solids that carving cuts, carves, and free shapes that nothing cuts. Every coordinate is the world's."""

    def __init__(self, speed=3.0):
        """Create geometry with the lane speed in metres per second."""
        self.speed = speed
        self.solids = []           # (box, material)
        self.carves = []           # box
        self.free = []             # (material, centre, size, yaw, taper)
        self.openings = []         # (label, kind, width, height, x, z): every door, bay, niche and gap, measured
        self.notes = []            # what could not be built as the design asks

    def solid(self, box, mat='rock'):
        """Add a carveable solid box."""
        x0, x1, y0, y1, z0, z1 = box
        self.solids.append(((min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1)), mat))

    def side_solid(self, side, a, b, y0, y1, z0, z1, mat='rock'):
        """A solid from |x| = a to b on one side."""
        self.solid((side * a, side * b, y0, y1, z0, z1), mat)

    def carve(self, box):
        """Add an axis-aligned carving volume."""
        x0, x1, y0, y1, z0, z1 = box
        self.carves.append((min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1)))

    def shape(self, mat, centre, size, yaw=0.0, taper=(1, 1), tilt=(0.0, 0.0)):
        """Add a free, optionally rotated or tapered box."""
        self.free.append((mat, tuple(centre), tuple(size), yaw, taper, tuple(tilt)))

    def panel(self, mat, box):
        """A free box given by its extent (not carved)."""
        x0, x1, y0, y1, z0, z1 = box
        x0, x1, y0, y1, z0, z1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1)
        self.shape(mat, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0))

    # -- the shared builders
    def runway(self, start, end, width=1.3, height=2.4, back=.7, step=.45):
        """C3: carve the straight line a man runs along (start to end, both (x, z)), from `back` metres behind his
        start, `width` wide and `height` tall: a passage behind a door is exactly his path, so nothing is in it."""
        dx, dz = end[0] - start[0], end[1] - start[1]
        length = hypot(dx, dz)
        ux, uz = dx / length, dz / length
        total = length + back
        count = max(1, ceil(total / step))
        half = width / 2
        for index in range(count + 1):
            d = -back + total * index / count
            x, z = start[0] + ux * d, start[1] + uz * d
            ex = half * abs(uz) + .5 * step * abs(ux)
            ez = half * abs(ux) + .5 * step * abs(uz)
            self.carve((x - ex, x + ex, 0, height, z - ez, z + ez))

    def dark_door(self, x, z, side, y=0.0, wide=1.2, tall=2.2, mat='black', light='glow'):
        """A dark doorway panel on a face turned toward the lane (|x| = x), with a lamp over it."""
        self.panel(mat, (side * (abs(x) - .03), side * abs(x), y, y + tall, z - wide / 2, z + wide / 2))
        self.panel(light, (side * (abs(x) - .05), side * abs(x), y + tall + .1,
                           y + tall + .22, z - wide / 2, z + wide / 2))

    def end_door(self, x, z, y=0.0, wide=1.2, tall=2.2, mat='black'):
        """A dark doorway panel on a face turned toward the player (normal -z)."""
        self.panel(mat, (x - wide / 2, x + wide / 2, y, y + tall, z - .03, z))

    def bay(self, label, side, face, out, z_stand, front=2.0, back=.5, top=2.6, door=1.75, door_x=None, passage=5.0,
            run_start=None, lamp='glow', stand_x=None):
        """C2: a door bay turned toward the approaching player. Over `front` metres before the door the wall steps
        out from `face` to `out` (in two steps, so the opening splays toward the player); the door is in the bay's
        back face, a plane across the route at z_stand + back; behind it a passage (straight back, or along the
        man's run when `run_start` is given). The man stands in the bay, in front of the door."""
        z_door = z_stand + back
        for step, reach in ((1, 1.0), (2, .75), (3, .4)):          # it splays toward the player in three steps
            a, b = face + (out - face) * (step - 1) / 3, face + (out - face) * step / 3
            self.carve((side * a, side * b, 0, top, z_door - front * reach, z_door))
        cx = abs(door_x) if door_x is not None else (face + out) / 2
        self.carve((side * face, side * (cx + door / 2), 0, 2.2, z_door - .1, z_door + .45))
        if run_start is None and passage <= 0:
            self.end_door(side * cx, z_door + .45, wide=door, tall=2.2)
        elif run_start is None:
            self.carve((side * (cx - .6), side * (cx + .6), 0, 2.4, z_door, z_door + .45 + passage))
            self.end_door(side * cx, z_door + .45 + passage - .02 + .03, wide=1.2, tall=2.4)
        else:
            self.runway(run_start, (stand_x if stand_x is not None else side * cx, z_stand))
        self.panel(lamp, (side * (cx - door / 2), side * (cx + door / 2), 2.28, 2.4, z_door - .03, z_door))
        self.openings.append((label, 'door', door, 2.2, side * cx, z_door))

    def cover(self, e, tall=1.8, wide=1.2, deep=.9, mat='rock', near=1.0):
        """A cover prop at a runner's start: between his start and where the player is when he appears, nudged off
        his run so he can come out from behind it."""
        sx, sz = e['start']
        px, pz = 0.0, e['appear'] * self.speed
        vx, vz = px - sx, pz - sz
        n = hypot(vx, vz)
        vx, vz = vx / n, vz / n
        cx, cz = sx + vx * near, sz + vz * near
        # Off his run: at least 0.95 m from the line start-stand.
        dx, dz = e['x'] - sx, e['z'] - sz
        dn = hypot(dx, dz)
        dx, dz = dx / dn, dz / dn
        px_, pz_ = -dz, dx
        along = (cx - sx) * dx + (cz - sz) * dz
        off = (cx - sx) * px_ + (cz - sz) * pz_
        if along > -.5 and abs(off) < .95:
            sign = 1 if off >= 0 else -1
            cx, cz = cx + px_ * sign * (.95 - abs(off)), cz + pz_ * sign * (.95 - abs(off))
        yaw = degrees(atan2(vx, vz))
        self.shape(mat, (cx, tall / 2, cz), (wide, tall, deep), yaw=yaw, taper=(.85, .9))
        return cx, cz

    def door_block(self, e, mat='steel', tall=2.9, half=.85, lamp='glow'):
        """Milestone 2: a runner whose start was in the open comes out of a doorway: a block round his start (a broken
        pylon base or case stack), its doorway along his run, dark behind him."""
        sx, sz = e['start']
        dx, dz = e['x'] - sx, e['z'] - sz
        n = hypot(dx, dz)
        ux, uz = dx / n, dz / n
        cx, cz = sx - ux * .6, sz - uz * .6
        self.solid((cx - half, cx + half, 0, tall, cz - half, cz + half), mat)
        bx, bz = sx - ux * .45, sz - uz * .45
        self.shape('black', (bx, 1.15, bz), (1.0, 2.2, .04), yaw=degrees(atan2(ux, uz)))
        ex, ez = sx + ux * .7, sz + uz * .7
        self.shape(lamp, (ex, 2.42, ez), (1.1, .1, .05), yaw=degrees(atan2(ux, uz)))
        self.openings.append((f"{e['bar']}.{e['beat']} door block", 'door', 1.1, 2.3, sx, sz))
        return cx, cz

    def stander(self, e, mat='steel', tall=1.6):
        """Milestone 2: a near man who stands up beside cover: the cover is at his outer side, touching his stand."""
        side = 1 if e['x'] >= 0 else -1
        self.shape(mat, (e['x'] + side * 1.0, tall / 2, e['z']), (.9, tall, 1.3), taper=(.85, .9))
        return e['x'] + side * 1.0, e['z']

    def top(self, x, y, z, size=1.4, mat='rock', base=0.0):
        """Something to stand on: a block whose flat top is at y, centred under the stand."""
        self.solid((x - size / 2, x + size / 2, base, y, z - size / 2, z + size / 2), mat)

    # -- turning the solids into models
    def pier(self, label, side, stands, top=14.0, base=-40.0, face=3.6, mat='steel', niche=1.4, ground=False):
        """C6: one pier (or tower), its lane face at `face`, a balcony cut into its face for each stand at its height
        (0, 4 or 8 m), each with a dark door behind and cyan light. -> (z0, z1)"""
        zs = [e['z'] for e in stands]
        z0, z1 = min(zs) - 1.3, max(zs) + 1.3
        self.side_solid(side, face, face + 3.5, base, top, z0, z1, mat)
        self.side_solid(side, face + .2, face + 3.3, top, top + .6, z0 + .2, z1 - .2, 'white')
        raised = [e['y'] for e in stands if e['y'] > 0]
        near_top = min(raised) - .5 if raised else top
        for zz, strip_top in ((z0 + .25, near_top), (z1 - .25, top)):
            self.panel('blue', (side * (face - .03), side * face, base if base > -1 else -12.0,
                                strip_top, zz - .06, zz + .06))
        for e in stands:
            y = e['y']
            self.carve((side * face, side * (face + niche), y, y + 2.7, e['z'] - .85, e['z'] + .85))
            self.carve((side * face, side * (face + (niche if y >= 8 else niche * .75)),
                        y, y + 2.7, e['z'] - (6.0 if y >= 8 else 4.5), e['z']))
            self.dark_door(face + niche, e['z'], side, y=y, wide=1.1, tall=2.2)
            if y > 0:
                self.panel('glow', (side * face, side * (face + niche), y - .05, y, e['z'] - .85, e['z'] + .85))
            self.openings.append((f"{label} {e['bar']}.{e['beat']} y{y}", 'balcony', 1.7, 2.7, e['x'], e['z']))
        return z0, z1

    def column(self, x, z, tall, wide=1.2, mat='steel', long=None):
        """Build Ringfall's 1.2 m wide column and its light."""
        long = wide if long is None else long
        self.solid((x - wide / 2, x + wide / 2, 0, tall, z - long / 2, z + long / 2), mat)
        if tall > 2.0:
            self.panel('glow', (x - wide / 2 - .02, x + wide / 2 + .02, tall - .35, tall - .25,
                                z - wide / 2 - .02, z + wide / 2 + .02))

    def carved(self, chunk=8.28):
        """Carve and merge boxes in 8.28 m chunks, retaining free shape types."""
        # Split every solid at chunk boundaries, then carve within each chunk.
        pieces = {}
        for box, mat in self.solids:
            x0, x1, y0, y1, z0, z1 = box
            first, last = floor(z0 / chunk), floor((z1 - 1e-6) / chunk)
            for index in range(first, last + 1):
                a, b = max(z0, index * chunk), min(z1, (index + 1) * chunk)
                if b - a > 1e-3:
                    pieces.setdefault(index, []).append(((x0, x1, y0, y1, a, b), mat))
        carves = {}
        for box in self.carves:
            for index in range(floor(box[4] / chunk), floor((box[5] - 1e-6) / chunk) + 1):
                carves.setdefault(index, []).append(box)
        out = {}
        for index, items in pieces.items():
            cuts = carves.get(index, [])
            for box, mat in items:
                parts = [box]
                for cut in cuts:
                    parts = [q for part in parts for q in sub_box(part, cut)]
                out.setdefault(index, {}).setdefault(mat, []).extend(parts)
        for mat, centre, size, yaw, taper, tilt in self.free:
            x0, z0 = centre[2] - size[2] / 2, centre[2] + size[2] / 2
            if yaw == 0 and taper == (1, 1) and tilt == (0.0, 0.0) and size[2] > chunk:
                for index in range(floor(x0 / chunk), floor((z0 - 1e-6) / chunk) + 1):
                    a, b = max(x0, index * chunk), min(z0, (index + 1) * chunk)
                    if b - a > 1e-3:
                        box = (centre[0] - size[0] / 2, centre[0] + size[0] / 2,
                               centre[1] - size[1] / 2, centre[1] + size[1] / 2, a, b)
                        out.setdefault(index, {}).setdefault(('free', mat), []).append(box)
                continue
            out.setdefault(floor(centre[2] / chunk), {}).setdefault(('turned', mat), []).append(
                (centre, size, yaw, taper, tilt))
        for index, groups in out.items():
            for mat, items in groups.items():
                if not isinstance(mat, tuple) or mat[0] != 'turned':
                    groups[mat] = merge_boxes(items)
        return out

    def models(self, world, materials, prefix="PL", chunk=8.28):
        """Build static models in 8.28 m chunks."""
        out = self.carved(chunk)
        count = 0
        for index in sorted(out):
            base = index * chunk
            node = Node(f'{prefix}{index:03d}')
            for mat, items in sorted(out[index].items(), key=lambda kv: str(kv[0])):
                if isinstance(mat, tuple) and mat[0] == 'turned':
                    shape = node.shape(materials[mat[1]])
                    for centre, size, yaw, taper, tilt in items:
                        shape.box((0, 0, 0), size, rot=euler(x=tilt[0], y=yaw, z=tilt[1]),
                                  at=(centre[0], centre[1], centre[2] - base), taper=taper)
                    continue
                name = mat[1] if isinstance(mat, tuple) else mat
                shape = node.shape(materials[name])
                for x0, x1, y0, y1, z0, z1 in items:
                    shape.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2 - base), (x1 - x0, y1 - y0, z1 - z0))
                    count += 1
            world.models[node.name] = node
            world.put(node.name, 0.0, base)
        return count


    def surfaces(self):
        """Find horizontal tops of carved solids and unturned free boxes."""
        tops = []
        for groups in self.carved().values():
            for mat, boxes in groups.items():
                if isinstance(mat, tuple) and mat[0] == 'turned':
                    for centre, size, yaw, taper, tilt in boxes:
                        if yaw == 0 and taper == (1, 1) and tilt == (0.0, 0.0):
                            x, y, z = centre
                            w, h, d = size
                            tops.append((x - w / 2, x + w / 2, z - d / 2, z + d / 2, y + h / 2))
                else:
                    tops.extend((b[0], b[1], b[4], b[5], b[3]) for b in boxes)
        return tops

_sub = sub_box
_merge = merge_boxes
