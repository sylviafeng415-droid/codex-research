"""Longer-search sensitivity for the exact 178-address baseline only."""
import json
from pathlib import Path
from address_density_experiment import DEFAULT_OUT,worker,save_json
from two_stage import csv_write


def main():
    out=DEFAULT_OUT/'longer_search'
    out.mkdir(exist_ok=True)
    design=dict(purpose='baseline search-budget sensitivity; no added spatial populations',
                baseline_students=178,capacities=[25,50],iterations=60,ants=30,solver_seeds=[0,1,2],expected_runs=12)
    save_json(out/'design.json',design)
    for cap in design['capacities']:
        worker(('baseline',None,[178],cap,str(out),60,30,[0,1,2],200))
    comparison=[]
    for cap in design['capacities']:
        for mode in ['door','cluster']:
            for label,base in [('20轮×10蚂蚁',DEFAULT_OUT),('60轮×30蚂蚁',out)]:
                runs=json.loads((base/f'baseline_C{cap}'/'runs.json').read_text());rows=[r for r in runs if r['mode']==mode]
                assert len(rows)==3
                comparison.append(dict(容量_人=cap,服务方式='门到门' if mode=='door' else '聚类集合站点',
                    搜索预算=label,平均通勤_min=sum(r['mean_commute_min'] for r in rows)/3,
                    最短种子通勤_min=min(r['mean_commute_min'] for r in rows),
                    最长种子通勤_min=max(r['mean_commute_min'] for r in rows)))
    save_json(out/'基准搜索预算对照.json',comparison);csv_write(out/'基准搜索预算对照.csv',comparison)
    print(json.dumps(comparison,ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':main()
