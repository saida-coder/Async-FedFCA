# Async-FedFCA: actual infrastructure benchmark

Private experimental repository. The immutable source archive `Async_FedFCA_Source.zip` contains the matched workload, scripts and source data. GitHub Actions extracts it into each dedicated Ubuntu 24.04 VM and runs Docker Compose + Prometheus + cAdvisor, Mininet + Linux NetEm, and a real Kafka KRaft benchmark. Inspect the workflow run logs and artifacts for actual outcomes. No result is claimed before execution succeeds.

Archive README documents scope, planned experiment counts, and limitations. The original FedFCA aggregation kernel is compared (not a full replication of the cryptographic protocol); frequent itemset output is checked rather than full concept lattice equivalence.
