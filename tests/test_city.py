import math
import unittest

from gunkata.city import city
from gunkata.track_choreography import TRACKS, track_draft


def components(node, kind):
    yield from (value for value in node["components"] if value["type"] == kind)
    for child in node["children"]:
        yield from components(child, kind)


def vector(text):
    return tuple(map(float, text.split(",")))


def winding_dot(a, b, c, normal):
    ux, uy, uz = (q - p for p, q in zip(a, b))
    vx, vy, vz = (q - p for p, q in zip(a, c))
    cross = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
    return sum(a * b for a, b in zip(cross, normal))


class CityTests(unittest.TestCase):
    def scene(self, key, **options):
        return city(track_draft(key, TRACKS[key].duration), key, **options)

    def test_lit_props_have_aligned_normals_and_resolvable_placements(self):
        for key in TRACKS:
            scenery = self.scene(key)
            art = scenery.art
            models = {entry["key"]: entry["object"] for entry in art["propsDictionary"]}
            placed = list(art["staticProps"])
            for group in art["staticCullingRanges"] + art["dynamicCullingRanges"]:
                placed.extend(group["members"])
            self.assertEqual({entry["name"] for entry in placed}, set(models))
            for obj in models.values():
                for mesh in components(obj, "MeshFilter"):
                    verts = list(map(vector, mesh["verts"]))
                    normals = list(map(vector, mesh["normals"]))
                    self.assertEqual(len(verts), len(normals))
                    self.assertEqual(len(mesh["tris"]), mesh["subMeshes"][0]["IndexCount"])
                    for i in range(0, len(mesh["tris"]), 3):
                        a, b, c = mesh["tris"][i:i + 3]
                        self.assertGreater(winding_dot(verts[a], verts[b], verts[c], normals[a]), 0)

    def test_derezzed_first_racer_changes_from_behind_to_ahead(self):
        scenery = self.scene("derezzed")
        at, signal = scenery.events[0]
        self.assertLess(at, 10)
        group = scenery.art["dynamicCullingRanges"][0]
        mover = group["members"][0]
        lo, hi = map(int, group["range"].split(","))
        self.assertLessEqual(lo, math.floor(at * 3 / 16))
        self.assertGreaterEqual(hi, math.floor(at * 3 / 16))
        x, _, z, *_ = vector(mover["point"])
        self.assertGreater(abs(x), 7)
        offset = z - at * 3
        self.assertLess(offset, 0)
        obj = next(entry["object"] for entry in scenery.art["propsDictionary"]
                   if entry["key"] == mover["name"])
        self.assertIn(signal, {value["EventId"] for value in components(obj, "LevelEventReceiver")})
        translation = next(value["Script"] for value in components(obj, "ScriptedTween")
                           if value["Script"].startswith("T"))
        _, _, end_position, duration, *_ = translation.split(";")
        scale = vector(mover["scale"])[0]
        self.assertGreater(offset + vector(end_position)[2] * scale - float(duration) * 3, 0)
        self.assertFalse(self.scene("derezzed", motion=False).events)


if __name__ == "__main__":
    unittest.main()
