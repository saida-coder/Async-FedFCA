FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends iproute2 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY paired_common.py worker.py benchmark_pair.py benchmark_quality.py baseline_adapters.py resource_probe.py convergence.py plot_all.py plot_support_sensitivity.py result_index.py run_suite.sh worker_entrypoint.sh ./
COPY source/ source/
CMD ["sh","worker_entrypoint.sh"]
