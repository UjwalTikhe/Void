"""The report composer must only ever surface values that were actually computed."""

from types import SimpleNamespace

from app.db.repositories.analysis_repository import AnalysisResultModel
from app.db.repositories.profile_repository import ColumnProfile, DatasetProfileModel
from app.engines.intent_parser.schemas import IntentModel
from app.engines.preprocessing.schemas import PreprocessingPlan, PreprocessingStep
from app.engines.preprocessing_preview.schemas import PreviewResult
from app.engines.problem_detection.schemas import ProblemStatement
from app.engines.recommendation.schemas import Recommendation
from app.engines.reporting import compose_report, render_html, render_markdown
from app.engines.sensitivity.schemas import ScenarioResult, SensitivityResult

INVENTED = ("Finding 1", "Recommendation 1", "Assumption 1", "Data source 1", "Limitation 1", "Next step 1")


def _analysis() -> AnalysisResultModel:
    return AnalysisResultModel(
        dataset_id="ds-1",
        project_id="prj-1",
        user_id="u-1",
        status="completed",
        requirement="predict churn and explain it",
        target_column="churn",
        problem_type="binary_classification",
        intent=IntentModel(
            problem_type="binary_classification",
            target_column="churn",
            priority="interpretability",
            goal_statement="Identify customers about to leave and explain why.",
            constraints=["must be explainable"],
            domain_hints=["telecom"],
        ),
        quality={
            "row_count": 300,
            "column_count": 8,
            "overall_score": 71.4,
            "issues": [
                {
                    "check": "missing_values",
                    "severity": "warning",
                    "title": "Empty cells in tenure",
                    "message": "12% of tenure values are empty.",
                    "columns": ["tenure"],
                }
            ],
            "fairness": [
                {
                    "attribute": "gender",
                    "finding_type": "representation",
                    "message": "gender is 88% one value.",
                    "metric": 0.88,
                }
            ],
            "sensitive_attributes": ["gender"],
        },
        target_candidates=[],
        suggested_target="churn_flag",
        problems=[
            ProblemStatement(
                problem_type="missing_values",
                title="Missing values",
                description="tenure is partly empty.",
                severity="warning",
                evidence_columns=["tenure"],
                affects="preprocessing",
            )
        ],
        preprocessing_plan=PreprocessingPlan(
            steps=[
                PreprocessingStep(
                    order=1,
                    action="impute_median",
                    title="Fill empty tenure values",
                    columns=["tenure"],
                    rationale="Median keeps the distribution stable.",
                    addresses="missing_values",
                )
            ]
        ),
        preprocessing_preview=PreviewResult(
            steps_applied=["impute_median"],
            rows_before=300,
            rows_after=300,
            columns_before=8,
            columns_after=9,
            dropped_columns=[],
            added_columns=["tenure_imputed"],
        ),
        recommendations=[
            Recommendation(
                algorithm_id="logistic_regression",
                name="Logistic Regression",
                category="linear_model",
                match_score=82.0,
                reasons=["Small tabular data with a binary outcome."],
                caveats=["Assumes a roughly linear boundary."],
                required_preprocessing=["scaling"],
            )
        ],
        sensitivity=SensitivityResult(
            baseline_top_id="logistic_regression",
            baseline_top_name="Logistic Regression",
            scenarios=[
                ScenarioResult(
                    scenario="accuracy_first",
                    priority="accuracy",
                    top=Recommendation(
                        algorithm_id="gradient_boosting",
                        name="Gradient Boosting",
                        category="ensemble",
                        match_score=88.0,
                    ),
                )
            ],
            stability="moderate",
            message="One priority changed the top pick.",
        ),
        engine_version="1.0.0",
    )


def _profile() -> DatasetProfileModel:
    return DatasetProfileModel(
        dataset_id="ds-1",
        row_count=300,
        column_count=8,
        numerical_count=5,
        categorical_count=3,
        missing_cells_total=40,
        missing_cells_percentage=1.7,
        duplicate_rows=0,
        duplicate_percentage=0.0,
        memory_usage_bytes=38600,
        columns=[
            ColumnProfile(
                name="tenure",
                dtype="float64",
                inferred_semantic_type="numerical",
                unique_count=72,
                missing_count=36,
                missing_percentage=12.0,
            )
        ],
    )


