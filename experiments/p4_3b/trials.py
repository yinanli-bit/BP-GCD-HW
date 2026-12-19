"""No optional stopping. Rebuild all 1000-frame shards without cache lookups."""
from infra import (BUILD,EXPLORE,VERIFY,invoke,matrices,spec,save,
                   cold,jobs,read,STATS,metrics,estimate)
from collections import Counter

ENRICH=[('gross',p,k,seed) for seed in (EXPLORE,VERIFY) for p,k in ((3,1000),(5,200))]
U9=[('u9',10,10,VERIFY)]
CTRL=[('gross',10,10,EXPLORE)]+[('gross',p,k,VERIFY) for p,k in ((3,50),(5,20),(7,10),(10,10))]
METHODS={'enrich':['u16.4','u8.4','u9.4'],
         'verify':['u16.4','u8.4','u9.4','u12.7','FP64'],
         'controls':['B128-u8.4','B128-u9.4','BP-OSD-0','BP-qOSD-7','BP-qOSD-10',
                     'BP-LCOSD','Pure-Layered-QBP-T9','Pure-Layered-QBP-T11']}


def launch(stage,points):
    assert points==dict(enrich=ENRICH,verify=U9,controls=CTRL)[stage]
    for n in sorted(set(x[2]*1000 for x in points)):
        print('precheck',stage,n,'zero discordance CP high_pp',estimate(n,0,0,0)['high_pp'])
        assert estimate(n,0,20,0)['high_pp']<0
    def worker(job):
        c,p,_,seed,j=job
        exe='comparator' if stage=='controls' else 'campaign'
        return invoke([BUILD/exe,*matrices(c),128 if c=='gross' else 64,p/100,j,1000,seed,spec(c),stage])
    cold(stage,points,worker)


def histogram(stage,point):
    names=METHODS[stage]
    # Count identical decisions with multiplicities, retaining full same-frame pairing.
    hist=Counter()
    meters=[Counter() for _ in names]
    for job in jobs([point]):
        lines=read(stage,job).splitlines()
        assert len(lines)==1000+len(names)
        for f,line in enumerate(lines[:1000],job[-1]):
            fid,sep,decisions=line.partition(b' ')
            assert int(fid)==f and sep
            hist[decisions]+=1
        for i,record in enumerate(lines[1000:]):
            tag,idx,*q=record.split()
            assert tag==b'M' and int(idx)==i and len(q)==len(STATS)
            meters[i].update(dict(zip(STATS,map(int,q))))
    return hist,meters


def paired(rows,ia,ib,n):
    repair=new=0
    for vector,_,count in rows:
        target,base=vector[ia][2],vector[ib][2]
        repair+=count*(base>target)
        new+=count*(base<target)
    return estimate(n,0,repair,new)


