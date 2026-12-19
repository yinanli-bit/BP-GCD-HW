"""Offline bank and issue-table generator. Never consumes frame outcomes."""
from pathlib import Path
import sys, os, hashlib, random
from itertools import permutations
from math import ceil, exp
from collections import Counter

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
WORK=Path(os.environ.get('P43C_WORK',HERE/'.work'))
assert WORK.resolve().parent==HERE and WORK.name.startswith('.work')
OUT=ROOT/'results/p4_3c'
FROZEN=ROOT/'results/p4_3b'
sys.path.insert(1,str(ROOT/'experiments/p4_3b'))
from matrices import Axis, gross, prepare, q, DIGEST, relations
from frontend import graph, colors, pack, plan_cycles

CODES=('gross','r9','r13')
VARIANTS=('Baseline','EdgeOnly','Tier1','Global','Tier2')
SEED=82031


def matrices(code):
    hx,hz=gross() if code=='gross' else prepare.build(code)
    folder=WORK/code
    q.save_stabilizers(folder,hx,hz)
    files=[folder/f'h{a}.txt' for a in 'xz']
    target=DIGEST if code=='gross' else tuple(prepare.CODES[code][p.name] for p in files)
    assert tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in files)==target
    axes=[]
    for h in (hz,hx):
        r=q.gf2_rank(h)
        axes.append(Axis(h.cols,len(h.rows),r,h.cols-r,128 if code=='gross' else 64,
                         tuple(h.rows),relations(h)))
    groups=colors(axes)
    (folder/'frozen.spec').write_text('1 6 8 6 '+' '.join(map(str,sum(groups,[])))+'\n10 5 3 3\n')
    return axes


def assign_beats(items,banks):
    """Exactly the maximum multiplicity of any single bank."""
    seen=Counter()
    beats=[]
    for item in items:
        b=banks[item]
        slot=seen[b]
        seen[b]+=1
        if slot==len(beats):
            beats.append([])
        beats[slot].append(item)
    return beats


