import itertools,unittest,tempfile,json
from pathlib import Path
import numpy as np
from cost_time_solver import CostTimeProblem,CostParameters,canonical,search,OPERATORS
from factorial_experiment import door_stops
from two_stage import Problem,verify


def toy(capacity=5):
    students=[dict(id=i+1,school=['A','B'][i%2],fixed=False,wheelchair=0,x=float(x),y=float(y),walking_speed=1.,walking_limit_s=600) for i,(x,y) in enumerate([(0,0),(400,50),(800,200),(100,400),(900,500)])]
    stops,assignment=door_stops(students);base=Problem(students,['A','B'],np.array([[1000.,0.],[1000.,700.]]),stops,capacity,0,5)
    return base,assignment


class CostTimeTests(unittest.TestCase):
    def test_fast_objectives_match_independent_core_schedule(self):
        base,assignment=toy();problem=CostTimeProblem(base,CostParameters(max_vehicles=5))
        for beta in [0,.5,2,None]:
            for route in [[0,2,1,4,3],[4,3,2,1,0]]:
                value=problem.score([route],beta);order=value['school_orders'][0];evaluated=base.evaluate_route(route,order)
                exact=min((100+20*base.evaluate_route(route,list(o))['distance_m']/1000+(0 if beta is None else beta)*base.evaluate_route(route,list(o))['cost_s']/60,list(o)) if beta is not None else (base.evaluate_route(route,list(o))['cost_s']/60,list(o)) for o in itertools.permutations([0,1]))
                self.assertAlmostEqual(value['objective'],exact[0],places=7)
                self.assertAlmostEqual(value['ride_student_min'],evaluated['cost_s']/60,places=7)
                saved=dict(routes=[route],school_orders=[order],total_commute_s=value['ride_student_min']*60)
                verify(base,saved,assignment)

    def test_fixed_cost_and_walk_conversion(self):
        base,_=toy();base.walk[0]=120.
        problem=CostTimeProblem(base,CostParameters(fixed_per_bus_trip=80,variable_per_km=0,walking_multiplier=2,max_vehicles=5))
        score=problem.score([[0,1,2],[3,4]],.5)
        self.assertEqual(score['operating_cost'],160)
        self.assertAlmostEqual(score['student_generalized_min']-score['ride_student_min'],4)
        self.assertAlmostEqual(score['objective'],160+.5*score['student_generalized_min'])

    def test_moves_preserve_coverage_capacity_and_can_change_fleet(self):
        base,_=toy();problem=CostTimeProblem(base,CostParameters(max_vehicles=5));rng=np.random.default_rng(2)
        start=canonical([[0,1,2],[3,4]])
        for operator in OPERATORS:
            seen=[]
            for _ in range(40):
                new=problem.mutate(start,operator,rng,.5)
                if new is not None:self.assertTrue(problem.feasible(new));seen.append(new)
            self.assertTrue(seen,operator)
            if operator=='split':self.assertTrue(any(len(r)>len(start) for r in seen))
            if operator=='merge':self.assertTrue(any(len(r)<len(start) for r in seen))

    def test_repeatable_search_and_nonincreasing_best(self):
        base,_=toy();a=search(CostTimeProblem(base,CostParameters(max_vehicles=5)),.5,0,350)
        b=search(CostTimeProblem(base,CostParameters(max_vehicles=5)),.5,0,350)
        self.assertEqual(a['routes'],b['routes']);self.assertEqual(a['final'],b['final'])
        history=[a['initial']['objective']]+[r['best_objective'] for r in a['history']]+[a['final']['objective']]
        self.assertTrue(all(y<=x+1e-8 for x,y in zip(history,history[1:])))

    def test_capacity_candidate_sharing_keeps_only_feasible_plans(self):
        from cost_time_experiment import share_compatible_capacity_pools
        base,assignment=toy(25)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for mode in ['door','cluster']:
                for cap in [25,50]:
                    folder=root/f'C{cap}_{mode}';folder.mkdir()
                    inst=dict(students=base.students,schools=base.schools,school_xy=base.school_xy.tolist(),
                        stops=base.stops,assignment=assignment,capacity=cap,
                        cost_parameters=dict(fixed_per_bus_trip=100.,variable_per_km=20.,walking_multiplier=1.,max_vehicles=5))
                    (folder/'instance.json').write_text(json.dumps(inst))
                    routes=[[0,1,2,3,4]] if cap==25 else [[0,1],[2,3,4]]
                    (folder/'candidate_pool.json').write_text(json.dumps([dict(routes=routes,source_runs=[dict(target='cost_only',seed=0)])]))
            receipts=share_compatible_capacity_pools(root,[0.,None]);self.assertTrue(all(r['shared'] for r in receipts))
            for mode in ['door','cluster']:
                for cap in [25,50]:
                    folder=root/f'C{cap}_{mode}'
                    self.assertEqual(len(json.loads((folder/'candidate_pool.json').read_text())),2)
                    self.assertTrue(json.loads((folder/'selected/cost_only/metrics.json').read_text())['audit_passed'])


if __name__=='__main__':unittest.main()
