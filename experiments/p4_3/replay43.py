"""Reconstruct independent logical waves from frozen C++ input and output traces."""
from types import SimpleNamespace as Obj
from infra import matrices, invoke, BUILD, width, EXPLORE
from quant import spec, RHO
from functools import reduce
from operator import xor
inf=1<<28


TAILS=sorted(range(512),key=lambda x:(100 if x.bit_count()>4 else 0,
                                     sum(j+1 for j in range(9) if x>>j&1),x))
# All 128 tails fit within the weight <=4 prefix.
assert all(t.bit_count()<=4 for t in TAILS[:128])


def syn(a,w):
    return sum(((w&h).bit_count()&1)<<i for i,h in enumerate(a.H))


def select(seq,reverse,width):
    # One insertion chain per lane, then a 12-clock two-way merge.
    cells=[[] for _ in range(width)]
    for entry in seq:
        lane=cells[entry[1]%width]
        for i,x in enumerate(lane):
            if (entry[:2]>x[:2])==reverse:
                lane[i],entry=entry,x
        if len(lane)<12:
            lane.append(entry)
    result=[]
    for _ in range(12):
        valid=[i for i,q in enumerate(cells) if q]
        if not valid:
            break
        lane=(max if reverse else min)(valid,key=lambda i:cells[i][0][:2])
        result.append(cells[lane].pop(0))
    assert result==sorted(seq,key=lambda x:x[:2],reverse=reverse)[:12]
    return result


def adversarial():
    cases=0
    for reverse in (False,True):
        for lane in (0,1):
            seq=[(int((j%2==lane)==reverse),j,j*17) for j in range(48)]
            for w in (1,2):
                result=select(seq,reverse,w)
                assert len(result)==12 and all(row[1]%2==lane for row in result)
                cases+=1
    return cases


def ordered(values,fold=1):
    acc=0
    for start in range(0,len(values),fold):
        group=0
        for x in values[start:start+fold]:
            group+=x
        acc+=group
    return acc


def local(S,D,u,fold):
    D=D[:]
    h=0
    for j in range(len(D)):
        if h<3 and D[j][2]&7:
            D[h],D[j]=D[j],D[h]
            h+=1
    D.extend([(0,-1,0,0)]*(12-len(D)))
    rhs=sum(d[3]<<j for j,d in enumerate(D))
    def proj(mask):
        return sum(((mask&d[2]).bit_count()&1)<<j for j,d in enumerate(D))
    table=[(inf,8)]*8
    for h in range(8):
        dest=proj(h)&7
        cost=ordered([S[j][0] for j in range(3) if h>>j&1])
        table[dest]=min(table[dest],(cost,h))
    for j in range(3):
        prev=table[:]
        for i in range(8):
            c,h=prev[i^(1<<j)]
            table[i]=min(prev[i],(c+D[j][0],h))
    winners=[(inf,)]*8
    for i in range(u):
        tail=TAILS[i]<<3
        mask=tail | table[(rhs^proj(tail))&7][1]
        diff=rhs^proj(mask)
        weights=[S[j][0] if mask>>j&1 else 0 for j in range(12)]
        weights.extend(D[j][0] if diff>>j&1 else 0 for j in range(12))
        score=ordered(weights,fold)
        if fold>1:
            assert score==ordered(weights,1)==ordered(weights,2)
        winners[i%8]=min(winners[i%8],(score,i,mask))
    return [item[2] for item in winners]


def prepare_axis(a,r,stim,frac):
    hard,s,rho=stim
    assert a.valid(s)
    residual=s^syn(a,hard)
    v=reduce(xor,(word for i,word in enumerate(r.T) if residual>>i&1),0)
    assert syn(a,v)==residual
    order=r.F if frac else r.original
    scores=[ordered([max(0,(4<<frac)-rho[j]) for j in f]) for f in order]
    ids=sorted(range(16),key=lambda b:(scores[b],b))[:8]
    raw=[None]*64
    engines=[]
    for t,b in enumerate(ids):
        F,G=r.F[b],r.G[b]
        y=hard^v^reduce(xor,(g for j,g in zip(F,G) if v>>j&1),0)
        sf=[(rho[j],j,i) for i,j in enumerate(F)]
        S=select(sf,False,1)
        assert S==select(sf,False,2)
        columns=[G[i] for _,_,i in S]
        free=set(F)
        stream=[sum(((g>>j)&1)<<i for i,g in enumerate(columns)) | (((y>>j)&1)<<12)
                for j in range(a.n)]
        sd=[(rho[j],j,x&4095,((x>>12)^(hard>>j))&1)
            for j,x in enumerate(stream) if j not in free and x&4095]
        D=select(sd,True,1)
        assert D==select(sd,True,2)
        masks=local(S,D,a.u,4 if frac else 1)
        for g,mask in enumerate(masks):
            word=sum((((x>>12)^(mask&x).bit_count())&1)<<j for j,x in enumerate(stream))
            assert syn(a,word)==s
            loss=ordered([rho[j] for j in range(a.n) if (word^hard)>>j&1])
            raw[8*g+t]=(loss,t,g,word)
        engines.append(Obj(y=y,S=S,stream=stream,masks=masks,columns=columns))
    return Obj(ids=ids,v=v,hard=hard,rho=rho,engines=engines,
               raw=[x[3] for x in raw],anchor=min(range(64),key=lambda i:raw[i]))


def traces(c,axes,rho):
    frac=int(rho.split('.')[1])
    cmd=[BUILD/f'fixed_{width(c)}',*matrices(c),axes[0].u,'.10',0,5000,EXPLORE,
         spec(c,'trace'),RHO.index(rho)]
    data=invoke(cmd)
    (BUILD/(c+'.integer_trace')).write_bytes(data)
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

