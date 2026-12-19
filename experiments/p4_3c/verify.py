"""Independent trace/physical-port checker for the generated command streams."""
import json
import hashlib
import subprocess
from collections import Counter
from planner import WORK,FROZEN,graph,colors,SEED

def execute(code,prog,stats=False):
    path=WORK/code
    binary='frozen' if prog=='0' else 'timed'
    params=('.03',0,50000,943817) if stats else ('.10',0,5000,SEED)
    cmd=[WORK/binary,path/'hx.txt',path/'hz.txt',128 if code=='gross' else 64,
         *params,path/'frozen.spec',prog]
    run=subprocess.run(list(map(str,cmd)),cwd=path,capture_output=True)
    guard=run.stderr.decode().strip()
    print(code,binary,str(prog).split('/')[-1],guard,flush=True)
    run.check_returncode()
    assert guard.endswith('allocations=0 ge=0')
    if not stats:
        assert 'triggers=24 ' in guard
        if binary=='timed':
            assert 'early=1 iterations=145' in guard
    return run.stdout

def profile(code):
    histogram,meter=execute(code,'stats',True).decode().splitlines()
    tr,*counts=map(int,histogram.split())
    assert len(counts)==6 and sum(counts)==50000 and tr<=counts[-1]
    vals=list(map(int,meter.split()[2:]))
    assert len(vals)==28 and sum(vals[20:])==0
    return dict(code=code,p=.03,seed=943817,N=sum(counts),trigger=tr,trigger_rate=tr/50000,
                avg_iter=sum(t*i for i,t in enumerate(counts,1))/50000,
                histogram=counts,stage_counters={k:vals[4*i:4*i+4] for i,k in
                    enumerate(('CH','APP','V2C','LAMBDA','C2V'))})

def export(s):
    path=WORK/s['code']/s['variant']
    with path.open('w') as f:
        print(s['lanes'],s['per_iter'],s['offset'],s['syndrome'],len(s['stream']),
              s['transfer']-2,file=f)
        for mem in ('APP','C2V'):
            print(*(6*r+b for r,b in zip(s[mem+'_addr'],s[mem+'_bank'])),file=f)
        for tick,i,beat in s['stream']:
            print(tick,i,len(beat),*beat,file=f)
        for word,parts in enumerate(s['handoff']):
            for part in parts:
                print(word,len(part),*part,file=f)
    return path

def trace(s,reference):
    code=s['code']
    raw=execute(code,export(s))
    assert raw==reference,(code,s['variant'],'unmatched frozen trace')
    digest=hashlib.sha256(raw).hexdigest()
    if code=='gross':
        assert digest==json.loads((FROZEN/'b1_rom_equiv.json').read_text())['rom_sha256']
    lines=raw.splitlines()
    fields=Counter(x.split()[0].decode() for x in lines)
    assert [fields[k] for k in ('FRAME','IN','PW','APP','EARLY')]==[24,48,3072,72,3]
    assert all(len(x.split())==s['n']+4 for x in lines if x.startswith(b'IN '))
    frames=[int(x.split()[1]) for x in lines if x.startswith(b'FRAME ')]
    assert len(set(frames))==24 and frames==sorted(frames)
    return dict(trace_sha256=digest,frame_ids=frames,triggered=24,early=1,iterations_checked=145,
                APP_checked=145*3*s['n'],C2V_checked=145*s['edges'],hard_checked=145*s['n'],
                rho_checked=48*s['n'],PW_checked=3072,winners_checked=24,
                bit_exact_mismatch=0,allocations=0,ge=0)


def check_order(s,axes):
    """Prove tightness for this permutation, including unfinished older layers."""
    edges,rows,cols=graph(axes)
    layers=colors(axes)
    assert len(layers)==len(s['layers'])
    idx=0
    ready={}
    prev_end=0
    gaps=[]
    for layer,group in zip(s['layers'],layers):
        start=layer['start']
        assert start==prev_end+layer['gap_before'] and sorted(layer['order'])==sorted(group)
        t=start
        required=0
        for row in layer['order']:
            got=[]
            while idx<len(s['stream']) and s['stream'][idx][1]==row:
                issue,i,beat=s['stream'][idx]
                assert t==issue and i==row and 0<len(beat)<=s['lanes']
                for e in beat:
                    j=edges[e][1]
                    required=max(required,ready.get(j,-1)+1-(t-start+prev_end+2))
                    ready[j]=t+s['offset']
                got.extend(beat)
                t+=1
                idx+=1
            assert sorted(got)==rows[row]
        assert t-start==layer['beats']
        assert required<=start-prev_end,'RAW at layer boundary'
        if s['variant']!='Baseline':
            assert required==start-prev_end,'nonminimal boundary gap'
        gaps.append(required)
        prev_end=t
    assert idx==len(s['stream']) and len(ready)==len(cols)
    assert max(ready.values())+1+s['syndrome']==s['per_iter']
    return gaps

