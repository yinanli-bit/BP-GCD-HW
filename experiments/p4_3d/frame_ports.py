"""Cross-frame A1 controller, 192-bit handoff and frozen backend port replay."""
from dcommon import CODES,BUILD,OUT,table,axes,frozen,dump,sha
from golden import physical,EXPECTED
from schedule_opt import check
from replay43 import syn,prepare_axis
from schedule_p4_3b import Schedule
from ports_p4_3b import audit
from types import SimpleNamespace as Obj
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from math import log1p,exp
from copy import copy,deepcopy

def decode_trace(c,axes):
    # Parsing from p4_3b/replay43.py, with no write to the original trace.
    frac=4
    path=BUILD/(c+'.integer_trace')
    assert sha(path)==EXPECTED[c]
    data=path.read_bytes()
    rom=[Obj(H=[],T=[],original=[[] for _ in range(16)],pairs=[[] for _ in range(16)])
         for _ in axes]
    frames=[]
    early=Obj(stim=[(0,0,[])]*2,post=[])
    for line in data.splitlines():
        tag,*x=line.split()
        i=int(x[0])
        if tag==b'H':
            rom[i].H.append(int(x[1],2))
        elif tag==b'T':
            rom[i].T.append(int(x[1],2))
        elif tag==b'G':
            b,j,g=int(x[1]),int(x[2]),int(x[3],2)
            rom[i].original[b].append(j)
            rom[i].pairs[b].append((j,g))
        elif tag==b'EARLY':
            early.prior=i
            early.post.append(list(map(int,x[1:])))
        elif tag==b'FRAME':
            frames.append(Obj(fid=i,best=int(x[1]),selected=list(map(int,x[2:4])),anchors=list(map(int,x[4:6])),
                              prior=int(x[6]),post=[],stim=[],gold=[]))
        elif tag==b'APP':
            frames[-1].post.append(list(map(int,x)))
        elif tag==b'IN':
            assert i==len(frames[-1].stim)
            frames[-1].stim.append((int(x[1],2),int(x[2],2),[int(s) for s in x[3:]]))
        else:
            assert tag==b'PW'
            frames[-1].gold.append((i,int(x[1],2),int(x[2],2)))
    for a,r in zip(axes,rom):
        assert tuple(r.H)==a.H and len(r.T)==a.m
        r.F,r.G=[],[]
        for seq in r.pairs:
            f,g=zip(*sorted(seq))
            assert len(set(f))==a.f
            free=sum(1<<j for j in f)
            assert all((v&free)==1<<j and not syn(a,v) for j,v in zip(f,g))
            r.F.append(f)
            r.G.append(g)
    assert len(frames)==24
    for frame in frames:
        assert len(frame.gold)==128 and len(frame.stim)==2
        frame.axes=[prepare_axis(a,r,v,frac) for a,r,v in zip(axes,rom,frame.stim)]
        assert [sum(1<<b for b in x.ids) for x in frame.axes]==frame.selected
        assert frame.anchors==[a.anchor for a in frame.axes]
    return rom,frames,early

class Monitor:
    """Frozen audit performs its own chronological data/port checks on writable RAMs.
    Here we check fixed ROM read ports and collect per-bank operation counts.
    """
    def __init__(self):
        self.hits=Counter()
        self.reads=Counter()
        self.writes=Counter()
        self.fifo={}
    def event(self,bank,addr,t,write=0,ports=1,mult=1):
        name=bank[0]
        if write: self.writes[name]+=mult
        else: self.reads[name]+=mult
        if name in ('G','T0','tails','scan_mask','risk_mask','handoff'):
            key=bank,t,write
            self.hits[key]+=1
            assert self.hits[key]<=(2 if name=='G' else 1)
            if name=='handoff':
                assert self.fifo.get((t,1-write))!=addr
                self.fifo[t,write]=addr
        return t if write else t+2

# Independent PWL reconstruction for both orientations of the physical word.
KNOT=[round(16384*log1p(exp(-i/4))) for i in range(32)]+[0]
def rne(z,b):
    a,r=divmod(abs(z),1<<b)
    a+=2*r>(1<<b) or (2*r==(1<<b) and (a&1))
    return -a if z<0 else a

