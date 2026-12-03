"""Paired spatial robustness experiment with a training-only frozen size rule.

The 48 km2 window is fixed geometrically before optimization. No student is
filtered for feasibility. All route limits are hard; infeasible cases abort.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
import hashlib
import itertools
import json
from pathlib import Path
import platform
import sys
import time
from datetime import datetime, timezone
import numpy as np
from two_stage import ROOT, SOURCE, locate, csv_write
from address_density_experiment import spatial_frame, reflect_to_rectangle, save_json
from distribution_experiment import FAMILIES, NAMES, diagnostics, generate_population as old_population
from cluster_threshold_experiment import threshold_layout, signature, transfer_plan
from strict_route_solver import RouteLimits
from strict_pickup_experiment import worker, make_problem, audit_strict
from cost_time_solver import canonical
from cost_time_experiment import saved_plan, export_plan

OUT = ROOT / 'results/strict_spatial_25'
THRESHOLDS = list(range(1, 12)) + [26]
SPATIAL_SEEDS = list(range(4101, 4111))


def study_bounds(school_xy):
    xy = np.asarray(school_xy)
    midpoint = (xy.min(axis=0) + xy.max(axis=0)) / 2
    return midpoint + np.array([[-4000., -3000.], [4000., 3000.]])


def generate_students(family, seed, bounds, n=178):
    source, schools, _, _, _ = spatial_frame()
    low, high = np.asarray(bounds)
    width = high - low
    latent = np.random.default_rng(seed).uniform(size=(n, 3))
    radius = np.sqrt(-2 * np.log(np.maximum(latent[:, 1], 1e-15)))
    z = np.column_stack([radius * np.cos(2*np.pi*latent[:, 2]), radius * np.sin(2*np.pi*latent[:, 2])])
    if family == 'uniform':
        points = low + latent[:, :2] * width
    elif family == 'clustered':
        centers = low + np.array([[.22, .24], [.76, .24], [.28, .72], [.76, .76]]) * width
        components = np.minimum((latent[:, 0] * 4).astype(int), 3)
        points = centers[components] + 300. * z
    elif family == 'ribbon':
        start, end = low + [.20, .05] * width, low + [.80, .95] * width
        direction = end - start
        normal = np.array([-direction[1], direction[0]]) / np.linalg.norm(direction)
        points = start + latent[:, 0, None] * direction + 200. * z[:, 0, None] * normal
    else:
        raise ValueError(family)
    points = reflect_to_rectangle(points, np.asarray(bounds))
    proportions = np.array([sum(s['school'] == sc for s in source) for sc in schools]) / len(source)
    used = np.zeros(len(schools), dtype=int)
    rows = []
    for i, point in enumerate(points):
        tag = int(np.argmax((i+1)*proportions - used))
        used[tag] += 1
        template = next(s for s in source if s['school'] == schools[tag])
        rows.append(dict(id=i+1, school=schools[tag], fixed=False, wheelchair=0,
                         x=float(point[0]), y=float(point[1]), walking_speed=template['walking_speed'],
                         walking_limit_s=600, generated=True))
    return rows


def choose_rule(rows, family=None):
    """Equal-weight training-population mean objective; no heldout selection."""
    training = [r for r in rows if r['role'] == 'train' and (family is None or r['family'] == family)]
    if not training:
        raise ValueError('Training rows required')
    thresholds = sorted(set(r['threshold'] for r in training))
    labels = set(r['label'] for r in training)
    means = []
    for m in thresholds:
        records = [r for r in training if r['threshold'] == m]
        if len(records) != len(labels) or set(r['label'] for r in records) != labels:
            raise ValueError('Incomplete training grid')
        means.append(dict(threshold=m, mean_objective=float(np.mean([r['objective'] for r in records]))))
    best = min(r['mean_objective'] for r in means)
    chosen = min(r['threshold'] for r in means if abs(r['mean_objective']-best) <= 1e-8)
    return dict(threshold=chosen, family=family, populations=len(labels), training_scores=means)


def prepare_population(out, item, design):
    folder = out / item['label']
    folder.mkdir(parents=True, exist_ok=True)
    students = generate_students(item['family'], item['spatial_seed'], design['bounds_m'])
    clusters, assignment, trace = locate(students, 25, 0)
    assert len(students) == 178
    layouts, rules, tasks = {}, [], []
    feasibility = []
    for threshold in design['thresholds']:
        stops, a = threshold_layout(students, clusters, threshold)
        key = signature(stops)
        if key not in layouts:
            name = f'M{threshold:02d}'
            layouts[key] = name
            case = folder / name
            case.mkdir(exist_ok=True)
            inst = dict(students=students, schools=design['schools'], school_xy=design['school_xy'],
                        stops=stops, assignment=a, capacity=25, cost_parameters=design['cost_parameters'],
                        design=design, label=item['label'])
            save_json(case / 'instance.json', inst)
            _, cp, _ = make_problem(inst)
            bad = [j for j in range(len(stops)) if not cp.options((j,))]
            feasibility.append(dict(layout=name, stops=len(stops), infeasible_single_stops=bad))
            tasks.append(str(case))
        collective = sum(len(c['students']) for c in clusters if len(c['students']) >= max(2, threshold))
        rules.append(dict(threshold=threshold, layout=layouts[key], cluster_students=collective, home_students=178-collective))
    pop = dict(**item, students=students, clusters=clusters, clustering_trace=trace, thresholds=rules,
               school_counts={sc: sum(s['school']==sc for s in students) for sc in design['schools']},
               spatial_diagnostics=diagnostics(students, np.asarray(design['bounds_m']), design['schools'], np.asarray(design['school_xy'])),
               feasibility=feasibility)
    save_json(folder / 'population.json', pop)
    csv_write(folder / 'students.csv', students)
    csv_write(folder / 'candidate_clusters.csv', [dict(cluster=j, students=len(c['students']), x=c['x'], y=c['y'],
               mean_walk_m=float(np.mean([abs(students[k]['x']-c['x'])+abs(students[k]['y']-c['y']) for k in c['students']])),
               member_indices=' '.join(map(str, c['students']))) for j,c in enumerate(clusters)])
    return tasks, pop


def select_population(out, item, design):
    folder = out / item['label']
    pop = json.loads((folder / 'population.json').read_text())
    names = sorted(set(r['layout'] for r in pop['thresholds']))
    instances = {name: json.loads((folder/name/'instance.json').read_text()) for name in names}
    pools = {name: json.loads((folder/name/'own_candidate_pool.json').read_text()) for name in names}
    selected, receipts = {}, []
    audits = 0
    for name in names:
        inst = instances[name]
        _, cp, _ = make_problem(inst)
        for file in sorted((folder/name).glob('seed_*.json')):
            run = json.loads(file.read_text())
            summary, *_ = audit_strict(inst, saved_plan(cp, canonical(run['routes']), design['beta']))
            assert abs(summary['objective']-run['final']['objective']) < 1e-6
            audits += 1
        candidates, rejected = set(), 0
        for source in names:
            for part in pools[source]:
                mapped = canonical(part['routes']) if source==name else transfer_plan(part['routes'], instances[source]['stops'], inst['stops'], inst['assignment'])
                if mapped is None:
                    rejected += 1
                    continue
                repaired = cp.repair_by_splitting(mapped)
                if repaired is None:
                    rejected += 1
                    continue
                assert cp.feasible(repaired)
                candidates.add(repaired)
        if not candidates:
            raise ValueError('Empty candidate set; no student may be omitted')
        best = min(candidates, key=lambda r:(cp.score(r, design['beta'])['objective'], cp.score(r, design['beta'])['operating_cost'],
                                            cp.score(r, design['beta'])['student_generalized_min'], r))
        plan = saved_plan(cp, best, design['beta'], 'same-population own and compatible cross-threshold snapshots; hard split repair')
        metrics, route_rows, records, events = audit_strict(inst, plan)
        export_plan(folder/name/'selected', inst, plan)
        distances = [abs(s['x']-inst['stops'][inst['assignment'][j]]['x'])+abs(s['y']-inst['stops'][inst['assignment'][j]]['y']) for j,s in enumerate(inst['students'])]
        metrics.update(mean_walk_m=float(np.mean(distances)), max_walk_m=max(distances), over500=sum(x>500+1e-7 for x in distances))
        save_json(folder/name/'selected/strict_metrics.json', metrics)
        own_best = min(cp.score(canonical(part['routes']), design['beta'])['objective'] for part in pools[name])
        assert metrics['objective'] <= own_best+1e-6
        selected[name] = metrics
        runs = json.loads((folder/name/'runs.json').read_text())
        own_values = [r['objective'] for r in runs]
        receipts.append(dict(layout=name, candidates=len(candidates), rejected_transfers=rejected, own_best_objective=own_best,
                             selected_objective=metrics['objective'], seed_best_objective=min(own_values), seed_worst_objective=max(own_values),
                             seed_spread_pct=100*(max(own_values)-min(own_values))/min(own_values)))
    rows = [dict(**item, **rule, **selected[rule['layout']]) for rule in pop['thresholds']]
    save_json(folder/'all_results.json', rows)
    save_json(folder/'sharing_receipt.json', receipts)
    return rows, audits


def execute_stage(out, items, design, workers):
    tasks = [str(case) for item in items for case in sorted((out/item['label']).glob('M*')) if case.is_dir()]
    start = time.monotonic()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(worker, task) for task in tasks]
        for k, future in enumerate(as_completed(futures), 1):
            future.result()
            print('PROGRESS', items[0]['role'], k, '/', len(tasks), 'elapsed_s', round(time.monotonic()-start,1), flush=True)
    rows, audited = [], 0
    for item in items:
        r, count = select_population(out, item, design)
        rows.extend(r)
        audited += count
        print('SELECTED', item['label'], 'layouts', len(set(x['layout'] for x in r)), flush=True)
    return rows, audited


def original_frame_audit(seeds):
    _, schools, school_xy, _, _ = spatial_frame()
    rows = []
    for family in FAMILIES:
        for seed in seeds:
            students = old_population(family, 178, seed)
            d = [(abs(s['x']-school_xy[schools.index(s['school']),0])+abs(s['y']-school_xy[schools.index(s['school']),1]))/1000 for s in students]
            rows.append(dict(family=family, seed=seed, students=178, individually_over_10km=int(sum(v>10+1e-8 for v in d)), max_direct_km=float(max(d))))
    return rows


def make_design(iterations=5000, seeds=None):
    source, schools, school_xy, projection, old_bounds = spatial_frame()
    bounds = study_bounds(school_xy)
    seeds = list(SPATIAL_SEEDS if seeds is None else seeds)
    if len(seeds) < 4:
        raise ValueError('At least three training and one heldout seed required')
    populations = [dict(label=f'{family}_{seed}', family=family, spatial_seed=seed, role='train' if j<3 else 'heldout')
                   for family in FAMILIES for j,seed in enumerate(seeds)]
    script_names = ['strict_spatial_experiment.py','two_stage.py','strict_route_solver.py','strict_pickup_experiment.py',
                    'cluster_threshold_experiment.py','cost_time_solver.py','cost_time_experiment.py','distribution_experiment.py']
    return dict(students=178, capacity=25, families=FAMILIES, family_names=NAMES, spatial_seeds=seeds,
                populations=populations, thresholds=THRESHOLDS, schools=schools, school_xy=school_xy.tolist(), projection=projection,
                bounds_m=bounds.tolist(), area_km2=48., regional_density_per_km2=178/48., original_bounds_m=old_bounds.tolist(),
                source='data/StudentsFinal.csv', source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                iterations=iterations, solver_seeds=[0,1,2,3,4], beta=.5, cost_parameters=dict(fixed_per_bus_trip=100.,variable_per_km=20.,walking_multiplier=1.,max_vehicles=178),
                route_limits=asdict(RouteLimits()), cluster_seed=0, primary_selection='global equal-weight mean over 9 training populations; smallest m within 1e-8; fixed on 21 heldouts',
                secondary_selection='family-specific rule from 3 training populations each; fixed on that family heldouts',
                prespecified_comparisons=['door m26','all-cluster m1','fixed m3','fixed m5','frozen global','frozen family'],
                school_counts={sc:sum(s['school']==sc for s in source) for sc in schools},
                generation=dict(uniform='IID uniform in rectangle at fixed N',clustered='four fixed mixture centers at (.22,.24),(.76,.24),(.28,.72),(.76,.76), sigma=300m',
                                ribbon='SW-NE segment (.20,.05) to (.80,.95), perpendicular Gaussian sigma=200m',boundaries='reflection; no rejection or filtering',
                                paired='same latent random arrays across families at each spatial seed; independent streams across seeds',school_assignment='balanced 54/92/32 labels independent of location'),
                candidate_clusters='locate once per population with 25 seats and original 10-minute walk preprocessing; no subsequent mean/max walk gate',
                objective='100*K + 20*D_km + 0.5*sum(ride_minutes_including_service + walk_minutes)',
                route_definition='first pickup arrival through final school service completion; <=3 pickups, schools separate; no depot legs',
                analysis='heldout population as unit; paired seed-level comparisons, all tested thresholds reported; exploratory bootstrap, no hypothesis p-values',
                limitations=['synthetic spatial families, same N and same area; does not estimate density threshold','proxy schools and Manhattan distances, no real road network',
                             'assumed coefficients and walking speeds; one morning route per vehicle','finite SA search; no global optimum certificate',
                             '48 km2 is a new controlled window; do not compare directly with old 147.393 km2 result magnitudes',
                             'walking accessibility remains in candidate generation; no walking-distance gate in size rule'],
                python=platform.python_version(), numpy=np.__version__, code_sha256={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in script_names})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUT)
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--iterations', type=int, default=5000)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    if min(args.workers,args.iterations)<1:
        parser.error('Positive budget and workers required')
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    design = make_design(args.iterations)
    if (out/'design.json').exists():
        assert json.loads((out/'design.json').read_text()) == design, 'Changed design/code: use a new output directory'
    save_json(out/'design.json', design)
    design_hash = hashlib.sha256((out/'design.json').read_bytes()).hexdigest()
    started = time.monotonic()
    if not (out/'preflight.json').exists():
        jobs, populations = [], []
        for item in design['populations']:
            tasks, pop = prepare_population(out, item, design)
            jobs.extend(tasks)
            populations.append(pop)
            print('PREPARED',item['label'],'layouts',len(tasks),'clusters',len(pop['clusters']),flush=True)
        preflight = dict(design_sha256=design_hash, populations=len(populations), unique_layouts=len(jobs),
                         single_stop_feasibility=[dict(label=p['label'],results=p['feasibility']) for p in populations],
                         original_frame_audit=original_frame_audit(design['spatial_seeds']),
                         all_178_preserved=all(len(p['students'])==178 and p['school_counts']==design['school_counts'] for p in populations))
        save_json(out/'preflight.json',preflight)
    preflight=json.loads((out/'preflight.json').read_text())
    assert preflight['design_sha256']==design_hash and preflight['all_178_preserved']
    assert all(not c['infeasible_single_stops'] for p in preflight['single_stop_feasibility'] for c in p['results']), 'Infeasible stop; see preflight, no pupils deleted'
    if args.prepare_only:
        print('PREFLIGHT_COMPLETE',preflight['unique_layouts'],flush=True)
        return
    training=[i for i in design['populations'] if i['role']=='train']
    heldouts=[i for i in design['populations'] if i['role']=='heldout']
    train_rows, train_audits=execute_stage(out,training,design,args.workers)
    choices=dict(global_rule=choose_rule(train_rows),family_rules={f:choose_rule(train_rows,f) for f in FAMILIES},
                 training_labels=[i['label'] for i in training],design_sha256=design_hash)
    frozen_file=out/'frozen_rule.json'
    if frozen_file.exists():
        assert json.loads(frozen_file.read_text())==choices
    else:
        save_json(frozen_file,choices)
    # This receipt precedes every heldout solver launch in a fresh run.
    save_json(out/'freeze_receipt.json',dict(frozen_rule_sha256=hashlib.sha256(frozen_file.read_bytes()).hexdigest(),
              design_sha256=design_hash,utc_before_heldout_search=datetime.now(timezone.utc).isoformat(),
              heldout_seed_files_already_present=sum(1 for item in heldouts for _ in (out/item['label']).glob('M*/seed_*.json'))))
    print('FROZEN',json.dumps(choices,ensure_ascii=False),flush=True)
    test_rows,test_audits=execute_stage(out,heldouts,design,args.workers)
    rows=train_rows+test_rows
    save_json(out/'all_results.json',rows)
    csv_write(out/'all_results.csv',rows)
    validation=dict(populations=len(design['populations']),training_populations=len(training),heldout_populations=len(heldouts),
                    unique_layouts=preflight['unique_layouts'],new_searches=preflight['unique_layouts']*len(design['solver_seeds']),
                    searches_audited=train_audits+test_audits,threshold_results=len(rows),all_178_served=True,
                    hard_10km_30min_3_pickups_passed=True,training_only_rule_selection=True,spatial_seed_pairing=True,
                    all_original_school_proportions_preserved=True,global_optimality_proven=False,elapsed_s=time.monotonic()-started)
    assert validation['new_searches']==validation['searches_audited']
    save_json(out/'validation.json',validation)
    print('COMPLETE',json.dumps(validation),flush=True)

if __name__=='__main__':
    main()
