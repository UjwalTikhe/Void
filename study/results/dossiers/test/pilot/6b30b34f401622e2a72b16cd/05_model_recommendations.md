# Model recommendations
No model has been trained on this dataset. These are recommendations with reasons, not measured results, so no accuracy or error figure exists yet.

## 1. Decision Tree Classifier
Category: classification. Match score: 73.
- Fits because: Fast to train, suiting fast iteration.
- Watch out: Prone to overfitting
- Watch out: Unstable to small data changes

## 2. Naive Bayes
Category: classification. Match score: 73.
- Fits because: Fast to train, suiting fast iteration.
- Watch out: Independence assumption rarely holds
- Watch out: Probability estimates can be poorly calibrated

## 3. Logistic Regression
Category: classification. Match score: 71.2.
- Fits because: Highly interpretable (score 5/5): Highly interpretable coefficients and odds ratios.
- Watch out: Limited to linear decision boundaries
- Watch out: Sensitive to outliers and correlated features
- Needs first: scaling

## 4. Random Forest Classifier
Category: classification. Match score: 52.2.
- Fits because: Robust to messy data (outliers, imbalance or correlated features).
- Watch out: Needs at least ~200 rows; this dataset has 178.
- Watch out: Less interpretable than a single tree
- Watch out: Slower at prediction time with many trees

## 5. k-Nearest Neighbors
Category: classification. Match score: 48.5.
- Fits because: Fast to train, suiting fast iteration.
- Watch out: Needs at least ~200 rows; this dataset has 178.
- Watch out: Slow prediction on large datasets
- Watch out: Sensitive to feature scaling and irrelevant features
- Needs first: scaling

## How stable this choice is
Stability: moderate. The top choice alternates between Logistic Regression and Decision Tree Classifier depending on priority. Both are defensible; pick based on what matters most to you.
- If interpretability_first matters most (interpretability), the top choice becomes Logistic Regression.
- If accuracy_first matters most (accuracy), the top choice becomes Decision Tree Classifier.
- If speed_first matters most (speed), the top choice becomes Decision Tree Classifier.
- If robustness_first matters most (robustness), the top choice becomes Decision Tree Classifier.