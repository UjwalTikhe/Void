# Target and task
Target column: is_fraud
Problem type: binary classification
Chosen by: target detection
Stated requirement: Predict is_fraud (binary classification).

## Why this target
| Column | Task | Score | Reasons |
| --- | --- | --- | --- |
| is_fraud | binary classification | 85 | binary outcome (two classes); name strongly suggests an outcome column; class count is well suited for classification |
| transaction_amount | regression | 50 | continuous numeric values (regression); name suggests a measurable outcome |
| final_resolution | binary classification | 45 | two distinct classes; class count is well suited for classification |
| merchant_cat | multiclass classification | 30 | 4 classes (multiclass); class count is well suited for classification |
| account_tenure_months | regression | 20 | continuous numeric values (regression) |

## Target column statistics
Type: boolean. Distinct values: 2. Missing: 0.0%.