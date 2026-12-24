#!/usr/bin/env bash
set -euo pipefail
mode="${1:?docker, mininet or kafka}"
mkdir -p artifacts/"$mode"
{
  date -u +'%Y-%m-%dT%H:%M:%SZ'
  uname -a
  cat /etc/os-release
  lscpu
  free -m
  df -h /
  printf 'commit=%s\nrun_id=%s\nrunner=%s\n' "${GITHUB_SHA:-local}" "${GITHUB_RUN_ID:-local}" "${RUNNER_NAME:-local}"
  python --version
  sha256sum async_fedfca_e01_e20/source/original_fedfca_core.py
} > artifacts/"$mode"/host.txt
if [[ $mode == docker ]]; then
  docker version > artifacts/"$mode"/docker_version.txt
  docker compose version > artifacts/"$mode"/compose_version.txt
  docker info > artifacts/"$mode"/docker_info.txt
  test -d /sys/fs/cgroup
  test -S /var/run/docker.sock
elif [[ $mode == mininet ]]; then
  sudo -n true
  command -v ovs-vsctl
  command -v mn
  command -v tc
  sudo -n ovs-vsctl show > artifacts/"$mode"/ovs.txt
  # Isolated temporary namespace: actual kernel NetEm attachment.
  ns="fedfca-ci-${GITHUB_RUN_ID:-$$}"
  trap 'sudo -n ip netns del "$ns" 2>/dev/null || true' EXIT
  sudo -n ip netns add "$ns"
  sudo -n ip netns exec "$ns" ip link set lo up
  sudo -n ip netns exec "$ns" tc qdisc replace dev lo root netem delay 20ms loss 1%
  sudo -n ip netns exec "$ns" tc qdisc show dev lo | tee artifacts/"$mode"/netem_preflight.txt
  grep -q netem artifacts/"$mode"/netem_preflight.txt
elif [[ $mode == kafka ]]; then
  java -version 2> artifacts/"$mode"/java_version.txt
  mvn -version > artifacts/"$mode"/maven_version.txt
else
  exit 2
fi
