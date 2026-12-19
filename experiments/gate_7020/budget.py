"""Analytical 7-series shape budget. No synthesis, clock or power estimates."""
from math import ceil
from inputs import save
from schedule_7020 import lg
from measure import SCORERS, FORMATS


def choose_rho(data):
    checks={name:[r for r in data if r['method']==name] for name in FORMATS[1:]}
    assert all(len(rows)==11 for rows in checks.values())
    good={name:all(d['precision_pass'] for d in rows) for name,rows in checks.items()}
    choice=next((fmt for fmt in checks if good[fmt]),'FP64')
    return choice,good


def soft_gate(wp4,base):
    q=[r for r in wp4 if r['method']==SCORERS[2]]
    assert len(q)==9 and len(base)==6
    benefit=False
    for r in q:
        if r['p']==.10 and r['code'] in ('gross','u13'):
            assert r['N']==10000
            need=.50 if r['code']=='gross' else .20
            benefit |= r['high_pp']<0 and (r['hw_reduction']>=.15 or r['delta_pp']<=-need)
    no_harm=all(r['low_pp']<=0 for r in q)
    costs=[]
    for d in base:
        if d['code']=='u15':
            continue
        # Store 16 complete coefficient triples per word. Restrict changes to W + side FIFO.
        n=d['n']
        assert ceil(d['L']/d['II'])*ceil(n/16)<=512
        extra_bram=ceil(16*24/72)
        acc=1+lg(384*n+1)
        # 16 shared Y sums, per-lane 4-way select and reduction, wider winner keys,
        # less baseline popcount+PW accumulators. Add 4x quantizer/packer.
        delta=16*(9+10)+8*(16*10+8*11+4*12+2*13+14+acc)+16*(acc-lg(n+1))
        delta+=4*6*10-8*(26+lg(n+1))
        new_ii=max(d['W']+3,d['front'],4*d['T'])
        costs.append((d['code'],extra_bram,delta,(new_ii-d['II'])/d['II']))
    budget=all(b<=4 and lut<=3000 and lut/53200<=.056 and ii<=.10 for _,b,lut,ii in costs)
    local=True  # read-only W evaluator + separate coefficient ingress; no change to B/D/J
    ok=benefit and no_harm and budget and local
    print('WP4: benefit',benefit,'no_harm',no_harm,'costs',costs,'budget',budget,'local',local,
          'GO C' if ok else 'ROLLBACK B')
    return dict(benefit=benefit,no_harm=no_harm,budget=budget,local=local,costs=costs,ok=ok)


