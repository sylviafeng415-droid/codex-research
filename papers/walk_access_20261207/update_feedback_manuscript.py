"""Update the approved notation manuscript with verified 2026-12-08 results."""
from pathlib import Path
import json,csv,re,hashlib
import numpy as np
O=Path(__file__).resolve().parent
ROOT=O.parents[1]
S=ROOT/'walk_radius_20261207/two_stage_sbrp'
if not S.exists():S=ROOT/'two_stage_sbrp'
R=S/'results/walk_radius_feedback5_178_20261208'
T=S/'results/walk_radius_feedback5_statistics_20261208'
base=O/'review/manuscript_symbols_9aa9a71.md'
s=base.read_text();read=lambda f:json.loads(Path(f).read_text())
rows=read(R/'summary.json');before=read(S/'results/walk_radius_cost5_178_20261207/summary.json')
comparison=read(R/'comparison.json');valid=read(R/'validation.json')
pupils=list(csv.DictReader((T/'学生分析明细.csv').open(encoding='utf-8-sig')))
student_delta=list(csv.DictReader((R/'before_after_students.csv').open(encoding='utf-8-sig')))
bycap={r['distance_cap_m']:r for r in rows}
def table(headers,values):
    return '| '+' | '.join(headers)+' |\n|'+'|'.join(['---']*len(headers))+'|\n'+'\n'.join('| '+' | '.join(map(str,row))+' |' for row in values)
def f(x):return f'{x:.2f}'
paired=[];groups=[]
for cap in [100,150,200]:
    people=[p for p in pupils if int(p['走行上限_m'])==cap]
    delta=np.array([float(p['相对门到门出行差_min']) for p in people])
    paired.append(dict(cap_m=cap,n=len(people),median_delta_min=float(np.median(delta)),p95_delta_min=float(np.quantile(delta,.95)),
        max_delta_min=float(delta.max()),over3=int((delta>3+1e-6).sum()),over5=int((delta>5+1e-6).sum())))
    for label,fn in [('门到门',lambda p:int(p['上车点人数'])==1),
                     ('集合站零走行',lambda p:int(p['上车点人数'])>=2 and float(p['走行距离_m'])<=1e-6),
                     ('集合站实际走行',lambda p:int(p['上车点人数'])>=2 and float(p['走行距离_m'])>1e-6)]:
        group=[p for p in people if fn(p)]
        groups.append(dict(cap_m=cap,group=label,n=len(group),
            mean_delta_min=float(np.mean([float(p['相对门到门出行差_min']) for p in group])) if group else None,
            mean_walk_m=float(np.mean([float(p['走行距离_m']) for p in group])) if group else None))

abstract=('针对通学公交集合站接送中运营经济性与学生走行负担的权衡问题，构建个人最大走行距离约束下的站点选择与路径规划模型。'
 '将门到门和集合站统一表示为单人及多人服务组，通过可达组连续选址、送校可行性筛选与集合划分生成初始布局，采用多邻域模拟退火排线，'
 '并对高出行负担共站组进行分组拆分、重新选址及再次排线。目标同时计入车辆固定成本、里程成本与学生走行和乘车时间成本。'
 '基于公开仓库178名学生合成地址，设置25座车、30分钟线路时限及0—600 m九档走行上限。在5元/km下，'
 '改进后100、150和200 m方案分别使用19、19和20辆车，运营成本分别为2996.21、2996.21和3024.11元，平均总出行分别为15.95、15.95和14.86 min。'
 '同起点同预算对照中，增量成本修正未改变九档优选结果；本样本送校筛选未剔除候选组。反馈扩展了可选布局，但100 m方案相对修改前虽降低成本，平均出行反而增加。'
 '结果说明有限候选下的联合目标改善与个体出行改善须分开评价，不能将全部收益归因于单项修正。结论限于当前代理空间、假定费用与单一样本。')
