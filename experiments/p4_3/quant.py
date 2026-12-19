"""Predeclare Stage A search; no reselection based on the Stage B outcome."""
import json
from infra import BUILD,OUT,A,B,EXPLORE,VERIFY,grid,cold,save,digest
from frontend import PLANS,label
from paired import collect,cli

UNIFORM=[(9,4,0,0),(10,4,0,0),(10,5,0,0)]
GUARD=[(10,5,3,0),(12,6,3,0),(14,5,3,0),(15,6,3,0),(17,7,3,0)]
SPLIT=[(10,5,3,3),(11,5,3,3),(11,6,3,3),(12,6,3,3),(12,7,3,3),(13,7,3,3),(14,7,3,3)]
WIDTHS=UNIFORM+GUARD+SPLIT
RHO=['u8.4','u9.4','u12.7']
EXTRA=grid({'u9':[(10,5)],'u15':[(10,5)]},EXPLORE)


def spec(c,stage):
    return BUILD/(c+'.'+stage+'.spec')


def execute(stage,points,winner,choices,run=True):
    assert all(p[-1]==(VERIFY if stage=='g23B' else EXPLORE) for p in points)
    if stage=='g23B':
        assert len(choices)==1
    for c in sorted({p[0] for p in points}):
        first=(BUILD/(c+'.orders')).read_text().splitlines()[PLANS.index(winner)]
        spec(c,stage).write_text(first+'\n'+''.join(f'{b} {f} {g} {v}\n' for b,f,g,v in choices))
    if run:
        cold(stage,points,lambda job:cli(job,'fixed',[spec(job[0],stage),-1]))
    formats=[(b,f,g,v,r) for b,f,g,v in choices for r in RHO]
    names=['FP64']+[f's{b}.{f}+{g}.{v}-{r}' for b,f,g,v,r in formats]
    rows=collect(stage,points,names)
    for i,d in enumerate(rows):
        j=i%len(names)
        b,f,g,v,r=(0,0,0,0,'FP64') if not j else formats[j-1]
        base=rows[i-j]
        n=d['N']
        small=base['trigger']*10<n
        td=d['trigger']-base['trigger']
        ok=200*td<=n if small else 50*td<=base['trigger']
        quality=(2000*(d['errors']-base['errors'])<=3*n and d['low_pp']<=0)
        d.update(stage=stage[-1],schedule=label(winner),bits=b,frac=f,app_guard=g,v_guard=v,rho=r,
                 trigger_gate='abs_pp' if small else 'relative',trigger_ok=int(ok),
                 ler_ok=int(quality),passed=int(ok and quality),
                 bram36_extra_K2=4 if r=='u12.7' else 0)
        for l in ['CH','APP','V2C','LAMBDA','C2V','SWT','REL']:
            prefix='Q_'+l+'_'
            for key in ['sat','zero','to_zero']:
                count=d[prefix+key]
                den=d[prefix+'count']
                assert 0<=count<=den
                d[prefix+key+'_rate']=count/den if den else ''
        assert d['Q_REL_count']*2==d['Q_SWT_count']
    for b,f,g,v,r in formats:
        ds=matching(rows,(b,f,g,v),r)
        print(stage,b,f,g,v,r,'worst trigger load',round(max(map(load,ds)),4),
              'worst LER delta pp',round(max(d['delta_pp'] for d in ds),5),
              'gate violations',[(d['code'],d['p'],d['trigger_ok'],d['ler_ok']) for d in ds if not d['passed']])
    return rows


def load(d):
    return d['trigger_delta_pp']/.5 if d['trigger_gate']=='abs_pp' else d['trigger_change']/.02


def matching(rows,config,rho):
    return [d for d in rows if (d['bits'],d['frac'],d['app_guard'],d['v_guard'])==config and d['rho']==rho]


def freeze(winner,rows):
    assert {d['seed'] for d in rows}=={EXPLORE}
    def rank(cfg):
        ds=matching(rows,cfg,RHO[0])
        # Reserve half of each trigger and point-loss allowance if possible.
        worst=max(max(load(d),d['delta_pp']/.15) for d in ds)
        return (sum(1-d['passed'] for d in ds),max(0,worst-.5),cfg[0],
                max((d['repair']+d['new'])/d['N'] for d in ds),-cfg[1])
    config=min(WIDTHS,key=rank)
    data=json.dumps(dict(plan=winner,qbp=config,rho=RHO[0],backups=RHO[1:],
                         seed=EXPLORE,QC_ENABLE=0),sort_keys=True)+'\n'
    (OUT/'g23_lock.json').write_text(data)
    print('A lock before B',data.strip(),'SHA256',digest(data.encode()),flush=True)
    return config


def gate23(winner,run=True):
    a=execute('g23A',A,winner,WIDTHS,run)
    cfg=freeze(winner,a)
    b=execute('g23B',B,winner,[cfg],run)
    for d in a+b:
        d['locked_front']=int((d['bits'],d['frac'],d['app_guard'],d['v_guard'])==cfg)
    save('g23_full_quant.csv',a+b)
    passed=[r for r in RHO if all(d['passed'] for d in matching(b,cfg,r))]
    final=passed[0] if passed else None
    print('Gate 2.3',cfg,final,'PASS' if final==RHO[0] else 'ROLLBACK' if final else 'FAIL')
    if final:
        extra=execute('g24X',EXTRA,winner,[cfg],run)
        save('g24_supplement.csv',extra)
    else:
        extra=[]
    return cfg,final,a,b,extra
