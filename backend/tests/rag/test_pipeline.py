from __future__ import annotations

import pytest

from app.core.config import settings
from app.db.repositories.profile_repository import (
    CategoricalStats,
    ColumnProfile,
    DatasetProfileModel,
    NumericalStats,
)
from app.rag.bm25 import BM25Index
from app.rag.compose import compose_context, short_label
from app.rag.embeddings import EmbeddingService
from app.rag.hybrid import hybrid_search, reciprocal_rank_fusion
from app.rag.ingest import chunk_markdown, dossier_chunks, load_chunks
from app.rag.rerank import DatasetSignals, rerank
from app.rag.retriever import RAGRetriever
from app.rag.schemas import RAGChunk
from app.rag.vector_store import InMemoryVectorStore, get_vector_store, point_id
from app.rag.verify import (
    admits_simulation,
    correct_artifact_claims,
    denies_access,
    has_open_fence,
    is_performance_claim,
    split_complete_sentences,
    strip_ascii_chart,
    strip_performance_claims,
    strip_tool_scaffolding,
    strip_unsupported_figures,
    verify_answer,
)


@pytest.fixture
def pipeline():
    """The real corpus, indexed in process so no Qdrant probe slows the tests."""
    return RAGRetriever(store=InMemoryVectorStore())


def chunk(chunk_id: str, content: str, score: float = 0.0, **metadata) -> RAGChunk:
    return RAGChunk(id=chunk_id, content=content, source="test", score=score, metadata=metadata)


# --- Stage 1: ingest -------------------------------------------------------


def test_a_chunk_keeps_its_whole_section_and_heading_path():
    text = "## Cleaning\n### Missing values\nUse the median.\n\n### Outliers\nClip them."
    chunks = chunk_markdown(text, "handbook")

    assert [c.metadata["section"] for c in chunks] == [
        "Cleaning > Missing values",
        "Cleaning > Outliers",
    ]
    assert chunks[0].content.endswith("Use the median.")
    assert all(c.id.startswith("handbook_") for c in chunks)


def test_an_oversized_section_splits_on_paragraphs_not_mid_sentence():
    text = "## Rules\n" + "\n\n".join(f"Paragraph {i} " + "x" * 300 for i in range(6))
    chunks = chunk_markdown(text, "handbook", max_chars=700)

    assert len(chunks) > 1
    assert all(len(c.content) <= 700 + len("Rules\n") for c in chunks)
    assert all(c.metadata["section"] == "Rules" for c in chunks)


def test_every_knowledge_source_is_ingested():
    chunks = load_chunks()
    sources = {c.source for c in chunks}

    assert sources == {
        "algorithm_catalogue",
        "archetype_corpus",
        "analytics_handbook",
    }
    assert len(chunks) > 100


def test_a_missing_catalogue_does_not_break_ingest(tmp_path):
    chunks = load_chunks(knowledge_dir=tmp_path)

    assert chunks
    assert {c.source for c in chunks} == {"analytics_handbook"}


def test_dataset_dossiers_are_scoped_to_one_dataset(tmp_path):
    dossier = tmp_path / "p1" / "d1"
    dossier.mkdir(parents=True)
    (dossier / "01_dataset_overview.md").write_text("## Overview\n500 rows.", encoding="utf-8")

    chunks = dossier_chunks(dossier)

    assert len(chunks) == 1
    assert chunks[0].source == "dataset_dossier"
    assert chunks[0].metadata["project_id"] == "p1"
    assert chunks[0].metadata["dataset_id"] == "d1"
    assert chunks[0].id.startswith("dossier_p1_d1_")


def test_the_shared_corpus_never_contains_a_projects_own_data(tmp_path):
    dossier = tmp_path / "p1" / "d1"
    dossier.mkdir(parents=True)
    (dossier / "01_dataset_overview.md").write_text("## Overview\nAcme payroll.", encoding="utf-8")

    assert all(chunk.source != "dataset_dossier" for chunk in load_chunks())


# --- Stage 2: index --------------------------------------------------------


def test_reindexing_replaces_a_chunk_instead_of_duplicating_it():
    store = InMemoryVectorStore()
    original = chunk("a", "first wording")
    store.add_chunks([original], [[1.0, 0.0]])
    store.add_chunks([chunk("a", "second wording")], [[1.0, 0.0]])

    assert len(store.chunks) == 1
    assert store.chunks[0].content == "second wording"