s=s[:s.index('## 摘要')]+ '## 摘要\n\n'+abstract+'\n\n'+s[s.index('关键词：'):]
s=s.replace('本文站点连续生成后固定，不在路径搜索中移动站址','固定布局内搜索不移动站址，布局间通过反馈拆分和子组选址更新')
s=s.replace('先采用跨校可达组，固定候选布局后排线','采用跨校可达组，并在排线后反馈拆分')
s=s.replace('采用跨校可达组，固定候选布局后排线','采用跨校可达组，增加排线后分组反馈')
s=s.replace('并以固定费用参数下的候选方案评价和逐生配对统计呈现选择机制',
            '加入候选组送校筛选与排线后站点反馈，并以同起点同预算修复对照、完整改进对照及逐生配对统计呈现选择机制')
s=s.replace('进入路线搜索后固定','进入单次路线搜索后固定；反馈轮次间可拆分学生组并重选子组站址')
s=s.replace('进入路线搜索后固定','进入单次路线搜索后固定')
s=s.replace('每个组保留一个求得的站址，后续排线不会连续移动它',
            '每个组保留一个求得的站址，单次排线不会连续移动它；排线后反馈可拆分高负担组，再为子组求新站址')
s=s.replace('站点布局离散化后，路径搜索只移动不可拆分的上车点',
            '站点布局离散化后，单次路径搜索只移动不可拆分的上车点；反馈轮次间允许拆分分组并重新选址')
s=s.replace('但也限制了布局与路径之间的联合调整能力','反馈提供了有限的布局—路径调整，但没有遍历全部分组与站址')
old='对八档正走行上限分别采用λ＝0和0.25生成布局，并加入门到门及保留的历史可行布局。当前研究去重后共14种物理布局。最新5元/km实验复用这14种布局，未重新随机生成学生或改动站址，仅在新的成本系数下重排线路。完整方法包含选站过程，最新价格实验则对应其固定候选布局后的路径优化与方案重选。'
new=r"""对八档正走行上限分别生成可达学生组。在集合划分前，对LP选中的每个组站址进行单组送校检查：枚举该组涉及学校的访问顺序，计算上客、车行及下客的最短线路时间，超过30 min的站址—分组组合不进入布局生成。

令S_g为学生组g涉及的学校集合，O_g为这些学校的访问排列集合，n_sg为组内到学校s的人数，E_g(o)为站点出发并按排列o送校形成的路段集合。筛选条件为：

$$
t_g^{\min}=\min_{o\in O_g}\left[\frac{a_0+a_1|g|}{60}+\sum_{(a,b)\in E_g(o)}t(a,b)+\sum_{s\in S_g}\frac{d_0+d_1n_{sg}}{60}\right]\leq\bar t\qquad (26)
$$

该筛选针对当前LP所得站址，不证明该学生组在所有可达站址上都无法服务。对可服务组分别采用λ＝0与0.25求集合划分；保留门到门及历史可行布局。某个新布局不可行时跳过该布局，不据此宣告整个问题不可行。本样本全部候选组通过送校筛选，原始候选布局去重后仍为14种；随后由反馈另外产生51种物理布局。没有重新抽样学生或修改学校坐标。"""
assert old in s;s=s.replace(old,new)
s=s.replace('搜索期间不改变学生所属上车点或站址','单次搜索期间不改变学生所属上车点或站址，外层反馈可以更新分组和站址')
anchor='每个布局使用种子0、1、2，共42次新搜索。'
s=s.replace(anchor,'固定布局对照使用相同14个布局、种子0、1、2及每次5000次尝试；旧逻辑与修正逻辑各42次搜索。反馈产生51个新布局，各使用相同三种子和迭代预算，追加153次搜索。')
insert=r"""

移除—修复邻域比较已有线路插入与新开线路时，仅计算固定布局下变化的运营成本和乘车时间。全布局走行成本是常数，在两种增量中都不计入；候选完整方案评价仍完整计入走行时间。修正前，新开线路的片段评分额外带入该常数，造成比较口径偏差。本轮修正了该问题，但不预设它必然改变有限次搜索结果。
"""
s=s.replace('### 2.4 公共候选池与走行政策方案选择',insert+'\n### 2.4 方案保留、站点反馈与走行政策选择')
feedback=r"""

完成初始排线后，按每档走行上限的当前优选方案生成站点反馈。以共站组内学生总出行时间之和排序，每轮最多选2个组，分别提出按所属学校拆分、按坐标跨度较大方向进行空间二分、全部恢复门到门三类候选；重复分组及物理布局去重。排序值仅用于限定候选生成预算，不直接决定接受。

未改变的组保留站址；子组重新求解走行最小选址并进行单组送校检查。将父方案线路映射到新站点，必要时按顺序拆线，并与新布局贪婪初始化比较，然后执行同样的多邻域模拟退火。每轮都保留父方案及全部既有可行候选，按完整联合目标选优，共执行2轮。因此历史已知目标不会因加入反馈候选而变差，但单项运营成本、用车数和个体时间不受单调性保证。

令J_old为加入反馈前候选池的最小联合目标，P_new为新增反馈完整方案集合，则候选池扩展后的评价为：

$$
J_{\mathrm{new}}=\min\left\{J_{\mathrm{old}},\min_{\pi\in P_{\mathrm{new}}}J(\pi)\right\}\qquad (27)
$$

反馈只考察少量高负担组的拆分与子组选址，没有实施全部站点合并、学生跨组迁移或连续站址联合优化。其额外搜索预算必须与修正邻域本身的收益区分。
"""
s=s.replace('表8 算法总体流程',feedback+'\n表8 算法总体流程')
s=s.replace('对各正走行上限枚举可达组，逐组求线性规划站址','枚举可达组并求LP站址，先筛选单组送校可服务性')
s=s.replace('按5元/km及既定时间权重评分，选取布局内最优可行方案','按5元/km及既定时间权重评分，保留布局内最好方案')
s=s.replace('对每档政策上限，从实际最大走行不超限的方案中选取最小J',
            '按上限选优后，对高负担共站组反馈拆分、重选址、重排线，执行2轮')
