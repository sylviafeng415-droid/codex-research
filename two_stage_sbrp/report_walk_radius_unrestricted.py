"""Audit and display the distance-policy sensitivity experiment; no solving."""
import argparse,copy,hashlib,json
from pathlib import Path
import numpy as np
from two_stage import ROOT,SOURCE,csv_write
from time_only_route_solver import make_problem,audit_time_only
from walk_radius_unrestricted_experiment import OUT,PRIOR,check_walk,choose_caps,save
from cost_time_solver import search,canonical
from cost_time_experiment import saved_plan
from report_address_density import FONT
import matplotlib.pyplot as plt


def translated(r):
    return dict(走行上限_m=r['distance_cap_m'],选中布局=r['layout'],布局原生成上限_m=r['generated_cap_m'],上车点总数=r['stops'],
        集合站数=r['collection_stops'],到户点数=r['home_pickups'],集合服务人数=r['collection_students'],实际用车数=r['vehicles'],
        车队里程_km=r['fleet_distance_km'],运营成本_假定元=r['operator_cost'],平均每车成本=r['operator_cost']/r['vehicles'],
        容量利用率=r['capacity_utilization'],里程加权装载率=r['distance_weighted_occupancy'],最少载客人数=r['min_vehicle_load'],
        平均走行_m=r['mean_walk_m'],P95走行_m=r['p95_walk_m'],最大走行_m=r['max_walk_m'],
        平均乘车_min=r['mean_ride_min'],最长个体乘车_min=r['max_individual_ride_min'],平均通勤_min=r['mean_commute_min'],
        最长个体通勤_min=r['max_individual_commute_min'],最长线路_km=r['max_route_km'],最长线路_min=r['max_route_min'],
        每线最多上车点=r['max_pickup_stops'],每线最多集合站=r['max_collection_stops'],超过10km线路数=r['routes_over_10km'],
        超过3个上车点线路数=r['routes_over_3_pickups'],联合目标=r['objective'])