def test_point_ids_are_stable_across_runs():
    assert point_id("algo_x_overview") == point_id("algo_x_overview")
    assert point_id("algo_x_overview") != point_id("algo_y_overview")


def test_an_unreachable_qdrant_falls_back_to_memory(monkeypatch):
    monkeypatch.setattr(settings, "QDRANT_URL", "http://127.0.0.1:1")
    assert isinstance(get_vector_store("qdrant"), InMemoryVectorStore)


async def test_the_index_holds_every_ingested_chunk(pipeline):
    await pipeline.initialize()

    assert pipeline.is_initialized
    assert len(pipeline.chunks) == len(pipeline.vector_store.chunks)
    assert any(c.source == "okf_fused_bundle" for c in pipeline.chunks)


# --- Stage 3: hybrid retrieval ---------------------------------------------


def test_bm25_finds_the_rare_exact_term():
    documents = [
        "Random forests bag many decision trees.",
        "MNAR missingness is not random and breaks median imputation.",
        "Linear regression fits a straight line.",
    ]
    ranking = BM25Index(documents).ranking("what is MNAR", top_k=3)

    assert ranking[0][0] == 1


def test_bm25_scores_an_empty_corpus_without_dividing_by_zero():
    assert BM25Index([]).scores("anything") == []
    assert BM25Index(["", ""]).scores("anything") == [0.0, 0.0]


def test_rank_fusion_rewards_agreement_between_the_two_rankings():
    fused = reciprocal_rank_fusion([["a", "b"], ["b", "c"]])

    assert fused["b"] > fused["a"]
    assert fused["b"] > fused["c"]


async def test_retrieval_survives_a_dead_vector_store():
    class BrokenStore(InMemoryVectorStore):
        def search(self, query_embedding, top_k=5):
            raise RuntimeError("index is gone")

    chunks = [chunk("a", "median imputation of missing values"), chunk("b", "tree ensembles")]
    results = await hybrid_search(
        "missing values", chunks, BrokenStore(), EmbeddingService(), top_k=2
    )

    assert results[0].id == "a"
    assert results[0].metadata["retrieval"] == "lexical"


async def test_both_halves_contribute_to_the_fused_ranking(pipeline):
    await pipeline.initialize()
    results = await hybrid_search(
        "median imputation", pipeline.chunks, pipeline.vector_store, pipeline.embedding_service, top_k=5
    )

    assert results
    assert any(c.metadata["retrieval"] == "hybrid" for c in results)
    assert all(results[i].score >= results[i + 1].score for i in range(len(results) - 1))


# --- Stage 4: OKF fusion ---------------------------------------------------


async def test_a_catalogue_chunk_carries_the_exception_from_another_page(pipeline):
    await pipeline.initialize()
    catalogue = next(c for c in pipeline.chunks if c.id == "algo_linear_regression_overview")

    fused = pipeline._fuse([catalogue], {})

    assert "Related rule: Ordinary Least Squares (OLS) & Linear Regression" in fused[0].content
    assert "p. 7" in fused[0].content
    assert fused[0].metadata["linked_okf"] == ["fused_rule_linear_regression"]


async def test_a_triggered_exception_is_reported_once_not_per_chunk(pipeline):
    await pipeline.initialize()
    context = {"missing_percentage": 24.5}
    candidates = [
        c for c in pipeline.chunks
        if c.id == "fused_rule_numerical_imputation"
        or (c.source == "analytics_handbook" and "missing" in c.content.lower())
    ][:3]

    fused = pipeline._fuse(candidates, context)
    banners = [c for c in fused if "Exception triggered by this dataset:" in c.content]

    assert len(candidates) > 1
    assert len(banners) == 1
    assert "24.5%" in banners[0].content
    assert "do not impute with the median or the mean" in banners[0].content


async def test_no_exception_is_invented_when_the_data_is_clean(pipeline):
    await pipeline.initialize()
    document = pipeline.okf_engine.fused_documents["fused_rule_numerical_imputation"]

    assert pipeline.okf_engine.evaluate_active_exceptions(document, {"missing_percentage": 3.0}) == []


