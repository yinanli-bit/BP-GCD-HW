"""Replay the ROM microprogram on registered integer APP/C2V memories."""
from collections import defaultdict
from math import log1p,exp
from frontend import graph,plan_cycles
from replay43 import syn
from infra import BUILD

# Offline regeneration, independent of the C++ literals. No floating point in replay.
KNOT=tuple(round(16384*log1p(exp(-i/4))) for i in range(32))+(0,)


def rne(x,shift):
    a,r=divmod(abs(x),1<<shift)
    a+=2*r>(1<<shift) or (2*r==1<<shift and a%2==1)
    return -a if x<0 else a


def verify(c,axes,frames,early,q,plan,cfg,rho):
    kind,alpha,gamma,cap=plan
    assert kind in (1,2) and gamma==8 and alpha==6
    bits,f,extra,vg=cfg
    lim=(1<<(bits-1))-1
    hi=(1<<(bits+extra-1))-1
    vm=(1<<(bits+vg-1))-1
    def clip(x,limit):
        return max(-limit,min(x,limit))
    def soft(x,y):
        k,r=divmod(abs(x-y),1<<(f-2))
        corr=0 if k>=32 else KNOT[k]-rne((KNOT[k]-KNOT[k+1])*r,f-2)
        return (min(x,y)<<(14-f))-corr

    n=axes[0].n
    edges,rows,_=graph(axes)
    def writeback(frame,direct=False):
        app=[(frame.prior,)*3 for _ in range(n)]
        msg=[0]*len(edges)
        s=[v[1] for v in frame.stim]
        syndrome=s[1]|(s[0]<<axes[1].m)
        ops=q['program']
        for _ in range(1 if direct else cap):
            pending=defaultdict(list)
            fetched=defaultdict(list)
            ptr=0
            for tick in range(q['init'],q['init']+q['per_iter']):
                # The port checker also disallows same-address read during a write.
                for j,e,xyz,out in pending.pop(tick,()):
                    app[j]=xyz
                    msg[e]=out
                if ptr==len(ops) or ops[ptr][0]+4!=tick:
                    continue
                issue,wb,row,beat=ops[ptr]
                ptr+=1
                own=0 if row<axes[1].m else 2
                for e in beat:
                    i,j=edges[e]
                    assert i==row
                    xyz=app[j]
                    v=[clip(x-(k!=own)*msg[e],vm) for k,x in enumerate(xyz)]
                    llr=soft(v[(own+1)%3],v[(own+2)%3])-soft(0,v[own])
                    fetched[row].append((e,j,xyz,clip(rne(llr,14-f),lim),wb))
                if len(fetched[row])==len(rows[row]):
                    batch=fetched.pop(row)
                    parity=((syndrome>>row)+sum(x[3]<0 for x in batch))&1
                    for e,j,xyz,value,t in batch:
                        assert t>=tick+11
                        mag=min(abs(x[3]) for x in batch if x[0]!=e)
                        out=rne((-6 if parity^(value<0) else 6)*mag,3)
                        post=tuple(clip(x+(k!=own)*(out-msg[e]),hi) for k,x in enumerate(xyz))
                        pending[t].append((j,e,post,out))
            assert not pending and not fetched and ptr==len(ops)
            hard=[min(range(4),key=(0,*v).__getitem__) for v in app]
            hx=sum((v in (1,2))<<j for j,v in enumerate(hard))
            hz=sum((v in (2,3))<<j for j,v in enumerate(hard))
            matched=syn(axes[0],hx)==s[0] and syn(axes[1],hz)==s[1]
            assert matched==direct, 'syndrome/early exit'
        assert list(map(list,zip(*app)))==frame.post
        if direct:
            return
        b,fr=map(int,rho[1:].split('.'))
        # Time 0 = GCD admission. APP replies stream in the previous I cycles.
        # Use the same four soft-pair units for X, then for Z after FIFO output.
        size=(n+3)//4
        fifo={}
        ports=set()
        for tick in range(-size,size+3):
            if tick<0:
                axis,word=0,tick+size
                block=app[4*word:4*word+4]
            elif 2<=tick<size+2:
                axis,word=1,tick-2
                written,block,first=fifo[word]
                assert written<word and len(first)==len(block)
            else:
                continue
            result=[]
            for lane,(x,y,z) in enumerate(block):
                assert (tick,lane) not in ports
                ports.add((tick,lane))
                d=soft(x,y)-soft(0,z) if not axis else soft(y,z)-soft(0,x)
                result.append((int(d<0),min((1<<b)-1,rne(abs(d),14-fr))))
            if not axis:
                fifo[word]=(tick+3,block,result)
            else:
                assert tick+3<q['init']
                for ax,payload in enumerate((first,result)):
                    h,_,r=frame.stim[ax]
                    for lane,(hard,value) in enumerate(payload):
                        j=4*word+lane
                        assert (h>>j)&1==hard and r[j]==value
        assert len(ports)==2*n
    # APP transfer begins immediately after the last parity check, for every possible exit.
    for it in range(1,cap):
        cut=plan_cycles(axes,kind,it)
        assert cut['program']==q['program']
        assert max(e[1] for e in cut['events'])+1==q['init']+it*q['per_iter']+q['transfer']
    writeback(early,True)
    for frame in frames:
        writeback(frame)
    with (BUILD/(c+'.qbp_ports')).open('w') as log:
        print('issue_tick data_valid_tick name bank addr wr phase',file=log)
        for op in sorted(q['events']):
            print(*op,file=log)
    return dict(early_checked=1,qbp_frames=len(frames),iterations_checked=len(frames)*cap,
                app_checked=len(frames)*3*n,rho_checked=len(frames)*2*n)

