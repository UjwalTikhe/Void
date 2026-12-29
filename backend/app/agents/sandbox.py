from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

RUNNER = Path(__file__).with_name("sandbox_runner.py")

DEFAULT_TIMEOUT_SECONDS = 30
MAX_OUTPUT_CHARS = 20_000
MAX_DATAFRAMES = 5

# The child must not inherit server secrets. Only what a Python process needs to start.
_CHILD_ENV_KEYS = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "COMSPEC")


@dataclass(frozen=True)
class SandboxOutcome:
    """What one sandboxed run produced. Never raises; a killed run is an outcome."""

    ok: bool
    stdout: str = ""
    stderr: str = ""
    error: str | None = None
    dataframes: list[dict] = field(default_factory=list)
    seconds: float = 0.0
    timed_out: bool = False


def _child_env() -> dict[str, str]:
    env = {key: os.environ[key] for key in _CHILD_ENV_KEYS if key in os.environ}
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return env


def _clip(text: str) -> str:
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    return text[:MAX_OUTPUT_CHARS] + f"\n... truncated at {MAX_OUTPUT_CHARS} characters"


async def run_python(
    code: str,
    dataset_path: str | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> SandboxOutcome:
    """Runs model-written Python in a separate interpreter with a restricted namespace.

    Isolation is process-level: no access to this server's memory, database handles or
    environment secrets, a wall-clock kill, and a builtins/import whitelist in the runner.
    It does not stop a determined attacker who already runs as this user; it stops a
    hallucinated `rm` or a runaway loop from taking the assistant down.
    """
    started = time.monotonic()
    payload = json.dumps({"code": code, "dataset_path": dataset_path}).encode("utf-8")

    try:
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-I",
            str(RUNNER),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=_child_env(),
            cwd=os.path.dirname(dataset_path) if dataset_path else None,
        )
    except OSError as exc:
        return SandboxOutcome(ok=False, error=f"The sandbox could not start: {exc}", seconds=0.0)

    try:
        out_bytes, err_bytes = await asyncio.wait_for(process.communicate(payload), timeout=timeout)
    except asyncio.TimeoutError:
        process.kill()
        await process.wait()
        return SandboxOutcome(
            ok=False,
            error=f"The code ran longer than {timeout} seconds and was stopped.",
            seconds=float(timeout),
            timed_out=True,
        )

    seconds = time.monotonic() - started
    stderr = _clip(err_bytes.decode("utf-8", errors="replace"))

    if process.returncode != 0:
        return SandboxOutcome(ok=False, stderr=stderr, error="The sandbox process crashed.", seconds=seconds)

    try:
        envelope = json.loads(out_bytes.decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        return SandboxOutcome(
            ok=False,
            stderr=stderr,
            error="The sandbox did not report a result it could read.",
            seconds=seconds,
        )

    error = envelope.get("error")
    return SandboxOutcome(
        ok=error is None,
        stdout=_clip(envelope.get("stdout", "")),
        stderr=_clip(envelope.get("stderr", "")),
        error=error,
        dataframes=envelope.get("dataframes", [])[:MAX_DATAFRAMES],
        seconds=seconds,
    )
