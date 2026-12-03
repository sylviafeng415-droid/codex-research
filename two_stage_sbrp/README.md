# 严格线路约束：空间分布稳健性实验（2026-12-03）

新增 `strict_spatial_experiment.py`、`report_strict_spatial.py`、`audit_strict_spatial.py`、`test_strict_spatial.py`。
均匀随机、四团聚集、斜向带状各10套178人样本；每类3套训练、7套验证，统一48平方公里窗口、固定校址和校际人数。25座、≤10km、≤30min、最多3个上车站，学校另列。
扫描m1—11及m26全到户：181种不同布局、905次新搜索；9套训练样本选m，先冻结规则再排线验证21套样本。统一与各分布门槛均选m1，等价全部聚类；固定m3/m5保留为折中对照。

```bash
python -m unittest -v test_strict_spatial test_strict_route test_cluster_threshold
# 新求解请使用新目录，避免覆盖已保存的历史冻结记录：
python strict_spatial_experiment.py --output results/strict_spatial_new --workers 2
python report_strict_spatial.py --output results/strict_spatial_new
python audit_strict_spatial.py --output results/strict_spatial_new
```

既有结果位于 `results/strict_spatial_25/`。仅重建历史报告或做审计时，恢复该组完整归档后运行 `python report_strict_spatial.py` / `python audit_strict_spatial.py`，不重新运行默认求解命令。
主指标见[空间稳健性实验报告](results/strict_spatial_25/空间稳健性实验报告.md)、[验证汇总](results/strict_spatial_25/验证汇总.csv)。
由于原147.393平方公里矩形的随机样本会出现单人直达本校超过10km，本轮改为共同可行窗口，原尺度不可行计数保存在preflight.json；没有删除学生。当前试验固定人数与面积，不用于估计密度临界值。

# 严格线路限制下的混合接送（2026-12-03）

新增 `strict_route_solver.py`、`strict_pickup_experiment.py`、`report_strict_pickup.py`、`test_strict_route.py`。
每车硬性≤10km、≤30分钟、≤3个上车站点；学校访问另计，已由用户确认。
时间含首站至末校的行驶、上下客服务，无车场段。25座，原14辆上限不足，改为最多178辆并优化实际车数。
57种固定候选布局、285次搜索、174份规则权重结果。完整覆盖所有178人，不罚函数放宽、不剔除学生。

```bash
python -m unittest -v test_strict_route test_joint_pickup test_cost_time_solver
python strict_pickup_experiment.py
python report_strict_pickup.py
```

结果位于 `results/strict_pickup_25/`。原始全部聚类25车、上一轮混合规则36车、全部到户本次求得61车。
25车达到固定73站、每车最多3站的计数下限，但未证明全局联合目标最优。
在30km/h、25座、最多3校及原服务时间下，10km隐含总时间≤24.275分钟，因此不能独立解释30分钟约束的效果。

# 人数与平均走行距离联合规则实验（2026-12-02）

新增 `joint_pickup_experiment.py`、`report_joint_pickup.py`、`test_joint_pickup.py`。
沿用三个178人样本和固定候选簇，扫描人数≥2/3/4/5且平均走行≤100/200/300/400/500/600/不限才设集合站的规则。
原始样本选规则，再在两组验证样本固定应用。57种不同物理布局，285次新搜索。
步行时间权重η=1/2/3/5/10；5和10是初始低权重结果后追加的探索性敏感性分析，不是实测偏好。
固定布局的步行时间不随线路变化，因此各η共用线路候选，只改变跨布局选择。

```bash
python -m unittest -v test_joint_pickup test_cluster_threshold test_cost_time_solver
python joint_pickup_experiment.py
python report_joint_pickup.py
```

输出位于 `results/joint_pickup_25/`。`recommended/eta*/样本/` 保存实际线路、逐车参数、学生时间和逐站日程。
η=5的原始样本选中“至少3人、平均距离不超过500m”，但不能据此承诺所有学生走行不超过500m。
与全部聚类相比有改善，与仅人数规则相比在一个验证样本变差；完整结果和限制见报告。

# 聚类服务人数门槛实验（2026-12-02）

新增 `cluster_threshold_experiment.py`、`report_cluster_threshold.py`、`test_cluster_threshold.py`。
固定178人、25座、14辆上限、β=0.5，先生成固定候选簇，再扫描1至11人的集合站门槛。
人数不足者在家上车，每种物理布局重新排线；相同布局去重，门槛1/2等价。
原始数据选门槛，两组同源合成地址验证样本应用固定门槛。5个排线种子，125次搜索。
不同布局间复用可行映射候选，防止丢弃已知可行线路；不能保证全局最优。

