"""Coordinate-proxy experiments anchored to the repository's synthetic addresses.

No road geometry or observed school coordinates are used. The original 178
pupils form a separate baseline; generated populations are school-conditional
empirical resamples plus a bounded Gaussian displacement.
"""
from __future__ import annotations
import argparse, copy, hashlib, json, platform, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import numpy as np
import two_stage as core
from two_stage import ROOT, SOURCE, Problem, read_students, student_scenario, locate, optimize, verify, csv_write
from factorial_experiment import vector_construct, door_stops

DEFAULT_OUT = ROOT / 'results/address_density'
COUNTS = [50, 100, 178, 300, 600, 900, 1200, 1800]
SPATIAL_SEEDS = [20261127, 20261128, 20261129, 20261130, 20261131]


def spatial_frame():
    source, schools, school_xy, projection = read_students()
    source = student_scenario(source, 'all-general')
    points = np.array([[s['x'], s['y']] for s in source])
    bounds = np.array([points.min(axis=0) - 250, points.max(axis=0) + 250])
    return source, schools, school_xy, projection, bounds


def reflect_to_rectangle(points, bounds):
    """Reflect Gaussian tails, keeping a fixed rectangle without edge clipping."""
    low, high = bounds
    width = high - low
    offset = np.mod(points - low, 2 * width)
    return low + np.where(offset <= width, offset, 2 * width - offset)


def generate_pool(max_n, seed, sigma_m=200):
    source, schools, _, _, bounds = spatial_frame()
    groups = [[s for s in source if s['school'] == school] for school in schools]
    proportions = np.array([len(g) for g in groups]) / len(source)
    rng = np.random.default_rng(seed)
    assigned = np.zeros(len(schools), dtype=int)
    pool = []
    for i in range(max_n):
        # Balanced prefixes: school proportions stay within one pupil of target.
        tag = int(np.argmax((i + 1) * proportions - assigned))
        assigned[tag] += 1
        anchor = groups[tag][int(rng.integers(len(groups[tag])))]
        point = reflect_to_rectangle(np.array([anchor['x'], anchor['y']]) + rng.normal(0, sigma_m, 2), bounds)
        pool.append(dict(id=i + 1, school=schools[tag], fixed=False, wheelchair=0,
                         x=float(point[0]), y=float(point[1]), walking_speed=anchor['walking_speed'],
                         walking_limit_s=600, source_anchor_student_id=anchor['id'],
                         generated=True))
    return pool


def save_json(path, data):
    # Atomic snapshots allow progress readers and interruption-safe resumption.
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    temporary.replace(path)


def route_table(p, result, records):
    rows = []
    for v, (route, order) in enumerate(zip(result['routes'], result['school_orders'])):
        e = p.evaluate_route(route, order)
        served = [r for r in records if r['vehicle'] == v]
        pickup = sum(19 + 2.6 * p.load[j] for j in route) / 60
        school_demand = p.attract[route].sum(axis=0)
        drop = sum(29 + 1.9 * school_demand[s] for s in order) / 60
        driving = e['distance_m'] / (30 / 3.6) / 60
        assert abs(driving + pickup + drop - e['duration_s'] / 60) < 1e-7
        rows.append(dict(线路=f'V{v+1:02d}',服务人数_人=len(served),容量_人=p.capacity,
                         载客率=len(served)/p.capacity,上车站点数=len(route),学校数=len(order),
                         行驶距离_km=e['distance_m']/1000,纯行驶时间_min=driving,
                         上客服务_min=float(pickup),下客服务_min=float(drop),线路总时间_min=e['duration_s']/60,
                         平均步行_min=float(np.mean([r['walking_s'] for r in served]))/60,
                         平均乘车含服务_min=float(np.mean([r['ride_and_service_s'] for r in served]))/60,
                         最长乘车含服务_min=max(r['ride_and_service_s'] for r in served)/60,
                         平均通勤_min=float(np.mean([r['commute_s'] for r in served]))/60,
                         上车顺序=' → '.join(f'P{j}' for j in route),
                         学校顺序=' → '.join(p.schools[s] for s in order),
                         **{f'学校{s}人数':int(school_demand[i]) for i,s in enumerate(p.schools)}))
    return rows


