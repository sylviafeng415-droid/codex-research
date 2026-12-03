"""Synthetic GE stop consolidation; never substitutes for ArcGIS replication."""
import argparse
import copy
import json
import math
from pathlib import Path
from ortools.sat.python import cp_model
from solve import ROOT, load_data, solve, save_result, write_csv, audit


def select_stops(data, threshold, factor, capacity=15):
    pickups=[p for p,d in data['pairs']]
    model=cp_model.CpModel()
    opened={p:model.NewBoolVar(f'open_{p}') for p in pickups}
    choices={}
    costs={}
    for p in pickups:
        for q in pickups:
            # Entire original demand group assumed resident at its original stop.
            walk=math.ceil(factor*max(data['distance'][p][q],data['distance'][q][p]))
            if data['school'][p]==data['school'][q] and walk<=threshold:
                choices[p,q]=model.NewBoolVar(f'assign_{p}_{q}')
                costs[p,q]=walk
                model.Add(choices[p,q]<=opened[q])
        model.Add(sum(v for (a,b),v in choices.items() if a==p)==1)
    for q in pickups:
        terms=[data['regular'][p]*v for (p,b),v in choices.items() if b==q]
        model.Add(sum(terms)<=capacity*opened[q])
        model.Add(sum(v for (p,b),v in choices.items() if b==q)>=opened[q])
    # Exact lexicographic objective: first stop count, then student-weighted walking.
    weight=sum(data['regular'])*threshold+1
    model.Minimize(weight*sum(opened.values())+sum(data['regular'][p]*costs[p,q]*v for (p,q),v in choices.items()))
    solver=cp_model.CpSolver()
    solver.parameters.max_time_in_seconds=10
    solver.parameters.num_search_workers=1
    solver.parameters.random_seed=0
    status=solver.Solve(model)
    if status not in (cp_model.OPTIMAL,cp_model.FEASIBLE):
        raise RuntimeError('No stop allocation found: '+solver.StatusName(status))
    assignments=[dict(original_pickup=p,retained_pickup=q,students=data['regular'][p],
                      assumed_walk_m=costs[p,q],school=data['school'][p])
                 for (p,q),v in choices.items() if solver.Value(v)]
    # Check assignment independently of the CP-SAT variables.
    assert sorted(a['original_pickup'] for a in assignments)==sorted(pickups)
    for a in assignments:
        assert a['assumed_walk_m']<=threshold
        assert data['school'][a['original_pickup']]==data['school'][a['retained_pickup']]
    loads={q:sum(a['students'] for a in assignments if a['retained_pickup']==q)
           for q in sorted({a['retained_pickup'] for a in assignments})}
    assert all(0<v<=capacity for v in loads.values())
    assert sum(loads.values())==sum(data['regular'])
    return assignments,loads,solver.StatusName(status)


