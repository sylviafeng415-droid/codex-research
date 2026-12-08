## 2026-12-08：增量修正、送校筛选与站点反馈

完成5元/km九档重跑及同起点同预算旧逻辑对照。修正新开线路多计走行常数；候选组在集合划分前检查送校可行性；排线后对高负担共站组执行两轮拆分、子组选址及重排线。237次搜索、51个反馈新布局、22项测试及九档独立日程核验完成。仅修正的九档优选与等预算旧逻辑相同，筛选剔除0组；500m收益也出现在旧逻辑复跑中。反馈与追加搜索预算的净贡献尚未单独识别。

- [完整前后对比报告](two_stage_sbrp/results/walk_radius_feedback5_178_20261208/算法改进前后对比报告.md)
- [九档原始对比CSV](two_stage_sbrp/results/walk_radius_feedback5_178_20261208/comparison.csv)
- [新统计汇总](two_stage_sbrp/results/walk_radius_feedback5_statistics_20261208/方案分析汇总.csv)
- [最新文稿](papers/walk_access_20261207/考虑走行距离约束的通学公交混合接送优化_修订稿.md)
- [Word](outputs/walk_access_manuscript_20261207/考虑走行距离约束的通学公交混合接送优化_修订稿.docx) / [PDF](outputs/walk_access_manuscript_20261207/考虑走行距离约束的通学公交混合接送优化_修订稿.pdf)

100m由22辆降为19辆、成本3263.44→2996.21元，但平均出行14.11→15.95分钟；150m也选中同一100m实际走行布局。文稿已据此改写摘要与结论，不能沿用100m时间基本不变的旧结论。当前稿15页、27条编号公式、15张表、1幅中文图；新算法尚未经新一轮独立同行评审。原实验和评审历史保留。

# 校车选站、混合接送与路径优化实验

本仓库保存本次研究对话中形成的算法代码、输入数据和已运行结果。包含 36 组实验及统计归档的 40,529 个原始结果文件（约 737 MB），压缩归档约 82 MB；报告、图表、汇总 CSV 和 13 份 Excel 工作簿可直接浏览。

这是基于文献思路与现有数据构建的可运行研究实现。部分空间、路网、成本及时间参数为合理假设，不能视为真实道路运行评估或论文数值结果的严格复现。

## 从哪里开始

- [5元/km重新优化结果](two_stage_sbrp/results/walk_radius_cost5_178_20261207/里程成本5元实验报告.md)：178人、25座、九档走行上限，42次新搜索，保留历史20元结果。[新Excel](outputs/walk_radius_cost5_statistics_20261207/里程成本5元_走行上限接送与运营统计.xlsx)。
- [走行上限方案统计工作簿](outputs/walk_radius_statistics_20261207/走行上限_接送与运营统计.xlsx)：九档接送人数、成本与学生出行指标，含逐生逐车明细和统计口径。[CSV汇总](two_stage_sbrp/results/walk_radius_statistics_20261207/方案分析汇总.csv)。

- [最新2026-12-07：个人走行上限，取消线路长度与站数限制](two_stage_sbrp/results/walk_radius_unrestricted_178_20261207/走行距离上限实验报告.md)：原178人、25座、保留30分钟，比较0/100/150/200/250/300/400/500/600米。[运行指标](two_stage_sbrp/results/walk_radius_unrestricted_178_20261207/运行结果汇总.csv)。

- [最新：严格约束下的空间分布稳健性](two_stage_sbrp/results/strict_spatial_25/空间稳健性实验报告.md)：30套样本、905次排线搜索、训练选门槛后验证；[指标汇总](two_stage_sbrp/results/strict_spatial_25/验证汇总.csv)。
- [仅按聚类人数选择接送方式](two_stage_sbrp/results/strict_size_only_25/仅人数门槛实验报告.md)：25 座车，线路≤10 km、≤30 min、最多3个上车站点；学校访问另列。
- [两阶段算法与后续实验说明](two_stage_sbrp/README.md)
- [Li & Chow 混乘算法复现](mixedride_reproduction/README.md) / [复现报告](mixedride_reproduction/复现报告.md)
- [全部实验索引](docs/EXPERIMENTS.md) / [数据来源与假设](docs/PROVENANCE.md)
- [Excel 结果工作簿](outputs/) / [完整结果归档清单](archives/manifest.json)

## 安装与运行

