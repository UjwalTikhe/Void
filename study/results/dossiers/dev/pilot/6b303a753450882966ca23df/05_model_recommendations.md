# Model recommendations
No model has been trained on this dataset. These are recommendations with reasons, not measured results, so no accuracy or error figure exists yet.

## 1. Decision Tree Regressor
Category: regression. Match score: 76.8.
- Fits because: Fast to train, suiting fast iteration.
- Watch out: Prone to overfitting on deep trees
- Watch out: Unstable: small data changes alter the structure

## 2. Random Forest Regressor
Category: regression. Match score: 67.2.
- Fits because: Robust to messy data (outliers, imbalance or correlated features).
- Watch out: Less interpretable than a single tree
- Watch out: Slower to train and predict on large datasets

## 3. Linear Regression
Category: regression. Match score: 55.2.
- Fits because: Highly interpretable (score 5/5): Highly interpretable coefficients.
- Watch out: Sensitive to the outliers detected in the data.
- Watch out: Struggles with the correlated feature pairs detected.
- Watch out: Captures only linear relationships
- Watch out: Sensitive to outliers
- Needs first: skew_transform, outlier_treatment

## 4. Gradient Boosting Regressor
Category: regression. Match score: 31.
- Fits because: Strong predictive capacity: Among the best accuracies on tabular data.
- Watch out: Needs at least ~500 rows; this dataset has 300.
- Watch out: Sensitive to the outliers detected in the data.
- Watch out: Sensitive to hyperparameter choices
- Watch out: Slower to train than random forest
- Needs first: outlier_treatment

## How stable this choice is
Stability: moderate. The top choice alternates between Decision Tree Regressor and Random Forest Regressor depending on priority. Both are defensible; pick based on what matters most to you.
- If interpretability_first matters most (interpretability), the top choice becomes Decision Tree Regressor.
- If accuracy_first matters most (accuracy), the top choice becomes Random Forest Regressor.
- If speed_first matters most (speed), the top choice becomes Decision Tree Regressor.
- If robustness_first matters most (robustness), the top choice becomes Decision Tree Regressor.