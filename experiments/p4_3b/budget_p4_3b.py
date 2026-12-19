"""Analytical 7-series shape budget. No synthesis, clock or power estimates."""
from math import ceil
import csv
from infra import ROOT, save
from schedule_p4_3b import lg


def resources(d):
    n,b=d['n'],d['rho_bits']
    i=lg(n)
    m=d['m_x']+d['m_z']
    h=lg(d['edges'])
    t=b+i
    g=max(d['groups_x'],d['groups_z'])
    f=d['j_fold']
    K=d['K']
    engines=2*K
    cells=engines*12
    lanes=engines*8
    assert K in (1,2,4)
    assert (d['P'],d['S'],d['width'],f)==(8,8,1,4)
    q,a=d['message_bits'],d['app_bits']
    out=[]
    def add(module,lut,ff,dsp,mem,formula,notes,carry=0):
        memories=mem.split()
        half={'V2C','C2V','APP','T0','rhoDE','rhoB','delay','scan_mask','special'}
        b18=sum(int(2*d['bram_'+key]) for key in memories if key in half)
        b36=sum(int(d['bram_'+key]) for key in memories if key not in half)
        out.append(dict(code=d['code'],K=K,module=module,n=n,m=m,i=i,b=b,q=q,a=a,h=h,g=g,t=t,
                        LUT6=ceil(lut),LUTRAM=0,FF=ceil(ff),CARRY4=ceil(carry),
                        RAMB18E1=b18,RAMB36E1=b36,BRAM36_eq=b36+b18/2,DSP48E1=dsp,
                        LUT_FF_DSP_formula=formula,memories=mem or '-',basis=notes))
    # A 256x14 distributed ROM per port: four 64x1 LUTs per output bit,
    # selected through two MUXF7 and one MUXF8. Immutable, no LUTRAM.
    # Q5 -> Q14 needs nine fractional guard bits and two range/sign guards.
    z=a+11
    add('QBP_CNU',4*(10*q+8)+6*q,4*8*q+6*(q+3),0,'C2V',
        '4*(10q+8)+6q / 32q+6(q+3) / 0','min1/min2, signs, 3/4 RNE, 6 edge context',4*5*ceil(q/4))
    add('QBP_commutation',8*(4*a+z)+4*(z+q+6),8*(4*a+z)+4*(z+q),0,'',
        '8*(4a+z)+4*(z+q+6) / 8*(4a+z)+4*(z+q) / 0',
        'z=a+11. abs, min, saturation test, correction and pair subtract, RNE',8*ceil(a/4)+12*ceil(z/4))
    add('soft_ROM',8*14*4,8*14,0,'',
        '8*14*4 / 8*14 / 0','8 copies of 256x14, 224 MUXF7 + 112 MUXF8, registered outputs')
    add('QBP_delta',4*(3*a+3*a+q+2*a)+12*q,4*(15*(3*a+q)+3*a)+12*q,0,'APP V2C',
        '4*(8a+q)+12q / 4*(15*(3a+q)+3a)+12q / 0',
        'remove old, update APP, bypass, phase control, retain input for delta. No V2C RAM',4*7*ceil(a/4))
    add('QBP_check_route',2*m+n+4*(2*h+6*a+4*a),2*m+4*(18*(2*h+4)+6*a)+2*n,0,'edge_lookup',
        '2m+n+4*(2h+10a) / 2m+4*(18*(2h+4)+6a)+2n / 0',
        'offline arbitration ROM, two APP crossbars, hard bits, syndrome tree, write enables',4*ceil(h/4))
    add('marginal',8*2*a+4*(z+b+6)+16,4*(z+b+1)+16,0,'',
        '16a+4*(z+b+6)+16 / 4*(z+b+1)+16 / 0',
        '8 shared soft units. Operand mux, mode control and unsigned clamp. X on transfer, Z on next init',4*ceil(z/4))
    add('handoff',8*i+32,m+12*a+4*(b+1)+32,0,'handoff',
        '8i+32 / m+12a+4(b+1)+32 / 0','single complete triggered posterior plus syndrome and tag',2*ceil(i/4))
    add('DOA_REG_align',16*2,4*(2*h+2*i+8)+engines*(2*i+16)+2*(6*i+32)+2*128+16,0,'',
        '32 / 4*(2h+2i+8)+E*(2i+16)+2*(6i+32)+256+16 / 0',
        'external address, select, valid, PW alignment. BRAM internal output registers excluded from FF')
    rw=b+7  # conservative over 10 integer + fraction for the evaluated formats
    add('risk',32*(4*b+2*(b+1)+b+2+rw)+16*3*(rw+4),32*(rw+4)+16*(rw+4),0,'risk_mask',
        '32*(4b+2(b+1)+b+2+r)+16*3*(r+4) / 48*(r+4) / 0',
        'r=b+7; 4 gated terms/base, update, 16 reused compare exchanges',32*4*ceil(rw/4)+16*ceil((rw+4)/4))
    add('T0',2*m+2*n,4*d['slots']*n+m,0,'T0 rhoDE rhoB',
        '2m+2n / 4*slots*n+m / 0','parity + syndrome, XOR accumulator, 2 or 3 slots of hard and v')
    add('B_route',engines*(n*(1+ceil((g-1)/3))+2*i+8),engines*(4*n+2*i+8),0,'G scan_mask',
        'E*(n*(1+ceil((g-1)/3))+2i+8) / E*(4n+2i+8) / 0',
        'E=2K. Select G bank then XOR, two route stages',engines*ceil(i/4))
    for name,extra in [('B_S',i),('D_keys',13)]:
        add(name,cells*(t+2*(t+extra)),cells*2*(t+extra),0,'',
            '12E*(t+2*(t+e)) / 24E*(t+e) / 0',
            '12 compare-retain cells per engine, key t=b+i, payload e='+str(extra),cells*ceil(t/4))
    add('D_transpose',ceil(engines*13*n/2)+cells*ceil(i/3),engines*13*n+cells*i,0,'delay',
        'ceil(E*13n/2)+12E*ceil(i/3) / 13En+12Ei / 0',
        '2 common-select load/rotate mux per LUT6_2, free-index exclusion')
    add('J_table',engines*(36*(b+13)+24*(b+6)),engines*(12*(2*b+13)+8*(b+7)),0,'',
        'E*(36*(b+13)+24*(b+6)) / E*(12*(2b+13)+8*(b+7)) / 0',
        'steer and three address relaxations using one reused layer',engines*8*2*ceil((b+6)/4))
    add('J_lanes',lanes*(8*(b+1)+4*b+2*(b+1)+b+2+48+6+2*(b+12)),
        lanes*(24+4*b+2*(b+12)),lanes,'tails',
        '8E*(8(b+1)+4b+2(b+1)+b+2+48+6+2(b+12)) / 8E*(24+4b+2(b+12)) / 8E',
        '6:1 selector, gate, add tree, projection, head mux, winners, one DSP feedback/lane',
        lanes*(3*ceil((b+2)/4)+ceil((b+12)/4)))
    add('E',lanes*(12+2*b+16),lanes*(42+t),lanes,'list',
        '8E*(12+2b+16) / 8E*(42+t) / 8E',
        'parity, gate and packing, one loss DSP per group')
    add('W_anchor',lanes*(2*t+12),lanes*(t+6),0,'',
        '8E*(2t+12) / 8E*(t+6) / 0','two trees of 8K-1 cells plus one retained tuple per axis',
        lanes*ceil((t+6)/4))
    add('W_PW',8*(26+i+2*16)+2*128*int(K>1)+16*(i+7),8*(3*16+i+7)+2*128,0,'special',
        '8*(26+i+32)+256*(K>1)+16*(i+7) / 8*(48+i+7)+256 / 0',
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
        row['MUXF7']=224 if row['module'] in ('soft_ROM','TOTAL') else 0
        row['MUXF8']=112 if row['module'] in ('soft_ROM','TOTAL') else 0
    return out


def budget(summary):
    with (ROOT/'results/p4_3/g24_budget_7020_p4_3.csv').open() as f:
        previous={(d['code'],d['module']):d for d in csv.DictReader(f)}
    main,alt,wide=[],[],[]
    for d in summary:
        if d['K']==4:
            wide.extend(resources(d))
            continue
        for bits in (8,9):
            rows=resources(dict(d,rho_bits=bits))
            for row in rows:
                old=previous.get((row['code'],row['module']))
                for name,col in [('LUT','LUT6'),('FF','FF'),('BRAM36','BRAM36_eq'),('DSP','DSP48E1')]:
                    row['delta_'+name]=row[col]-(float(old[col]) if old else 0)
            for key in ('delta_LUT','delta_FF','delta_BRAM36','delta_DSP'):
                assert sum(r[key] for r in rows[:-1])==rows[-1][key]
            total=rows[-1]
            assert total['DSP48E1']==32*d['K']
            if bits==8:
                main.extend(rows)
                print('B1',d['code'],'K',d['K'],'LUT FF BRAM DSP',
                      *(total[k] for k in ('LUT6','FF','BRAM36_eq','DSP48E1')))
            else:
                assert total['BRAM36_eq']==main[-1]['BRAM36_eq']
                alt.append(total)
    save('b1_k1_budget_7020.csv',main)
    save('b1_u9_alternative.csv',alt)
    save('b1_k4_shapes.csv',wide)
    return [r for r in main if r['module']=='TOTAL'],alt
