"""Low-count and spatial-dispersion sensitivity with small exact references."""
from __future__ import annotations
import argparse,hashlib,json,platform,time
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import numpy as np
from distribution_experiment import geometry,generate_population,diagnostics,SEEDS
from address_density_experiment import spatial_frame,worker,save_json
from exact_single_bus import exact_single_bus
from two_stage import ROOT,SOURCE,Problem,verify,csv_write

OUT=ROOT/'results/dispersion_sensitivity'
COUNTS=[5,10,15,25,35,50,100,178,300]


def configurations():
    cases=[dict(key='uniform',family='uniform',sigma_m=0,name='均匀随机')]
    for family,sigmas,name in [('clustered',[100,300,900,1800],'四团'),('ribbon',[50,200,600,1800],'斜带')]:
        cases.extend(dict(key=f'{family}_s{s}',family=family,sigma_m=s,name=f'{name} σ={s}m') for s in sigmas)
    return cases


def metadata(case):
    return dict(**geometry(case['family'],case['sigma_m']),configuration=case['key'],
                canonicalize_equivalent_home_stops=True)


def run_group(task):
    case,seed,cap,counts,out_s,iterations,ants,solver_seeds=task
    pool=generate_population(case['family'],max(counts),seed,case['sigma_m']);meta=metadata(case)
    label=f"{case['key']}_{seed}"
    result=worker((label,seed,counts,cap,out_s,iterations,ants,solver_seeds,case['sigma_m']),pool_override=pool,population_metadata=meta)
    folder=Path(out_s)/f'{label}_C{cap}';rows=json.loads((folder/'runs.json').read_text())
    for r in rows:r.update(configuration=case['key'],sigma_m=case['sigma_m'])
    save_json(folder/'runs.json',rows);csv_write(folder/'runs.csv',rows)
    references=[]
    for n in counts:
        if n not in [5,10]:continue
        for mode in ['cluster','door']:
            sub=folder/f'N{n}_{mode}';inst=json.loads((sub/'instance.json').read_text())
            p=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],cap,0,inst['fleet_upper'])
            saved=sub/'exact_single_bus.json'
            exact=json.loads(saved.read_text()) if saved.exists() else exact_single_bus(p)
            checks,records,events=verify(p,exact,inst['assignment']);assert len(exact['routes'])==1
            save_json(saved,exact);csv_write(sub/'精确单车_学生时间.csv',records)
            subset=[r for r in rows if r['students']==n and r['mode']==mode]
            assert all(r['vehicles']==1 for r in subset)
            assert min(r['mean_commute_min'] for r in subset)>=checks['mean_commute_min']-1e-7
            references.append(dict(configuration=case['key'],spatial_seed=seed,capacity=cap,students=n,mode=mode,
                exact_commute_min=checks['mean_commute_min'],heuristic_mean_min=float(np.mean([r['mean_commute_min'] for r in subset])),
                heuristic_best_min=min(r['mean_commute_min'] for r in subset),
                best_gap_min=min(r['mean_commute_min'] for r in subset)-checks['mean_commute_min'],
                seconds=exact['elapsed_s'],audit_passed=True))
    save_json(folder/'exact_references.json',references)
    return dict(configuration=case['key'],**result,exact_references=len(references))


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path,default=OUT)
    ap.add_argument('--workers',type=int,default=3);ap.add_argument('--iterations',type=int,default=20);ap.add_argument('--ants',type=int,default=10)
    args=ap.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    cases=configurations();_,schools,xy,projection,bounds=spatial_frame()
    design=dict(configurations=cases,counts=COUNTS,spatial_seeds=SEEDS,solver_seeds=[0,1,2],capacities=[25,50],
        iterations=args.iterations,ants=args.ants,workers=args.workers,
        area_km2=float(np.prod(bounds[1]-bounds[0])/1e6),bounds_m=bounds.tolist(),schools=schools,school_xy=xy.tolist(),projection=projection,
        geometry={c['key']:metadata(c) for c in cases},school_proportions=[54,92,32],school_labels_independent_of_positions=True,
        source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),python=platform.python_version(),numpy=np.__version__,
        canonicalize_equivalent_home_stops=True,exact_reference_counts=[5,10],
        exact_scope='global pickup/school order for one bus and fixed selected stops, not global stop-location optimization',
        expected_runs=len(cases)*len(COUNTS)*len(SEEDS)*2*2*3,
        expected_exact_references=len(cases)*len(SEEDS)*2*2*2)
    if (args.output/'design.json').exists():assert json.loads((args.output/'design.json').read_text())==design
    save_json(args.output/'design.json',design)
    samples=args.output/'学生分布';samples.mkdir(exist_ok=True);metrics=[]
    for case in cases:
        for seed in SEEDS:
            pool=generate_population(case['family'],max(COUNTS),seed,case['sigma_m'])
            csv_write(samples/f"{case['key']}_{seed}_最大人数池.csv",pool)
            for n in COUNTS:metrics.append(dict(configuration=case['key'],空间种子=seed,学生人数=n,
                密度_人每km2=n/design['area_km2'],**diagnostics(pool[:n],bounds,schools,xy)))
    save_json(args.output/'空间形态指标.json',metrics);csv_write(args.output/'空间形态指标.csv',metrics)
    # Small cases are interleaved across scales; all use three solver seeds.
    jobs=[(case,seed,cap,COUNTS,str(args.output),args.iterations,args.ants,[0,1,2]) for seed in SEEDS for case in cases for cap in [25,50]]
    started=time.monotonic()
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        futures=[executor.submit(run_group,t) for t in jobs]
        for f in as_completed(futures):print('GROUP_DONE',json.dumps(f.result()),'elapsed_s',round(time.monotonic()-started,1),flush=True)
    print('ALL_COMPLETE',design['expected_runs'],'EXACT',design['expected_exact_references'],flush=True)


if __name__=='__main__':main()
