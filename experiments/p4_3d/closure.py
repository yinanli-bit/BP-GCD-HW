"""Cold pipeline. Write the closure card only after the mandatory checks pass."""

from study_002d import a4,controls
from golden import rebuild
from schedule_opt import sweep
from certificate import certify
from frame_ports import execute_all
from arrivals import collect,analyze
from relay_check import survey
from freeze import card

def main():
    if not __debug__:
        raise RuntimeError('assertions required')
    survey()
    a4()   # Gate W16 before running any independent workloads.
    rebuild()
    programs=sweep()
    certify(programs)
    rows=execute_all(programs)
    controls()
    analyze(collect(),rows)
    card(rows,programs)
    from closure_report import render
    render()

if __name__=='__main__':
    main()
