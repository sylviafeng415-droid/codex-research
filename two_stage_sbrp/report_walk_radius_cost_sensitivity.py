"""Export audited cost-sensitivity results and separate repricing from rerouting."""
import argparse,csv,hashlib,json
from pathlib import Path
from two_stage import ROOT,csv_write
from walk_radius_cost_sensitivity import OUT,SOURCE
from walk_radius_unrestricted_experiment import check_walk,save
from time_only_route_solver import make_problem,audit_time_only
from cost_time_solver import search
from report_walk_radius_unrestricted import figures,translated

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=OUT);p.add_argument('--source20',type=Path,default=SOURCE);p.add_argument('--replay',action='store_true');args=p.parse_args();out=args.output
    design=json.loads((out/'design.json').read_text());rows=json.loads((out/'summary.json').read_text())
    comparisons=json.loads((out/'price_comparison.json').read_text());validation=json.loads((out/'validation.json').read_text())
    for name,sha in design['code_sha256'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==sha,name
    parameters=design['cost_parameters'];vehicle_rows=[];student_rows=[];event_rows=[];point_rows=[];checks=[]
    for row in rows:
        cap=row['distance_cap_m'];case=out/row['layout'];instance=json.loads((case/'instance.json').read_text());plan=json.loads((case/'selected/plan.json').read_text())
        metrics,vehicles,students,events=audit_time_only(instance,plan);walks=check_walk(instance,cap)
        assert len(students)==178 and len({r['student_id'] for r in students})==178
        assert abs(metrics['objective']-row['objective'])<1e-6
        assert abs(metrics['operator_cost']-parameters['fixed_per_bus_trip']*metrics['vehicles']-parameters['variable_per_km']*metrics['fleet_distance_km'])<1e-6
        prefix=dict(走行上限_m=cap,选中布局=row['layout']);vehicle_rows.extend(dict(prefix,**v) for v in vehicles)
        by_id={s['id']:(j,s) for j,s in enumerate(instance['students'])}
        for record in students:
            j,_=by_id[record['student_id']]
            student_rows.append(dict(prefix,学生编号=record['student_id'],线路=f"V{record['vehicle']+1:02d}",学校=record['school'],上车点=record['stop'],
                上车点人数=instance['stops'][record['stop']]['load'],走行距离_m=walks[j],走行_min=record['walking_s']/60,
                乘车_min=record['ride_and_service_s']/60,通勤_min=record['commute_s']/60,个人上限合规=walks[j]<=cap+1e-6))
        event_rows.extend(dict(prefix,**e) for e in events)
        for stop in instance['stops']:
            point_rows.append(dict(prefix,上车点=stop['id'],类型='集合' if stop['load']>=2 else '到户',人数=stop['load'],x=stop['x'],y=stop['y'],
                学生编号=' '.join(str(instance['students'][j]['id']) for j in stop['students'])))
        checks.append(dict(cap_m=cap,students=178,max_walk_m=max(walks),max_route_min=metrics['max_route_min'],cost_reconciled=True))
    for name,values in [('运行结果汇总',[translated(r) for r in rows]),('逐车运行参数',vehicle_rows),('学生走行与乘车',student_rows),('逐站日程',event_rows),('站点与学生分配',point_rows)]:
        csv_write(out/(name+'.csv'),values)
    with (args.source20/'学生走行与乘车.csv').open(encoding='utf-8-sig',newline='') as f:old_students=list(csv.DictReader(f))
    old_by={(int(r['走行上限_m']),str(r['学生编号'])):r for r in old_students}
    paired=[]
    for record in student_rows:
        old=old_by[record['走行上限_m'],str(record['学生编号'])]
        paired.append(dict(走行上限_m=record['走行上限_m'],学生编号=record['学生编号'],
            原20元方式='门到门' if int(old['上车点人数'])==1 else '集合站',新5元方式='门到门' if record['上车点人数']==1 else '集合站',
            原20元走行_m=float(old['走行距离_m']),新5元走行_m=record['走行距离_m'],原20元出行_min=float(old['通勤_min']),
            新5元出行_min=record['通勤_min'],出行变化_min=record['通勤_min']-float(old['通勤_min'])))
    csv_write(out/'逐生相对20元方案变化.csv',paired)
    replay=None
    if args.replay:
        case=next(p['layout'] for p in json.loads((out/'partition_receipts.json').read_text()) if p['cap_m']==200 and p['walking_penalty']==0.)
        instance=json.loads((out/case/'instance.json').read_text());_,cp,_=make_problem(instance)
        initial=json.loads((out/case/'initial_plan.json').read_text())['routes'];original=json.loads((out/case/'seed_0.json').read_text())
        run=search(cp,design['beta'],0,design['iterations'],initial_routes=initial)
        for key in ['routes','school_orders','initial','final','history','snapshots','attempted','accepted','parameters']:assert original[key]==run[key],key
        replay=dict(layout=case,seed=0,deterministic_fields_exact=True,formal_runs_replayed=1,full_study_rerun=False)
        save(out/'replay_validation.json',replay)
    save(out/'report_audit.json',dict(scenarios=checks,vehicle_records=len(vehicle_rows),student_records=len(student_rows),all_178_preserved=True,
        individual_walk_limits_passed=True,cost_formula='100K+5D',source_code_hashes_match=True,replay=replay))
    figures(out,design,rows)
    lines=['# 车辆可变里程成本5元/km：重新优化与统计','',
        '固定每车次成本100元、25座、30分钟线路时限、β=0.5与走行权重1保持不变。原178人、九档个人最大走行距离及14种物理布局不变。线路长度和站点数量仍不设上限，未增加个体出行增量限制。','',
        '新目标J5=100K+5D+0.5Σ(学生乘车含服务分钟+走行分钟)。总成本包含固定成本，不能将原总成本除以4。','',
        f"对原14布局各用3种子、5000步运行{validation['new_searches']}次新搜索。保留原20元方案及快照作新系数下的热启动和可行候选；新旧路线形成同一个候选池，再分别按20元与5元评估学校顺序及目标。20元公共池结果是重新评分选优，不是另做42次20元搜索。",'',
        '## 新5元系数方案','',
        '| 上限m | 门到门人数 | 集合站人数 | 用车数 | 车队km | 总成本 | 每车成本 | 平均走行m | 最大走行m | 平均出行min | 最大出行min |',
        '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| {r['distance_cap_m']} | {r['home_pickups']} | {r['collection_students']} | {r['vehicles']} | {r['fleet_distance_km']:.2f} | {r['operator_cost']:.2f} | {r['operator_cost']/r['vehicles']:.2f} | {r['mean_walk_m']:.2f} | {r['max_walk_m']:.2f} | {r['mean_commute_min']:.2f} | {r['max_individual_commute_min']:.2f} |")
    lines+=['','## 历史价格与重新优化的分解','','“只改价”为保持旧线路及学校访问顺序，成本改为100K旧+5D旧；“新5元”重新排线且重新选择布局；“公共池20元”与新5元使用完全相同的路线候选集合，便于区分追加搜索与权重变化。','',
        '| 上限m | 历史20元成本 | 旧线路只改价成本 | 新5元成本 | 历史20元车数 | 新5元车数 | 历史20元平均出行min | 新5元平均出行min |',
        '|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in comparisons:
        lines.append(f"| {r['cap_m']} | {r['historical20_cost']:.2f} | {r['same_itinerary_repriced5_cost']:.2f} | {r['new5_cost']:.2f} | {r['historical20_vehicles']} | {r['new5_vehicles']} | {r['historical20_mean_commute']:.2f} | {r['new5_mean_commute']:.2f} |")
    lines+=['','公共池比较完整数据见price_comparison.csv、common20_summary.json；逐生相对20元方案变化.csv按相同学生ID对照，不能仅用总体平均时间判断个体体验。','',
        f"九档各覆盖178人，{len(vehicle_rows)}条逐车记录、{len(student_rows)}条学生-场景记录均复核个人走行距离、25座与线路30分钟。最大总出行含走行，可以超过30分钟线路时限。",'',
        '合成地址、代理学校坐标、曼哈顿距离、假定费用及有限启发式候选的限制继续适用，没有证明全局最优，也不把100/150/200m视为实证安全标准。','',
        '复现：先恢复walk_radius_unrestricted_178_20261207完整归档，安装walk_radius_requirements.txt；使用新输出目录运行walk_radius_cost_sensitivity.py --per-km 5 --workers 2，再运行本报告。历史20元结果不覆盖。','',
        '![新成本下的指标](走行上限_运营与学生时间.png)']
    (out/'里程成本5元实验报告.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(scenarios=9,vehicle_records=len(vehicle_rows),student_records=len(student_rows),replay=replay)))
if __name__=='__main__':main()

