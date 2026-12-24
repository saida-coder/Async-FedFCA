#!/usr/bin/env bash
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
cd "$base/async_fedfca_e01_e20"
out="$base/artifacts/mininet"
mkdir -p "$out"
py="$(command -v python)"
trap 'sudo -n mn -c > "$out/cleanup.log" 2>&1 || true; sudo -n chown -R "$(id -u):$(id -g)" "$out" || true' EXIT
# Mininet uses the installed Python package in the selected Python environment.
for profile in baseline delay loss; do
  sudo -n "$py" mininet_matched.py --profile "$profile" --out "$out/$profile" 2>&1 | tee "$out/$profile-launch.log"
done
python "$base/ci/verify_results.py" mininet "$out" | tee "$out/verified.txt"
python "$base/ci/plot_mininet.py" "$out"
