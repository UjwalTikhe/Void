"""Read-only SQL over the selected dataset, in a separate throwaway process."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

RUNNER = Path(__file__).with_name("sql_runner.py")

DEFAULT_TIMEOUT_SECONDS = 30
MAX_ROWS = 200
MAX_EXPORT_ROWS = 100_000

_CHILD_ENV_KEYS = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "COMSPEC")


@dataclass(frozen=True)
class SqlOutcome:
    """What one query produced. Never raises; a killed query is an outcome."""

    ok: bool
    columns: list[str] = field(default_factory=list)
    rows: list[dict] = field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    error: str | None = None
    seconds: float = 0.0
    timed_out: bool = False
    # What actually ran, which is not always what was asked for.
    query: str = ""
    note: str = ""


def _child_env() -> dict[str, str]:
    env = {key: os.environ[key] for key in _CHILD_ENV_KEYS if key in os.environ}
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return env


async def run_sql(
    query: str,
    dataset_path: str | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    max_rows: int = MAX_ROWS,
) -> SqlOutcome:
    """Runs one SELECT against the dataset file and nothing else.

    The child opens DuckDB in memory with external access disabled, so a query
    cannot reach another file or the network, and the wall-clock kill stops a
    runaway join. Writes are rejected before the query reaches the engine.
    """
    started = time.monotonic()
    payload = json.dumps(
        {"query": query, "dataset_path": dataset_path, "max_rows": max_rows}
    ).encode("utf-8")

    try:
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-I",
            str(RUNNER),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=_child_env(),
        )
    except OSError as exc:
        return SqlOutcome(ok=False, error=f"The query engine could not start: {exc}")

    try:
        out_bytes, _ = await asyncio.wait_for(process.communicate(payload), timeout=timeout)
    except asyncio.TimeoutError:
        process.kill()
        await process.wait()
        return SqlOutcome(
            ok=False,
            error=f"The query ran longer than {timeout} seconds and was stopped.",
            seconds=float(timeout),
            timed_out=True,
        )

    seconds = time.monotonic() - started
    if process.returncode != 0:
        return SqlOutcome(ok=False, error="The query engine stopped unexpectedly.", seconds=seconds)

    try:
        envelope = json.loads(out_bytes.decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        return SqlOutcome(ok=False, error="The query engine did not return a readable result.", seconds=seconds)

    error = envelope.get("error")
    return SqlOutcome(
        ok=error is None,
        columns=envelope.get("columns", []),
        rows=envelope.get("rows", [])[:max_rows],
        row_count=envelope.get("row_count", 0),
        truncated=envelope.get("truncated", False),
        error=error,
        seconds=seconds,
        query=envelope.get("query", query),
        note=envelope.get("note", ""),
    )