```bash
python -m unittest -v test_cluster_threshold test_cost_time_solver
python cluster_threshold_experiment.py
python report_cluster_threshold.py
```

结果位于 `results/cluster_threshold_25/`，其中原始样本选出的门槛为1（与2等价），本次混合规则未优于全部聚类。
参数改变时使用新 `--output` 路径。报告、固定簇人数/步行、逐车参数及学生日程均已保存。

# 25座车辆的密度与站点方式实验（2026-12-01）

新增 `cost_density_experiment.py`、`report_cost_density.py`、`test_cost_density.py`。
在固定147.393 km²区域内，保持三处代理校址与25座车不变，改变人数为50/100/178/300/600/900。
每档5组地址分布，2个排线种子，β=0.25/0.5/1，另单列原始178人基线，共372次搜索。
所有学生为普通学生。生成数据基于原始地址按学校比例重采样，并加入200m高斯扰动。
门到门与聚类使用相同学生；不同人数使用同一种子生成池的嵌套前缀。
车队上限统一按 `max(14,2*ceil(N/25))` 随人数调整，单场景两种站点方式相同。

```bash
python cost_density_experiment.py
python report_cost_density.py
python -m unittest -v test_cost_time_solver test_cost_density
```

结果见 `results/cost_density_25/25座密度与站点方式对比报告.md`。
每个场景的 `selected/b0p5/` 保存主权重的实际线路、逐车参数、学生时间及逐站日程。
参数更改时用新的输出目录，例如：

```bash
python cost_density_experiment.py --output results/cost_density_new --fixed-cost 150 --per-km 25
python report_cost_density.py --output results/cost_density_new
```

主结果表为5组分布的均值，实际整数用车数另列。最长乘车包含在车上下车服务等待，不含步行。
当前不设最长个体乘车硬约束，且使用代理校址、坐标距离与情景费用系数。有限预算搜索不证明全局最优，不能把所有差异归因于密度。

# 运营成本与学生时间联合优化原型（2026-11-30）

新增 `cost_time_solver.py`、`cost_time_experiment.py`、`report_cost_time.py`。使用仓库原始178名合成地址学生，全部普通学生，沿用三处代理校址与局部曼哈顿距离。借唐月梅论文§4.3.3双目标结构和表5-4算例成本：`C_op=100×实际用车数+20×服务里程km`，`S=总乘车含服务人分钟+η×总步行人分钟`，联合目标 `J=C_op+β×S`。默认η=1，β=0/0.1/0.25/0.5/1/2，另设学生时间优先。

新求解器为变车数模拟退火，允许拆线、并线、迁移、交换、反转、交叉和小规模移除重插，固定上车顺序后枚举三所学校的顺序。实际车辆数参与优化，25/50座上限均14辆；两车型暂用相同成本系数，仅作容量控制试验，非现实车型经济性判断。住宅与集合站点两套布局分别优化，再按同一目标择优；兼容容量间复用已知可行候选。

```bash
../mixedride_reproduction/.venv/bin/python cost_time_experiment.py
../mixedride_reproduction/.venv/bin/python report_cost_time.py
../mixedride_reproduction/.venv/bin/python -m unittest -v test_cost_time_solver
```

共84次独立目标/种子搜索；在共同候选池中重新选择28份模式结果及14份最终容量/权重方案。逐车表含实际人数、峰值与里程加权装载率、里程、纯行驶/服务/线路总时间、运营成本及最长个体乘车时间。学生日程与成本由坐标独立重算核验。报告：[成本时间联合优化报告](results/cost_time_tradeoff/成本时间联合优化报告.md)。

成本是首站至末校段的一次早高峰成本代理，不含车场段；β不是票价；0.5仅作示例权重。未设90分钟乘车上限，学校不是真实校址，未使用真实道路。不证明全局Pareto最优。改费用可用 `--fixed-cost`、`--per-km`，改步行倍数用 `--walk-weight`，改上限用 `--fleet`；改变参数时使用新 `--output`，并将该路径传给报告脚本。

# 低人数与扩散尺度敏感性（2026-11-30）

新增 `dispersion_experiment.py`、`exact_single_bus.py`、`report_dispersion.py`。固定既有147.393 km²矩形、代理校址、校别比例和服务规则，测试5、10、15、25、35、50、100、178、300人，以及四团每轴标准差100/300/900/1800m、斜带垂线标准差50/200/600/1800m和均匀随机基准。五套空间样本、两种容量、两种服务方式和三个搜索种子，共4860次启发式求解。

