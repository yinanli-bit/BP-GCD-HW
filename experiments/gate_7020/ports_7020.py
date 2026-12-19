"""Tagged cycle requests. Per-bank chronological retirement checks overlapping frames."""
from collections import defaultdict, Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from types import SimpleNamespace as Obj
from inputs import save
from schedule_7020 import CONFIGS, Schedule, brams, split, exhaustive
from replay import traces, adversarial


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

    def check(self):
        # Calls above follow data dependencies. Retire in actual cycle order separately.
        for bank,ops in self.ops.items():
            name=bank[0]
            image={}
            last=-1
            for t,w,addr,tag,data in sorted(ops,key=lambda r:r[0]):
                if t!=last:
                    last=t
                    reads=writes=0
                    seen=[]
                assert addr not in seen or (name=='rhoDE' and not (writes or w)),(bank,t,addr)
                seen.append(addr)
                if w:
                    writes+=1
                    image[addr]=t,tag,data
                else:
                    reads+=1
                    when,old,val=image[addr]
                    assert when<t and old==tag and val==data,(bank,t,addr,tag,old)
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


def audit(s,frames,forced=False):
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
                assert tick<J+s.J<=J+s.T
                count['tail_broadcasts']+=1
        for ax,(a,x,rom,g) in enumerate(zip(s.axes,frame.axes,s.rom,s.groups)):
            ids=stress_ids(g) if forced else x.ids
            waves=split(ids,s.k,g)
            inverse={}
            active=frame.axes[ax]
            anchor=(0,1,63)[fid%3] if forced else x.anchor
            raw=x.raw[:]
            if forced:
                # Preserve all logical words under a forced virtual swap. Synthetic RAM vectors
                # are deliberately separate from the real projection-to-output comparisons.
                raw[0],raw[x.anchor]=raw[x.anchor],raw[0]
                raw[0],raw[anchor]=raw[anchor],raw[0]
            slot=fid%s.slots
            # Input streams one 128-bit mask word across both axes. T0 has its own port.
            assert start+s.I+10+a.m+5<=start+s.front<=start+s.II
            count['T0_reads']+=a.m
            count['risk_mask_words']+=s.I if ax==0 else 0
            for word in range(s.I):
                payload=tuple(x.rho[4*word:4*word+4])
                for name in (('rhoDE','rhoB') if s.k==2 else ('rhoDE',)):
                    mem.write(start+word+10,(name,ax,slot),word,fid,payload)
            def get_g(tick,b,col):
                key=tick,b%g
                gports[ax][key]+=1
                assert gports[ax][key]<=2,(key,b,ids)
                return images[ax][b%g][(b//g)*a.f+col]
            for w,ranks in enumerate(waves):
                B,D,J,E=[start+t for t in s.stages(w)]
                assert D+12<=B+s.T and E+s.E<=start+s.tail
                for u in range(s.scan):
                    addr=u*s.width//4
                    for tick,name in ((B+1+u,'rhoB' if s.k==2 else 'rhoDE'),
                                      (D+15+u,'rhoDE'),(E+u,'rhoDE')):
                        data=mem.read(tick,(name,ax,slot),addr,fid)
                        assert data==tuple(active.rho[4*addr:4*addr+4])
                for h,t in enumerate(ranks):
                    inverse[t]=(w,h)
                    b=ids[t]
                    z=x.engines[t]
                    y=x.hard^x.v
                    ticks=s.reads[ax][b][0]
                    # One private 8192x2 scan-mask ROM per engine, address = b*stride + j//2.
                    assert (b+1)*((s.n+1)//2)<=8192 and s.scan<=s.T
                    count['mask_reads']+=s.scan
                    for j,(tick,pos) in enumerate(zip(ticks,rom.F[b])):
                        assert B+1+tick+3<D
                        col=get_g(B+1+tick,b,j)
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
                        mem.write(D+15+u,bank,base+u,tag,record)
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
                        tick=E+7+min((ch+1)*(16//s.width),s.scan)
                        mem.write(tick,('list',ax,h),addr,(fid,t,ch),payload)
            assert len(inverse)==8
            count['remapped_ranks']+=sum(inverse[t]!=divmod(t,s.k) for t in range(8))
            sides.append(Obj(raw=raw,anchor=anchor,inverse=inverse))
        pre=start+s.tail+7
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
                    mem.write(tick+2,('special',ax,i),ch,fid,val)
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
                val=read(ax,start+s.L-s.C-3+ch,idx%8,ch)
                word|=((val>>(16*(idx//8)))&65535)<<(16*ch)
            assert word==frame.gold[win][1+ax]
    count.update(mem.check())
    assert count['list_writes']==len(frames)*16*s.C
    assert count['D_reads']==len(frames)*16*12
    return dict(frames=len(frames),subsets_per_axis=min(gs),
                G_peak=max(max(d.values()) for d in gports),**count,
                PW_checked=len(frames)*128,winners_checked=len(frames),conflicts=0,mismatch=0)


def pair(i):
    if i<2:
        return i,i
    return (0,i//2) if i%2 else (i//2,0)


def simulate(args):
    c,axes,frac=args
    rom,frames=traces(c,axes,frac)
    _,floating=traces(c,axes,0)
    assert [f.fid for f in floating]==[f.fid for f in frames]
    one,two=[],[]
    for k,p,score in CONFIGS:
        for width,fold in (product((1,2),(1,2,4)) if k==2 else [(1,4)]):
            s=Schedule(axes,rom,k,p,score,width,fold)
            info=dict(code=c,seed=82031,p_error=.10,plan='B128' if axes[0].u==128 else 'C64',
                      n=s.n,m_x=axes[0].m,m_z=axes[1].m,r_x=axes[0].r,r_z=axes[1].r,
                      f_x=axes[0].f,f_z=axes[1].f,U_x=axes[0].u,U_z=axes[1].u,**s.info())
            data=audit(s,frames)
            if k==2:
                two.append(dict(**info,**data,adversarial_pass=adversarial(),
                                free_burst=max(max(Counter(j//width for j in f).values())
                                               for r in rom for f in r.F)))
            if width==1 and fold==4:
                forced=audit(s,frames[:3],True)
                reference=audit(s,floating)
                assert forced['G_peak']==2 and forced['list_read_peak']==1
                bits=12 if frac==7 else 8
                m=brams(s,bits)
                if c in ('gross','u13'):
                    assert m['edges']==(864 if c=='gross' else 1200)
                one.append(dict(**info,**data,forced_anchors='0/1/63',forced_G_peak=forced['G_peak'],
                                forced_PW=forced['PW_checked'],fp64_PW=reference['PW_checked'],
                                fp64_winners=reference['winners_checked'],rho_bits=bits,**m,
                                bram_total_8=brams(s,8)['bram_total'],bram_total_12=brams(s,12)['bram_total']))
    return one,two


def sweep(axes,frac):
    wp1,wp2=[],[]
    with ProcessPoolExecutor(6) as pool:
        for one,two in pool.map(simulate,[(c,axes[c],frac) for c in axes]):
            wp1.extend(one)
            wp2.extend(two)
            print(one[0]['code'],'K2/K4 replay PASS, BRAM36',one[0]['bram_total'],
                  'WP2 (width,fold,J,II,drain)',[(r['width'],r['j_fold'],r['J'],r['II'],r['drain'])
                                               for r in two],flush=True)
    assert len(wp1)==30 and len(wp2)==36
    save('wp1_ports_bram.csv',wp1)
    save('wp2_scan_jfold.csv',wp2)
    return wp1,wp2

