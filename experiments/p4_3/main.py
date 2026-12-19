"""TASK-002: cold, ordered, fail closed."""
from infra import OUT,precheck,profiles
from paired import gate21
from frontend import gate22,setup
from quant import gate23
from ports_p4_3 import gate24
from budget_p4_3 import budget
from freeze import write_report


def run():
    if not __debug__:
        raise RuntimeError('Assertions are required')
    precheck()
    axes=profiles()
    floor,issues=gate21()
    if issues:
        raise RuntimeError(('Gate 2.1 BLOCKED',issues))
    winner,front=gate22(setup(axes))
    if winner[0]==0:
        raise RuntimeError('Gate 2.2 ROLLBACK Flooding-QNMS')
    quant=gate23(winner)
    if quant[1] is None:
        raise RuntimeError('Gate 2.3 FAIL')
    base,cycles=gate24(axes,winner,quant)
    modules=budget(base)
    write_report(floor,winner,front,quant,base,cycles,modules)
    print('Gate 2.4 PASS | U13 budget WARNING | supplemental U9 LER WARNING')


if __name__=='__main__':
    try:
        run()
    except Exception as error:
        (OUT/'P4_3_FREEZE_REPORT.md').write_text(
            f'# BLOCKED\n\n{error!r}\n\n见 p4_3.log。用 bash experiments/p4_3/run_p4_3.sh 复现。\n')
        raise
