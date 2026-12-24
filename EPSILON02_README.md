# Async-FedFCA benchmark: fixed epsilon 0.2
The original six methods, 6 datasets, logical providers 50–250, 5 seeds, 8 projected attributes, 512-row cap and support/confidence thresholds are retained.
- System, network, ablation and nominal quality campaigns use epsilon = 0.2. The system uses bit-level randomized response.
- E08–E13 and E20 filter exactly epsilon 0.2; averages only across matched seeds. E14 is the exception: an explicit sweep [0.2, 0.5, 1, 2, 4, 8] at 150 providers, preserving the old sweep and adding 0.2. No averaging across epsilon.
- Quality campaign now contains 3000 method records: 1500 nominal and 1500 non-nominal. Other campaign sizes unchanged.
- E19 is actual TCP application-layer fault injection. Real NetEm is a separate job.
- E15 remains descriptive; this parameter update does not resolve the matched-concept stability design. Mechanism epsilon values do not confer equal privacy budgets across different adapters.
- Native execution: cd async_fedfca_e01_e20; bash run_suite.sh native-tcp results_eps02
- Docker: use ci/docker_monitor.sh from repository root.
- GitHub deployment: commit this extracted source tree and use .github/workflows/benchmark-final.yml. No ZIP is required.
