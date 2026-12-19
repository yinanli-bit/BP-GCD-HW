#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONDONTWRITEBYTECODE=1 LC_ALL=C.UTF-8
unset PYTHONOPTIMIZE
source .venv/bin/activate
export TMPDIR="$PWD/build/p4_3"
out=results/p4_3
mkdir -p "$TMPDIR" "$out"
exec 3>&1
exec > >(tee "$out/p4_3.log" >&3) 2>&1
logger_pid=$!
finish() {
    local rc=$?
    echo "bash experiments/p4_3/run_p4_3.sh exit=$rc"
    exec 1>&3 2>&3
    wait "$logger_pid"
    sha256sum "$out/p4_3.log"
    exit "$rc"
}
trap finish EXIT
trap 'echo "ERROR line=$LINENO exit=$? cmd=$BASH_COMMAND"' ERR
echo 'TASK-002 Stream-7020-QLDPC B QC_ENABLE=0 | cold | explore=82031 verify=943817'
date -u
g++ --version | head -1
.venv/bin/python --version
sha256sum --check --quiet reference.sha256 results.sha256
echo 'sha256sum --check --quiet reference.sha256 results.sha256 exit=0 [root before]'
d="$TMPDIR/baseline"
mkdir -p "$d"/{results,experiments}
cp -rp architecture codes model verification reference CMakeLists.txt reference.sha256 "$d"/
cp -rp results/migration "$d/results/"
cp -p experiments/trial.cpp "$d/experiments/"
(
    cd "$d"
    echo "isolated baseline cwd=$PWD"
    echo 'bash verification/quick.sh'
    bash verification/quick.sh
    echo 'bash verification/quick.sh exit=0'
)
sha256sum experiments/p4_3/*.{cpp,hpp,sh,py} experiments/run.py
echo 'bash experiments/p4_3/compile.sh float fixed'
bash experiments/p4_3/compile.sh float fixed
echo 'compile exit=0'
sha256sum "$TMPDIR"/{float,fixed}_{192,320,448}
echo '.venv/bin/python -B -u experiments/p4_3/main.py'
.venv/bin/python -B -u experiments/p4_3/main.py
echo 'main exit=0'
sha256sum --check --quiet reference.sha256 results.sha256
echo 'sha256sum --check --quiet reference.sha256 results.sha256 exit=0 [root after]'
sha256sum "$out"/g*.csv "$out/g23_lock.json" "$out/P4_3_FREEZE_REPORT.md"
date -u
