"""Paired full-frame scores; outside the decoder trust boundary."""
from infra import (BUILD, FLOOR, VERIFY, STATS, EXPLORE, invoke, width, matrices, read,
                   jobs, cold, save, estimate, metrics, Counter, OLD, digest, old)


def cli(job,mode='float',extra=()):
    c,p,_,seed,first=job
    return invoke([BUILD/f'{mode}_{width(c)}',*matrices(c),128 if c=='gross' else 64,
                   p/100,first,1000,seed,*extra])


def parse(stage,job,methods):
    lines=read(stage,job).splitlines()
    assert len(lines)==1000+methods
    samples=[]
    for i,line in enumerate(lines[:1000]):
        f,*v=map(int,line.split())
        assert f==job[-1]+i and len(v)==methods*4
        samples.append(list(zip(*([iter(v)]*4))))
    counts=[]
    for i,line in enumerate(lines[1000:]):
        marker,index,*v=line.split()
        assert marker==b'M' and int(index)==i and len(v)==len(STATS)
        counts.append(Counter(dict(zip(STATS,map(int,v)))))
    return samples,counts


def add(d,out,base):
    it,tr,bad,miss=out
    assert 1<=it<=12 and 0<=miss<=tr<=1 and miss<=bad<=1
    d['N']+=1
    d['iterations']+=it
    d['trigger']+=tr
    d['errors']+=bad
    d['direct']+=bad*(1-tr)
    d['miss']+=miss
    d['hit_wrong']+=bad*tr-miss
    d['repair']+=base*(1-bad)
    d['new']+=bad*(1-base)


def collect(stage,points,names):
    rows=[]
    for point in points:
        c,p,k,seed=point
        accum=[Counter() for _ in names]
        for job in jobs([point]):
            records,stats=parse(stage,job,len(names))
            for d,counters in zip(accum,stats):
                d.update(counters)
            for frame in records:
                for d,out in zip(accum,frame):
                    add(d,out,frame[0][2])
        for method,d in zip(names,accum):
            assert d['errors']-accum[0]['errors']==d['new']-d['repair']
            row=metrics(c,p,1000*k,seed,method,d,names[0])
            row.update(direct_delta_pp=100*(d['direct']-accum[0]['direct'])/d['N'],
                       trigger_delta_pp=100*(d['trigger']-accum[0]['trigger'])/d['N'],
                       trigger_change=(d['trigger']/accum[0]['trigger']-1 if accum[0]['trigger'] else ''),
                       iter_change=d['iterations']/accum[0]['iterations']-1)
            rows.append(row)
    return rows


def gate21(with_osd=True):
    if with_osd:
        print('P3 old executable SHA256',digest(OLD.read_bytes()))
        cold('osd',FLOOR,old)
    cold('g21',FLOOR,cli)
    rows=[]
    names=['B128-FP64','B128-u8.4','BP-OSD-0','BP-qOSD-7','BP-qOSD-10','BP-LCOSD']
    for point in FLOOR:
        c,p,k,seed=point
        counts=[Counter() for _ in names]
        for job in jobs([point]):
            ours,meters=parse('g21',job,2)
            osd=read('osd',job).splitlines()
            assert len(osd)==len(ours)
            for d,s in zip(counts,meters):
                d.update(s)
            for i,(frame,line) in enumerate(zip(ours,osd)):
                f,bpw,tr,it,*errors=map(int,line.split(b','))
                assert f==job[-1]+i and len(errors)==4 and all(x in (0,1) for x in errors)
                assert all((it,tr,bpw)==(n,t,int(bool(t or bad))) for n,t,bad,_ in frame)
                assert tr or all(x==bpw for x in errors)
                frame.extend((it,tr,err,0) for err in errors)
                for d,out in zip(counts,frame):
                    add(d,out,errors[1])
                    d['repair_fp']+=frame[0][2]*(1-out[2])
                    d['new_fp']+=out[2]*(1-frame[0][2])
        for method,d in zip(names,counts):
            n=k*1000
            row=metrics(c,p,n,seed,method,d,names[3])
            if method.startswith('BP-'):
                row['miss']=row['hit_wrong']=''
                for field in STATS:
                    row[field]=counts[0][field] if field.split('_')[1] not in ('SWT','REL') else ''
            assert row['errors']-counts[3]['errors']==row['new']-row['repair']
            against=estimate(n,d['errors'],d['repair_fp'],d['new_fp'])
            for field in ('repair','new','low_pp','high_pp','delta_pp'):
                row[field+'_vs_fp64']=against[field]
            row['bp_records_checked']=n
            rows.append(row)
        print('G21',seed,p,k*1000,'BP matched, errors',[d['errors'] for d in counts])
    save('g21_gross_floor.csv',rows)
    problems=[]
    for seed in (EXPLORE,VERIFY):
        for method in names[:2]:
            series=[d for d in rows if d['seed']==seed and d['method']==method]
            for a,b in zip(series,series[1:]):
                if a['LER']>b['LER']:
                    problems.append((seed,method,'nonmonotone',a['p']))
            for d in series:
                if d['low_pp']>0 and (seed==VERIFY or d['p']<=.05):
                    problems.append((seed,method,'worse',d['p']))
    print('Gate 2.1',problems or 'PASS')
    return rows,problems
