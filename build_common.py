from __future__ import annotations

import platform
import subprocess
import sys
from pathlib import Path


APP_NAME = "ChemistrY"
MAIN_SCRIPT = "main.py"
DATA_PATHS = (
    ("assets", "assets"),
    ("simulation", "simulation"),
    ("ChemistrY_License.txt", "."),
)
WINDOWS_ICON = "app_icon.ico"
LINUX_ICON_CANDIDATES = (
    "assets/logo.png",
    "assets/half_logo.png",
    "assets/department_logo.png",
)
MAC_ICON_CANDIDATES = (
    "app_icon.icns",
    "assets/app_icon.icns",
    "assets/logo.icns",
)


class BuildError(RuntimeError):
    """Raised when a manual build cannot proceed safely."""


def build_for_platform(expected_system: str, platform_label: str) -> int:
    project_root = Path(__file__).resolve().parent

    try:
        _ensure_native_host(expected_system, platform_label)
        _ensure_required_inputs(project_root)
        _ensure_pyinstaller_available(project_root)
        artifact_path, warnings = _run_pyinstaller(
            project_root,
            expected_system=expected_system,
            platform_label=platform_label,
        )
    except BuildError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: Unexpected build failure: {exc}", file=sys.stderr)
        return 1

    for warning in warnings:
        print(f"WARNING: {warning}")

    print(f"{platform_label} build completed successfully.")
    print(f"Artifact: {artifact_path}")
    return 0


def _ensure_native_host(expected_system: str, platform_label: str) -> None:
    current_system = platform.system()
    if current_system != expected_system:
        raise BuildError(
            f"{platform_label} builds must be created on {platform_label}. "
            f"Current host is {current_system}."
        )


def _ensure_required_inputs(project_root: Path) -> None:
    missing: list[str] = []
    for relative_path, _target in DATA_PATHS:
        candidate = project_root / relative_path
        if not candidate.exists():
            missing.append(relative_path)

    main_script = project_root / MAIN_SCRIPT
    if not main_script.exists():
        missing.insert(0, MAIN_SCRIPT)

    if missing:
        raise BuildError(
            "Required build inputs are missing: "
            + ", ".join(missing)
        )


def _ensure_pyinstaller_available(project_root: Path) -> None:
    command = [sys.executable, "-m", "PyInstaller", "--version"]
    result = subprocess.run(
        command,
        cwd=project_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise BuildError(
            "PyInstaller is not available in this Python environment. "
            "Install it before running this manual build script."
        )


def _run_pyinstaller(
    project_root: Path,
    *,
    expected_system: str,
    platform_label: str,
) -> tuple[Path, list[str]]:
    warnings: list[str] = []
    build_dir = project_root / "build"
    dist_dir = project_root / "dist"
    build_dir.mkdir(exist_ok=True)
    dist_dir.mkdir(exist_ok=True)

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        APP_NAME,
        "--paths",
        str(project_root),
        "--workpath",
        str(build_dir),
        "--distpath",
        str(dist_dir),
        "--specpath",
        str(build_dir),
        "--collect-submodules",
        "simulation",
    ]

    for relative_path, target in DATA_PATHS:
        resource_path = project_root / relative_path
        command.extend(
            [
                "--add-data",
                _format_add_data(resource_path, target),
            ]
        )

    app_icon = project_root / WINDOWS_ICON
    if app_icon.exists():
        command.extend(["--add-data", _format_add_data(app_icon, ".")])

    icon_path = _resolve_icon(project_root, expected_system, platform_label, warnings)
    if icon_path is not None:
        command.extend(["--icon", str(icon_path)])

    command.append(str(project_root / MAIN_SCRIPT))

    print(f"Starting {platform_label} build in {project_root}")
    result = subprocess.run(command, cwd=project_root, check=False)
    if result.returncode != 0:
        raise BuildError(
            f"PyInstaller exited with code {result.returncode}. "
            "Review the build output above for details."
        )

    artifact_path = _locate_artifact(dist_dir)
    return artifact_path, warnings


def _format_add_data(source_path: Path, target: str) -> str:
    separator = ";" if platform.system() == "Windows" else ":"
    return f"{source_path}{separator}{target}"


def _resolve_icon(
    project_root: Path,
    expected_system: str,
    platform_label: str,
    warnings: list[str],
) -> Path | None:
    if expected_system == "Windows":
        icon_path = project_root / WINDOWS_ICON
        if icon_path.exists():
            return icon_path
        warnings.append(
            f"{WINDOWS_ICON} was not found. Continuing without an application icon."
        )
        return None

    candidates = (
        LINUX_ICON_CANDIDATES if expected_system == "Linux" else MAC_ICON_CANDIDATES
    )
    for relative_path in candidates:
        candidate = project_root / relative_path
        if candidate.exists():
            return candidate

    warnings.append(
        f"No native-compatible project icon was found for {platform_label}. "
        "Continuing without an application icon."
    )
    return None


def _locate_artifact(dist_dir: Path) -> Path:
    candidates = (
        dist_dir / f"{APP_NAME}.exe",
        dist_dir / f"{APP_NAME}.app",
        dist_dir / APP_NAME,
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate

    raise BuildError(
        f"PyInstaller completed, but no {APP_NAME} artifact was found in {dist_dir}."
    )

