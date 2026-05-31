"""
Helpers for locating bundled resources in development and PyInstaller builds.
"""

from __future__ import annotations

import sys
from pathlib import Path


def _detect_app_root() -> Path:
    """
    Return the directory that contains bundled resources.

    In source mode this is the project root. In PyInstaller builds we prefer
    ``sys._MEIPASS`` because that is where bundled data files are exposed at
    runtime for both ``onedir`` and ``onefile`` builds.
    """
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        return Path(bundle_root).resolve()

    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent

    return Path(__file__).resolve().parent.parent


APP_ROOT = _detect_app_root()
ASSETS_DIR = APP_ROOT / "assets"
SIMULATION_DIR = APP_ROOT / "simulation"
APP_ICON_PATH = APP_ROOT / "app_icon.ico"
LICENSE_FILE_PATH = APP_ROOT / "ChemistrY_License.txt"
LOGO_PATH = ASSETS_DIR / "logo.png"


def resource_path(*parts: str) -> Path:
    """Return an absolute path rooted at the active app resource directory."""
    return APP_ROOT.joinpath(*parts)