s=s.replace('该重放只覆盖一个预设运行，不是全部42次新搜索的独立重现',
            '该重放只覆盖一个预设修复运行，不是全部237次搜索的独立重现')
s=s.replace('本轮没有改变人数、缩放空间或重新抽样','本轮保持原178人、代理学校和空间坐标，不缩放空间或重新抽样')
s=s.replace('保留历史候选，去重后14个布局','初始14个布局，反馈追加51个布局')
s=s.replace('每布局3种子、每种子5000次尝试，共42次新搜索',
            '每布局3种子、每次5000次；旧逻辑42次、修正42次、反馈153次')
s=s.replace('仅对归档逐生记录汇总','由本轮逐生记录汇总')

newresults='''### 3.2 改进后九档走行上限的总体结果

表10 接送方式、车辆与运营成本

'''+table(['上限/m','门到门/人','集合站/人','用车/辆','里程/km','成本/元','每车成本/元','容量利用率'],
 [[r['distance_cap_m'],r['home_pickups'],r['collection_students'],r['vehicles'],f(r['fleet_distance_km']),f(r['operator_cost']),f(r['operator_cost']/r['vehicles']),f"{100*r['capacity_utilization']:.1f}%"] for r in rows])+'''

表11 学生走行与出行时间

'''+table(['上限/m','平均走行/m','最大走行/m','平均乘车/min','最长乘车/min','平均总出行/min','最长总出行/min'],
 [[r['distance_cap_m'],f(r['mean_walk_m']),f(r['max_walk_m']),f(r['mean_ride_min']),f(r['max_individual_ride_min']),f(r['mean_commute_min']),f(r['max_individual_commute_min'])] for r in rows])+'''

100与150 m政策选择了同一个实际最大走行100 m的方案，分别有160人门到门、18人集合站上车，投入19辆车。扩大允许范围不要求实际使用更长走行，因而允许150 m时仍可选择100 m方案。200 m选中20辆车、3024.11元的方案，其运营成本比100 m方案略高，但平均出行从15.95降至14.86 min，联合目标进一步降低。由此不能宣称用车数、运营成本或平均时间必然随走行上限单调变化。

600 m方案使用12辆车，运营成本1833.27元，平均走行365.87 m、平均总出行18.53 min，说明低运营费用仍伴随走行负担。最长总出行在400 m达到36.16 min，超过30 min线路时限并不违规，因为线路时限不包括上车前走行。

![走行上限下成本与学生时间](figures/walking_tradeoff.png)

图1 可变成本为5元/km时，算法改进前后的运营成本与学生平均总出行时间。连线只连接九个离散情景，不表示未计算上限的预测值。

### 3.3 100、150与200 m方案及个体负担

本轮100和150 m方案均比门到门基准节省3辆车，运营成本降低约11.45%，但平均总出行增加约1.84 min。200 m方案节省3辆车，运营成本降低10.62%，平均总出行增加约0.75 min。100 m在旧实验中的总体时间基本不变结论不再适用于更新后的优选方案；较少车辆需要承担更长乘车时间的权衡。

表12 相对同一学生门到门基准的总出行增量

'''+table(['上限/m','中位数/min','P95/min','最大增加/min','增加>3min/人','增加>5min/人'],
 [[r['cap_m'],f(r['median_delta_min']),f(r['p95_delta_min']),f(r['max_delta_min']),r['over3'],r['over5']] for r in paired])+'''

表12按同一学生编号配对本轮0 m方案，P95采用线性插值，方向统计采用±10⁻⁶ min容差。总体平均时间无法替代个体损失，当前目标未设置个体增时上限。

表13 接送分组的平均配对时间变化与走行负担

'''+table(['上限/m','当档学生分组','人数','平均增量/min','平均走行/m'],
 [[r['cap_m'],r['group'],r['n'],'不适用' if r['mean_delta_min'] is None else f(r['mean_delta_min']),'不适用' if r['mean_walk_m'] is None else f(r['mean_walk_m'])] for r in groups])+'''

表13的分组成员随方案变化，不能作为固定人群的因果分组；没有成员时不将均值记为零。门到门学生也会因车辆重排而受影响。方案接受不能仅凭平均走行较短，还需考虑个体时间、年龄、陪同条件及实际道路安全。

### 3.4 修改前后比较及收益来源

表14 同为5元/km时的历史方案与完整改进后方案

'''+table(['上限/m','车辆前→后','运营成本前→后/元','平均出行前→后/min','最长出行前→后/min'],
 [[a['distance_cap_m'],f"{a['vehicles']}→{b['vehicles']}",f"{a['operator_cost']:.2f}→{b['operator_cost']:.2f}",f"{a['mean_commute_min']:.2f}→{b['mean_commute_min']:.2f}",f"{a['max_individual_commute_min']:.2f}→{b['max_individual_commute_min']:.2f}"] for a,b in zip(before,rows)])+'''

“前”是2026-12-07归档5元/km方案，“后”是本轮完整改进。100 m由22辆降为19辆，成本从3263.44降到2996.21元，平均出行却由14.11增至15.95 min；相对同档旧方案102人出行增加、76人缩短，最大增加19.89 min。150 m同样选中该19辆方案。300 m由18辆降为17辆，最长总出行从32.27降为29.41 min，但仍有部分学生增时。完整逐生前后配对见补充CSV。

表15 相同预算修正对照与追加反馈的联合目标

'''+table(['上限/m','历史J','旧逻辑复跑J','仅修正J','反馈后J'],
 [[r['cap_m'],f(r['before_objective']),f(r['legacy_rerun_objective']),f(r['repair_only_objective']),f(r['after_objective'])] for r in comparison])+'''

旧逻辑和仅修正使用同一14个布局、相同初始线路、三种子及每次5000次尝试。旧逻辑只恢复新开线路多计走行常数的行为，经50次相同种子修复提案与冻结实现核对一致。两种等预算运行在九档最终优选目标上完全相同，不能声称修正本身带来了可观测的方案改善。500 m的改善在旧逻辑追加复跑中也已出现，故不能归因于反馈或修正。

送校筛选在八档正上限共检查候选组，剔除数为0，重新集合划分没有增加初始物理布局；其作用是补充可行性保障，本样本未观察到筛选收益。反馈2轮共形成64条提案记录，其中51个去重后新布局执行153次搜索，13个新布局优于各自父方案。历史、父方案和更严格上限候选均保留，因此最终候选池最小联合目标不变或下降。这一性质不等于全局最优。

完整实验共237次搜索，其中42次为旧逻辑预算对照，42次为修正搜索，153次为反馈搜索。反馈同时改变候选集合并增加计算量，未设置“相同额外预算但禁用反馈”的第三类控制，因此只能说明该有限预算反馈流程找到了更好的完整候选，不能识别其相对纯追加搜索的净因果收益。

### 3.5 可行性与证据边界

九档方案各覆盖178人，共1602条学生—场景记录与158条车辆记录。独立日程程序从坐标、上车顺序和学校顺序复算个人走行、上下客时刻、乘车时间、容量、费用及目标，全部满足个人走行上限、25座和30 min线路时限。新增4项测试与原18项相关测试共22项通过；预先指定L003修正搜索种子0的确定性字段完整重放一致，仅覆盖一个运行，不是全237次独立重现。

需求仍只有一套合成地址，随机种子不是独立需求样本。没有真实校园入口、步行安全网络、随机拥堵、个体损失约束、小规模精确最优值或跨实例验证。当前证据支持代码和所报结果口径一致，不支持全局最优、普适走行阈值或实际安全标准。

'''
s=s[:s.index('### 3.2')]+newresults+s[s.index('## 4 结论与进一步研究'):]
conclusion='''## 4 结论与进一步研究

个人走行上限、单人到户与多人共站、容量和线路时限可以在同一服务分配框架中表达。改进后的方法在初始选站中加入单组送校筛选，在排线后增加有限的分组拆分与子组选址反馈，并修正新开线路增量成本比较口径。

本轮等预算对照未观察到增量修正改变九档优选方案，筛选未剔除当前候选组。完整反馈流程扩展了候选集合，并在100、150、300、400、600 m找到相对仅修正阶段更低联合目标的方案；500 m的变化在旧逻辑追加搜索中已经出现。100与150 m均选中19辆、2996.21元方案，但学生平均总出行约15.95 min，不能沿用原先100 m总体时间基本不变的结论。200 m的运营成本略高而平均出行更短，反映了联合目标的权衡性质。

后续需设置反馈与纯追加搜索的等预算对照，进一步比较分组拆分、合并与站址更新的贡献；接入真实机动车和步行网络、学校入口及安全站点，校准服务时间与时间价值，在多需求样本及小规模精确解上验证，并根据研究需要加入个体增时上限或公平性目标。

'''
s=s[:s.index('## 4 结论与进一步研究')]+conclusion+s[s.index('## 参考文献'):]
s=s.replace('[6] 通学公交混合接送研究代码与结果[CP/OL]. codex-research, commit 1748439c678dc1d49a7856abc39fe274fc60f459, 2026-12-07. https://github.com/sylviafeng415-droid/codex-research/tree/1748439c678dc1d49a7856abc39fe274fc60f459 .',
 '[6] 通学公交混合接送研究代码与结果[CP/OL]. codex-research，历史5元/km及统一符号版本：commit 9aa9a71735f311b235b544f9cd8eda327f49997f；2026-12-08反馈改进结果以随稿design.json代码哈希及仓库新增提交定位. https://github.com/sylviafeng415-droid/codex-research .')
