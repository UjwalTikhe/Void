# Data quality
Missing cells: 5.0% of the table. Duplicate rows: 0.0%.
Quality score from the quality engine: 77 out of 100.

## Detected problems
### Class imbalance
Severity: warning. Affects: modeling.
The least common class of 'target' is only 5.0% of labeled rows (2 classes). Use class weights, resampling, or adjusted decision thresholds so the minority class is not ignored.
Columns: target

### Identifier / leakage columns
Severity: warning. Affects: modeling.
'event_date' has 500 unique values, close to one per row. Identifiers carry leakage risk and should be excluded from features.
Columns: event_date

### Missing values
Severity: warning. Affects: preprocessing.
25.0% of values in 'income' are missing (125 rows). Imputation is recommended before modeling.
Columns: income

### Skewed distributions
Severity: info. Affects: preprocessing.
'income' has skewness 2.56. A log or power transform can help scale-sensitive models.
Columns: income
