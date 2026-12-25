#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p build
if command -v verilator >/dev/null; then v=(verilator); else v=(python3 -m verilator); fi
"${v[@]}" --cc --exe --build -j 2 -Wall --top-module veil_axis --Mdir build/axis rtl/veil.sv rtl/veil_axis.sv fpga/stream.cpp
