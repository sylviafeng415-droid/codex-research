"""L1-accessible group enumeration + set partitioning; independent of school labels.
Inspired by covering/allocation formulations, not a reproduction of a paper.
"""
import itertools
import numpy as np
import networkx as nx
from scipy.optimize import linprog,milp,Bounds,LinearConstraint
from scipy.sparse import csc_matrix,vstack

def group_location(students,ids,cap):
    xy=np.array([[students[i]['x'],students[i]['y']] for i in ids]);n=len(ids)
    uv=np.column_stack((xy[:,0]+xy[:,1],xy[:,0]-xy[:,1]))
    if np.any(np.ptp(uv,axis=0)>2*cap+1e-7):return None
    if n==1:return xy[0].tolist(),0.
    # Variables x,y, |x-x_i|, |y-y_i|. Minimize total walking minutes.
    c=np.r_[0.,0.,[1/(60*students[i]['walking_speed']) for i in ids],[1/(60*students[i]['walking_speed']) for i in ids]]
    A=[];b=[]
    for k,(x,y) in enumerate(xy):
        for dim,value in [(0,x),(1,y)]:
            for sign in [-1,1]:
                row=np.zeros(2+2*n);row[dim]=sign;row[2+dim*n+k]=-1;A.append(row);b.append(sign*value)
        row=np.zeros(2+2*n);row[2+k]=row[2+n+k]=1;A.append(row);b.append(cap)
    res=linprog(c,A_ub=np.array(A),b_ub=b,bounds=[(None,None)]*2+[(0,None)]*(2*n),method='highs')
    if not res.success:raise RuntimeError(res.message)
    site=res.x[:2];walk=np.abs(xy-site).sum(1)
    assert max(walk)<=cap+1e-6
    return site.tolist(),float(sum(w/(60*students[i]['walking_speed']) for i,w in zip(ids,walk)))

def enumerate_groups(students,cap,capacity=25):
    n=len(students);g=nx.Graph();g.add_nodes_from(range(n))
    for i,j in itertools.combinations(range(n),2):
        if abs(students[i]['x']-students[j]['x'])+abs(students[i]['y']-students[j]['y'])<=2*cap+1e-7:g.add_edge(i,j)
    groups=[]
    for ids in nx.enumerate_all_cliques(g):
        if len(ids)>capacity:break
        if len(groups)>=100000:raise RuntimeError('Group enumeration limit reached; no silent truncation')
        site,walking=group_location(students,ids,cap)
        groups.append(dict(students=ids,x=site[0],y=site[1],walking_min=walking))
    return groups

def partition(students,groups,walking_penalty=0.):
    n=len(students);m=len(groups);rr=[];cc=[]
    for j,g in enumerate(groups):
        for i in g['students']:rr.append(i);cc.append(j)
    A=csc_matrix((np.ones(len(rr)),(rr,cc)),shape=(n,m))
    walk=np.array([g['walking_min'] for g in groups]);options={'time_limit':60,'mip_rel_gap':0.0}
    costs=np.ones(m)+walking_penalty*walk
    result=milp(costs,integrality=np.ones(m),bounds=Bounds(0,1),constraints=LinearConstraint(A,1,1),options=options)
    if result.x is None:raise RuntimeError(result.message)
    receipt=dict(status=int(result.status),message=result.message,gap=float(result.mip_gap),dual_bound=float(result.mip_dual_bound),objective=float(result.fun),walking_penalty=walking_penalty)
    if walking_penalty==0 and result.status==0:
        count=round(result.fun)
        B=vstack([A,csc_matrix(np.ones((1,m)))]).tocsc()
        secondary=milp(walk,integrality=np.ones(m),bounds=Bounds(0,1),constraints=LinearConstraint(B,np.r_[np.ones(n),count],np.r_[np.ones(n),count]),options=options)
        if secondary.x is not None:result=secondary
        receipt['secondary_status']=int(secondary.status)
    selected=[groups[j] for j,x in enumerate(result.x) if x>.5]
    assert sorted(i for g in selected for i in g['students'])==list(range(n))
    return selected,receipt

def to_layout(students,groups):
    stops=[];assignment=[None]*len(students)
    for g in sorted(groups,key=lambda g:min(g['students'])):
        ids=g['students'];node=len(stops)
        for i in ids:assignment[i]=node
        stops.append(dict(id=node,x=g['x'],y=g['y'],students=ids,load=len(ids),fixed=False,wheelchair=0,
            walk_sum_s=sum((abs(students[i]['x']-g['x'])+abs(students[i]['y']-g['y']))/students[i]['walking_speed'] for i in ids)))
    return stops,assignment
