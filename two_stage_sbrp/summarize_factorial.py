import json,math
from pathlib import Path
import numpy as np
from two_stage import ROOT,csv_write,Problem,verify


def main():
    folder=ROOT/'results/factorial';runs=json.loads((folder/'runs.json').read_text())
    assert len(runs)==24,'All 8 cells x 3 seeds required'
    summary=[];paired=[]
    for case in ['low','high']:
        base=json.loads((folder/f'{case}_instance.json').read_text())
        for cap in [25,50]:
            for mode in ['cluster','door']:
                records=[r for r in runs if r['density_case']==case and r['capacity']==cap and r['mode']==mode]
                assert sorted(r['seed'] for r in records)==[0,1,2]
                row=dict(密度情景='低密度' if case=='low' else '高密度',名义学生数=base['nominal_students'],区域面积_km2=base['area_km2'],
                    名义密度_人每km2=base['nominal_density'],实际乘车学生数=base['eligible_students'],容量_人=cap,服务方式='聚类站点' if mode=='cluster' else '门到门',重复次数=3)
                for title,key in [('站点数','stops'),('用车数','vehicles'),('平均步行_min','mean_walk_min'),('平均乘车含服务_min','mean_ride_min'),
                   ('平均通勤_min','mean_commute_min'),('车队里程_km','fleet_distance_km'),('车队纯行驶_min','fleet_driving_min'),
                   ('车队停站服务_min','fleet_service_min'),('车队总运行_min','fleet_route_min'),('排线计算耗时_s','routing_seconds')]:
                    row[title]=float(np.mean([r[key] for r in records]))
                row['通勤跨种子标准差_min']=float(np.std([r['mean_commute_min'] for r in records],ddof=1))
                row['最短平均通勤_min']=min(r['mean_commute_min'] for r in records)
                row['最长个体乘车_min']=max(r['max_ride_min'] for r in records)
                summary.append(row)
                inst=json.loads((folder/f'{case}_C{cap}_{mode}/instance.json').read_text())
                p=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],cap,0,inst['fleet_upper_bound'])
                assert [(s['id'],s['x'],s['y'],s['school']) for s in inst['students']]==[(s['id'],s['x'],s['y'],s['school']) for s in base['students']]
                assert inst['school_xy']==base['school_xy']
                for r in records:
                    saved=json.loads((folder/f"{case}_C{cap}_{mode}/seed_{r['seed']}.json").read_text())
                    checks,students,_=verify(p,saved,inst['assignment']);assert checks['passed']
                    if mode=='door':assert all(s['walking_s']==0 for s in students)
                    assert abs(r['fleet_route_min']-r['fleet_driving_min']-r['fleet_service_min'])<1e-6
            cluster=next(r for r in summary if r['密度情景']==('低密度' if case=='low' else '高密度') and r['容量_人']==cap and r['服务方式']=='聚类站点')
            door=summary[-1]
            paired.append(dict(密度情景=cluster['密度情景'],容量_人=cap,门到门平均通勤_min=door['平均通勤_min'],
                聚类平均通勤_min=cluster['平均通勤_min'],聚类减门到门_min=cluster['平均通勤_min']-door['平均通勤_min'],
                聚类相对变化=(cluster['平均通勤_min']/door['平均通勤_min']-1),
                本次通勤较短方式='聚类站点' if cluster['平均通勤_min']<door['平均通勤_min'] else '门到门'))
    (folder/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2));csv_write(folder/'八组对照汇总.csv',summary)
    (folder/'paired.json').write_text(json.dumps(paired,ensure_ascii=False,indent=2));csv_write(folder/'服务方式对照.csv',paired)
    (folder/'validation.json').write_text(json.dumps(dict(saved_solutions_verified=24,paired_same_students=True,door_walking_zero=True,route_time_decompositions_verified=True),indent=2))
    lines=['# 车辆容量、学生密度与服务方式对照实验','',
      '本轮独立方法重建采用全普通学生，不以原论文数值复刻为目标。两种容量（25/50 人）、两种名义密度（75 人/49 km²；900 人/9 km²）、两种服务方式（门到门/聚类站点）共 8 组，每组 3 个排线随机种子。', '',
      '## 生成与配对','',
      '每个密度情景只生成一份坐标，数据种子 20261125。学生均匀分布，4 所假设学校处于区域横纵坐标各 40%–60% 的中央方框内；该中央范围是对原文“中央区域”的明确假设。小学前、小学、初中、高中人数比 1:2:1:1，学校归属按比例随机打散，不根据最近学校重新分配。步速为 1.0114、1.0621、1.08、1.2333 m/s。', '',
      '按曼哈顿步行距离先剔除距本校步行不超过 10 分钟的学生，再把同一乘车名单同时用于两容量和两种服务。名义密度以筛选前人数计；不能用筛选后人数冒充 75/900 人实验。', '',
      '可用车队上限 = 实际乘车人数（保证足够大，不用人数/容量下界限制整站装载），同一密度下所有组共用此上限；实际用车数由构造启发式产生。车队不是原文表格数值。容量对比同时可能改变实际用车数，因此不能解释为同用车数量下的纯容量效应。', '',
      '门到门模式每个住址为站点、步行时间为零。聚类模式运行 DBSCAN＋迭代 k-means，并校验步行和单站容量。两种模式均按同一 IACO 与迁移/交换方法排线，先接完再送校。车型同质、无轮椅限制。', '',
      '## 搜索预算','',
      '每组排线种子 0、1、2，每次 20 轮×10 只蚂蚁，固定候选解评估数量以避免门到门站点多而获得更多蚂蚁；不是原文每轮蚂蚁数等于站点数、500 轮×10 次运行。相同评估数量不等于相同墙钟耗时。通过数组向量化加速原有同一站点选择规则，没有用 OR-Tools 替换蚁群算法。', '',
      '本次只有两个空间实例，三个种子代表同一坐标下的搜索重复，不能据此建立总体统计显著性，也不能把同时改变人数和面积的两组合差异单独归因于密度。', '',
      '## 三个种子的均值','',
      '|密度情景|名义人数/面积|实际乘车人数|容量|方式|站点|用车|平均步行 min|平均乘车含服务 min|平均通勤 min|',
      '|---|---|---:|---:|---|---:|---:|---:|---:|---:|']
    for r in summary:lines.append(f"|{r['密度情景']}|{r['名义学生数']}/{r['区域面积_km2']:.0f} km²|{r['实际乘车学生数']}|{r['容量_人']}|{r['服务方式']}|{r['站点数']:.0f}|{r['用车数']:.2f}|{r['平均步行_min']:.2f}|{r['平均乘车含服务_min']:.2f}|{r['平均通勤_min']:.2f}|")
    lines+=['','## 服务方式差异','']
    for r in paired:lines.append(f"- {r['密度情景']}、{r['容量_人']} 人容量：聚类相对门到门平均通勤变化 {r['聚类相对变化']:+.2%}；本次均值较短的是{r['本次通勤较短方式']}。")
    lines+=['','上述比较只看学生时间，并非综合运营成本优劣；未估计购车、司机、能耗、步行安全。更大容量并非自动更优，不强行调整随机种子使结果符合论文趋势。','',
      '## 数据与复跑','',
      '24 个保存解均重新加载核验。结果按 case_C容量_方式/seed_种子 分开，含具体线路顺序、线路人数、里程、纯行驶、停站服务、总时间、逐站时刻和每名学生的步行及通勤时间。', '',
      '运行 `python factorial_experiment.py`，再运行 `python summarize_factorial.py`。缺省预算如上；增加 --iterations 与 --ants 并指定新 --output 可跑更长试验（汇总脚本默认读取 results/factorial）。', '',
      '坐标、学校和距离均为模拟场景，不使用 178 人纽约数据强行拼成 900 人。不含车场段；服务时间仍为上客 19+2.6n 秒、下客 29+1.9n 秒；车速 30 km/h。未设 90 分钟乘车上限，最长个体时间保存在汇总与明细。']
    (folder/'容量与密度对照实验报告.md').write_text('\n'.join(lines)+'\n');print(json.dumps(paired,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
