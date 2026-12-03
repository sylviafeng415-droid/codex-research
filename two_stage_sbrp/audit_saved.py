import argparse,hashlib,json
from pathlib import Path
from two_stage import Problem,SOURCE,verify,read_students,student_scenario

def main():
    parser=argparse.ArgumentParser();parser.add_argument('folder',type=Path,nargs='?',default=Path(__file__).parent/'results/pilot');args=parser.parse_args()
    instance=json.loads((args.folder/'instance.json').read_text());a=instance['assumptions']
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==a['source_sha256']
    assert instance['students']==student_scenario(read_students()[0],a.get('student_mode','original')), 'Exported student attributes differ from source'
    p=Problem(instance['students'],instance['schools'],instance['school_xy'],instance['stops'],a['capacity'],a['wheelchair_capacity'],a['homogeneous_fleet'])
    results=[]
    for file in sorted(args.folder.glob('seed_*.json')):
        r=json.loads(file.read_text());checks,_,_=verify(p,r,instance['assignment']);results.append(dict(file=file.name,**checks))
    assert results
    (args.folder/'saved_audit.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
if __name__=='__main__':main()
