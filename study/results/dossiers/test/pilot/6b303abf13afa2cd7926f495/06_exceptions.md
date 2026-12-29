# Exceptions that apply to this dataset
Rules from the reviewed knowledge bundle whose exceptions this dataset triggers.

## Small Datasets Overfit Boosted Trees Rapidly
Severity: critical. Rule it overrides: Gradient Boosted Decision Trees.
Why it applies here: Sample size is very small (178 rows < 200)
What to do instead: Override: do not default to deep Gradient Boosting on fewer than 200 rows. Sequential error-fitting memorizes noise quickly. Prefer regularized Linear/Logistic Regression or heavily constrained shallow trees with stratified cross-validation.
Source: ML Architecture Guide - Section 4: Low-N Overfitting Risks (p. 12)

## High Feature-to-Row Ratio Causes Unstable Coefficients
Severity: warning. Rule it overrides: Logistic Regression Baseline.
Why it applies here: Sample size is very small (178 rows < 200)
What to do instead: Override: apply L2 (Ridge) or L1 (Lasso) regularization and verify no unscaled or perfectly collinear predictors remain.
Source: ML Architecture Guide - Section 3: Penalized Linear Classification (p. 8)

## Tree Ensembles Are Scale-Invariant
Severity: info. Rule it overrides: Feature Scaling & Standardization.
Why it applies here: Tree-based model (Decision Tree, Random Forest, or Boosting) is recommended or queried
What to do instead: Override: skip StandardScaler/MinMaxScaler for pure tree-based models. Split thresholds depend only on feature ordering, so scaling adds complexity without helping accuracy. Keep scaling only for Linear/Logistic Regression, SVM, KNN, MLP, PCA, and K-Means.
Source: ML Architecture Guide - Section 4: Scale-Invariant Estimators (p. 9)