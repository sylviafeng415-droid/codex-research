import copy,unittest
import numpy as np
from test_strict_route import toy
from time_only_route_solver import TimeOnlyProblem
from cost_time_solver import CostParameters,search
from cost_time_experiment import saved_plan
from walk_radius_unrestricted_experiment import check_walk,choose_caps
from accessible_grouping import group_location,enumerate_groups,partition,to_layout

class WalkRadiusUnrestrictedTests(unittest.TestCase):
    def test_length_and_pickup_caps_removed_but_duration_retained(self):
        base,_=toy([(12000,0),(12100,0),(12200,0),(12300,0)])
        cp=TimeOnlyProblem(base,CostParameters(max_vehicles=20),30)
        options=cp.options((0,1,2,3))
        self.assertTrue(options);self.assertGreater(options[0][2],10)
        self.assertTrue(all(o[3]<=30 for o in options))
        self.assertTrue(cp.feasible(((0,1,2,3),)))
        far,_=toy([(15000,0)]);self.assertFalse(TimeOnlyProblem(far,CostParameters(max_vehicles=20),30).options((0,)))

    def test_individual_cap_not_average_or_euclidean(self):
        pupils=[dict(x=0,y=0),dict(x=300,y=0)]
        inst=dict(students=pupils,stops=[dict(students=[0,1],load=2,x=0,y=0)],assignment=[0,0])
        with self.assertRaises(AssertionError):check_walk(inst,200) # mean150 does not satisfy individual300
        inst['stops'][0].update(x=150,y=0)
        self.assertEqual(check_walk(inst,150),[150,150])
        inst['students'][1]=dict(x=150,y=150)
        with self.assertRaises(AssertionError):check_walk(inst,100)

    def test_accessible_pair_between_R_and_twice_R(self):
        students=[dict(x=0.,y=0.,walking_speed=1.),dict(x=180.,y=0.,walking_speed=1.2)]
        groups=enumerate_groups(students,100);selected,receipt=partition(students,groups)
        self.assertEqual(receipt['status'],0);self.assertEqual(len(selected),1)
        stops,a=to_layout(students,selected);self.assertLessEqual(max(check_walk(dict(students=students,stops=stops,assignment=a),100)),100+1e-6)

    def test_nested_policy_retains_better_tighter_and_door_plan(self):
        rows=[dict(layout='door',max_walk_m=0,objective=100.,operator_cost=90.,mean_commute_min=1.),
              dict(layout='100',max_walk_m=100,objective=110.,operator_cost=80.,mean_commute_min=2.),
              dict(layout='150',max_walk_m=150,objective=90.,operator_cost=70.,mean_commute_min=3.),
              dict(layout='200',max_walk_m=200,objective=120.,operator_cost=60.,mean_commute_min=4.)]
        selected=choose_caps(rows,[0,100,150,200])
        self.assertEqual([r['layout'] for r in selected],['door','door','150','150'])

    def test_solver_is_deterministic_and_does_not_drop_students(self):
        base,a=toy([(1000,0),(1200,0),(1400,0),(1600,0),(1800,0)])
        cp=TimeOnlyProblem(base,CostParameters(max_vehicles=20),30);initial=cp.start(np.random.default_rng(0),.5)
        one=search(cp,.5,1,150,initial_routes=initial);two=search(cp,.5,1,150,initial_routes=initial)
        self.assertEqual(one['routes'],two['routes']);self.assertEqual(one['final'],two['final'])
        self.assertEqual(sorted(i for r in one['routes'] for i in r),list(range(5)))
        self.assertTrue(cp.feasible(tuple(tuple(r) for r in one['routes'])))

if __name__=='__main__':unittest.main()
