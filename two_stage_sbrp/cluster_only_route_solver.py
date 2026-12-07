"""Only multi-pupil collection stops consume the 3-stop allowance."""
from two_stage import Problem
from cost_time_solver import CostTimeProblem,CostParameters,canonical
from strict_route_solver import StrictProblem,RouteLimits
from cost_time_experiment import audit_plan

class ClusterOnlyProblem(StrictProblem):
    def _options(self,route):
        if not route or sum(self.base.load[j]>=2 for j in route)>self.limits.pickup_stops or sum(self.base.load[list(route)])>self.base.capacity:return ()
        return tuple(o for o in CostTimeProblem._options(self,route) if o[2]<=self.limits.distance_km+1e-8 and o[3]<=self.limits.duration_min+1e-8)

    def start(self,rng,beta):
        left=set(range(self.base.n));routes=[]
        while left:
            first=int(rng.choice(sorted(left)))
            if not self.options((first,)):raise ValueError(f'Individually infeasible stop {first}')
            left.remove(first);route=[first]
            while left:
                choices=[]
                for node in sorted(left,key=lambda j:(self.base.travel[route[-1],j],j))[:12]:
                    for pos in self.insertion_positions(route,node,rng):
                        trial=route[:pos]+[node]+route[pos:]
                        if self.options(tuple(trial)):choices.append((self.score([trial],beta)['objective'],node,trial))
                if not choices:break
                _,node,route=min(choices,key=lambda x:(x[0],x[1],x[2]));left.remove(node)
            routes.append(route)
        result=canonical(routes)
        assert self.feasible(result)
        return result

    def mutate(self,routes,operator,rng,beta):
        candidate=CostTimeProblem.mutate(self,routes,operator,rng,beta)
        return candidate if candidate and self.feasible(candidate) else None

def make_problem(inst):
    params=CostParameters(**inst['cost_parameters'])
    base=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],25,0,params.max_vehicles)
    return base,ClusterOnlyProblem(base,params,RouteLimits(**inst['design']['route_limits'])),params

def audit_strict(inst,plan):
    base,cp,params=make_problem(inst)
    assert cp.feasible(canonical(plan['routes']))
    summary,routes,records,events=audit_plan(base,plan,inst['assignment'],params)
    counts=[]
    for row,route in zip(routes,plan['routes']):
        count=sum(inst['stops'][j]['load']>=2 for j in route);counts.append(count)
        row['聚类站数']=count;row['到户接送点数']=len(route)-count
        assert count<=3 and row['行驶距离_km']<=10+1e-7 and row['线路总时间_min']<=30+1e-7
    summary.update(max_route_km=max(r['行驶距离_km'] for r in routes),max_route_min=max(r['线路总时间_min'] for r in routes),max_cluster_stops=max(counts))
    return summary,routes,records,events
