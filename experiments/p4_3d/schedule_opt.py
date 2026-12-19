#!/usr/bin/env python3
"""Emit a verified static program on stdout, never write to any frozen directory."""
import sys
sys.dont_write_bytecode=True
import argparse,json,random
from collections import Counter
from dcommon import C,CODES,axes,graph,colors,sha,table,frozen,dump

SOURCE=C/'c3_tier1_schedule.json'

def rows_by_id(s):
    rows=[[] for _ in range(s['base_beats'])]
    for _,i,beat in s['stream']:
        rows[i].append(beat)
    return rows

def pack_map(s,banks,edges,rows):
    """Used only for alternative certificate witnesses, not for the freeze."""
    s['APP_bank']=banks
    s['APP_addr']=[j//4 for j in range(s['n'])]
    beats=[]
    for row in rows:
        packets=[]
        used=Counter()
        for e in row:
            b=banks[edges[e][1]]
            if len(packets)==used[b]:
                packets.append([])
            packets[used[b]].append(e)
            used[b]+=1
        beats.append(packets)
    seq=[e for packets in beats for batch in packets for e in batch]
    for count,e in enumerate(seq):
        s['C2V_bank'][e]=count%4
        s['C2V_addr'][e]=count//4
    return beats

def retime(groups,beats,edges,O,permutation):
    # Retain the complete frozen order if it is already gap-free.
    req=[[(edges[e][1],h) for h,part in enumerate(parts) for e in part] for parts in beats]
    best=None
    rng=random.Random(82031)
    for trial in range(160):
        ready={}
        end=0
        timeline=[]
        for layer,original in enumerate(groups):
            order=permutation[layer]['order'][:]
            assert sorted(order)==sorted(original)
            release={i:max(ready.get(j,0)-h for j,h in req[i]) for i in order}
            if trial>0:
                if trial>1:
                    rng.shuffle(order)
                order.sort(key=release.get)
            span=gap=0
            for i in order:
                gap=max(gap,release[i]-end-span)
                span+=len(beats[i])
            start=t=end+gap
            for i in order:
                for j,h in req[i]:
                    ready[j]=t+h+O-1
                t+=len(beats[i])
            timeline.append(dict(layer=layer,order=order,gap_before=gap,start=start,beats=span))
            end=t
        if best is None or end<best[0]:
            best=(end,timeline)
        if not any(l['gap_before'] for l in timeline):
            break
    return best[1]

def check(s):
    """Independently reconstruct the row partition and cycle reservations.

    Each iteration is contiguous and all writes retire before syndrome. Read
    and write checks include every exit template and the physical transfer.
    """
    code=s['code']
    a=axes(code)
    edges,rows,cols=graph(a)
    layers=colors(a)
    assert len(s['layers'])==len(layers)
    O=s['offset']
    assert s['pad']==max(map(len,rows_by_id(s))) and O>=4+s['pad']-1+11
    assert s['lookup_beats']==len(s['stream'])==len(s['first_touch_masks'])
    assert s['base_beats']==sum((len(r)+3)//4 for r in rows) and s['base_beats']+s['bank_stalls']==s['lookup_beats']
    loc={}
    for name,size in (('APP',len(cols)),('C2V',len(edges))):
        assert size==len(s[name+'_addr'])==len(s[name+'_bank'])
        mapping=loc[name]=list(zip(s[name+'_bank'],s[name+'_addr']))
        assert len(set(mapping))==size and all(0<=b<4 and 0<=r<s[name.lower()+'_depth'] for b,r in mapping)
    assert all(a==j//4 for j,(b,a) in enumerate(loc['APP']))
    assert s['handoff']==[[list(range(j,min(j+4,len(cols))))] for j in range(0,len(cols),4)]
    assert s['transfer']==len(s['handoff'])+2
    prev={}
    t=pc=first=0
    for group,l in zip(layers,s['layers']):
        assert sorted(group)==sorted(l['order'])
        gap=l['gap_before']
        assert gap>=0 and l['start']==t+gap
        t+=gap
        tight=0
        for i in l['order']:
            collected=[]
            while pc<len(s['stream']) and s['stream'][pc][1]==i:
                tick,_,part=s['stream'][pc]
                assert tick==t and part and len(part)<=4
                expected=0
                for e in part:
                    j=edges[e][1]
                    flag=int(j not in prev and s['a1'])
                    first+=flag
                    assert s['first_touch'][e]==flag,'incorrect first_touch'
                    expected|=flag<<loc['C2V'][e][0]
                    if j in prev:
                        tight=max(tight,prev[j]+1-(t-gap+2))
                    prev[j]=t+O
                assert expected==s['first_touch_masks'][pc],'wrong lane mask'
                collected.extend(part)
                t+=1
                pc+=1
            assert sorted(collected)==rows[i]
        assert tight==gap,'nonminimal or unsafe gap'
        assert t==l['start']+l['beats']
    assert first==(len(cols) if s['a1'] else 0) and len(prev)==len(cols)
    assert pc==len(s['stream']) and t+O+s['syndrome']==s['per_iter']
    assert s['init']==(0 if s['a1'] else max(s['app_depth'],s['c2v_depth']))
    # Issue reservations are made in program order. Store entries are posted
    # at their future write tick, so a premature successor cannot see stale data.
    last={}
    valid={}
    busy=set()
    minimum={'APP':10**8,'C2V':10**8}
    war_min=10**8
    def op(mem,idx,t,wr,ports):
        nonlocal war_min
        b,addr=loc[mem][idx]
        key=(mem,b,addr)
        port=(mem,b,t,wr)
        assert port not in ports,'bank port collision'
        ports.add(port)
        if wr:
            assert valid.get(key,-1)<t and last.get(key,-1)<t,'WAR/WAW'
            if key in valid:
                war_min=min(war_min,t-valid[key])
            last[key]=t
        else:
            assert key in last and last[key]<t,'RAW or uninitialized read'
            minimum[mem]=min(minimum[mem],t-last[key])
            valid[key]=t+2
    if not s['a1']:
        for mem,pairs in loc.items():
            for idx,(_,addr) in enumerate(pairs):
                op(mem,idx,addr,1,busy)
    events=[]
    for it in range(1,7):
        start=s['init']+(it-1)*s['per_iter']
        for tick,_,part in s['stream']:
            assert ('lookup',tick+start) not in busy
            busy.add(('lookup',tick+start))
            for e in part:
                j=edges[e][1]
                for mem,idx in (('APP',j),('C2V',e)):
                    bypass=it==1 and s['a1'] and (mem=='C2V' or s['first_touch'][e])
                    if not bypass:
                        op(mem,idx,start+tick+2,0,busy)
                    op(mem,idx,start+tick+O,1,busy)
        end=start+s['per_iter']
        assert max(last.values())+1+s['syndrome']==end and max(valid.values())<end
        # Matched exits do not gather. Trigger is possible only at cap.
        take=it==6 or not s['a1']
        gather=set()
        if take:
            for word,(part,) in enumerate(s['handoff']):
                for j in part:
                    op('APP',j,end+word,0,gather)
            assert max(valid.values())==end+s['transfer']-1
        events.append(dict(it=it,normal_exit=end+(0 if s['a1'] else s['transfer']),
                           program_ops=len(busy),transfer_ops=len(gather)))
    assert minimum['APP']>=1 and minimum['C2V']>=1 and war_min>0
    return dict(min_raw=min(minimum.values()),min_raw_APP=minimum['APP'],
                min_raw_C2V=minimum['C2V'],min_war=war_min,first_touch_count=first,
                conflicts=0,raw_hazards=0,war_hazards=0,first_touch_errors=0,exit_templates=events)

def schedule(code,O=17,a1=True,banks=None):
    assert __debug__ and O>=16
    s=json.loads(SOURCE.read_text())[code]
    a=axes(code)
    edges,rows,_=graph(a)
    beats=rows_by_id(s) if banks is None else pack_map(s,banks,edges,rows)
    timeline=retime(colors(a),beats,edges,O,s['layers'])
    stream=[]
    flags=[0]*len(edges)
    masks=[]
    seen=set()
    for l in timeline:
        tick=l['start']
        for i in l['order']:
            for part in beats[i]:
                stream.append([tick,i,part])
                mask=0
                for e in part:
                    j=edges[e][1]
                    flags[e]=int(a1 and j not in seen)
                    mask|=flags[e]<<s['C2V_bank'][e]
                    seen.add(j)
                masks.append(mask)
                tick+=1
    if O==17 and banks is None:
        assert s['stream']==stream and s['layers']==timeline
    drain=O+sum(l['gap_before'] for l in timeline)
    pad=max(map(len,beats))
    transfers=s['transfer']
    packet=int(frozen(code,1)[0]['packet_bits'])+4*int(a1)
    s.update(variant='Tier1+A1' if a1 else 'Tier1',offset=O,O=O,init=0 if a1 else s['init'],
             a1=a1,pad=pad,layers=timeline,stream=stream,first_touch=flags,
             first_touch_masks=masks,mask_index='edge_lookup PC, bit=C2V bank, gated by iteration==1',
             c2v_bypass_round1=a1,transfer_if_matched=0 if a1 else transfers,
             a1_deferral_cycles=transfers+1 if a1 else 0,source_sha256=sha(SOURCE),
             edge_lookup_packet_bits=packet,DOA_REG=1,read_delay=2,
             per_iter=len(stream)+drain+s['syndrome'],bank_stalls=len(stream)-s['base_beats'],
             lookup_beats=len(stream),layer_drains=drain,final_drain=O,
             arithmetic_slack=O-(4+pad-1+11),retiming_required=O<4+pad-1+11+1)
    s.update(check(s))
    return s

def sweep():
    chosen={}
    rows=[]
    for c in CODES:
        assert schedule(c,17,False)['per_iter']==int(frozen(c,1)[0]['per_iter'])
        for O in range(16,23):
            s=schedule(c,O)
            r={key:s[key] for key in ('code','O','offset','per_iter','lookup_beats','bank_stalls',
               'layer_drains','syndrome','min_raw','min_raw_APP','min_raw_C2V','min_war','conflicts',
               'raw_hazards','war_hazards','first_touch_count','arithmetic_slack','retiming_required')}
            q=6*s['per_iter']+s['transfer']
            r.update(gap_before=json.dumps([l['gap_before'] for l in s['layers']]),L_qbp_worst=q,
                     a1_deferral_cycles=s['a1_deferral_cycles'])
            for k in (1,2):
                r['II_e2e_K'+str(k)]=max(int(frozen(c,k)[0]['II_gcd']),q+s['a1_deferral_cycles'])
            rows.append(r)
            if O==17: chosen[c]=s
        print('O=16..22',c,[(r['per_iter'],r['min_raw']) for r in rows[-7:]])
    dump('d1_a1_schedule.json',chosen,True)
    table('d2_offset_sweep.csv',rows)
    return chosen

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code',choices=CODES,required=True)
    parser.add_argument('--offset',type=int,required=True)
    parser.add_argument('--a1',action='store_true')
    args=parser.parse_args()
    if args.offset<16:
        parser.error('minimum O is 16, including 11 arithmetic clocks after the second return')
    print(json.dumps(schedule(args.code,args.offset,args.a1),separators=(',',':')))

