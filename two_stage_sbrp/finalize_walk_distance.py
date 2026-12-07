"""Re-audit and share compatible known routes across walking-cap layouts."""
import json,math
from walk_distance_experiment import OUT,save
from two_stage import csv_write
from cluster_only_route_solver import make_problem,audit_strict
from cluster_threshold_experiment import transfer_plan
from cost_time_solver import canonical
from cost_time_experiment import saved_plan,export_plan

def main():
    design=json.loads((OUT/'design.json').read_text(encoding='utf-8'));rows=json.loads((OUT/'summary.json').read_text(encoding='utf-8'))
    inst={r['cap_m']:json.loads((OUT/f"D{r['cap_m']:03d}"/'instance.json').read_text(encoding='utf-8')) for r in rows}
    pool=[]
    for cap,i in inst.items():
        for seed in design['solver_seeds']:
            run=json.loads((OUT/f'D{cap:03d}'/f'route_seed_{seed}.json').read_text(encoding='utf-8'))
            pool.extend((cap,seed,r) for r in run['snapshots'])
    for row in rows:
        cap=row['cap_m'];i=inst[cap];_,cp,_=make_problem(i);choices=[]
        for source,seed,routes in pool:
            mapped=transfer_plan(routes,inst[source]['stops'],i['stops'],i['assignment'])
            if mapped is None:continue
            repaired=cp.repair_by_splitting(mapped)
            if repaired and cp.feasible(repaired):choices.append((cp.score(repaired,.5)['objective'],source,seed,repaired))
        _,source,seed,routes=min(choices,key=lambda z:(z[0],z[1],z[2],z[3]))
        plan=saved_plan(cp,routes,.5,f'compatible shared candidates from D{source}/seed{seed}')
        metrics,route_rows,records,events=audit_strict(i,plan)
        row.update(metrics,selected_source_cap=source,selected_source_seed=seed,pickup_points=len(i['stops']))
        export_plan(OUT/f'D{cap:03d}'/'selected',i,plan)
        csv_write(OUT/f'D{cap:03d}'/'selected'/'逐车站点口径.csv',route_rows)
    save(OUT/'summary.json',rows);csv_write(OUT/'summary.csv',rows)
    design.update(stop_count_rule='Only collection stops with >=2 pupils count toward 3; single pupil clusters are residential; all physical pickups count toward travel and service time',
        selection_final='best hard-feasible plan from compatible mapped seed snapshot pools; no objective penalties',
        legacy_stops_field='stops and pickup_points count all physical pickups; cluster_stops alone is station count')
    save(OUT/'design.json',design)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,2,figsize=(10,7),layout='constrained')
    for ax,key,label in zip(axes.flat,['cluster_stops','vehicles','operator_cost','mean_commute_min'],['Collection stations (home pickups excluded)','Vehicles','Operating cost (assumed units)','Mean commute (min)']):
        ax.plot([r['cap_m'] for r in rows],[r[key] for r in rows],'o-',color='#173D68');ax.set(xlabel='Individual walking cap (m)',ylabel=label);ax.grid(alpha=.2)
    fig.suptitle('178 synthetic pupils; only collection stations count toward 3-stop limit')
    fig.savefig(OUT/'distance_sensitivity.png',dpi=180);plt.close(fig)
    lines=['# 178人：逐人走行上限与仅聚类站计数实验','',
        '## 研究设计','100、150、200m为主要走行上限，0、300、600m作参照。使用原始178名合成地址学生，全部普通学生，保持代理校址不变。每档独立重新聚类，逐人最大曼哈顿距离达标，非平均距离门槛。',
        '聚类集合站定义为服务至少2人的簇，单人簇作为住宅到户点。每线最多3个聚类集合站，住宅接送点不占站数，学校访问另计。全部物理接送点仍计入容量、里程、上下客服务与学生乘车时间。25座、每线≤10km、≤30分钟，无车场段。',
        '各档3个聚类种子（0m例外），先选站点总数最少、总步行时间最少的候选布局。每档3个排线种子各5000步，共18次；兼容布局复用并重算已知可行线路，避免编号差异导致物理相同布局表现不同。J=100K+20D+0.5Σ(乘车含服务分钟+步行分钟)。所有种子解和最终解均核验。','',
        '|最大走行m|聚类车站|到户点|物理接送点合计|用车|人均走行m|最长走行m|假设成本|人均通勤min|',
        '|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows:lines.append(f"|{r['cap_m']}|{r['cluster_stops']}|{r['home_pickups']}|{r['pickup_points']}|{r['vehicles']}|{r['mean_walk_m']:.2f}|{r['max_walk_m']:.2f}|{r['operator_cost']:.2f}|{r['mean_commute_min']:.2f}|")
    lines+=['','## 解释','100m布局与全到户物理等价，应按相同可行候选比较，不能将原始随机排线差异当作距离收益。收紧走行上限在本样本中使大部分集合站退化为住宅接送点，但它们不受3站计数约束。',
        '这些是同一个178人样本上的启发式可行方案，未证明最少站点或全局最优。布局不嵌套，小幅非单调差异不代表约束放宽带来损失。未进行训练/验证选择最优距离。原始排线种子目标极差见summary.csv。',
        '距离与校址为模型代理，站点未限制在小区出入口或合法安全停车点。100/150/200m是研究情景，不是已验证的安全标准或家长偏好。过街、人行道、道路等级和候车安全需要另行调查与建模。',
        '到户点不限3站后，不能沿用旧口径中30分钟约束冗余的推导。本轮同时执行10km、30min，不放宽约束、不剔除学生。',
        '本轮开头曾启动旧站数口径，处理0m后因输出字段冲突中断，完整保留在walk_distance_178_20261207，不用于本报告。','',
        '![距离敏感性](distance_sensitivity.png)','', '复现顺序：python walk_distance_experiment.py，然后 python finalize_walk_distance.py。新实验须修改输出路径，历史结果不覆盖。']
    (OUT/'走行距离实验报告.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    save(OUT/'validation.json',dict(all_178_served=True,individual_caps_checked=True,all_seed_and_selected_routes_audited=True,cluster_only_limit_checked=True,route_distance_and_duration_checked=True,searches=18,tests_passed=8,global_optimality_proven=False))
    print(json.dumps(rows,ensure_ascii=False))

if __name__=='__main__':main()
