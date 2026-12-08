import copy,unittest
import numpy as np
from cost_time_solver import CostParameters,canonical,search
from time_only_route_solver import TimeOnlyProblem
from route_feedback import standalone_service,screen_groups,feedback_proposals
from accessible_grouping import group_location,to_layout
from test_cost_time_solver import toy
from two_stage import Problem
from cost_time_experiment import saved_plan,audit_plan

class FeedbackTests(unittest.TestCase):
    def test_repair_invariant_to_fixed_layout_walk_constant(self):
        base,_=toy();params=CostParameters(fixed_per_bus_trip=1,variable_per_km=5,max_vehicles=5)
        zero=TimeOnlyProblem(base,params);other=copy.deepcopy(base);other.walk[:]=6000
        walk=TimeOnlyProblem(other,params);routes=canonical([[0,1,2],[3,4]])
        for seed in range(40):
            a=zero.mutate(routes,'repair',np.random.default_rng(seed),.5)
            b=walk.mutate(routes,'repair',np.random.default_rng(seed),.5)
            self.assertEqual(a,b,seed)
        self.assertAlmostEqual(walk.score(routes,.5)['objective']-zero.score(routes,.5)['objective'],250.)

    def test_new_route_increment_matches_full_plan_difference(self):
        base,_=toy();base.walk[:]=600
        p=TimeOnlyProblem(base,CostParameters(variable_per_km=5,max_vehicles=5))
        for beta in [.5,None]:
            delta=p.score([[0],[1]],beta)['objective']-p.score([[0]],beta)['objective']
            self.assertAlmostEqual(delta,p.route_objective_excluding_walk([1],beta))

    def test_nearby_cross_school_group_rejected_but_singletons_pass(self):
        base,_=toy();students=copy.deepcopy(base.students[:2])
        for i,s in enumerate(students):s.update(x=float(i*20),y=0.,school=['A','B'][i])
        schools=['A','B'];xy=[[-10000.,0.],[10000.,0.]]
        groups=[]
        for ids in [[0],[1],[0,1]]:
            site,walk=group_location(students,ids,100)
            groups.append(dict(students=ids,x=site[0],y=site[1],walking_min=walk))
        kept,receipt=screen_groups(students,groups,schools,xy)
        self.assertEqual([g['students'] for g in kept],[[0],[1]])
        self.assertEqual(receipt['rejected'],1)

    def test_screen_matches_independent_route_clock_and_feedback_preserves_pupils(self):
        base,_=toy();students=base.students
        for student in students:student['walking_limit_s']=1000/student['walking_speed']
        site,walk=group_location(students,list(range(5)),1000)
        group=dict(students=list(range(5)),x=site[0],y=site[1],walking_min=walk)
        stops,assignment=to_layout(students,[group])
        b=Problem(students,base.schools,base.school_xy,stops,25,0,5)
        cp=TimeOnlyProblem(b,CostParameters(variable_per_km=5,max_vehicles=5))
        check=standalone_service(students,group,base.schools,base.school_xy)
        self.assertAlmostEqual(check['min_duration_min'],min(o[3] for o in cp.options((0,))))
        plan=saved_plan(cp,((0,),),.5);_,_,records,_=audit_plan(b,plan,assignment,cp.parameters)
        inst=dict(students=students,stops=stops,assignment=assignment,schools=base.schools,school_xy=base.school_xy.tolist())
        before=copy.deepcopy(inst);proposals=feedback_proposals(inst,records,1000)
        self.assertEqual(inst,before);self.assertTrue(proposals)
        for proposal in proposals:
            self.assertEqual(sorted(i for s in proposal['stops'] for i in s['students']),list(range(5)))
            for i,student in enumerate(students):
                stop=proposal['stops'][proposal['assignment'][i]]
                self.assertLessEqual(abs(stop['x']-student['x'])+abs(stop['y']-student['y']),1000+1e-6)

if __name__=='__main__':unittest.main()
