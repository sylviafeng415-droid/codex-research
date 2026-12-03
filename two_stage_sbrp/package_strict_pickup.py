import hashlib,json,zipfile
from two_stage import ROOT


def main():
    data=ROOT/'results/strict_pickup_25';v=json.loads((data/'validation.json').read_text());assert v['searches_audited']==285 and v['hard_10km_30min_3_pickups_passed']
    names=['two_stage.py','factorial_experiment.py','address_density_experiment.py','report_address_density.py','cost_time_solver.py','cost_time_experiment.py',
        'cluster_threshold_experiment.py','joint_pickup_experiment.py','strict_route_solver.py','strict_pickup_experiment.py','report_strict_pickup.py','package_strict_pickup.py',
        'test_cluster_threshold.py','test_joint_pickup.py','test_cost_time_solver.py','test_strict_route.py','requirements.txt','data/StudentsFinal.csv']
    files=[(ROOT/n,n) for n in names];files.extend((p,str(p.relative_to(ROOT))) for p in sorted(data.rglob('*')) if p.is_file())
    fixed=ROOT/'results/cluster_threshold_25';previous=ROOT/'results/joint_pickup_25'
    old_files=[fixed/'design.json']+list(fixed.glob('*/population.json'))
    old_files.extend([previous/'design.json',previous/'frozen_rules.json'])
    old_files.extend(previous.glob('*/L*/instance.json'));old_files.extend(previous.glob('*/L*/selected/plan.json'))
    files.extend((p,str(p.relative_to(ROOT))) for p in sorted(old_files))
    workbook=ROOT.parent/'outputs/strict_pickup_25_20261203/严格线路约束_局部集聚混合接送实验.xlsx';files.append((workbook,workbook.name))
    manifest={n:hashlib.sha256(p.read_bytes()).hexdigest() for p,n in files}
    readme='''严格线路限制下的局部集聚混合接送（2026-12-03）

安装：python -m pip install -r requirements.txt
测试：python -m unittest -v test_strict_route test_joint_pickup test_cost_time_solver
核验保存结果、出图及报告：python report_strict_pickup.py
求解或读取缓存：python strict_pickup_experiment.py

25座，每条线路硬性≤10km、≤30分钟、≤3个上车站。学校访问次数另计，已由用户确认。
时间从首站到达至最后学校下客服务结束，含行驶、上下客，无车场段。
假设30km/h、每上车站19+2.6×人数秒、每学校29+1.9×人数秒。
当前10km/3站/3校/25座条件隐含最长理论24.275分钟，所以30分钟不是独立起作用的约束。
原始178人候选集合站73个，站点数下限为25车；全部到户178站至少60车。
因此原上限14辆无法覆盖所有人，本轮放宽车队上限到178辆，优化实际车数。
全部样本完整服务178人，未剔除学生、未放宽线路限制，采用一车一条早高峰路线。

J=100K+20D+0.5×Σ(乘车含服务分钟+η×步行分钟)，η=1和5。
人数≥m且簇内平均走行≤r才集合，其余逐户；m=2/3/4/5，r=100/200/300/400/500/600/不限。
三个178人样本、候选簇、校址沿用前轮。原始样本选规则，验证样本固定应用。
285次搜索，57种布局，174份规则权重结果；逐车距离/时长/站点数独立核验。
原始所选方案25车，达到固定73站的25车下限，但未证明全局联合目标最优。
上一轮混合规则3人且平均≤500m，本轮重新严格排线后为36车；全部到户本次求得61车。

recommended/ 内有所选实际线路、逐车参数、学生时间及逐站日程。
所有候选布局的selected/内亦有完整线路和逐车CSV。
Excel为静态分析数据，修改参数须重新求解。费用为情景系数，未实测标定。
代理校址与曼哈顿距离，不是真实道路。仍保留每人步行≤10分钟，未设置500m硬距离限制。
两个同源合成验证样本仅构成初步检查，未证明普遍阈值或全局最优。
完整口径见results/strict_pickup_25/严格线路约束混合接送实验报告.md。
包内包含前轮固定候选簇与必要已知解，用于可复现的候选映射和拆线修复。
文件校验见file_sha256.json。中文字体可用SBRP_FONT指定ttf/ttc。
'''
    archive=ROOT/'严格线路约束混合接送_代码数据与结果.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p,n in files:z.write(p,n)
        z.writestr('运行说明.txt',readme);z.writestr('file_sha256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for n,sha in manifest.items():assert hashlib.sha256(z.read(n)).hexdigest()==sha
        print('VERIFIED',archive,'files',len(z.namelist()),'bytes',archive.stat().st_size)


if __name__=='__main__':main()
