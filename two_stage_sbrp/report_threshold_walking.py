"""Walking-distance audit of the saved cluster-threshold experiment; no rerouting."""
from __future__ import annotations
import csv,hashlib,json,os
from pathlib import Path
import numpy as np
from two_stage import ROOT,csv_write
from address_density_experiment import save_json
from report_address_density import FONT
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

SOURCE_OUT=ROOT/'results/cluster_threshold_25'
OUT=ROOT/'results/cluster_threshold_walking'
EPS=1e-7


def walking_statistics(rows):
    d=np.array([r['走行距离_m'] for r in rows],dtype=float);t=np.array([r['走行时间_min'] for r in rows],dtype=float)
    positive=d[d>EPS]
    return dict(学生人数=len(rows),实际走行人数=len(positive),零距离人数=int((d<=EPS).sum()),
        总走行_人km=float(d.sum()/1000),全体平均_m=float(d.mean()),走行者平均_m=float(positive.mean()) if len(positive) else None,
        全体中位数_m=float(np.median(d)),全体P85_m=float(np.percentile(d,85)),全体P95_m=float(np.percentile(d,95)),
        走行者P95_m=float(np.percentile(positive,95)) if len(positive) else None,最长走行_m=float(d.max()),
        超过300m人数=int((d>300+EPS).sum()),超过500m人数=int((d>500+EPS).sum()),超过600m人数=int((d>600+EPS).sum()),
        超过500m比例=float((d>500+EPS).mean()),全体平均走行_min=float(t.mean()),最长走行_min=float(t.max()))


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    design=json.loads((SOURCE_OUT/'design.json').read_text());results=json.loads((SOURCE_OUT/'all_threshold_results.json').read_text())
    summaries=[];students=[];clusters=[];fingerprints={};by_layout={};unique_count=0
    for item in design['populations']:
        folder=SOURCE_OUT/item['label'];population=json.loads((folder/'population.json').read_text());pupils=population['students']
        fingerprints[str((folder/'population.json').relative_to(ROOT))]=hashlib.sha256((folder/'population.json').read_bytes()).hexdigest()
        for stat in population['cluster_statistics']:clusters.append(dict(样本=item['label'],**stat))
        layouts=sorted(set(r['layout'] for r in results if r['label']==item['label']))
        for layout in layouts:
            case=folder/layout;inst=json.loads((case/'instance.json').read_text())
            with (case/'selected/学生时间.csv').open(encoding='utf-8-sig',newline='') as stream:schedule=list(csv.DictReader(stream))
            timetable={int(r['student_id']):r for r in schedule};assert len(timetable)==len(pupils)==178
            thresholds=[r['threshold'] for r in results if r['label']==item['label'] and r['layout']==layout]
            details=[]
            for i,p in enumerate(pupils):
                node=inst['assignment'][i];stop=inst['stops'][node];assert i in stop['students'];saved=timetable[p['id']]
                distance=abs(p['x']-stop['x'])+abs(p['y']-stop['y'])
                if distance<=EPS:distance=0.
                walking_s=distance/p['walking_speed']
                assert abs(walking_s-float(saved['walking_s']))<1e-6
                assert abs(distance-float(saved['walking_s'])*p['walking_speed'])<1e-6
                assert walking_s<=p['walking_limit_s']+1e-6
                original_cluster=population['cluster_assignment'][i];cluster=population['clusters'][original_cluster]
                row=dict(样本=item['label'],物理布局=layout,对应人数门槛=','.join(map(str,thresholds)),学生编号=str(p['id']),学校=str(p['school']),
                    线路=f"V{int(saved['vehicle'])+1:02d}",上车站=f'P{node}',原候选簇=f'C{original_cluster+1:02d}',原簇人数=len(cluster['students']),
                    上车方式='集合站' if len(stop['students'])>1 else '家门口',实际走行=distance>EPS,
                    走行距离_m=distance,走行时间_min=walking_s/60,走行速度_m每s=p['walking_speed'],个人距离上限_m=p['walking_limit_s']*p['walking_speed'],
                    住宅x_m=p['x'],住宅y_m=p['y'],站点x_m=stop['x'],站点y_m=stop['y'])
                details.append(row)
            stats=walking_statistics(details)
            for r in results:
                if r['label']==item['label'] and r['layout']==layout:
                    assert abs(stats['全体平均走行_min']-r['mean_walk_min'])<1e-8
                    summaries.append(dict(样本=item['label'],人数门槛=r['threshold'],集合接送人数=r['cluster_students'],门到门人数=r['home_students'],**stats))
            by_layout[(item['label'],layout)]=details;students.extend(details);unique_count+=1
            for file in [case/'instance.json',case/'selected/学生时间.csv']:
                fingerprints[str(file.relative_to(ROOT))]=hashlib.sha256(file.read_bytes()).hexdigest()
    order={item['label']:i for i,item in enumerate(design['populations'])};summaries.sort(key=lambda r:(order[r['样本']],r['人数门槛']))
    # Since the original centers and membership are fixed, increasing m can
    # only retain a pupil's same walk or replace it with zero.
    for item in design['populations']:
        local=[r for r in results if r['label']==item['label']]
        distances=[]
        for r in sorted(local,key=lambda r:r['threshold']):
            distances.append({x['学生编号']:x['走行距离_m'] for x in by_layout[(item['label'],r['layout'])]})
        assert all(all(b[k]<=a[k]+EPS for k in a) for a,b in zip(distances,distances[1:]))
    for name,rows in [('走行距离门槛汇总',summaries),('逐学生走行距离',students),('原候选簇走行距离',clusters)]:
        save_json(OUT/f'{name}.json',rows);csv_write(OUT/f'{name}.csv',rows)
    for file in [SOURCE_OUT/'design.json',SOURCE_OUT/'all_threshold_results.json']:
        fingerprints[str(file.relative_to(ROOT))]=hashlib.sha256(file.read_bytes()).hexdigest()
    validation=dict(unique_layouts=unique_count,student_distances_audited=len(students),threshold_summaries=len(summaries),
        coordinates_vs_time_times_speed=True,walking_time_matches_previous_results=True,personal_10_minute_limit_checked=True,
        individual_walk_nonincreasing_with_threshold=True,rerouting_performed=False,source_sha256=fingerprints)
    save_json(OUT/'validation.json',validation)
    original=[r for r in summaries if r['样本']=='original'];fig,axes=plt.subplots(1,3,figsize=(13,4),layout='constrained')
    x=[r['人数门槛'] for r in original]
    for key,label,color in [('全体平均_m','全体平均','#336B87'),('走行者平均_m','实际走行者平均','#CA7B3A')]:
        axes[0].plot(x,[r[key] if r[key] is not None else np.nan for r in original],'o-',label=label,color=color)
    axes[0].set_ylabel('走行距离 / m',fontproperties=FONT);axes[0].legend(prop=FONT)
    for key,label,color in [('全体P95_m','全体P95','#336B87'),('最长走行_m','最长个体','#CA7B3A')]:
        axes[1].plot(x,[r[key] for r in original],'o-',label=label,color=color)
    axes[1].set_ylabel('走行距离 / m',fontproperties=FONT);axes[1].legend(prop=FONT)
    axes[2].bar(x,[r['超过500m人数'] for r in original],color='#336B87');axes[2].set_ylabel('走行超过500m的学生数 / 人',fontproperties=FONT)
    for ax in axes:ax.set_xticks(x);ax.set_xlabel('候选簇人数门槛m',fontproperties=FONT);ax.grid(axis='y',alpha=.15)
    fig.suptitle('原始178名学生的走行距离统计\n全体均值含零距离学生；无人走行时，走行者均值不适用',fontproperties=FONT,fontsize=13)
    fig.savefig(OUT/'学生走行距离_门槛对比.png',dpi=160,bbox_inches='tight');plt.close(fig)
    params=[['统计对象','上一轮25座门槛实验的原始样本和两组验证样本，未重新排线'],['距离公式','|住宅x−站点x|+|住宅y−站点y|，单位m，与原模型一致'],
        ['距离性质','局部坐标曼哈顿距离代理，不是真实道路步行最短路'],['计数单位','单程住宅到上车站点；不含下车后校门步行、返程或往返翻倍'],
        ['校验方法','坐标直接计算距离，与保存的走行秒数×个人速度逐人比较'],['全体均值','所有178名学生含零距离者'],['走行者均值','只计算距离大于0者；无人走行时留空，表示不适用'],
        ['零距离与接送方式','集合站可能恰好位于某学生住宅；实际走行人数不必等于集合接送人数'],['分位数','全体P85/P95包含零距离者；走行者P95另列，均采用线性插值'],
        ['约束','上一轮是10分钟走行时间上限，不是统一500m或600m距离上限'],['速度与对应距离上限','1.0621/1.08/1.2333 m/s，对应637.26/648/739.98m'],
        ['总走行单位','人km，为全体学生单程走行距离之和，不是车队里程'],['目标含义','原目标已计走行时间d_i/v_i；本轮仅增加距离统计，未改变目标或求解结果'],
        ['实际走行判断','距离小于等于1e-7m按数值零处理'],['核验范围',f'{unique_count}种物理布局，{len(students)}条学生距离，{len(summaries)}份门槛汇总']]
    save_json(OUT/'统计口径.json',[dict(参数=a,说明=b) for a,b in params])
    lines=['# 上一轮人数门槛实验：学生走行距离补充统计','',
        '距离由保存的住宅与站点坐标直接重算，并逐人核对走行时间×个人速度。不重新求解，原线路和费用保持原结果。',
        '本轮统计单程住宅至上车站点的局部曼哈顿代理距离，并非真实道路步行最短路。',
        '原目标已经考虑走行时间d_i/v_i，因此此前并非未考虑走行；当前补充以米表示的分析指标。','',
        '|门槛m|实际走行人数|全体平均m|走行者平均m|全体P95 m|最长m|超过500m人数|',
        '|---:|---:|---:|---:|---:|---:|---:|']
    for r in original:
        mean='不适用' if r['走行者平均_m'] is None else f"{r['走行者平均_m']:.2f}"
        lines.append(f"|{r['人数门槛']}|{r['实际走行人数']}|{r['全体平均_m']:.2f}|{mean}|{r['全体P95_m']:.2f}|{r['最长走行_m']:.2f}|{r['超过500m人数']}|")
    lines+=['','## 解释',
        '门槛提高时，全体平均距离必然不增加：每名学生要么沿用原集合站，要么改为在家上车。但实际走行者平均距离不一定下降，因为留下的是不同的学生子群。',
        '全体平均数下降不能代替对最长距离和长距离走行人数的分析；增加门到门还可能提高车辆里程及在车时间，需结合上一轮联合目标判断。',
        '原始样本门槛8时只有8人走行，占全体不足5%，全体P95为0，但仍有5人走行超过500m。应同时查看实际走行者指标和最长个体距离，不能把全体P95为0解读为无人走行。',
        '原约束为每名学生不超过10分钟，三类假设速度分别对应637.26、648和739.98m。因此超过500m不等于原模型违反约束。',
        '集合接送人数包括恰好居住在站点的零走行学生；实际走行人数仅统计正距离学生。无人走行时，走行者均值/P95不适用，导出为空白。',
        f"已核验{unique_count}种物理布局的{len(students)}条学生距离，并生成{len(summaries)}份门槛汇总。",'',
        '## 文件','走行距离门槛汇总.csv：三个样本的全部门槛统计。','逐学生走行距离.csv：每名学生的米数、分钟数、个人速度及住宅/站点坐标。','原候选簇走行距离.csv：原候选簇人数和走行距离。',
        'validation.json：校验结论及源文件SHA256。','复现：python report_threshold_walking.py']
    (OUT/'学生走行距离补充报告.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({k:v for k,v in validation.items() if k!='source_sha256'},ensure_ascii=False))
    print('ORIGINAL',json.dumps(original,ensure_ascii=False))


if __name__=='__main__':main()
