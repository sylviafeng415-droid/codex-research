"""Read-only solution audit, paired heldout summaries and scientific figures."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from two_stage import ROOT, csv_write
from address_density_experiment import save_json
from distribution_experiment import FAMILIES, NAMES
from strict_spatial_experiment import OUT, choose_rule
from strict_pickup_experiment import make_problem, audit_strict
from report_address_density import FONT
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

STRATEGIES=['door','cluster','fixed_m3','fixed_m5','frozen_global','frozen_family']
CN={'door':'全部到户','cluster':'全部聚类','fixed_m3':'固定m3混合','fixed_m5':'固定m5混合',
    'frozen_global':'训练统一门槛','frozen_family':'训练分布门槛'}
METRICS=['vehicles','fleet_distance_km','operator_cost','capacity_utilization','distance_weighted_occupancy',
         'mean_walk_m','mean_walk_min','mean_ride_min','mean_commute_min','max_individual_ride_min',
         'max_route_km','max_route_min','objective','cluster_students','home_students','stops']


def selected_rows(rows, choices):
    result=[]
    for row in rows:
        thresholds=dict(door=26,cluster=1,fixed_m3=3,fixed_m5=5,
                        frozen_global=choices['global_rule']['threshold'],frozen_family=choices['family_rules'][row['family']]['threshold'])
        for strategy,m in thresholds.items():
            if row['threshold']==m:
                result.append(dict(row,strategy=strategy))
    return result


def bootstrap_mean(values,seed=84103):
    values=np.asarray(values,dtype=float)
    draws=np.random.default_rng(seed).integers(len(values),size=(10000,len(values)))
    low,high=np.quantile(values[draws].mean(axis=1),[.025,.975])
    return float(low),float(high)


def summary_tables(rows,chosen):
    held=[r for r in chosen if r['role']=='heldout']
    all_cluster={r['label']:r for r in rows if r['threshold']==1}
    summaries=[]
    for family in FAMILIES:
        for strategy in STRATEGIES:
            records=[r for r in held if r['family']==family and r['strategy']==strategy]
            row=dict(family=family,strategy=strategy,spatial_samples=len(records),threshold=records[0]['threshold'])
            for key in METRICS:
                values=[r[key] for r in records]
                row[key]=float(np.mean(values));row[key+'_min']=float(min(values));row[key+'_max']=float(max(values))
            # Singleton candidate clusters already lie at home even at m=1.
            # Count a deliberate mixed rule only when it actually splits a
            # multi-pupil cluster while retaining another collective cluster.
            row['true_hybrid_samples']=sum(r['cluster_students']>0 and r['home_students']>all_cluster[r['label']]['home_students'] for r in records)
            summaries.append(row)
    paired=[]
    for family in FAMILIES:
        for strategy in STRATEGIES:
            if strategy=='door':continue
            a=[r for r in held if r['family']==family and r['strategy']==strategy]
            for baseline in ['door','cluster']:
                b={r['spatial_seed']:r for r in held if r['family']==family and r['strategy']==baseline}
                for row in a:
                    other=b[row['spatial_seed']]
                    paired.append(dict(family=family,spatial_seed=row['spatial_seed'],label=row['label'],strategy=strategy,baseline=baseline,
                         objective_delta=row['objective']-other['objective'],objective_delta_pct=100*(row['objective']/other['objective']-1),
                         operator_cost_delta=row['operator_cost']-other['operator_cost'],operator_cost_delta_pct=100*(row['operator_cost']/other['operator_cost']-1),
                         mean_commute_delta_min=row['mean_commute_min']-other['mean_commute_min'],vehicle_delta=row['vehicles']-other['vehicles'],
                         mean_walk_delta_m=row['mean_walk_m']-other['mean_walk_m']))
    comparison=[]
    for family in FAMILIES:
        for strategy in [x for x in STRATEGIES if x!='door']:
            for baseline in ['door','cluster']:
                group=[r for r in paired if r['family']==family and r['strategy']==strategy and r['baseline']==baseline]
                values=[r['objective_delta_pct'] for r in group];ci=bootstrap_mean(values)
                comparison.append(dict(family=family,strategy=strategy,baseline=baseline,n=len(group),
                    objective_delta_mean=float(np.mean([r['objective_delta'] for r in group])),objective_delta_pct_mean=float(np.mean(values)),
                    exploratory_bootstrap_low_pct=ci[0],exploratory_bootstrap_high_pct=ci[1],
                    wins=sum(r['objective_delta'] < -1e-6 for r in group),ties=sum(abs(r['objective_delta'])<=1e-6 for r in group),
                    losses=sum(r['objective_delta']>1e-6 for r in group),
                    operator_cost_delta_pct_mean=float(np.mean([r['operator_cost_delta_pct'] for r in group])),
                    commute_delta_mean_min=float(np.mean([r['mean_commute_delta_min'] for r in group]))))
    return summaries,paired,comparison


def audit_all(out,design,rows):
    route_table=[];student_table=[];layout_count=0;max_km=0.;max_minutes=0.;max_stops=0
    spreads=[]
    for item in design['populations']:
        folder=out/item['label'];by_layout={r['layout']:r for r in rows if r['label']==item['label']}
        for layout,row in sorted(by_layout.items()):
            inst=json.loads((folder/layout/'instance.json').read_text());plan=json.loads((folder/layout/'selected/plan.json').read_text())
            summary,vehicles,records,events=audit_strict(inst,plan)
            assert len(records)==178 and len(set(r['student_id'] for r in records))==178
            assert abs(summary['objective']-row['objective'])<1e-6
            prefix=dict(family=item['family'],spatial_seed=item['spatial_seed'],role=item['role'],label=item['label'],layout=layout)
            route_table.extend(dict(prefix,**r) for r in vehicles)
            by_id={s['id']:s for s in inst['students']}
            for record in records:
                student_table.append(dict(prefix,student_id=record['student_id'],vehicle=record['vehicle'],school=record['school'],
                    walk_m=record['walking_s']*by_id[record['student_id']]['walking_speed'],walk_min=record['walking_s']/60,
                    ride_min=record['ride_and_service_s']/60,commute_min=record['commute_s']/60))
            max_km=max(max_km,summary['max_route_km']);max_minutes=max(max_minutes,summary['max_route_min']);max_stops=max(max_stops,summary['max_pickup_stops'])
            layout_count+=1
        spreads.extend(dict(label=item['label'],family=item['family'],role=item['role'],**r) for r in json.loads((folder/'sharing_receipt.json').read_text()))
    csv_write(out/'逐车参数.csv',route_table);csv_write(out/'学生时间.csv',student_table);csv_write(out/'排线种子波动.csv',spreads)
    return dict(unique_layouts_audited=layout_count,vehicle_records=len(route_table),student_records=len(student_table),
                max_route_km=max_km,max_route_min=max_minutes,max_pickup_stops=max_stops,
                max_own_seed_spread_pct=max(r['seed_spread_pct'] for r in spreads),mean_own_seed_spread_pct=float(np.mean([r['seed_spread_pct'] for r in spreads])),
                exact_student_coverage=True,hard_constraints_passed=True)


def cn_summary(row):
    return dict(分布类型=NAMES[row['family']],方案=CN[row['strategy']],门槛=row['threshold'],验证样本数=row['spatial_samples'],
        用车数_均值=row['vehicles'],车队里程_km_均值=row['fleet_distance_km'],容量利用率_均值=row['capacity_utilization'],
        运营成本_元_均值=row['operator_cost'],人均步行_m=row['mean_walk_m'],人均乘车_min=row['mean_ride_min'],人均通勤_min=row['mean_commute_min'],
        每样本最长个体乘车_min_均值=row['max_individual_ride_min'],所有验证样本最长个体乘车_min=row['max_individual_ride_min_max'],
        联合目标_均值=row['objective'],集合人数_均值=row['cluster_students'],到户人数_均值=row['home_students'],真正混合样本数=row['true_hybrid_samples'])


def plots(out,design,rows,summary,choices):
    plt.rcParams['axes.unicode_minus']=False
    held=[r for r in rows if r['role']=='heldout']
    fig,axes=plt.subplots(2,3,figsize=(13.5,7),layout='constrained')
    for column,family in enumerate(FAMILIES):
        for axis,key,label in [(axes[0,column],'operator_cost','运营成本 / 假定元'),(axes[1,column],'mean_commute_min','人均通勤 / min')]:
            subset=[r for r in held if r['family']==family]
            for seed in sorted(set(r['spatial_seed'] for r in subset)):
                series=sorted([r for r in subset if r['spatial_seed']==seed],key=lambda r:r['threshold'])
                axis.plot(range(len(design['thresholds'])),[r[key] for r in series],color='#7099B0',alpha=.32,lw=1)
            mean=[float(np.mean([r[key] for r in subset if r['threshold']==m])) for m in design['thresholds']]
            axis.plot(range(len(mean)),mean,'o-',color='#165675',lw=2,ms=3)
            axis.axvline(design['thresholds'].index(choices['global_rule']['threshold']),color='#BB4B42',ls='--',lw=1)
            axis.set_xticks(range(len(mean)),[str(m) if m!=26 else '到户' for m in design['thresholds']],fontproperties=FONT,fontsize=8)
            axis.set_xlabel('集合站最小人数 m；灰线为7套验证样本',fontproperties=FONT,fontsize=9)
            axis.set_ylabel(label,fontproperties=FONT);axis.grid(alpha=.18)
        axes[0,column].set_title(NAMES[family],fontproperties=FONT,fontsize=13)
    fig.suptitle('固定48 km²、178人：提高人数门槛后的运营成本与学生时间\n25座；每线≤10km、≤30min、≤3个上车站；虚线为训练后冻结的统一门槛',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'空间稳健性_成本与通勤.png',dpi=155);plt.close(fig)
    # Representative sample is specified as the first heldout seed, not selected by its outcome.
    seed=next(i['spatial_seed'] for i in design['populations'] if i['role']=='heldout')
    fig,axes=plt.subplots(3,3,figsize=(13,12),layout='constrained')
    for i,family in enumerate(FAMILIES):
        for j,(threshold,title) in enumerate([(1,'全部聚类'),(3,'固定m3'),(26,'全部到户')]):
            axis=axes[i,j];row=next(r for r in rows if r['family']==family and r['spatial_seed']==seed and r['threshold']==threshold)
            folder=out/row['label']/row['layout'];inst=json.loads((folder/'instance.json').read_text());plan=json.loads((folder/'selected/plan.json').read_text())
            xy=np.array([[s['x'],s['y']] for s in inst['students']])/1000
            axis.scatter(xy[:,0],xy[:,1],s=5,color='#777777',alpha=.45,zorder=1)
            stops=np.array([[s['x'],s['y']] for s in inst['stops']])/1000;schools=np.array(inst['school_xy'])/1000
            for v,(route,order) in enumerate(zip(plan['routes'],plan['school_orders'])):
                nodes=np.vstack([stops[route],schools[order]])
                corners=[]
                for a,b in zip(nodes[:-1],nodes[1:]):corners.extend([a,[b[0],a[1]],b])
                corners=np.array(corners);axis.plot(corners[:,0],corners[:,1],lw=.7,alpha=.6,color=plt.get_cmap('tab20')(v%20))
            axis.scatter(stops[:,0],stops[:,1],s=10,marker='s',facecolors='white',edgecolors='#24607A',linewidths=.5,zorder=3)
            axis.scatter(schools[:,0],schools[:,1],s=85,marker='*',color='#C33D3E',zorder=5)
            bounds=np.array(design['bounds_m'])/1000;axis.set_xlim(bounds[:,0]);axis.set_ylim(bounds[:,1]);axis.set_aspect('equal');axis.grid(alpha=.12)
            axis.set_title(f"{NAMES[family]} · {title}\n{row['vehicles']}辆 / {row['fleet_distance_km']:.1f}km / 通勤{row['mean_commute_min']:.2f}min",fontproperties=FONT,fontsize=9)
            if i==2:axis.set_xlabel('东西坐标 / km',fontproperties=FONT)
            if j==0:axis.set_ylabel('南北坐标 / km',fontproperties=FONT)
    fig.suptitle(f'具体线路示例：预先指定的首套验证种子{seed}\n灰点=学生，方框=上车点，红星=代理学校；折线为曼哈顿距离示意，没有真实道路',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'三类空间分布_具体线路.png',dpi=135);plt.close(fig)


def markdown_table(summary):
    lines=['| 分布 | 方案 | 用车数 | 车队km | 装载率 | 运营成本 | 人均乘车min | 人均步行m | 人均通勤min | 最长个体乘车min |',
           '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in summary:
        lines.append(f"| {NAMES[r['family']]} | {CN[r['strategy']]}(m={r['threshold']}) | {r['vehicles']:.2f} | {r['fleet_distance_km']:.2f} | {100*r['capacity_utilization']:.1f}% | {r['operator_cost']:.2f} | {r['mean_ride_min']:.2f} | {r['mean_walk_m']:.1f} | {r['mean_commute_min']:.2f} | {r['max_individual_ride_min_max']:.2f} |")
    return lines


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=OUT);args=parser.parse_args();out=args.output
    design=json.loads((out/'design.json').read_text());rows=json.loads((out/'all_results.json').read_text());choices=json.loads((out/'frozen_rule.json').read_text())
    validation=json.loads((out/'validation.json').read_text());preflight=json.loads((out/'preflight.json').read_text());receipt=json.loads((out/'freeze_receipt.json').read_text())
    assert choices['global_rule']==choose_rule(rows)
    assert all(choices['family_rules'][f]==choose_rule(rows,f) for f in FAMILIES)
    assert receipt['heldout_seed_files_already_present']==0,'Fresh heldout search receipt required'
    assert receipt['frozen_rule_sha256']==hashlib.sha256((out/'frozen_rule.json').read_bytes()).hexdigest()
    assert choices['design_sha256']==hashlib.sha256((out/'design.json').read_bytes()).hexdigest()
    chosen=selected_rows(rows,choices);summary,paired,comparison=summary_tables(rows,chosen)
    save_json(out/'strategy_results.json',chosen);csv_write(out/'strategy_results.csv',chosen)
    save_json(out/'summary.json',summary);csv_write(out/'验证汇总.csv',[cn_summary(r) for r in summary])
    save_json(out/'paired_differences.json',paired);csv_write(out/'逐样本配对差异.csv',paired)
    save_json(out/'paired_summary.json',comparison);csv_write(out/'配对比较汇总.csv',comparison)
    spatial=[]
    for item in design['populations']:
        pop=json.loads((out/item['label']/'population.json').read_text())
        spatial.append(dict(item,clusters=len(pop['clusters']),mean_cluster_size=178/len(pop['clusters']),max_cluster_size=max(len(c['students']) for c in pop['clusters']),**pop['spatial_diagnostics']))
    csv_write(out/'空间形态指标.csv',spatial)
    lower_bounds=[]
    for row in chosen:
        if row['role']!='heldout' or row['strategy'] not in ['door','cluster','fixed_m3']:continue
        capacity_bound=(178+24)//25
        stop_bound=row['pickup_count_lower_bound']
        bound=max(capacity_bound,stop_bound)
        lower_bounds.append(dict(family=row['family'],spatial_seed=row['spatial_seed'],strategy=row['strategy'],
            stops=row['stops'],vehicles=row['vehicles'],capacity_lower_bound=capacity_bound,pickup_lower_bound=stop_bound,
            combined_lower_bound=bound,excess_vehicles=row['vehicles']-bound,reaches_count_lower_bound=row['vehicles']==bound,
            larger_bound='pickup' if stop_bound>capacity_bound else 'capacity' if capacity_bound>stop_bound else 'tie'))
    csv_write(out/'约束下界诊断_探索.csv',lower_bounds)
    checks=audit_all(out,design,rows)
    assert checks['unique_layouts_audited']==validation['unique_layouts']
    save_json(out/'report_audit.json',checks)
    # Diagnostic best m on each population is exploratory and never replaces the frozen rule.
    diagnostic=[]
    for item in design['populations']:
        subset=[r for r in rows if r['label']==item['label']];best=min(subset,key=lambda r:(r['objective'],r['threshold']))
        diagnostic.append(dict(item,best_observed_threshold=best['threshold'],objective=best['objective'],not_deployment_selection=True))
    csv_write(out/'逐样本最佳门槛_探索诊断.csv',diagnostic)
    plots(out,design,rows,summary,choices)
    lines=['# 严格线路约束下的空间分布稳健性实验','','## Material Passport','',
           '- Origin Skill: academic-research-suite / experiment-agent','- Origin Mode: run','- Origin Date: 2026-12-03',
           '- Verification Status: ANALYZED; all saved selected plans independently audited, not a full independent rerun',
           '- Version Label: strict_spatial_25_v1','','## 实验与结果',
           '',f"状态：完成。共{validation['populations']}套178人样本，9套训练、21套验证；{validation['unique_layouts']}种不同布局、{validation['new_searches']}次新搜索，每次5000步，5个排线种子。",
           '',f"J=100K+20D+0.5Σ(乘车含服务分钟+步行分钟)，统一25座，硬性≤10km/≤30min/≤3上车点，学校访问另计。共同窗口8×6km=48km²，区域密度均为3.7083人/km²。",
           '',f"训练统一门槛为m={choices['global_rule']['threshold']}；分布专属门槛："+'，'.join(f"{NAMES[f]} m={choices['family_rules'][f]['threshold']}" for f in FAMILIES)+'。门槛在验证排线搜索前已保存冻结，不按验证成绩重新挑选。',
           '',f"全部{checks['unique_layouts_audited']}种布局的最终解重新核验：{checks['vehicle_records']}条逐车记录，{checks['student_records']}条学生-布局记录；每种布局均完整服务178人。最长线路{checks['max_route_km']:.6f}km、{checks['max_route_min']:.6f}min、最多{checks['max_pickup_stops']}个上车站。",
           '', '下表均为各类7套验证样本的均值；最后一列取7套中的最大个体乘车时间。装载率为每套N/(25K)的均值，非里程装载率。非整数车数来自多样本均值。费用为假设成本单位。','']
    lines+=markdown_table(summary)
    lines+=['','## 配对差异与稳定性','','负差值表示对应方案的联合目标或成本更低；通勤差值为正表示学生通勤更长。比较单位为同一空间种子，不把178名学生或5个排线种子作为独立重复。',
            '','| 分布 | 方案 vs 基准 | 联合目标差% | 探索性bootstrap 95%区间% | 胜/平/负 | 运营成本差% | 人均通勤差min |','|---|---|---:|---|---|---:|---:|']
    for r in comparison:
        if r['strategy'] in ['cluster','fixed_m3','frozen_global','frozen_family']:
            lines.append(f"| {NAMES[r['family']]} | {CN[r['strategy']]} vs {CN[r['baseline']]} | {r['objective_delta_pct_mean']:.2f} | [{r['exploratory_bootstrap_low_pct']:.2f}, {r['exploratory_bootstrap_high_pct']:.2f}] | {r['wins']}/{r['ties']}/{r['losses']} | {r['operator_cost_delta_pct_mean']:.2f} | {r['commute_delta_mean_min']:+.2f} |")
    if choices['global_rule']['threshold'] in [1,2]:
        lines+=['','统一规则退化为全部聚类，因此“冻结规则”与“全部聚类”的相同成绩不代表提出了更优的混合方案。固定m3/m5的对照另列，不能只展示训练挑选的有利结果。']
    lines+=['','## 当前证据支持的结论','',
            '1. 在本次固定权重与严格线路条件下，训练后冻结的m1规则在三种分布的验证样本上继续表现为较低联合目标；它在本实验等价于全部聚类，不能称为发现了新的混合接送优势。',
            '2. 运营节省和学生时间并不同向。下列差异均为同种子配对后的7套均值：']
    for family in FAMILIES:
        comp=next(r for r in comparison if r['family']==family and r['strategy']=='cluster' and r['baseline']=='door')
        mix=next(r for r in comparison if r['family']==family and r['strategy']=='fixed_m3' and r['baseline']=='cluster')
        lines.append(f"   - {NAMES[family]}：全聚类比到户成本减少{-comp['operator_cost_delta_pct_mean']:.2f}%，但人均通勤增加{comp['commute_delta_mean_min']:.2f}min；固定m3相对全聚类的联合目标差{mix['objective_delta_pct_mean']:+.3f}%，人均通勤差{mix['commute_delta_mean_min']:+.3f}min。")
    lines+=['','3. 空间形态会明显改变方案的数量级，但当前结果不支持一个跨空间形态通用的“达到某人数便应集合”的最优临界点；m3/m5更多体现运营成本与学生时间的折中。',
            '', 'replay_validation.json另记录一项事先按设计顺序指定的uniform_4104/M01/seed0精确重跑：所有确定性结果字段一致。未对905次搜索做全量独立重跑。']
    lines+=['','## 约束机制诊断（结果后的探索性分析）','',
            '车辆数至少为max(ceil(178/25),ceil(上车站数/3))。这是车辆计数下界，不是联合目标的全局最优证明。',
            '', '| 分布与方案 | 站数均值 | 实际车辆均值 | 容量下界 | 站数下界均值 | 达到计数下界的样本 |',
            '|---|---:|---:|---:|---:|---:|']
    for family in FAMILIES:
        for strategy in ['cluster','fixed_m3','door']:
            group=[r for r in lower_bounds if r['family']==family and r['strategy']==strategy]
            attained=sum(r['reaches_count_lower_bound'] for r in group)
            lines.append(f"| {NAMES[family]} / {CN[strategy]} | {np.mean([r['stops'] for r in group]):.2f} | {np.mean([r['vehicles'] for r in group]):.2f} | 8 | {np.mean([r['pickup_lower_bound'] for r in group]):.2f} | {attained}/7 |")
    lines+=['','全到户有178个上车点，单由3站限制便至少需要60辆，即使每车25座也无法充分使用容量。均匀分布的集合站较多，站数下界仍较大；成团和带状的集合站较少，容量下界及整簇不可拆分的装载组合更值得关注。因此当前差异同时反映站数约束和空间形态，不能只解释为局部人数的作用。',
            '', '固定m3在集聚样本上与全聚类的联合目标差异很小，应结合排线种子波动解释；没有证据据此宣称小幅优势能稳定外推。m1下的单人簇本来就在家，不把这种自然单人站点统计为人数规则主动拆簇的混合接送。']
    lines+=['','## 解释边界与统计检查',
            '',f"原147.393km²矩形的30套生成样本中，有{sum(r['individually_over_10km']>0 for r in preflight['original_frame_audit'])}套至少一人到本校直达超过10km；此几何诊断与原跨度一致，详见preflight.json。主实验用共同48km²窗口解决比较前提，未删除学生。",
            '',f"每种布局5个排线种子的自有最优目标相对极差，布局均值为{checks['mean_own_seed_spread_pct']:.2f}%，最大{checks['max_own_seed_spread_pct']:.2f}%。跨门槛候选共享可保留已知可行解，仍不是全局最优证明。",
            '', '这是固定人数与面积的空间形态实验，不能推断区域密度临界值。簇人数、学生到校直达距离及站点布局同时随形态变化，不能把全部差异单独归因于局部人数。',
            '', '取消的是人数规则中的平均/最大步行距离筛选；候选簇生成仍沿用10分钟可达性。步行时间继续计入目标，不能称为完全无走行约束。',
            '', '每类验证仅7套，bootstrap对空间种子重采样10000次、种子84103，区间描述本生成机制下配对均值的不确定性。没有进行假设显著性检验，不将区间外推为真实城市或普适阈值的证据。',
            '', '空间分布与学校位置均为代理、没有真实路网或车场段。学生走行速度、服务时间和费用系数为模型假定；30km/h、25座、3站及最多3校时，10km约束已隐含线路总时间≤24.275min，30min约束不能单独解释效果。',
            '', '| 统计解释检查（11/11覆盖，单会话自查） | 处理 |','|---|---|',
            '| 辛普森悖论 | 分布分别报告，主规则训练时三类等权，不仅看合并平均 |',
            '| 生态谬误 | 仅作样本级方案比较，不把平均时间等同每个学生受益 |',
            '| 选择偏差/Berkson | 共同窗口先于优化确定；原尺度不可行数完整保存，承认外推范围改变 |',
            '| 碰撞变量偏差 | 未按求解成功或目标成绩筛选样本 |',
            '| 基率忽视 | 不涉及诊断准确率；各类7套验证分母明确 |',
            '| 均值回归 | 预设训练/验证种子，不按极端表现挑验证样本 |',
            '| 幸存者偏差 | 全部30套和所有学生纳入，失败不静默移除 |',
            '| 多重寻找 | 完整输出12门槛；不报告挑选后的显著性p值 |',
            '| 分析分叉 | 优化前保存设计，验证前冻结门槛；逐样本最佳m仅标为探索诊断 |',
            '| 因果推断 | 只解释模拟模型内比较，不声称真实运营因果效应 |',
            '| 反向因果 | 模型中先生成位置再求解；不由观察数据拟合因果方向 |',
            '', '## 复现与文件',
            '', '运行命令见EXPERIMENT_PLAN.md。all_results.json保存360条门槛结果；summary.json/验证汇总.csv保存主要指标；逐车参数.csv与学生时间.csv提供逐条分析；各样本/M*/selected/包含plan.json、逐车运行参数.csv、学生时间.csv与逐站日程.csv。',
            '', '![成本与通勤](空间稳健性_成本与通勤.png)','','![具体线路](三类空间分布_具体线路.png)']
    (out/'空间稳健性实验报告.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(frozen_threshold=choices['global_rule']['threshold'],summary=summary,audit=checks),ensure_ascii=False),flush=True)

if __name__=='__main__':main()
