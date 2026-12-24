
# 🔷 Async-FedFCA

## An Asynchronous and Incremental Framework for Federated Knowledge Discovery

Async-FedFCA is a research framework for asynchronous and incremental Formal Concept Analysis (FCA) in distributed and federated environments.

The framework aims to improve computational efficiency, scalability, and responsiveness while preserving the quality of federated knowledge discovery under privacy constraints.

This repository provides the source code, experimental protocols, distributed execution environments, evaluation scripts, and visualization tools for a reproducible comparative benchmark.

## 🏗️ Framework Architecture

<p align="center">
  <img src="proposed archi.png" alt="Async-FedFCA Architecture" width="900">
</p>

<p align="center">
  <em>Figure 1. Overview of the Async-FedFCA framework.</em>
</p>

---

## 🎯 Research Objectives

- Enable asynchronous federated knowledge discovery.
- Support incremental processing of provider contributions.
- Reduce aggregation and computation overhead.
- Evaluate knowledge discovery under privacy perturbations.
- Analyze robustness under heterogeneous data distributions.
- Assess performance under network delays and communication failures.
- Compare the proposed framework with existing federated mining approaches.

---

## 🏗️ Experimental Architecture

The experimental infrastructure includes:

| Technology | Purpose |
|---|---|
| 🐍 Python 3.12 | Algorithm implementation and evaluation |
| 🐳 Docker Compose | Distributed container execution |
| 📡 TCP/HTTP | Communication between providers and coordinator |
| 🌐 Mininet | Emulated software-defined networks |
| ⏱️ Linux NetEm | Network latency and packet-loss emulation |
| 📊 Prometheus | Resource and infrastructure monitoring |
| 📈 cAdvisor | Container-level resource monitoring |
| ⚙️ GitHub Actions | Automated and reproducible experiments |
| 🔬 NumPy & Pandas | Numerical computations and data analysis |
| 📉 Matplotlib | Scientific figures and result visualization |

The Docker architecture consists of four worker containers and one benchmark coordinator, supplemented by Prometheus and cAdvisor monitoring services.

Logical data providers are distributed across the worker containers.

---

## 🔬 Comparative Methods

Six methods are considered in the experimental evaluation.

| Method | Description | Reference |
|---|---|---|
| FedFPM | Federated frequent pattern mining | IEEE INFOCOM, 2022 |
| FedFIM | Privacy-preserving federated frequent itemset mining | Information Sciences, 2023 |
| FedDP-FPM | Federated frequent pattern mining under differential privacy | Knowledge-Based Systems, 2026 |
| Original FedFCA | Original federated FCA aggregation kernel | Cluster Computing |
| Sync-FedFCA | Synchronous federated reconstruction | Experimental baseline |
| **Async-FedFCA** | **Asynchronous and incremental federated knowledge discovery** | **Proposed framework** |

### Implementation Scope

- **FedFPM:** adapted implementation of the supplied mining algorithm.
- **FedFIM:** adapted NegFIN-based federated mining implementation.
- **FedDP-FPM:** independent implementation inspired by the published approach.
- **Original FedFCA:** original aggregation kernel executed within the common benchmark architecture.
- **Sync-FedFCA:** synchronous reconstruction of previously received provider contributions.
- **Async-FedFCA:** incremental aggregation of asynchronously received contributions.

The adapted and inspired implementations should not be interpreted as complete reproductions of their original end-to-end protocols.

---

## 📚 Benchmark Datasets

Six datasets are used to evaluate different data characteristics and distributions.

| Dataset | Original Objects | Original Attributes* | Benchmark Objects |
|---|---:|---:|---:|
| Chess | 3,196 | 75 | 512 |
| Mushroom | 8,124 | 119 | 512 |
| Wine | 178 | 13 | 178 |
| Wisconsin Breast Cancer | 569 | 30 | 512 |
| Digits | 1,797 | 64 | 512 |
| Synthetic | 10,000 | 8 | 512 |

\*Attributes correspond to the source representation used by the benchmark, including transactional encoding where applicable.

For the controlled comparative evaluation, each dataset is projected onto eight binary attributes. The default configuration uses a maximum of 512 objects per dataset.

Dataset sampling, feature selection, and preprocessing information are recorded in `datasets.json`.

---

