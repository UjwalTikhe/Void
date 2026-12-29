---
id: rule_gradient_boosting
type: Algorithm Rule
title: Gradient Boosted Decision Trees
description: Sequential tree ensembles (Gradient Boosting, XGBoost, LightGBM) strong on non-linear structured tabular data.
tags: [algorithms, boosting, gradient-boosting, xgboost, lightgbm, tabular, ensemble]
applies_to: [binary_classification, multiclass_classification, regression]
trust_tier: machine-confirmed
sources:
  - resource: doi:10.1007/978-0-387-84858-7
    title: "Hastie, Tibshirani & Friedman (2009), Elements of Statistical Learning, 2nd ed."
    author: "team:ml-core"
exceptions:
  - id: exc_small_dataset_boosting
    title: Small Datasets Overfit Boosted Trees Rapidly
    condition: "Small dataset sample size (< 200 rows)"
    override_action: "Override: do not default to deep Gradient Boosting on fewer than 200 rows. Sequential error-fitting memorizes noise quickly. Prefer regularized Linear/Logistic Regression or heavily constrained shallow trees with stratified cross-validation."
    severity: critical
    source:
      resource: doi:10.1007/978-0-387-84858-7
      title: "Hastie, Tibshirani & Friedman (2009), Elements of Statistical Learning, 2nd ed."
  - id: exc_imbalance_boosting
    title: Class Imbalance Requires Weighted Loss or Thresholding
    condition: "Target has severe class imbalance"
    override_action: "Override: configure scale_pos_weight or class weighting and evaluate with Precision-Recall AUC rather than overall accuracy."
    severity: warning
    source:
      resource: doi:10.1007/978-0-387-84858-7
      title: "Hastie, Tibshirani & Friedman (2009), Elements of Statistical Learning, 2nd ed."
prerequisites:
  - "Compare against a simple linear or Random Forest baseline first"
  - "Hold out a clean validation set or use early stopping to control tree count"
---

### Standard Protocol
Gradient Boosting builds trees sequentially, each correcting residual errors of the ensemble so far. It handles mixed feature interactions and non-linearities well without requiring feature scaling, though interpretability requires SHAP or feature-importance inspection.
