# Data quality
Missing cells: 0.0% of the table. Duplicate rows: 0.0%.
Quality score from the quality engine: 61 out of 100.

## Detected problems
### High-cardinality categories
Severity: warning. Affects: preprocessing.
'zip_code' has 80 distinct categories. One-hot encoding would add many dimensions; consider frequency/target encoding or grouping rare levels.
Columns: zip_code

### Identifier / leakage columns
Severity: warning. Affects: modeling.
2 columns are affected by this issue. Most severe: 'sqft' has 592 unique values, close to one per row. Identifiers carry leakage risk and should be excluded from features.
Columns: area_sqm, sqft

### Multicollinearity
Severity: warning. Affects: modeling.
1 feature pair(s) have |correlation| >= 0.9 (e.g. sqft-area_sqm (0.999)). Correlated features inflate variance in linear models; consider dropping or combining them.
Columns: area_sqm, sqft

### Outliers
Severity: warning. Affects: modeling.
56 values (9.3%) fall outside the interquartile range. Outlier-robust models or treatment are advised.
Columns: price

### Small sensitive groups in the data
Severity: info. Affects: fairness.
The smallest group of 'zip_code' is only 0.3% of rows, so any per-group analysis will be unreliable.
Columns: zip_code

### Skewed distributions
Severity: info. Affects: preprocessing.
'price' has skewness 6.94. A log or power transform can help scale-sensitive models.
Columns: price


## Fairness findings
- zip_code (representation): The smallest group of 'zip_code' is only 0.3% of rows, so any per-group analysis will be unreliable.

Sensitive attributes: zip_code.