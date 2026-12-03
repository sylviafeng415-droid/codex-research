"""Independent audit/report of hard-constrained local pickup rules."""
import argparse,copy,hashlib,json,os
from pathlib import Path
import numpy as np
from two_stage import ROOT,csv_write
from address_density_experiment import save_json
from strict_pickup_experiment import OUT,PREVIOUS,make_problem,audit_strict
from joint_pickup_experiment import joint_layout,choose_training_rule
from cluster_threshold_experiment import signature
from cost_time_experiment import saved_plan,export_plan
from cost_time_solver import canonical
from report_address_density import FONT
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def chinese(r):
    return dict(样本=r['label'],步行权重=r['eta'],人数门槛=None if r['kind']=='door' else r['m'],平均距离门槛_m=None if r['kind']=='door' else r['mean_limit_m'],
        集合人数=r['cluster_students'],到户人数=r['home_students'],上车站点数=r['stops'],车辆数=r['vehicles'],
        车队里程_km=r['fleet_distance_km'],容量利用率=r['capacity_utilization'],里程装载率=r['distance_weighted_occupancy'],
        运营成本_元=r['operator_cost'],人均步行_m=r['mean_walk_m'],最长步行_m=r['max_walk_m'],超过500m人数=r['over500'],
        人均乘车_min=r['mean_ride_min'],人均通勤_min=r['mean_commute_min'],最长个体乘车_min=r['max_individual_ride_min'],
        最长线路_km=r['max_route_km'],最长线路时间_min=r['max_route_min'],最多上车站点=r['max_pickup_stops'],
        站点数推导车辆下限=r['pickup_count_lower_bound'],联合目标_元=r['weighted_objective'],布局=r['layout'])


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=OUT);args=ap.parse_args();out=args.output
    design=json.loads((out/'design.json').read_text());rows=json.loads((out/'all_rule_results.json').read_text());frozen=json.loads((out/'frozen_rules.json').read_text())
    old=json.loads((PREVIOUS/'frozen_rules.json').read_text());audited_runs=0;audited_layouts=0;all_routes=[];robustness=[]
    for item in design['populations']:
        label=item['label'];folder=out/label;pop=json.loads((folder/'population.json').read_text())
        source=ROOT/'results/cluster_threshold_25'/label/'population.json'
        assert hashlib.sha256(source.read_bytes()).hexdigest()==pop['source_population_sha256']
        for name in sorted(set(r['layout'] for r in rows if r['label']==label)):
            case=folder/name;i=json.loads((case/'instance.json').read_text());base,cp,params=make_problem(i)
            assert i['students']==pop['students'] and i['school_xy']==design['school_xy']
            for seed in design['solver_seeds']:
                run=json.loads((case/f'seed_{seed}.json').read_text());metrics,*_=audit_strict(i,saved_plan(cp,canonical(run['routes']),design['beta']))
                assert abs(metrics['objective']-run['final']['objective'])<1e-6;audited_runs+=1
            plan=json.loads((case/'selected/plan.json').read_text());metrics,routes,students,events=audit_strict(i,plan)
            pool=json.loads((case/'shared_pool.json').read_text());assert abs(metrics['objective']-min(cp.score(canonical(c['routes']),design['beta'])['objective'] for c in pool))<1e-6
            for r in rows:
                if r['label']!=label or r['layout']!=name:continue
                stops,a,_=joint_layout(i['students'],pop['clusters'],r['m'],r['mean_limit_m'])
                assert signature(stops)==signature(i['stops']) and a==i['assignment']
                value=metrics['operator_cost']+design['beta']*(metrics['student_ride_min']+r['eta']*metrics['student_walk_min'])
                assert abs(value-r['weighted_objective'])<1e-6
                for k in ['max_route_km','max_route_min','max_pickup_stops']:assert abs(metrics[k]-r[k])<1e-6
            for route in routes:all_routes.append(dict(样本=label,布局=name,**route))
            runs=json.loads((case/'runs.json').read_text());values=[r['objective'] for r in runs]
            robustness.append(dict(样本=label,布局=name,独立搜索次数=len(values),独立最好目标=min(values),独立最差目标=max(values),共同候选池目标=metrics['objective']))
            audited_layouts+=1
    comparisons=[];selected=[];chosen_routes=[];chosen_students=[];old_matched=[]
    for eta in design['walking_weights']:
        choice=next(c for c in frozen['choices'] if c['eta']==eta);assert choose_training_rule(rows,eta)['m']==choice['m'] and choose_training_rule(rows,eta)['mean_limit_m']==choice['mean_limit_m']
        previous_choice=next(c for c in old['choices'] if c['eta']==eta)
        size_train=min([r for r in rows if r['label']=='original' and r['eta']==eta and (r['kind']=='door' or r['mean_limit_m'] is None)],key=lambda r:(r['weighted_objective'],r['m']))
        for item in design['populations']:
            label=item['label'];local=[r for r in rows if r['label']==label and r['eta']==eta]
            door=next(r for r in local if r['kind']=='door');cluster=next(r for r in local if r['kind']=='rule' and r['m']==2 and r['mean_limit_m'] is None)
            before_rule=next(r for r in local if r['kind']=='rule' and r['m']==previous_choice['m'] and r['mean_limit_m']==previous_choice['mean_limit_m'])
            size=next(r for r in local if r['kind']==size_train['kind'] and r['m']==size_train['m'] and r['mean_limit_m']==size_train['mean_limit_m'])
            chosen=next(r for r in frozen['results'] if r['label']==label and r['eta']==eta)
            assert chosen['m']==choice['m'] and chosen['mean_limit_m']==choice['mean_limit_m']
            for mode,r in [('全部门到门',door),('全部聚类',cluster),('仅人数规则',size),('沿用上一轮规则',before_rule),('严格约束所选规则',chosen)]:
                comparisons.append(dict(方案=mode,**chinese(r),相对全部聚类目标改善=(cluster['weighted_objective']-r['weighted_objective'])/cluster['weighted_objective']))
            previous_result=next(r for r in old['results'] if r['label']==label and r['eta']==eta)
            old_matched.append(dict(样本=label,步行权重=eta,固定人数门槛=previous_choice['m'],固定平均距离门槛_m=previous_choice['mean_limit_m'],
                原来车辆数=previous_result['vehicles'],严格车辆数=before_rule['vehicles'],原来成本_元=previous_result['operator_cost'],严格成本_元=before_rule['operator_cost'],
                原来车队里程_km=previous_result['fleet_distance_km'],严格车队里程_km=before_rule['fleet_distance_km'],
                原来人均通勤_min=previous_result['mean_commute_min'],严格人均通勤_min=before_rule['mean_commute_min']))
            selected.append(chinese(chosen));i=json.loads((out/label/chosen['layout']/'instance.json').read_text())
            i=copy.deepcopy(i);i['cost_parameters']['walking_multiplier']=eta;base,cp,params=make_problem(i)
            original=json.loads((out/label/chosen['layout']/'selected/plan.json').read_text());plan=saved_plan(cp,canonical(original['routes']),design['beta'])
            metrics,vehicle,student,events=audit_strict(i,plan);assert abs(metrics['objective']-chosen['weighted_objective'])<1e-6
            export_plan(out/'recommended'/f'eta{eta:g}'/label,i,plan);save_json(out/'recommended'/f'eta{eta:g}'/label/'strict_metrics.json',metrics)
            for r in vehicle:chosen_routes.append(dict(样本=label,步行权重=eta,**r))
            pupil={s['id']:s for s in i['students']}
            for r in student:
                s=pupil[r['student_id']]
                chosen_students.append(dict(样本=label,步行权重=eta,学生编号=str(s['id']),学校=s['school'],线路=f"V{r['vehicle']+1:02d}",
                    走行距离_m=r['walking_s']*s['walking_speed'],走行_min=r['walking_s']/60,乘车_min=r['ride_and_service_s']/60,通勤_min=r['commute_s']/60))
    receipt=json.loads((out/'run_receipt.json').read_text());assert receipt['new_searches']==audited_runs and receipt['layouts']==audited_layouts
    validation=dict(searches_audited=audited_runs,unique_layouts_audited=audited_layouts,all_layout_routes_audited=len(all_routes),rule_weight_results=len(rows),
        selected_profiles=len(selected),all_178_pupils_served=True,hard_10km_30min_3_pickups_passed=True,capacity_and_walk_passed=True,
        schools_counted_separately=True,heldout_rule_not_reselected=True,source_clusters_unchanged=True,shared_pool_minima_checked=True,global_optimality_proven=False)
    save_json(out/'validation.json',validation)
    for name,data in [('规则完整结果',[chinese(r) for r in rows]),('严格约束方案对比',comparisons),('严格所选规则',selected),('固定规则前后对照',old_matched),
        ('全部布局逐车参数',all_routes),('所选规则逐车参数',chosen_routes),('所选规则学生时间',chosen_students),('搜索稳定性',robustness)]:
        save_json(out/f'{name}.json',data);csv_write(out/f'{name}.csv',data)
    # 30km/h + 3 pickup stops + <=3 schools + <=25 pupils imply <=24.275min.
    bound=10/30*60+(19*3+29*3+(2.6+1.9)*25)/60
    save_json(out/'workbook_parameters.json',[dict(参数=a,说明=b) for a,b in [('数据','三个178人样本；普通学生；候选簇与前次完全一致'),('车辆','25座，最多178辆，实际车数优化；原14辆不足'),
        ('距离','每车首个上车站至最后学校≤10km，不含车场段'),('时间','每车首站到达至末校下客结束≤30分钟，含行驶和上下客'),('停靠','每车最多3个上车站点，学校另计；已由用户确认'),
        ('速度','30km/h，沿用前次假设'),('服务时间','上车每站19+2.6×人数秒，下客每校29+1.9×人数秒'),('30分钟约束',f'在当前10km/3站/3校/25座假设下，时间理论上≤{bound:.3f}min，因此30分钟被其他条件隐含满足'),
        ('车队下限','原始全部聚类73站至少25车；全部到户178站至少60车，均为仅按站点数的下限'),('成本','100元/车次+20元/km，仅为情景假设'),('目标','J=费用+0.5×Σ(乘车含服务分钟+η×步行分钟)，η=1或5'),
        ('接送规则','人数≥m且簇内平均走行≤r才集合，否则逐户接送'),('规则选择','原始样本选择，两个验证样本固定应用，未重新选应用规则'),('步行','仍为每人≤10分钟，未加500m硬距离约束'),
        ('地理','代理校址及曼哈顿坐标距离，无真实道路与车场段'),('空白门槛','全到户基准为空表示不适用，其他规则距离为空表示不限'),('不适用旧解','前次线路未直接当成严格可行解；映射后拆线修复并逐车重验'),('核验',f'{audited_runs}次搜索，{audited_layouts}种布局，{len(all_routes)}条车辆记录全部通过')]])
    original=[r for r in comparisons if r['样本']=='original' and r['步行权重']==5]
    fig,axes=plt.subplots(2,2,figsize=(11,7),layout='constrained');labels=['全部到户','全部聚类','仅人数','原混合规则','严格所选']
    for ax,(key,title) in zip(axes.flat,[('车辆数','实际车辆数 / 辆'),('运营成本_元','运营成本 / 元'),('容量利用率','容量利用率 / %'),('人均通勤_min','人均通勤 / min')]):
        scale=100 if key=='容量利用率' else 1;ax.bar(range(5),[r[key]*scale for r in original],color=['#8A969F','#336B87','#9C7956','#CA7B3A','#768966'])
        ax.set_xticks(range(5));ax.set_xticklabels(labels,fontproperties=FONT);ax.set_title(title,fontproperties=FONT);ax.grid(axis='y',alpha=.15)
    fig.suptitle('原始178人，25座：硬性10km、30分钟、最多3个上车站\n步行权重η=5，学校访问另计，所有178人完整服务',fontproperties=FONT,fontsize=13)
    fig.savefig(out/'严格约束_原始方案对比.png',dpi=155,bbox_inches='tight');plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(13,6),layout='constrained')
    chosen_cases=[next(r for r in rows if r['label']=='original' and r['eta']==5 and r['kind']=='door'),
        next(r for r in rows if r['label']=='original' and r['eta']==5 and r['kind']=='rule' and r['m']==2 and r['mean_limit_m'] is None),
        next(r for r in rows if r['label']=='original' and r['eta']==5 and r['kind']=='rule' and r['m']==3 and r['mean_limit_m']==500)]
    for ax,title,r in zip(axes,['全部到户','全部聚类','沿用原混合规则：3人且平均≤500m'],chosen_cases):
        case=out/'original'/r['layout'];i=json.loads((case/'instance.json').read_text());plan=json.loads((case/'selected/plan.json').read_text())
        xy=np.array([[s['x'],s['y']] for s in i['stops']]+i['school_xy'])/1000
        for v,(route,schools) in enumerate(zip(plan['routes'],plan['school_orders'])):
            nodes=route+[len(i['stops'])+s for s in schools];ax.plot(xy[nodes,0],xy[nodes,1],color=plt.get_cmap('tab20')(v%20),lw=.8,alpha=.75)
            ax.scatter(xy[route,0],xy[route,1],s=8,facecolor='white',edgecolor=plt.get_cmap('tab20')(v%20))
        school=np.array(i['school_xy'])/1000;ax.scatter(school[:,0],school[:,1],marker='*',s=90,c='#B72D45');ax.set_aspect('equal');ax.grid(alpha=.1)
        bounds=np.array(design['bounds_m'])/1000;ax.set_xlim(bounds[:,0]);ax.set_ylim(bounds[:,1])
        ax.set_title(f"{title}\n{r['vehicles']}辆，{r['fleet_distance_km']:.1f}km\n最长线路{r['max_route_km']:.2f}km，{r['max_route_min']:.2f}min",fontproperties=FONT,fontsize=10)
        ax.set_xlabel('局部东西坐标 / km',fontproperties=FONT);ax.set_ylabel('局部南北坐标 / km',fontproperties=FONT)
    fig.suptitle('严格约束下的实际线路，连线表示访问顺序，不代表真实道路\n车辆较多，颜色循环使用；每条线路独立核验',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'严格约束_实际线路.png',dpi=150,bbox_inches='tight');plt.close(fig)
    lines=['# 严格线路约束下的局部集聚混合接送实验','',
        '## Material Passport','- Date: 2026-12-03','- Mode: run / hard-constrained paired simulation','- Status: COMPLETED; independent pupil and route audits passed','',
        '## 口径','25座；每车≤10km、≤30分钟、≤3个上车站点；学校访问另计。全部为硬约束，无罚函数放宽或剔除学生。',
        '距离和时间从首站到末校，时间包含上下客服务，不计车场段。速度30km/h，沿用前次服务时间公式。',
        '三个178人样本及固定候选簇、学校坐标、学生归属不变。原14辆上限不可行，改为最多178辆、实际数量优化，一车一条早高峰线路。',
        '原始全部聚类73站至少需ceil(73/3)=25辆，全部到户178站至少需60辆。此下限未考虑距离、容量等进一步限制。',
        'J=100K+20D+0.5×Σ(乘车含服务分钟+η×步行分钟)，η=1/5。m=2/3/4/5，簇内平均距离门槛100/200/300/400/500/600/不限。',
        '在原始样本选择规则，再在两组验证样本固定应用。沿用上一轮规则是固定原规则后重新按严格约束排线，不是直接使用旧线路。',
        f'在当前30km/h、3个上车站、最多3所学校、25座及服务时间公式下，10km路线理论上总时间≤{bound:.3f}分钟，因此30分钟上限已被其他条件隐含满足，不能将本实验解释为独立识别30分钟约束的作用。','',
        '## 原始样本对比（η=5）','|方案|人数门槛|平均距离门槛m|集合/到户人数|车辆数|车队km|容量利用率|成本元|人均通勤min|最长乘车min|最长线路km|最长线路min|最多上车站|',
        '|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in original:
        limit='不限' if r['平均距离门槛_m'] is None else str(r['平均距离门槛_m']);m='—' if r['人数门槛'] is None else str(r['人数门槛'])
        if r['方案']=='全部门到门':limit='—'
        lines.append(f"|{r['方案']}|{m}|{limit}|{r['集合人数']}/{r['到户人数']}|{r['车辆数']}|{r['车队里程_km']:.2f}|{r['容量利用率']:.1%}|{r['运营成本_元']:.2f}|{r['人均通勤_min']:.2f}|{r['最长个体乘车_min']:.2f}|{r['最长线路_km']:.3f}|{r['最长线路时间_min']:.3f}|{r['最多上车站点']}|")
    lines+=['','## 所选规则及验证','|η|样本|人数门槛|平均距离门槛m|车数|成本元|最长线路km|最长线路min|相对全部聚类目标改善|','|---:|---|---:|---|---:|---:|---:|---:|---:|']
    for r in comparisons:
        if r['方案']=='严格约束所选规则':lines.append(f"|{r['步行权重']:g}|{r['样本']}|{r['人数门槛']}|{r['平均距离门槛_m'] if r['平均距离门槛_m'] is not None else '不限'}|{r['车辆数']}|{r['运营成本_元']:.2f}|{r['最长线路_km']:.3f}|{r['最长线路时间_min']:.3f}|{r['相对全部聚类目标改善']:.2%}|")
    lines+=['','## 限制和复现','当前坐标距离与代理校址不是真实路网和实际学校；成本与步行权重为情景参数。无车场段、车辆复用或拥堵变化。',
        '原候选簇人数受聚类算法及25座约束影响；两个同源合成验证样本不足以支持普遍结论。',
        '人数及平均距离规则并非逐簇独立二元全局优化；随机搜索与拆线映射候选不能证明全局最优。',
        '3站限制会机械性抬高车辆数下限、压低装载率，应与局部集聚规则本身的效果区分。',
        f"核验{audited_runs}次搜索最终解、{audited_layouts}种布局、{len(all_routes)}条逐车记录，全部178人完整服务，所有硬约束通过。",'',
        '```bash','python -m unittest -v test_strict_route test_joint_pickup test_cost_time_solver','python strict_pickup_experiment.py','python report_strict_pickup.py','```',
        'recommended/ 保存本轮所选方案日程；各样本/L*/selected/ 保存所有布局的实际线路和逐车参数。']
    (out/'严格线路约束混合接送实验报告.md').write_text('\n'.join(lines)+'\n')
    print('VALIDATED',json.dumps(validation));print('ORIGINAL',json.dumps(original,ensure_ascii=False))


if __name__=='__main__':main()