# --- Stage 5: re-rank ------------------------------------------------------


def test_signals_are_read_from_a_real_profile():
    profile = DatasetProfileModel(
        dataset_id="d1",
        row_count=500,
        column_count=4,
        datetime_count=1,
        missing_cells_percentage=24.5,
        duplicate_percentage=2.0,
        columns=[
            ColumnProfile(
                name="Sales",
                dtype="float64",
                inferred_semantic_type="numerical",
                numerical_stats=NumericalStats(skewness=2.4),
            ),
            ColumnProfile(
                name="Region",
                dtype="object",
                inferred_semantic_type="categorical",
                categorical_stats=CategoricalStats(is_high_cardinality=True),
            ),
        ],
    )

    signals = DatasetSignals.from_sources(profile, None)

    assert signals.row_count == 500
    assert signals.missing_percentage == 24.5
    assert signals.has_high_skewness is True
    assert signals.has_high_cardinality is True
    assert signals.has_datetime is True
    assert signals.known is True


def test_signals_are_empty_when_nothing_has_been_profiled():
    signals = DatasetSignals.from_sources(None, None)

    assert signals.known is False
    assert signals.okf_context()["missing_percentage"] == 0.0


def test_guidance_that_cannot_apply_to_this_dataset_is_demoted():
    signals = DatasetSignals(row_count=500, has_datetime=False, known=True)
    series = chunk("series", "ARIMA forecasting for time series data", score=0.03)
    relevant = chunk("trees", "Random forest handles tabular regression", score=0.02)

    ranked = rerank([series, relevant], signals)

    assert ranked[0].id == "trees"
    assert any("time-series guidance does not apply" in r for r in ranked[1].metadata["rerank_reasons"])


def test_a_triggered_exception_outranks_a_plain_match():
    signals = DatasetSignals(missing_percentage=30.0, known=True)
    triggered = chunk("rule", "imputation guidance", score=0.02, active_violations=[{"title": "x"}])
    plain = chunk("plain", "imputation guidance", score=0.03)

    ranked = rerank([plain, triggered], signals)

    assert ranked[0].id == "rule"


def test_reranking_keeps_every_candidate():
    signals = DatasetSignals(problem_type="regression", known=True)
    chunks = [chunk(str(i), f"regression note {i}", score=0.03 - i * 0.001) for i in range(5)]

    assert len(rerank(chunks, signals)) == 5
    assert rerank([], signals) == []


def test_sharing_one_word_with_the_question_is_not_a_name_match():
    signals = DatasetSignals()
    answer = chunk("stats", "A p-value is the probability of the observed result.", score=0.030,
                   name="Statistical Inference")
    lookalike = chunk("impute", "Impute a missing value with the median.", score=0.028,
                      name="Numerical Missing Value Imputation")

    ranked = rerank([lookalike, answer], signals, query="what is a p-value?")

    assert ranked[0].id == "stats"
    assert not any("named after" in r for r in ranked[1].metadata["rerank_reasons"])


def test_a_passage_named_after_the_question_is_promoted():
    signals = DatasetSignals()
    named = chunk("rf", "An ensemble of bagged trees.", score=0.029, name="Random Forest Classifier")
    generic = chunk("gen", "A random forest is an ensemble of bagged trees.", score=0.030)

    ranked = rerank([generic, named], signals, query="what is a random forest classifier?")

    assert ranked[0].id == "rf"


def test_one_topic_cannot_fill_every_slot():
    signals = DatasetSignals()
    same = [chunk(f"rf{i}", "bagged trees", score=0.03, name="Random Forest") for i in range(3)]
    other = chunk("svm", "a maximum margin classifier", score=0.0295, name="Support Vector Machine")

    ranked = rerank([*same, other], signals, query="trees")

    assert ranked[1].id == "svm"
    penalties = [c.metadata["rerank_score"] for c in ranked if c.id.startswith("rf")]
    assert penalties[0] > penalties[1] > penalties[2]


# --- Stage 6: compose ------------------------------------------------------