def reduced_data(original,loads):
    destinations=dict(original['pairs'])
    retained=sorted(loads)
    # Keep each destination alias paired with its retained pickup.
    old_nodes=[0]+[destinations[p] for p in retained]+retained
    k=len(retained)
    data=copy.deepcopy(original)
    data['n']=len(old_nodes)
    for key in ['distance','duration']:
        data[key]=[[original[key][i][j] for j in old_nodes] for i in old_nodes]
    data['regular']=[0]*(k+1)+[loads[p] for p in retained]
    data['wheelchair']=[0]*data['n']
    data['model_regular']=[0]+[-loads[p] for p in retained]+[loads[p] for p in retained]
    data['model_wheelchair']=[0]*data['n']
    data['pairs']=[[k+1+i,1+i] for i in range(k)]
    data['school']={i:original['school'][node] for i,node in enumerate(old_nodes) if node}
    return data,old_nodes


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds',type=float,default=10)
    parser.add_argument('--factor',type=float,default=1.3)
    parser.add_argument('--thresholds',type=int,nargs='+',default=[0,200,400,805])
    parser.add_argument('--output',type=Path,default=ROOT/'results/assumed_stops')
    args=parser.parse_args()
    if args.factor<=0 or args.seconds<=0 or any(t<0 for t in args.thresholds):
        parser.error('Invalid limits')
    original=load_data('GE','paper')
    args.output.mkdir(parents=True,exist_ok=True)
    summary=[]
    for threshold in args.thresholds:
        print(f'Start assumed walk limit {threshold} m',flush=True)
        assignments,loads,status=select_stops(original,threshold,args.factor)
        data,mapping=reduced_data(original,loads)
        folder=args.output/f'walk_{threshold}'
        folder.mkdir(exist_ok=True)
        result=solve(data,args.seconds)
        result['scope']='SYNTHETIC_GE_STOP_CONSOLIDATION; original homes assumed at original pickup nodes'
        result['node_mapping_to_original']=mapping
        result['assumptions']=dict(walking_proxy='ceil(factor * max(driving_distance_ab, driving_distance_ba))',
                                   factor=args.factor,threshold_m=threshold,stop_capacity=15,
                                   same_school_only=True,whole_original_groups=True)
        save_result(data,result,folder)
        write_csv(folder/'assignments.csv',assignments)
        (folder/'stop_selection.json').write_text(json.dumps(dict(status=status,assignments=assignments,
                retained_loads=loads,node_mapping_to_original=mapping,assumptions=result['assumptions']),indent=2))
        if result['status']!='FEASIBLE_HEURISTIC':
            summary.append(dict(walk_limit_m=threshold,stops=len(loads),routing_status=result['status']))
            continue
        checks,_=audit(data,result)
        assert checks['passed']
        summary.append(dict(walk_limit_m=threshold,stops=len(loads),students=sum(loads.values()),
            assumed_mean_walk_m=sum(a['students']*a['assumed_walk_m'] for a in assignments)/sum(loads.values()),
            assumed_max_walk_m=max(a['assumed_walk_m'] for a in assignments),
            distance_km=checks['total_distance_m']/1000,time_min=checks['total_duration_s']/60,
            vehicles=checks['used_vehicles'],selection_status=status,audit_passed=True))
    (args.output/'summary.json').write_text(json.dumps(summary,indent=2))
    # All rows share the same schema in successful experiments.
    if all('audit_passed' in row for row in summary):
        write_csv(args.output/'summary.csv',summary)
    lines=['# 假设条件下的 GE 站点合并试验','',
      '本试验为方法验证，不是论文 ArcGIS 选站结果的复现，也不是现实可实施方案。', '',
      '假设：114 名 GE 学生分成原始 57 个上车需求组，每组住址假定为原站点；只允许在原站点中选站，同校需求可整体迁移、不拆组；每站容量 15 人。', '',
      f'假设步行距离 = 向上取整({args.factor} × 两方向驾驶距离的较大值)。这只是人为构造的成本，不是真实步行距离，也不能保证现实步行可达或安全。0 m 方案用于与其他方案同预算比较。', '',
      f'先用 CP-SAT 最小化站点数、再最小化学生加权假设步行距离（严格词典序）；选站限时 10 秒。然后使用 paper 模型重新排线，每方案 {args.seconds:g} 秒。站点优化与排线分阶段，未做联合全局优化；更少站点不保证更短线路。', '',
      '|假设步行上限 m|站点数|平均假设步行 m|总里程 km|总时间 min|车辆|选站状态|',
      '|---:|---:|---:|---:|---:|---:|---|']
    for r in summary:
        if 'audit_passed' in r:
            lines.append(f"|{r['walk_limit_m']}|{r['stops']}|{r['assumed_mean_walk_m']:.1f}|{r['distance_km']:.3f}|{r['time_min']:.2f}|{r['vehicles']}|{r['selection_status']}|")
        else:
            lines.append(f"|{r['walk_limit_m']}|{r['stops']}|—|—|—|—|排线未找到解|")
    lines+=['','每组目录含 assignments.csv（原组→新站点）、stop_selection.json、路径 JSON/CSV 和原始节点映射。路径与分配已分别核对。审查本试验时需按映射重建缩减数据，不能直接用面向原始 57 请求的 audit_results.py 核查缩减后的结果。', '',
      '当前没有可靠的 Mixed 场景全部学生类型映射，因此没有移动任何 SE/D2D 地址，也没有尝试混乘站点合并。扩展时必须固定所有 SE 上门接送点、禁止轮椅学生步行；GE 可分配到同路线的 SE 固定点，但须先补齐映射。', '',
      '后续应补真实学生—站点对应关系与步行路网；随后以路网最短步行距离替换代理距离，并核查路口、过街、站点安全与可停靠性。805 m 为约 0.5 英里的取整情景参数，并非已验证的实际服务标准。', '',
      '运行：`.venv/bin/python assumed_stop_optimization.py --seconds 10`。结果仅在上述假设、预算、车辆与求解器版本下成立。']
    (args.output/'假设站点优化报告.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(summary,indent=2),flush=True)


if __name__=='__main__':
    main()
