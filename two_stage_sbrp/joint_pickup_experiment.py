"""Fixed-cluster pickup rules using cluster size and mean walking distance."""
import argparse,copy,hashlib,json,time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np
from two_stage import ROOT,Problem,csv_write
from address_density_experiment import save_json
from cluster_threshold_experiment import threshold_layout,signature,transfer_plan,run_layout
from cost_time_solver import CostParameters,CostTimeProblem,canonical
from cost_time_experiment import saved_plan,audit_plan,export_plan

OLD=ROOT/'results/cluster_threshold_25'
OUT=ROOT/'results/joint_pickup_25'


def joint_layout(students,clusters,m,mean_limit):
    parts=[];selected=[]
    for j,c in enumerate(clusters):
        ids=c['students'];mean=sum(abs(students[i]['x']-c['x'])+abs(students[i]['y']-c['y']) for i in ids)/len(ids)
        keep=len(ids)>=max(2,m) and (mean_limit is None or mean<=mean_limit+1e-7)
        if keep:parts.append(copy.deepcopy(c));selected.append(j)
        else:
            parts.extend(dict(x=students[i]['x'],y=students[i]['y'],students=[i]) for i in ids)
    stops,assignment=threshold_layout(students,parts,2)
    return stops,assignment,selected


def prepare(out,design):
    jobs=[]
    for item in design['populations']:
        label=item['label'];old=OLD/label/'population.json';pop=json.loads(old.read_text());folder=out/label;folder.mkdir(exist_ok=True)
        layouts={};rules=[]
        specifications=[('rule',m,r) for m in design['counts'] for r in design['mean_limits_m']]+[('door',99,0)]
        for kind,m,r in specifications:
            stops,a,selected=joint_layout(pop['students'],pop['clusters'],m,r);key=signature(stops)
            if key not in layouts:
                name=f'L{len(layouts):02d}';layouts[key]=name;case=folder/name;case.mkdir(exist_ok=True)
                inst=dict(students=pop['students'],schools=design['schools'],school_xy=design['school_xy'],stops=stops,assignment=a,
                    capacity=25,cost_parameters=design['cost_parameters'],design=design,label=label)
                if (case/'instance.json').exists():
                    existing=json.loads((case/'instance.json').read_text());existing['design']['walking_weights']=design['walking_weights']
                    assert existing==inst
                save_json(case/'instance.json',inst);jobs.append(str(case))
            count=sum(len(pop['clusters'][j]['students']) for j in selected)
            rules.append(dict(kind=kind,m=m,mean_limit_m=r,layout=layouts[key],cluster_students=count,home_students=178-count,cluster_stops=len(selected)))
        receipt=dict(students=pop['students'],clusters=pop['clusters'],cluster_statistics=pop['cluster_statistics'],rules=rules,
            source_population_sha256=hashlib.sha256(old.read_bytes()).hexdigest())
        save_json(folder/'population.json',receipt)
    return jobs


def select(out,design,label):
    folder=out/label;pop=json.loads((folder/'population.json').read_text());names=sorted(set(r['layout'] for r in pop['rules']))
    instances={n:json.loads((folder/n/'instance.json').read_text()) for n in names}
    pools={n:json.loads((folder/n/'own_candidate_pool.json').read_text()) for n in names}
    sources=[(n,instances[n],pools[n]) for n in names]
    # Do not discard known feasible plans from the preceding threshold study.
    for old in sorted((OLD/label).glob('layout_*')):
        inst=json.loads((old/'instance.json').read_text());plan=json.loads((old/'selected/plan.json').read_text())
        assert inst['students']==pop['students'] and inst['school_xy']==design['school_xy']
        sources.append(('previous_'+old.name,inst,[dict(routes=plan['routes'])]))
    output=[];audit_rows=[]
    for target in names:
        inst=instances[target];params=CostParameters(**design['cost_parameters'])
        p=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],25,0,14);cp=CostTimeProblem(p,params)
        candidates=set();accepted=0;rejected=0
        for name,source,pool in sources:
            for candidate in pool:
                routes=canonical(candidate['routes']) if name==target else transfer_plan(candidate['routes'],source['stops'],inst['stops'],inst['assignment'])
                if routes is None:rejected+=1;continue
                assert cp.feasible(routes);candidates.add(routes);accepted+=1
        best=min(candidates,key=lambda r:(cp.score(r,design['beta'])['objective'],cp.score(r,design['beta'])['operating_cost'],cp.score(r,design['beta'])['student_generalized_min'],r))
        plan=saved_plan(cp,best,design['beta'],'own, cross-layout and previous-study feasible plans')
        metrics=export_plan(folder/target/'selected',inst,plan)
        details=[]
        for i,s in enumerate(inst['students']):
            stop=inst['stops'][inst['assignment'][i]];d=abs(s['x']-stop['x'])+abs(s['y']-stop['y'])
            details.append(d)
        metrics.update(mean_walk_m=float(np.mean(details)),max_walk_m=max(details),over500=sum(d>500+1e-7 for d in details),
            walking_students=sum(d>1e-7 for d in details),walker_mean_m=float(np.mean([d for d in details if d>1e-7])) if any(d>1e-7 for d in details) else None)
        save_json(folder/target/'shared_pool.json',[dict(routes=[list(r) for r in key]) for key in sorted(candidates)])
        save_json(folder/target/'walking_metrics.json',metrics)
        # Changing eta adds a layout-specific constant: route ranking/order is
        # unchanged at fixed beta and student-to-stop assignment.
        for eta in design['walking_weights']:
            j=metrics['operator_cost']+design['beta']*(metrics['student_ride_min']+eta*metrics['student_walk_min'])
            for rule in pop['rules']:
                if rule['layout']==target:output.append(dict(label=label,eta=eta,**rule,**metrics,weighted_objective=j))
        raw=json.loads((folder/target/'runs.json').read_text())
        audit_rows.append(dict(label=label,layout=target,raw_runs=len(raw),raw_best=min(r['objective'] for r in raw),shared_best=metrics['objective'],
            pool_size=len(candidates),accepted=accepted,rejected=rejected))
        print('SELECTED',label,target,'candidates',len(candidates),flush=True)
    save_json(folder/'all_rule_results.json',output);save_json(folder/'search_audit.json',audit_rows)
    return output


