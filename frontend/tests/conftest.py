"""Test bootstrap: make the repository root importable and keep Qt headless."""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

# Qt widget tests must never open a real window during a test run.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
