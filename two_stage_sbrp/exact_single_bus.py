"""Exact pickup and school ordering for one bus and already-fixed stops.

The dynamic program counts each travel/service interval once per pupil onboard,
including a pupil's own pickup and dropoff service. It does not optimize stop
locations or the number of vehicles. Intended only for small n (at most 10).
"""
import itertools,time
import numpy as np


def exact_single_bus(p):
    if p.n<1 or p.n>15:raise ValueError('Exact reference supports 1..15 fixed stops')
    if sum(p.load)>p.capacity:raise ValueError('All pupils must fit on one bus')
    started=time.monotonic();n=p.n;size=1<<n
    dp=np.full((size,n),np.inf);parent=np.full((size,n),-1,dtype=np.int16)
    loads=np.zeros(size,dtype=int);service=19+2.6*p.load
    for mask in range(1,size):
        bit=mask & -mask;j=bit.bit_length()-1;loads[mask]=loads[mask^bit]+p.load[j]
    for j in range(n):dp[1<<j,j]=p.load[j]*service[j]
    full=size-1
    for mask in range(1,size):
        remaining=full^mask
        for last in range(n):
            if not np.isfinite(dp[mask,last]):continue
            bits=remaining
            while bits:
                bit=bits & -bits;j=bit.bit_length()-1;bits^=bit;new=mask|bit
                value=dp[mask,last]+loads[mask]*p.travel[last,j]+loads[new]*service[j]
                if value<dp[new,j]:dp[new,j]=value;parent[new,j]=last
    demand=p.attract.sum(axis=0);schools=list(map(int,np.flatnonzero(demand)))
    best=(np.inf,None,None)
    for last in range(n):
        for order in itertools.permutations(schools):
            value=dp[full,last];onboard=int(sum(p.load));previous=last
            for school in order:
                target=n+school
                value+=onboard*(p.travel[previous,target]+29+1.9*demand[school])
                onboard-=int(demand[school]);previous=target
            if value<best[0]:best=(float(value),last,list(order))
    cost,last,order=best;route=[];mask=full
    while last>=0:
        route.append(int(last));prev=int(parent[mask,last]);mask^=1<<last;last=prev
    route.reverse()
    return dict(method='exact fixed-stop single-bus ordering; not joint stop optimization',
                routes=[route],school_orders=[order],total_commute_s=cost+float(sum(p.walk)),
                elapsed_s=time.monotonic()-started,states=size*n)
