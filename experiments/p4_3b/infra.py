"""TASK-002B deterministic, cold, 1,000 frame units. No external writes."""
from matrices import ROOT, BUILD, OUT, profiles, save
import subprocess, sys, hashlib, gzip, os
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from collections import Counter
sys.path.insert(0,str(ROOT/'experiments'))
from run import estimates

EXPLORE=82031
VERIFY=943817
PLAN=(1,6,8,6)
SPEC=(10,5,3,3)
RHO=['u8.4','u9.4','u12.7']

def spec(c,stage='trace'):
    return BUILD/(c+'.'+stage+'.spec')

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
    with ThreadPoolExecutor(int(os.getenv('P43B_WORKERS','8'))) as pool:
        for i,row in enumerate(pool.map(run,tasks)):
            manifest.append(' '.join(row))
            if (i+1)%(200 if len(tasks)>500 else 25)==0 or i==len(tasks)-1:
                print(stage,i+1,'/',len(tasks),flush=True)
    data=('\n'.join(manifest)+'\n').encode()
    (folder/'sha256.txt').write_bytes(data)
    print(stage,'manifest SHA256',digest(data),'allocations=0 ge=0')


@lru_cache(None)
def estimate(n,errors,repair,new):
    return estimates(n,errors,repair,new)


def metrics(c,p,n,seed,method,count,baseline='FP64'):
    d=count
    assert d['N']==n and d['errors']==d['direct']+d['miss']+d['hit_wrong']+d['unresolved']
    t=d['trigger']
    row=dict(code=c,p=p/100,N=n,seed=seed,method=method,baseline=baseline,errors=d['errors'],
             direct=d['direct'],miss=d['miss'],hit_wrong=d['hit_wrong'],trigger=t,
             trigger_rate=t/n,bp_convergence=1-t/n,avg_iter=d['iterations']/n,
             **estimate(n,d['errors'],d['repair'],d['new']))
    row.update({k:d[k] for k in STATS})
    return row