def test_passages_are_numbered_and_cited_by_name():
    chunks = [
        chunk("a", "Use the median.", score=0.03, name="Median imputation"),
        chunk("b", "Clip outliers.", score=0.02, section="Cleaning > Outliers"),
    ]

    text, citations = compose_context(chunks)

    assert "[K1] Median imputation" in text
    assert "[K2] Outliers" in text
    assert citations == ["Median imputation", "Outliers"]
    assert "Cite the labels [K1], [K2]" in text


def test_the_budget_drops_whole_passages_rather_than_cutting_one():
    chunks = [chunk(str(i), "x" * 400, score=0.03, name=f"Rule {i}") for i in range(10)]

    text, citations = compose_context(chunks, char_budget=1000)

    assert len(citations) == 2
    assert "[K3]" not in text


def test_a_single_oversized_passage_is_trimmed_instead_of_dropped():
    text, citations = compose_context([chunk("a", "y" * 5000, name="Only rule")], char_budget=500)

    assert citations == ["Only rule"]
    assert len(text) < 1200


def test_nothing_retrieved_composes_to_nothing():
    assert compose_context([]) == ("", [])


def test_an_okf_citation_names_both_pages():
    fused = chunk(
        "fused_x",
        "guidance",
        title="Numerical Missing Value Imputation",
        base_pages=[2],
        exception_pages=[5],
    )
    fused.source = "okf_fused_bundle"

    assert short_label(fused) == "Numerical Missing Value Imputation (p. 2, 5)"


# --- Stage 7: verify -------------------------------------------------------


def test_a_reported_score_is_a_violation_even_when_the_metric_is_real():
    result = verify_answer("The model reached 94% accuracy on the holdout.", "No scores exist.")

    assert result.performance_claims == ("The model reached 94% accuracy on the holdout.",)
    assert result.ok is False


def test_teaching_a_metric_without_a_figure_is_allowed():
    result = verify_answer("Precision measures how many predicted positives were correct.", "")

    assert result.ok is True


def test_a_figure_absent_from_the_evidence_is_flagged():
    result = verify_answer("Sales total 1,234,567 across the file.", "Sales total 1500.")

    assert result.unsupported_figures == ("1,234,567",)


def test_rounding_and_percent_forms_of_a_real_figure_are_accepted():
    evidence = "Missingness is 24.5% and the mean sale is 1500.0."

    assert verify_answer("About 24.5% of cells are missing.", evidence).ok is True
    assert verify_answer("The mean sale is 1,500.", evidence).ok is True
    assert verify_answer("Roughly 0.245 of cells are missing.", evidence).ok is True


def test_an_invented_count_is_flagged_even_when_it_is_small():
    result = verify_answer("960 customers stayed and 70 left.", "Churn: No = 894, Yes = 136.")

    assert result.unsupported_figures == ("960", "70")
    assert result.ok is False


def test_a_small_count_taken_from_the_evidence_is_accepted():
    assert verify_answer("136 customers left.", "Churn: No = 894, Yes = 136.").ok is True


def test_numbering_the_answer_is_not_a_figure():
    result = verify_answer("1. Profile the file.\n2. Check the target.", "")

    assert result.ok is True


def test_a_step_number_is_not_a_figure():
    assert verify_answer("Start with step 3 of the plan.", "").ok is True


def test_a_list_of_columns_is_not_a_list_of_figures():
    answer = (
        "The dataset has **1030** rows.\n\nHere are its **3** columns:\n\n"
        "1. `CustomerID` (categorical)\n2. `Age` (numerical)\n3. `Churn` (boolean)"
    )
    evidence = "The file has 1030 rows and 3 columns. Columns: CustomerID, Age, Churn."

    assert verify_answer(answer, evidence).ok is True


def test_an_invented_figure_inside_a_numbered_list_is_still_caught():
    answer = "1. `Age` (numerical)\n2. The file holds 960 rows."
    evidence = "The file has 1030 rows and 3 columns."

    assert verify_answer(answer, evidence).unsupported_figures == ("960",)


def test_teaching_the_range_of_a_metric_is_not_a_performance_claim():
    result = verify_answer("F1 ranges from 0 to 1.", "")

    assert result.performance_claims == ()
    assert result.ok is True
    assert is_performance_claim("F1 ranges from 0 to 1.") is False


