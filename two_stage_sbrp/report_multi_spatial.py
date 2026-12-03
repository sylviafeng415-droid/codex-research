import os,json
from pathlib import Path
import numpy as np
from two_stage import ROOT,Problem,verify,csv_write
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties


def main():
    out=ROOT/'results/multi_spatial';design=json.loads((out/'design.json').read_text());all_runs=[];spatial_rows=[];crossings=[];verified=0;fixed_school=None
    for spatial in design['spatial_seeds']:
        for cap in design['capacities']:
            folder=out/f'spatial_{spatial}_C{cap}';runs=json.loads((folder/'runs.json').read_text());assert len(runs)==54
            all_runs.extend(dict(spatial_seed=spatial,capacity=cap,**r) for r in runs);previous={};local=[]
            for n in design['counts']:
                parts=[r for r in runs if r['nominal_students']==n];c=sorted([r for r in parts if r['mode']=='cluster'],key=lambda r:r['seed']);d=sorted([r for r in parts if r['mode']=='door'],key=lambda r:r['seed']);assert len(c)==len(d)==3
                delta=np.array([x['mean_commute_min']-y['mean_commute_min'] for x,y in zip(c,d)])
                row=dict(空间种子=spatial,容量_人=cap,名义学生数=n,名义密度_人每km2=n/9,实际乘车人数=c[0]['eligible_students'],门到门通勤_min=float(np.mean([r['mean_commute_min'] for r in d])),聚类通勤_min=float(np.mean([r['mean_commute_min'] for r in c])),聚类减门到门_min=float(delta.mean()),最小搜索差额_min=float(delta.min()),最大搜索差额_min=float(delta.max()),门到门用车均值=float(np.mean([r['vehicles'] for r in d])),聚类用车均值=float(np.mean([r['vehicles'] for r in c])))
                spatial_rows.append(row);local.append(row)
                for mode in ['cluster','door']:
                    sub=folder/f'N{n}_{mode}';inst=json.loads((sub/'instance.json').read_text());assert inst['capacity']==cap
                    if fixed_school is None:fixed_school=inst['school_xy']
                    assert inst['school_xy']==fixed_school
                    now={s['id']:(s['x'],s['y'],s['school']) for s in inst['all_students']};assert all(now[k]==v for k,v in previous.items())
                    if mode=='door':previous=now
                    signature=[(s['id'],s['x'],s['y'],s['school']) for s in inst['students']]
                    if mode=='cluster':paired=signature
                    else:assert signature==paired
                    if cap==50:
                        other=json.loads((out/f'spatial_{spatial}_C25'/f'N{n}_{mode}/instance.json').read_text());assert inst['students']==other['students']
                    p=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],cap,0,900)
                    for seed in design['solver_seeds']:
                        saved=json.loads((sub/f'seed_{seed}.json').read_text());checks,records,_=verify(p,saved,inst['assignment']);assert checks['passed']
                        if mode=='door':assert all(r['walking_s']==0 for r in records)
                        verified+=1
            changes=[]
            for a,b in zip(local,local[1:]):
                if a['聚类减门到门_min']*b['聚类减门到门_min']<0:
                    changes.append(dict(空间种子=spatial,容量_人=cap,左侧人数=a['名义学生数'],右侧人数=b['名义学生数'],左侧密度=a['名义密度_人每km2'],右侧密度=b['名义密度_人每km2'],方向='门到门转聚类' if a['聚类减门到门_min']>0 else '聚类转门到门'))
            if not changes:changes=[dict(空间种子=spatial,容量_人=cap,左侧人数=None,右侧人数=None,左侧密度=None,右侧密度=None,方向='采样未发现均值变号')]
            crossings.extend(changes)
    assert verified==540
    summary=[]
    for cap in design['capacities']:
        for n in design['counts']:
            records=[r for r in spatial_rows if r['容量_人']==cap and r['名义学生数']==n];assert len(records)==5
            values=np.array([r['聚类减门到门_min'] for r in records])
            summary.append(dict(容量_人=cap,名义学生数=n,名义密度_人每km2=n/9,空间分布数量=5,
             门到门平均通勤_min=float(np.mean([r['门到门通勤_min'] for r in records])),聚类平均通勤_min=float(np.mean([r['聚类通勤_min'] for r in records])),
             聚类减门到门均值_min=float(values.mean()),空间差额标准差_min=float(values.std(ddof=1)),最小空间差额_min=float(values.min()),最大空间差额_min=float(values.max()),
             聚类较短空间组数=int((values< -1e-8).sum()),门到门较短空间组数=int((values>1e-8).sum()),持平空间组数=int((abs(values)<=1e-8).sum())))
    for name,rows in [('多空间分布汇总',summary),('各空间分布结果',spatial_rows),('各分布采样交叉区间',crossings)]:
        csv_write(out/f'{name}.csv',rows);(out/f'{name}.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    (out/'validation.json').write_text(json.dumps(dict(saved_solutions_checked=verified,fixed_schools=True,nested_coordinates=True,paired_students_across_capacities=True),indent=2))
    font=FontProperties(fname='/System/Library/Fonts/Supplemental/Arial Unicode.ttf')
    fig,axes=plt.subplots(1,2,figsize=(13,5),layout='constrained')
    for cap,ax in zip([25,50],axes):
        for s in design['spatial_seeds']:
            r=[r for r in spatial_rows if r['容量_人']==cap and r['空间种子']==s]
            ax.plot([x['名义密度_人每km2'] for x in r],[x['聚类减门到门_min'] for x in r],'-o',alpha=.55,ms=3,label=str(s))
        r=[r for r in summary if r['容量_人']==cap]
        ax.plot([x['名义密度_人每km2'] for x in r],[x['聚类减门到门均值_min'] for x in r],'k--',lw=2,label='5 组等权均值')
        ax.axhline(0,color='#586776',lw=1);ax.set_xscale('log');ax.set_xticks([2,3,4,6,10,30,100],['2','3','4','6','10','30','100'])
        ax.set_xlabel('名义学生密度 / 人每平方公里（对数坐标）',fontproperties=font);ax.set_ylabel('聚类 − 门到门：平均学生通勤时间差 / min',fontproperties=font)
        ax.set_title(f'{cap} 座：更换 5 套住址，固定路网与学校',fontproperties=font);ax.grid(alpha=.2);ax.legend(prop=font,fontsize=8)
    fig.suptitle('负值表示聚类较短；每条细线是一套空间分布的三个搜索种子均值\n空间样本只有 5 套；不把 15 个搜索结果当成 15 套空间样本',fontproperties=font,fontsize=12)
    fig.savefig(out/'多空间分布密度切换.png',dpi=170);plt.close(fig)
    lines=['# 更换学生空间分布：25 与 50 座密度扫描','',
      '固定：3×3 km 曼哈顿模拟路网、4 所学校坐标、车辆速度、步行及停站规则、最多 900 辆同质车辆。只更换学生住址的均匀分布样本；不代表不同真实道路网络。', '',
      '空间种子为 20261127–20261131，共五套。每套内部按学校抽取最大 900 人池的前缀，较小规模的已有住址及学校归属保持不变；四学段人数比 1:2:1:1。近校步行资格筛选只做一次，两个服务方式与两个容量使用完全相同的乘车名单。不同空间分布筛选后人数可能不同，比较时名义人数不变。','',
      '需求规模 15、25、30、35、40、50、100、300、900 人；两种车型、两种服务方式、三个排线种子，共 540 次求解。各次 20 轮×10 蚂蚁。先在每套住址内平均三次搜索，再对五套住址等权平均；不是将所有学生简单混在一起平均。初始 20261127 样本为前轮原样本，可核对复跑一致性。','',
      '## 各空间分布发生的均值符号变化','',
      '|容量|空间种子|相邻人数|相邻名义密度 人/km²|方向|','|---:|---:|---|---|---|']
    for r in crossings:lines.append(f"|{r['容量_人']}|{r['空间种子']}|{r['左侧人数']}–{r['右侧人数']}|{r['左侧密度']:.2f}–{r['右侧密度']:.2f}|{r['方向']}|" if r['左侧人数'] is not None else f"|{r['容量_人']}|{r['空间种子']}|—|—|{r['方向']}|")
    lines+=['','## 跨空间分布汇总','',
      '时间差 = 聚类平均通勤时间 − 门到门平均通勤时间，负值表示聚类较短。下表先在每套空间分布内平均三个搜索种子，再对五套分布等权汇总。','',
      '|容量|名义人数|名义密度 人/km²|平均时间差 min|空间间标准差 min|聚类较短组数 / 5|',
      '|---:|---:|---:|---:|---:|---:|']
    for r in summary:lines.append(f"|{r['容量_人']}|{r['名义学生数']}|{r['名义密度_人每km2']:.2f}|{r['聚类减门到门均值_min']:.2f}|{r['空间差额标准差_min']:.2f}|{r['聚类较短空间组数']}|")
    lines+=['','## 如何解读','',
      '相邻采样点的交叉区间不是精确阈值或置信区间。多个交叉意味着不能采用“某密度以上一直更优”的单一规则；未交叉也不证明不存在交叉。只有五套住址，所得组数比例是描述性频率，不是总体胜出概率。','',
      '实际用车数量由启发式产生，可以不同。比较标准为学生通勤时间，不等同于包含购车、司机与步行安全的综合优劣。未设置 90 分钟乘车上限。', '',
      '固定学生坐标下，簇数、整站装载、学校访问顺序和实际车辆数也会跳变。增加空间样本能检验稳健性，但短搜索预算仍不能排除算法局部最优导致的交叉变化。','',
      '全部 540 个保存解重新核验，检查名单配对、既有坐标嵌套性、固定学校、容量和步行限制以及目标重算。完整线路顺序、人数、里程、纯行驶、停站服务和学生时间保存在各组目录。','',
      '复跑 `python multi_spatial.py` 后运行 `python report_multi_spatial.py`。本轮只更换均匀分布的随机实现，尚未比较均匀、成团、带状等不同分布类型，也不是总体统计显著性检验。']
    (out/'多空间分布对照报告.md').write_text('\n'.join(lines)+'\n');print(json.dumps(crossings,ensure_ascii=False,indent=2));print('VERIFIED',verified)

if __name__=='__main__':main()
