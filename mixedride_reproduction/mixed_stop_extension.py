"""Mixed stop sensitivity with explicitly assumed student-type identification."""
import argparse,copy,json,math
from pathlib import Path
from ortools.sat.python import cp_model
from solve import ROOT,load_data,solve,save_result,write_csv,audit


def components(data,policy):
    fixed={};mobile={};wc={}
    for p,d in data['pairs']:
        r,w=data['regular'][p],data['wheelchair'][p]
        if policy=='conservative':
            protected=data['school'][p]!='15881'
            fr=r if protected else 0
        else:
            protected=116<=p<=147 or 199<=p<=230
            fr=1 if protected and not w else 0
        if protected:
            fixed[p]=fr;wc[p]=w
        if r-fr:mobile[p]=r-fr
    assert sum(fixed.values())+sum(mobile.values())==166
    assert sum(wc.values())==12
    if policy=='ordered_blocks_assumption':assert sum(fixed.values())==52
    return fixed,wc,mobile


def allocate(data,policy,threshold,factor):
    fixed,wc,mobile=components(data,policy)
    candidates=[p for p,d in data['pairs']]
    model=cp_model.CpModel();opened={q:model.NewBoolVar(f'o{q}') for q in candidates}
    for q in fixed:model.Add(opened[q]==1)
    arcs={};cost={}
    for p,count in mobile.items():
        for q in candidates:
            walk=math.ceil(factor*max(data['distance'][p][q],data['distance'][q][p]))
            if data['school'][p]==data['school'][q] and walk<=threshold:
                arcs[p,q]=model.NewBoolVar(f'a{p}_{q}');cost[p,q]=walk
                model.Add(arcs[p,q]<=opened[q])
        model.Add(sum(v for (a,b),v in arcs.items() if a==p)==1)
    for q in candidates:
        students=sum(mobile[p]*v for (p,b),v in arcs.items() if b==q)
        model.Add(students+fixed.get(q,0)+wc.get(q,0)<=15*opened[q])
        if q not in fixed:model.Add(sum(v for (p,b),v in arcs.items() if b==q)>=opened[q])
    model.Minimize((sum(mobile.values())*threshold+1)*sum(opened.values())+sum(mobile[p]*cost[p,q]*v for (p,q),v in arcs.items()))
    solver=cp_model.CpSolver();solver.parameters.max_time_in_seconds=10
    solver.parameters.num_search_workers=1;solver.parameters.random_seed=0
    status=solver.Solve(model)
    if status not in (cp_model.OPTIMAL,cp_model.FEASIBLE):raise RuntimeError(solver.StatusName(status))
    assignments=[dict(source=p,target=q,students=mobile[p],assumed_walk_m=cost[p,q]) for (p,q),v in arcs.items() if solver.Value(v)]
    loads={q:fixed.get(q,0) for q in fixed}
    for a in assignments:loads[a['target']]=loads.get(a['target'],0)+a['students']
    verify_allocation(data,policy,threshold,factor,assignments,loads,wc)
    return assignments,loads,wc,solver.StatusName(status)


def verify_allocation(data,policy,threshold,factor,assignments,loads,wc):
    fixed,expected_wc,mobile=components(data,policy)
    assert wc==expected_wc and set(fixed)<=set(loads)
    assert sorted(a['source'] for a in assignments)==sorted(mobile)
    expected=fixed.copy()
    for a in assignments:
        p,q=a['source'],a['target']
        assert a['students']==mobile[p] and data['school'][p]==data['school'][q]
        walk=math.ceil(factor*max(data['distance'][p][q],data['distance'][q][p]))
        assert a['assumed_walk_m']==walk and walk<=threshold
        expected[q]=expected.get(q,0)+mobile[p]
    assert loads==expected and sum(loads.values())==166 and sum(wc.values())==12
    assert all(loads[q]+wc.get(q,0)<=15 for q in loads)


