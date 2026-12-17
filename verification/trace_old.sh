#!/bin/bash
set -eu
o=$PWD/build/p3
python3 verification/instrument.py "$o/src/decoders/multi_gcd.cpp" "$o/src/apps/multi_sim.cpp" "$o/probes"
cd "$o/out"
for w in 192 320 448; do
  css=libcss_gcd_${w}.a
  if test "$w" = 192; then css=libcss_gcd.a; fi
  g++ -std=c++17 -O3 -DNDEBUG -DBPLCGCD_CSS_WIDTH="$w" -Igenerated -I../include -I../src/apps \
    ../probes/{sim,multi}.cpp libbplcgcd_osd.a "$css" libbplcgcd_quantum.a libbplcgcd_search.a libbplcgcd_gf2.a -lm -o trace_"$w"
done
