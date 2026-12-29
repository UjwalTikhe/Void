# Preprocessing plan
Steps in the order the preprocessing engine recommends them.

## 1. Drop identifier / constant columns
Columns: area error, compactness error, concavity error, fractal dimension error, mean area, mean compactness, mean concave points, mean concavity, mean perimeter, perimeter error, radius error, smoothness error, texture error, worst area, worst compactness, worst concavity, worst fractal dimension, worst perimeter
Why: Identifier and constant columns carry no generalizable signal and risk leakage or inflate dimensionality without adding information.
Resolves: leakage
Settings: keep=False

## 2. Apply a skew-reducing transform
Columns: area error, concavity error, fractal dimension error, perimeter error, radius error, smoothness error, symmetry error
Why: A signed log transform (sign(x) * log1p(|x|)) reduces the influence of long tails for scale-sensitive models.
Resolves: skewness
Settings: method=signed_log1p

## 3. Clip extreme outliers
Columns: area error, perimeter error, radius error, smoothness error, worst area
Why: Clipping values to the 1.5x interquartile range fences limits the influence of extreme values while preserving the bulk of the data.
Resolves: outliers
Settings: method=iqr_clip

## 4. Scale numerical features (robust scaler)
Columns: mean radius, mean texture, mean perimeter, mean area, mean smoothness, mean compactness, mean concavity, mean concave points, mean symmetry, mean fractal dimension, radius error, texture error, perimeter error, area error, smoothness error, compactness error, concavity error, concave points error, symmetry error, fractal dimension error, worst radius, worst texture, worst perimeter, worst area, worst smoothness, worst compactness, worst concavity, worst concave points, worst symmetry, worst fractal dimension
Why: Scaling puts numerical features on a comparable range, which distance- and gradient-based models (logistic regression, SVM, k-NN, k-Means, PCA, neural networks) require to perform well.
Resolves: data_volume
Settings: method=robust