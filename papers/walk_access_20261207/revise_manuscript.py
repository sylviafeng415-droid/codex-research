"""Apply source-anchored review repairs; no reoptimization or data replacement."""
from pathlib import Path
import json,csv,re,hashlib
import numpy as np
O=Path(__file__).resolve().parent
S=Path('/Users/sylvia/Documents/research/walk_radius_20261207/two_stage_sbrp')
R=S/'results/walk_radius_cost5_178_20261207'
original=(O/'review/manuscript_v1.md').read_text();s=original
# Preserve the existing references' identities while adding the two nearest works.
s=s.replace('[3]','[5]').replace('[4]','[6]')
s=re.sub(r'表(\d+)',lambda m:'表'+str(int(m.group(1))+1),s)
old=s[s.index('Li和Chow的混合校车研究'):s.index('## 1 问题描述与建模')]
new='''Li和Chow[1-2]研究普通与特殊教育学生同车的mixed ride，以及同车服务不同学校的mixed load，配套仓库提供本文采用的合成地址。其方法包含选站、路线生成与路线后站点优化，初始选站按学校处理，后续可在路线内调整共站。本文将全部学生设为普通学生，使用同质25座车，并要求全部上客后再送校；本文的“混合接送”专指门到门和集合站两种上车方式并存，与上述两种mixed的语义及服务顺序应加以区分。

Ren等[3]将个体走行可达性和多校混载纳入选站与排线问题，以学生通勤时间最小为目标，采用基于k-means与DBSCAN的迭代选站及改进蚁群排线。Sciortino等[4]则在异质车队与候选站点选择框架下采用迭代局部搜索，并通过改变选站和学生分配改善路线。它们表明走行约束、站点与路线的关联已有直接研究基础；不能将跨校共站或两阶段求解本身作为本文未经证明的首创内容。

表1 最接近研究与本文实现的关系

| 研究 | 决策与求解特点 | 本文承接与实现差异 |
|---|---|---|
| Li和Chow[1-2] | mixed ride、mixed load与异质车队；选站、排线、路线后站点调整 | 沿用合成地址；改为普通学生及同质车辆；采用跨校可达组，固定候选布局后排线 |
| Ren等[3] | 走行可达性与多校混载；迭代聚类选站、改进蚁群排线；通勤时间目标 | 保留走行与车内时间共同评价；以连续曼哈顿站址、集合划分和模拟退火替换求解模块，并加入固定及里程成本 |
| Sciortino等[4] | 候选站点、学生分配与异质车队；迭代局部搜索并调整选站 | 本文站点连续生成后固定，不在路径搜索中移动站址；不将不同实例和目标下结果作为性能对比 |

董显龙等[5]采用问题描述、符号说明、目标约束和分模块算法的组织方式。本文借鉴这一论述结构，不引入其模块化车辆编组、车内换乘及机会约束，也不将其成本降幅用于证明本文效果。

本文围绕一个可复算的问题展开：在同一需求样本和固定规划参数下，个人走行上限如何通过共站分组与路径重构影响运营成本及学生时间。具体工作是将可达组连续选址、集合划分与多邻域退火连接为可执行流程，并以完整候选池价格重评和逐生配对统计呈现选择机制。该工作定位为已有方法思想的组合实现与单样本情景分析，不声称算法首创、性能优于已有方法或发现普适走行阈值。本文“聚类”泛指可达学生组的划分，不特指DBSCAN。

'''
s=s.replace(old,new)
s=s.replace('令uᵢ＝xᵢ＋yᵢ、vᵢ＝xᵢ－yᵢ','令ηᵢ＝xᵢ＋yᵢ、ζᵢ＝xᵢ－yᵢ')
s=s.replace(r'\max_{i\in g}u_i-\min_{i\in g}u_i',r'\max_{i\in g}\eta_i-\min_{i\in g}\eta_i')
s=s.replace(r'\max_{i\in g}v_i-\min_{i\in g}v_i',r'\max_{i\in g}\zeta_i-\min_{i\in g}\zeta_i')
s=s.replace(r'T_{s(i),hr}-A_{j(i,h),hr}',r'T_{s(i),hr}-P_{j(i,h),hr}')
s=s.replace('| 𝒢(R)，g，pᵍ |','| ηᵢ，ζᵢ | 变换坐标xᵢ＋yᵢ与xᵢ－yᵢ，单位m，与速度vᵢ区分 |\n| 𝒢(R)，g，pᵍ |')
s=s.replace('| qⱼ，Aⱼₕᵣ |','| 𝓗，Iₕᵣ，K̄ | 候选布局集合、路线所接学生集合、可用车辆上限178 |\n| Pⱼₕᵣ，Tₛₕᵣ | 到达上车点j及学校s下客完成的相对时刻，单位min |\n| mₛₕᵣ | 路线r送至学校s的人数 |\n| qⱼ，Aⱼₕᵣ |')
s=s.replace('定义为所属学校下客完成时刻减去该生上车点到达时刻','定义为所属学校下客完成时刻Tₛₕᵣ减去该生上车点到达时刻Pⱼₕᵣ')
s=s.replace('取决于管理方对额外走行、个体时间变化和车辆投入的偏好','在模型内取决于对额外走行、个体时间变化和车辆投入的权衡；真实实施中的可接受上限还须由学生、监护人、学校与运营方共同协商')
s=s.replace('还应报告逐生出行增量分布','还应在更多样本上报告逐生出行增量分布')
s=s.replace('本文已', '本文已')
# Supplemental paired student statistics, all computed from archived records.
raw=S/'results/walk_radius_cost5_statistics_20261207/学生分析明细.csv'
students=list(csv.DictReader(raw.open(encoding='utf-8-sig')))
paired=[];groups=[]
for cap in [100,150,200]:
 a=[r for r in students if int(r['走行上限_m'])==cap];delta=np.array([float(r['相对门到门出行差_min']) for r in a])
 paired.append(dict(cap_m=cap,n=len(a),median_delta_min=float(np.median(delta)),p95_delta_min=float(np.quantile(delta,.95)),max_delta_min=float(delta.max()),over3=int((delta>3+1e-6).sum()),over5=int((delta>5+1e-6).sum())))
 for name,fn in [
  ('门到门',lambda r:int(r['上车点人数'])==1),
  ('集合站零走行',lambda r:int(r['上车点人数'])>=2 and float(r['走行距离_m'])<=1e-6),
  ('集合站实际走行',lambda r:int(r['上车点人数'])>=2 and float(r['走行距离_m'])>1e-6)]:
  g=[r for r in a if fn(r)]
  groups.append(dict(cap_m=cap,group=name,n=len(g),mean_delta_min=float(np.mean([float(r['相对门到门出行差_min']) for r in g])) if g else None,mean_walk_m=float(np.mean([float(r['走行距离_m']) for r in g])) if g else None))
