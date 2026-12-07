"""Re-optimize the existing walking layouts at a changed kilometre cost.

Physical candidates and all service constraints are held fixed. The old and
new route pools are scored at both prices to distinguish price arithmetic,
additional search and the change in route preference.
"""
import argparse,copy,hashlib,json,time
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import numpy as np
from two_stage import ROOT,csv_write
from walk_radius_unrestricted_experiment import CAPS,check_walk,choose_caps,run_layout,save
from cost_time_solver import canonical
from cost_time_experiment import saved_plan,export_plan
from time_only_route_solver import make_problem,audit_time_only
from cluster_threshold_experiment import transfer_plan

SOURCE=ROOT/'results/walk_radius_unrestricted_178_20261207'
OUT=ROOT/'results/walk_radius_cost5_178_20261207'

def changed_instance(original,variable_per_km,design):
    result=copy.deepcopy(original)
    result['cost_parameters']=dict(original['cost_parameters'],variable_per_km=float(variable_per_km))
    result['design']=design
    return result

def row_for(instance,plan):
    metrics,vehicles,students,events=audit_time_only(instance,plan)
    distances=check_walk(instance,instance['generated_cap_m'])
    return dict(layout=instance['label'],generated_cap_m=instance['generated_cap_m'],
        collection_stops=sum(s['load']>=2 for s in instance['stops']),home_pickups=sum(s['load']==1 for s in instance['stops']),
        collection_students=sum(s['load'] for s in instance['stops'] if s['load']>=2),
        mean_walk_m=float(np.mean(distances)),p95_walk_m=float(np.quantile(distances,.95)),max_walk_m=max(distances),
        min_vehicle_load=min(r['服务人数_人'] for r in vehicles),max_vehicle_load=max(r['服务人数_人'] for r in vehicles),
        routes_over_10km=sum(r['行驶距离_km']>10+1e-7 for r in vehicles),
        routes_over_3_pickups=sum(r['上车站数']>3 for r in vehicles),**metrics)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,default=SOURCE);p.add_argument('--output',type=Path,default=OUT)
    p.add_argument('--per-km',type=float,default=5.);p.add_argument('--workers',type=int,default=2);args=p.parse_args()
    if not np.isfinite(args.per_km) or args.per_km<0 or args.workers<1:p.error('Nonnegative finite price and positive workers required')
    if (args.output/'summary.json').exists():raise RuntimeError('Completed experiment: choose a new --output')
    source_design=json.loads((args.source/'design.json').read_text())
    old_summary=json.loads((args.source/'summary.json').read_text())
    names=[r['layout'] for r in json.loads((args.source/'preflight.json').read_text())['feasibility']]
    assert source_design['cost_parameters']['variable_per_km']==20.
    assert source_design['route_limits']==dict(distance_km=None,duration_min=30.,pickup_stops=None)
    args.output.mkdir(parents=True,exist_ok=True)
    source_files=['walk_radius_cost_sensitivity.py','walk_radius_unrestricted_experiment.py','time_only_route_solver.py','cost_time_solver.py','cost_time_experiment.py','two_stage.py','cluster_threshold_experiment.py']
    design=copy.deepcopy(source_design)
    design.update(experiment='walk_radius_cost5_178_20261207',date='2026-12-07',
        cost_parameters=dict(source_design['cost_parameters'],variable_per_km=args.per_km),
        objective=f"100*K+{args.per_km:g}*D_km+0.5*sum(ride_minutes_including_service+walk_minutes)",
        source_experiment='walk_radius_unrestricted_178_20261207',
        source_design_sha256=hashlib.sha256((args.source/'design.json').read_bytes()).hexdigest(),
        source_commit='dd692457de05a7697fc5fec7d154ee6e967915b3',
        change='variable_per_km only; no new individual time-loss or fairness constraint',
        station_generation='reuse all 14 original physical layouts and their unchanged walk limits; no new siting',
        comparison='same old/new route candidate union rescored at20 and5; historical20 also retained separately',
        code_sha256={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in source_files})
    if (args.output/'design.json').exists():assert json.loads((args.output/'design.json').read_text())==design
    save(args.output/'design.json',design)
    old_instances={n:json.loads((args.source/n/'instance.json').read_text()) for n in names}
    instances={n:changed_instance(old_instances[n],args.per_km,design) for n in names}
    old_pools={}
    for name in names:
        old_pools[name]=json.loads((args.source/name/'own_candidate_pool.json').read_text())
        old_pools[name].append(dict(routes=json.loads((args.source/name/'selected/plan.json').read_text())['routes'],seeds=[]))
    source_hashes={};feasibility=[]
    for name,instance in instances.items():
        case=args.output/name;save(case/'instance.json',instance)
        for key in ['students','schools','school_xy','stops','assignment','capacity']:assert instance[key]==old_instances[name][key]
        source_hashes[name]={f:hashlib.sha256((args.source/name/f).read_bytes()).hexdigest() for f in ['instance.json','own_candidate_pool.json','selected/plan.json']}
        _,cp,_=make_problem(instance);bad=[j for j in range(len(instance['stops'])) if not cp.options((j,))]
        feasibility.append(dict(layout=name,stops=len(instance['stops']),infeasible_single_pickups=bad))
        assert not bad
        candidates={canonical(r['routes']) for r in old_pools[name]}
        candidates.add(cp.start(np.random.default_rng(0),design['beta']))
        assert all(cp.feasible(r) for r in candidates)
        best=min(candidates,key=lambda r:(cp.score(r,design['beta'])['objective'],r))
        save(case/'initial_plan.json',saved_plan(cp,best,design['beta'],'old candidate pool and new-price greedy start; freshly rescored'))
    save(args.output/'source_hashes.json',source_hashes);save(args.output/'preflight.json',dict(layouts=len(names),feasibility=feasibility,all_178_preserved=True))
    save(args.output/'partition_receipts.json',json.loads((args.source/'partition_receipts.json').read_text()))
    started=time.monotonic();runs=0
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for k,future in enumerate(as_completed([pool.submit(run_layout,str(args.output/n)) for n in names]),1):
            runs+=future.result();print('PROGRESS',k,'/',len(names),flush=True)
    pools={n:old_pools[n]+json.loads((args.output/n/'own_candidate_pool.json').read_text()) for n in names}
    rows5=[];rows20=[];receipts=[]
    for name,instance in instances.items():
        _,cp5,_=make_problem(instance)
        view=changed_instance(instance,20.,dict(design,cost_parameters=source_design['cost_parameters'],objective=source_design['objective']))
        _,cp20,_=make_problem(view);candidates=set();rejected=0
        for origin,other in instances.items():
            for part in pools[origin]:
                mapped=canonical(part['routes']) if origin==name else transfer_plan(part['routes'],other['stops'],instance['stops'],instance['assignment'])
                if mapped is None:rejected+=1;continue
                repaired=cp5.repair_by_splitting(mapped)
                if repaired is not None:
                    assert cp20.feasible(repaired);candidates.add(repaired)
        save(args.output/name/'common_candidate_pool.json',[dict(routes=[list(r) for r in key]) for key in sorted(candidates)])
        for coefficient,problem,inst,destination,rows in [(args.per_km,cp5,instance,'selected',rows5),(20.,cp20,view,'selected_common20',rows20)]:
            best=min(candidates,key=lambda r:(problem.score(r,design['beta'])['objective'],problem.score(r,design['beta'])['operating_cost'],r))
            plan=saved_plan(problem,best,design['beta'],'identical old+new candidate pool; school order rescored at this price')
            row=row_for(inst,plan);folder=args.output/name/destination
            export_plan(folder,inst,plan)
            _,vehicles,_,_=audit_time_only(inst,plan);csv_write(folder/'逐车运行参数.csv',vehicles)
            save(folder/'instance.json',inst);save(folder/'audited_metrics.json',row);rows.append(row)
        receipts.append(dict(layout=name,shared_candidates=len(candidates),rejected_transfers=rejected))
        print('SELECTED',name,'K5',rows5[-1]['vehicles'],'J5',round(rows5[-1]['objective'],2),flush=True)
    chosen5=choose_caps(rows5,CAPS);chosen20=choose_caps(rows20,CAPS)
    comparison=[]
    for new,shared,old in zip(chosen5,chosen20,old_summary):
        assert new['distance_cap_m']==old['distance_cap_m']==shared['distance_cap_m']
        repriced=100*old['vehicles']+args.per_km*old['fleet_distance_km']
        old_j_at_new=repriced+.5*(old['student_ride_min']+old['student_walk_min'])
        assert new['objective']<=old_j_at_new+1e-6
        assert shared['objective']<=old['objective']+1e-6
        comparison.append(dict(cap_m=new['distance_cap_m'],historical20_vehicles=old['vehicles'],historical20_cost=old['operator_cost'],
            historical20_km=old['fleet_distance_km'],historical20_mean_commute=old['mean_commute_min'],
            same_itinerary_repriced5_cost=repriced,same_itinerary_repriced5_objective=old_j_at_new,
            new5_vehicles=new['vehicles'],new5_cost=new['operator_cost'],new5_km=new['fleet_distance_km'],new5_mean_commute=new['mean_commute_min'],
            new5_objective=new['objective'],common20_vehicles=shared['vehicles'],common20_cost=shared['operator_cost'],
            common20_km=shared['fleet_distance_km'],common20_mean_commute=shared['mean_commute_min'],common20_objective=shared['objective']))
    for name,values in [('layout_results',rows5),('summary',chosen5),('common20_layout_results',rows20),('common20_summary',chosen20),('price_comparison',comparison)]:
        save(args.output/(name+'.json'),values);csv_write(args.output/(name+'.csv'),values)
    save(args.output/'sharing_receipts.json',receipts)
    save(args.output/'validation.json',dict(students=178,scenarios=9,unique_layouts=len(names),new_searches=runs,all_formal_search_finals_audited=True,
        all_selected_layouts_audited_at_both_prices=True,physical_layouts_and_other_parameters_unchanged=True,
        individual_walk_limits_passed=True,capacity25_and_duration30_passed=True,no_distance_or_stop_count_limits=True,
        source_20_records_not_overwritten=True,common_candidate_pool_used_for_20_vs_5=True,
        no_known_repriced_plan_discarded=True,global_joint_optimality_proven=False,elapsed_s=time.monotonic()-started))
    print('COMPLETE',runs,flush=True)
if __name__=='__main__':main()

