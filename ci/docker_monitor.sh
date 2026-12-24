#!/usr/bin/env bash
# True Docker Compose and true cAdvisor/Prometheus on a dedicated Linux VM.
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
cd "$base/async_fedfca_e01_e20"
project="fedfca-ci-${GITHUB_RUN_ID:-$$}"
c=(docker compose -p "$project" -f compose.yaml -f compose.monitoring.yaml)
out="$base/artifacts/docker"
mkdir -p "$out" docker_results
cleanup(){
  rc=$?
  "${c[@]}" ps -a > "$out/compose_ps.txt" 2>&1 || true
  "${c[@]}" logs --no-color > "$out/compose_logs.txt" 2>&1 || true
  "${c[@]}" down > "$out/compose_down.txt" 2>&1 || true
  exit "$rc"
}
trap cleanup EXIT
"${c[@]}" config > "$out/compose_validated.yaml"
"${c[@]}" up -d --build worker0 worker1 worker2 worker3 cadvisor prometheus
# Keep the coordinator container after exit for provenance/monitoring.
python "$base/ci/prometheus_query.py" --wait --project "$project" --out "$out"
start=$(date +%s.%N)
"${c[@]}" run --name "$project-benchmark" benchmark 2>&1 | tee "$out/benchmark.log"
end=$(date +%s.%N)
sleep 2
python "$base/ci/prometheus_query.py" --project "$project" --start "$start" --end "$end" --out "$out"
python "$base/ci/verify_results.py" docker docker_results | tee "$out/verified.txt"
# Root-created artifacts can be read by the runner, even when Docker uses root.
sudo -n chmod -R a+rX docker_results
