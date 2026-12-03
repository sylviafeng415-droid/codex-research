import unittest
import numpy as np
from two_stage import Problem
from factorial_experiment import door_stops
from strict_route_solver import RouteLimits,StrictProblem
from cost_time_solver import CostParameters,search,OPERATORS
from cost_time_experiment import saved_plan,audit_plan


def toy(points,schools=None,school_xy=None):
    pupils=[dict(id=i+1,school=(schools or ['A']*len(points))[i],x=float(x),y=float(y),fixed=False,wheelchair=0,walking_speed=1.,walking_limit_s=600) for i,(x,y) in enumerate(points)]
    stops,a=door_stops(pupils);labels=sorted(set(s['school'] for s in pupils));p=Problem(pupils,labels,school_xy or [[0.,0.]],stops,25,0,20)
    return p,a


class StrictRouteTests(unittest.TestCase):
    def test_inclusive_distance_boundary_and_overrun(self):
        p,a=toy([(10000,0),(10001,0)]);cp=StrictProblem(p,CostParameters(max_vehicles=20))
        self.assertTrue(cp.options((0,)));self.assertFalse(cp.options((1,)))

    def test_time_includes_service(self):
        p,a=toy([(1000,0)]);cp=StrictProblem(p,CostParameters(max_vehicles=20),RouteLimits(duration_min=2.5))
        self.assertFalse(cp.options((0,))) # 2min drive + 52.5sec pickup/drop service

    def test_pickup_limit_and_split_repair(self):
        p,a=toy([(1000,0),(1100,0),(1200,0),(1300,0)])
        cp=StrictProblem(p,CostParameters(max_vehicles=20));self.assertFalse(cp.options((0,1,2,3)))
        repaired=cp.repair_by_splitting([[0,1,2,3]]);self.assertEqual(sorted(map(len,repaired)),[1,3]);self.assertTrue(cp.feasible(repaired))

    def test_selects_feasible_school_order(self):
        p,a=toy([(8000,0),(8100,0)],['A','B'],[[0,0],[9000,0]])
        cp=StrictProblem(p,CostParameters(max_vehicles=20));options=cp.options((0,1))
        self.assertTrue(options);self.assertTrue(all(o[2]<=10 and o[4]==(1,0) for o in options))

    def test_all_moves_and_search_pass_independent_schedule(self):
        p,a=toy([(1000,0),(1200,0),(1400,0),(1600,0),(1800,0),(2000,0)])
        cp=StrictProblem(p,CostParameters(max_vehicles=20));rng=np.random.default_rng(1);routes=cp.start(rng,.5)
        for op in OPERATORS:
            for _ in range(30):
                r=cp.mutate(routes,op,rng,.5)
                if r is not None:self.assertTrue(cp.feasible(r))
        run=search(cp,.5,1,500);plan=saved_plan(cp,run['routes'],.5);summary,rows,records,events=audit_plan(p,plan,a,cp.parameters)
        self.assertEqual(summary['students'],6)
        self.assertTrue(all(r['上车站数']<=3 and r['行驶距离_km']<=10 and r['线路总时间_min']<=30 for r in rows))


if __name__=='__main__':unittest.main()