## ⚙️ Experimental Configuration

| Parameter | Configuration |
|---|---|
| Number of logical providers | 50, 100, 150, 200, 250 |
| Nominal privacy parameter (ε) | 0.2 |
| Dirichlet concentration (α) | 0.2 |
| Data distributions | IID and Non-IID |
| Random seeds | 42, 43, 44, 45, 46 |
| Binary attributes | 8 |
| Candidate itemsets | 36 singletons and pairs |
| Initial minimum support | 0.10 |
| Support sensitivity thresholds | 0.10, 0.20, 0.30, 0.40, 0.50 |
| Minimum association rule confidence | 0.60 |
| Publication checkpoints | 8 |
| Number of datasets | 6 |
| Physical workers | 4 |

### 🔐 Privacy Configuration

The nominal privacy parameter is fixed at **ε = 0.2** throughout the main benchmark.

Experiment E14 separately evaluates the privacy–utility relationship using:

ε ∈ {0.2, 0.5, 1, 2, 4, 8}

Results obtained with different epsilon values are never pooled into the nominal results.

Because the comparative methods employ different privacy mechanisms, identical numerical epsilon parameters do not necessarily imply equivalent end-to-end privacy guarantees.

---

## 🧪 Experimental Evaluation

The evaluation comprises 20 experiments organized into four complementary phases.

### ⚡ Phase I — Computational Efficiency and Scalability

| ID | Experiment | Metric | Unit |
|---|---|---|---|
| E01 | Execution time | Average runtime | ms |
| E02 | Computational speedup | Speedup relative to Original FedFCA | Ratio |
| E03 | Computational consumption | Process CPU time | ms |
| E04 | Memory consumption | Peak coordinator RSS | MiB |
| E05 | Communication overhead | Concept payload size | KiB |
| E06 | Aggregation latency | Request-to-publication time | ms/checkpoint |
| E07 | Knowledge update throughput | Logical provider updates | Updates/s |

### 🎯 Phase II — Knowledge Quality and Privacy

| ID | Experiment | Metric | Unit |
|---|---|---|---|
| E08 | Precision | Precision across support thresholds | Ratio |
| E09 | Recall | Recall across support thresholds | Ratio |
| E10 | F1-score | F1 across support thresholds | Ratio |
| E11 | Absolute error | MAE | Fraction |
| E12 | Squared error | MSE | Fraction² |
| E13 | Root mean square error | RMSE | Fraction |
| E14 | Privacy–utility trade-off | F1-score versus epsilon | Ratio |

### 🔄 Phase III — Asynchronism and Incremental Processing

| ID | Experiment | Metric | Unit |
|---|---|---|---|
| E15 | Concept stability | Mean reported stability | Ratio |
| E16 | Incremental processing | Coordinator update time | ms |
| E17 | Incremental speedup | Speedup relative to synchronous rebuild | Ratio |
| E18 | Knowledge convergence | F1 against final sanitized reference | Ratio |
| E19 | Network robustness | Runtime under communication faults | ms |

### 🧩 Phase IV — Knowledge Exploitation

| ID | Experiment | Metric |
|---|---|---|
| E20 | Association rule discovery | Rule precision, recall, F1, support, confidence and lift errors |

The main E20 figure reports association-rule F1, while the additional metrics are available in the underlying result files.

---

## 📊 Baseline Coverage

| Experimental Phase | FedFPM | FedFIM | FedDP-FPM | FedFCA | Sync-FedFCA | Async-FedFCA |
|---|---|---|---|---|---|---|
| E01–E07 | N/A | N/A | N/A | ✅ | ✅ | ✅ |
| E08–E14 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| E15–E19 | N/A | N/A | N/A | ✅ | ✅ | ✅ |
| E20 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

The six methods are included wherever comparable measurements are available.

N/A indicates that an equivalent distributed implementation has not been validated for the corresponding experiment. Missing measurements are not replaced with simulated or artificial numerical values.

---

## 📐 Evaluation Methodology — V3

To ensure a more informative assessment of knowledge preservation, the V3 protocol evaluates mining quality across five predefined minimum-support thresholds.

δ ∈ {0.10, 0.20, 0.30, 0.40, 0.50}

The original mining output at δ = 0.10 is retained. Higher thresholds filter this output using the reported support estimates.

