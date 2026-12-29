# Preprocessing plan
Steps in the order the preprocessing engine recommends them.

## 1. Scale numerical features (standard scaler)
Columns: alcohol, malic_acid, ash, alcalinity_of_ash, magnesium, total_phenols, flavanoids, nonflavanoid_phenols, proanthocyanins, color_intensity, hue, od280/od315_of_diluted_wines, proline, target
Why: Scaling puts numerical features on a comparable range, which distance- and gradient-based models (logistic regression, SVM, k-NN, k-Means, PCA, neural networks) require to perform well.
Resolves: data_volume
Settings: method=standard