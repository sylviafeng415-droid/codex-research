"""Fixed-5, nine-cap experiment: repair correction, school screening, feedback.

All paths are relative to this script. Historical results remain immutable.
Legacy and corrected fixed-layout reruns have identical starts/seeds/budgets.
Feedback has an additional, explicitly recorded search budget.
"""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import argparse,copy,hashlib,json,time,platform
import numpy as np
from accessible_grouping import enumerate_groups,partition,to_layout
from route_feedback import screen_groups,feedback_proposals
from cost_time_solver import canonical,search
from time_only_route_solver import make_problem,TimeOnlyProblem,audit_time_only
from cost_time_experiment import saved_plan,export_plan
from cluster_threshold_experiment import signature,transfer_plan
from walk_radius_unrestricted_experiment import CAPS,check_walk,choose_caps,save
from walk_radius_cost_sensitivity import row_for
from two_stage import ROOT,csv_write

SOURCE=ROOT/'results/walk_radius_cost5_178_20261207'
OUT=ROOT/'results/walk_radius_feedback5_178_20261208'

class LegacyRepairProblem(TimeOnlyProblem):
    """Emulate just the old fragment-score walking bias for controlled reruns."""
    def route_objective_excluding_walk(self,route,beta):
        value=super().route_objective_excluding_walk(route,beta)
        walking=self.parameters.walking_multiplier*self.walk_min
        return value+(walking if beta is None else beta*walking)

def load(path):return json.loads(Path(path).read_text())

def run_job(job):
    folder=Path(job['folder']);inst=job['instance'];_,problem,_=make_problem(inst)
    if job['legacy']:
        problem=LegacyRepairProblem(problem.base,problem.parameters,problem.duration_min)
    beta=inst['design']['beta'];initial=canonical(job['initial']);pool={initial}
    for candidate in job.get('prior_pool',[]):pool.add(canonical(candidate))
    save(folder/'initial_plan.json',saved_plan(problem,initial,beta,'frozen stage start'))
    for seed in inst['design']['solver_seeds']:
        run=search(problem,beta,seed,inst['design']['iterations'],initial_routes=initial)
        plan=saved_plan(problem,canonical(run['routes']),beta)
        metrics,*_=audit_time_only(inst,plan)
        assert abs(metrics['objective']-run['final']['objective'])<1e-6
        save(folder/f'seed_{seed}.json',run)
        pool.update(canonical(routes) for routes in run['snapshots'])
    best=min(pool,key=lambda r:(problem.score(r,beta)['objective'],problem.score(r,beta)['operating_cost'],r))
    plan=saved_plan(problem,best,beta,'best feasible retained start or new snapshot')
    row=row_for(inst,plan)
    save(folder/'candidate_pool.json',[dict(routes=[list(r) for r in routes]) for routes in sorted(pool)])
    save(folder/'plan.json',plan);save(folder/'metrics.json',row)
    print('SOLVED',folder.parent.name,inst['label'],'J',round(row['objective'],3),'K',row['vehicles'],flush=True)
    return dict(layout=inst['label'],row=row,plan=plan,folder=str(folder))

def run_jobs(jobs,workers):
    if not jobs:return []
    with ProcessPoolExecutor(max_workers=workers) as executor:
        return list(executor.map(run_job,jobs))

