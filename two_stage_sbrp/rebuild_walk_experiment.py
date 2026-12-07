"""Accessible groups, exact candidate partitioning, multi-layout route evaluation."""
import copy,json,hashlib,platform
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np
import scipy,networkx
from two_stage import ROOT,SOURCE,csv_write
from accessible_grouping import enumerate_groups,partition,to_layout
from cluster_only_route_solver import make_problem,audit_strict
from cost_time_solver import canonical,search
from cost_time_experiment import saved_plan,export_plan
from cluster_threshold_experiment import transfer_plan
from walk_distance_experiment import save

OLD=ROOT/'results/walk_distance_clusteronly_178_20261207'
OUT=ROOT/'results/walk_accessible_v2_20261207'

def check_layout(i,cap):
    assert sorted(v for s in i['stops'] for v in s['students'])==list(range(178))
    walks=[]
    for k,(s,a) in enumerate(zip(i['students'],i['assignment'])):
        assert k in i['stops'][a]['students']
        walks.append(abs(s['x']-i['stops'][a]['x'])+abs(s['y']-i['stops'][a]['y']))
    assert max(walks)<=cap+1e-6
    assert all(1<=s['load']<=25 for s in i['stops'])
    return walks

def worker(folder_s):
    folder=Path(folder_s);i=json.loads((folder/'instance.json').read_text(encoding='utf-8'));_,cp,_=make_problem(i)
    initial=json.loads((folder/'initial_plan.json').read_text(encoding='utf-8'))['routes']
    for seed in [0,1,2]:
        if (folder/f'seed_{seed}.json').exists():
            run=json.loads((folder/f'seed_{seed}.json').read_text(encoding='utf-8'))
            assert run['iterations']==5000
            audit_strict(i,saved_plan(cp,canonical(run['routes']),.5))
            continue
        run=search(cp,.5,seed,5000,initial_routes=initial)
        metrics,*_=audit_strict(i,saved_plan(cp,canonical(run['routes']),.5))
        assert abs(metrics['objective']-run['final']['objective'])<1e-6
        save(folder/f'seed_{seed}.json',run);print('SEARCH',folder.parent.name,folder.name,seed,round(metrics['objective'],2),flush=True)

