from __future__ import annotations

from app.main_window import _format_local_dataset_context, _verify_local_reply


def test_format_local_dataset_context_includes_measured_stats():
    dataset = {
        "filename": "sales.csv",
        "row_count": 250,
        "column_count": 2,
        "missing_percentage": 4.5,
        "duplicate_rows": 3,
        "duplicate_percentage": 1.2,
        "columns": [
            {
                "name": "Revenue",
                "inferred_type": "numerical",
                "unique_count": 200,
                "missing_percentage": 2.0,
                "min": 10.0,
                "max": 500.0,
                "mean": 123.4567,
                "median": 100.0,
            },
            {
                "name": "Region",
                "inferred_type": "categorical",
                "unique_count": 3,
                "missing_percentage": 0.0,
                "top_categories": [{"value": "North", "count": 120}, {"value": "South", "count": 80}],
            },
        ],
    }
    text = _format_local_dataset_context(dataset)
    assert "sales.csv" in text
    assert "250 rows x 2 columns" in text
    assert "4.50%" in text
    assert "mean 123.5" in text
    assert "median 100" in text
    assert "North=120" in text


def test_verify_local_reply_strips_fabricated_scores_only():
    reply = "Your dataset has 250 rows. The model achieved 94% accuracy on validation."
    cleaned, removed = _verify_local_reply(reply)
    assert removed == 1
    assert "94%" not in cleaned
    assert "250 rows" in cleaned
    assert "No model has been trained" in cleaned

    r2_reply = "Try Ridge Regression. It reaches R² of 0.88."
    cleaned_r2, removed_r2 = _verify_local_reply(r2_reply)
    assert removed_r2 == 1
    assert "0.88" not in cleaned_r2

    teaching = "Precision measures how many predicted positives were correct."
    cleaned_t, removed_t = _verify_local_reply(teaching)
    assert removed_t == 0
    assert cleaned_t == teaching