def export_selected(out,rows,instances,plans):
    vehicles_all=[];students_all=[];events_all=[];points=[];audits=[]
    for row in rows:
        cap=row['distance_cap_m'];name=row['layout'];inst=instances[name];plan=plans[name]
        metrics,vehicles,students,events=audit_time_only(inst,plan);walk=check_walk(inst,cap)
        assert len(students)==178
        for key in ['objective','operator_cost','fleet_distance_km','mean_commute_min','max_individual_commute_min']:
            assert abs(row[key]-metrics[key])<1e-6,(cap,key)
        prefix=dict(走行上限_m=cap,选中布局=name);vehicles_all.extend(dict(prefix,**r) for r in vehicles)
        index={s['id']:i for i,s in enumerate(inst['students'])}
        for r in students:
            i=index[r['student_id']]
            students_all.append(dict(prefix,学生编号=r['student_id'],线路=f"V{r['vehicle']+1:02d}",学校=r['school'],
                上车点=r['stop'],上车点人数=inst['stops'][r['stop']]['load'],走行距离_m=walk[i],
                走行_min=r['walking_s']/60,乘车_min=r['ride_and_service_s']/60,通勤_min=r['commute_s']/60,
                个人上限合规=walk[i]<=cap+1e-6))
        events_all.extend(dict(prefix,**e) for e in events)
        for stop in inst['stops']:
            points.append(dict(prefix,上车点=stop['id'],类型='集合' if stop['load']>=2 else '到户',人数=stop['load'],
                x=stop['x'],y=stop['y'],学生编号=' '.join(str(inst['students'][i]['id']) for i in stop['students'])))
        target=out/'selected'/f'D{cap:03d}'
        export_plan(target,inst,plan);save(target/'instance.json',inst);save(target/'audited_metrics.json',row)
        csv_write(target/'逐车运行参数.csv',vehicles)
        audits.append(dict(cap_m=cap,students=len(students),vehicles=len(vehicles),max_walk_m=max(walk),
            max_route_min=max(r['线路总时间_min'] for r in vehicles),max_vehicle_load=max(r['服务人数_人'] for r in vehicles),
            objective=metrics['objective']))
    for name,records in [('逐车运行参数',vehicles_all),('学生走行与乘车',students_all),('逐站日程',events_all),('站点与学生分配',points)]:
        csv_write(out/(name+'.csv'),records)
    return audits

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=SOURCE);parser.add_argument('--output',type=Path,default=OUT)
    parser.add_argument('--workers',type=int,default=2);parser.add_argument('--iterations',type=int,default=5000)
    parser.add_argument('--feedback-rounds',type=int,default=2);parser.add_argument('--top-groups',type=int,default=2)
    args=parser.parse_args()
    if any(v<1 for v in [args.workers,args.iterations,args.feedback_rounds,args.top_groups]):parser.error('Positive budgets required')
    if args.output.exists():raise RuntimeError('Use a new output directory; historical and partial runs are immutable')
    args.output.mkdir(parents=True);started=time.monotonic();source=args.source
    archived=load(source/'summary.json');source_design=load(source/'design.json')
    assert source_design['cost_parameters']==dict(fixed_per_bus_trip=100.,variable_per_km=5.,walking_multiplier=1.,max_vehicles=178)
    source_files=['cost_time_solver.py','route_feedback.py','walk_radius_feedback_experiment.py',
        'accessible_grouping.py','time_only_route_solver.py','cost_time_experiment.py','two_stage.py','cluster_threshold_experiment.py']
    design=copy.deepcopy(source_design)
    design.update(experiment=args.output.name,date='2026-12-08',iterations=args.iterations,
        source_experiment=source.name,source_commit='9aa9a71735f311b235b544f9cd8eda327f49997f',
        changes=['repair delta excludes fixed-layout walking constant','screen LP-selected group sites for standalone school service',
                 'post-routing pressure-ranked school/spatial/door splits, with re-siting and rerouting'],
        feedback_rounds=args.feedback_rounds,feedback_top_groups=args.top_groups,solver_seeds=[0,1,2],
        feedback_acceptance='retain parent and all previous candidates; minimize full fixed5 J, not a local pressure score',
        comparison='archived vs updated; same-start same-budget legacy-vs-corrected fixed-layout ablation; extra feedback budget disclosed',
        code_sha256={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in source_files})
    save(args.output/'design.json',design)
    old_names=[r['layout'] for r in load(source/'preflight.json')['feasibility']]
    instances={};source_plans={};source_pools={};signatures={};screen_receipts=[]
    source_hashes={};initials={}
    for name in old_names:
        inst=load(source/name/'instance.json');source_hashes[name]={}
        for filename in ['instance.json','selected/plan.json','common_candidate_pool.json']:
            source_hashes[name][filename]=hashlib.sha256((source/name/filename).read_bytes()).hexdigest()
        inst['design']=design;instances[name]=inst;signatures[signature(inst['stops'])]=name
        source_plans[name]=load(source/name/'selected/plan.json')
        source_pools[name]=[r['routes'] for r in load(source/name/'common_candidate_pool.json')]
        _,cp,_=make_problem(inst);starts=[canonical(source_plans[name]['routes']),cp.start(np.random.default_rng(0),.5)]
        initials[name]=min(starts,key=lambda r:(cp.score(r,.5)['objective'],r))
        save(args.output/'layouts'/name/'instance.json',inst)
    save(args.output/'source_hashes.json',source_hashes)
    stage_results={}
    for stage,legacy in [('legacy_fixedlayout',True),('repair_fixedlayout',False)]:
        jobs=[dict(folder=str(args.output/'runs'/stage/name),instance=instances[name],initial=initials[name],
                   prior_pool=source_pools[name],legacy=legacy) for name in old_names]
        results=run_jobs(jobs,args.workers);stage_results[stage]=results
        save(args.output/(stage+'_summary.json'),choose_caps([r['row'] for r in results],CAPS))
    # Regenerate first-stage candidates with school-service screening BEFORE MILP.
    reference=instances[old_names[0]];new_names=[];partitions=[]
    for cap in CAPS[1:]:
        raw=enumerate_groups(reference['students'],cap,25)
        groups,receipt=screen_groups(reference['students'],raw,reference['schools'],reference['school_xy'])
        screen_receipts.append(dict(cap_m=cap,**receipt));save(args.output/'groups'/f'D{cap:03d}.json',groups)
        for penalty in [0.,.25]:
            selected,part=partition(reference['students'],groups,penalty)
            stops,assignment=to_layout(reference['students'],selected);key=signature(stops)
            if key not in signatures:
                name=f'N{len(new_names):03d}';inst=copy.deepcopy(reference)
                inst.update(label=name,stops=stops,assignment=assignment,generated_cap_m=cap)
                for s in inst['students']:s['walking_limit_s']=cap/s['walking_speed']
                bad=[j for j in range(len(stops)) if not make_problem(inst)[1].options((j,))]
                if bad:
                    partitions.append(dict(cap_m=cap,penalty=penalty,status='skip_layout',bad_stops=bad));continue
                check_walk(inst,cap);signatures[key]=name;instances[name]=inst;new_names.append(name)
                save(args.output/'layouts'/name/'instance.json',inst)
            partitions.append(dict(cap_m=cap,penalty=penalty,layout=signatures[key],**part))
        print('SCREENED',cap,'rejected',receipt['rejected'],'new_layouts',len(new_names),flush=True)
    save(args.output/'group_screening.json',screen_receipts);save(args.output/'partition_receipts.json',partitions)
    new_jobs=[]
    for name in new_names:
        inst=instances[name];_,cp,_=make_problem(inst);starts=[cp.start(np.random.default_rng(0),.5)]
        for origin in old_names:
            mapped=transfer_plan(source_plans[origin]['routes'],instances[origin]['stops'],inst['stops'],inst['assignment'])
            if mapped is not None:
                repaired=cp.repair_by_splitting(mapped)
                if repaired is not None:starts.append(repaired)
        initial=min(starts,key=lambda r:(cp.score(r,.5)['objective'],r))
        new_jobs.append(dict(folder=str(args.output/'runs'/'screened'/name),instance=inst,initial=initial,legacy=False))
    screened=stage_results['repair_fixedlayout']+run_jobs(new_jobs,args.workers)
    candidates={r['layout']:r for r in screened}
    save(args.output/'screened_summary.json',choose_caps([r['row'] for r in candidates.values()],CAPS))
    feedback_log=[];feedback_count=0;feedback_searches=0
    for round_id in range(1,args.feedback_rounds+1):
        parents=choose_caps([r['row'] for r in candidates.values()],CAPS);jobs=[];origins=[]
        for parent in parents:
            cap=parent['distance_cap_m'];name=parent['layout'];inst=instances[name];plan=candidates[name]['plan']
            _,_,student_records,_=audit_time_only(inst,plan)
            for proposal in feedback_proposals(inst,student_records,cap,args.top_groups):
                key=signature(proposal['stops'])
                if key in signatures:
                    feedback_log.append(dict(round=round_id,cap_m=cap,parent=name,existing=signatures[key],method=proposal['method'],status='duplicate'));continue
                target=f'F{feedback_count:03d}';feedback_count+=1;child=copy.deepcopy(inst)
                child.update(label=target,stops=proposal['stops'],assignment=proposal['assignment'],generated_cap_m=cap)
                for s in child['students']:s['walking_limit_s']=cap/s['walking_speed']
                check_walk(child,cap);_,cp,_=make_problem(child)
                mapped=transfer_plan(plan['routes'],inst['stops'],child['stops'],child['assignment'])
                assert mapped is not None
                repaired=cp.repair_by_splitting(mapped)
                if repaired is None:
                    feedback_log.append(dict(round=round_id,cap_m=cap,parent=name,method=proposal['method'],status='unserviceable'));continue
                starts=[repaired,cp.start(np.random.default_rng(0),.5)]
                initial=min(starts,key=lambda r:(cp.score(r,.5)['objective'],r))
                signatures[key]=target;instances[target]=child
                save(args.output/'layouts'/target/'instance.json',child)
                origin=dict(round=round_id,cap_m=cap,parent=name,child=target,method=proposal['method'],
                    source_students=proposal['source_students'],pressure=proposal['pressure'],parent_objective=parent['objective'])
                origins.append(origin);jobs.append(dict(folder=str(args.output/'runs'/f'feedback_round{round_id}'/target),
                    instance=child,initial=initial,legacy=False))
        results=run_jobs(jobs,args.workers);feedback_searches+=len(results)*3
        by_name={r['layout']:r for r in results}
        for origin in origins:
            row=by_name[origin['child']]['row'];origin.update(status='evaluated',child_objective=row['objective'],
                improves_parent=row['objective']<origin['parent_objective']-1e-8)
            feedback_log.append(origin)
        candidates.update(by_name)
        summary=choose_caps([r['row'] for r in candidates.values()],CAPS)
        save(args.output/f'feedback_round{round_id}_summary.json',summary)
        print('FEEDBACK_ROUND',round_id,'new_layouts',len(results),'new_searches',len(results)*3,flush=True)
    final=choose_caps([r['row'] for r in candidates.values()],CAPS)
    save(args.output/'summary.json',final);csv_write(args.output/'summary.csv',final)
    plans={name:r['plan'] for name,r in candidates.items()}
    audits=export_selected(args.output,final,instances,plans)
    comparison=[];legacy=load(args.output/'legacy_fixedlayout_summary.json');fixed=load(args.output/'repair_fixedlayout_summary.json')
    for old,new,lr,fx in zip(archived,final,legacy,fixed):
        assert old['distance_cap_m']==new['distance_cap_m']
        assert new['objective']<=old['objective']+1e-6
        row=dict(cap_m=new['distance_cap_m'])
        for tag,value in [('before',old),('legacy_rerun',lr),('repair_only',fx),('after',new)]:
            for key in ['vehicles','fleet_distance_km','operator_cost','mean_walk_m','max_walk_m',
                        'mean_ride_min','max_individual_ride_min','mean_commute_min','max_individual_commute_min',
                        'capacity_utilization','objective','home_pickups','collection_students']:
                row[f'{tag}_{key}']=value[key]
        row.update(objective_change=new['objective']-old['objective'],cost_change=new['operator_cost']-old['operator_cost'])
        comparison.append(row)
    save(args.output/'comparison.json',comparison);csv_write(args.output/'comparison.csv',comparison)
    save(args.output/'feedback_receipts.json',feedback_log)
    # Recheck frozen source bytes after all computation.
    for name,hashes in source_hashes.items():
        for filename,sha in hashes.items():assert hashlib.sha256((source/name/filename).read_bytes()).hexdigest()==sha
    counts=dict(legacy_searches=len(old_names)*3,repair_searches=len(old_names)*3,
                new_screened_layout_searches=len(new_names)*3,feedback_searches=feedback_searches)
    save(args.output/'validation.json',dict(students=178,scenarios=9,per_km=5,capacity=25,duration_min=30,
        selected_schedule_recomputed=True,all_walk_caps_passed=True,source_bytes_unchanged=True,
        group_filter_rejections=sum(r['rejected'] for r in screen_receipts),
        feedback_proposals=len(feedback_log),feedback_unique_layouts=feedback_count,
        feedback_improving_proposals=sum(r.get('improves_parent',False) for r in feedback_log),
        matched_budget_legacy_and_repair=True,additional_feedback_budget_disclosed=True,
        global_optimality_proven=False,search_counts=counts,selected_audits=audits,
        elapsed_s=time.monotonic()-started))
    print('COMPLETE',json.dumps(counts),flush=True)

if __name__=='__main__':main()
