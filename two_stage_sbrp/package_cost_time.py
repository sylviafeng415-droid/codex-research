"""Package the cost/time prototype, source addresses, saved plans and workbook."""
import hashlib,json,zipfile
from two_stage import ROOT


def main():
    data=ROOT/'results/cost_time_tradeoff';validation=json.loads((data/'validation.json').read_text())
    assert validation['raw_search_solutions_audited']==84 and validation['per_layout_selected_plans_audited']==28
    workbook=ROOT.parent/'outputs/cost_time_tradeoff_20261130/运营成本与学生时间_联合优化结果.xlsx'
    assert workbook.is_file()
    names=['two_stage.py','factorial_experiment.py','address_density_experiment.py','report_address_density.py',
        'cost_time_solver.py','cost_time_experiment.py','report_cost_time.py','package_cost_time.py','test_cost_time_solver.py',
        'requirements.txt','data/StudentsFinal.csv']
    files=[(ROOT/name,name) for name in names]
    files.extend((p,str(p.relative_to(ROOT))) for p in sorted(data.rglob('*')) if p.is_file())
    files.append((workbook,workbook.name));manifest={name:hashlib.sha256(p.read_bytes()).hexdigest() for p,name in files}
    archive=ROOT/'运营成本与学生时间_联合优化代码与结果.zip'
    readme='''运营成本与学生时间联合优化原型（2026-11-30）

模型：C_op=f*K+c*D；S=学生总乘车含服务分钟+η*总步行分钟；J=C_op+β*S。
使用仓库178名合成学生地址，全部普通学生，三处坐标中位数代理校址。
距离为局部曼哈顿代理，没有真实路网和车场段。一车一条早高峰线路。
成本100元/车次、20元/km暂借唐月梅论文表5-4作情景参数，非真实报价。
25/50座暂用同成本系数；车队上限14。β扫描0、0.1、0.25、0.5、1、2，
另设学生时间优先。β是时间折算系数，不是票价；0.5仅为示例折中值。

算法：变车数模拟退火，含拆线/并线/迁移/交换/反转/交叉和移除重插。
固定上车顺序下枚举最多三所学校的顺序。不是NSGA-II的逐项复刻。
两套站点布局各自搜索后择优。共同候选池复用目标、种子及容量可行计划。
84次搜索最终解和28份模式选择解均核验；推荐14份目标/容量组合方案。
不能证明全局Pareto最优。最大个体乘车时间作为结果输出，未设90分钟上限。

Python3.11以上。安装：python -m pip install -r requirements.txt
核验保存结果及出图：python report_cost_time.py
测试：python -m unittest -v test_cost_time_solver
求解或恢复：python cost_time_experiment.py
新费用情景：python cost_time_experiment.py --output results/new_cost --fixed-cost 150 --per-km 25
相应报告：python report_cost_time.py --output results/new_cost

参数不变时读取已有搜索结果。更改参数或解释器版本请使用新输出目录，避免覆盖记录。
Excel中费用公式可重算当前固定线路账面值，但不会自动重新排线或改变所选方案。
完整口径与限制见 results/cost_time_tradeoff/成本时间联合优化报告.md。
recommended/ 下按容量及目标保存逐车参数、学生时间与逐站日程。
中文字体可用SBRP_FONT环境变量指定ttf/ttc文件。
file_sha256.json记录包内文件校验值。
'''
    reference='''参考：唐月梅《城市中小学生通学定制公交线路布设优化与评价方法研究》。
§4.3.3（正文37-38页）采用运营成本与学生乘车时间双目标；
表5-4（正文52页）给出固定费用100元、里程费用20元/km。
原文公式与参数表的lambda下标排列存在歧义，本代码使用显式f/c字段。
本原型延续现有步行和上下车服务口径，不重复添加论文固定3分钟在车等待。
未照搬原文35座、10km和45min等约束，也不是原论文数值复现。
'''
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p,name in files:z.write(p,arcname=name)
        z.writestr('运行说明.txt',readme);z.writestr('参考论文与模型差异.txt',reference)
        z.writestr('file_sha256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for name,sha in manifest.items():assert hashlib.sha256(z.read(name)).hexdigest()==sha
        print('VERIFIED_ARCHIVE',archive,'files',len(z.namelist()),'bytes',archive.stat().st_size)


if __name__=='__main__':main()
