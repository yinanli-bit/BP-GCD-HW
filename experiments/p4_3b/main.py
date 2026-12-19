"""TASK-002B. Never read cached computations to select parameters."""
import csv
from infra import ROOT,OUT,BUILD,read,jobs,digest,STATS
from matrices import profiles
from frontend import prepare
from ports_p4_3b import ports
from budget_p4_3b import budget
from trials import launch,evaluate,CTRL,ENRICH,U9
from refine_report import report


def crosscheck(ctrl):
    # Where B2 and B3 have the same prefix, compare both GCD decisions on every frame.
    checked=0
    for point in CTRL:
        if point[1] not in (3,5):
            continue
        for job in jobs([point]):
            low,control=[read(stage,job).splitlines() for stage in ('enrich','controls')]
            for j in range(1000):
                a,b=low[j].split(),control[j].split()
                assert a[0]==b[0] and a[5:13]==b[1:9]
                checked+=1
    assert checked==70000
    # Check tagged, equal-size points down to the per-stage integer counters.
    old=list(csv.DictReader((ROOT/'results/p4_3/g23_full_quant.csv').open()))
    same=0
    for r in ctrl:
        if not r['method'].startswith('B128-') or r['p']==.03:
            continue
        d=next(d for d in old if d['code']==r['code'] and int(d['seed'])==r['seed']
               and float(d['p'])==r['p'] and int(d['N'])==r['N']
               and d['locked_front']=='1' and d['rho']==r['method'][5:])
        for field in ('direct','miss','hit_wrong','errors','trigger','avg_iter',*STATS):
            assert float(d[field])==r[field],(field,d[field],r[field])
        same+=1
    assert same==8
    print('B3 shared-front mismatch=0 / prefix frames',checked,'/ tagged rows',same)


def main():
    if not __debug__:
        raise RuntimeError('Python assertions must be enabled')
    print('B1 K=1/2/4 and exact ROM replacement')
    axes=profiles()
    prepare(axes)
    schedules=ports(axes)
    totals,alt=budget(schedules)
    print('B1 PASS')
    print('B2 fixed frame counts, no early stopping. Decision uses paired 95% intervals at each point.')
    print('Adopt u9 only for significant improvement in trigger-only mismatch or full-frame LER.')
    data=[]
    for stage,points in [('enrich',ENRICH),('verify',U9),('controls',CTRL)]:
        launch(stage,points)
        data.append(evaluate(stage,points))
        if stage=='verify':
            for r in data[0]+data[1]:
                if r['method']=='u8.4':
                    assert r['low_pp_vs_u16']<=0<=r['high_pp_vs_u16']
                if r['method']=='u9.4':
                    assert r['mismatch_high_pp_vs_u8']>=0 and r['high_pp_vs_u8']>=0
            print('B2 PASS retain u8.4, unchanged integer frontend')
    crosscheck(data[2])
    print('B3 PASS 100000 frames, 6 methods BP triggered / iterations_used / direct mismatch=0')
    report(schedules,totals,alt,*data)
    print('B4 PASS | XC7Z020-2CLG400I | K=1 | U13 BRAM WARNING')


if __name__=='__main__':
    try:
        main()
    except Exception as e:
        (OUT/'P4_3B_REFINE_REPORT.md').write_text(
            f'# TASK-002B BLOCKED\n\n{e!r}\n\n查看 p4_3b.log，复现命令为 bash experiments/p4_3b/run_p4_3b.sh。\n')
        raise
