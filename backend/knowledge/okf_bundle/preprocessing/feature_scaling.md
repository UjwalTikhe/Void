---
id: rule_feature_scaling
type: Preprocessing Rule
title: Feature Scaling & Standardization
description: Rescale numerical features to comparable magnitudes before training distance- or gradient-based models.
tags: [preprocessing, scaling, normalization, standardization, standardscaler, robustscaler]
applies_to: [classification, regression, clustering, numerical]
trust_tier: human-reviewed
sources:
  - resource: guidelines/ml_architecture_guide.pdf
    page: 3
    title: "ML Architecture Guide - Section 2: Numerical Feature Conditioning"
    author: "team:ml-core"
exceptions:
  - id: exc_tree_models_no_scaling
    title: Tree Ensembles Are Scale-Invariant
    condition: "Recommended or selected model is Decision Tree, Random Forest, or Gradient Boosting"
    override_action: "Override: skip StandardScaler/MinMaxScaler for pure tree-based models. Split thresholds depend only on feature ordering, so scaling adds complexity without helping accuracy. Keep scaling only for Linear/Logistic Regression, SVM, KNN, MLP, PCA, and K-Means."
    severity: info
    source:
      resource: guidelines/ml_architecture_guide.pdf
      page: 9
      title: "ML Architecture Guide - Section 4: Scale-Invariant Estimators"
  - id: exc_outliers_break_standard_scaler
    title: Severe Outliers Corrupt Mean/Std Scaling
    condition: "Numeric features have severe outliers or extreme skewness"
    override_action: "Override: do not apply StandardScaler or MinMaxScaler first. Extreme values pull the mean and inflate variance, compressing normal observations into a narrow band. Use RobustScaler (median/IQR) or clip/log1p-transform outliers before scaling."
    severity: warning
    source:
      resource: guidelines/ml_architecture_guide.pdf
      page: 9
      title: "ML Architecture Guide - Section 4: Outlier-Resistant Conditioning"
prerequisites:
  - "Fit scalers exclusively on the training split to prevent data leakage"
  - "Confirm whether the chosen estimator is distance/gradient-based or tree-based"
---

### Standard Protocol
Distance-based (KNN, SVM, K-Means), regularized linear (Ridge, Lasso, Logistic Regression), and neural models optimize poorly when one feature spans `[0, 1]` and another spans `[0, 1000000]`. Standardize numerical features to zero mean and unit variance using `StandardScaler` inside a `Pipeline`.
