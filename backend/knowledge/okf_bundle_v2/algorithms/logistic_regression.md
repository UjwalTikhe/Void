---
id: rule_logistic_regression
type: Algorithm Rule
title: Logistic Regression Baseline
description: Fast, calibrated, interpretable linear classifier for binary and multiclass tabular tasks.
tags: [algorithms, classification, logistic-regression, baseline, interpretable]
applies_to: [binary_classification, multiclass_classification, classification, baseline]
trust_tier: machine-confirmed
sources:
  - resource: doi:10.1007/978-0-387-84858-7
    title: "Hastie, Tibshirani & Friedman (2009), Elements of Statistical Learning, 2nd ed."
    author: "team:ml-core"
exceptions:
  - id: exc_imbalanced_logistic
    title: Class Imbalance Suppresses Minority Recall
    condition: "Dataset exhibits class imbalance in the classification target"
    override_action: "Override: do not rely on default unweighted Logistic Regression or accuracy alone. Use class_weight='balanced', evaluate PR-AUC/F1/recall, and tune the decision threshold."
    severity: warning
    source:
      resource: doi:10.1007/978-0-387-84858-7
      title: "Hastie, Tibshirani & Friedman (2009), Elements of Statistical Learning, 2nd ed."
  - id: exc_small_row_regularization
    title: High Feature-to-Row Ratio Causes Unstable Coefficients
    condition: "Small sample size (< 200 rows) or high dimensionality relative to rows"
    override_action: "Override: apply L2 (Ridge) or L1 (Lasso) regularization and verify no unscaled or perfectly collinear predictors remain."
    severity: warning
    source:
      resource: doi:10.1007/978-0-387-84858-7
      title: "Hastie, Tibshirani & Friedman (2009), Elements of Statistical Learning, 2nd ed."
prerequisites:
  - "Standardize numeric features and one-hot encode nominal columns inside a Pipeline"
  - "Check for multicollinearity among numeric predictors"
---

### Standard Protocol
Logistic Regression models class log-odds as a linear function of predictors, delivering well-calibrated probabilities, fast training, and transparent coefficients. Always establish it as the first classification baseline before escalating to ensembles.
