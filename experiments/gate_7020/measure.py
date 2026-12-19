"""Common prefix, distinct WP3/WP4 denominators. No reuse of P4-2 shards."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import subprocess
import sys
from inputs import ROOT, BUILD, profiles, command, save

sys.path.insert(0,str(ROOT/'experiments'))
from run import estimates

FORMATS = ('FP64','u8.4','u8.3','u12.7')
SCORERS = ('PW','Exact-4State-SWT-FP64','Exact-4State-SWT-s8.2','PW-TieBreak-SWT','Marginal-Sum')


def plan():
    for c in ('gross','u13','r13'):
        for p in ((50,70,85,100,120) if c=='gross' else (70,100,120)):
            n3 = 10000 if c=='gross' and p in (70,100) else 5000
            n4 = 0 if p in (50,85) else 10000 if p==100 and c!='r13' else 5000
            yield c,p,n3,n4


def preflight():
    print('seed=82031. Same frame prefix. No pooling. Candidate rho priority u8.4 > u8.3 > u12.7.')
    print('WP4 gate metric: Exact-4State-SWT-s8.2, signed coefficients RNE scale=4. No retuning.')
    for n,rep in [(5000,0),(10000,0),(10000,20),(10000,50)]:
        e=estimates(n,0,rep,0)
        print('CP feasibility N',n,'repair',rep,'new=0 high_pp',e['high_pp'])
        assert e['high_pp'] < (0 if rep else .15)


def measure(axes):
    preflight()
    shards = BUILD/'shards'
    shards.mkdir(exist_ok=True)
    def launch(point):
        c,p,n3,n4,j=point
        result=subprocess.run(command(c,axes[c],p,j,1000,n3,n4),capture_output=True)
        if result.returncode:
            raise RuntimeError((point,result.stderr))
        assert b'allocations=0 ge=0' in result.stderr
        (shards/f'{c}_{p}_{j}').write_bytes(result.stdout)
        return point,result.stderr.decode().strip()
    jobs = [(*row,j) for row in plan() for j in range(0,max(row[2:]),1000)]
    with ThreadPoolExecutor(8) as pool:
        for idx,(point,status) in enumerate(pool.map(launch,jobs),1):
            print(f'cold shard {idx}/{len(jobs)}',point,status,flush=True)
    reference_check(axes)
    return aggregate(axes)


def add(a,bad,miss,ref):
    assert bad>=miss
    a.update(errors=bad,miss=miss,hit_wrong=bad-miss,repair=ref*(1-bad),new=bad*(1-ref))


def reference_check(axes):
    # Use the uninstrumented stock CLI on one full shard per point.
    bplan=BUILD/'B128.txt'
    bplan.write_text('B128 2 16 8 128 12 128 0 1 1 0 0 8 0 0 1\n')
    for c,p,n3,n4 in plan():
        width=next(w for w in (192,320,448) if w>=axes[c][0].n)
        path=BUILD/'matrices'/c
        binary=BUILD/'baseline/build/bin'/f'ref_{width}'
        planfile=bplan if c=='gross' else ROOT/'reference/C64.txt'
        raw=subprocess.check_output([binary,path/'hx.txt',path/'hz.txt',str(p/1000),
                                     '0','1000','82031',planfile,'0'])
        rows=iter(raw.splitlines())
        for i,line in enumerate((BUILD/'shards'/f'{c}_{p}_0').read_bytes().splitlines()):
            f,it,tr,direct,*v=map(int,line.split())
            bp=list(map(int,next(rows).split(b',')))
            assert (bp[:5]==[i,0,tr+direct,tr,it] and f==i)
            if tr:
                next(rows)  # independent CorePW baseline emitted by reference
                r=list(map(int,next(rows).split(b',')))
                assert r[:4]==[f,2,v[0],128] and (r[5]==0)==bool(v[1])
        assert next(rows,None) is None
        print('stock FP64 BP/errors/miss per-frame PASS',c,p,'first=0 count=1000')


def aggregate(axes):
    wp3,wp4=[],[]
    for c,p,n3,n4 in plan():
        counts={name:Counter() for name in FORMATS+SCORERS}
        digest=hashlib.sha256()
        for j in range(0,max(n3,n4),1000):
            data=(BUILD/'shards'/f'{c}_{p}_{j}').read_bytes()
            digest.update(data)
            lines=data.splitlines()
            assert len(lines)==1000
            for r,line in enumerate(lines):
                f,it,tr,direct,*values=map(int,line.split())
                assert f==j+r and 1<=it<=8 and not (tr and direct)
                names=(FORMATS if f<n3 else ( ))+(SCORERS if f<n4 else ( ))
                for name in names:
                    counts[name].update(frames=1,trigger=tr,direct=direct,iterations=it,errors=direct)
                if not tr:
                    assert not values
                    continue
                ref,miss,*v=values
                if f<n3:
                    add(counts['FP64'],ref,miss,ref)
                    counts['FP64']['rho_zero']+=v.pop(0)
                    for name in FORMATS[1:]:
                        bad,m,sat,zero,rounded,*v=v
                        add(counts[name],bad,m,ref)
                        counts[name].update(rho_sat=sat,rho_zero=zero,rho_to_zero=rounded)
                if f<n4:
                    add(counts['PW'],ref,miss,ref)
                    for name,bad in zip(SCORERS[1:],v[:4]):
                        add(counts[name],bad,miss,ref)
                    for h,label in enumerate('XZC'):
                        for k,m in enumerate(('sat','zero','to_zero')):
                            counts[SCORERS[2]][label+'_'+m]+=v[4+3*h+k]
                    v=v[13:]
                assert not v
        print('frame records',c,p,'sha256',digest.hexdigest())
        for names,N,out in [(FORMATS,n3,wp3),(SCORERS,n4,wp4)]:
            if not N:
                continue
            base=counts[names[0]]
            for name in names:
                d=counts[name]
                assert d['frames']==N and all(d[t]==base[t] for t in ('trigger','iterations','direct'))
                assert d['errors']==d['direct']+d['miss']+d['hit_wrong']
                assert d['errors']-base['errors']==d['new']-d['repair']
                est=estimates(N,d['errors'],d['repair'],d['new'])
                row=dict(code=c,plan='B128' if c=='gross' else 'C64',seed=82031,p=p/1000,N=N,method=name,
                         trigger=d['trigger'],trigger_rate=d['trigger']/N,avg_iter=d['iterations']/N,
                         direct=d['direct'],miss=d['miss'],hit_wrong=d['hit_wrong'],errors=d['errors'],
                         **est,significant_worse=int(est['low_pp']>0))
                if names==FORMATS:
                    fixed=name!=names[0]
                    row.update(rho_samples=2*axes[c][0].n*d['trigger'],rho_sat=d['rho_sat'],
                               rho_zero=d['rho_zero'],rho_to_zero=d['rho_to_zero'],
                               rank_checks=2*d['trigger'] if fixed else 0,rank_mismatch=0,
                               precision_pass=int(est['delta_pp']<=.15 and est['low_pp']<=0))
                else:
                    assert d['miss']==base['miss']
                    row.update(hw_reduction=(base['hit_wrong']-d['hit_wrong'])/base['hit_wrong']
                               if base['hit_wrong'] else 0,coeff_per_type=d['trigger']*axes[c][0].n if name==SCORERS[2] else 0)
                    for h in 'XZC':
                        for m in ('sat','zero','to_zero'):
                            row[h+'_'+m]=d[h+'_'+m]
                out.append(row)
    assert len(wp3)==44 and len(wp4)==45
    save('wp3_rho_quant.csv',wp3)
    save('wp4_soft_mfe.csv',wp4)
    return wp3,wp4


if __name__=='__main__':
    measure(profiles())

