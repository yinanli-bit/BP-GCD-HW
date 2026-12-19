"""Read the published artifacts back independently. Fail on any stale pairing."""
import sys,json,subprocess
from dcommon import OUT,SRC,BUILD,ROOT,C,CODES,read,sha,axes,graph

def load(f):
    return json.loads((OUT/f).read_bytes())

def main():
    card=load('d4_task003_card.json')
    schedules=load('d1_a1_schedule.json')
    gold=load('d4_golden_traces.json')
    cert=load('d2_optimality_cert.json')
    evidence=load('d1_replay_checks.json')
    assert card['schedule_sha256']==sha(OUT/'d1_a1_schedule.json')==cert['schedule_sha256']
    assert card['golden_manifest_sha256']==sha(OUT/'d4_golden_traces.json')
    assert (card['QC_ENABLE'],card['DOA_REG'],card['K'],card['W'],card['single_code_per_bitstream'])==(0,1,1,8,True)
    assert len(evidence['faults_rejected'])==4
    base=json.loads((C/'c3_tier1_schedule.json').read_bytes())
    sweep=read(OUT/'d2_offset_sweep.csv')
    assert len(sweep)==21
    for code in CODES:
        s=schedules[code]
        f=card['codes'][code]
        assert f['trace_sha256']==gold['traces'][code]['sha256']==sha(BUILD/(code+'.integer_trace'))
        assert all(s[k]==base[code][k] for k in ('stream','APP_addr','APP_bank','C2V_addr','C2V_bank','layers'))
        assert s['edge_lookup_packet_bits']<=144 and f['bram_edge_lookup']==2
        edges,rows,cols=graph(axes(code))
        first=set()
        gaps=[]
        writes={}
        for pc,(t,row,beat) in enumerate(s['stream']):
            for mem in ('APP','C2V'):
                banks=[s[mem+'_bank'][e if mem=='C2V' else edges[e][1]] for e in beat]
                assert len(banks)==len(set(banks))
            for e in beat:
                i,j=edges[e]
                assert row==i and e in rows[i]
                assert ((s['first_touch_masks'][pc]>>s['C2V_bank'][e])&1)==int(j not in first)
                if j in first:
                    gaps.append(t+2-writes[j])
                first.add(j)
                writes[j]=t+17
        assert len(first)==s['n'] and min(gaps)==f['min_raw']>0
        proof=cert['codes'][code]
        assert proof['per_iter_LB']<=proof['per_iter_UB']==f['per_iter']
        assert proof['gap']==proof['per_iter_UB']-proof['per_iter_LB']
        assert proof['zero_based_last_write']+7==f['per_iter']
        numbers=[r for r in sweep if r['code']==code]
        assert [int(r['O']) for r in numbers]==list(range(16,23))
        for r in numbers:
            assert int(r['per_iter'])==int(r['lookup_beats'])+6+int(r['O'])+sum(json.loads(r['gap_before']))
            assert int(r['min_raw'])>=1 and all(int(r[t])==0 for t in ('conflicts','raw_hazards','war_hazards'))
        for o in (17,22):
            cli=json.loads(subprocess.check_output([sys.executable,'-B',SRC/'schedule_opt.py',
                           '--code',code,'--a1','--offset',str(o)],cwd=BUILD))
            if o==17: assert cli==s
            else: assert cli['per_iter']==int(numbers[-1]['per_iter'])
    rows=read(OUT/'d1_a1_ports_e2e.csv')
    assert len(rows)==6
    for r in rows:
        code,k=r['code'],int(r['K'])
        f=card['codes'][code]
        m=f if k==1 else f['K2']
        q=6*f['per_iter']+f['transfer']
        wait=max(f['handoff_beats']+3,m['II_gcd']-q)
        assert q+wait==m['II_e2e']==int(r['II_e2e'])
        assert q+m['L_gcd']==m['L_e2e_worst']==int(r['L_e2e_worst'])
        assert int(r['cooldown_cycles'])==wait-f['a1_deferral_cycles']
        for tag in ('p003','p010'):
            avg=float(r['avg_iter_'+tag])*f['per_iter']+float(r['trigger_rate_'+tag])*(m['L_gcd']+f['transfer'])
            assert abs(m['L_e2e_avg_'+tag]-avg)<1e-7
        assert all(int(r[x])==0 for x in ('conflicts','raw_hazards','war_hazards',
            'handoff_conflicts','soft_unit_conflicts','bit_exact_mismatch','allocations','ge'))
        seq=evidence['results'][code][str(k)]
        assert len(seq['sequences'])==18 and len(seq['backend_audits'])==7
        assert sum(x['triggers'] for x in seq['sequences'])==288
        assert all(x['winners_checked']==24 and x['PW_checked']==3072 for x in seq['backend_audits'].values())
    a4=read(OUT/'d3_a4_w16_mfe.csv')
    anchor,=[r for r in a4 if r['W']=='16' and r['seed']=='82031' and float(r['p'])==.1]
    qualifies=float(anchor['delta_pp'])<=-.3 and float(anchor['high_pp'])<0
    assert qualifies==any(r['seed']=='943817' for r in a4)
    assert len(a4)==(8 if qualifies else 4)
    for r in a4:
        assert int(r['N'])==10000 and int(r['list_depth'])==int(r['waves'])*18
        assert int(r['errors'])==sum(int(r[k]) for k in ('miss','hit_wrong','direct'))
    baseline=read(OUT/'d3_baselines_updated.csv')
    assert len(baseline)==42
    for r in baseline+a4:
        assert abs(float(r['delta_pp'])-100*(int(r['new'])-int(r['repair']))/int(r['N']))<1e-10
        if 'qOSD' in r['method']:
            for a in ('050','075'):
                assert (r['equivalent_'+a]=='True')==(max(float(r['p_lower_'+a]),float(r['p_upper_'+a]))<.05)
    for item in load('d3_samples.json')['samples']:
        for file in (item,item['K1'],item['K2']):
            assert sha(ROOT/file['path'])==file['sha256']
    cdf=read(OUT/'d3_latency_cdf.csv')
    assert len(cdf)==16
    for r in cdf:
        assert sum(json.loads(r['counts']))==int(r['N'])
        assert json.loads(r['cdf'])[-1]==1 and int(r['Max'])==int(r['deadline_cycles'])
    thresholds=read(OUT/'d3_sustainable.csv')
    points={(r['code'],float(r['p']),r['K']) for r in cdf}
    assert len(points)==16
    expected={(c,p,k,arrival,extra,target) for c,p,k in points
        for arrival in ('periodic','poisson') for extra in (False,True) for target in (.001,.0001)}
    observed={(r['code'],float(r['p']),r['K'],r['arrival'],int(r['deadline_slack'])>0,float(r['target']))
              for r in thresholds}
    assert observed==expected and len(thresholds)==len(expected)==128
    for r in thresholds:
        assert float(r['miss_rate'])<=float(r['target'])
        assert float(r['faster_miss_rate'])>float(r['target']) or r['faster_stable']=='False'
    print('self-check PASS: CLI, 21 offsets, 6 K rows, 108 sequences, A4 split, paired comparisons, samples and 128 thresholds')

if __name__=='__main__':
    main()
