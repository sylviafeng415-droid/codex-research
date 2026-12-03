"""Independently audit and summarize paired 25-seat cost/time density runs."""
from __future__ import annotations
import argparse,hashlib,json,os
from pathlib import Path
import numpy as np
from two_stage import ROOT,SOURCE,Problem,csv_write
from address_density_experiment import save_json
from cost_density_experiment import OUT
from cost_time_experiment import tag,audit_plan,saved_plan
from cost_time_solver import CostParameters,CostTimeProblem,canonical
from report_address_density import FONT
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

METRICS=['vehicles','fleet_distance_km','capacity_utilization','distance_weighted_occupancy','operator_cost',
 'mean_walk_min','mean_ride_min','mean_commute_min','max_individual_ride_min','max_individual_commute_min',
 'objective','student_generalized_min','stops']


def save(out,name,rows):
    save_json(out/f'{name}.json',rows)
    if rows:csv_write(out/f'{name}.csv',rows)


def paired_comparison(door,cluster):
    assert door['students']==cluster['students'] and door['beta']==cluster['beta']
    return dict(label=door['label'],spatial_seed=door['spatial_seed'],students=door['students'],density=door['density'],beta=door['beta'],
        **{f'{k}_saving_pct':100*(door[k]-cluster[k])/door[k] for k in ['objective','operator_cost','fleet_distance_km','mean_commute_min']},
        vehicles_change=cluster['vehicles']-door['vehicles'],max_ride_change_min=cluster['max_individual_ride_min']-door['max_individual_ride_min'],
        cluster_better=cluster['objective']<door['objective']-1e-6,
        tie=abs(cluster['objective']-door['objective'])<=1e-6)


