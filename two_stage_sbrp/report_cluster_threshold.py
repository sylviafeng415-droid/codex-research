"""Audit threshold experiments and report the frozen rule on held-out samples."""
from __future__ import annotations
import argparse,hashlib,json,os
from pathlib import Path
import numpy as np
from two_stage import ROOT,SOURCE,Problem,csv_write
from address_density_experiment import save_json
from cost_time_solver import CostParameters,CostTimeProblem,canonical
from cost_time_experiment import saved_plan,audit_plan
from cluster_threshold_experiment import OUT,threshold_layout,signature,transfer_plan
from report_address_density import FONT
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def chinese(r):
    return dict(样本=r['label'],人数门槛=r['threshold'],集合站数=r['cluster_stops'],集合接送人数=r['cluster_students'],
        门到门人数=r['home_students'],总上车站数=r['stops'],实际用车数=r['vehicles'],车队里程_km=r['fleet_distance_km'],
        容量利用率=r['capacity_utilization'],里程加权装载率=r['distance_weighted_occupancy'],运营成本_元=r['operator_cost'],
        人均乘车_min=r['mean_ride_min'],人均步行_min=r['mean_walk_min'],人均通勤_min=r['mean_commute_min'],
        最长个体乘车_min=r['max_individual_ride_min'],最长个体通勤_min=r['max_individual_commute_min'],
        联合目标值_元=r['objective'],学生总乘车_人min=r['student_ride_min'],学生总步行_人min=r['student_walk_min'],物理布局=r['layout'])