Precision, recall, and F1-score are calculated at each threshold. Defined scores are then averaged across the support grid, independently of epsilon.

This approach provides a threshold-sensitivity analysis of a fixed mined output rather than independent mining executions at every threshold.

Additional safeguards include:

- Centralized raw-data reference for quality evaluation.
- Identical provider contributions for matched FedFCA variants.
- Explicit distinction between raw and sanitized reference outputs.
- Preservation of per-seed measurements.
- Reporting of mean values and standard deviations.
- Undefined scores for cases where both reference and predicted rule sets are empty.
- Separate evaluation of privacy parameters.
- Explicit recording of unavailable measurements.

A perfect convergence score in E18 indicates agreement with the final sanitized reference and should not be interpreted as predictive model generalization.

---

## 🌐 Network Evaluation

Two complementary network evaluation environments are considered.

### Application-Level Communication Faults

Experiment E19 evaluates:

- Normal communication.
- Injected application-level delays.
- Injected delays combined with failed requests and retries.

### Kernel-Level Network Emulation

A separate Mininet and Linux NetEm campaign evaluates three network profiles:

- Normal network conditions.
- Network latency.
- Packet loss.

The Mininet campaign uses actual Linux traffic-control mechanisms. Its measurements are reported separately from application-level fault experiments.

---

## 🚀 Automated Execution with GitHub Actions

The repository contains a source-only reproducible benchmark. No ZIP extraction is required.

### Step 1 — Open the Repository

Navigate to:

https://github.com/saida-coder/Async-FedFCA

### Step 2 — Launch the Workflow

Select:

**Actions → Async-FedFCA epsilon 0.2 benchmark → Run workflow**

### Step 3 — Select the Ablation Configuration

| Mode | Purpose |
|---|---|
| `smoke` | Rapid validation |
| `pilot` | Intermediate ablation campaign |
| `full` | Complete ablation campaign |

The selected option controls the supplementary V2 factorial ablation campaign. The main Docker benchmark and Mininet campaigns execute their predefined full configurations.

### Step 4 — Monitor Execution

The workflow contains three independent jobs:

- 🐳 Docker benchmark and infrastructure monitoring.
- 🌐 Mininet and kernel NetEm network experiments.
- 🔬 Supplementary factorial ablation study.

A run should be considered valid only after its corresponding job and result verification complete successfully.

---

## 💻 Local Execution

### Prerequisites

- Linux or a compatible Linux environment.
- Python 3.12.
- Docker Engine and Docker Compose for container execution.
- Mininet, Open vSwitch and Linux traffic control for network emulation.

### Native TCP Benchmark

```bash
cd async_fedfca_e01_e20

python -m pip install -r requirements.txt

bash run_suite.sh native-tcp results_eps02
```

### Docker Benchmark

Execute from the repository root:

```bash
python -m pip install \
  -r async_fedfca_e01_e20/requirements.txt

bash ci/preflight.sh docker

bash ci/docker_monitor.sh
```

### Mininet and NetEm Benchmark

On a compatible Linux host with the required networking dependencies and privileges:

```bash
bash ci/preflight.sh mininet

bash ci/mininet_run.sh
```

Native TCP, Docker Compose, and Mininet results must be analyzed separately.

---

## 📁 Repository Structure

```text
Async-FedFCA/
│
├── .github/
│   └── workflows/
│       └── benchmark-final.yml
│
├── async_fedfca_e01_e20/
│   ├── source/
│   ├── monitoring/
│   ├── benchmark_pair.py
│   ├── benchmark_quality.py
│   ├── baseline_adapters.py
│   ├── benchmark_v2.py
│   ├── convergence.py
│   ├── mininet_matched.py
│   ├── resource_probe.py
│   ├── plot_all.py
│   ├── plot_support_sensitivity.py
│   ├── result_index.py
│   ├── run_suite.sh
│   ├── compose.yaml
│   ├── compose.monitoring.yaml
│   ├── compose.netem.yaml
│   ├── Dockerfile
│   ├── requirements.txt
│   └── QUALITY_PROTOCOL_V3.md
│
├── ci/
│   ├── preflight.sh
│   ├── docker_monitor.sh
│   ├── mininet_run.sh
│   ├── prometheus_query.py
│   └── verify_results.py
│
├── infra_execution/
│
├── EPSILON02_README.md
├── FINAL_README.md
└── README.md
```

