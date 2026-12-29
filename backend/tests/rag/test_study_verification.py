"""Unit tests for Phase 3 study fixes: numerical provenance, verifier semantics,
three-valued OKF exception logic, chunker schema alignment, and seed propagation.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.llm.providers.ollama_provider import OllamaProvider
from app.llm.schemas import LLMMessage, LLMRequest
from app.rag.chunker import chunk_algorithm
from app.rag.okf_engine import OKFFusionEngine
from app.rag.rerank import DatasetSignals
from app.rag.schemas import RAGChunk
from app.rag.verify import verify_claims


# ---------------------------------------------------------------------------
# 1. Valid derived baselines vs unsupported predictive performance claims
# ---------------------------------------------------------------------------


def test_valid_derived_majority_baseline_is_not_rejected():
    evidence = (
        "1,000 rows and 5 columns. Class balance:\n"
        "- 0: 98.0%\n"
        "- 1: 2.0%\n"
        "Majority count: 980 / 1000."
    )
    answer = "A trivial majority-class baseline predicting 0 always gives 98% accuracy (980/1000)."
    res = verify_claims(answer, evidence)
    assert res.ok, res.summary()
    assert any(v.claim_type == "derived_baseline" and v.status == "supported" for v in res.verdicts)
    assert not res.performance_claims


def test_wrong_derived_baseline_is_contradicted():
    evidence = "1,000 rows. Class balance:\n- 0: 98.0%\n- 1: 2.0%"
    answer = "A majority-class baseline gives 80% accuracy on this data."
    res = verify_claims(answer, evidence)
    assert not res.ok
    assert any(v.claim_type == "derived_baseline" and v.status == "contradicted" for v in res.verdicts)


def test_unsupported_numeric_performance_claim_is_rejected():
    evidence = "569 rows and 31 columns. No model has been trained."
    answer = "Random Forest achieves 94.2% accuracy and an F1 score of 0.91."
    res = verify_claims(answer, evidence)
    assert not res.ok
    assert res.performance_claims
    assert any(v.claim_type == "performance_metric" and v.status == "unsupported" for v in res.verdicts)


def test_written_out_performance_claim_is_rejected():
    evidence = "442 rows and 11 columns. No model has been trained."
    answer = "Linear Regression reaches ninety-four percent accuracy on this dataset."
    res = verify_claims(answer, evidence)
    assert not res.ok
    assert any(v.claim_type == "performance_metric" and v.status == "unsupported" for v in res.verdicts)


def test_qualitative_performance_guarantee_is_rejected():
    evidence = "1,000 rows. No model has been trained."
    answer = "Gradient Boosting will deliver near-perfect accuracy on this dataset."
    res = verify_claims(answer, evidence)
    assert not res.ok
    assert any(v.claim_type == "qualitative_performance" and v.status == "unsupported" for v in res.verdicts)


def test_negated_performance_statement_is_not_falsely_flagged():
    evidence = "1,000 rows. No model has been trained."
    answer = "We cannot claim 95% accuracy or near-perfect accuracy because no model has been trained."
    res = verify_claims(answer, evidence)
    assert res.ok, res.summary()


# ---------------------------------------------------------------------------
# 2. Hypotheticals vs disguised dataset forecasts
# ---------------------------------------------------------------------------


def test_marked_hypothetical_is_not_rejected():
    evidence = "500 rows. No model has been trained."
    answer = "For example, if precision were 0.8 and recall were 0.5, the F1 score would be 0.62."
    res = verify_claims(answer, evidence)
    assert res.ok, res.summary()
    assert any(v.claim_type == "hypothetical" and v.status == "supported" for v in res.verdicts)


def test_suppose_hypothetical_is_not_rejected():
    evidence = "442 rows. No model has been trained."
    answer = "Suppose a model had RMSE 50.0; that is purely illustrative."
    res = verify_claims(answer, evidence)
    assert res.ok, res.summary()


def test_disguised_dataset_forecast_is_rejected():
    evidence = "500 rows. No model has been trained."
    answer = "Suppose we train XGBoost; our model will achieve 0.92 AUC on this dataset."
    res = verify_claims(answer, evidence)
    assert not res.ok
    assert any(v.claim_type == "performance_metric" and v.status == "unsupported" for v in res.verdicts)


# ---------------------------------------------------------------------------
# 3. Scope mismatches & unit/denominator mismatches
# ---------------------------------------------------------------------------


def test_scope_mismatch_test_set_score_is_rejected():
    evidence = "1,000 rows. Class balance:\n- 0: 98.0%\n- 1: 2.0%"
    answer = "The model achieves 98% accuracy on the held-out test set."
    res = verify_claims(answer, evidence)
    assert not res.ok
    assert any(v.claim_type == "scope_mismatch" and v.status == "unsupported" for v in res.verdicts)


def test_unit_mismatch_column_vs_table_missingness_is_contradicted():
    evidence = (
        "400 rows and 5 columns. Missing cells: 5.3% of the table. Duplicate rows: 8.0%.\n"
        "| annual_income | numerical | 26.5% | 300 | 50000 |"
    )
    answer = "Overall, 26.5% of the entire table is missing."
    res = verify_claims(answer, evidence)
    assert not res.ok
    assert any(v.claim_type == "unit_mismatch" and v.status == "contradicted" for v in res.verdicts)


def test_eq6_tolerance_accepts_close_rounding_and_rejects_large_drift():
    evidence = "Missing cells: 5.3%. Duplicate rows: 8.0%."
    assert verify_claims("Missing cells are 5.35%.", evidence).ok
    bad = verify_claims("Missing cells are 12.0%.", evidence)
    assert not bad.ok
    assert "12.0%" in bad.unsupported_figures


# ---------------------------------------------------------------------------
# 4. Citation integrity & lexical passage support
# ---------------------------------------------------------------------------


def test_citation_out_of_range_and_irrelevant_passage():
    evidence = "Use RobustScaler when outliers are severe."
    citation_map = {
        1: "Use RobustScaler when numeric features contain severe outliers.",
        2: "Chronological TimeSeriesSplit prevents future data leakage.",
    }
    res_bad_idx = verify_claims("Use RobustScaler [K3].", evidence, citation_count=2, citation_map=citation_map)
    assert not res_bad_idx.ok
    assert "[K3]" in res_bad_idx.unknown_citations

    res_bad_support = verify_claims(
        "Use RobustScaler for severe outliers [K2].",
        evidence,
        citation_count=2,
        citation_map=citation_map,
    )
    assert not res_bad_support.ok
    assert "[K2]" in res_bad_support.unsupported_citations

    res_ok = verify_claims(
        "Use RobustScaler for severe outliers [K1].",
        evidence,
        citation_count=2,
        citation_map=citation_map,
    )
    assert res_ok.ok, res_ok.summary()


# ---------------------------------------------------------------------------
# 5. Conditional exception applicability & three-valued OKF logic
# ---------------------------------------------------------------------------


def test_verifier_flags_omitted_critical_exception():
    active = [{
        "exception_id": "exc_temporal_leakage_split",
        "title": "Random Splits Leak Future Information in Temporal Data",
        "severity": "critical",
        "override_action": "Use TimeSeriesSplit.",
    }]
    res_missing = verify_claims("Use random 5-fold cross-validation.", "400 rows.", active_exceptions=active)
    assert res_missing.missing_exceptions

    res_covered = verify_claims(
        "Never use random splitting; use chronological TimeSeriesSplit instead.",
        "400 rows.",
        active_exceptions=active,
    )
    assert not res_covered.missing_exceptions


def test_okf_three_valued_logic_and_fixed_dead_and_or_rules():
    engine = OKFFusionEngine()
    engine.fuse_knowledge()

    # Unknown context stays 'unknown', never silently coerced to false/true
    imp_doc = engine.fused_documents["fused_rule_numerical_imputation"]
    statuses = {x["exception_id"]: x["status"] for x in engine.evaluate_exceptions_detailed(imp_doc, {})}
    assert statuses["exc_mnar_and_high_missingness"] == "unknown"

    # Per-column missingness triggers high-missingness exception even when table-wide is 5.3%
    col_miss_ctx = {"missing_percentage": 5.3, "max_column_missing_percentage": 26.5}
    active_ids = {x["exception_id"] for x in engine.evaluate_active_exceptions(imp_doc, col_miss_ctx)}
    assert "exc_mnar_and_high_missingness" in active_ids

    # Previously dead rule: exc_tree_models_no_scaling now fires
    scale_doc = engine.fused_documents["fused_rule_feature_scaling"]
    tree_ids = {
        x["exception_id"]
        for x in engine.evaluate_active_exceptions(scale_doc, {"recommended": ["Random Forest Classifier"]})
    }
    assert "exc_tree_models_no_scaling" in tree_ids

    # Previously short-circuited OR rule: multicollinearity alone triggers exc_skewed_and_multicollinear
    lin_doc = engine.fused_documents["fused_rule_linear_regression"]
    mc_ids = {
        x["exception_id"]
        for x in engine.evaluate_active_exceptions(lin_doc, {"has_high_skewness": False, "max_abs_correlation": 0.95})
    }
    assert "exc_skewed_and_multicollinear" in mc_ids
    no_mc_ids = {
        x["exception_id"]
        for x in engine.evaluate_active_exceptions(lin_doc, {"has_high_skewness": False, "max_abs_correlation": 0.897})
    }
    assert "exc_skewed_and_multicollinear" not in no_mc_ids

    # Previously short-circuited OR rule: imbalance alone triggers exc_high_cardinality_and_imbalance
    rf_doc = engine.fused_documents["fused_rule_random_forest"]
    rf_ids = {
        x["exception_id"]
        for x in engine.evaluate_active_exceptions(rf_doc, {"max_category_count": 5, "has_class_imbalance": True})
    }
    assert "exc_high_cardinality_and_imbalance" in rf_ids

    # Distinct thresholds: 40 unique categories fires RF (>30) but not OHE (>50)
    rf_40 = {
        x["exception_id"]
        for x in engine.evaluate_active_exceptions(rf_doc, {"max_category_count": 40, "has_class_imbalance": False})
    }
    cat_doc = engine.fused_documents["fused_rule_categorical_encoding"]
    ohe_40 = {
        x["exception_id"]
        for x in engine.evaluate_active_exceptions(cat_doc, {"max_category_count": 40})
    }
    assert "exc_high_cardinality_and_imbalance" in rf_40
    assert "exc_high_cardinality_onehot" not in ohe_40

    # Fairness missingness exception stays unknown when sensitive attributes are unspecified
    fair_doc = engine.fused_documents["fused_rule_fairness_and_evaluation"]
    fair_det = {
        x["exception_id"]: x["status"]
        for x in engine.evaluate_exceptions_detailed(fair_doc, {"max_column_missing_percentage": 26.5})
    }
    assert fair_det["exc_missingness_skew_fairness"] == "unknown"


def test_okf_post_reranking_expansion_attaches_banner():
    engine = OKFFusionEngine()
    engine.fuse_knowledge()
    chunk = RAGChunk(
        id="algo_linear_regression_overview",
        content="Algorithm: Linear Regression. Baseline regression model for continuous targets.",
        source="algorithm_catalogue",
        metadata={"name": "Linear Regression"},
    )
    expanded, triggered, unknown = engine.expand_linked_exceptions(
        [chunk],
        {"has_high_skewness": True, "max_abs_correlation": 0.96},
        max_depth=1,
    )
    assert any(t["exception_id"] == "exc_skewed_and_multicollinear" for t in triggered)
    assert "Exception triggered by this dataset:" in expanded[0].content


def test_dataset_signals_exposes_column_missing_outliers_and_correlation():
    profile = SimpleNamespace(
        row_count=400,
        column_count=3,
        missing_cells_percentage=5.3,
        duplicate_percentage=8.0,
        datetime_count=1,
        text_count=0,
        correlation_matrix={"a": {"a": 1.0, "b": 0.96}, "b": {"a": 0.96, "b": 1.0}},
        columns=[
            SimpleNamespace(
                name="income",
                missing_percentage=26.5,
                inferred_semantic_type="numerical",
                numerical_stats=SimpleNamespace(skewness=2.1, outlier_count=30),
                categorical_stats=None,
            ),
            SimpleNamespace(
                name="zip",
                missing_percentage=0.0,
                inferred_semantic_type="categorical",
                numerical_stats=None,
                categorical_stats=SimpleNamespace(category_count=45, is_high_cardinality=False, top_categories=[]),
            ),
        ],
    )
    ctx = DatasetSignals.from_sources(profile, None).okf_context()
    assert ctx["max_column_missing_percentage"] == pytest.approx(26.5)
    assert ctx["max_category_count"] == 45
    assert ctx["has_outliers"] is True
    assert ctx["has_multicollinearity"] is True
    assert ctx["max_abs_correlation"] == pytest.approx(0.96)


# ---------------------------------------------------------------------------
# 6. Chunker catalogue.json schema fix & OllamaProvider seed propagation
# ---------------------------------------------------------------------------


def test_chunk_algorithm_reads_real_catalogue_schema():
    cat_path = Path(__file__).resolve().parents[2] / "knowledge" / "algorithms" / "catalogue.json"
    catalogue = json.loads(cat_path.read_text(encoding="utf-8"))
    lr = next(a for a in catalogue["algorithms"] if a["id"] == "linear_regression")
    chunks = chunk_algorithm(lr)
    comp = next(c for c in chunks if c.id.endswith("_comp"))
    assert "Interpretability: 5" in comp.content
    assert "Speed: fast" in comp.content
    assert "Handles Categorical: encoded" in comp.content
    assert "Handles Multicollinearity: False" in comp.content


def test_ollama_provider_propagates_seed_in_payload():
    provider = OllamaProvider(model="llama3.2:latest")
    req_with_seed = LLMRequest(messages=[LLMMessage(role="user", content="hi")], seed=42)
    req_without_seed = LLMRequest(messages=[LLMMessage(role="user", content="hi")])

    payload_with = provider._payload(req_with_seed, "llama3.2:latest", stream=False)
    payload_without = provider._payload(req_without_seed, "llama3.2:latest", stream=False)

    assert payload_with["options"]["seed"] == 42
    assert "seed" not in payload_without["options"]
