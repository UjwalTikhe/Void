# Model recommendations
No model has been trained on this dataset. These are recommendations with reasons, not measured results, so no accuracy or error figure exists yet.

## 1. Naive Bayes
Category: classification. Match score: 83.
- Fits because: Fast to train, suiting fast iteration.
- Fits because: Dataset size (1000 rows) is more than sufficient.
- Fits because: Handles categorical features natively.
- Watch out: Independence assumption rarely holds
- Watch out: Probability estimates can be poorly calibrated
- Needs first: encoding

## 2. Logistic Regression
Category: classification. Match score: 65.2.
- Fits because: Highly interpretable (score 5/5): Highly interpretable coefficients and odds ratios.
- Fits because: Dataset size (1000 rows) is more than sufficient.
- Watch out: Requires categorical columns to be encoded first.
- Watch out: Sensitive to the outliers detected in the data.
- Watch out: Limited to linear decision boundaries
- Watch out: Sensitive to outliers and correlated features
- Needs first: encoding, scaling, skew_transform, outlier_treatment

## 3. Decision Tree Classifier
Category: classification. Match score: 65.
- Fits because: Fast to train, suiting fast iteration.
- Fits because: Dataset size (1000 rows) is more than sufficient.
- Watch out: Requires categorical columns to be encoded first.
- Watch out: Sensitive to the class imbalance detected in the target.
- Watch out: Prone to overfitting
- Watch out: Unstable to small data changes
- Needs first: encoding

## 4. Random Forest Classifier
Category: classification. Match score: 64.2.
- Fits because: Robust to messy data (outliers, imbalance or correlated features).
- Watch out: Requires categorical columns to be encoded first.
- Watch out: Less interpretable than a single tree
- Watch out: Slower at prediction time with many trees
- Needs first: encoding, imbalance_handling

## 5. Support Vector Machine (SVM)
Category: classification. Match score: 44.
- Fits because: Strong predictive capacity: Effective in high-dimensional spaces.
- Watch out: Requires categorical columns to be encoded first.
- Watch out: Sensitive to the outliers detected in the data.
- Watch out: Requires feature scaling
- Watch out: Slow to train on large datasets
- Needs first: encoding, scaling, outlier_treatment

## How stable this choice is
Stability: stable. Naive Bayes stays the top recommendation under every priority, so the choice is robust to how you weigh the trade-offs.
- If interpretability_first matters most (interpretability), the top choice becomes Naive Bayes.
- If accuracy_first matters most (accuracy), the top choice becomes Naive Bayes.
- If speed_first matters most (speed), the top choice becomes Naive Bayes.
- If robustness_first matters most (robustness), the top choice becomes Naive Bayes.