#!/bin/bash
# Optional only. Read git objects, use a private source/build tree under build/.
set -eu -o pipefail
old=${1:-$HOME/BP_LCGCD_CProject}
rev=fdf0e470e0c68ccf559b60848b7269516f003d88
o=$PWD/build/p3
d=results/bp_gcd_hw_phase3/general-v1
mkdir -p "$o/third_party/ldpc"
git -C "$old" archive "$rev" .gitignore CMakeLists.txt include src tests tools docs/hw_p3_generalized "$d" | tar -x -C "$o"
git -C "$old/third_party/ldpc" archive d3429964cd4ffe1abfc041c6ec8b8425cb174f40 | tar -x -C "$o/third_party/ldpc"
(
 cd "$o"
 sha256sum --check --quiet "$d/evidence/source.sha256"
 cmake -S . -B out -DCMAKE_BUILD_TYPE=Release -DQUANTIZATION_MODE=OFF
 cmake --build out -j4 --target multi_sim_192 multi_sim_320 multi_sim_448
 python3 tools/hw_p3/matrices.py out
)
diff <(grep -v '"gross"' "$o/$d/holdout.jsonl") results/migration/holdout.jsonl
bash verification/trace_old.sh
python3 verification/replay_old.py
python3 verification/regression.py --full --old
