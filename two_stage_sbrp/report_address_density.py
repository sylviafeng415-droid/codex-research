"""Audit and report saved coordinate-proxy experiments; no optimization here."""
from __future__ import annotations
import argparse,hashlib,json,os,math
from pathlib import Path
import numpy as np
from address_density_experiment import DEFAULT_OUT,spatial_frame,generate_pool,route_table
from two_stage import ROOT,SOURCE,Problem,verify,csv_write
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties


FONT_PATH=next((p for p in [os.environ.get('SBRP_FONT',''),
    '/System/Library/Fonts/Supplemental/Arial Unicode.ttf',
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
    '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'] if p and Path(p).is_file()),None)
FONT=FontProperties(fname=FONT_PATH) if FONT_PATH else FontProperties(family='DejaVu Sans')
MODE={'cluster':'聚类集合站点','door':'门到门'}


def dump(out,name,rows):
    (out/f'{name}.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    if isinstance(rows,list):csv_write(out/f'{name}.csv',rows)


def average_rows(rows):
    keys=['stops','vehicles','mean_walk_min','mean_ride_min','mean_commute_min','max_ride_min',
          'fleet_distance_km','fleet_driving_min','fleet_route_min','routing_seconds']
    return {key:float(np.mean([r[key] for r in rows])) for key in keys}


def best_solution(out,cap,mode):
    folder=out/f'baseline_C{cap}'/f'N178_{mode}'
    inst=json.loads((folder/'instance.json').read_text())
    results=[json.loads(p.read_text()) for p in sorted(folder.glob('seed_*.json'))]
    result=min(results,key=lambda r:r['total_commute_s'])
    p=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],cap,0,inst['fleet_upper'])
    checks,records,events=verify(p,result,inst['assignment'])
    return p,result,records


