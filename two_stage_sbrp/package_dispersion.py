"""Package verified low-demand and dispersion experiments and exact references."""
import hashlib,json,zipfile
from two_stage import ROOT


def main():
    data=ROOT/'results/dispersion_sensitivity';v=json.loads((data/'validation.json').read_text())
    assert v['saved_heuristic_solutions_checked']==4860 and v['saved_exact_reference_solutions_checked']==360
    workbook=ROOT.parent/'outputs/dispersion_sensitivity_20261130/低人数与扩散_校车实验结果.xlsx'
    assert workbook.is_file()
    names=['two_stage.py','factorial_experiment.py','address_density_experiment.py','distribution_experiment.py',
        'report_address_density.py','dispersion_experiment.py','exact_single_bus.py','report_dispersion.py','package_dispersion.py',
        'test_two_stage.py','test_address_density.py','test_distribution_experiment.py','test_dispersion.py',
        'requirements.txt','data/StudentsFinal.csv']
    files=[(ROOT/name,name) for name in names]
    files.extend((p,str(p.relative_to(ROOT))) for p in sorted(data.rglob('*')) if p.is_file())
    files.append((workbook,workbook.name));manifest={name:hashlib.sha256(p.read_bytes()).hexdigest() for p,name in files}
    archive=ROOT/'低人数与扩散_完整实验复现包.zip'
    readme='''低人数与空间扩散敏感性（2026-11-30）

固定147.393033km²矩形、三处代理校址和校别比例，全部普通学生。
比较均匀随机、四团σ100/300/900/1800m、斜带σ50/200/600/1800m。
人数5、10、15、25、35、50、100、178、300；五套嵌套空间样本；
25/50座，门到门/集合站点，三个排线种子，共4860次启发式求解。
另保存360份5人、10人固定已选站点、单车精确访问顺序参照。
精确参照不是整个选站问题的全局最优，也不是更多独立空间样本。

全部保存解已独立重算日程并核验。无真实道路、真实校址或完整成本。
结果详见 results/dispersion_sensitivity/低人数与扩散实验报告.md。
Excel为结果快照；修改单元格不会重新生成学生和优化线路。
各场景文件夹有实例、线路、逐车参数、逐站日程及学生时间。

Python3.11以上，安装依赖：python -m pip install -r requirements.txt
核验保存结果并出图：python report_dispersion.py
执行或恢复求解：python dispersion_experiment.py
测试：python -m unittest -v test_dispersion test_distribution_experiment test_address_density test_two_stage

默认三进程，输入参数相同会恢复保存解。若要完全重跑，可在解压副本
先将 results/dispersion_sensitivity 移到备份位置，再执行实验。
中文字体可用 SBRP_FONT 指定ttf/ttc文件。
打包文件校验值见 file_sha256.json。
'''
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p,name in files:z.write(p,arcname=name)
        z.writestr('运行说明.txt',readme);z.writestr('file_sha256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for name,sha in manifest.items():assert hashlib.sha256(z.read(name)).hexdigest()==sha
        print('VERIFIED_ARCHIVE',archive,'files',len(z.namelist()),'bytes',archive.stat().st_size)


if __name__=='__main__':main()
