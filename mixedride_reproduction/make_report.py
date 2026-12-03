"""Generate benchmark tables, route timelines, convergence curves and Chinese report."""
import argparse
import json
import os
from pathlib import Path
from solve import ROOT, write_csv

os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".mplconfig"))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "results/quick")
    args=parser.parse_args()
    folder=args.results
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    result={}
    rows=[]
    for profile in ["repo","paper"]:
        for scenario in ["GE","SE","Mixed"]:
            x=json.loads((folder/f"{profile}_{scenario}.json").read_text())
            if not x.get("audit",{}).get("passed"):
                raise ValueError("All six scenarios must pass audit before reporting")
            result[profile,scenario]=x
            a=x["audit"]
            initial=json.loads((ROOT/f"results/initial/{profile}_{scenario}.json").read_text())
            rows.append(dict(profile=profile,scenario=scenario,vehicles=a["used_vehicles"],
                             requests=a["requests_checked"],students=a["students_checked"],
                             distance_m=a["total_distance_m"],duration_min=a["total_duration_s"]/60,
                             max_ride_min=a["maximum_ride_time_s"]/60,objective=x["objective"],
                             initial_distance_m=initial["audit"]["total_distance_m"],
                             initial_objective=initial["objective"],
                             objective_reduction_pct=100*(1-x["objective"]/initial["objective"]),
                             audit_passed=True))
    write_csv(folder/"comparison.csv",rows)
    limits={x["search_limit_s"] for x in result.values()}
    if len(limits)!=1:
        raise ValueError("Report comparison requires an equal time budget per scenario")
    limit=next(iter(limits))
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False})
    fig, axes=plt.subplots(1,2,figsize=(11,4.6),layout="constrained")
    labels=["Paper Table 4","Reproduced repo","Paper-aligned model"]
    for axis, field, scale, title in [(axes[0],"total_distance_m",1000,"Fleet distance (km)"),(axes[1],"total_duration_s",60,"Fleet travel time (min)")]:
        separate=[250987/1000 if scale==1000 else 854.55]
        mixed=[215036/1000 if scale==1000 else 765.18]
        for profile in ["repo","paper"]:
            separate.append(sum(result[profile,s]["audit"][field] for s in ["GE","SE"])/scale)
            mixed.append(result[profile,"Mixed"]["audit"][field]/scale)
        for pos,values,color,label in [(-.18,separate,"#7183a0","Separate (GE + SE)"),(.18,mixed,"#109c89","Mixed")]:
            bars=axis.bar([i+pos for i in range(3)],values,width=.34,color=color,label=label)
            axis.bar_label(bars,fmt="%.1f",padding=3,fontsize=9)
        axis.set_xticks(range(3),labels,rotation=12)
        axis.set_ylabel(title)
        axis.set_ylim(0,max(separate+mixed)*1.22)
        axis.grid(axis="y",alpha=.2)
    axes[0].legend(loc="upper left",fontsize=8)
    fig.suptitle(f"Published results vs. routing reproduction\nReproduction: {limit:g} s/scenario; paper: 3600 s/scenario; models differ",fontsize=12)
    fig.savefig(folder/"comparison.png",dpi=180)
    plt.close(fig)
    fig,axes=plt.subplots(2,3,figsize=(12,6.3),layout="constrained")
    for (profile,scenario),x in result.items():
        axis=axes[["repo","paper"].index(profile),["GE","SE","Mixed"].index(scenario)]
        h=x["history"]
        axis.step([e["seconds"] for e in h]+[x["elapsed_s"]], [e["objective"]/h[0]["objective"] for e in h]+[x["objective"]/h[0]["objective"]],where="post",color="#109c89")
        axis.set_title(f"{profile} / {scenario}")
        axis.set_xlabel("Search time (s)")
        axis.set_ylabel("Best objective / initial")
        axis.grid(alpha=.2)
    fig.suptitle("Incumbent optimization history (objectives differ by model)")
    fig.savefig(folder/"optimization_history.png",dpi=180)
    plt.close(fig)
    for profile in ["repo","paper"]:
        x=result[profile,"Mixed"]
        routes=[r for r in x["routes"] if len(r["nodes"])>2]
        fig,axis=plt.subplots(figsize=(13,max(5,len(routes)*.45)),layout="constrained")
        for idx,r in enumerate(routes):
            events=r["events"]
            times=[e["arrival_s"]/60 for e in events]
            axis.plot(times,[idx]*len(times),color="#acb9c9",lw=2,zorder=1)
            for kind,color,marker in [("pickup","#109c89","o"),("delivery","#da6e3e","s")]:
                ee=[e for e in events if e["event"]==kind]
                axis.scatter([e["arrival_s"]/60 for e in ee],[idx]*len(ee),c=color,marker=marker,s=20,label=kind if idx==0 else None,zorder=2)
            last_school=None
            for e in events:
                if e["event"]=="delivery" and e["school"]!=last_school:
                    axis.annotate(e["school"],(e["arrival_s"]/60,idx),xytext=(0,7),textcoords="offset points",fontsize=7,ha="center")
                    last_school=e["school"]
        axis.set_yticks(range(len(routes)),[f"V{r['vehicle']:02d}: {r['distance_m']/1000:.1f} km / {r['boarded_regular']}+{r['boarded_wheelchair']} riders" for r in routes])
        axis.set_xlabel("Elapsed route time (min); no waiting or service time")
        axis.set_title(f"Mixed ride routing: {profile} model\nMarkers show ordered service events, not geographic road geometry")
        axis.legend(loc="lower right")
        axis.grid(axis="x",alpha=.2)
        fig.savefig(folder/f"{profile}_Mixed_timeline.png",dpi=180)
        plt.close(fig)
    table=["| 模型 | 场景 | 用车数 | 总里程 m | 总时间 min | 最长乘车 min | 检查 |","|---|---|---:|---:|---:|---:|---|"]
    for row in rows:
        table.append(f"| {row['profile']} | {row['scenario']} | {row['vehicles']} | {row['distance_m']:,} | {row['duration_min']:.2f} | {row['max_ride_min']:.2f} | 通过 |")
    improvements=[]
    for profile in ["repo","paper"]:
        d=sum(result[profile,s]["audit"]["total_distance_m"] for s in ["GE","SE"])
        t=sum(result[profile,s]["audit"]["total_duration_s"] for s in ["GE","SE"])
        m=result[profile,"Mixed"]["audit"]
        improvements.append(f"- {profile}：与该模型的 GE+SE 分别运营相比，混乘总里程变化 {(m['total_distance_m']/d-1)*100:+.2f}%，总时间变化 {(m['total_duration_s']/t-1)*100:+.2f}%。")
    gains=[f"| {r['profile']} | {r['scenario']} | {r['initial_objective']:,} | {r['objective']:,} | {r['objective_reduction_pct']:.2f}% |" for r in rows]
    report="""# Li 与 Chow 校车路径规划算法复现报告

## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: run（用户明确委托实现、修复并运行）
- Origin Date: 2026-11-19
- Verification Status: 路径结果已独立检查；论文数值复现未确证
- Version Label: routing_reproduction_v1

## 结论与范围

已用作者原始 OD 矩阵和需求数据，完成 GE、SE、Mixed 三种场景的路径优化，并导出每车节点顺序、逐站载客量、每个接送请求的乘车时间和独立检查结果。算法为并行最便宜插入（Parallel Cheapest Insertion）加模拟退火（Simulated Annealing）。本次是运行验证与短时基准，不能宣称精确重现论文表格或证明全局最优。

本次复现的是论文第 3.3 节“基于已选站点的路径生成”。第 3.2 节 ArcGIS 选站、后续站点合并优化尚未实现：仓库未包含 14,252 个候选路口、步行路网、学生到候选点的路网距离矩阵、完整学生—已选站点映射以及原始 ArcGIS 工程。仓库中的学生地址是合成数据。没有用直线距离代替步行路网距离，也没有编造地理线路图。

## 两种模型的差别

| 项目 | repo：作者公开代码模型 | paper：按论文公式校正 |
|---|---|---|
| 目标 | 总里程 + 100 × 最长线路里程 | 式 (14) 的总里程 |
| 学校下车 | 原始需求在学校为零，容量计数只增不减 | 学校需求取对应上车量的负值，允许卸客后再次载客 |
| 时间 | 整条线路不超过 5,400 秒 | 每个接送请求的乘车时间不超过 5,400 秒 |
| 混乘可用车辆 | 脚本硬编码 13 辆，不提供 Type B | 按表 2 提供 14 辆，含一辆 Type B |
| 初解与改进 | 并行最便宜插入＋模拟退火 | 同左 |
| 停站服务时间、等待时间 | 0 | 0，依论文第 4.3 节 |

paper 模型仍使用仓库已经选好的站点和合并需求；每个 pickup 节点的学生被作为一个请求整体分配，同一地址不拆分到多车。两个模型不具有相同的可行域和目标，不能把二者差异直接解释为算法改进幅度。

车辆类型容量（普通座位，轮椅位）：A=(18,0)，B=(30,0)，AB=(9,3)，CD=(15,5)。SE 车队为 1A+4AB+2CD，GE 车队为 6A+1B。保留两维固定容量，没有另加“一个轮椅换三个座位”的动态折算。

OD 节点 0 的所有进出距离和时间都是零，因此它是虚拟起终点，结果不包含真实车场的出入场里程。不能将这里的线路成本解释为完整车辆日运营里程。

## 原始数据与代码问题

- 固定作者仓库提交：`b1b704708664d02e8e5ae1983028272e2b9667a9`；原始代码未改动，保存在 `upstream/`。
- GE：115 个节点（含虚拟起点和学校副本），57 个接送请求，114 名普通教育学生。
- SE：129 个节点，64 个请求，52 名普通座位学生＋12 名轮椅学生。
- Mixed：231 个节点，115 个请求，166 名普通座位学生＋12 名轮椅学生。
- `Mixed_RouteGeneration.py` 第 109 行有不匹配括号，无法直接执行。
- 原始脚本依赖当前目录中的输入文件，和仓库的 `Input/` 目录结构不匹配；输出目录也未创建。
- 矩阵中有 `0.0` 类型数据。新版本先检查所有值确为非负整数值，再转成整数回调，避免 OR-Tools 整数接口的问题。
- 原始输出漏算部分终点弧，GE 输出还使用反向弧累加距离；本版本逐条读取有向矩阵，包含终点弧。
- 原始 Mixed 节点转换存在 57、83 处的边界错误。本版按输入矩阵的完全相同行列验证学校副本分组：1–57 为 20259，58–83 为 15881，84–115 为 20517；不把显示编号当成原始节点编号。
- 轮椅、普通座位容量分别检查；学校副本可以多次连续出现，这是多个请求的下车事件，不等于多个物理学校。
- 原始时间矩阵并非处处满足最短路径的三角不等式。本次 repo/Mixed 路径中，请求 166→51 经其他节点的时间为 1,295 秒，低于矩阵直接弧的 1,331 秒。repo 模型按原代码保留；paper 模型额外显式执行式 (24) 的直接行程时间下界，检查结果中的 `direct_time_inconsistencies` 会记录此类情况。

## 本次运行结果

每个场景限时 60 秒；GE、SE、Mixed 共 3 个场景×2 个模型。与论文每场景 3,600 秒不同。时间上限不含解释器启动与报告生成。实际版本、机器信息、搜索参数、运行耗时保存在每个 JSON 文件中；依赖完整版本保存在 `requirements-lock.txt`。

TABLE

IMPROVEMENTS

以上百分比仅是本次短时运行、给定站点集和各自模型下的观测结果，不是论文摘要中 14.32% / 10.46% 的确认性复现。普通学生与特殊教育学生在同车、同校副本间的确切乘坐组合，应以事件与请求 CSV 为准。

![里程和时间对照](results/quick/comparison.png)

## 初始解与改进结果

另运行 `solution_limit=1` 获得同一模型的第一组可行初解。下表比较的是优化目标，repo 目标含最长线路惩罚，所以数值不是单纯里程。

| 模型 | 场景 | 初解目标 | 60 秒最好目标 | 目标下降 |
|---|---|---:|---:|---:|
GAINS

![优化历史](results/quick/optimization_history.png)

此下降包含 OR-Tools 局部搜索和模拟退火搜索的综合作用。没有进行消融试验，不能将全部下降归因于模拟退火。

## 路径输出如何读

- `*_routes.csv`：每辆车完整 `nodes` 序列、总里程、时间、总服务人数和峰值同时在车人数。
- `*_events.csv`：原始节点编号、上下客事件、所属学校、累计时间/里程、上下客前后载客量、模型计数。repo 模型的模型计数不等于实际同时在车人数。
- `*_requests.csv`：每个上车节点及对应学校下车节点、车辆、人数、上车和下车时间、实际乘车时间。
- `*.json`：完整解、搜索参数、历史和独立检查结果。
- `*_Mixed_timeline.png`：线路服务事件的时间顺序图，非道路地图。

![混乘线路时间顺序](results/quick/repo_Mixed_timeline.png)

## 验证与可重复性

`audit_results.py` 不使用求解器内部的赋值对象，而是从导出的节点顺序和作者原始矩阵重新计算：全节点覆盖且不重复、每个请求同车且先接后送、逐站两维容量、卸客后归零、乘车时限、paper 直接行程时间下界、repo 全线路时限、有向弧里程和时间、目标值。所有输入文件均记录 SHA-256。

4 项测试覆盖原始需求总量、卸客和车队差异、学校编号边界，以及构造的非对称矩阵/非零返场弧/容量违规/缺失节点/错误目标检测。

固定 `solution_limit=1` 对 Mixed 的 repo 模型重复运行两次，目标、完整路径、独立检查结果完全一致，详见 `results/determinism_check.json`。这只验证固定条件下初解的可重复性；以墙钟计时的模拟退火可能因系统负载、版本不同而产生不同结果。没有伪造历史 Python 3.7.1 或原作者未公开的 OR-Tools 版本。

## 与论文数值的核对

论文表 3：SE=112,511 m/405 min；GE=138,476 m/449.55 min；Mixed 合计栏=215,459 m/770 min。

论文表 4：Mixed=215,036 m/765.18 min，并据此报告里程减少 14.32%、时间减少 10.46%。两表 Mixed 汇总不一致；这些数值都保留为原文观察，不选择其中一个宣称“精确复现”。本次没有执行缺失输入的后续站点优化，也不将 115 个 pickup 请求直接等同于论文优化后的 109 个物理站点。

新求得的数值低于或高于原文，不足以证明算法优于或劣于作者。运行时限、软件版本、目标、容量实现、候选车辆和站点处理阶段均可能不同。

## 继续复现的具体条件

1. 当前版本已可直接运行 3,600 秒/场景的正式长时试验；命令见 README。GE 和 SE 各 60 分钟、Mixed 60 分钟，共计约 3 小时/模型。
2. 如需逐项对齐论文结果，需要原始 OR-Tools 版本、原始求解输出、后处理/站点合并代码，以及 ArcGIS 选站的输入与参数。
3. 如用于你自己的城市数据，应重新准备有向驾驶时间/距离矩阵、学生—站点映射、轮椅需求、学校接送关系与车队；目前输出中的纽约节点不能直接作为北京线路。

论文来源：用户提供的 `LiandChow-schoolbusroutingFINAL.pdf`，第 3.2、3.3、4.3、5 节及表 1–4。代码来源：[BUILTNYU/ShoolBusRouting_MixedRide](https://github.com/BUILTNYU/ShoolBusRouting_MixedRide)。
"""
    report=report.replace("TABLE","\n".join(table)).replace("IMPROVEMENTS","\n".join(improvements)).replace("GAINS","\n".join(gains))
    report=report.replace("60 秒",f"{limit:g} 秒")
    try:
        image_folder=str(folder.resolve().relative_to(ROOT))
    except ValueError:
        image_folder=str(folder.resolve())
    report=report.replace("results/quick/",image_folder+"/")
    (ROOT/"复现报告.md").write_text(report)
    print("Saved report, comparison.csv and 4 figures")


if __name__=="__main__":
    main()
