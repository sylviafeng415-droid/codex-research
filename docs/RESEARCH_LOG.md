# 研究更新日志

## 2026-12-03：严格线路条件下的空间分布稳健性

完成30套全新学生分布（9套训练、21套验证），181种不同布局，905次正式搜索。统一门槛和三种空间分布的专属门槛均在训练中选中m1，即全部聚类；验证结果没有支持更优的固定人数混合规则。固定m3/m5作为预设对照完整保留。

全部聚类相对门到门的运营成本较低，但平均通勤更长；成团和带状时混合规则与全聚类差异很小，应结合启发式种子波动理解。每线最多3个上车站意味着178人到户至少60车，是本轮结论的重要机制，不能将差异全部归因于人数或区域密度。

本轮共同窗口为48km²，人数固定178；不能与旧147.393km²结果直接比较数值，也不估计密度临界值。

- [事前实验设计](../two_stage_sbrp/results/strict_spatial_25/EXPERIMENT_PLAN.md)
- [完整报告及图](../two_stage_sbrp/results/strict_spatial_25/空间稳健性实验报告.md)
- [验证汇总参数](../two_stage_sbrp/results/strict_spatial_25/验证汇总.csv)
- [逐样本配对比较](../two_stage_sbrp/results/strict_spatial_25/逐样本配对差异.csv)
- [完整结果恢复清单](../archives/manifest.json)

```bash
python scripts/restore_results.py --experiment strict_spatial_25
cd two_stage_sbrp
python report_strict_spatial.py
python audit_strict_spatial.py
# 新求解使用新目录：
python strict_spatial_experiment.py --output results/strict_spatial_new --workers 2
python report_strict_spatial.py --output results/strict_spatial_new
```
