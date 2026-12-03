import os,json
from pathlib import Path
import numpy as np
from two_stage import ROOT,csv_write
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties


def main():
    folders={25:ROOT/'results/density_threshold_25',50:ROOT/'results/density_threshold'}
    rows={c:json.loads((f/'summary.json').read_text()) for c,f in folders.items()}
    assert [r['名义学生数'] for r in rows[25]]==[r['名义学生数'] for r in rows[50]]
    merged=[]
    for a,b in zip(rows[25],rows[50]):
        n=a['名义学生数'];old=folders[50] if (folders[50]/f'N{n}_cluster').exists() else ROOT/'results/density_threshold_refine'
        for mode in ['cluster','door']:
            x=json.loads((folders[25]/f'N{n}_{mode}/instance.json').read_text());y=json.loads((old/f'N{n}_{mode}/instance.json').read_text())
            assert x['capacity']==25 and y['capacity']==50
            assert x['students']==y['students'] and x['school_xy']==y['school_xy']
        merged.append({'名义学生数':n,'名义密度_人每km2':a['名义密度_人每km2'],'实际乘车人数':a['实际乘车人数'],
          **{f'{c}座_{k}':r[k] for c,r in [(25,a),(50,b)] for k in ['门到门平均通勤_min','聚类平均通勤_min','聚类减门到门_min','门到门用车均值','聚类用车均值']}})
    out=folders[25];csv_write(out/'25与50座配对比较.csv',merged)
    (out/'capacity_comparison.json').write_text(json.dumps(merged,ensure_ascii=False,indent=2))
    font=FontProperties(fname='/System/Library/Fonts/Supplemental/Arial Unicode.ttf')
    fig,axes=plt.subplots(1,2,figsize=(12,5),layout='constrained')
    for ax in axes:
        for c,color in [(25,'#2C7D72'),(50,'#C56F37')]:
            x=[r['名义密度_人每km2'] for r in rows[c]];y=[r['聚类减门到门_min'] for r in rows[c]]
            ax.plot(x,y,'o-',label=f'{c} 座',color=color,ms=4)
            ax.fill_between(x,[r['差额跨种子最小_min'] for r in rows[c]],[r['差额跨种子最大_min'] for r in rows[c]],color=color,alpha=.1)
        ax.axhline(0,color='#586776',lw=1);ax.axvspan(30/9,35/9,alpha=.18,color='#C99D43')
        ax.set_xlabel('名义学生密度 / 人每平方公里',fontproperties=font);ax.set_ylabel('聚类 − 门到门：平均通勤时间差 / min',fontproperties=font);ax.grid(alpha=.15);ax.legend(prop=font)
    axes[0].set_title('固定模拟路网：15–900 人扫描',fontproperties=font)
    axes[1].set_xlim(1.3,12);axes[1].set_title('交叉附近放大：相同住址与学校，只改变车型容量',fontproperties=font)
    fig.suptitle('25 座与 50 座的密度切换对照\n负值表示聚类较短；阴影为三个搜索种子的范围，不是总体置信区间',fontproperties=font,fontsize=12)
    fig.savefig(out/'25与50座密度切换对照.png',dpi=170);plt.close(fig)
    intervals=json.loads((out/'validation.json').read_text())['crossing_intervals']
    lines=['# 25 座小车：固定模拟路网密度扫描','',
      '沿用 50 座实验的 3×3 km 区域、同一组学校坐标、相同嵌套学生住址与学校归属、相同近校资格筛选、相同曼哈顿距离与车速。仅将同质车辆容量改为 25 人，并按此容量重新聚类与排线。不是只将原路线换车型。','',
      '15 个需求规模，每规模两种服务、三个搜索种子，共 90 次求解；20 轮×10 蚂蚁/次。可用车辆上限固定为 900，实际用车由构造启发式产生，不固定实际用车数量。没有 90 分钟乘车上限。','',
      '|名义人数|名义密度 人/km²|实际乘车人数|25 座门到门 min|25 座聚类 min|差额 min|门到门车数|聚类车数|',
      '|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows[25]:lines.append(f"|{r['名义学生数']}|{r['名义密度_人每km2']:.2f}|{r['实际乘车人数']}|{r['门到门平均通勤_min']:.2f}|{r['聚类平均通勤_min']:.2f}|{r['聚类减门到门_min']:+.2f}|{r['门到门用车均值']:.2f}|{r['聚类用车均值']:.2f}|")
    lines+=['','## 交叉区间','']
    for c in intervals:lines.append(f"相邻采样点 {c['lower_n']}–{c['upper_n']} 人之间发生均值变号，名义密度为 {c['lower_density']:.2f}–{c['upper_density']:.2f} 人/km²。")
    if not intervals:lines.append('当前采样未观察到均值变号。')
    lines+=['','这是当前一组嵌套空间分布、固定条件及短时启发式结果，不是通用阈值或置信区间。和 50 座相同的采样区间，不代表精确阈值相同：30–35 人之间尚未逐人测试，且求解误差仍可能影响交叉位置。车辆数量的变化也会改变通勤差额。','',
      '已重新加载核验全部 90 个保存解，并逐个密度、逐个服务方式验证与 50 座实验使用完全相同的学生坐标、学校归属及学校位置。附表含每条线路人数、站点顺序、学校顺序、里程、纯行驶、服务和总时间。','',
      '复跑：`python density_threshold.py --capacity 25 --counts 15 25 30 35 40 45 50 75 100 150 225 300 450 600 900 --output results/density_threshold_25`；`python report_density_threshold.py --capacity 25`；`python compare_threshold_capacities.py`。']
    (out/'25座与50座密度切换比较报告.md').write_text('\n'.join(lines)+'\n');print(json.dumps(intervals,indent=2));print(json.dumps(rows[25][:5],ensure_ascii=False,indent=2))

if __name__=='__main__':main()
