"""Per-frame latency and FIFO admission for two independent output paths."""
from dcommon import BUILD,OUT,ROOT,CODES,call,table,read,sha,dump
from concurrent.futures import ThreadPoolExecutor
import gzip,math,json
import numpy as np

N=100000
WARM=5000
PTS=[(c,p) for c in CODES for p in ((3,5,7,10) if c=='gross' else (3,10))]
TARGETS=(.001,.0001)

def collect():
    # Draw only once per code, p and sample number. Same trace drives K=1 and K=2.
    jobs=[(c,p,start) for c,p in PTS for start in range(0,N+WARM,5000)]
    def chunk(job):
        c,p,start=job
        raw,_=call('measure',c,p,943817,5000,'profile',start)
        assert len(raw)==5000 and 1<=min(raw)<=max(raw)<=7
        return raw
    with ThreadPoolExecutor(8) as pool:
        pieces=list(pool.map(chunk,jobs))
    index=[]
    for code,p in PTS:
        data=b''.join(part for job,part in zip(jobs,pieces) if job[:2]==(code,p))
        assert len(data)==N+WARM
        path=BUILD/f'{code}_p{p}.exits'
        path.write_bytes(data)
        index.append(dict(code=code,p=p/100,seed=943817,path=str(path.relative_to(ROOT)),
                          N=N,warmup=WARM,sha256=sha(path)))
    print('A3 cold',len(jobs),'shards × 5000, allocations=0 ge=0',flush=True)
    return index

def delays(sample,d):
    tr=sample==7
    it=np.minimum(sample,6)
    C=int(d['per_iter'])
    end=it*C+tr*int(d['transfer'])
    intrinsic=end+tr*int(d['L_gcd'])
    # After an actual trigger, overlap the Z guard and GCD credit wait.
    # Do not inspect the next frame or charge GCD latency as QBP occupancy.
    hold=max(int(d['a1_deferral_cycles']),int(d['II_gcd'])-int(d['L_qbp_worst']))
    assert hold==int(d['post_trigger_hold'])
    cost=end+tr*hold
    assert cost.max()<=int(d['II_e2e']) and intrinsic.max()<=int(d['L_e2e_worst'])
    return it,tr,intrinsic,cost

def queue(d,latency,cost,kind,exponential,slack):
    """Vector event recursion, start_i=max(arrive_i, start_(i-1)+cost_(i-1)).
    Time samples are integer acceptance ticks. Poisson events in the same tick queue FIFO.
    """
    mean=float(cost[WARM:].mean())
    prefix=np.cumsum(cost)-cost
    limit=int(d['L_e2e_worst'])+slack
    key=dict(code=d['code'],p=d['p'],seed=943817,K=int(d['K']),arrival=kind,
             N=N,warmup=WARM,deadline_cycles=limit,deadline_slack=slack,service_mean=mean)
    trials={}
    def run(interval):
        if interval in trials: return trials[interval]
        if kind=='periodic':
            arrival=np.arange(len(cost),dtype=np.int64)*interval
        else:
            arrival=np.ceil(exponential*interval).astype(np.int64)
        start=prefix+np.maximum.accumulate(arrival-prefix)
        if not trials:
            # Independently replay all admissions and actual trigger credit.
            release=0
            backend_free=0
            for i in range(len(start)):
                begin=max(release,int(arrival[i]))
                assert begin==start[i]
                if latency[i]>int(d['per_iter'])*6:
                    handoff=begin+int(d['L_qbp_worst'])
                    assert handoff>=backend_free
                    backend_free=handoff+int(d['II_gcd'])
                    release=max(handoff+int(d['a1_deferral_cycles']),backend_free-int(d['L_qbp_worst']))
                else:
                    release=begin+int(latency[i])
                assert release==begin+cost[i]
        wait=(start-arrival)[WARM:]
        response=latency[WARM:]+wait
        late=int(np.count_nonzero(response>limit))
        # Include drain for delivered throughput, even under overload.
        span=int(np.max(start[WARM:]+latency[WARM:])-arrival[WARM])
        result=dict(**key,interval_cycles=interval,offered_per_cycle=1/interval,
                    delivered_per_cycle=N/span,load=mean/interval,stable=interval>mean,
                    misses=late,miss_rate=late/N,max_wait=int(wait.max()),
                    mean_wait=float(wait.mean()),max_response=int(response.max()))
        trials[interval]=result
        return result
    for load in (1.1,1,.95,.9,.8,.6,.4,.2,.1,.05,.02,.01,.005,.001,.0001):
        run(math.ceil(mean/load))
    def good(t,target):
        out=run(t)
        return out['stable'] and out['misses']<=round(target*N)
    thresholds=[]
    for target in TARGETS:
        # Integer bisection, same unit exponential variates throughout. Check
        # adjacent clocks explicitly because rounding Poisson times is discrete.
        lo=int(mean)
        hi=math.ceil(mean*2)
        while not good(hi,target):
            hi*=2
            assert hi<10**11
        while hi-lo>1:
            mid=(hi+lo)//2
            if good(mid,target): hi=mid
            else: lo=mid
        for t in range(hi-2,hi+3):
            if t>0: run(t)
        best=min(t for t,r in trials.items() if r['stable'] and r['miss_rate']<=target)
        while best>1 and good(best-1,target):
            best-=1
        assert good(best,target) and not good(best-1,target)
        thresholds.append(dict(**key,target=target,threshold_interval=best,
            sustainable_per_cycle=1/best,rate_formula=f'f_clk/{best}',
            observed_misses=run(best)['misses'],miss_rate=run(best)['miss_rate'],
            faster_interval=best-1,faster_miss_rate=run(best-1)['miss_rate'],
            faster_stable=run(best-1)['stable']))
    for item in trials.values():
        for label,threshold in zip(('1em3','1em4'),thresholds):
            item['threshold_interval_'+label]=threshold['threshold_interval']
            item['sustainable_per_cycle_'+label]=threshold['sustainable_per_cycle']
            item['meets_'+label]=item['stable'] and item['miss_rate']<=threshold['target']
    return sorted(trials.values(),key=lambda r:r['interval_cycles']),thresholds

