from __future__ import annotations

import os

import pytest
from mongomock_motor import AsyncMongoMockClient

from app.db.repositories.dataset_repository import DatasetModel, DatasetRepository
from app.db.repositories.profile_repository import ProfileRepository
from app.engines.analysis.service import DecisionAnalysisService
from app.engines.profiling.service import ProfilingService
from app.rag.okf_dataset_compiler import NO_MODEL_NOTE, OKFDatasetCompiler, dossier_directory
from app.rag.retriever import RAGRetriever
from app.rag.vector_store import InMemoryVectorStore
from app.rag.verify import verify_answer

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
SYNTHETIC_DIR = os.path.join(PROJECT_ROOT, "datasets", "synthetic")


@pytest.fixture
def db():
    return AsyncMongoMockClient()["dossier_test"]


@pytest.fixture
async def dataset(db):
    path = os.path.join(SYNTHETIC_DIR, "binary_classification.csv")
    return await DatasetRepository(db).create(DatasetModel(
        project_id="p1", user_id="u1", filename="churn.csv",
        original_filename="churn.csv", file_size=os.path.getsize(path),
        file_type="csv", mime_type="text/csv", storage_path=path, dataset_hash="h",
    ))


@pytest.fixture
async def analysed(db, dataset):
    return await DecisionAnalysisService(db).run(
        str(dataset.id), "p1", "u1", requirement="Predict telecom customer churn.")


def read(directory, name):
    return (directory / name).read_text(encoding="utf-8")


async def test_the_analysis_leaves_a_dossier_for_its_own_dataset(db, dataset, analysed, dossier_root):
    directory = dossier_directory("p1", str(dataset.id))

    assert directory.is_dir()
    assert directory.parent == dossier_root / "p1"
    assert len(list(directory.glob("*.md"))) == 6


async def test_the_dossier_repeats_the_engines_findings_not_new_ones(db, dataset, analysed):
    directory = dossier_directory("p1", str(dataset.id))
    target = read(directory, "03_target_and_task.md")
    models = read(directory, "05_model_recommendations.md")
    plan = read(directory, "04_preprocessing_plan.md")

    assert f"Target column: {analysed.target_column}" in target
    assert "binary classification" in target
    for recommendation in analysed.recommendations:
        assert recommendation.name in models
    for step in analysed.preprocessing_plan.steps:
        assert step.title in plan


async def test_no_dossier_claims_a_measured_model_result(db, dataset, analysed):
    directory = dossier_directory("p1", str(dataset.id))
    models = read(directory, "05_model_recommendations.md")

    assert NO_MODEL_NOTE in models
    assert not verify_answer(models, evidence="").performance_claims


async def test_a_dossier_is_plain_text_without_decoration(db, dataset, analysed):
    directory = dossier_directory("p1", str(dataset.id))
    text = "\n".join(read(directory, path.name) for path in sorted(directory.glob("*.md")))

    assert text.isascii()
    assert "MANDATORY" not in text
    assert "★" not in text


async def test_a_profile_alone_still_compiles_and_says_what_is_missing(db, dataset):
    profile = await ProfilingService(db).profile_dataset(str(dataset.id))
    directory = dossier_directory("p1", str(dataset.id))

    OKFDatasetCompiler().compile(profile, None, project_id="p1", filename="churn.csv")

    assert "rows and" in read(directory, "01_dataset_overview.md")
    assert "No target column has been chosen yet" in read(directory, "03_target_and_task.md")
    assert "Run the analysis" in read(directory, "04_preprocessing_plan.md")


async def test_a_triggered_exception_is_written_into_the_dossier(db, dataset, analysed, dossier_root):
    profile = await ProfileRepository(db).find_by_dataset(str(dataset.id))
    profile.missing_cells_percentage = 30.0
    directory = dossier_directory("p1", str(dataset.id))

    OKFDatasetCompiler().compile(profile, analysed, project_id="p1")
    exceptions = read(directory, "06_exceptions.md")

    assert "What to do instead:" in exceptions
    assert "30.0%" in exceptions


async def test_chat_retrieves_the_datasets_own_dossier(db, dataset, analysed):
    retriever = RAGRetriever(store=InMemoryVectorStore())

    result = await retriever.search(
        "which model was recommended for my churn data and why",
        project_id="p1",
        dataset_id=str(dataset.id),
    )

    dossier_hits = [c for c in result.chunks if c.source == "dataset_dossier"]
    assert dossier_hits
    assert "Dataset dossier:" in result.context


async def test_another_project_cannot_retrieve_this_datasets_dossier(db, dataset, analysed):
    retriever = RAGRetriever(store=InMemoryVectorStore())

    result = await retriever.search(
        "which model was recommended for my churn data and why",
        project_id="p2",
        dataset_id=str(dataset.id),
    )

    assert all(chunk.source != "dataset_dossier" for chunk in result.chunks)


async def test_a_recompiled_dossier_is_picked_up_without_reindexing_the_corpus(db, dataset, analysed):
    retriever = RAGRetriever(store=InMemoryVectorStore())
    await retriever.search("churn", project_id="p1", dataset_id=str(dataset.id))
    indexed = len(retriever.chunks)

    directory = dossier_directory("p1", str(dataset.id))
    (directory / "07_extra.md").write_text("## Extra\nA newly added note.", encoding="utf-8")
    await retriever.search("newly added note", project_id="p1", dataset_id=str(dataset.id))

    assert len(retriever.chunks) == indexed
    assert len(retriever._dossiers[directory][1]) > 6