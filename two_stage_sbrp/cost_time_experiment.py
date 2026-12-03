"""Run the 178-pupil repository-address cost/time prototype and audit saved plans."""
from __future__ import annotations
import argparse,copy,hashlib,json,math,platform,time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np
from two_stage import ROOT,SOURCE,Problem,read_students,student_scenario,locate,verify,csv_write
from factorial_experiment import door_stops
from address_density_experiment import save_json
from cost_time_solver import CostParameters,CostTimeProblem,canonical,search

OUT=ROOT/'results/cost_time_tradeoff'
BETAS=[0.,.1,.25,.5,1.,2.,None]


def tag(beta):
    return 'time_only' if beta is None else 'cost_only' if beta==0 else f'b{beta:g}'.replace('.','p')


def saved_plan(problem,routes,beta,source='shared candidate pool'):
    score=problem.score(routes,beta)
    return dict(routes=[list(r) for r in routes],school_orders=score['school_orders'],beta=beta,source=source,
        total_commute_s=60*(score['ride_student_min']+score['walk_student_min']),metrics=score)


def audit_plan(base,result,assignment,parameters):
    checks,records,events=verify(base,result,assignment);route_rows=[];total_distance=0.;passenger_km=0.;duration=0.
    for v,(route,order) in enumerate(zip(result['routes'],result['school_orders'])):
        previous=None;onboard=0;distance=0.;occupancy_km=0.;clock=0.;pickup_s=0.;drop_s=0.
        demand={s:sum(base.students[i]['school']==s for j in route for i in base.stops[j]['students']) for s in base.schools}
        for j in route:
            if previous is not None:
                km=float(np.abs(base.xy[previous]-base.xy[j]).sum()/1000);distance+=km;occupancy_km+=onboard*km;clock+=km/30*3600
            service=19+2.6*len(base.stops[j]['students']);clock+=service;pickup_s+=service
            onboard+=len(base.stops[j]['students']);assert onboard<=base.capacity;previous=j
        peak=onboard
        for school in order:
            node=base.n+school;km=float(np.abs(base.xy[previous]-base.xy[node]).sum()/1000)
            distance+=km;occupancy_km+=onboard*km;clock+=km/30*3600
            count=demand[base.schools[school]];service=29+1.9*count;clock+=service;drop_s+=service
            onboard-=count;previous=node
        assert onboard==0
        served=[r for r in records if r['vehicle']==v]
        assert len(served)==peak
        operating=parameters.fixed_per_bus_trip+parameters.variable_per_km*distance
        ride=sum(r['ride_and_service_s'] for r in served)/60;walk=sum(r['walking_s'] for r in served)/60
        route_rows.append(dict(线路=f'V{v+1:02d}',服务人数_人=peak,容量_人=base.capacity,峰值装载率=peak/base.capacity,
            里程加权装载率=occupancy_km/(base.capacity*distance) if distance>0 else None,
            上车站数=len(route),学校数=len(order),行驶距离_km=distance,纯行驶时间_min=distance/30*60,
            上客服务_min=pickup_s/60,下客服务_min=drop_s/60,线路总时间_min=clock/60,
            固定成本_元=parameters.fixed_per_bus_trip,里程成本_元=parameters.variable_per_km*distance,运营成本_元=operating,
            学生总步行_人min=walk,学生总乘车含服务_人min=ride,平均步行_min=walk/peak,平均乘车含服务_min=ride/peak,
            最长个体乘车含服务_min=max(r['ride_and_service_s'] for r in served)/60,
            平均通勤_min=(walk+ride)/peak,
            上车顺序=' → '.join(f'P{j}' for j in route),学校顺序=' → '.join(base.schools[s] for s in order),
            **{f'学校{s}人数':count for s,count in demand.items()}))
        total_distance+=distance;passenger_km+=occupancy_km;duration+=clock/60
    ride=sum(r['ride_and_service_s'] for r in records)/60;walk=sum(r['walking_s'] for r in records)/60
    student=ride+parameters.walking_multiplier*walk;operating=len(route_rows)*parameters.fixed_per_bus_trip+parameters.variable_per_km*total_distance
    beta=result['beta'];objective=student if beta is None else operating+beta*student
    actual=dict(operating_cost=operating,student_generalized_min=student,distance_km=total_distance,objective=objective)
    for k,value in actual.items():assert abs(value-result['metrics'][k])<1e-6,(k,value,result['metrics'][k])
    assert len(route_rows)<=parameters.max_vehicles
    summary=dict(capacity=base.capacity,students=len(records),stops=base.n,vehicles=len(route_rows),fleet_distance_km=total_distance,
        capacity_utilization=len(records)/(len(route_rows)*base.capacity),
        distance_weighted_occupancy=passenger_km/(base.capacity*total_distance) if total_distance>0 else None,
        fleet_driving_min=total_distance/30*60,fleet_service_min=duration-total_distance/30*60,fleet_route_min=duration,
        operator_cost=operating,fixed_cost=len(route_rows)*parameters.fixed_per_bus_trip,variable_cost=total_distance*parameters.variable_per_km,
        student_ride_min=ride,student_walk_min=walk,student_generalized_min=student,
        mean_walk_min=walk/len(records),mean_ride_min=ride/len(records),mean_commute_min=(ride+walk)/len(records),
        max_individual_ride_min=max(r['ride_and_service_s'] for r in records)/60,
        max_individual_commute_min=max(r['commute_s'] for r in records)/60,
        beta=beta,student_money_cost=None if beta is None else beta*student,objective=objective,audit_passed=True)
    return summary,route_rows,records,events


