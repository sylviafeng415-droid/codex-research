"""Audit and describe low-demand/dispersion experiments and exact references."""
from __future__ import annotations
import argparse,hashlib,json,os
from pathlib import Path
import numpy as np
from dispersion_experiment import OUT,metadata
from distribution_experiment import generate_population
from address_density_experiment import spatial_frame,route_table
from two_stage import ROOT,SOURCE,Problem,verify,csv_write
from report_address_density import FONT
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter


def save(out,name,data):
    (out/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    if isinstance(data,list):csv_write(out/f'{name}.csv',data)


def crossing(rows,extra):
    meaningful=[r for r in rows if abs(r['时间差_min'])>1e-8];out=[]
    for a,b in zip(meaningful,meaningful[1:]):
        if a['时间差_min']*b['时间差_min']<0:
            out.append(dict(**extra,左人数=a['学生人数'],右人数=b['学生人数'],方向='门到门转聚类' if a['时间差_min']>0 else '聚类转门到门'))
    if not out:
        state='全部均值持平'
        if any(r['时间差_min']>1e-8 for r in rows):state='采样有门到门优势，无聚类优势'
        elif any(r['时间差_min']< -1e-8 for r in rows):state='采样有聚类优势，无门到门优势'
        out=[dict(**extra,左人数=None,右人数=None,方向=state)]
    return out


def figures(out,design,summary,exact_summary):
    plt.rcParams['axes.unicode_minus']=False
    lookup={(r['configuration'],r['容量_人'],r['学生人数']):r for r in summary}
    bound=max(1,max(abs(r['时间差_min']) for r in summary));fig,axes=plt.subplots(2,2,figsize=(14,9),layout='constrained')
    for row,(family,title) in enumerate([('clustered','四团扩散'),('ribbon','带状增宽')]):
        cases=[c for c in design['configurations'] if c['family']==family]
        keys=['uniform']+[c['key'] for c in cases];labels=['随机基准']+[f"σ={c['sigma_m']}m" for c in cases]
        for col,cap in enumerate([25,50]):
            ax=axes[row,col];values=np.array([[lookup[(key,cap,n)]['时间差_min'] for n in design['counts']] for key in keys])
            im=ax.imshow(values,cmap='RdBu_r',vmin=-bound,vmax=bound,aspect='auto')
            ax.set_xticks(range(len(design['counts'])),[f'{n}\n{n/design["area_km2"]:.2f}' for n in design['counts']],fontsize=8)
            ax.set_yticks(range(len(labels)),labels,fontproperties=FONT,fontsize=9)
            for i in range(len(keys)):
                for j,n in enumerate(design['counts']):
                    val=values[i,j];word='0' if abs(val)<1e-8 else f'{val:+.1f}'
                    ax.text(j,i,word,ha='center',va='center',fontsize=8,color='white' if abs(val)>bound*.6 else '#263444')
            ax.set_title(f'{title} · {cap}座',fontproperties=FONT);ax.set_xlabel('上行人数；下行名义密度 人/km²',fontproperties=FONT)
    colorbar=fig.colorbar(im,ax=axes.ravel().tolist(),shrink=.75)
    colorbar.set_label('聚类 − 门到门：平均通勤差 / min（负值聚类较短）',fontproperties=FONT)
    fig.suptitle('每格先平均三个搜索种子，再平均五套空间样本\n蓝色偏向聚类，红色偏向门到门；标注取一位小数，原始差额与组间范围见数据表',fontproperties=FONT,fontsize=13)
    fig.savefig(out/'人数与扩散尺度热图.png',dpi=170);plt.close(fig)
    _,schools,school_xy,_,bounds=spatial_frame();fig,axes=plt.subplots(2,4,figsize=(15,10),layout='constrained')
    for row,family in enumerate(['clustered','ribbon']):
        cases=[c for c in design['configurations'] if c['family']==family]
        for case,ax in zip(cases,axes[row]):
            students=generate_population(family,178,design['spatial_seeds'][0],case['sigma_m'])
            for school,color in zip(schools,['#3178A5','#D78030','#5B945E']):
                xy=np.array([[s['x'],s['y']] for s in students if s['school']==school])/1000
                ax.scatter(xy[:,0],xy[:,1],s=6,alpha=.55,color=color)
            ax.scatter(school_xy[:,0]/1000,school_xy[:,1]/1000,marker='*',s=80,color='#B5233A')
            ax.set_xlim(bounds[:,0]/1000);ax.set_ylim(bounds[:,1]/1000);ax.set_aspect('equal');ax.grid(alpha=.15)
            ax.set_title(case['name'],fontproperties=FONT,fontsize=10)
            ax.set_xlabel('东西坐标 / km',fontproperties=FONT);ax.set_ylabel('南北坐标 / km',fontproperties=FONT)
    fig.suptitle('同一套178人潜在随机数，逐步扩大扩散标准差；红星为固定代理校址\nσ是每轴或垂线方向的标准差，非团簇硬半径或走廊总宽；越界使用反射',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'扩散尺度空间示意.png',dpi=160);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12,4.8),layout='constrained')
    for family,ax,title in zip(['clustered','ribbon'],axes,['四团','斜向带状']):
        cases=[c for c in design['configurations'] if c['family']==family]
        for n,color in [(5,'#367DA3'),(10,'#D17A36')]:
            r=[next(r for r in exact_summary if r['configuration']==c['key'] and r['容量_人']==25 and r['学生人数']==n) for c in cases]
            y=np.array([x['精确时间差_min'] for x in r]);lo=np.array([x['最小空间精确差额_min'] for x in r]);hi=np.array([x['最大空间精确差额_min'] for x in r])
            ax.errorbar([c['sigma_m'] for c in cases],y,yerr=np.vstack([np.maximum(0,y-lo),np.maximum(0,hi-y)]),fmt='-o',color=color,capsize=3,label=f'{n}人')
        ax.axhline(0,color='#777777',lw=1);ax.set_xscale('log');ax.set_xticks([c['sigma_m'] for c in cases],[str(c['sigma_m']) for c in cases])
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.set_title(title,fontproperties=FONT);ax.set_xlabel('扩散标准差 σ / m',fontproperties=FONT)
        ax.set_ylabel('精确单车：聚类 − 门到门 / min',fontproperties=FONT);ax.legend(prop=FONT);ax.grid(alpha=.15)
    fig.suptitle('固定已选站点、单车条件下精确优化访问顺序；误差棒为五套样本范围\n不代表全局选站最优；5人和10人时25/50座容量均不绑定',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'小样本精确排线对照.png',dpi=170);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12,4.8),layout='constrained')
    uniform=lookup[('uniform',50,50)]['时间差_min']
    for family,ax,title,color in zip(['clustered','ribbon'],axes,['四团扩散','带状增宽'],['#367DA3','#D17A36']):
        cases=[c for c in design['configurations'] if c['family']==family]
        r=[lookup[(c['key'],50,50)] for c in cases]
        x=[c['sigma_m'] for c in cases];y=[v['时间差_min'] for v in r]
        ax.plot(x,y,'-o',color=color,lw=2)
        ax.fill_between(x,[v['最小空间差额_min'] for v in r],[v['最大空间差额_min'] for v in r],color=color,alpha=.15,label='五组均值范围')
        ax.axhline(uniform,color='#888888',ls='--',label='均匀随机基准');ax.axhline(0,color='#555555',lw=1)
        ax.set_xscale('log');ax.set_xticks(x,[str(v) for v in x]);ax.xaxis.set_minor_formatter(NullFormatter());ax.grid(alpha=.15)
        ax.set_title(title,fontproperties=FONT);ax.set_xlabel('扩散标准差 σ / m',fontproperties=FONT)
        ax.set_ylabel('聚类 − 门到门：平均通勤差 / min',fontproperties=FONT);ax.legend(prop=FONT,fontsize=9)
    fig.suptitle('固定50名学生、一辆50座车：扩大扩散尺度会改变方案排序\n负值聚类较短；实线为五组均值，阴影为组间范围而非置信区间',fontproperties=FONT,fontsize=12)
    fig.savefig(out/'固定单车50人尺度曲线.png',dpi=175);plt.close(fig)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=OUT);args=ap.parse_args();out=args.output
    design=json.loads((out/'design.json').read_text());assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==design['source_sha256']
    _,schools,school_xy,_,bounds=spatial_frame();runs=[];refs=[];checked=0;exact_checked=0;canonical_count=0
    for case in design['configurations']:
        for seed in design['spatial_seeds']:
            pool=generate_population(case['family'],max(design['counts']),seed,case['sigma_m'])
            for cap in design['capacities']:
                group=out/f"{case['key']}_{seed}_C{cap}";rows=json.loads((group/'runs.json').read_text())
                assert len(rows)==len(design['counts'])*6;runs.extend(rows)
                reference=json.loads((group/'exact_references.json').read_text());assert len(reference)==4;refs.extend(reference)
                for n in design['counts']:
                    expected=[(s['id'],s['x'],s['y'],s['school']) for s in pool[:n]]
                    for mode in ['cluster','door']:
                        folder=group/f'N{n}_{mode}';inst=json.loads((folder/'instance.json').read_text())
                        assert [(s['id'],s['x'],s['y'],s['school']) for s in inst['students']]==expected
                        np.testing.assert_array_equal(inst['school_xy'],school_xy);np.testing.assert_array_equal(inst['bounds_m'],bounds)
                        assert inst['population_metadata']==metadata(case) and inst['capacity']==cap
                        p=Problem(inst['students'],schools,school_xy,inst['stops'],cap,0,inst['fleet_upper'])
                        canonical_count+=int(inst['canonicalized_equivalent_home_stops'])
                        for solver in design['solver_seeds']:
                            result=json.loads((folder/f'seed_{solver}.json').read_text());checks,records,_=verify(p,result,inst['assignment'])
                            row=next(r for r in rows if r['students']==n and r['mode']==mode and r['solver_seed']==solver)
                            assert abs(checks['mean_commute_min']-row['mean_commute_min'])<1e-8
                            if inst['canonicalized_equivalent_home_stops']:
                                counterpart=next(r for r in rows if r['students']==n and r['mode']=='door' and r['solver_seed']==solver)
                                assert abs(row['mean_commute_min']-counterpart['mean_commute_min'])<1e-8
                            if n<=25:assert row['vehicles']==1
                            if mode=='door':assert all(r['walking_s']==0 for r in records)
                            checked+=1
                        if n in design['exact_reference_counts']:
                            result=json.loads((folder/'exact_single_bus.json').read_text());checks,_,_=verify(p,result,inst['assignment'])
                            r=next(r for r in reference if r['students']==n and r['mode']==mode)
                            assert abs(checks['mean_commute_min']-r['exact_commute_min'])<1e-8
                            assert r['best_gap_min']>=-1e-7;exact_checked+=1
    assert checked==design['expected_runs'] and exact_checked==design['expected_exact_references']
    save(out,'全部启发式运行',runs);save(out,'单车精确参照明细',refs)
    spatial=[];summary=[];crossings=[]
    for case in design['configurations']:
        for cap in design['capacities']:
            for seed in design['spatial_seeds']:
                for n in design['counts']:
                    modes={m:sorted([r for r in runs if r['configuration']==case['key'] and r['capacity']==cap and r['spatial_seed']==seed and r['students']==n and r['mode']==m],key=lambda r:r['solver_seed']) for m in ['cluster','door']}
                    c,d=modes['cluster'],modes['door'];assert len(c)==len(d)==3
                    delta=np.array([x['mean_commute_min']-y['mean_commute_min'] for x,y in zip(c,d)])
                    same=[float(v) for x,y,v in zip(c,d,delta) if x['vehicles']==y['vehicles']]
                    spatial.append(dict(configuration=case['key'],场景=case['name'],类型=case['family'],标准差_m=case['sigma_m'],容量_人=cap,
                        空间种子=seed,学生人数=n,密度_人每km2=n/design['area_km2'],
                        门到门通勤_min=float(np.mean([r['mean_commute_min'] for r in d])),聚类通勤_min=float(np.mean([r['mean_commute_min'] for r in c])),
                        时间差_min=float(delta.mean()),最小搜索差额_min=float(delta.min()),最大搜索差额_min=float(delta.max()),
                        门到门车辆数=float(np.mean([r['vehicles'] for r in d])),聚类车辆数=float(np.mean([r['vehicles'] for r in c])),
                        门到门站点数=d[0]['stops'],聚类站点数=c[0]['stops'],聚类步行_min=float(np.mean([r['mean_walk_min'] for r in c])),
                        门到门里程_km=float(np.mean([r['fleet_distance_km'] for r in d])),聚类里程_km=float(np.mean([r['fleet_distance_km'] for r in c])),
                        同车数搜索对数=len(same),同车数搜索差额均值_min=float(np.mean(same)) if same else None))
            local=[]
            for n in design['counts']:
                r=[r for r in spatial if r['configuration']==case['key'] and r['容量_人']==cap and r['学生人数']==n];values=np.array([x['时间差_min'] for x in r])
                row=dict(configuration=case['key'],场景=case['name'],类型=case['family'],标准差_m=case['sigma_m'],容量_人=cap,学生人数=n,
                    密度_人每km2=n/design['area_km2'],门到门通勤_min=float(np.mean([x['门到门通勤_min'] for x in r])),
                    聚类通勤_min=float(np.mean([x['聚类通勤_min'] for x in r])),时间差_min=float(values.mean()),空间间标准差_min=float(values.std(ddof=1)),
                    最小空间差额_min=float(values.min()),最大空间差额_min=float(values.max()),
                    门到门较短组数=int((values>1e-8).sum()),聚类较短组数=int((values< -1e-8).sum()),持平组数=int((np.abs(values)<=1e-8).sum()),
                    差额绝对值不超半分钟组数=int((np.abs(values)<=.5).sum()),
                    **{k:float(np.mean([x[k] for x in r])) for k in ['门到门车辆数','聚类车辆数','门到门站点数','聚类站点数','聚类步行_min','门到门里程_km','聚类里程_km']})
                summary.append(row);local.append(row)
            crossings.extend(crossing(local,dict(configuration=case['key'],场景=case['name'],容量_人=cap)))
    save(out,'各空间样本对照',spatial);save(out,'人数与扩散汇总',summary);save(out,'非零均值采样交叉',crossings)
    focus=[r for r in summary if r['容量_人']==50 and r['学生人数']==50]
    assert all(r['门到门车辆数']==r['聚类车辆数']==1 for r in focus)
    save(out,'固定单车50人扩散对照',focus)
    exact_pairs=[];exact_summary=[]
    for case in design['configurations']:
        for cap in design['capacities']:
            for n in design['exact_reference_counts']:
                pairs=[]
                for seed in design['spatial_seeds']:
                    c=next(r for r in refs if r['configuration']==case['key'] and r['capacity']==cap and r['students']==n and r['spatial_seed']==seed and r['mode']=='cluster')
                    d=next(r for r in refs if r['configuration']==case['key'] and r['capacity']==cap and r['students']==n and r['spatial_seed']==seed and r['mode']=='door')
                    row=dict(configuration=case['key'],场景=case['name'],容量_人=cap,学生人数=n,空间种子=seed,
                        精确门到门_min=d['exact_commute_min'],精确聚类_min=c['exact_commute_min'],精确时间差_min=c['exact_commute_min']-d['exact_commute_min'],
                        门到门最好搜索差距_min=d['best_gap_min'],聚类最好搜索差距_min=c['best_gap_min'])
                    exact_pairs.append(row);pairs.append(row)
                delta=np.array([r['精确时间差_min'] for r in pairs]);main=next(r for r in summary if r['configuration']==case['key'] and r['容量_人']==cap and r['学生人数']==n)
                exact_summary.append(dict(configuration=case['key'],场景=case['name'],容量_人=cap,学生人数=n,
                    精确时间差_min=float(delta.mean()),最小空间精确差额_min=float(delta.min()),最大空间精确差额_min=float(delta.max()),
                    精确门到门较短组数=int((delta>1e-8).sum()),精确聚类较短组数=int((delta< -1e-8).sum()),精确持平组数=int((np.abs(delta)<=1e-8).sum()),
                    启发式时间差_min=main['时间差_min'],门到门最好搜索差距_min=float(np.mean([r['门到门最好搜索差距_min'] for r in pairs])),
                    聚类最好搜索差距_min=float(np.mean([r['聚类最好搜索差距_min'] for r in pairs]))))
    save(out,'小样本精确逐组对照',exact_pairs);save(out,'小样本精确汇总',exact_summary)
    for r in runs:
        if r['students']<=25 and r['capacity']==25:
            other=next(x for x in runs if x['configuration']==r['configuration'] and x['students']==r['students'] and x['spatial_seed']==r['spatial_seed'] and x['mode']==r['mode'] and x['solver_seed']==r['solver_seed'] and x['capacity']==50)
            assert abs(r['mean_commute_min']-other['mean_commute_min'])<1e-8
    validation=dict(saved_heuristic_solutions_checked=checked,saved_exact_reference_solutions_checked=exact_checked,
        fixed_frame_and_schools=True,paired_nested_coordinates=True,small_counts_one_bus=True,
        capacities_equivalent_at_n_le_25=True,canonicalized_home_stop_instances=canonical_count,
        equivalent_home_layouts_have_identical_mode_scores=True,
        exact_scope=design['exact_scope'],source_sha256=design['source_sha256'])
    save(out,'validation',validation)
    parameters=[['区域与学校','固定147.393033km²矩形，三处原分校学生坐标中位数作为代理校址；非真实校址'],
        ['学生','全部普通学生；无近校剔除；学校比例54:92:32，标签独立于位置'],
        ['人数','5、10、15、25、35、50、100、178、300；每个场景五套嵌套空间样本'],
        ['四团扩散标准差','每轴100、300、900、1800m；团心与混合权重不变'],
        ['带状扩散标准差','垂直中心线50、200、600、1800m；中心线位置与方向不变'],
        ['边界','越界点反射回矩形；团簇重叠和反射会改变分布，局部密度不保证随σ严格单调'],
        ['容量与车辆','25/50座；可用车数上限不绑定；人数不超过25时两种容量均实际使用一车'],
        ['距离与速度','局部平面曼哈顿距离；车辆30km/h；无真实道路'],
        ['步行','集合站点最多600s；门到门0；速度按学校1.0621、1.08、1.2333m/s'],
        ['服务','上客19+2.6×人数s；到校29+1.9×本车该校下车人数s'],
        ['通勤','步行＋上车站到达至本校下客服务结束；所有上车先于到校'],
        ['搜索','每次20轮×10蚂蚁；三个搜索种子；开启局部搜索'],
        ['等价上车点','当聚类全部为原住宅单人站时，使用与门到门相同编号，避免重编号造成随机搜索差异'],
        ['小样本精确参照','5人、10人；固定各自已选站点、单车，动态规划精确优化上车及学校顺序；并非全局选站优化'],
        ['差额口径','聚类减门到门；负值聚类较短；数学持平阈值1e-8min；另报告±0.5min内的小差额，后者为描述性标记而非统计显著性界限'],
        ['未计入','车场段、车辆/司机成本、拥堵、安全；未设置90分钟乘车时限']]
    save(out,'参数与假设',[dict(参数=k,取值=v) for k,v in parameters])
    examples=[]
    for key in ['clustered_s300','ribbon_s200']:
        case=next(c for c in design['configurations'] if c['key']==key)
        for mode in ['door','cluster']:
            folder=out/f"{key}_{design['spatial_seeds'][0]}_C25"/f'N10_{mode}'
            inst=json.loads((folder/'instance.json').read_text())
            p=Problem(inst['students'],schools,school_xy,inst['stops'],25,0,inst['fleet_upper'])
            alternatives=[json.loads((folder/f'seed_{s}.json').read_text()) for s in design['solver_seeds']]
            best=min(alternatives,key=lambda r:r['total_commute_s'])
            exact=json.loads((folder/'exact_single_bus.json').read_text())
            for name,result in [('启发式最好种子',best),('精确单车',exact)]:
                _,records,_=verify(p,result,inst['assignment'])
                examples.extend(dict(场景=case['name'],学生人数=10,服务方式='门到门' if mode=='door' else '聚类集合站点',
                    排线方法=name,求解种子=result.get('seed','不适用'),**r) for r in route_table(p,result,records))
    save(out,'示例逐车参数',examples)
    figures(out,design,summary,exact_summary)
    save(out,'workbook_payload',dict(summary=summary,spatial=spatial,exact=exact_summary,exact_pairs=exact_pairs,crossings=crossings,parameters=parameters,validation=validation,routes=examples,focus=focus))
    lines=['# 低人数与空间扩散敏感性实验','', '## Material Passport','',
        '- Origin Skill: academic-research-suite / experiment-agent (run，当前会话内执行)',
        '- Origin Date: 2026-11-30','- Verification Status: 保存解逐一核验；小样本精确性另经独立穷举测试核对',
        '- Version Label: dispersion_sensitivity_v1','',
        f"共{checked}次启发式求解，另存{exact_checked}份固定站点、单车精确排线参照。精确参照包含容量不绑定时的重复核验，不代表更多独立空间样本。",'',
        '## 固定一辆50座车、50名学生的扩散对照','',
        '以下两方案均实际使用一辆车，排除了这一组内实际车辆数不同的影响；扩大σ仍会改变距校距离等几何特征。差额为聚类减门到门。','',
        '|场景|门到门 min|聚类 min|时间差 min|门短/聚短/平|',
        '|---|---:|---:|---:|---|']
    for r in focus:lines.append(f"|{r['场景']}|{r['门到门通勤_min']:.2f}|{r['聚类通勤_min']:.2f}|{r['时间差_min']:+.2f}|{r['门到门较短组数']}/{r['聚类较短组数']}/{r['持平组数']}|")
    example=next(r for r in exact_summary if r['configuration']=='clustered_s300' and r['容量_人']==25 and r['学生人数']==10)
    lines += ['',f"作为小样本检查，四团σ300m、10人时，固定已选站点的一车精确排线平均差额为{example['精确时间差_min']:+.3f}分钟；五套样本中门到门较短{example['精确门到门较短组数']}套、聚类较短{example['精确聚类较短组数']}套、持平{example['精确持平组数']}套。",'',
        '## 人数与扩散结果','', '|场景|容量|人数|密度 人/km²|门到门 min|聚类 min|时间差 min|门短/聚短/平|',
        '|---|---:|---:|---:|---:|---:|---:|---|']
    for r in summary:lines.append(f"|{r['场景']}|{r['容量_人']}|{r['学生人数']}|{r['密度_人每km2']:.3f}|{r['门到门通勤_min']:.2f}|{r['聚类通勤_min']:.2f}|{r['时间差_min']:+.2f}|{r['门到门较短组数']}/{r['聚类较短组数']}/{r['持平组数']}|")
    lines+=['','## 5人和10人精确单车参照','', '|场景|容量|人数|精确聚类减门到门 min|门短/聚短/平|启发式差额 min|',
        '|---|---:|---:|---:|---|---:|']
    for r in exact_summary:lines.append(f"|{r['场景']}|{r['容量_人']}|{r['学生人数']}|{r['精确时间差_min']:+.2f}|{r['精确门到门较短组数']}/{r['精确聚类较短组数']}/{r['精确持平组数']}|{r['启发式时间差_min']:+.2f}|")
    lines+=['','## 参数与假设','', '|项目|内容|','|---|---|']+[f'|{k}|{v}|' for k,v in parameters]
    lines+=['','## 解释限制','',
        '平均差额先在每套空间样本内平均三个搜索结果，再对五套样本等权平均。五套样本只用于描述性检查，组数比例不是总体概率，未做统计显著性检验。热图展示均值，不表示所有样本方向一致；请结合最小最大差额和±0.5分钟小差额组数。','',
        '非零均值采样交叉会跳过持平点，区间可能包含中间持平规模；它不是精确阈值，也不保证单调。未观察到变号不证明其他规模没有交叉。','',
        '低人数时若所有选站都退化为原住宅单人站，两方案服务布局相同；统一编号后应持平，不能把不稳定的索引随机性解释为聚类收益。精确参照只对各自固定站点和一辆车优化访问顺序；站点仍来自原两阶段启发式，未优化整套选站问题。','',
        '聚类允许选择住宅作为站点的完整联合优化模型可以包含门到门作为可行特例。当前两阶段过程先偏向较少站点，再排线，未同时在两种服务布局中选择。因此聚类时间较差也可能反映阶段目标不一致，而不是集合站点在数学上必然劣势。','',
        '扩大σ同时改变局部邻居、距校距离、团簇重叠和边界反射效果，不能只归因于局部密度。模型只覆盖四个固定团心与单条固定斜带；学校与团心关系、其他走廊方向及数量尚未检验。','',
        '同车数搜索对照是对结果的条件描述，不是重新执行的固定车队优化试验；按用车数筛选会改变样本组成，不能据此作独立因果结论。车辆数变化及车队里程保留在表中。','',
        '与上一轮相同的原始σ和人数在坐标生成上保持一致；住宅单人站的统一编号是本轮为减少随机噪声新增的处理，旧轮对应的少量数值可能变化。所有距离均为坐标代理，无真实道路、完整车队成本或最大乘车时限。','',
        '## 重跑','', '```bash','python dispersion_experiment.py','python report_dispersion.py','```',
        '', '默认三进程。原数据与输入参数一致时可恢复已保存结果；新设计请使用新的输出目录。']
    (out/'低人数与扩散实验报告.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(verified=validation,exact=exact_summary),ensure_ascii=False,indent=2))


if __name__=='__main__':main()
