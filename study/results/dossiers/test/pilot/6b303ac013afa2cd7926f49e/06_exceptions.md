# Exceptions that apply to this dataset
Rules from the reviewed knowledge bundle whose exceptions this dataset triggers.

## Skewness and Outliers Pull K-Means Centroids
Severity: critical. Rule it overrides: K-Means Clustering & Unsupervised Segmentation.
Why it applies here: K-Means centroid distortion risk: severe skewness and heavy outliers
What to do instead: Override: do not fit K-Means on raw skewed or outlier-heavy features. Because centroids minimize squared Euclidean distance, a single outlier can hijack an entire cluster. Apply log1p + RobustScaler first, or switch to DBSCAN / Hierarchical clustering.
Source: ML Architecture Guide - Section 4: Non-Spherical & Noisy Clusters (p. 13)

## Severe Target Skewness, Zero-Inflation, or Collinearity (VIF > 5)
Severity: critical. Rule it overrides: Ordinary Least Squares (OLS) & Linear Regression.
Why it applies here: OLS violation: severe skewness (> 1.5); high multicollinearity (max |r|=0.999)
What to do instead: Override: do not fit standard OLS linear regression. Standard OLS will fail Gaussian residual assumptions, yielding invalid confidence intervals and poor calibration. Apply a log1p or Box-Cox transformation, switch to a Tweedie/Poisson GLM, or enforce Ridge (L2) / Lasso (L1) regularization.
Source: ML Architecture Guide - Section 3: Violations of Gauss-Markov Assumptions (p. 7)

## High-Cardinality Categoricals (> 30 Unique) & Unbalanced Depths
Severity: critical. Rule it overrides: Random Forest Ensemble Modeling.
Why it applies here: Categorical column has 80 unique categories (> 30)
What to do instead: Override: do not use standard one-hot encoding with Random Forest. One-hot encoding produces ultra-sparse high-dimensional spaces that cause tree splits to disproportionately favor high-cardinality noise. Use target encoding, CatBoost, or LightGBM with native categorical handling.
Source: ML Architecture Guide - Section 5: Tree Splitting Pathologies in High Cardinality (p. 11)

## High-Cardinality Explosion Under One-Hot Encoding
Severity: warning. Rule it overrides: Categorical Feature Encoding.
Why it applies here: Dataset contains high-cardinality categorical variables (80 unique categories > 50)
What to do instead: Override: do not apply naive One-Hot Encoding. Creating dozens or hundreds of sparse indicator columns causes memory bloat, overfitting, and slow training. Use frequency encoding, rare-level grouping ('Other'), or out-of-fold target encoding fitted strictly inside cross-validation.
Source: ML Architecture Guide - Section 4: High-Cardinality Attributes (p. 10)

## Severe Outliers Corrupt Mean/Std Scaling
Severity: warning. Rule it overrides: Feature Scaling & Standardization.
Why it applies here: Severe outliers detected; extreme feature skewness detected
What to do instead: Override: do not apply StandardScaler or MinMaxScaler first. Extreme values pull the mean and inflate variance, compressing normal observations into a narrow band. Use RobustScaler (median/IQR) or clip/log1p-transform outliers before scaling.
Source: ML Architecture Guide - Section 4: Outlier-Resistant Conditioning (p. 9)

## Tree Ensembles Are Scale-Invariant
Severity: info. Rule it overrides: Feature Scaling & Standardization.
Why it applies here: Tree-based model (Decision Tree, Random Forest, or Boosting) is recommended or queried
What to do instead: Override: skip StandardScaler/MinMaxScaler for pure tree-based models. Split thresholds depend only on feature ordering, so scaling adds complexity without helping accuracy. Keep scaling only for Linear/Logistic Regression, SVM, KNN, MLP, PCA, and K-Means.
Source: ML Architecture Guide - Section 4: Scale-Invariant Estimators (p. 9)

## Genuine Rare Events & Heavy-Tail Targets
Severity: critical. Rule it overrides: Outlier Detection & IQR Treatment.
Why it applies here: Numeric features or target exhibit severe skewness (|skew| > 1.5)
What to do instead: Override: do not blindly drop or IQR-clip rare extremes in fraud, churn, medical risk, or revenue datasets. Removing real extremes hides the exact cases stakeholders care about. Inspect marked points first, flag measurement errors vs. real events, and prefer log1p transforms, Huber loss, or robust tree models.
Source: ML Architecture Guide - Section 4: When Outliers Are Signal (p. 11)