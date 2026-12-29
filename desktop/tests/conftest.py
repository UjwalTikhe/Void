"""Test configuration for the native desktop client."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Qt's offscreen platform is safe for CI and Windows machines without a
# desktop session.  The launcher still uses the normal platform interactively.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
DESKTOP_ROOT = Path(__file__).resolve().parents[1]
if str(DESKTOP_ROOT) not in sys.path:
    sys.path.insert(0, str(DESKTOP_ROOT))