def free_map(code,n,lanes):
    if code=='gross':
        if lanes==6:
            return [(j//6+j%6+3*(j//72))%6 for j in range(n)]
        return [2*(j//72)+(j//6+j%6)%2 for j in range(n)]
    d=int(code[1:])
    sign=-1 if d==9 and lanes==6 else 1
    return [(2*(j//d)+sign*(j%d))%lanes for j in range(n)]


def local_map(code,n,adj):
    """Group-preserving swaps. Score only per-row APP stalls; no stochastic frames."""
    if code=='gross':
        # One 12-site period per 72-site block. Break bank-label symmetry
        # with the identity in the first word, prune as soon as a bank overflows.
        reduced=sorted(set(tuple(sorted(12*(j//72)+j%12 for j in r)) for r in adj))
        order=[0,12,4,16,8,20]
        bank=[-1]*24
        def fill(i):
            if i==len(order):
                return True
            t=order[i]
            affected=[r for r in reduced if any(t<=x<t+4 for x in r)]
            for p in permutations(range(4)):
                bank[t:t+4]=p
                if all(all(k<0 or v<=2 for k,v in Counter(bank[x] for x in r).items())
                       for r in affected) and fill(i+1):
                    return True
                if i==0:
                    break
            bank[t:t+4]=[-1]*4
            return False
        assert fill(0)
        return [bank[12*(j//72)+j%12] for j in range(n)]
    rng=random.Random(SEED)
    banks=free_map(code,n,4)
    for j in range(0,n,4):
        used=set()
        for x in range(j,min(j+4,n)):
            if banks[x] in used:
                banks[x]=next(b for b in range(4) if b not in banks[j:j+4])
            used.add(banks[x])
    touches=[set() for _ in banks]
    for i,row in enumerate(adj):
        for j in row:
            touches[j].add(i)
    def cost(i):
        loads=[0]*4
        for j in adj[i]: loads[banks[j]]+=1
        return max(loads)-ceil(len(adj[i])/4)
    score=sum(map(cost,range(len(adj))))
    best,answer=score,banks[:]
    for sweep in range(5):
        banks=answer[:]
        score=best
        for it in range(10000):
            if best==0:
                return answer
            group=rng.randrange(n//4)*4
            x=group+rng.randrange(4)
            y=group+((x+1+rng.randrange(3))%4)
            changed=touches[x]|touches[y]
            old=sum(map(cost,changed))
            banks[x],banks[y]=banks[y],banks[x]
            delta=sum(map(cost,changed))-old
            if delta>0 and rng.random()>exp(-delta/(.04+.9*(1-it/10000)**2)):
                banks[x],banks[y]=banks[y],banks[x]
            else:
                score+=delta
                if score<best:
                    best,answer=score,banks[:]
    return answer


def reorder(groups,beats,edges,offset,baseline):
    # With fixed preceding issues, each row has a release time. An adjacent
    # inversion of release times can be swapped without increasing the gap.
    # Search equivalent choices and first-layer orders to improve later boundaries.
    rng=random.Random(SEED)
    req=[[(edges[e][1],h) for h,beat in enumerate(row) for e in beat] for row in beats]
    best=None
    for k in range(1 if baseline else 420):
        ready={}
        start=0
        table=[]
        for l,group in enumerate(groups):
            release={i:max(ready.get(j,0)-h for j,h in req[i]) for i in group}
            order=group[:]
            if not baseline:
                if k:
                    rng.shuffle(order)
                order.sort(key=release.get)
            pos=0
            gap=0
            for i in order:
                gap=max(gap,release[i]-start-pos)
                pos+=len(beats[i])
            if baseline and l:
                assert gap<=offset
                gap=offset
            layer_start=start+gap
            t=layer_start
            for i in order:
                for j,h in req[i]:
                    assert t+h>=ready.get(j,0)
                    ready[j]=t+h+offset-1
                t+=len(beats[i])
            table.append(dict(layer=l,order=order,gap_before=gap,start=layer_start,beats=t-layer_start))
            start=t
        if best is None or start<best[0]:
            best=start,table
        if all(row['gap_before']==0 for row in table):
            break
    return best[1]


def make(code,axes,variant):
    edges,rows,cols=graph(axes)
    n=len(cols)
    groups=colors(axes)
    adj=[[edges[e][1] for e in row] for row in rows]
    lanes=6 if variant=='Tier2' else 4
    base=variant=='Baseline'
    if variant in ('Global','Tier2'):
        app=free_map(code,n,lanes)
    elif variant=='Tier1':
        app=local_map(code,n,adj)
    else:
        app=[j%4 for j in range(n)]
    by_edge=[app[j] for i,j in edges]
    beats=[pack(row,edges,True) if base else assign_beats(row,by_edge) for row in rows]
    handoff=[assign_beats(range(j,min(n,j+4)),app) for j in range(0,n,4)]
    if variant!='Global':
        assert all(len(x)==1 for x in handoff)
    pad=max(map(len,beats))
    offset=4+pad-1+11+1
    layers=reorder(groups,beats,edges,offset,base)
    stream=[]
    for entry,orig in zip(layers,groups):
        assert sorted(entry['order'])==sorted(orig)
        tick=entry['start']
        for i in entry['order']:
            for beat in beats[i]:
                stream.append([tick,i,beat])
                tick+=1
    assert sorted(e for _,_,beat in stream for e in beat)==list(range(len(edges)))
    c2v=[-1]*len(edges)
    cursor=0
    for _,_,beat in stream:
        for e in beat:
            c2v[e]=(e if base else cursor)%lanes
            cursor+=1
    def locations(mapping):
        loc=[]
        used=[0]*lanes
        for bank in mapping:
            loc.append(used[bank])
            used[bank]+=1
        return loc,max(used)
    aa,ad=locations(app)
    ca,cd=locations(c2v)
    if lanes==4 and variant!='Global':
        assert all(addr==j//4 for j,addr in enumerate(aa))
    natural=sum(ceil(len(row)/lanes) for row in rows)
    drain=offset+sum(l['gap_before'] for l in layers)
    syn=2+ceil(len(rows).bit_length()/2)
    per=len(stream)+drain+syn
    assert stream[-1][0]+offset+1+syn==per
    if base:
        frozen=plan_cycles(axes,1)
        assert [(t-frozen['init'],i,list(v)) for t,_,i,v in frozen['program']]==list(map(tuple,stream))
        assert per==frozen['per_iter']
    timing=dict(init=max(ad,cd),per_iter=per,base_beats=natural,bank_stalls=len(stream)-natural,
                layer_drains=drain,syndrome=syn,lookup_beats=len(stream),
                transfer=sum(map(len,handoff))+2,pad=pad,offset=offset,
                app_depth=ad,c2v_depth=cd,final_drain=offset)
    return dict(code=code,variant=variant,lanes=lanes,n=n,edges=len(edges),APP_bank=app,APP_addr=aa,
                C2V_bank=c2v,C2V_addr=ca,layers=layers,stream=stream,handoff=handoff,**timing)


def generate():
    result=[]
    for code in CODES:
        axes=matrices(code)
        for v in VARIANTS:
            s=make(code,axes,v)
            print(code,v,'base + stalls + drain + syn =',*[s[k] for k in
                  ('base_beats','bank_stalls','layer_drains','syndrome','per_iter')],
                  'gaps',[l['gap_before'] for l in s['layers']],'init/xfer',s['init'],s['transfer'],flush=True)
            result.append(s)
    return result


if __name__=='__main__':
    generate()
