"""Analytical 7-series shape budget. No synthesis, clock or power estimates."""
from math import ceil
from infra import save
from schedule_p4_3 import lg


def resources(d):
    n,b=d['n'],d['rho_bits']
    i=lg(n)
    m=d['m_x']+d['m_z']
    h=lg(d['edges'])
    t=b+i
    g=max(d['groups_x'],d['groups_z'])
    f=d['j_fold']
    # 4 engines = K2 x 2 axes. b is rho width. q/a denote edge and APP widths.
    assert (d['K'],d['P'],d['S'],d['width'],f)==(2,8,8,1,4)
    q,a=d['message_bits'],d['app_bits']
    out=[]
    def add(module,lut,ff,dsp,mem,formula,notes,carry=0):
        memories=mem.split()
        half={'V2C','C2V','APP','T0','rhoDE','rhoB','delay','scan_mask','special'}
        b18=sum(int(2*d['bram_'+key]) for key in memories if key in half)
        b36=sum(int(d['bram_'+key]) for key in memories if key not in half)
        out.append(dict(code=d['code'],module=module,n=n,m=m,i=i,b=b,q=q,a=a,h=h,g=g,t=t,
                        LUT6=ceil(lut),LUTRAM=0,FF=ceil(ff),CARRY4=ceil(carry),
                        RAMB18E1=b18,RAMB36E1=b36,BRAM36_eq=b36+b18/2,DSP48E1=dsp,
                        LUT_FF_DSP_formula=formula,memories=mem or '-',basis=notes))
    # 32 entries of 14-bit intercept and 11-bit slope, same 5 inputs per LUT pair.
    # One DSP multiply/interpolate and one DSP subtract per soft function.
    # Q14 corrections and cancellation stay wide until the final pair subtraction.
    P=4*a+13+14
    add('QBP_CNU',4*(10*q+8)+6*q,4*8*q+6*(q+3),0,'C2V',
        '4*(10q+8)+6q / 32q+6(q+3) / 0','min1/min2, signs, 3/4 RNE, 6 edge context',4*5*ceil(q/4))
    add('QBP_commutation',8*P+4*(q+6),8*(4*a+28)+4*q,20,'',
        '8P+4(q+6) / 8(4a+28)+4q / 20','P=4a+13+14, abs/min, PWL, clamp, 8x2 DSP + 4 pair differences',8*3*ceil(a/4))
    add('QBP_delta',4*(3*a+3*a+q+2*a)+12*q,4*(15*(3*a+q)+3*a)+12*q,0,'APP V2C',
        '4*(8a+q)+12q / 4*(15*(3a+q)+3a)+12q / 0',
        'remove old, update APP, bypass, phase control, retain input for delta. No V2C RAM',4*7*ceil(a/4))
    add('QBP_check_route',2*m+n+4*(2*h+6*a+4*a),2*m+4*(18*(2*h+4)+6*a)+2*n,0,'edge_lookup',
        '2m+n+4*(2h+10a) / 2m+4*(18*(2h+4)+6a)+2n / 0',
        'offline arbitration ROM, two APP crossbars, hard bits, syndrome tree, write enables',4*ceil(h/4))
    add('marginal',16*P+8*(a+b+6),16*(4*a+28)+8*(a+b+8),40,'',
        '16P+8*(a+b+6) / 16*(4a+28)+8*(a+b+8) / 40',
        '4 sites, SWT common offset cancels exactly, 16x2 DSP + 8 differences, RNE',16*3*ceil(a/4))
    add('handoff',8*i+32,m+12*a+32,0,'handoff',
        '8i+32 / m+12a+32 / 0','single complete triggered posterior plus syndrome and tag',2*ceil(i/4))
    add('DOA_REG_align',16*2,4*(2*h+2*i+8)+4*(2*i+16)+2*(6*i+32)+2*128+16,0,'',
        '32 / 4*(2h+2i+8)+4*(2i+16)+2*(6i+32)+256+16 / 0',
        'external address, select, valid, PW alignment. BRAM internal output registers excluded from FF')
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
    add('E',32*(12+2*b+16),32*(12+16+t+14),32,'list',
        '32*(12+2b+16) / 32*(42+t) / 32',
        'parity, gate and packing, loss via DSP, one wave in flight per axis')
    add('W_anchor',32*(2*t+12),32*(t+6),0,'',
        '32*(2t+12) / 32*(t+6) / 0','two trees of 15 cells plus one retained tuple per axis',
        32*ceil((t+6)/4))
    add('W_PW',8*(26+i+2*16)+2*128+16*(i+7),8*(3*16+i+7)+2*128,0,'special',
        '8*(26+i+32)+256+16*(i+7) / 8*(48+i+7)+256 / 0',
        '8 popcounts and winner, virtual swap, bank mux and output',8*(ceil(i/4)+ceil((i+7)/4)))
    add('FSM_AXI',32*3*i+4*64+16*32,32*2*i+8*64+16*32,0,'AXI',
        '96i+4*64+16*32 / 64i+8*64+16*32 / 0',
        '32 counters/FSM, 64-bit AXI stream FIFOs, 16 AXI-Lite registers',32*ceil(i/4))
    keys=('LUT6','LUTRAM','FF','CARRY4','RAMB18E1','RAMB36E1','BRAM36_eq','DSP48E1')
    total=dict(out[0],module='TOTAL',LUT_FF_DSP_formula='sum modules',memories='sum',
               basis='analytical, not synthesis')
    for key in keys:
        total[key]=sum(row[key] for row in out)
    assert total['BRAM36_eq']==d['bram_total']
    out.append(total)
    for row in out:
        for key in keys:
            row[key+'_lo']=.75*row[key]
            row[key+'_hi']=1.25*row[key]
        row['LUT_pct']=100*row['LUT6']/53200
        row['BRAM_pct']=100*row['BRAM36_eq']/140
        row['risk']='RED' if row['LUT6']>53200 else 'YELLOW' if row['LUT6']>=39900 or row['BRAM36_eq']>=84 else 'OK'
        row['anchor_save_LUT6']=126*(2*t+6)-32*(2*t+12) if row['module'] in ('W_anchor','TOTAL') else ''
        row['anchor_save_FF']=(126-32)*(t+6)+256*t if row['module']=='TOTAL' else ''
    return out


def budget(base):
    rows=[]
    for d in base:
        if d['K']!=2:
            continue
        modules=resources(d)
        print('G24 project',d['code'],[(k,modules[-1][k]) for k in ('LUT6','FF','BRAM36_eq','DSP48E1','risk')])
        rows.extend(modules)
    save('g24_budget_7020_p4_3.csv',rows)
    return rows
