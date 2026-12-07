import unittest
from two_stage import Problem
from test_strict_route import toy
from cost_time_solver import CostParameters
from cluster_only_route_solver import ClusterOnlyProblem
from strict_route_solver import RouteLimits

class ClusterOnlyTests(unittest.TestCase):
    def test_four_home_pickups_allowed(self):
        p,_=toy([(100,0),(200,0),(300,0),(400,0)])
        self.assertTrue(ClusterOnlyProblem(p,CostParameters(max_vehicles=20)).options((0,1,2,3)))

    def test_four_collection_stops_rejected(self):
        p,_=toy([(100,0)]*8)
        stops=[dict(id=j,x=100.,y=0.,students=[2*j,2*j+1],fixed=False,load=2,wheelchair=0,walk_sum_s=0.) for j in range(4)]
        b=Problem(p.students,p.schools,[[0.,0.]],stops,25,0,20)
        cp=ClusterOnlyProblem(b,CostParameters(max_vehicles=20))
        self.assertTrue(cp.options((0,1,2)))
        self.assertFalse(cp.options((0,1,2,3)))

    def test_home_service_and_distance_still_enforced(self):
        p,_=toy([(10001,0)])
        self.assertFalse(ClusterOnlyProblem(p,CostParameters(max_vehicles=20)).options((0,)))
        p,_=toy([(1000,0)])
        self.assertFalse(ClusterOnlyProblem(p,CostParameters(max_vehicles=20),RouteLimits(duration_min=2.5)).options((0,)))

if __name__=='__main__':unittest.main()
