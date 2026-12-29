"""Runs one untrusted script inside this throwaway interpreter and prints a JSON envelope.

Started by app/agents/sandbox.py with `python -I`, so it sees no server memory, no database
handles and no inherited secrets. The script itself runs against a builtins whitelist and an
import whitelist; everything else raises before it can do anything.
"""
from __future__ import annotations

import importlib
import io
import json
import sys
import traceback
from contextlib import redirect_stderr, redirect_stdout

ALLOWED_BUILTINS = {
    name: getattr(__builtins__, name) if not isinstance(__builtins__, dict) else __builtins__[name]
    for name in (
        "abs", "all", "any", "bool", "dict", "divmod", "enumerate", "filter", "float",
        "format", "frozenset", "int", "isinstance", "issubclass", "iter", "len", "list",
        "map", "max", "min", "next", "print", "range", "repr", "reversed", "round", "set",
        "slice", "sorted", "str", "sum", "tuple", "zip",
        "Exception", "ValueError", "TypeError", "KeyError", "IndexError", "ZeroDivisionError",
        "ArithmeticError", "AttributeError", "RuntimeError", "StopIteration",
    )
}

ALLOWED_MODULES = frozenset(
    {
        "pandas", "numpy", "math", "statistics", "datetime", "collections",
        "itertools", "functools", "re", "decimal", "string",
    }
)

MAX_HEAD_ROWS = 20


def _safe_import(name: str, globals=None, locals=None, fromlist=(), level=0):
    root = name.split(".")[0]
    if root not in ALLOWED_MODULES:
        raise ImportError(f"importing '{name}' is not allowed in the analysis sandbox")
    return importlib.import_module(name)


def _namespace(dataset_path: str | None) -> dict:
    import numpy as np
    import pandas as pd

    namespace: dict = {
        "__builtins__": {**ALLOWED_BUILTINS, "__import__": _safe_import},
        "__name__": "__sandbox__",
        "pd": pd,
        "np": np,
    }
    if dataset_path:
        lowered = dataset_path.lower()
        if lowered.endswith((".xlsx", ".xlsm", ".xls")):
            namespace["df"] = pd.read_excel(dataset_path)
        else:
            namespace["df"] = pd.read_csv(dataset_path)
        namespace["DATASET_PATH"] = dataset_path
    return namespace


def _serialize(name: str, df) -> dict:
    return {
        "name": name,
        "columns": [str(column) for column in df.columns],
        "shape": list(df.shape),
        "dtypes": {str(column): str(dtype) for column, dtype in df.dtypes.items()},
        "head": json.loads(df.head(MAX_HEAD_ROWS).to_json(orient="records", date_format="iso")),
    }


def main() -> None:
    request = json.load(sys.stdin)
    namespace = _namespace(request.get("dataset_path"))

    import pandas as pd

    stdout, stderr = io.StringIO(), io.StringIO()
    error: str | None = None
    try:
        with redirect_stdout(stdout), redirect_stderr(stderr):
            exec(compile(request["code"], "<analysis>", "exec"), namespace)
    except Exception:
        # The model that wrote this code needs the failure, but not our file paths.
        kind, value, _ = sys.exc_info()
        last = traceback.extract_tb(sys.exc_info()[2])[-1]
        error = f"{kind.__name__} at line {last.lineno}: {value}"

    produced: list[tuple[str, object]] = []
    for name, value in namespace.items():
        # "df" is the input the runner handed over, not something the analysis produced.
        if name.startswith("_") or name == "df":
            continue
        if isinstance(value, pd.DataFrame):
            produced.append((name, value))
        elif isinstance(value, pd.Series):
            # "sales by region" is a Series, and it is usually the whole point of the run.
            produced.append((name, value.rename(value.name or "value").reset_index()))
    dataframes = [_serialize(name, frame) for name, frame in produced]

    print(
        json.dumps(
            {
                "stdout": stdout.getvalue(),
                "stderr": stderr.getvalue(),
                "error": error,
                "dataframes": dataframes,
            }
        )
    )


if __name__ == "__main__":
    main()
