#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
export LC_ALL=C.UTF-8
export TMPDIR="$PWD/build/gate_7020"
out=results/gate_7020
mkdir -p "$TMPDIR" "$out"
# The stock regression writes build/bin, matrices and events. Its entire working
# tree lives below the permitted build directory. No links into the source tree.
exec > >(tee "$out/gate.log") 2>&1
trap 'rc=$?; echo "bash experiments/gate_7020/run_gate.sh exit=$rc"' EXIT
trap 'echo "ERROR line=$LINENO command=$BASH_COMMAND exit=$?"' ERR
echo "TASK-001 gate | seed=82031 | cold experiment shards"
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
sha256sum experiments/gate_7020/*.{cpp,sh,py}
echo 'bash experiments/gate_7020/compile.sh'
bash experiments/gate_7020/compile.sh
echo 'compile exit=0'
echo '.venv/bin/python -B -u experiments/gate_7020/main.py'
.venv/bin/python -B -u experiments/gate_7020/main.py
echo 'main exit=0'
sha256sum --check --quiet reference.sha256 results.sha256
echo 'sha256sum --check --quiet reference.sha256 results.sha256 exit=0 [root after]'
sha256sum "$out"/wp*.csv "$out/GATE_7020_REPORT.md"
date -u
