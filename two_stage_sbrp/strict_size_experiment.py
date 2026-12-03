"""Size-only pickup rules, fixed clusters, hard route limits; distance is descriptive."""
import argparse,copy,hashlib,json,os,shutil,time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np
from two_stage import ROOT,csv_write
from address_density_experiment import save_json
from cluster_threshold_experiment import threshold_layout,signature,transfer_plan
from strict_pickup_experiment import make_problem,audit_strict,worker
from cost_time_experiment import saved_plan,export_plan
from cost_time_solver import canonical
from report_address_density import FONT
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

SOURCE=ROOT/'results/strict_pickup_25'
OUT=ROOT/'results/strict_size_only_25'


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=OUT);ap.add_argument('--workers',type=int,default=2);args=ap.parse_args()
    design=json.loads((SOURCE/'design.json').read_text());design=copy.deepcopy(design)
    design.update(thresholds=list(range(1,12)),walking_weights=[1.],size_only=True,
        rule='cluster size >= m -> original candidate stop; otherwise home; no mean/max walking-distance gate',
        distance_role='descriptive only; candidate clusters inherited from earlier 10-minute accessibility preprocessing; not reclustered',
        objective='f*K+c*D+0.5*(ride_student_min+walk_student_min)',
        selection_rule='original sample objective minimum; smallest m among ties; frozen on heldouts')
    args.output.mkdir(parents=True,exist_ok=True)
    if (args.output/'design.json').exists():assert json.loads((args.output/'design.json').read_text())==design
    save_json(args.output/'design.json',design);start=time.monotonic();jobs=[];receipts=[];pops={}
    for item in design['populations']:
        label=item['label'];source_pop=ROOT/'results/cluster_threshold_25'/label/'population.json';pop=json.loads(source_pop.read_text());pops[label]=pop
        folder=args.output/label;folder.mkdir(exist_ok=True)
        sources={signature(i['stops']):(case,i) for case in sorted((SOURCE/label).glob('L*')) for i in [json.loads((case/'instance.json').read_text())]}
        layouts={};thresholds=[]
        reference=next(iter(sources.values()))[1]
        for m in design['thresholds']:
            stops,a=threshold_layout(pop['students'],pop['clusters'],m);sig=signature(stops)
            if sig not in layouts:
                name=f'M{m:02d}';layouts[sig]=name;case=folder/name;case.mkdir(exist_ok=True)
                i=dict(students=pop['students'],schools=design['schools'],school_xy=design['school_xy'],stops=stops,assignment=a,
                    capacity=25,cost_parameters=design['cost_parameters'],design=design,label=label)
                save_json(case/'instance.json',i)
                _,cp,_=make_problem(i);assert all(cp.options((j,)) for j in range(len(stops)))
                source=sources.get(sig)
                if source:
                    old,old_i=source;assert old_i['students']==i['students'] and old_i['assignment']==a and old_i['cost_parameters']==i['cost_parameters']
                    assert old_i['design']['route_limits']==design['route_limits'] and old_i['design']['beta']==design['beta']
                    hashes={}
                    for file_name in [*[f'seed_{s}.json' for s in design['solver_seeds']],'runs.json','own_candidate_pool.json']:
                        file=old/file_name;hashes[file_name]=hashlib.sha256(file.read_bytes()).hexdigest();shutil.copy2(file,case/file_name)
                    receipts.append(dict(label=label,layout=name,reused=True,source=str(old.relative_to(ROOT)),source_sha256=hashes))
                else:receipts.append(dict(label=label,layout=name,reused=False))
                jobs.append(str(case))
            cluster_students=sum(len(c['students']) for c in pop['clusters'] if len(c['students'])>=max(2,m))
            thresholds.append(dict(threshold=m,layout=layouts[sig],cluster_students=cluster_students,home_students=178-cluster_students))
        save_json(folder/'population.json',dict(students=pop['students'],clusters=pop['clusters'],thresholds=thresholds,
            source_sha256=hashlib.sha256(source_pop.read_bytes()).hexdigest()))
    save_json(args.output/'reuse_receipt.json',receipts)
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futures=[ex.submit(worker,j) for j in jobs]
        for k,f in enumerate(as_completed(futures),1):f.result();print('PROGRESS',k,'/',len(jobs),flush=True)
    results=[];all_routes=[];all_students=[];raw_audited=0;layouts_audited=0
    for item in design['populations']:
        label=item['label'];folder=args.output/label;pop=json.loads((folder/'population.json').read_text());names=sorted(set(t['layout'] for t in pop['thresholds']))
        inst={n:json.loads((folder/n/'instance.json').read_text()) for n in names}
        sources=[(n,inst[n],json.loads((folder/n/'own_candidate_pool.json').read_text())) for n in names]
        for old in sorted((SOURCE/label).glob('L*')):
            i=json.loads((old/'instance.json').read_text());plan=json.loads((old/'selected/plan.json').read_text())
            sources.append(('previous_'+old.name,i,[dict(routes=plan['routes'])]))
        for name in names:
            i=inst[name];base,cp,params=make_problem(i);candidates=set()
            for seed in design['solver_seeds']:
                run=json.loads((folder/name/f'seed_{seed}.json').read_text());metrics,*_=audit_strict(i,saved_plan(cp,canonical(run['routes']),.5))
                assert abs(metrics['objective']-run['final']['objective'])<1e-6;raw_audited+=1
            for source,other,pool in sources:
                assert other['students']==i['students'] and other['school_xy']==i['school_xy']
                for part in pool:
                    mapped=canonical(part['routes']) if source==name else transfer_plan(part['routes'],other['stops'],i['stops'],i['assignment'])
                    if mapped is None:continue
                    repaired=cp.repair_by_splitting(mapped)
                    if repaired is not None:assert cp.feasible(repaired);candidates.add(repaired)
            best=min(candidates,key=lambda r:(cp.score(r,.5)['objective'],cp.score(r,.5)['operating_cost'],cp.score(r,.5)['student_generalized_min'],r))
            plan=saved_plan(cp,best,.5,'size-only own/previous strict compatible candidates; repaired and rescored')
            metrics,routes,student,events=audit_strict(i,plan)
            assert abs(metrics['objective']-min(cp.score(r,.5)['objective'] for r in candidates))<1e-6
            export_plan(folder/name/'selected',i,plan);save_json(folder/name/'shared_pool.json',[dict(routes=[list(r) for r in key]) for key in sorted(candidates)])
            d=[abs(s['x']-i['stops'][a]['x'])+abs(s['y']-i['stops'][a]['y']) for s,a in zip(i['students'],i['assignment'])]
            extra=dict(mean_walk_m=sum(d)/178,max_walk_m=max(d),over500=sum(x>500+1e-7 for x in d))
            for t in pop['thresholds']:
                if t['layout']==name:results.append(dict(label=label,**t,**metrics,**extra))
            for r in routes:all_routes.append(dict(样本=label,布局=name,对应门槛=','.join(str(t['threshold']) for t in pop['thresholds'] if t['layout']==name),**r))
            by_id={s['id']:s for s in i['students']}
            for r in student:
                all_students.append(dict(样本=label,布局=name,学生编号=str(r['student_id']),线路=f"V{r['vehicle']+1:02d}",学校=r['school'],
                    走行距离_m=r['walking_s']*by_id[r['student_id']]['walking_speed'],走行_min=r['walking_s']/60,乘车_min=r['ride_and_service_s']/60,通勤_min=r['commute_s']/60))
            layouts_audited+=1;print('SELECTED',label,name,'K',metrics['vehicles'],flush=True)
    label_order={item['label']:j for j,item in enumerate(design['populations'])};results.sort(key=lambda r:(label_order[r['label']],r['threshold']))
    original=[r for r in results if r['label']=='original'];choice=min(original,key=lambda r:(r['objective'],r['threshold']))['threshold']
    fixed=[next(r for r in results if r['label']==item['label'] and r['threshold']==choice) for item in design['populations']]
    save_json(args.output/'all_results.json',results);save_json(args.output/'frozen_rule.json',dict(threshold=choice,results=fixed))
    def cn(r):return dict(样本=r['label'],人数门槛=r['threshold'],集合人数=r['cluster_students'],到户人数=r['home_students'],上车站数=r['stops'],用车数=r['vehicles'],
        车队里程_km=r['fleet_distance_km'],容量利用率=r['capacity_utilization'],里程装载率=r['distance_weighted_occupancy'],运营成本_元=r['operator_cost'],
        人均步行_m=r['mean_walk_m'],最长步行_m=r['max_walk_m'],人均乘车_min=r['mean_ride_min'],人均通勤_min=r['mean_commute_min'],最长个体乘车_min=r['max_individual_ride_min'],
        最长线路_km=r['max_route_km'],最长线路_min=r['max_route_min'],最多上车站=r['max_pickup_stops'],联合目标_元=r['objective'],布局=r['layout'])
    for name,data in [('仅人数门槛结果',[cn(r) for r in results]),('固定门槛验证',[cn(r) for r in fixed]),('逐车参数',all_routes),('学生时间',all_students)]:
        save_json(args.output/f'{name}.json',data);csv_write(args.output/f'{name}.csv',data)
    reused=sum(r['reused'] for r in receipts)*5;new=(len(jobs)-sum(r['reused'] for r in receipts))*5
    validation=dict(unique_layouts=layouts_audited,searches_audited=raw_audited,reused_searches=reused,new_searches=new,threshold_results=len(results),
        vehicle_records=len(all_routes),student_records=len(all_students),all_178_served=True,hard_10km_30min_3_pickups_passed=True,
        no_walking_distance_gate=True,fixed_source_clusters=True,source_clusters_historically_walk_accessible=True,heldout_threshold_frozen=True,
        chosen_threshold=choice,elapsed_s=time.monotonic()-start,global_optimality_proven=False)
    assert raw_audited==reused+new
    save_json(args.output/'validation.json',validation)
    fig,axes=plt.subplots(2,3,figsize=(13,7),layout='constrained')
    for ax,(key,title) in zip(axes.flat,[('vehicles','车辆数 / 辆'),('operator_cost','运营成本 / 元'),('capacity_utilization','容量利用率 / %'),
        ('mean_commute_min','人均通勤 / min'),('max_individual_ride_min','最长个体乘车 / min'),('fleet_distance_km','车队里程 / km')]):
        scale=100 if key=='capacity_utilization' else 1;ax.plot([r['threshold'] for r in original],[r[key]*scale for r in original],'o-',color='#336B87')
        ax.axvline(choice,color='#B72D45',ls='--');ax.set_xticks(range(1,12));ax.set_title(title,fontproperties=FONT);ax.set_xlabel('仅人数门槛m',fontproperties=FONT);ax.grid(axis='y',alpha=.15)
    fig.suptitle('原始178人：仅按簇内人数选择集合或到户\n25座，硬性10km/30min/最多3个上车站；距离只作统计，不用于选站',fontproperties=FONT,fontsize=13)
    fig.savefig(args.output/'仅人数门槛_严格线路结果.png',dpi=155,bbox_inches='tight');plt.close(fig)
    parameters=[('研究变量','仅簇内人数m：达到门槛集合，否则逐户；m=1—11'),('选站距离条件','不使用平均或最长步行距离门槛'),('候选簇来源','沿用前次固定簇，历史生成方法含10分钟可达性；本轮未重新生成无限步行候选簇'),
        ('目标','J=100K+20D+0.5×Σ(乘车含服务分钟+步行分钟)，η=1'),('车辆','25座，上限178辆，实际数量优化；一车一趟早高峰'),('线路限制','硬性≤10km、≤30分钟、≤3个上车站，学校访问另计'),
        ('时长口径','首站到达至末校下客完成，含行驶与上下客，不计车场段'),('距离口径','代理校址及局部曼哈顿距离，无真实路网'),('门槛等价','1/2相同；原始m≥9为全部到户；不同样本退化点可能不同'),('验证','原始样本选门槛，两个验证样本固定应用'),
        ('计算',f'{new}次新搜索，复用{reused}次，合计核验{raw_audited}次；每次5000步、5个种子'),('全局性','有限候选的启发式结果，未证明全局最优')]
    save_json(args.output/'统计口径.json',[dict(参数=a,说明=b) for a,b in parameters])
    lines=['# 严格线路限制下：仅按聚类人数选择接送方式','',
        '主实验只用簇内人数决定集合/到户，不再设置平均或最长走行距离门槛。继续保留用户已确认的10km、30分钟、3个上车站限制。',
        '固定候选簇沿用历史带10分钟可达性条件的聚类结果，因此本轮不等于重新生成无限步行范围的候选簇。所有已有布局均满足原可达性，其距离不参与选站筛选。',
        '步行仍计入学生通勤时间，主目标η=1，费用100元/车次、20元/km及β=0.5沿用前次假设。',
        f'新增{new}次搜索，复用{reused}次相同物理布局的搜索，共核验{raw_audited}次、{layouts_audited}种布局、{len(all_routes)}条逐车记录。','',
        '|m|集合/到户人数|上车站|车数|km|容量利用率|成本元|人均通勤min|最长个体乘车min|最长线路km|最长线路min|',
        '|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in original:lines.append(f"|{r['threshold']}|{r['cluster_students']}/{r['home_students']}|{r['stops']}|{r['vehicles']}|{r['fleet_distance_km']:.2f}|{r['capacity_utilization']:.1%}|{r['operator_cost']:.2f}|{r['mean_commute_min']:.2f}|{r['max_individual_ride_min']:.2f}|{r['max_route_km']:.3f}|{r['max_route_min']:.3f}|")
    lines+=['',f'原始样本选择m={choice}。m=1/2物理相同，不能识别唯一1人临界值。','',
        '## 固定门槛验证','|样本|门槛|车辆|成本元|人均通勤min|最长线路km|最长线路min|','|---|---:|---:|---:|---:|---:|---:|']
    for r in fixed:lines.append(f"|{r['label']}|{choice}|{r['vehicles']}|{r['operator_cost']:.2f}|{r['mean_commute_min']:.2f}|{r['max_route_km']:.3f}|{r['max_route_min']:.3f}|")
    lines+=['','研究的是固定簇下的人数规则，并未单独操纵局部空间密度。门槛提高通常增加住宅上车点，3站限制会机械性抬高车辆数量下限。',
        '两个同源合成验证样本用于初步检查，不能证明普遍阈值。数据为合成地址、校址及费用均有假设，不代表真实路网运行结果。',
        '30km/h与原服务时间下，10km/3站/3校/25座隐含线路≤24.275min，30分钟不是独立起作用的限制。',
        '复现：python strict_size_experiment.py；各样本/M*/selected/ 保存实际线路、逐车参数和学生日程。']
    (args.output/'仅人数门槛实验报告.md').write_text('\n'.join(lines)+'\n')
    print('COMPLETE',json.dumps(validation,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
