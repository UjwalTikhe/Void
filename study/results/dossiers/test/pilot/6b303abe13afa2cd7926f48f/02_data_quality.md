# Data quality
Missing cells: 0.0% of the table. Duplicate rows: 0.0%.
Quality score from the quality engine: 0 out of 100.

## Detected problems
### Identifier / leakage columns
Severity: warning. Affects: modeling.
18 columns are affected by this issue. Most severe: 'mean perimeter' has 522 unique values, close to one per row. Identifiers carry leakage risk and should be excluded from features.
Columns: area error, compactness error, concavity error, fractal dimension error, mean area, mean compactness, mean concave points, mean concavity, mean perimeter, perimeter error, radius error, smoothness error, texture error, worst area, worst compactness, worst concavity, worst fractal dimension, worst perimeter

### Multicollinearity
Severity: warning. Affects: modeling.
21 feature pair(s) have |correlation| >= 0.9 (e.g. mean radius-mean perimeter (0.998), mean radius-mean area (0.987), mean radius-worst radius (0.97)). Correlated features inflate variance in linear models; consider dropping or combining them.
Columns: area error, mean area, mean concave points, mean concavity, mean perimeter, mean radius, mean texture, perimeter error, radius error, worst area, worst concave points, worst perimeter, worst radius, worst texture

### Outliers
Severity: warning. Affects: modeling.
5 columns are affected by this issue. Most severe: 38 values (6.7%) fall outside the interquartile range. Outlier-robust models or treatment are advised.
Columns: area error, perimeter error, radius error, smoothness error, worst area

### Skewed distributions
Severity: info. Affects: preprocessing.
7 columns are affected by this issue. Most severe: 'radius error' has skewness 3.09. A log or power transform can help scale-sensitive models.
Columns: area error, concavity error, fractal dimension error, perimeter error, radius error, smoothness error, symmetry error
