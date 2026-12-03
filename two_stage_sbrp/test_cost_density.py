import copy,json,tempfile,unittest
from pathlib import Path
from address_density_experiment import generate_pool,spatial_frame,save_json
from cost_density_experiment import fleet_limit,make_instance,solve_case
from report_cost_density import paired_comparison


class CostDensityTests(unittest.TestCase):
    def test_nested_population_and_fixed_frame(self):
        small=generate_pool(50,123);large=generate_pool(100,123)
        self.assertEqual(small,large[:50])
        _,_,_,_,bounds=spatial_frame()
        for s in large:
            self.assertTrue(bounds[0,0]<=s['x']<=bounds[1,0] and bounds[0,1]<=s['y']<=bounds[1,1])
        self.assertEqual(fleet_limit(100),14);self.assertEqual(fleet_limit(178),16);self.assertEqual(fleet_limit(900),72)

    def test_paired_percentage_is_within_same_population(self):
        d=dict(label='s',spatial_seed=1,students=50,density=1.,beta=.5,objective=1000.,operator_cost=500.,fleet_distance_km=20.,mean_commute_min=20.,vehicles=3,max_individual_ride_min=40.)
        c=dict(d,objective=900.,operator_cost=400.,fleet_distance_km=18.,mean_commute_min=25.,vehicles=2,max_individual_ride_min=45.)
        r=paired_comparison(d,c)
        self.assertAlmostEqual(r['objective_saving_pct'],10)
        self.assertAlmostEqual(r['mean_commute_min_saving_pct'],-25)
        self.assertTrue(r['cluster_better'])

    def test_resume_and_complete_audit_on_small_generated_case(self):
        _,schools,xy,projection,bounds=spatial_frame()
        import hashlib,numpy as np
        from two_stage import SOURCE
        design=dict(counts=[12],sigma_m=200.,schools=schools,school_xy=xy.tolist(),projection=projection,
            bounds_m=bounds.tolist(),area_km2=float(np.prod(bounds[1]-bounds[0])/1e6),
            iterations=100,solver_seeds=[0],betas=[.5],source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
            cost_parameters=dict(fixed_per_bus_trip=100.,variable_per_km=20.,walking_multiplier=1.))
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp);save_json(path/'design.json',design)
            for mode in ['door','cluster']:
                task=(temp,'spatial_123',123,12,mode)
                solve_case(task);folder=path/'spatial_123'/f'N12_{mode}'
                before=json.loads((folder/'selected_summary.json').read_text());solve_case(task)
                self.assertEqual(before,json.loads((folder/'selected_summary.json').read_text()))
                self.assertTrue(before[0]['audit_passed']);self.assertEqual(before[0]['students'],12)


if __name__=='__main__':unittest.main()
