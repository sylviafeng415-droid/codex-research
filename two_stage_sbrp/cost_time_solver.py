"""Variable-fleet routing with operator cost and student-time trade-offs.

Simple weighted-sum simulated annealing with relocate/swap/reverse/split/merge/
cross and small destroy-repair neighborhoods. Stops are fixed candidates, not
jointly optimized locations. Route school orders (at most three) are enumerated.
"""
from __future__ import annotations
import itertools,math,time
from dataclasses import dataclass,asdict
from functools import lru_cache
import numpy as np


@dataclass(frozen=True)
class CostParameters:
    fixed_per_bus_trip:float=100.
    variable_per_km:float=20.
    walking_multiplier:float=1.
    max_vehicles:int=14

    def __post_init__(self):
        if self.fixed_per_bus_trip<0 or self.variable_per_km<0 or self.walking_multiplier<0 or self.max_vehicles<1:
            raise ValueError('Cost coefficients must be nonnegative, fleet positive')
        if not all(math.isfinite(x) for x in [self.fixed_per_bus_trip,self.variable_per_km,self.walking_multiplier]):raise ValueError('Finite coefficients required')


def canonical(routes):
    return tuple(sorted((tuple(map(int,r)) for r in routes if len(r)),key=lambda r:(min(r),r)))


