---
id: rule_linear_regression
type: Algorithm Rule
title: Ordinary Least Squares (OLS) & Linear Regression
description: Transparent baseline regression modeling for continuous quantitative targets.
tags: [algorithms, regression, linear-models, baseline]
applies_to: [regression, continuous, baseline]
trust_tier: machine-confirmed
sources:
  - resource: doi:10.1007/978-0-387-84858-7
    title: "Hastie, Tibshirani & Friedman (2009), Elements of Statistical Learning, 2nd ed."
    author: "team:ml-core"
exceptions:
  - id: exc_skewed_and_multicollinear
    title: Severe Target Skewness, Zero-Inflation, or Collinearity (VIF > 5)
    condition: "Target skewness > 1.5, target has zero-inflation, OR features exhibit high multicollinearity"
    override_action: "Override: do not fit standard OLS linear regression. Standard OLS will fail Gaussian residual assumptions, yielding invalid confidence intervals and poor calibration. Apply a log1p or Box-Cox transformation, switch to a Tweedie/Poisson GLM, or enforce Ridge (L2) / Lasso (L1) regularization."
    severity: critical
    source:
      resource: doi:10.1007/978-0-387-84858-7
      title: "Hastie, Tibshirani & Friedman (2009), Elements of Statistical Learning, 2nd ed."
prerequisites:
  - "Check target distribution for skewness and zero-inflation"
  - "Compute Variance Inflation Factor (VIF) or correlation matrix across predictors"
  - "Ensure all predictors are standardized prior to penalized regression"
---

### Standard Protocol
Linear Regression calculates the best-fitting straight line (hyperplane) that minimizes the sum of squared differences between observed values and predictions.

Use as the first baseline for any continuous prediction task. It offers unmatched interpretability, coefficients directly map to feature importances, and inference is computed in microseconds.
