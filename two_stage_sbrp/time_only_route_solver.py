"""Capacity and duration constrained routes, with no distance or pickup cap."""
import math
import numpy as np
from cost_time_solver import CostTimeProblem, CostParameters, canonical
from two_stage import Problem
from cost_time_experiment import audit_plan

class TimeOnlyProblem(CostTimeProblem):
    def __init__(self, base, parameters, duration_min=30.):
        if not math.isfinite(duration_min) or duration_min<=0:raise ValueError('Positive finite duration required')
        self.duration_min=duration_min
        super().__init__(base, parameters)

    def _options(self, route):
        if not route or sum(self.base.load[list(route)])>self.base.capacity:return ()
        return tuple(o for o in super()._options(route) if o[3]<=self.duration_min+1e-8)

    def route_choice(self, route, beta):
        options=self.options(tuple(route))
        return min(options,key=lambda o:(self.scalar(o[0],o[1],beta),o[0],o[1],o[4])) if options else (math.inf,math.inf,math.inf,math.inf,())

    def feasible(self, routes):
        return super().feasible(routes) and all(bool(self.options(tuple(r))) for r in routes)

    def start(self, rng, beta):
        left=set(range(self.base.n));routes=[]
        while left:
            first=int(rng.choice(sorted(left)))
            if not self.options((first,)):raise ValueError(f'Individually infeasible pickup {first}')
            left.remove(first);route=[first]
            while left:
                choices=[]
                for node in sorted(left,key=lambda j:(self.base.travel[route[-1],j],j))[:12]:
                    for position in self.insertion_positions(route,node,rng):
                        trial=route[:position]+[node]+route[position:]
                        if self.options(tuple(trial)):choices.append((self.score([trial],beta)['objective'],node,trial))
                if not choices:break
                _,node,route=min(choices,key=lambda c:(c[0],c[1],c[2]));left.remove(node)
            routes.append(route)
        result=canonical(routes)
        if not self.feasible(result):raise ValueError('No fleet/time feasible initialization')
        return result

    def repair_by_splitting(self, routes):
        repaired=[]
        for route in routes:
            batch=[]
            for node in route:
                trial=batch+[node]
                if self.options(tuple(trial)):batch=trial
                else:
                    if batch:repaired.append(batch)
                    batch=[node]
                    if not self.options(tuple(batch)):raise ValueError(f'Individually infeasible pickup {node}')
            if batch:repaired.append(batch)
        result=canonical(repaired)
        return result if self.feasible(result) else None

    def mutate(self, routes, operator, rng, beta):
        candidate=super().mutate(routes,operator,rng,beta)
        return candidate if candidate and self.feasible(candidate) else None


def make_problem(instance):
    parameters=CostParameters(**instance['cost_parameters'])
    base=Problem(instance['students'],instance['schools'],instance['school_xy'],instance['stops'],25,0,parameters.max_vehicles)
    return base,TimeOnlyProblem(base,parameters,instance['design']['route_limits']['duration_min']),parameters


def audit_time_only(instance, plan):
    base,problem,parameters=make_problem(instance)
    assert problem.feasible(canonical(plan['routes']))
    summary,vehicles,students,events=audit_plan(base,plan,instance['assignment'],parameters)
    for row,route in zip(vehicles,plan['routes']):
        row['集合站数']=sum(instance['stops'][j]['load']>=2 for j in route)
        row['到户点数']=sum(instance['stops'][j]['load']==1 for j in route)
        assert row['线路总时间_min']<=problem.duration_min+1e-6
    summary.update(max_route_km=max(r['行驶距离_km'] for r in vehicles),max_route_min=max(r['线路总时间_min'] for r in vehicles),
                   max_pickup_stops=max(len(r) for r in plan['routes']),max_collection_stops=max(r['集合站数'] for r in vehicles))
    return summary,vehicles,students,events
