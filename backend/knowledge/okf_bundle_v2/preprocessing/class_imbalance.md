---
id: rule_class_imbalance
type: Preprocessing Standard
title: Synthetic Minority Oversampling Technique (SMOTE)
description: Balancing skewed binary and multi-class classification distributions via synthetic generation.
tags: [preprocessing, imbalanced-data, smote, classification]
applies_to: [classification, imbalanced, oversampling]
trust_tier: machine-confirmed
sources:
  - resource: doi:10.1613/jair.953
    title: "Chawla et al. (2002), SMOTE, JAIR 16:321-357"
    author: "team:imbalanced-ml"
exceptions:
  - id: exc_smote_leakage_and_boundary_overlap
    title: Pre-Split Leakage & Noisy Boundary Interpolation
    condition: "SMOTE applied prior to Train/Test Split OR Severe class overlap with heavy outliers"
    override_action: "Override: never apply SMOTE to the entire dataset before splitting, because doing so causes data leakage and inflated validation scores. If the majority and minority classes overlap heavily in feature space, SMOTE also generates synthetic points inside majority territory. Use Borderline-SMOTE, Tomek Links cleaning, or balanced class weights inside the loss function instead."
    severity: critical
    source:
      resource: doi:10.1613/jair.953
      title: "Chawla et al. (2002), SMOTE, JAIR 16:321-357"
prerequisites:
  - "Lock train/test split before fitting any resampler"
  - "Examine minority class sample count (SMOTE requires k_neighbors >= 5)"
---

### Standard Protocol
When predicting rare events (e.g. fraud, defect, disease detection), the minority class is easily ignored by classification loss functions.

SMOTE synthesizes new examples by drawing lines between existing minority instances in feature space and picking intermediate points.
