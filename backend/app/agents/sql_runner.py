"""Runs one read-only SQL query inside this throwaway interpreter.

Started by app/agents/sql.py with `python -I`. DuckDB is opened in memory with
external file access disabled, so the only table a query can reach is the one
dataset this process was handed. Nothing here can read another file, open a
socket, install an extension or write to disk.
"""
from __future__ import annotations

import json
import re
import sys

MAX_ROWS = 200
MAX_EXPORT_ROWS = 100_000

_SAFE_CONFIG = {
    "enable_external_access": False,
    "autoinstall_known_extensions": False,
    "autoload_known_extensions": False,
    "memory_limit": "512MB",
    "threads": 1,
}


def _table_alias(dataset_path: str) -> str | None:
    stem = re.sub(r"[^a-z0-9_]+", "_", dataset_path.replace("\\", "/").rsplit("/", 1)[-1].split(".")[0].lower())
    stem = stem.strip("_")
    if not stem or stem[0].isdigit() or stem == "data":
        return None
    return stem


def _load(dataset_path: str):
    import pandas as pd

    if dataset_path.lower().endswith((".xlsx", ".xlsm", ".xls")):
        return pd.read_excel(dataset_path)
    return pd.read_csv(dataset_path)


_TABLE_REF = re.compile(r"\b(?:from|join)\s+([A-Za-z_]\w*)\b(?!\s*\()", re.IGNORECASE)
_CTE = re.compile(r"\bwith\b", re.IGNORECASE)


def _retarget(query: str, names: set[str]) -> tuple[str, str]:
    """Point a lone wrong table name at the one dataset this process holds.

    A small planner writes ``FROM your_data`` even when told the table is ``data``.
    Nothing else is registered here, so that name can only mean this dataset;
    correcting it runs the reader's question instead of failing it. The correction
    is reported so the answer never claims to have run a query it did not.
    """
    if _CTE.search(query):
        return query, ""
    referenced = {match.group(1).lower() for match in _TABLE_REF.finditer(query)}
    if len(referenced) != 1:
        return query, ""
    wrong = referenced.pop()
    if wrong in names:
        return query, ""

    def swap(match: re.Match) -> str:
        return match.group(0)[: match.start(1) - match.start(0)] + "data"

    fixed = _TABLE_REF.sub(swap, query)
    note = (
        f'The query named the table "{wrong}", which is not in this dataset. '
        'It was run against "data", the only table available.'
    )
    return fixed, note


def _answer(query: str, dataset_path: str | None, max_rows: int = MAX_ROWS) -> dict:
    try:
        import duckdb
    except ImportError:
        return {"error": "The SQL engine is not installed on this server, so no query can run."}
    import pandas as pd

    statements = duckdb.extract_statements(query)
    if len(statements) != 1:
        return {"error": "Send one query at a time. This tool runs a single SELECT statement."}
    if str(statements[0].type) != "StatementType.SELECT":
        return {
            "error": "This tool only reads data. Ask a SELECT question; it cannot insert, "
                     "update, delete or create anything."
        }

    connection = duckdb.connect(":memory:", config=_SAFE_CONFIG)
    note = ""
    try:
        if dataset_path:
            frame = _load(dataset_path)
            connection.register("data", frame)
            alias = _table_alias(dataset_path)
            if alias:
                connection.register(alias, frame)
            query, note = _retarget(query, {"data", alias} - {None})

        result = connection.execute(query)
        columns = [str(column[0]) for column in result.description]
        rows = result.fetchmany(max_rows + 1)
    finally:
        connection.close()

    truncated = len(rows) > max_rows
    frame = pd.DataFrame(rows[:max_rows], columns=columns)
    return {
        "query": query,
        "note": note,
        "columns": columns,
        "rows": json.loads(frame.to_json(orient="records", date_format="iso")),
        "row_count": len(frame),
        "truncated": truncated,
    }


_MISSING_TABLE = re.compile(r"Table with name (\S+) does not exist", re.IGNORECASE)
_MISSING_COLUMN = re.compile(r'Referenced column "([^"]+)" not found', re.IGNORECASE)
_SQL_ECHO = re.compile(r"\nLINE \d+:.*", re.DOTALL)


def _plain_error(exc: Exception) -> str:
    """The reason in words. A caret-marked echo of the SQL helps nobody read it."""
    text = _SQL_ECHO.sub("", str(exc)).strip()
    table = _MISSING_TABLE.search(text)
    if table:
        return (
            f'The query reads from a table called "{table.group(1)}", which is not in this '
            'dataset. The only table a query can read here is "data".'
        )
    column = _MISSING_COLUMN.search(text)
    if column:
        return (
            f'The query names a column "{column.group(1)}", which is not in this dataset. '
            "Ask for a preview of the file to see its real column names."
        )
    reason = text.split("\n")[0].strip()
    return f"The query could not run: {reason}" if reason else "The query could not run."


def main() -> None:
    request = json.load(sys.stdin)
    limit = min(int(request.get("max_rows") or MAX_ROWS), MAX_EXPORT_ROWS)
    try:
        answer = _answer(request["query"], request.get("dataset_path"), limit)
    except Exception as exc:
        # The query author needs the reason, but not this server's file paths.
        answer = {"error": _plain_error(exc)}
    print(json.dumps(answer))


if __name__ == "__main__":
    main()