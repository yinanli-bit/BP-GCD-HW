#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export GIT_OPTIONAL_LOCKS=0 PYTHONDONTWRITEBYTECODE=1 TMPDIR="$PWD/build/p4_3d"
unset PYTHONOPTIMIZE
source .venv/bin/activate
sha256sum --check --quiet reference.sha256 results.sha256
test "$(git rev-parse 'p4-3b-task002b-pass^{}')" = de9039bd64692d9b52ee883de29db76c04b057b5
mkdir -p results/p4_3d build/p4_3d
bash experiments/p4_3d/compile.sh golden
python -Bu experiments/p4_3d/golden.py
