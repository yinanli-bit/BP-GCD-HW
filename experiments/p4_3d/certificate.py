"""Exact per-row bank-cost bound, plus a feasible sequence at the same cost."""
import subprocess, time, hashlib
from collections import Counter
from dcommon import CODES,BUILD,SRC,OUT,graph,axes,dump,sha
from schedule_opt import check

def certify(chosen):
    cert=dict(assumptions=['4 lanes, one row at a time','1R+1W per bank, distinct addresses',
        'permutation within each consecutive four-site word','frozen color sets, fixed O=17',
        'last write precedes six syndrome clocks, no overlap with next iteration'],
        indexing='0-based: B issues end no earlier than B-1, last write >= B-1+O, syndrome starts >= B+O, duration >= B+O+syn.',
        solver='offline exact finite-frontier branch and bound with dominance',
        solver_sha256=sha(SRC/'surface_bound.cpp'),schedule_sha256=sha(OUT/'d1_a1_schedule.json'),
        recurrence='Enumerate 24 permutations per word (first identity by symmetry). Charge max multiplicity - 1 when a row closes. Discard costs > feasible UB. For equal last span words up to global bank permutation keep only the cheapest prefix. Future rows cannot touch older words. Final partial word has unused dummy sites.',
        relaxation='Unrestricted per-row multiplicity and no C2V, order or RAW costs in LB. Verified full program provides UB.',
        limit_seconds_per_code=300,codes={})
    for code in CODES:
        s=chosen[code]
        check(s)
        edges,rows,_=graph(axes(code))
        assert s['offset']==17 and s['syndrome']==6
        first=s['base_beats']
        info=dict(frozen_stalls=s['bank_stalls'],zero_based_last_lookup=s['stream'][-1][0],
                  zero_based_last_write=s['stream'][-1][0]+17,syndrome_start=s['per_iter']-6,
                  timeout=False,base_beats=first)
        lb=0
        if code=='gross':
            assert len(rows)==144 and all(len(r)==6 for r in rows)
            assert first==288 and s['per_iter']==311
            info.update(method='144 * ceil(6/4) = 288. Issue 287 writes 304. Syndromes 305..310.')
        else:
            deadline=time.monotonic()+300
            positions=[[edges[e][1] for e in r] for r in rows]
            assert all(len(r)<=4 and sorted(r)==r for r in positions)
            src=f"{s['n']} {len(rows)} {s['bank_stalls']} 4\n"+''.join(
                str(len(r))+' '+' '.join(map(str,r))+'\n' for r in positions)
            path=BUILD/(code+'.frontier')
            path.write_text(src)
            try:
                raw=subprocess.check_output([BUILD/'surface_bound'],input=src.encode(),
                    timeout=max(.1,deadline-time.monotonic()-10))
                lines=raw.splitlines()
                banks=list(map(int,lines[-1].split()))
                span,expanded,pruned,lb=map(int,lines[-2].split())
                assert span==max(max(r)//4-min(r)//4 for r in positions)
                assert all(len(set(banks[j:j+4]))==len(banks[j:j+4]) for j in range(0,len(banks),4))
                stalls=sum(max(Counter(banks[j] for j in r).values())-1 for r in positions)
                assert stalls==lb and len(banks)==s['n']
                states=[list(map(int,l.split())) for l in lines[:-2]]
                assert len(states)==(s['n']+3)//4 and states[-1][1]==lb
                info.update(frontier_words=span,branches=expanded,pruned=pruned,
                            input_sha256=sha(path),result_sha256=hashlib.sha256(raw).hexdigest(),
                            witness_bank=banks,frontier_states_and_prefix_LB=states,
                            command=f'build/p4_3d/surface_bound < build/p4_3d/{path.name}')
            except subprocess.TimeoutExpired:
                info['timeout']=True
                lb=0
        lower=first+lb+17+6
        info.update(stalls_LB=lb,stalls_UB=s['bank_stalls'],per_iter_LB=lower,
                    per_iter_UB=s['per_iter'],gap=s['per_iter']-lower,
                    optimum_proved=s['per_iter']==lower)
        assert info['gap']>=0
        cert['codes'][code]=info
        print(code,'O=17 optimality [LB,UB]',lower,s['per_iter'],'stalls',lb,s['bank_stalls'],
              'timeout',info['timeout'])
    dump('d2_optimality_cert.json',cert)
    return cert

