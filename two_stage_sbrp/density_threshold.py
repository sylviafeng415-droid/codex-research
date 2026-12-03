"""Fixed 3x3 km Manhattan network approximation; nested demand; 50-seat fleet."""
import argparse,copy,json
from pathlib import Path
import numpy as np
import two_stage as core
from factorial_experiment import vector_construct,door_stops
from two_stage import ROOT,Problem,locate,optimize,verify,csv_write


def demand(n,spatial_seed=20261127):
    rng=np.random.default_rng(spatial_seed);schools=['PS','ES','JS','HS'];speeds=[1.0114,1.0621,1.08,1.2333]
    rng.uniform(1200,1800,(4,2));school_xy=np.random.default_rng(20261127).uniform(1200,1800,(4,2));pool=[rng.uniform(0,3000,(count,2)) for count in [180,360,180,180]]
    all_rows=[];offset=0
    for s,(points,fraction,speed) in enumerate(zip(pool,[1,2,1,1],speeds)):
        for i,xy in enumerate(points[:n*fraction//5]):
            all_rows.append(dict(id=offset+i+1,school=schools[s],fixed=False,wheelchair=0,x=float(xy[0]),y=float(xy[1]),walking_speed=speed,walking_limit_s=600))
        offset+=len(points)
    eligible=[r for r in all_rows if abs(r['x']-school_xy[schools.index(r['school']),0])+abs(r['y']-school_xy[schools.index(r['school']),1])>600*r['walking_speed']]
    assert len(all_rows)==n
    return all_rows,eligible,schools,school_xy


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--counts',nargs='+',type=int,default=[15,25,50,75,100,150,225,300,450,600,900]);ap.add_argument('--iterations',type=int,default=20);ap.add_argument('--ants',type=int,default=10)
    ap.add_argument('--seeds',nargs='+',type=int,default=[0,1,2]);ap.add_argument('--output',type=Path,default=ROOT/'results/density_threshold');ap.add_argument('--capacity',type=int,choices=[25,50],default=50);args=ap.parse_args()
    if any(n<=0 or n>900 or n%5 for n in args.counts):ap.error('counts must be multiples of 5 up to 900')
    args.output.mkdir(parents=True,exist_ok=True);core.construct=vector_construct;rows=[];previous={}
    for n in sorted(args.counts):
        all_rows,students,schools,school_xy=demand(n)
        now={s['id']:(s['x'],s['y'],s['school']) for s in all_rows};assert all(now[k]==v for k,v in previous.items());previous=now
        for mode in ['cluster','door']:
            stops,assignment,trace=locate(students,args.capacity,0) if mode=='cluster' else (*door_stops(students),[])
            active=copy.deepcopy(students)
            if mode=='door':
                for s in active:s['walking_limit_s']=0
            p=Problem(active,schools,school_xy,stops,args.capacity,0,900)
            folder=args.output/f'N{n}_{mode}';folder.mkdir(exist_ok=True)
            (folder/'instance.json').write_text(json.dumps(dict(nominal_students=n,area_km2=9,nominal_density=n/9,eligible_students=len(students),schools=schools,school_xy=school_xy.tolist(),students=active,all_students=all_rows,stops=stops,assignment=assignment,trace=trace,capacity=args.capacity,fleet_upper=900,mode=mode),indent=2))
            for seed in args.seeds:
                print('START',n,mode,seed,flush=True);result=optimize(p,seed,args.iterations,args.ants)
                checks,records,events=verify(p,result,assignment);result['audit']=checks
                (folder/f'seed_{seed}.json').write_text(json.dumps(result,indent=2));csv_write(folder/f'seed_{seed}_students.csv',records)
                details=[]
                for v,(route,order) in enumerate(zip(result['routes'],result['school_orders'])):
                    e=p.evaluate_route(route,order);driving=e['distance_m']/(30/3.6)/60
                    details.append(dict(vehicle=v+1,students=int(p.load[route].sum()),stops=len(route),distance_km=e['distance_m']/1000,driving_min=driving,service_min=e['duration_s']/60-driving,total_route_min=e['duration_s']/60,stop_sequence=' -> '.join(f'P{j}' for j in route),school_sequence=' -> '.join(schools[j] for j in order)))
                csv_write(folder/f'seed_{seed}_routes.csv',details)
                rows.append(dict(nominal_students=n,area_km2=9,nominal_density=n/9,eligible_students=len(active),eligible_density=len(active)/9,mode=mode,seed=seed,stops=p.n,vehicles=len(result['routes']),mean_walk_min=sum(r['walking_s'] for r in records)/len(active)/60,mean_ride_min=sum(r['ride_and_service_s'] for r in records)/len(active)/60,mean_commute_min=checks['mean_commute_min'],max_ride_min=checks['max_individual_ride_min'],routing_s=result['elapsed_s'],audit_passed=True))
                (args.output/'runs.json').write_text(json.dumps(rows,indent=2));csv_write(args.output/'runs.csv',rows)
                print('DONE',n,mode,seed,round(rows[-1]['mean_commute_min'],3),flush=True)
    print('COMPLETE',len(rows),flush=True)

if __name__=='__main__':main()
