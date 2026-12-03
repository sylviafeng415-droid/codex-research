import unittest
from collections import Counter
import numpy as np
from strict_spatial_experiment import generate_students, study_bounds, choose_rule
from address_density_experiment import spatial_frame
from cluster_threshold_experiment import threshold_layout, signature
from factorial_experiment import door_stops

class SpatialRobustnessTests(unittest.TestCase):
    def test_generation_preserves_counts_bounds_and_paired_school_labels(self):
        source,schools,school_xy,_,_=spatial_frame();bounds=study_bounds(school_xy)
        target=Counter(s['school'] for s in source)
        labels=None
        for family in ['uniform','clustered','ribbon']:
            a=generate_students(family,4101,bounds)
            self.assertEqual(a,generate_students(family,4101,bounds))
            self.assertEqual(Counter(s['school'] for s in a),target)
            self.assertEqual([s['id'] for s in a],list(range(1,179)))
            self.assertTrue(all(not s['wheelchair'] and not s['fixed'] for s in a))
            xy=np.array([[s['x'],s['y']] for s in a]);self.assertTrue(np.all(xy>=bounds[0]) and np.all(xy<=bounds[1]))
            if labels is None:labels=[s['school'] for s in a]
            self.assertEqual([s['school'] for s in a],labels)
        b=generate_students('uniform',4102,bounds)
        self.assertNotEqual(a,b)
        self.assertAlmostEqual(np.prod(bounds[1]-bounds[0])/1e6,48.)

    def test_rule_selection_never_uses_heldout_outcomes(self):
        rows=[]
        for i in range(3):
            for m,value in [(1,110.),(3,100.),(5,100.)]:
                rows.append(dict(role='train',family='uniform',label=f't{i}',threshold=m,objective=value))
        rows += [dict(role='heldout',family='uniform',label='h',threshold=m,objective=value) for m,value in [(1,0.),(3,10000.),(5,-100000.)]]
        self.assertEqual(choose_rule(rows)['threshold'],3)
        self.assertEqual(choose_rule(rows,'uniform')['populations'],3)
        for r in rows:
            if r['role']=='heldout':r['objective']=-r['objective']
        self.assertEqual(choose_rule(rows)['threshold'],3)
        with self.assertRaises(ValueError):choose_rule([r for r in rows if r['role']=='heldout'])
        with self.assertRaises(ValueError):choose_rule(rows[1:])

    def test_high_threshold_is_exact_door_layout(self):
        students=[dict(id=i+1,x=100.*i,y=0.,school='A',walking_speed=1.,wheelchair=0) for i in range(4)]
        clusters=[dict(students=[0,1,2],x=100.,y=0.),dict(students=[3],x=300.,y=0.)]
        stops,a=threshold_layout(students,clusters,26);door,da=door_stops(students)
        self.assertEqual(signature(stops),signature(door));self.assertEqual(a,da)
        grouped,_=threshold_layout(students,clusters,3)
        self.assertEqual(sorted(i for s in grouped for i in s['students']),list(range(4)))

if __name__=='__main__':unittest.main()