def test_a_citation_with_no_passage_is_flagged():
    result = verify_answer("As shown in [K4], imputation collapses variance.", "guidance", citation_count=2)

    assert result.unknown_citations == ("[K4]",)
    assert verify_answer("As shown in [K1].", "guidance", citation_count=2).ok is True


def test_stripping_a_score_keeps_the_rest_of_the_answer():
    answer = "Imputation collapses variance. The model reached 94% accuracy. Use an indicator instead."

    cleaned, removed = strip_performance_claims(answer)

    assert removed == 1
    assert cleaned == "Imputation collapses variance. Use an indicator instead."


def test_stripping_nothing_leaves_the_answer_untouched():
    answer = "Use a missing indicator."

    assert strip_performance_claims(answer) == (answer, 0)


def test_a_text_drawing_of_a_chart_is_removed():
    answer = "Here is the chart.\n\n```\nNo | *****\nYes | *\n```\n\nNo leads with 894."

    cleaned, removed = strip_ascii_chart(answer)

    assert removed == 1
    assert "*****" not in cleaned
    assert "```" not in cleaned
    assert cleaned == "Here is the chart.\n\nNo leads with 894."


def test_a_real_code_fence_is_not_a_drawing():
    answer = "Run this:\n\n```sql\nSELECT Region, SUM(Sales) FROM t GROUP BY Region;\n```"

    assert strip_ascii_chart(answer) == (answer, 0)


def test_a_fenced_text_table_of_the_chart_is_removed():
    answer = (
        "Here is the chart:\n\n```\n  Churn\nNo   | 894 (43.6%)\nYes  | 136 (6.7%)\n```\n\n"
        "Most customers stayed."
    )

    cleaned, removed = strip_ascii_chart(answer)

    assert removed == 1
    assert "43.6%" not in cleaned
    assert cleaned == "Here is the chart:\n\nMost customers stayed."


def test_a_fence_without_bars_is_left_alone():
    answer = "The columns are:\n\n```\nCustomerID\nChurn\n```"

    assert strip_ascii_chart(answer) == (answer, 0)


def test_an_unclosed_drawing_is_removed_too():
    cleaned, removed = strip_ascii_chart("Here is the chart.\n\n```\nNo | *****")

    assert removed == 1
    assert cleaned == "Here is the chart.\n\n"


def test_an_open_fence_is_reported_so_its_text_can_be_held_back():
    assert has_open_fence("Here is the chart.\n\n```\nNo | ***") is True
    assert has_open_fence("```\nNo | ***\n```") is False
    assert has_open_fence("No bars at all.") is False


FAILED_QUERY_EVIDENCE = (
    "run_sql could not run:\n"
    'The query names a column "nope", which is not in this dataset.'
)
INVENTED_TABLE = (
    "Here are the counts.\n\n"
    "| Contract | Rows |\n| --- | --- |\n"
    "| Month-to-month | 234 |\n| One year | 221 |\n| Two year | 275 |\n\n"
    "Ask about a column."
)


def test_a_reply_that_admits_simulating_results_is_recognised():
    assert admits_simulation("Running this query on our simulated dataset.") is True
    assert admits_simulation("Note that I'm simulating the result for you.") is True
    assert admits_simulation("The results below are hypothetical.") is True


def test_teaching_about_simulation_is_not_a_confession():
    assert admits_simulation("You can simulate data with numpy to test a pipeline.") is False
    assert admits_simulation("SMOTE synthesises minority rows.") is False
    assert admits_simulation("The query failed, so no rows were returned.") is False


def test_a_reply_that_denies_the_attached_data_is_recognised():
    assert denies_access("Unfortunately, I don't have direct access to your data.") is True
    assert denies_access("I cannot execute a SQL query on it.") is True
    assert denies_access("I'm unable to read the file you attached.") is True


def test_an_honest_limit_is_not_a_denial_of_the_data():
    assert denies_access("The query failed, so no rows were returned.") is False
    assert denies_access("You can't access a column that is not in the file.") is False
    assert denies_access("I can recommend an approach once you pick a target.") is False


def test_an_invented_result_table_is_removed_after_a_failed_query():
    cleaned, removed = strip_unsupported_figures(INVENTED_TABLE, FAILED_QUERY_EVIDENCE)

    assert removed == 1
    assert "234" not in cleaned
    assert "Month-to-month" not in cleaned
    assert "Here are the counts." in cleaned
    assert "Ask about a column." in cleaned


