# Preprocessing plan
Steps in the order the preprocessing engine recommends them.

## 1. Drop identifier / constant columns
Columns: event_date
Why: Identifier and constant columns carry no generalizable signal and risk leakage or inflate dimensionality without adding information.
Resolves: leakage
Settings: keep=False

## 2. Impute 'income' (median)
Columns: income
Why: 'income' is numeric; median imputation preserves the distribution better than a constant.
Resolves: missing_values
Settings: strategy=median

## 3. One-hot encode low-cardinality columns
Columns: region
Why: One-hot encoding represents each category level as its own binary feature, which linear and distance-based models require.
Resolves: high_cardinality
Settings: method=one_hot

## 4. Apply a skew-reducing transform
Columns: income
Why: A signed log transform (sign(x) * log1p(|x|)) reduces the influence of long tails for scale-sensitive models.
Resolves: skewness
Settings: method=signed_log1p

## 5. Scale numerical features (standard scaler)
Columns: age, income
Why: Scaling puts numerical features on a comparable range, which distance- and gradient-based models (logistic regression, SVM, k-NN, k-Means, PCA, neural networks) require to perform well.
Resolves: data_volume
Settings: method=standard

## 6. Counter class imbalance
Columns: whole table
Why: The least common class of 'target' is only 5.0% of labeled rows (2 classes). Use class weights, resampling, or adjusted decision thresholds so the minority class is not ignored.
Resolves: class_imbalance
Settings: strategies=['class_weight', 'resampling', 'threshold_tuning']