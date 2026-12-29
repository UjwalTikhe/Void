---
id: rule_data_leakage
type: Exception Rule
title: Data Leakage & Train-Test Contamination
description: Prevent target information, future timestamps, identifiers, and duplicate rows from contaminating validation.
tags: [exceptions, leakage, duplicates, id-columns, validation]
applies_to: [leakage, split-hygiene, contamination]
trust_tier: machine-confirmed
sources:
  - resource: doi:10.1145/2382577.2382579
    title: "Kaufman et al. (2012), Leakage in Data Mining, ACM TKDD 6(4):15"
    author: "team:ml-core"
exceptions:
  - id: exc_temporal_leakage_split
    title: Random Splits Leak Future Information in Temporal Data
    condition: "Dataset contains datetime columns representing ordered time series events"
    override_action: "Override: never use random K-Fold or random train/test split on time-ordered data. Random splitting leaks future observations into training. Use chronological TimeSeriesSplit ordered strictly by timestamp."
    severity: critical
    source:
      resource: doi:10.1145/2382577.2382579
      title: "Kaufman et al. (2012), Leakage in Data Mining, ACM TKDD 6(4):15"
  - id: exc_duplicate_leakage
    title: Exact Duplicates Inflate Validation Scores
    condition: "Dataset contains > 5% duplicate rows"
    override_action: "Override: deduplicate exact duplicate rows before splitting into train and test sets. Identical rows appearing in both splits cause memorization to look like generalization."
    severity: critical
    source:
      resource: doi:10.1145/2382577.2382579
      title: "Kaufman et al. (2012), Leakage in Data Mining, ACM TKDD 6(4):15"
prerequisites:
  - "Drop unique ID columns (customer_id, transaction_id, row_index) before modeling"
  - "Fit imputers, scalers, encoders, and feature selectors strictly inside the training fold"
---

### Standard Protocol
Data leakage occurs whenever a model accesses information during training that would not exist at prediction time. Always audit identifier columns, post-outcome columns, duplicate rows, and chronological order *before* any modeling step.
