import unittest
from joint_pickup_experiment import joint_layout,choose_training_rule
from cluster_threshold_experiment import threshold_layout,signature
from test_cluster_threshold import toy
from two_stage import Problem
from cost_time_solver import CostParameters,CostTimeProblem


class JointPickupTests(unittest.TestCase):
    def test_mean_distance_gate_and_same_coverage(self):
        students,clusters=toy();stops,a,kept=joint_layout(students,clusters,2,60)
        self.assertEqual(kept,[0]);self.assertEqual(len(stops),5)
        self.assertEqual(sorted(i for s in stops for i in s['students']),list(range(6)))
        self.assertTrue(all(i in stops[a[i]]['students'] for i in range(6)))

    def test_unlimited_mean_reproduces_size_only_rule(self):
        students,clusters=toy()
        for m in [2,3,4,5]:
            stops,a,_=joint_layout(students,clusters,m,None)
            other,b=threshold_layout(students,clusters,m)
            self.assertEqual(signature(stops),signature(other));self.assertEqual(a,b)

    def test_eta_adds_constant_to_each_fixed_layout(self):
        students,clusters=toy();stops,a,_=joint_layout(students,clusters,2,None)
        p=Problem(students,['A'],[[1500.,0.]],stops,25,0,14)
        one=CostTimeProblem(p,CostParameters(walking_multiplier=1));three=CostTimeProblem(p,CostParameters(walking_multiplier=3))
        for routes in [[[0,1,2]],[[0,2],[1]],[[2,1,0]]]:
            x=one.score(routes,.5);y=three.score(routes,.5)
            self.assertAlmostEqual(y['objective']-x['objective'],one.walk_min)
            self.assertEqual(x['school_orders'],y['school_orders'])

    def test_selection_does_not_use_validation_objectives(self):
        rows=[dict(label='original',eta=1.,kind='rule',m=2,mean_limit_m=300,weighted_objective=10.),
            dict(label='original',eta=1.,kind='rule',m=2,mean_limit_m=None,weighted_objective=10.),
            dict(label='heldout',eta=1.,kind='rule',m=3,mean_limit_m=100,weighted_objective=0.)]
        selected=choose_training_rule(rows,1.)
        self.assertEqual(selected['label'],'original');self.assertIsNone(selected['mean_limit_m'])


if __name__=='__main__':unittest.main()
