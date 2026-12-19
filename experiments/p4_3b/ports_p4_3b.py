"""Tagged cycle requests. Per-bank chronological retirement checks overlapping frames."""
from collections import defaultdict, Counter
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace as Obj
from infra import save,BUILD
from frontend import plan_cycles,label
from infra import PLAN,SPEC,ROOT,OUT,EXPLORE,invoke,matrices,spec,digest
import csv,json
from qbp_replay import verify
from schedule_p4_3b import CONFIGS, Schedule, brams, split, exhaustive
from replay43 import traces


class Monitor:
    """Per-port first request, extrema and total count. Keep full bank trace in build/."""
    def __init__(self,c,k,forced=False):
        self.rows={}
        self.last={}
        self.log=(BUILD/(f"{c}_K{k}.ports"+(".forced" if forced else ""))).open("w")
        self.c,self.k=c,k
        print('bank address issue_tick data_valid_tick write',file=self.log)

    def event(self,bank,addr,t,write=0,ports=1,mult=1):
        name=bank[0]
        v=t if write else t+2
        print('/'.join(map(str,bank)),addr,t,v,write,file=self.log)
        row=self.rows.setdefault(name,dict(code=self.c,K=self.k,memory=name,reads=0,writes=0,
            issue_tick='',data_valid_tick='',last_issue='',last_valid='',read_delay=2,peak_reads=0,
            conflicts=0,raw_hazards=0))
        if write:
            row['writes']+=mult
        else:
            if row['issue_tick']=='' or t<row['issue_tick']:
                row.update(issue_tick=t,data_valid_tick=v)
            if row['last_issue']=='' or t>row['last_issue']:
                row.update(last_issue=t,last_valid=v)
            assert v-t==2 and row['last_valid']==row['last_issue']+2
            row['reads']+=mult
            # G is true dual port. ROMs with no stores also get explicit tick checks.
            if name in ('G','T0','tails','scan_mask','risk_mask','handoff'):
                key=(bank,t)
                self.last[key]=self.last.get(key,0)+1
                ports=self.last[key]
                assert ports<=(2 if name=='G' else 1)
            row['peak_reads']=max(row['peak_reads'],ports)
        return v

    def finish(self):
        self.log.close()
        self.rows['V2C']=dict(self.rows['APP'],memory='V2C',reads=0,writes=0,
                            issue_tick='',data_valid_tick='',last_issue='',last_valid='',peak_reads=0)
        assert set(self.rows)==set('G T0 rhoDE delay list scan_mask risk_mask special tails APP C2V V2C edge_lookup handoff'.split())|({'rhoB'} if self.k<=2 else set())
        return list(self.rows.values())


class Memory:
    def __init__(self):
        self.ops=defaultdict(list)
        self.image={}
        self.stats=Counter()

    def write(self,t,bank,addr,tag,data):
        self.image[bank,addr]=tag,data
        self.ops[bank].append((t,1,addr,tag,data))

    def read(self,t,bank,addr,tag):
        prev,data=self.image[bank,addr]
        assert prev==tag
        self.ops[bank].append((t,0,addr,tag,data))
        return data

    def check(self,monitor):
        # Calls above follow data dependencies. Retire in actual cycle order separately.
        for bank,ops in self.ops.items():
            name=bank[0]
            image={}
            pending={}
            last=-1
            for t,w,addr,tag,data in sorted(ops,key=lambda r:r[0]):
                if t!=last:
                    last=t
                    reads=writes=0
                    seen=[]
                assert addr not in seen or (name=='rhoDE' and not (writes or w)),(bank,t,addr)
                seen.append(addr)
                if w:
                    assert pending.get(addr,-1)<t,(bank,t,addr)
                    writes+=1
                    image[addr]=t,tag,data
                else:
                    pending[addr]=t+2
                    reads+=1
                    when,old,val=image[addr]
                    assert when<t and old==tag and val==data,(bank,t,addr,tag,old)
                monitor.event(bank,addr,t,w,reads)
                if name=='rhoDE':
                    assert reads<=2 and writes<=1 and not (reads and writes)
                else:
                    assert reads<=1 and writes<=1,(name,t,addr,reads,writes)
                    if name not in ('list','delay'):
                        assert not (reads and writes)
                if name=='list':
                    self.stats['list_read_peak']=max(self.stats['list_read_peak'],reads)
                    self.stats['list_write_peak']=max(self.stats['list_write_peak'],writes)
                    self.stats['list_simultaneous']+=int(reads+writes==2)
                    self.stats['list_reads' if not w else 'list_writes']+=1
        return self.stats


