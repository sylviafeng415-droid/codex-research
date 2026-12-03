"""Paired uniform, four-cluster and ribbon populations on a fixed coordinate frame.

All families use the same school proportions, school positions, random-number
streams and density levels. Addresses are generated, not real road locations.
"""
from __future__ import annotations
import argparse,hashlib,json,platform,time
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import numpy as np
from address_density_experiment import spatial_frame,reflect_to_rectangle,worker,save_json
from two_stage import ROOT,SOURCE,csv_write

OUT=ROOT/'results/distribution_types'
FAMILIES=['uniform','clustered','ribbon']
NAMES={'uniform':'均匀随机','clustered':'四团聚集','ribbon':'斜向带状'}
COUNTS=[50,100,178,300,600,1200]
SEEDS=[20261127,20261128,20261129,20261130,20261131]


def geometry(family,sigma_m=None):
    _,_,_,_,bounds=spatial_frame();lo,hi=bounds;width=hi-lo
    base=dict(family=family,name=NAMES[family],school_assignment='balanced school labels independent of positions',
              school_proportions=[54,92,32],fixed_n_conditioned=True)
    if family=='uniform':
        return dict(**base,description='IID uniform positions in the fixed rectangle, conditional on fixed N',sigma_m=0)
    if family=='clustered':
        sigma=300 if sigma_m is None else sigma_m
        centers=lo+np.array([[.22,.24],[.76,.24],[.28,.72],[.76,.76]])*width
        return dict(**base,description=f'equal-weight four-component Gaussian mixture; per-axis sigma {sigma:g}m; reflected boundaries',
                    centers_m=centers.tolist(),weights=[.25]*4,sigma_m=sigma)
    if family=='ribbon':
        sigma=200 if sigma_m is None else sigma_m
        start=lo+np.array([.20,.05])*width;end=lo+np.array([.80,.95])*width
        return dict(**base,description=f'uniform along fixed SW-NE centerline, Gaussian perpendicular displacement sigma {sigma:g}m; reflected boundaries',
                    start_m=start.tolist(),end_m=end.tolist(),sigma_m=sigma)
    raise ValueError(family)


def generate_population(family,n,seed,sigma_m=None):
    source,schools,_,_,bounds=spatial_frame();meta=geometry(family,sigma_m)
    latent=np.random.default_rng(seed).uniform(size=(n,3))
    radius=np.sqrt(-2*np.log(np.maximum(latent[:,1],1e-15)))
    z=np.column_stack([radius*np.cos(2*np.pi*latent[:,2]),radius*np.sin(2*np.pi*latent[:,2])])
    if family=='uniform':points=bounds[0]+latent[:,:2]*(bounds[1]-bounds[0])
    elif family=='clustered':
        centers=np.asarray(meta['centers_m']);component=np.minimum((latent[:,0]*4).astype(int),3)
        points=centers[component]+meta['sigma_m']*z
    elif family=='ribbon':
        start,end=np.asarray(meta['start_m']),np.asarray(meta['end_m']);direction=end-start
        normal=np.array([-direction[1],direction[0]])/np.linalg.norm(direction)
        points=start+latent[:,0,None]*direction+meta['sigma_m']*z[:,0,None]*normal
    else:raise ValueError(family)
    points=reflect_to_rectangle(points,bounds)
    proportions=np.array([sum(s['school']==sc for s in source) for sc in schools])/len(source)
    used=np.zeros(len(schools),dtype=int);rows=[]
    for i,point in enumerate(points):
        tag=int(np.argmax((i+1)*proportions-used));used[tag]+=1
        model=next(s for s in source if s['school']==schools[tag])
        rows.append(dict(id=i+1,school=schools[tag],fixed=False,wheelchair=0,x=float(point[0]),y=float(point[1]),
                         walking_speed=model['walking_speed'],walking_limit_s=600,generated=True))
    return rows


