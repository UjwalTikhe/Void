# Dataset overview
File: test_synth_temporal_missing_dup.csv
400 rows and 5 columns.
Missing cells: 5.3%. Duplicate rows: 8.0% (32).

## Column types
- Numerical (2): annual_income, credit_score
- Categorical (1): segment
- Datetime (1): order_date
- Boolean (1): churn
- Text (0): none
- Id (0): none

## Data dictionary
| Column | Type | Missing | Unique | Examples |
| --- | --- | --- | --- | --- |
| order_date | datetime | 0.0% | 368 | 2023-01-01, 2023-01-02, 2023-01-03 |
| annual_income | numerical | 26.5% | 273 | 89169.54, 21989.17, 46551.39 |
| credit_score | numerical | 0.0% | 333 | 683.7, 710.5, 537.8 |
| segment | categorical | 0.0% | 3 | pro, basic, plus |
| churn | boolean | 0.0% | 2 | 0, 1 |