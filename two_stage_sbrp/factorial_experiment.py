"""Paired capacity x density x service experiments, all ordinary pupils."""
import argparse,json,time
from pathlib import Path
import numpy as np
import two_stage as core
from two_stage import ROOT,Problem,locate,optimize,verify,csv_write,manhattan


def vector_construct(p,tau,rng):
    left=np.ones(p.n,dtype=bool);routes=[]
    while left.any():
        ids=np.flatnonzero(left);first=int(ids[rng.integers(len(ids))]);left[first]=False
        route=[first];load=p.load[first];wc=p.wc[first]
        while True:
            ids=np.flatnonzero(left & (p.load<=p.capacity-load) & (p.wc<=p.wc_capacity-wc))
            if not len(ids):break
            weights=np.maximum(tau[route[-1],ids],1e-12)/np.maximum(p.travel[route[-1],ids],1e-6)**2*np.maximum(p.walk[ids],1e-6)**2
            k=int(np.argmax(weights)) if rng.random()<=.9 else int(rng.choice(len(ids),p=weights/weights.sum()))
            j=int(ids[k]);left[j]=False;route.append(j);load+=p.load[j];wc+=p.wc[j]
        routes.append(route[::-1])
    return routes if len(routes)<=p.fleet else None


def instance(n,side,seed):
    rng=np.random.default_rng(seed);schools=['PS','ES','JS','HS'];speeds=[1.0114,1.0621,1.08,1.2333]
    school_xy=rng.uniform(.4*side,.6*side,size=(4,2))
    counts=[n//5,2*n//5,n//5,n//5];assert sum(counts)==n
    coords=rng.uniform(0,side,size=(n,2));tags=np.repeat(np.arange(4),counts);rng.shuffle(tags)
    all_students=[];eligible=[]
    for i,(xy,tag) in enumerate(zip(coords,tags)):
        s=dict(id=i+1,school=schools[tag],fixed=False,wheelchair=0,x=float(xy[0]),y=float(xy[1]),walking_speed=speeds[tag],walking_limit_s=600)
        all_students.append(s)
        if np.abs(xy-school_xy[tag]).sum()>600*speeds[tag]:eligible.append(s)
    return all_students,eligible,schools,school_xy


def door_stops(students):
    return [dict(id=i,x=s['x'],y=s['y'],students=[i],fixed=False,load=1,wheelchair=0,walk_sum_s=0) for i,s in enumerate(students)],list(range(len(students)))


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--iterations',type=int,default=20);ap.add_argument('--ants',type=int,default=10)
    ap.add_argument('--seeds',nargs='+',type=int,default=[0,1,2]);ap.add_argument('--output',type=Path,default=ROOT/'results/factorial')
    args=ap.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    core.construct=vector_construct
    rows=[]
    for label,n,side in [('low',75,7000),('high',900,3000)]:
        all_students,students,schools,school_xy=instance(n,side,20261125)
        fleet=len(students)
        base=dict(nominal_students=n,area_km2=(side/1000)**2,nominal_density=n/(side/1000)**2,
            eligible_students=len(students),excluded_near_school=n-len(students),school_xy=school_xy.tolist(),schools=schools,
            students=students,all_students=all_students,generation_seed=20261125,fleet_upper_bound=fleet,
            school_central_box_fraction=[.4,.6],ordinary_only=True)
        (args.output/f'{label}_instance.json').write_text(json.dumps(base,indent=2))
        for capacity in [25,50]:
            for mode in ['cluster','door']:
                start=time.monotonic()
                if mode=='cluster':stops,assignment,trace=locate(students,capacity,0)
                else:stops,assignment=door_stops(students);trace=[]
                location_seconds=time.monotonic()-start
                # Door mode has zero actual walking, but eligibility was filtered once before this step.
                import copy
                active=copy.deepcopy(students)
                if mode=='door':
                    for s in active:s['walking_limit_s']=0
                p=Problem(active,schools,school_xy,stops,capacity,0,fleet)
                folder=args.output/f'{label}_C{capacity}_{mode}';folder.mkdir(exist_ok=True)
                (folder/'instance.json').write_text(json.dumps({**base,'students':active,'capacity':capacity,'stops':stops,'assignment':assignment,'clustering_trace':trace,'mode':mode,'location_seconds':location_seconds},indent=2))
                for seed in args.seeds:
                    print(f'START {label} C{capacity} {mode} seed={seed} stops={p.n}',flush=True)
                    result=optimize(p,seed,args.iterations,args.ants)
                    checks,records,events=verify(p,result,assignment);result['audit']=checks
                    (folder/f'seed_{seed}.json').write_text(json.dumps(result,indent=2))
                    csv_write(folder/f'seed_{seed}_students.csv',records)
                    csv_write(folder/f'seed_{seed}_events.csv',events)
                    details=[]
                    for v,(route,order) in enumerate(zip(result['routes'],result['school_orders'])):
                        e=p.evaluate_route(route,order)
                        driving=e['distance_m']/(30/3.6)/60;duration=e['duration_s']/60
                        detail=dict(vehicle=v+1,students=int(p.load[route].sum()),pickup_stops=len(route),
                            distance_km=e['distance_m']/1000,driving_min=driving,service_min=duration-driving,
                            total_route_min=duration,pickup_order=' -> '.join(f'P{j}' for j in route),school_order=' -> '.join(schools[s] for s in order))
                        details.append(detail)
                    csv_write(folder/f'seed_{seed}_routes.csv',details)
                    row=dict(density_case=label,nominal_students=n,area_km2=(side/1000)**2,nominal_density=n/(side/1000)**2,
                         eligible_students=len(active),capacity=capacity,mode=mode,seed=seed,stops=p.n,
                         vehicles=len(result['routes']),mean_walk_min=sum(r['walking_s'] for r in records)/len(active)/60,
                         mean_ride_min=sum(r['ride_and_service_s'] for r in records)/len(active)/60,
                         mean_commute_min=checks['mean_commute_min'],max_ride_min=checks['max_individual_ride_min'],
                         total_commute_student_min=checks['total_commute_student_min'],
                         fleet_distance_km=sum(d['distance_km'] for d in details),
                         fleet_driving_min=sum(d['driving_min'] for d in details),
                         fleet_service_min=sum(d['service_min'] for d in details),
                         fleet_route_min=sum(d['total_route_min'] for d in details),location_seconds=location_seconds,
                         routing_seconds=result['elapsed_s'],iterations=args.iterations,ants=args.ants,audit_passed=checks['passed'])
                    rows.append(row);(args.output/'runs.json').write_text(json.dumps(rows,indent=2));csv_write(args.output/'runs.csv',rows)
                    print('DONE',label,capacity,mode,seed,round(row['mean_commute_min'],3),flush=True)
    print('ALL COMPLETE',len(rows),flush=True)

if __name__=='__main__':main()
