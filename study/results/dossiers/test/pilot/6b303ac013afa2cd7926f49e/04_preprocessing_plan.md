# Preprocessing plan
Steps in the order the preprocessing engine recommends them.

## 1. Drop identifier / constant columns
Columns: area_sqm, sqft
Why: Identifier and constant columns carry no generalizable signal and risk leakage or inflate dimensionality without adding information.
Resolves: leakage
Settings: keep=False

## 2. Frequency-encode high-cardinality columns
Columns: zip_code
Why: Replacing rare category levels with their observed frequency avoids adding hundreds of one-hot columns.
Resolves: high_cardinality
Settings: method=frequency

## 3. Apply a skew-reducing transform
Columns: price
Why: A signed log transform (sign(x) * log1p(|x|)) reduces the influence of long tails for scale-sensitive models.
Resolves: skewness
Settings: method=signed_log1p

## 4. Clip extreme outliers
Columns: price
Why: Clipping values to the 1.5x interquartile range fences limits the influence of extreme values while preserving the bulk of the data.
Resolves: outliers
Settings: method=iqr_clip

## 5. Scale numerical features (robust scaler)
Columns: sqft, area_sqm, bedrooms, price
Why: Scaling puts numerical features on a comparable range, which distance- and gradient-based models (logistic regression, SVM, k-NN, k-Means, PCA, neural networks) require to perform well.
Resolves: data_volume
Settings: method=robust

## 6. Review sensitive attributes
Columns: zip_code
Why: Sensitive attributes were detected. Decide whether to exclude them from features or keep them and monitor outcomes across groups.
Resolves: fairness
Settings: options=['exclude_from_features', 'keep_and_monitor']