def soft(a,b):
    k,r=divmod(abs(a-b),8)
    corr=0 if k>=32 else KNOT[k]-rne((KNOT[k]-KNOT[k+1])*r,3)
    return min(a,b)*512-corr

def marginal(x,y,z):
    d=soft(x,y)-soft(0,z)
    return (int(d<0)<<8)|min(255,rne(abs(d),10))

def pack(frame,program):
    words=[]
    for i,(beat,) in enumerate(program['handoff']):
        payload=0
        for j in beat:
            x,y,z=[axis[j] for axis in frame.post]
            assert all(abs(v)<=4095 for v in (x,y,z))
            v=(x&8191)|((y&8191)<<13)|((z&8191)<<26)|(marginal(x,y,z)<<39)
            payload|=v<<(48*(j%4))
        assert payload.bit_length()<=192
        words.append(payload)
    return words

def unpack(packet,word,frame,n):
    for j in range(word*4,min(n,word*4+4)):
        data=(packet>>(48*(j%4)))&((1<<48)-1)
        x,y,z=[(((data>>b)&8191)^4096)-4096 for b in (0,13,26)]
        for a,pair in enumerate((data>>39,marginal(z,y,x))):
            hard,_,rho=frame.stim[a]
            assert pair==(((hard>>j)&1)<<8)|rho[j]

def backend(s,frames,stride):
    assert stride>=s.II
    scenario=copy(s)
    scenario.II=stride  # Frozen audit uses fid*II as its launch clock.
    monitor=Monitor()
    result=audit(scenario,frames,monitor)
    assert result['PW_checked']==3072 and result['winners_checked']==24
    assert not any(result[k] for k in ('conflicts','mismatch','raw_hazards'))
    assert set(monitor.reads)==set('G T0 rhoB rhoDE delay list scan_mask risk_mask special tails handoff'.split())
    assert monitor.writes['handoff']==monitor.reads['handoff']==24*s.I
    return dict(stride=stride,reads=dict(monitor.reads),writes=dict(monitor.writes),**result)

def policy(program,k):
    ref=frozen(program['code'],k)[0]
    q=program['per_iter']*6+program['transfer']
    D=program['a1_deferral_cycles']
    ii=int(ref['II_gcd'])
    wait=max(D,ii-q)
    return dict(L_qbp_worst=q,L_e2e_best=program['per_iter'],L_e2e_worst=q+int(ref['L_gcd']),
                L_gcd=int(ref['L_gcd']),II_gcd=ii,II_e2e=q+wait,
                cooldown_cycles=wait-D,credit_hold_cycles=max(0,ii-q),post_trigger_hold=wait,
                a1_deferral_cycles=D)

