# 2026-12-08：5元/km反馈改进实验复现

当前主结果为walk_radius_feedback5_178_20261208；统计目录为walk_radius_feedback5_statistics_20261208。历史5元方案保留，当前稿只比较同为5元/km的修改前后结果。

## 重跑（仓库根目录，使用全新输出目录）

    python scripts/restore_results.py --experiment walk_radius_cost5_178_20261207
    python -m pip install -r two_stage_sbrp/walk_radius_requirements.txt
    python two_stage_sbrp/walk_radius_feedback_experiment.py --output two_stage_sbrp/results/walk_radius_feedback5_rebuild --workers 2 --iterations 5000 --feedback-rounds 2 --top-groups 2
    python two_stage_sbrp/report_walk_radius_feedback.py --output two_stage_sbrp/results/walk_radius_feedback5_rebuild --replay
    python two_stage_sbrp/summarize_walk_radius_results.py --source two_stage_sbrp/results/walk_radius_feedback5_rebuild --output two_stage_sbrp/results/walk_radius_feedback5_rebuild_statistics --source-ref main

候选组筛选检查LP所得站址及全部学校顺序，当前剔除0组。反馈每轮每档最多选择2个高总出行负担组，提出按学校、空间二分、门到门拆分，子组重选址与排线；2轮共51个新布局、153次搜索。保留父方案及历史候选。

旧逻辑和修复逻辑各42次运行使用相同14个布局、初始线路、三种子和每次5000次尝试。旧逻辑局部恢复走行常数偏差，完整评分不变；已与冻结实现核对50次同种子修复提案。九档等预算优选结果相同，500m在旧逻辑追加搜索中也已改善，不能将全部变化归因于修复或反馈。完整预算237次；反馈同时增加布局和搜索量，未设置同额外预算纯追加搜索控制，不证明全局最优。

## 直接恢复与核验

    python scripts/restore_results.py --experiment walk_radius_feedback5_178_20261208
    python scripts/restore_results.py --experiment walk_radius_feedback5_statistics_20261208
    python -m unittest discover -s two_stage_sbrp -p test_route_feedback.py

原有18项相关测试与4项新增测试共22项通过。九档逐生、逐车日程、容量、走行、时限、里程、成本及目标独立复算；L003修复运行种子0重放通过，仅覆盖一个运行。归档含所有新布局、每种子运行、反馈血缘、代码快照、选中完整线路、逐生逐车及前后配对CSV。

原始StudentsFinal.csv SHA-256：588bf94568fb64f3383c6c5f35678f47087bab86657a13ff0c4ac84aea4e50d3。design.json固定代码哈希与预算；source_hashes.json运行前后核对旧实例、计划、候选池未变。

## 文稿构建

    python papers/walk_access_20261207/update_feedback_manuscript.py
    python papers/walk_access_20261207/plot_results.py
    python papers/walk_access_20261207/build_word.py papers/walk_access_20261207/考虑走行距离约束的通学公交混合接送优化_修订稿.md outputs/walk_access_manuscript_20261207/考虑走行距离约束的通学公交混合接送优化_修订稿.docx

当前入口update_feedback_manuscript.py基于冻结的review/manuscript_symbols_9aa9a71.md和新归档生成最新稿。旧revise_manuscript.py保留历史修订用途。符号采用I、S、G(d̄)、H、Bₕ、Rₕ，分四批说明；文稿27条编号公式、15张表、1幅中文图。新算法与实验未经过新一轮独立评审。

绘图需Matplotlib及中文字体；Word构建需python-docx与latex2mathml，公式和表内符号保存为原生可编辑格式。PDF由LibreOffice及中文字体渲染，交付前逐页检查。算法不依赖Word排版库。
