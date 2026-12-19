"""Single machine-readable handoff for the next task. W16 is never a default."""
from dcommon import TAG_B,TAG_C,CODES,OUT,sha,frozen,dump
import json

def card(rows,chosen):
    schedule='d1_a1_schedule.json'
    golden='d4_golden_traces.json'
    gold=json.loads((OUT/golden).read_text())
    header=dict(schema='TASK-002D-1',supersedes='results/p4_3b/b4_task003_card.json',
        device='XC7Z020-2CLG400I',single_code_per_bitstream=True,QC_ENABLE=0,
        schedule_tag=TAG_C,golden_tag=TAG_B,schedule_file=schedule,
        schedule_sha256=sha(OUT/schedule),golden_manifest=golden,golden_manifest_sha256=sha(OUT/golden),
        DOA_REG=1,read_latency=2,bank_mode='1R1W distinct addresses',
        qbp='Layered-Check-Color-XZ_6_8_6',tier=1,a1=True,first_touch=True,init=0,
        O=17,pad=2,Tmax=6,alpha_eighths=6,gamma_eighths=8,lanes=4,app_banks=4,c2v_banks=4,
        channel_bits=10,c2v_bits=10,lambda_bits=10,app_bits=13,v2c_bits=13,frac=5,
        swt_bits=13,rho='u8.4',soft_rom=[256,14],soft_rom_ports=8,
        channel='frame-constant code-capacity prior',rounding='nearest ties to even',
        saturation='signed symmetric, unsigned rho clamped at 255',marginal_shared=True,
        handoff_bits=192,qubits_per_beat=4,transfer_if_matched=0,first_round_c2v=0,
        first_touch_mask='bit b routes CH to C2V lane b only during iteration 1; disable corresponding APP read',
        fifo='cycle 0 = GCD admission; word j writes j-I+3 and reads j; Z result j+5',
        acceptance='matched: no hold; triggered: hold max(I+3, II_gcd-L_qbp_worst) after GCD admission',
        outputs='separate tagged ready sinks; no reorder or external wait',
        cooldown_definition='additional cycles after simultaneous Z and credit hold, max(0,II_gcd-L_qbp_worst-I-3)',
        L_definition='acceptance to result; excludes ingress waiting and post-trigger hold',
        K=1,K_control=2,P=8,S=8,j_fold=4,scan_per_cycle=1,parallel_axes=2,
        stored_bases_per_axis=16,selected_bases_per_axis=8,W=8,candidates=128,
        anchor_key=['loss','t','g'],PW='popcount(X OR Z), lowest index',
        budget_units='analytical only, no synthesis',codes={})
    for code in CODES:
        p=chosen[code]
        def instance(k):
            row,=[r for r in rows if r['code']==code and r['K']==k]
            _,b=frozen(code,k)
            lane={key:row[key] for key in ('K','L_gcd','II_gcd','L_e2e_best','L_e2e_worst',
                'L_e2e_avg_p003','L_e2e_avg_p010','II_e2e','cooldown_cycles',
                'credit_hold_cycles','post_trigger_hold')}
            lane.update({key:int(b[key]) for key in ('front','B','D','J','E','T','W','anchor_cycles',
                    'slots','pre','pw','list_depth','delay_depth','delay_width','groups_x','groups_z')})
            lane.update(W_cycles=lane.pop('W'),waves=8//k,analytical_budget={key:row[key] for key in
                ('LUT6','FF','BRAM36_eq','DSP48E1','delta_LUT6','delta_FF','delta_BRAM36','delta_DSP48E1')})
            assert (lane['front']+(lane['waves']-1)*lane['T']+
                    sum(lane[x] for x in ('B','D','J','E','W_cycles'))==lane['L_gcd'])
            assert lane['waves']*lane['T']==lane['II_gcd']
            return lane
        primary=instance(1)
        _,b=frozen(code,1)
        fixed={key:p[key] for key in ('O','pad','min_raw','min_war','init','per_iter',
            'transfer','a1_deferral_cycles','edge_lookup_packet_bits','app_depth','c2v_depth',
            'lookup_beats','bank_stalls','layer_drains','syndrome','first_touch_count')}
        fixed.update({key:int(b[key]) for key in ('n','m_x','m_z','r_x','r_z','f_x','f_z','U_x','U_z','edges')})
        fixed.update(profile=b['plan'],handoff_beats=len(p['handoff']),bram_edge_lookup=2,
            L_qbp_worst=6*p['per_iter']+p['transfer'],cooldown_K1=primary['cooldown_cycles'],
            trace_sha256=gold['traces'][code]['sha256'],K2=instance(2))
        assert fixed['O']==header['O'] and fixed['pad']==2 and fixed['init']==0
        header['codes'][code]=dict(**fixed,**primary)
    dump('d4_task003_card.json',header)
    return header