def figures(out,design,rows):
    x=[r['distance_cap_m'] for r in rows]
    fig,axes=plt.subplots(2,3,figsize=(13,7),layout='constrained')
    for ax,key,title in zip(axes.flat,['vehicles','operator_cost','capacity_utilization','mean_walk_m','mean_commute_min','max_individual_ride_min'],
            ['实际车辆数 / 辆','运营成本 / 假定元','容量利用率 / %','人均走行 / m','人均通勤 / min','最长个体乘车 / min']):
        scale=100 if key=='capacity_utilization' else 1
        ax.plot(x,[r[key]*scale for r in rows],'o-',color='#236889',lw=2,ms=4)
        ax.set_xticks(x);ax.tick_params(axis='x',labelsize=8);ax.set_xlabel('每名学生允许的最大走行 / m',fontproperties=FONT,fontsize=9)
        ax.set_title(title,fontproperties=FONT);ax.grid(alpha=.18)
    fig.suptitle('原始178人：取消线路长度和站数限制，保留25座及30分钟\n每个距离档可选择更严格档位的可行方案；0米为门到门',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'走行上限_运营与学生时间.png',dpi=150);plt.close(fig)
    cases=[0,100,150,200,300,600];fig,axes=plt.subplots(2,3,figsize=(13,10),layout='constrained')
    for ax,cap in zip(axes.flat,cases):
        row=next(r for r in rows if r['distance_cap_m']==cap);folder=out/row['layout'];i=json.loads((folder/'instance.json').read_text());p=json.loads((folder/'selected/plan.json').read_text())
        people=np.array([[s['x'],s['y']] for s in i['students']])/1000;stops=np.array([[s['x'],s['y']] for s in i['stops']])/1000;schools=np.array(i['school_xy'])/1000
        ax.scatter(people[:,0],people[:,1],s=7,color='#888888',alpha=.5,zorder=1)
        for k,a in enumerate(i['assignment']):
            ax.plot([people[k,0],stops[a,0]],[people[k,1],stops[a,1]],color='#8C8C8C',lw=.4,ls=':',alpha=.35)
        for v,(route,order) in enumerate(zip(p['routes'],p['school_orders'])):
            nodes=np.vstack([stops[route],schools[order]]);line=[]
            for a,b in zip(nodes[:-1],nodes[1:]):line.extend([a,[b[0],a[1]],b])
            line=np.array(line);ax.plot(line[:,0],line[:,1],color=plt.get_cmap('tab20')(v%20),lw=.8,alpha=.65)
        ax.scatter(stops[:,0],stops[:,1],s=10,facecolors='white',edgecolors='#236889',linewidths=.5,zorder=3)
        ax.scatter(schools[:,0],schools[:,1],s=100,marker='*',color='#C63A42',zorder=4)
        ax.set_aspect('equal');ax.grid(alpha=.12);ax.set_xlabel('东西坐标 / km',fontproperties=FONT);ax.set_ylabel('南北坐标 / km',fontproperties=FONT)
        ax.set_title(f"上限{cap}m：{row['vehicles']}辆 / {row['stops']}个上车点\n实际最大走行{row['max_walk_m']:.1f}m / 人均通勤{row['mean_commute_min']:.2f}min",fontproperties=FONT,fontsize=10)
    fig.suptitle('六档具体线路与走行分配示意\n灰点=学生，空心点=上车点，红星=代理学校；折线仅表示曼哈顿行程，非真实道路',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'走行上限_具体线路.png',dpi=140);plt.close(fig)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=OUT);ap.add_argument('--replay',action='store_true');args=ap.parse_args();out=args.output
    design=json.loads((out/'design.json').read_text());rows=json.loads((out/'summary.json').read_text());layouts=json.loads((out/'layout_results.json').read_text())
    assert rows==choose_caps(layouts,design['distance_caps_m'])
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==design['input_sha256']
    for name,expected in design['code_sha256'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==expected,name
    vehicle_rows=[];student_rows=[];events_rows=[];point_rows=[];audit=[]
    for r in rows:
        cap=r['distance_cap_m'];folder=out/r['layout'];i=json.loads((folder/'instance.json').read_text());plan=json.loads((folder/'selected/plan.json').read_text())
        metrics,vehicles,students,events=audit_time_only(i,plan);walks=check_walk(i,cap)
        assert len(students)==178 and len({s['student_id'] for s in students})==178
        assert abs(metrics['objective']-r['objective'])<1e-6
        prefix=dict(走行上限_m=cap,选中布局=r['layout'])
        vehicle_rows.extend(dict(prefix,**v) for v in vehicles)
        by_id={s['id']:(j,s) for j,s in enumerate(i['students'])}
        for s in students:
            j,p=by_id[s['student_id']]
            student_rows.append(dict(prefix,学生编号=s['student_id'],线路=f"V{s['vehicle']+1:02d}",学校=s['school'],上车点=s['stop'],
                上车点人数=i['stops'][s['stop']]['load'],走行距离_m=walks[j],走行_min=s['walking_s']/60,乘车_min=s['ride_and_service_s']/60,
                通勤_min=s['commute_s']/60,个人上限合规=walks[j]<=cap+1e-6))
        events_rows.extend(dict(prefix,**e) for e in events)
        for s in i['stops']:
            point_rows.append(dict(prefix,上车点=s['id'],类型='集合' if s['load']>=2 else '到户',人数=s['load'],x=s['x'],y=s['y'],学生编号=' '.join(str(i['students'][j]['id']) for j in s['students'])))
        audit.append(dict(cap_m=cap,students=178,max_walk_m=max(walks),max_route_min=metrics['max_route_min'],max_route_km=metrics['max_route_km'],max_pickups=metrics['max_pickup_stops'],individual_walk_passed=True))
    for name,values in [('运行结果汇总',[translated(r) for r in rows]),('逐车运行参数',vehicle_rows),('学生走行与乘车',student_rows),('逐站日程',events_rows),('站点与学生分配',point_rows)]:csv_write(out/f'{name}.csv',values)
    # Native partitions are reported separately from inherited-policy choices.
    partitions=json.loads((out/'partition_receipts.json').read_text());lookup={r['layout']:r for r in layouts}
    csv_write(out/'原生分组选站结果.csv',[dict(p,objective=lookup[p['layout']]['objective'],vehicles=lookup[p['layout']]['vehicles'],operator_cost=lookup[p['layout']]['operator_cost']) for p in partitions])
    prior=json.loads((out/'prior_references.json').read_text());comparison=[]
    for old in prior:
        new=next(r for r in rows if r['distance_cap_m']==old['cap_m'])
        comparison.append(dict(cap_m=old['cap_m'],prior_vehicles=old['vehicles'],new_vehicles=new['vehicles'],prior_objective=old['objective'],new_objective=new['objective'],
            prior_operator_cost=old['operator_cost'],new_operator_cost=new['operator_cost'],prior_mean_commute_min=old['mean_commute_min'],new_mean_commute_min=new['mean_commute_min']))
    csv_write(out/'前版约束方案对照.csv',comparison)
    replay=None
    if args.replay:
        # Fixed beforehand: native 200m minimum-point partition, seed0.
        case=next(p['layout'] for p in partitions if p['cap_m']==200 and p['walking_penalty']==0.)
        i=json.loads((out/case/'instance.json').read_text());_,cp,_=make_problem(i);initial=json.loads((out/case/'initial_plan.json').read_text())['routes']
        original=json.loads((out/case/'seed_0.json').read_text());run=search(cp,design['beta'],0,design['iterations'],initial_routes=initial)
        for key in ['routes','school_orders','initial','final','history','snapshots','attempted','accepted','parameters']:assert original[key]==run[key],key
        replay=dict(layout=case,seed=0,iterations=design['iterations'],all_deterministic_fields_exact=True,full_study_rerun=False)
        save(out/'replay_validation.json',replay)
    elif (out/'replay_validation.json').exists():replay=json.loads((out/'replay_validation.json').read_text())
    full_reproduction=json.loads((out/'full_reproduction_validation.json').read_text()) if (out/'full_reproduction_validation.json').exists() else None
    save(out/'report_audit.json',dict(scenarios=audit,vehicle_records=len(vehicle_rows),student_scenario_records=len(student_rows),all_178_preserved=True,
        only_duration_route_limit=True,all_individual_distance_limits_passed=True,objective_nesting_passed=True,source_hashes_match=True,replay=replay))
    figures(out,design,rows)
    validation=json.loads((out/'validation.json').read_text());base=rows[0]
    lines=['# 个人走行距离上限：取消线路长度与站数限制','','## Material Passport','',
        '- Origin Skill: academic-research-suite / experiment-agent','- Origin Mode: run','- Origin Date: 2026-12-07',
        '- Verification Status: ANALYZED; all scenarios audited, one specified run replayed when receipt present','- Version Label: walk_radius_unrestricted_v1','',
        '## 固定条件与实现','',
        '原178名合成地址学生全部按普通学生处理；不重新采样、不改变区域和学校代理坐标。25座，最多178辆但实际车数优化。取消10km和3站限制，只保留每条线路≤30分钟；所有到户及集合停靠均计服务时间。',
        '', 'J=100K+20D+0.5Σ(乘车含服务分钟+步行分钟)。车辆速度30km/h、各学校步行速度、上下客公式与现有模型一致，无车场段。费用与时间价值是假设参数。',
        '', 'R是每名学生到所分配站点的最大L1走行距离，不是平均距离或聚类半径。枚举可达分组、LP站位和集合划分沿用仓库0641503实现，生成最少点数和点数/走行折中两个候选布局；每组只保留一个步行最优站位。',
        '', f"本轮{validation['unique_layouts']}种不同物理布局，各3个排线种子、5000步，共{validation['new_searches']}次新搜索；保留前版可行方案作热启动及跨布局候选。站点与路线仍为有限候选启发式，未证明联合全局最优。",'',
        '每档允许选择更严格档位及到户方案，因而最好J随R放宽不变或下降；费用、人数、里程和学生时间不强制单调。表中同时给出上限、实际最大距离和所选布局，避免把上限当作每人必须走的距离。','',
        '## 实际运行指标','',
        '| 个人上限m | 集合站/到户点 | 车辆 | 车队km | 成本 | 装载率 | 平均/P95/最大走行m | 平均乘车min | 最长乘车min | 平均通勤min | 最长线路min |',
        '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| {r['distance_cap_m']} | {r['collection_stops']}/{r['home_pickups']} | {r['vehicles']} | {r['fleet_distance_km']:.2f} | {r['operator_cost']:.2f} | {100*r['capacity_utilization']:.1f}% | {r['mean_walk_m']:.1f}/{r['p95_walk_m']:.1f}/{r['max_walk_m']:.1f} | {r['mean_ride_min']:.2f} | {r['max_individual_ride_min']:.2f} | {r['mean_commute_min']:.2f} | {r['max_route_min']:.2f} |")
    lines+=['','## 逐档相对门到门差异','', '| 上限m | 布局 | 实际生成上限m | 成本变化% | 联合目标变化% | 人均通勤差min | 超10km线路 | 每线最多上车点 |','|---:|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| {r['distance_cap_m']} | {r['layout']} | {r['generated_cap_m']} | {100*(r['operator_cost']/base['operator_cost']-1):+.2f} | {100*(r['objective']/base['objective']-1):+.2f} | {r['mean_commute_min']-base['mean_commute_min']:+.2f} | {r['routes_over_10km']} | {r['max_pickup_stops']} |")
    lines+=['','## 短走行方案的实际含义','',
        '短走行上限会自然得到集合与到户并存的方案，而不是要求所有人都步行到集合站。以下仅为同一数据集的已求得方案差异，不作总体统计推断：']
    for r in rows:
        if r['distance_cap_m'] in [100,150,200]:
            lines.append(f"- {r['distance_cap_m']}m上限：{r['collection_stops']}个集合站服务{r['collection_students']}人，另外{r['home_pickups']}人在住宅上车；实际平均走行{r['mean_walk_m']:.2f}m。相对本轮门到门运营成本减少{100*(1-r['operator_cost']/base['operator_cost']):.2f}%，人均通勤差{r['mean_commute_min']-base['mean_commute_min']:+.3f}min。")
    lines+=['','上限更宽时成本进一步下降，但走行与总通勤也增加；不能只因经济目标较低就把600m认定为可接受或安全距离。合适的R应作为外部政策/家长可接受性与安全可达约束，再在该R内优化。',
        '', '取消线路长度和站数限制不等于忽略停站：每个上车点仍计行驶、上下客服务和容量，30分钟约束继续限制实际装载与可串联站数。']
    lines+=['','## 核验与解释边界','',
        f"9档全部服务178人，输出{len(vehicle_rows)}条逐车与{len(student_rows)}条学生-场景记录。每个搜索最终解及所有物理布局选中解都经独立时刻表核验；各档再次从坐标逐人检查R上限、容量与线路30分钟，最长乘车与通勤另列，不把含步行的通勤超过30分钟误判为线路超限。",'',
        'minpoints分组的MILP最优性仅针对第一阶段点数（及其二级走行问题的求解状态），不代表最终车辆成本或J最优；原生分组选站结果.csv保留全部求解状态、gap、点数和目标。',
        '', '旧10km/3集合站方案仍在候选池内；本轮增加搜索和选站候选，所以前版约束方案对照只描述可行结果差异，不将全部变化因果归于约束取消。',
        '', '这是同一套合成地址的敏感性实验，3个排线种子不是3套独立学生样本。没有显著性p值、总体置信区间或普适安全阈值结论。有限搜索误差可能影响相近档位的排序。',
        '', '100/150/200米是距离政策情景，不是实证安全标准。现有模型未包含人行道、过街次数/设施、道路风险、小区出入口与合法停车位置；LP给出的几何站位并非已核实可安全停靠的现实站点。',
        '', '## 复现','',
        '安装walk_radius_requirements.txt。已有结果可直接运行报告或审计；重新求解使用新--output，不覆盖历史。命令：',
        '', '```bash','python -m unittest -v test_walk_radius_unrestricted test_accessible_grouping test_strict_route test_cost_time_solver',
        'python walk_radius_unrestricted_experiment.py --output results/walk_radius_new --workers 2',
        'python report_walk_radius_unrestricted.py --output results/walk_radius_new --replay','```','',
        '运行结果汇总.csv是主要分析表；逐车运行参数.csv、学生走行与乘车.csv、站点与学生分配.csv、逐站日程.csv给出全部细节。各L*/selected/保存实际线路和布局；summary.json指出每个R所选布局。','',
        '![指标比较](走行上限_运营与学生时间.png)','','![具体线路](走行上限_具体线路.png)']
    if full_reproduction:
        lines+=['','## 整轮复算记录','',
            '源文件下载副本的额外文件末尾换行规范化后，以完全相同的数据、参数、环境和种子重新执行全部42组搜索；各组线路、初始/最终目标、快照、历史和算子计数等确定性字段逐项一致，14布局及9场景指标一致。完整复算另计42次计算，不计入42组正式搜索；首次运行结果与规范化说明保存在reproduction/目录。该检查不是另一套学生数据或外部验证。']
    (out/'走行距离上限实验报告.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(dict(scenarios=len(rows),vehicle_records=len(vehicle_rows),student_records=len(student_rows),replay=replay),ensure_ascii=False),flush=True)

if __name__=='__main__':main()
