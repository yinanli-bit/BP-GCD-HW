#!/usr/bin/env bash
set -euo pipefail
b=build/p4_3
lib=$b/baseline/build/bin
export TMPDIR="$PWD/$b"
for mode in "$@"; do
 for width in 192 320 448; do
    g++ -O3 -std=c++17 -ffp-contract=off -Wall -Wextra -Werror -DBPLCGCD_CSS_WIDTH=$width \
      -I reference/include -I reference "experiments/p4_3/$mode.cpp" \
      "$lib/libp3_${width}.a" "$lib/libfront.a" \
      -Wl,--wrap=binary_matrix_systematize,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=_Znwm,--wrap=_Znam \
      -o "$b/${mode}_$width"
 done
done
