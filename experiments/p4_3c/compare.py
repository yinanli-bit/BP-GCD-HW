"""Cold reconstruction of the paired comparisons. No historical cache writes."""
import csv
import json
import hashlib
from planner import CODES,VARIANTS,OUT,FROZEN,matrices,make
from verify import execute,trace,profile,ports,handoff,negative_controls,payloads
from budget import estimate

def csv_rows(filename):
    with (FROZEN/filename).open() as f:
        return list(csv.DictReader(f))

def dump_table(filename,rows):
    with (OUT/filename).open('w',newline='') as f:
        table=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        table.writeheader()
        table.writerows(rows)

def dump_json(filename,data,compact=False):
    args={'separators':(',',':')} if compact else {'indent':2}
    (OUT/filename).write_text(json.dumps(data,ensure_ascii=False,**args)+'\n')

def workload():
    row,=[r for r in csv_rows('b2_rho_enriched.csv') if r['method']=='u8.4'
          and float(r['p'])==.03 and r['seed']=='943817' and r['code']=='gross']
    assert (int(row['trigger']),int(row['N']),float(row['avg_iter']))==(432,1000000,1.255327)
    low={'gross':dict(code='gross',seed=943817,p=.03,N=1000000,trigger=432,
                      trigger_rate=float(row['trigger_rate']),avg_iter=round(float(row['avg_iter']),5),csv_avg_iter=float(row['avg_iter']))}
    assert low['gross']['trigger_rate']==.000432
    for code in ('r9','r13'):
        low[code]=profile(code)
    for item in low.values():
        print('low p',*[item[k] for k in ('code','seed','N','trigger','avg_iter','trigger_rate')])
    return low

def combine(s,k,ref,low,check,delta):
    assert int(ref['K'])==k and ref['code']==s['code']
    assert (ref['QC_ENABLE'],ref['DOA_REG'],ref['read_delay'],ref['Tmax'],ref['rho_bits'])==('0','1','2','6','8')
    assert int(ref['n'])==s['n'] and int(ref['edges'])==s['edges']
    assert float(ref['avg_p'])==.10 and int(ref['L'])==int(ref['L_gcd'])
    l,ii=int(ref['L_gcd']),int(ref['II_gcd'])
    sched=handoff(s,check['x_valid'],ii)
    init=s['init']
    per=s['per_iter']
    fixed=init+s['transfer']
    q=fixed+6*per
    assert q==check['exit_checks'][-1]['last_return']+1
    assert per==s['lookup_beats']+s['layer_drains']+s['syndrome']
    assert per==s['base_beats']+s['bank_stalls']+s['layer_drains']+s['syndrome']
    def avg(it,tr):
        return round(fixed+it*per+tr*l,8)
    hi_iter,hi_rate=float(ref['avg_iter']),float(ref['trigger_rate'])
    util=s['edges']/(s['lanes']*s['lookup_beats'])
    row=dict(code=s['code'],variant=s['variant'],K=k,lanes=s['lanes'],n=s['n'],edges=s['edges'],
             init=init,per_iter=per,base_beats=s['base_beats'],bank_stalls=s['bank_stalls'],
             layer_drains=s['layer_drains'],syndrome=s['syndrome'],lookup_beats=s['lookup_beats'],
             pad=s['pad'],offset=s['offset'],transfer=s['transfer'],L_qbp_worst=q,
             L_gcd=l,L_e2e_best=fixed+per,L_e2e_worst=q+l,
             L_e2e_avg_p003=avg(low['avg_iter'],low['trigger_rate']),
             L_e2e_avg_p010=avg(hi_iter,hi_rate),
             II_gcd=ii,II_e2e=sched['II_e2e'],bottleneck='GCD' if q<ii else 'QBP',
             lane_utilization=round(util,9),lane_idle=round(1-util,9),
             seed_p003=low['seed'],N_p003=low['N'],avg_iter_p003=low['avg_iter'],
             trigger_rate_p003=low['trigger_rate'],seed_p010=int(ref['avg_seed']),N_p010=int(ref['avg_N']),
             avg_iter_p010=hi_iter,trigger_rate_p010=hi_rate,
             gain_qbp_pct=round(100*(1-q/int(ref['L_qbp_worst'])),5),
             gain_II_pct=round(100*(1-sched['II_e2e']/int(ref['II_e2e'])),5),
             DOA_REG=1,read_delay=2,QC_ENABLE=0,Tmax=6,trace_seed=82031,
             min_read_after_write=check['exit_checks'][-1]['min_read_after_write'])
    row.update(sched)
    row.update({key:val for key,val in check.items() if isinstance(val,int)})
    row.update(delta)
    if s['variant']=='Baseline':
        for key in ('init','per_iter','transfer','bank_stalls','layer_drains','syndrome','lookup_beats',
                    'L_qbp_worst','L_e2e_best','L_e2e_worst','II_e2e'):
            assert row[key]==int(ref.get(key,ref.get('L_qbp_'+key))),key
        assert abs(row['L_e2e_avg_p010']-float(ref['L_e2e_avg']))<1e-7
        assert row['BRAM36_eq']==float(ref['bram_total'])
    return row

