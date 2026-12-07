"""Individual hard walk caps on original 178 pupils; only route time retained.

Feasible-group enumeration, LP siting and two candidate set partitions are
reused from repository commit 0641503. Routing remains a finite SA heuristic.
"""
from __future__ import annotations
import argparse,copy,hashlib,json,platform,time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np
import scipy,networkx
from two_stage import ROOT,SOURCE,read_students,student_scenario,csv_write
from accessible_grouping import enumerate_groups,partition,to_layout
from cluster_threshold_experiment import signature,transfer_plan
from factorial_experiment import door_stops
from cost_time_solver import canonical,search
from cost_time_experiment import saved_plan,export_plan
from time_only_route_solver import make_problem,audit_time_only

OUT=ROOT/'results/walk_radius_unrestricted_178_20261207'
PRIOR=ROOT/'data/walk_radius_prior_selected_0641503.json'
CAPS=[0,100,150,200,250,300,400,500,600]


def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8');tmp.replace(path)


def check_walk(instance, cap):
    students,stops,a=instance['students'],instance['stops'],instance['assignment']
    assert len(a)==len(students)
    assert sorted(i for s in stops for i in s['students'])==list(range(len(students)))
    distances=[]
    for i,s in enumerate(students):
        point=stops[a[i]];assert i in point['students']
        distance=abs(s['x']-point['x'])+abs(s['y']-point['y'])
        assert distance<=cap+1e-6, (i,distance,cap)
        distances.append(distance)
    assert all(1<=s['load']<=25 and s['load']==len(s['students']) for s in stops)
    return distances


def choose_caps(rows,caps):
    """Nested feasible candidate sets use actual walking distance, not label."""
    result=[]
    for cap in caps:
        eligible=[r for r in rows if r['max_walk_m']<=cap+1e-6]
        if not eligible:raise ValueError(f'No eligible plan at {cap}m')
        best=min(eligible,key=lambda r:(r['objective'],r['operator_cost'],r['mean_commute_min'],r['layout']))
        result.append(dict(best,distance_cap_m=cap))
    assert all(b['objective']<=a['objective']+1e-6 for a,b in zip(result,result[1:]))
    return result


