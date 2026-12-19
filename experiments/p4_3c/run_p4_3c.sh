#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export GIT_OPTIONAL_LOCKS=0 PYTHONDONTWRITEBYTECODE=1 LC_ALL=C.UTF-8
unset PYTHONOPTIMIZE
source .venv/bin/activate
src=experiments/p4_3c
out=results/p4_3c
mkdir -p "$out"
[[ "$(realpath "$src")" == "$PWD/$src" && "$(realpath "$out")" == "$PWD/$out" ]]
P43C_WORK=$(mktemp -d "$PWD/$src/.work.XXXXXXXX")
export P43C_WORK TMPDIR="$P43C_WORK"
exec 3>&1
exec > >(tee "$out/p4_3c.log" >&3) 2>&1
logger_pid=$!
finish() {
    local rc=$?
    rm -rf -- "$P43C_WORK"
    echo "bash experiments/p4_3c/run_p4_3c.sh exit=$rc"
    exec 1>&3 2>&3
    wait "$logger_pid"
    sha256sum "$out/p4_3c.log"
    exit "$rc"
}
trap finish EXIT
trap 'echo "ERROR line=$LINENO exit=$? cmd=$BASH_COMMAND"' ERR
echo 'TASK-002C | cold | XC7Z020-2CLG400I | QC_ENABLE=0 | schedule/replay=82031 low-p profile=943817'
date -u
.venv/bin/python --version
g++ -dumpfullversion
tag=p4-3b-task002b-pass
frozen=(experiments/p4_3 experiments/p4_3b results/p4_3 results/p4_3b)
check_base() {
    sha256sum --check --quiet reference.sha256 results.sha256
    echo "sha256sum --check --quiet reference.sha256 results.sha256 exit=0 [$1]"
    test "$(git rev-parse "$tag^{commit}")" = de9039bd64692d9b52ee883de29db76c04b057b5
    git diff --exit-code "$tag" -- "${frozen[@]}"
    find "${frozen[@]}" -type f -print0 | sort -z | xargs -0 sha256sum > "$TMPDIR/$1"
    sha256sum "$TMPDIR/$1"
}
check_base before
sha256sum "$out/REBUTTAL_TASK_002C.md" "$src"/*.{cpp,py,sh}
bash "$src/compile.sh"
for exe in "$TMPDIR"/{frozen,timed}; do
    sha256sum "$exe"
    test "$(nm -g "$exe" | grep -Ec ' T __wrap_(malloc|calloc|realloc|_Znwm|_Znam|binary_matrix_systematize)$')" -eq 6
done
echo 'two binaries, each linked with six allocation/GE guards'
.venv/bin/python -B -u "$src/compare.py"
check_base after
cmp "$TMPDIR/before" "$TMPDIR/after"
echo 'p4_3 and p4_3b both unchanged including untracked regular files'
sha256sum "$out"/c[1-6]_* "$out/P4_3C_QBP_SPEEDUP_REPORT.md"

