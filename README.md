# Async-FedFCA: asynchronous federated knowledge discovery

Source-only reproducible benchmark. No ZIP extraction is needed.

## Run in GitHub Actions

Select **Actions → Async-FedFCA epsilon 0.2 benchmark → Run workflow**.
The Docker E01–E20 and Mininet campaigns run in full; the `ablation` input selects the size of the supplementary V2 ablation (smoke, pilot or full).
Download the distinct Docker, NetEm and ablation artifacts. Do not combine runs from different environments; inspect the logs and raw measurements.

## Configuration

- Nominal epsilon = 0.2; E14 alone sweeps 0.2, 0.5, 1, 2, 4 and 8 without pooling across values.
- Logical providers: 50, 100, 150, 200, 250; seeds: 42–46; IID and non-IID (Dirichlet alpha = 0.2).
- Six datasets, 512-row cap, eight projected attributes, minimum support 0.1, confidence 0.6.
- System comparisons: original FedFCA aggregation kernel, Sync-FedFCA rebuild, Async-FedFCA. Quality comparisons: adapted FedFPM, FedFIM, FedDP-FPM, original FedFCA kernel, Async-FedFCA.
- E19 is application-layer TCP faults. The separate Mininet job uses actual kernel NetEm.
- cAdvisor and Prometheus collect actual monitoring evidence; per-trial resource metrics are process instrumentation.

## Local execution

```bash
cd async_fedfca_e01_e20
python -m pip install -r requirements.txt
bash run_suite.sh native-tcp results_eps02
```

For Docker, run `bash ci/docker_monitor.sh` at repository root. For real Mininet, run the preflight and then `bash ci/mininet_run.sh` on a compatible Linux host.

## Reproducibility and limitations

See EPSILON02_README.md and async_fedfca_e01_e20/README.md. Logical providers share four worker processes. Results compare bounded frequent singleton/pair itemsets, not exhaustive full-lattice equivalence. Quality adapters are not certified full implementations of their published protocols; equal numeric epsilon parameters do not establish equal privacy budgets. E15 is descriptive. No end-to-end cryptographic or Kafka performance claim is made by the final workflow. No measured outcome is claimed before its corresponding job succeeds. Native TCP and Docker results must be reported separately.

Official documentation: [GitHub Actions](https://docs.github.com/en/actions), [Docker Compose](https://docs.docker.com/compose/), [Mininet](https://mininet.org/), [Prometheus](https://prometheus.io/docs/).
