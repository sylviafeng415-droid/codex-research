"""School-service screening and bounded route-to-stop feedback at fixed costs."""
import copy,itertools,math
import numpy as np
from accessible_grouping import group_location,to_layout

def standalone_service(students,group,schools,school_xy,capacity=25,duration_min=30.):
    """Check the chosen site, not every possible site in its walking region."""
    ids=group['students']
    if not ids or len(ids)>capacity:
        return dict(feasible=False,min_duration_min=None,school_order=[],reason='capacity')
    counts={s:sum(students[i]['school']==s for i in ids) for s in schools}
    active=[s for s in schools if counts[s]]
    by_school=dict(zip(schools,school_xy));best=(math.inf,())
    for order in itertools.permutations(active):
        last=np.array([group['x'],group['y']],dtype=float)
        seconds=19+2.6*len(ids)
        for s in order:
            point=np.array(by_school[s]);seconds+=float(np.abs(last-point).sum())*.12
            seconds+=29+1.9*counts[s];last=point
        candidate=(seconds/60,order)
        if candidate<best:best=candidate
    return dict(feasible=best[0]<=duration_min+1e-8,min_duration_min=best[0],
                school_order=list(best[1]),reason='pass' if best[0]<=duration_min+1e-8 else 'school_duration')

def screen_groups(students,groups,schools,school_xy,capacity=25,duration_min=30.):
    kept=[];rejected=[]
    for group in groups:
        check=standalone_service(students,group,schools,school_xy,capacity,duration_min)
        if check['feasible']:kept.append(group)
        else:rejected.append(dict(students=group['students'],**check))
    return kept,dict(generated=len(groups),kept=len(kept),rejected=len(rejected),rejections=rejected,
                    scope='LP-selected site; rejected sites do not prove all possible sites infeasible')

def feedback_proposals(instance,student_records,cap,top_groups=2):
    """Rank high total student burden groups, propose three deterministic splits.

    The ranking generates candidates only. Whole-plan J decides acceptance.
    Unchanged groups keep their sites. Split children receive walking-optimal
    sites and must individually pass school-service screening.
    """
    students=instance['students'];stops=instance['stops']
    by_id={r['student_id']:r for r in student_records}
    ranked=[]
    for stop in stops:
        ids=stop['students']
        if len(ids)<2:continue
        burden=sum(by_id[students[i]['id']]['commute_s']/60 for i in ids)
        ranked.append((-burden,stop['id']))
    result=[];seen=set()
    for negative,j in sorted(ranked)[:top_groups]:
        ids=sorted(stops[j]['students']);school_parts={}
        for i in ids:school_parts.setdefault(students[i]['school'],[]).append(i)
        points=np.array([[students[i]['x'],students[i]['y']] for i in ids])
        dim=int(np.argmax(np.ptp(points,axis=0)))
        ordered=sorted(ids,key=lambda i:(students[i]['x' if dim==0 else 'y'],i));mid=len(ids)//2
        variants=[('school',list(school_parts.values())),
                  ('spatial',[ordered[:mid],ordered[mid:]]),
                  ('door',[[i] for i in ids])]
        for method,parts in variants:
            if len(parts)<2:continue
            key=tuple(sorted(tuple(sorted(part)) for part in parts))
            if (j,key) in seen:continue
            seen.add((j,key));children=[];valid=True
            for part in parts:
                site,walk=group_location(students,part,cap)
                child=dict(students=sorted(part),x=site[0],y=site[1],walking_min=walk)
                if not standalone_service(students,child,instance['schools'],instance['school_xy'])['feasible']:
                    valid=False;break
                children.append(child)
            if not valid:continue
            groups=[dict(students=s['students'],x=s['x'],y=s['y']) for s in stops if s['id']!=j]+children
            new_stops,assignment=to_layout(students,groups)
            result.append(dict(stops=new_stops,assignment=assignment,source_stop=j,
                source_students=ids,method=method,pressure=-negative))
    return result
