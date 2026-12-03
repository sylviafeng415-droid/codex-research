import unittest
import numpy as np
from address_density_experiment import spatial_frame,generate_pool,reflect_to_rectangle


class AddressDemandTests(unittest.TestCase):
    def test_original_school_coordinates_are_fixed_and_all_pupils_ordinary(self):
        source,schools,xy,projection,bounds=spatial_frame()
        self.assertEqual(len(source),178)
        self.assertTrue(all(not s['fixed'] and s['wheelchair']==0 for s in source))
        for k,school in enumerate(schools):
            np.testing.assert_allclose(xy[k],np.median([[s['x'],s['y']] for s in source if s['school']==school],axis=0))
        points=np.array([[s['x'],s['y']] for s in source])
        self.assertTrue(((points>=bounds[0])&(points<=bounds[1])).all())

    def test_generated_prefixes_are_nested_bounded_and_traceable(self):
        source,schools,_,_,bounds=spatial_frame()
        small=generate_pool(50,20261127);large=generate_pool(1800,20261127)
        self.assertEqual(small,large[:50])
        self.assertNotEqual(small,generate_pool(50,20261128))
        parents={s['id']:s for s in source}
        counts=np.zeros(len(schools))
        proportions=np.array([sum(s['school']==sc for s in source) for sc in schools])/178
        for i,s in enumerate(large):
            self.assertEqual(s['school'],parents[s['source_anchor_student_id']]['school'])
            self.assertTrue(((np.array([s['x'],s['y']])>=bounds[0])&(np.array([s['x'],s['y']])<=bounds[1])).all())
            counts[schools.index(s['school'])]+=1
            self.assertLess(np.abs(counts-(i+1)*proportions).max(),1)
        self.assertEqual(len({s['id'] for s in large}),1800)

    def test_reflection_handles_multiple_boundary_crossings(self):
        bounds=np.array([[0.,0.],[10.,20.]])
        actual=reflect_to_rectangle(np.array([[-1.,21.],[31.,-41.],[5.,10.]]),bounds)
        np.testing.assert_allclose(actual,[[1.,19.],[9.,1.],[5.,10.]])


if __name__=='__main__':unittest.main()
