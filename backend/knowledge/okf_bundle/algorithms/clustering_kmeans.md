---
id: rule_clustering_kmeans
type: Algorithm Rule
title: K-Means Clustering & Unsupervised Segmentation
description: Partition unlabeled numeric observations into K compact spherical clusters for segmentation and EDA.
tags: [algorithms, clustering, kmeans, unsupervised, dbscan, segmentation]
applies_to: [clustering, unsupervised, numerical]
trust_tier: human-reviewed
sources:
  - resource: guidelines/ml_architecture_guide.pdf
    page: 6
    title: "ML Architecture Guide - Section 2: Unsupervised Segmentation"
    author: "team:ml-core"
exceptions:
  - id: exc_skew_outliers_kmeans
    title: Skewness and Outliers Pull K-Means Centroids
    condition: "Numeric features have severe skewness or outliers"
    override_action: "Override: do not fit K-Means on raw skewed or outlier-heavy features. Because centroids minimize squared Euclidean distance, a single outlier can hijack an entire cluster. Apply log1p + RobustScaler first, or switch to DBSCAN / Hierarchical clustering."
    severity: critical
    source:
      resource: guidelines/ml_architecture_guide.pdf
      page: 13
      title: "ML Architecture Guide - Section 4: Non-Spherical & Noisy Clusters"
prerequisites:
  - "Standardize or robustly scale all numeric features before clustering"
  - "Drop ID columns and high-cardinality text before computing distances"
---

### Standard Protocol
K-Means assigns each point to its nearest centroid across K clusters. Use elbow inertia and silhouette score to guide K, and remember that categorical attributes must be encoded carefully or handled with mixed-type clustering alternatives.
