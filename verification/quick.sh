#!/bin/bash
set -eu
cmake -S . -B build/bin -DCMAKE_BUILD_TYPE=Release
cmake --build build/bin -j4
python3 codes/prepare.py build/matrices
sha256sum -c --quiet reference.sha256
ctest --test-dir build/bin --output-on-failure -j4
python3 verification/regression.py "$@"