def worker(task, pool_override=None, population_metadata=None):
    label, spatial_seed, counts, capacity, out_s, iterations, ants, solver_seeds, sigma = task
    out = Path(out_s) / f'{label}_C{capacity}'
    out.mkdir(parents=True, exist_ok=True)
    source, schools, school_xy, projection, bounds = spatial_frame()
    pool = pool_override if pool_override is not None else (source if spatial_seed is None else generate_pool(max(counts), spatial_seed, sigma))
    population_metadata = population_metadata or {}
    area = float(np.prod(bounds[1] - bounds[0]) / 1e6)
    core.construct = vector_construct
    rows = []
    for n in counts:
        students = copy.deepcopy(pool[:n])
        assert len(students) == n
        for mode in ['cluster', 'door']:
            folder = out / f'N{n}_{mode}'
            folder.mkdir(exist_ok=True)
            instance_path = folder/'instance.json'
            if instance_path.exists():
                inst = json.loads(instance_path.read_text())
                assert inst['capacity']==capacity and inst['spatial_seed']==spatial_seed
                assert inst['iterations']==iterations and inst['ants']==ants
                assert inst['source_sha256']==hashlib.sha256(SOURCE.read_bytes()).hexdigest()
                assert inst['sigma_m']==sigma and inst['projection']==projection
                assert inst.get('population_metadata',{})==population_metadata
                assert [(s['id'],s['x'],s['y'],s['school']) for s in inst['students']]==[(s['id'],s['x'],s['y'],s['school']) for s in students]
                stops, assignment = inst['stops'], inst['assignment']
            else:
                start = time.monotonic()
                stops, assignment, trace = locate(students, capacity, 0) if mode=='cluster' else (*door_stops(students), [])
                canonicalized=False
                if mode=='cluster' and population_metadata.get('canonicalize_equivalent_home_stops'):
                    if all(len(stop['students'])==1 and abs(stop['x']-students[stop['students'][0]]['x'])+abs(stop['y']-students[stop['students'][0]]['y'])<1e-9 for stop in stops):
                        # Equivalent home-stop layouts must not differ only by
                        # arbitrary node numbering in a stochastic search.
                        stops,assignment=door_stops(students);canonicalized=True
                inst = dict(students=students, schools=schools, school_xy=school_xy.tolist(), projection=projection,
                            bounds_m=bounds.tolist(),area_km2=area,nominal_students=n,density=n/area,
                            capacity=capacity,fleet_upper=len(pool),spatial_seed=spatial_seed,label=label,
                            mode=mode,stops=stops,assignment=assignment,clustering_trace=trace,
                            location_seconds=time.monotonic()-start,iterations=iterations,ants=ants,sigma_m=sigma,
                            source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                            canonicalized_equivalent_home_stops=canonicalized,
                            assumptions=dict(distance='local planar Manhattan proxy; no street network',
                              school_positions='school-conditional coordinate medians of original 178; not actual campuses',
                              eligibility='all sampled pupils retained; no exclusion based on proxy school proximity',
                              wheelchair_students=0,bus_speed_kmh=30,walking_limit_s=600,
                              max_ride_minutes=None,depot_legs=False,
                              population='original synthetic addresses' if spatial_seed is None else 'school-conditional address resample + reflected Gaussian jitter',
                              walking_speeds_m_s=core.SPEED))
                if population_metadata:
                    inst['population_metadata']=population_metadata
                    inst['assumptions']['population']=population_metadata['description']
                if mode=='door':
                    for s in inst['students']:s['walking_limit_s']=0
                save_json(instance_path, inst)
            p = Problem(inst['students'], schools, school_xy, stops, capacity, 0, len(pool))
            for seed in solver_seeds:
                result_path = folder/f'seed_{seed}.json'
                if result_path.exists():
                    result=json.loads(result_path.read_text())
                    assert result['iterations']==iterations and result['ants']==ants
                else:
                    result=optimize(p,seed,iterations,ants)
                    save_json(result_path,result)
                checks, records, events = verify(p,result,assignment)
                if mode=='door':assert all(r['walking_s']==0 for r in records)
                details=route_table(p,result,records)
                csv_write(folder/f'seed_{seed}_线路参数.csv',details)
                csv_write(folder/f'seed_{seed}_学生明细.csv',records)
                csv_write(folder/f'seed_{seed}_逐站明细.csv',events)
                rows.append(dict(label=label,spatial_seed=spatial_seed,students=n,area_km2=area,density=n/area,
                    capacity=capacity,mode=mode,solver_seed=seed,stops=p.n,vehicles=len(details),
                    mean_walk_min=sum(r['walking_s'] for r in records)/n/60,
                    mean_ride_min=sum(r['ride_and_service_s'] for r in records)/n/60,
                    mean_commute_min=checks['mean_commute_min'],max_ride_min=checks['max_individual_ride_min'],
                    max_walk_min=checks['max_GE_walk_min'],total_commute_student_min=checks['total_commute_student_min'],
                    fleet_distance_km=sum(r['行驶距离_km'] for r in details),
                    fleet_driving_min=sum(r['纯行驶时间_min'] for r in details),
                    fleet_route_min=sum(r['线路总时间_min'] for r in details),
                    location_seconds=inst['location_seconds'],routing_seconds=result['elapsed_s'],audit_passed=True,
                    **({'distribution_family':population_metadata['family']} if population_metadata else {})))
                save_json(out/'runs.json',rows)
                csv_write(out/'runs.csv',rows)
            print(f'CASE_DONE {label} C{capacity} N{n} {mode}',flush=True)
    return dict(label=label,capacity=capacity,runs=len(rows))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output',type=Path,default=DEFAULT_OUT)
    ap.add_argument('--counts',nargs='+',type=int,default=COUNTS)
    ap.add_argument('--spatial-seeds',nargs='+',type=int,default=SPATIAL_SEEDS)
    ap.add_argument('--solver-seeds',nargs='+',type=int,default=[0,1,2])
    ap.add_argument('--iterations',type=int,default=20)
    ap.add_argument('--ants',type=int,default=10)
    ap.add_argument('--sigma-m',type=float,default=200)
    ap.add_argument('--workers',type=int,default=2)
    args=ap.parse_args()
    if min(args.counts+args.solver_seeds)<0 or min(args.counts)<=0 or min(args.iterations,args.ants,args.workers)<=0 or args.sigma_m<0:
        ap.error('Invalid count, seed, or compute budget')
    counts=sorted(set(args.counts));args.output.mkdir(parents=True,exist_ok=True)
    source,schools,school_xy,projection,bounds=spatial_frame()
    design=dict(source=str(SOURCE),source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                baseline_students=len(source),counts=counts,spatial_seeds=args.spatial_seeds,
                capacities=[25,50],solver_seeds=args.solver_seeds,iterations=args.iterations,ants=args.ants,
                sigma_m=args.sigma_m,bounds_m=bounds.tolist(),area_km2=float(np.prod(bounds[1]-bounds[0])/1e6),
                school_xy=school_xy.tolist(),schools=schools,projection=projection,
                school_source_counts={sc:sum(s['school']==sc for s in source) for sc in schools},
                source_coordinate_count=len(source),baseline_separate_from_generated_populations=True,
                eligibility='all sampled pupils retained',workers=args.workers,
                python=platform.python_version(),numpy=np.__version__,
                expected_runs=(1+len(counts)*len(args.spatial_seeds))*2*2*len(args.solver_seeds))
    if (args.output/'design.json').exists():
        assert json.loads((args.output/'design.json').read_text())==design,'Use a new output path for a different design'
    save_json(args.output/'design.json',design)
    jobs=[]
    for label,seed,ns in [('baseline',None,[len(source)])]+[(f'spatial_{seed}',seed,counts) for seed in args.spatial_seeds]:
        for cap in [25,50]:
            jobs.append((label,seed,ns,cap,str(args.output),args.iterations,args.ants,args.solver_seeds,args.sigma_m))
    started=time.monotonic()
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        futures=[executor.submit(worker,t) for t in jobs]
        for future in as_completed(futures):print('GROUP_DONE',json.dumps(future.result()),'elapsed_s',round(time.monotonic()-started,1),flush=True)
    print('ALL_COMPLETE',design['expected_runs'],flush=True)


if __name__=='__main__':main()
