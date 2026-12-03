"""Package the code, source address CSV, verified experiment outputs and workbook."""
import hashlib,json,zipfile
from pathlib import Path
from two_stage import ROOT


def main():
    results=ROOT/'results/address_density'
    validation=json.loads((results/'validation.json').read_text())
    assert validation['saved_solutions_checked']==492
    assert validation['additional_longer_search_solutions_checked']==12
    workbook=ROOT.parent/'outputs/address_density_20261127/仓库地址_密度与车型实验结果.xlsx'
    assert workbook.is_file()
    names=['two_stage.py','factorial_experiment.py','address_density_experiment.py',
           'baseline_budget_check.py','report_address_density.py','package_address_density.py',
           'test_address_density.py','test_two_stage.py','requirements.txt','data/StudentsFinal.csv']
    files=[(ROOT/name,name) for name in names]
    files.extend((p,str(p.relative_to(ROOT))) for p in sorted(results.rglob('*')) if p.is_file())
    files.append((workbook,workbook.name))
    manifest={name:hashlib.sha256(p.read_bytes()).hexdigest() for p,name in files}
    archive=ROOT/'仓库地址_固定区域密度实验_完整复现包.zip'
    readme='''仓库地址支持的固定区域密度实验（2026-11-27）

数据是 BUILTNYU/ShoolBusRouting_MixedRide 仓库中的合成学生住址。
学校位置是原各校学生坐标中位数，不是真实校址；不含真实道路网络。
全部普通学生，固定147.393033 km²服务矩形；两种容量、两种接送方式。

已保存492次主实验与12次原始178人更长搜索检查；全部逐一核验。
完整方法、假设、交叉区间及局限见 results/address_density/仓库地址实验报告.md。
中文Excel表为保存结果快照，修改单元格不会自动重新优化。
每个场景目录含实例坐标、具体线路顺序、逐车参数、逐站日程和学生时间。

运行环境：Python 3.11及以上，依赖见 requirements.txt。
安装：python -m pip install -r requirements.txt
核验与出图（已有全部保存解，不需要重新优化）：python report_address_density.py
测试：python -m unittest -v test_address_density test_two_stage
重新执行或核验并恢复主实验：python address_density_experiment.py
重新执行或核验并恢复更长搜索：python baseline_budget_check.py

若需要从头重新求解，可在解压出的副本中将 results/address_density 移到备份目录，
再依次运行主实验、更长搜索、报告。保留原目录时会读取参数一致的保存解。
默认两个计算进程。不同区域/人数/生成参数请另设主实验 --output 目录；
更长搜索脚本默认对应本包的标准输出目录。

中文图形需中文字体。默认检测macOS Arial Unicode或Linux Noto/WenQuanYi。
可通过环境变量 SBRP_FONT 指定本机中文ttf/ttc文件。
file_sha256.json可用于核对包内文件是否变化。
'''
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p,name in files:z.write(p,arcname=name)
        z.writestr('运行说明.txt',readme)
        z.writestr('file_sha256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for name,sha in manifest.items():assert hashlib.sha256(z.read(name)).hexdigest()==sha
        print('VERIFIED_ARCHIVE',archive,'files',len(z.namelist()),'bytes',archive.stat().st_size)


if __name__=='__main__':main()
