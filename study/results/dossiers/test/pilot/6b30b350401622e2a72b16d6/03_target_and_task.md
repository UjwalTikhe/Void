# Target and task
Target column: price
Problem type: regression
Chosen by: target detection
Stated requirement: Predict price (regression).

## Why this target
| Column | Task | Score | Reasons |
| --- | --- | --- | --- |
| price | regression | 50 | continuous numeric values (regression); name suggests a measurable outcome |
| sqft | regression | 20 | continuous numeric values (regression) |
| area_sqm | regression | 20 | continuous numeric values (regression) |
| bedrooms | regression | 12 | only 5 distinct values for a numeric column |
| zip_code | multiclass classification | 5 | 80 classes is high for a multiclass target |

## Target column statistics
Type: numerical. Distinct values: 600. Missing: 0.0%.
Min 4903, median 7.764e+04, mean 1.371e+05, max 3.015e+06, skewness 6.936.