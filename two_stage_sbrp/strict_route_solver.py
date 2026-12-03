"""Hard route limits for the existing variable-fleet cost/time solver."""
from dataclasses import dataclass
import math
import numpy as np
from cost_time_solver import CostTimeProblem,canonical


@dataclass(frozen=True)
class RouteLimits:
    distance_km:float=10.
    duration_min:float=30.
    pickup_stops:int=3

    def __post_init__(self):
        if self.distance_km<=0 or self.duration_min<=0 or self.pickup_stops<1:raise ValueError('Positive route limits required')


class StrictProblem(CostTimeProblem):
    def __init__(self,base,parameters,limits=RouteLimits()):
        self.limits=limits
        super().__init__(base,parameters)

    def _options(self,route):
        if not route or len(route)>self.limits.pickup_stops or sum(self.base.load[list(route)])>self.base.capacity:return ()
        return tuple(o for o in super()._options(route) if o[2]<=self.limits.distance_km+1e-8 and o[3]<=self.limits.duration_min+1e-8)

    def route_choice(self,route,beta):
        options=self.options(tuple(route))
        return min(options,key=lambda x:(self.scalar(x[0],x[1],beta),x[0],x[1],x[4])) if options else (math.inf,math.inf,math.inf,math.inf,())

    def feasible(self,routes):
        return super().feasible(routes) and all(bool(self.options(tuple(r))) for r in routes)

    def repair_by_splitting(self,routes):
        """Keep target stops whole, splitting any oversized or long route."""
        output=[]
        for route in routes:
            batch=[]
            for node in route:
                trial=batch+[node]
                if not self.options(tuple(trial)):
                    if batch:output.append(batch)
                    batch=[node]
                    if not self.options(tuple(batch)):raise ValueError(f'Stop {node} is individually infeasible under hard route limits')
                else:batch=trial
            if batch:output.append(batch)
        result=canonical(output)
        return result if self.feasible(result) else None

    def start(self,rng,beta):
        left=set(range(self.base.n));routes=[]
        for node in left:
            if not self.options((node,)):raise ValueError(f'Stop {node} has no individually feasible school sequence')
        while left:
            first=int(rng.choice(sorted(left)));left.remove(first);route=[first]
            while len(route)<self.limits.pickup_stops:
                nearby=sorted(left,key=lambda j:(self.base.travel[route[-1],j],j))[:12];choices=[]
                for node in nearby:
                    for position in range(len(route)+1):
                        trial=route[:position]+[node]+route[position:]
                        if self.options(tuple(trial)):choices.append((self.score([trial],beta)['objective'],node,trial))
                if not choices:break
                choices.sort(key=lambda x:(x[0],x[1],x[2]));pick=0 if rng.random()<.85 else int(rng.integers(min(3,len(choices))))
                _,node,route=choices[pick];left.remove(node)
            routes.append(route)
        result=canonical(routes)
        if not self.feasible(result):raise ValueError('No feasible initialization under fleet/route limits')
        return result

    def mutate(self,routes,operator,rng,beta):
        if operator=='merge':
            eligible=[a for a,r in enumerate(routes) if len(r)<self.limits.pickup_stops]
            pairs=[(a,b) for i,a in enumerate(eligible) for b in eligible[i+1:] if len(routes[a])+len(routes[b])<=self.limits.pickup_stops and sum(self.base.load[list(routes[a])])+sum(self.base.load[list(routes[b])])<=self.base.capacity]
            if not pairs:return None
            a,b=pairs[int(rng.integers(len(pairs)))];ra=list(routes[a]);rb=list(routes[b])
            choices=[x+y for x in [ra,ra[::-1]] for y in [rb,rb[::-1]]]+[y+x for x in [ra,ra[::-1]] for y in [rb,rb[::-1]]]
            choices=[r for r in choices if self.options(tuple(r))]
            if not choices:return None
            changed=[list(r) for r in routes];changed[a]=min(choices,key=lambda r:self.score([r],beta)['objective']);changed.pop(b);return canonical(changed)
        if operator=='repair':
            removed=set(map(int,rng.choice(self.base.n,min(3,self.base.n),replace=False)))
            changed=[[j for j in r if j not in removed] for r in routes];changed=[r for r in changed if r]
            for node in rng.permutation(sorted(removed)).tolist():
                choices=[]
                for a,route in enumerate(changed):
                    if len(route)>=self.limits.pickup_stops:continue
                    before=self.score([route],beta)['objective']
                    for pos in range(len(route)+1):
                        trial=route[:pos]+[node]+route[pos:]
                        if self.options(tuple(trial)):choices.append((self.score([trial],beta)['objective']-before,a,trial))
                if len(changed)<self.parameters.max_vehicles:choices.append((self.score([[node]],beta)['objective'],len(changed),[node]))
                if not choices:return None
                _,a,trial=min(choices,key=lambda x:(x[0],x[1],x[2]))
                if a==len(changed):changed.append(trial)
                else:changed[a]=trial
            result=canonical(changed)
        else:result=super().mutate(routes,operator,rng,beta)
        return result if result is not None and self.feasible(result) else None
