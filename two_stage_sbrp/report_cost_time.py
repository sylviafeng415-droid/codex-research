"""Audit the monetary/time prototype, select modes, and export analysis tables."""
from __future__ import annotations
import argparse,hashlib,json,os
from pathlib import Path
import numpy as np
from cost_time_experiment import OUT,tag,export_plan,audit_plan
from cost_time_solver import CostParameters,CostTimeProblem,canonical
from two_stage import ROOT,SOURCE,Problem,csv_write
from address_density_experiment import save_json
from report_address_density import FONT
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def save(out,name,rows):
    save_json(out/f'{name}.json',rows)
    if isinstance(rows,list):csv_write(out/f'{name}.csv',rows)


def label(beta):
    return '学生时间优先' if beta is None else '运营成本优先' if beta==0 else f'β={beta:g}'


def chinese(r):
    return dict(容量_人=r['capacity'],方案=label(r['beta']),站点模式='门到门' if r['mode']=='door' else '集合站点',
        时间权重_元每人min=r['beta'],学生人数=r['students'],实际用车_辆=r['vehicles'],上车站点_个=r['stops'],
        车队里程_km=r['fleet_distance_km'],平均容量利用率=r['capacity_utilization'],里程加权装载率=r['distance_weighted_occupancy'],
        车队纯行驶_min=r['fleet_driving_min'],车队停站服务_min=r['fleet_service_min'],车队线路总时间_min=r['fleet_route_min'],
        运营固定成本_元=r['fixed_cost'],运营里程成本_元=r['variable_cost'],运营成本合计_元=r['operator_cost'],
        人均步行_min=r['mean_walk_min'],人均乘车含服务_min=r['mean_ride_min'],人均通勤_min=r['mean_commute_min'],
        最长个体乘车含服务_min=r['max_individual_ride_min'],最长个体通勤_min=r['max_individual_commute_min'],
        学生总乘车_人min=r['student_ride_min'],学生总步行_人min=r['student_walk_min'],
        学生广义时间_人min=r['student_generalized_min'],学生时间折算成本_元=r['student_money_cost'],
        加权目标值=r['objective'],目标单位='人min' if r['beta'] is None else '元')


def nondominated(rows):
    result=[];seen=set()
    for r in rows:
        key=(round(r['operator_cost'],7),round(r['student_generalized_min'],7))
        if key in seen:continue
        dominated=any(s['operator_cost']<=r['operator_cost']+1e-8 and s['student_generalized_min']<=r['student_generalized_min']+1e-8 and
            (s['operator_cost']<r['operator_cost']-1e-8 or s['student_generalized_min']<r['student_generalized_min']-1e-8) for s in rows)
        if not dominated:result.append(r);seen.add(key)
    return sorted(result,key=lambda r:r['operator_cost'])


