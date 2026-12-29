from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def test_desktop_env_file_is_loaded(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("APP_VERSION=9.9.9\nUPLOAD_DIRECTORY=from_env\n", encoding="utf-8")
    desktop_root = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment.pop("APP_VERSION", None)
    environment.pop("UPLOAD_DIRECTORY", None)
    environment.pop("DATA_DIRECTORY", None)
    code = (
        "from pathlib import Path; "
        "from app.config import DesktopConfig; "
        f"c=DesktopConfig(data_directory=Path({str(tmp_path / 'data')!r})); "
        "print(c.app_version + '|' + c.upload_directory)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        env={**environment, "PYTHONPATH": str(desktop_root)},
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "9.9.9|from_env"
