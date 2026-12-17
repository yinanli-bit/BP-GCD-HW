#!/bin/bash
# Make a fresh standalone tree, intentionally excluding all build state and the old repo.
set -eu -o pipefail
mkdir -p build
dir=$(mktemp -d "$PWD/build/clean.XXXXXX")
echo "$dir"
cp -r architecture codes experiments model reference results verification CMakeLists.txt *.sha256 "$dir/"
(
 cd "$dir"
 bash verification/quick.sh --full
 python3 verification/frozen.py
)