def resources(d,soft):
    n,b=d['n'],d['rho_bits']
    i=lg(n)
    m=d['m_x']+d['m_z']
    h=lg(d['edges'])
    t=b+i
    g=max(d['groups_x'],d['groups_z'])
    f=d['j_fold']
    # 4 engines = K2 x 2 axes. b is rho width. QBP storage proxy is a separate 8b assumption.
    assert (d['K'],d['P'],d['S'],d['width'],f)==(2,8,8,1,4)
    out=[]
    def add(module,lut,ff,dsp,mem,formula,notes,carry=0):
        memories=mem.split()
        half={'V2C','C2V_sign','APP','T0','rhoDE','rhoB','delay','scan_mask','special'}
        b18=sum(int(2*d['bram_'+key]) for key in memories if key in half)
        b36=sum(int(d['bram_'+key]) for key in memories if key not in half)
        if module=='W_soft':
            b36=6
        out.append(dict(code=d['code'],module=module,n=n,m=m,i=i,b=b,h=h,g=g,t=t,
                        LUT6=ceil(lut),LUTRAM=0,FF=ceil(ff),CARRY4=ceil(carry),
                        RAMB18E1=b18,RAMB36E1=b36,BRAM36_eq=b36+b18/2,DSP48E1=dsp,
                        LUT_FF_DSP_formula=formula,memories=mem or '-',basis=notes))
    add('QBP_CNU',4*(6*8+4*8+8),4*7*8,0,'C2V_sign',
        '4*(6*8+4*8+8) / 4*7*8 / 0','4 lanes min1/min2, parity, 5/8 shift-add, sign',4*4*2)
    add('QBP_commutation',4*(2*(5*8+8)+8),4*12*8,0,'',
        '4*(2*(5*8+8)+8) / 4*12*8 / 0','2 log-add per lane, 16x8 LUT correction per function',4*7*2)
    add('QBP_VNU',4*3*(3*8+2*8),4*3*5*8,0,'V2C APP',
        '4*3*(3*8+2*8) / 4*3*5*8 / 0','XYZ reduction, extrinsic subtraction, clip',4*3*3*2)
    add('QBP_check_route',m+4*(2*h+4*8+2*8),m+4*(3*h+4*8)+2*n,0,'edge_lookup',
        'm+4*(2h+48) / m+4*(3h+32)+2n / 0','parity, edge routing, bank address, hard bits',4*ceil(h/4))
    add('marginal',16*(5*8+8)+8*(2*8+b),16*8*8+8*(8+b),0,'',
        '16*(5*8+8)+8*(16+b) / 16*8*8+8*(8+b) / 0',
        '4 sites per beat, 4 soft_add each, correction LUT counted in logic',16*3*2+8*4)
    rw=b+7  # conservative over 10 integer + fraction for the evaluated formats
    add('risk',32*(4*b+2*(b+1)+b+2+rw)+16*3*(rw+4),32*(rw+4)+16*(rw+4),0,'risk_mask',
        '32*(4b+2(b+1)+b+2+r)+16*3*(r+4) / 48*(r+4) / 0',
        'r=b+7; 4 gated terms/base, update, 16 reused compare exchanges',32*4*ceil(rw/4)+16*ceil((rw+4)/4))
    add('T0',2*m+2*n,8*n+m,0,'T0 rhoDE rhoB',
        '2m+2n / 8n+m / 0','parity + syndrome, XOR accumulator, two slots of hard and v')
    add('B_route',4*n*(1+ceil((g-1)/3))+4*(2*i+8),4*(4*n+2*i+8),0,'G scan_mask',
        '4n*(1+ceil((g-1)/3))+4*(2i+8) / 4*(4n+2i+8) / 0',
        '1 TDP lane per engine in each bank, select then XOR, two route stages',4*ceil(i/4))
    for name,extra in [('B_S',i),('D_keys',13)]:
        add(name,48*(t+2*(t+extra)),48*2*(t+extra),0,'',
            '48*(t+2*(t+e)) / 96*(t+e) / 0',
            '48 compare-retain cells, key t=b+i, payload e='+str(extra),48*ceil(t/4))
    add('D_transpose',ceil(4*13*n/2)+48*ceil(i/3),4*13*n+48*i,0,'delay',
        'ceil(4*13n/2)+48*ceil(i/3) / 4*13n+48i / 0',
        '2 common-select load/rotate mux per LUT6_2, free-index exclusion')
    add('J_table',4*(3*12*(b+13)+8*3*(b+6)),4*(12*(2*b+13)+8*(b+7)),0,'',
        '4*(36*(b+13)+24*(b+6)) / 4*(12*(2b+13)+8*(b+7)) / 0',
        'steer and three address relaxations using one reused layer',4*8*2*ceil((b+6)/4))
    # For fold=4: 4 inputs selected from six groups plus gates and a 3-node partial sum.
    add('J_lanes',32*(4*2*(b+1)+4*b+2*(b+1)+b+2+12*4+6+2*(b+12)),
        32*(24+4*b+2*(b+12)),32,'tails',
        '32*(8(b+1)+4b+2(b+1)+b+2+48+6+2(b+12)) / 32*(24+4b+2(b+12)) / 32',
        '6:1 selector, gate, add tree, projection, head mux, winners; one DSP feedback/lane',
        32*(3*ceil((b+2)/4)+ceil((b+12)/4)))
    add('E',32*(12+2*b+16),32*(12+16+t+14)+4*64*t,32,'list',
        '32*(12+2b+16) / 32*(42+t)+256t / 32',
        'parity, gate and packing, loss via DSP, double-buffered 64 costs per axis')
    add('W_anchor',126*(2*t+6),126*(t+6),0,'',
        '126*(2t+6) / 126*(t+6) / 0','two 64-to-1 comparator trees, 6-bit logical tags',
        126*ceil((t+6)/4))
    add('W_PW',8*(26+i+2*16)+2*128+16*(i+7),8*(3*16+i+7)+2*128,0,'special',
        '8*(26+i+32)+256+16*(i+7) / 8*(48+i+7)+256 / 0',
        '8 popcounts and winner, virtual swap, bank mux and output',8*(ceil(i/4)+ceil((i+7)/4)))
    add('FSM_AXI',32*3*i+4*64+16*32,32*2*i+8*64+16*32,0,'AXI',
        '96i+4*64+16*32 / 64i+8*64+16*32 / 0',
        '32 counters/FSM, 64-bit AXI stream FIFOs, 16 AXI-Lite registers',32*ceil(i/4))
    if soft['ok']:
        delta=next(x[2] for x in soft['costs'] if x[0]==d['code'])
        add('W_soft',delta,384+8*16*10,0,'','see WP4 / 384+8*16*10 / 0','W coefficient FIFO')
    keys=('LUT6','LUTRAM','FF','CARRY4','RAMB18E1','RAMB36E1','BRAM36_eq','DSP48E1')
    total=dict(out[0],module='TOTAL',LUT_FF_DSP_formula='sum modules',memories='sum',
               basis='analytical, not synthesis')
    for key in keys:
        total[key]=sum(row[key] for row in out)
    assert total['BRAM36_eq']==d['bram_total']+6*soft['ok']
    out.append(total)
    for row in out:
        for key in keys:
            row[key+'_lo']=.75*row[key]
            row[key+'_hi']=1.25*row[key]
        row['LUT_pct']=100*row['LUT6']/53200
        row['risk']='RED' if row['LUT6']>53200 else 'YELLOW' if row['LUT6']>39900 else 'OK'
    return out


def budget(base,soft):
    rows=[]
    for d in base:
        if d['code']=='u15':
            continue
        modules=resources(d,soft)
        print('WP5',d['code'],[(k,modules[-1][k]) for k in ('LUT6','FF','BRAM36_eq','DSP48E1','risk')])
        rows.extend(modules)
    save('wp5_lut_budget_7020.csv',rows)
    return rows

