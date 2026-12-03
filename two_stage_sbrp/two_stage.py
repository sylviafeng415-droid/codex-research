"""Two-stage method reconstruction on Li & Chow synthetic student coordinates.
Not author code or numerical replication. All scenario choices are exported.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math,re,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'data/StudentsFinal.csv'
SPEED={'15881':1.0621,'20259':1.08,'20517':1.2333}


def manhattan(a,b):return np.abs(np.asarray(a)[:,None,:]-np.asarray(b)[None,:,:]).sum(axis=2)


def read_students(path=SOURCE):
    with Path(path).open() as stream:rows=list(csv.DictReader(stream))
    lonlat=np.array([[float(z) for z in re.findall(r'-?\d+\.?\d*',r['geometry'])] for r in rows])
    lon0,lat0=lonlat.mean(axis=0)
    xy=(lonlat-[lon0,lat0])*[111320*math.cos(math.radians(lat0)),111320]
    students=[dict(id=int(r['StudentID']),school=r['OPT_Code'],fixed=bool(int(r['D2D'])),
              wheelchair=int(r['WC']),x=float(p[0]),y=float(p[1]),lon=float(ll[0]),lat=float(ll[1]),
              walking_speed=SPEED[r['OPT_Code']],walking_limit_s=0 if int(r['D2D']) else 600)
              for r,p,ll in zip(rows,xy,lonlat)]
    schools=sorted(set(r['school'] for r in students))
    locations=np.array([np.median([xy[i] for i,r in enumerate(students) if r['school']==s],axis=0) for s in schools])
    return students,schools,locations,dict(lon0=float(lon0),lat0=float(lat0))


def student_scenario(students,mode='original'):
    import copy
    data=copy.deepcopy(students)
    if mode=='all-general':
        for row in data:
            row['source_D2D']=row['fixed'];row['source_wheelchair']=row['wheelchair']
            row['fixed']=False;row['wheelchair']=0;row['walking_limit_s']=600
    elif mode!='original':raise ValueError(mode)
    return data


def dbscan(points,eps,minpts):
    near=np.linalg.norm(points[:,None,:]-points[None,:,:],axis=2)<=eps
    core=near.sum(axis=1)>=minpts;labels=np.full(len(points),-1);seen=set();cid=0
    for i in range(len(points)):
        if i in seen:continue
        seen.add(i)
        if not core[i]:continue
        labels[i]=cid;queue=list(np.flatnonzero(near[i]))
        for j in queue:
            if j not in seen:
                seen.add(j)
                if core[j]:queue.extend(k for k in np.flatnonzero(near[j]) if k not in seen)
            if labels[j]<0:labels[j]=cid
        cid+=1
    return labels,core


def locate(students,capacity=25,seed=0):
    rng=np.random.default_rng(seed);xy=np.array([[s['x'],s['y']] for s in students])
    fixed_ids=np.array([i for i,s in enumerate(students) if s['fixed']],dtype=int)
    ge=np.array([i for i,s in enumerate(students) if not s['fixed']],dtype=int)
    fixed=xy[fixed_ids];limits=np.array([s['walking_speed']*s['walking_limit_s'] for s in students])
    groups=[np.array([i for i in ge if students[i]['school']==sc],dtype=int) for sc in sorted({students[i]['school'] for i in ge})]
    density=[(np.linalg.norm(xy[g,None,:]-xy[g][None,:,:],axis=2)<=limits[g[0]]).sum(axis=1) for g in groups]
    low=max(int(d.min()) for d in density);high=min(capacity,min(int(d.max()) for d in density))
    minpts=sorted(set([low,(low+high)//2,high])) if low<=high else [None]
    candidates=[];traces=[]
    for mp in minpts:
        initial=[]
        if mp is not None:
            for g in groups:
                labels,core=dbscan(xy[g],limits[g[0]],mp)
                nc=len(set(labels)-{-1})
                ordered=[i for i in range(len(g)) if labels[i]>=0 and not core[i]]+[i for i in range(len(g)) if core[i]]
                initial.extend(xy[g[i]].tolist() for i in ordered[:nc])
        if not initial:
            area=np.prod(np.ptp(xy,axis=0));k=max(1,math.ceil(area/(math.pi*max(limits)**2)))
            initial=rng.uniform(xy.min(axis=0),xy.max(axis=0),size=(min(k,len(ge)),2)).tolist()
        free=np.array(initial,dtype=float)
        for attempt in range(len(ge)+1):
            # Fixed SE addresses participate as immutable centers; free centers use Lloyd updates.
            for _ in range(40):
                centers=np.vstack([fixed,free]);dist=np.linalg.norm(xy[:,None,:]-centers[None,:,:],axis=2)
                assignment=dist.argmin(axis=1);assignment[fixed_ids]=np.arange(len(fixed))
                updated=free.copy()
                for j in range(len(free)):
                    ids=ge[assignment[ge]==len(fixed)+j]
                    if len(ids):updated[j]=xy[ids].mean(axis=0)
                if np.max(np.abs(updated-free))<1e-6:break
                free=updated
            centers=np.vstack([fixed,free]);dist=manhattan(xy,centers)
            assignment=dist.argmin(axis=1);assignment[fixed_ids]=np.arange(len(fixed))
            walk=dist[np.arange(len(xy)),assignment]
            loads=np.bincount(assignment,minlength=len(centers))
            bad=ge[(walk[ge]>limits[ge]+1e-7)|(loads[assignment[ge]]>capacity)]
            if not len(bad):
                used=sorted(set(assignment));lookup={v:i for i,v in enumerate(used)}
                assignment=np.array([lookup[a] for a in assignment]);centers=centers[used]
                stops=[]
                for j,p in enumerate(centers):
                    ids=np.flatnonzero(assignment==j).tolist()
                    stops.append(dict(id=j,x=float(p[0]),y=float(p[1]),students=ids,
                        fixed=any(students[i]['fixed'] for i in ids),load=len(ids),
                        wheelchair=sum(students[i]['wheelchair'] for i in ids),
                        walk_sum_s=sum(walk[i]/students[i]['walking_speed'] for i in ids)))
                totalwalk=sum(s['walk_sum_s'] for s in stops)
                candidates.append((len(stops),totalwalk,stops,assignment.tolist()))
                traces.append(dict(minpts=mp,stops=len(stops),iterations=attempt+1,total_walk_s=totalwalk));break
            # Add a violating GE residence. This also repairs station capacity violations.
            i=max(bad,key=lambda i:walk[i]/max(limits[i],1)+max(0,loads[assignment[i]]-capacity))
            free=np.vstack([free,xy[i]])
        else:raise RuntimeError('Clustering repair did not converge')
    _,_,stops,assignment=min(candidates,key=lambda z:(z[0],z[1]))
    return stops,assignment,traces


class Problem:
    def __init__(self,students,schools,school_xy,stops,capacity=25,wheelchair_capacity=3,fleet=14):
        self.students=students;self.schools=schools;self.school_xy=np.asarray(school_xy);self.stops=stops
        self.n=len(stops);self.capacity=capacity;self.wc_capacity=wheelchair_capacity;self.fleet=fleet
        self.xy=np.vstack([[[s['x'],s['y']] for s in stops],school_xy])
        self.travel=manhattan(self.xy,self.xy)/(30/3.6)
        self.load=np.array([s['load'] for s in stops]);self.wc=np.array([s['wheelchair'] for s in stops])
        self.walk=np.array([s['walk_sum_s'] for s in stops]);self.school_index={s:i for i,s in enumerate(schools)}
        self.attract=np.zeros((self.n,len(schools)),dtype=int)
        for j,s in enumerate(stops):
            for i in s['students']:self.attract[j,self.school_index[students[i]['school']]]+=1

    def school_order(self,route,tau):
        demand=self.attract[route].sum(axis=0);remaining=list(map(int,np.flatnonzero(demand)));order=[];last=route[-1]
        while remaining:
            scores=[max(tau[last,self.n+s],1e-12)*(1/max(self.travel[last,self.n+s],1e-6))**2*demand[s]**2 for s in remaining]
            s=remaining.pop(int(np.argmax(scores)));order.append(s);last=self.n+s
        return order

    def evaluate_route(self,route,order):
        t=0.;last=None;pickup={};events=[];drops={};onboard=0;meters=0.
        for j in route:
            if last is not None:t+=self.travel[last,j];meters+=self.travel[last,j]*(30/3.6)
            arrival=t;pickup[j]=t;t+=19+2.6*self.load[j];onboard+=self.load[j]
            events.append(dict(kind='pickup',node=int(j),arrival_s=float(arrival),departure_s=float(t),onboard_after=int(onboard)))
            last=j
        demand=self.attract[route].sum(axis=0)
        for s in order:
            node=self.n+s;t+=self.travel[last,node];meters+=self.travel[last,node]*(30/3.6)
            arrival=t;t+=29+1.9*demand[s];drops[s]=t;onboard-=demand[s]
            events.append(dict(kind='school',node=int(s),arrival_s=float(arrival),departure_s=float(t),onboard_after=int(onboard)))
            last=node
        rides=[]
        for j in route:
            for i in self.stops[j]['students']:
                ride=drops[self.school_index[self.students[i]['school']]]-pickup[j]
                rides.append((i,ride))
        return dict(cost_s=float(sum(v for i,v in rides)),ride_times=rides,duration_s=float(t),distance_m=float(meters),events=events)

    def score(self,routes,tau):
        orders=[self.school_order(r,tau) for r in routes]
        value=sum(self.evaluate_route(r,o)['cost_s'] for r,o in zip(routes,orders))+sum(self.walk)
        return float(value),orders


def construct(problem,tau,rng):
    left=list(range(problem.n));routes=[]
    while left:
        first=left.pop(int(rng.integers(len(left))));route=[first];load=problem.load[first];wc=problem.wc[first]
        while True:
            feasible=[j for j in left if load+problem.load[j]<=problem.capacity and wc+problem.wc[j]<=problem.wc_capacity]
            if not feasible:break
            weights=np.array([max(tau[route[-1],j],1e-12)*(1/max(problem.travel[route[-1],j],1e-6))**2*max(problem.walk[j],1e-6)**2 for j in feasible])
            choice=int(np.argmax(weights)) if rng.random()<=.9 else int(rng.choice(len(feasible),p=weights/weights.sum()))
            j=feasible[choice];left.remove(j);route.append(j);load+=problem.load[j];wc+=problem.wc[j]
        routes.append(route[::-1])
    return routes if len(routes)<=problem.fleet else None


def local_search(p,routes,tau,rng):
    routes=[r.copy() for r in routes];score,orders=p.score(routes,tau);accepted=[]
    if len(routes)<2:return routes,score,orders,accepted
    # One sampled pair for relocation, another for exchange; best insertion positions searched.
    for operator in ['relocate','exchange']:
        a,b=rng.choice(len(routes),2,replace=False).tolist();ra,rb=routes[a],routes[b]
        i=int(rng.integers(len(ra)));j=int(rng.integers(len(rb)))
        best=(score,None)
        if operator=='relocate':
            x=ra[i]
            if len(ra)<=1 or sum(p.load[rb])+p.load[x]>p.capacity or sum(p.wc[rb])+p.wc[x]>p.wc_capacity:continue
            alternatives=[(ra[:i]+ra[i+1:],rb[:k]+[x]+rb[k:]) for k in range(len(rb)+1)]
        else:
            x,y=ra[i],rb[j];aa=ra[:i]+ra[i+1:];bb=rb[:j]+rb[j+1:]
            if sum(p.load[aa])+p.load[y]>p.capacity or sum(p.load[bb])+p.load[x]>p.capacity or sum(p.wc[aa])+p.wc[y]>p.wc_capacity or sum(p.wc[bb])+p.wc[x]>p.wc_capacity:continue
            alternatives=[(aa[:u]+[y]+aa[u:],bb[:v]+[x]+bb[v:]) for u in range(len(aa)+1) for v in range(len(bb)+1)]
        old=p.evaluate_route(ra,orders[a])['cost_s']+p.evaluate_route(rb,orders[b])['cost_s']
        for na,nb in alternatives:
            oa,ob=p.school_order(na,tau),p.school_order(nb,tau)
            val=score-old+p.evaluate_route(na,oa)['cost_s']+p.evaluate_route(nb,ob)['cost_s']
            if val<best[0]-1e-8:best=(val,(na,nb,oa,ob))
        if best[1]:
            na,nb,oa,ob=best[1];before=score;routes[a],routes[b]=na,nb;orders[a],orders[b]=oa,ob;score=best[0]
            accepted.append(dict(operator=operator,before_s=before,after_s=score))
    return routes,score,orders,accepted


def optimize(p,seed=0,iterations=60,ants=None,use_local=True):
    rng=np.random.default_rng(seed);tau=np.ones((len(p.xy),len(p.xy)));best=None;history=[];moves=[]
    initial=None;start=time.monotonic();ants=ants or p.n
    for it in range(iterations):
        candidates=[]
        for _ in range(ants):
            routes=construct(p,tau,rng)
            if routes is not None:
                cost,orders=p.score(routes,tau);candidates.append((cost,routes,orders))
        if not candidates:raise RuntimeError('No capacity/vehicle-count feasible ant solution; revise fleet assumptions')
        current=min(candidates,key=lambda z:z[0]);cost,routes,orders=current
        if initial is None:initial=cost
        if use_local:
            routes,cost,orders,accepted=local_search(p,routes,tau,rng);moves.extend(dict(iteration=it+1,**m) for m in accepted)
        if best is None or cost<best[0]-1e-8:best=(cost,[r.copy() for r in routes],[o.copy() for o in orders])
        # Evaporate all stop-origin arcs; school-to-school pheromones remain unchanged.
        tau[:p.n,:]*=.1
        cost,routes,orders=best
        for route in routes:
            load=0
            for a,b in zip(route,route[1:]):
                load+=p.load[a];tau[a,b]+=.9*load/cost
        history.append(dict(iteration=it+1,best_total_commute_s=float(best[0]),seconds=time.monotonic()-start))
        if (it+1)%10==0:print(f'seed={seed} iteration={it+1}/{iterations} best={best[0]/60:.2f} student-min',flush=True)
    return dict(seed=seed,iterations=iterations,ants=ants,use_local_search=use_local,initial_best_s=initial,
                total_commute_s=best[0],routes=best[1],school_orders=best[2],history=history,local_moves=moves,elapsed_s=time.monotonic()-start)


def verify(p,result,assignment):
    assert len(result['routes'])<=p.fleet
    all_ids=[i for stop in p.stops for i in stop['students']]
    assert sorted(all_ids)==list(range(len(p.students)))
    for j,stop in enumerate(p.stops):
        assert stop['load']==len(stop['students'])
        assert stop['wheelchair']==sum(p.students[i]['wheelchair'] for i in stop['students'])
        assert all(assignment[i]==j for i in stop['students'])
    flat=[j for r in result['routes'] for j in r];assert sorted(flat)==list(range(p.n))
    xy=np.array([[s['x'],s['y']] for s in p.students]);stopxy=p.xy[:p.n]
    walks=manhattan(xy,stopxy)[np.arange(len(xy)),assignment]
    for i,s in enumerate(p.students):
        assert walks[i]/s['walking_speed']<=s['walking_limit_s']+1e-6
        if s['fixed']:assert walks[i]<1e-7
    records=[];events=[];total=float(sum(walks[i]/s['walking_speed'] for i,s in enumerate(p.students)))
    for v,(route,order) in enumerate(zip(result['routes'],result['school_orders'])):
        assert sum(p.load[route])<=p.capacity and sum(p.wc[route])<=p.wc_capacity
        assert set(order)==set(np.flatnonzero(p.attract[route].sum(axis=0))) and len(order)==len(set(order))
        # Independent pupil-based schedule evaluation from coordinates, without evaluate_route().
        clock=0.;previous=None;pick={};drop={}
        for j in route:
            if previous is not None:clock+=float(np.abs(p.xy[previous]-p.xy[j]).sum())/(30/3.6)
            for i in p.stops[j]['students']:pick[i]=clock
            clock+=19+2.6*len(p.stops[j]['students']);previous=j
        for sc in order:
            clock+=float(np.abs(p.xy[previous]-p.school_xy[sc]).sum())/(30/3.6)
            ids=[i for j in route for i in p.stops[j]['students'] if p.students[i]['school']==p.schools[sc]]
            clock+=29+1.9*len(ids)
            for i in ids:drop[i]=clock
            previous=p.n+sc
        for i in pick:
            walk=walks[i]/p.students[i]['walking_speed'];ride=drop[i]-pick[i];assert ride>=0
            records.append(dict(student_id=p.students[i]['id'],vehicle=v,school=p.students[i]['school'],stop=assignment[i],
                fixed=p.students[i]['fixed'],wheelchair=p.students[i]['wheelchair'],walking_s=float(walk),ride_and_service_s=float(ride),commute_s=float(walk+ride)))
            total+=ride
        e=p.evaluate_route(route,order);events.extend(dict(vehicle=v,**x) for x in e['events'])
    assert len(records)==len(p.students) and len(set(r['student_id'] for r in records))==len(p.students)
    assert abs(total-result['total_commute_s'])<1e-5
    return dict(passed=True,students=len(records),fixed_addresses=sum(s['fixed'] for s in p.students),
        wheelchair_students=sum(s['wheelchair'] for s in p.students),stops=p.n,vehicles=len(result['routes']),
        total_commute_student_min=total/60,mean_commute_min=total/len(records)/60,
        total_walking_student_min=sum(r['walking_s'] for r in records)/60,
        max_GE_walk_min=max(r['walking_s'] for r in records)/60,
        max_individual_ride_min=max(r['ride_and_service_s'] for r in records)/60),records,events


def csv_write(path,rows):
    if not rows:return
    with Path(path).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iterations',type=int,default=60);parser.add_argument('--seeds',nargs='+',type=int,default=[0,1,2])
    parser.add_argument('--capacity',type=int,default=25);parser.add_argument('--wheelchair-capacity',type=int)
    parser.add_argument('--student-mode',choices=['original','all-general'],default='all-general')
    parser.add_argument('--fleet',type=int,default=14);parser.add_argument('--ants',type=int)
    parser.add_argument('--output',type=Path);parser.add_argument('--no-local',action='store_true')
    args=parser.parse_args()
    if args.wheelchair_capacity is None:args.wheelchair_capacity=0 if args.student_mode=='all-general' else 3
    if args.output is None:args.output=ROOT/('results/all_general' if args.student_mode=='all-general' else 'results/pilot')
    if min(args.iterations,args.capacity,args.fleet)<=0 or args.wheelchair_capacity<0:parser.error('Invalid capacity or iteration limits')
    args.output.mkdir(parents=True,exist_ok=True)
    students,schools,school_xy,projection=read_students();students=student_scenario(students,args.student_mode)
    stops,assignment,trace=locate(students,args.capacity,0)
    p=Problem(students,schools,school_xy,stops,args.capacity,args.wheelchair_capacity,args.fleet)
    assumptions=dict(student_mode=args.student_mode,source=str(SOURCE),source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
      school_locations='median coordinates of all students of each school; not real campus coordinates',
      school_stages={'15881':'assumed elementary','20259':'assumed junior','20517':'assumed high'},
      walking_speeds_m_s=SPEED,walking_limit_GE_s=600,fixed_D2D_walking_limit_s=0,
      capacity=args.capacity,wheelchair_capacity=args.wheelchair_capacity,homogeneous_fleet=args.fleet,
      retained_original_eligibility=True,distance='local planar projection; Manhattan proxy, not road paths',
      bus_speed_kmh=30,pickup_service='19+2.6*n seconds',school_service='29+1.9*n seconds',
      objective_convention='walk + dropoff completion - pickup arrival; full own pickup/dropoff service counted',
      extensions=['64 fixed D2D addresses','wheelchair capacity'] if args.student_mode=='original' else [],
      ambiguities=['density branch follows prose, not reversed numbered steps',
       'three MinPts values (lower, middle, upper) sampled within valid interval',
       'fixed centers immutable; Lloyd means use Euclidean assignments, final feasibility Manhattan',
       'capacity/walking violations repaired by new centroid at violating GE residence',
       'local search applied to iteration-best per Fig2, sampled route pairs',
       'school selection uses argmax Eq24; ant pickup tour reversed',
       'pheromone deposits only edges ending at pickup per Eq26; stop-origin arcs evaporated',
       'epsilon floors handle zero walking assignment values and pheromone underflow',
       'no 90-minute riding cap: absent from reconstructed paper scenario'])
    # Stage 1 only uses Manhattan nearest assignment in final feasibility checks.
    assumptions['ambiguities'][2]='fixed centers immutable; Euclidean Lloyd k-means, followed by Manhattan nearest assignment and feasibility repair'
    instance=dict(students=students,schools=schools,school_xy=school_xy.tolist(),projection=projection,
                  stops=stops,assignment=assignment,clustering_trace=trace,assumptions=assumptions)
    (args.output/'instance.json').write_text(json.dumps(instance,indent=2,ensure_ascii=False))
    summary=[]
    for seed in args.seeds:
        result=optimize(p,seed,args.iterations,args.ants,not args.no_local)
        checks,records,events=verify(p,result,assignment);result['audit']=checks
        (args.output/f'seed_{seed}.json').write_text(json.dumps(result,indent=2))
        csv_write(args.output/f'seed_{seed}_students.csv',records);csv_write(args.output/f'seed_{seed}_events.csv',events)
        summary.append(dict(seed=seed,**checks,initial_best_student_min=result['initial_best_s']/60,
                       local_search_accepted=len(result['local_moves']),elapsed_s=result['elapsed_s']))
        print(json.dumps(summary[-1]),flush=True)
    csv_write(args.output/'summary.csv',summary);(args.output/'summary.json').write_text(json.dumps(summary,indent=2))

if __name__=='__main__':main()