class CostTimeProblem:
    def __init__(self,base,parameters=CostParameters()):
        self.base=base;self.parameters=parameters
        if parameters.max_vehicles>base.fleet:raise ValueError('Fleet limit exceeds base verifier limit')
        self.walk_min=float(sum(base.walk))/60
        self.options=lru_cache(maxsize=70000)(self._options)

    def _options(self,route):
        p=self.base;ids=np.asarray(route,dtype=int);loads=p.load[ids];prefix=np.cumsum(loads)
        travel_s=float(p.travel[ids[:-1],ids[1:]].sum()) if len(ids)>1 else 0.
        pickup_service=19+2.6*loads
        ride_s=float(np.dot(prefix,pickup_service))
        if len(ids)>1:ride_s+=float(np.dot(prefix[:-1],p.travel[ids[:-1],ids[1:]]))
        demand=p.attract[ids].sum(axis=0);school_ids=list(map(int,np.flatnonzero(demand)));options=[]
        for order in itertools.permutations(school_ids):
            onboard=int(prefix[-1]);last=int(ids[-1]);riding=ride_s;drive=travel_s;duration=travel_s+float(pickup_service.sum())
            for school in order:
                node=p.n+school;t=float(p.travel[last,node]);service=29+1.9*int(demand[school])
                riding+=onboard*(t+service);drive+=t;duration+=t+service
                onboard-=int(demand[school]);last=node
            distance=drive/120. # 30 km/h = one kilometre per 120 seconds.
            operating=self.parameters.fixed_per_bus_trip+self.parameters.variable_per_km*distance
            options.append((float(operating),float(riding/60),float(distance),float(duration/60),tuple(order)))
        return tuple(options)

    @staticmethod
    def scalar(operating,student_min,beta):
        return student_min if beta is None else operating+beta*student_min

    def route_choice(self,route,beta):
        if beta is not None and (beta<0 or not math.isfinite(beta)):raise ValueError('Invalid time coefficient')
        return min(self.options(tuple(route)),key=lambda x:(self.scalar(x[0],x[1],beta),x[0],x[1],x[4]))

    def score(self,routes,beta):
        options=[self.route_choice(r,beta) for r in routes]
        op=sum(x[0] for x in options);ride=sum(x[1] for x in options)
        students=ride+self.parameters.walking_multiplier*self.walk_min
        return dict(objective=self.scalar(op,students,beta),operating_cost=op,student_generalized_min=students,
            ride_student_min=ride,walk_student_min=self.walk_min,distance_km=sum(x[2] for x in options),
            fleet_route_min=sum(x[3] for x in options),school_orders=[list(x[4]) for x in options])

    def route_objective_excluding_walk(self,route,beta):
        """Comparable route contribution; layout-wide walking is constant.

        Use for repair deltas, including a newly opened route. Calling score on
        a route fragment would add the whole layout's walking constant.
        """
        option=self.route_choice(route,beta)
        return self.scalar(option[0],option[1],beta)

    def feasible(self,routes):
        p=self.base
        return (0<len(routes)<=self.parameters.max_vehicles and
            all(len(r)>0 and int(p.load[list(r)].sum())<=p.capacity for r in routes) and
            sorted(j for r in routes for j in r)==list(range(p.n)))

    def start(self,rng,beta):
        p=self.base;remaining=set(range(p.n));routes=[]
        while remaining:
            first=int(rng.choice(sorted(remaining)));remaining.remove(first);route=[first];load=int(p.load[first])
            while True:
                feasible=[j for j in remaining if load+p.load[j]<=p.capacity]
                if not feasible:break
                nearest=sorted(feasible,key=lambda j:(p.travel[route[-1],j],j))[:3]
                j=nearest[0] if rng.random()<.8 else int(rng.choice(nearest))
                remaining.remove(j);route.append(j);load+=int(p.load[j])
            reverse=route[::-1]
            if self.score([reverse],beta)['objective']<self.score([route],beta)['objective']:route=reverse
            routes.append(route)
        result=canonical(routes)
        if not self.feasible(result):raise RuntimeError('Greedy start exceeded fleet; increase fleet or change initialization')
        return result

    def insertion_positions(self,route,node,rng):
        if not route:return [0]
        closest=min(range(len(route)),key=lambda j:self.base.travel[route[j],node])
        return sorted({0,len(route),closest,closest+1,int(rng.integers(len(route)+1))})

    def mutate(self,routes,operator,rng,beta):
        p=self.base;routes=[list(r) for r in routes];k=len(routes)
        if operator in ['reverse','intra','split']:
            eligible=[a for a,r in enumerate(routes) if len(r)>=2]
            if not eligible:return None
            a=int(rng.choice(eligible));r=routes[a];i,j=sorted(rng.choice(len(r),2,replace=False).tolist())
            if operator=='reverse':routes[a]=r[:i]+r[i:j+1][::-1]+r[j+1:]
            elif operator=='intra':
                node=r.pop(i);r.insert(int(rng.integers(len(r)+1)),node)
            else:
                if k>=self.parameters.max_vehicles:return None
                cut=int(rng.integers(1,len(r)));routes[a]=r[:cut];routes.append(r[cut:])
        elif operator=='merge':
            pairs=[(a,b) for a in range(k) for b in range(a+1,k) if sum(p.load[routes[a]])+sum(p.load[routes[b]])<=p.capacity]
            if not pairs:return None
            a,b=pairs[int(rng.integers(len(pairs)))];ra,rb=routes[a],routes[b]
            options=[aa+bb for aa in [ra,ra[::-1]] for bb in [rb,rb[::-1]]]+[bb+aa for aa in [ra,ra[::-1]] for bb in [rb,rb[::-1]]]
            routes[a]=min(options,key=lambda r:self.score([r],beta)['objective']);routes.pop(b)
        elif operator=='repair':
            size=min(int(rng.integers(2,5)),p.n)
            removed=set(map(int,rng.choice(p.n,size,replace=False)))
            routes=[list(r) for r in routes if any(j not in removed for j in r)]
            routes=[[j for j in r if j not in removed] for r in routes]
            for node in rng.permutation(sorted(removed)).tolist():
                choices=[]
                for a,r in enumerate(routes):
                    if sum(p.load[r])+p.load[node]>p.capacity:continue
                    old=self.route_objective_excluding_walk(r,beta)
                    for pos in self.insertion_positions(r,node,rng):
                        new=r[:pos]+[node]+r[pos:]
                        choices.append((self.route_objective_excluding_walk(new,beta)-old,a,new))
                if len(routes)<self.parameters.max_vehicles:choices.append((self.route_objective_excluding_walk([node],beta),len(routes),[node]))
                if not choices:return None
                _,a,new=min(choices,key=lambda x:(x[0],x[1],x[2]))
                if a==len(routes):routes.append(new)
                else:routes[a]=new
        elif operator in ['relocate','swap','cross']:
            if k<2:return None
            a,b=rng.choice(k,2,replace=False).tolist();ra,rb=routes[a],routes[b]
            i=int(rng.integers(len(ra)));j=int(rng.integers(len(rb)))
            if operator=='relocate':
                node=ra[i]
                if sum(p.load[rb])+p.load[node]>p.capacity:return None
                ra.pop(i);options=[rb[:pos]+[node]+rb[pos:] for pos in self.insertion_positions(rb,node,rng)]
                routes[b]=min(options,key=lambda r:self.score([r],beta)['objective'])
            elif operator=='swap':
                ra[i],rb[j]=rb[j],ra[i]
                if sum(p.load[ra])>p.capacity or sum(p.load[rb])>p.capacity:return None
            else:
                i=int(rng.integers(len(ra)+1));j=int(rng.integers(len(rb)+1))
                na,nb=ra[:i]+rb[j:],rb[:j]+ra[i:]
                if sum(p.load[na])>p.capacity or sum(p.load[nb])>p.capacity:return None
                routes[a],routes[b]=na,nb
        else:raise ValueError(operator)
        candidate=canonical(routes)
        return candidate if candidate and len(candidate)<=self.parameters.max_vehicles else None


