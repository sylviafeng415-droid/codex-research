"""Recluster the same 178 pupils under individual distance caps; no road-safety claim."""
import copy, hashlib, json, math, time
from dataclasses import asdict
from pathlib import Path
import numpy as np
from two_stage import ROOT,SOURCE,read_students,student_scenario,locate,csv_write
from factorial_experiment import door_stops
from cluster_only_route_solver import make_problem,audit_strict
from strict_route_solver import RouteLimits
from cost_time_solver import CostParameters,search,canonical
from cost_time_experiment import saved_plan,export_plan

OUT=ROOT/'results/walk_distance_clusteronly_178_20261207'
def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')

def main():
    if OUT.exists():raise RuntimeError('Use a fresh output directory')
    raw,schools,xy,projection=read_students();original=student_scenario(raw,'all-general')
    assert len(original)==178
    design=dict(distance_caps_m=[0,100,150,200,300,600],clustering_seeds=[0,1,2],solver_seeds=[0,1,2],iterations=5000,beta=.5,
        cost_parameters=asdict(CostParameters(max_vehicles=178)),route_limits=asdict(RouteLimits()),
        selection='for each cap: minimum stops, then walking sum, then clustering seed; best audited routing seed',
        input_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),school_xy=xy.tolist(),schools=schools,projection=projection,
        distance='individual local Manhattan distance, not radius or mean; no real road safety audit',
        purpose='descriptive sensitivity on the original 178 synthetic addresses; no heldout or universal threshold claim')
    save(OUT/'design.json',design);save(OUT/'input_students.json',original);results=[]
    for cap in design['distance_caps_m']:
        started=time.monotonic();students=copy.deepcopy(original)
        for student in students:student['walking_limit_s']=cap/student['walking_speed']
        folder=OUT/f'D{cap:03d}';candidates=[]
        for seed in design['clustering_seeds'] if cap else [0]:
            stops,assignment,trace=locate(students,25,seed) if cap else (*door_stops(students),[])
            walks=[abs(s['x']-stops[a]['x'])+abs(s['y']-stops[a]['y']) for s,a in zip(students,assignment)]
            assert max(walks)<=cap+1e-6
            flat=[i for stop in stops for i in stop['students']]
            assert sorted(flat)==list(range(178)) and all(len(stop['students'])<=25 for stop in stops)
            save(folder/f'clustering_seed_{seed}.json',dict(seed=seed,stops=stops,assignment=assignment,trace=trace,max_walk_m=max(walks)))
            candidates.append((len(stops),sum(stop['walk_sum_s'] for stop in stops),seed,stops,assignment,walks))
        _,_,seed,stops,assignment,walks=min(candidates,key=lambda z:z[:3])
        inst=dict(students=students,schools=schools,school_xy=xy.tolist(),stops=stops,assignment=assignment,capacity=25,
            cost_parameters=design['cost_parameters'],design=design,label=f'D{cap:03d}')
        save(folder/'instance.json',inst);_,cp,_=make_problem(inst)
        bad=[j for j in range(len(stops)) if not cp.options((j,))]
        save(folder/'preflight.json',dict(individually_infeasible_stops=bad))
        if bad:raise RuntimeError(f'{cap}m: infeasible stops, no pupils removed: {bad}')
        runs=[]
        for rseed in design['solver_seeds']:
            run=search(cp,.5,rseed,design['iterations']);save(folder/f'route_seed_{rseed}.json',run)
            plan=saved_plan(cp,canonical(run['routes']),.5,'own distance-cap search')
            metrics,*_=audit_strict(inst,plan)
            assert abs(metrics['objective']-run['final']['objective'])<1e-6
            runs.append((metrics['objective'],rseed,plan))
            print('SEARCH',cap,rseed,round(metrics['objective'],2),flush=True)
        _,rseed,plan=min(runs,key=lambda z:z[:2]);metrics,routes,records,events=audit_strict(inst,plan)
        assert len(records)==178 and len({r['student_id'] for r in records})==178
        assert max(r['walking_s']*students[next(i for i,s in enumerate(students) if s['id']==r['student_id'])]['walking_speed'] for r in records)<=cap+1e-6
        export_plan(folder/'selected',inst,plan)
        csv_write(folder/'student_assignment.csv',[dict(student_id=s['id'],school=s['school'],stop_id=a,walk_m=w) for s,a,w in zip(students,assignment,walks)])
        row=dict(**metrics,cap_m=cap,cluster_stops=sum(s['load']>=2 for s in stops),home_pickups=sum(s['load']==1 for s in stops),clustering_seed=seed,routing_seed=rseed,mean_walk_m=float(np.mean(walks)),p95_walk_m=float(np.percentile(walks,95)),max_walk_m=max(walks),
            single_student_stops=sum(stop['load']==1 for stop in stops),vehicle_count_lower_bound=max(math.ceil(178/25),math.ceil(sum(s['load']>=2 for s in stops)/3)),
            search_objective_range_pct=100*(max(x[0] for x in runs)-min(x[0] for x in runs))/min(x[0] for x in runs))
        results.append(row);save(OUT/'summary.json',results);csv_write(OUT/'summary.csv',results)
        print('DONE',cap,'stops',len(stops),'vehicles',metrics['vehicles'],'elapsed',round(time.monotonic()-started,1),flush=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,2,figsize=(10,7),layout='constrained')
    for ax,key,label in zip(axes.flat,['stops','vehicles','operator_cost','mean_commute_min'],['Pickup stops','Vehicles','Operating cost (assumed units)','Mean commute (min)']):
        ax.plot([r['cap_m'] for r in results],[r[key] for r in results],'o-',color='#173D68');ax.set(xlabel='Individual walking distance cap (m)',ylabel=label);ax.grid(alpha=.2)
    fig.suptitle('Same 178 synthetic pupils; reclustered for each walking cap')
    fig.savefig(OUT/'distance_sensitivity.png',dpi=180);plt.close(fig)
    lines=['# 178人逐人最大走行距离敏感性实验','',
        '每个上限重新聚类，100/150/200m为主要情景，0/300/600m为参照。全部178人均作为普通学生，保留原始地址、学校归属与代理校址。',
        '逐人曼哈顿走行距离必须满足上限，不能用平均距离达标替代。每档3个聚类种子（0m为住宅布局），按站数最少、总走行时间最少排序选布局，随后3个排线种子各5000步，按联合目标选解。',
        'J=100K+20D+0.5Σ(乘车含服务分钟+步行分钟)。25座、每线≤10km、≤30min、最多3个聚类集合站，到户点不计站数，学校访问另计，无车场段。所有排线种子均独立重算核验，未剔除学生。','',
        '|上限m|站数|单人站|车辆|人均走行m|最长走行m|假设成本|人均通勤min|',
        '|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in results:lines.append(f"|{r['cap_m']}|{r['stops']}|{r['single_student_stops']}|{r['vehicles']}|{r['mean_walk_m']:.2f}|{r['max_walk_m']:.2f}|{r['operator_cost']:.2f}|{r['mean_commute_min']:.2f}|")
    lines+=['','## 解释边界','启发式结果未证明站数或联合目标全局最优。各档聚类重新生成，布局不嵌套，结果不保证单调，不能把随机排线波动解释成距离约束效应。没有训练/验证挑选最优距离。',
        '数据为合成地址，距离不是实际道路步行距离。站点为连续坐标，未限制在小区出入口或可停车安全位置。100/150/200m是研究情景，不是经验证的安全标准或家长偏好。',
        '本实验只检验距离可达性。过街次数、道路等级、人行道、照明、家长陪同及安全候车条件应在后续真实候选站点模型中逐项纳入。',
        '到户点数量现在不受3站规则限制，不能沿用旧实验关于30分钟约束冗余的结论。仅聚类集合站计入3站限制，到户点仍计服务时间与距离。此口径下30分钟可能独立起作用。站数限制可能影响车数，容量上限并不意味着能充分装载。','',
        '![距离敏感性](distance_sensitivity.png)','', '复现：python walk_distance_experiment.py（需先将历史输出移至新目录，禁止覆盖）']
    (OUT/'走行距离实验报告.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    save(OUT/'validation.json',dict(all_178_served=True,all_individual_distance_caps_passed=True,all_hard_route_limits_passed=True,searches=18,global_optimality_proven=False))

if __name__=='__main__':main()

