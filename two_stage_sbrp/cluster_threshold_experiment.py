"""A small fixed-population experiment on cluster-size pickup thresholds.

Original 178 synthetic addresses select the threshold. Two 178-pupil empirical
resamples test that rule without reselecting it. Original clusters stay fixed
within each population. Routing candidates are reused across compatible layouts.
"""
from __future__ import annotations
import argparse,copy,hashlib,json,time,platform
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np
from two_stage import ROOT,SOURCE,Problem,locate,csv_write
from address_density_experiment import spatial_frame,generate_pool,save_json
from cost_time_solver import CostParameters,CostTimeProblem,canonical,search
from cost_time_experiment import saved_plan,audit_plan,export_plan

OUT=ROOT/'results/cluster_threshold_25'


def signature(stops):
    return tuple((tuple(s['students']),s['x'],s['y']) for s in stops)


def threshold_layout(students,clusters,threshold):
    """Keep a multi-pupil cluster iff its size reaches the threshold.

    Every other pupil is picked up at home. Singleton clusters are represented
    by the same home node at every threshold; all nodes use a stable ordering.
    """
    if threshold<1:raise ValueError('Positive threshold required')
    assert sorted(i for c in clusters for i in c['students'])==list(range(len(students)))
    parts=[]
    for j,c in enumerate(clusters):
        ids=sorted(c['students'])
        if len(ids)>1 and len(ids)>=threshold:
            parts.append((ids,float(c['x']),float(c['y']),j,'cluster'))
        else:
            for i in ids:parts.append(([i],students[i]['x'],students[i]['y'],j,'home'))
    parts.sort(key=lambda a:min(a[0]));stops=[];assignment=[None]*len(students)
    for node,(ids,x,y,origin,mode) in enumerate(parts):
        walking=sum((abs(students[i]['x']-x)+abs(students[i]['y']-y))/students[i]['walking_speed'] for i in ids)
        stops.append(dict(id=node,x=x,y=y,students=ids,load=len(ids),wheelchair=0,fixed=False,
            walk_sum_s=walking,source_cluster=origin,pickup_mode=mode))
        for i in ids:assignment[i]=node
    return stops,assignment


def transfer_plan(routes,source_stops,target_stops,target_assignment):
    """Map an existing plan without splitting a target stop across vehicles.

    Expansion to home pickups follows pupil index within the source stop.
    Merging uses first occurrence in the source route. A target group spanning
    multiple source vehicles is incompatible and is not transferred.
    """
    owner={i:v for v,route in enumerate(routes) for j in route for i in source_stops[j]['students']}
    for stop in target_stops:
        if len({owner[i] for i in stop['students']})!=1:return None
    result=[]
    for route in routes:
        seen=set();new=[]
        for j in route:
            for i in sorted(source_stops[j]['students']):
                node=target_assignment[i]
                if node not in seen:seen.add(node);new.append(node)
        if new:result.append(new)
    result=canonical(result)
    assert sorted(j for r in result for j in r)==list(range(len(target_stops)))
    return result


def prepare_population(out,label,spatial_seed,design):
    source,_,_,_,_=spatial_frame()
    students=source if spatial_seed is None else generate_pool(len(source),spatial_seed,design['sigma_m'])
    folder=out/label;folder.mkdir(parents=True,exist_ok=True)
    population_file=folder/'population.json'
    if population_file.exists():
        pop=json.loads(population_file.read_text());assert pop['students']==students and pop['design']==design
        return pop
    clusters,assignment,trace=locate(students,25,0)
    layouts={};thresholds=[]
    for m in design['thresholds']:
        stops,a=threshold_layout(students,clusters,m);key=signature(stops)
        if key not in layouts:
            layout=f'layout_m{m:02d}';layouts[key]=layout
            inst=dict(students=students,schools=design['schools'],school_xy=design['school_xy'],projection=design['projection'],
                stops=stops,assignment=a,capacity=25,cost_parameters=design['cost_parameters'],
                label=label,spatial_seed=spatial_seed,representative_threshold=m,
                design=design,source_sha256=design['source_sha256'])
            (folder/layout).mkdir(exist_ok=True);save_json(folder/layout/'instance.json',inst)
        group_count=sum(len(c['students'])>=max(2,m) for c in clusters)
        pupil_count=sum(len(c['students']) for c in clusters if len(c['students'])>=max(2,m))
        thresholds.append(dict(threshold=m,layout=layouts[key],cluster_stops=group_count,cluster_students=pupil_count,home_students=len(students)-pupil_count,stops=len(stops)))
    cluster_rows=[]
    for j,c in enumerate(clusters):
        walk=[(abs(students[i]['x']-c['x'])+abs(students[i]['y']-c['y']))/students[i]['walking_speed']/60 for i in c['students']]
        dist=[abs(students[i]['x']-c['x'])+abs(students[i]['y']-c['y']) for i in c['students']]
        cluster_rows.append(dict(簇编号=f'C{j+1:02d}',服务人数=len(c['students']),平均步行_m=float(np.mean(dist)),最长步行_m=max(dist),
            平均步行_min=float(np.mean(walk)),最长步行_min=max(walk),x=c['x'],y=c['y'],学生索引=' '.join(map(str,c['students']))))
    pop=dict(label=label,spatial_seed=spatial_seed,students=students,clusters=clusters,cluster_assignment=assignment,
        clustering_trace=trace,thresholds=thresholds,cluster_statistics=cluster_rows,design=design)
    save_json(population_file,pop);csv_write(folder/'固定候选簇.csv',cluster_rows)
    return pop


