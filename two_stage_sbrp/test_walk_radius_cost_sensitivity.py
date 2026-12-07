import copy,unittest
from test_strict_route import toy
from cost_time_solver import CostParameters,canonical
from time_only_route_solver import TimeOnlyProblem
from walk_radius_cost_sensitivity import changed_instance

class CostSensitivityTests(unittest.TestCase):
    def test_price_change_preserves_fixed_cost_and_all_service_time(self):
        base,_=toy([(1000,0),(1400,0),(1800,0)])
        route=(0,1,2)
        before=TimeOnlyProblem(base,CostParameters(variable_per_km=20,max_vehicles=20))
        after=TimeOnlyProblem(base,CostParameters(variable_per_km=5,max_vehicles=20))
        a=before.route_choice(route,.5);b=after.route_choice(route,.5)
        self.assertAlmostEqual(b[0],100+5*b[2])
        self.assertAlmostEqual(a[0]-b[0],15*a[2])
        self.assertAlmostEqual(a[1],b[1]);self.assertAlmostEqual(a[3],b[3])
        self.assertNotAlmostEqual(b[0],a[0]/4)
        self.assertTrue(after.feasible((route,)))

    def test_immutable_source_and_only_requested_coefficient_changes(self):
        original=dict(students=[dict(id=1)],stops=[dict(students=[0])],assignment=[0],schools=['A'],school_xy=[[0,0]],
                      capacity=25,cost_parameters=dict(fixed_per_bus_trip=100.,variable_per_km=20.,walking_multiplier=1.,max_vehicles=178),design={'old':True})
        frozen=copy.deepcopy(original);result=changed_instance(original,5,{'new':True})
        self.assertEqual(original,frozen)
        for key in ['students','stops','assignment','schools','school_xy','capacity']:self.assertEqual(result[key],original[key])
        self.assertEqual(result['cost_parameters'],dict(original['cost_parameters'],variable_per_km=5.))

if __name__=='__main__':unittest.main()