def test_a_table_of_measured_figures_is_kept():
    evidence = FAILED_QUERY_EVIDENCE + "\nMonth-to-month=234\nOne year=221\nTwo year=275"

    cleaned, removed = strip_unsupported_figures(INVENTED_TABLE, evidence)

    assert removed == 0
    assert cleaned == INVENTED_TABLE


def test_a_query_the_assistant_wrote_is_not_a_result_claim():
    answer = (
        "The query failed. ```sql\nSELECT Contract, COUNT(*) FROM data LIMIT 5;\n``` "
        "Ask for a preview."
    )

    cleaned, removed = strip_unsupported_figures(answer, FAILED_QUERY_EVIDENCE)

    assert removed == 0
    assert "LIMIT 5" in cleaned


def test_an_invented_count_in_prose_is_removed_too():
    answer = "The file holds 999 rows. Ask for a preview to see them."

    cleaned, removed = strip_unsupported_figures(answer, FAILED_QUERY_EVIDENCE)

    assert removed == 1
    assert "999" not in cleaned
    assert "Ask for a preview to see them." in cleaned


def test_numbering_the_answer_is_not_an_invented_figure():
    answer = "Two things to fix:\n1. Impute the ages.\n2. Drop the duplicates."

    cleaned, removed = strip_unsupported_figures(answer, FAILED_QUERY_EVIDENCE)

    assert removed == 0
    assert cleaned == answer


def test_a_streamed_buffer_is_split_only_at_finished_sentences():
    sentences, tail = split_complete_sentences("Impute the ages. Drop the dup")

    assert sentences == ["Impute the ages. "]
    assert tail == "Drop the dup"


def test_splitting_keeps_the_whitespace_so_lists_survive():
    answer = "Two fixes:\n- impute ages\n- drop duplicates. Then profile again."

    sentences, tail = split_complete_sentences(answer)

    assert sentences == ["Two fixes:\n- impute ages\n- drop duplicates. "]
    assert tail == "Then profile again."
    assert "".join(sentences) + tail == answer


def test_a_decimal_point_does_not_end_a_sentence():
    sentences, tail = split_complete_sentences("The mean is 0.85 and the median")

    assert sentences == []
    assert tail == "The mean is 0.85 and the median"


def test_a_metric_with_a_figure_is_a_claim_but_a_metric_alone_is_not():
    assert is_performance_claim("The model reached 94% accuracy.") is True
    assert is_performance_claim("Precision measures correct positive predictions.") is False
    assert is_performance_claim("There are 1,000 rows.") is False


# --- The stages together ---------------------------------------------------


async def test_a_dataset_question_retrieves_the_rule_and_its_triggered_exception(pipeline):
    await pipeline.initialize()
    signals = DatasetSignals(
        problem_type="regression",
        target_kind="numerical",
        row_count=500,
        missing_percentage=24.5,
        issue_terms=("missing",),
        known=True,
    )

    result = await pipeline.search("how should I handle missing values before modelling?", signals)

    assert result.context.startswith("Retrieved knowledge for this question:")
    assert result.citations
    assert result.indexed == len(pipeline.chunks)
    assert "Exception triggered by this dataset:" in result.evidence
    assert "do not impute with the median or the mean" in result.evidence
    assert len(result.context) < settings.RAG_CONTEXT_CHAR_BUDGET + 1000


async def test_retrieval_without_a_dataset_still_answers(pipeline):
    await pipeline.initialize()

    result = await pipeline.search("what is a random forest?")

    assert result.chunks
    assert result.signals.known is False
    assert "Exception triggered" not in result.evidence


async def test_an_empty_index_returns_nothing_rather_than_raising():
    retriever = RAGRetriever(store=InMemoryVectorStore(), knowledge_dir="/nonexistent")
    retriever.chunks = []
    retriever.is_initialized = True

    result = await retriever.search("anything")

    assert result.context == ""
    assert result.citations == []