def run_layout(task):
    folder=Path(task);inst=json.loads((folder/'instance.json').read_text());design=inst['design']
    params=CostParameters(**inst['cost_parameters']);p=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],25,0,params.max_vehicles)
    cp=CostTimeProblem(p,params);candidates={};runs=[]
    for seed in design['solver_seeds']:
        file=folder/f'seed_{seed}.json'
        if file.exists():run=json.loads(file.read_text());assert run['iterations']==design['iterations'] and run['parameters']==inst['cost_parameters']
        else:run=search(cp,design['beta'],seed,design['iterations']);save_json(file,run)
        plan=saved_plan(cp,canonical(run['routes']),design['beta']);summary,*_=audit_plan(p,plan,inst['assignment'],params)
        assert abs(summary['objective']-run['final']['objective'])<1e-6
        runs.append(dict(seed=seed,**summary))
        for r in run['snapshots']:candidates.setdefault(canonical(r),[]).append(seed)
    save_json(folder/'runs.json',runs)
    save_json(folder/'own_candidate_pool.json',[dict(routes=[list(r) for r in routes],seeds=sorted(set(seeds))) for routes,seeds in sorted(candidates.items())])
    print('LAYOUT_DONE',folder.parent.name,folder.name,'stops',p.n,'runs',len(runs),'candidates',len(candidates),flush=True)
    return len(runs)


