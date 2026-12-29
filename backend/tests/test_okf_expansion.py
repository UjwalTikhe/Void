from __future__ import annotations

from app.rag.okf_engine import OKFFusionEngine


def test_expanded_okf_bundle_loads_all_rules_and_exceptions():
    engine = OKFFusionEngine()
    engine.load_bundle()
    report = engine.generate_report()
    assert report.total_concepts >= 12
    assert report.total_rules >= 12
    assert report.total_exceptions >= 15

    # Verify new exception rules fire properly on dataset conditions.
    leak_doc = engine.fused_documents["fused_rule_data_leakage"]
    leak_hits = engine.evaluate_active_exceptions(
        leak_doc, {"has_datetime": True, "duplicate_percentage": 8.0}
    )
    titles = {h["title"] for h in leak_hits}
    assert any("Temporal" in t or "Random Splits" in t for t in titles)
    assert any("Duplicate" in t for t in titles)

    scale_doc = engine.fused_documents["fused_rule_feature_scaling"]
    scale_hits = engine.evaluate_active_exceptions(scale_doc, {"has_high_skewness": True})
    assert scale_hits