def run():
    assert __debug__,'assertions required'
    memo=hashlib.sha256((OUT/'REBUTTAL_TASK_002C.md').read_bytes()).hexdigest()
    print('Phase 1 memo SHA-256',memo)
    assert memo=='818f0e2a59812f313bfaa319f08e983698c96264066a7d32513594fc0f339954'
    refs={(r['code'],int(r['K'])):r for r in csv_rows('b1_k1_ports_e2e.csv')}
    totals={(r['code'],int(r['K'])):r for r in csv_rows('b1_k1_budget_7020.csv') if r['module']=='TOTAL'}
    programs={}
    axes={}
    for code in CODES:
        axes[code]=matrices(code)
        for variant in VARIANTS:
            s=programs[code,variant]=make(code,axes[code],variant)
            print(code,variant,'beats/stalls/drains/syn/per',*[s[k] for k in
                ('base_beats','bank_stalls','layer_drains','syndrome','per_iter')],
                'gaps',[l['gap_before'] for l in s['layers']])
    controls=negative_controls(programs['gross','Tier2'],axes['gross'])
    print('negative controls',controls)
    low=workload()   # Only after layouts are fixed. No workload feedback to planner.
    main=[]
    ablation=[]
    budgets=[]
    proofs=[]
    for code in CODES:
        gold=execute(code,'0')
        for variant in VARIANTS:
            s=programs[code,variant]
            check=ports(s,axes[code])
            check.update(trace(s,gold))
            check['fifo_values_checked']=payloads(gold,s,check['x_valid'])
            proofs.append(dict(code=code,variant=variant,**check))
            for k in (1,2):
                ref=refs[code,k]
                delta=estimate(s,ref,totals[code,k])
                r=combine(s,k,ref,low[code],check,delta)
                if variant in ('EdgeOnly','Global'):
                    ablation.append(r)
                else:
                    main.append(r)
                    budgets.append(dict(code=code,variant=variant,K=k,**delta))
    assert len(main)==len(budgets)==18 and len(ablation)==12
    for var,filename in [('Tier1','c3_tier1_schedule.json'),('Tier2','c4_tier2_schedule.json')]:
        dump_json(filename,{c:programs[c,var] for c in CODES},True)
    dump_table('c1_qbp_speedup_compare.csv',main)
    dump_table('c2_budget_delta_7020.csv',budgets)
    dump_table('c5_ablation.csv',ablation)
    dump_json('c6_evidence.json',dict(memo_sha256=memo,negative_controls=controls,
              profile_fields=['count','sat','zero','to_zero'],low=low,replay=proofs))
    for r in main:
        print(*(r[k] for k in ('code','variant','K','L_qbp_worst','L_e2e_worst',
              'L_e2e_avg_p003','L_e2e_avg_p010','II_e2e','delta_LUT6','delta_FF','delta_BRAM36')))
    from report_002c import render
    render(main,ablation,low,programs)

if __name__=='__main__':
    run()

