# Model recommendations
No model has been trained on this dataset. These are recommendations with reasons, not measured results, so no accuracy or error figure exists yet.

## 1. Naive Bayes
Category: classification. Match score: 78.
- Fits because: Fast to train, suiting fast iteration.
- Fits because: Handles categorical features natively.
- Watch out: Independence assumption rarely holds
- Watch out: Probability estimates can be poorly calibrated
- Needs first: imputation, encoding

## 2. Logistic Regression
Category: classification. Match score: 68.2.
- Fits because: Highly interpretable (score 5/5): Highly interpretable coefficients and odds ratios.
- Watch out: Requires categorical columns to be encoded first.
- Watch out: Limited to linear decision boundaries
- Watch out: Sensitive to outliers and correlated features
- Needs first: imputation, encoding, scaling

## 3. Random Forest Classifier
Category: classification. Match score: 64.2.
- Fits because: Robust to messy data (outliers, imbalance or correlated features).
- Watch out: Requires categorical columns to be encoded first.
- Watch out: Less interpretable than a single tree
- Watch out: Slower at prediction time with many trees
- Needs first: imputation, encoding, imbalance_handling

## 4. Decision Tree Classifier
Category: classification. Match score: 60.
- Fits because: Fast to train, suiting fast iteration.
- Watch out: Requires categorical columns to be encoded first.
- Watch out: Sensitive to the class imbalance detected in the target.
- Watch out: Prone to overfitting
- Watch out: Unstable to small data changes
- Needs first: imputation, encoding

## 5. k-Nearest Neighbors
Category: classification. Match score: 50.5.
- Fits because: Fast to train, suiting fast iteration.
- Watch out: Requires categorical columns to be encoded first.
- Watch out: Sensitive to the class imbalance detected in the target.
- Watch out: Slow prediction on large datasets
- Watch out: Sensitive to feature scaling and irrelevant features
- Needs first: imputation, encoding, scaling, imbalance_handling

## How stable this choice is
Stability: moderate. The top choice alternates between Naive Bayes and Random Forest Classifier depending on priority. Both are defensible; pick based on what matters most to you.
- If interpretability_first matters most (interpretability), the top choice becomes Naive Bayes.
- If accuracy_first matters most (accuracy), the top choice becomes Random Forest Classifier.
- If speed_first matters most (speed), the top choice becomes Naive Bayes.
- If robustness_first matters most (robustness), the top choice becomes Naive Bayes.