"""Environment variable loader for storytold-video.

Loads .env file and provides typed access to environment configuration.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import dotenv_values

from storytold_video import paths


def load_env(project_root: Path | None = None) -> None:
    """Load .env from the given root, else from the workspace (no workspace: nothing to load)."""
    if project_root is None:
        env_path = paths.env_file()
        if env_path is None:
            return
    else:
        env_path = project_root / ".env"
    if env_path.exists():
        for key, value in dotenv_values(env_path).items():
            if key and value is not None and not os.environ.get(key, "").strip():
                os.environ[key] = value


def get_env(key: str, default: str | None = None) -> str | None:
    """Get an environment variable with optional default."""
    return os.environ.get(key, default)


def require_env(key: str) -> str:
    """Get a required environment variable. Raises if missing."""
    value = os.environ.get(key)
    if value is None:
        raise OSError(f"Required environment variable {key!r} is not set")
    return value
