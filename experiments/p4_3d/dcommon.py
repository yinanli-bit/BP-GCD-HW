"""Read-only frozen inputs. All new artifacts are isolated in p4_3d."""
import sys
sys.dont_write_bytecode=True
import csv, json, hashlib, subprocess
from pathlib import Path
from functools import lru_cache

SRC=Path(__file__).resolve().parent
ROOT=SRC.parents[1]
BUILD=ROOT/'build/p4_3d'
OUT=ROOT/'results/p4_3d'
B=ROOT/'results/p4_3b'
C=ROOT/'results/p4_3c'
for d in (BUILD,OUT,SRC):
    assert d.resolve()==d
sys.path.insert(1,str(ROOT/'experiments/p4_3b'))
from matrices import Axis, gross, prepare, q, DIGEST, relations
from frontend import graph, colors
# The historical import chain prepends architecture and experiments.
sys.path.insert(0,str(SRC))
CODES=('gross','r9','r13')
AUXILIARY=('u9','u13','u15')
TAG_B='p4-3b-task002b-pass'
TAG_C='p4-3c-task002c-locked'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def dump(name,data,compact=False):
    fmt={'separators':(',',':')} if compact else {'indent':2}
    (OUT/name).write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,**fmt)+'\n')

def table(name,rows):
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with (OUT/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fields,lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))

@lru_cache(None)
def axes(code):
    assert code in CODES+AUXILIARY
    hx,hz=gross() if code=='gross' else prepare.build(code)
    result=[]
    for h in (hz,hx):
        rank=q.gf2_rank(h)
        result.append(Axis(h.cols,len(h.rows),rank,h.cols-rank,
                           128 if code=='gross' else 64,tuple(h.rows),relations(h)))
    return tuple(result)

def inputs():
    for code in CODES+AUXILIARY:
        hx,hz=gross() if code=='gross' else prepare.build(code)
        path=BUILD/code
        q.save_stabilizers(path,hx,hz)
        files=[path/'hx.txt',path/'hz.txt']
        target=DIGEST if code=='gross' else tuple(prepare.CODES[code][p.name] for p in files)
        assert tuple(map(sha,files))==target
        ids=sum(colors(axes(code)),[])
        (path/'frozen.spec').write_text('1 6 8 6 '+' '.join(map(str,ids))+'\n10 5 3 3\n')

def call(exe,code,p,seed,n,mode,first=0):
    path=BUILD/code
    cmd=[BUILD/exe,path/'hx.txt',path/'hz.txt',axes(code)[0].u,f'{p/100:.2f}',
         first,n,seed,path/'frozen.spec',mode]
    result=subprocess.run(list(map(str,cmd)),capture_output=True,cwd=BUILD)
    if result.returncode or b'allocations=0 ge=0' not in result.stderr:
        raise RuntimeError((cmd,result.returncode,result.stderr.decode()[-1200:]))
    return result.stdout,result.stderr.decode().strip()

@lru_cache(None)
def frozen(code,k):
    def pick(f,name,variant=False):
        match,=[r for r in read(f/name) if r['code']==code and int(r['K'])==k
                and (not variant or r['variant']=='Tier1')]
        return match
    return (pick(C,'c1_qbp_speedup_compare.csv',True),pick(B,'b1_k1_ports_e2e.csv'))

if __name__=='__main__':
    inputs()

