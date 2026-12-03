"""Package the distribution-type experiment with verified saved solutions."""
import hashlib,json,zipfile
from two_stage import ROOT


def main():
    out=ROOT/'results/distribution_types';validation=json.loads((out/'validation.json').read_text())
    assert validation['saved_solutions_checked']==1080
    workbook=ROOT.parent/'outputs/distribution_types_20261127/空间分布类型_校车实验结果.xlsx'
    assert workbook.is_file()
    names=['two_stage.py','factorial_experiment.py','address_density_experiment.py','report_address_density.py',
      'distribution_experiment.py','report_distributions.py','package_distributions.py',
      'test_distribution_experiment.py','test_address_density.py','test_two_stage.py','requirements.txt','data/StudentsFinal.csv']
    files=[(ROOT/name,name) for name in names]
    files.extend((p,str(p.relative_to(ROOT))) for p in sorted(out.rglob('*')) if p.is_file())
    files.append((workbook,workbook.name))
    manifest={name:hashlib.sha256(p.read_bytes()).hexdigest() for p,name in files}
    archive=ROOT/'空间分布类型_完整实验复现包.zip'
    readme='''学生空间分布类型实验（2026-11-27）

比较均匀随机、四团高斯聚集、单条斜向带状。固定147.393033km²矩形，
三处代理校址、校别比例、人数、两种容量与两种接送方式。学生均为模拟生成，
学校归属独立于位置；无真实道路，不代表现实可实施的线路。

每类五套空间样本，50、100、178、300、600、1200人；25/50座，
门到门/集合站点，每套三个排线种子，共1080次求解，全部保存并核验。
参数与具体限制见 results/distribution_types/空间分布类型实验报告.md。
Excel是结果快照，修改单元格不会重新运行算法。
各场景目录保存具体线路、逐车参数、逐站日程和学生时间。

运行环境：Python3.11以上。安装：python -m pip install -r requirements.txt
核验保存解并出图：python report_distributions.py
执行或恢复求解：python distribution_experiment.py
代码测试：python -m unittest -v test_distribution_experiment test_address_density test_two_stage

默认三个计算进程。输入参数完全一致时会恢复保存解；希望从头求解时，
可在解压副本中先将 results/distribution_types 移到备份目录，再执行脚本。
改变参数或生成机制应使用新的 --output 目录；默认报告图使用178人、50座。

绘图需要中文字体，可通过SBRP_FONT环境变量指定ttf/ttc字体文件。
默认尝试macOS Arial Unicode、Linux Noto或WenQuanYi。
file_sha256.json记录打包时每个文件的哈希。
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
