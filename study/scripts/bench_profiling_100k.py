"""Reproducible Engineering Benchmark: 100,000 x 20 Dataset Profiling Latency.

IMPORTANT LABEL:
    THIS IS A SEPARATE ENGINEERING BENCHMARK FOR PROFILING THROUGHPUT ONLY.
    IT IS NOT EVIDENCE FOR THE RESEARCH PAPER'S RAG, EXCEPTION-FUSION,
    HALLUCINATION-REDUCTION, OR VERIFICATION CLAIMS.

Data-generation procedure:
    - Fixed NumPy PCG64 seed: 42
    - 100,000 rows x 20 columns:
        * num_0 .. num_14: 15 float columns drawn from Normal(mean=0, std=1)
        * cat_0 .. cat_3:  4 categorical string columns drawn uniformly from {"A","B","C","D"}
        * target:          1 binary int column drawn uniformly from {0, 1}
    - Serialized to a temporary CSV file (index=False) and deleted after measurement.

Measured separately in isolated Python processes to prevent `app` namespace
collision between `Project/desktop/app` and `Project/backend/app`:
    python reproduce_100k_profiling_benchmark.py backend
    python reproduce_100k_profiling_benchmark.py desktop

Prior recorded runs (2026-12-27, Intel Core Ultra 9 285H, 31.5 GiB RAM, Python 3.14.5):
    - Backend ProfilingService (100k x 20, AsyncMongoMockClient): 2.134s
    - Desktop WorkspaceStore.profile_file (100k x 20, pure Python): 42.959s
"""

from __future__ import annotations

import asyncio
import json
import platform
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ROWS = 100_000
N_NUM = 15
N_CAT = 4
SEED = 42


def generate_csv(path: Path) -> int:
    rng = np.random.default_rng(SEED)
    data = {f"num_{i}": rng.normal(0, 1, ROWS) for i in range(N_NUM)}
    for i in range(N_CAT):
        data[f"cat_{i}"] = rng.choice(["A", "B", "C", "D"], ROWS)
    data["target"] = rng.integers(0, 2, ROWS)
    pd.DataFrame(data).to_csv(path, index=False)
    return path.stat().st_size


def bench_desktop(csv_path: Path) -> dict:
    sys.path.insert(0, str(PROJECT_ROOT / "desktop"))
    from app.services.workspace_store import WorkspaceStore

    t0 = time.perf_counter()
    res = WorkspaceStore.profile_file(csv_path)
    elapsed = time.perf_counter() - t0
    return {
        "benchmark_label": "ENGINEERING_ONLY_NOT_RAG_EVIDENCE",
        "target": "desktop.WorkspaceStore.profile_file",
        "elapsed_seconds": round(elapsed, 4),
        "rows": res["row_count"],
        "columns": res["column_count"],
        "seed": SEED,
        "python": sys.version,
        "platform": platform.platform(),
    }


def bench_backend(csv_path: Path, file_size: int) -> dict:
    sys.path.insert(0, str(PROJECT_ROOT / "backend"))
    from mongomock_motor import AsyncMongoMockClient

    from app.db.repositories.dataset_repository import DatasetModel, DatasetRepository
    from app.engines.profiling.service import ProfilingService

    async def _run() -> dict:
        db = AsyncMongoMockClient()["eng_bench"]
        ds = await DatasetRepository(db).create(
            DatasetModel(
                project_id="eng_bench",
                user_id="eng_bench",
                filename="bench_100k_20c.csv",
                original_filename="bench_100k_20c.csv",
                file_size=file_size,
                file_type="csv",
                mime_type="text/csv",
                storage_path=str(csv_path),
                dataset_hash="eng_bench_seed42",
            )
        )
        t0 = time.perf_counter()
        prof = await ProfilingService(db).profile_dataset(str(ds.id))
        elapsed = time.perf_counter() - t0
        return {
            "benchmark_label": "ENGINEERING_ONLY_NOT_RAG_EVIDENCE",
            "target": "backend.ProfilingService.profile_dataset",
            "elapsed_seconds": round(elapsed, 4),
            "rows": prof.row_count,
            "columns": prof.column_count,
            "seed": SEED,
            "python": sys.version,
            "platform": platform.platform(),
        }

    return asyncio.run(_run())


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in {"backend", "desktop"}:
        print("Usage: python reproduce_100k_profiling_benchmark.py [backend|desktop]", file=sys.stderr)
        sys.exit(2)

    mode = sys.argv[1]
    csv_path = Path(tempfile.gettempdir()) / f"dm_eng_bench_{mode}_100k.csv"
    try:
        file_size = generate_csv(csv_path)
        result = bench_backend(csv_path, file_size) if mode == "backend" else bench_desktop(csv_path)
        result["csv_bytes"] = file_size
        print(json.dumps(result, indent=2))
    finally:
        csv_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
