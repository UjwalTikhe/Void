# Preprocessing plan
Steps in the order the preprocessing engine recommends them.

## 1. Remove duplicate rows
Columns: whole table
Why: 32 rows (8.0%) are exact duplicates. Duplicates can skew statistics and should usually be removed.
Resolves: duplicates

## 2. Drop identifier / constant columns
Columns: order_date
Why: Identifier and constant columns carry no generalizable signal and risk leakage or inflate dimensionality without adding information.
Resolves: leakage
Settings: keep=False

## 3. Impute 'annual_income' (mean)
Columns: annual_income
Why: 'annual_income' is numeric and roughly symmetric; mean imputation is stable.
Resolves: missing_values
Settings: strategy=mean

## 4. One-hot encode low-cardinality columns
Columns: segment
Why: One-hot encoding represents each category level as its own binary feature, which linear and distance-based models require.
Resolves: high_cardinality
Settings: method=one_hot

## 5. Scale numerical features (standard scaler)
Columns: annual_income, credit_score
Why: Scaling puts numerical features on a comparable range, which distance- and gradient-based models (logistic regression, SVM, k-NN, k-Means, PCA, neural networks) require to perform well.
Resolves: data_volume
Settings: method=standard

## 6. Counter class imbalance
Columns: whole table
Why: The least common class of 'churn' is only 17.8% of labeled rows (2 classes). Use class weights, resampling, or adjusted decision thresholds so the minority class is not ignored.
Resolves: class_imbalance
Settings: strategies=['class_weight', 'resampling', 'threshold_tuning']