"""Paired 25-seat density experiments with operator cost and pupil time.

Fixed original-address rectangle and school proxies. Five nested synthetic
populations, six headcounts, three objective weights and two routing seeds.
No real road network, observed demand density or empirical cost claims.
"""
from __future__ import annotations
import argparse, copy, hashlib, json, math, platform, time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np
from two_stage import ROOT, SOURCE, Problem, locate, csv_write
from factorial_experiment import door_stops
from address_density_experiment import spatial_frame, generate_pool, save_json
from cost_time_solver import CostParameters, CostTimeProblem, canonical, search
from cost_time_experiment import tag, saved_plan, audit_plan, export_plan

OUT=ROOT/'results/cost_density_25'
COUNTS=[50,100,178,300,600,900]
SPATIAL_SEEDS=[20261127,20261128,20261129,20261130,20261131]
BETAS=[.25,.5,1.]


def fleet_limit(n):
    # Retain original 14-bus upper bound for small populations, then scale.
    return max(14,2*math.ceil(n/25))


def make_instance(students, mode, design, label, spatial_seed):
    students=copy.deepcopy(students)
    started=time.monotonic()
    stops,assignment,trace=locate(students,25,0) if mode=='cluster' else (*door_stops(students),[])
    equivalent=all(len(s['students'])==1 and abs(s['x']-students[s['students'][0]]['x'])+abs(s['y']-students[s['students'][0]]['y'])<1e-8 for s in stops)
    if equivalent:stops,assignment=door_stops(students)
    parameters=dict(design['cost_parameters'],max_vehicles=fleet_limit(len(students)))
    return dict(students=students,schools=design['schools'],school_xy=design['school_xy'],
        projection=design['projection'],bounds_m=design['bounds_m'],area_km2=design['area_km2'],
        density=len(students)/design['area_km2'],capacity=25,mode=mode,label=label,
        spatial_seed=spatial_seed,cost_parameters=parameters,stops=stops,assignment=assignment,
        clustering_trace=trace,equivalent_home_layout=equivalent,
        location_seconds=time.monotonic()-started,source_sha256=design['source_sha256'],
        iterations=design['iterations'],seeds=design['solver_seeds'],betas=design['betas'])


