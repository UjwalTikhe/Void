# Preprocessing plan
Steps in the order the preprocessing engine recommends them.

## 1. Scale numerical features (standard scaler)
Columns: age, sex, bmi, bp, s1, s2, s3, s4, s5, s6, target
Why: Scaling puts numerical features on a comparable range, which distance- and gradient-based models (logistic regression, SVM, k-NN, k-Means, PCA, neural networks) require to perform well.
Resolves: data_volume
Settings: method=standard