def sequence(p,k,it,seq,counts,frames,packets,launch):
    # Memory templates are individually retired at t=end-1 or earlier (check).
    # Replay their translations with persistent physical data in replay.cpp.
    meta=policy(p,k)
    matched,n,steps,triggered=counts[it,seq]
    I=len(p['handoff'])
    D=meta['a1_deferral_cycles']
    assert D==I+3
    stream=[]
    for index in range(24):
        if seq!=1: stream.append((6,index))
        if seq!=0: stream.append((it,None))
    assert n==len(stream) and sum(t for t,_ in stream)==steps
    time=0
    ports={}
    fifo={}
    soft=set()
    launches=[]
    end_of_frame=-1
    z_done=-100
    memory_ops=0
    first_write_slack=10**8
    qbp_issues=[t+4 for t,_,_ in p['stream']]
    for fid,(cap,index) in enumerate(stream):
        tr=index is not None
        start=time
        assert start>end_of_frame and start+2>z_done,'unretired window'
        # Each packet occupies 2 soft ROM ports per valid lane. Reserve
        # all eight conservatively against any other mode or frame.
        for h in range(cap):
            base=start+h*p['per_iter']
            for v in qbp_issues:
                assert base+v not in soft,'soft collision'
                soft.add(base+v)
        exit_check=p['exit_templates'][cap-1]
        memory_ops+=exit_check['program_ops']
        final_write=start+cap*p['per_iter']-p['syndrome']-1
        first_write_slack=min(first_write_slack,start+p['offset']-end_of_frame)
        assert start>end_of_frame
        time=final_write+1+p['syndrome']
        end_of_frame=time-1
        if not tr:
            assert time-start==exit_check['normal_exit']
            continue
        memory_ops+=exit_check['transfer_ops']
        assert cap==6
        t0=time+p['transfer']
        assert t0==start+meta['L_qbp_worst']
        end_of_frame=t0-1
        assert not launches or t0>=launches[-1]+meta['II_gcd']
        launches.append(t0)
        # At t0 the GCD requests address 0. Both streams run while
        # x-valid is negative and z-valid starts two clocks after t0.
        for word in range(I):
            x=t0-I+word
            wr=x+3
            rd=t0+word
            z=rd+2
            assert x==time+word+2 and wr<rd
            for tick in (x,z):
                assert tick not in soft,'marginal overlap'
                soft.add(tick)
            for tick,direction in ((wr,1),(rd,0)):
                assert (tick,direction) not in ports and ports.get((tick,1-direction))!=word
                ports[tick,direction]=word
            assert word not in fifo or fifo[word][0]<wr,'FIFO WAR'
            fifo[word]=(z,index,packets[index][word])
            response,source,packed=fifo[word]
            assert response==z and source==index
            unpack(packed,word,frames[index],p['n'])
        for tail in range(3):
            assert ports[t0+tail,1]==I-3+tail and ports[t0+tail,0]==tail
        z_done=t0+I+4
        assert t0+D+2==z_done+1
        # No oracle for the next exit. Delay the next QBP admission only
        # after a trigger, overlap Z hold with outstanding backend credit.
        time=max(t0+D,t0+meta['II_gcd']-meta['L_qbp_worst'])
        assert time-t0==meta['post_trigger_hold']
    assert len(launches)==triggered and len(ports)==2*I*triggered
    assert len(soft)==p['lookup_beats']*steps+2*I*triggered
    if triggered:
        stride=meta['II_e2e']+(it*p['per_iter'] if seq==2 else 0)
        assert launches==[launches[0]+j*stride for j in range(24)]
        launch(stride)
    return dict(exit_iteration=it,pattern=['trigger','matched','alternate'][seq],
                real_matched_frame=matched if seq!=0 else None,frames=n,iterations=steps,
                triggers=triggered,soft_issues=len(soft),fifo_dual_port_ticks=3*triggered,
                fifo_checked_words=len(ports)//2,frontend_requests=memory_ops,
                backend_launch_ticks=launches,first_write_min_distance=first_write_slack,
                APP_checked=steps*3*p['n'],C2V_checked=steps*p['edges'],hard_checked=steps*p['n'],
                PW_checked=triggered*128,rho_checked=triggered*2*p['n'],winners_checked=triggered)


ZERO=('conflicts','raw_hazards','war_hazards','handoff_conflicts','soft_unit_conflicts',
      'bit_exact_mismatch','allocations','ge','init_conflicts','first_touch_errors')

def row_for(p,k):
    code=p['code']
    base,_=frozen(code,k)
    meta=policy(p,k)
    assert p['per_iter']==int(base['per_iter']) and p['edge_lookup_packet_bits']==int(base['packet_bits'])+4
    assert p['edge_lookup_packet_bits']<=144 and p['lookup_beats']<=512
    row=dict(code=code,K=k,init=0,per_iter=p['per_iter'],O=17,pad=2,min_raw=p['min_raw'],
             min_war=p['min_war'],transfer=p['transfer'],transfer_if_matched=0,
             I=len(p['handoff']),first_touch_count=p['first_touch_count'],
             first_round_APP_reads=p['edges']-p['n'],first_round_C2V_reads=0,
             edge_lookup_packet_bits=p['edge_lookup_packet_bits'],bram_edge_lookup=2,**meta)
    for suffix in ('p003','p010'):
        av=float(base['avg_iter_'+suffix])
        rate=float(base['trigger_rate_'+suffix])
        intrinsic=av*p['per_iter']+rate*(p['transfer']+meta['L_gcd'])
        row.update({key+'_'+suffix:base[key+'_'+suffix] for key in ('avg_iter','trigger_rate','seed','N')})
        row['L_e2e_avg_'+suffix]=round(intrinsic,9)
        row['L_avg_with_prev_hold_'+suffix]=round(intrinsic+rate*meta['post_trigger_hold'],9)
        row['avg_service_'+suffix]=round(av*p['per_iter']+rate*(p['transfer']+meta['post_trigger_hold']),9)
    # Explicit upper-side mux model. No credit for removing initialization.
    lut=4*(39+10)+8+24
    ff=4*2+4+32+10
    row.update(delta_LUT6=lut,delta_FF=ff,delta_BRAM36=0,delta_DSP48E1=0,
               LUT6=int(base['LUT6'])+lut,FF=int(base['FF'])+ff,BRAM36_eq=float(base['BRAM36_eq']),
               DSP48E1=int(base['DSP48E1']),budget_basis='analytical vs Tier1 same K',
               II_bottleneck='GCD' if meta['cooldown_cycles'] else 'QBP+Z',
               DOA_REG=1,QC_ENABLE=0,**dict.fromkeys(ZERO,0))
    return row

