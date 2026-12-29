from __future__ import annotations

from pathlib import Path
from typing import Any
import pytest
from PyQt6.QtWidgets import QApplication

from app.config import DesktopConfig
from app.main_window import MainWindow
from app.services.companion_engine import DataAnalystCompanion, OKFRAGRetriever
from app.services.okf_compiler import OKFCompiler


@pytest.fixture
def sample_dataset_profile() -> dict[str, Any]:
    return {
        "filename": "customer_churn.csv",
        "row_count": 1000,
        "column_count": 5,
        "missing_percentage": 4.5,
        "duplicate_percentage": 0.2,
        "columns": [
            {
                "name": "tenure",
                "type": "numeric",
                "missing_count": 20,
                "missing_percentage": 2.0,
                "mean": 32.4,
                "std": 24.5,
                "min": 0,
                "max": 72,
            },
            {
                "name": "MonthlyCharges",
                "type": "numeric",
                "missing_count": 10,
                "missing_percentage": 1.0,
                "mean": 64.76,
                "std": 30.09,
                "min": 18.25,
                "max": 118.75,
            },
            {
                "name": "Contract",
                "type": "categorical",
                "missing_count": 0,
                "missing_percentage": 0.0,
                "distinct_count": 3,
                "top_categories": [
                    {"value": "Month-to-month", "count": 550},
                    {"value": "Two year", "count": 250},
                    {"value": "One year", "count": 200},
                ],
            },
            {
                "name": "PaymentMethod",
                "type": "categorical",
                "missing_count": 15,
                "missing_percentage": 1.5,
                "distinct_count": 4,
                "top_categories": [
                    {"value": "Electronic check", "count": 340},
                    {"value": "Mailed check", "count": 230},
                    {"value": "Bank transfer", "count": 220},
                    {"value": "Credit card", "count": 210},
                ],
            },
            {
                "name": "Churn",
                "type": "categorical",
                "missing_count": 0,
                "missing_percentage": 0.0,
                "distinct_count": 2,
                "top_categories": [
                    {"value": "No", "count": 734},
                    {"value": "Yes", "count": 266},
                ],
            },
        ],
    }


def test_okf_compiler_generates_six_dossiers(tmp_path: Path, sample_dataset_profile: dict[str, Any]) -> None:
    compiler = OKFCompiler(base_dir=tmp_path / "okf")
    bundle = compiler.compile_bundle("proj_test_123", sample_dataset_profile)

    assert bundle["project_id"] == "proj_test_123"
    assert len(bundle["dossiers"]) == 6
    assert bundle["detected_problem_type"] == "binary_classification"
    assert bundle["detected_target"]["name"] == "Churn"

    # Verify all 6 files exist on disk
    okf_dir = Path(bundle["okf_directory"])
    expected_files = [
        "01_dataset_overview.md",
        "02_data_quality_and_anomalies.md",
        "03_target_and_task_blueprint.md",
        "04_preprocessing_and_pipeline.md",
        "05_ml_methodology_playbook.md",
        "06_pitfalls_exceptions_and_rules.md",
    ]
    for fname in expected_files:
        p = okf_dir / fname
        assert p.exists(), f"File {fname} was not created"
        content = p.read_text(encoding="utf-8")
        assert len(content) > 100, f"File {fname} is suspiciously short"


def test_okf_rag_retriever_links_exceptions(tmp_path: Path, sample_dataset_profile: dict[str, Any]) -> None:
    compiler = OKFCompiler(base_dir=tmp_path / "okf")
    bundle = compiler.compile_bundle("proj_rag_test", sample_dataset_profile)

    retriever = OKFRAGRetriever()
    retriever.index_bundle(bundle)
    assert len(retriever.chunks) >= 6

    # Test retrieval for an exception query
    results = retriever.retrieve("why is accuracy bad on imbalanced data?", top_k=3)
    assert len(results) > 0
    top_chunk = results[0]
    # Pitfalls and exceptions should be prioritized for exception queries
    assert "exception" in top_chunk.source.lower() or "pitfalls" in top_chunk.source.lower() or "imbalance" in top_chunk.content.lower()


def test_companion_engine_handles_diverse_queries(tmp_path: Path, sample_dataset_profile: dict[str, Any]) -> None:
    companion = DataAnalystCompanion(base_dir=tmp_path / "okf")
    project = {
        "id": "proj_companion_1",
        "name": "Customer Churn Analysis",
        "dataset": sample_dataset_profile,
    }

    # 1. Casual / slang greeting
    res_greet = companion.generate_response("yo sup", project)
    assert "DataMentor" in res_greet
    assert "customer_churn.csv" in res_greet

    # 2. Beginner confused query
    res_lost = companion.generate_response("idk where to start im totally lost", project)
    assert "Action Plan" in res_lost or "Roadmap" in res_lost or "Step 1" in res_lost
    assert "Churn" in res_lost

    # 3. ELI5 concept query
    res_eli5 = companion.generate_response("explain overfitting like i am 5", project)
    assert "student" in res_eli5.lower() or "memorized" in res_eli5.lower() or "exam" in res_eli5.lower()

    # 4. Model comparison query
    res_compare = companion.generate_response("what is the difference between random forest and xgboost?", project)
    assert "Random Forest" in res_compare
    assert "XGBoost" in res_compare

    # 5. Code request query
    res_code = companion.generate_response("give me python scikit-learn code for this", project)
    assert "```python" in res_code
    assert "Pipeline" in res_code
    assert "tenure" in res_code or "MonthlyCharges" in res_code

    # 6. Exception & pitfall query
    res_trap = companion.generate_response("why shouldn't I just use accuracy score?", project)
    assert "Accuracy Paradox" in res_trap or "imbalanced" in res_trap.lower()


def test_main_window_chat_integration(tmp_path: Path, sample_dataset_profile: dict[str, Any]) -> None:
    app = QApplication.instance() or QApplication([])
    config = DesktopConfig(data_directory=tmp_path, smoke_test=True)
    window = MainWindow(config)
    window.show()
    app.processEvents()

    # Create project with dataset
    project = window.store.create_project("OKF Test Project")
    window.store.attach_dataset(project["id"], sample_dataset_profile)
    window._load_projects(select_id=project["id"])
    window._render_project(project["id"])
    app.processEvents()

    # Send a query
    window.assistant_prompt.setPlainText("Which model should I use for Churn?")
    window._send_prompt(window.assistant_prompt)
    app.processEvents()

    chat_text = window.chat_view.toPlainText()
    assert "Random Forest" in chat_text or "Classification" in chat_text or "Churn" in chat_text

    window.close()
    app.processEvents()
