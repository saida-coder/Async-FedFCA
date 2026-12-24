# Async-FedFCA: reproducible experimental suite E01–E20

## Status and scientific scope

This archive contains the measured local Linux campaigns, all raw observations and derived values, analysis/plotting source, and a ready-to-run multi-service Docker Compose configuration. **The measurements shipped in this archive are NOT Docker, Kafka, Mininet, or kernel NetEm results.** Docker CLI/daemon and Mininet privileges were unavailable in the execution environment. Native TCP uses real HTTP connections to four independent provider processes on loopback, not an in-memory network simulation. An application-layer fault campaign injects delays and HTTP 503 responses, then retries. The provided Docker Compose, NetEm, Mininet and optional monitoring/Kafka configurations have not been executed here.

The baseline is the actual, unchanged `Aggregator.compute_global_lattice` from the original FedFCA repository. The shared harness produces identical local extent/intent/stability contributions from binary randomized-response data; this isolates aggregation and incremental reuse but is **not** an end-to-end reexecution of the published secret-sharing/encryption/privacy mechanism. Local raw data are staged outside the timer, deterministic randomness is for reproducibility, extent pseudonyms are disclosed in this experimental payload, and HTTP is unencrypted. No privacy/security guarantee is claimed for this benchmark deployment. Use only public or synthetic benchmark data. The original root simulation contains an early provider-loop break; we do not reuse that loop. The original output adapter recovers frequent itemset support from unions of matching extents. Exactness of the common itemset projection is checked against independent direct enumeration, not correctness of the full original lattice.

## Methods

| Label in figures | Implementation |
|---|---|
| FedFCA kernel | AST extraction of original FedFCA Aggregator; original global rebuild; extent-union itemset projection. |
| Sync-FedFCA rebuild | Experimental synchronous reference; reconstruct all previously received local support vectors at each common checkpoint. |
| Async-FedFCA | Incremental support reconstruction on completed worker responses; publishes at the same eight checkpoints. The async accumulator accepts arrivals without waiting for other worker responses, but common publication is a barrier. |
| FedFPM adapter | Supplied FedFPM notebook FFPA kernel, all accepted records queried, up to two rounds, supports captured from the actual candidate queries; flattened-client in-process harness. |
| FedFIM adapter | Supplied FedFIM notebook NegFIN kernel with externally applied bit randomized response; internal present-only deletion disabled to avoid double noise; all logical clients selected. |
| FedDP-FPM inspired | Independent noisy public prefix-tree count prototype with depth-decayed Laplace budget, nonnegative/hierarchical projection, reconstruction. Not the published full method or authors' implementation. |

Sync vs Async speedup includes the incremental reuse effect: it does **not** isolate asynchronism by itself. FedFCA / Sync / Async all receive bit-identical provider contribution JSON payloads at every paired checkpoint (SHA-256 checked). The original FedFCA and proposed algorithm publish comparable frequent singleton/pair sets; global concept reporting schemes are different. FedFPM, FedFIM and FedDP-FPM have differing privacy mechanisms and implementation scope. Do not describe all baselines as unmodified systems.

## Experimental configuration

