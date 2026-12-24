#!/usr/bin/env bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
mode="${1:-native-tcp}"
out="${2:-results_run}"
rows="${MAX_ROWS:-512}"
python benchmark_pair.py --mode "$mode" --max-rows "$rows" --out "$out/system"
python benchmark_quality.py --max-rows "$rows" --out "$out/quality"
python benchmark_pair.py --mode "$mode" --max-rows "$rows" --network --out "$out/network"
python convergence.py --system "$out/system"
python plot_all.py --root "$out"
python result_index.py --root "$out"
python plot_support_sensitivity.py --root "$out"
