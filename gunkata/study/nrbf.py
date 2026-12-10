"""Minimal reader for the .NET BinaryFormatter stream format (MS-NRBF, Microsoft's published spec).

The game stores each LevelData's `sectionData` (the editor's TrackSection world-generation settings) as a
BinaryFormatter byte blob. This reads it into plain Python: objects become dicts {'__class__': name, member: value},
arrays become lists, references are resolved after the stream is read. Data only; no game code involved.
"""
import struct

PRIM = {1: ('<?', 1), 2: ('<B', 1), 6: ('<d', 8), 7: ('<h', 2), 8: ('<i', 4), 9: ('<q', 8), 10: ('<b', 1),
        11: ('<f', 4), 12: ('<q', 8), 13: ('<q', 8), 14: ('<H', 2), 15: ('<I', 4), 16: ('<Q', 8)}


class Ref:
    def __init__(self, i): self.id = i


class Reader:
    def __init__(self, b):
        self.b, self.p, self.objs, self.classes = b, 0, {}, {}

    def u8(self):
        v = self.b[self.p]; self.p += 1; return v

    def i32(self):
        v = struct.unpack_from('<i', self.b, self.p)[0]; self.p += 4; return v

    def lps(self):
        n = s = 0
        while True:
            c = self.u8(); n |= (c & 0x7f) << s; s += 7
            if not c & 0x80: break
        v = self.b[self.p:self.p + n].decode('utf8', 'replace'); self.p += n; return v

    def prim(self, t):
        if t == 18: return self.lps()
        if t == 5: return self.lps()
        if t == 3:   # char: one UTF-8 sequence
            c = self.b[self.p]; n = 1 if c < 0x80 else 2 if c < 0xe0 else 3 if c < 0xf0 else 4
            v = self.b[self.p:self.p + n].decode('utf8', 'replace'); self.p += n; return v
        if t == 17: return None
        f, n = PRIM[t]; v = struct.unpack_from(f, self.b, self.p)[0]; self.p += n; return v

    def class_info(self):
        oid = self.i32(); name = self.lps(); n = self.i32()
        return oid, name, [self.lps() for _ in range(n)]

    def type_info(self, n):
        bt = [self.u8() for _ in range(n)]
        add = []
        for t in bt:
            if t in (0, 7): add.append(self.u8())
            elif t == 3: add.append(self.lps())
            elif t == 4: add.append((self.lps(), self.i32()))
            else: add.append(None)
        return bt, add

    def values(self, oid, name, members, types):
        obj = {'__class__': name}
        self.objs[oid] = obj
        for i, m in enumerate(members):
            if types is not None and types[0][i] == 0:
                obj[m] = self.prim(types[1][i])
            else:
                obj[m] = self.record()
        return obj

    def record(self):
        t = self.u8()
        if t == 0:
            self.p += 16; return self.record()
        if t == 12:
            self.i32(); self.lps(); return self.record()
        if t in (5, 4):
            oid, name, members = self.class_info(); types = self.type_info(len(members))
            if t == 5: self.i32()
            self.classes[oid] = (name, members, types)
            return self.values(oid, name, members, types)
        if t in (3, 2):
            oid, name, members = self.class_info()
            if t == 3: self.i32()
            self.classes[oid] = (name, members, None)
            return self.values(oid, name, members, None)
        if t == 1:
            oid = self.i32(); meta = self.i32(); name, members, types = self.classes[meta]
            self.classes[oid] = (name, members, types)
            return self.values(oid, name, members, types)
        if t == 6:
            oid = self.i32(); v = self.lps(); self.objs[oid] = v; return v
        if t == 7:
            oid = self.i32(); at = self.u8(); rank = self.i32(); lens = [self.i32() for _ in range(rank)]
            if at in (3, 4, 5): [self.i32() for _ in range(rank)]
            bt, add = self.type_info(1)
            n = 1
            for L in lens: n *= L
            arr = self.fill(n, bt[0], add[0])
            self.objs[oid] = arr; return arr
        if t == 8:
            pt = self.u8(); return self.prim(pt)
        if t == 9:
            return Ref(self.i32())
        if t == 10:
            return None
        if t == 13:
            return ('nulls', self.u8())
        if t == 14:
            return ('nulls', self.i32())
        if t == 15:
            oid = self.i32(); n = self.i32(); pt = self.u8()
            arr = [self.prim(pt) for _ in range(n)]; self.objs[oid] = arr; return arr
        if t == 16:
            oid = self.i32(); n = self.i32(); arr = self.fill(n, 2, None); self.objs[oid] = arr; return arr
        if t == 17:
            oid = self.i32(); n = self.i32(); arr = self.fill(n, 1, None); self.objs[oid] = arr; return arr
        if t == 11:
            return StopIteration
        raise ValueError(f'record type {t} at {self.p - 1}')

    def fill(self, n, bt, add):
        out = []
        while len(out) < n:
            if bt == 0:
                out.append(self.prim(add)); continue
            v = self.record()
            if isinstance(v, tuple) and v and v[0] == 'nulls':
                out.extend([None] * v[1])
            else:
                out.append(v)
        return out


def resolve(v, objs, seen=None):
    seen = seen or set()
    if isinstance(v, Ref):
        if v.id in seen: return {'__ref__': v.id}
        return resolve(objs.get(v.id), objs, seen | {v.id})
    if isinstance(v, dict):
        return {k: resolve(x, objs, seen) for k, x in v.items()}
    if isinstance(v, list):
        return [resolve(x, objs, seen) for x in v]
    return v


def load(b):
    r = Reader(b)
    root = r.record()
    while r.p < len(b):
        x = r.record()
        if x is StopIteration: break
    return resolve(root, r.objs), r.p
