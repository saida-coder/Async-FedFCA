# V3 — threshold-sensitivity and six-method comparison

The prior F1 at minimum support 0.10 was saturated. The benchmark contains only 36 singleton/pair candidates; three datasets had all 36 in the raw oracle, and randomized response near epsilon 0.2 predicted all 36. Equality of sets is not proof of overfitting.

- Keep the fixed epsilon 0.2 for nominal results. E14 intentionally varies epsilon independently.
- Retain the original 0.10 scores in precision_at_010, recall_at_010, f1_at_010.
- Evaluate precision, recall and F1 separately at support thresholds 0.10, 0.20, 0.30, 0.40, 0.50. Average defined per-threshold scores, not different epsilon values. Record all per-threshold values and confusion counts in support_thresholds.csv.
- Original 0.10 output is retained, higher thresholds restrict its reported itemsets using the estimated counts. This is threshold sensitivity of a fixed mined output, not independent reruns of each method at each threshold.
- Both-empty output/reference is undefined (NaN), not a perfect rule-discovery F1. Missing estimates are not imputed into outputs.
- Sync-FedFCA is actually rebuilt from identical provider contributions, included in all quality curves. This gives 3600 records of which 1800 at nominal epsilon, plus 18000 threshold records.
- E01–E07, E15–E19: three networked implementations are actually measured. The other three adapter implementations cannot be represented as equivalent deployed network systems. Every figure names the six methods; absent network implementations are labeled N/A, not fake values. E02 and E17 plot ratios for all three measured methods.
- E18 measures correctness/convergence to the final sanitized itemsets: 1 at successful completion is expected, not predictive model generalization.
- Results remain limited to bounded singleton/pair sets, adapted baselines with different privacy mechanisms and no complete cryptographic proof. Do not compare with the previous single-threshold F1 without explicitly noting the different definition.
