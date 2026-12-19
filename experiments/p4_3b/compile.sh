#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
b=build/p4_3b
mkdir -p "$b"
export TMPDIR="$PWD/$b"
src=experiments/p4_3b
lib=$b/lib
old=../BP_LCGCD_CProject
cmake -S . -B "$lib" -DCMAKE_BUILD_TYPE=Release
cmake --build "$lib" -j4 --target p3_192 p3_320 p3_448
build_decoder() {
  local file=$1 width=$2 target=$3
  shift 3
  g++ -O3 -ffp-contract=off -std=c++17 -Wall -Wextra -Werror -DBPLCGCD_CSS_WIDTH="$width" \
     -I reference/include -I reference -I experiments/p4_3 "$file" "$lib/libp3_$width.a" "$@" "$lib/libfront.a" \
     -Wl,--wrap=binary_matrix_systematize,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=_Znwm,--wrap=_Znam \
     -o "$b/$target"
}
build_decoder "$src/equiv.cpp" 192 equiv
build_decoder experiments/p4_3/fixed.cpp 192 tagged_192
for bits in 192 320 448; do
  build_decoder "$src/trace.cpp" "$bits" "fixed_$bits"
done
build_decoder "$src/campaign.cpp" 192 campaign
build_decoder "$src/campaign.cpp" 192 comparator -DOFFLINE_CONTROLS \
    -isystem "$old/include/bplcgcd" -isystem "$old/include" -isystem "$old/third_party/ldpc/src_cpp" \
    -isystem "$old/src/decoders" -Wl,--wrap=quantum_candidate_cost \
    -Wl,--start-group "$old"/build/p3/libbplcgcd_{osd,quantum,search,gf2}.a -Wl,--end-group
