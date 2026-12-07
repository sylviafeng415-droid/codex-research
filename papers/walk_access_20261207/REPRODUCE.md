# 数据与文稿复现

本稿不重新抽样或重新优化。数学、代码与主结果基于codex-research提交1748439c678dc1d49a7856abc39fe274fc60f459。表12—13由归档1602条逐生记录计算；当前稿仅报告5元/km结果。补充表cost5_scenario_summary.csv保存九档5元/km情景指标。历史费用方案作为热启动来源保留，不作为本文对照结果。当前符号采用I、S、G(d̄)、H、Bₕ、Rₕ，集合、参数、变量、计算量分四批列出；补充评价式只显式表达既有统计口径。

## 重建路径实验

以下命令从仓库根目录运行，Python环境按项目说明建立。

    python scripts/restore_results.py --experiment walk_radius_unrestricted_178_20261207
    python -m pip install -r two_stage_sbrp/walk_radius_requirements.txt
    python two_stage_sbrp/walk_radius_cost_sensitivity.py \
      --source two_stage_sbrp/results/walk_radius_unrestricted_178_20261207 \
      --output two_stage_sbrp/results/walk_radius_cost5_rebuild \
      --per-km 5 --workers 2

恢复脚本校验manifest中归档/分片及逐成员SHA-256。需要完整前序design、summary、preflight、partition_receipts、每布局instance、own_candidate_pool、selected/plan等，不应只恢复站点。完成结果目录再次运行会主动退出，应使用全新output。

报告与统计脚本均显式指定重建目录，不修改历史结果：

    python two_stage_sbrp/report_walk_radius_cost_sensitivity.py \
      --output two_stage_sbrp/results/walk_radius_cost5_rebuild \
      --source20 two_stage_sbrp/results/walk_radius_unrestricted_178_20261207 \
      --replay
    python two_stage_sbrp/summarize_walk_radius_results.py \
      --source two_stage_sbrp/results/walk_radius_cost5_rebuild \
      --output two_stage_sbrp/results/walk_radius_cost5_rebuild_statistics \
      --source-ref main

报告中的--replay只重放预先指定的200m布局种子0；不是全42次重现。统计脚本只汇总，报告输出完成后才有它需要的逐生/逐车CSV。

## 重建文稿和补充表

revise_manuscript.py从保存的review/manuscript_v1.md及归档CSV生成修订稿，最后调用unify_symbols.py统一符号、拆分符号表并补充统计公式，需将脚本内S路径指向恢复后的two_stage_sbrp。依赖NumPy；仅在文稿构建脚本中使用latex2mathml与python-docx，算法本身不依赖Word排版库。equations.json随构建更新，包含25条编号公式；Word表内数学符号同样保存为可编辑公式。

build_word.py生成原生可编辑Word公式、表格与文本；正文来自修订稿Markdown。PDF由文档技能自带LibreOffice渲染并逐页检查，Word公式不是图片。

复现记录中的本机路径仅用于定位当前实验，不能作为公开资料真实性的独立凭据。原始StudentsFinal.csv SHA-256为588bf94568fb64f3383c6c5f35678f47087bab86657a13ff0c4ac84aea4e50d3。