LEAKED_BLOCK = (
    "Here is the SQL query:\n\n"
    "```sql\nSELECT Contract, COUNT(*) AS RowCount FROM data GROUP BY Contract;\n```\n\n"
    "TOOLS RUN FOR THIS TURN (real results, not guesses):\n"
    "run_sql ran successfully:\n"
    "3 rows returned.\n"
    "Contract=Two year, RowCount=250\n"
    "Contract=Month-to-month, RowCount=508\n"
    "Contract=One year, RowCount=272\n"
    "Answer using only the figures above. If a tool failed, say plainly what is "
    "missing and what the user can do next. Never invent a number that is not "
    "above, and never report model performance metrics, because no model was trained."
)


def test_a_copied_tool_block_loses_its_scaffolding_but_keeps_its_rows():
    cleaned, removed = strip_tool_scaffolding(LEAKED_BLOCK)

    assert removed
    assert "TOOLS RUN FOR THIS TURN" not in cleaned
    assert "ran successfully" not in cleaned
    assert "Answer using only the figures above" not in cleaned
    assert "```sql" in cleaned
    assert "- Contract=Two year, RowCount=250" in cleaned
    assert "- Contract=Month-to-month, RowCount=508" in cleaned
    assert "- Contract=One year, RowCount=272" in cleaned
    assert strip_tool_scaffolding(cleaned) == (cleaned, 0)


def test_an_honest_answer_is_left_exactly_as_it_was():
    text = "The North region leads with 1500. Check the missing Sales values next."

    assert strip_tool_scaffolding(text) == (text, 0)


def test_removing_scaffolding_keeps_the_space_between_sentences():
    text = (
        "TOOLS RUN FOR THIS TURN (real results, not guesses):\n"
        "run_sql ran successfully:\n"
        "3 rows returned. Next, check the ages."
    )

    cleaned, removed = strip_tool_scaffolding(text)

    assert removed
    assert "3 rows returned. Next, check the ages." in cleaned


def test_a_failed_tool_status_line_is_scaffolding_too():
    text = "export_table could not run:\nThe disk is full. Ask for a smaller export."

    cleaned, removed = strip_tool_scaffolding(text)

    assert removed
    assert "could not run" not in cleaned
    assert "The disk is full." in cleaned


def test_the_honest_failure_account_is_not_scaffolding():
    account = (
        "run_sql could not run: The query names a column \"nope\", which is not in this dataset.\n\n"
        "No results were produced, so no figures are reported for this question."
    )

    assert strip_tool_scaffolding(account) == (account, 0)


REAL_FILE = "query-result-03098d69c92b.csv"
INVENTED_FILE = "query-result-2c5f7d4a3b46.csv"


def test_an_invented_export_name_is_replaced_by_the_file_on_disk():
    text = f"Saved 250 rows and 9 columns to {INVENTED_FILE}. Download it below."

    corrected, count = correct_artifact_claims(text, REAL_FILE, 250)

    assert count == 1
    assert INVENTED_FILE not in corrected
    assert corrected == f"Saved 250 rows and 9 columns to {REAL_FILE}. Download it below."


def test_the_real_name_and_count_are_left_exactly_as_they_were():
    text = f"Saved 250 rows and 9 columns to {REAL_FILE}."

    assert correct_artifact_claims(text, REAL_FILE, 250) == (text, 0)


def test_a_row_count_carried_over_from_an_earlier_turn_is_corrected():
    text = f"Exported 1030 rows to {REAL_FILE}, one for every customer."

    corrected, count = correct_artifact_claims(text, REAL_FILE, 250)

    assert count == 1
    assert corrected == f"Exported 250 rows to {REAL_FILE}, one for every customer."


def test_every_verb_that_claims_a_write_is_checked():
    for verb in ("Saved", "saved", "Exported", "wrote"):
        text = f"{verb} 1030 rows to {REAL_FILE}."
        corrected, count = correct_artifact_claims(text, REAL_FILE, 250)
        assert count == 1, verb
        assert corrected == f"{verb} 250 rows to {REAL_FILE}."


def test_a_name_and_a_count_wrong_together_are_both_corrected():
    text = f"I wrote 1030 rows to {INVENTED_FILE} for you."

    corrected, count = correct_artifact_claims(text, REAL_FILE, 250)

    assert count == 2
    assert corrected == f"I wrote 250 rows to {REAL_FILE} for you."