def ports(s,axes):
    """Cycle reservations for all six possible exits. Read values valid at t+2.
    Track intended writes as soon as a read is generated, even before retirement.
    Time bases are translated as whole intervals only after each simulated exit
    proves that no outstanding memory response can leak into the next frame.
    """
    edges,rows,_=graph(axes)
    lanes=s['lanes']
    init=s['init']
    loc={}
    for name,depth in [('APP',s['n']),('C2V',len(edges))]:
        m=loc[name]=list(zip(s[name+'_bank'],s[name+'_addr']))
        assert len(set(m))==len(m)==depth
        assert all(0<=b<lanes and 0<=r<init for b,r in m)
        for b in range(lanes):
            assert sorted(r for i,r in m if i==b)==list(range(sum(i==b for i,r in m)))
    gaps=check_order(s,axes)
    checks=[]
    for count in range(1,7):
        end=init+count*s['per_iter']+s['transfer']
        busy=set()
        writes={}
        replies={}
        slack=end
        def access(t,mem,i,wr):
            nonlocal slack
            b,r=loc[mem][i] if mem!='lookup' else (0,i)
            assert 0<=t<end and (wr or t+2<end)
            port=(t,mem,b,wr)
            assert port not in busy,('port collision',port)
            busy.add(port)
            key=mem,b,r
            if wr:
                assert t>replies.get(key,-1),'WAR or late reply'
                assert t>writes.get(key,-1),'WAW'
                writes[key]=t
            elif mem!='lookup':
                space=t-writes[key]
                assert space>0,('RAW/same address',key,t,writes[key])
                slack=min(slack,space)
                replies[key]=t+2
        for mem in loc:
            for i,(_,addr) in enumerate(loc[mem]):
                access(addr,mem,i,1)
        for it in range(count):
            base=init+it*s['per_iter']
            for pc,(t,_,beat) in enumerate(s['stream']):
                access(base+t,'lookup',pc,0)
                for e in beat:
                    for mem,i in [('APP',edges[e][1]),('C2V',e)]:
                        access(base+t+2,mem,i,0)
                        access(base+t+s['offset'],mem,i,1)
            assert max(writes.values())+1==base+s['per_iter']-s['syndrome']
        t=end-s['transfer']
        x=[]
        for word,parts in enumerate(s['handoff']):
            assert sorted(sum(parts,[]))==list(range(4*word,min(4*word+4,s['n'])))
            for part in parts:
                for j in part:
                    access(t,'APP',j,0)
                t+=1
            x.append(t+1-end)  # last request t-1, data valid t+1
        assert len(x)==(s['n']+3)//4 and x[-1]==-1
        assert max(replies.values())==end-1 and len(busy)==(2*s['n']+len(edges)+
            count*(4*len(edges)+len(s['stream'])))
        checks.append(dict(iterations=count,port_events=len(busy),min_read_after_write=slack,
                           last_return=end-1))
    return dict(exit_checks=checks,minimum_gaps=gaps,x_valid=x,conflicts=0,raw_hazards=0,
                war_hazards=0,init_conflicts=0,handoff_conflicts=0,init_handoff_conflicts=0)

def handoff(s,x,gcd_ii):
    """Translate checked APP/C2V frame templates and exercise a shared one-frame FIFO.
    A static lower bound on trigger spacing is enforced at QBP admission.
    """
    q=s['init']+s['per_iter']*6+s['transfer']
    ii=max(gcd_ii,q)
    ports=set()
    soft=set()
    fifo={}
    last_release=-1
    last_gcd=-gcd_ii
    margin=s['init']
    for f in range(24):
        begin=f*ii
        launch=begin+q
        assert begin>=last_release and launch>=last_gcd+gcd_ii
        assert launch+x[0]+3>last_gcd+len(x)+1
        last_release=last_gcd=launch
        for j,t in enumerate(x):
            rd=launch+j
            wr=launch+t+3
            assert wr<rd and (wr,1) not in ports and (rd,0) not in ports
            assert j not in fifo or fifo[j][1]<wr
            ports.update(((wr,1),(rd,0)))
            fifo[j]=(f,rd)
            # Both axes use the same 4 pairs of 256x14 ROMs. Width=4*(39+9).
            for rel in (t,j+2):
                issue=launch+rel
                assert issue not in soft
                soft.add(issue)
                assert rel+3<s['init']
                margin=min(margin,s['init']-rel-3)
                assert begin+q-s['transfer']<=issue<begin+ii+s['init']
        assert all(fifo[j]==(f,launch+j) for j in range(len(x)))
    assert len(soft)==len(ports)==24*2*len(x)
    return dict(trigger_burst=24,II_e2e=ii,throttle_cycles=ii-q,
                fifo_peak_frames=1,handoff_width=192,soft_issues=len(soft),
                last_z_plus3=len(x)+4,z_margin=margin,reuse_conflicts=0)