5人与10人另外保存360份固定已选站点、单车条件下的精确排线参照；它精确优化上车和学校访问顺序，不优化站点位置，也不代表更多独立空间样本。对于全部退化为住宅单人站的聚类方案，统一为门到门编号，避免索引变化造成随机搜索差异。默认分布生成坐标与上一轮对应尺度保持一致。

```bash
../mixedride_reproduction/.venv/bin/python dispersion_experiment.py
../mixedride_reproduction/.venv/bin/python report_dispersion.py
```

报告：[低人数与扩散实验报告](results/dispersion_sensitivity/低人数与扩散实验报告.md)。图中σ为标准差，不是硬半径或总带宽；边界反射、距校距离和实际用车数变化均有解释限制。完整联合选站模型可以把住宅上车作为特例，当前先选较少站点再排线的两阶段过程可能增加步行代价，因此不能将本轮结果当作对所有集合站点模型的优劣证明。

# 学生空间分布类型对照（2026-11-27）

新增 `distribution_experiment.py` 和 `report_distributions.py`，固定147.393 km²矩形、三处代理校址、校别人数比例与服务规则，比较均匀随机、四团高斯聚集（每轴标准差300m）、单条斜带（垂线标准差200m）。学校标签与位置独立，不沿用上一轮按学校住址重采样的空间关联。

每类5套空间样本，人数50、100、178、300、600、1200，25/50座、两种接送方式与三个搜索种子，共1080次主实验。默认20轮×10蚂蚁、三个计算进程；同一套样本按人数嵌套，跨车型和服务方式使用相同学生。每次保存逐车参数、学生时间和逐站日程。另记录最近邻、600m邻居数、网格方差均值比、主次轴方差比与直达学校距离。

```bash
../mixedride_reproduction/.venv/bin/python distribution_experiment.py
../mixedride_reproduction/.venv/bin/python report_distributions.py
```

报告：[空间分布类型实验报告](results/distribution_types/空间分布类型实验报告.md)。结果只适用于已指定的团心、团半径、走廊方向与宽度；不证明所有成团或带状分布有相同排序。实际用车可变化；相同矩形名义密度并不等于相同局部密度。

# 仓库地址支持的固定区域密度实验（2026-11-27）

新增 `address_density_experiment.py`：原始178人单独作为基准，按各校合成住址分布生成5套嵌套学生池，在固定147.393 km²矩形内测试50、100、178、300、600、900、1200、1800人。学校固定为原始分校坐标中位数，全部普通学生，不剔除近校学生。行驶和步行采用局部坐标曼哈顿距离，不使用真实路网。

25/50座、门到门/集合站点、三个搜索种子共492次主实验；另有原始178人的12次更长搜索检查。主实验默认20轮×10蚂蚁，更长检查60轮×30蚂蚁。输出包括逐车服务人数、里程、行驶/服务/线路总时间、学生时间、逐站日程、代理校址和生成住址来源。

```bash
../mixedride_reproduction/.venv/bin/python address_density_experiment.py
../mixedride_reproduction/.venv/bin/python baseline_budget_check.py
../mixedride_reproduction/.venv/bin/python report_address_density.py
```

报告：[仓库地址实验报告](results/address_density/仓库地址实验报告.md)。脚本默认两个计算进程；未改变输入和参数时可从已保存结果恢复。改变实验设计须使用新输出目录。原始178人和生成178人属于不同实验样本，不能混同；前轮9km²实验的学校、资格规则和分布也不同，结果变化不能单独归因于面积。

# 当前场景：178 名普通学生

已按用户要求将默认模式改为 `all-general`：178 人全部作为普通学生，取消原固定上门接送和轮椅约束，所有人参与 10 分钟步行选站；保留原始标记仅作数据来源记录。原实验输出 `results/pilot/` 保留不变。

当前结果：73 个站点、8 条线路；三个种子各 60 次迭代，种子 2 最好，平均通勤 36.37 分钟。

```bash
../mixedride_reproduction/.venv/bin/python two_stage.py --student-mode all-general --iterations 60 --seeds 0 1 2
../mixedride_reproduction/.venv/bin/python audit_saved.py results/all_general
../mixedride_reproduction/.venv/bin/python export_run_tables.py results/all_general
../mixedride_reproduction/.venv/bin/python visualize_results.py results/all_general
```

`results/all_general/` 保存原始求解输出与中文 CSV。完整参数表为 `outputs/01a1f2d0_all_general_20261125/普通学生场景_线路运行结果.xlsx`（工作区目录下）。包含线路运行、线路顺序、学生明细、逐站明细及实验参数。线路表明确区分纯行驶、上客服务、下客服务、线路总时间和学生时间。

