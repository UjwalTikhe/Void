# Dataset overview
File: test_synth_imbalance_leakage.csv
1,000 rows and 5 columns.
Missing cells: 0.0%. Duplicate rows: 0.0% (0).

## Column types
- Numerical (2): transaction_amount, account_tenure_months
- Categorical (2): merchant_cat, final_resolution
- Datetime (0): none
- Boolean (1): is_fraud
- Text (0): none
- Id (0): none

## Data dictionary
| Column | Type | Missing | Unique | Examples |
| --- | --- | --- | --- | --- |
| transaction_amount | numerical | 0.0% | 983 | 24.61, 57.81, 100.27 |
| account_tenure_months | numerical | 0.0% | 119 | 104, 86, 45 |
| merchant_cat | categorical | 0.0% | 4 | travel, grocery, electronics |
| final_resolution | categorical | 0.0% | 2 | cleared, fraud_confirmed |
| is_fraud | boolean | 0.0% | 2 | 0, 1 |