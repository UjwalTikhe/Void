from __future__ import annotations

from app.agents.row_filter import asks_for_subset, row_filter
from app.agents.tools import _narrow

COLUMNS = [
    ("Contract", False),
    ("Churn", False),
    ("Age", True),
    ("MonthlyCharges", True),
    ("CustomerID", False),
]


def test_a_quoted_plain_words_filter_becomes_a_where_condition():
    message = "Export only the rows where Contract is 'Two year' to a CSV file I can download."
    assert row_filter(message, COLUMNS) == "\"Contract\" = 'Two year'"


def test_a_bare_value_stops_before_the_file_request():
    assert row_filter("export rows where Contract is Two year to csv", COLUMNS) == (
        "\"Contract\" = 'Two year'"
    )


def test_a_hyphenated_value_survives_as_one_literal():
    assert row_filter("save the rows where Contract is Month-to-month as csv", COLUMNS) == (
        "\"Contract\" = 'Month-to-month'"
    )


def test_a_numeric_column_compared_with_a_number_stays_numeric():
    assert row_filter("export customers where Age > 60", COLUMNS) == '"Age" > 60'
    assert row_filter("export where MonthlyCharges at least 100.5", COLUMNS) == (
        '"MonthlyCharges" >= 100.5'
    )


def test_a_number_written_against_a_text_column_is_quoted():
    assert row_filter("export where CustomerID is 123", COLUMNS) == "\"CustomerID\" = '123'"


def test_two_conditions_are_both_kept():
    message = "export the rows where Contract is Two year and Churn is No"
    assert row_filter(message, COLUMNS) == "\"Contract\" = 'Two year' AND \"Churn\" = 'No'"


def test_negation_and_range_words_map_to_sql():
    assert row_filter("where Churn is not Yes", COLUMNS) == "\"Churn\" != 'Yes'"
    assert row_filter("where Age greater than or equal to 65", COLUMNS) == '"Age" >= 65'
    assert row_filter("where Age less than 30", COLUMNS) == '"Age" < 30'


def test_a_column_mentioned_without_a_comparison_is_not_a_filter():
    assert row_filter("export the Contract column as csv", COLUMNS) is None
    assert row_filter("give me a file of the whole dataset", COLUMNS) is None


def test_a_column_that_is_not_in_the_profile_is_never_invented():
    assert row_filter("export where Region is North", COLUMNS) is None


def test_a_value_is_a_literal_not_executable_text():
    assert row_filter('export where Contract is "O\'Brien"', COLUMNS) == (
        "\"Contract\" = 'O''Brien'"
    )
    # The quoted span is the value; anything after it is dropped, never run.
    assert row_filter("export where Contract is 'x' OR 1=1 --", COLUMNS) == (
        "\"Contract\" = 'x'"
    )


def test_a_column_name_is_matched_loosely_but_quoted_exactly():
    columns = [("Order_Date", False), ('Odd"Name', False)]
    assert row_filter("export where order date is 2024-01-01", columns) == (
        '"Order_Date" = \'2024-01-01\''
    )
    assert row_filter('export where Odd"Name is x', columns) == '"Odd""Name" = \'x\''


def test_the_same_condition_twice_is_written_once():
    message = "where Contract is Two year and Contract is Two year"
    assert row_filter(message, COLUMNS) == "\"Contract\" = 'Two year'"


def test_a_subset_request_is_recognised_even_when_no_filter_can_be_read():
    assert asks_for_subset("export only the rows where Contract is Two year")
    assert asks_for_subset("just the churned customers as csv")
    assert not asks_for_subset("export the first 5 rows as csv")
    assert not asks_for_subset("download the whole dataset")


def test_a_filter_is_added_before_any_limit():
    assert _narrow("SELECT * FROM data LIMIT 5", "\"Age\" > 60") == (
        'SELECT * FROM data WHERE "Age" > 60 LIMIT 5'
    )
    assert _narrow("SELECT * FROM data", "\"Age\" > 60") == (
        'SELECT * FROM data WHERE "Age" > 60'
    )