def run_code(p):
    code=p['code']
    assert p['a1'] and check(p)['min_raw']==p['min_raw']
    counts=physical(code,p)
    a=axes(code)
    rom,frames,early=decode_trace(code,a)
    assert len(early.post)==3
    packets=[pack(f,p) for f in frames]
    rows=[]
    details={}
    for k in (1,2):
        row=row_for(p,k)
        sch=Schedule(a,rom,k,8,8)
        assert sch.II==row['II_gcd'] and sch.L==row['L_gcd']
        results={}
        def launch(stride):
            if stride not in results:
                results[stride]=backend(sch,frames,stride)
        tests=[sequence(p,k,it,seq,counts,frames,packets,launch) for it in range(1,7) for seq in range(3)]
        assert len(results)==7
        details[k]=dict(sequences=tests,backend_audits=results)
        row.update(exit_templates=6,sequence_tests=len(tests),golden_triggers=24,early_checked=1,
                   trace_sha256=EXPECTED[code],backend_strides=len(results))
        for key in ('frames','iterations','triggers','soft_issues','fifo_dual_port_ticks','frontend_requests',
                    'APP_checked','C2V_checked','hard_checked','PW_checked','rho_checked','winners_checked'):
            row[key]=sum(t[key] for t in tests)
        print(code,k,'backend strides',sorted(results),'L II',row['L_e2e_worst'],row['II_e2e'],flush=True)
        rows.append(row)
    return rows,details

def fault_tests(s):
    tests=[]
    for kind in ('first_touch','lane_mask','port','late_write'):
        bad=deepcopy(s)
        _,_,beat=bad['stream'][0]
        if kind=='first_touch':
            bad['first_touch'][beat[0]]=0
        elif kind=='lane_mask':
            bad['first_touch_masks'][0]^=1
        elif kind=='late_write':
            bad['offset']+=s['min_raw']
        else:
            x,y=beat[:2]
            i=next(i for i,b in enumerate(s['C2V_bank']) if b==s['C2V_bank'][x] and i!=x)
            for key in ('C2V_bank','C2V_addr'):
                bad[key][i],bad[key][y]=bad[key][y],bad[key][i]
            for pc,(_,_,part) in enumerate(bad['stream']):
                mask=0
                for e in part:
                    mask|=bad['first_touch'][e]<<bad['C2V_bank'][e]
                bad['first_touch_masks'][pc]=mask
        try:
            check(bad)
        except AssertionError as e:
            assert str(e)==dict(port='bank port collision',late_write='nonminimal or unsafe gap',
                lane_mask='wrong lane mask',first_touch='incorrect first_touch')[kind]
            tests.append([kind,str(e)])
        else:
            raise ValueError('undetected injection')
    return tests

def execute_all(chosen):
    faults=fault_tests(chosen['gross'])
    results={}
    rows=[]
    with ProcessPoolExecutor(3) as pool:
        for code,(summary,details) in zip(CODES,pool.map(run_code,[chosen[c] for c in CODES])):
            rows.extend(summary)
            results[code]=details
    table('d1_a1_ports_e2e.csv',rows)
    dump('d1_replay_checks.json',dict(faults_rejected=faults,results=results),True)
    return rows

if __name__=='__main__':
    import json
    execute_all(json.loads((OUT/'d1_a1_schedule.json').read_text()))
