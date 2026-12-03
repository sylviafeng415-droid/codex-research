import itertools,unittest
import numpy as np
from distribution_experiment import generate_population,geometry
from dispersion_experiment import configurations,metadata
from exact_single_bus import exact_single_bus
from address_density_experiment import spatial_frame
from factorial_experiment import door_stops
from two_stage import Problem,verify


class DispersionTests(unittest.TestCase):
    def test_default_generation_retains_previous_coordinates(self):
        for family,sigma in [('clustered',300),('ribbon',200)]:
            self.assertEqual(generate_population(family,50,123),generate_population(family,50,123,sigma))
            self.assertEqual(geometry(family),geometry(family,sigma))

    def test_widening_shares_latent_draws_and_nested_pupils(self):
        for case in configurations():
            p=generate_population(case['family'],300,123,case['sigma_m'])
            self.assertEqual(p[:5],generate_population(case['family'],5,123,case['sigma_m']))
            self.assertTrue(metadata(case)['canonicalize_equivalent_home_stops'])
        a=generate_population('clustered',100,123,100);b=generate_population('clustered',100,123,900)
        self.assertEqual([s['school'] for s in a],[s['school'] for s in b])
        self.assertNotEqual(a,b)

    def test_exact_order_agrees_with_bruteforce_and_includes_own_service(self):
        students=generate_population('clustered',5,99,300);stops,assignment=door_stops(students)
        _,schools,xy,_,_=spatial_frame();p=Problem(students,schools,xy,stops,25,0,1)
        result=exact_single_bus(p);verify(p,result,assignment)
        value=min(p.evaluate_route(list(r),list(o))['cost_s'] for r in itertools.permutations(range(5)) for o in itertools.permutations(range(3)))
        self.assertAlmostEqual(value,result['total_commute_s'],places=7)

    def test_exact_merged_stop_with_walking_and_mixed_schools(self):
        students=generate_population('ribbon',5,22,50)
        students[1]['x']=students[0]['x']+20;students[1]['y']=students[0]['y']
        stops,assignment=door_stops(students)
        stops[0].update(students=[0,1],load=2,walk_sum_s=20/students[1]['walking_speed'])
        stops=stops[:1]+stops[2:]
        for j,s in enumerate(stops):s['id']=j
        assignment=[0,0,1,2,3];_,schools,xy,_,_=spatial_frame()
        p=Problem(students,schools,xy,stops,25,0,1);result=exact_single_bus(p);verify(p,result,assignment)
        value=min(p.evaluate_route(list(r),list(o))['cost_s'] for r in itertools.permutations(range(4)) for o in itertools.permutations(range(3)))+sum(p.walk)
        self.assertAlmostEqual(value,result['total_commute_s'],places=7)


if __name__=='__main__':unittest.main()