def table(headers,values):
 return '| '+' | '.join(headers)+' |\n|'+'|'.join(['---']*len(headers))+'|\n'+'\n'.join('| '+' | '.join(map(str,r))+' |' for r in values)
tab11='表11 相对同一学生门到门基准的总出行增量\n\n'+table(['上限/m','中位数/min','P95/min','最大增加/min','增加>3min/人','增加>5min/人'],[[r['cap_m'],f"{r['median_delta_min']:.2f}",f"{r['p95_delta_min']:.2f}",f"{r['max_delta_min']:.2f}",r['over3'],r['over5']] for r in paired])
tab12='表12 接送分组的平均配对时间变化与走行负担\n\n'+table(['上限/m','当档学生分组','人数','平均增量/min','平均走行/m'],[[r['cap_m'],r['group'],r['n'],'不适用' if r['mean_delta_min'] is None else f"{r['mean_delta_min']:.2f}",'不适用' if r['mean_walk_m'] is None else f"{r['mean_walk_m']:.2f}"] for r in groups])
extra='''表11以同一学生编号配对0 m基准，增量为当档总出行减去基准总出行；数值越大表示该生增加越多。方向统计以±10⁻⁶ min为基本不变容差，实际走行以10⁻⁶ m为容差；P95采用线性插值分位数。

'''+tab11+'''\n\n150与200 m的最大个体增加分别达到17.79和20.29 min，而全体平均增加仅约0.25和0.75 min。最大增加与方案内最长总出行是不同指标，前者对应同一学生相对原方案的变化。这说明降低运营成本的负担在学生之间分配不均，当前加权总时间目标没有限制个体损失。100 m没有学生增加超过3 min，但仍有26人时间增加，不能表述为无人受损。

'''+tab12+'''\n\n表12按当档接送方式分组，其组员在不同上限下可能变化，不是固定人群的因果分组。门到门学生也会受车辆重排影响；集合站零走行学生可能因共站获得时间改善。没有零走行集合站学生的100 m分组显示为不适用，不将空组均值当作零。实际实施还需补充年龄、独立出行能力及家庭陪同条件；普通学生标签不能证明这些条件相同。

'''
# Tables are numbered by first occurrence: paired tables precede price tables.
extra=extra.replace('表11','表9').replace('表12','表10')
s=s.replace('### 3.4 车辆可变成本变化的影响',extra+'### 3.4 车辆可变成本变化的影响')
# Old price table was 9 after shifting; move it to 11.
sec=s.index('### 3.4');s=s[:sec]+s[sec:].replace('表9','表11')
comparison=json.loads((R/'price_comparison.json').read_text())
common=[]
for r in comparison:
 j5old=100*r['common20_vehicles']+5*r['common20_km']+.5*178*r['common20_mean_commute']
 assert r['new5_objective']<=j5old+1e-6
 common.append(dict(r,j5_common20_plan=j5old))