def point_rows(stage,point):
    c,p,k,seed=point
    n=1000*k
    names=METHODS[stage]
    ctrl=stage=='controls'
    verify=stage=='verify'
    common=6 if ctrl else 4 if verify else 3
    match_width=2 if ctrl else common
    histogram_rows,meters=histogram(stage,point)
    records=[]
    for line,number in histogram_rows.items():
        vals=list(map(int,line.split()))
        assert len(vals)==4*len(names)+match_width-1
        vector=[vals[4*j:4*j+4] for j in range(len(names))]
        eq=[1]+vals[4*len(names):]
        assert all(x in (0,1) for x in eq)
        for it,tr,bad,miss in vector:
            assert 1<=it<=11 and 0<=miss<=bad<=1 and miss<=tr<=1
        for i in range(1,common):
            assert vector[i][:2]==vector[0][:2]
            if not vector[0][1]:
                assert vector[i][2:]==vector[0][2:] and all(eq)
        for i in range(1,match_width):
            assert not eq[i] or vector[i][2]==vector[0][2]
        records.append((vector,eq,number))
    base=4 if verify else 0
    results=[]
    for i,(name,d) in enumerate(zip(names,meters)):
        pure=ctrl and i>=6
        for v,eq,num in records:
            it,tr,bad,miss=v[i]
            d['N']+=num
            d['iterations']+=num*it
            d['trigger']+=num*tr
            d['errors']+=num*bad
            d['direct']+=num*bad*(1-tr)
            d['unresolved']+=num*tr*pure
            d['miss']+=num*miss
            d['hit_wrong']+=num*(bad*tr-miss)*(not pure)
            if i<match_width:
                d['equal']+=num*eq[i]*tr
        pair=paired(records,i,base,n)
        d.update(repair=pair['repair'],new=pair['new'])
        r=metrics(c,p,n,seed,name,d,names[base])
        t=d['trigger']
        assert d['Q_CH_count']==n*3*(144 if c=='gross' else 145)
        if i<match_width:
            assert d['Q_REL_count']==t*2*(144 if c=='gross' else 145)
        if stage=='enrich':
            assert t>=300
        if name=='u16.4':
            assert d['Q_REL_sat']==0
        r.update(triggers=t,bp_unmatched_rate=t/n,gcd_trigger_rate=t/n if i<match_width else 0,
                 unresolved=d['unresolved'],postprocess_calls=0 if pure else t,
                 gcd_calls=t if i<match_width else 0,front_mismatch=0 if i<common else '',
                 match_base=names[0] if i<match_width else '',
                 exact_recovery_matches=d['equal'] if i<match_width else '',
                 exact_recovery_match_rate=d['equal']/t if i<match_width else '',
                 full_recovery_match_rate=(n-t+d['equal'])/n if i<match_width else '')
        for key in STATS:
            if not key.endswith('_count'):
                den=r['_'.join(key.split('_')[:2])+'_count']
                assert 0<=r[key]<=den
                r[key+'_rate']=r[key]/den if den else ''
        if i<match_width:
            wilson=estimate(t,d['equal'],0,0)
            r.update(match_lo95=wilson['lo95'],match_hi95=wilson['hi95'])
        else:
            r.update(match_lo95='',match_hi95='')
        for suffix,index in ([('b8',0),('b9',1),('q7',3),('q10',4),('lc',5),('t9',6),('t11',7)]
                             if ctrl else [('u16',0),('u8',1),('u9',2)]):
            pair=paired(records,i,index,n)
            for key in ('repair','new','delta_pp','low_pp','high_pp'):
                r[key+'_vs_'+suffix]=pair[key]
        if not ctrl:
            # Compare the mismatch indicator of each width against u8 on triggered frames only.
            rep=sum(num for v,eq,num in records if i<match_width and eq[i] and not eq[1])
            new=sum(num for v,eq,num in records if i<match_width and not eq[i] and eq[1])
            comparison=estimate(t,0,rep,new)
            for key in ('repair','new','delta_pp','low_pp','high_pp'):
                r['mismatch_'+key+'_vs_u8']=comparison[key] if i<match_width else ''
        if ctrl:
            r['worst_cycles_K1']=6059 if i<2 else 216+534*(9 if i==6 else 11)+38 if pure else ''
            r['worst_cycles_K2']=5172 if i<2 else r['worst_cycles_K1']
            r['list_budget']=[128,128,1,128,1024,128,0,0][i]
        results.append(r)
    for d in results:
        assert d['new']-d['repair']==d['errors']-results[base]['errors']
    return results


def evaluate(stage,points):
    rows=[]
    for pt in points:
        group=point_rows(stage,pt)
        print(stage,pt,'errors',[d['errors'] for d in group],'triggers',[d['trigger'] for d in group],
              'exact matches',[d['exact_recovery_matches'] for d in group])
        rows.extend(group)
    file={'enrich':'b2_rho_enriched','verify':'b2_u9_verify','controls':'b3_same_frontend_baselines'}
    save(file[stage]+'.csv',rows)
    return rows