def test_the_readers_own_uploaded_file_is_never_renamed():
    text = "I read telco_churn.csv and exported the Two year rows."

    assert correct_artifact_claims(text, REAL_FILE, 250) == (text, 0)


def test_a_filename_without_the_generated_suffix_is_not_an_export_claim():
    text = "The file sales-2024.csv holds the raw rows."

    assert correct_artifact_claims(text, REAL_FILE, 250) == (text, 0)


def test_no_attachment_means_nothing_to_correct():
    text = f"Saved 250 rows to {INVENTED_FILE}."

    assert correct_artifact_claims(text, "", 0) == (text, 0)


def test_a_count_that_is_not_a_write_claim_is_left_alone():
    text = "The dataset has 1030 rows, of which 250 are Two year contracts."

    assert correct_artifact_claims(text, REAL_FILE, 250) == (text, 0)


def test_an_excel_export_is_corrected_too():
    text = "Saved 1030 rows to query-result-2c5f7d4a3b46.xlsx."

    corrected, count = correct_artifact_claims(text, "query-result-03098d69c92b.xlsx", 250)

    assert count == 2
    assert corrected == "Saved 250 rows to query-result-03098d69c92b.xlsx."


def test_a_name_inside_a_link_or_backticks_is_still_corrected():
    text = f"Download [{INVENTED_FILE}](/api/v1/chat/exports/{INVENTED_FILE}) or `{INVENTED_FILE}`."

    corrected, count = correct_artifact_claims(text, REAL_FILE, 250)

    assert count == 3
    assert INVENTED_FILE not in corrected
    assert corrected.count(REAL_FILE) == 3


def test_an_uppercase_hex_suffix_is_the_same_invented_name():
    text = "Saved 250 rows to query-result-2C5F7D4A3B46.csv."

    corrected, count = correct_artifact_claims(text, REAL_FILE, 250)

    assert count == 1
    assert REAL_FILE in corrected


def test_correcting_twice_changes_nothing_more():
    text = f"Wrote 1030 rows to {INVENTED_FILE}."

    once, first = correct_artifact_claims(text, REAL_FILE, 250)
    twice, second = correct_artifact_claims(once, REAL_FILE, 250)

    assert first == 2
    assert second == 0
    assert twice == once


def test_a_singular_row_is_corrected_without_breaking_the_grammar():
    text = f"Saved 1030 row to {REAL_FILE}."

    corrected, count = correct_artifact_claims(text, REAL_FILE, 1)

    assert count == 1
    assert corrected == f"Saved 1 row to {REAL_FILE}."


def test_a_stale_column_count_is_corrected_to_the_file_that_was_written():
    text = f"Saved 250 rows and 9 columns to {REAL_FILE}."

    corrected, count = correct_artifact_claims(text, REAL_FILE, 250, 10)

    assert count == 1
    assert corrected == f"Saved 250 rows and 10 columns to {REAL_FILE}."


def test_a_wrong_row_and_column_count_are_both_corrected():
    text = f"Exported 1030 rows and 9 columns to {REAL_FILE}."

    corrected, count = correct_artifact_claims(text, REAL_FILE, 250, 10)

    assert count == 2
    assert corrected == f"Exported 250 rows and 10 columns to {REAL_FILE}."


def test_the_real_shape_of_the_file_is_left_exactly_as_it_was():
    text = f"Saved 250 rows and 10 columns to {REAL_FILE}."

    assert correct_artifact_claims(text, REAL_FILE, 250, 10) == (text, 0)


def test_advice_about_columns_is_not_a_claim_about_the_file():
    text = "Drop these 3 columns before modelling, and keep the other 10 columns."

    assert correct_artifact_claims(text, REAL_FILE, 250, 10) == (text, 0)


def test_a_column_count_is_left_alone_when_the_file_does_not_record_one():
    text = f"Saved 250 rows and 9 columns to {REAL_FILE}."

    assert correct_artifact_claims(text, REAL_FILE, 250) == (text, 0)


def test_a_single_column_file_reads_as_one_column():
    text = f"Saved 250 rows and 9 columns to {REAL_FILE}."

    corrected, count = correct_artifact_claims(text, REAL_FILE, 250, 1)

    assert count == 1
    assert corrected == f"Saved 250 rows and 1 column to {REAL_FILE}."