def select_population(out,label):
    folder=out/label;pop=json.loads((folder/'population.json').read_text());design=pop['design']
    names=sorted(set(r['layout'] for r in pop['thresholds']))
    instances={n:json.loads((folder/n/'instance.json').read_text()) for n in names}
    pools={n:json.loads((folder/n/'own_candidate_pool.json').read_text()) for n in names};receipts=[];selected={}
    for target in names:
        inst=instances[target];params=CostParameters(**inst['cost_parameters'])
        base=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],25,0,params.max_vehicles);cp=CostTimeProblem(base,params)
        candidates={};accepted=0;rejected=0
        for source in names:
            for candidate in pools[source]:
                routes=canonical(candidate['routes']) if source==target else transfer_plan(candidate['routes'],instances[source]['stops'],inst['stops'],inst['assignment'])
                if routes is None:rejected+=1;continue
                assert cp.feasible(routes);accepted+=1
                candidates.setdefault(routes,[]).append(dict(source_layout=source,seeds=candidate['seeds']))
        save_json(folder/target/'shared_candidate_pool.json',[dict(routes=[list(r) for r in key],origins=origin) for key,origin in sorted(candidates.items())])
        best=min(candidates,key=lambda r:(cp.score(r,design['beta'])['objective'],cp.score(r,design['beta'])['operating_cost'],cp.score(r,design['beta'])['student_generalized_min'],r))
        plan=saved_plan(cp,best,design['beta'],'own and compatible cross-threshold snapshots; freshly rescored')
        summary=export_plan(folder/target/'selected',inst,plan)
        summary.update(label=label,layout=target,spatial_seed=pop['spatial_seed']);selected[target]=summary
        own_best=min(cp.score(canonical(c['routes']),design['beta'])['objective'] for c in pools[target])
        assert summary['objective']<=own_best+1e-6
        receipts.append(dict(target_layout=target,own_candidates=len(pools[target]),shared_candidates=len(candidates),accepted_transfers_including_own=accepted,rejected_incompatible=rejected,own_best_objective=own_best,shared_best_objective=summary['objective']))
    rows=[dict(t,**selected[t['layout']]) for t in pop['thresholds']]
    save_json(folder/'threshold_results.json',rows);csv_write(folder/'threshold_results.csv',rows);save_json(folder/'sharing_receipt.json',receipts)
    return rows


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path,default=OUT)
    ap.add_argument('--iterations',type=int,default=5000);ap.add_argument('--workers',type=int,default=2)
    ap.add_argument('--solver-seeds',nargs='+',type=int,default=[0,1,2,3,4]);ap.add_argument('--beta',type=float,default=.5)
    ap.add_argument('--fixed-cost',type=float,default=100.);ap.add_argument('--per-km',type=float,default=20.)
    args=ap.parse_args()
    if min(args.iterations,args.workers)<=0 or args.beta<0 or not np.isfinite(args.beta):ap.error('Invalid search parameters')
    source,schools,school_xy,projection,bounds=spatial_frame()
    params=dict(fixed_per_bus_trip=args.fixed_cost,variable_per_km=args.per_km,walking_multiplier=1.,max_vehicles=14);CostParameters(**params)
    design=dict(source=str(SOURCE),source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),students=len(source),capacity=25,
        schools=schools,school_xy=school_xy.tolist(),projection=projection,bounds_m=bounds.tolist(),area_km2=float(np.prod(bounds[1]-bounds[0])/1e6),
        thresholds=list(range(1,12)),populations=[dict(label='original',spatial_seed=None,role='threshold_selection'),
            dict(label='validation_20261202',spatial_seed=20261202,role='heldout'),dict(label='validation_20261203',spatial_seed=20261203,role='heldout')],
        sigma_m=200.,beta=args.beta,cost_parameters=params,solver_seeds=sorted(set(args.solver_seeds)),iterations=args.iterations,
        cluster_seed=0,selection_rule='minimum full-plan objective on original; lowest threshold breaks exact ties; frozen on validation',
        cluster_rule='fixed original candidate clusters per population; cluster of size >= m uses its center; others at homes; singleton always home',
        candidate_sharing='map all own best snapshots into every compatible target layout; target group must stay on one source vehicle; rescore school order',
        limitations=['school proxies; planar Manhattan distance; no real streets or depot legs','all ordinary pupils; one morning route per vehicle',
            'candidate clusters depend on 25-seat and walking limits; observed maximum not population density','no individual ride-time hard constraint',
            'two synthetic validation populations are an initial check, not external validation','finite stochastic search, no global optimality'],
        python=platform.python_version(),numpy=np.__version__)
    args.output.mkdir(parents=True,exist_ok=True)
    if (args.output/'design.json').exists():assert json.loads((args.output/'design.json').read_text())==design,'Use a new output path for changed parameters'
    save_json(args.output/'design.json',design);tasks=[];started=time.monotonic()
    for item in design['populations']:
        pop=prepare_population(args.output,item['label'],item['spatial_seed'],design)
        tasks.extend(str(args.output/item['label']/n) for n in sorted(set(r['layout'] for r in pop['thresholds'])))
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        futures=[executor.submit(run_layout,t) for t in tasks]
        for i,f in enumerate(as_completed(futures),1):f.result();print('PROGRESS',i,'/',len(tasks),'elapsed_s',round(time.monotonic()-started,1),flush=True)
    all_rows=[]
    for item in design['populations']:all_rows.extend(select_population(args.output,item['label']))
    training=[r for r in all_rows if r['label']=='original']
    chosen=min(training,key=lambda r:(r['objective'],r['threshold']))
    frozen=[dict(r,role=item['role']) for item in design['populations'] for r in all_rows if r['label']==item['label'] and r['threshold']==chosen['threshold']]
    save_json(args.output/'frozen_threshold.json',dict(threshold=chosen['threshold'],selected_on='original',results=frozen))
    save_json(args.output/'all_threshold_results.json',all_rows)
    save_json(args.output/'run_receipt.json',dict(unique_layouts=len(tasks),independent_searches=len(tasks)*len(design['solver_seeds']),elapsed_s=time.monotonic()-started))
    print('ALL_COMPLETE','threshold',chosen['threshold'],'layouts',len(tasks),'runs',len(tasks)*len(design['solver_seeds']),flush=True)


if __name__=='__main__':main()
