"""Package the audited fixed-cluster threshold pilot without user PDFs."""
import hashlib,json,zipfile
from two_stage import ROOT


def main():
    data=ROOT/'results/cluster_threshold_25'
    v=json.loads((data/'validation.json').read_text());assert v['raw_searches_audited']==125 and v['threshold_results']==33
    workbook=ROOT.parent/'outputs/cluster_threshold_25_20261202/聚类服务人数门槛_25座简单实验.xlsx'
    names=['two_stage.py','factorial_experiment.py','address_density_experiment.py','report_address_density.py',
        'cost_time_solver.py','cost_time_experiment.py','test_cost_time_solver.py','cluster_threshold_experiment.py',
        'report_cluster_threshold.py','test_cluster_threshold.py','package_cluster_threshold.py','requirements.txt','data/StudentsFinal.csv']
    files=[(ROOT/name,name) for name in names]
    files.extend((p,str(p.relative_to(ROOT))) for p in sorted(data.rglob('*')) if p.is_file())
    files.append((workbook,workbook.name));manifest={name:hashlib.sha256(p.read_bytes()).hexdigest() for p,name in files}
    readme='''聚类服务人数门槛：25座简单实验（2026-12-02）

Python3.11以上。安装：python -m pip install -r requirements.txt
测试：python -m unittest -v test_cluster_threshold test_cost_time_solver
读取保存解、独立核验、生成报告及图：python report_cluster_threshold.py
完整求解或读取已有结果：python cluster_threshold_experiment.py
新费用情景：python cluster_threshold_experiment.py --output results/new_threshold --fixed-cost 150 --per-km 25 --beta 1
相应报告：python report_cluster_threshold.py --output results/new_threshold

数据为GitHub BUILTNYU/ShoolBusRouting_MixedRide的178个合成学生地址，全部普通学生。
源数据SHA256在design.json中记录。原始地址用于选择门槛。
两组178人验证样本按学校比例重采样，加入200m高斯扰动并反射越界，校址不变。
学校为原始各校学生坐标中位数代理；局部曼哈顿距离；没有真实道路或车场段。
容量25，上限14辆，一车一条早高峰线路，不模拟车辆复用。
成本=100×实际车数+20×公里；J=成本+0.5×Σ(乘车含服务分钟+步行分钟)。
费用和时间价值仅为情景系数，并非实测报价或票价。

每个样本只聚类一次。簇人数达到m且至少2人时，在原候选中心集合；其他学生在家上车。
m扫描1至11，簇中心与归属保持不变，1/2物理相同。相同物理布局只求解一次。
每种布局5个排线种子、每次5000步模拟退火，共125次搜索、25种布局、33份门槛结果。
不同门槛候选快照映射后共用；目标簇跨车时拒绝映射，所有映射重算目标。
按原始样本最低目标选择门槛，完全相同时选较小m；验证样本应用该门槛，不重新选择。
原始样本所选m=1，与m=2物理相同，不能解释成一个唯一的1人临界值。

结果总表：results/cluster_threshold_25/全部门槛结果.csv
候选簇人数与步行：results/cluster_threshold_25/候选簇人数与步行.csv
各样本/layout_mXX/selected/保存实际线路、逐车参数、学生时间与逐站日程。
Excel为静态分析结果，参数改变后需要重新求解，不能在表中自动重新排线。
最长乘车含在车上下车服务等待，不含步行；未设置最长个体乘车硬约束。
容量利用率=178/(车数×25)，里程装载率=载客人公里/(25×总公里)。
完整实验口径与限制见结果目录下的聚类服务人数门槛实验报告.md。
两个同源合成验证样本只构成初步检验，不证明普遍阈值或全局最优。
包内文件校验见file_sha256.json。中文字体可用SBRP_FONT指定ttf/ttc。
'''
    archive=ROOT/'聚类人数门槛实验_代码数据与结果.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p,name in files:z.write(p,name)
        z.writestr('运行说明.txt',readme);z.writestr('file_sha256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for name,sha in manifest.items():assert hashlib.sha256(z.read(name)).hexdigest()==sha
        print('VERIFIED_ARCHIVE',archive,'files',len(z.namelist()),'bytes',archive.stat().st_size)


if __name__=='__main__':main()
