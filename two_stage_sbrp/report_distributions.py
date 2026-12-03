"""Recompute saved solutions and compare distribution families descriptively."""
from __future__ import annotations
import argparse,hashlib,json,os
from pathlib import Path
import numpy as np
from distribution_experiment import OUT,FAMILIES,NAMES,generate_population,geometry,spatial_frame
from address_density_experiment import route_table
from two_stage import ROOT,SOURCE,Problem,verify,csv_write
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.ticker import NullFormatter
from report_address_density import FONT,MODE


def save(out,name,rows):
    (out/f'{name}.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    if isinstance(rows,list):csv_write(out/f'{name}.csv',rows)


def means(rows):
    keys=['mean_commute_min','mean_walk_min','mean_ride_min','vehicles','stops','fleet_distance_km','fleet_driving_min','fleet_route_min']
    return {k:float(np.mean([r[k] for r in rows])) for k in keys}


def crossing_rows(rows,extra):
    changes=[]
    for a,b in zip(rows,rows[1:]):
        if a['时间差_min']*b['时间差_min']<0:
            changes.append(dict(**extra,左侧人数=a['学生人数'],右侧人数=b['学生人数'],
                左侧密度=a['密度_人每km2'],右侧密度=b['密度_人每km2'],
                方向='门到门转聚类' if a['时间差_min']>0 else '聚类转门到门'))
    if not changes:
        state='采样未发现均值变号'
        if all(r['时间差_min']<0 for r in rows):state='全部采样点聚类较短'
        if all(r['时间差_min']>0 for r in rows):state='全部采样点门到门较短'
        changes=[dict(**extra,左侧人数=None,右侧人数=None,左侧密度=None,右侧密度=None,方向=state)]
    return changes


def plots(out,design,summary):
    plt.rcParams['axes.unicode_minus']=False
    source,schools,school_xy,projection,bounds=spatial_frame()
    colors={'uniform':'#3B7CA5','clustered':'#D57930','ribbon':'#478862'}
    fig,axes=plt.subplots(1,3,figsize=(14,6),layout='constrained')
    for family,ax in zip(FAMILIES,axes):
        students=generate_population(family,600,design['spatial_seeds'][0])
        for school,c in zip(schools,['#3178A5','#D78030','#5B945E']):
            xy=np.array([[s['x'],s['y']] for s in students if s['school']==school])/1000
            ax.scatter(xy[:,0],xy[:,1],s=9,color=c,alpha=.55,label=f'学校{school}')
        ax.scatter(school_xy[:,0]/1000,school_xy[:,1]/1000,marker='*',s=150,color='#B5233A',zorder=6,label='假设校址')
        ax.set_xlim(bounds[:,0]/1000);ax.set_ylim(bounds[:,1]/1000);ax.set_aspect('equal');ax.grid(alpha=.15)
        ax.set_title(NAMES[family],fontproperties=FONT);ax.set_xlabel('局部东西坐标 / km',fontproperties=FONT)
        ax.set_ylabel('局部南北坐标 / km',fontproperties=FONT)
    axes[0].legend(prop=FontProperties(fname=FONT.get_file(),size=8),loc='lower right')
    fig.suptitle(f"三种分布均为600人，固定区域{design['area_km2']:.2f}km²，名义密度{600/design['area_km2']:.2f}人/km²\n学校标签独立于位置；所有地址均为模拟生成，红星为代理校址，无真实道路",fontproperties=FONT,fontsize=12)
    fig.savefig(out/'三类学生分布.png',dpi=165);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(13,5.7),layout='constrained')
    for cap,ax in zip([25,50],axes):
        for family in FAMILIES:
            rows=[r for r in summary if r['容量_人']==cap and r['分布类型']==NAMES[family]]
            x=np.array([r['密度_人每km2'] for r in rows]);y=np.array([r['时间差_min'] for r in rows])
            ax.plot(x,y,'-o',color=colors[family],lw=2,ms=4,label=NAMES[family])
            ax.fill_between(x,[r['最小空间差额_min'] for r in rows],[r['最大空间差额_min'] for r in rows],color=colors[family],alpha=.12)
        ticks=[n/design['area_km2'] for n in design['counts']]
        ax.axhline(0,color='#777777',lw=1);ax.set_xscale('log');ax.set_xticks(ticks,[f'{x:.2f}' for x in ticks])
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.grid(alpha=.18);ax.set_title(f'{cap}座',fontproperties=FONT)
        ax.set_xlabel('名义学生密度 / 人每平方公里（对数坐标）',fontproperties=FONT)
        ax.set_ylabel('聚类 − 门到门：平均通勤时间差 / min',fontproperties=FONT)
        ax.legend(prop=FontProperties(fname=FONT.get_file(),size=9))
    fig.suptitle('负值表示聚类通勤较短；实线为五套空间样本的等权均值\n阴影为五套样本均值的最小至最大范围，不是置信区间',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'分布类型与密度对照.png',dpi=175);plt.close(fig)
    fig,axes=plt.subplots(3,2,figsize=(12,17),layout='constrained');route_rows=[]
    n=178;cap=50;seed=design['spatial_seeds'][0]
    for family,rowaxes in zip(FAMILIES,axes):
        for mode,ax in zip(['door','cluster'],rowaxes):
            folder=out/f'{family}_{seed}_C{cap}'/f'N{n}_{mode}';inst=json.loads((folder/'instance.json').read_text())
            saved=[json.loads((folder/f'seed_{s}.json').read_text()) for s in design['solver_seeds']]
            result=min(saved,key=lambda r:r['total_commute_s']);p=Problem(inst['students'],schools,school_xy,inst['stops'],cap,0,inst['fleet_upper'])
            _,records,_=verify(p,result,inst['assignment']);studentxy=np.array([[s['x'],s['y']] for s in p.students])/1000;xy=p.xy/1000
            ax.scatter(studentxy[:,0],studentxy[:,1],s=8,color='#AEB6BC',alpha=.5)
            cmap=plt.get_cmap('tab10')
            for v,(route,order) in enumerate(zip(result['routes'],result['school_orders'])):
                nodes=route+[p.n+s for s in order]
                ax.plot(xy[nodes,0],xy[nodes,1],lw=1.2,color=cmap(v%10),alpha=.8,label=f'V{v+1:02d}')
                ax.scatter(xy[route,0],xy[route,1],s=13,facecolor='white',edgecolor=cmap(v%10))
            ax.scatter(school_xy[:,0]/1000,school_xy[:,1]/1000,s=130,marker='*',color='#B5233A',zorder=6)
            ax.set_xlim(bounds[:,0]/1000);ax.set_ylim(bounds[:,1]/1000);ax.set_aspect('equal');ax.grid(alpha=.15)
            ax.set_title(f"{NAMES[family]} · {MODE[mode]}：{len(result['routes'])}辆，{p.n}站\n展示种子{result['seed']}，平均通勤{result['total_commute_s']/n/60:.2f}min",fontproperties=FONT,fontsize=11)
            ax.set_xlabel('局部东西坐标 / km',fontproperties=FONT);ax.set_ylabel('局部南北坐标 / km',fontproperties=FONT)
            ax.legend(ncol=4,fontsize=7,loc='lower right')
            route_rows.extend(dict(分布类型=NAMES[family],空间种子=seed,学生人数=n,服务方式=MODE[mode],展示种子=result['seed'],**r) for r in route_table(p,result,records))
    fig.suptitle('178人、50座：每个方案展示三个搜索种子中的最小通勤解\n连线只表示访问顺序，不是真实道路；红星是假设校址',fontproperties=FONT,fontsize=13)
    fig.savefig(out/'三类分布具体线路.png',dpi=145);plt.close(fig)
    save(out,'展示解逐车参数',route_rows)
    return route_rows


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=OUT);args=ap.parse_args();out=args.output
    design=json.loads((out/'design.json').read_text());assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==design['source_sha256']
    _,schools,school_xy,projection,bounds=spatial_frame();runs=[];checked=0;paired_tags={}
    for family in design['families']:
        for spatial_seed in design['spatial_seeds']:
            pool=generate_population(family,max(design['counts']),spatial_seed)
            tags=[(s['id'],s['school']) for s in pool]
            if spatial_seed in paired_tags:assert paired_tags[spatial_seed]==tags
            else:paired_tags[spatial_seed]=tags
            for cap in design['capacities']:
                group=out/f'{family}_{spatial_seed}_C{cap}';part=json.loads((group/'runs.json').read_text())
                assert len(part)==len(design['counts'])*2*len(design['solver_seeds']);runs.extend(part)
                for n in design['counts']:
                    expected=[(s['id'],s['x'],s['y'],s['school']) for s in pool[:n]]
                    for mode in ['cluster','door']:
                        folder=group/f'N{n}_{mode}';inst=json.loads((folder/'instance.json').read_text())
                        assert [(s['id'],s['x'],s['y'],s['school']) for s in inst['students']]==expected
                        assert inst['population_metadata']==geometry(family) and inst['capacity']==cap
                        assert all(not s['fixed'] and s['wheelchair']==0 for s in inst['students'])
                        np.testing.assert_array_equal(inst['school_xy'],school_xy);np.testing.assert_array_equal(inst['bounds_m'],bounds)
                        p=Problem(inst['students'],schools,school_xy,inst['stops'],cap,0,inst['fleet_upper'])
                        for seed in design['solver_seeds']:
                            saved=json.loads((folder/f'seed_{seed}.json').read_text());checks,records,_=verify(p,saved,inst['assignment'])
                            match=[r for r in part if r['students']==n and r['mode']==mode and r['solver_seed']==seed];assert len(match)==1
                            assert abs(checks['mean_commute_min']-match[0]['mean_commute_min'])<1e-8
                            assert sum(r['服务人数_人'] for r in route_table(p,saved,records))==n
                            if mode=='door':assert all(r['walking_s']==0 for r in records)
                            checked+=1
    assert len(runs)==checked==design['expected_runs'];save(out,'全部运行记录',runs)
    spatial=[];crossings=[]
    for family in design['families']:
        for cap in design['capacities']:
            for seed in design['spatial_seeds']:
                local=[]
                for n in design['counts']:
                    subsets={m:sorted([r for r in runs if r['distribution_family']==family and r['capacity']==cap and r['spatial_seed']==seed and r['students']==n and r['mode']==m],key=lambda r:r['solver_seed']) for m in ['cluster','door']}
                    assert len(subsets['cluster'])==len(subsets['door'])==len(design['solver_seeds'])
                    c,d=means(subsets['cluster']),means(subsets['door'])
                    diffs=np.array([x['mean_commute_min']-y['mean_commute_min'] for x,y in zip(subsets['cluster'],subsets['door'])])
                    row=dict(分布类型=NAMES[family],容量_人=cap,空间种子=seed,学生人数=n,密度_人每km2=n/design['area_km2'],
                        门到门通勤_min=d['mean_commute_min'],聚类通勤_min=c['mean_commute_min'],时间差_min=float(diffs.mean()),
                        搜索差额最小_min=float(diffs.min()),搜索差额最大_min=float(diffs.max()),
                        聚类步行_min=c['mean_walk_min'],门到门车辆数=d['vehicles'],聚类车辆数=c['vehicles'],
                        门到门里程_km=d['fleet_distance_km'],聚类里程_km=c['fleet_distance_km'],
                        门到门纯行驶_min=d['fleet_driving_min'],聚类纯行驶_min=c['fleet_driving_min'],
                        门到门线路总时间_min=d['fleet_route_min'],聚类线路总时间_min=c['fleet_route_min'],
                        门到门站点数=d['stops'],聚类站点数=c['stops'])
                    spatial.append(row);local.append(row)
                crossings.extend(crossing_rows(local,dict(分布类型=NAMES[family],容量_人=cap,空间种子=seed)))
    save(out,'各空间样本对照',spatial);save(out,'各样本采样交叉区间',crossings)
    summary=[];mean_crossings=[]
    for family in design['families']:
        for cap in design['capacities']:
            local=[]
            for n in design['counts']:
                rows=[r for r in spatial if r['分布类型']==NAMES[family] and r['容量_人']==cap and r['学生人数']==n]
                delta=np.array([r['时间差_min'] for r in rows]);assert len(rows)==len(design['spatial_seeds'])
                row=dict(分布类型=NAMES[family],容量_人=cap,学生人数=n,密度_人每km2=n/design['area_km2'],
                    门到门通勤_min=float(np.mean([r['门到门通勤_min'] for r in rows])),聚类通勤_min=float(np.mean([r['聚类通勤_min'] for r in rows])),
                    时间差_min=float(delta.mean()),空间间标准差_min=float(delta.std(ddof=1)),最小空间差额_min=float(delta.min()),最大空间差额_min=float(delta.max()),
                    聚类较短组数=int((delta < -1e-8).sum()),空间组数=len(rows),
                    **{k:float(np.mean([r[k] for r in rows])) for k in ['聚类步行_min','门到门车辆数','聚类车辆数','门到门里程_km','聚类里程_km','门到门纯行驶_min','聚类纯行驶_min','门到门线路总时间_min','聚类线路总时间_min','门到门站点数','聚类站点数']})
                summary.append(row);local.append(row)
            mean_crossings.extend(crossing_rows(local,dict(分布类型=NAMES[family],容量_人=cap)))
    save(out,'分布类型实验汇总',summary);save(out,'类型均值采样交叉区间',mean_crossings)
    ranking=[]
    for cap in design['capacities']:
        for n in design['counts']:
            selected=[r for r in summary if r['容量_人']==cap and r['学生人数']==n]
            delta=[r['时间差_min'] for r in selected]
            ranking.append(dict(容量_人=cap,学生人数=n,密度_人每km2=n/design['area_km2'],
                **{r['分布类型']+'时间差_min':r['时间差_min'] for r in selected},
                分布类型改变均值优劣方向=bool(min(delta)<-1e-8 and max(delta)>1e-8)))
    save(out,'同密度方案排序对照',ranking)
    contrasts=[]
    for family in ['clustered','ribbon']:
        for cap in design['capacities']:
            for n in design['counts']:
                paired=[]
                for seed in design['spatial_seeds']:
                    a=next(r for r in spatial if r['分布类型']==NAMES[family] and r['容量_人']==cap and r['学生人数']==n and r['空间种子']==seed)
                    b=next(r for r in spatial if r['分布类型']==NAMES['uniform'] and r['容量_人']==cap and r['学生人数']==n and r['空间种子']==seed)
                    paired.append(a['时间差_min']-b['时间差_min'])
                contrasts.append(dict(对比分布=NAMES[family],参照分布=NAMES['uniform'],容量_人=cap,学生人数=n,
                    时间差的配对变化均值_min=float(np.mean(paired)),空间间标准差_min=float(np.std(paired,ddof=1)),
                    最小配对变化_min=float(min(paired)),最大配对变化_min=float(max(paired)),配对空间组数=len(paired)))
    save(out,'分布间配对效应',contrasts)
    validation=dict(saved_solutions_checked=checked,fixed_schools=True,fixed_rectangle=True,
        paired_pupils_across_modes_and_capacities=True,matched_school_labels_across_families=True,
        nested_coordinates=True,all_ordinary=True,student_schedules_recomputed=True)
    save(out,'validation',validation)
    metrics=json.loads((out/'空间形态指标.json').read_text());shape_summary=[]
    for family in design['families']:
        for n in design['counts']:
            rows=[r for r in metrics if r['分布类型']==NAMES[family] and r['学生人数']==n]
            shape_summary.append(dict(分布类型=NAMES[family],学生人数=n,
                **{k:float(np.mean([r[k] for r in rows])) for k in rows[0] if k not in ['分布类型','空间种子','学生人数']}))
    save(out,'空间形态汇总',shape_summary)
    routes=plots(out,design,summary)
    parameters=[['固定区域',f"原始178人住址外包矩形四周各加250m，面积{design['area_km2']:.6f}km²；不代表真实学区或陆地面积"],
      ['校址','原各校学生坐标中位数；三处代理校址，非真实校园位置'],
      ['均匀随机','固定人数条件下，矩形内独立均匀采样；不是随机人数的无条件泊松过程'],
      ['四团聚集','四个固定团心；等权高斯混合，每轴标准差300m；越界坐标反射回矩形'],
      ['斜向带状','沿固定西南至东北线段均匀分布；垂直中心线高斯扰动标准差200m；越界反射'],
      ['学校归属','按54:92:32构造平衡前缀，学校标签独立于位置；三类分布使用相同标签序列'],
      ['人数与空间样本','50、100、178、300、600、1200人；每类5套空间样本；每套按人数嵌套'],
      ['随机数配对','相同空间种子共享潜在均匀随机数；不同分布通过不同变换生成坐标，坐标并不相同'],
      ['车辆','同质25座或50座；可用车辆上限不绑定，实际车辆数可因装载变化'],
      ['全部学生','普通学生；无轮椅、固定上门或近校剔除规则'],
      ['步行规则','集合站点最多600s；门到门步行0；按学校假设步速1.0621、1.08、1.2333m/s'],
      ['车辆速度与距离','30km/h；局部平面曼哈顿距离；无真实道路'],
      ['服务时间','上车19+2.6×人数秒；到校29+1.9×本车该校下车人数秒'],
      ['通勤目标','学生步行＋上车站到达至本校下客服务结束；全部上车后再送校'],
      ['搜索预算',f"每次{design['iterations']}轮×{design['ants']}只蚂蚁；搜索种子0、1、2；开启局部搜索"],
      ['未计入','车场段、拥堵、道路障碍、安全、车辆或司机成本；未设置90分钟乘车时限'],
      ['平均方式','先在每套空间样本内平均三个搜索结果，再对五套样本等权平均'],
      ['源数据作用','仓库原合成学生数据只用于固定矩形、代理校址、校别人数与步速；新增点不是真实地址'],
      ['方法','沿用Ren、Jin、Wu (2019)，DOI 10.1109/ACCESS.2019.2936922的两阶段思路独立实现；非原作者代码'],
      ['结果解释','只覆盖四团300m与单条斜带200m的具体设定，不代表所有成团或带状分布']]
    save(out,'参数与假设',[dict(参数=k,取值=v) for k,v in parameters])
    save(out,'workbook_payload',dict(summary=summary,spatial=spatial,crossings=mean_crossings,all_crossings=crossings,
        routes=routes,shape=shape_summary,parameters=parameters,validation=validation,contrasts=contrasts,ranking=ranking))
    lines=['# 学生空间分布类型对校车方案的影响','', '## Material Passport','',
      '- Origin Skill: academic-research-suite / experiment-agent (run，当前会话内执行)',
      '- Origin Date: 2026-11-27','- Verification Status: 保存解逐一核验通过；启发式结果，无全局最优或真实道路可行声明',
      '- Version Label: distribution_types_v1','',
      f"三种分布×五套空间样本×六种人数×两种容量×两种服务方式×三个搜索种子，共{checked}次求解。固定区域、学校和服务参数，只改变住址生成机制。",'',
      f"在{len(ranking)}个固定车型与人数的组合中，有{sum(r['分布类型改变均值优劣方向'] for r in ranking)}个组合出现了随分布类型变化而改变跨组均值优劣方向的现象。完整配对差额见同密度方案排序对照.csv。这是本轮模拟结果的描述，不代表现实城市中的发生概率。",'',
      '## 分布类型与平均通勤','',
      '|分布|容量|人数|名义密度 人/km²|门到门 min|聚类 min|聚类减门到门 min|聚类较短组数/5|',
      '|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in summary:lines.append(f"|{r['分布类型']}|{r['容量_人']}|{r['学生人数']}|{r['密度_人每km2']:.2f}|{r['门到门通勤_min']:.2f}|{r['聚类通勤_min']:.2f}|{r['时间差_min']:.2f}|{r['聚类较短组数']}|")
    lines+=['','## 各类型跨组均值的采样变号','',
      '|分布|容量|相邻人数|名义密度区间 人/km²|方向或采样状态|','|---|---:|---|---|---|']
    for r in mean_crossings:lines.append(f"|{r['分布类型']}|{r['容量_人']}|{r['左侧人数']}–{r['右侧人数']}|{r['左侧密度']:.2f}–{r['右侧密度']:.2f}|{r['方向']}|" if r['左侧人数'] else f"|{r['分布类型']}|{r['容量_人']}|—|—|{r['方向']}|")
    lines+=['','## 固定参数与假设','', '|参数|设定|','|---|---|']+[f'|{k}|{v}|' for k,v in parameters]
    lines+=['','## 解释范围','',
      '图中阴影为五套空间样本的最小至最大均值，不是置信区间；五套空间样本内各有三个排线种子，不把十五次搜索当作十五套独立学生样本。组数为本轮描述性频率，不是总体胜出概率，也未做统计显著性检验。','',
      '相邻点变号只是采样区间，不是精确临界密度。全部采样点聚类较短也不证明50人以下同样如此，未测试范围仍可能有交叉。成团或带状的局部占据面积小于矩形面积；相同矩形名义密度不意味着相同局部密度。网格方差均值比、最近邻距离、600m邻居数与主次轴方差比提供几何描述，不是通用分类阈值。','',
      '改变空间类型同时可能改变学生到学校的直达距离与方向。校址固定控制了学校位置，但未将三类分布的距校距离分布强制匹配，故时间差不能全部归因于局部聚集程度。空间形态表保留了直达本校距离。','',
      '本轮三类分布均让学校标签与空间位置独立；前轮按学校原住址条件重采样。新旧实验的学校空间关联规则不同，不将跨轮差异全部解释为分布类型效应。','',
      '实际用车数可不同，整站上车与装载碎片会影响用车。平均学生通勤较短不等于相同实际车队下仍较短，也不等于车辆成本或车队里程较低。局部搜索与有限预算可能影响差额和交叉位置。','',
      '仅测试四团高斯300m、单条斜带200m的固定形态；团簇数量、半径、学校与团心关系、走廊方向、宽度和走廊数量均可能改变结论。尚未建立跨分布通用的密度阈值。','',
      '展示线路选用空间种子20261127、178人、50座，每个方案展示三个搜索种子中的最小通勤解；其余表格为三个种子均值，二者不混同。全部场景的实例、逐车参数、学生时间及逐站日程保存在子目录。','',
      '## 重跑','', '```bash','python distribution_experiment.py','python report_distributions.py','```',
      '', '设计与生成参数见design.json；保存解可恢复并重新核验。改变参数时使用新的输出目录。']
    (out/'空间分布类型实验报告.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(verified=checked,mean_crossings=mean_crossings),ensure_ascii=False,indent=2))


if __name__=='__main__':main()
