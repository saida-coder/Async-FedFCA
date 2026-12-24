#!/bin/sh
set -eu
if [ "${NETEM_ENABLE:-0}" = 1 ]; then
  tc qdisc replace dev eth0 root netem delay "${NETEM_DELAY_MS:-20}ms" loss "${NETEM_LOSS_PCT:-1}%"
  tc qdisc show dev eth0
  tc qdisc show dev eth0 | grep -q netem
fi
exec python worker.py
