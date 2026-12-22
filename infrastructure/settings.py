"""
Loads the project's .env file into the process environment.

Must run before any module that reads its settings at import time (for example
api/security.py, which reads ATTENDANCE_JWT_SECRET). Real environment variables
always win over values in .env, so Docker and hosting platforms can override it.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_env(env_file: Path | None = None) -> bool:
    """Load .env and return True if a file was found.

    Setting ATTENDANCE_SKIP_DOTENV=1 disables loading (used by the test suite so
    tests never depend on a developer's private .env).
    """
    if os.getenv("ATTENDANCE_SKIP_DOTENV") == "1":
        return False
    return load_dotenv(env_file or PROJECT_ROOT / ".env", override=False)