- Datasets: Chess, Mushroom, Wine, Wisconsin, Digits, synthetic Bernoulli.
- Eight binary attributes, with at most 512 sampled rows per dataset (seed 2026). Wine uses all 178 rows, so P > 178 means some empty logical providers. Raw dataset counts and selected columns are in datasets.json. A full-row run is configurable with MAX_ROWS=0 and may be much slower because the original kernel is quadratic.
- Number of logical providers: 50, 100, 150, 200, 250. Four actual worker processes/containers host these logical providers. Providers are disjoint. IID balanced; Non-IID class-wise Dirichlet alpha=0.2, with one object reserved per provider in non-Wine datasets when possible. Wine permits empty providers. Chess/Mushroom/synthetic strata derive from first projected binary feature; this is not necessarily an externally supplied class label.
- Five seeds (42–46) per nominal configuration. Eight matched publication checkpoints, shuffled provider order, alternating/rotating execution order. Minimum support 0.10 (ceil count); 36 common singleton/pair candidates.
- Runtime campaign (paired_native_prior): 300 matched configs, 600 executions; bit epsilon=1.9. No CPU/RSS monitoring, no stability publication inside timed interval. Runtime is sum of eight checkpoint wall-clock durations, includes provider computation, TCP + JSON and coordinator aggregation. Raw staging, startup, oracle and validation excluded.
- System campaign: 300 matched configs, 900 executions, 7,200 checkpoint records. Same 4 workers; adds Sync rebuild, resource probes and stability computation. E03–E07, E15–E18 are from this separate campaign. Runtime of this instrumented campaign is not pooled with the prior paired E01/E02. CPU is coordinator measured process CPU inside timed checkpoint work plus workers' process CPU during the trial; CPU can exceed elapsed wall time with parallel workers. Coordinator memory uses Linux VmHWM reset via /proc/self/clear_refs at start of each trial; includes Python runtime, shared staged workload and validation during the trial. Worker sums are recorded separately (sum of individual peak RSS values, not simultaneous total system peak). Communication cost is canonical concept JSON payload bytes; HTTP body bytes also recorded, not full IP/TCP/TLS overhead or failed-attempt bytes. Same payload sizes are intentional. Update throughput is logical provider contributions/s including empty providers. E06 request-to-publication latency mean over eight checkpoints; E16 CPU-side coordinator work at checkpoints 2–8 (not cross-checkpoint wall-clock gaps).
- Quality campaign: 300 configurations × five methods at nominal epsilon parameter 2.0. The common candidate support errors are normalized to [0,1], over all 36 singleton/pair itemsets; unqueried or unreported supports treated as zero. FPM estimates clipped [0,n], FIM returned noisy support, FedFCA/Async same sanitized bit-RR inputs, DP tree reconstructed noisy support. Central raw direct-support enumeration is the ground truth. Precision/recall/F1 include standard empty-set conventions. This is an empirical common-output comparison, not full-system fidelity.
- Privacy sweep at P=150 (6 datasets × 2 distributions × 5 seeds × 5 epsilon parameters {0.5,1,2,4,8} × 5 methods). Nominal 2.0 point reused; 240 additional configs. E14 uses per-query epsilon for FedFPM, per-bit epsilon for FedFIM/FedFCA/Async, per-tree depth-composed epsilon for FedDP-FPM-inspired. **Identical numeric epsilon does not imply identical privacy budget**, and simulation does not establish a protected end-to-end guarantee. No novelty claim from the parameter sweep alone.
- E15: mean stability of reported output concepts, not necessarily same concept set; independent exact sanitized stability column supplied for reference. Original and proposed values are descriptive, not proof of superiority.
- E18: F1 against the final sanitized frequent-itemset set at each publication; convergence script uses exactly validated itemset outputs and recomputes original when a checkpoint was not exact. Includes cumulative runtime and object coverage; figures pool provider counts within each seed.
- E19: two representative datasets (Chess, Wine), 50/150/250 providers, IID/Non-IID, 3 seeds (42–44), three profiles (normal, deterministic application delay, delay+retry), 108 configurations ×3 implementations =324 executions. HTTP delay 2–12 ms per response; selected requests return 503 once and are retried with 5 ms backoff. No actual packet drop/NetEm measured. Exactness and retry counts are stored. Optional NetEm/Mininet runs are explicitly separate.
- E20: one-item antecedent and consequent, min support 0.10, min confidence 0.60, confidence capped at 1 when noisy counts are inconsistent; lift from estimated marginal. Rule precision/recall/F1 and matched-rule support/confidence/lift MAE; undefined errors for no matched rule represented by NaN. All candidate support and rule-level rows saved.

## Results

`results/figures/E01.png` through `E20.png` (publication figures), corresponding vector PDFs and grouped CSVs (means, sample SD, number of observations) are generated by plot_all.py. The combined PDF provides all 20 figures. Raw cases, checkpoint data, support estimates, rule estimates, convergence traces and network fault results are preserved. E02 and E17 use per-seed matched ratios, not ratios of plotted means. E01 and E02 from the dedicated paired TCP campaign are used for the included native report; Docker rerun uses its own instrumented campaign for E01/E02, never reuses native timings. All reported experiments are native pilots. The matrix index lists scope and availability.

## Execute on your Docker Desktop machine

Unzip, open PowerShell or terminal in the package root, start Docker Desktop (Linux containers), and verify:

```powershell
docker version
docker compose version
docker compose up --build --abort-on-container-exit --exit-code-from benchmark
docker compose down
```

