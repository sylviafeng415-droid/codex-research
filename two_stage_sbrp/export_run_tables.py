"""Export best ordinary-student run with explicit vehicle/student time definitions."""
import argparse,json
from pathlib import Path
import numpy as np
from two_stage import ROOT,Problem,verify,csv_write

def main():
    parser=argparse.ArgumentParser();parser.add_argument('folder',nargs='?',type=Path,default=ROOT/'results/all_general');args=parser.parse_args();folder=args.folder
    inst=json.loads((folder/'instance.json').read_text());summary=json.loads((folder/'summary.json').read_text());best=min(summary,key=lambda x:x['total_commute_student_min'])
    result=json.loads((folder/f"seed_{best['seed']}.json").read_text());a=inst['assumptions']
    p=Problem(inst['students'],inst['schools'],inst['school_xy'],inst['stops'],a['capacity'],a['wheelchair_capacity'],a['homogeneous_fleet'])
    checks,students,events=verify(p,result,inst['assignment']);assert checks['passed']
    assert not any(s['fixed'] or s['wheelchair'] for s in p.students)
    routes=[];sequences=[];student_rows=[];event_rows=[]
    for v,(route,order) in enumerate(zip(result['routes'],result['school_orders'])):
        ident=f'V{v+1:02d}';e=p.evaluate_route(route,order);served=[r for r in students if r['vehicle']==v];load=len(served)
        pickup=sum(19+2.6*p.load[j] for j in route)/60
        demand=p.attract[route].sum(axis=0);drop=sum(29+1.9*demand[s] for s in order)/60
        driving=e['distance_m']/(30/3.6)/60
        assert abs(driving+pickup+drop-e['duration_s']/60)<1e-8
        walk=[r['walking_s']/60 for r in served];ride=[r['ride_and_service_s']/60 for r in served];commute=[r['commute_s']/60 for r in served]
        routes.append({'线路':ident,'服务人数_人':load,'车辆容量_人':p.capacity,'载客率':load/p.capacity,
          '上车站点数_个':len(route),'送达学校数_所':len(order),'行驶距离_km':e['distance_m']/1000,
          '纯行驶时间_min':driving,'上客服务时间_min':pickup,'下客服务时间_min':drop,
          '停站服务合计_min':pickup+drop,'线路总时间_min':e['duration_s']/60,
          '学生平均步行_min':float(np.mean(walk)),'学生平均乘车含服务_min':float(np.mean(ride)),
          '学生最长乘车含服务_min':max(ride),'学生平均通勤_min':float(np.mean(commute)),
          '学生最长通勤_min':max(commute),'学生总通勤_人min':sum(commute)})
        sequences.append({'线路':ident,'上车站点顺序':' → '.join(f'P{j}' for j in route),
          '学校送达顺序':' → '.join(p.schools[s] for s in order),
          **{f'学校{s}人数_人':int(demand[i]) for i,s in enumerate(p.schools)}})
        for position,event in enumerate(e['events']):
            previous=0 if position==0 else e['events'][position-1]['departure_s']
            event_rows.append({'线路':ident,'访问序号':position+1,
              '节点':f"P{event['node']}" if event['kind']=='pickup' else p.schools[event['node']],
              '事件':'上车' if event['kind']=='pickup' else '到校下车',
              '到达相对时刻_min':event['arrival_s']/60,'离开相对时刻_min':event['departure_s']/60,
              '上段行驶_min':(event['arrival_s']-previous)/60,
              '本次服务_min':(event['departure_s']-event['arrival_s'])/60,
              '离站载客量_人':event['onboard_after']})
        for r in served:
            i=next(k for k,s in enumerate(p.students) if s['id']==r['student_id']);s=p.students[i]
            student_rows.append({'学生编号':str(s['id']),'线路':ident,'学校':s['school'],'上车站点':f"P{r['stop']}",
              '假设步行距离_m':r['walking_s']*s['walking_speed'],'步行速度_m_s':s['walking_speed'],
              '步行时间_min':r['walking_s']/60,'乘车含服务_min':r['ride_and_service_s']/60,'总通勤_min':r['commute_s']/60})
    assert sum(r['服务人数_人'] for r in routes)==178
    assert abs(sum(r['学生总通勤_人min'] for r in routes)-result['total_commute_s']/60)<1e-7
    assert abs(sum(r['线路总时间_min'] for r in routes)-sum(e['上段行驶_min']+e['本次服务_min'] for e in event_rows))<1e-7
    params=[['学生场景','178 名学生全部转为普通学生；不删除原始人数'],['固定上门接送点','取消；所有学生参加步行选站'],
      ['轮椅约束','取消；原始标记仅作为来源信息保留，不参与当前场景'],['同质车辆容量_人',p.capacity],['可用车辆上限_辆',p.fleet],
      ['实际用车_辆',len(routes)],['选站结果_个',p.n],['最佳随机种子',best['seed']],['蚁群迭代次数',result['iterations']],['每次迭代蚂蚁数',result['ants']],
      ['步行时间上限_min',10],['车辆速度_km_h',30],['上客服务公式_秒','19 + 2.6 × 上车人数'],['下客服务公式_秒','29 + 1.9 × 本车该校下车人数'],
      ['线路总时间','纯行驶 + 上客服务 + 下客服务；从首个上车站到最后学校服务完成'],
      ['学生乘车含服务时间','本人上车站到达时刻至本校下车服务完成时刻'],['学生通勤时间','步行时间 + 乘车含服务时间'],
      ['计时起点','每车首个上车点到达时刻为 0，不是实际时刻表'],['车场段','不含车场到首站、末校回车场'],
      ['乘车时间上限','未设置 90 分钟上限；本轮最长个体乘车时间在学生及线路表中显示'],
      ['学校位置','所属学生坐标的中位数，非真实校址'],['距离','局部平面曼哈顿距离代理，不是真实道路里程'],
      ['假设学段','15881 小学；20259 初中；20517 高中（均为场景标签）'],
      ['步行速度_m_s','15881: 1.0621；20259: 1.08；20517: 1.2333'],
      ['数据来源','BUILTNYU/ShoolBusRouting_MixedRide，提交 b1b704708664d02e8e5ae1983028272e2b9667a9，StudentsFinal.csv'],
      ['方法来源','Ren et al. (2019)，DOI 10.1109/ACCESS.2019.2936922；独立方法实现'],
      ['更新方式','本表是求解快照；改变参数须重新运行算法，不在 Excel 内自动排线']]
    payload=dict(best_seed=best['seed'],routes=routes,sequences=sequences,students=student_rows,events=event_rows,parameters=params,summary=summary)
    (folder/'tables.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2))
    for name,rows in [('线路运行参数',routes),('线路访问顺序',sequences),('学生服务明细',student_rows),('逐站时刻明细',event_rows)]:csv_write(folder/f'{name}.csv',rows)
    print(json.dumps(routes,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
