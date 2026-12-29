---
id: rule_linear_regression
type: Algorithm Rule
title: Ordinary Least Squares (OLS) & Linear Regression
description: Transparent baseline regression modeling for continuous quantitative targets.
tags: [algorithms, regression, linear-models, baseline]
applies_to: [regression, continuous, baseline]
trust_tier: human-reviewed
sources:
  - resource: guidelines/ml_architecture_guide.pdf
    page: 2
    title: "ML Architecture Guide - Section 1: Standard Continuous Baselines"
    author: "team:ml-core"
exceptions:
  - id: exc_skewed_and_multicollinear
    title: Severe Target Skewness, Zero-Inflation, or Collinearity (VIF > 5)
    condition: "Target skewness > 1.5, target has zero-inflation, OR features exhibit high multicollinearity"
    override_action: "Override: do not fit standard OLS linear regression. Standard OLS will fail Gaussian residual assumptions, yielding invalid confidence intervals and poor calibration. Apply a log1p or Box-Cox transformation, switch to a Tweedie/Poisson GLM, or enforce Ridge (L2) / Lasso (L1) regularization."
    severity: critical
    source:
      resource: guidelines/ml_architecture_guide.pdf
      page: 7
      title: "ML Architecture Guide - Section 3: Violations of Gauss-Markov Assumptions"
prerequisites:
  - "Check target distribution for skewness and zero-inflation"
  - "Compute Variance Inflation Factor (VIF) or correlation matrix across predictors"
  - "Ensure all predictors are standardized prior to penalized regression"
---

### Standard Protocol
Linear Regression calculates the best-fitting straight line (hyperplane) that minimizes the sum of squared differences between observed values and predictions.

Use as the first baseline for any continuous prediction task. It offers unmatched interpretability, coefficients directly map to feature importances, and inference is computed in microseconds.