def make_plots(out,design,spatial,summary):
    plt.rcParams['axes.unicode_minus']=False
    source,schools,school_xy,projection,bounds=spatial_frame()
    fig,axes=plt.subplots(1,3,figsize=(14,6),layout='constrained')
    points=[source,generate_pool(178,design['spatial_seeds'][0],design['sigma_m']),
            generate_pool(max(design['counts']),design['spatial_seeds'][0],design['sigma_m'])]
    for ax,students,title in zip(axes,points,['仓库原始合成地址：178人','按原分布生成：178人',f"按原分布生成：{max(design['counts'])}人"]):
        for school,c in zip(schools,['#277DA8','#E98A37','#6D9E55']):
            xy=np.array([[s['x'],s['y']] for s in students if s['school']==school])/1000
            ax.scatter(xy[:,0],xy[:,1],s=9,alpha=.6,color=c,label=f'学校{school}学生')
        ax.scatter(school_xy[:,0]/1000,school_xy[:,1]/1000,marker='*',s=130,color='#b9233c',label='假设校址',zorder=5)
        ax.set_xlim(bounds[:,0]/1000);ax.set_ylim(bounds[:,1]/1000);ax.set_aspect('equal')
        ax.set_xlabel('局部东西坐标 / km',fontproperties=FONT);ax.set_ylabel('局部南北坐标 / km',fontproperties=FONT)
        ax.set_title(title,fontproperties=FONT);ax.grid(alpha=.15)
    axes[0].legend(prop=FONT,loc='lower right')
    fig.suptitle(f"固定服务矩形 {design['area_km2']:.2f} km²；校址为原各校学生坐标中位数\n新增坐标使用按校重采样和200米标准差扰动；图中没有真实道路",fontproperties=FONT,fontsize=12)
    fig.savefig(out/'学生分布与固定校址.png',dpi=160);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(13,5.5),layout='constrained')
    for cap,ax in zip([25,50],axes):
        for seed in design['spatial_seeds']:
            r=[r for r in spatial if r['容量_人']==cap and r['空间种子']==seed]
            ax.plot([x['密度_人每km2'] for x in r],[x['聚类减门到门_min'] for x in r],'-o',ms=3,alpha=.55,label=str(seed))
        r=[r for r in summary if r['容量_人']==cap]
        ax.plot([x['密度_人每km2'] for x in r],[x['聚类减门到门均值_min'] for x in r],'k--',lw=2,label='5套空间分布等权均值')
        ax.axhline(0,color='#777777',lw=1);ax.set_xscale('log');ax.grid(alpha=.2)
        ticks=[n/design['area_km2'] for n in design['counts']]
        ax.set_xticks(ticks,[f'{x:.2f}' for x in ticks]);ax.tick_params(axis='x',labelsize=9)
        ax.set_xlabel('学生密度 / 人每平方公里（对数坐标）',fontproperties=FONT)
        ax.set_ylabel('聚类 − 门到门：平均通勤时间差 / min',fontproperties=FONT)
        ax.set_title(f'{cap} 座：负值表示聚类通勤较短',fontproperties=FONT)
        ax.legend(prop=FontProperties(fname=FONT.get_file(),size=8))
    fig.suptitle('以仓库住址空间分布为基础，固定较大区域与假设校址\n每条细线代表一套模拟学生；每点为三个排线种子的均值',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'仓库地址密度对照.png',dpi=170);plt.close(fig)
    fig,axes=plt.subplots(2,2,figsize=(13,13),layout='constrained')
    baseline_routes=[]
    for cap,rowaxes in zip([25,50],axes):
        for mode,ax in zip(['door','cluster'],rowaxes):
            p,result,records=best_solution(out,cap,mode)
            studentxy=np.array([[s['x'],s['y']] for s in p.students])/1000;xy=p.xy/1000
            ax.scatter(studentxy[:,0],studentxy[:,1],s=8,color='#b2b7bc',alpha=.55)
            colors=plt.get_cmap('tab20')
            for v,(route,order) in enumerate(zip(result['routes'],result['school_orders'])):
                nodes=route+[p.n+s for s in order];c=colors(v%20)
                ax.plot(xy[nodes,0],xy[nodes,1],color=c,lw=1.15,alpha=.8,label=f'V{v+1:02d}')
                ax.scatter(xy[route,0],xy[route,1],s=12,facecolor='white',edgecolor=c,zorder=3)
            ax.scatter(p.school_xy[:,0]/1000,p.school_xy[:,1]/1000,marker='*',s=160,color='#bf243d',zorder=6)
            for sc,point in zip(p.schools,p.school_xy/1000):ax.annotate(sc,point,xytext=(5,5),textcoords='offset points',fontsize=8)
            ax.set_xlim(bounds[:,0]/1000);ax.set_ylim(bounds[:,1]/1000);ax.set_aspect('equal');ax.grid(alpha=.15)
            ax.set_xlabel('局部东西坐标 / km',fontproperties=FONT);ax.set_ylabel('局部南北坐标 / km',fontproperties=FONT)
            ax.set_title(f"{cap}座 · {MODE[mode]}：{len(result['routes'])}辆，{p.n}个上车点\n展示种子{result['seed']}，平均通勤{result['total_commute_s']/178/60:.2f} min",fontproperties=FONT,fontsize=11)
            ax.legend(ncol=4,fontsize=7,loc='lower right')
            baseline_routes.extend(dict(容量_人=cap,服务方式=MODE[mode],展示种子=result['seed'],**{k:v for k,v in r.items() if k!='容量_人'}) for r in route_table(p,result,records))
    fig.suptitle('原始178名学生的具体线路：每个方案展示三个种子中通勤目标最小的解\n灰点为学生，红星为假设校址；连线示意访问顺序，里程按曼哈顿模型计算',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'原始178人线路对照.png',dpi=160);plt.close(fig)
    dump(out,'原始178人展示解线路参数',baseline_routes)
    return baseline_routes


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=DEFAULT_OUT);args=ap.parse_args();out=args.output
    design=json.loads((out/'design.json').read_text());all_runs=[];verified=0;signatures={}
    source,schools,school_xy,projection,bounds=spatial_frame()
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==design['source_sha256']
    coordinates=out/'学生分布';coordinates.mkdir(exist_ok=True)
    def geographic(x,y):
        return (projection['lon0']+x/(111320*math.cos(math.radians(projection['lat0']))),
                projection['lat0']+y/111320)
    school_rows=[]
    for school,(x,y) in zip(schools,school_xy):
        lon,lat=geographic(x,y)
        school_rows.append(dict(学校编号=school,局部x_m=float(x),局部y_m=float(y),经度=lon,纬度=lat,位置类型='原始分校学生坐标中位数；非真实校址'))
    dump(out,'学校代理坐标',school_rows)
    for label,spatial_seed,counts in [('baseline',None,[178])]+[(f'spatial_{s}',s,design['counts']) for s in design['spatial_seeds']]:
        pool=source if spatial_seed is None else generate_pool(max(counts),spatial_seed,design['sigma_m'])
        coordinate_rows=[]
        for s in pool:
            lon,lat=geographic(s['x'],s['y'])
            coordinate_rows.append(dict(学生编号=s['id'],学校编号=s['school'],局部x_m=s['x'],局部y_m=s['y'],经度=lon,纬度=lat,
                来源中心学生编号=s.get('source_anchor_student_id',s['id']),是否新增模拟学生=spatial_seed is not None))
        csv_write(coordinates/f'{label}_最大人数坐标.csv',coordinate_rows)
        for cap in design['capacities']:
            group=out/f'{label}_C{cap}';runs=json.loads((group/'runs.json').read_text())
            assert len(runs)==len(counts)*2*len(design['solver_seeds'])
            all_runs.extend(runs)
            for n in counts:
                expected=[(s['id'],s['x'],s['y'],s['school']) for s in pool[:n]]
                for mode in ['cluster','door']:
                    folder=group/f'N{n}_{mode}';inst=json.loads((folder/'instance.json').read_text())
                    np.testing.assert_array_equal(inst['school_xy'],school_xy);np.testing.assert_array_equal(inst['bounds_m'],bounds)
                    assert inst['area_km2']==design['area_km2'] and inst['capacity']==cap
                    signature=[(s['id'],s['x'],s['y'],s['school']) for s in inst['students']]
                    assert signature==expected
                    key=(label,n)
                    if key in signatures:assert signatures[key]==signature
                    else:signatures[key]=signature
                    assert all(not s['fixed'] and s['wheelchair']==0 for s in inst['students'])
                    p=Problem(inst['students'],schools,school_xy,inst['stops'],cap,0,inst['fleet_upper'])
                    for seed in design['solver_seeds']:
                        result=json.loads((folder/f'seed_{seed}.json').read_text());checks,records,events=verify(p,result,inst['assignment'])
                        match=[r for r in runs if r['students']==n and r['mode']==mode and r['solver_seed']==seed];assert len(match)==1
                        assert abs(checks['mean_commute_min']-match[0]['mean_commute_min'])<1e-8
                        assert sum(r['服务人数_人'] for r in route_table(p,result,records))==n
                        if mode=='door':assert all(r['walking_s']==0 for r in records)
                        verified+=1
    assert len(all_runs)==verified==design['expected_runs']
    dump(out,'全部运行结果',all_runs)
    baseline=[]
    for cap in design['capacities']:
        for mode in ['door','cluster']:
            r=[r for r in all_runs if r['label']=='baseline' and r['capacity']==cap and r['mode']==mode];a=average_rows(r)
            baseline.append(dict(容量_人=cap,服务方式=MODE[mode],学生人数=178,密度_人每km2=178/design['area_km2'],
                上车点均值=a['stops'],车辆数均值=a['vehicles'],平均步行_min=a['mean_walk_min'],
                平均乘车含服务_min=a['mean_ride_min'],平均通勤_min=a['mean_commute_min'],
                平均车队里程_km=a['fleet_distance_km'],平均车队纯行驶_min=a['fleet_driving_min'],
                平均车队线路总时间_min=a['fleet_route_min'],种子间通勤标准差_min=float(np.std([x['mean_commute_min'] for x in r],ddof=1))))
    dump(out,'原始178人基准汇总',baseline)
    spatial=[];crossings=[]
    for seed in design['spatial_seeds']:
        for cap in design['capacities']:
            local=[]
            for n in design['counts']:
                modes={mode:sorted([r for r in all_runs if r['spatial_seed']==seed and r['capacity']==cap and r['students']==n and r['mode']==mode],key=lambda r:r['solver_seed']) for mode in ['cluster','door']}
                c,d=average_rows(modes['cluster']),average_rows(modes['door'])
                delta=[x['mean_commute_min']-y['mean_commute_min'] for x,y in zip(modes['cluster'],modes['door'])]
                row=dict(空间种子=seed,容量_人=cap,学生人数=n,密度_人每km2=n/design['area_km2'],
                    门到门平均通勤_min=d['mean_commute_min'],聚类平均通勤_min=c['mean_commute_min'],
                    聚类减门到门_min=float(np.mean(delta)),搜索差额最小_min=float(min(delta)),搜索差额最大_min=float(max(delta)),
                    门到门车辆数均值=d['vehicles'],聚类车辆数均值=c['vehicles'],
                    门到门里程均值_km=d['fleet_distance_km'],聚类里程均值_km=c['fleet_distance_km'],
                    聚类平均步行_min=c['mean_walk_min'])
                spatial.append(row);local.append(row)
            found=[]
            for a,b in zip(local,local[1:]):
                if a['聚类减门到门_min']*b['聚类减门到门_min']<0:
                    found.append(dict(空间种子=seed,容量_人=cap,左侧人数=a['学生人数'],右侧人数=b['学生人数'],
                        左侧密度=a['密度_人每km2'],右侧密度=b['密度_人每km2'],
                        方向='门到门转聚类' if a['聚类减门到门_min']>0 else '聚类转门到门'))
            if not found:found=[dict(空间种子=seed,容量_人=cap,左侧人数=None,右侧人数=None,左侧密度=None,右侧密度=None,方向='采样未发现均值变号')]
            crossings.extend(found)
    dump(out,'各空间分布对照',spatial);dump(out,'采样交叉区间',crossings)
    summary=[]
    for cap in design['capacities']:
        for n in design['counts']:
            rows=[r for r in spatial if r['容量_人']==cap and r['学生人数']==n];delta=np.array([r['聚类减门到门_min'] for r in rows])
            summary.append(dict(容量_人=cap,学生人数=n,密度_人每km2=n/design['area_km2'],空间组数=len(rows),
                门到门平均通勤_min=float(np.mean([r['门到门平均通勤_min'] for r in rows])),
                聚类平均通勤_min=float(np.mean([r['聚类平均通勤_min'] for r in rows])),
                聚类减门到门均值_min=float(delta.mean()),空间间标准差_min=float(delta.std(ddof=1)),
                最小空间差额_min=float(delta.min()),最大空间差额_min=float(delta.max()),
                聚类较短组数=int((delta < -1e-8).sum()),门到门较短组数=int((delta > 1e-8).sum()),
                门到门车辆数均值=float(np.mean([r['门到门车辆数均值'] for r in rows])),
                聚类车辆数均值=float(np.mean([r['聚类车辆数均值'] for r in rows]))))
    dump(out,'密度实验汇总',summary)
    budget=[];longer_verified=0
    longer=out/'longer_search'
    if longer.exists():
        budget=json.loads((longer/'基准搜索预算对照.json').read_text())
        for cap in design['capacities']:
            for mode in ['door','cluster']:
                folder=longer/f'baseline_C{cap}'/f'N178_{mode}'
                inst=json.loads((folder/'instance.json').read_text())
                assert [(s['id'],s['x'],s['y'],s['school']) for s in inst['students']]==signatures[('baseline',178)]
                np.testing.assert_array_equal(inst['school_xy'],school_xy)
                p=Problem(inst['students'],schools,school_xy,inst['stops'],cap,0,inst['fleet_upper'])
                for seed in design['solver_seeds']:
                    result=json.loads((folder/f'seed_{seed}.json').read_text());assert result['iterations']==60 and result['ants']==30
                    verify(p,result,inst['assignment']);longer_verified+=1
        assert longer_verified==12
    validation=dict(saved_solutions_checked=verified,additional_longer_search_solutions_checked=longer_verified,
                    fixed_schools=True,fixed_region=True,
                    paired_coordinates_across_capacity_and_service=True,nested_generated_populations=True,
                    all_ordinary_students=True,recomputed_student_schedules=True,
                    original_baseline_is_separate=True,source_sha256=design['source_sha256'])
    dump(out,'validation',validation)
    routes=make_plots(out,design,spatial,summary)
    parameters=[['源数据','BUILTNYU/ShoolBusRouting_MixedRide；提交 b1b704708664d02e8e5ae1983028272e2b9667a9；StudentsFinal.csv；178名合成学生'],
        ['服务区域',f"原始地址外包矩形四周各扩展250m，{design['area_km2']:.6f} km²；固定边界，不随样本人数变化；包含水面等可能不可用区域"],
        ['学校位置','按原始178人分校计算坐标中位数；固定3处代理校址，并非真实学校坐标'],
        ['原学校人数','15881:54；20259:92；20517:32'],['全部学生','普通学生；不保留轮椅或固定上门约束'],
        ['校车资格','全部原始和生成学生均保留；不依据代理校址剔除近校学生'],
        ['距离','经纬度转换为局部米坐标后采用曼哈顿距离；无真实路网'],
        ['新增学生','按学校从原住址有放回抽取中心，加每轴标准差200m的独立高斯扰动；反射回固定矩形；保留来源学生编号'],
        ['学校比例','按54:92:32构造平衡前缀；较小人数地址、学校和编号不变'],
        ['生成规模','、'.join(map(str,design['counts']))],['独立空间种子','、'.join(map(str,design['spatial_seeds']))],
        ['搜索种子','、'.join(map(str,design['solver_seeds']))],['容量','25和50人；可用车辆数上限不绑定；实际用车由启发式产生'],
        ['搜索预算',f"每次{design['iterations']}轮×{design['ants']}只蚂蚁，开启跨线路迁移与交换"],
        ['速度','车辆30 km/h；步行15881:1.0621，20259:1.08，20517:1.2333 m/s；学段为沿用的假设标签'],
        ['步行上限','集合站点600秒；门到门0秒'],['上客服务','19+2.6×人数 秒'],['学校服务','29+1.9×本车该校下车人数 秒'],
        ['目标','最小化全体学生步行＋乘车含上下车服务时间之和'],
        ['线路总时间','首个上车点到达至最后学校服务完成；不含车场段'],['乘车时限','未设90分钟上限'],
        ['表格更新','求解结果快照；修改表格不自动重新优化，应重新运行实验脚本']]
    dump(out,'参数与假设',[dict(参数=k,取值=v) for k,v in parameters])
    dump(out,'workbook_payload',dict(baseline=baseline,summary=summary,spatial=spatial,crossings=crossings,
                                   routes=routes,parameters=parameters,validation=validation,budget=budget))
    lines=['# 仓库地址支持的固定区域密度实验','', '## Material Passport','',
        '- Origin Skill: academic-research-suite / experiment-agent (run，当前会话内执行)',
        '- Origin Date: 2026-11-27','- Verification Status: 保存线路逐一核验通过；未证明全局最优或真实道路可行',
        '- Version Label: address_density_v1','',
        f"原始178人单独作为基准；5套生成住址×{len(design['counts'])}种人数×2种容量×2种服务×3个搜索种子，加12次基准，共{verified}次求解。两阶段算法沿用已有实现，并使用等价的向量化构造过程。",'',
        '## 原始178人基准（每格为三个搜索种子的均值）','',
        '|容量|服务|上车点|车辆|平均步行 min|平均乘车含服务 min|平均通勤 min|车队里程 km|',
        '|---:|---|---:|---:|---:|---:|---:|---:|']
    for r in baseline:lines.append(f"|{r['容量_人']}|{r['服务方式']}|{r['上车点均值']:.0f}|{r['车辆数均值']:.2f}|{r['平均步行_min']:.2f}|{r['平均乘车含服务_min']:.2f}|{r['平均通勤_min']:.2f}|{r['平均车队里程_km']:.2f}|")
    if budget:
        lines+=['','## 原始178人更长搜索检查','',
            '保持学生、站点和所有服务参数不变，仅将搜索预算由20轮×10蚂蚁提高到60轮×30蚂蚁。这12次求解单独核验，不计为新的空间样本；更长搜索也不保证全局最优。','',
            '|容量|服务方式|搜索预算|平均通勤 min|最短种子 min|最长种子 min|',
            '|---:|---|---|---:|---:|---:|']
        for r in budget:lines.append(f"|{r['容量_人']}|{r['服务方式']}|{r['搜索预算']}|{r['平均通勤_min']:.2f}|{r['最短种子通勤_min']:.2f}|{r['最长种子通勤_min']:.2f}|")
    lines+=['','## 密度扫描（先平均三个搜索种子，再等权平均五套空间分布）','',
        '|容量|人数|密度 人/km²|门到门通勤 min|聚类通勤 min|聚类减门到门 min|聚类较短组数/5|',
        '|---:|---:|---:|---:|---:|---:|---:|']
    for r in summary:lines.append(f"|{r['容量_人']}|{r['学生人数']}|{r['密度_人每km2']:.2f}|{r['门到门平均通勤_min']:.2f}|{r['聚类平均通勤_min']:.2f}|{r['聚类减门到门均值_min']:.2f}|{r['聚类较短组数']}|")
    lines+=['','## 本轮观察','',
        '原始178人基准中，25座与50座均为门到门平均通勤较短；增大搜索预算后，这一平均值排序没有反转。生成的五套178人样本中，25座均为门到门较短，而50座均为聚类较短。因此，即便人数和面积相同，也不能直接将生成样本的结论套给原始地址样本。','',
        '生成300人、25座时，聚类在五套分布中的三套较短，跨组平均只短约0.15分钟；其余两套仍是门到门较短。这个点接近转换区域，不能解释成稳定优势。600、900、1200、1800人四个采样规模中，两种容量均在五套分布上表现为聚类通勤较短。','',
        '时间收益同时伴随装载与用车数量变化。例如1800人时，25座门到门平均72辆、聚类约80.67辆；50座分别36辆和37.60辆。因此，高密度时间收益不等于在相同实际车队数量下取得同样收益，也不证明车辆总成本更低。']
    lines+=['','## 相邻采样点之间的均值变号','',
        '|空间种子|容量|人数区间|密度区间 人/km²|方向|','|---:|---:|---|---|---|']
    for r in crossings:
        lines.append(f"|{r['空间种子']}|{r['容量_人']}|{r['左侧人数']}–{r['右侧人数']}|{r['左侧密度']:.2f}–{r['右侧密度']:.2f}|{r['方向']}|" if r['左侧人数'] else f"|{r['空间种子']}|{r['容量_人']}|—|—|{r['方向']}|")
    lines+=['','## 参数与假设','', '|项目|内容|','|---|---|']+[f'|{k}|{v}|' for k,v in parameters]
    lines+=['','## 解释范围','',
        '密度按固定矩形面积计算，是本实验的名义密度，不是经过陆地或实际学区边界修正的人口密度。生成样本反映原合成地址的学校条件分布，不能当成真实城市学生总体。五套空间样本只支持描述性稳健性检查，三个搜索种子也不是三套学生分布。', '',
        '原始178人基准与生成178人是不同样本，分别报告。生成的最大人数池固定后取前缀；随人数增长，学校人数比例基本固定，但更多住址和局部密度也随之出现，不能声称隔离了所有空间特征。','',
        '相邻采样均值变号只说明两个测试规模之间出现优劣变化，不能精确定位临界密度。未发现变号也不证明不存在临界点。簇划分和车辆装载会离散跳变，搜索预算有限，不能将所有变号解释成理论相变。','',
        '本轮保留全部学生，且使用三所原始学校的代理位置；前轮9km²实验采用四所学校并筛除近校学生。两轮之间同时改变了面积、空间分布、学校和资格规则，不能把结果差异单独归因于区域增大。','',
        '平均通勤较短不等于车队里程、车辆成本、安全或现实可实施性更好。不同容量下实际用车数量不同，不是固定车队预算实验。无道路障碍、拥堵、车场段和最大乘车时限。','',
        '线路图只示意节点访问顺序。图中每个方案展示三个搜索种子中通勤目标最小的一次，基准表则汇总三次平均，二者口径已明确区分。完整逐车参数、学生时间和逐站日程保存在各场景目录。','',
        '## 重跑','', '```bash',
        'python address_density_experiment.py', 'python report_address_density.py','```','',
        '默认两进程计算。已有结果会在输入与参数一致时读取并重新核验；更改实验设计请使用新的 `--output` 目录。源文件哈希、参数、Python和NumPy版本保存在 design.json。']
    (out/'仓库地址实验报告.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(verified=verified,baseline=baseline,crossings=crossings),ensure_ascii=False,indent=2))


if __name__=='__main__':main()