在仓库根目录创建虚拟环境，Python 建议使用 3.11 或更新版本。以下命令不依赖 ArcGIS 或 Gurobi。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r two_stage_sbrp/requirements.txt
cd two_stage_sbrp
python -m unittest discover -p 'test*.py'
python two_stage.py --student-mode all-general --capacity 25 --iterations 10 --seeds 0 --output results/new_demo
cd ..
```

混乘 OR-Tools 模型另需安装依赖：

```bash
python -m pip install -r mixedride_reproduction/requirements-lock.txt
cd mixedride_reproduction
python -m unittest -v test_reproduction
python solve.py --scenario Mixed --seconds 10 --output results/new_demo
cd ..
```

依赖版本来自本地实验环境的记录。运行新实验请指定新的输出目录，避免改写历史结果。工作簿生成脚本另需 Node.js 和 `@oai/artifact-tool`（原 Codex 运行环境提供）；Python 算法不依赖该工具，仓库已包含生成好的 XLSX。

## 恢复与校验历史结果

为避免把数万个逐次搜索文件铺入 Git，完整结果按实验存放为 `.tar.xz`。较大的归档分为 `.part001` 等分片，恢复脚本会自动合并并验证，无需手动处理。根目录中的摘要文件可直接阅读；需要逐条线路 JSON、学生分配、逐站时刻或重建报告时先恢复对应实验。

```bash
python scripts/restore_results.py --list
python scripts/restore_results.py --experiment strict_size_only_25
python scripts/restore_results.py --all --verify-only
# 恢复全部约 660 MB 原始结果：
python scripts/restore_results.py --all
```

脚本检查归档及每个成员的 SHA-256，不覆盖内容不同的本地文件；可用 `--destination /另一个目录` 指定恢复位置。历史记录中的本机路径按原样保留用于追溯，不应作为其他电脑的输入路径；重新求解使用代码默认相对路径和新的 `--output`。有设计一致性校验的旧实验不应直接沿用原目录继续断点运行。

## 当前研究边界

现有结果反映给定样本、参数和启发式预算下的可行解，未证明全局最优。区域平均密度、局部簇人数、空间分布、步行惩罚及线路硬约束均可能改变服务方式的比较结果；本仓库不主张存在普适人数临界值。

最新版“仅人数规则”取消按平均走行距离选择站点的门槛，但沿用之前的固定候选簇，步行时间仍计入目标；这不等于完全无走行约束地重新聚类。详细指标与限制以各实验报告为准。

上游数据和代码来源：[BUILTNYU/ShoolBusRouting_MixedRide](https://github.com/BUILTNYU/ShoolBusRouting_MixedRide)。未收录用户提供的论文 PDF，未对上游材料另行声明开源许可。

## 后续更新

本对话后续新增的研究实验同步维护代码、输入、完整归档、图表与报告，历史结果按实验目录保留。最新更新记录见[研究日志](docs/RESEARCH_LOG.md)。

## 最新走行距离实验的运行

建议在独立Python虚拟环境安装two_stage_sbrp/walk_radius_requirements.txt；本轮SciPy为1.16.3，未改变其他实验的依赖文件。恢复历史结果后可直接查看报告；重新求解另设输出目录：

~~~bash
python scripts/restore_results.py --experiment walk_radius_unrestricted_178_20261207
cd two_stage_sbrp
python report_walk_radius_unrestricted.py
python walk_radius_unrestricted_experiment.py --output results/walk_radius_new --workers 2
python report_walk_radius_unrestricted.py --output results/walk_radius_new --replay
~~~

个人走行上限是硬约束；100/150/200米为研究场景，未核验实际道路安全、过街或合法停靠条件。保留此前更严格距离方案，选出的实际最大走行可以小于允许上限。





## 2026-12-07：走行约束混合接送研究文稿

- [修订稿正文](papers/walk_access_20261207/考虑走行距离约束的通学公交混合接送优化_修订稿.md)
- [可编辑Word](outputs/walk_access_manuscript_20261207/考虑走行距离约束的通学公交混合接送优化_修订稿.docx)
- [PDF](outputs/walk_access_manuscript_20261207/考虑走行距离约束的通学公交混合接送优化_修订稿.pdf)
- [评审信](papers/walk_access_20261207/review/作者评审信.md)、[逐项修订记录](papers/walk_access_20261207/review/修订落实记录.md)、[复现命令](papers/walk_access_20261207/REPRODUCE.md)

最新5元/km实验的方法及结果文稿，25条编号公式、13张表、1图、14页；符号表和正文数学式采用原生可编辑公式。五个分离上下文的模型角色先承诺再评阅，首轮大修；据其意见补充最近研究比较与逐生负担。当前稿按作者要求仅展示5元/km结果，图1全部标注为中文；费用对照已从当前稿删除，历史实验保留。不是外部人类评审或正式复审接受，不宣称特定期刊投稿就绪。

当前文稿按作者确认的普通英文字母统一集合H、Bₕ、Rₕ及参数和变量，符号说明分为集合、参数、决策变量、计算量四批；仅报告5元/km结果，主结果数值未改变。
