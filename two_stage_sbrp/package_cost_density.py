"""Bundle the audited 25-seat density experiment and its runnable inputs."""
import hashlib,json,zipfile
from two_stage import ROOT


def main():
    data=ROOT/'results/cost_density_25'
    validation=json.loads((data/'validation.json').read_text())
    assert validation['raw_searches_audited']==372 and validation['selected_plans_audited']==186
    workbook=ROOT.parent/'outputs/cost_density_25_20261201/25座不同学生密度_门到门与聚类对比.xlsx'
    names=['two_stage.py','factorial_experiment.py','address_density_experiment.py','report_address_density.py',
        'cost_time_solver.py','cost_time_experiment.py','test_cost_time_solver.py',
        'cost_density_experiment.py','report_cost_density.py','test_cost_density.py','package_cost_density.py',
        'requirements.txt','data/StudentsFinal.csv']
    files=[(ROOT/n,n) for n in names]
    files.extend((p,str(p.relative_to(ROOT))) for p in sorted(data.rglob('*')) if p.is_file())
    files.append((workbook,workbook.name))
    manifest={name:hashlib.sha256(p.read_bytes()).hexdigest() for p,name in files}
    readme='''25座车辆：学生密度与站点方式的成本时间联合优化（2026-12-01）

Python3.11以上。安装依赖：python -m pip install -r requirements.txt
测试：python -m unittest -v test_cost_time_solver test_cost_density
读取保存结果并独立审计、出图：python report_cost_density.py
完整求解或读取已有结果：python cost_density_experiment.py
新费用情景：python cost_density_experiment.py --output results/new_density --fixed-cost 150 --per-km 25
新场景报告：python report_cost_density.py --output results/new_density

固定147.393 km²、三处代理校址、25座车。人数50/100/178/300/600/900。
5组地址分布×2个排线种子×3个β×2种站点方式，加原始178人基线，共372次搜索。
学生按仓库地址及学校比例重采样，加200m高斯扰动并反射越界；同种子各人数为嵌套前缀。
J=100K+20D+β×Σ(乘车含服务分钟+步行分钟)，β=0.25/0.5/1，主结果β=0.5。
车队上限=max(14,2×ceil(N/25))，两种模式相同；每条早高峰线路一车一趟。
25座车辆模拟退火，5000步/次，固定上车序后枚举学校访问顺序。
所有权重与种子的最好快照在同一场景/站点布局内共用候选池再选解。
门到门每户上车，聚类先生成固定站点再排线，未做连续站点位置与路径联合优化。

汇总表中的车数是五组分布均值。逐场景所选方案.csv保存实际整数车数。
最长个体乘车包含上下车服务，不含步行；当前没有90分钟硬约束。
每个 spatial_*/N*_*/selected/b0p5/ 下有逐车运行参数、学生时间、逐站日程。
Excel含186份所选方案、93对方式比较和主权重986条车辆记录。
Excel调整费用仅重算固定线路，不会重新排线；费用改变请运行新场景。

局部曼哈顿距离、原始学生坐标中位数代理校址，无真实道路与车场段。
100元/车次及20元/km为前次参考论文的情景系数，β未经现实标定。
五组分布及固定步数搜索用于初步检验，不证明全局最优或普遍密度临界值。
完整报告见 results/cost_density_25/25座密度与站点方式对比报告.md。
原始合成地址来自BUILTNYU/ShoolBusRouting_MixedRide的StudentsFinal.csv。
file_sha256.json可核对全部包内输入和结果。中文字体可用SBRP_FONT指定ttf/ttc。
'''
    archive=ROOT/'25座密度实验_代码数据与结果.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p,name in files:z.write(p,name)
        z.writestr('运行说明.txt',readme)
        z.writestr('file_sha256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for name,sha in manifest.items():assert hashlib.sha256(z.read(name)).hexdigest()==sha
        print('VERIFIED_ARCHIVE',archive,'files',len(z.namelist()),'bytes',archive.stat().st_size)


if __name__=='__main__':main()
