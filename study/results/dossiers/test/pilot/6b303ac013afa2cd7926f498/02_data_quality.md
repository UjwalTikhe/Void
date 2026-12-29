# Data quality
Missing cells: 0.0% of the table. Duplicate rows: 0.0%.
Quality score from the quality engine: 69 out of 100.

## Detected problems
### Class imbalance
Severity: critical. Affects: modeling.
The least common class of 'is_fraud' is only 2.0% of labeled rows (2 classes). Use class weights, resampling, or adjusted decision thresholds so the minority class is not ignored.
Columns: is_fraud

### Identifier / leakage columns
Severity: warning. Affects: modeling.
'transaction_amount' has 983 unique values, close to one per row. Identifiers carry leakage risk and should be excluded from features.
Columns: transaction_amount

### Outliers
Severity: warning. Affects: modeling.
102 values (10.2%) fall outside the interquartile range. Outlier-robust models or treatment are advised.
Columns: transaction_amount

### Skewed distributions
Severity: info. Affects: preprocessing.
'transaction_amount' has skewness 5.56. A log or power transform can help scale-sensitive models.
Columns: transaction_amount
