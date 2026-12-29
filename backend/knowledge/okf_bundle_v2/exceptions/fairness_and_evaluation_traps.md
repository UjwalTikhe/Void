---
id: rule_fairness_and_evaluation
type: Exception Rule
title: Fairness Auditing & Evaluation Traps
description: Protect against demographic disparity, cleaning-induced bias, and misleading metrics before model training.
tags: [exceptions, fairness, bias, demographic-parity, evaluation, metrics, accuracy-paradox]
applies_to: [classification, regression, fairness, evaluation]
trust_tier: machine-confirmed
sources:
  - resource: doi:10.1371/journal.pone.0118432
    title: "Saito & Rehmsmeier (2015), Precision-Recall Plot on Imbalanced Datasets, PLOS ONE 10(3)"
    author: "team:ml-core"
exceptions:
  - id: exc_missingness_skew_fairness
    title: Subgroup Missingness Disparity Causes Cleaning-Induced Bias
    condition: "Dataset has high missingness (> 20%) affecting sensitive demographic attributes"
    override_action: "Override: do not blindly drop rows with missing values or apply global mean/mode imputation before auditing missingness by subgroup. Dropping or imputing unevenly can erase minority groups and amplify demographic disparity."
    severity: critical
    source:
      resource: doi:10.1371/journal.pone.0118432
      title: "Saito & Rehmsmeier (2015), Precision-Recall Plot on Imbalanced Datasets, PLOS ONE 10(3)"
  - id: exc_imbalance_accuracy_paradox
    title: Accuracy Paradox Under Class Imbalance
    condition: "Dataset has severe class imbalance"
    override_action: "Override: ignore headline Accuracy -- a trivial majority-class rule looks strong on imbalanced data while missing every minority case. Plan to evaluate using PR-AUC, F1, balanced accuracy, and per-class recall once a model is actually trained."
    severity: critical
    source:
      resource: doi:10.1371/journal.pone.0118432
      title: "Saito & Rehmsmeier (2015), Precision-Recall Plot on Imbalanced Datasets, PLOS ONE 10(3)"
prerequisites:
  - "Audit sensitive attributes (gender, age, race, postal code, etc.) for representation and outcome disparity"
  - "Never report or fabricate evaluation metrics before a model has actually been trained"
---

### Standard Protocol
Pre-modeling fairness auditing checks representation (`< 5%` group share), outcome disparity across groups, and target-missingness skew. Because DataMentor AI does not train models, it reports pre-modeling audit findings and metric recommendations only -- never fabricated `Accuracy`, `F1`, or `RMSE` values.
