---
id: rule_categorical_encoding
type: Preprocessing Rule
title: Categorical Feature Encoding
description: Convert nominal and ordinal text categories into numeric representations without introducing false ordering.
tags: [preprocessing, encoding, categorical, one-hot, frequency-encoding, cardinality]
applies_to: [classification, regression, clustering, categorical]
trust_tier: human-reviewed
sources:
  - resource: guidelines/ml_architecture_guide.pdf
    page: 3
    title: "ML Architecture Guide - Section 2: Representing Categorical Attributes"
    author: "team:ml-core"
exceptions:
  - id: exc_high_cardinality_onehot
    title: High-Cardinality Explosion Under One-Hot Encoding
    condition: "Categorical column has high cardinality (> 50 distinct categories)"
    override_action: "Override: do not apply naive One-Hot Encoding. Creating dozens or hundreds of sparse indicator columns causes memory bloat, overfitting, and slow training. Use frequency encoding, rare-level grouping ('Other'), or out-of-fold target encoding fitted strictly inside cross-validation."
    severity: warning
    source:
      resource: guidelines/ml_architecture_guide.pdf
      page: 10
      title: "ML Architecture Guide - Section 4: High-Cardinality Attributes"
  - id: exc_ordinal_trap_nominal
    title: Arbitrary Integer Label Encoding on Nominal Features
    condition: "Nominal category without intrinsic order is encoded as 0, 1, 2, ..."
    override_action: "Override: never feed arbitrary integer codes to linear models, SVM, KNN, or neural networks. They treat category 2 as twice category 1. Use One-Hot Encoding (low cardinality) or frequency/target encoding (high cardinality)."
    severity: critical
    source:
      resource: guidelines/ml_architecture_guide.pdf
      page: 10
      title: "ML Architecture Guide - Section 4: False Ordinal Ordering"
prerequisites:
  - "Inspect unique category count and check for trailing spaces or inconsistent casing (e.g. 'west' vs 'West')"
  - "Handle unseen test categories safely (handle_unknown='ignore' in OneHotEncoder)"
---

### Standard Protocol
Low-cardinality nominal columns (`<= 50` unique values) should be encoded with One-Hot Encoding, while truly ordered attributes (e.g. low/medium/high) can use explicit ordinal mapping. Always normalize whitespace and casing before encoding so duplicate levels do not split counts.
