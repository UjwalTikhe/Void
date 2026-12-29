---
id: rule_random_forest
type: Algorithm Rule
title: Random Forest Ensemble Modeling
description: Non-linear bagging ensemble suitable for tabular datasets with mixed feature interactions.
tags: [algorithms, tree-ensembles, classification, regression]
applies_to: [classification, regression, non-linear]
trust_tier: human-reviewed
sources:
  - resource: guidelines/ml_architecture_guide.pdf
    page: 4
    title: "ML Architecture Guide - Section 2: Tree Ensembles and Bagging"
    author: "team:ml-core"
exceptions:
  - id: exc_high_cardinality_and_imbalance
    title: High-Cardinality Categoricals (> 30 Unique) & Unbalanced Depths
    condition: "Categorical column has > 30 unique categories OR class imbalance exceeds 10:1"
    override_action: "Override: do not use standard one-hot encoding with Random Forest. One-hot encoding produces ultra-sparse high-dimensional spaces that cause tree splits to disproportionately favor high-cardinality noise. Use target encoding, CatBoost, or LightGBM with native categorical handling."
    severity: critical
    source:
      resource: guidelines/ml_architecture_guide.pdf
      page: 11
      title: "ML Architecture Guide - Section 5: Tree Splitting Pathologies in High Cardinality"
prerequisites:
  - "Check unique category count across all object/string columns"
  - "Tune max_depth and min_samples_leaf to prevent individual tree over-specialization"
---

### Standard Protocol
Random Forest builds hundreds of de-correlated decision trees using bootstrap aggregating (bagging) and random feature subspace sampling.

It handles non-linear relationships naturally, does not require monotonic feature scaling, and is resistant to outliers compared to single decision trees.
