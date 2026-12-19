#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
source .venv/bin/activate
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0 TMPDIR="$PWD/build/p4_3d"
src=experiments/p4_3d
mkdir -p "$TMPDIR"
[[ "$(realpath "$TMPDIR")" == "$TMPDIR" ]]
git diff --exit-code p4-3b-task002b-pass -- reference codes CMakeLists.txt experiments/p4_3 experiments/p4_3b
python -B "$src/dcommon.py"
lib="$TMPDIR/lib"
cmake -S . -B "$lib" -DCMAKE_BUILD_TYPE=Release
cmake --build "$lib" --target p3_192 p3_320 p3_448 --clean-first -j4
build_model() {
    local width="${3:-192}"
    g++ -O3 -ffp-contract=off -Wall -Wextra -Werror -std=c++17 -DBPLCGCD_CSS_WIDTH="$width" \
        -I "$TMPDIR" -I reference/include -I reference -I experiments/p4_3b -I experiments/p4_3 \
        "$1" "$lib/libp3_$width.a" "$lib/libfront.a" \
        -Wl,--wrap=binary_matrix_systematize,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=_Znwm,--wrap=_Znam \
        -o "$TMPDIR/$2"
    test "$(nm -g "$TMPDIR/$2" | grep -Ec ' T __wrap_(malloc|calloc|realloc|_Znwm|_Znam|binary_matrix_systematize)$')" -eq 6
    sha256sum "$TMPDIR/$2"
}
build_model experiments/p4_3b/trace.cpp frozen
build_model experiments/p4_3b/trace.cpp frozen320 320
build_model experiments/p4_3b/trace.cpp frozen448 448
if [[ "${1:-all}" == golden ]]; then exit 0; fi
python -B "$src/widen.py"
build_model "$src/measure.cpp" measure
sed '/^int main(/,$d' experiments/p4_3b/trace.cpp > "$TMPDIR/trace_helpers.hpp"
if [[ "${1:-all}" == all ]]; then build_model "$src/replay.cpp" replay; fi

if [[ "${1:-all}" == all ]]; then
    # Offline constrained enumeration only. No decoder, channel or online calls.
    g++ -O3 -std=c++17 -Wall -Wextra -Werror "$src/surface_bound.cpp" -o "$TMPDIR/surface_bound"
fi
