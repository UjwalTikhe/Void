# Target and task
Target column: churn
Problem type: binary classification
Chosen by: target detection
Stated requirement: Predict churn (binary classification).

## Why this target
| Column | Task | Score | Reasons |
| --- | --- | --- | --- |
| churn | binary classification | 85 | binary outcome (two classes); name strongly suggests an outcome column; class count is well suited for classification |
| credit_score | regression | 50 | continuous numeric values (regression); name suggests a measurable outcome |
| annual_income | regression | 40 | continuous numeric values (regression); name suggests a measurable outcome; elevated missingness (26.5%) lowers confidence |
| segment | multiclass classification | 30 | 3 classes (multiclass); class count is well suited for classification |

## Target column statistics
Type: boolean. Distinct values: 2. Missing: 0.0%.