"""tools/check_line_of_fire.py on synthetic geometry: a floor collider stops the line to a man below it; a hole cut in
it lets the line through."""
import unittest

from tools.check_line_of_fire import blocked, check, colliders


def floor_chunk(index, z0, z1, cx=0):
    """A collider floor at y 0 from x 0 to 6 (cx 0) in the 16 m slice `index`, between z0 and z1 (world)."""
    origin = index * 16.0
    v = [f'0,0,{z0 - origin:g}', f'0,0,{z1 - origin:g}', f'6,0,{z1 - origin:g}', f'6,0,{z0 - origin:g}']
    return {'id': f'{cx},0,{index}', 'verts': v, 'tris': [0, 1, 2, 0, 2, 3]}


def man(t_due, x, y, z, seen):
    return {'id': 'e', 'kind': 'enemy', 't_due': t_due, 't_visible': seen, 'x_due': x, 'y_due': y,
            'ahead_due': z - 3 * t_due, 'path': [[seen, x, y, z], [t_due, x, y, z]]}


class LineOfFire(unittest.TestCase):
    def test_world_coordinates(self):
        tris = colliders({'chunkData': [floor_chunk(2, 32, 48)]})
        self.assertEqual(len(tris), 2)
        xs = sorted({p[0] for tri in tris for p in tri})
        zs = sorted({p[2] for tri in tris for p in tri})
        self.assertEqual((xs[0], xs[-1], zs[0], zs[-1]), (0.0, 6.0, 32.0, 48.0))

    def test_floor_stops_a_line_to_a_man_below(self):
        tris = colliders({'chunkData': [floor_chunk(2, 32, 48)]})
        self.assertTrue(blocked((.25, 1.3, 30.0), (2.0, -1.1, 40.0), tris))
        self.assertFalse(blocked((.25, 1.3, 30.0), (2.0, .9, 40.0), tris))         # a man standing on it

    def test_a_hole_lets_it_through(self):
        whole = colliders({'chunkData': [floor_chunk(2, 32, 48)]})
        holed = colliders({'chunkData': [floor_chunk(2, 32, 35), floor_chunk(2, 46, 48)]})
        below = [man(12.0, 2.0, -2.0, 42.0, 11.0)]
        self.assertEqual(check(below, whole)[0]['verdict'], 'MUST FIX')
        self.assertEqual(check(below, holed)[0]['verdict'], 'ok')

    def test_guards_and_obstacles_are_not_checked(self):
        rows = check([{'id': 'g', 'kind': 'guard', 't_due': 1.0}, {'id': 'o', 'kind': 'obstacle', 't_contact': 1.0}], [])
        self.assertEqual(rows, [])


if __name__ == '__main__':
    unittest.main()
