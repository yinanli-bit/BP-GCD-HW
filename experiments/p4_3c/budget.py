"""Incremental estimate around tagged b1_k1_budget_7020 TOTAL, per fixed matrix."""
from math import ceil

def lg(n):
    return (n-1).bit_length()

def estimate(s,ref,total):
    variant=s['variant']
    n=s['n']
    lanes=s['lanes']
    extra=lanes-4
    h=lg(s['edges'])
    bits=lanes*(lg(s['c2v_depth'])+lg(s['app_depth'])+lg(lanes)+1)
    bits+=lg(sum(len(l['order']) for l in s['layers']))+6
    bram_lookup=ceil(bits/72)*ceil(s['lookup_beats']/512)
    if variant=='Baseline':
        assert bits==int(ref['packet_bits']) and bram_lookup==int(ref['bram_edge_lookup'])
    assert s['app_depth']<=512 and s['c2v_depth']<=512
    # 39-bit APP -> one SDP RAMB36E1 per bank. 10-bit C2V -> RAMB18E1.
    d36=extra+bram_lookup-int(ref['bram_edge_lookup'])
    d18=extra
    db=d36+d18/2
    # Frozen per-lane formulas. The six-edge context, syndrome and marginal units stay.
    q,a,z=10,13,24
    cnu=extra*(10*q+8)
    comm=extra*(2*(4*a+z)+z+q+6)
    delta=extra*(8*a+q)
    route=extra*(2*h+4*a)
    rom=extra*2*14*4
    mux=2*39*(lanes*(1 if lanes==4 else 2)-4)
    lane_ff=extra*(8*q+2*(4*a+z)+z+q+15*(3*a+q)+3*a+18*(2*h+4)+6*a+28)
    # 4x4 APP read crossbar also selects the four physical handoff lanes.
    # Include one ROM, one mode-select bit and one alignment stage per control bit.
    entries=s['transfer']-2
    remap=variant not in ('Baseline','EdgeOnly')
    free=variant in ('Global','Tier2')
    selects=4*lg(lanes)*remap
    addr=lanes*(lg(s['app_depth'])+1)*free
    partial=variant=='Global'
    desc=selects+addr+5*partial
    descriptor_lut=ceil(entries/64)*desc+selects+addr
    gather=4*39*partial
    # PC/layer fence/valid allowance. Nonzero gaps use a 5-bit static table
    # with a down counter and enable. Tier1 has no inter-layer gap on these codes.
    gaps=variant!='Baseline' and any(l['gap_before'] for l in s['layers'])
    ctrl=32*(variant!='Baseline')+16*gaps
    ctrl_ff=24*(variant!='Baseline')+8*gaps
    dl=cnu+comm+delta+route+rom+mux+descriptor_lut+gather+ctrl
    df=lane_ff+2*desc+gather+ctrl_ff
    risk,lo,hi,path={
        'Baseline':('reference',0,0,'frozen APP route and syndrome fanout'),
        'EdgeOnly':('low',.5,1,'layer tags and valid'),
        'Tier1':('low',.5,1,'registered 4-way select and static syndrome wiring'),
        'Global':('medium',1,2,'per-bank reads and partial-word assembly'),
        'Tier2':('high',3,5,'39b bidirectional 6x6, 12 ROMs, full min-tree and 6-to-4 select')
    }[variant]
    lut=int(total['LUT6'])+dl
    return dict(packet_bits=bits,bram_edge_lookup=bram_lookup,rom_copies=2*lanes,
                delta_LUT6=dl,delta_FF=df,delta_BRAM36=db,delta_DSP48E1=0,
                LUT6=lut,LUT_pct=round(100*lut/53200,3),FF=int(total['FF'])+df,
                BRAM36_eq=float(total['BRAM36_eq'])+db,DSP48E1=int(total['DSP48E1']),
                routing_risk=risk,rtl_days_min=lo,rtl_days_max=hi,critical_path=path,
                delta_RAMB18E1=d18,delta_RAMB36E1=d36,
                delta_CNU_LUT=cnu,delta_commutation_LUT=comm,delta_APP_update_LUT=delta,
                delta_route_control_LUT=route,delta_ROM_LUT=rom,delta_crossbar_LUT=mux,
                delta_handoff_LUT=descriptor_lut+gather,delta_FSM_LUT=ctrl,
                delta_lane_FF=lane_ff,delta_handoff_FF=2*desc+gather,delta_FSM_FF=ctrl_ff,
                delta_MUXF7=extra*2*14*2+(2*39*6 if extra else 0),
                delta_MUXF8=extra*2*14,device='XC7Z020-2CLG400I',basis='analytical')