def payloads(raw,s,x_valid):
    """Independent 192-bit FIFO data check. Regenerate PWL knots, not ROM contents."""
    from math import log1p,exp
    knot=[round(16384*log1p(exp(-i/4))) for i in range(32)]+[0]
    def rne(z,b):
        a,r=divmod(abs(z),1<<b)
        a+=2*r>(1<<b) or (2*r==(1<<b) and (a&1))
        return -a if z<0 else a
    def soft(a,b):
        k,r=divmod(abs(a-b),8)
        correction=0 if k>=32 else knot[k]-rne((knot[k]-knot[k+1])*r,3)
        return min(a,b)*512-correction
    def axis(x,y,z):
        d=soft(x,y)-soft(0,z)
        return (int(d<0)<<8)|min(255,rne(abs(d),10))
    def signed(x):
        return x-8192 if x>=4096 else x
    checked=0
    for frame in raw.split(b'FRAME ')[1:]:
        lines=frame.splitlines()
        data=[l.split() for l in lines if l.startswith(b'IN ')]
        post=[list(map(int,l.split()[1:])) for l in lines if l.startswith(b'APP ')]
        assert len(post)==3 and len(data)==2
        fifo=[]
        for word,parts in enumerate(s['handoff']):
            packet=0
            for part in parts:
                for j in part:
                    a,b,c=[r[j] for r in post]
                    assert all(-4095<=v<=4095 for v in (a,b,c))
                    fields=(a&8191)|((b&8191)<<13)|((c&8191)<<26)|(axis(a,b,c)<<39)
                    packet|=fields<<(48*(j%4))
            assert packet.bit_length()<=192
            fifo.append((x_valid[word]+3,packet))
        for word,(wr,packet) in enumerate(fifo):
            assert wr<word and word+2+3<s['init']
            for j in range(4*word,min(4*word+4,s['n'])):
                fields=(packet>>(48*(j%4)))&((1<<48)-1)
                a,b,c=[signed((fields>>shift)&8191) for shift in (0,13,26)]
                for k,value in enumerate((fields>>39,axis(c,b,a))):
                    line=data[k]
                    assert int(line[1])==k and value==(((int(line[2],2)>>j)&1)<<8)|int(line[4+j])
                    checked+=1
    assert checked==48*s['n']
    return checked

def negative_controls(s,axes):
    """Fault injections are confined to private copies of Gross Tier 2."""
    from copy import deepcopy
    def must_fail(probe,match):
        try:
            probe()
        except AssertionError as error:
            assert match in str(error),error
            return
        raise RuntimeError('accepted invalid stream')
    bad=deepcopy(s)
    # Retain a bijection but move two edges of the first packet onto one bank.
    x,y=bad['stream'][0][2][:2]
    z=next(i for i,b in enumerate(bad['C2V_bank']) if b==bad['C2V_bank'][x] and i!=x)
    for m in ('C2V_bank','C2V_addr'):
        bad[m][z],bad[m][y]=bad[m][y],bad[m][z]
    must_fail(lambda:ports(bad,axes),'port collision')
    bad=deepcopy(s)
    boundary=next(l for l in bad['layers'] if l['gap_before'])
    first=boundary['start']
    boundary['gap_before']-=1
    for layer in bad['layers']:
        if layer['start']>=first:
            layer['start']-=1
    for packet in bad['stream']:
        if packet[0]>=first:
            packet[0]-=1
    bad['per_iter']-=1
    bad['layer_drains']-=1
    must_fail(lambda:ports(bad,axes),'RAW')
    return ['two accesses to one C2V bank rejected','one missing boundary bubble rejected']

