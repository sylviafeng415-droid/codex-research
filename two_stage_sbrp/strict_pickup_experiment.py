"""Joint local pickup rules with hard 10km/30min/3-pickup route limits."""
import argparse,copy,json,time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
from dataclasses import asdict
from two_stage import ROOT,Problem
from address_density_experiment import save_json
from cost_time_solver import CostParameters,canonical,search
from cost_time_experiment import saved_plan,audit_plan,export_plan
from strict_route_solver import StrictProblem,RouteLimits
from joint_pickup_experiment import prepare,choose_training_rule
from cluster_threshold_experiment import transfer_plan

PREVIOUS=ROOT/'results/joint_pickup_25'
OUT=ROOT/'results/strict_pickup_25'


def make_problem(inst):
    params=CostParameters(**inst['cost_parameters'])
    base=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],25,0,params.max_vehicles)
    return base,StrictProblem(base,params,RouteLimits(**inst['design']['route_limits'])),params


def audit_strict(inst,result):
    base,cp,params=make_problem(inst);assert cp.feasible(canonical(result['routes']))
    summary,routes,students,events=audit_plan(base,result,inst['assignment'],params)
    limits=RouteLimits(**inst['design']['route_limits'])
    for r in routes:
        assert r['上车站数']<=limits.pickup_stops
        assert r['行驶距离_km']<=limits.distance_km+1e-7
        assert r['线路总时间_min']<=limits.duration_min+1e-7
    summary.update(max_route_km=max(r['行驶距离_km'] for r in routes),max_route_min=max(r['线路总时间_min'] for r in routes),
        max_pickup_stops=max(r['上车站数'] for r in routes),pickup_count_lower_bound=(base.n+limits.pickup_stops-1)//limits.pickup_stops)
    return summary,routes,students,events


def worker(folder_s):
    folder=Path(folder_s);inst=json.loads((folder/'instance.json').read_text());design=inst['design'];base,cp,params=make_problem(inst)
    single_bad=[j for j in range(base.n) if not cp.options((j,))]
    if single_bad:raise ValueError(f'{folder}: individually infeasible stops {single_bad}; no pupils removed')
    candidates={};runs=[]
    for seed in design['solver_seeds']:
        file=folder/f'seed_{seed}.json'
        if file.exists():run=json.loads(file.read_text());assert run['iterations']==design['iterations'] and run['parameters']==inst['cost_parameters']
        else:run=search(cp,design['beta'],seed,design['iterations']);save_json(file,run)
        result=saved_plan(cp,canonical(run['routes']),design['beta']);checked,*_=audit_strict(inst,result)
        assert abs(checked['objective']-run['final']['objective'])<1e-6;runs.append(dict(seed=seed,**checked))
        for routes in run['snapshots']:candidates.setdefault(canonical(routes),[]).append(seed)
    save_json(folder/'runs.json',runs)
    save_json(folder/'own_candidate_pool.json',[dict(routes=[list(r) for r in key],seeds=sorted(set(seeds))) for key,seeds in sorted(candidates.items())])
    print('DONE',folder.parent.name,folder.name,'Nstops',base.n,'runs',len(runs),flush=True)


def select_population(out,design,label):
    folder=out/label;pop=json.loads((folder/'population.json').read_text());names=sorted(set(r['layout'] for r in pop['rules']))
    inst={n:json.loads((folder/n/'instance.json').read_text()) for n in names}
    sources=[(n,inst[n],json.loads((folder/n/'own_candidate_pool.json').read_text())) for n in names]
    for case in sorted((PREVIOUS/label).glob('L*')):
        old=json.loads((case/'instance.json').read_text());plan=json.loads((case/'selected/plan.json').read_text())
        assert old['students']==pop['students'] and old['school_xy']==design['school_xy']
        sources.append(('previous_'+case.name,old,[dict(routes=plan['routes'])]))
    output=[];receipts=[]
    for name in names:
        i=inst[name];base,cp,params=make_problem(i);candidates=set();rejected=0
        for source,other,pool in sources:
            for entry in pool:
                mapped=canonical(entry['routes']) if source==name else transfer_plan(entry['routes'],other['stops'],i['stops'],i['assignment'])
                if mapped is None:rejected+=1;continue
                repaired=cp.repair_by_splitting(mapped)
                if repaired is None:rejected+=1;continue
                assert cp.feasible(repaired);candidates.add(repaired)
        best=min(candidates,key=lambda r:(cp.score(r,design['beta'])['objective'],cp.score(r,design['beta'])['operating_cost'],cp.score(r,design['beta'])['student_generalized_min'],r))
        result=saved_plan(cp,best,design['beta'],'strict own/cross-layout/previous-plan split-repair candidates')
        metrics,route_rows,record,events=audit_strict(i,result);export_plan(folder/name/'selected',i,result)
        d=[abs(s['x']-i['stops'][i['assignment'][j]]['x'])+abs(s['y']-i['stops'][i['assignment'][j]]['y']) for j,s in enumerate(i['students'])]
        metrics.update(mean_walk_m=sum(d)/len(d),max_walk_m=max(d),over500=sum(x>500+1e-7 for x in d))
        save_json(folder/name/'selected/strict_metrics.json',metrics)
        save_json(folder/name/'shared_pool.json',[dict(routes=[list(r) for r in key]) for key in sorted(candidates)])
        for eta in design['walking_weights']:
            objective=metrics['operator_cost']+design['beta']*(metrics['student_ride_min']+eta*metrics['student_walk_min'])
            for rule in pop['rules']:
                if rule['layout']==name:output.append(dict(label=label,eta=eta,**rule,**metrics,weighted_objective=objective))
        receipts.append(dict(layout=name,pool=len(candidates),rejected=rejected,vehicles=metrics['vehicles'],max_km=metrics['max_route_km']))
        print('SELECTED',label,name,'pool',len(candidates),'K',metrics['vehicles'],flush=True)
    save_json(folder/'all_rule_results.json',output);save_json(folder/'sharing_receipt.json',receipts)
    return output


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=OUT);ap.add_argument('--workers',type=int,default=2);ap.add_argument('--iterations',type=int,default=5000);args=ap.parse_args()
    design=json.loads((PREVIOUS/'design.json').read_text());design=copy.deepcopy(design)
    design.update(cost_parameters=dict(design['cost_parameters'],max_vehicles=178),walking_weights=[1.,5.],iterations=args.iterations,
        route_limits=asdict(RouteLimits()),fleet_rule='upper 178, one simultaneous morning route per vehicle; actual count optimized; prior upper 14 infeasible',
        stop_count_definition='at most 3 pickup stops; all school visits counted separately, as explicitly confirmed by user',
        route_time_definition='first pickup arrival to final school drop-off completion, driving plus pickup/drop service, no depot legs',
        route_constraints='hard distance <=10km, duration <=30min, pickup stops <=3; no penalty relaxation or excluded pupils',
        walking_reweighting='eta=1 and5 share route pool; fixed-layout walking is constant')
    args.output.mkdir(parents=True,exist_ok=True)
    if (args.output/'design.json').exists():assert json.loads((args.output/'design.json').read_text())==design
    save_json(args.output/'design.json',design);jobs=prepare(args.output,design)
    # Audit all layouts before the full search. A failed layout is reported, never silently removed.
    feasibility=[]
    for folder_s in jobs:
        folder=Path(folder_s);i=json.loads((folder/'instance.json').read_text());p,cp,params=make_problem(i)
        bad=[j for j in range(p.n) if not cp.options((j,))]
        feasibility.append(dict(label=i['label'],layout=folder.name,students=len(p.students),stops=p.n,pickup_count_lower_bound=(p.n+2)//3,infeasible_single_stops=bad))
    save_json(args.output/'feasibility.json',feasibility)
    assert all(not r['infeasible_single_stops'] for r in feasibility),'Individually infeasible stop found; see feasibility.json'
    start=time.monotonic()
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futures=[ex.submit(worker,j) for j in jobs]
        for k,f in enumerate(as_completed(futures),1):f.result();print('PROGRESS',k,'/',len(jobs),'elapsed',round(time.monotonic()-start,1),flush=True)
    rows=[]
    for item in design['populations']:rows.extend(select_population(args.output,design,item['label']))
    choices=[];frozen=[]
    for eta in design['walking_weights']:
        selected=choose_training_rule(rows,eta);choices.append(dict(eta=eta,m=selected['m'],mean_limit_m=selected['mean_limit_m']))
        for item in design['populations']:
            frozen.append(next(r for r in rows if r['eta']==eta and r['label']==item['label'] and r['kind']=='rule' and r['m']==selected['m'] and r['mean_limit_m']==selected['mean_limit_m']))
    save_json(args.output/'all_rule_results.json',rows);save_json(args.output/'frozen_rules.json',dict(choices=choices,results=frozen))
    save_json(args.output/'run_receipt.json',dict(layouts=len(jobs),new_searches=len(jobs)*len(design['solver_seeds']),elapsed_s=time.monotonic()-start))
    print('COMPLETE',json.dumps(choices),flush=True)


if __name__=='__main__':main()
