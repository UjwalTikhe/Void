# Dataset overview
File: dev_synth_missing_imbalance.csv
500 rows and 5 columns.
Missing cells: 5.0%. Duplicate rows: 0.0% (0).

## Column types
- Numerical (2): age, income
- Categorical (1): region
- Datetime (1): event_date
- Boolean (1): target
- Text (0): none
- Id (0): none

## Data dictionary
| Column | Type | Missing | Unique | Examples |
| --- | --- | --- | --- | --- |
| event_date | datetime | 0.0% | 500 | 2024-01-01, 2024-01-02, 2024-01-03 |
| age | numerical | 0.0% | 52 | 41, 55, 21 |
| income | numerical | 25.0% | 375 | 26661.09, 6910.4, 41636.06 |
| region | categorical | 0.0% | 4 | East, North, West |
| target | boolean | 0.0% | 2 | 0, 1 |