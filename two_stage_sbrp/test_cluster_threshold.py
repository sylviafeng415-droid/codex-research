import unittest
import numpy as np
from cluster_threshold_experiment import threshold_layout,signature,transfer_plan
from cost_time_solver import canonical,CostParameters,CostTimeProblem
from cost_time_experiment import saved_plan,audit_plan
from two_stage import Problem


def toy():
    pupils=[dict(id=i+1,school='A',fixed=False,wheelchair=0,x=float(x),y=0.,walking_speed=1.,walking_limit_s=600) for i,x in enumerate([0,100,300,400,500,900])]
    clusters=[dict(x=50.,y=0.,students=[0,1]),dict(x=400.,y=0.,students=[2,3,4]),dict(x=900.,y=0.,students=[5])]
    return pupils,clusters


class ClusterThresholdTests(unittest.TestCase):
    def test_endpoints_membership_and_unchanged_candidates(self):
        pupils,clusters=toy();before=str(clusters)
        a,aa=threshold_layout(pupils,clusters,1);b,ba=threshold_layout(pupils,clusters,2)
        self.assertEqual(signature(a),signature(b));self.assertEqual(len(a),3)
        c,ca=threshold_layout(pupils,clusters,3);self.assertEqual(len(c),4)
        home,ha=threshold_layout(pupils,clusters,4);self.assertEqual(len(home),6)
        self.assertTrue(all(s['walk_sum_s']==0 for s in home));self.assertEqual(str(clusters),before)
        for stops,assignment in [(a,aa),(c,ca),(home,ha)]:
            self.assertEqual(sorted(i for s in stops for i in s['students']),list(range(6)))
            self.assertTrue(all(i in stops[assignment[i]]['students'] for i in range(6)))

    def test_transfer_keeps_vehicle_members_and_rejects_split_group(self):
        pupils,clusters=toy();group,ga=threshold_layout(pupils,clusters,1);home,ha=threshold_layout(pupils,clusters,4)
        routes=[[0,1],[2]];expanded=transfer_plan(routes,group,home,ha)
        def sets(routes,stops):return sorted(tuple(sorted(i for j in r for i in stops[j]['students'])) for r in routes)
        self.assertEqual(sets(routes,group),sets(expanded,home))
        self.assertIsNotNone(transfer_plan(expanded,home,group,ga))
        self.assertIsNone(transfer_plan([[0,2,3,4],[1,5]],home,group,ga))

    def test_mapped_layout_score_has_independently_valid_schedule(self):
        pupils,clusters=toy();source,sa=threshold_layout(pupils,clusters,1)
        for threshold in [1,2,3,4]:
            stops,assignment=threshold_layout(pupils,clusters,threshold)
            routes=transfer_plan([[0,1],[2]],source,stops,assignment)
            base=Problem(pupils,['A'],np.array([[1500.,0.]]),stops,25,0,14)
            params=CostParameters();cp=CostTimeProblem(base,params);self.assertTrue(cp.feasible(routes))
            summary,_,records,_=audit_plan(base,saved_plan(cp,routes,.5),assignment,params)
            self.assertEqual(summary['students'],6);self.assertTrue(summary['audit_passed'])
            self.assertAlmostEqual(summary['objective'],summary['operator_cost']+.5*sum(r['commute_s'] for r in records)/60)


if __name__=='__main__':unittest.main()