def export_plan(folder,instance,result):
    params=CostParameters(**instance['cost_parameters'])
    p=Problem(instance['students'],instance['schools'],instance['school_xy'],instance['stops'],instance['capacity'],0,params.max_vehicles)
    summary,routes,records,events=audit_plan(p,result,instance['assignment'],params)
    folder.mkdir(parents=True,exist_ok=True);save_json(folder/'plan.json',result);save_json(folder/'metrics.json',summary)
    csv_write(folder/'逐车运行参数.csv',routes);csv_write(folder/'学生时间.csv',records);csv_write(folder/'逐站日程.csv',events)
    return summary


def worker(task):
    capacity,mode,out_s,iterations,seeds,betas,parameters=task
    out=Path(out_s)/f'C{capacity}_{mode}';out.mkdir(parents=True,exist_ok=True)
    students,schools,school_xy,projection=read_students();students=student_scenario(students,'all-general')
    stops,assignment,trace=locate(students,capacity,0) if mode=='cluster' else (*door_stops(students),[])
    if mode=='door':
        for s in students:s['walking_limit_s']=0
    instance=dict(students=students,schools=schools,school_xy=school_xy.tolist(),projection=projection,stops=stops,assignment=assignment,
        capacity=capacity,mode=mode,clustering_trace=trace,cost_parameters=parameters,
        source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),iterations=iterations,seeds=seeds,betas=betas,
        assumptions=dict(schools='original school-conditional student medians; not actual campuses',distance='local planar Manhattan proxy',
            eligibility='all original 178 synthetic-address pupils retained and treated as ordinary',
            trip='one active vehicle per simultaneous morning route; no reuse or depot legs',max_ride_limit=None,
            operator_coefficients='illustrative Tang table 5-4 coefficients, same across 25/50 seats; not measured local fleet costs',
            objective='operator_cost + beta * (ride_student_min + walking_multiplier * walk_student_min); beta=None is student-only',
            algorithm='variable-fleet SA; relocate, swap, reverse, split, merge, cross and destroy-repair; exact school orders'))
    if (out/'instance.json').exists():assert json.loads((out/'instance.json').read_text())==instance
    save_json(out/'instance.json',instance)
    params=CostParameters(**parameters);base=Problem(students,schools,school_xy,stops,capacity,0,params.max_vehicles);problem=CostTimeProblem(base,params)
    candidates={};run_rows=[]
    for beta in betas:
        for seed in seeds:
            file=out/f'{tag(beta)}_seed{seed}.json'
            if file.exists():
                run=json.loads(file.read_text());assert run['iterations']==iterations and run['parameters']==parameters
            else:
                print('START',capacity,mode,tag(beta),seed,flush=True)
                run=search(problem,beta,seed,iterations);save_json(file,run)
            plan=saved_plan(problem,canonical(run['routes']),beta,source=f'{tag(beta)} seed {seed}')
            checked,_,_,_=audit_plan(base,plan,assignment,params)
            run_rows.append(dict(capacity=capacity,mode=mode,target=tag(beta),seed=seed,**{k:v for k,v in checked.items() if k!='capacity'},
                routing_seconds=run['elapsed_s'],initial_objective=run['initial']['objective'],best_objective=run['final']['objective']))
            assert abs(plan['metrics']['objective']-run['final']['objective'])<1e-6
            for r in run['snapshots']:
                key=canonical(r);candidates.setdefault(key,[]).append(dict(target=tag(beta),seed=seed))
            print('DONE',capacity,mode,tag(beta),seed,'K',checked['vehicles'],'km',round(checked['fleet_distance_km'],2),'mean',round(checked['mean_commute_min'],2),flush=True)
            save_json(out/'runs.json',run_rows)
    pool=[dict(routes=[list(r) for r in plan],source_runs=origin) for plan,origin in sorted(candidates.items())]
    save_json(out/'candidate_pool.json',pool)
    selections=[]
    for beta in betas:
        ranked=[]
        for plan in candidates:
            value=problem.score(plan,beta)
            ranked.append(((value['objective'],value['operating_cost'],value['student_generalized_min'],plan),plan))
        routes=min(ranked,key=lambda x:x[0])[1];result=saved_plan(problem,routes,beta)
        summary=export_plan(out/'selected'/tag(beta),instance,result)
        selections.append(dict(mode=mode,target=tag(beta),**summary))
    save_json(out/'selected_summary.json',selections);csv_write(out/'selected_summary.csv',selections)
    return dict(capacity=capacity,mode=mode,runs=len(run_rows),candidate_plans=len(pool),selected=len(selections))