def choose_training_rule(rows,eta):
    eligible=[r for r in rows if r['label']=='original' and r['eta']==eta and r['kind']=='rule']
    # Prefer the least restrictive rule among numerically tied candidates.
    best=min(r['weighted_objective'] for r in eligible)
    tied=[r for r in eligible if abs(r['weighted_objective']-best)<=1e-6]
    return min(tied,key=lambda r:(r['m'],-(float('inf') if r['mean_limit_m'] is None else r['mean_limit_m'])))


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=OUT);ap.add_argument('--workers',type=int,default=2)
    ap.add_argument('--walking-weights',nargs='+',type=float,default=[1.,2.,3.,5.,10.]);ap.add_argument('--reweight-only',action='store_true');args=ap.parse_args()
    if not args.walking_weights or any(not np.isfinite(x) or x<0 for x in args.walking_weights):ap.error('Finite nonnegative walking weights required')
    base=json.loads((OLD/'design.json').read_text())
    design=dict(base,counts=[2,3,4,5],mean_limits_m=[100,200,300,400,500,600,None],walking_weights=sorted(set(args.walking_weights)),
        solver_seeds=[0,1,2,3,4],iterations=5000,rule='cluster iff size >= m and mean walking distance <= r; singleton at home',
        selection_rule='original only; frozen m and r on heldouts; ties within 1e-6 favor lower m and larger r',
        sensitivity='eta multiplies walking time; within each fixed layout route ranking does not depend on eta',
        source_design_sha256=hashlib.sha256((OLD/'design.json').read_bytes()).hexdigest())
    args.output.mkdir(parents=True,exist_ok=True)
    if (args.output/'design.json').exists():
        existing=json.loads((args.output/'design.json').read_text());existing['walking_weights']=design['walking_weights'];assert existing==design
    save_json(args.output/'design.json',design);start=time.monotonic()
    if args.reweight_only:
        previous=json.loads((args.output/'all_rule_results.json').read_text());basis=[r for r in previous if r['eta']==1.]
        assert len(basis)==87,'A completed eta=1 candidate selection is required'
        rows=[dict(r,eta=eta,weighted_objective=r['operator_cost']+design['beta']*(r['student_ride_min']+eta*r['student_walk_min'])) for eta in design['walking_weights'] for r in basis]
        for item in design['populations']:save_json(args.output/item['label']/'all_rule_results.json',[r for r in rows if r['label']==item['label']])
        receipt=json.loads((args.output/'run_receipt.json').read_text());jobs=[None]*receipt['unique_layouts']
    else:
        jobs=prepare(args.output,design)
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            futures=[ex.submit(run_layout,j) for j in jobs]
            for i,f in enumerate(as_completed(futures),1):f.result();print('PROGRESS',i,len(jobs),round(time.monotonic()-start,1),flush=True)
        rows=[]
        for item in design['populations']:rows.extend(select(args.output,design,item['label']))
    frozen=[];choices=[]
    for eta in design['walking_weights']:
        choice=choose_training_rule(rows,eta);choices.append(dict(eta=eta,m=choice['m'],mean_limit_m=choice['mean_limit_m']))
        for item in design['populations']:
            selected=next(r for r in rows if r['eta']==eta and r['label']==item['label'] and r['kind']=='rule' and r['m']==choice['m'] and r['mean_limit_m']==choice['mean_limit_m'])
            frozen.append(selected)
    save_json(args.output/'all_rule_results.json',rows);save_json(args.output/'frozen_rules.json',dict(choices=choices,results=frozen))
    if not args.reweight_only:save_json(args.output/'run_receipt.json',dict(unique_layouts=len(jobs),new_searches=len(jobs)*5,elapsed_s=time.monotonic()-start))
    else:save_json(args.output/'reweight_receipt.json',dict(weights=design['walking_weights'],extra_searches=0,elapsed_s=time.monotonic()-start))
    print('COMPLETE',len(jobs),'layouts',json.dumps(choices),flush=True)


if __name__=='__main__':main()
