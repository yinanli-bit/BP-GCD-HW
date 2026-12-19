#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0 LC_ALL=C.UTF-8
unset PYTHONOPTIMIZE
source .venv/bin/activate
export TMPDIR="$PWD/build/p4_3b"
out=results/p4_3b
src=experiments/p4_3b
mkdir -p "$TMPDIR" "$out"
exec 3>&1
exec > >(tee "$out/p4_3b.log" >&3) 2>&1
logger_pid=$!
finish() {
  local rc=$?
  echo "bash experiments/p4_3b/run_p4_3b.sh exit=$rc"
  exec 1>&3 2>&3
  wait "$logger_pid"
  sha256sum "$out/p4_3b.log"
  exit "$rc"
}
trap finish EXIT
trap 'echo "ERROR line=$LINENO exit=$? cmd=$BASH_COMMAND"' ERR
echo 'TASK-002B cold | XC7Z020-2CLG400I | QC_ENABLE=0 | explore=82031 verify=943817'
date -u
.venv/bin/python --version
g++ --version | head -1
sha256sum --check --quiet reference.sha256 results.sha256
echo 'sha256sum --check --quiet reference.sha256 results.sha256 exit=0 [before]'
frozen_hashes() {
  find experiments/p4_3 results/p4_3 -type f -print0 | sort -z | xargs -0 sha256sum
}
tag=p4-3-task002-pass
git rev-parse "$tag^{}"
git diff --exit-code "$tag" -- experiments/p4_3 results/p4_3
frozen_hashes > "$TMPDIR/p43.before"
sha256sum "$TMPDIR/p43.before"
sha256sum "$src"/*.{cpp,hpp,sh,py} experiments/run.py
old=../BP_LCGCD_CProject
sha256sum "$old"/build/p3/libbplcgcd_{osd,quantum,search,gf2}.a \
    "$old"/src/decoders/quantum_osd.cpp "$old"/include/bplcgcd/quantum_{osd,lcosd}.h
bash experiments/p4_3b/compile.sh
for exe in "$TMPDIR"/{equiv,tagged_192,fixed_192,fixed_320,fixed_448,campaign,comparator}; do
    sha256sum "$exe"
    test "$(nm -g "$exe" | grep -Ec ' T __wrap_(malloc|calloc|realloc|_Znwm|_Znam|binary_matrix_systematize)$')" -eq 6
done
echo 'all 7 harnesses linked with six allocation/GE guards'
echo '.venv/bin/python -B -u experiments/p4_3b/main.py'
.venv/bin/python -B -u experiments/p4_3b/main.py
echo 'main exit=0'
sha256sum --check --quiet reference.sha256 results.sha256
echo 'sha256sum --check --quiet reference.sha256 results.sha256 exit=0 [after]'
git diff --exit-code "$tag" -- experiments/p4_3 results/p4_3
frozen_hashes > "$TMPDIR/p43.after"
cmp "$TMPDIR/p43.before" "$TMPDIR/p43.after"
sha256sum "$TMPDIR/p43.after"
echo 'experiments/p4_3/ results/p4_3/ unchanged PASS'
sha256sum "$out"/b*.csv "$out"/b*.json "$out/P4_3B_REFINE_REPORT.md"
date -u