def share_compatible_capacity_pools(out,betas):
    """Reuse only physically compatible feasible plans across the two capacities.

    This is candidate reuse, not another search. It prevents discarding a known
    25-seat feasible plan when analyzing a 50-seat scenario with identical stops.
    Different stop layouts are deliberately kept separate.
    """
    out=Path(out);receipts=[]
    for mode in ['door','cluster']:
        folders={cap:out/f'C{cap}_{mode}' for cap in [25,50]}
        inst={cap:json.loads((folders[cap]/'instance.json').read_text()) for cap in [25,50]}
        compatible=(inst[25]['stops']==inst[50]['stops'] and inst[25]['assignment']==inst[50]['assignment'] and inst[25]['school_xy']==inst[50]['school_xy'] and inst[25]['students']==inst[50]['students'])
        if not compatible:
            receipts.append(dict(mode=mode,shared=False,reason='different stop layouts'));continue
        pools={cap:json.loads((folders[cap]/'candidate_pool.json').read_text()) for cap in [25,50]}
        for cap in [25,50]:
            i=inst[cap];params=CostParameters(**i['cost_parameters'])
            base=Problem(i['students'],i['schools'],i['school_xy'],i['stops'],cap,0,params.max_vehicles);problem=CostTimeProblem(base,params)
            merged={}
            for source_cap,parts in pools.items():
                for part in parts:
                    key=canonical(part['routes'])
                    if not problem.feasible(key):continue
                    origin=merged.setdefault(key,{})
                    for r in part['source_runs']:
                        item=dict(r);item.setdefault('search_capacity',source_cap)
                        origin[(item['search_capacity'],item['target'],item['seed'])]=item
            pool=[dict(routes=[list(r) for r in key],source_runs=list(origins.values())) for key,origins in sorted(merged.items())]
            save_json(folders[cap]/'candidate_pool.json',pool);selected=[]
            for beta in betas:
                routes=min(merged,key=lambda r:(problem.score(r,beta)['objective'],problem.score(r,beta)['operating_cost'],problem.score(r,beta)['student_generalized_min'],r))
                result=saved_plan(problem,routes,beta,'shared compatible-capacity, weight and seed candidate pool')
                summary=export_plan(folders[cap]/'selected'/tag(beta),i,result)
                selected.append(dict(mode=mode,target=tag(beta),**summary))
            save_json(folders[cap]/'selected_summary.json',selected);csv_write(folders[cap]/'selected_summary.csv',selected)
            receipts.append(dict(mode=mode,capacity=cap,shared=True,original_candidates=len(pools[cap]),feasible_merged_candidates=len(pool)))
    save_json(out/'candidate_sharing.json',receipts)
    return receipts


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path,default=OUT)
    ap.add_argument('--iterations',type=int,default=5000);ap.add_argument('--workers',type=int,default=2)
    ap.add_argument('--fleet',type=int,default=14);ap.add_argument('--fixed-cost',type=float,default=100.)
    ap.add_argument('--per-km',type=float,default=20.);ap.add_argument('--walk-weight',type=float,default=1.)
    args=ap.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    params=dict(fixed_per_bus_trip=args.fixed_cost,variable_per_km=args.per_km,walking_multiplier=args.walk_weight,max_vehicles=args.fleet)
    CostParameters(**params)
    if args.iterations<=0 or args.workers<=0:ap.error('Positive search budget required')
    design=dict(source=str(SOURCE),source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),capacities=[25,50],modes=['door','cluster'],
        beta_grid=BETAS,seeds=[0,1,2],iterations=args.iterations,cost_parameters=params,workers=args.workers,
        python=platform.python_version(),numpy=np.__version__,expected_search_runs=84,
        raw_objectives=['operator cost f*K+c*D','student ride minutes + eta*walking minutes'],
        monetary_weight='beta in yuan per student-minute, assumed sensitivity coefficient, not fare',
        candidate_pool='within each capacity and stop layout, union best snapshots across weights and seeds; reselect all weights on same pool')
    if (args.output/'design.json').exists():assert json.loads((args.output/'design.json').read_text())==design
    save_json(args.output/'design.json',design)
    tasks=[(cap,mode,str(args.output),args.iterations,[0,1,2],BETAS,params) for cap in [25,50] for mode in ['door','cluster']]
    started=time.monotonic()
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        futures=[executor.submit(worker,t) for t in tasks]
        for f in as_completed(futures):print('CASE_COMPLETE',json.dumps(f.result()),'elapsed_s',round(time.monotonic()-started,1),flush=True)
    print('SHARED_CANDIDATES',json.dumps(share_compatible_capacity_pools(args.output,BETAS)),flush=True)
    print('ALL_COMPLETE',84,flush=True)


if __name__=='__main__':main()
