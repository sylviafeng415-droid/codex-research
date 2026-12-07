"""Aggregate saved walking-cap results without rerunning route optimization."""
import argparse,csv,hashlib,json,math,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DEFAULT_SOURCE=ROOT/'results/walk_radius_unrestricted_178_20261207'
DEFAULT_OUT=ROOT/'results/walk_radius_statistics_20261207'

def read_csv(path,numeric,text):
    with path.open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    for row in rows:
        for key in numeric:row[key]=float(row[key])
        for key in text:row[key]=str(row[key])
    return rows

def quantile(values,q):
    values=sorted(values)
    if not values:return None
    position=(len(values)-1)*q;low=math.floor(position);high=math.ceil(position)
    return values[low]+(values[high]-values[low])*(position-low)

def csv_write(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def travel_stats(rows):
    if not rows:return {k:None for k in ['平均走行_m','最大走行_m','P95走行_m','走行标准差_m','平均走行_min','最大走行_min','平均乘车_min','最大乘车_min','P95乘车_min','平均出行_min','最大出行_min','P95出行_min','出行标准差_min']}
    mean=lambda key:statistics.mean(r[key] for r in rows)
    maximum=lambda key:max(r[key] for r in rows)
    return dict(平均走行_m=mean('走行距离_m'),最大走行_m=maximum('走行距离_m'),P95走行_m=quantile([r['走行距离_m'] for r in rows],.95),
        走行标准差_m=statistics.pstdev(r['走行距离_m'] for r in rows),平均走行_min=mean('走行_min'),最大走行_min=maximum('走行_min'),
        平均乘车_min=mean('乘车_min'),最大乘车_min=maximum('乘车_min'),P95乘车_min=quantile([r['乘车_min'] for r in rows],.95),
        平均出行_min=mean('通勤_min'),最大出行_min=maximum('通勤_min'),P95出行_min=quantile([r['通勤_min'] for r in rows],.95),
        出行标准差_min=statistics.pstdev(r['通勤_min'] for r in rows))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,default=DEFAULT_SOURCE);p.add_argument('--output',type=Path,default=DEFAULT_OUT)
    p.add_argument('--source-ref',default='eee92eb97aee01b498104eae07d1c999a02036b9');a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    design=json.loads((a.source/'design.json').read_text())
    cost_parameters=design['cost_parameters'];fixed_cost=cost_parameters['fixed_per_bus_trip'];per_km=cost_parameters['variable_per_km']
    student_numeric=['走行上限_m','上车点','上车点人数','走行距离_m','走行_min','乘车_min','通勤_min']
    pupils=read_csv(a.source/'学生走行与乘车.csv',student_numeric,['选中布局','学生编号','线路','学校'])
    for row in pupils:
        row['走行上限_m']=int(row['走行上限_m']);row['上车点']=int(row['上车点']);row['上车点人数']=int(row['上车点人数'])
        row['接送方式']='门到门' if row['上车点人数']==1 else '集合站'
        row['个人上限合规']=row['个人上限合规']=='True'
        assert row['上车点人数']>=1 and row['个人上限合规']
        assert row['走行距离_m']<=row['走行上限_m']+1e-6
        assert abs(row['通勤_min']-row['走行_min']-row['乘车_min'])<1e-8
    with (a.source/'逐车运行参数.csv').open(encoding='utf-8-sig',newline='') as f:raw_vehicles=list(csv.DictReader(f))
    vehicle_text={'选中布局','线路','上车顺序','学校顺序'}
    vehicles=[{k:(v if k in vehicle_text else float(v)) for k,v in r.items()} for r in raw_vehicles]
    for row in vehicles:row['走行上限_m']=int(row['走行上限_m'])
    original=json.loads((a.source/'summary.json').read_text())
    caps=sorted({r['走行上限_m'] for r in pupils});assert len(caps)==9
    base={r['学生编号']:r for r in pupils if r['走行上限_m']==0}
    for row in pupils:row['相对门到门出行差_min']=row['通勤_min']-base[row['学生编号']]['通勤_min']
    summaries=[];groups=[];id_sets=[]
    for cap in caps:
        s=[r for r in pupils if r['走行上限_m']==cap];v=[r for r in vehicles if r['走行上限_m']==cap];prior=next(r for r in original if r['distance_cap_m']==cap)
        assert len(s)==178 and len({r['学生编号'] for r in s})==178
        id_sets.append(set(r['学生编号'] for r in s));assert id_sets[-1]==id_sets[0]
        assert len({r['线路'] for r in v})==len(v) and sum(r['服务人数_人'] for r in v)==178
        assert all(r['服务人数_人']<=r['容量_人'] and r['线路总时间_min']<=30+1e-6 for r in v)
        for row in v:
            served=[r for r in s if r['线路']==row['线路']];assert len(served)==row['服务人数_人']
        door=[r for r in s if r['接送方式']=='门到门'];collect=[r for r in s if r['接送方式']=='集合站']
        total_cost=sum(r['运营成本_元'] for r in v);km=sum(r['行驶距离_km'] for r in v)
        assert len(collect)==prior['collection_students'] and len(door)==prior['home_pickups']
        assert abs(total_cost-prior['operator_cost'])<1e-6 and abs(km-prior['fleet_distance_km'])<1e-6
        assert abs(total_cost-fixed_cost*len(v)-per_km*km)<1e-6
        stats=travel_stats(s)
        assert abs(stats['平均出行_min']-prior['mean_commute_min'])<1e-8 and abs(stats['最大出行_min']-prior['max_individual_commute_min'])<1e-8
        summaries.append(dict(走行上限_m=cap,学生总数=178,门到门人数=len(door),集合站人数=len(collect),集合站人数占比=len(collect)/178,
            实际步行人数=sum(r['走行距离_m']>1e-6 for r in s),零走行人数=sum(r['走行距离_m']<=1e-6 for r in s),
            集合站数=len({r['上车点'] for r in collect}),到户点数=len({r['上车点'] for r in door}),上车点总数=len({r['上车点'] for r in s}),
            实际用车数=len(v),车队里程_km=km,运营成本_假定元=total_cost,平均每车成本_假定元=total_cost/len(v),平均每生成本_假定元=total_cost/178,
            容量利用率=178/sum(r['容量_人'] for r in v),里程加权装载率=sum(r['里程加权装载率']*r['行驶距离_km'] for r in v)/km,
            最低单车上座率=min(r['峰值装载率'] for r in v),平均线路时间_min=statistics.mean(r['线路总时间_min'] for r in v),
            最长线路时间_min=max(r['线路总时间_min'] for r in v),最长线路_km=max(r['行驶距离_km'] for r in v),
            **stats,通勤缩短人数=sum(r['相对门到门出行差_min']< -1e-6 for r in s),通勤增加人数=sum(r['相对门到门出行差_min']>1e-6 for r in s),
            通勤基本不变人数=sum(abs(r['相对门到门出行差_min'])<=1e-6 for r in s)))
        for mode in ['门到门','集合站']:
            subset=[r for r in s if r['接送方式']==mode]
            groups.append(dict(走行上限_m=cap,接送方式=mode,学生人数=len(subset),学生占比=len(subset)/178,**travel_stats(subset)))
    definitions=[
        ('实验范围','同一178名普通学生；25座、线路≤30分钟，取消线路长度和上车站数限制。仅统计既有已求得线路，不重新优化。'),
        ('门到门人数','所分配上车点服务人数为1的学生数。'),
        ('集合站人数','所分配上车点服务人数不少于2的学生数；走行距离为0也可能属于集合站。'),
        ('平均每车成本','方案总运营成本÷实际投入车辆数。单程早高峰车次口径，不是全天成本或178辆车队上限的平均。'),
        ('成本归属',f'固定成本{fixed_cost:g}元/车次，里程成本{per_km:g}元/km。同一车可同时接送到户与集合学生，费用按完整方案/实际车辆统计，不无依据地分摊到上车方式。'),
        ('走行距离','每人住宅到所分配站点的曼哈顿距离，单位米；总体平均含零走行学生。'),
        ('乘车时间','本人上车站到达至本校下客服务结束，含上下客及车内停站服务，单位分钟。'),
        ('出行时间','个人走行分钟＋个人乘车含服务分钟。最大出行取逐人合计的最大值，不把最大走行和最大乘车直接相加。'),
        ('时间约束','线路≤30分钟约束与学生总出行时间不同；含走行的最大出行可以超过30分钟。'),
        ('容量利用率','全部学生数÷全部实际车辆可用座位数；与里程加权装载率分别统计。'),
        ('P95与标准差','P95采用线性插值分位数，标准差采用总体标准差；本轮单一合成样本，不作统计显著性推断。'),
        ('空分组','0米方案没有集合站学生；其组内平均和最大值不适用，CSV为空，工作簿显示n.a.。'),
        ('数据更新','工作簿统计公式可对保存的明细重算。改变规划参数或走行上限后，需重新运行路径规划，不能只修改表格标签。'),
        ('来源',f'GitHub引用{a.source_ref}，{a.source.name}逐生/逐车记录。具体输入SHA-256保存在验证记录中。')
    ]
    for name,rows in [('方案分析汇总',summaries),('接送方式分组统计',groups),('学生分析明细',pupils)]:
        csv_write(a.output/(name+'.csv'),rows)
    hashes={name:hashlib.sha256((a.source/name).read_bytes()).hexdigest() for name in ['学生走行与乘车.csv','逐车运行参数.csv','summary.json']}
    payload=dict(summary=summaries,groups=groups,students=pupils,vehicles=vehicles,definitions=[dict(指标=k,统计口径=v) for k,v in definitions],
                 source_ref=a.source_ref,source_commit=a.source_ref if len(a.source_ref)==40 else None,
                 source_repository_path='two_stage_sbrp/results/'+a.source.name,cost_parameters=cost_parameters,source_sha256=hashes)
    (a.output/'workbook_data.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    validation=dict(scenarios=9,students_per_scenario=178,student_records=len(pupils),vehicle_records=len(vehicles),groups=len(groups),
        unique_ids_and_coverage_passed=True,door_plus_collection_equals_178=True,vehicle_cost_reconciliation_passed=True,
        maximum_commute_computed_per_student=True,no_rerouting_performed=True,cost_parameters=cost_parameters,input_sha256=hashes)
    (a.output/'statistics_validation.json').write_text(json.dumps(validation,indent=2)+'\n')
    lines=['# 走行上限方案的分析指标汇总','','本表直接核对既有逐生与逐车记录，没有重新排线。','',
        '| 上限m | 门到门人数 | 集合站人数 | 车辆 | 运营成本 | 平均每车成本 | 平均走行m | 最大走行m | 平均出行min | 最大出行min |',
        '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in summaries:
        lines.append(f"| {r['走行上限_m']} | {r['门到门人数']} | {r['集合站人数']} | {r['实际用车数']} | {r['运营成本_假定元']:.2f} | {r['平均每车成本_假定元']:.2f} | {r['平均走行_m']:.2f} | {r['最大走行_m']:.2f} | {r['平均出行_min']:.2f} | {r['最大出行_min']:.2f} |")
    lines+=['','## 指标口径','']+[f'- {k}：{v}' for k,v in definitions]
    (a.output/'分析指标说明.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(validation,ensure_ascii=False))
if __name__=='__main__':main()