def plots(out,primary,instances,plans):
    plt.rcParams['axes.unicode_minus']=False
    fig,axes=plt.subplots(1,2,figsize=(12,5),layout='constrained')
    for cap,ax in zip([25,50],axes):
        rows=[r for r in primary if r['capacity']==cap];front=nondominated(rows)
        ax.plot([r['operator_cost'] for r in front],[r['mean_commute_min'] for r in front],'-',color='#708FA4',lw=1.2)
        for mode,marker,color in [('door','o','#337EA7'),('cluster','s','#D78137')]:
            r=[r for r in rows if r['mode']==mode]
            ax.scatter([x['operator_cost'] for x in r],[x['mean_commute_min'] for x in r],s=50,marker=marker,color=color,label='门到门' if mode=='door' else '集合站点')
        for r in rows:
            if r['beta'] in [0.,.5,None]:
                ax.annotate(f"{label(r['beta'])}，{r['vehicles']}辆",(r['operator_cost'],r['mean_commute_min']),xytext=(-5 if r['beta'] is None else 5,7 if r['beta']!=.5 else -16),ha='right' if r['beta'] is None else 'left',textcoords='offset points',fontproperties=FONT,fontsize=8)
            if r['beta']==.5:ax.scatter(r['operator_cost'],r['mean_commute_min'],marker='*',s=200,color='#B72D45',zorder=5)
        ax.set_title(f'{cap}座：同一候选池中的目标权衡',fontproperties=FONT);ax.set_xlabel('运营成本代理 / 元每早高峰服务批次',fontproperties=FONT)
        ax.set_ylabel('学生平均通勤时间 / min',fontproperties=FONT);ax.grid(alpha=.15);ax.legend(prop=FONT)
    fig.suptitle('178名普通学生；固定费用100元/车次、里程费用20元/km，仅作情景参数\n红星为示例权重β=0.5；非支配候选来自有限加权搜索，不代表全局Pareto最优',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'运营成本与学生时间权衡.png',dpi=175);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(13,8),layout='constrained')
    for cap,ax in zip([25,50],axes):
        r=next(r for r in primary if r['capacity']==cap and r['beta']==.5);inst=instances[(cap,r['mode'])];plan=plans[(cap,tag(.5))]
        xy=np.array([[s['x'],s['y']] for s in inst['stops']]+inst['school_xy'])/1000;school_xy=np.array(inst['school_xy'])/1000
        students=np.array([[s['x'],s['y']] for s in inst['students']])/1000
        ax.scatter(students[:,0],students[:,1],s=8,c='#B2B8BD',alpha=.5)
        colors=plt.get_cmap('tab20');n=len(inst['stops'])
        for v,(route,order) in enumerate(zip(plan['routes'],plan['school_orders'])):
            nodes=route+[n+s for s in order];color=colors(v%20)
            ax.plot(xy[nodes,0],xy[nodes,1],lw=1.2,color=color,alpha=.8,label=f'V{v+1:02d}')
            ax.scatter(xy[route,0],xy[route,1],s=12,facecolor='white',edgecolor=color)
        ax.scatter(school_xy[:,0],school_xy[:,1],s=160,c='#B72D45',marker='*',zorder=6)
        for name,point in zip(inst['schools'],school_xy):ax.annotate(name,point,xytext=(5,4),textcoords='offset points',fontsize=8)
        ax.set_aspect('equal');ax.grid(alpha=.15);ax.set_xlabel('局部东西坐标 / km',fontproperties=FONT);ax.set_ylabel('局部南北坐标 / km',fontproperties=FONT)
        ax.set_title(f"{cap}座 · {'门到门' if r['mode']=='door' else '集合站点'} · {r['vehicles']}辆\n成本{r['operator_cost']:.1f}元，人均通勤{r['mean_commute_min']:.2f}min",fontproperties=FONT,fontsize=11)
        ax.legend(ncol=4,fontsize=7,loc='lower right')
    fig.suptitle('示例折中方案β=0.5的具体线路\n学生来自仓库合成地址，校址为坐标中位数代理；连线示意访问顺序，不是真实道路',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'成本时间折中方案线路.png',dpi=160);plt.close(fig)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=OUT);args=ap.parse_args();out=args.output
    design=json.loads((out/'design.json').read_text());assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==design['source_sha256']
    all_modes=[];raw=[];instances={};audited_raw=0;audited_selected=0;signature=None;operators={};robustness=[]
    params=CostParameters(**design['cost_parameters'])
    for cap in design['capacities']:
        for mode in design['modes']:
            folder=out/f'C{cap}_{mode}';inst=json.loads((folder/'instance.json').read_text());instances[(cap,mode)]=inst
            assert all(not s['fixed'] and s['wheelchair']==0 for s in inst['students'])
            now=[(s['id'],s['x'],s['y'],s['school']) for s in inst['students']]
            if signature is None:signature=now;school_xy=inst['school_xy']
            else:assert signature==now and school_xy==inst['school_xy']
            p=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],cap,0,params.max_vehicles)
            cp=CostTimeProblem(p,params);case_runs=json.loads((folder/'runs.json').read_text());assert len(case_runs)==21;raw.extend(case_runs)
            pool=json.loads((folder/'candidate_pool.json').read_text());keys={canonical(x['routes']) for x in pool}
            for beta in design['beta_grid']:
                for seed in design['seeds']:
                    run=json.loads((folder/f'{tag(beta)}_seed{seed}.json').read_text())
                    result=dict(routes=run['routes'],school_orders=run['school_orders'],beta=beta,metrics=run['final'],
                        total_commute_s=60*(run['final']['ride_student_min']+run['final']['walk_student_min']))
                    checked,_,_,_=audit_plan(p,result,inst['assignment'],params);audited_raw+=1
                    before=run['initial']['objective'];assert checked['objective']<=before+1e-7
                    for h in run['history']:assert h['best_objective']<=before+1e-7;before=h['best_objective']
                    for operator,count in run['accepted'].items():operators[operator]=operators.get(operator,0)+count
                selected=json.loads((folder/'selected'/tag(beta)/'plan.json').read_text())
                checked,_,_,_=audit_plan(p,selected,inst['assignment'],params);audited_selected+=1
                assert canonical(selected['routes']) in keys
                minimum=min(cp.score(x['routes'],beta)['objective'] for x in pool)
                assert abs(minimum-checked['objective'])<1e-6
                all_modes.append(dict(mode=mode,target=tag(beta),**checked))
                part=[r for r in case_runs if r['target']==tag(beta)]
                robustness.append(dict(容量_人=cap,站点模式=mode,目标=label(beta),独立搜索次数=len(part),
                    目标值均值=float(np.mean([r['objective'] for r in part])),目标值标准差=float(np.std([r['objective'] for r in part],ddof=1)),
                    最好搜索目标值=min(r['objective'] for r in part),最差搜索目标值=max(r['objective'] for r in part),
                    候选池选择目标值=checked['objective']))
            cp.options.cache_clear()
    assert audited_raw==84 and audited_selected==28 and len(signature)==178
    sharing=json.loads((out/'candidate_sharing.json').read_text())
    for mode in design['modes']:
        if any(r['mode']==mode and r['shared'] for r in sharing):
            for beta in design['beta_grid']:
                small=next(r for r in all_modes if r['capacity']==25 and r['mode']==mode and r['beta']==beta)
                large=next(r for r in all_modes if r['capacity']==50 and r['mode']==mode and r['beta']==beta)
                assert large['objective']<=small['objective']+1e-6
    save(out,'84次搜索最终结果',raw);save(out,'独立搜索稳健性',robustness)
    primary=[];plans={};vehicle_rows=[];student_rows=[]
    for cap in design['capacities']:
        prior=None
        for beta in design['beta_grid']:
            options=[r for r in all_modes if r['capacity']==cap and r['beta']==beta]
            chosen=min(options,key=lambda r:(r['objective'],r['operator_cost'],r['student_generalized_min'],r['mode']))
            if prior is not None:
                assert chosen['operator_cost']>=prior['operator_cost']-1e-6
                assert chosen['student_generalized_min']<=prior['student_generalized_min']+1e-6
            prior=chosen;primary.append(chosen)
            inst=instances[(cap,chosen['mode'])];result=json.loads((out/f"C{cap}_{chosen['mode']}"/'selected'/tag(beta)/'plan.json').read_text())
            plans[(cap,tag(beta))]=result
            exported=out/'recommended'/f'C{cap}'/tag(beta);export_plan(exported,inst,result)
            p=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],cap,0,params.max_vehicles)
            _,detail,records,_=audit_plan(p,result,inst['assignment'],params)
            vehicle_rows.extend(dict(容量_人=cap,方案=label(beta),站点模式='门到门' if chosen['mode']=='door' else '集合站点',**{k:v for k,v in row.items() if k!='容量_人'}) for row in detail)
            for r in records:
                s=next(s for s in inst['students'] if s['id']==r['student_id']);stop=inst['stops'][r['stop']]
                student_rows.append(dict(容量_人=cap,方案=label(beta),站点模式='门到门' if chosen['mode']=='door' else '集合站点',
                    学生编号=r['student_id'],学校=r['school'],线路=f"V{r['vehicle']+1:02d}",上车站=f"P{r['stop']}",
                    步行_min=r['walking_s']/60,乘车含服务_min=r['ride_and_service_s']/60,通勤_min=r['commute_s']/60,
                    学生x_m=s['x'],学生y_m=s['y'],上车点x_m=stop['x'],上车点y_m=stop['y']))
    primary_cn=[chinese(r) for r in primary];all_cn=[chinese(r) for r in all_modes]
    save(out,'两种站点模式结果',all_cn);save(out,'成本时间权衡汇总',primary_cn)
    save(out,'所选方案逐车参数',vehicle_rows);save(out,'所选方案学生时间',student_rows)
    pareto=[dict(容量_人=cap,**{k:v for k,v in chinese(r).items() if k!='容量_人'}) for cap in design['capacities'] for r in nondominated([r for r in primary if r['capacity']==cap])]
    save(out,'候选非支配方案',pareto)
    validation=dict(raw_search_solutions_audited=audited_raw,per_layout_selected_plans_audited=audited_selected,recommended_plans=14,
        all_students_served_once=True,capacity_and_walking_checked=True,operator_cost_recomputed_from_coordinates=True,
        student_schedules_recomputed=True,shared_pool_minima_checked=True,weight_sweep_monotonic_within_candidate_pool=True,
        compatible_capacity_candidate_sharing_checked=True,
        accepted_operators=operators,objective='f*K+c*D+beta*(ride+eta*walk), beta=None student-only')
    assert operators['split']>0 and operators['merge']>0
    save(out,'validation',validation)
    parameters=[['数据','仓库StudentsFinal.csv的178名合成地址学生，全部转为普通学生，学校归属保持不变'],
        ['校址与距离','原各校学生坐标中位数作为三处代理校址；局部平面曼哈顿距离，无真实道路'],
        ['参考论文','唐月梅：城市中小学生通学定制公交线路布设优化与评价方法研究；§4.3.3双目标及表5-4成本系数'],
        ['运营成本公式','C_op=f×实际用车数+c×车队服务里程'],
        ['固定费用f_元每车次',params.fixed_per_bus_trip],['里程费用c_元每km',params.variable_per_km],
        ['系数含义','100与20暂借论文算例；25/50座暂用同系数作容量控制实验，非纽约实际成本，也非车型市场报价'],
        ['学生时间公式','S=全体乘车含服务人分钟+η×全体步行人分钟'],['步行倍数η',params.walking_multiplier],
        ['联合目标','J=C_op+β×S；β单位元/(人·分钟)，仅作情景时间价值，不是票价'],
        ['时间权重β','0、0.1、0.25、0.5、1、2；另设学生时间优先；0.5为示例折中值，未经现实标定'],
        ['车队上限_辆',params.max_vehicles],['车辆使用','每条早高峰线路一车一趟；不模拟车次复用'],
        ['服务范围','每名学生恰好一次；容量25或50；整站同车；全部上车后再送学校'],
        ['站点候选','住宅门到门与原两阶段聚类各一套固定站点；分别优化后按目标择优，非联合选站全局最优'],
        ['步行与速度','集合站点步行最多10min；门到门0；车辆30km/h；按学校既有假设步速'],
        ['停站时间','上客19+2.6×人数秒；学校29+1.9×本车该校下车人数秒'],
        ['时间定义','本人上车站到达至本校下客服务结束，含本人服务与车上等待；不另加论文固定3分钟等待'],
        ['平均容量利用率','178/(实际用车数×座位数)；逐车峰值装载率=该车服务人数/容量'],
        ['里程加权装载率','各行驶段在车人数×该段里程之和/(容量×车队服务里程)'],
        ['最长个体乘车时间','在全部178名学生中取最大值，含上下车服务；不是最长线路时间，也不是人均时间'],
        ['搜索算法','变车数模拟退火，含拆线、并线、迁移、交换、反转、交叉与小规模移除重插；学校顺序枚举'],
        ['搜索预算',f"每次{design['iterations']}步×3种子；2车型×2站点模式×7目标，共84次搜索"],
        ['候选比较','合并各目标和种子的最好快照；相同学生与站点的不同容量仅共享容量可行候选，再重新选择各权重；有限候选非支配不等于全局Pareto最优'],
        ['未计入','车场到首站、末校回场、拥堵、票价收益、安全、真实上学时刻表；未设置90分钟乘车上限'],
        ['更新','表格为求解快照；更改系数后需重跑Python，Excel不自动排线']]
    save(out,'参数与假设',[dict(参数=k,取值=v) for k,v in parameters])
    save(out,'workbook_payload',dict(summary=primary_cn,all_modes=all_cn,routes=vehicle_rows,students=student_rows,
        pareto=pareto,robustness=robustness,parameters=parameters,validation=validation))
    plots(out,primary,instances,plans)
    lines=['# 运营成本与学生时间联合优化：可运行原型','', '## Material Passport','',
        '- Origin Skill: academic-research-suite / experiment-agent (run，当前会话内执行)',
        '- Origin Date: 2026-11-30','- Verification Status: 84份搜索最终解、28份模式选择解独立核验；未证明全局最优',
        '- Version Label: cost_time_tradeoff_v1','',
        '参考唐月梅论文§4.3.3的运营成本和学生乘车时间双目标结构。原文表5-4采用固定费用100元、里程费用20元/km；公式λ下标与表格含义有排列歧义，本原型使用明确字段f与c。这里保留两个原始指标，以加权扫描产生可比较候选，并非原论文NSGA-II的数值复现。','',
        '第一版使用 C_op=fK+cD，S=Σ乘车含服务分钟+ηΣ步行分钟，Jβ=C_op+βS。β是情景折算系数。两项原始目标一般存在权衡，联合加权方案不能称为两项各自同时达到最小。','',
        '## 代表方案（同一求解器、同一候选池）','',
        '|容量|目标|站点模式|车辆|里程 km|容量利用率|运营成本 元|人均乘车 min|人均通勤 min|最长个体乘车 min|',
        '|---:|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in primary_cn:
        if r['时间权重_元每人min'] in [0.,.5,None]:lines.append(f"|{r['容量_人']}|{r['方案']}|{r['站点模式']}|{r['实际用车_辆']}|{r['车队里程_km']:.2f}|{r['平均容量利用率']:.1%}|{r['运营成本合计_元']:.2f}|{r['人均乘车含服务_min']:.2f}|{r['人均通勤_min']:.2f}|{r['最长个体乘车含服务_min']:.2f}|")
    lines+=['','## 完整权重扫描','', '|容量|方案|模式|车辆|运营成本 元|人均通勤 min|最长个体乘车 min|',
        '|---:|---|---|---:|---:|---:|---:|']
    for r in primary_cn:lines.append(f"|{r['容量_人']}|{r['方案']}|{r['站点模式']}|{r['实际用车_辆']}|{r['运营成本合计_元']:.2f}|{r['人均通勤_min']:.2f}|{r['最长个体乘车含服务_min']:.2f}|")
    lines+=['','## 参数、数据与口径','', '|参数|设定|','|---|---|']+[f'|{k}|{v}|' for k,v in parameters]
    lines+=['','## 解释范围','',
        '运营成本是服务段的一次早高峰成本代理，不是完整日成本或实际财务报价。两个容量暂使用同成本系数，仅适合控制容量的算例；判断现实车型经济性需要独立标定。','',
        '论文原目标主要考虑学生乘车及车上等待；本原型延续此前学生时间口径并计入步行，以免只降低车上时间却把成本转移到步行。步行倍数η默认1，可调整。没有加入票价或收益；学生时间折算成本不是真实付款。','',
        '有限权重扫描只获得候选池中的加权最优和非支配候选，不覆盖非凸Pareto段，也不保证全局最优。新增拆线和并线使车辆数实际参与优化；精确学校顺序只针对既定上车顺序的最多三所学校。','',
        '住宅与集合站点两套布局独立排线，再选择目标较低者；这是可复核的模式候选保底，不是连续站点位置的联合优化。三种独立搜索种子用于检查算法波动，不是三套学生住址或总体统计显著性检验。','',
        '共同候选池选择结果不同于单次搜索均值。84次搜索最终结果及稳健性表单独保留；相同学生与站点的不同容量会互相复用已知容量可行候选，记录见candidate_sharing.json。14份所选方案含容量、目标、模式标识，逐车和学生表可以对应追溯。最长个体乘车与最长线路时长分别统计。','',
        '全部原始178人、代理校址和通行假设固定；与旧版IACO的算法、学校顺序搜索和车数搜索不同，不能把新旧数值差异全部归因于新增成本目标。','',
        '## 重跑','', '```bash','python cost_time_experiment.py','python report_cost_time.py',
        'python -m unittest -v test_cost_time_solver','```','',
        '依赖与此前相同，为NumPy和Matplotlib。更改费用可用 --fixed-cost、--per-km，步行倍数用 --walk-weight，车队上限用 --fleet；改变参数时请使用新 --output 目录。输入一致时会恢复保存结果。']
    (out/'成本时间联合优化报告.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(validation=validation,selected=[r for r in primary_cn if r['时间权重_元每人min'] in [0.,.5,None]]),ensure_ascii=False,indent=2))


if __name__=='__main__':main()
