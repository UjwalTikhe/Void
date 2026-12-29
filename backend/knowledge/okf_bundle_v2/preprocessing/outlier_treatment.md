---
id: rule_outlier_treatment
type: Preprocessing Rule
title: Outlier Detection & IQR Treatment
description: Identify and handle extreme numerical observations that distort averages, gradients, and regression fits.
tags: [preprocessing, outliers, iqr, clipping, winsorization, anomalies]
applies_to: [regression, classification, clustering, numerical]
trust_tier: machine-confirmed
sources:
  - resource: doi:10.1007/978-0-387-84858-7
    title: "Hastie, Tibshirani & Friedman (2009), Elements of Statistical Learning, 2nd ed."
    author: "team:ml-core"
exceptions:
  - id: exc_skewed_rare_events_do_not_clip
    title: Genuine Rare Events & Heavy-Tail Targets
    condition: "Extreme values represent real high-value/fraud/failure events or severe skewness"
    override_action: "Override: do not blindly drop or IQR-clip rare extremes in fraud, churn, medical risk, or revenue datasets. Removing real extremes hides the exact cases stakeholders care about. Inspect marked points first, flag measurement errors vs. real events, and prefer log1p transforms, Huber loss, or robust tree models."
    severity: critical
    source:
      resource: doi:10.1007/978-0-387-84858-7
      title: "Hastie, Tibshirani & Friedman (2009), Elements of Statistical Learning, 2nd ed."
prerequisites:
  - "Inspect extreme points visually (scatter/box plot) before deleting or clipping rows"
  - "Compute IQR bounds only from the training split"
---

### Standard Protocol
Values outside `[Q1 - 1.5 * IQR, Q3 + 1.5 * IQR]` are flagged as IQR outliers. When extreme points are verified data-entry errors or sensor spikes, cap (Winsorize) or remove them; otherwise preserve them with a flag column or robust transformation.