This creates four provider containers plus one coordinator/benchmark container, all on the Compose network, with 1 CPU per worker and coordinator, and bounded RAM. Outputs (CSV, individual PNG/PDF, 20-page combined PDF, Summary.json) appear in host directory `docker_results/`. All campaigns run serially to avoid cross-campaign CPU contention. Docker results are labelled by actual execution mode and require /.dockerenv. Output source file hashes are recorded. The image setup downloads dependencies on the host's first build. This deployment is not tested in the current workspace. Linux Docker hosts support /proc/self/clear_refs; if host policy blocks it, the trial fails rather than substitute an inaccurate peak measurement. A full-row run is optional:
```powershell
$env:MAX_ROWS="0"
docker compose up --build --abort-on-container-exit --exit-code-from benchmark
```

To reproduce the native pilot instead (Linux Python 3.12):
```bash
python -m pip install -r requirements.txt
bash run_suite.sh native-tcp results_reproduced
```

The archived dedicated prior pair experiment can be reproduced with `paired_reference/` (benchmark_pair.py and plot_pair.py supplied there; the directory references its own source). Use the same CPU/BLAS thread limits. The report's E01/E02 can be regenerated from the archived results by `python plot_all.py --root results --prior-pair paired_native_prior`.

## Additional infrastructure, not executed

- Actual Docker NetEm E19 run: `docker compose -f compose.yaml -f compose.netem.yaml up --build --abort-on-container-exit --exit-code-from benchmark`. The override asks for NET_ADMIN inside provider containers only. The entrypoint applies and verifies qdiscs; run separate baseline, delay and loss settings, preserve the logs and netem output directory before repeating. NETEM_DELAY_MS (default 20), NETEM_LOSS_PCT (default 1). Never use netem results as normal runtime.
- Actual same-method Mininet E19: on a Linux machine with root, Mininet, Open vSwitch and tc installed, `sudo -E python mininet_matched.py --profile delay --out mininet_results/delay`. Other profiles: baseline and loss. The launcher creates a switch, four worker hosts, coordinator host and real links; verifies qdiscs before measurement and saves the configuration. This has not been executed here.
- Optional monitoring: `docker compose -f compose.yaml -f compose.monitoring.yaml up --build --abort-on-container-exit --exit-code-from benchmark`. cAdvisor, Prometheus and Grafana are optional observers; Docker Desktop may need compatible Linux VM host mounts. Grafana add Prometheus datasource http://prometheus:9090. cAdvisor/Prometheus ports are bound locally. Monitor CPU/rate(container_cpu_usage_seconds_total[10s]), RSS/container_memory_rss, network bytes; these are supplemental cross-checks, not the shipped native CPU and RSS metrics. Monitoring overhead must be matched for both methods.
- The supplemental folder contains the prior separate Kafka and Mininet streaming transport toolkit and Kubernetes/Prometheus/Grafana templates. They are not integrated independent baselines for the E01–E20 curves. If used, follow the supplemental README and verify all dependencies; execute separately. No Kafka, Kubernetes, cAdvisor, Prometheus, Grafana, Docker or Mininet measurements are claimed in these files.

## Sources

- Saida Sfaxi et al., FedFCA: Federated Formal Concept Analysis Framework, Cluster Computing, https://doi.org/10.1007/s10586-025-05778-z ; source https://github.com/msellamiTN/fedfca-framework
- Wang et al., FedFPM, INFOCOM 2022, https://doi.org/10.1109/INFOCOM48880.2022.9796719 ; https://github.com/inslab-ji/FFPA
- Chen et al., Privacy-preserving federated mining of frequent itemsets, Information Sciences 2023, https://doi.org/10.1016/j.ins.2023.01.002 
- FedDP-FPM paper motivating a limited inspired prototype, https://doi.org/10.1016/j.knosys.2025.115142
- Docker Compose: https://docs.docker.com/compose/ ; networking https://docs.docker.com/compose/how-tos/networking/ 
- Mininet: https://mininet.org/ ; Linux NetEm: https://man7.org/linux/man-pages/man8/tc-netem.8.html
- Prometheus: https://prometheus.io/docs/introduction/overview/ ; cAdvisor: https://github.com/google/cadvisor ; Kafka: https://kafka.apache.org/documentation/ ; Grafana: https://grafana.com/docs/grafana/latest/
