import unittest
import numpy as np
from two_stage import Problem,verify,dbscan,optimize,student_scenario,read_students

class MethodTests(unittest.TestCase):
    def setUp(self):
        self.students=[dict(id=1,school='A',fixed=True,wheelchair=1,x=0,y=0,walking_speed=1,walking_limit_s=0),dict(id=2,school='A',fixed=False,wheelchair=0,x=1000,y=0,walking_speed=1,walking_limit_s=600)]
        self.stops=[dict(id=0,x=0,y=0,students=[0],load=1,wheelchair=1,walk_sum_s=0),dict(id=1,x=1000,y=0,students=[1],load=1,wheelchair=0,walk_sum_s=0)]
        self.p=Problem(self.students,['A'],[[1000,0]],self.stops,capacity=2,wheelchair_capacity=1,fleet=1)
    def test_pupil_weighted_time_and_own_service(self):
        r=self.p.evaluate_route([0,1],[0]);self.assertAlmostEqual(r['cost_s'],250.4);self.assertAlmostEqual(r['duration_s'],196)
        checks,_,_=verify(self.p,dict(routes=[[0,1]],school_orders=[[0]],total_commute_s=250.4),[0,1]);self.assertTrue(checks['passed'])
    def test_missing_students_and_capacity_rejected(self):
        with self.assertRaises(AssertionError):verify(self.p,dict(routes=[[0]],school_orders=[[0]],total_commute_s=0),[0,1])
        self.p.wc_capacity=0
        with self.assertRaises(AssertionError):verify(self.p,dict(routes=[[0,1]],school_orders=[[0]],total_commute_s=250.4),[0,1])
    def test_fixed_address_movement_rejected(self):
        self.p.xy[0]=[10,0]
        with self.assertRaises(AssertionError):verify(self.p,dict(routes=[[0,1]],school_orders=[[0]],total_commute_s=250.4),[0,1])
    def test_dbscan_core_and_noise(self):
        labels,core=dbscan(np.array([[0.,0.],[1.,0.],[30.,0.]]),2,2)
        self.assertEqual(labels.tolist(),[0,0,-1]);self.assertEqual(core.tolist(),[True,True,False])
    def test_deterministic_seed_and_monotone_best(self):
        a=optimize(self.p,4,3);b=optimize(self.p,4,3)
        self.assertEqual(a['routes'],b['routes']);self.assertEqual(a['total_commute_s'],b['total_commute_s'])
        h=[r['best_total_commute_s'] for r in a['history']];self.assertTrue(all(y<=x for x,y in zip(h,h[1:])))
    def test_all_general_keeps_population_and_removes_special_constraints(self):
        original=read_students()[0];general=student_scenario(original,'all-general')
        self.assertEqual(len(general),178)
        self.assertEqual([s['id'] for s in original],[s['id'] for s in general])
        self.assertTrue(all(not s['fixed'] and not s['wheelchair'] and s['walking_limit_s']==600 for s in general))
        self.assertEqual(sum(s['fixed'] for s in original),64)
        self.assertEqual(sum(s['wheelchair'] for s in original),12)
if __name__=='__main__':unittest.main()