def reduce(data,loads,wc):
    retained=sorted(loads);dest=dict(data['pairs']);k=len(retained)
    nodes=[0]+[dest[p] for p in retained]+retained
    result=copy.deepcopy(data);result['n']=len(nodes)
    for key in ['distance','duration']:result[key]=[[data[key][a][b] for b in nodes] for a in nodes]
    r=[loads[p] for p in retained];w=[wc.get(p,0) for p in retained]
    result['regular']=[0]*(k+1)+r;result['wheelchair']=[0]*(k+1)+w
    result['model_regular']=[0]+[-v for v in r]+r
    result['model_wheelchair']=[0]+[-v for v in w]+w
    result['pairs']=[[k+1+i,1+i] for i in range(k)]
    result['school']={i:data['school'][p] for i,p in enumerate(nodes) if p}
    return result,nodes


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds',type=float,default=10)
    parser.add_argument('--thresholds',nargs='+',type=int,default=[0,805,2000])
    parser.add_argument('--output',type=Path,default=ROOT/'results/mixed_stop_extension')
    args=parser.parse_args()
    if args.seconds<=0 or any(v<0 for v in args.thresholds):parser.error('Invalid limits')
    source=load_data('Mixed','paper');args.output.mkdir(parents=True,exist_ok=True);rows=[]
    for policy in ['conservative','ordered_blocks_assumption']:
        for threshold in args.thresholds:
            print('START',policy,threshold,flush=True)
            assignments,loads,wc,status=allocate(source,policy,threshold,1.3)
            data,mapping=reduce(source,loads,wc)
            result=solve(data,args.seconds)
            result['scope']='SYNTHETIC MIXED STOP EXPERIMENT; SE mapping not verified'
            result['policy']=policy;result['node_mapping_to_original']=mapping
            folder=args.output/f'{policy}_{threshold}';folder.mkdir(exist_ok=True)
            save_result(data,result,folder);write_csv(folder/'GE_assignments.csv',assignments)
            config=dict(policy=policy,threshold_m=threshold,factor=1.3,assignments=assignments,
                        regular_loads=loads,wheelchair_loads=wc,selection_status=status,node_mapping=mapping)
            (folder/'selection.json').write_text(json.dumps(config,indent=2))
            # Reopen saved paths and configuration, reconstruct data and audit again.
            c=json.loads((folder/'selection.json').read_text())
            lr={int(k):v for k,v in c['regular_loads'].items()};lw={int(k):v for k,v in c['wheelchair_loads'].items()}
            verify_allocation(source,policy,threshold,1.3,c['assignments'],lr,lw)
            rebuilt,_=reduce(source,lr,lw)
            saved=json.loads((folder/'paper_Mixed.json').read_text())
            if saved['status']=='FEASIBLE_HEURISTIC':
                checks,_=audit(rebuilt,saved);assert checks['passed']
                rows.append(dict(policy=policy,threshold_m=threshold,stops=len(loads),students=178,
                    fixed_stops=len(components(source,policy)[0]),vehicles=checks['used_vehicles'],
                    distance_km=checks['total_distance_m']/1000,time_min=checks['total_duration_s']/60,
                    maximum_assumed_GE_walk_m=max(a['assumed_walk_m'] for a in assignments),
                    selection_status=status,audit_passed=True))
            else: rows.append(dict(policy=policy,threshold_m=threshold,status=saved['status']))
    (args.output/'summary.json').write_text(json.dumps(rows,indent=2))
    if all('audit_passed' in row for row in rows):write_csv(args.output/'summary.csv',rows)
    lines=['# 混乘站点优化扩展（2026-11-25）','',
      '本轮从 GE 扩展到 Mixed：原始 115 个接送需求、166 名普通座位学生和 12 名轮椅学生；候选车队按 paper 模型提供 14 辆。没有改变原始数据和此前结果。','',
      '## 识别证据与映射假设','',
      '对 SE 与 Mixed 数据中同校节点，使用到 20259、20517 两所学校的双向驾驶距离及时间组成指纹进行精确匹配，64 个 SE 节点均未找到完全一致的 Mixed 候选。不能据此声称已找回真实身份映射，也没有把近似匹配当作确认。','',
      '- conservative：固定 20259、20517 的全部 89 个节点（包含可能为 GE 的点），只移动纯 GE 学校 15881 的 54 人。此策略保护所有混合/SE 学校原需求，不需要猜测其中哪些学生为 SE。',
      '- ordered_blocks_assumption：假设 Mixed 原始上车节点 116–147、199–230 是 64 个 SE 地址，每点含 1 名 SE 学生；有轮椅需求时该学生为轮椅乘客，其余为普通座位。其余普通座位需求视作 GE，共拆得 52 名普通座位 SE、12 名轮椅 SE 和 114 名 GE。这种顺序对应只是结构假设，未获得身份或地理证据确认。',
      '- 顺序假设下，20259 的固定点已有 16 名 GE，剩余 GE 为 44 人；论文叙述为 15 和 45。因此不能把本假设标为论文原始分组。','',
      '## 共同规则','',
      '固定点不关闭，SE 需求不迁移；GE 需求可以向同校固定点或其他同校 GE 点迁移。不允许把轮椅学生当成可步行需求。候选仅为原点，原 GE 组不拆分，每站所有上车人数合计不超过 15。这里普通座位包含 GE 与非轮椅 SE，不能仅凭轮椅数为零判断点可移动。',
      '',
      '学生仍假定住在原上车点；假设步行成本 = ceil(1.3 × 两方向驾驶距离较大值)，不是真实步行路网距离。2,000 m 是放宽诊断条件，不是实际服务建议。没有新增路口坐标、真实步行或站点安全验证。',
      '',
      f'选站采用 CP-SAT，限时 10 秒，先最小化保留点数，再最小化学生加权假设步行距离；排线采用 paper 路径模型，每组 {args.seconds:g} 秒。两个阶段分离，不是选站与线路联合全局最优。固定 SE 点能接纳 GE 需求，但本轮仅允许同校分配，尚不包括跨学校共享物理站点。','',
      '## 结果','',
      '|映射策略|假设步行上限 m|保留点数|车辆|里程 km|总时间 min|选站状态|',
      '|---|---:|---:|---:|---:|---:|---|']
    for r in rows:
        if 'audit_passed' in r:
            lines.append(f"|{r['policy']}|{r['threshold_m']}|{r['stops']}|{r['vehicles']}|{r['distance_km']:.3f}|{r['time_min']:.2f}|{r['selection_status']}|")
        else:lines.append(f"|{r['policy']}|{r['threshold_m']}|—|—|—|—|排线未找到解|")
    lines+=['','选站 OPTIMAL 只表示本假设选站模型的最优；线路为限时启发式解。减少站点不保证减少里程，重排线路也可能改变车辆数；所有比较应采用各自同预算 0 m 基线。','',
      '## 检查与复跑','',
      '每组保存 selection.json、GE_assignments.csv、线路/请求/逐站 CSV 与原始节点映射。程序重新读取保存文件，重建缩减矩阵并复核路径，同时检查 GE 唯一分配、人数守恒、固定点保留、SE/轮椅需求不移动、同校限制、站点容量、假设步行上限、车辆两维容量和乘车时限。','',
      '构造性检查验证两种策略的人数拆分、全部轮椅点受保护、删除固定点会触发拒绝。上述检查不证明学生类型假设为真。','',
      '复跑：`.venv/bin/python mixed_stop_extension.py`。如需更多预算可设 `--seconds 60 --output results/mixed_stop_extension_60s`，避免覆盖本轮短时结果。','',
      '下一步应补学生类型与接送点对应关系、已选点坐标和真实步行路网。顺序映射确认前，保守方案可用于较少迁移需求的探索，不能将假设方案称作原论文精确复现或直接用于运营。']
    (args.output/'混乘站点优化报告.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(rows,indent=2),flush=True)

if __name__=='__main__':main()