def _compose(profile=_profile(), analysis=_analysis()):
    project = SimpleNamespace(name="Churn Study", requirement="predict churn and explain it")
    dataset = SimpleNamespace(original_filename="customers.csv")
    return compose_report(project=project, dataset=dataset, profile=profile, analysis=analysis)


def test_sections_carry_real_values():
    report = _compose()
    by_id = {section.id: section for section in report.sections}

    assert report.title == "Churn Study — decision analysis report"
    assert set(by_id) == {
        "summary", "goal", "data", "quality", "target", "problems",
        "preparation", "options", "sensitivity", "scope",
    }

    summary = {metric.label: metric.value for metric in by_id["summary"].metrics}
    assert summary["Rows"] == "300"
    assert summary["Data health"] == "71/100"
    assert summary["Algorithms ranked"] == "1"

    assert by_id["goal"].paragraphs[0].endswith("predict churn and explain it")
    assert "Identify customers about to leave" in by_id["goal"].paragraphs[1]

    assert by_id["data"].table.rows[0][0] == "tenure"
    assert by_id["data"].table.rows[0][3] == "12.0%"

    quality_titles = [item.title for item in by_id["quality"].items]
    assert "Empty cells in tenure" in quality_titles
    assert any(item.title.startswith("Fairness — gender") for item in by_id["quality"].items)

    assert by_id["target"].items[0].body == "churn"
    assert by_id["target"].items[1].body == "churn_flag"

    assert by_id["preparation"].items[0].title == "1. Fill empty tenure values"
    assert by_id["options"].items[0].meta.startswith("fit 82/100")
    assert "Gradient Boosting" in by_id["sensitivity"].table.rows[0][1]


def test_no_invented_content():
    report = _compose()
    dumped = report.model_dump_json()
    for placeholder in INVENTED:
        assert placeholder not in dumped

    markdown = render_markdown(report)
    for placeholder in INVENTED:
        assert placeholder not in markdown


def test_scope_states_recommendation_only():
    report = _compose()
    scope = next(section for section in report.sections if section.id == "scope")
    text = " ".join(scope.paragraphs).lower()
    assert "no model was trained" in text
    assert "accuracy" in text and "auc" in text


def test_missing_records_drop_their_sections():
    report = _compose(profile=None)
    ids = {section.id for section in report.sections}
    assert "data" not in ids

    bare = _analysis()
    bare.quality = None
    bare.preprocessing_plan = None
    bare.sensitivity = None
    bare.intent = None
    bare.requirement = ""
    report = _compose(profile=None, analysis=bare)
    ids = {section.id for section in report.sections}
    assert ids == {"summary", "goal", "target", "problems", "options", "scope"}
    goal = next(section for section in report.sections if section.id == "goal")
    assert goal.paragraphs == ["You asked for: predict churn and explain it"]
    assert report.sections[0].note == "Project requirement: predict churn and explain it"
    assert "No column was confirmed" not in " ".join(report.sections[0].paragraphs)


def test_markdown_and_html_export_are_readable_and_escaped():
    analysis = _analysis()
    analysis.problems = [
        ProblemStatement(
            problem_type="injection",
            title="<script>alert('x')</script>",
            description="A & B < C",
            severity="critical",
            evidence_columns=["gender"],
            affects="all",
        )
    ]
    profile = _profile()
    profile.columns = [
        ColumnProfile(
            name="col|pipe",
            dtype="object",
            inferred_semantic_type="categorical",
            unique_count=2,
            missing_percentage=0.0,
        )
    ]
    report = _compose(profile=profile, analysis=analysis)

    markdown = render_markdown(report)
    assert "# Churn Study — decision analysis report" in markdown
    assert "col\\|pipe" in markdown  # pipes inside table cells stay inside their cell
    assert "<script>" in markdown  # markdown is plain text, not rendered

    html = render_html(report)
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html
    assert "A &amp; B &lt; C" in html