OPERATORS=['reverse','intra','relocate','swap','split','merge','cross','repair']


def search(problem,beta,seed=0,iterations=5000,initial_routes=None):
    rng=np.random.default_rng(seed)
    routes=canonical(initial_routes) if initial_routes is not None else problem.start(rng,beta)
    if not problem.feasible(routes):raise ValueError('Infeasible initial routing')
    score=problem.score(routes,beta)
    initial=score.copy();best_routes=routes;best=score.copy();history=[];snapshots={routes};accepted={o:0 for o in OPERATORS};attempted={o:0 for o in OPERATORS}
    temperature=max(1.,abs(score['objective'])*.03);started=time.monotonic()
    probabilities=np.array([.22,.12,.17,.14,.09,.09,.14,.03])
    for it in range(iterations):
        operator=str(rng.choice(OPERATORS,p=probabilities));attempted[operator]+=1
        candidate=problem.mutate(routes,operator,rng,beta)
        if candidate is None or candidate==routes:continue
        other=problem.score(candidate,beta);delta=other['objective']-score['objective'];temp=temperature*(.002**(it/max(1,iterations-1)))
        if delta<=1e-9 or rng.random()<math.exp(-min(700,delta/max(temp,1e-12))):
            routes=candidate;score=other;accepted[operator]+=1
        improvement=score['objective']-best['objective']
        if improvement< -1e-9 or (abs(improvement)<=1e-9 and (score['operating_cost'],score['student_generalized_min'])<(best['operating_cost'],best['student_generalized_min'])):
            best=score.copy();best_routes=routes
        if (it+1)%100==0:
            snapshots.add(best_routes);history.append(dict(iteration=it+1,best_objective=best['objective'],vehicles=len(best_routes)))
    snapshots.add(best_routes)
    if not problem.feasible(best_routes):raise AssertionError('Invalid final routing')
    return dict(beta=beta,seed=seed,iterations=iterations,initial=initial,final=best,routes=[list(r) for r in best_routes],
        school_orders=best['school_orders'],history=history,attempted=attempted,accepted=accepted,
        snapshots=[[list(r) for r in plan] for plan in sorted(snapshots)],elapsed_s=time.monotonic()-started,
        parameters=asdict(problem.parameters))
