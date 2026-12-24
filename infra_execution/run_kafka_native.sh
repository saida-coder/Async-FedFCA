#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p broker logs results
if [ -d broker/data ]; then
  echo "Broker data directory already exists; use new isolated directory; refusing overwrite." >&2; exit 1
fi
read -r p1 p2 < <(python - <<'PY'
import socket
a=socket.socket();b=socket.socket();a.bind(('127.0.0.1',0));b.bind(('127.0.0.1',0));print(a.getsockname()[1],b.getsockname()[1]);a.close();b.close()
PY
)
sed -e "s/19092/$p1/g" -e "s/19093/$p2/g" -e "s|^log.dirs=.*|log.dirs=$PWD/broker/data|" broker/server.properties > broker/server_run.properties
uuid=$(java -cp "jars/*" kafka.tools.StorageTool random-uuid)
java -cp "jars/*" kafka.tools.StorageTool format --cluster-id "$uuid" --config broker/server_run.properties > logs/kafka_format.log 2>&1
java -Xms128m -Xmx512m -Dlog4j.configurationFile=broker/log4j2.properties -cp "jars/*" kafka.Kafka broker/server_run.properties > logs/kafka_broker.log 2>&1 &
broker_pid=$!
trap 'kill "$broker_pid" 2>/dev/null || true; wait "$broker_pid" 2>/dev/null || true' EXIT
export PYTHONPATH="$PWD/python"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python - "$p1" <<'PY'
import sys,time
from confluent_kafka.admin import AdminClient
a=AdminClient({'bootstrap.servers':'127.0.0.1:'+sys.argv[1]})
for i in range(25):
 try:
  m=a.list_topics(timeout=1)
  if m.brokers:print('Broker ready:',m.brokers);break
 except Exception:time.sleep(.5)
else:raise SystemExit('Kafka readiness timeout')
PY
python kafka_native_benchmark.py --bootstrap "127.0.0.1:$p1" --project ../async_fedfca_e01_e20 --out results/kafka_smoke --smoke > logs/kafka_smoke.log 2>&1
python kafka_native_benchmark.py --bootstrap "127.0.0.1:$p1" --project ../async_fedfca_e01_e20 --out results/kafka_full > logs/kafka_full.log 2>&1
