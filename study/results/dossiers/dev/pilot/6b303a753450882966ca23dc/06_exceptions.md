# Exceptions that apply to this dataset
Rules from the reviewed knowledge bundle whose exceptions this dataset triggers.

## Skewness and Outliers Pull K-Means Centroids
Severity: critical. Rule it overrides: K-Means Clustering & Unsupervised Segmentation.
Why it applies here: K-Means centroid distortion risk: severe skewness
What to do instead: Override: do not fit K-Means on raw skewed or outlier-heavy features. Because centroids minimize squared Euclidean distance, a single outlier can hijack an entire cluster. Apply log1p + RobustScaler first, or switch to DBSCAN / Hierarchical clustering.
Source: ML Architecture Guide - Section 4: Non-Spherical & Noisy Clusters (p. 13)

## Class Imbalance Requires Weighted Loss or Thresholding
Severity: warning. Rule it overrides: Gradient Boosted Decision Trees.
Why it applies here: Classification target exhibits severe class imbalance
What to do instead: Override: configure scale_pos_weight or class weighting and evaluate with Precision-Recall AUC rather than overall accuracy.
Source: ML Architecture Guide - Section 4: Boosting Under Skewed Priors (p. 12)

## Severe Target Skewness, Zero-Inflation, or Collinearity (VIF > 5)
Severity: critical. Rule it overrides: Ordinary Least Squares (OLS) & Linear Regression.
Why it applies here: OLS violation: severe skewness (> 1.5)
What to do instead: Override: do not fit standard OLS linear regression. Standard OLS will fail Gaussian residual assumptions, yielding invalid confidence intervals and poor calibration. Apply a log1p or Box-Cox transformation, switch to a Tweedie/Poisson GLM, or enforce Ridge (L2) / Lasso (L1) regularization.
Source: ML Architecture Guide - Section 3: Violations of Gauss-Markov Assumptions (p. 7)

## Class Imbalance Suppresses Minority Recall
Severity: warning. Rule it overrides: Logistic Regression Baseline.
Why it applies here: Classification target exhibits severe class imbalance
What to do instead: Override: do not rely on default unweighted Logistic Regression or accuracy alone. Use class_weight='balanced', evaluate PR-AUC/F1/recall, and tune the decision threshold.
Source: ML Architecture Guide - Section 3: Imbalanced Classification (p. 8)

## High-Cardinality Categoricals (> 30 Unique) & Unbalanced Depths
Severity: critical. Rule it overrides: Random Forest Ensemble Modeling.
Why it applies here: Severe class imbalance detected
What to do instead: Override: do not use standard one-hot encoding with Random Forest. One-hot encoding produces ultra-sparse high-dimensional spaces that cause tree splits to disproportionately favor high-cardinality noise. Use target encoding, CatBoost, or LightGBM with native categorical handling.
Source: ML Architecture Guide - Section 5: Tree Splitting Pathologies in High Cardinality (p. 11)

## Random Splits Leak Future Information in Temporal Data
Severity: critical. Rule it overrides: Data Leakage & Train-Test Contamination.
Why it applies here: Dataset has datetime columns, so row order carries information
What to do instead: Override: never use random K-Fold or random train/test split on time-ordered data. Random splitting leaks future observations into training. Use chronological TimeSeriesSplit ordered strictly by timestamp.
Source: ML Architecture Guide - Section 5: Temporal Validation (p. 14)

## Accuracy Paradox Under Class Imbalance
Severity: critical. Rule it overrides: Fairness Auditing & Evaluation Traps.
Why it applies here: Dataset exhibits severe minority class imbalance (accuracy paradox risk)
What to do instead: Override: ignore headline Accuracy -- a trivial majority-class rule looks strong on imbalanced data while missing every minority case. Plan to evaluate using PR-AUC, F1, balanced accuracy, and per-class recall once a model is actually trained.
Source: ML Architecture Guide - Section 6: Metric Selection Traps (p. 17)

## Severe Outliers Corrupt Mean/Std Scaling
Severity: warning. Rule it overrides: Feature Scaling & Standardization.
Why it applies here: Extreme feature skewness detected
What to do instead: Override: do not apply StandardScaler or MinMaxScaler first. Extreme values pull the mean and inflate variance, compressing normal observations into a narrow band. Use RobustScaler (median/IQR) or clip/log1p-transform outliers before scaling.
Source: ML Architecture Guide - Section 4: Outlier-Resistant Conditioning (p. 9)

## Tree Ensembles Are Scale-Invariant
Severity: info. Rule it overrides: Feature Scaling & Standardization.
Why it applies here: Tree-based model (Decision Tree, Random Forest, or Boosting) is recommended or queried
What to do instead: Override: skip StandardScaler/MinMaxScaler for pure tree-based models. Split thresholds depend only on feature ordering, so scaling adds complexity without helping accuracy. Keep scaling only for Linear/Logistic Regression, SVM, KNN, MLP, PCA, and K-Means.
Source: ML Architecture Guide - Section 4: Scale-Invariant Estimators (p. 9)

## High Missingness Rate (> 20%) & MNAR Systematic Distortion
Severity: critical. Rule it overrides: Numerical Missing Value Imputation.
Why it applies here: Dataset/column missingness is 25.0% (exceeds review threshold >= 20.0%)
What to do instead: Override: do not impute with the median or the mean. Median imputation severely collapses variance and injects false certainty. Add a binary MissingIndicator feature, apply a model-based IterativeImputer or KNN imputer, or drop the column if missingness is above 60%.
Source: Data Cleaning Handbook - Chapter 2: Exceptions and Pitfalls of Unconditional Imputation (p. 5)

## Genuine Rare Events & Heavy-Tail Targets
Severity: critical. Rule it overrides: Outlier Detection & IQR Treatment.
Why it applies here: Numeric features or target exhibit severe skewness (|skew| > 1.5)
What to do instead: Override: do not blindly drop or IQR-clip rare extremes in fraud, churn, medical risk, or revenue datasets. Removing real extremes hides the exact cases stakeholders care about. Inspect marked points first, flag measurement errors vs. real events, and prefer log1p transforms, Huber loss, or robust tree models.
Source: ML Architecture Guide - Section 4: When Outliers Are Signal (p. 11)