import hashlib,json,zipfile
from two_stage import ROOT


def main():
    data=ROOT/'results/strict_size_only_25';v=json.loads((data/'validation.json').read_text());assert v['new_searches']==50 and v['searches_audited']==125
    names=['two_stage.py','factorial_experiment.py','address_density_experiment.py','report_address_density.py','cost_time_solver.py','cost_time_experiment.py',
        'cluster_threshold_experiment.py','joint_pickup_experiment.py','strict_route_solver.py','strict_pickup_experiment.py','strict_size_experiment.py','package_strict_size.py',
        'test_cluster_threshold.py','test_joint_pickup.py','test_cost_time_solver.py','test_strict_route.py','requirements.txt','data/StudentsFinal.csv']
    files=[(ROOT/n,n) for n in names];files.extend((p,str(p.relative_to(ROOT))) for p in sorted(data.rglob('*')) if p.is_file())
    source=ROOT/'results/strict_pickup_25'
    extra=[source/'design.json']+list(source.glob('*/L*/instance.json'))+list(source.glob('*/L*/selected/plan.json'))
    extra.extend((ROOT/'results/cluster_threshold_25').glob('*/population.json'))
    for entry in json.loads((data/'reuse_receipt.json').read_text()):
        if entry['reused']:extra.extend(ROOT/entry['source']/name for name in entry['source_sha256'])
    files.extend((p,str(p.relative_to(ROOT))) for p in sorted(set(extra)))
    workbook=ROOT.parent/'outputs/strict_size_only_20261203/仅按聚类人数选择接送方式_实验结果.xlsx';files.append((workbook,workbook.name))
    manifest={n:hashlib.sha256(p.read_bytes()).hexdigest() for p,n in files}
    readme='''仅按聚类人数选择接送方式（2026-12-03）

安装：python -m pip install -r requirements.txt
求解、重算及核验：python strict_size_experiment.py
结果：results/strict_size_only_25/仅人数门槛实验报告.md

本轮仅用簇内人数决定接送。m=1至11；人数≥m集合，否则逐户。单人簇在家。
不再使用平均或最长走行距离作为选站门槛。距离只统计；步行时间仍计入通勤目标。
固定候选簇来自历史带10分钟可达性的生成方法，没有重新生成无限步行范围的簇。
25座，线路硬性≤10km、≤30分钟、≤3个上车站，学校访问另计。
时间含首站至末校的行驶与上下客，无车场段，一车一条早高峰路线。
J=100K+20D+0.5×Σ(乘车含服务分钟+步行分钟)，η=1。
车队上限178，实际数量优化，三个样本各178人完整服务，无剔除或放宽线路限制。
原始样本选门槛，两组验证样本固定应用。同源合成验证仅是初步检查。

共25种物理布局，复用相同布局75次已有搜索，新增50次搜索；全部125次核验。
选定m=1，与m=2等价，不能声称唯一1人临界值。不同样本全部到户的门槛不同。
原始样本m=3时33车，m=8时59车，全部到户本次求得61车；均为有限搜索可行解。
主表含33份门槛结果、1097条逐车参数、4450条学生方案时间记录。
各样本/M*/selected/下有实际线路、逐车参数、学生时间和逐站日程。
Excel是静态结果，改参数需重新求解；本轮未引入额外步行权重敏感性。
30km/h及现有服务时间下10km/3站/3校/25座隐含≤24.275min，30分钟不独立起作用。
代理校址及曼哈顿距离不是真实道路，成本系数仅情景假设，未证明全局最优或普遍门槛。
包内包含必要旧簇和兼容搜索缓存，file_sha256.json记录文件校验值。
中文字体可用SBRP_FONT指定ttf/ttc。
'''
    archive=ROOT/'仅按人数门槛_代码数据与结果.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p,n in files:z.write(p,n)
        z.writestr('运行说明.txt',readme);z.writestr('file_sha256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for n,sha in manifest.items():assert hashlib.sha256(z.read(n)).hexdigest()==sha
        print('VERIFIED',archive,'files',len(z.namelist()),'bytes',archive.stat().st_size)


if __name__=='__main__':main()
