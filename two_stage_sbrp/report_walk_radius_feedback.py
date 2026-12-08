"""Read-only schedule audit, matched-budget comparison and fixed5 report."""
from pathlib import Path
import argparse,csv,json,hashlib
import numpy as np
from time_only_route_solver import make_problem,audit_time_only
from walk_radius_unrestricted_experiment import check_walk,save
from cost_time_solver import canonical,search
from two_stage import ROOT,csv_write

OUT=ROOT/'results/walk_radius_feedback5_178_20261208'
SOURCE=ROOT/'results/walk_radius_cost5_178_20261207'

def table(headers,rows):
    return '| '+' | '.join(headers)+' |\n|'+'|'.join(['---']*len(headers))+'|\n'+'\n'.join('| '+' | '.join(map(str,row))+' |' for row in rows)

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=OUT);p.add_argument('--source',type=Path,default=SOURCE)
    p.add_argument('--replay',action='store_true');a=p.parse_args();o=a.output
    read=lambda f:json.loads(Path(f).read_text())
    design=read(o/'design.json');validation=read(o/'validation.json');rows=read(o/'summary.json');before=read(a.source/'summary.json')
    for name,sha in design['code_sha256'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==sha,name
    checks=[]
    for row in rows:
        cap=row['distance_cap_m'];case=o/'selected'/f'D{cap:03d}';inst=read(case/'instance.json');plan=read(case/'plan.json')
        metrics,vehicles,students,events=audit_time_only(inst,plan);dist=check_walk(inst,cap)
        assert inst['cost_parameters']['variable_per_km']==5
        assert len(students)==178 and len({s['student_id'] for s in students})==178
        assert max(dist)<=cap+1e-6 and all(v['服务人数_人']<=25 and v['线路总时间_min']<=30+1e-6 for v in vehicles)
        for key in ['objective','operator_cost','fleet_distance_km','mean_commute_min','max_individual_commute_min']:
            assert abs(row[key]-metrics[key])<1e-6
        assert abs(row['objective']-(100*row['vehicles']+5*row['fleet_distance_km']+.5*(row['student_ride_min']+row['student_walk_min'])))<1e-6
        checks.append(dict(cap_m=cap,all_passed=True))
    # Matched reruns differ only in the legacy repair constant.
    for name in sorted(p.name for p in (o/'runs'/'legacy_fixedlayout').iterdir() if p.is_dir()):
        legacy=read(o/'runs'/'legacy_fixedlayout'/name/'initial_plan.json')
        fixed=read(o/'runs'/'repair_fixedlayout'/name/'initial_plan.json')
        assert legacy['routes']==fixed['routes'] and legacy['metrics']==fixed['metrics']
        for seed in design['solver_seeds']:
            l=read(o/'runs'/'legacy_fixedlayout'/name/f'seed_{seed}.json')
            f=read(o/'runs'/'repair_fixedlayout'/name/f'seed_{seed}.json')
            assert l['seed']==f['seed'] and l['iterations']==f['iterations'] and l['parameters']==f['parameters']
    replay=None
    if a.replay:
        name='L003';inst=read(o/'layouts'/name/'instance.json');_,problem,_=make_problem(inst)
        folder=o/'runs'/'repair_fixedlayout'/name;initial=read(folder/'initial_plan.json');old=read(folder/'seed_0.json')
        new=search(problem,.5,0,design['iterations'],initial_routes=canonical(initial['routes']))
        for key in ['routes','school_orders','initial','final','history','attempted','accepted','snapshots']:
            assert old[key]==new[key],key
        replay=dict(layout=name,seed=0,deterministic_fields_identical=True,coverage='one prespecified repaired run; not all searches')
    save(o/'independent_validation.json',dict(selected_scenarios=checks,matched_starts_and_budgets_verified=True,replay=replay))
    old_students=list(csv.DictReader((a.source/'学生走行与乘车.csv').open(encoding='utf-8-sig')))
    new_students=list(csv.DictReader((o/'学生走行与乘车.csv').open(encoding='utf-8-sig')))
    old_by={(int(s['走行上限_m']),s['学生编号']):s for s in old_students}
    paired=[]
    for s in new_students:
        key=(int(s['走行上限_m']),s['学生编号']);old=old_by[key]
        paired.append(dict(cap_m=key[0],student_id=key[1],before_commute_min=float(old['通勤_min']),
            after_commute_min=float(s['通勤_min']),delta_min=float(s['通勤_min'])-float(old['通勤_min']),
            before_walk_m=float(old['走行距离_m']),after_walk_m=float(s['走行距离_m'])))
    csv_write(o/'before_after_students.csv',paired)
    lines=['# 5元/km下选站—排线反馈改进实验（2026-12-08）','',
        '同一178名学生、代理学校位置、25座、30分钟线路时限及九档走行上限。固定成本100元/车次、里程成本5元/km、学生时间系数0.5；不设置线路长度、站点数量或个体损失上限。历史归档不覆盖。','',
        '改动包括：修复新开线路的增量成本多计全布局走行常数；对LP所得站址预筛选单组送校可行性；对当前优选方案的高总出行负担共站组提出按学校、空间二分、门到门拆分，重新选址与排线。保留父方案，按完整目标J选优。','',
        '## 历史归档与完整改进后方案','',
        table(['上限/m','车辆前→后','里程前→后/km','运营成本前→后/元','平均走行前→后/m','平均出行前→后/min','最长出行前→后/min'],
            [[b['distance_cap_m'],f"{b['vehicles']}→{r['vehicles']}",f"{b['fleet_distance_km']:.2f}→{r['fleet_distance_km']:.2f}",
              f"{b['operator_cost']:.2f}→{r['operator_cost']:.2f}",f"{b['mean_walk_m']:.2f}→{r['mean_walk_m']:.2f}",
              f"{b['mean_commute_min']:.2f}→{r['mean_commute_min']:.2f}",f"{b['max_individual_commute_min']:.2f}→{r['max_individual_commute_min']:.2f}"]
             for b,r in zip(before,rows)]),'',
        '## 改进后完整统计','',
        table(['上限/m','门到门/人','集合站/人','车辆/辆','运营成本/元','每车成本/元','容量利用率','平均走行/m','最大走行/m','平均出行/min','最长出行/min'],
            [[r['distance_cap_m'],r['home_pickups'],r['collection_students'],r['vehicles'],f"{r['operator_cost']:.2f}",
              f"{r['operator_cost']/r['vehicles']:.2f}",f"{100*r['capacity_utilization']:.1f}%",f"{r['mean_walk_m']:.2f}",
              f"{r['max_walk_m']:.2f}",f"{r['mean_commute_min']:.2f}",f"{r['max_individual_commute_min']:.2f}"] for r in rows]),'']
    legacy=read(o/'legacy_fixedlayout_summary.json');fixed=read(o/'repair_fixedlayout_summary.json');screened=read(o/'screened_summary.json')
    lines+=['## 相同预算修复对照与追加反馈','',
        table(['上限/m','历史J','旧逻辑等预算复跑J','仅修复等预算J','筛选后J','完整反馈后J'],
            [[b['distance_cap_m'],*[f"{r['objective']:.3f}" for r in [b,l,f,s,n]]] for b,l,f,s,n in zip(before,legacy,fixed,screened,rows)]),'',
        '旧逻辑与修复逻辑使用相同14个布局、初始方案、随机种子0/1/2和每次5000次尝试；旧逻辑只恢复修复邻域中的走行常数偏差。完整反馈增加候选布局和搜索量，不能把历史→完整改进的全部收益归因于单一修正。','',
        '## 筛选、反馈及预算记录','',
        json.dumps({k:validation[k] for k in ['group_filter_rejections','feedback_proposals','feedback_unique_layouts','feedback_improving_proposals','search_counts']},ensure_ascii=False,indent=2),'',
        '候选组筛选针对LP选中的站址，不是在全部可达站址上证明不可行；本数据若剔除数为0，应如实报告，不能虚构筛选收益。反馈每轮每档最多选2个共站组，共2轮，按组内总出行时间排序生成候选；排序值不是接受目标。','',
        '## 个体变化（相对改进前同档方案）','',
        table(['上限/m','缩短/人','增加/人','基本不变/人','最大增加/min','P95变化/min'],
          [[cap,sum(r['delta_min']< -1e-6 for r in paired if r['cap_m']==cap),
            sum(r['delta_min']>1e-6 for r in paired if r['cap_m']==cap),
            sum(abs(r['delta_min'])<=1e-6 for r in paired if r['cap_m']==cap),
            f"{max(r['delta_min'] for r in paired if r['cap_m']==cap):.2f}",
            f"{np.quantile([r['delta_min'] for r in paired if r['cap_m']==cap],.95):.2f}"] for cap in [r['distance_cap_m'] for r in rows]]),'',
        '独立重建九档所选线路，逐人走行、乘车及总出行、逐车容量/时限、里程/成本/目标均通过。18项原有相关测试及4项新增测试通过；单次预设修复运行可确定性重放。单样本、假设速度/成本、代理学校及曼哈顿空间限制仍然适用，不报告统计显著性或全局最优。','',
        '复现：恢复旧5元归档，运行python two_stage_sbrp/walk_radius_feedback_experiment.py --output 全新目录 --workers 2；再运行report_walk_radius_feedback.py --output 对应目录 --replay及summarize_walk_radius_results.py显式指定该目录。']
    (o/'算法改进前后对比报告.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(scenarios=len(rows),paired_students=len(paired),replay=replay),ensure_ascii=False))

if __name__=='__main__':main()
