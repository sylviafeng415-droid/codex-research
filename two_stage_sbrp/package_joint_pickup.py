import hashlib,json,zipfile
from two_stage import ROOT


def main():
    data=ROOT/'results/joint_pickup_25';v=json.loads((data/'validation.json').read_text());assert v['new_searches_audited']==285 and v['rule_weight_results']==435
    names=['two_stage.py','factorial_experiment.py','address_density_experiment.py','report_address_density.py',
        'cost_time_solver.py','cost_time_experiment.py','cluster_threshold_experiment.py','test_cluster_threshold.py','test_cost_time_solver.py',
        'joint_pickup_experiment.py','report_joint_pickup.py','test_joint_pickup.py','package_joint_pickup.py','requirements.txt','data/StudentsFinal.csv']
    files=[(ROOT/n,n) for n in names]
    files.extend((p,str(p.relative_to(ROOT))) for p in sorted(data.rglob('*')) if p.is_file())
    old=ROOT/'results/cluster_threshold_25'
    previous=[old/'design.json']+list(old.glob('*/population.json'))+list(old.glob('*/layout_*/instance.json'))+list(old.glob('*/layout_*/selected/plan.json'))
    files.extend((p,str(p.relative_to(ROOT))) for p in sorted(previous))
    workbook=ROOT.parent/'outputs/joint_pickup_25_20261202/人数与走行距离_联合接送规则实验.xlsx';files.append((workbook,workbook.name))
    manifest={n:hashlib.sha256(p.read_bytes()).hexdigest() for p,n in files}
    readme='''人数与平均走行距离联合接送规则实验（2026-12-02）

安装：python -m pip install -r requirements.txt
测试：python -m unittest -v test_joint_pickup test_cluster_threshold test_cost_time_solver
核验保存结果、生成报告与图：python report_joint_pickup.py
完整求解或读缓存：python joint_pickup_experiment.py
仅更改步行权重而重算：python joint_pickup_experiment.py --reweight-only --walking-weights 1 2 3 5 10

三组178人、25座、上限14辆。原始候选簇和学生归属保持上一轮一致。
簇人数≥m且平均走行距离≤r才设集合站，否则逐户接送。单人簇在家。
m=2/3/4/5，r=100/200/300/400/500/600/不限，另有全部到户。
57种物理布局，各5个排线种子、5000步，共285次新搜索。
复用本轮及上一轮兼容可行线路，所有候选重新计算学校顺序与目标。
J=100K+20D+0.5×Σ(乘车含服务分钟+η×步行分钟)。
η=1/2/3/5/10，均为假设参数。5/10在初始1/2/3均选全部聚类后追加，属于探索性敏感性测试。
固定布局总步行是常数，η改变不影响布局内部线路排序，因此敏感性重用同一候选池。
规则在原始样本选定，在两组验证样本固定应用；没有在验证样本重新选择应用规则。
另有同网格的人数单指标规则作对比，其门槛也在原始样本选定。

recommended/eta*/样本/ 下提供实际线路、逐车参数、学生时间及逐站日程。
Excel是静态分析表，改变参数不会重新排线。
η=1/2/3时原始样本选择全部聚类；η=5时选择m=3、r=500m；η=10时原始样本规则退化为全部到户。
不同η的J不能直接比较；应在同一η内比较方案。
平均距离门槛不限制最长个体距离；个人仍限步行10分钟，未设500m或最长乘车硬约束。
代理校址和曼哈顿距离，无真实道路、车场段和车辆复用；成本仅情景参数。
两个同源合成验证样本仅为初步检查，未证明全局最优或普遍阈值。

完整报告位于results/joint_pickup_25/人数与走行距离联合规则实验报告.md。
包内含上一轮必要固定候选簇和已知线路，供复现与候选复用。
file_sha256.json记录校验。中文字体可用SBRP_FONT指定ttf/ttc。
'''
    archive=ROOT/'人数与走行距离联合规则_代码与结果.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p,n in files:z.write(p,n)
        z.writestr('运行说明.txt',readme);z.writestr('file_sha256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for n,sha in manifest.items():assert hashlib.sha256(z.read(n)).hexdigest()==sha
        print('VERIFIED',archive,'files',len(z.namelist()),'bytes',archive.stat().st_size)


if __name__=='__main__':main()
