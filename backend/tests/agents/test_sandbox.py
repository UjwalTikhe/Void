from __future__ import annotations

import os

import pytest

from app.agents.sandbox import _child_env, run_python


async def test_printed_output_comes_back():
    outcome = await run_python("print('hello from the sandbox')")
    assert outcome.ok
    assert "hello from the sandbox" in outcome.stdout


async def test_a_dataframe_made_in_code_is_returned():
    outcome = await run_python("import pandas as pd\nresult = pd.DataFrame({'a': [1, 2, 3]})")
    assert outcome.ok
    assert len(outcome.dataframes) == 1
    frame = outcome.dataframes[0]
    assert frame["name"] == "result"
    assert frame["shape"] == [3, 1]
    assert frame["head"][0]["a"] == 1


async def test_the_dataset_is_handed_to_the_code_as_df(tmp_path):
    csv = tmp_path / "rows.csv"
    csv.write_text("region,sales\nNorth,10\nSouth,20\n", encoding="utf-8")
    outcome = await run_python("print(df.shape)\ntotals = df.groupby('region')['sales'].sum()", str(csv))
    assert outcome.ok
    assert "(2, 2)" in outcome.stdout
    assert outcome.dataframes[0]["name"] == "totals"


async def test_importing_outside_the_whitelist_is_refused():
    outcome = await run_python("import os\nprint(os.getcwd())")
    assert not outcome.ok
    assert "not allowed in the analysis sandbox" in outcome.error


async def test_open_is_not_available():
    outcome = await run_python("open('secrets.txt', 'w').write('x')")
    assert not outcome.ok
    assert "open" in outcome.error


async def test_a_crash_reports_the_line_and_the_kind():
    outcome = await run_python("x = 1\ny = 0\nprint(x / y)")
    assert not outcome.ok
    assert "ZeroDivisionError" in outcome.error
    assert "line 3" in outcome.error


async def test_a_runaway_loop_is_killed_at_the_timeout():
    outcome = await run_python("while True:\n    pass", timeout=2)
    assert not outcome.ok
    assert outcome.timed_out
    assert "stopped" in outcome.error


def test_server_secrets_are_not_handed_to_the_child(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "leak-me")
    monkeypatch.setenv("LLM_API_KEY", "leak-me-too")
    env = _child_env()
    assert "JWT_SECRET_KEY" not in env
    assert "LLM_API_KEY" not in env
    assert env["PYTHONUTF8"] == "1"


async def test_allowed_modules_still_import():
    outcome = await run_python("import math, statistics\nprint(math.floor(2.7), statistics.mean([1, 2, 3]))")
    assert outcome.ok
    assert "2 2" in outcome.stdout
