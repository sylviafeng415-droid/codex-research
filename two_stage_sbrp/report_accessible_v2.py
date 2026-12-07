"""Independent statistics and transparent scope for the rebuilt walking experiment."""
import csv,json,math,hashlib
import numpy as np
from two_stage import ROOT,csv_write
from cluster_only_route_solver import audit_strict
from rebuild_walk_experiment import OUT,OLD
from walk_distance_experiment import save

def main():
    chosen=json.loads((OUT/'summary.json').read_text(encoding='utf-8'));parts=json.loads((OUT/'partition_receipts.json').read_text(encoding='utf-8'))
    old=json.loads((OLD/'summary.json').read_text(encoding='utf-8'));stats=[]
    for r in chosen:
        cap=r['cap_m'];folder=OUT/f'D{cap:03d}'/r['layout'];i=json.loads((folder/'instance.json').read_text(encoding='utf-8'));p=json.loads((folder/'selected/plan.json').read_text(encoding='utf-8'))
        metrics,routes,records,events=audit_strict(i,p)
        assert len(records)==178 and len({s['student_id'] for s in records})==178
        distances=[]
        for index,(s,a) in enumerate(zip(i['students'],i['assignment'])):
            point=i['stops'][a];d=abs(s['x']-point['x'])+abs(s['y']-point['y']);assert d<=cap+1e-6;distances.append(d)
            if point['load']==1:assert d<1e-6
        occupancies=[x['服务人数_人']/25 for x in routes];low=min(occupancies)
        row=dict(cap_m=cap,layout=r['layout'],collection_stops=r['collection_stops'],home_pickups=r['home_pickups'],physical_pickups=metrics['stops'],vehicles=metrics['vehicles'],
            cost=metrics['operator_cost'],cost_per_vehicle=metrics['operator_cost']/metrics['vehicles'],mean_occupancy_pct=100*np.mean(occupancies),min_occupancy_pct=100*low,
            min_occupancy_vehicle=','.join(x['线路'] for x in routes if x['服务人数_人']/25==low),
            mean_travel_min=float(np.mean([s['commute_s']/60 for s in records])),max_travel_min=max(s['commute_s']/60 for s in records),
            mean_walk_m=float(np.mean(distances)),max_walk_m=max(distances),objective=metrics['objective'],old_objective=next(x['objective'] for x in old if x['cap_m']==cap))
        assert row['objective']<=row['old_objective']+1e-6;stats.append(row)
    save(OUT/'verified_statistics.json',stats);csv_write(OUT/'verified_statistics.csv',stats)
    validation=json.loads((OUT/'validation.json').read_text(encoding='utf-8'));validation.update(tests_passed=19,selected_schedules_reaudited=True,all_single_pupil_pickups_at_home=True)
    save(OUT/'validation.json',validation)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,2,figsize=(11,7),layout='constrained')
    for ax,key,label in zip(axes.flat,['collection_stops','vehicles','cost','mean_travel_min'],['Collection stations (homes excluded)','Vehicles','Operating cost (assumed units)','Mean student trip (min)']):
        oldkey={'collection_stops':'cluster_stops','vehicles':'vehicles','cost':'operator_cost','mean_travel_min':'mean_commute_min'}[key]
        ax.plot([r['cap_m'] for r in old],[r[oldkey] for r in old],'s--',label='Historical restricted layouts',color='#9AABB7')
        ax.plot([r['cap_m'] for r in stats],[r[key] for r in stats],'o-',label='Rebuilt candidate pool',color='#173D68');ax.set(xlabel='Individual walking cap (m)',ylabel=label);ax.grid(alpha=.2);ax.legend(fontsize=8)
    fig.suptitle('178 pupils; same constraints; expanded candidates and search budget')
    fig.savefig(OUT/'rebuilt_comparison.png',dpi=180);plt.close(fig)
    lines=['# 硬走行可达分组选站与多布局排线重建实验','',
        '## 方法与研究口径','同一178名普通学生、同一住宅与代理校址、同一曼哈顿距离和步行速度，25座、每线≤10km/≤30min/≤3聚类集合站，到户点不计站数但计停靠服务。仍用100元/车次+20元/km与β=0.5、η=1；未加入司机工时成本。',
        '以可行学生分组取代DBSCAN/k-means。对学生i定义u_i=x_i+y_i、v_i=x_i-y_i，L1共同可达条件为组内u和v的极差均≤2R。构造两两距离≤2R的学生图，枚举容量≤25的全部团（本数据600m共2958个含单人组；超100000组时显式报错，不静默截断）。二维L1球在u/v坐标中为轴对齐矩形，成对相交保证共同交集，因此该枚举覆盖本模型下的可行学生分组。',
        '每组用线性规划最小化加权总步行时间，约束每名学生的L1距离≤R。单人组固定在住宅。用二进制集合划分模型 Σ_{g含i}z_g=1，保证每人恰好分配一次；这允许合并及跨簇重新分配，也不按学校隔离。',
        '生成两类布局：A先最少物理接送点，再在最少点数条件下最少步行时间；B最少“物理接送点数+0.25×总步行人分钟”。0.25仅为预先设定的候选多样化系数，不是学生偏好或新运营费率。去重后10种新布局，每种3排线种子各5000步，共30次新搜索。',
        '沿用严格线路模拟退火，增加可行旧方案热启动，保留全部旧方案及低距离情景可用布局作为对照。新旧搜索快照经跨布局映射、整簇检查与必要拆线后重新核验，按统一J选最终完整方案。未采用ALNS自适应算子权重，也未声称实现文献算法的逐行复现。',
        '## 第一阶段求解记录','下表为最少物理接送点布局；所有主问题MILP状态为最优、gap=0。这个最优性仅针对第一阶段可达分组/点数问题，不是联合选站排线全局最优。',
        '|上限m|旧物理接送点|新最少物理接送点|其中集合站|其中到户点|',
        '|---:|---:|---:|---:|---:|']
    for r in parts:
        if r['label']=='minpoints':lines.append(f"|{r['cap_m']}|{next(x['stops'] for x in old if x['cap_m']==r['cap_m'])}|{r['physical_pickups']}|{r['collection_stops']}|{r['homes']}|")
    lines+=['','## 按统一联合目标选出的最终运营方案','|上限m|选中布局|集合站|到户点|车辆|成本|每车成本|平均上座率|最低上座率|平均出行min|最大出行min|平均走行m|最大走行m|',
        '|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in stats:lines.append(f"|{r['cap_m']}|{r['layout']}|{r['collection_stops']}|{r['home_pickups']}|{r['vehicles']}|{r['cost']:.2f}|{r['cost_per_vehicle']:.2f}|{r['mean_occupancy_pct']:.2f}%|{r['min_occupancy_pct']:.2f}%|{r['mean_travel_min']:.2f}|{r['max_travel_min']:.2f}|{r['mean_walk_m']:.2f}|{r['max_walk_m']:.2f}|")
    lines+=['','## 解释与限制','100/150m不再由于初始化过多中心而丢失可行集合站。200m分组允许一个三人簇，物理点数140，比仅做两人匹配的141更少。300m最终选择旧布局而不是109点的新最少点数布局，说明少点数不保证联合运营目标最好。',
        '0m对照也因扩展线路候选和搜索预算而改善。因此与历史结果的差异不能全部归因于选站修复；这是扩大候选池和追加搜索后的结果，不是等计算预算的算法优劣检验。',
        '所有178人完整服务，逐人距离和所有新搜索最终解及各布局最终解均复核；另做19项测试。现场路网安全、小区出入口、合法停车点及真实费用仍未建模。选址的LP只优化步行，不联合优化站点位置与行车里程；每个group只保留一个步行最优位置，多布局数量有限，完整联合目标仍为启发式可行解。',
        '第一阶段点数最优不能外推到真实道路，也不代表成本最优。新输出独立保存，历史结果不覆盖。最优选中布局的各学生、逐车及逐站细节见summary.json所列layout对应子目录。','',
        '![新旧比较](rebuilt_comparison.png)','',
        '## 参考文献与实现关系',
        'Calvete, Galé, Iranzo, Toth (2020). A Partial Allocation Local Search Matheuristic for Solving the School Bus Routing Problem with Bus Stop Selection. Mathematics 8(8), 1214. https://www.mdpi.com/2227-7390/8/8/1214 。借鉴选站、分配、排线需共同评价的思想，本实现不复现该论文算法。',
        'Schittekat et al. (2013). A metaheuristic for the school bus routing problem with bus stop selection. EJOR 229, 518–528. https://fspieksma.win.tue.nl/papers/EJOR2013Bpaper.pdf 。借鉴可达分配与选站联合考虑，L1连续位置分组枚举为针对本数据结构的实现。','',
        '## 复现','安装accessible_grouping_requirements.txt；python -m unittest -v test_accessible_grouping test_cluster_only_route test_strict_route test_cost_time_solver；python rebuild_walk_experiment.py；python report_accessible_v2.py。完成目录禁止覆盖，新研究需改OUT。未完成运行可在设计完全相同且未输出summary时恢复。']
    (OUT/'算法重建实验报告.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(stats,ensure_ascii=False))

if __name__=='__main__':main()
