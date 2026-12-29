# Data quality
Missing cells: 0.0% of the table. Duplicate rows: 8.0%.
Quality score from the quality engine: 56 out of 100.

## Detected problems
### Dataset size
Severity: warning. Affects: modeling.
300 rows is a modest sample. Keep models simple and validate carefully.
Columns: whole table

### Duplicate rows
Severity: warning. Affects: preprocessing.
24 rows (8.0%) are exact duplicates. Duplicates can skew statistics and should usually be removed.
Columns: whole table

### Identifier / leakage columns
Severity: warning. Affects: modeling.
2 columns are affected by this issue. Most severe: 'x1' has 275 unique values, close to one per row. Identifiers carry leakage risk and should be excluded from features.
Columns: x1, x2

### Multicollinearity
Severity: warning. Affects: modeling.
1 feature pair(s) have |correlation| >= 0.9 (e.g. x1-x2 (0.999)). Correlated features inflate variance in linear models; consider dropping or combining them.
Columns: x1, x2

### Outliers
Severity: warning. Affects: modeling.
19 values (6.3%) fall outside the interquartile range. Outlier-robust models or treatment are advised.
Columns: target

### Skewed distributions
Severity: info. Affects: preprocessing.
'target' has skewness 2.61. A log or power transform can help scale-sensitive models.
Columns: target
