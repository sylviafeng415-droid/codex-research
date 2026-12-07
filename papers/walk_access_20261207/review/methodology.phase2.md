contract_role: methodology
## Dimension Scores

### D1: methodology_rigor
score: warn
trigger: "核心流程可追踪且比较条件一致，但次要参数、计算环境或非核心不确定性说明缺漏，补充报告即可消除该缺口且不改变主要设计。"

### D2: domain_accuracy
score: not_assessed

### D3: argumentative_coherence
score: warn
trigger: "次要解释的适用范围或一处术语转换不明确，但核心前提和证据链完整，明确限定语即可修复而不改变核心结论。"

### D4: cross_disciplinary_relevance
score: not_assessed

### D5: writing_and_structure
score: not_assessed

### D6: venue_fit_and_contribution
score: not_assessed

## Review Body

本席为设施选址、集合划分与车辆路径算法的方法学模拟审稿角色，校准状态为NOT_CALIBRATED。评估对象是确定性方法实现及单实例机制展示，不把本稿解释为算法优越性或真实运营政策的验证。核心数学定义、路线计时和实现可以对应；没有发现足以使当前有限结论失效的模型或算术矛盾。两项需修正之处均可用已有材料解决，不要求新采样或更换设计。

本次独立读取稿件、Card 2、五个指定代码文件及四份指定结果文件；为检查实际调用关系，另读walk_radius_unrestricted_experiment.py、transfer_plan及two_stage.py的坐标和verify部分。未读其他席位报告。另以不导入原实验模块的标准库计算，从九档选定布局的instance.json和plan.json重建全部日程：164条线路、1602条逐生记录均通过唯一覆盖、25人容量、30分钟线路时间及个人距离上限检查；重算里程、运营费用、走行与乘车总分钟、平均及最大总出行、联合目标，与summary.json差异均小于1e-6。此核查覆盖九档最终选择，不代表重跑42次随机搜索或复现第一阶段MILP。

### S1: 可达性和站址目标具有清楚的数学对应
**Evidence Anchor**: equation: 式(2)—式(7)，对应accessible_grouping.py的group_location、enumerate_groups与partition

二维L1距离等于变换坐标差绝对值的最大值，因此各学生可达菱形在变换空间成为轴对齐方形；两个坐标极差不超过2R确为共同站址存在条件。两两距离条件在这里可以用于团枚举。线性规划的辅助变量、逐人距离上限和速度加权分钟目标与式(5)一致，集合划分也确保每生恰属一组。容量上限作用于不可拆分站点，与先接完后送校的服务假设相容。稿件明确区分子问题最优与联合问题启发式，未将MILP状态冒充整体证明。

### S2: 时间起讫和费用口径可独立重建
**Evidence Anchor**: dataset: two_stage_sbrp/results/walk_radius_cost5_178_20261207/summary.json及九档所选布局的instance.json、selected/plan.json

CostTimeProblem的前缀载客累计式计入本站学生的上客服务、后续停靠及本人学校下客服务，TimeOnlyProblem在枚举学校顺序后过滤线路时限；与稿件到站至下客完成的定义一致。独立重建确认，400m方案36.15918分钟的最长学生总出行不与29.98634分钟的最长车辆线路冲突。按100K+5D复算九档成本，并按C+0.5Σ(b+w)复算目标，全部一致。100、150、200及600m相对基准的成本降幅分别为3.54973%、7.04760%、10.62317%及45.61725%，支持正文四舍五入值。

### S3: 搜索机制与有限证据范围如实区分
**Evidence Anchor**: text: §2.3 "算子概率始终固定，未根据历史得分自适应更新"；§3.5 "三个搜索种子用于探索算法路径，不是三套独立需求样本。"

八类邻域概率、退火温度、5000次尝试、无效候选占预算及快照可能缺失的描述与实现一致。跨布局映射要求目标组成员来自同一源车辆，拆分后重新检查可行性。候选集按实际最大走行嵌套，故保存候选的最小J单调，但单项运营费用或时间不必单调。正文对单样本、固定站址、无最优性证明、无算法性能比较和无安全验证均作了实质限制，这些限制不应反过来被当作已经声称但未兑现的优越性检验。

### W1: 150m车队变化的价格解释应落实公共池对照
**Severity**: Minor
**Evidence Anchor**: text: §3.4 "这体现了里程价格降低后，在固定车辆成本与学生时间之间重新权衡的结果。"
**Confidence**: 5 — 已逐项核对历史与公共池两套价格结果

该句紧接150及200m各减少一辆车的历史对照，容易使两档的减车均被理解为降价后的选择效应。price_comparison.json显示：150m历史20元为22辆，但公共池20元已经为21辆，新5元仍为21辆；公共池两价格的里程仅由208.92887变为209.01792km，平均时间由14.36305变为14.35626分钟。因此150m的22→21不能由降价解释。200m公共池则确为21→20，里程199.97506→204.82169km。正文随后承认追加搜索混杂，核心走行权衡仍成立，所以此处属于次要解释范围的修正。建议在表8正文补列这两档公共池20元结果，将150m减车表述为候选扩充与重新选择共同产生的历史差异，并仅在相同公共池内讨论价格偏好。该对照仍只识别固定有限候选池内的选择变化，不识别无预算限制下的全局最优响应。

### W2: 从归档恢复到重运行的说明尚缺完整依赖清单与命令
**Severity**: Minor
**Evidence Anchor**: absence: 附录A重建步骤 — expected 指明前序结果依赖和可直接执行的source/output命令; checked 附录A、walk_radius_cost_sensitivity.py的main及run_layout调用
**Confidence**: 5 — 已核对命令默认值及入口实际读取的文件

附录说明恢复前序布局并运行价格脚本，但实际入口还要求前序design.json、summary.json、preflight.json、partition_receipts.json，以及各布局的instance.json、own_candidate_pool.json和selected/plan.json。只恢复物理布局不足以重建历史候选及价格对照。所列命令也未包含--output；在已恢复完成结果的默认目录运行，会因summary.json存在而主动退出。附录已提醒另设目录，因此这是可复现说明的补全问题，不是没有可用证据。请给出恢复完整前序结果的具体归档路径与命令，并提供包含--source和全新--output目录的完整调用，另列报告/统计脚本的准确文件名与命令。修复文档即可，无须覆盖现有结果或重新生成研究数据。

### 检查范围与后续验证

报告规则以本次contract的D1及D3为依据。统计报告充分性判断为MEETS（限于确定性描述性结果）：没有将搜索种子当作独立需求重复，没有显著性推断，故不要求虚构p值、功效或置信区间。费用和时间变化按既定公式进行了独立直接计算，上述计算不属于受限统计回执的四种程序。第一阶段LP/MILP没有在本次重跑，公共池也没有逐候选重新评分，不能据九档重建声称已证明其全池选优结果；42次搜索终值审计在本席范围内仅检查程序逻辑与记录声明。后续若提升为算法性能论文，才需小规模精确最优值、消融、多实例及搜索离散性检验；本稿已自限为可执行实现与单样本机制结果，不以这些未来工作单独判阻断。

criteria_binding_unavailable

## Arithmetic Receipts
no_recomputable_statistics: 已检查摘要、§1—§4和表1—表8；稿件没有报告检验统计量及p值、可由df反推N的统计检验、离散量表均值或标准差；距离和时间均值来自连续坐标及服务计时，不适用p_from_test_statistic、grim、grimmer或n_from_df。
