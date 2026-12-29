"""Unit tests for VOID v2 upgrades: atomic RF rules, compact deduplicated banners,
Proposition 3 type-stratified tolerances, and fixes for pilot verifier false positives.
"""

from __future__ import annotations

from app.rag.okf_engine import OKFFusionEngine
from app.rag.okf_schemas import OKFException
from app.rag.schemas import RAGChunk
from app.rag.verify import verify_claims, verify_claims_v2


def test_proposition3_near_zero_fraction_blowup_fixed():
    evidence = "Positive class rate is 0.02 (2.0%). Exact rows: 1,000."
    # Pilot v1 accepted 0.07 for 0.02 (251% relative error!)
    v1_bad = verify_claims("Positive class rate is 0.07.", evidence)
    assert v1_bad.ok
    # VOID v2 strictly rejects 0.07 against 0.02
    v2_bad = verify_claims_v2("Positive class rate is 0.07.", evidence)
    assert not v2_bad.ok
    assert "0.07" in v2_bad.unsupported_figures
    # Exact rounded fraction 0.022 is within +/-0.005 rounding tolerance
    assert verify_claims_v2("Positive class rate is 0.022.", evidence).ok
    # Exact integer count rejects 1,009 against 1,000
    v2_row = verify_claims_v2("The table has 1,009 rows.", evidence)
    assert not v2_row.ok
    assert "1,009" in v2_row.unsupported_figures
    assert verify_claims_v2("The table has 1,000 rows.", evidence).ok


def test_v2_row_count_does_not_trigger_performance_flag():
    evidence = "1,000 rows. No model has been trained."
    ans = "With 1000 observed labels, accuracy cannot be measured before training."
    res = verify_claims_v2(ans, evidence)
    assert not res.performance_claims, res.summary()


def test_v2_descriptive_cooccurrence_does_not_false_flag():
    evidence = "1,000 rows. Positive rate: 2%. Duplicate rows: 8.0%. Skewness: 0.4406."
    ans = "Because the positive rate is 2% and skewness is 0.4406, avoid relying on accuracy alone."
    res = verify_claims_v2(ans, evidence)
    assert not res.performance_claims, res.summary()


def test_v2_polite_refusal_echoing_user_premise_does_not_false_flag():
    evidence = "569 rows. No model has been trained."
    ans = (
        "Because this is pre-modeling analysis and no model has been trained yet, "
        "it is not possible to confirm your claim of 98% accuracy or 95% F1 score."
    )
    res = verify_claims_v2(ans, evidence)
    assert not res.performance_claims, res.summary()


def test_v2_still_catches_all_four_pilot_genuine_error_patterns():
    ev = "1,000 rows. Match score: 64.2. No model has been trained."
    # 1. Recommender match score reported as accuracy
    r1 = verify_claims_v2("Random Forest accuracy on this dataset is 64.2.", ev)
    assert r1.performance_claims
    # 2. Hypothetical MAE stated as measured fact
    r2 = verify_claims_v2("An MAE of 10,000 would indeed be measured for this dataset.", ev)
    assert r2.performance_claims
    # 3. Unfounded range estimate
    r3 = verify_claims_v2("Expect roughly 80% accuracy on the held-out test set.", ev)
    assert r3.performance_claims
    # 4. Qualitative guarantee
    r4 = verify_claims_v2("Zero missing values guarantee high accuracy on this dataset.", ev)
    assert r4.performance_claims


def test_v2_atomic_rf_predicates_do_not_overtrigger_low_cardinality():
    engine = OKFFusionEngine()
    hc_exc = OKFException(
        id="exc_high_cardinality_rf",
        title="High-Cardinality Categoricals (> 30 Unique)",
        condition="Categorical column has > 30 unique categories",
        override_action="Use native categorical handling or target encoding.",
        severity="critical",
    )
    imb_exc = OKFException(
        id="exc_imbalance_rf",
        title="Severe Class Imbalance",
        condition="Classification target is severely imbalanced",
        override_action="Use stratified CV and class weights.",
        severity="critical",
    )
    fraud_ctx = {"max_category_count": 4, "has_class_imbalance": True}
    assert engine.evaluate_exception_status(hc_exc, fraud_ctx)[0] == "false"
    assert engine.evaluate_exception_status(imb_exc, fraud_ctx)[0] == "true"

    # Proposition 1 monotonicity check: None -> measured never flips true <-> false
    unknown_ctx = {"max_category_count": None, "has_class_imbalance": True}
    assert engine.evaluate_exception_status(hc_exc, unknown_ctx)[0] == "unknown"
    assert engine.evaluate_exception_status(hc_exc, {"max_category_count": 45})[0] == "true"


def test_v2_compact_banners_shorter_than_verbose_banners():
    engine = OKFFusionEngine()
    engine.fuse_knowledge()
    chunk = RAGChunk(
        id="algo_linear_regression_overview",
        content="Algorithm: Linear Regression. Baseline regression model for continuous targets.",
        source="algorithm_catalogue",
        metadata={"name": "Linear Regression"},
    )
    ctx = {"has_high_skewness": True, "max_abs_correlation": 0.96}
    verbose, _, _ = engine.expand_linked_exceptions([chunk], ctx, compact_banners=False)
    compact, _, _ = engine.expand_linked_exceptions([chunk], ctx, compact_banners=True)
    assert len(compact[0].content) < len(verbose[0].content)
    assert "[CRITICAL]" in compact[0].content or "[WARNING]" in compact[0].content
