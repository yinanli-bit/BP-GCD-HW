"""Offline row coloring and four-edge issue. All edge RAMs use e % 4."""
from collections import defaultdict, Counter
from math import ceil
from infra import (SCHEDULE, BUILD, save, cold, profiles)
from paired import collect, cli

# kind 0 flooding, 1 X-Z layers, 2 interleaved, 3 serial rows.
PLANS=[(0,5,8,8),(3,5,8,8)]+[(o,a,g,t) for o in (1,2)
    for a,g,t in [(5,8,8),(6,8,8),(7,8,8),(6,6,8),(7,4,8),(6,8,6),(5,8,12)]]
def label(plan):
    o,a,g,t=plan
    return ('Flooding-QNMS','Layered-Check-Color-XZ','Layered-Check-Color-IXZ','Serial-Row')[o]+f'_{a}_{g}_{t}'


def rows_for(axes):
    return list(axes[1].H+axes[0].H)  # measured X rows followed by Z


def colors(axes):
    layers=[]
    for axis in reversed(axes):
        h=axis.H
        offset=0 if not layers else axes[1].m
        if axis.u==128:
            # Parities of the two shifts distinguish each BB block's three translations.
            color=[2*((i//6)%2)+i%2 for i in range(axis.m)]
        else:
            color=[-1]*axis.m
            for i in range(axis.m):
                if color[i]!=-1:
                    continue
                stack=[i]
                color[i]=0
                while stack:
                    r=stack.pop()
                    for j,x in enumerate(h):
                        if j!=r and (h[r]&x):
                            if color[j]<0:
                                color[j]=1-color[r]
                                stack.append(j)
                            assert color[j]!=color[r]
        for col in range(1+max(color)):
            layer=[i+offset for i,k in enumerate(color) if k==col]
            assert layer and (axis.u!=128 or len(layer)==18)
            used=0
            for j in layer:
                row=h[j-offset]
                assert not (row & used)
                used |= row
            layers.append(layer)
    assert sorted(sum(layers,[]))==list(range(sum(a.m for a in axes)))
    assert len(layers)==(8 if axes[0].u==128 else 4)
    return layers


def layers(axes,kind):
    m=sum(a.m for a in axes)
    if kind==0:
        return [list(range(m))]
    if kind==3:
        return [[i] for i in range(m)]
    groups=colors(axes)
    if kind==2:
        half=len(groups)//2
        return [row for pair in zip(groups[:half],groups[half:]) for row in pair]
    return groups


def graph(axes):
    edges=[]
    rows=[[] for _ in rows_for(axes)]
    cols=[[] for _ in range(axes[0].n)]
    for i,mask in enumerate(rows_for(axes)):
        for j in range(len(cols)):
            if mask>>j&1:
                k=len(edges)
                edges.append((i,j))
                rows[i].append(k)
                cols[j].append(k)
    return edges,rows,cols


def pack(node,edges,layered):
    # First-fit static arbitration. One check (or variable) context at a time.
    slots=[]
    for e in node:
        for beat in slots:
            if any(k%4==e%4 or (layered and edges[k][1]%4==edges[e][1]%4) for k in beat):
                continue
            beat.append(e)
            break
        else:
            slots.append([e])
    return slots


def plan_cycles(axes,kind,iterations=2):
    edges,rows,cols=graph(axes)
    n=len(cols)
    groups=layers(axes,kind)
    # Column sweeps are a distinct phase for flooding.
    passes=[('check',ids,rows) for ids in groups]
    if not kind:
        passes.append(('var',list(range(n)),cols))
    timeline=[]
    for mode,nodes,adj in passes:
        slots=[pack(adj[i],edges,bool(kind)) for i in nodes]
        timeline.append((mode,nodes,adj,slots))
    pad={mode:max(len(g) for phase,_,_,groups in timeline if phase==mode for g in groups)
         for mode,_,_,_ in timeline}
    init=max(ceil(len(edges)/4),ceil(n/4))
    events=[]
    program=[]
    details=[]
    now=init
    # Each event has the exact bank/address. Read data is consumed at issue+2.
    def req(t,mem,addr,write=False,phase=-1):
        events.append((t,t if write else t+2,mem,addr%4,addr//4,int(write),phase))
    for e in range(len(edges)):
        req(e//4,'C2V',e,True)
        if not kind:
            req(e//4,'V2C',e,True)
    for j in range(n):
        req(j//4,'APP',j,True)
    rom=0
    begin=now
    for layer,(mode,nodes,adj,slots) in enumerate(timeline):
        # ROM 2 + data RAM 2 + pack alignment + arithmetic + register before write.
        # check: optional remove-old, soft pair (3), min tree (3), sign/scale (2),
        # optional damp and delta-add (2); variable: 3-level sum, clip, extrinsic.
        logic=(11 if kind else 8) if mode=='check' else 5
        offset=4+pad[mode]-1+logic+1
        start=now
        for node,beats in zip(nodes,slots):
            for h,beat in enumerate(beats):
                req(now,'edge_lookup',rom*4,phase=layer)
                program.append((now,now+offset,node,tuple(beat)))
                rom+=1
                for e in beat:
                    i,j=edges[e]
                    if mode=='check':
                        if kind:
                            req(now+2,'APP',j,phase=layer)
                            req(now+2,'C2V',e,phase=layer)
                            req(now+offset,'APP',j,True,layer)
                        else:
                            req(now+2,'V2C',e,phase=layer)
                        req(now+offset,'C2V',e,True,layer)
                    else:
                        req(now+2,'C2V',e,phase=layer)
                        req(now+offset,'V2C',e,True,layer)
                if mode=='var' and h==0:
                    req(now+offset,'APP',node,True,layer)
                now+=1
        issue=now-start
        stall=issue-sum(ceil(len(adj[i])/4) for i in nodes)
        now+=offset
        details.append(dict(phase=mode,layer=layer,rows=' '.join(map(str,nodes)),
                            row_count=len(nodes),start=start,issues=issue,bank_stalls=stall,
                            drain=offset,next_issue=now,peak_span=pad[mode]))
    # Hard decisions latched with APP, row parity, mismatch and registered OR tree.
    syn=2+ceil((len(rows).bit_length())/2)
    now+=syn
    per=now-begin
    transfer=ceil(n/4)+2
    # Replay all requested iterations to test the phase boundary as well.
    body=[e for e in events if e[-1]>=0]
    for it in range(1,iterations):
        for t,d,*rest in body:
            events.append((t+it*per,d+it*per,*rest))
    for j in range(n):
        req(begin+iterations*per+j//4,'APP',j,phase=len(timeline))
    ports=set()
    last={}
    busy={}
    reads=Counter()
    for t,v,mem,bank,addr,wr,layer in sorted(events):
        key=(mem,bank,addr)
        assert (t,mem,bank,wr) not in ports
        ports.add((t,mem,bank,wr))
        if not wr:
            assert v==t+2
            reads[mem]+=1
            if mem!='edge_lookup':
                assert key in last and last[key]<t,(key,last.get(key),t)
                assert not (key in busy and busy[key]>=t)
                busy[key]=v
        else:
            assert key not in busy or busy[key]<t
            assert key not in last or last[key]!=t
            last[key]=t
    for mem in ('C2V','V2C'):
        assert reads[mem]==(iterations*len(edges) if mem=='C2V' or not kind else 0)
    assert reads['APP']==n+(iterations*len(edges) if kind else 0)
    return dict(init=init,per_iter=per,transfer=transfer,syndrome=syn,
                drain=sum(r['drain'] for r in details),stalls=sum(r['bank_stalls'] for r in details),
                lookup_beats=rom,edges=len(edges),delta_lut=4*(3*10+3*10+10+2*10)+12*10 if kind else 0,
                conflicts=0,raw_hazards=0,details=details,events=events,program=program)


def setup(axes):
    plans={}
    coloring=[]
    for c,a in axes.items():
        plans[c]={}
        for kind in (0,1,2):
            s=plan_cycles(a,kind)
            plans[c][kind]=s
            for row in s['details']:
                coloring.append(dict(code=c,kind=kind,order=['Flooding','XZ','IXZ'][kind],
                                     **row,read_delay=2,raw_hazards=0,conflicts=0,
                                     init=s['init'],per_iter=s['per_iter'],syn=s['syndrome'],
                                     bank_stalls_total=s['stalls'],drain_total=s['drain'],
                                     delta_LUT6=s['delta_lut'],delta_BRAM36_v2c=-2 if kind else 0))
        lines=[]
        for plan in PLANS:
            order=sum(layers(a,plan[0]),[])
            lines.append(' '.join(map(str,(*plan,*order))))
        (BUILD/(c+'.orders')).write_text('\n'.join(lines)+'\n')
        print('color',c,len(colors(a)),'cycles',[(i,p['per_iter'],p['stalls'],p['drain'])
                                                 for i,p in plans[c].items()])
    save('g22_qbp_coloring.csv',coloring)
    return plans


def scheduled(job):
    return cli(job,extra=[BUILD/(job[0]+'.orders')])


def gate22(plans):
    cold('g22',SCHEDULE,scheduled)
    rows=collect('g22',SCHEDULE,list(map(label,PLANS)))
    grouped=defaultdict(list)
    for row in rows:
        c=row['code']
        o,a,g,t=PLANS[list(map(label,PLANS)).index(row['method'])]
        ref=plans[c][0]
        r=plans[c].get(o)
        cyc='' if not r else r['init']+r['per_iter']*row['avg_iter']+r['transfer']
        base=ref['init']+ref['per_iter']*row['avg_iter']/(1+row['iter_change'])+ref['transfer']
        row.update(kind=o,alpha=a/8,gamma=g/8,Tmax=t,QBP_avg=cyc,
                   QBP_worst='' if not r else r['init']+t*r['per_iter']+r['transfer'],
                   QBP_ratio='' if not r else cyc/base,delta_LUT6=r['delta_lut'] if r else '')
        grouped[row['method']].append(row)
    eligible=[]
    for plan in PLANS:
        if plan[0] not in (1,2):
            continue
        data=grouped[label(plan)]
        gross=[d for d in data if d['code']=='gross' and d['p'] in (.07,.10)]
        rot=[d for d in data if d['code'] in ('r9','r13')]
        gain=min(d['trigger_change'] for d in gross)<=-.2+1e-12
        safe=all(d['trigger_delta_pp']<=0 and d['QBP_ratio']<=1 for d in rot)
        quality=all(d['low_pp']<=0 and (d['p']>.07 or
                    (d['delta_pp']<=.10 and d['direct_delta_pp']<=.10)) for d in data)
        hardware=all(d['delta_LUT6']<=1500 for d in data)
        print('G22',label(plan),'trigger changes',*(round(d['trigger_change'],4) for d in gross),
              'gates',gain,safe,quality,hardware)
        for r in data:
            r.update(gain_ok=gain,rot_ok=safe,quality_ok=quality,hw_ok=hardware)
        if gain and safe and quality and hardware:
            eligible.append((max(d['QBP_ratio'] for d in data),plan))
    winner=min(eligible)[1] if eligible else PLANS[0]
    for row in rows:
        for key in ('gain_ok','rot_ok','quality_ok','hw_ok'):
            row.setdefault(key,'')
        row['winner']=int(row['method']==label(winner))
    save('g22_qbp_schedule.csv',rows)
    print('Gate 2.2',label(winner),'GO' if eligible else 'ROLLBACK')
    return winner,rows
