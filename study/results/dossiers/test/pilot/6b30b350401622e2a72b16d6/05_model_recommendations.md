# Model recommendations
No model has been trained on this dataset. These are recommendations with reasons, not measured results, so no accuracy or error figure exists yet.

## 1. Decision Tree Regressor
Category: regression. Match score: 73.8.
- Fits because: Fast to train, suiting fast iteration.
- Watch out: Requires categorical columns to be encoded first.
- Watch out: Prone to overfitting on deep trees
- Watch out: Unstable: small data changes alter the structure
- Needs first: encoding

## 2. Random Forest Regressor
Category: regression. Match score: 64.2.
- Fits because: Robust to messy data (outliers, imbalance or correlated features).
- Watch out: Requires categorical columns to be encoded first.
- Watch out: Less interpretable than a single tree
- Watch out: Slower to train and predict on large datasets
- Needs first: encoding

## 3. Linear Regression
Category: regression. Match score: 57.2.
- Fits because: Highly interpretable (score 5/5): Highly interpretable coefficients.
- Fits because: Dataset size (600 rows) is more than sufficient.
- Watch out: Requires categorical columns to be encoded first.
- Watch out: Sensitive to the outliers detected in the data.
- Watch out: Struggles with the correlated feature pairs detected.
- Watch out: Captures only linear relationships
- Watch out: Sensitive to outliers
- Needs first: encoding, skew_transform, outlier_treatment

## 4. Gradient Boosting Regressor
Category: regression. Match score: 43.
- Fits because: Strong predictive capacity: Among the best accuracies on tabular data.
- Watch out: Requires categorical columns to be encoded first.
- Watch out: Sensitive to the outliers detected in the data.
- Watch out: Sensitive to hyperparameter choices
- Watch out: Slower to train than random forest
- Needs first: encoding, outlier_treatment

## How stable this choice is
Stability: moderate. The top choice alternates between Decision Tree Regressor and Random Forest Regressor depending on priority. Both are defensible; pick based on what matters most to you.
- If interpretability_first matters most (interpretability), the top choice becomes Decision Tree Regressor.
- If accuracy_first matters most (accuracy), the top choice becomes Random Forest Regressor.
- If speed_first matters most (speed), the top choice becomes Decision Tree Regressor.
- If robustness_first matters most (robustness), the top choice becomes Decision Tree Regressor.