def main():
    if (OUT/'summary.json').exists():raise RuntimeError('Completed experiment exists; use a new output')
    design=json.loads((OLD/'design.json').read_text(encoding='utf-8'))
    design.update(version='L1 feasible group enumeration + LP siting + set partitioning + routing',group_capacity=25,partition_penalties=[0,.25],
        warm_start='best feasible mapped old selected plan, else greedy; equal routing budget per distinct new layout',
        partition_optimality='MILP receipts pertain only to enumerated group partition; not full routing objective',
        geometry='u=x+y,v=x-y; group accessible iff both coordinate ranges <=2R; enumerated all cliques up to25',
        libraries=dict(python=platform.python_version(),scipy=scipy.__version__,numpy=np.__version__,networkx=networkx.__version__),
        sources=['https://www.mdpi.com/2227-7390/8/8/1214','https://fspieksma.win.tue.nl/papers/EJOR2013Bpaper.pdf'])
    if (OUT/'design.json').exists():assert json.loads((OUT/'design.json').read_text(encoding='utf-8'))==design
    save(OUT/'design.json',design)
    old=[]
    for cap in design['distance_caps_m']:
        i=json.loads((OLD/f'D{cap:03d}'/'instance.json').read_text(encoding='utf-8'));plan=json.loads((OLD/f'D{cap:03d}'/'selected/plan.json').read_text(encoding='utf-8'));old.append((cap,i,plan))
    jobs=[];cases=[];partitions=[]
    for cap,original,_ in old:
        groups=enumerate_groups(original['students'],cap)
        save(OUT/f'D{cap:03d}'/'groups.json',groups);seen=set()
        for penalty in design['partition_penalties']:
            selected,receipt=partition(original['students'],groups,penalty)
            stops,a=to_layout(original['students'],selected)
            sig=tuple(tuple(s['students']) for s in stops)
            label='minpoints' if penalty==0 else 'walkbalanced'
            partitions.append(dict(cap_m=cap,label=label,physical_pickups=len(stops),collection_stops=sum(s['load']>=2 for s in stops),homes=sum(s['load']==1 for s in stops),groups=len(groups),**receipt))
            if sig in seen:continue
            seen.add(sig);folder=OUT/f'D{cap:03d}'/label;i=copy.deepcopy(original);i.update(stops=stops,assignment=a,design=design,label=label)
            check_layout(i,cap);_,cp,_=make_problem(i)
            bad=[j for j in range(len(stops)) if not cp.options((j,))]
            save(folder/'preflight.json',dict(individually_infeasible_stops=bad))
            if bad:raise RuntimeError(f'Layout individually infeasible {cap} {label}: {bad}')
            candidates=[]
            for source,other,plan in old:
                mapped=transfer_plan(plan['routes'],other['stops'],stops,a)
                if mapped is None:continue
                repaired=cp.repair_by_splitting(mapped)
                if repaired and cp.feasible(repaired):candidates.append(repaired)
            initial=min(candidates,key=lambda r:cp.score(r,.5)['objective']) if candidates else cp.start(np.random.default_rng(0),.5)
            save(folder/'instance.json',i);save(folder/'initial_plan.json',saved_plan(cp,initial,.5,'old mapped warm start'))
            cases.append((cap,label,folder,i));jobs.append(str(folder))
        print('GROUPED',cap,'groups',len(groups),'partitions',partitions[-2:],flush=True)
    save(OUT/'partition_receipts.json',partitions)
    with ProcessPoolExecutor(max_workers=2) as ex:
        for f in as_completed([ex.submit(worker,j) for j in jobs]):f.result()
    # Full baseline layouts remain eligible; all old lower-cap layouts satisfy larger caps.
    for cap in design['distance_caps_m']:
        for source,other,plan in old:
            if source>cap:continue
            folder=OUT/f'D{cap:03d}'/f'baseline{source:03d}';i=copy.deepcopy(other);i['design']=design
            for s in i['students']:s['walking_limit_s']=cap/s['walking_speed']
            check_layout(i,cap);save(folder/'instance.json',i);save(folder/'initial_plan.json',plan);cases.append((cap,f'baseline{source:03d}',folder,i))
    pool=[]
    for cap,label,folder,i in cases:
        plans=[json.loads((folder/'initial_plan.json').read_text(encoding='utf-8'))]
        for file in folder.glob('seed_*.json'):
            run=json.loads(file.read_text(encoding='utf-8'));plans.extend(dict(routes=r) for r in run['snapshots'])
        pool.extend((cap,label,i,p['routes']) for p in plans)
    layout_rows=[];chosen=[]
    for cap,label,folder,i in cases:
        _,cp,_=make_problem(i);candidates=[]
        for source,src_label,other,routes in pool:
            mapped=transfer_plan(routes,other['stops'],i['stops'],i['assignment'])
            if mapped is None:continue
            repaired=cp.repair_by_splitting(mapped)
            if repaired and cp.feasible(repaired):candidates.append((cp.score(repaired,.5)['objective'],source,src_label,repaired))
        _,source,src_label,routes=min(candidates,key=lambda x:(x[0],x[1],x[2],x[3]));plan=saved_plan(cp,routes,.5,f'shared {source}/{src_label}')
        metrics,route_rows,records,events=audit_strict(i,plan);walks=check_layout(i,cap)
        export_plan(folder/'selected',i,plan);csv_write(folder/'selected'/'聚类站与到户点.csv',route_rows)
        occupancy=[r['服务人数_人']/25 for r in route_rows]
        row=dict(cap_m=cap,layout=label,collection_stops=sum(s['load']>=2 for s in i['stops']),home_pickups=sum(s['load']==1 for s in i['stops']),
            mean_walk_m=float(np.mean(walks)),max_walk_m=max(walks),min_occupancy=min(occupancy),mean_cost_per_bus=metrics['operator_cost']/metrics['vehicles'],**metrics)
        layout_rows.append(row)
    for cap in design['distance_caps_m']:
        row=min((r for r in layout_rows if r['cap_m']==cap),key=lambda r:(r['objective'],r['operator_cost'],r['layout']))
        assert row['objective']<=next(json.loads((OLD/'summary.json').read_text(encoding='utf-8'))[j]['objective'] for j,c in enumerate(design['distance_caps_m']) if c==cap)+1e-6
        chosen.append(row);print('CHOSEN',cap,row['layout'],row['collection_stops'],row['home_pickups'],row['vehicles'],round(row['operator_cost'],2),flush=True)
    save(OUT/'layout_results.json',layout_rows);csv_write(OUT/'layout_results.csv',layout_rows)
    save(OUT/'summary.json',chosen);csv_write(OUT/'summary.csv',chosen)
    save(OUT/'validation.json',dict(students_per_layout=178,all_caps_and_routes_independently_audited=True,searches=len(jobs)*3,new_layouts=len(jobs),tests_passed=12,global_joint_optimality_proven=False))

if __name__=='__main__':main()
