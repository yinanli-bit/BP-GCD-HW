"""TASK-002 deterministic, cold, 1,000 frame units. No external writes."""
from matrices import ROOT, BUILD, OUT, profiles, save
import subprocess, sys, hashlib, gzip, os
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from collections import Counter
sys.path.insert(0,str(ROOT/'experiments'))
from run import estimates

EXP=ROOT/'experiments/p4_3'
OLD=ROOT.parent/'BP_LCGCD_CProject/build/p3/p3_osd_reference'
EXPLORE=82031
VERIFY=943817
FLOOR=[('gross',p,n,s) for s,ns in [(EXPLORE,[(2,50),(3,50),(5,20),(7,10),(10,10)]),
                                       (VERIFY,[(3,50),(5,20),(7,10),(10,10)])] for p,n in ns]
def grid(points,seed):
    return [(c,p,n,seed) for c,pairs in points.items() for p,n in pairs]

SCHEDULE=grid(dict(gross=[(5,20),(7,10),(10,10),(12,5)],r9=[(7,5),(10,5),(12,5)],
                   r13=[(7,5),(10,5),(12,5)],u13=[(7,5),(10,5)]),EXPLORE)
A=grid(dict(gross=[(3,20),(5,20),(7,10),(10,10),(12,5)],r9=[(7,5),(10,5)],
            r13=[(7,5),(10,5),(12,5)],u13=[(7,5),(10,5)]),EXPLORE)
B=grid(dict(gross=[(3,20),(5,20),(7,10),(10,10)],r13=[(7,10),(10,10)],u13=[(10,10)]),VERIFY)
LEVELS=('CH','APP','V2C','LAMBDA','C2V','SWT','REL')
FIELDS=('count','sat','zero','to_zero')
STATS=['Q_'+q+'_'+field for q in LEVELS for field in FIELDS]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def width(c):
    return 448 if c=='u15' else 320 if c in ('u13','r15') else 192


def invoke(cmd,guard=True):
    p=subprocess.run(list(map(str,cmd)),cwd=BUILD,capture_output=True)
    if p.returncode or (guard and b'allocations=0 ge=0' not in p.stderr):
        raise RuntimeError((cmd,p.stderr.decode()[-1200:]))
    return p.stdout


def matrices(c):
    return [BUILD/'matrices'/c/(m+'.txt') for m in ('hx','hz')]


def name(stage,job):
    c,p,_,seed,j=job
    return BUILD/'shards'/stage/f'{c}_{p}_{seed}_{j}.gz'


def read(stage,job):
    return gzip.decompress(name(stage,job).read_bytes())


def jobs(points):
    return [(*point,1000*j) for point in points for j in range(point[2])]


def cold(stage,points,worker):
    folder=BUILD/'shards'/stage
    folder.mkdir(exist_ok=True,parents=True)
    def run(job):
        data=worker(job)
        dst=name(stage,job)
        zipped=gzip.compress(data,compresslevel=2,mtime=0)
        dst.write_bytes(zipped)
        return dst.name,digest(data),digest(zipped)
    tasks=jobs(points)
    print('COLD',stage,'seed(s)',sorted({x[3] for x in points}),'shards',len(tasks),flush=True)
    manifest=[]
    with ThreadPoolExecutor(int(os.getenv('P43_WORKERS','8'))) as pool:
        for i,row in enumerate(pool.map(run,tasks)):
            manifest.append(' '.join(row))
            if (i+1)%25==0 or i==len(tasks)-1:
                print(stage,i+1,'/',len(tasks),flush=True)
    data=('\n'.join(manifest)+'\n').encode()
    (folder/'sha256.txt').write_bytes(data)
    print(stage,'manifest SHA256',digest(data),'legacy comparator' if stage=='osd' else 'allocations=0 ge=0')


def old(job):
    c,p,_,seed,j=job
    args=[OLD,*matrices(c),p/100,j,1000,seed,0]
    r=invoke(args,False)
    assert len(r.splitlines())==1000
    return r


@lru_cache(None)
def estimate(n,errors,repair,new):
    return estimates(n,errors,repair,new)


def metrics(c,p,n,seed,method,count,baseline='FP64'):
    d=count
    assert d['N']==n and d['errors']==d['direct']+d['miss']+d['hit_wrong']
    t=d['trigger']
    row=dict(code=c,p=p/100,N=n,seed=seed,method=method,baseline=baseline,errors=d['errors'],
             direct=d['direct'],miss=d['miss'],hit_wrong=d['hit_wrong'],trigger=t,
             trigger_rate=t/n,bp_convergence=1-t/n,avg_iter=d['iterations']/n,
             **estimate(n,d['errors'],d['repair'],d['new']))
    row.update({k:d[k] for k in STATS})
    return row


def precheck():
    for n in (5000,10000,20000,50000):
        z=estimate(n,0,0,0)['high_pp']
        print('CP feasibility N',n,'zero-discordance high_pp',z)
        assert z<.15
    assert estimate(10000,0,20,0)['high_pp']<0