def analyze(manifest,rows):
    config={(r['code'],int(r['K'])):r for r in rows}
    cdf=[]
    rate=[]
    thresholds=[]
    for entry in manifest:
        c=entry['code']
        p=int(round(entry['p']*100))
        path=ROOT/entry['path']
        assert sha(path)==entry['sha256']
        # Independent warm-up frames follow the retained block in the generator.
        raw=np.frombuffer(path.read_bytes(),dtype=np.uint8).astype(np.int64)
        assert len(raw)==N+WARM
        sample=np.roll(raw,WARM)
        rng=np.random.Generator(np.random.PCG64(np.random.SeedSequence([943817,CODES.index(c),p])))
        exp_times=np.cumsum(rng.exponential(size=len(sample)))
        for k in (1,2):
            d=dict(config[c,k],p=p/100)
            it,tr,L,cost=delays(sample,d)
            suffix='p003' if p==3 else 'p010'
            if p in (3,10) and int(d['seed_'+suffix])==943817 and int(d['N_'+suffix])<=N:
                src=slice(WARM,WARM+int(d['N_'+suffix]))
                assert abs(it[src].mean()-float(d['avg_iter_'+suffix]))<1e-10
                assert abs(tr[src].mean()-float(d['trigger_rate_'+suffix]))<1e-10
            obs=L[WARM:]
            seq=(BUILD/f'{c}_p{p}_k{k}.frames.csv.gz')
            raw_csv='frame,iterations,trigger,L_intrinsic,service\n'+''.join(
                f'{i-WARM},{it[i]},{int(tr[i])},{L[i]},{cost[i]}\n' for i in range(WARM,len(sample)))
            seq.write_bytes(gzip.compress(raw_csv.encode(),compresslevel=4,mtime=0))
            entry[f'K{k}']=dict(path=str(seq.relative_to(ROOT)),sha256=sha(seq))
            values,counts=np.unique(obs,return_counts=True)
            perc=np.sort(obs)[[49999,89999,98999,99899,-1]]
            r=dict(code=c,p=p/100,seed=943817,K=k,N=N,avg_iter=float(it[WARM:].mean()),
                   trigger_count=int(tr[WARM:].sum()),trigger_rate=float(tr[WARM:].mean()),
                   mean_L=float(obs.mean()),mean_service=float(cost[WARM:].mean()),
                   P50=perc[0],P90=perc[1],P99=perc[2],P99_9=perc[3],Max=perc[4],
                   deadline_cycles=d['L_e2e_worst'],unit='cycles',sample_sha256=sha(seq),
                   cycles=json.dumps(values.tolist()),counts=json.dumps(counts.tolist()),
                   cdf=json.dumps((np.cumsum(counts)/N).tolist()))
            cdf.append(r)
            for kind in ('periodic','poisson'):
                for slack in (0,int(d['II_e2e'])):
                    points,limits=queue(d,L,cost,kind,exp_times,slack)
                    rate.extend(points)
                    thresholds.extend(limits)
        print('A3',c,p,'CDF/queue K=1,2',flush=True)
    table('d3_latency_cdf.csv',cdf)
    table('d3_queueing_rate.csv',rate)
    table('d3_sustainable.csv',thresholds)
    dump('d3_samples.json',dict(exits='1..6 matched, 7 trigger. First 100000 measured, last 5000 for warmup.',
         arrival_rng='numpy PCG64 SeedSequence([943817, code_index, integer_percent]), order gross,r9,r13',
         samples=manifest))
    return cdf,thresholds

if __name__=='__main__':
    analyze(collect(),read(OUT/'d1_a1_ports_e2e.csv'))

