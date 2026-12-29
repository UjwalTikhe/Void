# Preprocessing plan
Steps in the order the preprocessing engine recommends them.

## 1. Remove duplicate rows
Columns: whole table
Why: 24 rows (8.0%) are exact duplicates. Duplicates can skew statistics and should usually be removed.
Resolves: duplicates

## 2. Drop identifier / constant columns
Columns: x1, x2
Why: Identifier and constant columns carry no generalizable signal and risk leakage or inflate dimensionality without adding information.
Resolves: leakage
Settings: keep=False

## 3. Apply a skew-reducing transform
Columns: target
Why: A signed log transform (sign(x) * log1p(|x|)) reduces the influence of long tails for scale-sensitive models.
Resolves: skewness
Settings: method=signed_log1p

## 4. Clip extreme outliers
Columns: target
Why: Clipping values to the 1.5x interquartile range fences limits the influence of extreme values while preserving the bulk of the data.
Resolves: outliers
Settings: method=iqr_clip

## 5. Scale numerical features (robust scaler)
Columns: x1, x2, target
Why: Scaling puts numerical features on a comparable range, which distance- and gradient-based models (logistic regression, SVM, k-NN, k-Means, PCA, neural networks) require to perform well.
Resolves: data_volume
Settings: method=robust