---

## 📦 Experimental Artifacts

GitHub Actions generates three separate artifact packages.

| Artifact | Description |
|---|---|
| `docker-e01-e20-epsilon02` | Main experimental results, monitoring evidence and scientific figures |
| `real-netem-epsilon02` | Mininet and kernel NetEm measurements |
| `factorial-ablation-epsilon02` | Supplementary ablation results |

### Generated Outputs

- Individual experimental measurements.
- Per-seed quality results.
- Aggregated experimental values.
- Standard deviations.
- F1 support-sensitivity measurements.
- Association rule estimates.
- Convergence traces.
- CPU and memory measurements.
- Communication measurements.
- Docker and network execution logs.
- Twenty individual PNG and vector PDF figures.
- Combined experimental PDF.
- Summary JSON and CSV files.

---

## ✅ Reproducibility and Validation

The benchmark includes automated checks for:

- Correct execution environment.
- Consistent nominal epsilon.
- Expected numbers of experimental trials.
- Identical contribution hashes across matched FedFCA variants.
- Agreement with sanitized reference outputs.
- Complete figure generation.
- Validity of MAE, MSE, and RMSE calculations.
- Availability of required experimental files.

The V3 quality campaign contains:

- 3,600 method evaluations.
- 1,800 evaluations at nominal ε = 0.2.
- 18,000 support-threshold evaluation records.

The previously verified GitHub Actions Run 5 contains:

- 900 Docker system trials.
- 324 application-level network fault trials.
- 324 real Mininet trials.
- 4,800 supplementary factorial ablation trials.

Run 5 system and network measurements were retained for the locally recalculated V3 report.

Provenance must be recorded when reporting results from different executions.

---

## ⚠️ Experimental Scope and Limitations

The benchmark evaluates a controlled federated knowledge discovery workload based on frequent singleton and pair itemsets.

Consequently:

- Results do not establish exhaustive formal concept lattice equivalence.
- Logical providers share four worker processes or containers.
- Adapted baselines are not complete reproductions of the original published protocols.
- Numerical epsilon equality does not establish equivalent total privacy guarantees.
- Communication payload measurements do not represent complete physical network traffic.
- Reported concept stability is descriptive.
- Speedup includes the effect of incremental reuse and does not isolate asynchronism alone.
- No end-to-end cryptographic performance guarantee is claimed.
- Kafka and Kubernetes are not part of the main measured E01–E20 campaign.

These limitations are explicitly documented to support transparent scientific comparison and reproducibility.

---

## 📖 Scientific References

- [FedFPM — IEEE INFOCOM, 2022](https://doi.org/10.1109/INFOCOM48880.2022.9796719)
- [FedFIM — Information Sciences, 2023](https://doi.org/10.1016/j.ins.2023.01.002)
- [FedDP-FPM — Knowledge-Based Systems, 2026](https://doi.org/10.1016/j.knosys.2025.115142)
- [FedFCA — Cluster Computing](https://doi.org/10.1007/s10586-025-05778-z)
- [Original FedFCA repository](https://github.com/msellamiTN/fedfca-framework)
- [FedFPM source repository](https://github.com/inslab-ji/FFPA)
- [FedFIM source repository](https://github.com/DSI-Lab1/FedFIM)

---

## 🔗 Infrastructure Documentation

- [GitHub Actions](https://docs.github.com/en/actions)
- [Docker Compose](https://docs.docker.com/compose/)
- [Mininet](https://mininet.org/)
- [Linux NetEm](https://man7.org/linux/man-pages/man8/tc-netem.8.html)
- [Prometheus](https://prometheus.io/docs/)
- [cAdvisor](https://github.com/google/cadvisor)

---

## 🎓 Citation

This repository accompanies the research work:

**Async-FedFCA: An Asynchronous and Incremental Framework for Federated Knowledge Discovery**

When using this repository, please cite the corresponding research article and the original publications associated with the comparative methods.

---

## 👩‍🔬 Research Project

**Research areas:** Formal Concept Analysis, Federated Learning, Differential Privacy, Distributed Computing, Incremental Knowledge Discovery and Asynchronous Processing.

**Repository:** https://github.com/saida-coder/Async-FedFCA