tab12='表12 同一公共候选池下的价格选择对照\n\n'+table(['上限/m','车辆数20→5','里程20→5/km','平均出行20→5/min','J₅(20元选中方案)','J₅(5元选中方案)'],[[r['cap_m'],f"{r['common20_vehicles']}→{r['new5_vehicles']}",f"{r['common20_km']:.2f}→{r['new5_km']:.2f}",f"{r['common20_mean_commute']:.2f}→{r['new5_mean_commute']:.2f}",f"{r['j5_common20_plan']:.2f}",f"{r['new5_objective']:.2f}"] for r in common])
start=s.index('表11区分历史20元方案');end=s.index('### 3.5',start)
s=s[:start]+'''表11区分历史20元方案、旧线路保持不变而改按5元/km计价，以及新5元重新优化三个层次。固定费用保持不变，只改价成本为100K旧＋5D旧，不能将旧总成本除以4。历史150与200 m方案各减少1辆车，但这一差异同时包含追加搜索和新价格选择，不能直接归因于价格。

'''+tab12+'''\n\n表12使用完全相同的公共候选上车路径集合，学校顺序在各价格下重新优化。“20→5”指各价格选中的方案；最后两列都统一用5元/km目标J₅＝100K＋5D＋0.5Σ(b＋w)重新评价，能够直接比较，不能与20元自身目标的数值混比。所有行的新5元选择均不差于公共池20元方案在5元目标下的评价，这只是有限池内选优性质，不证明全局响应。

150 m在公共池20元下已经为21辆，新5元仍是21辆，历史22→21不能作为降价减车的例证。两价格选中路线的里程分别为208.93和209.02 km，平均出行均四舍五入为14.36 min，但原始记录不同。200 m公共池的车辆数才由21降为20，里程由199.98增至204.82 km，平均出行由14.12增至14.86 min，支持固定池内价格权重改变方案选择的解释。500 m车辆数不变，较低里程价格允许选择更多行驶、较短学生时间的路线。0、100、250、300、400、600 m在这个公共池中选择不变；不能据此推出它们在所有搜索预算下都不响应价格。

400、500和600 m的新方案运营成本略高于原线路只改价的结果，但平均学生时间缩短。联合目标允许用部分运营费用换取时间改善，因此不违反最小化目标。同池比较控制了本轮候选路径集合，仍未控制候选生成的全部历史搜索过程，不能识别无限预算或真实运营中的因果效应。

'''+s[end:]
s=s.replace('采用基于k-means与DBSCAN的迭代选站','采用基于k-means与基于密度的含噪空间聚类（DBSCAN）的迭代选站')
# References in final order of first substantive appearance.
s=s.replace('[5] 董显龙','[3] REN J, JIN W, WU W. A Two-Stage Algorithm for School Bus Stop Location and Routing Problem With Walking Accessibility and Mixed Load[J]. IEEE Access, 2019, 7: 119519-119540. DOI: 10.1109/ACCESS.2019.2936922.\n\n[4] SCIORTINO M, LEWIS R, THOMPSON J. A School Bus Routing Heuristic Algorithm Allowing Heterogeneous Fleets and Bus Stop Selection[J]. SN Computer Science, 2023, 4: 74. DOI: 10.1007/s42979-022-01466-6.\n\n[5] 董显龙')
s=s.replace('文稿未执行独立同行评审，未绑定特定期刊要求，也不构成已满足投稿全部条件的声明。','文稿经过五个隔离上下文的模型辅助角色评审及据评审意见的修订；该过程不等同外部人类同行评审，首轮为大修，修订稿未获得正式复审接受。未绑定特定期刊要求，不构成已满足投稿全部条件的声明。')
s=s.replace('恢复前序布局后运行“python walk_radius_cost_sensitivity.py --per-km 5 --workers 2”，然后运行报告和统计脚本，能够重建本轮结果文件；结果目录应独立指定以保留历史记录。','重建时需恢复完整前序结果，而不仅是站点：包括design.json、summary.json、preflight.json、partition_receipts.json及每个布局的instance.json、own_candidate_pool.json、selected/plan.json。对应归档为archives/two_stage_sbrp__walk_radius_unrestricted_178_20261207.tar.xz（如manifest列分片，恢复脚本自动合并校验）。以下命令在仓库根目录执行，输出使用全新目录；报告与统计脚本均显式指定重建目录，见补充复现说明。')
s+='''\n\n### 附录A.1 重优化与统计命令

恢复前序结果：python scripts/restore_results.py --experiment walk_radius_unrestricted_178_20261207

安装算法依赖：python -m pip install -r two_stage_sbrp/walk_radius_requirements.txt

重新排线：python two_stage_sbrp/walk_radius_cost_sensitivity.py --source two_stage_sbrp/results/walk_radius_unrestricted_178_20261207 --output two_stage_sbrp/results/walk_radius_cost5_rebuild --per-km 5 --workers 2

报告命令和统计命令详见随稿复现文件REPRODUCE.md。保存结果时校验输入哈希及费用系数，不以目录标签代替数值核对。本文新增表9—10仅对归档逐生记录汇总，表12仅重排公共池对照；本次文稿修订未额外运行路径优化或生成新需求样本。
'''
# Author-requested scoped edit: Chinese Figure 1 and fixed 5 yuan/km results only.
s=s[:s.index('### 3.4 车辆可变成本变化的影响')]+s[s.index('### 3.5 可行性与证据边界'):]
s=s.replace('### 3.5 可行性与证据边界','### 3.4 可行性与证据边界')
s=s.replace('完整候选池价格重评和逐生配对统计','固定费用参数下的候选方案评价和逐生配对统计')
s=s.replace('同时保留历史20元方案和搜索快照，将其按5元/km重新评分，并与新价格下的贪婪初始化比较。','同时保留历史可行方案和搜索快照作为热启动，统一按本研究5元/km参数评分，并与贪婪初始化方案比较。')
s=s.replace('学校访问顺序在每次价格评价时重新枚举。新5元和公共池20元方案使用相同的候选上车路径集合，以便区分单纯改价、追加搜索和价格权重变化；公共池20元只重新评分选优，没有再进行42次20元搜索。','学校访问顺序在每次方案评价时重新枚举；所有候选方案统一按5元/km及既定学生时间权重评分，选取布局内目标值最小的可行方案。')
s=s.replace('在相同公共池分别按5元和20元/km评分；保留只改价对照','按5元/km及既定时间权重评分，选取布局内最优可行方案')
s=s.replace('；20元/km为历史敏感性对照','')
s=s.replace('图1 不同走行上限下的运营成本与全体学生平均时间。','图1 可变成本为5元/km时，不同走行上限下的运营成本与全体学生平均时间。')
s=s.replace('，表12仅重排公共池对照','')
assert '20元' not in s and '20→5' not in s and '表11' not in s and '表12' not in s
from unify_symbols import apply as unify_symbols
s=unify_symbols(s)
out=O/'考虑走行距离约束的通学公交混合接送优化_修订稿.md';out.write_text(s)
(O/'equations.json').write_text(json.dumps([m.group(1).split(r'\qquad (')[0] for m in re.finditer(r'\$\$\s*\n(.*?)\n\$\$',s,re.S)],ensure_ascii=False,indent=2)+'\n')
(O/'supplement').mkdir(exist_ok=True)
for filename,rs in [('paired_student_deltas.csv',paired),('pickup_group_deltas.csv',groups),('cost5_scenario_summary.csv',json.loads((R/'summary.json').read_text()))]:
 with (O/'supplement'/filename).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
log=dict(original_sha256=hashlib.sha256(original.encode()).hexdigest(),revised_sha256=hashlib.sha256(s.encode()).hexdigest(),source_student_csv_sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),body_chinese_characters=len(re.findall(r'[\u4e00-\u9fff]',s[s.index('## 0 引言'):s.index('## 参考文献')])),price_interpretation_corrected=True,paired_student_statistics=paired,no_new_optimization=True,author_authority='确认以上评审配置，继续进行评审，并根据评审意见完善文稿，最后给出Word和PDF文档。')
(O/'source_audit/revision_receipt.json').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(log,ensure_ascii=False))
