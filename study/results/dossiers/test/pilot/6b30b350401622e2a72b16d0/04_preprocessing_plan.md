# Preprocessing plan
Steps in the order the preprocessing engine recommends them.

## 1. Drop identifier / constant columns
Columns: transaction_amount
Why: Identifier and constant columns carry no generalizable signal and risk leakage or inflate dimensionality without adding information.
Resolves: leakage
Settings: keep=False

## 2. One-hot encode low-cardinality columns
Columns: merchant_cat, final_resolution
Why: One-hot encoding represents each category level as its own binary feature, which linear and distance-based models require.
Resolves: high_cardinality
Settings: method=one_hot

## 3. Apply a skew-reducing transform
Columns: transaction_amount
Why: A signed log transform (sign(x) * log1p(|x|)) reduces the influence of long tails for scale-sensitive models.
Resolves: skewness
Settings: method=signed_log1p

## 4. Clip extreme outliers
Columns: transaction_amount
Why: Clipping values to the 1.5x interquartile range fences limits the influence of extreme values while preserving the bulk of the data.
Resolves: outliers
Settings: method=iqr_clip

## 5. Scale numerical features (robust scaler)
Columns: transaction_amount, account_tenure_months
Why: Scaling puts numerical features on a comparable range, which distance- and gradient-based models (logistic regression, SVM, k-NN, k-Means, PCA, neural networks) require to perform well.
Resolves: data_volume
Settings: method=robust

## 6. Counter class imbalance
Columns: whole table
Why: The least common class of 'is_fraud' is only 2.0% of labeled rows (2 classes). Use class weights, resampling, or adjusted decision thresholds so the minority class is not ignored.
Resolves: class_imbalance
Settings: strategies=['class_weight', 'resampling', 'threshold_tuning']