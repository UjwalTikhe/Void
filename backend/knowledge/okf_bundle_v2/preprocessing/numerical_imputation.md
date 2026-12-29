---
id: rule_numerical_imputation
type: Preprocessing Standard
title: Numerical Missing Value Imputation
description: Standard methodology for handling missing numerical cells in tabular datasets.
tags: [preprocessing, missing-values, imputation, data-cleaning]
applies_to: [numerical, missingness, cleaning]
trust_tier: machine-confirmed
sources:
  - resource: doi:10.1002/9781119482260
    title: "Little & Rubin (2019), Statistical Analysis with Missing Data, 3rd ed."
    author: "team:data-science"
exceptions:
  - id: exc_mnar_and_high_missingness
    title: High Missingness Rate (> 20%) & MNAR Systematic Distortion
    condition: "Column missing cells percentage > 20% OR values are Missing Not at Random (MNAR)"
    override_action: "Override: do not impute with the median or the mean. Median imputation severely collapses variance and injects false certainty. Add a binary MissingIndicator feature, apply a model-based IterativeImputer or KNN imputer, or drop the column if missingness is above 60%."
    severity: critical
    source:
      resource: doi:10.1002/9781119482260
      title: "Little & Rubin (2019), Statistical Analysis with Missing Data, 3rd ed."
prerequisites:
  - "Inspect missingness mechanism (MCAR vs MAR vs MNAR)"
  - "Verify whether missing values denote a meaningful zero or null state (e.g. absence of event)"
---

### Standard Protocol
When numerical features have isolated missing entries (< 5% of total rows) under a Missing Completely at Random (MCAR) pattern, impute using the **median** (for skewed distributions) or **mean** (for strictly normal distributions).

This preserves sample size without changing the central tendency of the feature column.
