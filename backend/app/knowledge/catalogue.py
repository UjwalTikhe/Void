from __future__ import annotations
import json
from functools import lru_cache
from pathlib import Path
from pydantic import BaseModel

CATALOGUE_PATH = Path(__file__).resolve().parents[2] / "knowledge" / "algorithms" / "catalogue.json"

REQUIRED_CATEGORIES = {
    "regression",
    "classification",
    "clustering",
    "dimensionality_reduction",
    "anomaly_detection",
    "time_series",
}


class AlgorithmEntry(BaseModel):
    id: str
    name: str
    category: str
    task_types: list[str]
    description: str
    strengths: list[str]
    weaknesses: list[str]
    interpretability: int
    training_speed: str
    handles_categorical: str
    needs_feature_scaling: bool
    robust_to_outliers: bool
    robust_to_imbalance: bool
    handles_multicollinearity: bool
    min_rows_recommended: int
    hyperparameter_sensitivity: str
    assumptions: list[str]
    use_when: list[str]
    avoid_when: list[str]
    preprocessing_hints: list[str]


class AlgorithmCatalogue(BaseModel):
    version: str
    algorithms: list[AlgorithmEntry]


@lru_cache(maxsize=1)
def load_catalogue() -> AlgorithmCatalogue:
    """Load and validate the algorithm knowledge catalogue."""
    with open(CATALOGUE_PATH, "r", encoding="utf-8") as f:
        raw = json.load(f)
    catalogue = AlgorithmCatalogue(**raw)
    _validate(catalogue)
    return catalogue


def _validate(catalogue: AlgorithmCatalogue) -> None:
    ids = [a.id for a in catalogue.algorithms]
    if len(ids) != len(set(ids)):
        raise ValueError("Catalogue contains duplicate algorithm ids")
    categories = {a.category for a in catalogue.algorithms}
    if not REQUIRED_CATEGORIES.issubset(categories):
        raise ValueError(f"Catalogue missing categories: {REQUIRED_CATEGORIES - categories}")


def get_algorithms() -> list[AlgorithmEntry]:
    return load_catalogue().algorithms


def get_algorithms_by_category(category: str) -> list[AlgorithmEntry]:
    return [a for a in get_algorithms() if a.category == category]
