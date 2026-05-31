"""
Helpers for storing ChemistrY client data in a stable local directory.
"""

from __future__ import annotations

import os
from pathlib import Path


APP_DIR_NAME = "ChemistrY"


def get_app_storage_dir() -> Path:
    """
    Return a writable directory for ChemistrY client state.

    On Windows we prefer ``%APPDATA%\\ChemistrY`` so session and verification
    data survives normal app upgrades and matches the expected transport path.
    """
    roaming_appdata = os.getenv("APPDATA")
    local_appdata = os.getenv("LOCALAPPDATA")
    candidates: list[Path] = []

    if roaming_appdata:
        candidates.append(Path(roaming_appdata) / APP_DIR_NAME)

    if local_appdata:
        candidates.append(Path(local_appdata) / APP_DIR_NAME)

    candidates.append(Path.cwd() / ".chemistry")
    candidates.append(Path.home() / ".chemistry")

    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return candidate
        except OSError:
            continue

    fallback = Path(".chemistry")
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def get_app_storage_file(filename: str) -> Path:
    """Return the full path for a file stored in the ChemistrY data folder."""
    return get_app_storage_dir() / filename