appendix='''## 附录A 可复现信息与写作说明

原始StudentsFinal.csv SHA-256为588bf94568fb64f3383c6c5f35678f47087bab86657a13ff0c4ac84aea4e50d3。新结果目录为two_stage_sbrp/results/walk_radius_feedback5_178_20261208，统计目录为walk_radius_feedback5_statistics_20261208。历史5元结果不覆盖，源实例、计划及候选池的哈希在运行前后核对保持一致。新设计、分组筛选、反馈血缘、每种子搜索、全部新布局、选中逐生逐车记录与前后对比一并保存。

在仓库根目录安装two_stage_sbrp/walk_radius_requirements.txt后，恢复walk_radius_cost5_178_20261207完整归档，使用全新输出目录执行walk_radius_feedback_experiment.py；随后运行report_walk_radius_feedback.py --replay和summarize_walk_radius_results.py。完整参数及归档恢复命令见REPRODUCE.md。当前默认每布局三种子、5000次尝试、反馈两轮、每轮每档最多两个高负担组；不以修改表格标签代替重新优化。

本稿保留此前五个隔离上下文模型角色的首轮评审记录；2026-12-08新增算法、实验及相应文稿修订尚未经过新一轮独立评审，不将旧评审视为新算法验证。作者、单位、基金、利益冲突及投稿前最终审定仍需作者完成。人工智能工具参与代码修改、核对、实验执行和文本编辑；未绑定特定期刊，也不构成已满足全部投稿条件的声明。
'''
s=s[:s.index('## 附录A')]+appendix
# Renumber display equations in first-occurrence order and update all references.
numbers=[int(n) for n in re.findall(r'\\qquad \((\d+)\)',s)]
assert len(numbers)==len(set(numbers))==27
mapping={old:new for new,old in enumerate(numbers,1)}
s=re.sub(r'\\qquad \((\d+)\)',lambda m:r'\qquad ('+str(mapping[int(m.group(1))])+')',s)
s=re.sub(r'式\((\d+)\)',lambda m:'式('+str(mapping[int(m.group(1))])+')',s)
s=s.replace('100和150 m方案均比门到门基准节省3辆车','100和150 m方案均比门到门基准节省4辆车')
s=s.replace(r'$\theta_m$in',r'$\theta_{\min}$')
s=s.replace('若存在不可服务上车点，则报告实例不可行，不删去对应学生',
            '若新布局存在不可服务上车点，则跳过该布局并保留其他可行布局，不删去对应学生')
