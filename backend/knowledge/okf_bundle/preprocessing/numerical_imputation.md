---
id: rule_numerical_imputation
type: Preprocessing Standard
title: Numerical Missing Value Imputation
description: Standard methodology for handling missing numerical cells in tabular datasets.
tags: [preprocessing, missing-values, imputation, data-cleaning]
applies_to: [numerical, missingness, cleaning]
trust_tier: human-reviewed
sources:
  - resource: guidelines/data_cleaning_guide.pdf
    page: 2
    title: "Data Cleaning Handbook - Chapter 2: Central Tendency Imputation"
    author: "team:data-science"
exceptions:
  - id: exc_mnar_and_high_missingness
    title: High Missingness Rate (> 20%) & MNAR Systematic Distortion
    condition: "Column missing cells percentage > 20% OR values are Missing Not at Random (MNAR)"
    override_action: "Override: do not impute with the median or the mean. Median imputation severely collapses variance and injects false certainty. Add a binary MissingIndicator feature, apply a model-based IterativeImputer or KNN imputer, or drop the column if missingness is above 60%."
    severity: critical
    source:
      resource: guidelines/data_cleaning_guide.pdf
      page: 5
      title: "Data Cleaning Handbook - Chapter 2: Exceptions and Pitfalls of Unconditional Imputation"
prerequisites:
  - "Inspect missingness mechanism (MCAR vs MAR vs MNAR)"
  - "Verify whether missing values denote a meaningful zero or null state (e.g. absence of event)"
---

### Standard Protocol
When numerical features have isolated missing entries (< 5% of total rows) under a Missing Completely at Random (MCAR) pattern, impute using the **median** (for skewed distributions) or **mean** (for strictly normal distributions).

This preserves sample size without changing the central tendency of the feature column.
