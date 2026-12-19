#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0 LC_ALL=C.UTF-8
export TMPDIR="$PWD/build/p4_3d" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
unset PYTHONOPTIMIZE
source .venv/bin/activate
src=experiments/p4_3d
out=results/p4_3d
mkdir -p "$TMPDIR" "$out"
[[ "$(realpath "$TMPDIR")" == "$TMPDIR" && "$(realpath "$out")" == "$PWD/$out" ]]
exec 3>&1
exec > >(tee "$out/p4_3d.log" >&3) 2>&1
logger_pid=$!
finish() {
    local rc=$?
    echo "bash experiments/p4_3d/run_p4_3d.sh exit=$rc"
    exec 1>&3 2>&3
    wait "$logger_pid"
    sha256sum "$out/p4_3d.log"
    exit "$rc"
}
trap finish EXIT
trap 'echo "ERROR line=$LINENO exit=$? cmd=$BASH_COMMAND"' ERR
frozen=(experiments/p4_3 experiments/p4_3b experiments/p4_3c results/p4_3 results/p4_3b results/p4_3c)
check_base() {
    sha256sum --check --quiet reference.sha256 results.sha256
    echo "sha256sum --check --quiet reference.sha256 results.sha256 exit=0 [$1]"
    test "$(git rev-parse 'p4-3c-task002c-locked^{}')" = f61a92571f31496410d8503fc17413f776b39d58
    test "$(git rev-parse 'p4-3b-task002b-pass^{}')" = de9039bd64692d9b52ee883de29db76c04b057b5
    git diff --exit-code p4-3c-task002c-locked -- "${frozen[@]}"
    git diff --exit-code p4-3b-task002b-pass -- experiments/p4_3 experiments/p4_3b results/p4_3 results/p4_3b
    find "${frozen[@]}" experiments/gate_7020 results/gate_7020 reference.sha256 results.sha256 \
        requirements.lock -type f -print0 | sort -z | xargs -0 sha256sum > "$TMPDIR/$1.sha256"
    sha256sum "$TMPDIR/$1.sha256"
}
echo 'TASK-002D cold / Tier 1 + A1 / per-code build / XC7Z020-2CLG400I'
date -u
check_base before
.venv/bin/python -B -c 'import sys,numpy;print(sys.executable,sys.version,numpy.__version__);assert __debug__'
g++ -dumpfullversion
sha256sum "$src"/*.{cpp,py,sh}
bash "$src/compile.sh"
echo 'all online executables linked with 6 allocation/GE symbol guards'
.venv/bin/python -Bu "$src/closure.py"
.venv/bin/python -Bu "$src/check_outputs.py"
check_base after
cmp "$TMPDIR/before.sha256" "$TMPDIR/after.sha256"
echo 'frozen dirs including untracked regular files and input digests unchanged'
sha256sum "$out"/d[1-4]_* "$out/P4_3D_CLOSURE_REPORT.md"
date -u
