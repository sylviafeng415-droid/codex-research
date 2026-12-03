import os,json,argparse
from pathlib import Path
import numpy as np
from two_stage import ROOT,Problem,verify,csv_write
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--capacity',type=int,choices=[25,50],default=50);args=parser.parse_args();capacity=args.capacity
    folders=[ROOT/'results/density_threshold',ROOT/'results/density_threshold_refine'] if capacity==50 else [ROOT/'results/density_threshold_25'];runs=[]
    for folder in folders:
        runs+=json.loads((folder/'runs.json').read_text())
    assert len(runs)==90,'Need all 15 demand levels x 2 modes x 3 seeds'
    rows=[];school_xy=None;previous={};verified=0
    for n in sorted({r['nominal_students'] for r in runs}):
        parts=[r for r in runs if r['nominal_students']==n]
        cs=sorted([r for r in parts if r['mode']=='cluster'],key=lambda x:x['seed']);ds=sorted([r for r in parts if r['mode']=='door'],key=lambda x:x['seed'])
        assert [r['seed'] for r in cs]==[0,1,2]==[r['seed'] for r in ds]
        delta=np.array([c['mean_commute_min']-d['mean_commute_min'] for c,d in zip(cs,ds)])
        row=dict(名义学生数=n,面积_km2=9,名义密度_人每km2=n/9,实际乘车人数=cs[0]['eligible_students'],乘车需求密度_人每km2=cs[0]['eligible_students']/9,
          门到门平均通勤_min=float(np.mean([r['mean_commute_min'] for r in ds])),聚类平均通勤_min=float(np.mean([r['mean_commute_min'] for r in cs])),
          聚类减门到门_min=float(delta.mean()),差额跨种子最小_min=float(delta.min()),差额跨种子最大_min=float(delta.max()),
          门到门用车均值=float(np.mean([r['vehicles'] for r in ds])),聚类用车均值=float(np.mean([r['vehicles'] for r in cs])),
          聚类平均步行_min=float(np.mean([r['mean_walk_min'] for r in cs])),判别='三次均聚类较短' if max(delta)<0 else '三次均门到门较短' if min(delta)>0 else '搜索种子间不一致')
        rows.append(row)
        folder=next(f for f in folders if (f/f'N{n}_cluster').exists())
        for mode in ['cluster','door']:
            sub=folder/f'N{n}_{mode}';inst=json.loads((sub/'instance.json').read_text())
            if school_xy is None:school_xy=inst['school_xy']
            assert school_xy==inst['school_xy']
            now={s['id']:(s['x'],s['y'],s['school']) for s in inst['all_students']}
            assert all(now[k]==v for k,v in previous.items())
            if mode=='door':previous=now
            ids=[(s['id'],s['x'],s['y'],s['school']) for s in inst['students']]
            if mode=='cluster':same=ids
            else:assert ids==same
            p=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],capacity,0,900)
            for seed in [0,1,2]:
                result=json.loads((sub/f'seed_{seed}.json').read_text());checks,records,_=verify(p,result,inst['assignment']);assert checks['passed']
                if mode=='door':assert all(r['walking_s']==0 for r in records)
                verified+=1
    target=folders[0];csv_write(target/'密度扫描汇总.csv',rows);(target/'summary.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    crossings=[]
    for a,b in zip(rows,rows[1:]):
        if a['聚类减门到门_min']*b['聚类减门到门_min']<0:
            crossings.append(dict(lower_n=a['名义学生数'],upper_n=b['名义学生数'],lower_density=a['名义密度_人每km2'],upper_density=b['名义密度_人每km2']))
    (target/'validation.json').write_text(json.dumps(dict(saved_solutions_verified=verified,fixed_school_locations=True,nested_student_positions=True,paired_same_eligible_students=True,crossing_intervals=crossings),indent=2))
    font=FontProperties(fname='/System/Library/Fonts/Supplemental/Arial Unicode.ttf')
    fig,axes=plt.subplots(1,2,figsize=(13,5),layout='constrained');x=[r['名义密度_人每km2'] for r in rows];y=[r['聚类减门到门_min'] for r in rows]
    for ax in axes:
        ax.axhline(0,color='#687482',lw=1);ax.plot(x,y,'o-',color='#247C71',ms=4)
        ax.fill_between(x,[r['差额跨种子最小_min'] for r in rows],[r['差额跨种子最大_min'] for r in rows],color='#247C71',alpha=.17)
        ax.set_xlabel('名义学生密度 / 人每平方公里',fontproperties=font);ax.set_ylabel('聚类 − 门到门：平均学生通勤时间差 / min',fontproperties=font);ax.grid(alpha=.2)
        for c in crossings:ax.axvspan(c['lower_density'],c['upper_density'],color='#E9B565',alpha=.3)
    axes[0].set_title(f'全部扫描点：固定 3×3 km 区域，{capacity} 座车',fontproperties=font)
    axes[1].set_xlim(1.3,12);axes[1].set_title('低密度局部放大：橙带为采样交叉区间',fontproperties=font)
    fig.suptitle('负值：聚类较短；正值：门到门较短\n阴影为 3 个搜索种子的最小至最大值，不是总体置信区间',fontproperties=font,fontsize=12)
    fig.savefig(target/'密度临界区间扫描.png',dpi=170);plt.close(fig)
    lines=['# 固定模拟路网与 50 座车辆的密度扫描','',
      '目的：检验平均学生通勤时间差 Δ(密度)=聚类−门到门是否由正转负。若存在，仅报告此固定模拟场景的采样交叉区间，不把它称为所有路网通用的临界值。','',
      '固定条件：3×3 km 区域；同一组 4 所学校坐标；局部曼哈顿路网距离近似；车辆速度 30 km/h；全为普通学生；50 人同质车辆；可用车辆上限始终为 900，不限制实际用车数；步行上限 10 分钟；学校类型和步速、上下客服务时间与前轮一致。没有使用真实道路图，所谓路网固定是模拟距离模型固定。', '',
      '需求生成：固定种子 20261127，按学校分别预生成最大 900 人的均匀坐标池，人数比例 1:2:1:1；较小规模使用各池前缀，已有学生的住址与所属学校均保持不变。只加人，不重抽已有学生，也不移动学校。先做近校步行资格筛选，两个模式使用同一乘车名单。表中同时给出名义密度和乘车需求密度。','',
      '15 个需求规模×2 种模式×3 个排线种子=90 次求解。先扫描 15、25、50、75、100、150、225、300、450、600、900 人，再加密 30、35、40、45 人。各次 20 轮×10 蚂蚁；选站种子 0，排线种子 0、1、2。不是原文完整预算，也未证明最优。','',
      '|名义人数|实际乘车人数|名义密度 人/km²|门到门 min|聚类 min|差额 min|门到门车辆|聚类车辆|',
      '|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows:lines.append(f"|{r['名义学生数']}|{r['实际乘车人数']}|{r['名义密度_人每km2']:.2f}|{r['门到门平均通勤_min']:.2f}|{r['聚类平均通勤_min']:.2f}|{r['聚类减门到门_min']:+.2f}|{r['门到门用车均值']:.2f}|{r['聚类用车均值']:.2f}|")
    lines+=['','## 观察到的交叉区间','']
    for c in crossings:lines.append(f"- 名义人数 {c['lower_n']}–{c['upper_n']} 人，对应名义密度 {c['lower_density']:.2f}–{c['upper_density']:.2f} 人/km²。这是相邻采样点的符号变化，不是精确临界值，也不是置信区间。")
    if not crossings:lines.append('本轮采样未观察到均值差额变号，不能声称已找到临界点。')
    lines+=['', '不存在从这些数据证明单一、连续、单调阈值的依据。聚类中心、整站装载、实际用车数量和学校顺序会离散跳变；密度与通勤差额不必单调。即使后面的全部采样点同号，也不能证明两个采样点之间、其他空间分布或其他路网必然同号。','',
      '只改变了同一套嵌套分布的人数，并非独立重复多个空间需求实例。三个搜索种子仅用于检查求解随机性，不能将其当成三个独立居民分布或计算总体置信区间。需要在保持道路与学校固定的前提下，生成多个居民位置池、增加搜索预算、在交叉区间加密人数，才能估计更稳健的切换区间。','',
      '比较标准仅为学生时间。聚类如实际用车更多，时间优势可能伴随车辆和司机成本增加。若要同车队资源的临界值，需要另设共同实际用车数或车辆成本目标，不能直接采用本次阈值。','',
      '所有 90 个保存解重载检查：名单一致、已有坐标和学校不变、学生唯一覆盖、步行与容量可行、门到门零步行、目标时间重算。全部结果是模拟数据，不是纽约真实道路运营建议。','',
      '复跑：`python density_threshold.py`；`python density_threshold.py --counts 30 35 40 45 --output results/density_threshold_refine`；`python report_density_threshold.py`。']
    (target/'固定路网密度临界区间报告.md').write_text('\n'.join(lines).replace('50 座',f'{capacity} 座').replace('50 人同质',f'{capacity} 人同质')+'\n')
    print(json.dumps(crossings,indent=2));print(json.dumps(rows[:7],ensure_ascii=False,indent=2))

if __name__=='__main__':main()
