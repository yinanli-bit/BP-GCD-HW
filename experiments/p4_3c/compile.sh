#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
source .venv/bin/activate
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR="${P43C_WORK:-$PWD/experiments/p4_3c/.work}"
[[ "$(dirname "$(realpath -m "$TMPDIR")")" == "$PWD/experiments/p4_3c" && "$(basename "$TMPDIR")" == .work* ]]
mkdir -p "$TMPDIR"
lib="$TMPDIR/lib"
cmake -S . -B "$lib" -DCMAKE_BUILD_TYPE=Release
cmake --build "$lib" --target p3_192 -j4
compile_spike() {
    g++ -O3 -ffp-contract=off -std=c++17 -Wall -Wextra -Werror -DBPLCGCD_CSS_WIDTH=192 \
        -I "$TMPDIR" -I reference/include -I reference -I experiments/p4_3b -I experiments/p4_3 "$1" \
        "$lib/libp3_192.a" "$lib/libfront.a" \
        -Wl,--wrap=binary_matrix_systematize,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=_Znwm,--wrap=_Znam \
        -o "$TMPDIR/$2"
}
compile_spike experiments/p4_3b/trace.cpp frozen
sed '/^int main(/,$d' experiments/p4_3b/trace.cpp > "$TMPDIR/trace_helpers.hpp"
compile_spike experiments/p4_3c/timed.cpp timed
