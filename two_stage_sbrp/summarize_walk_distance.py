"""Independently aggregate requested costs, occupancy, time, and walking metrics."""
import csv,json,math,statistics
from pathlib import Path
from two_stage import ROOT,csv_write

def main():
    out=ROOT/'results/walk_distance_clusteronly_178_20261207'
    results=[]
    for cap in [0,100,150,200,300,600]:
        case=out/f'D{cap:03d}'
        inst=json.loads((case/'instance.json').read_text(encoding='utf-8'))
        with (case/'selected/逐车运行参数.csv').open(encoding='utf-8-sig',newline='') as f:routes=list(csv.DictReader(f))
        with (case/'selected/学生时间.csv').open(encoding='utf-8-sig',newline='') as f:students=list(csv.DictReader(f))
        assert len(students)==178 and sum(int(r['服务人数_人']) for r in routes)==178
        byid={str(s['id']):s for s in inst['students']}
        distances=[]
        for student in students:
            s=byid[student['student_id']];stop=inst['stops'][int(student['stop'])]
            distance=abs(s['x']-stop['x'])+abs(s['y']-stop['y'])
            assert math.isclose(distance,float(student['walking_s'])*s['walking_speed'],abs_tol=1e-6)
            assert distance<=cap+1e-6
            assert math.isclose(float(student['commute_s']),float(student['walking_s'])+float(student['ride_and_service_s']),abs_tol=1e-6)
            distances.append(distance)
        cost=sum(float(r['运营成本_元']) for r in routes)
        occupancy=[int(r['服务人数_人'])/int(r['容量_人']) for r in routes]
        minimum=min(occupancy)
        row={'走行上限_m':cap,'用车数':len(routes),'运营成本_假设元':cost,'平均每车运营成本_假设元':cost/len(routes),
            '平均上座率_pct':statistics.mean(occupancy)*100,'最低单车上座率_pct':minimum*100,
            '最低上座车辆':','.join(r['线路'] for r,o in zip(routes,occupancy) if abs(o-minimum)<1e-10),
            '最低单车服务人数':min(int(r['服务人数_人']) for r in routes),
            '学生平均出行时间_min':statistics.mean(float(s['commute_s'])/60 for s in students),
            '学生最大出行时间_min':max(float(s['commute_s'])/60 for s in students),
            '平均走行距离_m':statistics.mean(distances),'最大走行距离_m':max(distances)}
        results.append(row)
    csv_write(out/'运营与学生出行指标.csv',results)
    lines=['# 运营与学生出行指标','',
        '基于2026-12-07仅聚类集合站计入3站限制的最终选定方案。逐车成本、人数及逐学生时间重新汇总，走行距离由学生与站点坐标独立重算。',
        '一辆车对应一条早高峰线路。运营成本=100×用车数+20×服务里程km，金额为假设费用，不含车场段。平均每车运营成本=总运营成本/用车数。',
        '上座率=每辆车服务人数/25座，按车辆等权平均；最低值为单辆车该比例的最小值，不是运行途中最低瞬时载客率，也不是里程加权上座率。',
        '学生出行时间=步行+从上车站到达至本校下客完成的乘车及服务等待，平均按178名学生等权，最大值为全体学生最大值。距离为局部曼哈顿距离。','',
        '|走行上限m|车辆|运营成本（假设元）|平均每车成本（假设元）|平均上座率|最低单车上座率|平均出行min|最大出行min|平均走行m|最大走行m|',
        '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in results:
        keys=list(r)
        lines.append(f"|{r['走行上限_m']}|{r['用车数']}|{r['运营成本_假设元']:.2f}|{r['平均每车运营成本_假设元']:.2f}|{r['平均上座率_pct']:.2f}%|{r['最低单车上座率_pct']:.2f}%|{r['学生平均出行时间_min']:.2f}|{r['学生最大出行时间_min']:.2f}|{r['平均走行距离_m']:.2f}|{r['最大走行距离_m']:.2f}|")
    lines+=['','说明：最大出行时间不等于最长车辆线路时间。100m与全到户物理布局相同，共享可行线路后结果一致。150/200m与全到户成本差异不足0.1%，不应解释为稳定收益；这些是启发式结果，不是全局最优证明。','',
        '## 最低上座车辆','|上限m|最低上座车辆编号|每车服务人数|','|---:|---|---:|']
    for r in results:lines.append(f"|{r['走行上限_m']}|{r['最低上座车辆']}|{r['最低单车服务人数']}|")
    (out/'运营与学生出行指标.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('\n'.join(lines))

if __name__=='__main__':main()
