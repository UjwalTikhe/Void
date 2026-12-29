---
id: rule_random_forest
type: Algorithm Rule
title: Random Forest Ensemble Modeling
description: Non-linear bagging ensemble suitable for tabular datasets with mixed feature interactions.
tags: [algorithms, tree-ensembles, classification, regression]
applies_to: [classification, regression, non-linear]
trust_tier: machine-confirmed
sources:
  - resource: doi:10.1023/A:1010933404324
    title: "Breiman (2001), Random Forests, Machine Learning 45(1):5-32"
    author: "L. Breiman"
exceptions:
  - id: exc_high_cardinality_rf
    title: High-Cardinality Categoricals (> 30 Unique)
    condition: "Categorical column has > 30 unique categories"
    override_action: "Override: avoid naive one-hot encoding with Random Forest on high-cardinality columns; use target encoding or native categorical handling (e.g., CatBoost or LightGBM)."
    severity: critical
    source:
      resource: doi:10.1007/978-0-387-84858-7
      title: "Hastie, Tibshirani & Friedman (2009), Elements of Statistical Learning, 2nd ed."
  - id: exc_imbalance_rf
    title: Severe Class Imbalance in Random Forest
    condition: "Classification target exhibits severe class imbalance"
    override_action: "Override: use stratified cross-validation, class_weight='balanced' or balanced subsampling, and evaluate with PR-AUC / recall / F1 rather than accuracy alone."
    severity: critical
    source:
      resource: doi:10.1371/journal.pone.0118432
      title: "Saito & Rehmsmeier (2015), Precision-Recall Plot on Imbalanced Datasets, PLOS ONE 10(3)"
prerequisites:
  - "Check unique category count across all object/string columns"
  - "Check class balance for classification tasks"
---

### Standard Protocol
Random Forest builds de-correlated decision trees using bootstrap aggregating (bagging) and random feature subspace sampling.

It handles non-linear relationships naturally, does not require monotonic feature scaling, and is relatively insensitive to monotonic feature outliers compared with single trees.