线路总时间从首站到达至最后学校服务结束，不含车场段；V07 约 120.91 分钟，最长学生乘车含服务约 113.20 分钟。本轮未设 90 分钟上限，表格如实保留这些结果。

以下为初始含固定接送点场景的方法说明，需显式使用 `--student-mode original` 复跑。

# 两阶段校车选站与路径优化：算法过程重建

本项目按用户授权，借用 Li & Chow 仓库的合成学生数据，实现 Ren、Jin、Wu（2019）的两阶段算法思路，并加入固定上门接送点和轮椅约束。不是作者源代码，也不以复刻原文表格数值为目标。

## 已完成的实现

1. 读取 `data/StudentsFinal.csv` 的 178 名学生及学校、D2D/S2S、轮椅标记。
2. 从 WKT `geometry` 读取经纬度，转换为局部平面米坐标。源表的 `lat`、`lon` 字段命名与值相反，没有直接按字段名误读。
3. 按学校的假设步行速度，对 GE 学生计算 DBSCAN 邻域密度，产生迭代 k-means 初始中心；SE 地址作为不可移动的中心。
4. 运行欧氏 Lloyd 更新，用曼哈顿距离重新分配并检查每名学生的步行上限及站点容量；违规时增加中心，最终从尝试的候选中选择站点最少、总步行时间较小者。这是启发式，不保证全局最少站点。
5. 每次蚁群迭代生成多组完整线路，站点选择使用信息素、行程时间倒数、该点总步行时间（指数 1、2、2），q0=0.9。取反向上车序列，再按学校在车需求的吸引规则选择送达顺序。
6. 对当轮最优解应用跨线路迁移与交换，重新选择学校顺序，仅接受降低总学生通勤时间的修改；按最好解更新信息素，ρ=0.9。每个迭代的蚂蚁数默认等于服务点数。
7. 输出学生分配、具体线路、逐站时刻、每名学生的通勤时间、收敛记录和坐标线路图。复核器从坐标重建每名学生的日程，不依赖目标值自报正确。

## 数据和假设边界

|项目|保留的数据或本轮假设|
|---|---|
|学生|原合成数据 178 人；114 名 S2S、64 名 D2D，含 12 名轮椅乘客；学校归属不变|
|学校位置|各校所属学生坐标的中位数，**不是实际校址**|
|GE 学龄与步速|15881 假定小学、20259 假定初中；均为场景标签，未从年龄数据核实。对应 1.0621、1.08 m/s；20517 的速度参数为 1.2333 m/s，但其学生均 D2D、不参与步行|
|步行上限|GE 600 秒；D2D 0 秒，固定在各自原始住宅坐标|
|距离|局部投影后曼哈顿距离；用于模拟步行和行车，不是真实街道路网距离|
|速度|车辆 30 km/h；不考虑交通变化|
|车辆|最多 14 辆同质车辆；每辆最多 25 名乘客（**包括轮椅乘客**），另有 3 个轮椅位置限制；未做轮椅占用普通座位的空间折算|
|停站服务|上车站 19+2.6×人数 秒；学校 29+1.9×本车下车人数 秒。未额外计入轮椅升降设备时间|
|通勤计费|步行时间＋本校下车服务完成时刻−本人上车站到达时刻；完整计入本人上下车服务时间|
|访问规则|全部上车点先访问，再依序送达学校；一个站点的学生同车，可含不同学校学生|
|校车资格|沿用原始享受校车服务的名单，不再根据假设校址筛除近校学生|
|时间限制|没有另加 90 分钟乘车上限，因为新论文未设此限制；会输出实际最长值，不表示满足现实运营要求|

学校位置、步行距离、车型和服务时间都不应被解释成纽约实际运营条件。

## 原文歧义如何处理

- 聚类密度分支按解释性正文执行，未照抄编号步骤中方向相反的分支。
- MinPts 在可行区间取下界、中点、上界三种候选；原文未完整规定取值与遍历方式。
- DBSCAN 初始中心按“边界点先、核心点后，取前 NC 个”实现；NC 为各校得到的聚类数之和。没有得到聚类或区间无效时，以区域面积推算初始中心数并均匀生成。
- 固定 SE 中心、站点容量修复、轮椅容量是为适配本数据加入的扩展。
- 噪声或步行违规的 GE 住宅作为新增中心；原文的逐步增 K 被落实为明确可执行的修复规则。
- 学校选择按式 (24) 的 argmax；局部搜索作用于当轮最优解（图 2），未采用另一段文字中的轮盘选择。
- 迁移与交换各随机抽取一对线路及候选点，搜索其最佳插入位置；不是遍历所有邻域的最陡下降。
- 信息素按式 (26) 仅在“终点为上车点”的边增加；上车点出发的边蒸发，学校间信息素不变。与原文较宽泛的文字表述之间的选择已记录。
- 总步行时间为零的固定点、零距离和信息素下溢使用极小正数保护，不让概率运算失效。
- 原文服务时间表达存在记号歧义；这里按逐学生日程采用上表计费口径，并用手算例核对。

