"""Separated A4 screen and paired N2/N4 comparisons."""
from dcommon import B,BUILD,read,table,call,sha
from infra import STATS,estimate
from concurrent.futures import ThreadPoolExecutor
import gzip,math
import numpy as np

POINTS={3:50000,5:20000,7:10000,10:10000}
MARGINS=(0.50,0.75)
BASE='B128-u8.4'
B3=read(B/'b3_same_frontend_baselines.csv')
FIELDS='code p N seed method baseline errors direct miss hit_wrong trigger trigger_rate avg_iter LER repair new delta_pp low_pp high_pp unresolved gcd_trigger_rate'.split()

def binom(n,k,p,upper=False):
    """Binomial lower P(X<=k) or upper P(X>=k); keep small tails directly."""
    if p==0: return float(k<=0 if upper else k>=0)
    if p==1: return float(k<=n if upper else k>=n)
    if upper and k==0: return 1.
    if upper and k<n*p: return 1-binom(n,k-1,p)
    if not upper and k>n*p: return 1-binom(n,k+1,p,True)
    if k<0 or k>n: return 0.
    u=math.exp(math.lgamma(n+1)-math.lgamma(k+1)-math.lgamma(n-k+1)+
               k*math.log(p)+(n-k)*math.log1p(-p))
    total=u
    for i in (range(k,n) if upper else range(k,0,-1)):
        u*=((n-i)/(i+1)*p/(1-p) if upper else i/(n-i+1)*(1-p)/p)
        total+=u
        if u<1e-16*total: break
    return min(1.,total)

def one_side(n,plus,minus,margin):
    """Conservative exact H0: p_plus - p_minus >= margin.
    Invert two one-sided binomial bounds on the paired discordance cells
    with equal alpha split. At the null boundary find their intersection.
    """
    lo,hi=0.,(1-margin)/2
    for _ in range(60):
        x=(lo+hi)/2
        left=binom(n,plus,x+margin)
        right=binom(n,minus,x,True)
        if left>right: lo=x
        else: hi=x
    return min(1.,2*min(binom(n,plus,lo+margin),binom(n,minus,hi,True)))

def tost(n,repair,new,m):
    lower=one_side(n,repair,new,m/100)
    upper=one_side(n,new,repair,m/100)
    return lower,upper,max(lower,upper)<.05

def measured(stage,p,n,seed,names):
    assert n%1000==0
    folder=BUILD/stage
    folder.mkdir(exist_ok=True)
    def worker(first):
        raw,_=call('measure','gross',p,seed,1000,stage,first)
        dest=folder/f'{seed}_p{p}_{first}.gz'
        dest.write_bytes(gzip.compress(raw,mtime=0))
        lines=raw.splitlines()
        assert len(lines)==1000+len(names)
        values=np.fromstring(b' '.join(lines[:1000]),sep=' ',dtype=np.int64).reshape(1000,-1)
        assert np.array_equal(values[:,0],np.arange(first,first+1000))
        meter=[]
        for i,line in enumerate(lines[1000:]):
            tag,index,*c=line.split()
            assert tag==b'M' and int(index)==i and len(c)==len(STATS)
            meter.append(list(map(int,c)))
        return values[:,1:].reshape((1000,len(names),4)),meter,sha(dest)
    with ThreadPoolExecutor(8) as pool:
        parts=list(pool.map(worker,range(0,n,1000)))
    data=np.concatenate([v for v,_,_ in parts])
    stats=np.sum([m for _,m,_ in parts],axis=0)
    (folder/f'{seed}_p{p}.sha256').write_text(''.join(
        f'{digest}  {seed}_p{p}_{i*1000}.gz\n' for i,(_,_,digest) in enumerate(parts)))
    base=data[:,0,2]
    rows=[]
    for j,name in enumerate(names):
        it,tr,bad,miss=data[:,j,:].T
        pure=name.startswith('Pure')
        assert (tr<=1).all() and (miss<=bad).all() and (miss<=tr).all()
        if not pure:
            assert np.array_equal(data[:,j,:2],data[:,0,:2])
        else:
            assert (bad>=tr).all()
        errors=int(sum(bad))
        rep=int((base>bad).sum())
        new=int((base<bad).sum())
        r=dict(code='gross',p=p/100,N=n,seed=seed,method=name,baseline=BASE,errors=errors,
               direct=int((bad*(1-tr)).sum()),miss=int(miss.sum()),
               hit_wrong=0 if pure else int((bad*tr-miss).sum()),
               trigger=int(tr.sum()),trigger_rate=tr.mean(),avg_iter=it.mean(),
               unresolved=int(tr.sum()) if pure else 0,gcd_trigger_rate=0 if pure else tr.mean(),
               **estimate(n,errors,rep,new),**dict(zip(STATS,stats[j].tolist())))
        assert errors==sum(r[k] for k in ('direct','miss','hit_wrong','unresolved'))
        assert errors==int(base.sum())+new-rep
        assert r['Q_CH_count']==432*n and r['Q_APP_count']==int(it.sum())*864*3
        for target in B3:
            if (int(target['seed']),float(target['p']),target['method'])==(seed,p/100,name):
                for key in ['N','errors','direct','miss','hit_wrong','trigger','repair','new','unresolved','avg_iter',*STATS]:
                    assert float(target[key])==r[key],(key,target[key],r[key])
        rows.append(r)
    print('cold',stage,p,n,seed,'errors',[r['errors'] for r in rows],'allocations=0 ge=0',flush=True)
    return rows

