"""Code Transparency Synthesizer — v2 (Clean Output).

Generates clean, copy-pasteable Python scripts from GenerationResults.
Uses only numpy + pandas — works in any notebook.

v2 fixes:
  - Proper indentation (no leading whitespace from textwrap)
  - Uses feature weights from the template for realistic correlations
  - Cleaner variable naming
"""

from __future__ import annotations

from app.services.gendata.intent_parser import MLTask
from app.services.gendata.generators import GenerationResult


class CodeSynthesizer:
    __slots__ = ()

    @staticmethod
    def synthesize(result: GenerationResult) -> str:
        dispatch = {
            MLTask.REGRESSION: CodeSynthesizer._regression,
            MLTask.BINARY_CLASSIFICATION: CodeSynthesizer._binary,
            MLTask.MULTICLASS_CLASSIFICATION: CodeSynthesizer._multiclass,
            MLTask.CLUSTERING: CodeSynthesizer._clustering,
            MLTask.TIME_SERIES: CodeSynthesizer._time_series,
            MLTask.GENERAL_TABULAR: CodeSynthesizer._regression,
        }
        return dispatch.get(result.task, CodeSynthesizer._regression)(result)

    @staticmethod
    def _regression(r: GenerationResult) -> str:
        m = r.generation_meta
        feats = m.get("features", [])
        target = m.get("target_name", "Target")
        n = m.get("n_rows", 40)
        seed = m.get("seed") or 42
        weights = m.get("weights", [1.0] * len(feats))
        trange = m.get("target_range", (0, 100))

        feat_lines = []
        for name, dtype, (lo, hi) in feats:
            if dtype == "int":
                feat_lines.append(f'    "{name}": rng.integers({int(lo)}, {int(hi)+1}, size=N),')
            else:
                feat_lines.append(f'    "{name}": np.round(rng.uniform({lo}, {hi}, size=N), 2),')

        weights_str = ", ".join(f"{w:.2f}" for w in weights)
        feat_dict = "\n".join(feat_lines)
        feat_names = [f[0] for f in feats]

        return f"""import numpy as np
import pandas as pd

N = {n}
rng = np.random.default_rng({seed})

# Generate features
data = pd.DataFrame({{
{feat_dict}
}})

# Normalise and combine with weights
X = data.values.astype(float)
X_norm = (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-9)
weights = np.array([{weights_str}])
combo = X_norm @ weights

# Scale to realistic range
lo, hi = {trange[0]}, {trange[1]}
target = lo + (combo - combo.min()) / (combo.max() - combo.min() + 1e-9) * (hi - lo)
data["{target}"] = np.round(target + rng.normal(0, (hi-lo)*0.025, N), 2)

print(data.head(10))
print(f"Shape: {{data.shape}}")
"""

    @staticmethod
    def _binary(r: GenerationResult) -> str:
        m = r.generation_meta
        feats = m.get("features", [])
        target = m.get("target_name", "Target")
        n = m.get("n_rows", 40)
        seed = m.get("seed") or 42
        weights = m.get("weights", [1.0] * len(feats))

        feat_lines = []
        for name, dtype, (lo, hi) in feats:
            if dtype == "int":
                feat_lines.append(f'    "{name}": rng.integers({int(lo)}, {int(hi)+1}, size=N),')
            else:
                feat_lines.append(f'    "{name}": np.round(rng.uniform({lo}, {hi}, size=N), 2),')

        weights_str = ", ".join(f"{w:.2f}" for w in weights)
        feat_dict = "\n".join(feat_lines)

        return f"""import numpy as np
import pandas as pd

N = {n}
rng = np.random.default_rng({seed})

# Generate features
data = pd.DataFrame({{
{feat_dict}
}})

# Logistic decision boundary
X = data.values.astype(float)
X_norm = (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-9)
weights = np.array([{weights_str}])
logits = X_norm @ weights + rng.normal(0, 0.4, N)
probs = 1 / (1 + np.exp(-logits))
data["{target}"] = (probs >= np.median(probs)).astype(int)

print(data.head(10))
print(f"Class distribution:\\n{{data['{target}'].value_counts()}}")
"""

    @staticmethod
    def _multiclass(r: GenerationResult) -> str:
        m = r.generation_meta
        feats = m.get("features", [])
        target = m.get("target_name", "Target")
        labels = m.get("labels", ["A", "B", "C"])
        n = m.get("n_rows", 40)
        seed = m.get("seed") or 42

        feat_lines = []
        for name, dtype, (lo, hi) in feats:
            if dtype == "int":
                feat_lines.append(f'    "{name}": rng.integers({int(lo)}, {int(hi)+1}, size=N),')
            else:
                feat_lines.append(f'    "{name}": np.round(rng.uniform({lo}, {hi}, size=N), 2),')
        feat_dict = "\n".join(feat_lines)

        return f"""import numpy as np
import pandas as pd

N = {n}
LABELS = {labels}
rng = np.random.default_rng({seed})

# Generate features
data = pd.DataFrame({{
{feat_dict}
}})

# Multi-class scoring
X = data.values.astype(float)
X_norm = (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-9)
W = rng.uniform(-1.5, 1.5, size=(X_norm.shape[1], len(LABELS)))
scores = X_norm @ W + rng.normal(0, 0.6, size=(N, len(LABELS)))
data["{target}"] = [LABELS[i] for i in np.argmax(scores, axis=1)]

print(data.head(10))
print(f"Distribution:\\n{{data['{target}'].value_counts()}}")
"""

    @staticmethod
    def _clustering(r: GenerationResult) -> str:
        m = r.generation_meta
        feat_names = m.get("feature_names", ["A", "B", "C", "D"])
        n_clusters = m.get("n_clusters", 3)
        centers = m.get("centers", [[30]*4, [55]*4, [80]*4])
        n = m.get("n_rows", 40)
        seed = m.get("seed") or 42

        centers_lines = ",\n    ".join(str([round(x, 1) for x in c]) for c in centers)

        return f"""import numpy as np
import pandas as pd

N = {n}
K = {n_clusters}
FEATURES = {feat_names}
rng = np.random.default_rng({seed})

centers = np.array([
    {centers_lines}
])

sizes = [N // K] * K
sizes[-1] += N - sum(sizes)

X_parts, labels = [], []
for c, sz in enumerate(sizes):
    X_parts.append(rng.normal(centers[c], 3.5, size=(sz, len(FEATURES))))
    labels.extend([c + 1] * sz)

X = np.round(np.vstack(X_parts), 2)
perm = rng.permutation(N)
data = pd.DataFrame(X[perm], columns=FEATURES)
data["Cluster"] = np.array(labels)[perm]

print(data.head(10))
print(f"Cluster sizes:\\n{{data['Cluster'].value_counts().sort_index()}}")
"""

    @staticmethod
    def _time_series(r: GenerationResult) -> str:
        m = r.generation_meta
        vname = m.get("value_name", "Value")
        base = m.get("base", 100.0)
        amp = m.get("amplitude", 15.0)
        trend = m.get("trend", 0.3)
        n = m.get("n_rows", 40)
        seed = m.get("seed") or 42

        return f"""import numpy as np
import pandas as pd

N = {n}
rng = np.random.default_rng({seed})

dates = pd.date_range("2024-01-01", periods=N, freq="D")
t = np.arange(N, dtype=float)

values = np.round(
    {base} + {trend}*t + {amp}*np.sin(2*np.pi*t/max(7, N//3))
    + rng.normal(0, {amp*0.15:.2f}, N),
    2,
)

data = pd.DataFrame({{"Date": dates.strftime("%Y-%m-%d"), "{vname}": values}})

print(data.head(10))
print(f"Range: {{data['Date'].iloc[0]}} to {{data['Date'].iloc[-1]}}")
"""
