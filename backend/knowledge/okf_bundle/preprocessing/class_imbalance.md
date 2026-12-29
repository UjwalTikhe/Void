---
id: rule_class_imbalance
type: Preprocessing Standard
title: Synthetic Minority Oversampling Technique (SMOTE)
description: Balancing skewed binary and multi-class classification distributions via synthetic generation.
tags: [preprocessing, imbalanced-data, smote, classification]
applies_to: [classification, imbalanced, oversampling]
trust_tier: human-reviewed
sources:
  - resource: guidelines/imbalanced_learning_manual.pdf
    page: 3
    title: "Imbalanced Learning Manual - Chapter 1: Synthetic Oversampling"
    author: "team:imbalanced-ml"
exceptions:
  - id: exc_smote_leakage_and_boundary_overlap
    title: Pre-Split Leakage & Noisy Boundary Interpolation
    condition: "SMOTE applied prior to Train/Test Split OR Severe class overlap with heavy outliers"
    override_action: "Override: never apply SMOTE to the entire dataset before splitting, because doing so causes data leakage and inflated validation scores. If the majority and minority classes overlap heavily in feature space, SMOTE also generates synthetic points inside majority territory. Use Borderline-SMOTE, Tomek Links cleaning, or balanced class weights inside the loss function instead."
    severity: critical
    source:
      resource: guidelines/imbalanced_learning_manual.pdf
      page: 8
      title: "Imbalanced Learning Manual - Chapter 3: Data Leakage and Border Degradation"
prerequisites:
  - "Lock train/test split before fitting any resampler"
  - "Examine minority class sample count (SMOTE requires k_neighbors >= 5)"
---

### Standard Protocol
When predicting rare events (e.g. fraud, defect, disease detection), the minority class is easily ignored by classification loss functions.

SMOTE synthesizes new examples by drawing lines between existing minority instances in feature space and picking intermediate points.
