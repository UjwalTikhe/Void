# Data quality
Missing cells: 5.3% of the table. Duplicate rows: 8.0%.
Quality score from the quality engine: 65 out of 100.

## Detected problems
### Class imbalance
Severity: warning. Affects: modeling.
The least common class of 'churn' is only 17.8% of labeled rows (2 classes). Use class weights, resampling, or adjusted decision thresholds so the minority class is not ignored.
Columns: churn

### Dataset size
Severity: warning. Affects: modeling.
400 rows is a modest sample. Keep models simple and validate carefully.
Columns: whole table

### Duplicate rows
Severity: warning. Affects: preprocessing.
32 rows (8.0%) are exact duplicates. Duplicates can skew statistics and should usually be removed.
Columns: whole table

### Identifier / leakage columns
Severity: warning. Affects: modeling.
'order_date' has 368 unique values, close to one per row. Identifiers carry leakage risk and should be excluded from features.
Columns: order_date

### Missing values
Severity: warning. Affects: preprocessing.
26.5% of values in 'annual_income' are missing (106 rows). Imputation is recommended before modeling.
Columns: annual_income
