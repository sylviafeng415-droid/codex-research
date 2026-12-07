import unittest
from accessible_grouping import group_location,enumerate_groups,partition,to_layout

def pupils(points):return [dict(x=x,y=y,walking_speed=1.,school='A') for x,y in points]

class AccessibleGroupingTests(unittest.TestCase):
    def test_pair_between_R_and_2R(self):
        p=pupils([(0,0),(180,0)]);g=enumerate_groups(p,100);selected,r=partition(p,g)
        self.assertEqual(len(selected),1);self.assertEqual(r['status'],0)
        site,_=group_location(p,[0,1],100)
        self.assertTrue(all(abs(s['x']-site[0])+abs(s['y']-site[1])<=100+1e-6 for s in p))
    def test_l1_infeasible_despite_euclidean(self):
        self.assertIsNone(group_location(pupils([(0,0),(150,150)]),[0,1],100))
    def test_capacity_and_reallocation(self):
        p=pupils([(0,0),(50,0),(100,0),(150,0)]);groups=enumerate_groups(p,100,capacity=2);chosen,r=partition(p,groups)
        self.assertEqual(len(chosen),2);self.assertTrue(all(len(g['students'])<=2 for g in chosen))
        stops,a=to_layout(p,chosen);self.assertEqual(sorted(i for s in stops for i in s['students']),list(range(4)))
    def test_zero_cap_and_cross_school(self):
        p=pupils([(0,0),(120,0)]);p[1]['school']='B'
        self.assertEqual(len(partition(p,enumerate_groups(p,0))[0]),2)
        self.assertEqual(len(partition(p,enumerate_groups(p,100))[0]),1)
    def test_three_way_common_intersection(self):
        p=pupils([(0,0),(100,100),(200,0)])
        chosen,r=partition(p,enumerate_groups(p,100))
        self.assertEqual(len(chosen),1)
        self.assertAlmostEqual(chosen[0]['x'],100)
        self.assertAlmostEqual(chosen[0]['y'],0)
    def test_warm_start_retained_and_invalid_rejected(self):
        from test_strict_route import toy
        from cluster_only_route_solver import ClusterOnlyProblem
        from cost_time_solver import CostParameters,search
        base,_=toy([(100,0),(200,0),(300,0),(400,0)])
        cp=ClusterOnlyProblem(base,CostParameters(max_vehicles=20))
        initial=((0,1,2,3),)
        run=search(cp,.5,1,50,initial_routes=initial)
        self.assertLessEqual(run['final']['objective'],cp.score(initial,.5)['objective']+1e-7)
        with self.assertRaises(ValueError):search(cp,.5,1,50,initial_routes=((0,1),))

if __name__=='__main__':unittest.main()