def solve_case(task):
    out_s,label,spatial_seed,n,mode=task
    out=Path(out_s);design=json.loads((out/'design.json').read_text())
    folder=out/label/f'N{n}_{mode}';folder.mkdir(parents=True,exist_ok=True)
    population=spatial_frame()[0] if spatial_seed is None else generate_pool(max(design['counts']),spatial_seed,design['sigma_m'])
    students=copy.deepcopy(population[:n]);assert len(students)==n
    instance_path=folder/'instance.json'
    if instance_path.exists():
        inst=json.loads(instance_path.read_text())
        assert inst['students']==students and inst['iterations']==design['iterations']
        assert inst['seeds']==design['solver_seeds'] and inst['betas']==design['betas']
        assert inst['source_sha256']==design['source_sha256']
    else:
        inst=make_instance(students,mode,design,label,spatial_seed);save_json(instance_path,inst)
    parameters=CostParameters(**inst['cost_parameters'])
    base=Problem(students,inst['schools'],inst['school_xy'],inst['stops'],25,0,parameters.max_vehicles)
    problem=CostTimeProblem(base,parameters);candidates={};runs=[]
    for beta in design['betas']:
        for seed in design['solver_seeds']:
            file=folder/f'{tag(beta)}_seed{seed}.json'
            if file.exists():
                run=json.loads(file.read_text());assert run['iterations']==design['iterations'] and run['parameters']==inst['cost_parameters']
            else:
                run=search(problem,beta,seed,design['iterations']);save_json(file,run)
            plan=saved_plan(problem,canonical(run['routes']),beta)
            checked,*_=audit_plan(base,plan,inst['assignment'],parameters)
            assert abs(checked['objective']-run['final']['objective'])<1e-6
            runs.append(dict(label=label,spatial_seed=spatial_seed,mode=mode,seed=seed,**checked,
                routing_seconds=run['elapsed_s'],initial_objective=run['initial']['objective']))
            for routes in run['snapshots']:candidates.setdefault(canonical(routes),[]).append(dict(beta=beta,seed=seed))
    save_json(folder/'runs.json',runs)
    pool=[dict(routes=[list(r) for r in key],origins=origin) for key,origin in sorted(candidates.items())]
    save_json(folder/'candidate_pool.json',pool);selected=[]
    for beta in design['betas']:
        routes=min(candidates,key=lambda r:(problem.score(r,beta)['objective'],problem.score(r,beta)['operating_cost'],problem.score(r,beta)['student_generalized_min'],r))
        plan=saved_plan(problem,routes,beta,'common weight and seed pool within one population and stop layout')
        metrics=export_plan(folder/'selected'/tag(beta),inst,plan)
        selected.append(dict(label=label,spatial_seed=spatial_seed,mode=mode,area_km2=inst['area_km2'],density=inst['density'],
            fleet_upper=parameters.max_vehicles,**metrics))
    save_json(folder/'selected_summary.json',selected)
    print('CASE_DONE',label,n,mode,'stops',base.n,'candidates',len(candidates),flush=True)
    return dict(label=label,n=n,mode=mode,runs=len(runs))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=OUT)
    parser.add_argument('--counts',nargs='+',type=int,default=COUNTS)
    parser.add_argument('--spatial-seeds',nargs='+',type=int,default=SPATIAL_SEEDS)
    parser.add_argument('--solver-seeds',nargs='+',type=int,default=[0,1])
    parser.add_argument('--betas',nargs='+',type=float,default=BETAS)
    parser.add_argument('--iterations',type=int,default=5000)
    parser.add_argument('--workers',type=int,default=2)
    parser.add_argument('--sigma-m',type=float,default=200.)
    parser.add_argument('--fixed-cost',type=float,default=100.)
    parser.add_argument('--per-km',type=float,default=20.)
    parser.add_argument('--walk-weight',type=float,default=1.)
    parser.add_argument('--no-baseline',action='store_true')
    args=parser.parse_args()
    if min(args.counts)<=0 or min(args.iterations,args.workers)<=0 or args.sigma_m<0 or any(x<0 or not math.isfinite(x) for x in args.betas):parser.error('Invalid experiment parameters')
    if .5 not in args.betas:parser.error('Include beta 0.5 for the primary comparison and route plots')
    source,schools,school_xy,projection,bounds=spatial_frame()
    parameters=dict(fixed_per_bus_trip=args.fixed_cost,variable_per_km=args.per_km,walking_multiplier=args.walk_weight)
    CostParameters(**parameters)
    design=dict(source=str(SOURCE),source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),capacity=25,
        counts=sorted(set(args.counts)),spatial_seeds=args.spatial_seeds,solver_seeds=args.solver_seeds,
        betas=sorted(set(args.betas)),main_beta=.5,iterations=args.iterations,cost_parameters=parameters,
        sigma_m=args.sigma_m,bounds_m=bounds.tolist(),area_km2=float(np.prod(bounds[1]-bounds[0])/1e6),
        schools=schools,school_xy=school_xy.tolist(),projection=projection,baseline=not args.no_baseline,
        fleet_rule='max(14, 2*ceil(N/25)); same within paired modes; one route per vehicle',
        population=f'school-balanced empirical address resampling plus reflected {args.sigma_m:g}m Gaussian jitter; nested prefixes within seed; not uniform',
        objective='f*K+c*D+beta*(ride_student_min+eta*walk_student_min)',
        candidate_pool='union best snapshots across weights and routing seeds within each fixed population/layout',
        limitations=['proxy schools and Manhattan geometry','no depot or vehicle reuse','no individual ride-time upper bound',
            'fixed cluster layout chosen before routing; not continuous joint stop optimization','finite stochastic search; no global optimality'],
        python=platform.python_version(),numpy=np.__version__,workers=args.workers)
    design['expected_runs']=(len(design['counts'])*len(design['spatial_seeds'])+int(design['baseline']))*2*len(design['solver_seeds'])*len(design['betas'])
    args.output.mkdir(parents=True,exist_ok=True)
    if (args.output/'design.json').exists():assert json.loads((args.output/'design.json').read_text())==design,'Use a new output path for changed design'
    save_json(args.output/'design.json',design)
    jobs=[(str(args.output),f'spatial_{s}',s,n,m) for s in design['spatial_seeds'] for n in design['counts'] for m in ['door','cluster']]
    if design['baseline']:jobs+=[(str(args.output),'baseline',None,len(source),m) for m in ['door','cluster']]
    started=time.monotonic()
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        futures=[executor.submit(solve_case,j) for j in jobs]
        for i,f in enumerate(as_completed(futures),1):
            result=f.result();print('PROGRESS',i,'/',len(jobs),'elapsed',round(time.monotonic()-started,1),result,flush=True)
    save_json(args.output/'run_receipt.json',dict(elapsed_s=time.monotonic()-started,completed_cases=len(jobs),expected_runs=design['expected_runs']))
    print('ALL_COMPLETE',design['expected_runs'],flush=True)


if __name__=='__main__':main()