def pack(words,t,ch):
    return sum(((words[8*g+t]>>(16*ch))&65535)<<(16*g) for g in range(8))


def lookup(rom,a,g):
    # Immutable group-local ROM. Original base number only needed to form the address.
    image=[{} for _ in range(g)]
    for b,columns in enumerate(rom.G):
        for j,column in enumerate(columns):
            addr=(b//g)*a.f+j
            assert addr<1024 and addr not in image[b%g] and column.bit_length()<=a.n
            image[b%g][addr]=column
    return image


def stress_ids(g):
    return sorted(range(16),key=lambda b:(b%g,b))[:8]


def audit(s,frames,monitor,forced=False):
    mem=Memory()
    count=Counter()
    images=[lookup(r,a,g) for r,a,g in zip(s.rom,s.axes,s.groups)]
    gports=[Counter(),Counter()]
    gs=[exhaustive(s.k,g) for g in s.groups]
    for fid,frame in enumerate(frames):
        start=fid*s.II
        sides=[]
        # One lockstep ROM fetch broadcasts all P tails to both axes.
        for w in range(s.waves):
            J=start+s.stages(w)[2]
            for batch in range(max(a.u for a in s.axes)//s.p):
                tick=J+30+batch*s.batch
                assert monitor.event(('tails',),batch,tick)+s.batch-2<=J+s.J<=J+s.T
                count['tail_broadcasts']+=1
        for ax,(a,x,rom,g) in enumerate(zip(s.axes,frame.axes,s.rom,s.groups)):
            ids=stress_ids(g) if forced else x.ids
            waves=split(ids,s.k,g)
            inverse={}
            active=frame.axes[ax]
            target=(0,1,63)[fid%3] if forced else x.anchor
            running=None
            raw=x.raw[:]
            if forced:
                # Preserve all logical words under a forced virtual swap. Synthetic RAM vectors
                # are deliberately separate from the real projection-to-output comparisons.
                raw[0],raw[x.anchor]=raw[x.anchor],raw[0]
                raw[0],raw[target]=raw[target],raw[0]
            slot=fid%s.slots
            # Input streams one 128-bit mask word across both axes. T0 has its own port.
            assert start+s.I+12+a.m+6<=start+s.front<=start+s.II
            for j in range(a.m):
                tick=start+s.I+15+j
                assert monitor.event(('T0',ax),j,tick)+1<=start+s.front
            count['T0_reads']+=a.m
            count['risk_mask_words']+=s.I if ax==0 else 0
            for word in range(s.I):
                if ax==0:
                    monitor.event(("handoff",),word,start-s.I+word+3,1)
                    v=monitor.event(('handoff',),word,start+word)
                    assert monitor.event(('risk_mask',),word,v+8)==start+word+12
                payload=tuple(x.rho[4*word:4*word+4])
                for name in (('rhoDE','rhoB') if s.k<=2 else ('rhoDE',)):
                    mem.write(start+word+12,(name,ax,slot),word,fid,payload)
            def get_g(tick,b,col):
                key=tick,b%g
                gports[ax][key]+=1
                assert gports[ax][key]<=2,(key,b,ids)
                assert monitor.event(('G',ax,b%g),(b//g)*a.f+col,tick)==tick+2
                return images[ax][b%g][(b//g)*a.f+col]
            for w,ranks in enumerate(waves):
                B,D,J,E=[start+t for t in s.stages(w)]
                assert D+12<=B+s.T and E+s.E<=start+s.tail
                for u in range(s.scan):
                    addr=u*s.width//4
                    for tick,name in ((B+u,'rhoB' if s.k<=2 else 'rhoDE'),
                                      (D+14+u,'rhoDE'),(E+u,'rhoDE')):
                        data=mem.read(tick,(name,ax,slot),addr,fid)
                        assert data==tuple(active.rho[4*addr:4*addr+4])
                local_min=None
                for h,t in enumerate(ranks):
                    inverse[t]=(w,h)
                    b=ids[t]
                    z=x.engines[t]
                    y=x.hard^x.v
                    ticks=s.reads[ax][b][0]
                    # One private 8192x2 scan-mask ROM per engine, address = b*stride + j//2.
                    assert (b+1)*((s.n+1)//2)<=8192 and s.scan<=s.T
                    count['mask_reads']+=s.scan
                    for u in range(s.scan):
                        addr=b*((s.n+1)//2)+u//2
                        assert monitor.event(('scan_mask',ax,h),addr,B+u)==B+u+2
                    for j,(tick,pos) in enumerate(zip(ticks,rom.F[b])):
                        assert B+2+tick+4<D
                        col=get_g(B+2+tick,b,j)
                        if (x.v>>pos)&1:
                            y^=col
                    count['B_reads']+=len(ticks)
                    cols=[get_g(D+i,b,q[2]) for i,q in enumerate(z.S)]
                    count['D_reads']+=12
                    if not forced:
                        assert y==z.y and cols==z.columns
                    bank=('delay',ax,h)
                    base=((fid*s.waves+w)%2)*s.scan
                    words=[0]*8
                    for u in range(s.scan):
                        idx=u*s.width
                        # stream was transposed from z.columns and z.y, checked against actual G reads.
                        record=z.stream[idx]
                        if s.width==2 and idx+1<s.n:
                            record |= z.stream[idx+1]<<13
                        tag=(fid,w,t,u)
                        mem.write(D+16+u,bank,base+u,tag,record)
                        data=mem.read(E+u,bank,base+u,tag)
                        assert data.bit_length()<=13*s.width
                        if not forced:
                            for j in range(idx,min(s.n,idx+s.width)):
                                item=(data>>(13*(j-idx)))&8191
                                for q,mask in enumerate(z.masks):
                                    words[q]|=(((item>>12)^(item&mask).bit_count())&1)<<j
                    for ch in range(s.C):
                        gold=pack(raw,t,ch)
                        payload=gold if forced else sum(((v>>(16*ch))&65535)<<(16*q)
                                                        for q,v in enumerate(words))
                        assert payload==gold and payload.bit_length()<=128
                        addr=((fid%2)*s.waves+w)*s.C+ch
                        assert addr<s.list_depth<=512
                        tick=E+8+min((ch+1)*(16//s.width),s.scan)
                        mem.write(tick,('list',ax,h),addr,(fid,t,ch),payload)
                    # E streams eight losses per engine. A wave tree retains logical t,g tags.
                    for group,word in enumerate(words):
                        pos=group*8+t
                        loss=sum(v for j,v in enumerate(x.rho) if (word^x.hard)>>j&1)
                        if forced:
                            # Force the comparator input including a tie for target zero.
                            loss=0 if target==0 or pos==target else 1
                        key=(loss,t,group)
                        local_min=key if local_min is None else min(key,local_min)
                assert E+s.E+s.anchor<=start+s.tail+s.anchor
                running=local_min if running is None else min(running,local_min)
            anchor=running[2]*8+running[1]
            assert anchor==target
            count['anchor_checked']+=1
            assert len(inverse)==8
            count['remapped_ranks']+=sum(inverse[t]!=divmod(t,s.k) for t in range(8))
            sides.append(Obj(raw=raw,anchor=anchor,inverse=inverse))
        pre=start+s.tail+s.anchor
        def read(ax,tick,t,ch):
            side=sides[ax]
            w,h=side.inverse[t]
            addr=((fid%2)*s.waves+w)*s.C+ch
            payload=mem.read(tick,('list',ax,h),addr,(fid,t,ch))
            assert payload==pack(side.raw,t,ch)
            return payload
        for ax,side in enumerate(sides):
            for i,pos in enumerate((0,1,side.anchor)):
                for ch in range(s.C):
                    tick=pre+i*s.C+ch
                    block=read(ax,tick,pos%8,ch)
                    val=(block>>(16*(pos//8)))&65535
                    mem.write(tick+3,('special',ax,i),ch,fid,val)
        scores=[0]*128
        for batch in range(128//s.s):
            t=batch%8
            for ch in range(s.C):
                tick=pre+s.pre+batch*s.C+ch
                data=[read(ax,tick,t,ch) for ax in (0,1)]
                spec=[[mem.read(tick,('special',ax,i),ch,fid) for i in range(3)] for ax in (0,1)]
                def get(ax,pos):
                    if pos==0:
                        return spec[ax][2]
                    if pos==sides[ax].anchor:
                        return spec[ax][0]
                    if pos==1:
                        return spec[ax][1]
                    assert pos%8==t
                    return (data[ax]>>(16*(pos//8)))&65535
                for lane in range(s.s//2):
                    i=t+8*((batch//8)*(s.s//2)+lane)
                    for axis in (0,1):
                        number=2*i+axis
                        xp,zp=pair(number)
                        u,v=get(0,xp),get(1,zp)
                        _,gx,gz=frame.gold[number]
                        assert u==((gx>>(16*ch))&65535) and v==((gz>>(16*ch))&65535)
                        scores[number]+=(u|v).bit_count()
        win=min(range(128),key=lambda i:(scores[i],i))
        assert win==frame.best and scores==[r[0] for r in frame.gold]
        for ax,pos in enumerate(pair(win)):
            a=sides[ax].anchor
            idx=a if pos==0 else 0 if pos==a else pos
            word=0
            for ch in range(s.C):
                val=read(ax,start+s.L-s.C-4+ch,idx%8,ch)
                word|=((val>>(16*(idx//8)))&65535)<<(16*ch)
            assert word==frame.gold[win][1+ax]
    count.update(mem.check(monitor))
    assert count['list_writes']==len(frames)*16*s.C
    assert count['D_reads']==len(frames)*16*12
    return dict(frames=len(frames),subsets_per_axis=min(gs),
                G_peak=max(max(d.values()) for d in gports),**count,
                PW_checked=len(frames)*128,winners_checked=len(frames),conflicts=0,mismatch=0,raw_hazards=0)


def pair(i):
    if i<2:
        return i,i
    return (0,i//2) if i%2 else (i//2,0)



def service(s,q,cap):
    """One QBP context; FIFO stores a complete, tagged frame; no host backpressure."""
    worst=q['init']+cap*q['per_iter']+q['transfer']
    best=q['init']+q['per_iter']+q['transfer']
    assert worst>=s.II and s.II>2*s.I+2 and q['transfer']==s.I+2
    # Adjacent triggered completions cannot be closer than worst even with early exits.
    ready=end=0
    live=[]
    peak=0
    for _ in range(24):
        end+=worst
        begin=max(ready,end)
        live=[t for t in live if t>=end-s.I]
        assert not live and begin==end
        live.append(begin+s.I+1)
        peak=max(peak,len(live))
        ready=begin+s.II
    # X marginal uses the transfer responses. Z uses the handoff responses.
    # Both need 8 soft reads per beat. QBP arithmetic is idle during APP
    # transfer and during the next frame's C2V initialization.
    reads=set()
    for j in range(s.I):
        x=j-s.I
        write=x+3
        assert write<j
        for issue in (x,j+2):
            assert issue not in reads and issue+3<q['init']
            reads.add(issue)
    assert len(reads)==2*s.I and q['transfer']>=s.I+2
    return dict(shared_soft_issues=len(reads),rom_reads_per_issue=8,handoff_width=192,
                reuse_conflicts=0,reuse_extra_cycles=0,L_qbp_init=q['init'],L_qbp_per_iter=q['per_iter'],Tmax=cap,
                L_qbp_transfer=q['transfer'],L_qbp_worst=worst,L_gcd=s.L,
                II_gcd=s.II,L_e2e_best=best,L_e2e_worst=worst+s.L,
                II_e2e=max(worst,s.II),fifo_peak_frames=peak,fifo_peak_beats=s.I,
                fifo_wait=0,syndrome=q['syndrome'],layer_drains=q['drain'],
                bank_stalls=q['stalls'],lookup_beats=q['lookup_beats'])


def simulate(args):
    c,axes,winner,cfg,rho=args
    rom,frames,early=traces(c,axes,rho)
    q=plan_cycles(axes,winner[0],winner[-1])
    checked=verify(c,axes,frames,early,q,winner,cfg,rho)
    results=[]
    memory=[]
    for k,p,score in CONFIGS:
        if (k==4 and c not in ('gross','u13','u15')) or (k<=2 and c=='u15'):
            continue
        s=Schedule(axes,rom,k,p,score)
        monitor=Monitor(c,k)
        data=audit(s,frames,monitor)
        for t,v,name,bank,addr,wr,_ in q['events']:
            assert monitor.event((name,bank),addr,t,wr,mult=24)==v
        memory.extend(monitor.finish())
        stress=Monitor(c,k,True)
        forced=audit(s,frames[:3],stress,True)
        stress.log.close()
        assert forced['G_peak']==min(k,2) and forced['list_read_peak']==1
        bits=int(rho[1:].split('.')[0])
        m=brams(s,bits,q,cfg[0]+cfg[2])
        assert brams(s,9,q,cfg[0]+cfg[2])['bram_total']==m['bram_total']
        assert brams(s,12,q,cfg[0]+cfg[2])['bram_total']-brams(s,8,q,cfg[0]+cfg[2])['bram_total']==(4 if k<=2 else 3)
        results.append(dict(code=c,trace_seed=82031,p_error=.10,plan='B128' if axes[0].u==128 else 'C64',
                    platform='XC7Z020-2CLG400I' if k<=2 else 'UltraScale+',QC_ENABLE=0,
                    schedule=label(winner),DOA_REG=1,read_delay=2,n=s.n,
                    m_x=axes[0].m,m_z=axes[1].m,r_x=axes[0].r,r_z=axes[1].r,
                    f_x=axes[0].f,f_z=axes[1].f,U_x=axes[0].u,U_z=axes[1].u,
                    **s.info(),**service(s,q,winner[-1]),**checked,**data,
                    forced_anchors='0/1/63',forced_G_peak=forced['G_peak'],
                    forced_PW=forced['PW_checked'],forced_anchor_checked=forced['anchor_checked'],
                    forced_winners=forced['winners_checked'],rho_bits=bits,
                    message_bits=cfg[0],app_bits=cfg[0]+cfg[2],
                    delta_LUT6_fixed=4*(8*(cfg[0]+cfg[2])+cfg[0])+12*cfg[0],**m))
    return results,memory



def ports(axes):
    proof=json.loads(invoke([BUILD/'equiv']))
    assert proof['max_abs_err']==proof['mismatch_count']==0 and proof['inputs_checked']==16384
    args=[*matrices('gross'),128,'.10',0,5000,EXPLORE,spec('gross'),0]
    before,after=[invoke([BUILD/tool,*args]) for tool in ('tagged_192','fixed_192')]
    assert before==after and after.count(b'FRAME ')==24
    proof.update(gross_trace_frames=24,gross_trace_byte_equal=True,trace_bytes=len(before),
                 tagged_sha256=digest(before),rom_sha256=digest(after),allocations=0,ge=0)
    (OUT/'b1_rom_equiv.json').write_text(json.dumps(proof,indent=2)+'\n')
    print('ROM',proof,flush=True)
    summary=[]
    memory=[]
    with ProcessPoolExecutor(3) as pool:
        for batch,mem in pool.map(simulate,[(c,axes[c],PLAN,SPEC,'u8.4') for c in axes]):
            summary.extend(batch)
            memory.extend(mem)
    assert len(summary)==13
    old=list(csv.DictReader((ROOT/'results/p4_3/g24_ports_e2e_cycles.csv').open()))
    targets=dict(r9=1403,u9=2383,gross=3458,r13=2517,u13=4689)
    for d in summary:
        c,k=d['code'],d['K']
        ref=next(r for r in old if r['code']==c and int(r['K'])==max(2,k))
        for col in ('L_qbp_per_iter','L_qbp_init','L_qbp_worst','L_e2e_best','II_e2e'):
            assert d[col]==int(ref[col])
        if k!=1:
            assert d['L_e2e_worst']==int(ref['L_e2e_worst'])
        d['delta_L_worst_vs_K2']=d['L_e2e_worst']-int(ref['L_e2e_worst']) if k<=2 else ''
        if k<=2:
            assert d['II_e2e']==targets[c] and d['delta_L_worst_vs_K2']==(4*d['T']-1 if k==1 else 0)
        assert d['slack_2T']>0 and d['anchor_cycles']=={1:4,2:5,4:6}[k]
        assert d['conflicts']==d['raw_hazards']==d['mismatch']==0
        assert d['frames']==24 and d['forced_PW']==384 and d['PW_checked']==3072
        # Reference workload for the average is unchanged, no new tuning.
        row=next(r for r in old if r['code']==c and int(r['K'])==max(2,k)
                 and r['p']=='0.1' and r['stage']==('X' if c in ('u9','u15') else 'A' if c=='r9' else 'B'))
        d.update(avg_seed=row['seed'],avg_p=row['p'],avg_N=row['N'],avg_iter=row['avg_iter'],
                 trigger_rate=row['trigger_rate'],L_e2e_avg=float(row['L_qbp_avg'])+float(row['trigger_rate'])*d['L_gcd'])
        print('B1',c,k,d['L_e2e_worst'],d['II_e2e'],'24+3 conflicts=0 mismatch=0 raw_hazards=0 allocations=0 ge=0')
    save('b1_k1_ports_e2e.csv',summary)
    save('b1_memory.csv',memory)
    return summary

