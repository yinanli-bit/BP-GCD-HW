"""Cycles and physical port shapes, independent of the frozen schedule."""
from math import ceil
from dataclasses import dataclass
from itertools import combinations
from functools import lru_cache

CONFIGS = [(1,8,8),(2,8,8),(4,8,8)]


def lg(x):
    return (x-1).bit_length()


def groups(a,k):
    # Round-robin assignment: balanced sizes, each base stored at one contiguous offset.
    capacity = min(4 if k==4 else 16,1024//a.f)
    count = ceil(16/capacity)
    assert ceil(16/count)*a.f <= 1024
    return count


def split(ids,k,g):
    assert len(set(ids))==8
    if k<=2:
        return [list(range(i,i+k)) for i in range(0,8,k)]
    bins = [[t for t,b in enumerate(ids) if b%g==j] for j in range(g)]
    waves=[[],[]]
    for ranks in bins:
        half=len(ranks)//2
        for w in (0,1):
            waves[w].extend(ranks[w*half:(w+1)*half])
        if len(ranks)%2:
            waves[int(len(waves[0])>len(waves[1]))].append(ranks[-1])
    assert all(len(row)==4 for row in waves)
    return waves


@lru_cache(None)
def exhaustive(k,g):
    count=0
    for ids in combinations(range(16),8):
        waves=split(ids,k,g)
        assert sorted(sum(waves,[]))==list(range(8))
        for ranks in waves:
            b=[ids[t]%g for t in ranks]
            assert max(b.count(i) for i in b)<=2
        count+=1
    assert count==12870
    return count


def issues(free,width,n):
    # Issue one ordered G read per engine per clock. Queue only the v[j] enables.
    issued=[]
    peak=0
    for j in free:
        tick=max(j//width,issued[-1]+1 if issued else 0)
        peak=max(peak,tick-j//width)
        issued.append(tick)
    # Independent cycle-by-cycle occupancy check including the bypassed head.
    depth=0
    arrivals=[0]*ceil(n/width)
    for j in free:
        arrivals[j//width]+=1
    served=0
    for tick,new in enumerate(arrivals):
        depth+=new
        if depth:
            assert issued[served]==tick
            depth-=1
            served+=1
        assert 0<=depth<=peak
    drain=max(0,issued[-1]+1-ceil(n/width))
    assert depth==drain==len(free)-served
    return issued,peak,drain


@dataclass
class Schedule:
    axes: tuple
    rom: list
    k: int
    p: int
    s: int
    width: int = 1
    fold: int = 4

    def __post_init__(self):
        k,p,s,w = self.k,self.p,self.s,self.width
        assert (k,p,s) in CONFIGS and w==1 and self.fold==4
        self.n=n=self.axes[0].n
        assert all(a.n==n and a.f>=12 and a.u%p==0 for a in self.axes)
        self.waves=8//k
        self.C=ceil(n/16)
        self.I=ceil(n/4)
        self.scan=ceil(n/w)
        self.front=self.I+12+max(14,max(a.m+6 for a in self.axes))+2
        self.groups=[groups(a,k) for a in self.axes]
        self.reads=[[issues(f,w,n) for f in side.F] for side in self.rom]
        self.queue=max(r[1] for side in self.reads for r in side)
        self.drain=max(r[2] for side in self.reads for r in side)
        self.merge=12*(w-1)
        self.B=self.scan+6+max(12+self.merge,self.drain)
        self.D=self.scan+32+self.merge
        self.batch=5+24//self.fold+lg(p//8)+1
        self.J=max(30+(a.u//p)*self.batch for a in self.axes)
        self.E=self.scan+10
        self.T=max(self.B+12,self.D,self.J,self.E)
        self.lag=self.D-16+self.J
        assert 0<self.lag<2*self.T
        self.anchor=lg(8*k)+1
        self.pre=3*self.C+4
        self.pw=(128//s)*self.C+4+lg(16)+1+lg(s)+1
        self.W=self.anchor+self.pre+self.pw+self.C+4
        self.tail=self.front+(self.waves-1)*self.T+self.B+self.D+self.J+self.E
        self.L=self.tail+self.W
        self.II=max(self.front,self.W,self.waves*self.T)
        self.slots=max(2,ceil(self.tail/self.II))
        self.list_depth=2*self.waves*self.C
        assert self.list_depth<=512 and self.L-self.front-self.B-self.D-self.J<=2*self.II
        assert self.slots<=3
        # K1/K2 use two complete rho slots plus the streaming B copy. K4 reserves three.
        self.slots=2 if k<=2 else 3
        assert self.slots*self.II>=self.tail

    def stages(self,wave):
        b=self.front+wave*self.T
        return b,b+self.B,b+self.B+self.D,b+self.B+self.D+self.J

    def info(self):
        return dict(K=self.k,slots=self.slots,P=self.p,S=self.s,width=self.width,j_fold=self.fold,
                    front=self.front,B=self.B,D=self.D,J=self.J,E=self.E,T=self.T,
                    anchor_cycles=self.anchor,pre=self.pre,pw=self.pw,W=self.W,L=self.L,II=self.II,lag=self.lag,slack_2T=2*self.T-self.lag,
                    queue_depth=self.queue,drain=self.drain,extra_stall=max(0,self.drain-12-self.merge),
                    merge_cycles_each=self.merge,delay_width=13*self.width,
                    delay_depth=2*self.scan,transpose_ff=2*self.k*13*self.n,
                    local_adders=2*self.k*self.p*self.fold,
                    adders_over_serial=2*self.k*self.p*(self.fold-1),
                    list_depth=self.list_depth,groups_x=self.groups[0],groups_z=self.groups[1])


def brams(s,bits,qbp,app_bits):
    """All counts in BRAM36 equivalents. Half blocks are packed independently."""
    a=s.axes
    k=s.k
    edges=sum(h.bit_count() for ax in a for h in ax.H)
    # 4 edge banks, each <=512 records. 4 APP banks by position.
    assert ceil(edges/4)<=512 and s.n<=512 and s.I<=512
    deg=[sum((row>>j)&1 for ax in a for row in ax.H) for j in range(s.n)]
    v_words=sum(ceil(d/4) for d in deg)
    assert v_words<=512 and lg(edges)*4+4<=72 and sum(ax.m for ax in a)<=512
    assert (2*s.scan<=1024 if s.width==1 else 2*s.scan<=512)
    assert 16*ceil(s.n/2)<=8192
    rho_de=s.slots*ceil(4*bits/18)
    rho_b=s.slots*ceil(4*bits/36) if k<=2 else 0
    # 4 lane fields: edge bank implicit, edge row index, APP bank+row, valid.
    packet=4*(lg(ceil(edges/4))+lg(s.n)+1)+lg(sum(ax.m for ax in a))+6
    lookup=ceil(packet/72)*ceil(qbp['lookup_beats']/512)
    m=dict(G=sum(s.groups)*ceil(s.n/36),
           T0=sum(ceil(16*ceil(ax.r/16)/36)/2 for ax in a),
           rhoDE=rho_de,rhoB=rho_b,list=4*k,delay=k,
           risk_mask=2,scan_mask=k,special=3,tails=ceil(s.p*9/72),AXI=2,
           V2C=0,C2V=2,APP=2*ceil(3*app_bits/36),edge_lookup=lookup,
           handoff=ceil(4*(3*app_bits+bits+1)/72))
    total=sum(m.values())
    return dict(packet_bits=packet,edges=edges,edge_depth=ceil(edges/4),v_words=v_words,
                **{'bram_'+key:v for key,v in m.items()},
                bram_QBP=sum(m[t] for t in ('V2C','C2V','APP','edge_lookup','handoff')),
                bram_total=total,bram_spare=140-total,
                bram_flag='RED' if total>=.9*140 else 'OK')

