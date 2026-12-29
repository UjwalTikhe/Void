import pytest
from app.engines.intent_parser.service import IntentParserService


@pytest.fixture
def parser():
    return IntentParserService()


def test_empty_requirement_falls_back_to_suggested_type(parser):
    intent = parser.parse(None, target_column="Churn", suggested_problem_type="binary_classification")
    assert intent.problem_type == "binary_classification"
    assert intent.target_column == "Churn"
    assert intent.priority == "balanced"


def test_no_requirement_no_suggestion_defaults_clustering(parser):
    intent = parser.parse("", None, None)
    assert intent.problem_type == "clustering"
    assert "modeling approach" in intent.goal_statement


def test_churn_text_classified_binary(parser):
    intent = parser.parse("Predict which telecom customers will churn next month.", "Churn")
    assert intent.problem_type == "binary_classification"
    assert "telecom" in intent.domain_hints


def test_price_text_regression(parser):
    intent = parser.parse("Estimate the price of a house based on its features.")
    assert intent.problem_type == "regression"
    assert "real estate" in intent.domain_hints


def test_clustering_text(parser):
    intent = parser.parse("Group customers into segments for a marketing campaign.")
    assert intent.problem_type == "clustering"
    assert "marketing" in intent.domain_hints


def test_time_series_beats_classification(parser):
    intent = parser.parse("Forecast monthly sales over time for the next quarter.")
    assert intent.problem_type == "time_series"


def test_interpretability_priority(parser):
    intent = parser.parse("We need an explainable model for regulatory audit of loan default.")
    assert intent.priority == "interpretability"
    assert "explainability required" in intent.constraints
    assert "banking/finance" in intent.domain_hints


def test_speed_priority(parser):
    intent = parser.parse("Need fast real-time predictions with low latency.")
    assert intent.priority == "speed"
    assert "fast prediction required" in intent.constraints


def test_accuracy_priority(parser):
    intent = parser.parse("Maximize accuracy, we want the best performing model.")
    assert intent.priority == "accuracy"


def test_goal_statement_truncates_long_text(parser):
    long_text = "word " * 200
    intent = parser.parse(long_text, "y")
    assert len(intent.goal_statement) <= 300


def test_suggested_type_used_when_text_ambiguous(parser):
    intent = parser.parse("analyze the data please", target_column="Price",
                          suggested_problem_type="regression")
    assert intent.problem_type == "regression"
