"""Construct explicit feasible two-pupil clusters missed by the legacy locator.
Diagnostic only: does not optimize or replace historical routing results.
Requires networkx (diagnostic environment: 3.4.2).
"""
import copy,json,math
from pathlib import Path
import networkx as nx
from two_stage import ROOT,csv_write
from cluster_only_route_solver import make_problem,audit_strict
from cost_time_experiment import saved_plan

def main():
    source=ROOT/'results/walk_distance_clusteronly_178_20261207'
    out=ROOT/'results/short_walk_diagnosis_20261207';out.mkdir(exist_ok=True)
    rows=[];pairs=[]
    for cap in [100,150,200]:
        inst=json.loads((source/f'D{cap:03d}'/'instance.json').read_text(encoding='utf-8'));students=inst['students'];g=nx.Graph();g.add_nodes_from(range(178))
        for i in range(178):
            for j in range(i+1,178):
                a,b=students[i],students[j];d=abs(a['x']-b['x'])+abs(a['y']-b['y'])
                if d<=2*cap+1e-7:g.add_edge(i,j,weight=-d)
        matching=sorted(tuple(sorted(e)) for e in nx.max_weight_matching(g,maxcardinality=True,weight='weight'))
        groups=[list(e) for e in matching];used={i for group in groups for i in group};groups.extend([i] for i in range(178) if i not in used)
        stops=[];assignment=[None]*178
        for ids in groups:
            x=sum(students[i]['x'] for i in ids)/len(ids);y=sum(students[i]['y'] for i in ids)/len(ids);walks=[abs(students[i]['x']-x)+abs(students[i]['y']-y) for i in ids]
            assert max(walks)<=cap+1e-7
            if len(ids)==2:pairs.append(dict(cap_m=cap,student_1=students[ids[0]]['id'],student_2=students[ids[1]]['id'],x=x,y=y,walk_1_m=walks[0],walk_2_m=walks[1]))
            node=len(stops)
            for i in ids:assignment[i]=node
            stops.append(dict(id=node,x=x,y=y,students=ids,fixed=False,load=len(ids),wheelchair=0,walk_sum_s=sum(w/students[i]['walking_speed'] for i,w in zip(ids,walks))))
        target=copy.deepcopy(inst);target.update(stops=stops,assignment=assignment)
        _,cp,_=make_problem(target);bad=[j for j in range(len(stops)) if not cp.options((j,))]
        # One route per pickup is a constructive full-coverage feasibility witness,
        # not a competitive or optimized routing solution.
        if not bad:
            plan=saved_plan(cp,tuple((j,) for j in range(len(stops))),.5,'one pickup per vehicle feasibility witness only')
            metrics,*_=audit_strict(target,plan);assert metrics['students']==178
        signatures=[]
        for seed in range(3):
            v=json.loads((source/f'D{cap:03d}'/f'clustering_seed_{seed}.json').read_text(encoding='utf-8'));signatures.append(sorted(sorted(s['students']) for s in v['stops']))
        row=dict(cap_m=cap,legacy_collection_stops=sum(s['load']>=2 for s in inst['stops']),legacy_home_pickups=sum(s['load']==1 for s in inst['stops']),eligible_pairs=g.number_of_edges(),
            constructive_disjoint_pairs=len(matching),constructive_home_pickups=178-2*len(matching),constructive_total_pickups=len(stops),same_3_clustering_seeds=all(s==signatures[0] for s in signatures),
            individually_infeasible_pickups=bad,full_route_feasibility_witness_passed=not bad)
        rows.append(row);(out/f'D{cap}_witness.json').write_text(json.dumps(target,ensure_ascii=False,indent=2),encoding='utf-8')
    csv_write(out/'diagnosis_summary.csv',rows);csv_write(out/'feasible_pairs.csv',pairs)
    (out/'diagnosis_summary.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    lines=['# 短走行上限聚类诊断：历史站点布局存在漏合并','',
        '该诊断不覆盖历史结果，不是重新优化运营方案。两人曼哈顿距离≤2R时，几何中点使两人走行距离均≤R。对可行学生对图计算最大基数匹配，构造互不重叠的两人集合站；未配对学生在家上车。所有距离逐人复核。',
        '|上限m|旧集合站|旧到户点|构造的两人集合站|构造到户点|物理接送点合计|',
        '|---:|---:|---:|---:|---:|---:|']
    for r in rows:lines.append(f"|{r['cap_m']}|{r['legacy_collection_stops']}|{r['legacy_home_pickups']}|{r['constructive_disjoint_pairs']}|{r['constructive_home_pickups']}|{r['constructive_total_pickups']}|")
    lines+=['','诊断结果：短距离下MinPts=1产生大量初始中心；Lloyd更新不减少中心数量，后续修复只增加中心、不合并。按学校初始化及以R为DBSCAN邻域也不能完整表达半径R共同可达性。ordered[:nc]不能保证从每个连通分量选择代表点。此外3个种子的分组完全一致，不能视为3种独立聚类起点。',
        '历史100m全到户结果不能解释为学生分布不存在可行集合站。150/200m成本及车数比较也依赖受限候选布局，需修复选站并重新排线后再作结论。',
        '匹配只保证两人分组数量在学生对图上最大，不证明允许多人簇时的全局最少接送点，也不保证运营成本更低。',
        '保存的完整覆盖可行性证据使用每个接送点一车，按原25座、≤10km、≤30min及每线最多3集合站核验；仅证明构造可行，不作为运营方案或节约结论。通过情况见diagnosis_summary.json。',
        '建议增加基于L1可行域交集的合并/重分配邻域，统一距离口径，加入有效多起点；修改后按新目录重跑6档，旧实验保留并标注局限。','',
        '环境：networkx 3.4.2。复现：python diagnose_short_walk_clustering.py。']
    (out/'短走行聚类诊断报告.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(rows,ensure_ascii=False))

if __name__=='__main__':main()
