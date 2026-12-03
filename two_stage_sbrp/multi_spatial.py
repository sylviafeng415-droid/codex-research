"""Repeated uniform spatial populations on the same fixed network and schools."""
import contextlib,json,sys,time
from pathlib import Path
import density_threshold as scan
from two_stage import ROOT


def main():
    output=ROOT/'results/multi_spatial';output.mkdir(parents=True,exist_ok=True)
    original=scan.demand
    counts=[15,25,30,35,40,50,100,300,900]
    manifest=dict(spatial_seeds=[20261127,20261128,20261129,20261130,20261131],counts=counts,capacities=[25,50],solver_seeds=[0,1,2],iterations=20,ants=10,school_positions_fixed=True,area_km2=9,distribution_family='uniform; nested within each population',note='five spatial samples; three solver seeds within each sample; not 15 independent populations')
    (output/'design.json').write_text(json.dumps(manifest,indent=2))
    for spatial in manifest['spatial_seeds']:
        scan.demand=lambda n,s=spatial:original(n,s)
        for cap in manifest['capacities']:
            folder=output/f'spatial_{spatial}_C{cap}'
            sys.argv=['density_threshold.py','--counts',*map(str,counts),'--capacity',str(cap),'--output',str(folder)]
            print('START spatial',spatial,'capacity',cap,flush=True);start=time.monotonic()
            with (output/f'log_{spatial}_C{cap}.txt').open('w') as log,contextlib.redirect_stdout(log):scan.main()
            print('DONE spatial',spatial,'capacity',cap,'seconds',round(time.monotonic()-start,1),flush=True)
    print('ALL 540 RUNS COMPLETE',flush=True)

if __name__=='__main__':main()
