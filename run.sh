#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
if command -v verilator >/dev/null; then v=(verilator); else v=(python3 -m verilator); fi
mkdir -p build
"${v[@]}" --lint-only -Wall rtl/veil.sv
for size in small full; do
  options=()
  if [[ $size == small ]]; then options=(-GWIDTH=17 -GHEIGHT=9 -CFLAGS "-DW=17 -DH=9"); fi
  "${v[@]}" --cc --exe --build -j 2 --Mdir build/$size "${options[@]}" rtl/veil.sv tests/check.cpp
done
build/small/Vveil
gzip -dc tests/screen.rgb.gz >build/in.rgb
build/full/Vveil build/in.rgb build/out.rgb
build/full/Vveil build/in.rgb build/fault.rgb fault
"${v[@]}" --binary --timing --trace -DTRACE_DEMO -Wno-TIMESCALEMOD -j 2 --Mdir build/tb --top-module tb rtl/veil.sv tests/tb.sv
build/tb/Vtb
