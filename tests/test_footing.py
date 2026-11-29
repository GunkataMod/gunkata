import unittest

from gunkata.cinematic import BODY_MATERIAL, Mesh, Stage, _placement, _prop
from gunkata.footing import _select_visible, add_perch_colliders
from gunkata.terrain import ROAD_Y

PERCH_Y = ROAD_Y + .55

def stage_at_edge(*, already_solid=False, animated=False):
    floor = Mesh()
    floor.box((0, .085, 0), (4, .18, 1.4))
    child = floor.child('Raised top', BODY_MATERIAL)
    child['components'][0]['values'] = '0,0.1,0.5,0,0,0,1,1,1,1'
    if animated:
        child['components'].append({'type': 'ScriptedTween', 'Script': 'TRaised top;0,0,0;0,0,6;2;'})
    children = [child]
    if already_solid:
        solid = floor.child('Colliders', BODY_MATERIAL)
        solid['components'][0]['values'] = child['components'][0]['values']
        children.append(solid)
    pose = _placement('Platform', 15.5, ROAD_Y, 31, 1.5707963267948966)
    pose['scale'] = '1,2,1'
    geometry = {'version': '0.4', 'chunkData': [], 'chunkSlices': []}
    art = {'staticCullingRanges': [{'range': '0,4', 'members': [pose]}],
           'propsDictionary': [_prop('Platform', *children)]}
    return Stage({}, art, (), geometry=geometry)


def draft(**overrides):
    target = {'kind': 'target', 'target_position': (16, PERCH_Y, 32), **overrides}
    return {'events': [target]}


class FootingTests(unittest.TestCase):
    def test_transformed_visible_top_is_split_across_four_chunks(self):
        stage = stage_at_edge()
        result = add_perch_colliders(stage, draft())
        chunks = result.geometry['chunkData']
        self.assertEqual({c['id'] for c in chunks}, {'0,0,1', '0,0,2', '1,0,1', '1,0,2'})
        self.assertIs(result.geometry['chunkSlices'], stage.geometry['chunkSlices'])
        self.assertEqual(stage.geometry['chunkData'], [])
        _, colliders, _ = _select_visible(result, result.geometry)
        for point in ((15.4, PERCH_Y, 29.4), (16, PERCH_Y, 32), (16.5, PERCH_Y, 32.6)):
            self.assertTrue(colliders.supports(point, .001))
        self.assertFalse(colliders.supports((17.2, PERCH_Y, 32), .001))
        for chunk in chunks:
            self.assertEqual(sum(chunk['meshSizes']), len(chunk['tris']))
            for value in chunk['verts']:
                x, y, z = map(float, value.split(','))
                self.assertTrue(0 <= x <= 16 and y == PERCH_Y and 0 <= z <= 16)
        self.assertIs(add_perch_colliders(result, draft()), result)

    def test_existing_prop_collider_moving_prop_and_no_ground_target_are_ignored(self):
        stage = stage_at_edge(already_solid=True)
        self.assertIs(add_perch_colliders(stage, draft()), stage)
        stage = stage_at_edge(animated=True)
        self.assertIs(add_perch_colliders(stage, draft()), stage)
        stage = stage_at_edge()
        self.assertIs(add_perch_colliders(stage, draft(target_no_ground=True)), stage)
        self.assertIs(add_perch_colliders(stage, draft(target_position=(16, .4, 32))), stage)

    def test_native_visible_ledge_can_supply_collision_without_a_prop(self):
        # The mesh coordinates are local to slice 1, while feet are in world Z.
        slice_mesh = {'id': 1, 'verts': ['1,1,2', '1,1,6', '5,1,6', '5,1,2'],
                      'meshSizes': [0, 6], 'tris': [0, 1, 2, 0, 2, 3]}
        geometry = {'version': '0.4', 'chunkData': [], 'chunkSlices': [slice_mesh]}
        stage = Stage({}, {}, (), geometry=geometry)
        recipe = draft(target_position=(4, 1, 20))
        result = add_perch_colliders(stage, recipe)
        native = result.geometry['chunkData'][0]
        self.assertEqual(native['id'], '0,0,1')
        self.assertEqual(len(native['tris']), 6)
        self.assertIs(add_perch_colliders(result, recipe), result)