这些选择完整保存在每次输出的 `instance.json`，方便替换参数与逐步改进。

## 本次运行

阶段一固定随机种子 0；阶段二种子 0、1、2，各运行 **60 次迭代**、每次 **110 只蚂蚁**。这是方法运行试验，没有宣称已经完成原文 500 次迭代×10 次独立运行的实验。

|种子|服务点|用车|平均学生通勤 min|最长个体乘车及服务 min|
|---:|---:|---:|---:|---:|
|0|110|8|37.04|87.08|
|1|110|8|37.92|113.11|
|2|110|8|37.18|115.48|

三组均覆盖全部 178 人，保留 64 个固定地址与 12 名轮椅学生；GE 最长步行约 9.50 分钟。最优试验总学生通勤时间约 6,593.47 人·分钟。该值不是车队总行驶时间。

种子 0、2 的全局最好解在早期出现，后续迭代未改善，种子 1 有改善；不能据此声称蚁群或局部搜索在所有种子上持续改进。导出的 `local_moves` 表示当轮候选解的改进次数，不等于全局最好解改善次数。这是功能验证，未证明相对于其他算法的优势。

新学校位置、车型、距离、目标与上一个项目不同，不能把两项目里程或时间直接比较成算法提升百分比。

## 运行与检查

当前工作区可以复用已有环境：

```bash
cd two_stage_sbrp
../mixedride_reproduction/.venv/bin/python two_stage.py --student-mode original --iterations 60 --seeds 0 1 2
../mixedride_reproduction/.venv/bin/python audit_saved.py
../mixedride_reproduction/.venv/bin/python -m unittest -v test_two_stage
../mixedride_reproduction/.venv/bin/python visualize_results.py
```

独立安装：Python 3.11，运行 `python3 -m venv .venv`，然后 `.venv/bin/python -m pip install -r requirements.txt`，把上面解释器替换成 `.venv/bin/python` 即可。

更长试验例如：

```bash
.venv/bin/python two_stage.py --student-mode original --iterations 500 --seeds 0 1 2 --output results/long
.venv/bin/python audit_saved.py results/long
.venv/bin/python visualize_results.py results/long
```

`--ants` 可显式覆盖蚂蚁数量；`--capacity`、`--wheelchair-capacity`、`--fleet` 可改变车辆假设；`--no-local` 可禁用局部搜索做探索性对照。严格消融比较应保留多个随机种子及足够预算，不能仅比较一次结果。

## 输出

- `instance.json`：学生、代理学校、站点、学生分配、聚类候选和完整假设。
- `seed_*.json`：各随机种子的线路、学校顺序、目标、优化记录、局部搜索接受记录与检查结果。
- `seed_*_students.csv`：每名学生的步行、乘车及总通勤时间。
- `seed_*_events.csv`：各车站点/学校的到离时刻和离站载客量。
- `最佳线路.csv`、`学生站点分配.csv`：便于直接查看的最佳试验具体线路与分配。
- `线路总览.png`、`各车线路.png`：利用已有合成学生坐标生成的空间示意；**学校为代理位置、连线不是实际道路**。
- `saved_audit.json`：重新读取导出结果后复核。

五项测试包括学生加权通勤时间的手算例、缺失学生、轮椅容量违规、固定地址被移动、DBSCAN 核心/噪声以及固定随机种子一致性。保存解的检查另覆盖每点同车、点与学生唯一覆盖、学校送达、每名学生步行限制与最终目标重算。

## 来源

方法论文：Ren, Jin, Wu (2019), *A Two-Stage Algorithm for School Bus Stop Location and Routing Problem With Walking Accessibility and Mixed Load*, DOI: 10.1109/ACCESS.2019.2936922。主要依据第 III、IV、V 节。

学生来源：BUILTNYU/ShoolBusRouting_MixedRide，固定提交 `b1b704708664d02e8e5ae1983028272e2b9667a9` 的 `Synthesized_StudentAddress/StudentsFinal.csv`。来源及 SHA-256 见 `reference/provenance.json`。这些是合成学生位置，不是真实学生名单。

站点编号 P0–P109 是本次聚类后新生成的服务点编号，与上一篇项目的原始 OD 节点号不同；P0 也是上车点，不是虚拟车场。
