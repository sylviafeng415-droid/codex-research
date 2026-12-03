"""Audit joint pickup rules, frozen validation and walking sensitivity."""
import argparse,copy,hashlib,json,os
from pathlib import Path
import numpy as np
from two_stage import ROOT,Problem,csv_write
from address_density_experiment import save_json
from joint_pickup_experiment import OUT,OLD,joint_layout,choose_training_rule
from cluster_threshold_experiment import signature
from cost_time_solver import CostParameters,CostTimeProblem,canonical
from cost_time_experiment import audit_plan,saved_plan,export_plan
from report_address_density import FONT
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def chinese(r):
    return dict(样本=r['label'],步行权重=r['eta'],人数门槛=None if r['kind']=='door' else r['m'],平均距离门槛_m=None if r['kind']=='door' else r['mean_limit_m'],
        集合人数=r['cluster_students'],到户人数=r['home_students'],用车数=r['vehicles'],车队里程_km=r['fleet_distance_km'],
        容量利用率=r['capacity_utilization'],里程装载率=r['distance_weighted_occupancy'],运营成本_元=r['operator_cost'],
        人均步行_m=r['mean_walk_m'],步行者平均_m=r['walker_mean_m'],最长步行_m=r['max_walk_m'],超过500m人数=r['over500'],
        人均步行_min=r['mean_walk_min'],人均乘车_min=r['mean_ride_min'],人均通勤_min=r['mean_commute_min'],
        最长个体乘车_min=r['max_individual_ride_min'],联合目标_元=r['weighted_objective'],布局=r['layout'])


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=OUT);args=ap.parse_args();out=args.output
    design=json.loads((out/'design.json').read_text());rows=json.loads((out/'all_rule_results.json').read_text());frozen=json.loads((out/'frozen_rules.json').read_text())
    raw_count=0;layout_count=0;walk_checks=0
    for item in design['populations']:
        label=item['label'];pop=json.loads((out/label/'population.json').read_text())
        assert hashlib.sha256((OLD/label/'population.json').read_bytes()).hexdigest()==pop['source_population_sha256']
        for layout in sorted(set(r['layout'] for r in rows if r['label']==label)):
            folder=out/label/layout;inst=json.loads((folder/'instance.json').read_text());params=CostParameters(**inst['cost_parameters'])
            p=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],25,0,14);cp=CostTimeProblem(p,params)
            assert inst['students']==pop['students'] and inst['school_xy']==design['school_xy']
            for seed in design['solver_seeds']:
                run=json.loads((folder/f'seed_{seed}.json').read_text());summary,*_=audit_plan(p,saved_plan(cp,canonical(run['routes']),design['beta']),inst['assignment'],params)
                assert abs(summary['objective']-run['final']['objective'])<1e-6;raw_count+=1
            plan=json.loads((folder/'selected/plan.json').read_text());summary,_,records,_=audit_plan(p,plan,inst['assignment'],params)
            pool=json.loads((folder/'shared_pool.json').read_text());assert abs(summary['objective']-min(cp.score(canonical(c['routes']),design['beta'])['objective'] for c in pool))<1e-6
            distances=[]
            by_id={r['student_id']:r for r in records}
            for i,s in enumerate(inst['students']):
                stop=inst['stops'][inst['assignment'][i]];d=abs(s['x']-stop['x'])+abs(s['y']-stop['y']);distances.append(d)
                assert abs(d/s['walking_speed']-by_id[s['id']]['walking_s'])<1e-6;walk_checks+=1
            for r in rows:
                if r['label']!=label or r['layout']!=layout:continue
                stops,a,selected=joint_layout(inst['students'],pop['clusters'],r['m'],r['mean_limit_m'])
                assert signature(stops)==signature(inst['stops']) and a==inst['assignment']
                expected=summary['operator_cost']+design['beta']*(summary['student_ride_min']+r['eta']*summary['student_walk_min'])
                assert abs(expected-r['weighted_objective'])<1e-6
                assert abs(float(np.mean(distances))-r['mean_walk_m'])<1e-6 and abs(max(distances)-r['max_walk_m'])<1e-6
            layout_count+=1
    comparisons=[];routes=[];students=[];selected_rows=[]
    for choice in frozen['choices']:
        eta=choice['eta'];train=choose_training_rule(rows,eta)
        assert train['m']==choice['m'] and train['mean_limit_m']==choice['mean_limit_m']
        size_train=min([r for r in rows if r['label']=='original' and r['eta']==eta and (r['kind']=='door' or r['mean_limit_m'] is None)],key=lambda r:(r['weighted_objective'],r['m']))
        for item in design['populations']:
            label=item['label'];rr=[r for r in rows if r['eta']==eta and r['label']==label]
            cluster=next(r for r in rr if r['kind']=='rule' and r['m']==2 and r['mean_limit_m'] is None)
            door=next(r for r in rr if r['kind']=='door');chosen=next(r for r in frozen['results'] if r['eta']==eta and r['label']==label)
            size_only=next(r for r in rr if r['kind']==size_train['kind'] and r['m']==size_train['m'] and r['mean_limit_m']==size_train['mean_limit_m'])
            assert chosen['m']==choice['m'] and chosen['mean_limit_m']==choice['mean_limit_m']
            local_best=min(r['weighted_objective'] for r in rr if r['kind']=='rule')
            for mode,r in [('全部门到门',door),('全部聚类',cluster),('仅人数门槛规则',size_only),('原始样本选定规则',chosen)]:
                comparisons.append(dict(方案=mode,**chinese(r),相对全部聚类目标改善=(cluster['weighted_objective']-r['weighted_objective'])/cluster['weighted_objective'],
                    相对门到门目标改善=(door['weighted_objective']-r['weighted_objective'])/door['weighted_objective'],
                    相对仅人数规则目标改善=(size_only['weighted_objective']-r['weighted_objective'])/size_only['weighted_objective'],
                    应用规则相对本样本最好差距=(chosen['weighted_objective']-local_best)/local_best))
            selected_rows.append(chinese(chosen))
            inst=json.loads((out/label/chosen['layout']/'instance.json').read_text());params=dict(inst['cost_parameters'],walking_multiplier=eta);inst=dict(inst,cost_parameters=params)
            p=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],25,0,14);cp=CostTimeProblem(p,CostParameters(**params))
            source=json.loads((out/label/chosen['layout']/'selected/plan.json').read_text());plan=saved_plan(cp,canonical(source['routes']),design['beta'])
            target=out/'recommended'/f'eta{eta:g}'/label;summary=export_plan(target,inst,plan)
            assert abs(summary['objective']-chosen['weighted_objective'])<1e-6
            _,vehicle,record,_=audit_plan(p,plan,inst['assignment'],CostParameters(**params))
            for r in vehicle:routes.append(dict(样本=label,步行权重=eta,**r))
            by_id={r['student_id']:r for r in record}
            for i,s in enumerate(inst['students']):
                r=by_id[s['id']];stop=inst['stops'][inst['assignment'][i]];d=abs(s['x']-stop['x'])+abs(s['y']-stop['y'])
                students.append(dict(样本=label,步行权重=eta,学生编号=str(s['id']),学校=s['school'],线路=f"V{r['vehicle']+1:02d}",
                    走行距离_m=d,走行_min=r['walking_s']/60,乘车_min=r['ride_and_service_s']/60,通勤_min=r['commute_s']/60))
    for name,data in [('完整规则结果',[chinese(r) for r in rows]),('基准与选定规则对比',comparisons),('固定规则应用结果',selected_rows),('所选规则逐车参数',routes),('所选规则学生时间',students)]:
        save_json(out/f'{name}.json',data);csv_write(out/f'{name}.csv',data)
    receipt=json.loads((out/'run_receipt.json').read_text());assert receipt['new_searches']==raw_count and receipt['unique_layouts']==layout_count
    validation=dict(new_searches_audited=raw_count,unique_selected_layouts_audited=layout_count,rule_weight_results=len(rows),
        student_distance_checks=walk_checks,all_students_once=True,capacity_walk_fleet_checked=True,fixed_candidate_clusters=True,
        shared_pool_minima_checked=True,heldout_rules_not_reselected=True,eta_reweighting_verified=True,
        recommended_plans_audited=len(design['walking_weights'])*len(design['populations']),global_optimality_proven=False)
    save_json(out/'validation.json',validation)
    fig,axes=plt.subplots(1,len(design['walking_weights']),figsize=(4.1*len(design['walking_weights']),4),layout='constrained')
    for ax,eta in zip(axes,design['walking_weights']):
        grid=np.array([[next(r['weighted_objective'] for r in rows if r['label']=='original' and r['eta']==eta and r['m']==m and r['mean_limit_m']==limit and r['kind']=='rule') for limit in design['mean_limits_m']] for m in design['counts']])
        image=ax.imshow(grid,cmap='YlGnBu_r',aspect='auto');ax.set_xticks(range(7));ax.set_xticklabels(['100','200','300','400','500','600','不限'],fontproperties=FONT);ax.set_yticks(range(4),design['counts'])
        ax.set_xlabel('簇内平均步行距离上限 / m',fontproperties=FONT);ax.set_ylabel('簇人数下限',fontproperties=FONT);ax.set_title(f'步行权重η={eta:g}',fontproperties=FONT)
        choice=next(c for c in frozen['choices'] if c['eta']==eta);x=design['mean_limits_m'].index(choice['mean_limit_m']);y=design['counts'].index(choice['m'])
        ax.scatter(x,y,marker='*',s=130,color='#B72D45');fig.colorbar(image,ax=ax,label='J')
    fig.suptitle('原始178人：人数与平均步行距离规则的联合目标\n红星为原始样本所选规则，颜色刻度各面板独立，数值越低越好',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'人数与步行距离_规则扫描.png',dpi=155,bbox_inches='tight');plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(12,4),layout='constrained')
    for ax,(key,title) in zip(axes,[('人均步行_m','全体平均走行 / m'),('人均通勤_min','实际人均通勤 / min'),('相对全部聚类目标改善','相对全部聚类的目标改善 / %')]):
        for label,color in [('original','#336B87'),('validation_20261202','#CA7B3A'),('validation_20261203','#768966')]:
            rr=[r for r in comparisons if r['样本']==label and r['方案']=='原始样本选定规则'];scale=100 if key=='相对全部聚类目标改善' else 1
            ax.plot([r['步行权重'] for r in rr],[r[key]*scale for r in rr],'o-',color=color,label='原始样本' if label=='original' else label.replace('validation_','验证'))
        ax.set_xticks(design['walking_weights']);ax.set_xlabel('步行时间权重η',fontproperties=FONT);ax.set_title(title,fontproperties=FONT,fontsize=10);ax.grid(axis='y',alpha=.15)
    axes[0].legend(prop=FONT,fontsize=8);fig.suptitle('各权重均在原始样本选规则，再在验证样本原样应用',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'人数与步行距离_验证与权重.png',dpi=155,bbox_inches='tight');plt.close(fig)
    lines=['# 人数与平均走行距离联合接送规则实验','',
        '## Material Passport','- Date: 2026-12-02','- Mode: run / fixed-cluster paired simulation','- Status: COMPLETED; independent schedule and walking audits passed','',
        '固定三个178人样本、25座车、14辆上限、原候选簇和校址。沿用100元/车次、20元/km和β=0.5。',
        '规则：簇人数≥m，且簇内平均走行距离≤r，才使用原集合站；否则该簇逐户接送。单人簇在家上车。',
        'm=2/3/4/5；r=100/200/300/400/500/600/不限。另设全部门到门，全部聚类为m=2且r不限。',
        '原始样本选择规则，并在两组验证样本固定应用。数值相同优先人数门槛低、距离门槛宽松者。',
        '另比较仅人数门槛规则：同一人数网格2/3/4/5（距离不限）及全部到户中在原始样本选最优，再在验证样本固定应用；不是扫描所有可能人数门槛的最优证明。',
        f"J=100K+20D+0.5×Σ(乘车分钟+η×步行分钟)，η={design['walking_weights']}。η为假设的步行时间代价，不是速度变化。",
        'η=5和10是在初始η=1/2/3均选择全部聚类后追加的探索性敏感性测试，不是预注册验证或实测偏好标定。',
        '固定布局的总步行时间是常数，因此η变化不改变布局内线路排序；同一候选池重算η后选择布局即可。学生实际通勤仍为乘车+步行，不是加权时间。',
        f'共{layout_count}种不同物理布局，每种5个种子、5000步，新搜索{raw_count}次。复用前次已知可行解及本轮跨布局映射候选，全部重算学校顺序及目标。',
        '平均距离上限不是最长个体距离限制；原个人步行上限仍为10分钟。额外输出最长步行和超过500m人数。','',
        '## 原始样本所选规则','|η|人数下限|平均距离上限m|集合人数|到户人数|用车|里程km|容量利用率|成本元|平均步行m|最长步行m|超过500m人数|人均通勤min|最长乘车min|J|',
        '|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in selected_rows:
        if r['样本']=='original':lines.append(f"|{r['步行权重']:g}|{r['人数门槛']}|{r['平均距离门槛_m'] if r['平均距离门槛_m'] is not None else '不限'}|{r['集合人数']}|{r['到户人数']}|{r['用车数']}|{r['车队里程_km']:.2f}|{r['容量利用率']:.1%}|{r['运营成本_元']:.2f}|{r['人均步行_m']:.2f}|{r['最长步行_m']:.2f}|{r['超过500m人数']}|{r['人均通勤_min']:.2f}|{r['最长个体乘车_min']:.2f}|{r['联合目标_元']:.2f}|")
    lines+=['','## 固定规则在各样本的改善','|η|样本|所选规则相对全部聚类目标改善|相对门到门改善|相对仅人数规则改善|相对本样本最好差距|','|---:|---|---:|---:|---:|---:|']
    for r in comparisons:
        if r['方案']=='原始样本选定规则':lines.append(f"|{r['步行权重']:g}|{r['样本']}|{r['相对全部聚类目标改善']:.2%}|{r['相对门到门目标改善']:.2%}|{r['相对仅人数规则目标改善']:.2%}|{r['应用规则相对本样本最好差距']:.2%}|")
    lines+=['','## 本次观察','低步行权重下，原始样本的规则可能退化为全部聚类；步行权重较高时，所选规则可能转为混合或全部到户。这个切换反映假设的服务偏好，不是已识别的现实需求阈值。']
    observed=[r for r in comparisons if r['步行权重']==5 and r['方案']=='原始样本选定规则']
    if observed:
        for r in observed:lines.append(f"η=5，{r['样本']}：相对全部聚类改善{r['相对全部聚类目标改善']:.2%}，相对同网格仅人数规则改善{r['相对仅人数规则目标改善']:.2%}。负值表示联合规则更差。")
        lines.append('联合规则对全部聚类的改善不能自动解释为稳定优于仅人数规则；步行者负担改善也不代表运营成本和最长个体乘车同时改善。')
    lines+=['','## 限制',
        '仅扫描可解释的全域人数/平均距离规则，不是逐簇独立二元选择的全局优化，未证明最优。',
        '三个样本源于同一合成地址库；两个验证样本仅作初步检查，未建立统计显著性或外部有效性。',
        'η为假设敏感性参数，不是实测偏好；不同η的J不能直接比较大小，只能在相同η内比较方案。',
        '代理校址、曼哈顿距离和费用系数沿用前次，未用真实路网或车场段；一车一条早高峰路线。',
        '未增加500m硬距离上限或最长乘车硬约束；即使平均走行下降，也应检查少数学生的最长距离。',
        '候选映射接收同一目标簇未跨车的源计划；兼容性与搜索预算会影响结果，不能将差异全部解释为规则本身的因果效果。','',
        '## 运行','```bash','python -m unittest -v test_joint_pickup test_cluster_threshold test_cost_time_solver','python joint_pickup_experiment.py','python report_joint_pickup.py','```',
        'recommended/eta*/样本/保存所选方案逐车参数、学生时间与逐站日程；全部原始搜索和规则结果另存。']
    (out/'人数与走行距离联合规则实验报告.md').write_text('\n'.join(lines)+'\n')
    save_json(out/'workbook_parameters.json',[dict(参数=a,说明=b) for a,b in [('数据','三个178人样本，候选簇和校址保持上一轮一致'),('车辆','25座，上限14辆，一车一条早高峰路线'),('规则','人数≥m且簇内平均走行≤r才集合，否则到户'),('网格','m=2/3/4/5；r=100/200/300/400/500/600/不限'),('费用','100元/车次，20元/km，仅情景参数'),('目标','J=费用+0.5×(学生总乘车分钟+η×学生总步行分钟)'),('步行权重','η=1/2/3/5/10，不改变个人速度；5/10为追加探索，均未经实测标定'),('规则选择','原始样本选规则，两组验证样本固定应用'),('空白距离门槛','表示不限；步行者均值空白表示无人步行'),('约束','个人步行仍≤10分钟；未设500m或最长乘车硬约束'),('时间口径','实际通勤=乘车含服务+步行，不是加权时间'),('地理','代理校址、曼哈顿距离，无真实道路与车场段'),('搜索',f'{raw_count}次新搜索，{layout_count}种不同物理布局，5个种子各5000步'),('导出','静态实验结果，参数变化需重新求解')]])
    print('VALIDATED',json.dumps(validation));print('FROZEN',json.dumps([r for r in comparisons if r['方案']=='原始样本选定规则'],ensure_ascii=False))


if __name__=='__main__':main()
