"""Check source provenance and exactly replay one prespecified solver run."""
import argparse,hashlib,json
from pathlib import Path
from strict_spatial_experiment import OUT,generate_students,choose_rule
from strict_pickup_experiment import make_problem,audit_strict
from cost_time_solver import search,canonical
from cost_time_experiment import saved_plan
from address_density_experiment import save_json
from two_stage import ROOT,SOURCE


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=OUT);args=parser.parse_args();out=args.output
    design=json.loads((out/'design.json').read_text())
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==design['source_sha256']
    for name,expected in design['code_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==expected, f'Source changed: {name}'
    for item in design['populations']:
        pop=json.loads((out/item['label']/'population.json').read_text())
        assert pop['students']==generate_students(item['family'],item['spatial_seed'],design['bounds_m'])
    rows=json.loads((out/'all_results.json').read_text());choices=json.loads((out/'frozen_rule.json').read_text())
    assert choices['global_rule']==choose_rule(rows)
    assert all(choices['family_rules'][f]==choose_rule(rows,f) for f in design['families'])
    item=next(i for i in design['populations'] if i['role']=='heldout');seed=design['solver_seeds'][0]
    folder=out/item['label']/'M01';inst=json.loads((folder/'instance.json').read_text());saved=json.loads((folder/f'seed_{seed}.json').read_text())
    _,problem,_=make_problem(inst);replayed=search(problem,design['beta'],seed,design['iterations'])
    for key in ['routes','school_orders','initial','final','history','snapshots','attempted','accepted','parameters']:
        assert saved[key]==replayed[key], f'Deterministic replay mismatch: {key}'
    metrics,*_=audit_strict(inst,saved_plan(problem,canonical(replayed['routes']),design['beta']))
    receipt=dict(source_hashes_match=True,generated_populations_exact_match=len(design['populations']),training_selection_matches=True,
                 replay_case=item['label']+'/M01',replay_seed=seed,replay_iterations=design['iterations'],deterministic_fields_exact=True,
                 objective=metrics['objective'],replay_searches=1,full_experiment_independent_rerun=False)
    save_json(out/'replay_validation.json',receipt);print(json.dumps(receipt))

if __name__=='__main__':main()
