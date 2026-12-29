from __future__ import annotations

import pytest
from app.rag.okf_engine import OKFFusionEngine
from app.rag.retriever import RAGRetriever


def test_okf_fusion_engine_loads_concepts():
    """Verify OKFFusionEngine parses YAML frontmatter and concepts."""
    engine = OKFFusionEngine()
    concepts = engine.load_bundle()

    assert len(concepts) >= 4
    assert "rule_numerical_imputation" in concepts
    assert "rule_linear_regression" in concepts
    assert "rule_random_forest" in concepts
    assert "rule_class_imbalance" in concepts

    imputation_rule = concepts["rule_numerical_imputation"]
    assert imputation_rule.title == "Numerical Missing Value Imputation"
    assert len(imputation_rule.sources) >= 1
    assert imputation_rule.sources[0].page == 2
    assert len(imputation_rule.exceptions) >= 1
    assert imputation_rule.exceptions[0].source.page == 5


def test_okf_knowledge_fusion_synthesizes_document_x():
    """Verify OKF synthesizes 'Document X' binding Page 2 base rule with Page 5 exception."""
    engine = OKFFusionEngine()
    fused_docs = engine.fuse_knowledge()

    assert "fused_rule_numerical_imputation" in fused_docs
    doc_x = fused_docs["fused_rule_numerical_imputation"]

    # Must contain both the base directive and the critical exception section
    assert "## Guidance" in doc_x.fused_content
    assert "## Exceptions that override this guidance" in doc_x.fused_content
    assert "Chapter 2: Central Tendency Imputation (p. 2)" in doc_x.fused_content
    assert "Exceptions and Pitfalls of Unconditional Imputation (p. 5)" in doc_x.fused_content

    # The exception must be part of the fused object
    assert doc_x.has_exceptions is True
    assert len(doc_x.exceptions) >= 1
    assert doc_x.exceptions[0].severity == "critical"


def test_okf_evaluate_active_dataset_exceptions():
    """Verify that dataset context dynamically triggers the exception alert."""
    engine = OKFFusionEngine()
    engine.fuse_knowledge()
    doc_x = engine.fused_documents["fused_rule_numerical_imputation"]

    # Case A: Dataset has low missingness (3%) -> No active violation
    safe_dataset = {"missing_percentage": 3.0}
    active_safe = engine.evaluate_active_exceptions(doc_x, safe_dataset)
    assert len(active_safe) == 0

    # Case B: Dataset has high missingness (25%) -> Triggers exception alert!
    risky_dataset = {"missing_percentage": 25.0}
    active_risky = engine.evaluate_active_exceptions(doc_x, risky_dataset)
    assert len(active_risky) == 1
    assert active_risky[0]["severity"] == "critical"
    assert "exceeds review threshold" in active_risky[0]["trigger_reason"]
    assert "Override:" in active_risky[0]["override_action"]


@pytest.mark.asyncio
async def test_rag_retriever_with_okf_integration():
    """Verify that RAGRetriever indexes OKF fused documents and retrieves them."""
    retriever = RAGRetriever()
    await retriever.initialize()

    # Query asking about basic median imputation (what standard RAG would check)
    result = await retriever.retrieve_with_okf_exceptions(
        query="Should I use median imputation for missing values?",
        dataset_context={"missing_percentage": 24.5},
        top_k=3,
    )

    assert len(result.chunks) > 0
    # Must retrieve the fused chunk which includes the Page 5 exception
    fused_chunk = next((c for c in result.chunks if c.source == "okf_fused_bundle"), None)
    assert fused_chunk is not None
    assert "p. 5" in fused_chunk.content or "Exceptions" in fused_chunk.content
    assert "Exception triggered by this dataset:" in fused_chunk.content


def test_okf_fusion_report_generation():
    """Verify the audit report tracking all cross-page links."""
    engine = OKFFusionEngine()
    report = engine.generate_report()

    assert report.total_rules >= 4
    assert report.total_exceptions >= 4
    assert len(report.cross_page_links) >= 4
    
    # Check that rule source and exception source are captured
    imputation_link = next(
        (l for l in report.cross_page_links if "Numerical Missing Value Imputation" in l["rule"]),
        None
    )
    assert imputation_link is not None
    assert any("p. 2" in s for s in imputation_link["rule_sources"])
    assert "p. 5" in imputation_link["exception_source"]