def run_layout(folder_s):
    folder=Path(folder_s);instance=json.loads((folder/'instance.json').read_text());design=instance['design'];_,problem,_=make_problem(instance)
    warm=json.loads((folder/'initial_plan.json').read_text())['routes'];runs=[];pool={}
    for seed in design['solver_seeds']:
        path=folder/f'seed_{seed}.json'
        if path.exists():
            run=json.loads(path.read_text());assert run['iterations']==design['iterations'] and run['parameters']==instance['cost_parameters']
        else:
            run=search(problem,design['beta'],seed,design['iterations'],initial_routes=warm);save(path,run)
        metrics,*_=audit_time_only(instance,saved_plan(problem,canonical(run['routes']),design['beta']))
        assert abs(metrics['objective']-run['final']['objective'])<1e-6
        runs.append(dict(seed=seed,**metrics))
        for routes in run['snapshots']:pool.setdefault(canonical(routes),[]).append(seed)
        print('SEARCH',folder.name,seed,'K',metrics['vehicles'],'J',round(metrics['objective'],2),flush=True)
    pool.setdefault(canonical(warm),[])
    save(folder/'runs.json',runs);save(folder/'own_candidate_pool.json',[dict(routes=[list(r) for r in k],seeds=sorted(set(v))) for k,v in sorted(pool.items())])
    return len(runs)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=OUT);parser.add_argument('--workers',type=int,default=2)
    parser.add_argument('--iterations',type=int,default=5000);parser.add_argument('--prepare-only',action='store_true')
    args=parser.parse_args();out=args.output
    if min(args.workers,args.iterations)<1:parser.error('Positive budget required')
    if (out/'summary.json').exists():raise RuntimeError('Completed experiment: use a new --output; report/audit are read-only for saved solutions')
    raw,schools,school_xy,projection=read_students();original=student_scenario(raw,'all-general');assert len(original)==178
    prior=json.loads(PRIOR.read_text());assert prior['input_sha256']==hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    source_names=['walk_radius_unrestricted_experiment.py','time_only_route_solver.py','accessible_grouping.py','cost_time_solver.py','cost_time_experiment.py','two_stage.py','cluster_threshold_experiment.py']
    design=dict(experiment='walk_radius_unrestricted_178_20261207',date='2026-12-07',students=178,capacity=25,
        distance_caps_m=CAPS,partition_penalties=[0.,.25],solver_seeds=[0,1,2],iterations=args.iterations,beta=.5,
        cost_parameters=dict(fixed_per_bus_trip=100.,variable_per_km=20.,walking_multiplier=1.,max_vehicles=178),
        route_limits=dict(distance_km=None,duration_min=30.,pickup_stops=None),schools=schools,school_xy=school_xy.tolist(),projection=projection,
        input_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),prior_sha256=hashlib.sha256(PRIOR.read_bytes()).hexdigest(),
        prior_commit=prior['commit'],prior_archive_sha256=prior['archive_sha256'],
        population='original repository 178 addresses, all ordinary, no resampling or spatial rescaling',
        walk_definition='individual L1 home-to-assigned-pickup distance in metres; hard bound, not mean or Euclidean radius',
        station_generation='all L1 accessible groups up to25, LP minimal walking time per group; set partitions with penalties0 and.25',
        selector='minimum audited joint objective from all layouts whose actual maximum walk is <= cap; includes door and tighter-cap layouts',
        objective='100*K+20*D_km+0.5*sum(ride_minutes_including_service+walk_minutes)',
        time_definition='first pickup arrival to final school service completion; driving plus all pickup/drop service; no depot legs',
        baseline_inclusion='prior selected feasible layouts/routes retained; mapped and split-repaired as warm starts; no old distance or count constraint applied',
        safety_scope='distance-only proxy; no sidewalk/crossing/traffic or legal-stop safety verification; caps are scenarios, not safety standards',
        optimality='partition MILP receipts only certify their first-stage candidate problem; continuous-site routing and overall J remain heuristic',
        limitations=['single synthetic-address dataset, no heldouts or universal walking threshold inference','no real road geometry or actual campus positions',
                     'one LP-optimal-walk location per group, not all positions jointly optimized with routes','extra search and candidate sharing confound attributing differences solely to constraint removal'],
        versions=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,networkx=networkx.__version__),
        code_sha256={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in source_names})
    if (out/'design.json').exists():assert json.loads((out/'design.json').read_text())==design,'Changed design/code; use a new output'
    save(out/'design.json',design);save(out/'input_students.json',original)
    if not (out/'preflight.json').exists():
        layouts={};instances={};origins=[];partitions=[];prior_plans={};old_reference=[]
        def add(stops,a,cap,origin):
            key=signature(stops)
            if key not in layouts:
                label=f'L{len(layouts):03d}';layouts[key]=label
                students=copy.deepcopy(original)
                # Each physical layout is checked at its source policy limit.
                for s in students:s['walking_limit_s']=cap/s['walking_speed']
                instance=dict(students=students,schools=schools,school_xy=school_xy.tolist(),projection=projection,stops=stops,assignment=a,
                              capacity=25,cost_parameters=design['cost_parameters'],design=design,label=label,generated_cap_m=cap)
                walks=check_walk(instance,cap)
                instances[label]=instance;prior_plans[label]=[]
                save(out/label/'instance.json',instance)
            label=layouts[key];origins.append(dict(layout=label,source_cap_m=cap,origin=origin))
            return label
        # Keep old chosen physical plans as a feasibility baseline, not an optimality claim.
        for old in prior['cases']:
            label=add(old['stops'],old['assignment'],old['cap_m'],f"prior:{old['source_layout']}")
            prior_plans[label].append(canonical(old['routes']));old_reference.append(dict(old,layout=label))
        stops,a=door_stops(original);add(stops,a,0,'native:door')
        for cap in CAPS:
            if cap==0:continue
            groups=enumerate_groups(original,cap,25);save(out/'groups'/f'D{cap:03d}.json',groups)
            for penalty in design['partition_penalties']:
                selected,receipt=partition(original,groups,penalty);stops,a=to_layout(original,selected)
                label=add(stops,a,cap,f'native:penalty{penalty:g}')
                partitions.append(dict(cap_m=cap,layout=label,groups=len(groups),physical_pickups=len(stops),
                                       collection_stops=sum(s['load']>=2 for s in stops),home_pickups=sum(s['load']==1 for s in stops),**receipt))
            print('GROUPED',cap,'groups',len(groups),'layouts_total',len(instances),flush=True)
        save(out/'partition_receipts.json',partitions);save(out/'layout_origins.json',origins)
        save(out/'prior_references.json',old_reference)
        feasibility=[]
        for label,instance in instances.items():
            _,problem,_=make_problem(instance);bad=[j for j in range(len(instance['stops'])) if not problem.options((j,))]
            feasibility.append(dict(layout=label,stops=len(instance['stops']),infeasible_single_pickups=bad))
            if bad:continue
            starts=[problem.start(np.random.default_rng(0),design['beta'])]
            for source,other in instances.items():
                for routes in prior_plans[source]:
                    mapped=transfer_plan(routes,other['stops'],instance['stops'],instance['assignment'])
                    if mapped is None:continue
                    repaired=problem.repair_by_splitting(mapped)
                    if repaired is not None:starts.append(repaired)
            best=min(starts,key=lambda r:(problem.score(r,design['beta'])['objective'],r))
            save(out/label/'initial_plan.json',saved_plan(problem,best,design['beta'],'best greedy or prior mapped feasible plan under time-only limits'))
            print('PREPARED',label,'K',len(best),flush=True)
        save(out/'preflight.json',dict(layouts=len(instances),feasibility=feasibility,all_178_preserved=True))
    preflight=json.loads((out/'preflight.json').read_text());assert all(not r['infeasible_single_pickups'] for r in preflight['feasibility']),'No pupil may be excluded'
    if args.prepare_only:print('PREFLIGHT_COMPLETE',preflight['layouts'],flush=True);return
    jobs=[str(out/r['layout']) for r in preflight['feasibility']];started=time.monotonic();audited=0
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for k,future in enumerate(as_completed([pool.submit(run_layout,folder) for folder in jobs]),1):
            audited+=future.result();print('PROGRESS',k,'/',len(jobs),'elapsed_s',round(time.monotonic()-started,1),flush=True)
    labels=[r['layout'] for r in preflight['feasibility']]
    instances={name:json.loads((out/name/'instance.json').read_text()) for name in labels}
    pools={name:json.loads((out/name/'own_candidate_pool.json').read_text()) for name in labels}
    rows=[]
    for name,instance in instances.items():
        _,problem,_=make_problem(instance);candidates=set();rejected=0
        for source,other in instances.items():
            for entry in pools[source]:
                routes=canonical(entry['routes'])
                mapped=routes if source==name else transfer_plan(routes,other['stops'],instance['stops'],instance['assignment'])
                if mapped is None:rejected+=1;continue
                repaired=problem.repair_by_splitting(mapped)
                if repaired is not None:candidates.add(repaired)
        best=min(candidates,key=lambda r:(problem.score(r,design['beta'])['objective'],problem.score(r,design['beta'])['operating_cost'],r))
        plan=saved_plan(problem,best,design['beta'],'same-data compatible-layout snapshots; time-only split repair')
        metrics,vehicles,records,events=audit_time_only(instance,plan)
        export_plan(out/name/'selected',instance,plan)
        csv_write(out/name/'selected/逐车运行参数.csv',vehicles)
        distances=check_walk(instance,instance['generated_cap_m'])
        row=dict(layout=name,generated_cap_m=instance['generated_cap_m'],collection_stops=sum(s['load']>=2 for s in instance['stops']),
                 home_pickups=sum(s['load']==1 for s in instance['stops']),collection_students=sum(s['load'] for s in instance['stops'] if s['load']>=2),
                 mean_walk_m=float(np.mean(distances)),p95_walk_m=float(np.quantile(distances,.95)),max_walk_m=max(distances),
                 min_vehicle_load=min(r['服务人数_人'] for r in vehicles),max_vehicle_load=max(r['服务人数_人'] for r in vehicles),
                 routes_over_10km=sum(r['行驶距离_km']>10+1e-7 for r in vehicles),routes_over_3_pickups=sum(r['上车站数']>3 for r in vehicles),
                 pool_candidates=len(candidates),rejected_transfers=rejected,**metrics)
        save(out/name/'selected/audited_metrics.json',row);rows.append(row)
        print('SELECTED',name,'K',row['vehicles'],'J',round(row['objective'],2),flush=True)
    chosen=choose_caps(rows,CAPS);prior_rows=json.loads((out/'prior_references.json').read_text())
    for old in prior_rows:
        new=next(r for r in chosen if r['distance_cap_m']==old['cap_m'])
        assert new['objective']<=old['objective']+1e-6
    save(out/'layout_results.json',rows);csv_write(out/'layout_results.csv',rows)
    save(out/'summary.json',chosen);csv_write(out/'summary.csv',chosen)
    save(out/'validation.json',dict(students=178,scenarios=len(CAPS),unique_layouts=len(jobs),new_searches=audited,
        all_search_finals_independently_audited=True,all_selected_layouts_independently_audited=True,individual_walk_cap_passed=True,
        no_route_length_constraint=True,no_pickup_count_constraint=True,route_duration_30min_retained=True,
        tighter_policy_candidates_preserved=True,objective_nonincreasing_in_walk_cap=True,prior_selected_objectives_not_worsened=True,
        global_joint_optimality_proven=False,elapsed_solver_and_selection_s=time.monotonic()-started))
    print('COMPLETE',json.dumps(chosen,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