def make_plots(out,summary,pair_summary,design):
    plt.rcParams['axes.unicode_minus']=False
    fig,axes=plt.subplots(2,3,figsize=(14,8),layout='constrained')
    features=[('vehicles','实际用车数 / 辆'),('fleet_distance_km','车队里程 / km'),('operator_cost','运营成本 / 元每早高峰批次'),
        ('mean_commute_min','人均通勤时间 / min'),('max_individual_ride_min','最长个体乘车时间 / min'),('capacity_utilization','容量利用率 / %')]
    for ax,(metric,title) in zip(axes.flat,features):
        for mode,color,marker in [('door','#336B87','o'),('cluster','#CA7B3A','s')]:
            rows=[r for r in summary if r['mode']==mode and r['beta']==.5]
            scale=100 if metric=='capacity_utilization' else 1
            x=[r['density'] for r in rows];y=[r[metric+'_mean']*scale for r in rows];sd=[r[metric+'_sd']*scale for r in rows]
            ax.errorbar(x,y,yerr=sd,color=color,marker=marker,capsize=3,lw=1.4,label='门到门' if mode=='door' else '聚类站点')
        ax.set_title(title,fontproperties=FONT,fontsize=11);ax.set_xlabel('学生密度 / 人每平方公里',fontproperties=FONT)
        ax.grid(axis='y',alpha=.18);ax.legend(prop=FONT,fontsize=8)
    fig.suptitle(f"25座车，联合目标权重β=0.5\n固定{design['area_km2']:.2f} km²区域，{len(design['spatial_seeds'])}组配对地址分布的均值，误差线为样本标准差",fontproperties=FONT,fontsize=14)
    fig.savefig(out/'25座不同密度_运营与通勤对比.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,4.5),layout='constrained')
    for beta,color in zip(design['betas'],['#6E8B6E','#336B87','#9C7956']):
        rows=[r for r in pair_summary if r['beta']==beta]
        ax.errorbar([r['density'] for r in rows],[r['objective_saving_pct_mean'] for r in rows],
            yerr=[r['objective_saving_pct_sd'] for r in rows],marker='o',color=color,capsize=3,label=f'β={beta:g}')
    ax.axhline(0,color='#777777',lw=.8);ax.set_xlabel('学生密度 / 人每平方公里',fontproperties=FONT)
    ax.set_ylabel('聚类较门到门的联合目标节省 / %',fontproperties=FONT)
    ax.set_title(f"正值表示聚类更优，误差线为{len(design['spatial_seeds'])}组配对差异的标准差",fontproperties=FONT,fontsize=11)
    ax.legend();ax.grid(axis='y',alpha=.15);fig.savefig(out/'25座不同密度_权重敏感性.png',dpi=160);plt.close(fig)


def route_plot(out,design):
    ns=[design['counts'][0],design['counts'][len(design['counts'])//2],design['counts'][-1]]
    seed=design['spatial_seeds'][0];fig,axes=plt.subplots(len(ns),2,figsize=(11,14),layout='constrained',squeeze=False)
    for row,n in enumerate(ns):
        for column,mode in enumerate(['door','cluster']):
            folder=out/f'spatial_{seed}'/f'N{n}_{mode}';inst=json.loads((folder/'instance.json').read_text())
            plan=json.loads((folder/'selected'/tag(.5)/'plan.json').read_text());metrics=json.loads((folder/'selected'/tag(.5)/'metrics.json').read_text())
            ax=axes[row,column];xy=np.array([[s['x'],s['y']] for s in inst['stops']]+inst['school_xy'])/1000
            pupils=np.array([[s['x'],s['y']] for s in inst['students']])/1000
            ax.scatter(pupils[:,0],pupils[:,1],s=5,color='#A8AFB4',alpha=.4)
            for v,(route,order) in enumerate(zip(plan['routes'],plan['school_orders'])):
                nodes=route+[len(inst['stops'])+s for s in order]
                ax.plot(xy[nodes,0],xy[nodes,1],lw=.9,color=plt.get_cmap('tab20')(v%20),alpha=.8)
                ax.scatter(xy[route,0],xy[route,1],s=8,facecolors='white',edgecolors=plt.get_cmap('tab20')(v%20))
            school_xy=np.array(inst['school_xy'])/1000;ax.scatter(school_xy[:,0],school_xy[:,1],s=90,color='#B72D45',marker='*',zorder=5)
            ax.set_title(f"N={n}，{'门到门' if mode=='door' else '聚类站点'}，{metrics['vehicles']}辆，{metrics['fleet_distance_km']:.1f}km\n人均通勤{metrics['mean_commute_min']:.1f}min，最长乘车{metrics['max_individual_ride_min']:.1f}min",fontproperties=FONT,fontsize=10)
            bounds=np.array(design['bounds_m'])/1000;ax.set_xlim(bounds[:,0]);ax.set_ylim(bounds[:,1]);ax.set_aspect('equal');ax.grid(alpha=.1)
            ax.set_xlabel('局部东西坐标 / km',fontproperties=FONT);ax.set_ylabel('局部南北坐标 / km',fontproperties=FONT)
    fig.suptitle(f'25座车，β=0.5，空间种子{seed}的实际方案\n连线表示访问顺序，不代表真实道路；不同线路颜色可能重复',fontproperties=FONT,fontsize=13)
    fig.savefig(out/'25座不同密度_线路示例.png',dpi=145);plt.close(fig)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=OUT);args=ap.parse_args();out=args.output
    design=json.loads((out/'design.json').read_text());assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==design['source_sha256']
    selected=[];raw=[];vehicles=[];audited=0;signatures={};home_equivalence={};robustness=[]
    for folder in sorted(out.glob('*/N*_*')):
        inst=json.loads((folder/'instance.json').read_text());params=CostParameters(**inst['cost_parameters'])
        base=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],25,0,params.max_vehicles);problem=CostTimeProblem(base,params)
        key=(inst['label'],len(inst['students']));signature=[(s['id'],s['school'],s['x'],s['y']) for s in inst['students']]
        if key in signatures:assert signature==signatures[key]
        else:signatures[key]=signature
        assert inst['school_xy']==design['school_xy'];assert params.max_vehicles==max(14,2*int(np.ceil(len(inst['students'])/25)))
        assert all(s['wheelchair']==0 and not s['fixed'] for s in inst['students'])
        runs=json.loads((folder/'runs.json').read_text());raw.extend(runs)
        candidates=[canonical(c['routes']) for c in json.loads((folder/'candidate_pool.json').read_text())]
        chosen=[]
        for beta in design['betas']:
            for seed in design['solver_seeds']:
                run=json.loads((folder/f'{tag(beta)}_seed{seed}.json').read_text())
                summary,*_=audit_plan(base,saved_plan(problem,canonical(run['routes']),beta),inst['assignment'],params)
                assert abs(summary['objective']-run['final']['objective'])<1e-6;audited+=1
            plan=json.loads((folder/'selected'/tag(beta)/'plan.json').read_text())
            metrics,route_rows,records,events=audit_plan(base,plan,inst['assignment'],params)
            assert abs(metrics['objective']-min(problem.score(r,beta)['objective'] for r in candidates))<1e-6
            if inst['mode']=='door':assert all(abs(r['walking_s'])<1e-8 for r in records)
            row=dict(label=inst['label'],spatial_seed=inst['spatial_seed'],mode=inst['mode'],density=inst['density'],area_km2=inst['area_km2'],fleet_upper=params.max_vehicles,**metrics)
            selected.append(row);chosen.append(row)
            if beta==.5:
                for r in route_rows:vehicles.append(dict(场景=inst['label'],学生人数=len(inst['students']),学生密度=inst['density'],站点模式='门到门' if inst['mode']=='door' else '聚类',**r))
            values=[r['objective'] for r in runs if r['beta']==beta]
            robustness.append(dict(label=inst['label'],students=len(inst['students']),mode=inst['mode'],beta=beta,
                raw_best=min(values),raw_mean=float(np.mean(values)),raw_spread_pct=100*(max(values)-min(values))/min(values),pool_selected=metrics['objective']))
        assert all(b['operator_cost']>=a['operator_cost']-1e-6 and b['student_generalized_min']<=a['student_generalized_min']+1e-6 for a,b in zip(chosen,chosen[1:]))
        home_equivalence[(inst['label'],len(inst['students']),inst['mode'])]=inst['stops']
    assert audited==design['expected_runs'];assert len(raw)==audited
    pairs=[]
    for label,n in sorted(signatures):
        for beta in design['betas']:
            d=next(r for r in selected if r['label']==label and r['students']==n and r['mode']=='door' and r['beta']==beta)
            c=next(r for r in selected if r['label']==label and r['students']==n and r['mode']=='cluster' and r['beta']==beta)
            if home_equivalence[(label,n,'door')]==home_equivalence[(label,n,'cluster')]:assert abs(d['objective']-c['objective'])<1e-6
            pairs.append(paired_comparison(d,c))
    generated=[r for r in selected if r['spatial_seed'] is not None];summary=[];pair_summary=[]
    for n in design['counts']:
        for beta in design['betas']:
            for mode in ['door','cluster']:
                group=[r for r in generated if r['students']==n and r['beta']==beta and r['mode']==mode]
                assert len(group)==len(design['spatial_seeds'])
                stats=dict(students=n,density=n/design['area_km2'],beta=beta,mode=mode,spatial_replicates=len(group))
                for k in METRICS:
                    values=[r[k] for r in group]
                    stats.update({k+'_mean':float(np.mean(values)),k+'_sd':float(np.std(values,ddof=1)) if len(values)>1 else 0.,k+'_min':min(values),k+'_max':max(values)})
                summary.append(stats)
            pg=[r for r in pairs if r['spatial_seed'] is not None and r['students']==n and r['beta']==beta]
            stat=dict(students=n,density=n/design['area_km2'],beta=beta,replicates=len(pg),cluster_wins=sum(r['cluster_better'] for r in pg),ties=sum(r['tie'] for r in pg))
            for k in ['objective_saving_pct','operator_cost_saving_pct','fleet_distance_km_saving_pct','mean_commute_min_saving_pct']:
                values=[r[k] for r in pg];stat.update({k+'_mean':float(np.mean(values)),k+'_sd':float(np.std(values,ddof=1)) if len(values)>1 else 0.,k+'_min':min(values),k+'_max':max(values)})
            pair_summary.append(stat)
    for name,rows in [('逐场景所选方案',selected),('密度汇总',summary),('逐组配对差异',pairs),('配对差异汇总',pair_summary),('主权重逐车参数',vehicles),('搜索稳健性',robustness),('独立搜索结果',raw)]:save(out,name,rows)
    validation=dict(raw_searches_audited=audited,selected_plans_audited=len(selected),paired_comparisons=len(pairs),all_students_once=True,
        capacity_and_walk_checked=True,paired_populations_identical=True,school_positions_fixed=True,
        costs_and_student_schedules_recomputed=True,common_pool_minima_checked=True,weight_sweep_monotonic=True,
        equal_home_layouts_equal_results=True,global_optimality_proven=False)
    save_json(out/'validation.json',validation)
    make_plots(out,summary,pair_summary,design);route_plot(out,design)
    lines=['# 25座车辆：学生密度与站点模式的联合成本时间实验','',
      '## Material Passport','- Mode: run / paired simulation','- Status: COMPLETED; saved routes independently audited','- Date: 2026-12-01','',
      '## 实验设计',f"固定区域{design['area_km2']:.4f} km²、三处代理校址、25座车辆。人数{design['counts']}，密度=N/固定区域面积。",
      f"每档{len(design['spatial_seeds'])}组学生分布，每组{len(design['solver_seeds'])}个排线种子，β={design['betas']}。",
      '学生按仓库各校地址比例重采样并加入200m高斯扰动，越界反射。相同空间种子不同人数使用嵌套前缀。此实验不是均匀随机分布对照。',
      '原始178人另作baseline，不计入生成场景均值。两种站点模式使用完全相同的人、学校归属和位置。',
      'J=100K+20D+β×Σ(乘车含服务分钟+步行分钟)。β=0.5为主结果，0.25/1为敏感性。金额仅为情景成本，非票价。',
      '每条线路一车一趟。车队上限=max(14,2×ceil(N/25))，同一人数两模式相同。步行上限10分钟，速度延续原学校分组。',
      f"门到门逐户上车；聚类按原两阶段方法生成固定站点布局，再以相同退火求解器排线。每次{design['iterations']}步，主参数实际取值见design.json。",
      '每个场景/站点布局在全部权重与种子的最好快照共同候选池中重新选择。结果不是对独立搜索的目标值取均值。','',
      '## 主结果（β=0.5，五组分布均值）','车辆数为场景均值，实际逐场景整数车数见逐场景所选方案.csv。最长乘车为每组最差个体时间的均值，另保存最大值。','',
      '|人数|密度 人/km²|方式|用车均值|km|容量利用率|运营成本 元|人均通勤 min|最长个体乘车 min|',
      '|---:|---:|---|---:|---:|---:|---:|---:|---:|']
    for r in summary:
        if r['beta']==.5:lines.append(f"|{r['students']}|{r['density']:.3f}|{'门到门' if r['mode']=='door' else '聚类'}|{r['vehicles_mean']:.1f}|{r['fleet_distance_km_mean']:.2f}|{r['capacity_utilization_mean']:.1%}|{r['operator_cost_mean']:.2f}|{r['mean_commute_min_mean']:.2f}|{r['max_individual_ride_min_mean']:.2f}|")
    lines+=['','## 配对差异','节省率=(门到门−聚类)/门到门，逐组计算后求均值。正值表示聚类较低。','',
      '|人数|β|联合目标节省 %|运营成本节省 %|人均通勤节省 %|聚类胜组数|','|---:|---:|---:|---:|---:|---:|']
    for r in pair_summary:lines.append(f"|{r['students']}|{r['beta']:g}|{r['objective_saving_pct_mean']:.2f}|{r['operator_cost_saving_pct_mean']:.2f}|{r['mean_commute_min_saving_pct_mean']:.2f}|{r['cluster_wins']}/{r['replicates']}|")
    lines+=['','## 口径及解释限制',
      '容量利用率=N/(K×25)；里程加权装载率=载客人公里/(25×车队公里)，两者独立输出。最长个体乘车包括其在车上下客服务等待，不含步行。',
      '目标优化学生总通勤时间，不直接最小化最长个体时间。未设置最长乘车硬约束。',
      '密度是固定外包矩形的全域平均值，不能直接等同于局部站点密度。只变更人数，未比较其他服务面积、路网或分布类型。',
      '固定成本100元/车次、20元/km沿用前次论文情景系数。学生时间系数未经标定。无车场段、车辆复用或真实校址路网。',
      '每个场景预算相同，但规模越大求解难度越大。固定聚类布局与有限退火搜索可能影响差异，不能把观测变化全归于密度。',
      '5组分布均值和样本标准差属于描述统计。没有从有限密度点推断唯一临界值或做显著性宣称。',
      f"核验{audited}次独立搜索最终解、{len(selected)}份所选方案、{len(pairs)}对模式比较，全部通过。",'',
      '## 复现','```bash','python cost_density_experiment.py','python report_cost_density.py','python -m unittest -v test_cost_time_solver test_cost_density','```',
      '参数更改请指定新的--output目录。只有重新排线才能更新所选方案；Excel公式只重算固定线路账面值。']
    (out/'25座密度与站点方式对比报告.md').write_text('\n'.join(lines)+'\n')
    save_json(out/'workbook_payload.json',dict(design=design,selected=selected,summary=summary,pairs=pairs,pair_summary=pair_summary,vehicles=vehicles,robustness=robustness,validation=validation))
    print(json.dumps(validation,ensure_ascii=False));print('MAIN_PAIRS',json.dumps([r for r in pair_summary if r['beta']==.5],ensure_ascii=False))


if __name__=='__main__':main()