s=s.replace('将新旧搜索的完整方案及快照合并，完成去重、兼容布局映射和超限拆分后，在每种物理布局上建立公共候选池。',
            '在相同物理布局内保留历史可行方案与新搜索快照；新增反馈布局通过父方案映射和必要拆线构造热启动，再保留其搜索快照。')
for a,b in [('令S_g为',r'令$S_g$为'),('，O_g为',r'，$O_g$为'),('，n_sg为',r'，$n_{sg}$为'),
            ('，E_g(o)为',r'，$E_g(o)$为'),('令J_old为',r'令$J_{\mathrm{old}}$为'),
            ('，P_new为',r'，$P_{\mathrm{new}}$为')]:
    s=s.replace(a,b)
assert '20元' not in s and '26人时间增加' not in s
out=O/'考虑走行距离约束的通学公交混合接送优化_修订稿.md';out.write_text(s)
formulas=[m.group(1).split(r'\qquad (')[0] for m in re.finditer(r'\$\$\s*\n(.*?)\n\$\$',s,re.S)]
(O/'equations.json').write_text(json.dumps(formulas,ensure_ascii=False,indent=2)+'\n')
for name,records in [('paired_student_deltas.csv',paired),('pickup_group_deltas.csv',groups),('cost5_scenario_summary.csv',rows),('before_after_cost5.csv',comparison)]:
    with (O/'supplement'/name).open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)
receipt=dict(date='2026-12-08',source=R.name,source_sha256=hashlib.sha256((R/'summary.json').read_bytes()).hexdigest(),
    manuscript_sha256=hashlib.sha256(out.read_bytes()).hexdigest(),display_equations=len(formulas),
    tables=len(re.findall(r'^表\d+ ',s,re.M)),new_optimization=True,review='new algorithm not independently re-reviewed',
    author_authority='修正增量成本计算问题，增加候选组的送校可行性检查和排线后的站点反馈，再重新运行5元/km下的九档走行上限实验，对比修改前后的结果，并同步更新文稿和GitHub仓库。')
(O/'source_audit/feedback_revision_receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(receipt,ensure_ascii=False))
