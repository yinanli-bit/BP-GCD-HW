"""Single frozen gate decision, independent of report formatting."""
from inputs import profiles
from measure import measure
from ports_7020 import sweep
from budget import choose_rho,soft_gate,budget
from gate_report import write_report


def main():
    if not __debug__:
        raise RuntimeError('gate requires Python assertions')
    axes=profiles()
    wp3,wp4=measure(axes)
    choice,good=choose_rho(wp3)
    print('WP3',choice,good)
    frac={'u8.4':4,'u8.3':3,'u12.7':7,'FP64':7}[choice]
    wp1,wp2=sweep(axes,frac)
    base=[d for d in wp1 if d['K']==2]
    assert len(base)==6
    soft=soft_gate(wp4,base)
    wp5=budget(base,soft)
    assert all(row['slack_2T']>0 for row in wp1+wp2)
    assert all(row['adversarial_pass']==8 for row in wp2)
    # Fold=1 can separate writes and reads completely. WP1 explicitly stresses 1R+1W.
    assert all(row['list_simultaneous']>0 for row in wp1)
    assert all(row['list_read_peak']==row['list_write_peak']==1 for row in wp1+wp2)
    assert all(row['rank_mismatch']==0 for row in wp3)
    assert all(row['remapped_ranks']>0 for row in wp1 if row['K']==4)
    write_report(wp1,wp2,wp3,wp4,wp5,choice,good,soft)
    print('Gate evidence complete. Route', 'C' if soft['ok'] else 'B (automatic ROLLBACK)')


if __name__=='__main__':
    main()