def diagnostics(students,bounds,schools,school_xy):
    points=np.array([[s['x'],s['y']] for s in students]);delta=points[:,None,:]-points[None,:,:]
    euclidean=np.linalg.norm(delta,axis=2);np.fill_diagonal(euclidean,np.inf)
    neighbors=(np.abs(delta).sum(axis=2)<=600).sum(axis=1)-1
    quadrats=np.histogram2d(points[:,0],points[:,1],bins=[np.linspace(bounds[0,0],bounds[1,0],11),np.linspace(bounds[0,1],bounds[1,1],11)])[0]
    eigen=np.linalg.eigvalsh(np.cov(points.T))
    target=np.array([school_xy[schools.index(s['school'])] for s in students])
    return dict(平均最近邻距离_m=float(euclidean.min(axis=1).mean()),
                平均600m曼哈顿邻居数=float(neighbors.mean()),
                十乘十网格方差均值比=float(quadrats.var()/quadrats.mean()),
                坐标主次轴方差比=float(eigen[-1]/eigen[0]),
                平均直达本校距离_km=float(np.abs(points-target).sum(axis=1).mean()/1000))


def run_group(task):
    family,seed,cap,counts,out_s,iterations,ants,solver_seeds=task
    pool=generate_population(family,max(counts),seed);meta=geometry(family)
    args=(f'{family}_{seed}',seed,counts,cap,out_s,iterations,ants,solver_seeds,meta['sigma_m'])
    return dict(family=family,**worker(args,pool_override=pool,population_metadata=meta))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output',type=Path,default=OUT);ap.add_argument('--counts',nargs='+',type=int,default=COUNTS)
    ap.add_argument('--spatial-seeds',nargs='+',type=int,default=SEEDS)
    ap.add_argument('--solver-seeds',nargs='+',type=int,default=[0,1,2])
    ap.add_argument('--iterations',type=int,default=20);ap.add_argument('--ants',type=int,default=10)
    ap.add_argument('--workers',type=int,default=3);args=ap.parse_args()
    if min(args.counts)<3 or min(args.iterations,args.ants,args.workers)<=0:ap.error('Invalid count or compute budget')
    counts=sorted(set(args.counts));args.output.mkdir(parents=True,exist_ok=True)
    source,schools,school_xy,projection,bounds=spatial_frame()
    design=dict(families=FAMILIES,family_names=NAMES,counts=counts,spatial_seeds=args.spatial_seeds,
                solver_seeds=args.solver_seeds,capacities=[25,50],iterations=args.iterations,ants=args.ants,
                workers=args.workers,area_km2=float(np.prod(bounds[1]-bounds[0])/1e6),bounds_m=bounds.tolist(),
                schools=schools,school_xy=school_xy.tolist(),projection=projection,
                geometry={f:geometry(f) for f in FAMILIES},school_positions='original school-conditional coordinate medians; proxies',
                eligibility='all generated pupils retained',source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                paired_random_streams=True,nested_prefix_populations=True,
                python=platform.python_version(),numpy=np.__version__,
                expected_runs=len(FAMILIES)*len(args.spatial_seeds)*len(counts)*2*2*len(args.solver_seeds))
    if (args.output/'design.json').exists():assert json.loads((args.output/'design.json').read_text())==design
    save_json(args.output/'design.json',design)
    samples=args.output/'学生分布';samples.mkdir(exist_ok=True);metrics=[]
    for family in FAMILIES:
        for seed in args.spatial_seeds:
            pool=generate_population(family,max(counts),seed)
            csv_write(samples/f'{family}_{seed}_最大人数池.csv',pool)
            for n in counts:metrics.append(dict(分布类型=NAMES[family],空间种子=seed,学生人数=n,
                密度_人每km2=n/design['area_km2'],**diagnostics(pool[:n],bounds,schools,school_xy)))
    save_json(args.output/'空间形态指标.json',metrics);csv_write(args.output/'空间形态指标.csv',metrics)
    tasks=[(family,seed,cap,counts,str(args.output),args.iterations,args.ants,args.solver_seeds) for seed in args.spatial_seeds for family in FAMILIES for cap in [25,50]]
    started=time.monotonic()
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        jobs=[executor.submit(run_group,t) for t in tasks]
        for job in as_completed(jobs):print('GROUP_DONE',json.dumps(job.result()),'elapsed_s',round(time.monotonic()-started,1),flush=True)
    print('ALL_COMPLETE',design['expected_runs'],flush=True)


if __name__=='__main__':main()