def plots(out,design,rows,chosen):
    plt.rcParams['axes.unicode_minus']=False
    training=[r for r in rows if r['label']=='original'];fig,axes=plt.subplots(2,3,figsize=(13,7),layout='constrained')
    for ax,(key,title) in zip(axes.flat,[('objective','联合目标 / 情景元'),('operator_cost','运营成本 / 元'),('vehicles','实际用车数 / 辆'),
        ('fleet_distance_km','车队里程 / km'),('mean_commute_min','人均通勤时间 / min'),('max_individual_ride_min','最长个体乘车 / min')]):
        x=[r['threshold'] for r in training];y=[r[key] for r in training]
        ax.plot(x,y,'o-',color='#336B87',ms=4);ax.axvline(chosen,color='#B72D45',ls='--',lw=1)
        best=next(r for r in training if r['threshold']==chosen);ax.scatter(chosen,best[key],s=90,marker='*',color='#B72D45',zorder=5)
        ax.set_xticks(design['thresholds']);ax.grid(axis='y',alpha=.17);ax.set_title(title,fontproperties=FONT,fontsize=11)
        ax.set_xlabel('候选簇达到m人时使用集合站',fontproperties=FONT)
    fig.suptitle(f'原始178名学生，25座车，β={design["beta"]:g}，红线为原始样本所选门槛m={chosen}\n每个物理布局均重新排线；固定同一套候选簇，相同布局共享结果',fontproperties=FONT,fontsize=13)
    fig.savefig(out/'聚类人数门槛_原始样本结果.png',dpi=155,bbox_inches='tight');plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,4.5),layout='constrained')
    for item,color in zip(design['populations'],['#233B50','#CA7B3A','#768966']):
        rr=[r for r in rows if r['label']==item['label']];door=next(r for r in rr if r['home_students']==design['students'])
        ax.plot([r['threshold'] for r in rr],[100*(door['objective']-r['objective'])/door['objective'] for r in rr],
            'o-',label='原始样本' if item['label']=='original' else item['label'].replace('validation_','验证样本'),color=color,ms=4)
    ax.axvline(chosen,color='#B72D45',ls='--',lw=1);ax.axhline(0,color='#999999',lw=.7)
    ax.set_xticks(design['thresholds']);ax.set_xlabel('候选簇达到m人时使用集合站',fontproperties=FONT)
    ax.set_ylabel('相对本样本全部门到门的联合目标节省 / %',fontproperties=FONT)
    ax.set_title('验证样本仅检验原始样本选出的门槛，不重新选择应用门槛',fontproperties=FONT,fontsize=11)
    ax.legend(prop=FONT);ax.grid(axis='y',alpha=.15);fig.savefig(out/'聚类人数门槛_样本验证.png',dpi=160,bbox_inches='tight');plt.close(fig)
    population=json.loads((out/'original/population.json').read_text());stats=population['cluster_statistics']
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout='constrained')
    n=np.array([r['服务人数'] for r in stats]);walk=np.array([r['平均步行_min'] for r in stats])
    sizes,counts=np.unique(n,return_counts=True);axes[0].bar(sizes,counts,color='#336B87');axes[0].set_xticks(sizes)
    axes[0].set_xlabel('每簇学生人数',fontproperties=FONT);axes[0].set_ylabel('候选簇数量',fontproperties=FONT)
    axes[1].scatter(n,walk,s=35,color='#336B87',alpha=.7);axes[1].set_xlabel('每簇学生人数',fontproperties=FONT)
    axes[1].set_ylabel('到候选站的平均步行 / min',fontproperties=FONT);axes[1].set_xticks(sizes)
    fig.suptitle('原始样本的固定候选簇：人数和步行代价是不同指标',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'固定候选簇_人数与步行.png',dpi=160,bbox_inches='tight');plt.close(fig)
    door=next(r for r in training if r['home_students']==design['students']);all_cluster=training[0];rule=next(r for r in training if r['threshold']==chosen)
    fig,axes=plt.subplots(1,3,figsize=(13,6.5),layout='constrained')
    for ax,(name,r) in zip(axes,[('全部门到门',door),('全部聚类',all_cluster),(f'所选门槛m={chosen}',rule)]):
        folder=out/'original'/r['layout'];inst=json.loads((folder/'instance.json').read_text());plan=json.loads((folder/'selected/plan.json').read_text())
        xy=np.array([[s['x'],s['y']] for s in inst['stops']]+inst['school_xy'])/1000;school=np.array(inst['school_xy'])/1000
        pupils=np.array([[s['x'],s['y']] for s in inst['students']])/1000;ax.scatter(pupils[:,0],pupils[:,1],s=6,color='#AEB5BB',alpha=.5)
        for v,(route,order) in enumerate(zip(plan['routes'],plan['school_orders'])):
            nodes=route+[len(inst['stops'])+s for s in order];color=plt.get_cmap('tab20')(v%20)
            ax.plot(xy[nodes,0],xy[nodes,1],color=color,lw=1.1);ax.scatter(xy[route,0],xy[route,1],s=9,facecolor='white',edgecolor=color)
        ax.scatter(school[:,0],school[:,1],marker='*',s=100,color='#B72D45',zorder=6)
        ax.set_title(f"{name}\n{r['vehicles']}辆，{r['fleet_distance_km']:.1f}km\n成本{r['operator_cost']:.0f}元，人均通勤{r['mean_commute_min']:.1f}min",fontproperties=FONT,fontsize=10)
        bounds=np.array(design['bounds_m'])/1000;ax.set_xlim(bounds[:,0]);ax.set_ylim(bounds[:,1]);ax.set_aspect('equal');ax.grid(alpha=.12)
        ax.set_xlabel('局部东西坐标 / km',fontproperties=FONT);ax.set_ylabel('局部南北坐标 / km',fontproperties=FONT)
    fig.suptitle('原始178人的实际线路方案，连线仅示意访问顺序，不是真实道路\n若所选门槛对应全部聚类，两图会相同',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'聚类人数门槛_线路对比.png',dpi=155,bbox_inches='tight');plt.close(fig)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=OUT);args=ap.parse_args();out=args.output
    design=json.loads((out/'design.json').read_text());assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==design['source_sha256']
    rows=json.loads((out/'all_threshold_results.json').read_text());frozen=json.loads((out/'frozen_threshold.json').read_text());chosen=frozen['threshold']
    raw_count=0;selected_count=0;vehicle_rows=[];student_rows=[];run_rows=[];signatures={};cluster_rows=[]
    for item in design['populations']:
        folder=out/item['label'];pop=json.loads((folder/'population.json').read_text());local=[r for r in rows if r['label']==item['label']]
        assert len(local)==len(design['thresholds'])
        for stat in pop['cluster_statistics']:cluster_rows.append(dict(样本=item['label'],**stat))
        for name in sorted(set(r['layout'] for r in local)):
            f=folder/name;inst=json.loads((f/'instance.json').read_text());params=CostParameters(**inst['cost_parameters'])
            assert inst['students']==pop['students'];assert inst['school_xy']==design['school_xy'];assert params.max_vehicles==14
            base=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],25,0,params.max_vehicles);cp=CostTimeProblem(base,params)
            for seed in design['solver_seeds']:
                run=json.loads((f/f'seed_{seed}.json').read_text());summary,*_=audit_plan(base,saved_plan(cp,canonical(run['routes']),design['beta']),inst['assignment'],params)
                assert abs(summary['objective']-run['final']['objective'])<1e-6;raw_count+=1
                run_rows.append(dict(样本=item['label'],布局=name,排线种子=seed,联合目标值=summary['objective'],实际用车数=summary['vehicles']))
            plan=json.loads((f/'selected/plan.json').read_text());summary,vehicles,students,events=audit_plan(base,plan,inst['assignment'],params)
            pool=json.loads((f/'shared_candidate_pool.json').read_text())
            assert abs(summary['objective']-min(cp.score(canonical(c['routes']),design['beta'])['objective'] for c in pool))<1e-6;selected_count+=1
            thresholds=[r['threshold'] for r in local if r['layout']==name];representative=min(thresholds)
            for r in local:
                if r['layout']==name:
                    rebuilt,a=threshold_layout(pop['students'],pop['clusters'],r['threshold'])
                    assert signature(rebuilt)==signature(inst['stops']) and a==inst['assignment']
                    for k in summary:assert r[k]==summary[k] or (isinstance(r[k],(float,int)) and abs(r[k]-summary[k])<1e-6)
            for v in vehicles:vehicle_rows.append(dict(样本=item['label'],物理布局=name,对应人数门槛=','.join(map(str,thresholds)),**v))
            for s in students:student_rows.append(dict(样本=item['label'],物理布局=name,对应人数门槛=','.join(map(str,thresholds)),**s))
        door=next(r for r in local if r['home_students']==len(pop['students']))
        assert door['mean_walk_min']==0 and door['stops']==len(pop['students'])
        assert local[0]['layout']==local[1]['layout'],'Threshold 1/2 must be equivalent when singleton is home'
        for a in local:
            for b in local:
                if a['layout']==b['layout']:assert a['objective']==b['objective']
    train=[r for r in rows if r['label']=='original'];assert chosen==min(train,key=lambda r:(r['objective'],r['threshold']))['threshold']
    comparisons=[]
    for item in design['populations']:
        local=[r for r in rows if r['label']==item['label']];door=next(r for r in local if r['home_students']==design['students']);cluster=local[0];rule=next(r for r in local if r['threshold']==chosen)
        assert next(r for r in frozen['results'] if r['label']==item['label'])['objective']==rule['objective']
        best=min(local,key=lambda r:(r['objective'],r['threshold']))
        for label,r in [('全部门到门',door),('全部聚类',cluster),('原始样本选定门槛',rule)]:
            comparisons.append(dict(方案=label,**chinese(r),相对门到门目标节省率=(door['objective']-r['objective'])/door['objective'],
                相对全部聚类目标节省率=(cluster['objective']-r['objective'])/cluster['objective'],
                本样本扫描最优门槛_仅诊断=best['threshold'],应用门槛相对本样本最好差距=(rule['objective']-best['objective'])/best['objective']))
    validation=dict(raw_searches_audited=raw_count,unique_selected_layouts_audited=selected_count,threshold_results=len(rows),
        all_students_once=True,capacity_walk_and_fleet_checked=True,original_clusters_fixed=True,equivalent_layouts_equal=True,
        shared_pool_minima_checked=True,original_selected_threshold=chosen,heldout_rule_not_reselected=True,
        costs_and_student_schedules_recomputed=True,global_optimality_proven=False)
    receipt=json.loads((out/'run_receipt.json').read_text());assert raw_count==receipt['independent_searches'] and selected_count==receipt['unique_layouts']
    exports=[('全部门槛结果',[chinese(r) for r in rows]),('基准与固定门槛对比',comparisons),('全部布局逐车参数',vehicle_rows),
        ('全部布局学生时间',student_rows),('候选簇人数与步行',cluster_rows),('独立搜索结果',run_rows)]
    for name,records in exports:save_json(out/f'{name}.json',records);csv_write(out/f'{name}.csv',records)
    save_json(out/'validation.json',validation);plots(out,design,rows,chosen)
    lines=['# 聚类服务人数门槛与接送方式：25座简单实验','',
        '## Material Passport','- Mode: run / fixed-population threshold experiment','- Date: 2026-12-02',
        '- Status: COMPLETED; schedules and cost independently audited','',
        '## 设计',f"仓库原始{design['students']}名合成地址学生，全部作为普通学生。25座车、车队上限14辆、固定三处代理校址。",
        '每个样本只聚类一次，保持簇成员和中心不变。n_j≥m且n_j>1时集合上车，其余学生在家上车。m=1和2的物理布局完全相同。',
        f"扫描m={design['thresholds']}。每种独立物理布局{len(design['solver_seeds'])}个随机种子，每次{design['iterations']}步模拟退火。",
        '目标J=fK+cD+βΣ(乘车含服务分钟+η步行分钟)。',
        f"f={design['cost_parameters']['fixed_per_bus_trip']:g}元/车次，c={design['cost_parameters']['variable_per_km']:g}元/km，β={design['beta']:g}元/人分钟，η=1。均为前次实验的情景参数。",
        '原始样本用于选择门槛，完全相同目标值选较小门槛。两组178人验证样本按学校比例从仓库地址重采样，加200m高斯扰动，边界反射；保持校址不变。',
        '验证样本应用原始样本选出的门槛，不重新选门槛；样本内最好门槛仅作诊断，不用于报告中的应用方案。',
        '相同物理布局只求解一次。每种布局在自己的最好快照外，接收其他门槛下容量可行且目标簇未跨车的映射候选，并重新计算学校顺序和目标值。',
        '映射为逐户时按簇内学生索引展开，映射为集合站时保留首次出现位置。目标簇学生若分处不同车辆则拒绝映射。此候选复用旨在减少随机排线差异，不保证全局最优。','',
        '## 原始样本的门槛扫描','|门槛m|集合接送人数|在家上车人数|上车站数|用车|里程km|容量利用率|运营成本元|人均步行min|人均通勤min|最长乘车min|联合目标|',
        '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in train:lines.append(f"|{r['threshold']}|{r['cluster_students']}|{r['home_students']}|{r['stops']}|{r['vehicles']}|{r['fleet_distance_km']:.2f}|{r['capacity_utilization']:.1%}|{r['operator_cost']:.2f}|{r['mean_walk_min']:.2f}|{r['mean_commute_min']:.2f}|{r['max_individual_ride_min']:.2f}|{r['objective']:.2f}|")
    lines+=['',f'原始样本选出m={chosen}。m=1和2的物理方案相同，所以不能识别一个唯一的1人临界值；它只表示本次保留2人及以上候选集合站的方案更好。该结果不代表普遍人数临界值。','',
        '## 原始及验证样本的固定门槛结果','|样本|方案|门槛|用车|里程km|成本元|人均通勤min|最长乘车min|相对门到门目标节省|相对全部聚类目标节省|',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in comparisons:lines.append(f"|{r['样本']}|{r['方案']}|{r['人数门槛']}|{r['实际用车数']}|{r['车队里程_km']:.2f}|{r['运营成本_元']:.2f}|{r['人均通勤_min']:.2f}|{r['最长个体乘车_min']:.2f}|{r['相对门到门目标节省率']:.2%}|{r['相对全部聚类目标节省率']:.2%}|")
    lines+=['','## 解释边界','本实验研究的是固定聚类规则下的服务人数门槛，不是直接操纵局部空间密度。各簇人数和步行距离同时导出，尚未分离两者的独立作用。',
        '候选簇由25座容量与步行限制共同产生，样本中人数范围较窄，不能外推到大于25人的群体。',
        '容量利用率=178/(25×实际车辆数)。里程加权装载率=载客人公里/(25×总公里)，逐车与汇总均另列。',
        '最长乘车包含在车上下客服务等待，不含步行；没有最长个体乘车硬约束。目标是总通勤，不直接优化最差个体。',
        '距离为局部曼哈顿代理，校址为原始各校学生坐标中位数，不是真实道路及校址。成本仅计首站到末校服务段，一车一趟，无车场段和车辆复用。',
        '费用参数借前次参考论文的情景系数，不是实际报价；时间价值未经标定。两个同源合成验证样本不足以建立外部有效性。',
        '门到门允许学生分别分车，而集合簇整簇上同一车，这本身会影响容量组合与线路；人数门槛效应不能与分车灵活性完全分离。',
        '所有方案均为有限预算启发式可行解，不证明全局最优。若所选门槛退化成全部聚类或全部门到门，应如实报告，没有预设混合方案必须胜出。',
        f"核验{raw_count}次独立搜索最终解和{selected_count}种唯一所选布局，覆盖{len(rows)}份门槛结果，全部通过。",'',
        '## 运行','```bash','python -m unittest -v test_cluster_threshold test_cost_time_solver','python cluster_threshold_experiment.py','python report_cluster_threshold.py','```',
        '参数改变时指定新的--output目录。每个样本/layout_mXX/selected保存实际线路、逐车运行参数、学生时间及逐站日程。',
        '本报告及实验代码由AI辅助生成，结果来自本地实际运行和独立日程重算。']
    (out/'聚类服务人数门槛实验报告.md').write_text('\n'.join(lines)+'\n')
    print('VALIDATED',json.dumps(validation,ensure_ascii=False));print('COMPARISONS',json.dumps(comparisons,ensure_ascii=False))


if __name__=='__main__':main()
