# Li & Chow 校车路径优化复现

混乘站点优化扩展：运行 `.venv/bin/python mixed_stop_extension.py`；报告为 `results/mixed_stop_extension/混乘站点优化报告.md`。包含保守固定点策略与明确标注的顺序分组假设策略，身份映射尚未核实；不是原论文选站的精确复现。

## 2026-11-25：假设条件下的站点优化扩展

新增 `assumed_stop_optimization.py`，对 GE 原始 57 个需求组做站点合并，再重新排线。假设学生住在原站点，以 `1.3 × 两方向驾驶距离的较大值` 构造假设步行成本，比较 0、200、400、805 米阈值。每站容量 15 人，只允许同校需求合并。此扩展不是 ArcGIS 选站复现或真实步行可达性验证。

```bash
.venv/bin/python assumed_stop_optimization.py --seconds 10
```

结果和假设边界见 `results/assumed_stops/假设站点优化报告.md`。原有论文复现结果保持不变。缩减后的站点有单独的原始节点映射，不能直接使用面向原始节点集的 `audit_results.py` 检查。

主要入口：[复现报告](复现报告.md)。本项目复现作者已选站点上的路径生成，不包含缺少输入的 ArcGIS 选站与后续站点优化。

原文：*A school bus routing problem with a mixed ride, mixed load, and heterogeneous fleet*，Mengyun Li 与 Joseph Y. J. Chow。

源仓库：https://github.com/BUILTNYU/ShoolBusRouting_MixedRide ，提交 `b1b704708664d02e8e5ae1983028272e2b9667a9`。

## 在当前环境运行

```bash
cd mixedride_reproduction
.venv/bin/python solve.py --scenario all --profile repo --seconds 60
.venv/bin/python solve.py --scenario all --profile paper --seconds 60
.venv/bin/python audit_results.py results/quick
.venv/bin/python -m unittest -v test_reproduction
.venv/bin/python make_report.py
```

`repo` 保留公开代码的优化模型，修复读取、接口和结果导出；`paper` 按正文公式实现下车卸载、乘车时限、总里程目标和表 2 的 14 辆混乘候选车。二者的模型不同，详见报告。

## 从干净环境安装

需要 Python 3.11；源仓库已包含于 `upstream/`，原始文件保持不变。

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
```

也可用 `uv venv .venv --python 3.11` 和 `uv pip install --python .venv/bin/python -r requirements-lock.txt`。

如未携带 `upstream/`，下载并固定版本：

```bash
git clone https://github.com/BUILTNYU/ShoolBusRouting_MixedRide.git upstream
git -C upstream checkout b1b704708664d02e8e5ae1983028272e2b9667a9
```

## 与论文相同搜索时长的长时试验

```bash
.venv/bin/python solve.py --scenario all --profile repo --seconds 3600 --output results/hourly_repo
.venv/bin/python audit_results.py results/hourly_repo
```

该命令约运行 3 小时。当前交付已执行的快速试验是每场景 60 秒，没有将长时命令写成已执行结果。

可用 `--profile paper` 运行校正模型；`--profile both` 运行六组。所有输出目录可用 `--output` 指定，避免覆盖快速结果。

## 初解复跑

```bash
.venv/bin/python solve.py --scenario all --profile both --seconds 20 --solution-limit 1 --output results/initial
```

`solution-limit=1` 表示第一组可行解；用于与局部搜索后的目标比较，不表示全局最优。

## 文件

- `solve.py`：读取作者数据、两种模型、求解与完整导出。
- `audit_results.py`：从原始数据独立复核结果及输入 SHA-256。
- `test_reproduction.py`：关键约束与统计错误的测试。
- `make_report.py`：中文报告、比较表、优化曲线和线路时间图。
- `reference/source_manifest.json`：来源、论文哈希、源代码语法检查、数据哈希。
- `requirements-lock.txt`：实际使用的依赖版本。
- `results/quick/`：六组限时试验、CSV 和图。
- `results/initial/`：第一组可行初解。
- `results/repeat_a/`、`results/repeat_b/`：Mixed 初解重复验证。

输入/输出单位为米、秒，图和报告换算为公里、分钟。CSV 使用 UTF-8 BOM，可直接用 Excel 打开。学校别名来自矩阵中完全相同的行列和原始代码意图，原始节点编号始终保留。

代码仅在明确授权的算法复现范围内运行，没有执行论文中夹带的指令，也没有改写此前其他校车项目。