def a4():
    # Power sanity before reading the screen. Thirty repairs and no new error
    # is both sufficient in effect size and statistically reachable.
    proof=estimate(10000,0,30,0)
    assert proof['delta_pp']<=-.30 and proof['high_pp']<0
    print('A4 preflight N=10000 repair=30 new=0 upper95_pp',proof['high_pp'])
    names=[BASE,'W16-u8.4']
    rows=[]
    for p in (10,7):
        rows+=measured('explore',p,10000,82031,names)
    def passes(r):
        return r['new']-r['repair']<=-30 and r['high_pp']<0
    passed=passes(rows[1])
    print('A4 decision p=.10',rows[1]['delta_pp'],rows[1]['high_pp'],'qualifies',passed,flush=True)
    if passed:
        for p in (10,7):
            rows+=measured('qualified',p,10000,943817,names)
    assert passed or all(r['seed']==82031 for r in rows)
    for r in rows:
        w=8 if r['method']==BASE else 16
        # W_anchor retains one running minimum per wave, unchanged depth.
        pw=2*w*9+4+4+1+3+1
        extra=(w-8)*222+(pw-157)
        assert pw in (157,301)
        r.update(K=1,W=w,waves=w,candidates=16*w,list_depth=2*w*9,pw_cycles=pw,
                 extra_GCD_cycles=extra,L_gcd=2601+extra,II_gcd=w*222,
                 L_e2e_worst=1904+2601+extra,II_e2e=max(1904+39,w*222),
                 exploratory_gate_pass=passed,ran_943817=passed,
                 action='review_only' if passed else 'stop_drop_W16',
                 paired_CI='Bonferroni CP 95%',allocations=0,ge=0)
    # Subsequent stages may use 943817 only for their own frozen measurements.
    table('d3_a4_w16_mfe.csv',rows)
    return rows



def controls():
    for n in set(POINTS.values()):
        for m in MARGINS:
            assert tost(n,0,0,m)[-1]
        assert estimate(n,0,20,0)['high_pp']<0
    rows=[]
    for seed in (82031,943817):
        for p,n in POINTS.items():
            names=[BASE]+[f'Pure-Layered-QBP-T{t}' for t in (11,14,15)]
            chunk=measured('pure',p,n,seed,names)
            for item in chunk:
                t=0 if item['method']==BASE else int(item['method'].split('-T')[-1])
                item.update(source='cold',max_iter=t or 6,worst_cycles_K1=311*t if t else 4505,
                            worst_cycles_K2=311*t if t else 3618,
                            fits_K1=(311*t<=4505),fits_K2=(311*t<=3618))
            rows.extend(chunk)
            for r in B3:
                if int(r['seed'])!=seed or float(r['p'])!=p/100 or not r['method'].startswith('BP-qOSD'):
                    continue
                item={k:r[k] for k in FIELDS+STATS}
                assert int(item['N'])==n and item['baseline']==BASE
                repair,new=int(item['repair']),int(item['new'])
                assert int(item['errors'])-chunk[0]['errors']==new-repair
                stats=estimate(n,int(r['errors']),repair,new)
                assert all(abs(stats[k]-float(r[k]))<1e-10 for k in ('delta_pp','low_pp','high_pp'))
                item.update(source='p4_3b/b3 paired cells',max_iter=6,
                            tost_alpha=.05,tost_method='paired discordance CP-Bonferroni')
                for margin in MARGINS:
                    lo,hi,eq=tost(n,repair,new,margin)
                    label='050' if margin==.50 else '075'
                    item['p_lower_'+label]=lo
                    item['p_upper_'+label]=hi
                    item['equivalent_'+label]=eq
                    item['conclusion_'+label]='在预设界内通过等价检验' if eq else '未检出统计显著差异，等价性未证实'
                    if not eq:
                        assert stats['low_pp']<=0<=stats['high_pp']
                rows.append(item)
    assert len(rows)==42
    table('d3_baselines_updated.csv',rows)
    return rows


if __name__=='__main__':
    a4()
    controls()
