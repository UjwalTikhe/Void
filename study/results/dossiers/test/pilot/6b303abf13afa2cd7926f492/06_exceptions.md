# Exceptions that apply to this dataset
Rules from the reviewed knowledge bundle whose exceptions this dataset triggers.

## Tree Ensembles Are Scale-Invariant
Severity: info. Rule it overrides: Feature Scaling & Standardization.
Why it applies here: Tree-based model (Decision Tree, Random Forest, or Boosting) is recommended or queried
What to do instead: Override: skip StandardScaler/MinMaxScaler for pure tree-based models. Split thresholds depend only on feature ordering, so scaling adds complexity without helping accuracy. Keep scaling only for Linear/Logistic Regression, SVM, KNN, MLP, PCA, and K-Means.
Source: ML Architecture Guide - Section 4: Scale-Invariant Estimators (p. 9)